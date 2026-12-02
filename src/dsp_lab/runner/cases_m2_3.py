"""M2.3 Stage B lab self-validation: spectral line measurement (LAB-LINE-001 .. analytic, LAB-LINE-N01 negative).

Every case is pinned to the candidate configuration 8.0.0 (the default stays 4.0.0; 8.0.0 is not promoted); the
version and hash are recorded in each case result. Contract C19; criteria docs/M2_3_STAGE_B_PREREGISTRATION.md.

Independence: signals are synthesised by dsp_lab.reference.folding.sampled (exact integer phase reduction, written
independently of the analyser) from complex amplitudes written here; folded line values come from Stage A's coherent
sum checked against the brute-force DFT of dsp_lab.reference.folding. The analyser under test
(dsp_lab.analysis.lines) is never its own reference. The verdicts are the lab's: lines.py returns measurements only.

This module is imported at the end of dsp_lab.runner.cases_m2_1_ca.
"""
from __future__ import annotations

import json
import math
from fractions import Fraction as Fr
from typing import Any

import numpy as np

from dsp_lab import config, errors
from dsp_lab.analysis import folding
from dsp_lab.analysis import lines as LN
from dsp_lab.reference import folding as RF
from dsp_lab.runner.cases import K, T
from dsp_lab.runner.cases_m2_1 import exact
from dsp_lab.runner.framework import CaseBody, case, check, expect_error

CFG = "8.0.0"
FS = Fr(48000)
N = 4096
J_AMP = ("Noise-free line recovery: Householder QR of a design with condition number <= ~2 and exact phase reduction "
         "(P12) gives a relative error ~ p kappa eps < 1e-13; bound |c_hat - c| <= line_amplitude_numerical_rel |c| + "
         "line_amplitude_numerical_abs (1e-9, 1e-12; P13 per-line criterion).")
J_PHASE = "Noise-free phase of a line with |c| >= 1e-3: error <= line_amplitude error / |c| < 1e-9 rad (bound 1e-9)."
J_STAT = ("Seeded noisy capture (sigma 0.01, PCG64 root 20261202, stream 3; outcome margins checked: |z| < 1.3, model-"
          "check p 0.64, noise-only minimum p 0.47 against alpha/M 0.0033): a standardised error beyond 4.5 has "
          "probability < 1e-5 per line for a correct estimator.")


def _s(v: Any) -> str:
    """Categorical value of a list outcome (checks compare scalars or strings)."""
    return json.dumps(v)


def ln(case_id: str, title: str, provenance: str, kind: str = "analytic"):
    return case(case_id, title, area="LINE", kind=kind, dsp_ids=(), provenance=provenance, config=CFG)


def _amp_tol(c: complex) -> Any:
    bound = K("line_amplitude_numerical_rel") * abs(c) + K("line_amplitude_numerical_abs")
    return T("abs", bound, "amplitude", J_AMP, key="line_amplitude_numerical_rel")


def line_checks(m: LN.LineMeasurement, truth: list[complex], label: str) -> list:
    out = []
    for rec, c in zip(m.lines, truth):
        tag = f"{label}: {rec['kind']} line at bin {rec['bin']:g}"
        if rec["kind"] == folding.INTERIOR:
            est = complex(*rec["complex_amplitude"])
            out.append(check(f"{tag}: |c_hat - c|", "amplitude", abs(est - c), 0.0, _amp_tol(c), "construction"))
            if abs(c) >= 1e-3:
                dphi = math.remainder(rec["phase_rad"] - math.atan2(c.imag, c.real), 2 * math.pi)
                out.append(check(f"{tag}: phase error (cosine convention)", "rad", abs(dphi), 0.0,
                                 T("abs", K("line_phase_numerical_rad"), "rad", J_PHASE,
                                   key="line_phase_numerical_rad"), "construction"))
        else:
            out.append(check(f"{tag}: signed real value error", "amplitude", abs(rec["signed_value"] - c.real), 0.0,
                             _amp_tol(c), "construction (C16: real line)"))
            out.append(exact(f"{tag}: no phase for a real line", _s(rec["phase_rad"]), _s(None)))
    return out


@ln("LAB-LINE-001", "Coherent lines recovered exactly: DC, three interior lines (amplitudes 1, 0.3, 1e-6) and Nyquist, "
    "rectangular and hann weighting", "construction; reference.folding.sampled (exact phase reduction)")
