# Grid execution handoff (tasks 23 and 24)

This document is for whoever continues the 45-run evaluation grid. It covers what has run so far, the known problems, what to copy from the current machine, and how to resume without breaking the results or the call allowance.

Status at handoff: **interim, not final.** 7 of 45 runs have run.json files, and 6 of them are trustworthy. 835 recorded calls of the 4,000 cumulative allowance have been used. The runner is stopped.

## 1. The experiment

The design is fixed by `docs/GRID_HANDOFF.md` (main `654a8b5`):

- Pools: `C0`, `C1_50`, `C3` (embedded wrong_values C3) in `pools/grid/`.
- Selectors: `unfiltered`, `exact_dedup`, `semantic_dedup`, `source_balanced`, `source_behavior`. Both semantic thresholds are calibrated at 0.89.
- Seeds: 0, 1, 2. That gives 3 × 5 × 3 = 45 runs, ordered by seed.
- Runtime config: `config/grid.runtime.yaml`. Do not use `config/config.yaml`.
- Output directory: `results/grid_embedded_wrong_values/`.
- Cost ledger: `results/cost.csv`. It is shared with the pilot and must never be reset.
- Allowance: 4,000 cumulative recorded API calls, including all earlier usage.

Each run selects feedback from its pool, asks the optimizer model for a skill edit, and scores the edited ("child") skill on 30 validation tasks. If the child beats the parent by at least 1 task (the gate), the run also scores the child and parent on 30 test tasks. Test scores are written to `sealed/` and stay hidden until all 45 runs are complete and valid.

## 2. Where it stands

Branch `varshini/grid-execution`, commit `f014419`.

| Run | Parent val solved | Child val solved | Gate | Calls | Status |
|---|---|---|---|---|---|
| C0__unfiltered__seed0 | 13 | 19 | accepted | 126 | valid (first run, scored the parent on val and test) |
| C0__exact_dedup__seed0 | 13 | 19 | accepted | 66 | valid |
| C0__semantic_dedup__seed0 | 13 | 21 | accepted | 63 | valid |
| C0__source_balanced__seed0 | 13 | 20 | accepted | 66 | valid |
| C0__source_behavior__seed0 | 13 | 18 | accepted | 65 | valid |
| C1_50__unfiltered__seed0 | 13 | 17 | accepted | 65 | valid |
| C1_50__exact_dedup__seed0 | 13 | 18 | accepted | 64 | **needs rerun** (see 3.1) |
| C1_50__semantic_dedup__seed0 | – | – | – | 17 + 0 | two failed attempts (HTTP 429) |
| remaining 37 | – | – | – | – | not started |

These are validation results only, from an incomplete grid. Do not treat them as findings.

Ledger at handoff: 835 calls, 40 pilot-era events (303 calls) and 10 grid events (532 calls, including one 0-call interrupted attempt). Every completed run so far has passed the gate, so each one needed a test batch.

## 3. Known problems

### 3.1 Two runners overlapped (23:51 to 00:08 UTC, 29 Nov)

Two grid runners were started on the same output directory at about the same time. This caused two problems:

1. **`C1_50__exact_dedup__seed0` is unreliable.** Both runners wrote into its folder. Its `child_skill.md` no longer matches the `child_skill_sha256` in its `run.json`. `--check` still reports it as complete, because it does not compare those two. Rerun it (step 6.2).
2. **The ledger undercounts.** The second runner's failed attempt at that run used the same event ID (`update:grid:C1_50__exact_dedup__seed0:2`), and the ledger skips duplicate IDs, so its usage was not written. That attempt covered selection, an edit, a validation batch and most of a test batch, roughly 50–60 calls. The exact count is not available. Keep at least 100 calls of headroom below 4,000 to cover it.

The overlap also probably caused the HTTP 429 rate-limit errors that followed. The two logs from that period are in `results/grid_embedded_wrong_values/logs/` (`02_resume_4workers.log` and `02b_concurrent_resume_2workers.log`).

**Rule: run only one grid runner at a time, on one machine.** The runner has no lock. Before starting, check with `pgrep -fl run_grid.py`.

### 3.2 Provider rate limits (HTTP 429)

The grid stopped because `integrate.api.nvidia.com` returned 429s even at the default 2 workers. Check the NVIDIA account's rate-limit and credit status before resuming. The runner stops by itself on a failed run, records that attempt's usage, and keeps the folder, so a 429 does not corrupt results. It does cost calls.

### 3.3 `--eval-workers 4` trial

The option `--eval-workers N` changes concurrency only for validation and test scoring. It is not part of the config hash or the score cache key, and new runs record it as `execution.eval_workers` in `run.json`.

