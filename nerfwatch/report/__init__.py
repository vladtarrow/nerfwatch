"""Build the static report: index.html, data.json, per-series SVG charts and badges."""

from __future__ import annotations

import json
from pathlib import Path

from ..util import slugify
from .analysis import ReportSettings, analyze, load_records
from .html import overall_chart, render_html
from .svg import badge, line_chart
from .text import render_text

__all__ = ["ReportSettings", "build_report", "comparison_chart", "render_text"]


def comparison_chart(report: dict, *, width: int = 820, height: int = 330, title: str = "", subtitle: str = "",
                     watermark: str = "") -> str:
    """All series in one standalone SVG chart (used for the README visual)."""
    series = []
    baseline = None
    for slot, s in enumerate(report["series"][:3]):  # three slots stay distinguishable for colour-blind readers
        points = [{"day": r["day"], "y": r["score"], "lo": r["lo"], "hi": r["hi"],
                   "flag": r.get("flags", {}).get("overall")}
                  for r in s["days"] if r["score"] is not None]
        series.append({"name": s["name"], "short": s["name"].split(" (")[0], "slot": slot, "points": points})
        if baseline is None and s["latest"].get("baseline"):
            baseline = {"from": s["latest"]["baseline"]["from"], "to": s["latest"]["baseline"]["to"]}
    return line_chart(series, width=width, height=height, title=title, subtitle=subtitle, baseline=baseline,
                      standalone=True, watermark=watermark, aria=title)


def _badge_for(s: dict) -> str:
    day = s["days"][-1]
    status = s["latest"]["status"]
    score = "n/a" if day["score"] is None else f"{day['score'] * 100:.0f}%"
    message = {"drop": f"{score} drop", "possible drop": f"{score} possible drop", "improved": f"{score} up",
               "ok": f"{score} ok", "baseline": f"{score} baseline"}.get(status, score)
    return badge(s["name"], message, status)


def build_report(results_dir, out_dir=None, settings: ReportSettings | None = None, title: str = "nerfwatch") -> dict:
    records, warnings = load_records(results_dir)
    report = analyze(records, settings)
    report["warnings"] = warnings[:50]
    if out_dir:
        out = Path(out_dir)
        (out / "charts").mkdir(parents=True, exist_ok=True)
        (out / "badges").mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(render_html(report, title), encoding="utf-8", newline="\n")
        (out / "data.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n",
                                       encoding="utf-8", newline="\n")
        for s in report["series"]:
            slug = slugify(s["name"])
            mark = "SYNTHETIC DEMO DATA" if s.get("synthetic") else ""
            chart = overall_chart(s, standalone=True, interactive=False, watermark=mark)
            (out / "charts" / f"{slug}.svg").write_text(chart, encoding="utf-8", newline="\n")
            (out / "badges" / f"{slug}.svg").write_text(_badge_for(s), encoding="utf-8", newline="\n")
        (out / ".nojekyll").write_text("", encoding="utf-8")
    return report
