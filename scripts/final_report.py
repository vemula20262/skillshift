"""Write the final grid results table (task 23) and cumulative usage summary (task 24).

Reads only committed files and makes no API calls:
  results/grid_openrouter/report/   validated OpenRouter grid export (45 runs)
  results/cost.csv                  NVIDIA collection and pilot ledger
  results/cost_nvidia_grid.csv      NVIDIA grid attempts (stopped at 7 of 45 runs)
  results/cost_openrouter.csv       OpenRouter grid ledger

Ledger events are keyed by (provider, event_id): the pilot and both grids reuse run IDs.

Example:
  python3 scripts/final_report.py --nvidia-source ../skillshift/results/cost.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from skillshift.usage import COLUMNS  # noqa: E402

GRID_PREFIX = "update:grid:"
TOKEN_FIELDS = ("api_calls", "input_tokens", "output_tokens", "total_tokens")
SCOPES = (  # (provider, scope) in chronological order of use
    ("nvidia", "collection"),
    ("nvidia", "pilot"),
    ("nvidia", "grid"),
    ("openrouter", "grid"),
)
# The NVIDIA grid's overlapping runner reused event ID update:grid:C1_50__exact_dedup__seed0:2,
# so the ledger skipped its usage. Bounds come from its log
# (results/grid_embedded_wrong_values/logs/02b_concurrent_resume_2workers.log on varshini/grid-execution):
# 3 analyst calls, 30 validation and 21 test responses, and 0-2 merge calls (merge calls are not logged).
UNRECORDED_GAP = {
    "provider": "nvidia",
    "scope": "grid",
    "event": "update:grid:C1_50__exact_dedup__seed0 (overlapping runner, second attempt)",
    "api_calls_min": 54,
    "api_calls_max": 56,
    "tokens": None,
    "basis": "log-derived: 3 analyst + 30 val + 21 test responses + 0-2 merge calls; tokens not logged",
}


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def load_events(pilot_csv: Path, nvidia_grid_csv: Path, openrouter_csv: Path) -> list[dict]:
    events = []
    for path, provider in ((pilot_csv, "nvidia"), (nvidia_grid_csv, "nvidia"), (openrouter_csv, "openrouter")):
        for row in read_csv(path):
            if path == pilot_csv and row["event_id"].startswith(GRID_PREFIX):
                raise ValueError(f"{path} holds grid rows; keep NVIDIA grid rows in {nvidia_grid_csv}")
            if path == nvidia_grid_csv and not row["event_id"].startswith(GRID_PREFIX):
                raise ValueError(f"{path}: {row['event_id']} is not a grid event")
            if path == openrouter_csv and row["phase"] != "update":
                raise ValueError(f"{path}: {row['event_id']} is not an update event")
            scope = "grid" if path != pilot_csv else ("collection" if row["phase"] == "collection" else "pilot")
            events.append({**row, "provider": provider, "scope": scope, "source": path.name,
                           **{k: int(row[k] or 0) for k in TOKEN_FIELDS}})
    dup = [k for k, n in Counter((e["provider"], e["event_id"]) for e in events).items() if n > 1]
    if dup:
        raise ValueError(f"repeated (provider, event_id): {dup}")
    return sorted(events, key=lambda e: (e["timestamp_utc"], e["provider"], e["event_id"]))


def check_nvidia_source(source: Path, pilot_csv: Path, nvidia_grid_csv: Path) -> dict:
    """The final NVIDIA ledger must be exactly the pilot rows followed by the NVIDIA grid rows."""
    rows = read_csv(source)
    if rows != read_csv(pilot_csv) + read_csv(nvidia_grid_csv):
        raise ValueError(f"{source} differs from {pilot_csv.name} + {nvidia_grid_csv.name}")
    return {"rows": len(rows), "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}


def totals(events: list[dict]) -> dict:
    out = {k: sum(e[k] for e in events) for k in TOKEN_FIELDS}
    out["events"] = len(events)
    out["failed_or_partial_events"] = sum(e["status"] != "completed" for e in events)
    out["infra_failures"] = sum(int(e.get("infra_failures") or 0) for e in events)
    return out


def build_runs(report_dir: Path, spec: dict) -> tuple[list[dict], str]:
    """grid_runs.csv rows plus test totals from test_per_task.csv, after consistency checks."""
    runs = read_csv(report_dir / "grid_runs.csv")
    val = read_csv(report_dir / "val_per_task.csv")
    test = read_csv(report_dir / "test_per_task.csv")
    expected = {(p, s, str(sd)) for p in spec["pools"] for s in spec["selectors"] for sd in spec["seeds"]}
    combos = [(r["pool"], r["selector"], r["seed"]) for r in runs]
    problems = []
    if len(combos) != len(set(combos)) or set(combos) != expected:
        problems.append(f"grid has {len(set(combos))} unique combinations; spec expects {len(expected)}")
    for r in runs:
        if r["run_id"] != f"{r['pool']}__{r['selector']}__seed{r['seed']}":
            problems.append(f"{r['run_id']}: run_id does not match pool/selector/seed")
        v = [x for x in val if x["run_id"] == r["run_id"]]
        if (len(v) != 30 or sum(int(x["parent_solved"]) for x in v) != int(r["parent_val"])
                or sum(int(x["child_solved"]) for x in v) != int(r["child_val"])):
            problems.append(f"{r['run_id']}: val_per_task.csv does not match parent_val/child_val")
        t = [x for x in test if x["run_id"] == r["run_id"]]
        if r["test_evaluated"] == "True" and len(t) != 30:
            problems.append(f"{r['run_id']}: expected 30 test rows, found {len(t)}")
        if r["test_evaluated"] == "True" and r["accepted"] != "True":
            problems.append(f"{r['run_id']}: test evaluated for a rejected edit")
        r["parent_test"] = sum(int(x["parent_solved"]) for x in t) if t else ""
        r["child_test"] = sum(int(x["child_solved"]) for x in t) if t else ""
        r["provider"] = "openrouter"
    if problems:
        raise ValueError("; ".join(problems))
    return runs, f"complete: {len(runs)} of {len(expected)} runs"


def chart_svg(events: list[dict], limit: int, gap_max: int) -> str:
    """Cumulative recorded calls by ledger event, coloured by provider, against the allowance."""
    w, h, ml, mr, mt, mb = 760, 400, 64, 150, 84, 50
    pw, ph = w - ml - mr, h - mt - mb
    n = len(events)
    ymax = 4500
    x = lambda i: ml + pw * i / n  # noqa: E731
    y = lambda v: mt + ph * (1 - v / ymax)  # noqa: E731
    cum = sum(e["api_calls"] for e in events)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        'role="img" aria-labelledby="t d" font-family="system-ui, -apple-system, Segoe UI, sans-serif">',
        "<title id=\"t\">Cumulative recorded API calls against the 4,000-call allowance</title>",
        f'<desc id="d">{cum} recorded calls over {n} ledger events: NVIDIA collection, pilot and partial grid, '
        f'then the OpenRouter grid. {limit - cum} calls remain; an unrecorded NVIDIA attempt of about '
        f'{UNRECORDED_GAP["api_calls_min"]}-{gap_max} calls is shown separately.</desc>',
        "<style>.bg{fill:#fcfcfb}.ink{fill:#0b0b0b}.ink2{fill:#52514e}.grid{stroke:#e4e3df}"
        ".nv{stroke:#2a78d6}.nvf{fill:#2a78d6}.or{stroke:#eb6834}.orf{fill:#eb6834}.lim{stroke:#52514e}"
        "@media (prefers-color-scheme: dark){.bg{fill:#1a1a19}.ink{fill:#f0efec}.ink2{fill:#c3c2b7}"
        ".grid{stroke:#3a3a37}.nv{stroke:#3987e5}.nvf{fill:#3987e5}.or{stroke:#d95926}.orf{fill:#d95926}"
        ".lim{stroke:#c3c2b7}}</style>",
        f'<rect class="bg" width="{w}" height="{h}" rx="8"/>',
        f'<text class="ink" x="{ml}" y="24" font-size="15" font-weight="600">Cumulative recorded API calls</text>',
        f'<text class="ink2" x="{ml}" y="42" font-size="12">{cum:,} of {limit:,} allowance used, '
        f'{limit - cum:,} remaining (before the unrecorded NVIDIA gap)</text>',
    ]
    for v in range(0, ymax + 1, 1000):
        parts.append(f'<line class="grid" x1="{ml}" x2="{ml + pw}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke-width="1"/>')
        parts.append(f'<text class="ink2" x="{ml - 8}" y="{y(v) + 4:.1f}" font-size="11" text-anchor="end">{v:,}</text>')
    parts.append(f'<text class="ink2" x="{ml + pw / 2}" y="{h - 14}" font-size="11" text-anchor="middle">'
                 f'Ledger event (chronological, {n} events)</text>')
    for i in (0, n):
        parts.append(f'<text class="ink2" x="{x(i):.1f}" y="{mt + ph + 16}" font-size="11" text-anchor="middle">{i}</text>')
    # allowance line
    parts.append(f'<line class="lim" x1="{ml}" x2="{ml + pw}" y1="{y(limit):.1f}" y2="{y(limit):.1f}" '
                 'stroke-width="1.5" stroke-dasharray="6 4"/>')
    parts.append(f'<text class="ink2" x="{ml + 6}" y="{y(limit) - 6:.1f}" font-size="11">Allowance {limit:,} calls</text>')
    # step line, one segment per event, coloured by provider; <title> gives a hover tooltip
    run = 0
    for i, e in enumerate(events):
        cls = "nv" if e["provider"] == "nvidia" else "or"
        prev = run
        run += e["api_calls"]
        tip = (f'{e["provider"]} {e["scope"]}: {e["event_id"]} ({e["status"]}), '
               f'{e["api_calls"]} calls, {e["total_tokens"]:,} tokens; cumulative {run:,}')
        parts.append(f'<path class="{cls}" fill="none" stroke-width="2" stroke-linejoin="round" '
                     f'd="M{x(i):.1f},{y(prev):.1f}V{y(run):.1f}H{x(i + 1):.1f}"><title>{tip}</title></path>')
    # unrecorded gap as a hatched band above the final point
    parts.append('<defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" '
                 'patternTransform="rotate(45)"><line class="nv" x1="0" y1="0" x2="0" y2="6" stroke-width="2"/>'
                 '</pattern></defs>')
    parts.append(f'<rect x="{x(n) + 2:.1f}" y="{y(cum + gap_max):.1f}" width="8" height="{y(cum) - y(cum + gap_max):.1f}" '
                 f'fill="url(#hatch)"><title>Unrecorded NVIDIA overlap attempt: about '
                 f'{UNRECORDED_GAP["api_calls_min"]}-{gap_max} calls (log-derived)</title></rect>')
    # direct labels at the end of each provider's span
    for prov, cls, label in (("nvidia", "nvf", "NVIDIA"), ("openrouter", "orf", "OpenRouter")):
        idx = max(i for i, e in enumerate(events) if e["provider"] == prov)
        val = sum(e["api_calls"] for e in events[: idx + 1])
        lx, ly = (x(idx + 1) + 16, y(val) + 4) if prov == "openrouter" else (x(idx + 1) - 6, y(val) - 10)
        anchor = "start" if prov == "openrouter" else "end"
        own = sum(e["api_calls"] for e in events if e["provider"] == prov)
        parts.append(f'<text class="ink" x="{lx:.1f}" y="{ly:.1f}" font-size="11" text-anchor="{anchor}">'
                     f'{label}: {own:,} calls</text>')
    # legend
    ly, lx = 64, ml
    for cls, label, width in (("nv", "NVIDIA (collection, pilot, partial grid)", 250), ("or", "OpenRouter (grid)", 130)):
        parts.append(f'<line class="{cls}" x1="{lx}" x2="{lx + 14}" y1="{ly}" y2="{ly}" stroke-width="2"/>')
        parts.append(f'<text class="ink2" x="{lx + 20}" y="{ly + 4}" font-size="11">{label}</text>')
        lx += width
    parts.append(f'<rect x="{lx}" y="{ly - 5}" width="14" height="10" fill="url(#hatch)"/>')
    parts.append(f'<text class="ink2" x="{lx + 20}" y="{ly + 4}" font-size="11">Unrecorded NVIDIA attempt '
                 f'({UNRECORDED_GAP["api_calls_min"]}-{gap_max})</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def write_runs_md(path: Path, runs: list[dict], status: str) -> None:
    accepted = sum(r["accepted"] == "True" for r in runs)
    tested = sum(r["test_evaluated"] == "True" for r in runs)
    lines = [
        "# Grid results (task 23)",
        "",
        f"`runs.csv` holds the {len(runs)} grid runs ({status}): C0, C1_50 and wrong_values C3 x five selectors "
        "x seeds 0, 1, 2, as specified in `config/grid.json`. It is built by `scripts/final_report.py` from the "
        "validated OpenRouter export and adds `provider`, per-run test totals (`parent_test`, `child_test`, "
        "tasks solved out of 30) and `grid_status`.",
        "",
        "Exports it is built from (`results/grid_openrouter/report/`):",
        "",
        "- [`grid_runs.csv`](grid_openrouter/report/grid_runs.csv): one row per run, validation gate and calls",
        "- [`val_per_task.csv`](grid_openrouter/report/val_per_task.csv): parent and child result on each of the "
        "30 validation tasks",
        "- [`test_per_task.csv`](grid_openrouter/report/test_per_task.csv): parent and child result on each of the "
        "30 test tasks, for runs whose edit passed the gate",
        "",
        "Checks applied when it is written: 45 unique pool/selector/seed combinations equal to the spec; run IDs "
        "match pool, selector and seed; validation totals equal the per-task sums; each evaluated run has 30 test "
        "rows; test scores exist only for accepted edits; per-run calls equal `results/cost_openrouter.csv`.",
        "",
        f"{accepted} of {len(runs)} edits passed the validation gate and {tested} were scored on test. "
        "Usage for the whole project is in [`cost_report/usage_summary.md`](cost_report/usage_summary.md).",
        "",
    ]
    path.write_text("\n".join(lines))


def table(rows: list[dict], cols: tuple[str, ...]) -> str:
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        lines.append("| " + " | ".join(f"{r[c]:,}" if isinstance(r[c], int) else str(r[c]) for c in cols) + " |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pilot-csv", type=Path, default=ROOT / "results" / "cost.csv")
    ap.add_argument("--nvidia-grid-csv", type=Path, default=ROOT / "results" / "cost_nvidia_grid.csv")
    ap.add_argument("--openrouter-csv", type=Path, default=ROOT / "results" / "cost_openrouter.csv")
    ap.add_argument("--nvidia-source", type=Path, default=None,
                    help="final NVIDIA cost.csv to verify against the pilot and NVIDIA grid ledgers")
    ap.add_argument("--report-dir", type=Path, default=ROOT / "results" / "grid_openrouter" / "report")
    ap.add_argument("--spec", type=Path, default=ROOT / "config" / "grid.json")
    ap.add_argument("--call-limit", type=int, default=4000)
    ap.add_argument("--runs-out", type=Path, default=ROOT / "results" / "runs.csv")
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "cost_report")
    args = ap.parse_args(argv)

    runs, status = build_runs(args.report_dir, json.loads(args.spec.read_text()))
    cols = list(runs[0].keys() - {"grid_status"})
    order = ["run_id", "seed", "pool", "selector", "provider", "edited", "parent_val", "child_val", "accepted",
             "test_evaluated", "parent_test", "child_test", "feedback_tokens", "api_calls"]
    cols = order + [c for c in cols if c not in order] + ["grid_status"]
    args.runs_out.parent.mkdir(parents=True, exist_ok=True)
    with args.runs_out.open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        wr.writeheader()
        wr.writerows({**r, "grid_status": status} for r in runs)

    events = load_events(args.pilot_csv, args.nvidia_grid_csv, args.openrouter_csv)
    source = check_nvidia_source(args.nvidia_source, args.pilot_csv, args.nvidia_grid_csv) if args.nvidia_source else None
    by_scope = [{"provider": p, "scope": s, **totals([e for e in events if (e["provider"], e["scope"]) == (p, s)])}
                for p, s in SCOPES]
    by_provider = [{"provider": p, **totals([e for e in events if e["provider"] == p])} for p in ("nvidia", "openrouter")]
    overall = totals(events)
    grid_calls = sum(int(r["api_calls"]) for r in runs)
    or_calls = next(r for r in by_scope if r["provider"] == "openrouter")["api_calls"]
    if grid_calls != or_calls:
        raise ValueError(f"grid_runs.csv api_calls ({grid_calls}) != OpenRouter ledger ({or_calls})")
    used, gap_lo, gap_hi = overall["api_calls"], UNRECORDED_GAP["api_calls_min"], UNRECORDED_GAP["api_calls_max"]
    nvidia_grid = [e for e in events if (e["provider"], e["scope"]) == ("nvidia", "grid")]
    summary = {
        "status": "final",
        "grid_status": status,
        "grid_source": "results/grid_openrouter/report/ (OpenRouter, z-ai/glm-5.3-flash:nitro)",
        "ledgers": {"nvidia_collection_and_pilot": "results/cost.csv",
                    "nvidia_grid": "results/cost_nvidia_grid.csv",
                    "openrouter_grid": "results/cost_openrouter.csv"},
        "nvidia_source_check": source,
        "event_key": "(provider, event_id)",
        "by_provider_and_scope": by_scope,
        "by_provider": by_provider,
        "overall_recorded": overall,
        "nvidia_grid_attempts": [{k: e[k] for k in ("event_id", "status", "api_calls", "total_tokens", "note")}
                                 for e in nvidia_grid],
        "unrecorded_usage": [UNRECORDED_GAP],
        "allowance": {"call_limit": args.call_limit, "recorded_calls": used,
                      "remaining_recorded": args.call_limit - used,
                      "remaining_including_gap": [args.call_limit - used - gap_hi, args.call_limit - used - gap_lo]},
        "usd": None,
        "usd_note": "Not reported: no billing or pricing data is recorded for either provider.",
    }
    if summary["allowance"]["remaining_including_gap"][0] < 0:
        raise ValueError("allowance exceeded once the unrecorded gap is included")

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "usage_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (args.out / "budget_burn.svg").write_text(chart_svg(events, args.call_limit, gap_hi))
    md = [
        "# Final usage summary",
        "",
        f"Grid: {status} (OpenRouter export in `results/grid_openrouter/report/`; table in `results/runs.csv`).",
        "Ledgers: `results/cost.csv` (NVIDIA collection and pilot), `results/cost_nvidia_grid.csv` "
        "(NVIDIA grid, stopped with 7 of 45 runs recorded), `results/cost_openrouter.csv` (OpenRouter grid). "
        "Events are keyed by provider and event ID, because the pilot and both grids reuse run IDs.",
        "",
        f"**Allowance: {used:,} of {args.call_limit:,} recorded calls used, {args.call_limit - used:,} remaining.** "
        f"Including the unrecorded NVIDIA attempt below, about {used + gap_lo:,}-{used + gap_hi:,} calls were made, "
        f"leaving {args.call_limit - used - gap_hi}-{args.call_limit - used - gap_lo}.",
        "",
        "## By provider and phase",
        "",
        table(by_scope, ("provider", "scope", "events", "failed_or_partial_events", "api_calls",
                         "input_tokens", "output_tokens", "total_tokens")),
        "## By provider",
        "",
        table(by_provider, ("provider", "events", "failed_or_partial_events", "api_calls",
                            "input_tokens", "output_tokens", "total_tokens")),
        f"Total recorded: {overall['events']} events, {used:,} calls, {overall['total_tokens']:,} tokens "
        f"({overall['input_tokens']:,} input, {overall['output_tokens']:,} output).",
        "",
        "## NVIDIA grid attempts",
        "",
        "The NVIDIA grid (`results/grid_embedded_wrong_values` on `varshini/grid-execution`) stopped on HTTP 429 "
        "responses with 7 of 45 runs recorded, 6 of them valid "
        "and was replaced by the OpenRouter grid. Its usage counts toward the allowance; its runs are not part "
        "of `results/runs.csv`.",
        "",
        table([{**a, "note": (a["note"] or "")[:90]} for a in summary["nvidia_grid_attempts"]],
              ("event_id", "status", "api_calls", "total_tokens", "note")),
        "## Known gap",
        "",
        f"Two NVIDIA runners overlapped from 23:51 to 00:08 UTC on 29 Nov. The second runner's failed attempt at "
        f"`C1_50__exact_dedup__seed0` reused event ID `:2`, so the ledger skipped it. Its log shows "
        f"3 analyst calls, 30 validation and 21 test responses; merge calls are not logged (0-2 in other runs). "
        f"Estimated {gap_lo}-{gap_hi} calls, tokens unknown. It is not added to the recorded totals. "
        "The earlier interrupted attempt (`:1`, KeyboardInterrupt during selection) made no calls and is recorded with 0.",
        "",
        "## Notes",
        "",
        "- Every ledger row is counted once, including failed and partial attempts.",
        "- Calls are those that returned a response; requests that failed after all retries are not counted "
        f"({overall['infra_failures']} infrastructure failures are noted on collection rows).",
        "- `results/pilot/report/` is the historical pilot report and is unchanged.",
        "- USD is not reported: no billing or pricing data is recorded for either provider.",
        "- Chart: `results/cost_report/budget_burn.svg`.",
        "",
    ]
    (args.out / "usage_summary.md").write_text("\n".join(md))
    write_runs_md(args.runs_out.with_suffix(".md"), runs, status)
    print(json.dumps({"runs": len(runs), "grid_status": status, "recorded_calls": used,
                      "recorded_tokens": overall["total_tokens"], "remaining": args.call_limit - used,
                      "nvidia_source_check": source}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