def line_coherent() -> CaseBody:
    comps = [(Fr(0), 0.05 + 0j), (Fr(37, N) * FS, complex(math.cos(0.3), math.sin(0.3))),
             (Fr(203, N) * FS, 0.3 * complex(math.cos(-1.1), math.sin(-1.1))), (Fr(811, N) * FS, 1e-6j),
             (FS / 2, -0.02 + 0j)]
    x = RF.sampled(comps, FS, N)
    checks: list = []
    meas: dict[str, Any] = {}
    for w in LN.WEIGHTINGS:
        m = LN.measure(x, FS, [f for f, _ in comps], weighting=w)
        checks += line_checks(m, [c for _, c in comps], w)
        checks.append(exact(f"{w}: kinds", _s([r["kind"] for r in m.lines]),
                             _s(["dc", "interior", "interior", "interior", "nyquist"])))
        meas[w] = {"condition_number": m.numerical["condition_number"],
                   "refinement": m.numerical["refinement_relative_corrections"]}
    return CaseBody({"signal": "coherent: DC, bins 37, 203, 811, Nyquist", "fs": str(FS), "n": N}, checks, {},
                    measurements=meas)


@ln("LAB-LINE-002", "Non-coherent lines recovered exactly at known frequencies (bins 37.3, 203.71, 811.45, 1500.2), "
    "rectangular and hann weighting", "construction; reference.folding.sampled")
def line_noncoherent() -> CaseBody:
    comps = [(Fr(373, 10 * N) * FS, 1.0 + 0j), (Fr(20371, 100 * N) * FS, 0.3j),
             (Fr(81145, 100 * N) * FS, -0.1 + 0.05j), (Fr(15002, 10 * N) * FS, 0.05 + 0j)]
    x = RF.sampled(comps, FS, N)
    checks: list = []
    for w in LN.WEIGHTINGS:
        m = LN.measure(x, FS, [f for f, _ in comps], weighting=w)
        checks += line_checks(m, [c for _, c in comps], w)
        checks.append(exact(f"{w}: every line resolved", _s([r["resolution"] for r in m.lines]), _s([LN.RESOLVED] * 4)))
    return CaseBody({"signal": "non-coherent four-line mix", "fs": str(FS), "n": N}, checks, {})


@ln("LAB-LINE-003", "Stage A to Stage B: 60 harmonics of a 1/k series at f0 = 5/96 fs fold and collide (Stage A "
    "coherent sums); every observed line is measured equal to the brute-force DFT of the sampled signal",
    "reference.folding.predicted_lines (brute-force DFT) and sampled")
def line_folded_series() -> CaseBody:
    n = 4800                                            # 96 | n: every fold is coherent
    f0 = Fr(5, 96) * FS
    comps = folding.harmonics(f0, [complex(0, -1.0 / k) for k in range(1, 61)])
    stage_a = folding.lines(comps, FS)
    x = RF.sampled([(c.frequency, c.amplitude) for c in comps], FS, n)
    ref = RF.predicted_lines([(c.frequency, c.amplitude) for c in comps], FS, n=n)
    m = LN.measure(x, FS, LN.requests_from_lines(stage_a), weighting="rectangular")
    checks: list = [exact("collisions present in the plan", any(L_.collision for L_ in stage_a), True)]
    for rec, la in zip(m.lines, stage_a):
        r = ref[la.observed]
        est = complex(*rec["complex_amplitude"]) if rec["kind"] == folding.INTERIOR else complex(rec["signed_value"], 0)
        checks.append(check(f"line {la.observed} Hz ({len(la.contributions)} contribution(s)): |measured - DFT|",
                            "amplitude", abs(est - r), 0.0, _amp_tol(r), "brute-force DFT"))
    return CaseBody({"signal": "1/k harmonic series, 60 harmonics, f0 = 5/96 fs", "fs": str(FS), "n": n}, checks, {})


@ln("LAB-LINE-004", "Resolution: a pair 0.2 bins apart (hann; canonical correlation 0.959) is not separately "
    "resolvable and its detection is withheld; a pair 1.5 bins apart is resolved",
    "design-only canonical correlation (pre-registration amendment 1)")
def line_resolution() -> CaseBody:
    x = np.random.default_rng([20261202, 4]).standard_normal(N)
    close = LN.measure(x, FS, [Fr(3000, 10 * N) * FS, Fr(3002, 10 * N) * FS, Fr(37, N) * FS], weighting="hann")
    far = LN.measure(x, FS, [Fr(3000, 10 * N) * FS, Fr(3015, 10 * N) * FS], weighting="hann")
    checks = [exact("0.2 bins: resolution", _s([r["resolution"] for r in close.lines]),
                    _s([LN.NOT_RESOLVABLE, LN.NOT_RESOLVABLE, LN.RESOLVED])),
              exact("0.2 bins: detection withheld", _s([r["detection"]["detected"] for r in close.lines[:2]]),
                    _s([None, None])),
              exact("0.2 bins: one flagged pair", _s([p["lines"] for p in close.pairs]), _s([[0, 1]])),
              exact("1.5 bins: resolved", _s([r["resolution"] for r in far.lines]), _s([LN.RESOLVED, LN.RESOLVED])),
              check("0.2 bins: canonical correlation above the limit", "", close.pairs[0]["correlation"], 0.9,
                    T("min", 0.9, "", "max_line_correlation (0.9) must be exceeded"), "design")]
    return CaseBody({"signal": "white noise (design-only quantities)", "fs": str(FS), "n": N}, checks, {})