| Workers | Uncached val tasks per minute | Failures |
|---|---|---|
| 2 (12 batches) | 5.5 mean on val (2.9–7.3 overall) | 0 × 429, 3 task timeouts |
| 4 (1 batch) | 8.9 | 1 task timeout; next batch hit 429s while overlapped with the second runner |

The 4-worker result was confounded by the overlapping runner, so it is unresolved. Use the default (2) unless the provider's limits are known to allow more.

## 4. About "more GPUs"

This grid does not use local GPUs. Every model call goes to the hosted endpoint `https://integrate.api.nvidia.com/v1` (model `z-ai/glm-5.3-flash`). The speed limit is that endpoint's rate limit and the runner's one-at-a-time ordering, not local compute.

- More local GPUs will not speed up the grid as configured.
- Serving the model yourself (for example behind an OpenAI-compatible server) changes `model.base_url` in the config. That changes the config hash and the evaluation cache key. The 7 completed runs would then fail `--check` as "run used a different config", and the cached parent scores would not be found. That would be a different experiment. It needs team approval, a new output directory, and a fresh start of all 45 runs.
- Splitting the grid across several machines is not supported. Runs share one ledger, one evaluation cache and one output directory, and attempt numbers come from the ledger, so parallel runners recreate the problem in 3.1.

Recommended: continue on one machine against the same endpoint.

## 5. Setting up a new machine

### 5.1 Code

```bash
git clone https://github.com/vemula20262/skillshift.git
```

