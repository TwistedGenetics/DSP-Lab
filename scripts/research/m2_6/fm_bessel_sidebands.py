"""M2.6 research verification: FM/PM sideband amplitudes (Jacobi-Anger, Bessel J_n) against a direct DFT.

Claims checked (docs/M2_6_IMPLEMENTATION_PLAN.md, R3 rows marked "Verified here"):

V-FM-1  The DFT of a coherent PM/FM signal x[n] = cos(2 pi c n/N + phi_c + beta sin(2 pi m n/N + phi_m)) equals the
        Jacobi-Anger prediction: sideband n at the signed bin c + n m with complex amplitude (cosine phase, contract
        C3) J_n(beta) exp(j(phi_c + n phi_m)), distributed onto DFT bins by the exact rule
        X[b]/N = sum_i s_i/2 [f_i = b mod N] + conj(s_i)/2 [-f_i = b mod N].
V-FM-2  J_{-n}(beta) = (-1)^n J_n(beta) (DLMF 10.4.1) is what the signal contains: a prediction that omits the sign
        disagrees with the DFT.
V-FM-3  A sideband with c + n m < 0 reflects onto |c + n m| with its complex amplitude conjugated (a sign change of a
        sine-phase component); collisions with direct sidebands add coherently. Mutant predictions (no conjugation,
        power sum) disagree with the DFT.
V-FM-4  J_n from an exact rational power series (Fraction arithmetic with a rigorous alternating-tail bound) agrees
        with scipy.special.jv; the bound |J_n(x)| <= (x/2)^n / n! (DLMF 10.14.4) and the sum
        J_0^2 + 2 sum J_k^2 = 1 (DLMF 10.23.3) hold numerically.
V-FM-5  Continuous-time feedback FM y = sin(theta + beta y) (0 <= beta < 1) has the Fourier sine series
        y = sum_n (2 / (n beta)) J_n(n beta) sin(n theta) (Kepler's equation u - beta sin u = theta, with u the phase).
        Checked against a direct DFT of the Newton solution of Kepler's equation, and the discrete one-sample-delay
        recursion y[n] = sin(theta_n + beta y[n-1]) (and its two-sample-average variant) is shown to converge to it
        as the oversampling factor L grows (rate measured, not assumed).

Folds across fs/2 are M2.3 territory; the rule above is used here as an explicitly PROVISIONAL research reference
for the fold bookkeeping (M2.3 owns the fold calculator, docs/MATHEMATICAL_CONTRACTS.md C13).

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/fm_bessel_sidebands.py
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"  # forced: three agents share a 2-CPU machine

import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from fractions import Fraction  # noqa: E402

import numpy as np  # noqa: E402
import scipy.special  # noqa: E402  (cross-check only)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import direct_dft_bins, max_abs, write_json  # noqa: E402

TAIL_TOL = Fraction(1, 10 ** 30)


def bessel_series(n: int, x: Fraction) -> tuple[Fraction, Fraction, int]:
    """J_n(x), n >= 0, x rational, from the power series sum_m (-1)^m (x/2)^(2m+n) / (m! (m+n)!) in exact rational
    arithmetic. Stops when the next term is below TAIL_TOL and every later term is smaller than its predecessor
    (h^2 < (m+1)(m+n+1)); the alternating tail is then bounded by the next term. Returns (value, tail bound, terms)."""
    if n < 0:
        raise ValueError("n >= 0")
    h = x / 2
    h2 = h * h
    term = h ** n / math.factorial(n)
    s = term
    m = 0
    while True:
        ratio = h2 / ((m + 1) * (m + n + 1))
        nxt = -term * ratio
        if abs(nxt) < TAIL_TOL and ratio < 1:
            return s, abs(nxt), m + 1
        term = nxt
        s += term
        m += 1


class BesselTable:
    """Cache of exact-series J_n(x) for integer n (negative n by DLMF 10.4.1 only where asked)."""

    def __init__(self) -> None:
        self.cache: dict[tuple[int, Fraction], tuple[float, float]] = {}

    def j(self, n: int, x: Fraction) -> float:
        key = (abs(n), x)
        if key not in self.cache:
            v, bound, _ = bessel_series(abs(n), x)
            self.cache[key] = (float(v), float(bound))
        v = self.cache[key][0]
        return v * (-1) ** abs(n) if n < 0 else v


def fm_signal(N: int, c: int, m: int, beta: float, phi_c: float, phi_m: float) -> np.ndarray:
    n = np.arange(N, dtype=np.int64)
    th_c = (2.0 * np.pi / N) * np.mod(c * n, N).astype(np.float64)
    th_m = (2.0 * np.pi / N) * np.mod(m * n, N).astype(np.float64)
    return np.cos(th_c + phi_c + beta * np.sin(th_m + phi_m))


def predict(N: int, c: int, m: int, amps: dict[int, float], phi_c: float, phi_m: float, mode: str = "correct"
            ) -> tuple[np.ndarray, list[dict]]:
    """Predicted X[b]/N for b = 0..N/2 from sideband amplitudes amps[n] (already signed per the mode).
    mode: 'correct' | 'no_conjugation_on_reflection'."""
    P = np.zeros(N, dtype=np.complex128)
    log = []
    for n, a in amps.items():
        f = c + n * m
        s = a * complex(math.cos(phi_c + n * phi_m), math.sin(phi_c + n * phi_m))
        if mode == "no_conjugation_on_reflection" and f < 0:
            f = -f  # wrong: moves the component to +|f| with its amplitude unchanged
        P[f % N] += s / 2
        P[(-f) % N] += s.conjugate() / 2
        r = f - N * round(f / N)
        if 0 < f < N / 2:
            mech = "direct"
        elif f < 0 and -f < N / 2:
            mech = "reflected_below_0hz"
        elif f in (0,):
            mech = "dc"
        else:
            mech = "folded_or_wrapped (M2.3 territory)"
        log.append({"n": n, "signed_bin": f, "observed_bin": abs(int(r)), "residual_sign": int(np.sign(r)),
                    "mechanism": mech})
    return P[: N // 2 + 1], log


def run_case(name: str, N: int, c: int, m: int, beta: Fraction, phi_c: float, phi_m: float, bt: BesselTable,
             n_cut: int) -> dict:
    b = float(beta)
    x = fm_signal(N, c, m, b, phi_c, phi_m)
    bins = np.arange(N // 2 + 1)
    X = direct_dft_bins(x, bins) / N
    amps = {n: bt.j(n, beta) for n in range(-n_cut, n_cut + 1)}
    P, log = predict(N, c, m, amps, phi_c, phi_m)
    err = X - P
    # mutants
    amps_nosign = {n: bt.j(abs(n), beta) for n in amps}
    P_nosign, _ = predict(N, c, m, amps_nosign, phi_c, phi_m)
    P_noconj, _ = predict(N, c, m, amps, phi_c, phi_m, mode="no_conjugation_on_reflection")
    # power-sum mutant: |X[b]| predicted as sqrt(sum |s_i/2|^2) over contributions to b
    pow_acc = np.zeros(N, dtype=np.float64)
    for n, a in amps.items():
        f = c + n * m
        pow_acc[f % N] += (abs(a) / 2) ** 2
        pow_acc[(-f) % N] += (abs(a) / 2) ** 2
    P_pow = np.sqrt(pow_acc[: N // 2 + 1])
    # collisions: bins that receive more than one sideband with |J| > 1e-12
    contrib: dict[int, list[int]] = {}
    for n, a in amps.items():
        if abs(a) < 1e-12:
            continue
        f = c + n * m
        for bb in {f % N, (-f) % N}:  # a set: DC and Nyquist receive a component once, not twice
            if bb <= N // 2:
                contrib.setdefault(int(bb), []).append(n)
    collisions = {k: v for k, v in sorted(contrib.items()) if len(v) > 1}
    mech_counts: dict[str, int] = {}
    for e in log:
        if abs(amps[e["n"]]) > 1e-12:
            mech_counts[e["mechanism"]] = mech_counts.get(e["mechanism"], 0) + 1
    # omitted-sideband bound (DLMF 10.14.4): sum over |n| > n_cut of (beta/2)^|n| / |n|!, both signs
    h = b / 2
    tail = 2 * sum(h ** k / math.factorial(k) for k in range(n_cut + 1, n_cut + 60))
    out = {
        "N": N, "carrier_bin": c, "modulator_bin": m, "beta": beta, "phi_c_rad": phi_c, "phi_m_rad": phi_m,
        "sidebands_modelled": f"|n| <= {n_cut}",
        "omitted_sideband_amplitude_bound": tail,
        "max_abs_error_dft_vs_prediction": max_abs(err),
        "max_abs_component_half_amplitude": max_abs(P),
        "mutant_sign_of_J_minus_n_omitted_max_abs_error": max_abs(X - P_nosign),
        "mutant_reflection_without_conjugation_max_abs_error": max_abs(X - P_noconj),
        "mutant_power_sum_max_magnitude_error": max_abs(np.abs(X) - P_pow),
        "mechanism_counts_nonnegligible": mech_counts,
        "collision_bins": {str(k): v for k, v in list(collisions.items())[:40]},
        "collision_bin_count": len(collisions),
    }
    print(f"  {name}: beta={b:g} max|DFT-pred|={out['max_abs_error_dft_vs_prediction']:.2e}  "
          f"mutants: no-sign {out['mutant_sign_of_J_minus_n_omitted_max_abs_error']:.2e}, "
          f"no-conj {out['mutant_reflection_without_conjugation_max_abs_error']:.2e}, "
          f"power-sum {out['mutant_power_sum_max_magnitude_error']:.2e}; collisions {len(collisions)}; {mech_counts}")
    return out


def series_checks(bt: BesselTable, betas: list[Fraction], n_max: int) -> dict:
    rows = []
    worst = 0.0
    worst_neg = 0.0
    bound_viol = 0
    neumann = []
    for beta in betas:
        b = float(beta)
        js = [bt.j(n, beta) for n in range(0, n_max + 1)]
        sp = scipy.special.jv(np.arange(0, n_max + 1), b)
        sp_neg = scipy.special.jv(-np.arange(0, n_max + 1), b)
        d = max_abs(np.array(js) - sp)
        dneg = max_abs(np.array([(-1) ** n * js[n] for n in range(n_max + 1)]) - sp_neg)
        worst = max(worst, d)
        worst_neg = max(worst_neg, dneg)
        for n in range(n_max + 1):
            if abs(js[n]) > (b / 2) ** n / math.factorial(n) * (1 + 1e-15):
                bound_viol += 1
        tails = [bt.cache[(n, beta)][1] for n in range(n_max + 1)]
        s = js[0] ** 2 + 2 * math.fsum(v * v for v in js[1:])
        neumann.append({"beta": beta, "J0^2+2sum(Jk^2)-1": s - 1.0})
        carson = js[0] ** 2 + 2 * math.fsum(js[k] ** 2 for k in range(1, int(math.floor(b)) + 2))
        rows.append({"beta": beta, "max_abs_series_minus_scipy": d, "max_abs_(-1)^n_series_minus_scipy_jv(-n)": dneg,
                     "max_series_tail_bound": max(tails),
                     "power_fraction_within_n_le_floor_beta_plus_1": carson})
    return {"n_range": f"0..{n_max}", "per_beta": rows, "max_abs_series_minus_scipy": worst,
            "max_abs_identity_check_vs_scipy_negative_order": worst_neg,
            "dlmf_10_14_4_bound_violations": bound_viol, "neumann_sum": neumann}


def kepler_feedback(bt: BesselTable) -> dict:
    out = []
    for beta in (Fraction(3, 10), Fraction(7, 10), Fraction(9, 10)):
        b = float(beta)
        K = 12
        # Kepler-Bessel reference: complex amplitude (cosine phase) of harmonic n = -j * 2 J_n(n b) / (n b)
        ref = np.array([-1j * 2.0 * bt.j(n, n * beta) / (n * b) for n in range(1, K + 1)])
        # independent: Newton solution of u - b sin u = theta on a fine grid, direct DFT
        M = 4096
        theta = 2.0 * np.pi * np.arange(M) / M
        u = theta.copy()
        for _ in range(60):
            u = u - (u - b * np.sin(u) - theta) / (1.0 - b * np.cos(u))
        resid = max_abs(u - b * np.sin(u) - theta)
        y = np.sin(u)
        Y = direct_dft_bins(y, np.arange(1, K + 1)) * 2.0 / M
        newton_err = max_abs(Y - ref)
        # discrete recursions at oversampling L (P0 = 64 samples per period at L = 1)
        P0 = 64
        conv = {"one_sample_delay": [], "two_sample_average": []}
        for L in (1, 2, 4, 8, 16, 32, 64, 128, 256):
            P = P0 * L
            th = 2.0 * np.pi * np.arange(P) / P
            th_list = th.tolist()
            for variant in conv:
                y1 = 0.0
                y2 = 0.0
                periods = 30
                last = np.empty(P)
                for per in range(periods):
                    for i in range(P):
                        fb = y1 if variant == "one_sample_delay" else 0.5 * (y1 + y2)
                        v = math.sin(th_list[i] + b * fb)
                        y2 = y1
                        y1 = v
                        if per == periods - 1:
                            last[i] = v
                C = direct_dft_bins(last, np.arange(1, K + 1)) * 2.0 / P
                conv[variant].append({"L": L, "max_abs_harmonic_error_vs_continuous": max_abs(C - ref),
                                      "fundamental_phase_error_rad": float(np.angle(C[0] / ref[0]))})
        for variant, rows in conv.items():
            for a, bb in zip(rows[:-1], rows[1:]):
                bb["error_ratio_vs_previous_L"] = a["max_abs_harmonic_error_vs_continuous"] / bb[
                    "max_abs_harmonic_error_vs_continuous"]
        out.append({"beta": beta, "harmonics": K, "kepler_newton_residual_max": resid,
                    "max_abs_newton_dft_minus_kepler_bessel_series": newton_err,
                    "reference_amplitudes_peak": [abs(v) for v in ref],
                    "recursion_convergence": conv})
        r1 = conv["one_sample_delay"]
        print(f"  feedback FM beta={b:g}: |Newton DFT - Kepler series| = {newton_err:.2e}; one-sample-delay "
              f"error L=1 {r1[0]['max_abs_harmonic_error_vs_continuous']:.3e}, L=256 "
              f"{r1[-1]['max_abs_harmonic_error_vs_continuous']:.3e}")
    return {"cases": out}


def main() -> None:
    started = time.perf_counter()
    bt = BesselTable()
    print("M2.6 research: FM/PM Bessel sidebands against direct DFT")
    betas = [Fraction(1), Fraction(5, 2), Fraction(5), Fraction(10)]
    cases = []
    # A: carrier and modulator coprime with N, no reflection and no fold for any sideband above 1e-9
    for beta in betas:
        cases.append(run_case("A_direct", 4096, 1024, 37, beta, 0.0, 0.0, bt, n_cut=60))
    # B: sine carrier, fc = 3 fm: sidebands below 0 Hz reflect onto direct sidebands (coherent collisions)
    cases.append(run_case("B_reflection_sine_carrier", 4096, 300, 100, Fraction(5), -math.pi / 2, 0.0, bt, n_cut=60))
    # C: fold across fs/2 with non-zero phases (provisional fold bookkeeping, M2.3 owns the fold calculator)
    cases.append(run_case("C_fold_nyquist", 4096, 1900, 97, Fraction(5), 0.3, 1.1, bt, n_cut=60))
    # D: reflection and multiple wraps together, high index, non-zero phases
    cases.append(run_case("D_reflect_and_fold_high_index", 4096, 150, 211, Fraction(10), 0.7, -0.4, bt, n_cut=60))
    names = ["A_direct"] * 4 + ["B_reflection_sine_carrier", "C_fold_nyquist", "D_reflect_and_fold_high_index"]
    for nm, cs in zip(names, cases):
        cs["case"] = nm
    print("Series checks")
    sc = series_checks(bt, betas + [Fraction(1, 10), Fraction(20)], n_max=45)
    print(f"  max |series - scipy| = {sc['max_abs_series_minus_scipy']:.2e}; identity vs scipy jv(-n) "
          f"{sc['max_abs_identity_check_vs_scipy_negative_order']:.2e}; DLMF 10.14.4 violations "
          f"{sc['dlmf_10_14_4_bound_violations']}; Neumann max dev "
          f"{max(abs(r['J0^2+2sum(Jk^2)-1']) for r in sc['neumann_sum']):.2e}")
    print("Feedback FM (Kepler) checks")
    kf = kepler_feedback(bt)
    path = write_json("fm_bessel_sidebands", {
        "claims": ["V-FM-1", "V-FM-2", "V-FM-3", "V-FM-4", "V-FM-5"],
        "dft": "direct summation with exact integer reduction of b*n mod N (no FFT)",
        "bessel_reference": "exact rational power series (fractions.Fraction), alternating tail bound < 1e-30",
        "fold_rule_status": "PROVISIONAL research reference; M2.3 owns the fold calculator",
        "cases": cases, "series_checks": sc, "feedback_fm_kepler": kf,
        "max_abs_error_all_cases": max(c["max_abs_error_dft_vs_prediction"] for c in cases),
    }, __file__, started)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
