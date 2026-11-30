"""Run model-written Python against hidden unit tests in a separate process.

This is isolation, not a sandbox: the code runs on your machine with your user's
permissions. What it does get:
  * its own temporary directory as the working directory;
  * an environment without your API keys or other secrets (only an allow-list);
  * Python's isolated mode (-I): no PYTHONPATH, no user site-packages;
  * a wall-clock timeout, after which the whole process tree is killed;
  * on Linux and macOS, a 2 GiB address-space limit.
Run untrusted suites in CI or a container, or skip the category with --skip coding.
"""

from __future__ import annotations

import ast
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile

from ..types import Grade, Reply

FENCE = re.compile(r"```[ \t]*([A-Za-z0-9_+-]*)[^\n]*\n(.*?)```", re.DOTALL)

ENV_ALLOW = ("PATH", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP", "TMPDIR",
             "LANG", "LC_ALL", "LC_CTYPE")

RUNNER = r'''
import json, os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
except Exception:
    pass
NONCE = sys.stdin.readline().strip()  # read before the model's code is imported
ENTRY = json.loads(sys.argv[1])
result = {"passed": 0, "total": 0, "failures": []}

def report():
    sys.stdout.flush()
    sys.__stdout__.write("\n" + NONCE + " " + json.dumps(result) + "\n")
    sys.__stdout__.flush()

try:
    import solution
except BaseException as exc:
    result["failures"].append("import failed: %s: %s" % (type(exc).__name__, str(exc)[:200]))
    report()
    os._exit(0)

namespace = {"__name__": "nerfwatch_tests"}
missing = [name for name in ENTRY if not hasattr(solution, name)]
if missing:
    result["failures"].append("not defined: " + ", ".join(missing))
    report()
    os._exit(0)
for name in ENTRY:
    namespace[name] = getattr(solution, name)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests_hidden.py"), encoding="utf-8") as fh:
    source = fh.read()
try:
    exec(compile(source, "tests_hidden.py", "exec"), namespace)
except BaseException as exc:
    result["failures"].append("test setup failed: %s: %s" % (type(exc).__name__, str(exc)[:200]))
    report()
    os._exit(0)
for name, fn in list(namespace.items()):
    if not name.startswith("test_") or not callable(fn):
        continue
    result["total"] += 1
    try:
        fn()
        result["passed"] += 1
    except BaseException as exc:
        line = traceback.extract_tb(exc.__traceback__)[-1].lineno if exc.__traceback__ else 0
        result["failures"].append("%s (line %s): %s: %s" % (name, line, type(exc).__name__, str(exc)[:160]))
report()
os._exit(0)
'''


def extract_code(text: str) -> str | None:
    """The last fenced Python block that defines something, else the whole reply if it parses."""
    blocks = [(lang.lower(), body) for lang, body in FENCE.findall(text or "")]
    candidates = [body for lang, body in blocks if lang in ("python", "py", "python3", "")]
    for body in reversed(candidates):
        if re.search(r"^\s*(def|class|async def)\s", body, re.MULTILINE):
            return body
    if candidates:
        return candidates[-1]
    stripped = (text or "").strip()
    if stripped:
        try:
            ast.parse(stripped)
            return stripped
        except SyntaxError:
            return None
    return None


def forbidden_call(code: str, names: list[str]) -> str | None:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return None  # the test run reports the syntax error
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id in names:
            return func.id
        # builtins.eval(...) and sys.setrecursionlimit(...) count; re.compile(...) does not.
        if (isinstance(func, ast.Attribute) and func.attr in names and isinstance(func.value, ast.Name)
                and func.value.id in ("builtins", "__builtins__", "sys")):
            return func.attr
    return None


def _clean_env() -> dict:
    env = {k: v for k, v in os.environ.items() if k.upper() in ENV_ALLOW}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONHASHSEED"] = "0"
    return env


def _kill_tree(proc: subprocess.Popen) -> None:
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        proc.kill()
    except Exception:
        pass


def run_tests(code: str, tests: str, entry: list[str], timeout_s: float = 10.0,
              python: str | None = None) -> tuple[bool, str]:
    workdir = tempfile.mkdtemp(prefix="nerfwatch-")
    nonce = "NERFWATCH-" + secrets.token_hex(8)
    try:
        for name, body in (("solution.py", code), ("tests_hidden.py", tests), ("run_tests.py", RUNNER)):
            with open(os.path.join(workdir, name), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(body)
        out_path = os.path.join(workdir, "stdout.txt")
        kwargs = {}
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            kwargs["start_new_session"] = True
        with open(out_path, "wb") as out:
            proc = subprocess.Popen(
                [python or sys.executable, "-I", "-X", "utf8", "-B", "run_tests.py", json.dumps(entry)],
                cwd=workdir, env=_clean_env(), stdin=subprocess.PIPE, stdout=out, stderr=subprocess.STDOUT,
                **kwargs,
            )
            try:
                proc.stdin.write((nonce + "\n").encode())
                proc.stdin.close()
            except OSError:
                pass
            try:
                proc.wait(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                _kill_tree(proc)
                proc.wait(timeout=15)
                return False, f"timed out after {timeout_s:g}s"
        with open(out_path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - 65536))
            tail = fh.read().decode("utf-8", "replace")
        marker = tail.rfind(nonce + " ")
        if marker < 0:
            last = tail.strip().splitlines()[-1:] or ["no output"]
            return False, f"test run did not finish (exit code {proc.returncode}): {last[0][:160]}"
        result = json.loads(tail[marker + len(nonce) + 1:].splitlines()[0])
        if result["failures"]:
            done = f"{result['passed']}/{result['total']} tests" if result["total"] else "0 tests ran"
            return False, f"{done}; {result['failures'][0]}"
        if result["total"] == 0:
            return False, "no tests ran"
        return True, f"{result['passed']}/{result['total']} tests"
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def grade_code(spec: dict, reply: Reply) -> Grade:
    code = extract_code(reply.text)
    if code is None:
        return Grade(False, "no Python code in the reply")
    banned = forbidden_call(code, spec.get("forbid_calls", []))
    if banned:
        return Grade(False, f"uses {banned}(), which the task forbids")
    passed, detail = run_tests(code, spec["tests"], spec["entry"], float(spec.get("timeout_s", 10)))
    return Grade(passed, detail)
