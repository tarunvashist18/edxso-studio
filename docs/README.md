# EDXSO DevSecOps Assignment – Verification Evidence

Repository: https://github.com/tarunvashist18/edxso-studio

## Included Screenshots (`docs/`)

| # | File | Description |
|---|------|-------------|
| 1 | `docs/dashboard-alert.png` | Prometheus Alerts (`HighApiErrorRate`, `ZeroGenerateRequests` **PENDING**, `RepeatedAuthFailures`) |
| 2 | `docs/prometheus-targets.png` | Prometheus Targets (`edxso-api` **1 / 1 UP**) |
| 3 | `docs/structured-logs.png` | `api-1` container logs serving `/metrics` (`200 OK`) |
| 4 | `docs/loadtest-k6.png` | k6 load test results (`100.00%` checks passed, `4404 / 4404`, `145.97 req/s`, avg `340.9ms`) |
| 5 | `docs/ci-security-pipeline.png` | GitHub Actions **Security #2** green checkmark (`43s`, commit `a778775`) |
| 6 | `docs/ci-security-jobs-summary.png` | Detailed CI jobs summary (Gitleaks secret scan: No leaks detected, Python dependency audit passed) |

## How to Add to Your GitHub Repo

1. Extract this ZIP into `C:\Users\Tarun Vashist\edxso-studio\` (it will place the PNG files inside `docs/`).
2. Run in VS Code PowerShell:
   ```powershell
   git add docs/
   git commit -m "docs: add verification screenshots for monitoring, load test, and CI"
   git push
   ```
