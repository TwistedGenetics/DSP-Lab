"""Self-contained HTML rendering of a report dict (no network assets, no
recomputation: every number shown comes from the JSON report).

Light theme only, high-contrast text. Verdicts are shown as icon + label,
never colour alone.
"""

from __future__ import annotations

import html
import json
import math
from typing import Any

from dsp_lab.reporting.report import overall_label

STATUS = {
    "PASS": ("#0aac23", "✓", "#ffffff"),
    "FAIL": ("#dc3c3d", "✗", "#ffffff"),
    "ERROR": ("#f18a59", "!", "#191919"),
    "SKIP": ("#fbb315", "–", "#191919"),
    "NOT_EVALUATED": ("#c2c2c2", "·", "#191919"),
}

CSS = """
.viz-root{color-scheme:light;--surface-1:#ffffff;--text-primary:#191919;--text-secondary:#555555;
--grid:#e7e7e7;--axis:#c2c2c2;--series-1:#257de0;--border:rgba(11,11,11,0.14);
font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
font-size:16px;line-height:1.45;color:var(--text-primary);background:var(--surface-1);
max-width:1180px;margin:0 auto;padding:24px}
h1{font-size:28px;margin:0 0 4px}h2{font-size:21px;margin:28px 0 10px}h3{font-size:17px;margin:16px 0 6px}
.sub{color:var(--text-secondary)}
.badge{display:inline-flex;align-items:center;gap:6px;font-weight:600;white-space:nowrap}
.badge i{display:inline-flex;align-items:center;justify-content:center;width:18px;height:18px;border-radius:4px;
font-style:normal;font-size:13px;font-weight:700}
.big .badge{font-size:22px}.big .badge i{width:26px;height:26px;font-size:18px}
table{border-collapse:collapse;width:100%;margin:6px 0 12px}
th,td{border-bottom:1px solid var(--grid);padding:6px 8px;text-align:left;vertical-align:top}
th{font-size:14px;color:var(--text-secondary);font-weight:600;border-bottom:1px solid var(--axis)}
td.num{font-family:"Courier New",Courier,monospace;font-size:14px;white-space:nowrap}
.kv{display:grid;grid-template-columns:max-content 1fr;gap:4px 16px}
.kv div:nth-child(odd){color:var(--text-secondary)}
pre,code.block{display:block;background:#F0F0F0;color:#1A1A1A;border:1px solid #c8c8c8;border-radius:4px;
padding:8px 10px;font-family:"Courier New",Courier,monospace;font-size:14px;white-space:pre-wrap;word-break:break-all;margin:6px 0}
code{font-family:"Courier New",Courier,monospace;font-size:14px}
details{border:1px solid var(--border);border-radius:6px;padding:8px 12px;margin:8px 0}
summary{cursor:pointer;font-weight:600}
.counts{display:flex;gap:22px;flex-wrap:wrap;margin:10px 0}
.err{border-left:4px solid #dc3c3d;padding:6px 10px;background:#fff}
.chart{position:relative}
.chart svg text{font-size:13px;fill:var(--text-secondary)}
.tip{position:absolute;pointer-events:none;background:#ffffff;border:1px solid var(--axis);border-radius:4px;
padding:4px 8px;font-size:14px;color:var(--text-primary);display:none;white-space:nowrap}
"""

CHART_JS = """
document.querySelectorAll('.chart').forEach(function(c){
  var d=JSON.parse(c.querySelector('script[type="application/json"]').textContent);
  var svg=c.querySelector('svg'),tip=c.querySelector('.tip'),cross=svg.querySelector('.cross'),dot=svg.querySelector('.dot');
  function sx(f){return d.l+(Math.log10(f)-d.lx0)/(d.lx1-d.lx0)*d.w;}
  function sy(v){return d.t+(d.y1-v)/(d.y1-d.y0)*d.h;}
  svg.addEventListener('mousemove',function(e){
    var r=svg.getBoundingClientRect(),px=(e.clientX-r.left)*(d.W/r.width);
    if(px<d.l||px>d.l+d.w){tip.style.display='none';cross.style.display='none';dot.style.display='none';return;}
    var lf=d.lx0+(px-d.l)/d.w*(d.lx1-d.lx0),f=Math.pow(10,lf),i=0,b=1e99;
    for(var k=0;k<d.x.length;k++){var q=Math.abs(Math.log10(d.x[k])-lf);if(q<b){b=q;i=k;}}
    var X=sx(d.x[i]),Y=sy(Math.max(d.y0,d.y[i]));
    cross.setAttribute('x1',X);cross.setAttribute('x2',X);cross.style.display='';
    dot.setAttribute('cx',X);dot.setAttribute('cy',Y);dot.style.display='';
    tip.textContent=d.x[i].toFixed(d.x[i]<100?2:1)+' Hz  \\u2022  '+d.y[i].toFixed(2)+' dBFS';
    tip.style.display='block';tip.style.left=Math.min(r.width-180,(X/d.W)*r.width+12)+'px';tip.style.top=((Y/d.H)*r.height-34)+'px';
  });
  svg.addEventListener('mouseleave',function(){tip.style.display='none';cross.style.display='none';dot.style.display='none';});
});
"""


