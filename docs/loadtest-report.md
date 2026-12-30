# k6 load-test report template

Use this template for measured before/after runs. Do not fill in expected or fabricated values. Keep the complete raw k6 output with the report or link to its approved artifact location.

## Test metadata

| Field | Before | After |
|---|---|---|
| Date/time and timezone |  |  |
| Tester / run identifier |  |  |
| Git commit / image tag |  |  |
| Environment owner and authorization |  |  |
| Host OS, CPU, memory |  |  |
| Docker Engine / Compose versions |  |  |
| API, worker, Postgres, Redis versions/configuration |  |  |
| Network path and latency context |  |  |
| Initial database state / user credit balance |  |  |
| k6 version and exact command |  |  |
| Test duration / VUs / iterations |  |  |
| Concurrent background workload |  |  |

## Exact test command

From the repository root, against the local stack:

```powershell
k6 run .\loadtest\k6_generate.js
```

To select an explicitly authorized test environment:

```powershell
$env:BASE_URL = 'https://<authorized-test-host>'
k6 run .\loadtest\k6_generate.js
Remove-Item Env:\BASE_URL
```

The script uses 50 virtual users for 30 seconds, sends unique `Idempotency-Key` values per VU iteration, and accepts only HTTP 202 or 402. Because the seeded Alice account has finite credits and each unique accepted request reserves credits, later requests can legitimately return 402; record that behavior rather than resetting balances without documenting it.

## Measured output

Paste the unedited terminal output or attach the raw report. Do not substitute estimates.

### Before

```text
Paste measured k6 output here.
```

### After

```text
Paste measured k6 output here.
```

## Results summary

| Metric | Before | After | Notes |
|---|---:|---:|---|
| Request count |  |  |  |
| Requests/second |  |  |  |
| Check pass rate |  |  |  |
| HTTP 202 count/rate |  |  |  |
| HTTP 402 count/rate |  |  |  |
| Unexpected status / network errors |  |  |  |
| p50 latency |  |  |  |
| p90 latency |  |  |  |
| p95 latency |  |  |  |
| p99 latency |  |  |  |
| Maximum latency |  |  |  |
| API CPU / memory |  |  |  |
| Worker CPU / memory / queue depth |  |  |  |
| Database CPU / connections / lock waits |  |  |  |
| Redis CPU / memory |  |  |  |

## Bottleneck analysis

- **Observed bottleneck and evidence (logs/metrics/profiling):**
- **Was the bottleneck reproducible? Under what conditions?**
- **Did the test client, host, network, or credit exhaustion limit the run?**
- **Changes made between before and after runs:**
- **Potential regressions / trade-offs:**
- **Recommended follow-up and owner:**

## Interpretation and caveats

Describe environment differences, warm-up effects, test-data resets, alert state, and any deviations from the configured 50 VUs / 30 seconds. A local Docker run does not represent production capacity. Include evidence for every conclusion; do not infer a production SLA from this exercise.
