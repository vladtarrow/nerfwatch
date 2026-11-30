"""Command line: nerfwatch run | estimate | report | demo | suite | providers."""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from datetime import date
from pathlib import Path

from . import __version__
from .cost import estimate
from .providers import PROVIDERS, CallOptions, ConfigError, make_provider
from .report import ReportSettings, build_report, render_text
from .runner import RunSettings, run_series
from .suite import CATEGORIES, LATEST, VERSIONS, load_suite


def _stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


def _err(message: str) -> None:
    print(f"nerfwatch: {message}", file=sys.stderr)


def _categories(value: str | None) -> list[str]:
    if not value:
        return []
    names = [v.strip() for v in value.split(",") if v.strip()]
    unknown = [n for n in names if n not in CATEGORIES]
    if unknown:
        raise ConfigError(f"unknown category {unknown[0]!r}; choose from {', '.join(CATEGORIES)}")
    return names


def _suite(args):
    suite = load_suite(args.suite).select(_categories(args.only), _categories(args.skip), args.task or None)
    if not suite.tasks:
        raise ConfigError("no tasks left after --only/--skip/--task")
    return suite


def _describe_suite(suite) -> str:
    cats = ", ".join(f"{k} {v}" for k, v in suite.categories().items())
    return f"suite {suite.version}: {len(suite.tasks)} tasks ({cats})"


def _money(value: float | None) -> str:
    return "unknown" if value is None else f"${value:,.4f}" if value < 1 else f"${value:,.2f}"


def _print_estimates(estimates, suite, repeats) -> tuple[float, bool]:
    print(f"{_describe_suite(suite)}, {repeats} repeat(s) each")
    width = max(8, max(len(e.series) for e in estimates))
    print(f"  {'series':<{width}}  {'calls':>6}  {'input tok':>10}  {'output tok':>10}  {'est. cost':>10}  price")
    total, unknown = 0.0, False
    for e in estimates:
        price = e.price.source if e.price else "unknown: pass --price-in/--price-out (USD per 1M tokens)"
        print(f"  {e.series:<{width}}  {e.calls:>6}  {e.input_tokens:>10,}  {e.output_tokens:>10,}  "
              f"{_money(e.usd):>10}  {price}")
        if e.usd is None:
            unknown = True
        else:
            total += e.usd
    sources = sorted({e.token_source for e in estimates})
    print(f"Estimated total: {_money(total)}{' plus unknown' if unknown else ''}. Tokens: {'; '.join(sources)}.")
    print("Reasoning models can use several times more output tokens; --max-cost stops a run that overspends.")
    return total, unknown


def _options(args) -> CallOptions:
    extra = {}
    if args.extra_body:
        try:
            extra = json.loads(args.extra_body)
        except ValueError as exc:
            raise ConfigError(f"--extra-body is not valid JSON: {exc}") from None
        if not isinstance(extra, dict):
            raise ConfigError("--extra-body must be a JSON object")
    return CallOptions(max_tokens=args.max_tokens, temperature=args.temperature, effort=args.effort,
                       extra_body=extra, timeout_s=args.timeout, retries=args.retries)


