# Operations runbook

This repository is a local exercise stack. Review `.env.example`, replace development-only values for any non-local use, and never commit `.env`.

## Setup (Windows PowerShell)

From the repository root:

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps
```

Check service health and API behavior:

```powershell
docker compose logs --tail 100 api worker postgres redis prometheus
Invoke-RestMethod http://localhost:8000/metrics
```

Generate one test job with the seeded local identity:

```powershell
$headers = @{
    'X-User-ID' = 'user-alice'
    'Idempotency-Key' = [guid]::NewGuid().ToString()
}
$body = @{
    prompt = 'Local smoke test'
    product_url = 'https://example.com/product'
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/generate `
    -Headers $headers -ContentType 'application/json' -Body $body
```

The `X-User-ID` header is a local demonstration mechanism, not authentication. Do not expose this API to untrusted users before replacing it with verified identity.

Prometheus is available at `http://localhost:9090` in the local stack. The compose configuration does not include Alertmanager or an alert receiver; an alert rule firing is not equivalent to a notification reaching an operator.

## Deployment checklist

1. Use a reviewed release workflow and environment-specific configuration; do not manually substitute an API URL.
2. Confirm the configured public API URL is not loopback (`localhost`, `127.0.0.1`, or `::1`) in deployed browser clients.
3. Provision unique secrets, least-privilege database/broker credentials, TLS, backups, network policy, and monitoring access control.
4. Run dependency, secret, and container scans. Review warning-only dependency findings; they are not release approval.
5. Deploy to a limited environment and run the external customer-path synthetic request.
6. Confirm metrics, alert evaluation, alert delivery, worker queue consumption, and database health.
7. Release gradually with an agreed rollback owner and measurable health criteria.

## Rollback

1. Declare the release unhealthy when the customer-path smoke test fails, generation request volume drops unexpectedly, or error thresholds are crossed.
2. Pause further rollout and record the deployment identifier, configuration version, and first observed failure time.
3. Roll back to the last known-good application and client configuration using the approved deployment system. Do not hand-edit production state without recording it.
4. Verify the customer-facing base URL, submit a test generation, observe the API request metric, and confirm the worker completes a job.
5. Keep the incident open until customer impact and credit state are reconciled.

For local compose, inspect logs before stopping the stack. `docker compose down` stops and removes containers but preserves the named `pgdata` volume. Do not use `docker compose down -v` unless you intentionally want to delete local database data.

## Incident response

### 1. Triage

- Assign incident lead, technical lead, communications owner, and a timestamped incident channel.
- Establish scope, first/last known good time, affected routes, client versions, deployment/configuration changes, and customer reports.
- Check API/worker/Postgres/Redis logs, `/metrics`, Prometheus rule state, deployment history, and queue depth.
- Test from the same network path as the user; a healthy container does not prove that the configured browser URL is reachable.

### 2. Contain

- Stop rollout and disable the faulty client/configuration path.
- Roll back to a known-good version or route traffic to a verified endpoint.
- If abuse or unauthorized access is suspected, restrict access at the gateway/network boundary and rotate credentials as appropriate.
- Avoid destructive database changes while the impact is still being established.

### 3. Preserve evidence

- Preserve UTC timestamps, deployment/configuration artifacts, relevant API and worker logs, metrics snapshots, job IDs/idempotency keys, and customer reports.
- Take a database snapshot or approved backup before credit corrections.
- Limit access to prompts and user data; redact secrets and unnecessary personal data in incident notes.
- Record who collected each artifact and where it is stored under the organization’s retention policy.

### 4. Remediate

- Correct the underlying configuration/code and review it with a second operator.
- Validate the intended customer URL from outside the service network.
- Add or repair a test/alert that would detect the same failure mode.
- Review every affected job against persisted state; distinguish failed job status from a still-held credit reservation.

### 5. Recover

- Deploy progressively and run an external smoke test.
- Confirm generation traffic reaches the API, worker tasks complete, credits reconcile, and error rates return to an acceptable baseline.
- Verify alerts and notification routing with a controlled test.
- Reconcile credit adjustments transactionally from an approved, deduplicated job list; handle payment refunds through the billing provider and record references.

### 6. Communicate

- Send timely status updates through the organization’s approved customer channels.
- Explain impact and remediation in clear, non-blaming language; avoid exposing other customers’ information.
- Tell affected customers how credits/refunds were determined and how to request review.
- Publish a blameless postmortem with owners and due dates, then track actions through closure.

## Known limitations

- `X-User-ID` is caller-supplied and is not authentication; the demo must not serve untrusted users as-is.
- The API does not include a production-grade payment/refund ledger, generated artifact store, or customer notification service.
- Worker generation is simulated by sleeping; no real video is created.
- Worker/DB failure paths and concurrency need integration tests against real Postgres and Redis.
- Prometheus rules have no Alertmanager receiver in this compose setup and require live validation.
- The sample compose stack is not hardened for production: no TLS, backup automation, secret manager, resource limits, or authenticated Prometheus UI is configured.
- The load test targets the locally published API and should only be used against an environment you own or are authorized to test.
