# Final usage summary

Grid: complete: 45 of 45 runs (OpenRouter export in `results/grid_openrouter/report/`; table in `results/runs.csv`).
Ledgers: `results/cost.csv` (NVIDIA collection and pilot), `results/cost_nvidia_grid.csv` (NVIDIA grid, stopped with 7 of 45 runs recorded), `results/cost_openrouter.csv` (OpenRouter grid). Events are keyed by provider and event ID, because the pilot and both grids reuse run IDs.

**Allowance: 3,805 of 4,000 recorded calls used, 195 remaining.** Including the unrecorded NVIDIA attempt below, about 3,859-3,861 calls were made, leaving 139-141.

## By provider and phase

| provider | scope | events | failed_or_partial_events | api_calls | input_tokens | output_tokens | total_tokens |
|---|---|---|---|---|---|---|---|
| nvidia | collection | 32 | 0 | 63 | 69,161 | 30,806 | 99,967 |
| nvidia | pilot | 8 | 2 | 240 | 604,230 | 126,945 | 731,175 |
| nvidia | grid | 10 | 3 | 532 | 1,094,018 | 261,224 | 1,355,242 |
| openrouter | grid | 45 | 0 | 2,970 | 6,200,513 | 1,697,137 | 7,897,650 |

## By provider

| provider | events | failed_or_partial_events | api_calls | input_tokens | output_tokens | total_tokens |
|---|---|---|---|---|---|---|
| nvidia | 50 | 5 | 835 | 1,767,409 | 418,975 | 2,186,384 |
| openrouter | 45 | 0 | 2,970 | 6,200,513 | 1,697,137 | 7,897,650 |

Total recorded: 95 events, 3,805 calls, 10,084,034 tokens (7,967,922 input, 2,116,112 output).

## NVIDIA grid attempts

The NVIDIA grid (`results/grid_embedded_wrong_values` on `varshini/grid-execution`) stopped on HTTP 429 responses with 7 of 45 runs recorded, 6 of them valid and was replaced by the OpenRouter grid. Its usage counts toward the allowance; its runs are not part of `results/runs.csv`.

| event_id | status | api_calls | total_tokens | note |
|---|---|---|---|---|
| update:grid:C0__unfiltered__seed0:1 | completed | 126 | 259,347 |  |
| update:grid:C0__exact_dedup__seed0:1 | completed | 66 | 170,508 |  |
| update:grid:C0__semantic_dedup__seed0:1 | completed | 63 | 138,693 |  |
| update:grid:C0__source_balanced__seed0:1 | completed | 66 | 177,535 |  |
| update:grid:C0__source_behavior__seed0:1 | completed | 65 | 191,971 |  |
| update:grid:C1_50__exact_dedup__seed0:1 | partial | 0 | 0 | KeyboardInterrupt:  |
| update:grid:C1_50__unfiltered__seed0:1 | completed | 65 | 181,504 |  |
| update:grid:C1_50__exact_dedup__seed0:2 | completed | 64 | 188,990 |  |
| update:grid:C1_50__semantic_dedup__seed0:1 | failed | 17 | 46,694 | RuntimeError: 16 of 30 val tasks got no model response (llm-call-failed: RuntimeError: LLM |
| update:grid:C1_50__semantic_dedup__seed0:2 | failed | 0 | 0 | RuntimeError: 2 optimizer calls got no response (RuntimeError: LLM call failed after 3 ret |

## Known gap

Two NVIDIA runners overlapped from 23:51 to 00:08 UTC on 29 Nov. The second runner's failed attempt at `C1_50__exact_dedup__seed0` reused event ID `:2`, so the ledger skipped it. Its log shows 3 analyst calls, 30 validation and 21 test responses; merge calls are not logged (0-2 in other runs). Estimated 54-56 calls, tokens unknown. It is not added to the recorded totals. The earlier interrupted attempt (`:1`, KeyboardInterrupt during selection) made no calls and is recorded with 0.

## Notes

- Every ledger row is counted once, including failed and partial attempts.
- Calls are those that returned a response; requests that failed after all retries are not counted (3 infrastructure failures are noted on collection rows).
- `results/pilot/report/` is the historical pilot report and is unchanged.
- USD is not reported: no billing or pricing data is recorded for either provider.
- Chart: `results/cost_report/budget_burn.svg`.
