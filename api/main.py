import os, json, uuid, logging
from datetime import datetime, timezone
from fastapi import FastAPI, Header, HTTPException, Depends, Request
from fastapi.responses import Response
from pydantic import BaseModel
from celery import Celery
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
import psycopg2
from psycopg2.extras import RealDictCursor

class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "msg": record.getMessage(),
        }
        for key in ("request_id", "job_id", "user_id", "path", "status"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        return json.dumps(payload)

logger = logging.getLogger("edxso-api")
handler = logging.StreamHandler()
handler.setFormatter(JsonFormatter())
logger.addHandler(handler)
logger.setLevel(logging.INFO)

DATABASE_URL = os.getenv("DATABASE_URL")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
CREDIT_COST = int(os.getenv("CREDIT_COST_PER_VIDEO", "10"))

celery_app = Celery("edxso", broker=REDIS_URL, backend=REDIS_URL)
app = FastAPI(title="EDXSO AI Studio API")

REQ_COUNT = Counter("api_requests_total", "Total API requests", ["method", "endpoint", "status"])
REQ_LATENCY = Histogram("api_request_duration_seconds", "API request latency", ["endpoint"])

def get_db():
    conn = psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)
    try:
        yield conn
    finally:
        conn.close()

# Replace with real JWT/session verification in production
def get_current_user(x_user_id: str = Header(...)):
    return x_user_id

class GenerateRequest(BaseModel):
    prompt: str
    product_url: str

@app.middleware("http")
async def add_request_id(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    request.state.request_id = req_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = req_id
    REQ_COUNT.labels(request.method, request.url.path, response.status_code).inc()
    return response

@app.post("/api/generate", status_code=202)
def create_job(
    body: GenerateRequest,
    request: Request,
    idempotency_key: str = Header(...),
    user_id: str = Depends(get_current_user),
    db=Depends(get_db),
):
    with db.cursor() as cur:
        # Serialize reservations for one user so concurrent replays see the committed job.
        cur.execute("SELECT id FROM users WHERE id = %s FOR UPDATE", (user_id,))
        cur.execute(
            "SELECT id, status FROM jobs WHERE user_id = %s AND idempotency_key = %s",
            (user_id, idempotency_key),
        )
        existing = cur.fetchone()
        if existing:
            return {"job_id": existing["id"], "status": existing["status"], "idempotent_replay": True}

        cur.execute(
            """
            UPDATE users
            SET credits_available = credits_available - %s,
                credits_reserved  = credits_reserved + %s
            WHERE id = %s AND credits_available >= %s
            RETURNING credits_available
            """,
            (CREDIT_COST, CREDIT_COST, user_id, CREDIT_COST),
        )
        if not cur.fetchone():
            db.rollback()
            raise HTTPException(status_code=402, detail="Insufficient credits")

        job_id = str(uuid.uuid4())
        cur.execute(
            """
            INSERT INTO jobs (id, user_id, idempotency_key, status, prompt, reserved_credits)
            VALUES (%s, %s, %s, 'QUEUED', %s, %s)
            """,
            (job_id, user_id, idempotency_key, body.prompt, CREDIT_COST),
        )
        db.commit()

    celery_app.send_task("tasks.generate_video", args=[job_id, user_id])
    logger.info(
        "Job queued",
        extra={"request_id": request.state.request_id, "job_id": job_id, "user_id": user_id},
    )
    return {"job_id": job_id, "status": "QUEUED"}

@app.get("/api/jobs/{job_id}")
def get_job(job_id: str, user_id: str = Depends(get_current_user), db=Depends(get_db)):
    with db.cursor() as cur:
        cur.execute(
            "SELECT id, status, result_url, error_message, updated_at FROM jobs WHERE id = %s AND user_id = %s",
            (job_id, user_id),
        )
        job = cur.fetchone()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)