"""The static dashboard: one self-contained HTML file, no external requests."""

from __future__ import annotations

from html import escape

from .. import __version__
from ..util import slugify
from .svg import CHART_CSS, css_vars, line_chart
from .text import fmt_p, fmt_pct

MINUS = "−"

PAGE_CSS = """
*{box-sizing:border-box}
body.nw{margin:0;background:var(--surface);color:var(--text);font:15px/1.5 system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}
main{max-width:1120px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:19px;margin:0}h3{font-size:15px;margin:18px 0 6px}
a{color:var(--s1)}code{font-size:13px;background:var(--surface2);padding:1px 5px;border-radius:4px}
.sub{color:var(--text2);margin:0 0 18px}
.banner{border:2px solid var(--critical);border-radius:8px;padding:10px 14px;margin:0 0 18px;font-weight:600}
table{border-collapse:collapse;width:100%;font-size:13.5px;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--grid);vertical-align:top}
th{color:var(--text2);font-weight:600}
td.num,th.num{text-align:right}
.card{border:1px solid var(--grid);border-radius:10px;padding:18px;margin:22px 0;background:var(--surface)}
.head{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
.meta{color:var(--text2);font-size:13px;margin:6px 0 10px}
.pill{display:inline-block;border-radius:999px;padding:2px 10px;font-size:13px;font-weight:600;border:1.5px solid}
.pill.drop{color:var(--critical);border-color:var(--critical)}
.pill.possible{color:var(--warning);border-color:var(--warning)}
.pill.ok,.pill.improved{color:var(--good);border-color:var(--good)}
.pill.baseline{color:var(--text2);border-color:var(--muted)}
.chart{width:100%;height:auto;display:block}
.multiples{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:10px;margin-top:6px}
.cols{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);gap:18px;margin-top:8px}
@media (max-width:820px){.cols{grid-template-columns:1fr}}
details{margin-top:12px}summary{cursor:pointer;color:var(--text2);font-weight:600}
.note{color:var(--text2);font-size:13px}
.tip{position:fixed;z-index:10;pointer-events:none;background:var(--surface);color:var(--text);
border:1px solid var(--grid);border-radius:6px;padding:6px 9px;font-size:12.5px;white-space:pre-line;
box-shadow:0 2px 10px rgba(0,0,0,.18);max-width:340px}
footer{color:var(--text2);font-size:13px;margin-top:30px;border-top:1px solid var(--grid);padding-top:14px}
"""

SCRIPT = """
(function(){var tip=document.getElementById('tip');
document.addEventListener('mouseover',function(e){var t=e.target.closest&&e.target.closest('[data-tip]');
if(!t){tip.hidden=true;return;}tip.textContent=t.getAttribute('data-tip');tip.hidden=false;});
document.addEventListener('mousemove',function(e){if(tip.hidden)return;var x=e.clientX+14,y=e.clientY+14;
if(x+tip.offsetWidth>window.innerWidth-8)x=e.clientX-tip.offsetWidth-14;
if(y+tip.offsetHeight>window.innerHeight-8)y=e.clientY-tip.offsetHeight-14;
tip.style.left=x+'px';tip.style.top=y+'px';});})();
"""

SHORT = {"drop": ("drop", "▼ drop"), "possible drop": ("possible", "▽ possible"),
         "ok": ("ok", "ok"), "improved": ("improved", "▲ improved"), "baseline": ("baseline", "baseline")}

PILLS = {
    "drop": ("drop", "▼ significant drop"),
    "possible drop": ("possible", "▽ possible drop, not yet confirmed"),
    "ok": ("ok", "✓ no significant change"),
    "improved": ("improved", "▲ improved"),
    "baseline": ("baseline", "● collecting baseline"),
}


def pt(value) -> str:
    if value is None:
        return "n/a"
    points = value * 100
    sign = "+" if points > 0.05 else (MINUS if points < -0.05 else "")
    return f"{sign}{abs(points):.1f} pt"


def ci_pt(ci) -> str:
    if not ci:
        return ""
    lo, hi = (f"{v * 100:+.1f}".replace("-", MINUS) for v in ci)
    return f"[{lo}, {hi}]"


