# Grid results (task 23)

`runs.csv` holds the 45 grid runs (complete: 45 of 45 runs): C0, C1_50 and wrong_values C3 x five selectors x seeds 0, 1, 2, as specified in `config/grid.json`. It is built by `scripts/final_report.py` from the validated OpenRouter export and adds `provider`, per-run test totals (`parent_test`, `child_test`, tasks solved out of 30) and `grid_status`.

Exports it is built from (`results/grid_openrouter/report/`):

- [`grid_runs.csv`](grid_openrouter/report/grid_runs.csv): one row per run, validation gate and calls
- [`val_per_task.csv`](grid_openrouter/report/val_per_task.csv): parent and child result on each of the 30 validation tasks
- [`test_per_task.csv`](grid_openrouter/report/test_per_task.csv): parent and child result on each of the 30 test tasks, for runs whose edit passed the gate

Checks applied when it is written: 45 unique pool/selector/seed combinations equal to the spec; run IDs match pool, selector and seed; validation totals equal the per-task sums; each evaluated run has 30 test rows; test scores exist only for accepted edits; per-run calls equal `results/cost_openrouter.csv`.

45 of 45 edits passed the validation gate and 45 were scored on test. Usage for the whole project is in [`cost_report/usage_summary.md`](cost_report/usage_summary.md).
