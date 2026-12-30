# Friday generation incident: blameless postmortem

**Incident:** Generation failures after a manual deployment  
**Date:** Friday (date not specified in the exercise)  
**Status:** Fictional exercise; timestamps and impact below are the supplied scenario, not production telemetry.

## Summary

At 10:05, a manual deployment introduced an API base URL that pointed generation clients at `http://localhost:8000/api`. For a browser or other client, `localhost` refers to that client’s own machine, not the deployed service. Generation requests consequently failed to reach the intended API. Failures began at approximately 10:20. A customer reported the issue through WhatsApp at 12:40. The team identified the incorrect URL at 13:30 and rolled back at 14:10.

The exercise reports 312 failed generations. The incident was prolonged by the lack of an alert for missing generation traffic and by reliance on a customer message for initial detection. The contributing conditions were a manual deployment path, insufficient configuration validation, and monitoring that did not alert on an absent `/api/generate` request stream. This is a systems learning opportunity, not an individual performance failure.

## Impact

- 312 generation attempts failed during the incident window.
- Customers experienced failed or delayed generation and needed clear status and credit remediation.
- The team had to investigate and roll back manually.
- Whether a particular failed attempt consumed or stranded credits must be established from database and application evidence before remediation; do not infer it from the failed request alone.
- No claim is made here about data exposure or monetary impact; confirm those separately from logs, billing records, and customer reports.

## Root cause and contributing factors

The deployed base URL used `localhost:8000`. In a browser context, that resolves on each customer’s device and cannot route to the service running in the deployment environment. The application accepted deployment configuration without a release-time check that the public generation URL resolved to the intended API.

Contributing conditions:

1. A manual deployment allowed configuration drift without an automated validation gate.
2. There was no actionable alert when the API received zero `/api/generate` requests for a sustained period.
3. There was no synthetic end-to-end check exercising the configured customer-facing URL.
4. The first actionable report arrived through an informal channel rather than an operational alert.
5. Credit state and request outcome were not summarized in an incident reconciliation view.

## Detection gap

Service availability alone would not have detected this failure: the API process could be healthy while clients sent requests to their own loopback interface. Monitoring needs both service health and evidence that expected business traffic reaches the correct endpoint. The `ZeroGenerateRequests` rule in this repository is intended to alert on missing generation traffic; it must be validated in a running Prometheus environment and paired with an alert-delivery route to be operational.

## Timeline

| Time (Friday) | Event |
|---|---|
| 10:05 | Manual deployment begins / is applied. |
| 10:20 | Generation failures begin. |
| 12:40 | A customer reports the issue via WhatsApp. |
| 13:30 | Investigation identifies `http://localhost:8000/api` as the incorrect API base URL. |
| 14:10 | Rollback is completed. |
| After rollback | Reported incident total: 312 failed generations. Confirm recovery with a customer-path smoke test and request telemetry. |

## Credit reconciliation and refund plan

Do not bulk-credit every failed job automatically. First preserve database snapshots and logs, then compare job status, reserved and available balances, request/idempotency records, and any payment-provider records. The API’s current `jobs.reserved_credits` is the original reservation amount; it is not itself proof that the reservation is still held. The worker is designed to release reservations on exhausted retries. Select only jobs for which evidence confirms credits remain reserved or a customer charge was captured without a corresponding successful generation.

The following is a **reviewed-operator template**, not a command to run unmodified. Populate it only with individually verified mismatches. Run in a maintenance window, inspect returned row counts, and commit only when the selected job and user balances reconcile. Keep an external incident audit record with approver and evidence. The marker makes a repeated execution of the same incident correction a no-op for a job.

```sql
BEGIN;

CREATE TEMP TABLE incident_credit_releases (
    job_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    credits INT NOT NULL CHECK (credits > 0)
) ON COMMIT DROP;

-- Populate only from reviewed evidence. Example shape; no rows are supplied:
-- INSERT INTO incident_credit_releases (job_id, user_id, credits)
-- VALUES ('<verified-job-id>', '<verified-user-id>', <verified-credits>);

WITH eligible AS (
    SELECT j.id AS job_id, u.id AS user_id, x.credits
    FROM incident_credit_releases x
    JOIN jobs j ON j.id = x.job_id AND j.user_id = x.user_id
    JOIN users u ON u.id = x.user_id
    WHERE j.status = 'FAILED'
      AND j.reserved_credits = x.credits
      AND u.credits_reserved >= x.credits
      AND COALESCE(j.error_message, '') NOT LIKE '%credit-reconciled:FRIDAY-INCIDENT%'
    FOR UPDATE OF j, u
),
released AS (
    UPDATE users u
    SET credits_available = u.credits_available + e.credits,
        credits_reserved = u.credits_reserved - e.credits
    FROM eligible e
    WHERE u.id = e.user_id
      AND u.credits_reserved >= e.credits
    RETURNING e.job_id, e.credits
)
UPDATE jobs j
SET error_message = concat_ws(
        E'\n',
        NULLIF(j.error_message, ''),
        'credit-reconciled:FRIDAY-INCIDENT'
    ),
    updated_at = NOW()
FROM released r
WHERE j.id = r.job_id
RETURNING j.id, j.user_id, r.credits, j.status;

-- Review all returned rows and independently reconcile user balances before COMMIT.
-- ROLLBACK if any row is unexpected; COMMIT only after approval.
COMMIT;
```

For externally paid fees, issue refunds only after matching the captured payment to the verified failed generation and confirming no duplicate refund exists. The sample schema contains no payment ledger or refund API, so perform financial refunds through the approved billing system and record provider references separately. Notify affected customers with the outcome and a support contact.

## Corrective actions

Priorities are relative to risk and should be tracked to completion.

| Priority | Action | Owner | Completion evidence |
|---|---|---|---|
| P0 | Replace manual URL editing with environment-specific deployment configuration; reject loopback API URLs in deployed environments. | Platform / Release Engineering | CI configuration validation and a failed test for `localhost` in production config. |
| P0 | Add a synthetic generation request from outside the service network using the exact customer-facing URL. | SRE | Scheduled check, alert route, and a successful production-like smoke-test record. |
| P0 | Configure and test alert delivery for `ZeroGenerateRequests` and elevated 5xx/404 rates. | SRE / On-call | Alert firing and recovery exercises with acknowledgement. |
| P1 | Require peer review and an automated deployment workflow for production changes. | Engineering Manager / Release Engineering | Protected deployment environment and successful audited release. |
| P1 | Add a transactional credit reconciliation report keyed by job and idempotency key. | API / Data Engineering | Reconciliation query reviewed against seeded success, failure, and retry cases. |
| P1 | Add a customer-facing job status and support workflow for failed generations and credit adjustments. | Product / Support | Documented support procedure and tested customer notification. |
| P2 | Add deployment runbook checks for configuration, endpoint reachability, and rollback criteria. | SRE | Runbook exercise with recorded results. |
| P2 | Review alert thresholds and expected traffic baselines after observing real traffic. | SRE / Product Analytics | Threshold review based on measured production data, not assumed rates. |

## Learning and follow-up

The rollback restored the previous configuration, but recovery should be declared only after a smoke test from the user’s network path, successful API request telemetry, and credit reconciliation review. Track the actions above with owners and due dates; do not treat this document or the local compose stack as evidence that production controls are active.
