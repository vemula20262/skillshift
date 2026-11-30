import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import final_report  # noqa: E402

RESULTS = ROOT / "results"


class FinalReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def run_report(self, *extra):
        args = ["--runs-out", str(self.tmp / "runs.csv"), "--out", str(self.tmp / "cost_report"), *extra]
        self.assertEqual(final_report.main(args), 0)
        return json.loads((self.tmp / "cost_report" / "usage_summary.json").read_text())

    def test_committed_inputs_give_45_runs_and_provider_keyed_totals(self):
        summary = self.run_report()
        with (self.tmp / "runs.csv").open() as f:
            runs = list(csv.DictReader(f))
        self.assertEqual(len({(r["pool"], r["selector"], r["seed"]) for r in runs}), 45)
        self.assertEqual(summary["grid_status"], "complete: 45 of 45 runs")
        # Pilot and OpenRouter rows share event IDs; keyed by provider, both are counted once.
        scopes = {(s["provider"], s["scope"]): s["api_calls"] for s in summary["by_provider_and_scope"]}
        self.assertEqual(sum(scopes.values()), summary["overall_recorded"]["api_calls"])
        self.assertEqual(summary["allowance"]["remaining_recorded"],
                         4000 - summary["overall_recorded"]["api_calls"])

    def test_repeated_event_within_a_provider_is_refused(self):
        dup = self.tmp / "openrouter.csv"
        lines = (RESULTS / "cost_openrouter.csv").read_text().splitlines(keepends=True)
        dup.write_text("".join(lines + lines[1:2]))
        with self.assertRaises(ValueError):
            self.run_report("--openrouter-csv", str(dup))

    def test_nvidia_source_must_equal_pilot_plus_grid_rows(self):
        src = self.tmp / "nvidia.csv"
        src.write_text((RESULTS / "cost.csv").read_text())  # grid rows missing
        with self.assertRaises(ValueError):
            self.run_report("--nvidia-source", str(src))


if __name__ == "__main__":
    unittest.main()