def esc(v: Any) -> str:
    return html.escape("" if v is None else str(v), quote=True)


def badge(verdict: str) -> str:
    color, glyph, ink = STATUS.get(verdict, ("#c2c2c2", "?", "#191919"))
    return (f'<span class="badge"><i style="background:{color};color:{ink}" aria-hidden="true">{glyph}</i>'
            f'{esc(verdict)}</span>')


def fmt_value(rec: Any) -> str:
    """Render a {"value", "value_status"} record or a plain value."""
    if isinstance(rec, dict) and "value_status" in rec:
        st = rec["value_status"]
        if st in ("finite", "categorical"):
            return fmt_value(rec["value"])
        return {"-inf": "−∞", "+inf": "+∞", "nan": "NaN", "unavailable": "— (unavailable)"}.get(st, esc(st))
    if isinstance(rec, bool):
        return "true" if rec else "false"
    if isinstance(rec, float):
        if rec == 0.0:
            return "0"
        return esc(format(rec, ".10g"))
    if rec is None:
        return "—"
    return esc(rec)


def _kv(pairs: list[tuple[str, Any]]) -> str:
    return '<div class="kv">' + "".join(f"<div>{esc(k)}</div><div>{v}</div>" for k, v in pairs) + "</div>"


def _nice_db_ticks(lo: float, hi: float) -> list[float]:
    span = hi - lo
    step = 10.0 if span <= 80 else (20.0 if span <= 160 else 40.0)
    start = math.ceil(lo / step) * step
    out, v = [], start
    while v <= hi + 1e-9:
        out.append(v)
        v += step
    return out