def _tip_day(row: dict) -> str:
    parts = [f"{row['day']}: {fmt_pct(row['score'])} [{row['lo'] * 100:.1f}, {row['hi'] * 100:.1f}]",
             f"{row['n']} graded attempts, {row['errors']} errors"]
    if row.get("delta") is not None:
        parts.append(f"vs baseline {pt(row['delta'])}, p = {fmt_p(row.get('p_drop'))}")
    for flag in ("drop", "possible drop"):
        scopes = [scope for scope, value in row.get("flags", {}).items() if value == flag]
        if scopes:
            parts.append(f"{flag}: {', '.join(scopes)}")
    if row.get("tokens_median") is not None:
        parts.append(f"median output tokens {row['tokens_median']:.0f}")
    return "\n".join(parts)


def overall_chart(series: dict, *, standalone: bool = False, interactive: bool = True, width: int = 760,
                  height: int = 300, watermark: str = "") -> str:
    latest = series["latest"]
    baseline = None
    if latest.get("baseline"):
        overall = latest.get("scopes", {}).get("overall", {})
        baseline = {"from": latest["baseline"]["from"], "to": latest["baseline"]["to"], "y": overall.get("base")}
    points = [{"day": r["day"], "y": r["score"], "lo": r["lo"], "hi": r["hi"],
               "flag": r.get("flags", {}).get("overall"), "tip": _tip_day(r)}
              for r in series["days"] if r["score"] is not None]
    return line_chart(
        [{"name": series["name"], "slot": 0, "points": points}],
        width=width, height=height, title="Overall pass rate per day",
        subtitle="band: 95% interval; shaded: baseline days; dashed: baseline mean; "
                 "▽ significant once, ▼ confirmed drop",
        baseline=baseline, interactive=interactive, standalone=standalone, watermark=watermark,
        aria=f"Daily overall pass rate for {series['name']}",
    )


def category_charts(series: dict) -> str:
    out = []
    latest = series["latest"]
    scopes = latest.get("scopes", {})
    for cat in series["categories"]:
        points = []
        for r in series["days"]:
            c = r["categories"].get(cat)
            if not c or c["score"] is None:
                continue
            flag = r.get("flags", {}).get(cat)
            points.append({"day": r["day"], "y": c["score"], "lo": c["lo"], "hi": c["hi"], "flag": flag,
                           "tip": f"{cat} {r['day']}: {fmt_pct(c['score'])} ({c['k']}/{c['n']})"})
        baseline = None
        if latest.get("baseline") and cat in scopes:
            baseline = {"from": latest["baseline"]["from"], "to": latest["baseline"]["to"], "y": scopes[cat]["base"]}
        title = cat.replace("_", " ")
        if cat in scopes:
            title += f"  {pt(scopes[cat]['delta'])}"
        out.append(line_chart([{"name": cat, "slot": 0, "points": points}], width=240, height=132, title=title,
                              baseline=baseline, compact=True, interactive=True, y_range=(0.0, 1.0),
                              aria=f"Daily pass rate for {cat}"))
    return "".join(out)


def token_chart(series: dict) -> str:
    points = [{"day": r["day"], "y": r["tokens_median"],
               "tip": f"{r['day']}: median {r['tokens_median']:.0f} output tokens per reply"}
              for r in series["days"] if r.get("tokens_median") is not None]
    if not points:
        return '<p class="note">No token counts were reported.</p>'
    return line_chart([{"name": "tokens", "slot": 6, "points": points}], width=420, height=220,
                      title="Median output tokens per reply", kind="count", interactive=True,
                      aria="Median output tokens per reply per day")


def _scope_table(series: dict) -> str:
    latest = series["latest"]
    scopes = latest.get("scopes")
    if not scopes:
        return '<p class="note">A drop test starts once there is a baseline day and a later day.</p>'
    rows = []
    for name, s in scopes.items():
        cls, label = SHORT.get(s["flag"], ("ok", s["flag"]))
        rows.append(
            f"<tr><td>{escape(name.replace('_', ' '))}</td><td class='num'>{fmt_pct(s['base'])}</td>"
            f"<td class='num'>{fmt_pct(s['cur'])}</td><td class='num'>{pt(s['delta'])} {ci_pt(s.get('ci'))}</td>"
            f"<td class='num'>{fmt_p(s['p_drop'])}</td><td class='num'>{fmt_p(s['p_drop_holm'])}</td>"
            f"<td><span class='pill {cls}'>{label}</span></td></tr>"
        )
    b, w = latest["baseline"], latest["window"]
    caption = (f"Baseline {b['from']} to {b['to']} ({b['days']} days) against the latest window "
               f"{w['from']} to {w['to']}. Tasks present in both only; p is one-sided for a drop.")
    return (f"<p class='note'>{escape(caption)}</p><table><thead><tr><th>scope</th><th class='num'>baseline</th>"
            "<th class='num'>latest</th><th class='num'>change [95% CI]</th><th class='num'>p</th>"
            "<th class='num'>p (Holm)</th><th>verdict</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>")


