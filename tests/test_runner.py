import io
import json
import shutil
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timezone
from pathlib import Path

from nerfwatch.cost import Price, estimate, find_price
from nerfwatch.providers import make_provider
from nerfwatch.providers.base import Provider
from nerfwatch.runner import Progress, RunSettings, run_series
from nerfwatch.suite import load_suite
from nerfwatch.types import ProviderError

SUITE = load_suite()
QUICK = SUITE.select(only=["math", "instructions"])


def quiet(series="s"):
    return Progress(series, 0, stream=io.StringIO())


def read(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh]


class AuthFailProvider(Provider):
    name = "fake"

    def complete(self, task, ctx=None):
        raise ProviderError("HTTP 401: invalid key", status=401)


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="nerfwatch-test-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_records(self):
        provider = make_provider("mock:perfect")
        settings = RunSettings(repeats=2, concurrency=3, results_dir=self.tmp)
        summary = run_series(provider, "mock:perfect", "mock:perfect", QUICK, settings, progress=quiet())
        self.assertEqual(summary.attempts, 2 * len(QUICK.tasks))
        self.assertEqual(summary.passed, summary.attempts)
        self.assertTrue(summary.path.name.endswith(".jsonl"))
        self.assertEqual(summary.path.parent.name, "mock-perfect")
        rows = read(summary.path)
        self.assertEqual(len(rows), summary.attempts)
        row = rows[0]
        for key in ("run", "ts", "series", "provider", "model", "suite", "suite_hash", "task", "category", "repeat",
                    "pass", "detail", "latency_ms", "in_tokens", "out_tokens", "params", "nerfwatch"):
            self.assertIn(key, row)
        self.assertEqual(row["provider"], "mock")
        self.assertEqual(row["suite_hash"], SUITE.hash)
        self.assertTrue(row["synthetic"])
        self.assertNotIn("response", row)  # passing replies are not stored by default

    def test_failed_responses_are_kept(self):
        provider = make_provider("mock:broken")
        settings = RunSettings(repeats=1, concurrency=1, results_dir=self.tmp)
        summary = run_series(provider, "mock:broken", "broken", QUICK, settings, progress=quiet())
        rows = read(summary.path)
        self.assertEqual(summary.passed, 0)
        self.assertTrue(all("response" in r for r in rows))

    def test_simulated_clock_and_label(self):
        clock = lambda: datetime(2026, 1, 2, 6, 0, tzinfo=timezone.utc)  # noqa: E731
        provider = make_provider("mock:good")
        settings = RunSettings(repeats=1, concurrency=1, results_dir=self.tmp)
        summary = run_series(provider, "mock:good", "my label", QUICK, settings, clock=clock, progress=quiet(),
                             run_id="fixed")
        rows = read(summary.path)
        self.assertEqual({r["ts"] for r in rows}, {"2026-01-02T06:00:00Z"})
        self.assertEqual({r["series"] for r in rows}, {"my label"})
        self.assertEqual(summary.path.name, "fixed.jsonl")

    def test_budget_stops_the_run(self):
        provider = make_provider("mock:perfect")
        settings = RunSettings(repeats=1, concurrency=1, results_dir=self.tmp, max_cost=0.0001,
                               price=Price(1000.0, 1000.0, "test"))
        summary = run_series(provider, "mock:perfect", "budget", QUICK, settings, progress=quiet())
        self.assertIn("max-cost", summary.stopped)
        self.assertEqual(summary.attempts, 1)
        self.assertEqual(summary.skipped, len(QUICK.tasks) - 1)

    def test_auth_error_stops_the_run(self):
        provider = AuthFailProvider("x")
        settings = RunSettings(repeats=1, concurrency=1, results_dir=self.tmp)
        summary = run_series(provider, "openai:x", "auth", QUICK, settings, progress=quiet())
        self.assertIn("authentication", summary.stopped)
        self.assertEqual(summary.errors, 1)
        row = read(summary.path)[0]
        self.assertIsNone(row["pass"])
        self.assertEqual(row["status"], 401)

    def test_grader_crash_is_recorded_not_raised(self):
        provider = make_provider("mock:perfect")
        with mock.patch("nerfwatch.runner.GradeCache.grade", side_effect=RecursionError("deep")):
            summary = run_series(provider, "mock:perfect", "crash", QUICK, RunSettings(
                repeats=1, concurrency=2, results_dir=self.tmp), progress=quiet())
        rows = read(summary.path)
        self.assertEqual(len(rows), len(QUICK.tasks))
        self.assertTrue(all(r["detail"].startswith("grader error") and r["pass"] is False for r in rows))

    def test_estimates(self):
        est = estimate("openai:gpt-4.1-mini", "openai:gpt-4.1-mini", SUITE, 3, self.tmp)
        self.assertEqual(est.calls, 234)
        self.assertGreater(est.input_tokens, 150_000)
        self.assertIsNotNone(est.usd)
        self.assertIsNone(find_price("openai:some-new-model"))
        self.assertEqual(find_price("ollama:llama3").input_per_m, 0.0)
        self.assertEqual(find_price("openai:x", 1.0, 2.0).output_per_m, 2.0)
        # After a run, the estimate uses the measured token counts.
        provider = make_provider("mock:perfect")
        run_series(provider, "mock:perfect", "mock:perfect", QUICK, RunSettings(repeats=1, concurrency=1,
                   results_dir=self.tmp), progress=quiet())
        measured = estimate("mock:perfect", "mock:perfect", QUICK, 1, self.tmp)
        self.assertIn("measured", measured.token_source)
        self.assertEqual(measured.usd, 0.0)


if __name__ == "__main__":
    unittest.main()