def spectrum_chart(plot: dict[str, Any], title: str) -> str:
    xs = [float(x) for x in plot.get("x", []) if isinstance(x, (int, float))]
    ys = [float(y) for y in plot.get("y", []) if isinstance(y, (int, float))]
    if len(xs) < 2 or len(xs) != len(ys):
        return ""
    W, H, l, r, t, b = 960, 360, 64, 16, 16, 44
    w, h = W - l - r, H - t - b
    lx0, lx1 = math.log10(xs[0]), math.log10(xs[-1])
    ymax = max(ys)
    y1 = math.ceil((ymax + 6) / 10.0) * 10.0
    y0 = max(min(ys), y1 - 200.0)
    y0 = math.floor(y0 / 10.0) * 10.0

    def sx(f: float) -> float:
        return l + (math.log10(f) - lx0) / (lx1 - lx0) * w

    def sy(v: float) -> float:
        return t + (y1 - max(v, y0)) / (y1 - y0) * h

    parts = [f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="{esc(title)}">']
    for v in _nice_db_ticks(y0, y1):
        yy = sy(v)
        parts.append(f'<line x1="{l}" x2="{l + w}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="#e7e7e7" stroke-width="1"/>')
        parts.append(f'<text x="{l - 8}" y="{yy + 4:.1f}" text-anchor="end">{v:.0f}</text>')
    for f in (10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000, 100000):
        if xs[0] <= f <= xs[-1]:
            xx = sx(f)
            lab = f"{f // 1000}k" if f >= 1000 else str(f)
            parts.append(f'<line x1="{xx:.1f}" x2="{xx:.1f}" y1="{t}" y2="{t + h}" stroke="#e7e7e7" stroke-width="1"/>')
            parts.append(f'<text x="{xx:.1f}" y="{t + h + 18}" text-anchor="middle">{lab}</text>')
    parts.append(f'<line x1="{l}" x2="{l + w}" y1="{t + h}" y2="{t + h}" stroke="#c2c2c2" stroke-width="1"/>')
    parts.append(f'<text x="{l + w / 2:.0f}" y="{H - 6}" text-anchor="middle">Frequency (Hz, log)</text>')
    parts.append(f'<text x="14" y="{t + h / 2:.0f}" text-anchor="middle" transform="rotate(-90 14 {t + h / 2:.0f})">dBFS</text>')
    pts = " ".join(f"{sx(x):.2f},{sy(y):.2f}" for x, y in zip(xs, ys))
    parts.append(f'<polyline points="{pts}" fill="none" stroke="#257de0" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>')
    parts.append(f'<line class="cross" x1="0" x2="0" y1="{t}" y2="{t + h}" stroke="#555555" stroke-width="1" style="display:none"/>')
    parts.append('<circle class="dot" r="4" fill="#257de0" stroke="#ffffff" stroke-width="2" style="display:none"/>')
    parts.append("</svg>")
    data = {"x": xs, "y": ys, "W": W, "H": H, "l": l, "t": t, "w": w, "h": h, "lx0": lx0, "lx1": lx1, "y0": y0, "y1": y1}
    rows = "".join(f'<tr><td class="num">{x:.3f}</td><td class="num">{y:.3f}</td></tr>' for x, y in zip(xs, ys))
    return (f'<h3>{esc(title)}</h3><div class="chart">{"".join(parts)}<div class="tip"></div>'
            f'<script type="application/json">{json.dumps(data)}</script></div>'
            f'<p class="sub">{esc(plot.get("decimation", ""))}. Window and scaling as listed in the metrics table.</p>'
            f'<details><summary>Spectrum data table ({len(xs)} points)</summary><table><tr><th>Frequency (Hz)</th>'
            f'<th>Amplitude (dBFS)</th></tr>{rows}</table></details>')


def _checks_table(checks: list[dict[str, Any]]) -> str:
    if not checks:
        return '<p class="sub">No checks (measurement only).</p>'
    rows = []
    for c in checks:
        tol = c.get("tolerance", {})
        tv = tol.get("value")
        rows.append(
            "<tr>"
            f"<td>{esc(c.get('metric'))}<br><span class='sub'>ref: {esc(c.get('reference'))}</span></td>"
            f"<td class='num'>{fmt_value(c.get('measured'))}</td>"
            f"<td class='num'>{fmt_value(c.get('expected'))}</td>"
            f"<td class='num'>{fmt_value(c.get('deviation'))}</td>"
            f"<td class='num'>{esc(tol.get('kind'))} {fmt_value(tv) if tv is not None else ''} {esc(tol.get('unit'))}</td>"
            f"<td>{badge(c.get('verdict', 'ERROR'))}<br><span class='sub'>{esc(c.get('reason'))}</span></td>"
            "</tr>"
            f"<tr><td colspan='6' class='sub'>Tolerance justification [{esc(tol.get('profile'))}"
            + (f"; {esc(tol.get('category'))}" if tol.get("category") else "")
            + (f"; setting {esc(tol.get('config_key'))}" if tol.get("config_key") else "")
            + f"]: {esc(tol.get('justification'))}</td></tr>")
    return ("<table><tr><th>Check</th><th>Measured</th><th>Expected</th><th>Deviation</th><th>Tolerance</th>"
            "<th>Verdict</th></tr>" + "".join(rows) + "</table>")


def _metrics_table(metrics: list[dict[str, Any]]) -> str:
    if not metrics:
        return ""
    rows = []
    for m in metrics:
        extra = []
        if m.get("window"):
            extra.append(f"window: {m['window']}")
        if m.get("bandwidth_hz"):
            extra.append(f"band: {m['bandwidth_hz'][0]:g}–{m['bandwidth_hz'][1]:g} Hz")
        if m.get("reference_level"):
            extra.append(f"ref: {m['reference_level']}")
        if m.get("claim"):
            extra.append(f"claim: {m['claim']}")
        if m.get("withheld_by"):
            extra.append("withheld by " + ", ".join(map(str, m["withheld_by"])))
        if m.get("value_status") == "withheld" and m.get("raw_value") is not None:
            extra.append(f"observed {m['raw_value']} (not accepted)")
        rows.append(f"<tr><td>{esc(m.get('metric'))}</td><td class='num'>{fmt_value(m)}</td><td>{esc(m.get('unit'))}</td>"
                    f"<td class='sub'>{esc(m.get('method'))} r{esc(m.get('method_revision'))}"
                    f"{'; ' + esc('; '.join(extra)) if extra else ''}</td></tr>")
    return ("<table><tr><th>Metric</th><th>Value</th><th>Unit</th><th>Method / conditions</th></tr>"
            + "".join(rows) + "</table>")


def _secondary_validity(r: dict[str, Any]) -> str:
    """Review document 16: the measurement-validity gate of a secondary-path result, shown before its metrics. A
    secondary-path result without a gate record (an older report, or a path that bypassed the gate) is shown as
    UNGATED: its observations are not accepted measurements."""
    m = r.get("measurements")
    if not isinstance(m, dict) or "secondary_paths" not in m:
        return ""
    g = m.get("secondary_paths_validity")
    if not isinstance(g, dict):
        return ("<div class='err'><b>UNGATED secondary-path result</b>: produced without the measurement-validity "
                "gate. Its arrivals, levels and absence statements are observations only; no claim is accepted.</div>")
    status = str(g.get("status", "invalid"))
    claims = g.get("claims", {}) if isinstance(g.get("claims"), dict) else {}
    rows = [("Validity", f"<b>{esc(status.upper())}</b> (gate revision {esc(g.get('gate_revision'))})"),
            ("Scope", esc(g.get("scope"))),
            ("Restrictions", esc(", ".join(f"{c.get('code')} ({c.get('limitation')})"
                                           for c in g.get("conditions", []) if isinstance(c, dict)) or "none")),
            ("Claims", esc("; ".join(f"{k}: {v}" for k, v in claims.items())))]
    head = (f"<div class='err'><b>Secondary paths {esc(status.upper())}</b>: claims withheld are not accepted "
            "measurements.</div>" if status != "valid" else "")
    return head + "<h3>Secondary-path measurement validity</h3>" + _kv(rows)


def render(report: dict[str, Any]) -> str:
    env = report.get("environment", {})
    rev = env.get("lab_revision", {})
    summ = report.get("summary", {})
    counts = summ.get("counts", {})
    title = f"DSP-Lab {report.get('report_type', '')} report"
    out = [f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
           f'content="width=device-width,initial-scale=1"><title>{esc(title)}</title><style>{CSS}</style></head>'
           f'<body style="margin:0;background:#ffffff"><main class="viz-root">']
    out.append(f"<h1>{esc(title)}</h1><p class='sub'>Schema {esc(report.get('schema_version'))} • created "
               f"{esc(report.get('created_utc'))}</p>")
    label = overall_label(summ)
    note = " — no check evaluated (measurement only)" if label != summ.get("overall", "ERROR") else ""
    out.append(f'<div class="big">Overall: {badge(label)}{esc(note)} '
               f'<span class="sub">(exit code {esc(summ.get("exit_code"))})</span></div>')
    out.append('<div class="counts">' + "".join(
        f"<div>{badge(k)} <b>{esc(v)}</b></div>" for k, v in counts.items() if v or k in ("PASS", "FAIL", "ERROR"))
        + f"<div>Total <b>{esc(summ.get('total'))}</b></div></div>")

    out.append("<h2>Environment and provenance</h2>")
    out.append(_kv([
        ("Lab version", esc(env.get("lab_version"))),
        ("Lab commit", f"<code>{esc(rev.get('commit'))}</code>"),
        ("Branch", esc(rev.get("branch"))),
        ("Working tree", esc(rev.get("working_tree", rev.get("status")))),
        ("Platform", esc(env.get("platform", {}).get("platform_tag"))),
        ("OS", esc(f"{env.get('platform', {}).get('system')} {env.get('platform', {}).get('release')}")),
        ("Python", esc(env.get("python", {}).get("version"))),
        ("NumPy / SciPy", esc(f"{env.get('packages', {}).get('numpy')} / {env.get('packages', {}).get('scipy')}")),
        ("Profiles", esc(f"{report.get('profiles', {}).get('lab')}; {report.get('profiles', {}).get('draft_acceptance')}")),
    ]))
    mc = report.get("measurement_config")
    if mc:
        out.append("<h3>Measurement configuration</h3>")
        out.append(_kv([
            ("Configuration", esc(f"{mc.get('config_id')} version {mc.get('version')}")),
            ("Status", esc(mc.get("status"))),
            ("SHA-256 (canonical JSON)", f"<code>{esc(mc.get('sha256'))}</code>"),
            ("Source", esc(mc.get("source"))),
            ("Overrides", esc(", ".join(f"{o.get('setting')} = {o.get('value')}" for o in mc.get("overrides", []))
                              or "none")),
        ]))
        out.append("<details><summary>All settings</summary><pre>"
                   + esc(json.dumps(mc.get("settings", {}), indent=2)) + "</pre></details>")
    else:
        out.append("<p class='sub'>No measurement configuration recorded (report schema "
                   f"{esc(report.get('schema_version'))} predates versioned configurations).</p>")
    out.append("<h3>Reproduction command</h3>")
    out.append(f"<pre>{esc(report.get('invocation', {}).get('reproduction_command'))}</pre>")
    if report.get("inputs"):
        out.append("<h3>Inputs</h3><pre>" + esc(json.dumps(report["inputs"], indent=2)) + "</pre>")

    results = report.get("results", [])
    out.append("<h2>Results</h2><table><tr><th>ID</th><th>Title</th><th>Kind</th><th>DSP IDs</th><th>Checks</th>"
               "<th>Verdict</th></tr>")
    for r in results:
        cks = r.get("checks", [])
        npass = sum(1 for c in cks if c.get("verdict") == "PASS")
        out.append(f"<tr><td><a href='#{esc(r.get('test_id'))}'><code>{esc(r.get('test_id'))}</code></a></td>"
                   f"<td>{esc(r.get('title'))}</td><td>{esc(r.get('kind'))}</td><td>{esc(', '.join(r.get('dsp_ids', [])))}</td>"
                   f"<td class='num'>{npass}/{len(cks)}</td><td>{badge(r.get('verdict', 'ERROR'))}</td></tr>")
    out.append("</table>")

    out.append("<h2>Details</h2>")
    for r in results:
        is_open = " open" if r.get("verdict") not in ("PASS", "NOT_EVALUATED") or r.get("plot") else ""
        out.append(f"<details id='{esc(r.get('test_id'))}'{is_open}><summary><code>{esc(r.get('test_id'))}</code> "
                   f"{esc(r.get('title'))} — {badge(r.get('verdict', 'ERROR'))}</summary>")
        out.append(f"<p><b>Provenance of expected values:</b> {esc(r.get('provenance'))}</p>")
        if r.get("error"):
            e = r["error"]
            out.append(f"<div class='err'><b>{esc(e.get('type'))} {esc(e.get('code', ''))}</b>: {esc(e.get('message'))}</div>")
            if e.get("traceback"):
                out.append(f"<pre>{esc(e['traceback'])}</pre>")
        out.append(_secondary_validity(r))
        out.append(_metrics_table(r.get("metrics", [])))
        if r.get("plot"):
            out.append(spectrum_chart(r["plot"], f"Amplitude spectrum — {r.get('title')}"))
        out.append(_checks_table(r.get("checks", [])))
        if r.get("stimulus"):
            out.append("<h3>Stimulus</h3><pre>" + esc(json.dumps(r["stimulus"], indent=2)) + "</pre>")
        if r.get("stimulus_artifacts"):
            out.append("<h3>Stimulus hashes (SHA-256 of float64 little-endian samples)</h3><table>"
                       + "".join(f"<tr><td>{esc(k)}</td><td class='num'>{esc(v.get('sha256_float64_le'))}</td>"
                                 f"<td class='num'>{esc(v.get('samples'))} samples</td></tr>"
                                 for k, v in r["stimulus_artifacts"].items()) + "</table>")
        for n in r.get("notes", []):
            out.append(f"<p class='sub'>Note: {esc(n)}</p>")
        out.append(f"<p class='sub'>Duration {esc(r.get('duration_s'))} s</p></details>")

    out.append("<h2>Known limitations</h2><ul>" + "".join(f"<li>{esc(x)}</li>" for x in report.get("limitations", []))
               + "</ul>")
    out.append("<p class='sub'>Generated by Twisted Genetics DSP-Lab. Not a certification. Draft acceptance thresholds "
               "require owner approval.</p>")
    out.append(f"</main><script>{CHART_JS}</script></body></html>")
    return "".join(out)
