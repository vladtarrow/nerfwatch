import io
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from nerfwatch.cli import main


def run_cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="nerfwatch-cli-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_estimate_needs_no_key(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            code, out, _ = run_cli("estimate", "-m", "openai:gpt-4.1-mini", "-n", "2", "--results", str(self.tmp))
        self.assertEqual(code, 0)
        self.assertIn("156", out)  # 78 tasks x 2 repeats
        self.assertIn("Estimated total: $", out)

    def test_run_without_key_explains(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": ""}):
            code, _, err = run_cli("run", "-m", "anthropic:claude-haiku-5-5", "--results", str(self.tmp))
        self.assertEqual(code, 2)
        self.assertIn("ANTHROPIC_API_KEY", err)

    def test_paid_run_needs_yes_when_not_interactive(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}), mock.patch("sys.stdin", io.StringIO()):
            code, _, err = run_cli("run", "-m", "openai:gpt-4.1-mini", "--results", str(self.tmp))
        self.assertEqual(code, 3)
        self.assertIn("--yes", err)

    def test_max_cost_refuses_to_start(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
            code, _, err = run_cli("run", "-m", "openai:gpt-4.1", "--max-cost", "0.0001", "--yes",
                                   "--results", str(self.tmp))
        self.assertEqual(code, 3)
        self.assertIn("max-cost", err)

    def test_run_then_report(self):
        results = self.tmp / "results"
        code, out, _ = run_cli("run", "-m", "mock:good", "--only", "math,tool_use", "-n", "1",
                               "--results", str(results))
        self.assertEqual(code, 0, out)
        self.assertEqual(len(list((results / "mock-good").glob("*.jsonl"))), 1)
        code, out, _ = run_cli("report", "--results", str(results), "--out", str(self.tmp / "site"))
        self.assertEqual(code, 0)
        self.assertIn("collecting baseline", out)
        self.assertTrue((self.tmp / "site" / "index.html").exists())
        code, out, _ = run_cli("report", "--results", str(results), "--no-html", "--json", "--fail-on-drop")
        self.assertEqual(code, 0)
        self.assertIn('"status": "baseline"', out)

    def test_budget_needs_a_price(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
            code, _, err = run_cli("run", "-m", "openai:some-new-model", "--max-cost", "1", "--yes",
                                   "--results", str(self.tmp))
        self.assertEqual(code, 3)
        self.assertIn("--price-in", err)

    def test_misconfigured_model_is_skipped(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            code, out, err = run_cli("run", "-m", "openai:x", "-m", "mock:perfect", "--only", "math", "-n", "1",
                                     "--results", str(self.tmp))
        self.assertEqual(code, 1)
        self.assertIn("skipping openai:x", err)
        self.assertTrue(list((self.tmp / "mock-perfect").glob("*.jsonl")))

    def test_bad_arguments(self):
        code, _, err = run_cli("run", "-m", "mock:good", "--only", "poetry", "--results", str(self.tmp))
        self.assertEqual(code, 2)
        self.assertIn("unknown category", err)
        code, _, err = run_cli("run", "-m", "mock:good", "--extra-body", "{bad", "--results", str(self.tmp))
        self.assertEqual(code, 2)

    def test_suite_commands(self):
        code, out, _ = run_cli("suite", "hash")
        self.assertEqual((code, len(out.strip())), (0, 64))
        code, out, _ = run_cli("suite", "list", "--category", "tool_use")
        self.assertEqual(code, 0)
        self.assertIn("tool_use/parallel_calls", out)
        code, out, _ = run_cli("suite", "show", "coding/calc", "--reveal")
        self.assertIn("def test_precedence", out)
        code, _, err = run_cli("suite", "show", "coding/nope")
        self.assertEqual(code, 2)

    def test_providers_and_version(self):
        code, out, _ = run_cli("providers")
        self.assertEqual(code, 0)
        for name in ("openai", "anthropic", "gemini", "openrouter", "ollama", "llamacpp", "mock"):
            self.assertIn(name, out)
        with self.assertRaises(SystemExit):
            run_cli("--version")


if __name__ == "__main__":
    unittest.main()