@ln("LAB-LINE-005", "Seeded noisy capture: three lines detected with standardised errors below 4.5; a complete model "
    "passes the model check; noise alone gives no detection; an unmodelled line is flagged",
    "construction; seeded white noise with an independent noise reference")
def line_statistics() -> CaseBody:
    comps = [(Fr(373, 10 * N) * FS, 1.0 + 0j), (Fr(20371, 100 * N) * FS, 0.3j), (Fr(81145, 100 * N) * FS, -0.1 + 0j)]
    freqs = [f for f, _ in comps]
    x0 = RF.sampled(comps, FS, N)
    rng = np.random.default_rng([20261202, 3])
    e, nr = 0.01 * rng.standard_normal(N), 0.01 * rng.standard_normal(N)
    m = LN.measure(x0 + e, FS, freqs, noise=nr)
    m0 = LN.measure(e, FS, freqs, noise=nr)
    mu = LN.measure(x0 + e + RF.sampled([(Fr(12036, 10 * N) * FS, 0.05 + 0j)], FS, N), FS, freqs, noise=nr)
    checks: list = []
    for rec, (_, c) in zip(m.lines, comps):
        z = abs(complex(*rec["complex_amplitude"]) - c) / rec["u_amplitude"]
        checks.append(check(f"bin {rec['bin']:g}: standardised error", "", z, 0.0, T("abs", 4.5, "", J_STAT),
                            "construction"))
        checks.append(exact(f"bin {rec['bin']:g}: detected", rec["detection"]["detected"], True))
    checks += [exact("complete model: status", m.status, LN.OK),
               exact("noise only: detections", _s([r["detection"]["detected"] for r in m0.lines]), _s([False] * 3)),
               exact("unmodelled line at 5 sigma: status", mu.status, LN.UNMODELLED),
               exact("union bound: alpha per line", m.lines[0]["detection"]["alpha_per_line"], 0.01 / 3)]
    return CaseBody({"signal": "three non-coherent lines + white noise sigma 0.01", "fs": str(FS), "n": N,
                     "seed": "PCG64 [20261202, 3]"}, checks, {},
                    measurements={"noise": m.noise, "model_check": m.model_check})


@ln("LAB-LINE-N01", "Invalid inputs are measurement errors with stable codes: non-finite, too short, float or "
    "duplicated or out-of-range frequency, unknown weighting, rank deficiency, ill-conditioning, configuration "
    "without the lines settings", "C19 error list", kind="negative")
def line_errors() -> CaseBody:
    x = np.random.default_rng([20261202, 5]).standard_normal(N)
    f = Fr(1000)
    bad = x.copy()
    bad[7] = np.nan

    def under_4():
        with config.use(config.load("4.0.0")):
            LN.measure(x, FS, [f])
    ref = "C19 / pre-registration section 1"
    checks = [expect_error("non-finite sample", lambda: LN.measure(bad, FS, [f]), errors.NON_FINITE, ref),
              expect_error("32 samples", lambda: LN.measure(x[:32], FS, [f]), errors.TOO_SHORT, ref),
              expect_error("float frequency", lambda: LN.measure(x, FS, [1000.0]), errors.BAD_ARGUMENT, ref),
              expect_error("duplicated frequency", lambda: LN.measure(x, FS, [f, f]), errors.BAD_ARGUMENT, ref),
              expect_error("frequency above fs/2", lambda: LN.measure(x, FS, [Fr(30000)]), errors.BAD_ARGUMENT, ref),
              expect_error("unknown weighting", lambda: LN.measure(x, FS, [f], weighting="kaiser"),
                           errors.BAD_ARGUMENT, ref),
              expect_error("pair 1e-13 bins apart", lambda: LN.measure(x, FS, [f, f + Fr(1, 10 ** 13) * FS / N]),
                           errors.RANK_DEFICIENT, ref),
              expect_error("pair 1e-9 bins apart", lambda: LN.measure(x, FS, [f, f + Fr(1, 10 ** 9) * FS / N]),
                           errors.ILL_CONDITIONED, ref),
              expect_error("configuration 4.0.0 has no lines settings", under_4, errors.CONFIG_INVALID, ref)]
    return CaseBody({"signal": "white noise and constructed defects", "fs": str(FS), "n": N}, checks, {})
