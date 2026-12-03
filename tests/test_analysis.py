"""Checks for the usage summary and selector statistics on the committed grid results."""
import csv
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import grid_stats  # noqa: E402
import usage_summary  # noqa: E402

try:
    import make_figures  # noqa: E402
except ImportError:  # matplotlib is not installed
    make_figures = None

REPORT = ROOT / "results" / "grid_openrouter" / "report"


def read(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def test_usage_total_is_the_sum_of_the_phases(self):
        out = self.tmp / "usage.csv"
        self.assertEqual(usage_summary.main(["--out", str(out)]), 0)
        rows = {r["phase"]: r for r in read(out)}
        self.assertEqual(set(rows), {"collection", "pilot", "grid", "total"})
        for field in ("api_calls", "total_tokens"):
            parts = sum(int(rows[p][field]) for p in ("collection", "pilot", "grid"))
            self.assertEqual(int(rows["total"][field]), parts)

    def test_stats_cover_every_pool_and_selector_and_repeat_exactly(self):
        outputs = []
        for name in ("a", "b"):
            self.assertEqual(grid_stats.main(["--out", str(self.tmp / name), "--samples", "200"]), 0)
            outputs.append((self.tmp / name / "selector_comparison.csv").read_text())
        self.assertEqual(outputs[0], outputs[1])
        rows = read(self.tmp / "a" / "selector_comparison.csv")
        self.assertEqual(len(rows), 20)
        for r in rows:
            if r["selector"] == "unfiltered":
                self.assertEqual(r["diff_vs_unfiltered"], "")
            else:
                self.assertLessEqual(float(r["ci_low"]), float(r["ci_high"]))

    def test_incomplete_export_is_refused(self):
        partial = self.tmp / "report"
        partial.mkdir()
        shutil.copy(REPORT / "grid_runs.csv", partial)
        lines = (REPORT / "test_per_task.csv").read_text().splitlines(keepends=True)
        (partial / "test_per_task.csv").write_text("".join(lines[:-30]))
        with self.assertRaises(ValueError):
            grid_stats.main(["--report-dir", str(partial), "--out", str(self.tmp / "out")])

    @unittest.skipUnless(make_figures, "matplotlib is not installed")
    def test_figures_are_written(self):
        self.assertEqual(make_figures.main(["--out", str(self.tmp)]), 0)
        for name in ("pool_composition", "results_by_selector", "identical_feedback"):
            path = self.tmp / f"{name}.png"
            self.assertTrue(path.is_file(), name)
            self.assertGreater(path.stat().st_size, 0, name)


if __name__ == "__main__":
    unittest.main()