def _task_table(series: dict) -> str:
    changes = series["latest"].get("task_changes") or []
    if not changes:
        return "<p class='note'>No task scored lower than in the baseline.</p>"
    rows = "".join(
        f"<tr><td><code>{escape(c['task'])}</code></td><td class='num'>{fmt_pct(c['base'])} "
        f"<span class='note'>(n={c['base_n']})</span></td><td class='num'>{fmt_pct(c['cur'])} "
        f"<span class='note'>(n={c['cur_n']})</span></td><td class='num'>{pt(c['delta'])}</td></tr>"
        for c in changes
    )
    return ("<table><thead><tr><th>task</th><th class='num'>baseline</th><th class='num'>latest</th>"
            "<th class='num'>change</th></tr></thead><tbody>" + rows + "</tbody></table>")


def _day_table(series: dict) -> str:
    rows = []
    for r in reversed(series["days"]):
        delta = pt(r["delta"]) if r.get("delta") is not None else ""
        p_value = fmt_p(r["p_drop"]) if r.get("p_drop") is not None else ""
        tokens = "" if r.get("tokens_median") is None else f"{r['tokens_median']:.0f}"
        served = escape(", ".join(r.get("served_models", [])))
        rows.append(
            f"<tr><td>{r['day']}</td><td class='num'>{r['n']}</td><td class='num'>{r['errors']}</td>"
            f"<td class='num'>{fmt_pct(r['score'])}</td><td class='num'>[{r['lo'] * 100:.1f}, {r['hi'] * 100:.1f}]</td>"
            f"<td class='num'>{delta}</td><td class='num'>{p_value}</td><td>{escape(r.get('flag', ''))}</td>"
            f"<td class='num'>{tokens}</td><td>{served}</td></tr>"
        )
    return ("<table><thead><tr><th>day</th><th class='num'>graded</th><th class='num'>errors</th>"
            "<th class='num'>score</th><th class='num'>95% CI</th><th class='num'>vs baseline</th>"
            "<th class='num'>p</th><th>flag</th><th class='num'>median out tokens</th><th>served model</th></tr>"
            "</thead><tbody>" + "".join(rows) + "</tbody></table>")


def _series_section(series: dict) -> str:
    latest = series["latest"]
    cls, label = PILLS.get(latest["status"], ("ok", latest["status"]))
    extra = ""
    if latest["status"] == "drop" and latest.get("consecutive_drop_days", 0) > 1:
        extra = f" for {latest['consecutive_drop_days']} days"
    tokens = latest.get("tokens") or {}
    token_note = ""
    if tokens.get("change_pct") is not None:
        token_note = (f"Median output tokens: {tokens['base_median']:.0f} in the baseline, "
                      f"{tokens['cur_median']:.0f} now ({tokens['change_pct']:+.0f}%).").replace("-", MINUS)
    served = sorted({m for r in series["days"] for m in r.get("served_models", [])})
    served_by = sorted({m for r in series["days"] for m in r.get("served_by", [])})
    meta = [f"provider <code>{escape(series['provider'] or '')}</code>", f"model <code>{escape(series['model'] or '')}</code>",
            f"suite {escape(series['suite'])} ({series['tasks']} tasks)", f"{series['runs']} runs",
            f"{series['first_day']} to {series['last_day']}"]
    if served:
        meta.append("served as " + ", ".join(f"<code>{escape(m)}</code>" for m in served[:4]))
    if served_by:
        meta.append("upstream " + ", ".join(escape(m) for m in served_by[:6]))
    if latest.get("error_rate"):
        meta.append(f"errors in latest window {latest['error_rate'] * 100:.1f}%")
    notes = "".join(f"<li><b>{escape(a['day'])}</b>: {escape(a['text'])}</li>" for a in series.get("annotations", []))
    synthetic = (" <span class='pill drop'>synthetic demo data</span>" if series.get("synthetic") else "")
    return f"""
<section class="card" id="{escape(slugify(series['name']))}">
  <div class="head"><h2>{escape(series['name'])}</h2><span class="pill {cls}">{label}{extra}</span>{synthetic}</div>
  <p class="meta">{' · '.join(meta)}</p>
  {overall_chart(series)}
  <h3>By category</h3>
  <div class="multiples">{category_charts(series)}</div>
  <div class="cols">
    <div><h3>Latest window against the baseline</h3>{_scope_table(series)}</div>
    <div>{token_chart(series)}<p class="note">{escape(token_note)} Fewer output tokens with a lower score can
    mean the model is spending less effort.</p></div>
  </div>
  {'<h3>Changes noticed</h3><ul class="note">' + notes + '</ul>' if notes else ''}
  <details><summary>Tasks that scored lower than in the baseline</summary>{_task_table(series)}</details>
  <details><summary>Daily numbers (table view)</summary>{_day_table(series)}</details>
</section>"""


