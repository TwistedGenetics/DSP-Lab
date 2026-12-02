#!/usr/bin/env python3
"""M2.9 research check V9-1: Schroeder backward integration of exact exponential decays (deterministic, no seeds).

Claims checked (plan docs/M2_9_RESEARCH_PLAN.md, sections 2 and 6):

 1. For h[n] = r^n (n = 0..L-1), the energy decay curve (EDC) E(n) = sum_{m=n}^{L-1} h[m]^2 equals the closed form
    (r^{2n} - r^{2L}) / (1 - r^2). Checked against a direct backward sum (math.fsum per point on a sub-grid) and a
    reversed cumulative sum (the form a production implementation would use).
 2. With r = 10^(-3 / (T60 fs)) and a capture long enough that the truncation term is negligible, the EDC in dB is
    exactly linear, and EDT (0 to -10 dB, x6), T20 (-5 to -25 dB, x3) and T30 (-5 to -35 dB, x2), each from a
    least-squares line over the samples between the first crossings of the range limits (ISO 3382-1:2009 clause 3.5
    wording for T20/T30; EDT range as commonly stated, Annex A not read), all return T60.
 3. Truncation bias: for a capture of length L = k T60, the T30 obtained from the truncated EDC, as a function of k.
    This is a property of the definition, computed from the closed form (and cross-checked by the direct sum).
 4. Expected-value noise floor: h^2[n] = r^{2n} + q (q = noise power relative to the initial decay energy). The
    expected EDC is (r^{2n} - r^{2L})/(1 - r^2) + q (L - n). Reported: T30 bias versus peak-to-noise ratio
    (PNR = -10 log10 q) without compensation; with exact subtraction of q (L - n) (Chu-type subtraction with a known
    q); and with truncation at the intersection n_i (r^{2 n_i} = q) plus the tail correction r^{2 n_i}/(1 - r^2)
    (the Lundeby-type correction term). Only the algebra in the expected-value setting is checked here: NOT the
    iterative Lundeby estimation of q and n_i from a noisy realisation.
 5. Double-slope decay h^2 = a1 r1^{2n} + a2 r2^{2n}: closed-form EDC against the direct sum, and EDT/T20/T30 to
    show that they differ (no single T60 exists; a fixture characterisation, not a threshold).

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_7_10/m2_9_schroeder_edc.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

import numpy as np  # noqa: E402

FS = 48000


def edc_closed(r: float, L: int, n: np.ndarray) -> np.ndarray:
    """(r^{2n} - r^{2L}) / (1 - r^2), written as r^{2n} (1 - r^{2(L-n)}) / (1 - r^2) with both differences from expm1:
    1 - r^2 is about 1e-5 here, so the naive difference would lose about 11 digits to cancellation."""
    lr = math.log(r)
    return np.exp(2.0 * n * lr) * (-np.expm1(2.0 * (L - n) * lr)) / (-math.expm1(2.0 * lr))


def edc_cumsum(e: np.ndarray) -> np.ndarray:
    return np.cumsum(e[::-1])[::-1]


def edc_fsum(e: np.ndarray, idx: np.ndarray) -> np.ndarray:
    return np.array([math.fsum(e[int(i):]) for i in idx])


def decay_time(edc_db: np.ndarray, start_db: float, stop_db: float, fs: int = FS) -> dict:
    """Least-squares line through the EDC (dB, re E(0)) between the first sample at or below start_db and the first
    sample at or below stop_db; decay time = time for 60 dB at the fitted slope."""
    below_start = np.nonzero(edc_db <= start_db)[0]
    below_stop = np.nonzero(edc_db <= stop_db)[0]
    if below_start.size == 0 or below_stop.size == 0:
        return {"value_s": None, "reason": "range_not_reached"}
    i0, i1 = int(below_start[0]), int(below_stop[0])
    if start_db == 0.0:
        i0 = 0
    t = np.arange(i0, i1 + 1, dtype=np.float64) / fs
    y = edc_db[i0:i1 + 1]
    A = np.vstack([t, np.ones_like(t)]).T
    slope, _ = np.linalg.lstsq(A, y, rcond=None)[0]
    return {"value_s": float(-60.0 / slope), "i0": i0, "i1": i1, "n_points": int(i1 - i0 + 1)}


def to_db(E: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore"):
        return 10.0 * np.log10(E / E[0])


RANGES = {"EDT": (0.0, -10.0), "T20": (-5.0, -25.0), "T30": (-5.0, -35.0)}


def main() -> int:
    out: dict = {"fs_hz": FS, "claims": {}}
    ok = True

    # 1 + 2: closed form against direct sums; exact linear decay gives T60 for every range
    c1 = []
    for t60 in (0.3, 1.0, 2.5):
        r = 10.0 ** (-3.0 / (t60 * FS))
        L = int(round(3.0 * t60 * FS))  # 180 dB of decay: truncation term 1e-18 relative
        n = np.arange(L, dtype=np.float64)
        e = np.exp(2.0 * n * math.log(r))
        E_closed = edc_closed(r, L, n)
        E_cum = edc_cumsum(e)
        sub = np.unique(np.linspace(0, L - 1, 200).astype(np.int64))
        E_f = edc_fsum(e, sub)
        rel_cum = float(np.max(np.abs(E_cum - E_closed) / E_closed))
        rel_fsum = float(np.max(np.abs(E_f - E_closed[sub]) / E_closed[sub]))
        db = to_db(E_closed)
        times = {k: decay_time(db, *v) for k, v in RANGES.items()}
        rel_t = {k: abs(v["value_s"] - t60) / t60 for k, v in times.items()}
        row = {"t60_s": t60, "r": r, "length_samples": L, "max_rel_err_cumsum_vs_closed": rel_cum,
               "max_rel_err_fsum_vs_closed_200pts": rel_fsum, "decay_times": times, "rel_err_vs_t60": rel_t}
        # criterion: a-priori numerical (float64 sums of ~1e5 terms; 1e-9 relative is a generous rounding bound)
        row["pass"] = rel_cum < 1e-9 and rel_fsum < 1e-12 and max(rel_t.values()) < 1e-9
        ok &= row["pass"]
        c1.append(row)
    out["claims"]["1_2_exact_exponential"] = {
        "criterion": "closed form = direct sums (rel < 1e-12 fsum, < 1e-9 cumsum); EDT, T20, T30 = T60 (rel < 1e-9)",
        "criterion_basis": "a-priori float64 rounding allowance for sums of 1e4..1e5 positive terms", "rows": c1}

    # 3: truncation bias as a function of capture length L = k T60
    t60 = 1.0
    r = 10.0 ** (-3.0 / (t60 * FS))
    c3 = []
    for k in (0.5, 0.6, 0.75, 1.0, 1.25, 1.5, 2.0):
        L = int(round(k * t60 * FS))
        n = np.arange(L, dtype=np.float64)
        E = edc_closed(r, L, n)
        E_dir = edc_cumsum(np.exp(2.0 * n * math.log(r)))
        db = to_db(E)
        row = {"k_capture_over_t60": k, "length_samples": L,
               "closed_vs_cumsum_max_rel": float(np.max(np.abs(E_dir[:-1] - E[:-1]) / E[:-1]))}
        for name, rng in RANGES.items():
            d = decay_time(db, *rng)
            row[name] = None if d["value_s"] is None else {"value_s": d["value_s"],
                                                            "rel_bias": d["value_s"] / t60 - 1.0}
        c3.append(row)
    out["claims"]["3_truncation_bias"] = {"t60_s": t60, "rows": c3,
                                          "note": "values are properties of the definition; no threshold implied"}

    # 4: expected-value noise floor; uncompensated, exact subtraction, intersection truncation + tail correction
    c4 = []
    L = int(round(2.0 * t60 * FS))  # capture 2 T60 long (120 dB of decay)
    n = np.arange(L, dtype=np.float64)
    for pnr in (40.0, 50.0, 60.0, 70.0, 80.0):
        q = 10.0 ** (-pnr / 10.0)
        e = np.exp(2.0 * n * math.log(r)) + q
        E_noisy = edc_cumsum(e)
        E_sub = E_noisy - q * (L - n)                       # exact subtraction of the known floor
        n_i = int(math.floor(-pnr / (20.0 * math.log10(r))))  # r^{2 n_i} = q (rounded down to a sample)
        E_tr = edc_cumsum(np.exp(2.0 * n[:n_i] * math.log(r)) + q)  # noisy energy, truncated at n_i
        tail = math.exp(2.0 * n_i * math.log(r)) / (-math.expm1(2.0 * math.log(r)))
        E_trc = E_tr + tail
        row = {"pnr_db": pnr, "intersection_samples": n_i, "intersection_s": n_i / FS}
        for label, E_ in (("uncompensated", E_noisy), ("exact_subtraction", E_sub),
                          ("truncated_at_intersection", E_tr), ("truncated_plus_tail_correction", E_trc)):
            db = to_db(E_[E_ > 0]) if label == "exact_subtraction" else to_db(E_)
            d = decay_time(db, *RANGES["T30"])
            row[label] = None if d["value_s"] is None else {"T30_s": d["value_s"], "rel_bias": d["value_s"] / t60 - 1}
        # the tail-corrected truncated curve minus q(n_i - n) equals the infinite-length decay EDC exactly
        E_inf = np.exp(2.0 * n[:n_i] * math.log(r)) / (-math.expm1(2.0 * math.log(r)))
        row["tail_corrected_minus_noise_vs_infinite_max_rel"] = float(
            np.max(np.abs((E_trc - q * (n_i - n[:n_i])) - E_inf) / E_inf))
        c4.append(row)
    out["claims"]["4_noise_floor_expected_value"] = {
        "t60_s": t60, "capture_s": L / FS, "rows": c4,
        "scope": "expected-value algebra only; the iterative Lundeby estimation from a noisy realisation is NOT checked"}

    # 5: double-slope decay
    t1, t2, a1, a2 = 0.4, 2.0, 1.0, 10.0 ** (-20.0 / 10.0)  # late slope starts 20 dB below the early one
    r1, r2 = 10.0 ** (-3.0 / (t1 * FS)), 10.0 ** (-3.0 / (t2 * FS))
    L = int(round(3.0 * t2 * FS))
    n = np.arange(L, dtype=np.float64)
    e = a1 * np.exp(2 * n * math.log(r1)) + a2 * np.exp(2 * n * math.log(r2))
    E_closed = a1 * edc_closed(r1, L, n) + a2 * edc_closed(r2, L, n)
    rel = float(np.max(np.abs(edc_cumsum(e) - E_closed) / E_closed))
    db = to_db(E_closed)
    times = {k: decay_time(db, *v)["value_s"] for k, v in RANGES.items()}
    out["claims"]["5_double_slope"] = {"t60_early_s": t1, "t60_late_s": t2, "late_level_db_re_early": -20.0,
                                       "closed_vs_cumsum_max_rel": rel, "decay_times_s": times,
                                       "pass": rel < 1e-9}
    ok &= rel < 1e-9

    out["all_exact_checks_pass"] = bool(ok)
    path = C.write_result("m2_9_schroeder_edc", out)
    print(f"wrote {path}; exact checks pass: {ok}")
    for row in c3:
        print("truncation k=", row["k_capture_over_t60"], {k: (None if row[k] is None else round(row[k]['rel_bias'], 5))
                                                         for k in RANGES})
    for row in c4:
        print("PNR", row["pnr_db"], {k: (None if row[k] is None else round(row[k]['rel_bias'], 5)) for k in
                                     ("uncompensated", "exact_subtraction", "truncated_at_intersection",
                                      "truncated_plus_tail_correction")})
    print("double slope", times)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
