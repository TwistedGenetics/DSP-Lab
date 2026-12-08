"""M2.6 round 5, item 3: deterministic table of the local-probe noise scale under AR(1) noise (plan section 5.5).

Descriptive, no acceptance rule, no random numbers, no seed: for each case the exact law from
``reference.estimators.local_probe_law`` (calibration ratio of the reported line covariance, Satterthwaite and
design-only dof, line-probe correlation). Probe layout of the procedure: hann weights, offsets +-(4 + 3 i) bins,
i = 0 .. 7, kept only in symmetric pairs that stay >= 4 bins from 0 and fs/2; fewer than 4 pairs: withheld.

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/round5_local_probe_table.py
The script refuses to overwrite an existing result file.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import sys  # noqa: E402
import time  # noqa: E402
from fractions import Fraction as F  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import RESULTS, write_json  # noqa: E402

from dsp_lab.reference import estimators as E  # noqa: E402

NAME = "round5_local_probe_table"
GUARD, STEP, PAIRS, MIN_PAIRS, EDGE = 4, 3, 8, 4, 4


def main() -> None:
    started = time.perf_counter()
    if (RESULTS / f"{NAME}.json").exists():
        raise SystemExit("result exists: results are never overwritten")
    rows = []
    for n in (256, 4096):
        for phi in (0.0, 0.5, 0.9, 0.99, -0.5):
            r = E.ar1_autocovariance(n, phi)
            for b0 in (F(837, 100), F(3423, 100), F(10496, 100)):
                offs = [GUARD + STEP * i for i in range(PAIRS)]
                ok = [o for o in offs if b0 - o >= EDGE and b0 + o <= F(n, 2) - EDGE]
                row = {"n": n, "ar1_phi": phi, "line_bin": float(b0), "probe_pairs": len(ok)}
                if len(ok) < MIN_PAIRS:
                    row["status"] = "withheld: fewer than 4 symmetric probe pairs"
                else:
                    probes = [(b0 + s * o) / n for o in ok for s in (1, -1)]
                    law = E.local_probe_law(n, 1, [b0 / n], "hann", 0, probes, r)
                    psd_rel = float(E.ar1_psd([float(b0 / n)], phi)[0]) / r[0]
                    row.update({"status": "evaluated", "satterthwaite_dof": law.satterthwaite_dof,
                                "design_dof": law.design_dof, "nominal_dof": law.nominal_dof,
                                "covariance_ratio_min": law.covariance_ratio_min,
                                "covariance_ratio_max": law.covariance_ratio_max,
                                "line_probe_correlation": law.line_probe_correlation,
                                "mean_over_r0": law.mean / r[0], "psd_at_line_over_r0": psd_rel})
                    print(f"N={n} phi={phi} bin={float(b0)}: pairs {len(ok)} ratio {law.covariance_ratio_max:.4f} "
                          f"dof {law.satterthwaite_dof:.2f}/{law.design_dof:.2f} corr {law.line_probe_correlation:.1e}",
                          flush=True)
                rows.append(row)
    payload = {"purpose": __doc__.splitlines()[0], "status": "descriptive; no acceptance rule; deterministic",
               "layout": {"weights": "hann", "guard_bins": GUARD, "step_bins": STEP, "max_pairs": PAIRS,
                          "min_pairs": MIN_PAIRS, "edge_bins": EDGE},
               "rows": rows}
    print("wrote", write_json(NAME, payload, __file__, started))


if __name__ == "__main__":
    main()
