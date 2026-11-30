"""Plain-text summary for the terminal and CI logs. ASCII only: Windows consoles and
redirected output often use a legacy code page."""

from __future__ import annotations

MINUS = "-"


def fmt_pct(value) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def fmt_pt(value, signed: bool = True) -> str:
    if value is None:
        return "n/a"
    points = value * 100
    sign = "+" if points > 0.05 else (MINUS if points < -0.05 else "")
    return f"{sign}{abs(points):.1f} pt" if signed else f"{abs(points):.1f} pt"


def fmt_p(value) -> str:
    if value is None:
        return "n/a"
    if value < 0.0001:
        return "<0.0001"
    if value < 0.01:
        return f"{value:.4f}"
    return f"{value:.2f}"


def status_text(series: dict) -> str:
    latest = series["latest"]
    status = latest["status"]
    if status == "baseline":
        days = len(series["days"])
        return f"collecting baseline ({days} day{'s' if days != 1 else ''})"
    scopes = latest.get("scopes", {})
    flagged = [s for s, v in scopes.items() if v["flag"] == status]
    where = ", ".join(flagged)
    if status == "drop":
        streak = latest.get("consecutive_drop_days", 0)
        when = f" for {streak} days" if streak > 1 else ""
        return f"DROP{when}: {where}"
    if status == "possible drop":
        return f"possible drop, not yet confirmed: {where}"
    if status == "improved":
        return f"improved: {where}"
    return "ok"


def _cut(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 3] + "..."


def render_text(report: dict, results_dir: str = "results") -> str:
    lines = []
    series = report["series"]
    if not series:
        return f"nerfwatch report: no results found in {results_dir}/ yet. Run `nerfwatch run --model ...` first."
    suites = sorted({f"suite {s['suite']} ({s['tasks']} tasks)" for s in series})
    first = min(s["first_day"] for s in series)
    last = max(s["last_day"] for s in series)
    lines.append(f"nerfwatch report: {', '.join(suites)}, {len(series)} series, {first} to {last}")
    settings = report["settings"]
    lines.append(
        f"baseline: {settings['baseline']} {settings['baseline_days']} days; window: last {settings['window_days']} "
        f"day(s); a drop needs Holm-adjusted p < {settings['alpha']} and at least {settings['min_drop'] * 100:g} pt "
        f"on {settings['confirm_days']} consecutive days"
    )
    if report.get("synthetic"):
        lines.append("SYNTHETIC DEMO DATA: produced by a mock model, not measurements of any real model.")
    lines.append("")
    width = max(12, min(34, max(len(s["name"]) for s in series)))
    header = f"{'series':<{width}}  {'last day':<10}  {'score [95% CI]':<21}  {'vs baseline [95% CI]':<26}  {'p':<8}  status"
    lines.append(header)
    lines.append("-" * len(header))
    for s in series:
        day = s["days"][-1]
        score = f"{fmt_pct(day['score'])} [{day['lo'] * 100:.1f}, {day['hi'] * 100:.1f}]"
        overall = s["latest"].get("scopes", {}).get("overall")
        if overall:
            ci = overall.get("ci")
            ci_text = f" [{ci[0] * 100:+.1f}, {ci[1] * 100:+.1f}]" if ci else ""
            delta = fmt_pt(overall["delta"]) + ci_text
            p = fmt_p(overall["p_drop"])
        else:
            delta, p = "-", "-"
        lines.append(f"{_cut(s['name'], width):<{width}}  {day['day']:<10}  {score:<21}  {delta:<26}  {p:<8}  "
                     f"{status_text(s)}")
    return "\n".join(lines)