def cmd_run(args, dry_run: bool = False) -> int:
    suite = _suite(args)
    if args.label and len(args.model) > 1:
        raise ConfigError("--label works with a single --model")
    if args.repeats < 1:
        raise ConfigError("--repeats must be at least 1")
    options = _options(args)
    planned = []
    skipped = []
    for spec in args.model:
        series = args.label or spec
        if dry_run:
            planned.append((spec, series, None))
            continue
        try:
            planned.append((spec, series, make_provider(spec, options)))
        except ConfigError as exc:
            if len(args.model) == 1:
                raise
            _err(f"skipping {spec}: {exc}")
            skipped.append(spec)
    if not planned:
        raise ConfigError("no model could be configured")
    results_dir = Path(args.results)
    estimates = [estimate(spec, series, suite, args.repeats, results_dir, args.price_in, args.price_out)
                 for spec, series, _ in planned]
    total, unknown = _print_estimates(estimates, suite, args.repeats)
    if dry_run or args.dry_run:
        return 0
    if args.max_cost is not None:
        blind = [e.series for (spec, _, _), e in zip(planned, estimates)
                 if e.price is None and not spec.startswith("openrouter:")]
        if blind:
            _err(f"--max-cost cannot be enforced without a price for {', '.join(blind)}; "
                 "pass --price-in and --price-out (USD per 1M tokens)")
            return 3
    if args.max_cost is not None and total > args.max_cost:
        _err(f"the estimate ({_money(total)}) is above --max-cost {_money(args.max_cost)}; "
             "lower --repeats or raise --max-cost")
        return 3
    if (unknown or total > 0) and not args.yes:
        if sys.stdin.isatty():
            answer = input("Start the run? [y/N] ").strip().lower()
            if answer not in ("y", "yes"):
                print("Cancelled.")
                return 1
        else:
            _err("this run may cost money and stdin is not a terminal; add --yes to start it")
            return 3
    spent = 0.0
    failed = False
    for (spec, series, provider), est in zip(planned, estimates):
        for warning in provider.warnings:
            _err(f"warning: {warning}")
        budget = None if args.max_cost is None else max(0.0, args.max_cost - spent)
        settings = RunSettings(repeats=args.repeats, concurrency=args.concurrency, results_dir=results_dir,
                               save_responses=args.save_responses, max_cost=budget, price=est.price)
        print(f"Running {series} ...")
        summary = run_series(provider, spec, series, suite, settings)
        spent += summary.spent_usd
        score = "n/a" if summary.score is None else f"{summary.score * 100:.1f}%"
        print(f"  {summary.graded} graded, {summary.passed} passed ({score}), {summary.errors} errors, "
              f"spent about {_money(summary.spent_usd)}; wrote {summary.path.as_posix()}")
        if summary.stopped:
            _err(f"{series}: {summary.stopped}")
            failed = True
        elif summary.graded == 0:
            failed = True
    print("Next: nerfwatch report   (builds site/index.html and flags significant drops)")
    return 1 if failed or skipped else 0


def cmd_estimate(args) -> int:
    return cmd_run(args, dry_run=True)


def _report_settings(args) -> ReportSettings:
    if args.baseline_days < 1 or args.window_days < 1 or args.confirm_days < 1:
        raise ConfigError("--baseline-days, --window-days and --confirm-days must be at least 1")
    return ReportSettings(baseline=args.baseline, baseline_days=args.baseline_days, window_days=args.window_days,
                          alpha=args.alpha, min_drop=args.min_drop / 100, confirm_days=args.confirm_days,
                          resamples=args.resamples)


def cmd_report(args) -> int:
    out = None if args.no_html else args.out
    report = build_report(args.results, out, _report_settings(args), title=args.title)
    if args.json:
        summary = [{"series": s["name"], "day": s["days"][-1]["day"], "score": s["days"][-1]["score"],
                    "status": s["latest"]["status"], "scopes": s["latest"].get("scopes", {})}
                   for s in report["series"]]
        print(json.dumps(summary, indent=1))
    else:
        print(render_text(report, args.results))
        for warning in report.get("warnings", [])[:5]:
            _err(f"warning: {warning}")
        if out and report["series"]:
            print(f"\nDashboard: {(Path(out) / 'index.html').as_posix()}")
    drops = [s["name"] for s in report["series"] if s["latest"]["status"] == "drop"]
    if args.fail_on_drop and drops:
        _err(f"significant drop: {', '.join(drops)}")
        return 1
    return 0


def cmd_demo(args) -> int:
    from .demo import make_demo, write_assets

    end = date.fromisoformat(args.end) if args.end else None
    print(f"Simulating {args.days} days of daily runs with two mock models (synthetic data, no network)...")
    report = make_demo(args.out, days=args.days, end=end, repeats=args.repeats)
    print()
    print(render_text(report, str(Path(args.out) / "results")))
    page = (Path(args.out) / "site" / "index.html").resolve()
    print(f"\nDashboard: {page.as_posix()}")
    if args.assets:
        for path in write_assets(report, args.assets):
            print(f"Wrote {path.as_posix()}")
    if not args.no_open:
        webbrowser.open(page.as_uri())
    return 0


