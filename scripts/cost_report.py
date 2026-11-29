"""Final cost summary (task #24): calls and tokens by phase and scope from results/cost.csv, plus burn charts.

Every ledger row counts once, including failed, partial and retried runs. Grid usage is
cross-checked against each completed grid run's own usage log. USD is reported only when
pricing is given.

Examples:
  python3 scripts/cost_report.py
  python3 scripts/cost_report.py --call-limit 350
  python3 scripts/cost_report.py --price-input 0.30 --price-output 2.50 --cap-usd 50
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from skillshift.grid import is_grid_event  # noqa: E402
from skillshift.usage import Ledger, Pricing, cumulative_chart_svg, summarize  # noqa: E402

SCOPES = {"collection": "attempt collection", "pilot_update": "pilot updates", "grid_update": "grid updates"}
COLORS = {"collection": "#27ae60", "pilot_update": "#2c6fbb", "grid_update": "#e67e22"}
METRICS = ("api_calls", "input_tokens", "output_tokens", "total_tokens")


def scope(row: dict) -> str:
    if is_grid_event(row):
        return "grid_update"
    return "collection" if row["phase"] == "collection" else "pilot_update"


def ledger_problems(rows: list[dict]) -> list[str]:
    counts = Counter(r["event_id"] for r in rows)
    return [f"event {e} appears {n} times in cost.csv" for e, n in sorted(counts.items()) if n > 1]


def grid_run_problems(rows: list[dict], grid_out: Path) -> tuple[list[str], int]:
    """Each completed grid run needs exactly one completed ledger row whose calls match its run.json."""
    problems, checked = [], 0
    by_label: dict[str, list[dict]] = {}
    for r in rows:
        if is_grid_event(r):
            by_label.setdefault(r["label"].removeprefix("grid:"), []).append(r)
    run_dirs = sorted((grid_out / "runs").glob("*/run.json")) if (grid_out / "runs").is_dir() else []
    for path in run_dirs:
        run_id = path.parent.name
        log = json.loads(path.read_text(encoding="utf-8"))
        completed = [r for r in by_label.get(run_id, []) if r["status"] == "completed"]
        if len(completed) != 1:
            problems.append(f"{run_id}: {len(completed)} completed ledger rows, expected 1")
            continue
        logged = log.get("api_usage", {}).get("_total", {}).get("calls")
        if logged is not None and int(completed[0]["api_calls"] or 0) != int(logged):
            problems.append(f"{run_id}: ledger has {completed[0]['api_calls']} calls, run.json has {logged}")
        checked += 1
    finished = {p.parent.name for p in run_dirs}
    for run_id, entries in sorted(by_label.items()):
        if any(r["status"] == "completed" for r in entries) and run_id not in finished:
            problems.append(f"{run_id}: completed in cost.csv but no run.json under {grid_out / 'runs'}")
    return problems, checked


def block(rows: list[dict], pricing: Pricing) -> dict:
    out = summarize(rows, pricing)["overall"]
    out.setdefault("events", 0)
    for key in (*METRICS, "infra_failures"):
        out.setdefault(key, 0)
    out["events_by_status"] = dict(sorted(Counter(r["status"] for r in rows).items()))
    return out


def markdown(summary: dict) -> str:
    def money(b):
        return "" if b.get("cost_usd") is None else f"{b['cost_usd']:.4f}"

    title = "Final cost summary" if summary["final"] else "Cost summary (interim, not final)"
    lines = [f"# {title}", "", f"Ledger: `{summary['ledger']}` ({summary['overall']['events']} events).",
             f"Grid (`{summary['grid_out']}`): {summary['grid_status']}.", ""]
    if summary["call_allowance"]:
        lines += [f"Call allowance: {summary['overall']['api_calls']} of {summary['call_allowance']} used, "
                  f"{summary['call_allowance_remaining']} remaining.", ""]
    lines += [
             "| scope | events | failed or partial | api_calls | input_tokens | output_tokens | total_tokens | cost_usd |",
             "|---|---|---|---|---|---|---|---|"]
    entries = [(f"phase: {k}", v) for k, v in summary["by_phase"].items()]
    entries += [(SCOPES[k], v) for k, v in summary["by_scope"].items()]
    entries += [("pilot total (collection + pilot updates)", summary["pilot_total"]),
                ("incremental grid usage", summary["grid_incremental"]),
                ("cumulative overall", summary["overall"])]
    for name, b in entries:
        bad = sum(n for s, n in b["events_by_status"].items() if s != "completed")
        lines.append(f"| {name} | {b['events']} | {bad} | {b['api_calls']} | {b['input_tokens']} | "
                     f"{b['output_tokens']} | {b['total_tokens']} | {money(b)} |")
    lines += ["", *[f"- {n}" for n in summary["notes"]], ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cost-csv", type=Path, default=ROOT / "results" / "cost.csv")
    parser.add_argument("--grid-out", type=Path, default=ROOT / "results" / "grid_embedded_wrong_values",
                        help="grid output folder, used to cross-check grid ledger rows against run logs")
    parser.add_argument("--report-dir", type=Path, default=ROOT / "results" / "cost_report")
    parser.add_argument("--call-limit", type=int, default=None, help="approved cumulative API call allowance")
    parser.add_argument("--price-input", type=float, default=None, help="actual USD per 1M input tokens")
    parser.add_argument("--price-output", type=float, default=None, help="actual USD per 1M output tokens")
    parser.add_argument("--cap-usd", type=float, default=None, help="approved API budget cap in USD")
    args = parser.parse_args(argv)

    pricing = Pricing(args.price_input, args.price_output, args.cap_usd)
    rows = Ledger(args.cost_csv).rows()
    problems = ledger_problems(rows)
    grid_problems, grid_runs_checked = grid_run_problems(rows, args.grid_out)
    problems += grid_problems

    by_phase = {p: block([r for r in rows if r["phase"] == p], pricing) for p in ("collection", "update")}
    by_scope = {s: block([r for r in rows if scope(r) == s], pricing) for s in SCOPES}
    overall = block(rows, pricing)
    pilot_total = block([r for r in rows if not is_grid_event(r)], pricing)
    for key in METRICS:
        if sum(b[key] for b in by_scope.values()) != overall[key] or sum(b[key] for b in by_phase.values()) != overall[key]:
            problems.append(f"{key}: scope or phase totals do not add up to the overall total")

    notes = [
        "Every cost.csv row is counted once, including failed, partial and retried runs.",
        "Provider usage counts only calls that returned a response; requests that failed after all retries "
        "are not reported by the tracker and appear as infra_failures on collection rows.",
        "Pilot rows are unchanged; results/pilot/report/ still covers pilot-era usage only.",
        f"Grid runs cross-checked against run.json usage: {grid_runs_checked}.",
    ]
    if not pricing.known:
        notes.append("Pricing not set: cost in USD is not reported.")
    if args.call_limit is None:
        notes.append("Approved cumulative call allowance not given.")
    ledger_path = args.cost_csv.resolve()
    shown = ledger_path.relative_to(ROOT) if ledger_path.is_relative_to(ROOT) else ledger_path
    status_path = args.grid_out / "report" / "grid_status.json"
    grid_status = (json.loads(status_path.read_text(encoding="utf-8"))["grid_status"] if status_path.is_file()
                   else "no grid export yet")
    final = grid_status.startswith("complete")
    summary = {"ledger": str(shown), "grid_out": str(args.grid_out.relative_to(ROOT) if args.grid_out.resolve().is_relative_to(ROOT) else args.grid_out),
               "grid_status": grid_status, "final": final, "overall": overall, "by_phase": by_phase, "by_scope": by_scope,
               "pilot_total": pilot_total, "grid_incremental": by_scope["grid_update"],
               "call_allowance": args.call_limit,
               "call_allowance_remaining": (args.call_limit - overall["api_calls"]) if args.call_limit else None,
               "call_allowance_used_fraction": (round(overall["api_calls"] / args.call_limit, 4)
                                                if args.call_limit else None),
               "pricing": {"input_per_mtok": pricing.input_per_mtok, "output_per_mtok": pricing.output_per_mtok,
                           "cap_usd": pricing.cap_usd},
               "problems": problems, "notes": notes}

    legend = [(SCOPES[s], COLORS[s]) for s in SCOPES]
    color_of = lambda r: COLORS[scope(r)]  # noqa: E731
    x_label = "Ledger events in order (collection batches, update runs, including failed and retried)"
    if pricing.known:
        values = [pricing.cost(int(r["input_tokens"] or 0), int(r["output_tokens"] or 0)) for r in rows]
        usage_chart = cumulative_chart_svg(rows, values, title="SkillShift cumulative API cost", y_label="USD",
                                           x_label=x_label, color_of=color_of, legend=legend, limit=pricing.cap_usd,
                                           limit_label=f"cap ${pricing.cap_usd:,.2f}" if pricing.cap_usd else "",
                                           fmt=lambda v: f"${v:,.2f}")
        chart_total = round(sum(values), 6)
        expected_total = round(pricing.cost(overall["input_tokens"], overall["output_tokens"]), 6)
    else:
        values = [int(r["total_tokens"] or 0) for r in rows]
        usage_chart = cumulative_chart_svg(rows, values, title="SkillShift cumulative API tokens (pricing not set)",
                                           y_label="Total tokens", x_label=x_label, color_of=color_of, legend=legend)
        chart_total, expected_total = sum(values), overall["total_tokens"]
    call_values = [int(r["api_calls"] or 0) for r in rows]
    calls_chart = cumulative_chart_svg(rows, call_values, title="SkillShift cumulative API calls", y_label="API calls",
                                       x_label=x_label, color_of=color_of, legend=legend, limit=args.call_limit,
                                       limit_label=f"allowance {args.call_limit}" if args.call_limit else "")
    if chart_total != expected_total or sum(call_values) != overall["api_calls"]:
        problems.append("chart totals do not match the summary totals")
    summary["chart_totals"] = {"usage": chart_total, "api_calls": sum(call_values)}

    args.report_dir.mkdir(parents=True, exist_ok=True)
    (args.report_dir / "cost_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (args.report_dir / "cost_summary.md").write_text(markdown(summary), encoding="utf-8")
    (args.report_dir / "budget_burn.svg").write_text(usage_chart, encoding="utf-8")
    (args.report_dir / "calls_burn.svg").write_text(calls_chart, encoding="utf-8")
    print(json.dumps({"report_dir": str(args.report_dir), "overall": {k: overall[k] for k in METRICS},
                      "by_scope": {k: v["api_calls"] for k, v in by_scope.items()}, "problems": problems}, indent=2))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
