"""Offline checks for the final cost report and the pilot report's pilot-only scope."""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from skillshift.usage import Ledger  # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cost_report = load("cost_report")
pilot_report = load("pilot_report")


def usage(calls, prompt, completion):
    return {"s": {"calls": calls, "prompt_tokens": prompt, "completion_tokens": completion,
                  "total_tokens": prompt + completion}}


class CostReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.cost = self.root / "cost.csv"
        ledger = Ledger(self.cost)
        ledger.record("collection:dev_original:a", phase="collection", label="a", status="completed",
                      summary=usage(2, 100, 10))
        ledger.record("update:C0__unfiltered__seed0:1", phase="update", label="C0__unfiltered__seed0",
                      status="completed", summary=usage(30, 1000, 100))
        ledger.record("update:grid:C0__unfiltered__seed0:1", phase="update", label="grid:C0__unfiltered__seed0",
                      status="failed", summary=usage(5, 200, 20))
        ledger.record("update:grid:C0__unfiltered__seed0:2", phase="update", label="grid:C0__unfiltered__seed0",
                      status="completed", summary=usage(40, 2000, 200))
        self.grid_out = self.root / "grid"
        run_dir = self.grid_out / "runs" / "C0__unfiltered__seed0"
        run_dir.mkdir(parents=True)
        (run_dir / "run.json").write_text(json.dumps({"api_usage": {"_total": {"calls": 40}}}))
        self.report = self.root / "report"

    def tearDown(self):
        self.tmp.cleanup()

    def run_report(self, *extra):
        return cost_report.main(["--cost-csv", str(self.cost), "--grid-out", str(self.grid_out),
                                 "--report-dir", str(self.report), *extra])

    def test_scopes_count_every_row_once_including_failed_retries(self):
        self.assertEqual(self.run_report("--call-limit", "100"), 0)
        summary = json.loads((self.report / "cost_summary.json").read_text())
        self.assertEqual(summary["overall"]["api_calls"], 77)
        self.assertEqual({k: v["api_calls"] for k, v in summary["by_scope"].items()},
                         {"collection": 2, "pilot_update": 30, "grid_update": 45})
        self.assertEqual(summary["by_scope"]["grid_update"]["events_by_status"], {"completed": 1, "failed": 1})
        self.assertEqual(summary["by_phase"]["update"]["total_tokens"], 1100 + 220 + 2200)
        self.assertEqual(summary["chart_totals"], {"usage": summary["overall"]["total_tokens"], "api_calls": 77})
        self.assertEqual(summary["call_allowance_used_fraction"], 0.77)
        self.assertIsNone(summary["overall"]["cost_usd"])
        self.assertIn("pricing not set", (self.report / "budget_burn.svg").read_text())
        self.assertIn("allowance 100", (self.report / "calls_burn.svg").read_text())

    def test_report_is_interim_until_the_grid_export_is_complete(self):
        self.assertEqual(self.run_report("--call-limit", "100"), 0)
        summary = json.loads((self.report / "cost_summary.json").read_text())
        self.assertFalse(summary["final"])
        self.assertEqual(summary["call_allowance_remaining"], 23)
        self.assertEqual(summary["pilot_total"]["api_calls"], 32)
        self.assertEqual(summary["grid_incremental"]["api_calls"], 45)
        self.assertIn("interim, not final", (self.report / "cost_summary.md").read_text())
        (self.grid_out / "report").mkdir()
        (self.grid_out / "report" / "grid_status.json").write_text(
            json.dumps({"grid_status": "complete: 45 of 45 runs"}))
        self.assertEqual(self.run_report(), 0)
        self.assertTrue(json.loads((self.report / "cost_summary.json").read_text())["final"])
        self.assertTrue((self.report / "cost_summary.md").read_text().startswith("# Final cost summary"))

    def test_usd_only_with_pricing(self):
        self.assertEqual(self.run_report("--price-input", "1", "--price-output", "10"), 0)
        summary = json.loads((self.report / "cost_summary.json").read_text())
        self.assertAlmostEqual(summary["overall"]["cost_usd"], (3300 * 1 + 330 * 10) / 1e6)
        self.assertIn("cumulative API cost", (self.report / "budget_burn.svg").read_text())

    def test_duplicate_event_and_mismatched_run_usage_are_reported(self):
        with open(self.cost, "a") as f, open(self.cost) as src:
            f.write(src.read().splitlines()[-1] + "\n")
        (self.grid_out / "runs" / "C0__unfiltered__seed0" / "run.json").write_text(
            json.dumps({"api_usage": {"_total": {"calls": 39}}}))
        self.assertEqual(self.run_report(), 1)
        problems = json.loads((self.report / "cost_summary.json").read_text())["problems"]
        self.assertTrue(any("appears 2 times" in p for p in problems))
        self.assertTrue(any("expected 1" in p or "run.json has 39" in p for p in problems))

    def test_pilot_report_ignores_grid_rows(self):
        out = self.root / "pilot"
        pilot_report.main(["--cost-csv", str(self.cost), "--out", str(out)])
        summary = json.loads((out / "report" / "cost_summary.json").read_text())
        self.assertEqual(summary["overall"]["api_calls"], 32)
        self.assertEqual(summary["overall"]["events"], 2)


if __name__ == "__main__":
    unittest.main()
