import logging
import os
import random
import time

import psycopg2
from celery import Celery

DATABASE_URL = os.environ["DATABASE_URL"]
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
SIM_MIN_SECONDS = int(os.getenv("VIDEO_SIM_MIN_SECONDS", "30"))
SIM_MAX_SECONDS = int(os.getenv("VIDEO_SIM_MAX_SECONDS", "90"))

if SIM_MIN_SECONDS < 0 or SIM_MAX_SECONDS < SIM_MIN_SECONDS:
    raise ValueError("Video simulation duration bounds are invalid")

logger = logging.getLogger(__name__)
celery_app = Celery("edxso-worker", broker=REDIS_URL)


def _update_job(job_id, user_id, action):
    conn = psycopg2.connect(DATABASE_URL)
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT user_id, status, reserved_credits
                    FROM jobs
                    WHERE id = %s
                    FOR UPDATE
                    """,
                    (job_id,),
                )
                job = cur.fetchone()
                if job is None:
                    raise ValueError("Job does not exist")
                if job[0] != user_id:
                    raise ValueError("Job owner does not match task arguments")
                if job[1] in ("COMPLETED", "FAILED"):
                    return False

                if action == "PROCESSING":
                    cur.execute(
                        "UPDATE jobs SET status = 'PROCESSING', updated_at = NOW() WHERE id = %s",
                        (job_id,),
                    )
                elif action == "COMPLETED":
                    cur.execute(
                        """
                        UPDATE users
                        SET credits_reserved = credits_reserved - %s
                        WHERE id = %s AND credits_reserved >= %s
                        """,
                        (job[2], user_id, job[2]),
                    )
                    if cur.rowcount != 1:
                        raise RuntimeError("Reserved credits could not be finalized")
                    cur.execute(
                        """
                        UPDATE jobs
                        SET status = 'COMPLETED', updated_at = NOW()
                        WHERE id = %s
                        """,
                        (job_id,),
                    )
                elif action == "FAILED":
                    cur.execute(
                        """
                        UPDATE users
                        SET credits_available = credits_available + %s,
                            credits_reserved = credits_reserved - %s
                        WHERE id = %s AND credits_reserved >= %s
                        """,
                        (job[2], job[2], user_id, job[2]),
                    )
                    if cur.rowcount != 1:
                        raise RuntimeError("Reserved credits could not be released")
                    cur.execute(
                        """
                        UPDATE jobs
                        SET status = 'FAILED',
                            error_message = 'Generation failed after retries',
                            updated_at = NOW()
                        WHERE id = %s
                        """,
                        (job_id,),
                    )
                else:
                    raise ValueError("Unsupported job state transition")
            return True
    finally:
        conn.close()


@celery_app.task(
    bind=True,
    name="tasks.generate_video",
    max_retries=2,
    default_retry_delay=10,
)
def generate_video(self, job_id, user_id):
    try:
        if not _update_job(job_id, user_id, "PROCESSING"):
            return

        time.sleep(random.randint(SIM_MIN_SECONDS, SIM_MAX_SECONDS))

        if not _update_job(job_id, user_id, "COMPLETED"):
            logger.info("Job %s was already finalized", job_id)
    except Exception as exc:
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)

        _update_job(job_id, user_id, "FAILED")
        logger.exception("Job %s failed after retries", job_id)
        raise
