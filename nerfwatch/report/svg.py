"""Dependency-free SVG line charts with confidence bands, a baseline and drop markers.

Colors come from CSS custom properties, so the same markup follows light and dark
mode inside the HTML dashboard and in the standalone files.
"""

from __future__ import annotations

import math
from datetime import date
from html import escape

LIGHT = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
DARK = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#0ca30c", "#9085e9", "#e66767"]


def css_vars() -> str:
    light = "".join(f"--s{i + 1}:{c};" for i, c in enumerate(LIGHT))
    dark = "".join(f"--s{i + 1}:{c};" for i, c in enumerate(DARK))
    return (
        ".nw{--surface:#fcfcfb;--surface2:#f4f3f0;--text:#0b0b0b;--text2:#52514e;--muted:#7d7c77;"
        "--grid:#e6e5e1;--band:#efeeea;--critical:#d03b3b;--warning:#c98a00;--good:#0b8a0b;" + light + "}"
        "@media (prefers-color-scheme: dark){.nw{--surface:#1a1a19;--surface2:#222221;--text:#f0efec;"
        "--text2:#c3c2b7;--muted:#96958d;--grid:#30302d;--band:#262624;--critical:#e05252;--warning:#fab219;"
        "--good:#0ca30c;" + dark + "}}"
    )


CHART_CSS = (
    ".nw text{font-family:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;fill:var(--text2)}"
    ".nw .t{font-size:13px;font-weight:600;fill:var(--text)}.nw .ax{font-size:11px}.nw .lab{font-size:11.5px;"
    "font-weight:600}.nw .wm{font-size:10.5px;font-weight:700;letter-spacing:.08em;fill:var(--critical)}"
    ".nw .grid{stroke:var(--grid);stroke-width:1}.nw .bl{stroke:var(--muted);stroke-width:1.2;"
    "stroke-dasharray:4 4}.nw .hit{fill:transparent}.nw .hit:hover{fill:var(--text);fill-opacity:.05}"
)


def pct(value: float) -> str:
    return f"{value * 100:.0f}%"


def compact_number(value: float) -> str:
    if value >= 10000:
        return f"{value / 1000:.0f}k"
    if value >= 1000:
        return f"{value / 1000:.1f}k"
    return f"{value:.0f}"


def _nice_step(span: float, target: int = 5) -> float:
    raw = span / max(1, target)
    magnitude = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    for mult in (1, 2, 2.5, 5, 10):
        if raw <= mult * magnitude:
            return mult * magnitude
    return 10 * magnitude


def _days(series) -> list[date]:
    found = sorted({date.fromisoformat(p["day"]) for s in series for p in s["points"]})
    return found


