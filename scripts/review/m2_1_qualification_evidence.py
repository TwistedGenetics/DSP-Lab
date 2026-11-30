"""Evidence for engineering decisions E1-E3 (configuration 4.0.0): IR-ramp
qualification outcomes, actual errors against closed forms, wrap sensitivity
and wrap bound, for the fixtures that exercise them and for a float32-quantised
periodic capture; plus the absolute-accuracy-requirement margins.

Usage: python scripts/review/m2_1_qualification_evidence.py --out results/m2.1/engineering-direction/qualification_evidence.json
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

from dsp_lab import config
from dsp_lab.analysis import transfer
from dsp_lab.reference import transfer as R
from dsp_lab.runner import cases  # noqa: F401
from dsp_lab.runner.cases_m2_1 import FS, multisine_period
from dsp_lab.runner.framework import REGISTRY, run_case
from dsp_lab.signals import processors as P


def _ramp_stats(est, tau):
    g = est.group_delay("ir-ramp")
    ev = np.isfinite(g.raw_samples)
    qm = np.isfinite(g.samples)
    err = np.abs(g.raw_samples - tau)
    s, w = g.wrap_sensitivity_samples, g.wrap_bound_samples
    ok = ev & np.isfinite(s)
    return {"qualification": {k: g.qualification.get(k) for k in ("status", "bins_evaluated", "bins_qualified",
                                                                  "bins_unqualified", "max_wrap_bound_samples")},
            "max_error_all_bins": float(np.max(err[ev])),
            "max_error_qualified_bins": float(np.max(err[qm])) if np.any(qm) else None,
            "max_error_unqualified_bins": float(np.max(err[ev & ~qm])) if np.any(ev & ~qm) else None,
            "bins_with_s_at_most_1e-6": int(np.count_nonzero(ok & (s <= 1e-6))),
            "max_error_on_bins_with_s_at_most_1e-6": float(np.max(err[ok & (s <= 1e-6)])) if np.any(ok & (s <= 1e-6))
            else None,
            "max_ratio_error_over_s (observation)": float(np.max(err[ok] / np.maximum(s[ok], 1e-300))),
            "s_le_w_on_every_bin": bool(np.all(s[ok] <= w[ok] * (1.0 + 1e-12)))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    cfg = config.active()
    out = {"configuration": {"version": cfg.version, "sha256": cfg.sha256},
           "limits": {"max_ir_ramp_wrap_sensitivity_samples": cfg.validity("transfer",
                                                                           "max_ir_ramp_wrap_sensitivity_samples"),
                      "gd_absolute_numerical_accuracy_samples": cfg.analyzer_tolerance(
                          "gd_absolute_numerical_accuracy_samples"),
                      "gd_ir_ramp_samples": cfg.analyzer_tolerance("gd_ir_ramp_samples")},
           "devices": {}, "fixtures": {}}
    per = 4096
    xp = multisine_period(per)[2]
    q32 = (lambda v: v.astype(np.float32).astype(np.float64))
    dev = {}
    b, aa = R.rbj_biquad("peaking", 1000.0, FS, 1.41, 6.0)
    dev["peaking 1 kHz Q 1.41, P 4096 (clean)"] = (b, aa, xp, np.tile(xp, 5), 1)
    dev["peaking 1 kHz Q 1.41, P 4096, float32-quantised stimulus and capture"] = (
        b, aa, q32(xp), q32(P.iir_filter(b, aa, np.tile(q32(xp), 5))), 1)
    dev["RBJ low-pass 2 kHz Q 10 (LAB-TF-010 device), P 4096"] = (*R.rbj_biquad("lowpass", 2000.0, FS, 10.0),
                                                                  xp, np.tile(xp, 5), 1)
    dev["RBJ notch Q 2, zero at bin 85.001 (LAB-TF-039 device)"] = (*R.rbj_biquad("notch", 85.001 * FS / per, FS, 2.0),
                                                                    xp, np.tile(xp, 6), 2)
    for name, (bb, ab, xpp, x, warm) in dev.items():
        y = x if "float32" in name else P.iir_filter(bb, ab, x)
        est = transfer.estimate_periodic(xpp, y, FS, warmup_periods=warm)
        out["devices"][name] = _ramp_stats(est, R.rational_group_delay(bb, ab, est.omega))
    for cid in ("LAB-TF-010", "LAB-TF-026", "LAB-TF-027", "LAB-TF-031", "LAB-TF-033", "LAB-TF-035", "LAB-TF-037",
                "LAB-TF-038", "LAB-TF-039"):
        r = run_case(next(c for c in REGISTRY if c.case_id == cid))
        acc = [c["measured"]["value"] for c in r["checks"]
               if "gd_absolute_numerical_accuracy_samples" in (c["tolerance"].get("config_key") or "")
               and "/ Fs" not in (c["tolerance"].get("config_key") or "")]
        out["fixtures"][cid] = {"verdict": r["verdict"], "checks": len(r["checks"]),
                                "absolute_accuracy_checks": len(acc),
                                "max_absolute_error_samples": max(acc) if acc else None,
                                "measurements": r.get("measurements", {})}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=1, default=lambda o: None if isinstance(o, float) and
                                      not math.isfinite(o) else str(o)) + "\n", encoding="utf-8")
    print(json.dumps(out["devices"], indent=1))
    print({k: (v["verdict"], v["absolute_accuracy_checks"], v["max_absolute_error_samples"]) for k, v in
           out["fixtures"].items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
