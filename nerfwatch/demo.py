"""`nerfwatch demo`: an offline end-to-end run on synthetic data.

Two mock "models" answer the real suite every simulated day; one of them gets
worse on day 21. Real graders, the real statistics and the real report run on
the result. Every record is marked synthetic and the dashboard says so.
"""

from __future__ import annotations

import io
import shutil
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from .graders import GradeCache
from .providers import make_provider
from .report import ReportSettings, build_report, comparison_chart, render_text
from .runner import Progress, RunSettings, run_series
from .suite import load_suite
from .util import slugify, utc_now

DEMO_A = "mock model A (steady)"
DEMO_B = "mock model B (worse from day 21)"


def demo_series(start: date, switch_after: int = 20) -> list[tuple[str, str]]:
    switch = start + timedelta(days=switch_after)
    return [("mock:good", DEMO_A), (f"mock:good>nerfed@{switch.isoformat()}", DEMO_B)]


class _Clock:
    def __init__(self, start: datetime):
        self.now = start

    def __call__(self) -> datetime:
        self.now += timedelta(seconds=2)
        return self.now


def make_demo(out_dir, days: int = 30, end: date | None = None, repeats: int = 3, log=print) -> dict:
    out = Path(out_dir)
    results = out / "results"
    end = end or utc_now().date()
    start = end - timedelta(days=days - 1)
    series = demo_series(start)
    for _, label in series:  # only ever remove the demo's own folders
        shutil.rmtree(results / slugify(label), ignore_errors=True)
    suite = load_suite()
    cache = GradeCache()
    settings = RunSettings(repeats=repeats, concurrency=1, results_dir=results, save_responses="failed")
    for offset in range(days):
        day = start + timedelta(days=offset)
        for i, (spec, label) in enumerate(series):
            clock = _Clock(datetime.combine(day, time(6, 0), tzinfo=timezone.utc) + timedelta(minutes=30 * i))
            provider = make_provider(spec)
            run_id = f"{day.strftime('%Y%m%d')}T0600Z-demo{i}"
            run_series(provider, spec, label, suite, settings, clock=clock, grade_cache=cache,
                       progress=Progress(label, 0, stream=io.StringIO()), run_id=run_id)
        if log and (offset + 1) % 10 == 0:
            log(f"  simulated {offset + 1}/{days} days")
    report = build_report(results, out / "site", ReportSettings(), title="nerfwatch demo (synthetic data)")
    return report


def write_assets(report: dict, folder) -> list[Path]:
    """The README visuals: the comparison chart and the terminal summary, both from a demo run."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    chart = comparison_chart(
        report, title="Daily pass rate on suite v1, two mock models",
        subtitle="Synthetic demo data from `nerfwatch demo`. Band: 95% interval. Shaded: baseline days. "
                 "▽ significant on one day, ▼ confirmed drop.",
        watermark="SYNTHETIC DEMO DATA",
    )
    from .report.svg import terminal_svg

    command = "$ nerfwatch report --results nerfwatch-demo/results --no-html"
    terminal = terminal_svg([command] + render_text(report).splitlines(),
                            title="nerfwatch report (synthetic demo data)")
    paths = [folder / "demo-chart.svg", folder / "demo-report.svg"]
    paths[0].write_text(chart, encoding="utf-8", newline="\n")
    paths[1].write_text(terminal, encoding="utf-8", newline="\n")
    return paths