def cmd_suite(args) -> int:
    suite = load_suite(args.suite)
    if args.action == "hash":
        print(suite.hash)
        return 0
    if args.action == "list":
        print(_describe_suite(suite))
        for task in suite.tasks:
            if args.category and task.category != args.category:
                continue
            print(f"  {task.id:<38} {task.title}")
        return 0
    if args.action == "show":
        if not args.task_id:
            raise ConfigError("usage: nerfwatch suite show TASK_ID")
        task = suite.get(args.task_id)
        print(f"# {task.id}: {task.title}\n\n## system\n{task.system}\n\n## prompt\n{task.prompt}")
        if task.tools:
            print("\n## tools\n" + json.dumps(task.tools, indent=1))
        print("\n## grading\n" + json.dumps({k: v for k, v in task.grader.items() if k != "tests"}, indent=1))
        if args.reveal and task.grader.get("tests"):
            print("\n## hidden tests\n" + task.grader["tests"])
        return 0
    if args.action == "validate":
        from .graders import grade

        problems = 0
        for task in suite.tasks:
            if task.reference is None or not grade(task, task.reference).passed:
                problems += 1
                print(f"FAIL  {task.id}: the reference answer does not pass")
            for i, wrong in enumerate(task.wrong):
                if grade(task, wrong).passed:
                    problems += 1
                    print(f"FAIL  {task.id}: wrong answer #{i + 1} passes")
        wrong_total = sum(len(t.wrong) for t in suite.tasks)
        print(f"{_describe_suite(suite)}: {len(suite.tasks)} reference answers and {wrong_total} known-wrong "
              f"answers checked, {problems} problem(s). Suite hash {suite.hash[:16]}.")
        return 1 if problems else 0
    raise ConfigError(f"unknown suite action {args.action!r}")


def cmd_providers(args) -> int:
    print("Name a model as provider:model, for example openai:gpt-4.1-mini or ollama:llama3.1:8b.\n")
    for name, info in PROVIDERS.items():
        keys = " or ".join(info.get("key_env") or []) or "-"
        if info.get("optional_key") and info.get("key_env"):
            keys += " (optional)"
        base = info.get("base_env") or "-"
        print(f"  {name:<11} {info['about']}\n  {'':<11} key: {keys}; address override: {base}")
    print("\nKeys are read from environment variables only and are never written to results.")
    return 0


def _add_suite_filters(p) -> None:
    p.add_argument("--suite", default=LATEST, choices=VERSIONS, help="suite version (default: %(default)s)")
    p.add_argument("--only", help="comma-separated categories to run: " + ", ".join(CATEGORIES))
    p.add_argument("--skip", help="comma-separated categories to leave out (e.g. coding)")
    p.add_argument("--task", action="append", metavar="PATTERN", help="only task ids matching this glob; repeatable")


