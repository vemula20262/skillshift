# SkillShift: Source Balanced Feedback for Reliable Agent Skill Evolution

CSE 572: Data Mining (Fall 2026), Group 5.

An agent that updates its skill from past attempts can treat repeated failures as stronger evidence than they really are. If twenty failed attempts all come from one broken workbook, the optimizer reads that as twenty reasons to change the skill, and the new rule can then hurt many other tasks. We check whether feedback selection should look at where each attempt came from, not only how similar it is to other attempts: repeated failures from one source count once, while the same failure across different tasks still counts as strong evidence.

We add feedback selection before SkillOpt's reflection step and compare five methods on 120 SpreadsheetBench Verified tasks: unfiltered feedback, exact deduplication, semantic deduplication, source balancing alone, and our method, which groups records by source family and failure behavior. Everything else (executor, optimizer, starting skill, prompt and token budget) stays the same across methods.

## Repository layout

| Path | Contents |
|---|---|
| `skillshift/` | Attempt records, selectors, weighted sampling, the update pipeline, the validation gate and the grid runner |
| `scripts/` | Command-line entry points for each step below |
| `tests/` | Offline tests. None of them call a model |
| `config/` | Runtime settings, pool recipes and the grid definition |
| `datasets/120/`, `datasets/400/` | Task manifests, splits and source families for the two dataset versions |
| `data/` | Workbook similarity screening used to review source families |
| `attempts/` | The 60 development attempt records with summaries and embeddings |
| `pools/grid/` | The C0, C1_50 and C3 feedback pools with manifests and checksums |
| `artifacts/` | Selector calibration and per-pool selector comparisons |
| `results/` | Pilot report, grid results, API usage ledgers and analysis tables |
| `docs/` | Details on data and pools, selectors, and experiments |

## Setup

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` pins SkillOpt to the commit the pipeline was tested against. `requirements-embeddings.txt` is only needed to recompute embeddings. The workbooks are not in the repository. `python3 scripts/prepare_data.py` downloads the pinned SpreadsheetBench archive (see `datasets/120/README.md`).

Models are called through an OpenAI-compatible endpoint. Each config names the environment variable that holds the API key in `model.api_key_env`. Keys are never stored in the repository.

Run the tests with:

```sh
python3 -m unittest discover -s tests
```

## Reproducing the experiment

1. Prepare the 120-task dataset and workbooks (`datasets/120/README.md`).
2. Collect one original attempt per development task and build the attempt records (`docs/experiments.md`).
3. Embed the records and calibrate the semantic threshold (`docs/selectors.md`).
4. Build the feedback pools (`docs/data_and_pools.md`).
5. Run the 45-run grid and export the results tables (`docs/experiments.md`).
6. Summarize API usage and compare the selectors (`docs/experiments.md`).
7. Draw the report figures: `python3 scripts/make_figures.py`

The outputs of steps 1 to 4 are committed (task manifests, attempt records, embeddings, calibration and pools), so the grid can be run from step 5 once the workbooks and the raw trajectories in `attempts/raw/` are in place.

## Results

All 45 grid runs completed. The starting skill solves 14 of 30 test tasks. Mean test tasks solved after one update, over three seeds:

| Pool | Unfiltered | Exact dedup | Semantic dedup | Source balanced | Source behavior |
|---|---:|---:|---:|---:|---:|
| C0 | 20.3 | 20.7 | 19.7 | 18.7 | 21.3 |
| C1_50 | 20.7 | 21.7 | 17.7 | 20.7 | 19.7 |
| C3 | 19.3 | 21.3 | 19.7 | 23.0 | 20.3 |

Every edit passed the validation gate, and none scored below the starting skill on test. Averaged over the three pools, the difference from unfiltered is +1.1 tasks for exact dedup, -1.1 for semantic dedup, +0.7 for source balanced and +0.3 for source behavior, and every 95% bootstrap interval includes zero. On C0 and C3, unfiltered and source balanced sampled exactly the same feedback in every seed and still ended up 0 to 6 test tasks apart, so differences of a few tasks are within run-to-run noise. Semantic dedup keeps only 5 records and fills about 9k of the 24k feedback tokens, which gives it about twice the gain per feedback token of the other methods.

Per-run and per-task results are in `results/grid_openrouter/report/`. The selector comparison, the identical-feedback runs and the API usage summary are in `results/analysis/`. The whole project used 3,273 API calls.

## Team

Vemula Thushar Reddy, Charith Kutikuppala, Venkata Pradeep Reddy Venuthurla, Varshini Akula, Thanishka Bolisetty.
