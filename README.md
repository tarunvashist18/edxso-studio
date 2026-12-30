# EDXSO AI Studio — DevSecOps assignment

A local demonstration stack for a generation API, Celery worker, Postgres, Redis, and Prometheus.

## Quick start (Windows PowerShell)

From the repository root, create a local environment file from the placeholders and start the services:

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps
```

`.env` is ignored by Git. The sample values are for local development only; replace them with securely managed values outside a local machine. The API is at `http://localhost:8000`, and Prometheus is at `http://localhost:9090`.

Submit a local generation request:

```powershell
$headers = @{
    'X-User-ID' = 'user-alice'
    'Idempotency-Key' = [guid]::NewGuid().ToString()
}
$body = @{
    prompt = 'A sample product video'
    product_url = 'https://example.com/product'
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/generate `
    -Headers $headers -ContentType 'application/json' -Body $body
```

The worker simulates generation with a delay. `X-User-ID` is not authentication; do not expose this demonstration API to untrusted users as configured.

## Documentation

- [Operations runbook](docs/runbook.md) — setup, deployment, rollback, incident response, and limitations.
- [Friday incident postmortem](docs/postmortem.md) — blameless timeline, credit reconciliation plan, and corrective actions.
- [Product security findings register](docs/findings-register.md) — attack-surface map, findings, and remediation evidence.
- [Load-test report template](docs/loadtest-report.md) — environment and measured before/after results; intentionally contains no invented benchmark data.

## Assessing and reducing AI browser-agent / unauthorized access

Determine what an AI browser agent or unauthorized user can see, access, or extract by inventorying the agent’s actual browser profile, logged-in accounts, granted permissions, open tabs, accessible origins, network routes, downloads, clipboard/filesystem connectors, and available browser actions. Test with a dedicated low-privilege account and harmless seeded data: enumerate reachable pages and API endpoints, inspect whether object access is checked server-side, verify cross-user requests fail, and review audit/network logs for attempted reads and exports. Treat prompt text and UI hiding as non-security controls; an agent can use any capability its account and tools expose.

Reduce exposure with least-privilege identities and scopes, server-side authorization on every object and operation, short-lived credentials, origin/network allowlists, read-only browser profiles where possible, isolated test accounts, restrictive download/file permissions, and explicit approval for consequential actions. Keep sensitive data out of pages and API responses the agent does not need, rate-limit and audit access, and revoke sessions/tokens when work ends. Do not rely on the AI agent to enforce access boundaries.

In this sample specifically, `GET /api/jobs/{id}` constrains lookup to both the job ID and user ID, but the current `X-User-ID` value is caller-supplied. Until replaced with verified authentication and tested authorization, a caller can impersonate another ID; the demo should remain local and trusted.

## Security automation and testing

The GitHub Actions workflow runs Gitleaks as a blocking secret scan, pip-audit in warning-only mode, and a Trivy scan that blocks on critical API image findings. The workflow has not been run as part of preparing this repository content; review actual CI results before release.

Run the load test only against a local or otherwise explicitly authorized environment:

```powershell
k6 run .\loadtest\k6_generate.js
```

The script uses 50 VUs for 30 seconds. Capture actual output and environment details in [the load-test report](docs/loadtest-report.md); no performance measurements are asserted here.

## AI disclosure

AI was used to scaffold and document this assignment. A human must independently review the code, configuration, SQL, security controls, and documentation, and independently run and verify all tests, scans, deployments, and operational procedures before relying on them. No test or scan result is claimed unless explicitly recorded as measured evidence.
