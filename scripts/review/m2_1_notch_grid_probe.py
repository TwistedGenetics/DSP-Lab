"""IR-ramp rounding near the LAB-TF-011 unit-circle zero on two DFT grids
(M2.1 corrective actions, LAB-M2-001 / LIM-53).

LAB-TF-011 (RBJ notch, 1 kHz, Q = 5, impulse record of 2^15 samples) meets the
1e-6-sample IR-ramp bound on its documented grid N = 2^16. Transfer method
revision 2 defaults to N >= 4 max(len x, len y) = 2^17, where one bin falls 1/3
bin (0.12 Hz) from the zero. This script records where the largest error
occurs on each grid and the errors at identical frequencies.

Usage: python scripts/review/m2_1_notch_grid_probe.py --out results/m2.1/corrective/notch_grid_probe.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from dsp_lab import config
from dsp_lab.analysis import transfer
from dsp_lab.reference import transfer as R
from dsp_lab.runner import cases  # noqa: F401
from dsp_lab.runner import cases_m2_1 as C
from dsp_lab.signals import processors as P


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    b, aa = R.rbj_biquad("notch", 1000.0, C.FS, 5.0, 0.0)
    x = C.impulse_stimulus()
    y = P.iir_filter(b, aa, x)
    out = {"configuration": {"version": config.active().version, "sha256": config.active().sha256},
           "device": "RBJ notch f0 = 1 kHz, Q = 5", "record_samples": int(x.size),
           "bound_samples": config.active().analyzer_tolerance("gd_ir_ramp_samples"), "grids": {}}
    for label, n_fft in (("documented grid (revision-1 default)", 1 << 16), ("revision-2 default grid", None)):
        est = transfer.estimate_aperiodic(x, y, C.FS, n_fft=n_fft)
        w = est.omega
        tau = R.rational_group_delay(b, aa, w)
        cond = C.conditioned(est, R.rational_response(b, aa, w))
        gr = est.group_delay("ir-ramp")
        err = np.where(np.isfinite(gr.samples) & cond, np.abs(gr.samples - tau), 0.0)
        k = int(np.argmax(err))
        at = {}
        for df in (5.0, 10.0, 20.0, 100.0):
            kk = int(round((1000.0 + df) * est.n_fft / C.FS))
            at[f"+{df:g} Hz (bin {kk}, {kk * C.FS / est.n_fft:.4f} Hz)"] = float(err[kk])
        out["grids"][label] = {"n_fft": est.n_fft, "max_error_samples": float(err[k]), "at_bin": k,
                               "at_hz": k * C.FS / est.n_fft, "bins_from_zero": k - 1000.0 * est.n_fft / C.FS,
                               "abs_H_at_bin_db": 20.0 * float(np.log10(abs(est.H[k]))),
                               "errors_near_the_same_frequencies": at}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
