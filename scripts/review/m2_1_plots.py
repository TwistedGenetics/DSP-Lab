"""Representative M2.1 plots from actual analyzer runs on the lab fixtures.

Writes SVG figures and, for each, a CSV table of the plotted data (the table
view; also the relief for the two light palette slots under 3:1 contrast) to
results/m2.1/plots/, plus plots.json with the SHA-256 of every file and the
configuration and source commit used.

Usage: python scripts/review/m2_1_plots.py [--out results/m2.1/plots]

Figures (all measured with dsp_lab.analysis; references from dsp_lab.reference):
  01 magnitude: RBJ resonant low-pass Q 10 and notch (measured line, closed-form markers)
  02 phase: notch, wrapped and segment-wise unwrapped phase (segments never joined across the null)
  03 group delay: first-order all-pass a = -0.6 and fractional delay 0.37 samples
  04 impulse response: 4th-order IIR (periodic deconvolution) and the -34 dB echo (direct impulse)
  05 validity mask: band-limited sweep excitation with the -60 dB threshold
  06 accuracy: max complex-response error of every LAB-TF fixture (log scale)
Palette: reference light palette of the dataviz method (blue #257de0, orange #f47230, aqua #00b894),
validated all-pairs; text in ink colours, never in series colours.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import impulse, transfer  # noqa: E402
from dsp_lab.reference import analytic as ref1  # noqa: E402
from dsp_lab.reference import transfer as R  # noqa: E402
from dsp_lab.runner import cases  # noqa: E402,F401
from dsp_lab.runner import cases_m2_1 as tf  # noqa: E402
from dsp_lab.runner.framework import REGISTRY, run_case  # noqa: E402
from dsp_lab.signals import processors as P  # noqa: E402

FS = tf.FS
INK, INK2, GRID, AXIS, SURF = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
S1, S2, S3 = "#257de0", "#f47230", "#00b894"
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'


# ---------------------------------------------------------------------------- tiny SVG chart

class Chart:
    def __init__(self, title: str, subtitle: str, xlabel: str, ylabel: str, xlim, ylim, *, xlog=False, ylog=False,
                 width=900, height=520):
        self.t, self.st, self.xl, self.yl = title, subtitle, xlabel, ylabel
        self.xlim, self.ylim, self.xlog, self.ylog = xlim, ylim, xlog, ylog
        self.W, self.H = width, height
        self.L, self.R, self.T, self.B = 86, 28, 92, 70
        self.items: list[str] = []
        self.legend: list[tuple[str, str, str]] = []

    def _tx(self, v):
        a, b = self.xlim
        if self.xlog:
            v, a, b = np.log10(v), math.log10(a), math.log10(b)
        return self.L + (np.asarray(v) - a) / (b - a) * (self.W - self.L - self.R)

    def _ty(self, v):
        a, b = self.ylim
        if self.ylog:
            v, a, b = np.log10(v), math.log10(a), math.log10(b)
        return self.H - self.B - (np.asarray(v) - a) / (b - a) * (self.H - self.T - self.B)

    def _ok(self, x, y):
        ok = np.isfinite(x) & np.isfinite(y)
        if self.xlog:
            ok &= x > 0
        if self.ylog:
            ok &= y > 0
        return ok

    def keep(self, x, y) -> np.ndarray:
        """Display decimation: indices of the min and max y in every pixel column
        (no visible information loss; nulls and peaks are kept)."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        ok = np.nonzero(self._ok(x, y))[0]
        if ok.size <= 2 * (self.W - self.L - self.R):
            return ok
        col = np.floor(self._tx(x[ok])).astype(np.int64)
        keep = []
        for c in np.unique(col):
            sel = ok[col == c]
            keep += [sel[np.argmin(y[sel])], sel[np.argmax(y[sel])]]
        return np.unique(np.array(keep))

    def line(self, x, y, color, label, width=2.0, legend=True):
        """Polyline broken only at unmeasured bins (NaN / outside a log axis), never
        drawn across them; display-decimated within each run."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        ok = self._ok(x, y)
        kept = np.zeros(x.size, dtype=bool)
        kept[self.keep(x, y)] = True
        runs, cur = [], []
        for i in range(x.size):
            if not ok[i]:
                if cur:
                    runs.append(cur)
                    cur = []
            elif kept[i]:
                cur.append(i)
        if cur:
            runs.append(cur)
        for r in runs:
            idx = np.array(r)
            px, py = self._tx(x[idx]), self._ty(y[idx])
            pts = " ".join(f"{a:.2f},{b:.2f}" for a, b in zip(px, py))
            self.items.append(f'<polyline fill="none" stroke="{color}" stroke-width="{width}" '
                              f'stroke-linejoin="round" stroke-linecap="round" points="{pts}"/>')
        if legend:
            self.legend.append(("line", color, label))

    def markers(self, x, y, color, label, r=4.0):
        x, y = np.asarray(x, float), np.asarray(y, float)
        ok = self._ok(x, y)
        for a, b in zip(self._tx(x[ok]), self._ty(y[ok])):
            self.items.append(f'<circle cx="{a:.2f}" cy="{b:.2f}" r="{r}" fill="{SURF}" stroke="{color}" '
                              f'stroke-width="2"/>')
        self.legend.append(("ring", color, label))

    def stems(self, x, y, color, label, base=None):
        if base is None:
            base = 0.0 if (not self.ylog and self.ylim[0] <= 0.0 <= self.ylim[1]) else self.ylim[0]
        base = self._ty(base)
        for a, b in zip(self._tx(np.asarray(x, float)), self._ty(np.asarray(y, float))):
            self.items.append(f'<line x1="{a:.2f}" y1="{base:.2f}" x2="{a:.2f}" y2="{b:.2f}" stroke="{color}" '
                              f'stroke-width="2" stroke-linecap="round"/>')
            self.items.append(f'<circle cx="{a:.2f}" cy="{b:.2f}" r="3.5" fill="{color}" stroke="{SURF}" '
                              f'stroke-width="2"/>')
        self.legend.append(("dot", color, label))

    def hline(self, y, label):
        yy = float(self._ty(y))
        self.items.append(f'<line x1="{self.L}" y1="{yy:.2f}" x2="{self.W - self.R}" y2="{yy:.2f}" stroke="{INK2}" '
                          f'stroke-width="1.5" stroke-dasharray="6 4"/>')
        self.items.append(f'<text x="{self.W - self.R - 6}" y="{yy - 7:.2f}" text-anchor="end" font-size="14" '
                          f'fill="{INK2}">{label}</text>')

    def vspan(self, x0, x1, label=""):
        a, b = float(self._tx(x0)), float(self._tx(x1))
        self.items.insert(0, f'<rect x="{a:.2f}" y="{self.T}" width="{b - a:.2f}" height="{self.H - self.T - self.B}" '
                             f'fill="#efefef"/>')
        if label:
            self.items.append(f'<text x="{(a + b) / 2:.2f}" y="{self.T + 20}" text-anchor="middle" font-size="14" '
                              f'fill="{INK2}">{label}</text>')

    def _ticks(self, lim, log):
        a, b = lim
        if log:
            return [10.0 ** k for k in range(math.floor(math.log10(a)), math.ceil(math.log10(b)) + 1)
                    if a <= 10.0 ** k <= b]
        span = b - a
        step = 10 ** math.floor(math.log10(span / 5))
        for m in (1, 2, 2.5, 5, 10):
            if span / (step * m) <= 7:
                step *= m
                break
        start = math.ceil(a / step) * step
        return [start + i * step for i in range(int((b - start) / step + 1e-9) + 1)]

    @staticmethod
    def _fmt(v, log):
        if log:
            e = int(round(math.log10(v)))
            if -2 <= e <= 4:
                return f"{v:g}" if v < 1000 else (f"{v / 1000:g}k")
            return f"1e{e}"
        return f"{v:g}"

    def svg(self) -> str:
        x0, x1, y0, y1 = self.L, self.W - self.R, self.T, self.H - self.B
        g = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.W} {self.H}" width="{self.W}" '
             f'height="{self.H}" font-family=\'{FONT}\' role="img" aria-label="{self.t}">',
             f'<rect width="{self.W}" height="{self.H}" fill="{SURF}"/>',
             f'<text x="{x0}" y="32" font-size="19" font-weight="600" fill="{INK}">{self.t}</text>',
             f'<text x="{x0}" y="56" font-size="14" fill="{INK2}">{self.st}</text>']
        for v in self._ticks(self.xlim, self.xlog):
            x = float(self._tx(v))
            g.append(f'<line x1="{x:.2f}" y1="{y0}" x2="{x:.2f}" y2="{y1}" stroke="{GRID}" stroke-width="1"/>')
            g.append(f'<text x="{x:.2f}" y="{y1 + 22}" text-anchor="middle" font-size="14" fill="{INK2}" '
                     f'style="font-variant-numeric: tabular-nums">{self._fmt(v, self.xlog)}</text>')
        for v in self._ticks(self.ylim, self.ylog):
            y = float(self._ty(v))
            g.append(f'<line x1="{x0}" y1="{y:.2f}" x2="{x1}" y2="{y:.2f}" stroke="{GRID}" stroke-width="1"/>')
            g.append(f'<text x="{x0 - 8}" y="{y + 5:.2f}" text-anchor="end" font-size="14" fill="{INK2}" '
                     f'style="font-variant-numeric: tabular-nums">{self._fmt(v, self.ylog)}</text>')
        g.append(f'<line x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}" stroke="{AXIS}" stroke-width="1"/>')
        g.append(f'<clipPath id="plot"><rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}"/></clipPath>')
        g.append('<g clip-path="url(#plot)">' + "".join(self.items) + "</g>")
        g.append(f'<text x="{(x0 + x1) / 2}" y="{self.H - 18}" text-anchor="middle" font-size="15" '
                 f'fill="{INK2}">{self.xl}</text>')
        g.append(f'<text transform="translate(22 {(y0 + y1) / 2}) rotate(-90)" text-anchor="middle" font-size="15" '
                 f'fill="{INK2}">{self.yl}</text>')
        lx = x0
        for kind, color, label in self.legend:
            cy = 76
            if kind == "line":
                g.append(f'<line x1="{lx}" y1="{cy}" x2="{lx + 22}" y2="{cy}" stroke="{color}" stroke-width="3" '
                         f'stroke-linecap="round"/>')
            elif kind == "ring":
                g.append(f'<circle cx="{lx + 11}" cy="{cy}" r="5" fill="{SURF}" stroke="{color}" stroke-width="2"/>')
            else:
                g.append(f'<circle cx="{lx + 11}" cy="{cy}" r="5" fill="{color}"/>')
            g.append(f'<text x="{lx + 30}" y="{cy + 5}" font-size="14" fill="{INK}">{label}</text>')
            lx += 40 + 7.6 * len(label)
        g.append("</svg>")
        return "\n".join(g) + "\n"


def logpick(f, n=60, lo=None, hi=None):
    """Indices of ~n log-spaced bins (reference markers), finite only."""
    lo = lo or f[1]
    hi = hi or f[-1]
    targets = np.geomspace(lo, hi, n)
    return np.unique(np.clip(np.searchsorted(f, targets), 1, f.size - 1))


# ---------------------------------------------------------------------------- figures

def fig_magnitude():
    b1, a1 = R.rbj_biquad("lowpass", 2000.0, FS, 10.0)
    b2, a2 = R.rbj_biquad("notch", 1000.0, FS, 5.0)
    _, _, e1 = tf.periodic_run(lambda s: P.iir_filter(b1, a1, s))
    _, _, e2 = tf.aperiodic_run(lambda s: P.iir_filter(b2, a2, s))
    c = Chart("Magnitude response: measured vs closed form",
              "RBJ low-pass 2 kHz Q 10 (periodic multisine, P = 4096) and notch 1 kHz Q 5 (impulse, N = 65536)",
              "Frequency (Hz)", "Magnitude (dB re unity)", (20, 24000), (-80, 30), xlog=True)
    f1, f2 = e1.frequencies_hz, e2.frequencies_hz
    c.line(f1[1:], e1.magnitude_db()[1:], S1, "low-pass Q 10, measured")
    c.line(f2[1:], e2.magnitude_db()[1:], S3, "notch, measured")
    k1, k2 = logpick(f1, 45), logpick(f2, 45)
    with np.errstate(divide="ignore"):
        c.markers(f1[k1], 20 * np.log10(np.abs(R.rational_response(b1, a1, e1.omega[k1]))), S2, "closed form")
        c.markers(f2[k2], 20 * np.log10(np.abs(R.rational_response(b2, a2, e2.omega[k2]))), S2, "closed form")
    c.legend = c.legend[:3]
    rows = [("series", "frequency_hz", "magnitude_db")]
    m1, m2 = e1.magnitude_db(), e2.magnitude_db()
    rows += [("lowpass_q10_measured", f1[i], m1[i]) for i in c.keep(f1, m1)]
    rows += [("notch_measured", f2[i], m2[i]) for i in c.keep(f2, m2)]
    return c, rows


def fig_phase():
    b, a = R.rbj_biquad("notch", 1000.0, FS, 5.0)
    _, _, e = tf.aperiodic_run(lambda s: P.iir_filter(b, a, s))
    f = e.frequencies_hz
    unw, runs = e.phase_unwrapped_rad()
    c = Chart("Phase of the notch: wrapped and segment-wise unwrapped",
              f"{len(runs)} unwrapped segments: the unresolved pi step at the unit-circle zero (1 kHz) is never joined",
              "Frequency (Hz)", "Phase (degrees)", (100, 10000), (-120, 120), xlog=True)
    for i, (a0, b0) in enumerate(runs):
        c.line(f[a0:b0], np.degrees(unw[a0:b0]), S1, "unwrapped within segments", legend=(i == 0))
    k = logpick(f, 70, 100, 10000)
    c.markers(f[k], np.degrees(np.angle(R.rational_response(b, a, e.omega[k]))), S2, "closed form (wrapped)")
    rows = [("frequency_hz", "phase_wrapped_deg", "phase_unwrapped_deg", "segment")]
    seg = np.full(f.size, -1)
    for i, (a0, b0) in enumerate(runs):
        seg[a0:b0] = i
    wr = np.degrees(e.phase_wrapped_rad())
    rows += [(f[i], wr[i], np.degrees(unw[i]), int(seg[i])) for i in c.keep(f, np.degrees(unw))]
    return c, rows


def fig_group_delay():
    a = -0.6
    _, _, e1 = tf.aperiodic_run(lambda s: P.allpass1(s, a))
    amp, ph, xp = tf.multisine_period(nyquist=False)
    e2 = transfer.estimate_periodic(xp, P.ideal_delay_periodic(tf.PER, amp, ph, tf.REPEATS, 0.37), FS)
    g1, g2 = e1.group_delay("phase-difference"), e2.group_delay("phase-difference")
    c = Chart("Group delay: measured (phase difference) vs closed form",
              "First-order all-pass a = -0.6 and ideal fractional delay 0.37 samples; 1 sample = 20.83 us at 48 kHz",
              "Frequency (Hz)", "Group delay (samples)", (20, 24000), (0, 4.5), xlog=True)
    c.line(e1.frequencies_hz, g1.samples, S1, "all-pass, measured")
    c.line(e2.frequencies_hz, g2.samples, S3, "fractional delay, measured")
    k = logpick(e1.frequencies_hz, 45)
    c.markers(e1.frequencies_hz[k], R.allpass1_group_delay(a, e1.omega[k]), S2, "closed form")
    rows = [("series", "frequency_hz", "group_delay_samples", "group_delay_seconds")]
    f1, f2 = e1.frequencies_hz, e2.frequencies_hz
    rows += [("allpass", f1[i], g1.samples[i], g1.seconds[i]) for i in c.keep(f1, g1.samples)]
    rows += [("fractional_delay", f2[i], g2.samples[i], g2.seconds[i]) for i in c.keep(f2, g2.samples)]
    return c, rows


def fig_impulse():
    b = tf.IIR4_GAIN * P.expand_roots(tf.IIR4_ZEROS)
    a = P.expand_roots(tf.IIR4_POLES)
    _, _, e = tf.periodic_run(lambda s: P.iir_filter(b, a, s))
    ir = impulse.deconvolve(e, beta=0.0)
    n = 120
    want = R.rational_impulse_response(tf.IIR4_GAIN * R.poly_from_roots(tf.IIR4_ZEROS), R.poly_from_roots(tf.IIR4_POLES),
                                       n, poles=tf.IIR4_POLES)
    lim = 1.15 * float(np.max(np.abs(want)))
    c = Chart("Impulse response: 4th-order IIR by periodic deconvolution",
              "Time zero is the stimulus; nothing is shifted. Closed form by partial fractions over the stated poles",
              "Time (samples)", "h[n]", (-1, n), (-lim, lim))
    c.stems(np.arange(n), ir.causal[:n], S1, "measured (deconvolved)")
    c.markers(np.arange(0, n, 3), want[::3], S2, "closed form (every 3rd sample)")
    rows = [("n", "h_measured", "h_closed_form")] + list(zip(range(n), ir.causal[:n], want))
    return c, rows


def fig_echo():
    taps = [(37, 0.02)]
    x, y, e = tf.aperiodic_run(lambda s: P.echoes(s, taps))
    d = impulse.direct_impulse(x, y, FS)
    n = 64
    with np.errstate(divide="ignore"):
        hdb = 20 * np.log10(np.abs(d.causal[:n]))
    hdb[~np.isfinite(hdb)] = np.nan
    c = Chart("Impulse response: the -34 dB echo that M1 latency could not detect",
              "y = x + 0.02 x[n-37], direct impulse; all other samples are exactly 0; detection is M2.2",
              "Time (samples)", "|h[n]| (dB)", (-1, n), (-60, 6))
    c.markers([0, 37], [0.0, 20 * math.log10(0.02)], S2, "closed form", r=6.0)
    c.stems(np.arange(n)[np.isfinite(hdb)], hdb[np.isfinite(hdb)], S1, "measured, non-zero samples", base=-60.0)
    c.legend = c.legend[::-1]
    rows = [("n", "h_measured")] + list(zip(range(n), d.causal[:n]))
    return c, rows


def fig_mask():
    b, a = R.rbj_biquad("peaking", 1000.0, FS, 1.41, 6.0)
    x = tf._sweep()
    e = transfer.estimate_aperiodic(x, P.iir_filter(b, a, x), FS)
    f = e.frequencies_hz
    thr = config.active().validity("transfer", "excitation_threshold_db")
    c = Chart("Validity mask: band-limited sweep excitation",
              "Faded exponential sweep 100 Hz - 10 kHz; shaded: valid bins. Below the threshold: no H is computed",
              "Frequency (Hz)", "Stimulus power (dB re max bin)", (10, 24000), (-200, 10), xlog=True)
    valid = e.magnitude_valid
    runs = transfer.segments(valid)
    big = max(runs, key=lambda r: r[1] - r[0])
    for r0, r1 in runs:
        c.vspan(max(f[r0], 10.0), f[r1 - 1], "valid bins (H reported)" if (r0, r1) == big else "")
    c.line(f[1:], e.excitation_db[1:], S1, "stimulus |X|^2")
    c.hline(thr, f"excitation threshold {thr:g} dB")
    rows = [("frequency_hz", "excitation_db", "reason")] + [
        (f[i], e.excitation_db[i], transfer.REASONS[int(e.reasons[i])]) for i in c.keep(f, e.excitation_db)]
    return c, rows


def fig_accuracy():
    pts = []
    for spec in REGISTRY:
        if not spec.case_id.startswith("LAB-TF-0"):
            continue
        res = run_case(spec)
        errs = [ch["measured"]["value"] for ch in res["checks"]
                if ch["metric"].endswith("max |H - H_ref| / max |H_ref| over valid bins")
                and ch["measured"]["value"] is not None]
        if errs:
            pts.append((spec.case_id, max(errs), res["verdict"]))
    tol = config.active().analyzer_tolerance("tf_complex_rel")
    floor = 1e-17
    c = Chart("Measured accuracy: complex-response error of every LAB-TF fixture",
              f"max |H - H_ref| / max |H_ref| over valid bins; tolerance {tol:g}; exact zeros drawn at {floor:g}",
              "LAB-TF fixture number (fixtures 20, 23, 24, 25 have no complex-response check)", "Relative error",
              (0, 26), (floor / 2, 1e-6), ylog=True, height=540)
    c.hline(tol, f"tolerance {tol:g}")
    xs = np.array([int(cid[-3:]) for cid, _, _ in pts])
    ys = np.array([max(v, floor) for _, v, _ in pts])
    c.stems(xs, ys, S1, "max relative error (measured)")
    rows = [("case", "max_relative_complex_error", "verdict")] + pts
    return c, rows


FIGS = [("01_magnitude", fig_magnitude), ("02_phase_notch", fig_phase), ("03_group_delay", fig_group_delay),
        ("04_impulse_response_iir", fig_impulse), ("05_impulse_response_echo", fig_echo),
        ("06_validity_mask", fig_mask), ("07_accuracy", fig_accuracy)]


def _commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "results" / "m2.1" / "plots"))
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cfg = config.active()
    manifest = {"source_commit": _commit(), "configuration": {"version": cfg.version, "sha256": cfg.sha256},
                "display_decimation": "series longer than two points per pixel column keep the minimum and maximum "
                                      "of each column (plots and CSV tables alike); full arrays: rerun this script "
                                      "or `dsp-lab transfer` (.npy artifacts)",
                "files": {}}
    for stem, fn in FIGS:
        chart, rows = fn()
        svg = out / f"{stem}.svg"
        svg.write_text(chart.svg(), encoding="utf-8")
        tab = out / f"{stem}.csv"
        with tab.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            for r in rows:
                w.writerow([f"{v:.12g}" if isinstance(v, (float, np.floating)) else v for v in r])
        for p in (svg, tab):
            manifest["files"][p.name] = hashlib.sha256(p.read_bytes()).hexdigest()
        print(f"wrote {svg.name} and {tab.name}")
    (out / "plots.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