```bash
cd skillshift && git switch varshini/grid-execution
```

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
```

SkillOpt is pinned in `requirements.txt` (commit `eb959c3`, reports version 0.2.0).

### 5.2 Local files not in git

These are needed to resume and must be copied from the current machine into the same paths in the repo:

| Path | Size | Why |
|---|---|---|
| `attempts/raw/` | 2.5 MB | original trajectories that every record's `trajectory_path` points to |
| `data/raw/spreadsheetbench_verified_400/` | 38 MB | workbooks for the 30 validation and 30 test tasks |
| `results/grid_embedded_wrong_values/eval_cache/` | 28 MB | cached parent scores and partial batch results; without it the parent is rescored (about 60 extra calls) |
| `results/grid_embedded_wrong_values/sealed/` | 28 KB | sealed test scores; without them every completed run fails `--check` |
| `results/grid_embedded_wrong_values/runs/*/feedback/` | small | feedback copies used by the completed runs (kept for the record) |

To bundle them from the repo root on the current machine:

```bash
tar czf skillshift_grid_local.tgz attempts/raw data/raw results/grid_embedded_wrong_values/eval_cache results/grid_embedded_wrong_values/sealed results/grid_embedded_wrong_values/runs/*/feedback results/grid_embedded_wrong_values/partial
```

To unpack on the new machine, from the repo root:

```bash
tar xzf skillshift_grid_local.tgz
```

`sealed/` contains test scores. Share the bundle only with the person running the grid, and do not commit `sealed/` or `eval_cache/`.

### 5.3 Credentials

Set `NVIDIA_API_KEY` in the shell that runs the grid. Never write it to a file, a log or a commit. The 4,000-call allowance is cumulative across every key and machine.

## 6. Resuming

From the repo root:

```bash
GRID_ARGS=(--pool-dir pools/grid --records attempts/records.jsonl --config config/grid.runtime.yaml --spec config/grid.json --out results/grid_embedded_wrong_values)
```

### 6.1 Offline checks (no model calls)

```bash
python3 scripts/validate_attempts.py attempts/records.jsonl pools/grid/C0.jsonl pools/grid/C1_50.jsonl pools/grid/C3.jsonl
```

```bash
python3 scripts/run_grid.py "${GRID_ARGS[@]}" --check
```

Expected: no `problems` and no `run_problems`, `completed: 7`, and `api_calls_so_far: 835`. `C1_50__semantic_dedup__seed0` shows as `partial`.

### 6.2 Set the unreliable run aside

This moves the folder and its sealed file aside without deleting anything, so the runner treats the run as missing and reruns it:

```bash
D=results/grid_embedded_wrong_values; S=$(date -u +%Y%m%dT%H%M%SZ); mkdir -p $D/partial/C1_50__exact_dedup__seed0/$S-overlap && mv $D/runs/C1_50__exact_dedup__seed0/* $D/partial/C1_50__exact_dedup__seed0/$S-overlap/ && rmdir $D/runs/C1_50__exact_dedup__seed0 && mv $D/sealed/C1_50__exact_dedup__seed0.json $D/partial/C1_50__exact_dedup__seed0/$S-overlap/sealed.json
```

Run `--check` again. It should now show `completed: 6` and `C1_50__exact_dedup__seed0` as `missing`.

### 6.3 Run

Confirm no other runner is active (`pgrep -fl run_grid.py` prints nothing), then start:

```bash
python3 scripts/run_grid.py "${GRID_ARGS[@]}" --call-limit 4000 --retry-partial
```

- Completed runs are skipped. `--retry-partial` moves partial runs into `partial/` and reruns them.
- The runner stops at the first failed run, or before a run whose estimate would pass 4,000 calls.
- For a long session, run it under `nohup` or `tmux`, and keep its output as a numbered log in `results/grid_embedded_wrong_values/logs/`.

### 6.4 If it stops

1. Read the last rows of `results/cost.csv`, especially the `status` and `note` columns, and the end of the log.
2. On `429` or `no model response`, wait, check the provider account, then rerun the same command. Do not lower or raise `--call-limit`.
3. On any other error, inspect the run folder under `runs/` before retrying.
4. Never delete partial folders or ledger rows. Failed and partial usage stays counted once.

### 6.5 Stopping safely

The runner has no pause command. The safe moment is just after a log line `[grid] <run_id>: completed`, which is printed after that run's ledger row is saved. Send Ctrl-C (SIGINT) then. If the next run has already started, it is recorded as `partial` with its usage, and `--retry-partial` handles it on the next start.

## 7. Budget

| | Calls |
|---|---|
| Allowance | 4,000 |
| Recorded so far | 835 |
| Unrecorded overlap attempt (estimate, 3.1) | about 50–60 |
| Remaining 38 runs (including the rerun) at about 65 each | about 2,470 |
| Projected total | about 3,360–3,370 |

That leaves roughly 600 calls for retries. Runs rejected by the gate skip the test batch and use fewer calls. Wall time at 2 workers is about 14 minutes per run, so roughly 9 hours for 38 runs if the provider allows it.

## 8. Finishing (tasks 23 and 24)

When `--check` reports `completed: 45` with no problems:

1. Confirm the child skill hashes, which `--check` does not do:

   ```bash
   python3 -c "import json,hashlib,pathlib;b=[p.parent.name for p in pathlib.Path('results/grid_embedded_wrong_values/runs').glob('*/run.json') if json.loads(p.read_text())['child_skill_sha256']!=hashlib.sha256((p.parent/'child_skill.md').read_bytes()).hexdigest()];print('mismatched:',b)"
   ```

   Expected output: `mismatched: []`.

2. Export the results table:

   ```bash
   python3 scripts/run_grid.py "${GRID_ARGS[@]}" --export
   ```

   This writes `results/runs.csv`, labelled `complete: 45 of 45 runs`, and `results/grid_embedded_wrong_values/report/`. Test scores are included only now. Check that `results/runs.csv` has 45 unique pool/selector/seed rows.

3. Generate the cost report:

   ```bash
   python3 scripts/cost_report.py --call-limit 4000
   ```

   This writes `results/cost_report/cost_summary.md`, `cost_summary.json`, `budget_burn.svg` and `calls_burn.svg`. The summary is titled final only when the export reports 45 of 45. USD is reported only if `--price-input`, `--price-output` and `--cap-usd` are given with real pricing. In the summary, state the unrecorded overlap usage from 3.1 as a known gap.

4. Leave `results/pilot/report/` unchanged, because it is the historical pilot report.

5. Commit `results/runs.csv`, `results/grid_embedded_wrong_values/report/`, `results/cost_report/`, `results/cost.csv`, the new run folders and the logs. Leave out `sealed/`, `eval_cache/` and `feedback/`.

## 9. Files to know

| Path | Contents |
|---|---|
| `scripts/run_grid.py` | grid runner: `--check`, `--export`, `--call-limit`, `--retry-partial`, `--eval-workers` |
| `skillshift/grid.py` | run states, compatibility checks, estimates, export |
| `skillshift/update.py` | one run: selection, edit, validation gate, sealed test |
| `scripts/cost_report.py` | task 24 cost summary and burn charts |
| `results/cost.csv` | cumulative call ledger (one row per attempt) |
| `results/grid_embedded_wrong_values/runs/` | one folder per completed or in-progress run |
| `results/grid_embedded_wrong_values/partial/` | attempts moved aside, kept for the record |
| `results/grid_embedded_wrong_values/logs/` | runner output, numbered in order |
| `docs/GRID_HANDOFF.md`, `docs/full_grid.md` | design and deliverable definitions |
