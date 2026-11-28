# Full grid (task 23) and final cost report (task 24)

The grid runner is `scripts/run_grid.py` (PR #5). This page covers what it needs before model calls, how to resume it, and the reports for tasks 23 and 24.

## Grid size

`config/grid.json` runs C0, C1_50 and C3 x five selectors x seeds 0, 1 and 2: 45 runs. The tracker's task 23 still says "10 pools x 5 methods = 50 update runs". No newer team decision was found in the repository, the merged PRs or the tracker. The team must confirm 45 (current config) or change `config/grid.json` before any model call. Pilot runs (`results/pilot/`) were validation-only and do not count as grid runs.

## Prerequisites (status on Nov 29)

| Input | Status |
|---|---|
| `attempts/records.jsonl`, `pools/grid/` (C0, C1_50, C3) | Present. `validate_attempts.py` passes; records SHA-256 `8e5ef6e4...` matches `attempts/provenance.json` and `pools/grid/manifest.json`; all `pools/grid/SHA256SUMS.json` entries match. |
| Semantic thresholds (task 17) | Missing. `config/selectors/embedding.json` has `threshold: null`, so `semantic_dedup` and `source_behavior` cannot run and `--check` exits 1. |
| Embedded pools | Missing. All `embedding` fields in records and pools are null. Semantic selectors need pools rebuilt from embedded originals, which changes the pool SHA-256s. |
| Raw trajectories (`attempts/raw/dev_original/predictions/`) | Not in the repository; held by the original collector. Every update run reads them. |
| Extracted workbooks (`data/raw/spreadsheetbench_verified_400/`) | Not in this checkout. |
| Formula recalculation fix (task 1) | Not merged. It changes scoring, so the grid must start after it, in a fresh `results/grid/`. |
| Provider access | `NVIDIA_API_KEY` and `skillopt` needed on the machine that runs the grid. |
| Call allowance | The pilot allowance was 350 calls in total; 303 are used. It does not fund the grid. The team must approve a new cumulative `--call-limit` (it counts every row in `results/cost.csv`). |

## Run and resume

```sh
python3 scripts/validate_attempts.py attempts/records.jsonl pools/grid/C0.jsonl pools/grid/C1_50.jsonl pools/grid/C3.jsonl
python3 scripts/run_grid.py --pool-dir pools/grid --spec config/grid.json --check
python3 scripts/run_grid.py --pool-dir pools/grid --spec config/grid.json --call-limit <approved cumulative limit>
```

Re-running the last command resumes: completed runs are skipped, a partial run is left in place unless `--retry-partial` is given, and the runner stops at the first failed run or before a run whose estimate would pass the limit. Grid usage is written to `results/cost.csv` as `update:grid:<run_id>:<attempt>` with label `grid:<run_id>`, so it never mixes with the pilot rows that share run IDs.

## Task 23 deliverable

```sh
python3 scripts/run_grid.py --pool-dir pools/grid --spec config/grid.json --export
```

- `results/runs.csv`: one row per completed run (run_id, seed, pool, selector, gate results, test_evaluated, feedback tokens, calls). Every row carries `grid_status`, e.g. `partial: 12 of 45 runs` or `complete: 45 of 45 runs`.
- `results/grid/report/grid_status.json`: expected, completed and missing run IDs.
- `results/grid/report/grid_runs.csv`, `val_per_task.csv`, and `test_per_task.csv` only when every run is complete and valid (test scores stay sealed until then).

Export is refused if any completed run is invalid or inconsistent. Run folders, the evaluation cache and `results/grid/sealed/` stay gitignored; the files above are tracked so they can be shared.

## Task 24 deliverable

```sh
python3 scripts/cost_report.py --call-limit <approved cumulative limit>
python3 scripts/cost_report.py --price-input <USD/1M> --price-output <USD/1M> --cap-usd <USD>
```

Writes `results/cost_report/`: `cost_summary.json` and `cost_summary.md` (calls and tokens by phase, by scope: collection, pilot updates, grid updates, and overall, with failed or partial events counted), `budget_burn.svg` (cumulative tokens, or USD when pricing is given) and `calls_burn.svg` (cumulative calls with the allowance line). USD appears only with actual pricing. The report exits 1 if an event ID repeats, if a completed grid run's ledger calls differ from its `run.json`, or if chart totals differ from the summary.

`results/pilot/report/` stays the historical pilot report: `scripts/pilot_report.py` now leaves out grid rows, and regenerating it reproduces the committed `cost_summary.json` and `budget_burn.svg` byte for byte.