def line_chart(series: list[dict], *, width: int = 760, height: int = 300, title: str = "",
               subtitle: str = "", baseline: dict | None = None, kind: str = "score",
               y_range: tuple[float, float] | None = None, compact: bool = False,
               watermark: str = "", direct_labels: bool = True, interactive: bool = False,
               standalone: bool = False, aria: str = "") -> str:
    """series: [{"name", "slot", "points": [{"day", "y", "lo"?, "hi"?, "flag"?, "tip"?}]}]."""
    days = _days(series)
    multi = len(series) > 1
    legend_y = (56 if subtitle else 40) if multi and not compact else None
    if compact:
        top = 24
    else:
        top = (legend_y + 14) if legend_y else (54 if subtitle else 34)
    if multi and direct_labels and not compact:
        longest = max(len(s.get("short") or s["name"]) for s in series)
        right = int(min(220, 18 + 6.9 * longest))
    else:
        right = 10 if compact else 18
    left = 40 if compact else 48
    bottom = 22 if compact else 28
    plot_w = width - left - right
    plot_h = height - top - bottom
    first = days[0] if days else date.today()
    span = max(1, (days[-1] - first).days) if days else 1

    def x(day: str) -> float:
        if len(days) <= 1:
            return left + plot_w / 2
        return left + (date.fromisoformat(day) - first).days / span * plot_w

    values = [v for s in series for p in s["points"] for v in (p.get("lo"), p.get("y"), p.get("hi")) if v is not None]
    if kind == "score":
        if y_range:
            y_lo, y_hi = y_range
        else:
            low = min(values) if values else 0.0
            y_lo = max(0.0, math.floor((low - 0.03) * 10) / 10)
            y_hi = 1.0
            if y_hi - y_lo < 0.3:
                y_lo = max(0.0, y_hi - 0.3)
        fmt = pct
    else:
        y_lo = 0.0
        y_hi = (max(values) if values else 1.0) * 1.15 or 1.0
        fmt = compact_number
    step = _nice_step(y_hi - y_lo, 3 if compact else 5)
    if kind != "score":
        y_hi = math.ceil(y_hi / step) * step

    def y(value: float) -> float:
        return top + (1 - (value - y_lo) / (y_hi - y_lo)) * plot_h

    out = []
    if standalone:
        out.append(f'<svg xmlns="http://www.w3.org/2000/svg" class="nw" width="{width}" height="{height}" '
                   f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(aria or title)}">')
        out.append(f"<style>{css_vars()}{CHART_CSS}</style>")
        out.append(f'<rect width="{width}" height="{height}" rx="8" fill="var(--surface)"/>')
    else:
        out.append(f'<svg class="nw chart" viewBox="0 0 {width} {height}" role="img" '
                   f'aria-label="{escape(aria or title)}" preserveAspectRatio="xMinYMin meet">')
    if title:
        out.append(f'<text class="t" x="{left}" y="{16 if compact else 20}">{escape(title)}</text>')
    if subtitle and not compact:
        out.append(f'<text class="ax" x="{left}" y="38">{escape(subtitle)}</text>')
    if watermark:
        out.append(f'<text class="wm" x="{width - 12}" y="{16 if compact else 20}" text-anchor="end">'
                   f'{escape(watermark)}</text>')

    if baseline and days:
        bx0 = max(left, x(baseline["from"]) - (plot_w / span / 2 if len(days) > 1 else 0))
        bx1 = min(left + plot_w, x(baseline["to"]) + (plot_w / span / 2 if len(days) > 1 else 0))
        out.append(f'<rect x="{bx0:.1f}" y="{top}" width="{max(1.0, bx1 - bx0):.1f}" height="{plot_h}" '
                   f'fill="var(--band)"/>')
        if not compact:
            out.append(f'<text class="ax" x="{bx0 + 4:.1f}" y="{top + 13}">baseline</text>')

    tick = y_lo
    while tick <= y_hi + 1e-9:
        ty = y(tick)
        out.append(f'<line class="grid" x1="{left}" x2="{left + plot_w}" y1="{ty:.1f}" y2="{ty:.1f}"/>')
        out.append(f'<text class="ax" x="{left - 6}" y="{ty + 4:.1f}" text-anchor="end">{fmt(tick)}</text>')
        tick += step

    if days:
        count = min(len(days), 3 if compact else 6)
        picks = sorted({days[round(i * (len(days) - 1) / max(1, count - 1))] for i in range(count)})
        for i, d in enumerate(picks):
            label = d.strftime("%b %d") if not compact else d.strftime("%m-%d")
            anchor = "middle"
            if len(picks) > 1 and i == 0:
                anchor = "start"
            elif len(picks) > 1 and i == len(picks) - 1:
                anchor = "end"
            out.append(f'<text class="ax" x="{x(d.isoformat()):.1f}" y="{height - 8}" text-anchor="{anchor}">'
                       f'{label}</text>')

    if baseline and baseline.get("y") is not None:
        by = y(baseline["y"])
        out.append(f'<line class="bl" x1="{left}" x2="{left + plot_w}" y1="{by:.1f}" y2="{by:.1f}"/>')

    for s in series:
        color = f"var(--s{s.get('slot', 0) % 8 + 1})"
        pts = [p for p in s["points"] if p.get("y") is not None]
        band = [p for p in pts if p.get("lo") is not None and p.get("hi") is not None]
        if len(band) > 1:
            upper = " ".join(f"{x(p['day']):.1f},{y(p['hi']):.1f}" for p in band)
            lower = " ".join(f"{x(p['day']):.1f},{y(p['lo']):.1f}" for p in reversed(band))
            out.append(f'<polygon points="{upper} {lower}" fill="{color}" fill-opacity="0.14"/>')
        elif len(band) == 1:
            p = band[0]
            out.append(f'<line x1="{x(p["day"]):.1f}" x2="{x(p["day"]):.1f}" y1="{y(p["hi"]):.1f}" '
                       f'y2="{y(p["lo"]):.1f}" stroke="{color}" stroke-opacity="0.35" stroke-width="6"/>')
        if len(pts) > 1:
            path = " ".join(f"{'M' if i == 0 else 'L'}{x(p['day']):.1f},{y(p['y']):.1f}" for i, p in enumerate(pts))
            out.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2" '
                       f'stroke-linejoin="round" stroke-linecap="round"/>')
        for p in pts:
            px, py = x(p["day"]), y(p["y"])
            flag = p.get("flag")
            tip = f"<title>{escape(p['tip'])}</title>" if p.get("tip") else ""
            if flag == "drop":
                r = 6 if not compact else 5
                out.append(f'<path d="M{px - r:.1f},{py - r * 0.75:.1f} L{px + r:.1f},{py - r * 0.75:.1f} '
                           f'L{px:.1f},{py + r:.1f} Z" fill="var(--critical)" stroke="var(--surface)" '
                           f'stroke-width="2">{tip}</path>')
            elif flag == "possible drop":
                r = 5.5 if not compact else 4.5
                out.append(f'<path d="M{px - r:.1f},{py - r * 0.75:.1f} L{px + r:.1f},{py - r * 0.75:.1f} '
                           f'L{px:.1f},{py + r:.1f} Z" fill="var(--surface)" stroke="var(--warning)" '
                           f'stroke-width="2">{tip}</path>')
            elif not compact:
                out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.5" fill="{color}" stroke="var(--surface)" '
                           f'stroke-width="1.5">{tip}</circle>')
    if multi and direct_labels and not compact:
        ends = []
        for s in series:
            pts = [p for p in s["points"] if p.get("y") is not None]
            if pts:
                ends.append([y(pts[-1]["y"]) + 4, x(pts[-1]["day"]) + 10, s.get("short") or s["name"]])
        ends.sort()
        for i in range(1, len(ends)):  # keep labels at least 14px apart
            ends[i][0] = max(ends[i][0], ends[i - 1][0] + 14)
        for ly_, lx_, name in ends:
            out.append(f'<text class="lab" x="{lx_:.1f}" y="{ly_:.1f}" style="fill:var(--text)">{escape(name)}</text>')

    if legend_y:
        lx = left
        ly = legend_y
        for s in series:
            color = f"var(--s{s.get('slot', 0) % 8 + 1})"
            label = escape(s["name"])
            out.append(f'<line x1="{lx}" x2="{lx + 14}" y1="{ly - 4}" y2="{ly - 4}" stroke="{color}" '
                       f'stroke-width="3" stroke-linecap="round"/>')
            out.append(f'<text class="ax" x="{lx + 19}" y="{ly}" style="fill:var(--text)">{label}</text>')
            lx += 32 + 6.6 * len(s["name"])

    if interactive and days:
        cols = sorted({p["day"] for s in series for p in s["points"]})
        half = plot_w / span / 2 if len(days) > 1 else plot_w / 2
        for d in cols:
            tips = [p.get("tip") for s in series for p in s["points"] if p["day"] == d and p.get("tip")]
            if not tips:
                continue
            cx = x(d)
            x0 = max(left, cx - half)
            x1 = min(left + plot_w, cx + half)
            out.append(f'<rect class="hit" x="{x0:.1f}" y="{top}" width="{max(1.0, x1 - x0):.1f}" '
                       f'height="{plot_h}" data-tip="{escape(chr(10).join(tips))}"/>')
    out.append("</svg>")
    return "".join(out)


