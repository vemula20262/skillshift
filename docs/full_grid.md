# Full grid (task 23) and final cost report (task 24)

The design and inputs are in `docs/GRID_HANDOFF.md` (main `654a8b5`): C0, C1_50 and the wrong_values C3 x five selectors x seeds 0, 1, 2 = 45 runs, embedded pools, both semantic thresholds at 0.89 via `config/grid.runtime.yaml`, and an approved allowance of 4,000 cumulative recorded calls (including the 303 pilot calls already in `results/cost.csv`). Pilot runs in `results/pilot/` were validation-only and do not count as grid runs.

## Prerequisites on the execution machine

| Check | Command or location |
|---|---|
| Pools and records validate | `python3 scripts/validate_attempts.py attempts/records.jsonl pools/grid/C0.jsonl pools/grid/C1_50.jsonl pools/grid/C3.jsonl` |
| Pools, selectors and saved runs | `python3 scripts/run_grid.py "${GRID_ARGS[@]}" --check` |
| Raw trajectories | every record's `attempts/<trajectory_path>/conversation.json` (for example `attempts/raw/dev_original/predictions/142-19/`) |
| Workbooks | `data/raw/spreadsheetbench_verified_400/spreadsheet/<task_id>/` with `*_init.xlsx` and `*_golden.xlsx` for the 30 validation and 30 test tasks |
| SkillOpt | `pip install -r requirements.txt` (pinned commit, reports version 0.2.0) |
| Provider key | `NVIDIA_API_KEY` set in the shell; never written to files or logs |

The runner's own upper estimate for all 45 runs is 3,120 calls (68 per run with cached parent scores, 128 for the first run, which also scores the parent on validation and test). With 303 already recorded, that fits the 4,000 limit, but failed runs that are retried add to the total.

## Run and resume

```sh
GRID_ARGS=(--pool-dir pools/grid --records attempts/records.jsonl --config config/grid.runtime.yaml --spec config/grid.json --out results/grid_embedded_wrong_values)
python3 scripts/run_grid.py "${GRID_ARGS[@]}" --check
python3 scripts/run_grid.py "${GRID_ARGS[@]}" --call-limit 4000
```

Re-running the last command resumes with the same ledger and limit: completed runs are skipped, a partial run is left in place unless `--retry-partial` is given, and the runner stops at the first failed run or before a run whose estimate would pass the limit. Before retrying a stopped run, read the `note` of its last `cost.csv` row and the files in its run folder. Grid usage is written to `results/cost.csv` as `update:grid:<run_id>:<attempt>` with label `grid:<run_id>`, so failed and partial attempts stay counted once and never mix with pilot rows that share run IDs.

## Task 23 deliverable

```sh
python3 scripts/run_grid.py "${GRID_ARGS[@]}" --export
```

- `results/runs.csv`: the validated `grid_runs.csv` rows (run_id, seed, pool, selector, gate results, test_evaluated, feedback tokens, calls) plus `grid_status`, e.g. `partial: 12 of 45 runs` or `complete: 45 of 45 runs`.
- `results/grid_embedded_wrong_values/report/`: `grid_runs.csv`, `grid_status.json`, `val_per_task.csv`, and `test_per_task.csv` only when every run is complete and valid (test scores stay sealed until then).

Export is refused if any completed run is invalid or inconsistent. Run folders, the evaluation cache and sealed scores stay gitignored; the report files and `results/runs.csv` are tracked so they can be shared.

## Task 24 deliverable

```sh
python3 scripts/cost_report.py --call-limit 4000
```

Writes `results/cost_report/`: `cost_summary.json` and `cost_summary.md` (calls and tokens by phase and scope, pilot total, incremental grid usage, cumulative overall, failed or partial events, allowance used and remaining), `budget_burn.svg` (cumulative tokens, or USD with `--price-input`, `--price-output` and `--cap-usd`) and `calls_burn.svg` (cumulative calls with the 4,000 allowance line). The summary is titled "Final" only when the grid export reports `complete: 45 of 45 runs`; otherwise it is marked interim. It exits 1 if an event ID repeats, if a completed grid run's ledger calls differ from its `run.json`, or if chart totals differ from the summary.

`results/pilot/report/` stays the historical pilot report: `scripts/pilot_report.py` leaves out grid rows, and regenerating it reproduces the committed `cost_summary.json` and `budget_burn.svg` byte for byte.