def _summary(report: dict) -> str:
    rows = []
    for s in report["series"]:
        day = s["days"][-1]
        overall = s["latest"].get("scopes", {}).get("overall")
        cls, label = PILLS.get(s["latest"]["status"], ("ok", s["latest"]["status"]))
        rows.append(
            f"<tr><td><a href='#{escape(slugify(s['name']))}'>{escape(s['name'])}</a></td><td>{day['day']}</td>"
            f"<td class='num'>{fmt_pct(day['score'])} [{day['lo'] * 100:.1f}, {day['hi'] * 100:.1f}]</td>"
            f"<td class='num'>{pt(overall['delta']) + ' ' + ci_pt(overall.get('ci')) if overall else ''}</td>"
            f"<td class='num'>{fmt_p(overall['p_drop']) if overall else ''}</td>"
            f"<td><span class='pill {cls}'>{label}</span></td></tr>"
        )
    return ("<table><thead><tr><th>series</th><th>last day</th><th class='num'>score [95% CI]</th>"
            "<th class='num'>vs baseline [95% CI]</th><th class='num'>p</th><th>status</th></tr></thead><tbody>"
            + "".join(rows) + "</tbody></table>")


def render_html(report: dict, title: str = "nerfwatch") -> str:
    settings = report["settings"]
    series = report["series"]
    banner = ""
    if report.get("synthetic"):
        banner = ("<div class='banner'>Synthetic demo data. Every number on this page comes from a mock model "
                  "run by <code>nerfwatch demo</code>. None of it is a measurement of a real model.</div>")
    if series:
        suites = ", ".join(sorted({f"suite {s['suite']} ({s['tasks']} tasks)" for s in series}))
        intro = (f"Did the model get worse? A fixed, auto-graded test suite ({escape(suites)}) runs on a schedule; "
                 "each day's pass rate is compared with a baseline.")
        body = _summary(report) + "".join(_series_section(s) for s in series)
    else:
        intro = "No results yet. Run <code>nerfwatch run --model provider:model</code> first."
        body = ""
    method = (
        f"Baseline: the {'first' if settings['baseline'] == 'first' else 'previous'} {settings['baseline_days']} days "
        f"of data; latest window: {settings['window_days']} day(s). A scope drops significantly when the exact "
        f"stratified test "
        f"(per-task 2x2 tables, the exact form of the Cochran-Mantel-Haenszel test) gives a Holm-adjusted one-sided "
        f"p below {settings['alpha']} across the overall score and the categories, and the score fell by at least "
        f"{settings['min_drop'] * 100:g} points. One such day is a possible drop; {settings['confirm_days']} "
        f"consecutive days make a confirmed drop. Intervals: Wilson 95% for daily scores, a stratified bootstrap "
        f"({settings['resamples']} resamples) for changes. Daily testing repeats the test every day, so expect an "
        "occasional possible drop on a healthy model; requiring confirmation keeps confirmed drops rare."
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)}</title>
<style>{css_vars()}{CHART_CSS}{PAGE_CSS}</style></head>
<body class="nw"><main>
<h1>{escape(title)}</h1>
<p class="sub">{intro} Generated {escape(report['generated'])} by nerfwatch {escape(__version__)}.</p>
{banner}
{body}
<footer><p><b>Method.</b> {escape(method)}</p>
<p>Raw results: one JSON line per attempt in <code>results/</code>; aggregated data:
<a href="data.json">data.json</a>. Made with <a href="https://github.com/vladtarrow/nerfwatch">nerfwatch</a>.</p></footer>
</main><div id="tip" class="tip" hidden></div><script>{SCRIPT}</script></body></html>
"""