def badge(label: str, message: str, status: str) -> str:
    colors = {"drop": "#d03b3b", "possible drop": "#b07800", "ok": "#0b7a0b", "improved": "#0b7a0b",
              "baseline": "#6b6a66"}
    color = colors.get(status, "#6b6a66")
    lw = 7 * len(label) + 12
    mw = 7 * len(message) + 12
    total = lw + mw
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total}" height="20" role="img" '
        f'aria-label="{escape(label)}: {escape(message)}"><title>{escape(label)}: {escape(message)}</title>'
        f'<rect width="{lw}" height="20" rx="3" fill="#555"/><rect x="{lw}" width="{mw}" height="20" rx="3" '
        f'fill="{color}"/><rect x="{lw}" width="4" height="20" fill="{color}"/>'
        f'<g fill="#fff" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11">'
        f'<text x="6" y="14">{escape(label)}</text><text x="{lw + 6}" y="14">{escape(message)}</text></g></svg>'
    )


def terminal_svg(lines: list[str], title: str = "") -> str:
    """Render captured terminal output as an SVG 'screenshot' (dark, monospace)."""
    char_w, line_h = 7.25, 18
    cols = max((len(line) for line in lines), default=20)
    width = int(cols * char_w + 36)
    height = len(lines) * line_h + 58
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="{escape(title)}">',
        f'<rect width="{width}" height="{height}" rx="9" fill="#1b1c1f"/>',
        '<circle cx="18" cy="17" r="5" fill="#ff5f57"/><circle cx="34" cy="17" r="5" fill="#febc2e"/>'
        '<circle cx="50" cy="17" r="5" fill="#28c840"/>',
        f'<text x="{width / 2:.0f}" y="21" text-anchor="middle" fill="#9a9ca3" font-size="12" '
        f'font-family="system-ui,-apple-system,Segoe UI,sans-serif">{escape(title)}</text>',
    ]
    for i, line in enumerate(lines):
        color = "#e4e5e9"
        if line.startswith("$"):
            color = "#7ec7ff"
        elif "DROP" in line:
            color = "#ff7b72"
        elif line.startswith("SYNTHETIC"):
            color = "#f2b84b"
        elif line.rstrip().endswith(" ok"):
            color = "#7ee787"
        out.append(f'<text x="18" y="{48 + i * line_h}" fill="{color}" font-size="12" xml:space="preserve" '
                   f'font-family="ui-monospace,SFMono-Regular,Consolas,Menlo,monospace">{escape(line)}</text>')
    out.append("</svg>")
    return "".join(out)
