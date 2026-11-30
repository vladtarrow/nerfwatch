import io
import json
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path

from nerfwatch.demo import DEMO_A, DEMO_B, make_demo, write_assets
from nerfwatch.report import ReportSettings, build_report, render_text
from nerfwatch.report.analysis import analyze, load_records


class DemoReportTest(unittest.TestCase):
    """One synthetic month: model A is steady, model B gets worse on day 21."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="nerfwatch-report-"))
        with redirect_stdout(io.StringIO()):
            cls.report = make_demo(cls.tmp, days=30, end=date(2026, 11, 30), repeats=3, log=None)
        cls.by_name = {s["name"]: s for s in cls.report["series"]}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_steady_model_is_not_flagged(self):
        steady = self.by_name[DEMO_A]
        self.assertEqual(steady["latest"]["status"], "ok")
        self.assertFalse([d["day"] for d in steady["days"] if d.get("flag") == "drop"])

    def test_degraded_model_is_flagged_from_day_21(self):
        worse = self.by_name[DEMO_B]
        latest = worse["latest"]
        self.assertEqual(latest["status"], "drop")
        self.assertGreaterEqual(latest["consecutive_drop_days"], 5)
        overall = latest["scopes"]["overall"]
        self.assertLess(overall["delta"], -0.05)
        self.assertLess(overall["ci"][1], 0)
        flagged = [d["day"] for d in worse["days"] if d.get("flag") in ("drop", "possible drop")]
        self.assertTrue(flagged)
        self.assertGreaterEqual(min(flagged), "2026-11-21")
        self.assertEqual(latest["task_changes"][0]["delta"], min(c["delta"] for c in latest["task_changes"]))
        self.assertLess(latest["tokens"]["change_pct"], -20)
        self.assertTrue(any("served model" in a["text"] for a in worse["annotations"]))

    def test_files(self):
        site = self.tmp / "site"
        html = (site / "index.html").read_text(encoding="utf-8")
        self.assertIn("Synthetic demo data", html)
        self.assertNotIn("http://", html.replace("http://www.w3.org", ""))  # no external requests
        data = json.loads((site / "data.json").read_text(encoding="utf-8"))
        self.assertTrue(data["synthetic"])
        for svg in list((site / "charts").glob("*.svg")) + list((site / "badges").glob("*.svg")):
            ET.fromstring(svg.read_text(encoding="utf-8"))
        for path in write_assets(self.report, self.tmp / "assets"):
            text = path.read_text(encoding="utf-8")
            ET.fromstring(text)
            self.assertIn("SYNTHETIC DEMO DATA", text.upper())

    def test_text_summary(self):
        text = render_text(self.report)
        self.assertIn("SYNTHETIC DEMO DATA", text)
        self.assertIn("DROP", text)
        text.encode("ascii")  # safe on any console code page

    def test_rolling_baseline_and_settings(self):
        records, warnings = load_records(self.tmp / "results")
        self.assertEqual(warnings, [])
        rolling = analyze(records, ReportSettings(baseline="rolling", baseline_days=7, window_days=3))
        worse = {s["name"]: s for s in rolling["series"]}[DEMO_B]
        # Ten days after the change, a rolling 7-day baseline has absorbed it.
        self.assertNotEqual(worse["latest"]["status"], "drop")
        strict = analyze(records, ReportSettings(confirm_days=1, alpha=0.001))
        self.assertEqual({s["name"]: s for s in strict["series"]}[DEMO_B]["latest"]["status"], "drop")


class EdgeCaseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="nerfwatch-edge-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self, name, rows):
        folder = self.tmp / "results" / "x"
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / name, "w", encoding="utf-8") as fh:
            for row in rows:
                fh.write((row if isinstance(row, str) else json.dumps(row)) + "\n")

    def _row(self, day, task="math/a", passed=True, suite_hash="h1", **extra):
        row = {"v": 1, "run": day, "ts": f"{day}T06:00:00Z", "series": "s", "provider": "mock", "model": "m",
               "suite": "v1", "suite_hash": suite_hash, "task": task, "category": task.split("/")[0],
               "repeat": 0, "pass": passed}
        row.update(extra)
        return row

    def test_empty(self):
        report = build_report(self.tmp / "missing")
        self.assertEqual(report["series"], [])
        self.assertIn("no results", render_text(report))

    def test_single_day_is_baseline_and_bad_lines_are_skipped(self):
        self._write("a.jsonl", [self._row("2026-11-01"), "not json", json.dumps({"v": 2})])
        report = build_report(self.tmp / "results")
        self.assertEqual(report["series"][0]["latest"]["status"], "baseline")
        self.assertEqual(len(report["warnings"]), 2)

    def test_confirmation_needs_consecutive_days(self):
        rows = []
        for day in range(1, 8):
            for t in range(20):
                rows += [self._row(f"2026-01-{day:02d}", task=f"math/t{t}", passed=True)] * 3
        for day in ("2026-02-10", "2026-03-20", "2026-03-21"):
            for t in range(20):
                rows += [self._row(day, task=f"math/t{t}", passed=False)] * 3
        self._write("c.jsonl", rows)
        flags = {d["day"]: d["flags"].get("overall") for d in build_report(self.tmp / "results")["series"][0]["days"]}
        self.assertEqual(flags["2026-02-10"], "possible drop")
        self.assertEqual(flags["2026-03-20"], "possible drop")  # weeks later: no confirmation
        self.assertEqual(flags["2026-03-21"], "drop")

    def test_errors_are_not_failures_and_old_suites_are_ignored(self):
        rows = [self._row("2026-11-01", suite_hash="old", passed=False)]
        rows += [self._row("2026-11-02"), self._row("2026-11-02", passed=None, error="HTTP 503")]
        self._write("b.jsonl", rows)
        series = build_report(self.tmp / "results")["series"][0]
        self.assertEqual(series["older_suite_records"], 1)
        day = series["days"][0]
        self.assertEqual((day["k"], day["n"], day["errors"]), (1, 1, 1))


if __name__ == "__main__":
    unittest.main()
