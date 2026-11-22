"""Tests for the paper table generator (skipped when pandas is not installed)."""
import tempfile
import unittest
from pathlib import Path

try:
    import pandas  # noqa: F401
except ImportError:  # the Docker image only ships the Task 2 dependencies
    raise unittest.SkipTest("pandas not installed (pip install -r requirements-analysis.txt)")

from src import paper_tables, process_data


class TestHelpers(unittest.TestCase):
    def test_tex_escape(self):
        self.assertEqual(paper_tables.tex_escape("x86_64 & 50%"), r"x86\_64 \& 50\%")

    def test_sci_notation(self):
        self.assertEqual(paper_tables.sci(4.32e-14), r"$4.3\times10^{-14}$")
        self.assertEqual(paper_tables.sci(0), "$0$")

    def test_define(self):
        self.assertEqual(paper_tables.define("NCells", 48), r"\newcommand{\NCells}{48}")


class TestBuild(unittest.TestCase):
    def test_files_are_written_with_all_macros_the_paper_uses(self):
        cfg = process_data.load_config("configs/config.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            out = paper_tables.build(cfg, "paper/data/summary_full.json", tmp)
            macros = (Path(out) / "macros.tex").read_text(encoding="utf-8")
            for name in ("NRecords", "NCells", "NCellsFull", "SlopeBase", "RatioMin",
                         "RatioMax", "SlowerClaim", "WarmRatioMed", "OutlierPct",
                         "GrResidual", "HwCpu", "HwRam", "InDocker", "GitCommit"):
                self.assertIn("\\newcommand{\\" + name + "}", macros)
            phys = (Path(out) / "tab_physics.tex").read_text(encoding="utf-8")
            self.assertEqual(phys.count(r"\\"), 9)           # header + 8 dimensions
            self.assertIn(r"\label{tab:physics}", phys)
            lat = (Path(out) / "tab_latency.tex").read_text(encoding="utf-8")
            self.assertIn(r"\label{tab:latency}", lat)
            self.assertEqual(lat.count("{{"), 0)             # no stray brace pair


if __name__ == "__main__":
    unittest.main()
