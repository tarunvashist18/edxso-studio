# Product security findings register

## Attack-surface map

| Surface | Entry / trust boundary | Data or capability at risk | Current controls and gaps |
|---|---|---|---|
| Browser or API client | `POST /api/generate`, `GET /api/jobs/{job_id}` on port 8000 | Prompts, job status/results, user credits | Job lookup is scoped by `user_id`, but `X-User-ID` is currently accepted directly and is not authentication. Anyone reaching the API can claim another ID unless network controls prevent it. |
| Generate request | JSON body, `Idempotency-Key`, user identity | Credit reservation and queued work | Transaction and per-user serialization plus database uniqueness prevent duplicate reservation on replay. Validate input limits and authenticate callers before production. |
| Worker / broker | Celery message from Redis, worker-to-Postgres connection | Job state and credit balances | Redis and Postgres are on the compose backend network. Task arguments must match the persisted job owner; production broker access and credentials need hardening. |
| Database | API/worker credentials, persistent Postgres volume | Users, prompts, job metadata, credit state | Parameterized SQL and constraints are present. No encryption-at-rest, backup policy, or least-privilege role definition is shown in this exercise. |
| Metrics / monitoring | Prometheus scraping API `/metrics` | Operational request counts and status labels | Metrics expose endpoint/status dimensions; the compose file has no authentication or alertmanager routing. Do not expose Prometheus publicly without access control. |
| Build pipeline | GitHub Actions on push/PR to `main` | Source, dependencies, container image | Gitleaks blocks, Trivy blocks on critical findings, pip-audit is warning-only. Action versions and image base tags should be reviewed and pinned per organizational policy. |
| AI browser agent / automation | Browser permissions, reachable pages, user-authorized tools | Visible page content, submitted prompts, accessible files and actions | Treat the agent as a user with only the permissions actually granted; see the access-reduction guidance in the README. |

## Findings register

Status reflects repository inspection only. No live service or independent penetration test was run as part of this work.

| ID | Severity | Asset | Evidence | Impact | Fix / mitigation | Owner | Retest result |
|---|---|---|---|---|---|---|---|
| F-01 | High | API identity and job access | `api/main.py` obtains identity from a required `X-User-ID` header; there is no token/session verification. `GET /api/jobs/{job_id}` filters by both job ID and that header value. | An unauthenticated caller able to reach the API can choose a victim’s user ID, so the query-level ownership check alone does not establish authorization. | Replace header trust with verified JWT/session identity, enforce authorization at the dependency boundary, and keep the owner predicate in the SQL query. Restrict network exposure meanwhile. | API / Identity | Pending: authentication integration and cross-user tests are not present. |
| F-02 | Medium | Credit reservation / idempotency | `POST /api/generate` reads an existing user/key job before reserving; the reservation and insert are in one transaction; `db/init.sql` has `UNIQUE (user_id, idempotency_key)`. Added `FOR UPDATE` on the user row before the replay check to serialize same-user requests. | Without serialization, simultaneous duplicate requests could race and one could return a database conflict even though credit changes roll back. | Keep the lock, transaction, unique constraint, and replay response together. Add a concurrent integration test before production release. | API | Static code review only; database concurrency retest pending. |
| F-03 | Medium | Generation client configuration | Incident scenario identified `http://localhost:8000/api` as the deployed API base URL. | Browser clients send requests to their own device’s loopback interface, causing failed generations and missing server-side traffic. | Reject loopback host configuration in deployment validation; run a customer-path synthetic check and alert on zero generation traffic. | Release Engineering / SRE | Alert rule authored; live evaluation and routing pending. |
| F-04 | Medium | Postgres and Redis deployment credentials | Compose services use environment-substituted credentials and a private backend network. `.env.example` contains development placeholders. | Reusing placeholders or exposing backend services can enable unauthorized database or queue access. | Generate unique deployment secrets, restrict network exposure, use least-privilege service credentials and rotate on exposure. Never commit `.env`. | Platform | Configuration guidance present; production deployment not assessed. |
| F-05 | Low | Metrics and Prometheus UI | Compose maps Prometheus to host port 9090; no authentication is configured. | Publicly reachable monitoring can reveal traffic patterns and operational metadata. | Bind to a trusted interface or place behind authenticated access; configure alert delivery separately. | SRE | Not run; deployment exposure depends on host firewall/network. |
| F-06 | Medium | Dependency and container supply chain | CI runs pip-audit as warning-only and Trivy blocks on CRITICAL findings. | Known non-critical dependency issues do not block changes, and mutable action/image references may change over time. | Review warning artifacts, define an exception SLA, and pin actions/base images to approved immutable references. | DevSecOps | Workflow authored; GitHub Actions execution pending. |

## Before / after remediation evidence

The “before” snippets below show the vulnerable pattern being guarded against; they are illustrative, not claims about an earlier committed revision. The “after” examples reflect current repository code. Retest results remain pending unless explicitly stated.

### F-01: object-level authorization on `GET /api/jobs/{id}`

**Before (unsafe pattern):** query by job ID alone and return any matching record.

```sql
SELECT id, status, result_url, error_message, updated_at
FROM jobs
WHERE id = %s;
```

**After (current query):** scope the object lookup to the caller’s user ID.

```sql
SELECT id, status, result_url, error_message, updated_at
FROM jobs
WHERE id = %s AND user_id = %s;
```

`api/main.py` returns 404 when no row matches. This is an ownership check, not a substitute for authenticating the identity: F-01 remains open until the caller identity is verified rather than trusted from `X-User-ID`.

**Retest evidence:** static code confirms the owner predicate and not-found behavior. Runtime test with two authenticated users is pending because authentication and an integration test environment are not configured.

### F-02: idempotent credit reservation on `POST /api/generate`

**Before (unsafe pattern):** decrement credits for every request before checking whether the idempotency key already has a job.

```sql
UPDATE users
SET credits_available = credits_available - :cost
WHERE id = :user_id;
```

**After (current behavior):** lock the user row, check for the user/key replay, then reserve and insert within the same database transaction. A unique constraint is the final integrity guard.

```sql
SELECT id FROM users WHERE id = :user_id FOR UPDATE;
SELECT id, status FROM jobs
WHERE user_id = :user_id AND idempotency_key = :key;
-- If found, return the existing job without changing credits.
UPDATE users
SET credits_available = credits_available - :cost,
    credits_reserved = credits_reserved + :cost
WHERE id = :user_id AND credits_available >= :cost;
INSERT INTO jobs (..., user_id, idempotency_key, ...)
VALUES (..., :user_id, :key, ...);
-- Commit both state changes together.
```

The `FOR UPDATE` serializes same-user requests so a concurrent replay observes the first committed job. The database uniqueness constraint remains in place. The update’s affected-row check prevents reservation when available credits are insufficient.

**Retest evidence:** source inspection confirms the lock, replay-before-reservation ordering, and schema uniqueness constraint. A concurrent duplicate-request integration test and actual balance assertions are pending; no runtime test result is claimed.
