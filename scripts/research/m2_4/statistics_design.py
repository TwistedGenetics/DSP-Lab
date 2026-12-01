#!/usr/bin/env python3
"""M2.4 research verification: sample sizes and power for the pre-registered statistical criteria (plan R6).

Claims under test:
  ST-1  The smallest n for which zero false reports give a one-sided 95 % Clopper-Pearson upper bound below 1 % is
        n = 299 (closed form 1 - 0.05^(1/n), cross-checked with the Beta quantile).
  ST-2  For n in {299, 500, 1000, 2000}: the largest number of false reports x_max that still gives an upper bound
        below 1 %, and the power P(X <= x_max) when the true rate is 0.1 % and 0.3 % (binomial, exact).
  ST-3  Coverage validation of nominal 95 % intervals with n trials: the central 99 % binomial acceptance band of the
        observed coverage, for n in {500, 1000, 2000}.
No measurement is simulated here: these are design calculations only.

  OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/statistics_design.py
"""
from __future__ import annotations

import time
from typing import Any

import _common as C  # sets thread limits before NumPy is imported
from scipy.stats import beta, binom


def cp_upper(x: int, n: int, conf: float = 0.95) -> float:
    return 1.0 if x >= n else float(beta.ppf(conf, x + 1, n - x))


def main() -> None:
    t0 = time.perf_counter()
    n_min = next(n for n in range(1, 10_000) if 1 - 0.05 ** (1 / n) < 0.01)
    beta_check = cp_upper(0, n_min) < 0.01 and cp_upper(0, n_min - 1) >= 0.01
    power: list[dict[str, Any]] = []
    for n in (299, 500, 1000, 2000):
        x_max = max(x for x in range(0, n) if cp_upper(x, n) < 0.01) if cp_upper(0, n) < 0.01 else None
        row: dict[str, Any] = {"n": n, "x_max": x_max, "cp_upper_at_x_max": cp_upper(x_max, n) if x_max is not None
                               else None}
        for p in (0.001, 0.003):
            row[f"power_true_rate_{p}"] = float(binom.cdf(x_max, n, p)) if x_max is not None else 0.0
        power.append(row)
    coverage = []
    for n in (500, 1000, 2000):
        lo, hi = binom.ppf(0.005, n, 0.95), binom.ppf(0.995, n, 0.95)
        coverage.append({"n": n, "accept_count_lo": int(lo), "accept_count_hi": int(hi),
                         "accept_fraction": [lo / n, hi / n]})
    claims = [C.claim("ST-1", "Smallest n with CP95 upper bound < 1 % at zero failures is 299", "n_min",
                      float(n_min), 299.0, beta_quantile_check=bool(beta_check)),
              C.claim("ST-1b", "Beta-quantile form agrees (n_min passes, n_min - 1 fails)",
                      "disagreements", 0.0 if beta_check else 1.0, 0.0)]
    payload = {"purpose": __doc__.splitlines()[0], "claims": claims, "fp_power": power, "coverage_bands": coverage}
    payload["provenance"] = C.provenance("statistics_design.py", t0)
    path = C.write_result("statistics_design", payload)
    C.summarise("statistics_design", claims)
    for r in power:
        print(f"  n={r['n']}: x_max={r['x_max']}, power at 0.1 % {r['power_true_rate_0.001']:.3f}, "
              f"at 0.3 % {r['power_true_rate_0.003']:.3f}")
    for r in coverage:
        print(f"  coverage n={r['n']}: accept {r['accept_count_lo']}..{r['accept_count_hi']}")
    print(f"  wrote {path.relative_to(C.ROOT)} ({payload['provenance']['runtime_s']} s)")


if __name__ == "__main__":
    main()