def _add_run_args(p) -> None:
    p.add_argument("-m", "--model", action="append", required=True, metavar="PROVIDER:MODEL",
                   help="model to test, e.g. openai:gpt-4.1-mini; repeat for several")
    p.add_argument("--label", help="series name to record instead of PROVIDER:MODEL (single model only)")
    p.add_argument("-n", "--repeats", type=int, default=3, help="attempts per task (default: %(default)s)")
    _add_suite_filters(p)
    p.add_argument("-j", "--concurrency", type=int, default=4, help="parallel requests (default: %(default)s)")
    p.add_argument("--max-tokens", type=int, help="output token limit per reply (default: per provider)")
    p.add_argument("--temperature", type=float, help="sampling temperature (default: not sent)")
    p.add_argument("--effort", help="reasoning effort, e.g. low, medium, high (default: not sent)")
    p.add_argument("--extra-body", metavar="JSON", help="extra JSON fields merged into every request body")
    p.add_argument("--timeout", type=float, default=600, help="seconds per request (default: %(default)s)")
    p.add_argument("--retries", type=int, default=4, help="retries on 429/5xx/network errors (default: %(default)s)")
    p.add_argument("--results", default="results", help="results folder (default: %(default)s)")
    p.add_argument("--max-cost", type=float, metavar="USD", help="refuse to start above this estimate, stop above it")
    p.add_argument("--price-in", type=float, metavar="USD", help="input price per 1M tokens, for the estimate")
    p.add_argument("--price-out", type=float, metavar="USD", help="output price per 1M tokens, for the estimate")
    p.add_argument("--save-responses", choices=["failed", "all", "none"], default="failed",
                   help="store model replies in results (default: %(default)s)")
    p.add_argument("-y", "--yes", action="store_true", help="start without asking, even if it costs money")
    p.add_argument("--dry-run", action="store_true", help="print the estimate and exit")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nerfwatch",
        description="Did your model get worse? Run a fixed, auto-graded test suite on a schedule and flag "
                    "statistically significant drops.",
    )
    parser.add_argument("--version", action="version", version=f"nerfwatch {__version__}")
    sub = parser.add_subparsers(dest="command")

    run = sub.add_parser("run", help="run the suite against one or more models and append results")
    _add_run_args(run)
    run.set_defaults(func=cmd_run)

    est = sub.add_parser("estimate", help="show calls, tokens and cost of a run without running it")
    _add_run_args(est)
    est.set_defaults(func=cmd_estimate)

    rep = sub.add_parser("report", help="build the dashboard and test for drops")
    rep.add_argument("--results", default="results", help="results folder (default: %(default)s)")
    rep.add_argument("--out", default="site", help="output folder for the dashboard (default: %(default)s)")
    rep.add_argument("--no-html", action="store_true", help="print the summary only")
    rep.add_argument("--baseline", choices=["first", "rolling"], default="first",
                     help="first: the first N days of data; rolling: the N days before the window")
    rep.add_argument("--baseline-days", type=int, default=7, help="N for the baseline (default: %(default)s)")
    rep.add_argument("--window-days", type=int, default=1, help="days in the latest window (default: %(default)s)")
    rep.add_argument("--alpha", type=float, default=0.01, help="significance level after Holm (default: %(default)s)")
    rep.add_argument("--min-drop", type=float, default=3.0, help="smallest drop to flag, in points (default: %(default)s)")
    rep.add_argument("--confirm-days", type=int, default=2,
                     help="consecutive significant days before a drop is confirmed (default: %(default)s)")
    rep.add_argument("--resamples", type=int, default=2000, help="bootstrap resamples (default: %(default)s)")
    rep.add_argument("--title", default="nerfwatch", help="dashboard title")
    rep.add_argument("--json", action="store_true", help="print a JSON summary instead of the table")
    rep.add_argument("--fail-on-drop", action="store_true", help="exit with code 1 if any series has a drop")
    rep.set_defaults(func=cmd_report)

    demo = sub.add_parser("demo", help="offline demo with synthetic data: run, report and open the dashboard")
    demo.add_argument("--out", default="nerfwatch-demo", help="folder for demo results and site (default: %(default)s)")
    demo.add_argument("--days", type=int, default=30, help="simulated days (default: %(default)s)")
    demo.add_argument("--end", help="last simulated day, YYYY-MM-DD (default: today)")
    demo.add_argument("--repeats", type=int, default=3, help="attempts per task per day (default: %(default)s)")
    demo.add_argument("--no-open", action="store_true", help="do not open the dashboard in a browser")
    demo.add_argument("--assets", metavar="DIR", help=argparse.SUPPRESS)
    demo.set_defaults(func=cmd_demo)

    suite = sub.add_parser("suite", help="list, show, validate or hash the test suite")
    suite.add_argument("action", choices=["list", "show", "validate", "hash"])
    suite.add_argument("task_id", nargs="?", help="task id for 'show'")
    suite.add_argument("--suite", default=LATEST, choices=VERSIONS)
    suite.add_argument("--category", choices=CATEGORIES, help="filter 'list'")
    suite.add_argument("--reveal", action="store_true", help="'show' also prints hidden unit tests")
    suite.set_defaults(func=cmd_suite)

    prov = sub.add_parser("providers", help="list providers and the environment variables they read")
    prov.set_defaults(func=cmd_providers)
    return parser


def main(argv=None) -> int:
    _stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    try:
        return args.func(args)
    except ConfigError as exc:
        _err(str(exc))
        return 2
    except KeyError as exc:
        _err(f"not found: {exc}")
        return 2
    except KeyboardInterrupt:
        _err("interrupted; results written so far are kept")
        return 130
