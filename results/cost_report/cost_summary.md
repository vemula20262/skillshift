# Cost summary (interim, not final)

Ledger: `results/cost.csv` (40 events).
Grid (`results/grid_embedded_wrong_values`): no grid export yet.

Call allowance: 303 of 4000 used, 3697 remaining.

| scope | events | failed or partial | api_calls | input_tokens | output_tokens | total_tokens | cost_usd |
|---|---|---|---|---|---|---|---|
| phase: collection | 32 | 0 | 63 | 69161 | 30806 | 99967 |  |
| phase: update | 8 | 2 | 240 | 604230 | 126945 | 731175 |  |
| attempt collection | 32 | 0 | 63 | 69161 | 30806 | 99967 |  |
| pilot updates | 8 | 2 | 240 | 604230 | 126945 | 731175 |  |
| grid updates | 0 | 0 | 0 | 0 | 0 | 0 |  |
| pilot total (collection + pilot updates) | 40 | 2 | 303 | 673391 | 157751 | 831142 |  |
| incremental grid usage | 0 | 0 | 0 | 0 | 0 | 0 |  |
| cumulative overall | 40 | 2 | 303 | 673391 | 157751 | 831142 |  |

- Every cost.csv row is counted once, including failed, partial and retried runs.
- Provider usage counts only calls that returned a response; requests that failed after all retries are not reported by the tracker and appear as infra_failures on collection rows.
- Pilot rows are unchanged; results/pilot/report/ still covers pilot-era usage only.
- Grid runs cross-checked against run.json usage: 0.
- Pricing not set: cost in USD is not reported.
