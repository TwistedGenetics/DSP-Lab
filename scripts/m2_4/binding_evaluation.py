"""M2.4 binding statistical evaluation harness (AC-RS-8, the five runnable statements) with freeze record and rehearsal.

Normative: docs/M2_4_PREREGISTRATION.md, Revision 4 (R4-2 runnable table, R4-4 fixtures and decisions, R4-5 order,
R4-6 freeze record and refusals, R4-7 roots). Revision 4 was committed before this file existed. Nothing here may
change a threshold, alpha, n, SNR or family.

    python scripts/m2_4/binding_evaluation.py --freeze                 # integration authority, clean tree
    python scripts/m2_4/binding_evaluation.py --binding                # integration authority, ONCE, clean tree
    python scripts/m2_4/binding_evaluation.py --freeze --rehearsal     # throwaway roots, never evidence
    python scripts/m2_4/binding_evaluation.py --rehearsal

What is evaluated: line coverage (joint 95 % F(2, nu) region of one designated line) and detection at 6, 9, 12 and
15 dB, n = 2000 captures each, first on the calibration roots and then, once, on the held-out roots derived from
the freeze commit. Only the held-out counts decide. AC-RS-7, latency coverage and ripple coverage are NOT RUNNABLE
(R4-2) and stay UNEVALUATED; the negative-control, latency and ripple roots are never touched.

Safety (R4-6): a reserved root is refused unless binding=True; binding refuses a dirty tree, a trial count other than
2000 and any output directory but the default; every mode refuses a spent root, a missing or mismatching freeze
record and a second held-out run; results are written once (exclusive creation).

Independence: truths come from dsp_lab.reference (kernels.lm_image_components, zone fold); the measurement is
dsp_lab.analysis.resampling.component_lines, which never imports the reference. This script is not production code.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import subprocess
import sys
import time
from fractions import Fraction as Fr
from pathlib import Path
from typing import Any, Callable

import numpy as np

REPO = Path(__file__).resolve().parents[2]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

import scipy  # noqa: E402
from scipy import stats  # noqa: E402

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import resampling as RS  # noqa: E402
from dsp_lab.errors import MeasurementError  # noqa: E402
from dsp_lab.reference import folding as RF, kernels as K  # noqa: E402
from dsp_lab.signals import resamplers as R  # noqa: E402

# ------------------------------------------------------------------------------------------- pre-registered constants
CFG = "8.0.0"
N_TRIALS = 2000                       # per statement (AC-RS-8; OWNER-025)
SIGMA = 0.05                          # R4-4
N_REF = 1001                          # R3-1: nu = N_ref - 1 = 1000
NU = float(N_REF - 1)
P_FA = 1e-3                           # per line (AC-RS-8)
SNR_DB = (6, 9, 12, 15)
COVERAGE_NOMINAL, COVERAGE_BAND_LEVEL = 0.95, 0.99
PD_BAND_LEVEL = 0.999
PD_QUADRATURE_TOLERANCE = 1e-9        # R4-4: the freeze is refused beyond it
FS_IN = Fr(48000)
FAMILIES = ("line-coverage", "detection")
STATEMENTS = ("line-coverage",) + tuple(f"detection-{d}dB" for d in SNR_DB)

CALIBRATION_LABELS = {
    "line-coverage": "DSP-LAB M2.4 pre-registration v1 calibration line-coverage",
    "detection": "DSP-LAB M2.4 pre-registration v1 calibration detection",
}
HELD_OUT_LABEL = "DSP-LAB M2.4 held-out {family} {commit}"
REHEARSAL_LABEL = "DSP-LAB M2.4 round 9 harness rehearsal (throwaway, never evidence)"
TEST_LABEL = "DSP-LAB M2.4 round 9 harness tests (throwaway, never evidence)"

# Reserved roots (R4-7). Only the two calibration roots below may ever be used here, and only with binding=True.
BINDING_CALIBRATION_ROOTS = {"line-coverage": 5275324496601373807, "detection": 4867512506078119994}
RESERVED_ROOTS = frozenset({
    5275324496601373807, 4867512506078119994,                       # used by the binding run
    837007940343446286, 4394108686856909906, 8456843351981038264,   # negative controls, latency, ripple: NOT used
    7837581508907984706,                                            # M2.4 development unit tests (never evidence)
    1237220207295204858, 1371141928125753100, 3639307289535041094, 3908729496994581303, 705931587789708071,
    491674386282860425, 6946862995386537270, 3292170249665418337, 752266532224825752, 2183645625617922479,
    7232007805453073452, 6276149275515170723,                       # the twelve M2.5 roots
})
# Spent and fixture roots (docs/MATHEMATICAL_CONTRACTS.md rounds 2 to 8; pre-registration R2-5 and R4-7).
SPENT_ROOTS = frozenset({
    2026120101, 2026120199, 2026120201, 2026120260, 2026120301, 2026120310, 2026120330, 2026120390, 2026120408,
    424242, 515151, 616161, 8621589100574668733, 202612039001, 6811335227627918038, 20261201, 1716288729057577909,
    20261202, 2026120401, 2026120402, 2026120403, 0x4D325F35, 8688658170942165211, 1309319215251134699,
    569177142998195345, 3476959494557341653,
    6720007954351585845, 6578885290113052349, 7532007681253041688, 4946591704028248134, 1058174003571135471,
    4369278130279365780, 5357519435059469170, 3264176829999000212,
    3236298130695892696, 6243691988499733736,
    5390672648421093896, 2439252599816443446,
    7750783221241440966, 7840993215975546327,
    3126500631285872118,                                            # round 9: M2.4 lab-case fixture label
    # round 9: spent by the rehearsal of this harness (results/m2.4/rehearsal/, never evidence); added after it ran
    923852291546843184, 852371388743903204, 8746668928324912774, 1536611007344007054,
    # round 9, other workstreams (re-checked by the integration authority after the merge, before the freeze):
    # E6-T2 and its pilot, E-G2 and its pilot, gate test fixtures, the two M2.5 rehearsals, the M2.5 lab label
    4363811741964249049, 5095159411090736761, 8617061222415404649, 2977320995366384904, 1085546435360236453,
    5349649809043244092, 5808521719385462726, 8221971974121053505, 4075218614699075053,
    # round 10: E-A3B, its pilot and timing roots; E-G3 and its pilot
    1661315417380615961, 3563512051651773585, 772290750459366247, 2539821435512410541, 9075624579332800218,    # round 11: exploratory validation E-T1 of the trusted-detection gate (pre-registration R5-6; never evidence);
    # listed from the commit that registered them, so this harness refuses them in every mode
    4003493905734016557, 2372105274857577282,
})

SOURCES = (
    "src/dsp_lab/analysis/resampling.py", "src/dsp_lab/analysis/lines.py", "src/dsp_lab/analysis/folding.py",
    "src/dsp_lab/analysis/transfer.py", "src/dsp_lab/signals/resamplers.py", "src/dsp_lab/reference/kernels.py",
    "src/dsp_lab/reference/multirate.py", "src/dsp_lab/reference/folding.py",
    "src/dsp_lab/reference/convergence.py", "scripts/m2_4/binding_evaluation.py", "docs/M2_4_PREREGISTRATION.md",
    f"src/dsp_lab/configs/measurement-config-{CFG}.json",
)

RUNNABLE = {    # docs/M2_4_PREREGISTRATION.md R4-2
    "AC-RS-1": ("runnable", "binding CI on three platforms (not this harness)"),
    "AC-RS-2": ("partly", "LAB-RS-013, 014 need interface 2.7; LAB-RS-005 at full size exceeds max_lines; no "
                          "route-A consistency function"),
    "AC-RS-3": ("runnable", "LAB-RS-013 excepted (interface 2.7)"),
    "AC-RS-4": ("runnable", ""),
    "AC-RS-5": ("partly", "LAB-RS-012 with D changing every sample (interface 2.7); nu = 1e-6 and 1e-3 off any "
                          "practical grid; latency in noise has no production interval"),
    "AC-RS-6": ("partly", "N10: its named status needs interface 2.7 (10 of 11)"),
    "AC-RS-7": ("not runnable", "the M2.4 gate (plan R5.9) does not exist: 'trusted' report is undefined"),
    "AC-RS-8": ("partly", "5 of 7 statements; latency coverage and ripple coverage have no production interval"),
    "AC-RS-9": ("runnable", ""),
    "AC-RS-10": ("not runnable", "no resampling entries of profiles P1 to P4, no evaluation layer for M2.4"),
    "AC-RS-11": ("partly", "mutants of code that does not exist cannot be exposed"),
    "AC-RS-12": ("runnable", "full suite and evidence hashes (integration authority, CI)"),
    "AC-RS-13": ("runnable", "stimuli are regenerated from the roots, not archived; one SHA-256 per array"),
    "AC-RS-14": ("runnable", "timings of the M2.4 test files"),
}
UNEVALUATED_STATEMENTS = {
    "AC-RS-7 (six negative-control families)": "not runnable: gate missing (R4-3); root 837007940343446286 unused",
    "AC-RS-8 latency coverage": "not runnable: latency has no noise interval; root 4394108686856909906 unused",
    "AC-RS-8 ripple coverage": "not runnable: no ripple interval in production; root 8456843351981038264 unused",
}


class Refusal(RuntimeError):
    """The harness refuses to proceed. ``code`` names the rule (R4-6)."""

    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code


# ------------------------------------------------------------------------------------------- roots, hashes, git

def root(label: str) -> int:
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16) % 2**63


def lf_sha256(path: Path) -> str:
    """SHA-256 of a text file after replacing CRLF with LF (platform independent)."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def source_hashes(repo: Path = REPO) -> dict[str, str]:
    return {s: lf_sha256(Path(repo) / s) for s in SOURCES}


def git_state(repo: Path = REPO) -> dict[str, Any]:
    def run(*a: str) -> str:
        return subprocess.run(["git", *a], cwd=repo, check=True, capture_output=True, text=True).stdout
    return {"commit": run("rev-parse", "HEAD").strip(), "clean": run("status", "--porcelain").strip() == ""}


def recorded_spent_roots(dirs) -> set[int]:
    """Roots recorded by earlier held-out (or rehearsal held-out analogue) runs: every held_out_started.json found
    one level below the given directories."""
    out: set[int] = set()
    for d in dirs:
        d = Path(d)
        if not d.is_dir():
            continue
        for marker in list(d.glob("held_out_started.json")) + list(d.glob("*/held_out_started.json")):
            rec = json.loads(marker.read_text(encoding="utf-8"))
            out.update(int(v) for v in rec.get("roots_spent_by_this_run", {}).values())
    return out


def check_roots(roots: dict[str, int], *, binding: bool, recorded: set[int] = frozenset()) -> None:
    """Refuse spent roots always; reserved roots unless binding, and then only the two calibration roots in their
    own family. Called before any random number is drawn."""
    for family, r in roots.items():
        r = int(r)
        if r in SPENT_ROOTS or r in recorded:
            raise Refusal("SPENT_ROOT", f"root {r} ({family}) is recorded as spent")
        if r in RESERVED_ROOTS:
            if not binding:
                raise Refusal("RESERVED_ROOT", f"root {r} ({family}) is reserved; it needs binding mode")
            if BINDING_CALIBRATION_ROOTS.get(family) != r:
                raise Refusal("RESERVED_ROOT", f"root {r} is reserved for another use than {family}")
    if len(set(roots.values())) != len(roots):
        raise Refusal("ROOT_COLLISION", "two families share a root")


def phase_roots(mode: str, freeze_commit: str, label: str | None = None) -> dict[str, dict[str, Any]]:
    """Labels and roots of both phases (R4-4, R4-7)."""
    if mode == "binding":
        cal = dict(CALIBRATION_LABELS)
        held = {f: HELD_OUT_LABEL.format(family=f, commit=freeze_commit) for f in FAMILIES}
    elif mode == "rehearsal":
        base = label or REHEARSAL_LABEL
        cal = {f: f"{base} calibration-analogue {f}" for f in FAMILIES}
        held = {f: f"{base} held-out-analogue {f} {freeze_commit}" for f in FAMILIES}
    else:
        raise Refusal("BAD_MODE", f"unknown mode {mode!r}")
    return {"calibration": {"labels": cal, "roots": {f: root(v) for f, v in cal.items()}},
            "held_out": {"labels": held, "roots": {f: root(v) for f, v in held.items()}}}


# ------------------------------------------------------------------------------------------- design values

def band(n: int, p: float, level: float) -> tuple[int, int]:
    """Central binomial band, both ends included (the rule of round3_preregistration_power.py)."""
    return int(stats.binom.ppf((1 - level) / 2, n, p)), int(stats.binom.isf((1 - level) / 2, n, p))


def prob_inside(n: int, p: float, lo: int, hi: int) -> float:
    return float(stats.binom.cdf(hi, n, p) - stats.binom.cdf(lo - 1, n, p))


def pd_ncf(snr_db: float, nu: float = NU, p_fa: float = P_FA) -> float:
    """Pd = P(F(2, nu; lambda) > F_{1 - P_FA}(2, nu)), lambda = 2 SNR (R2-4), by SciPy's noncentral F."""
    return float(stats.ncf.sf(stats.f.isf(p_fa, 2, nu), 2, nu, 2.0 * 10 ** (snr_db / 10)))


def pd_quadrature(snr_db: float, nu: float = NU, p_fa: float = P_FA, points: int = 8001) -> float:
    """The same probability by an independent route (NumPy and math only, apart from the critical value):
    T/2 > c  <=>  chi'2_2(lambda) > 2 c s with s = chi2_nu / nu independent. The survival function of the
    noncentral chi-square with 2 degrees of freedom is the Poisson mixture
    sum_j Pois(j; lambda/2) exp(-x) sum_{m <= j} x^m / m!, x = c s; the outer integral over the density of s is a
    composite Simpson rule on mean +- 14 standard deviations."""
    lam = 2.0 * 10 ** (snr_db / 10)
    c = float(stats.f.isf(p_fa, 2, nu))
    sd = math.sqrt(2.0 / nu)
    s = np.linspace(max(1e-12, 1 - 14 * sd), 1 + 14 * sd, points)
    k = nu / 2.0
    log_g = k * math.log(k) - math.lgamma(k) + (k - 1) * np.log(s) - k * s           # density of chi2_nu / nu
    x = c * s
    jmax = int(lam / 2 + 12 * math.sqrt(lam / 2 + 1) + 40)
    j = np.arange(jmax + 1)
    log_pois = -lam / 2 + j * math.log(lam / 2) - np.array([math.lgamma(v + 1.0) for v in j])
    log_terms = j[None, :] * np.log(x)[:, None] - np.array([math.lgamma(v + 1.0) for v in j])[None, :]
    inner = np.cumsum(np.exp(log_terms), axis=1) * np.exp(-x)[:, None]                 # Q(1 + j, x)
    q = inner @ np.exp(log_pois)
    f = np.exp(log_g) * q
    h = s[1] - s[0]
    return float(h / 3 * (f[0] + f[-1] + 4 * f[1:-1:2].sum() + 2 * f[2:-1:2].sum()))


def design(n: int = N_TRIALS) -> dict[str, Any]:
    """Bands and reference probabilities for n trials per statement, by the pre-registered rules."""
    lo, hi = band(n, COVERAGE_NOMINAL, COVERAGE_BAND_LEVEL)
    out: dict[str, Any] = {"n_trials": n, "pre_registered_size": n == N_TRIALS, "nu": NU, "p_fa_per_line": P_FA,
                           "line-coverage": {"nominal": COVERAGE_NOMINAL, "band_level": COVERAGE_BAND_LEVEL,
                                             "band": [lo, hi],
                                             "prob_inside_if_correct": prob_inside(n, COVERAGE_NOMINAL, lo, hi),
                                             "critical_F_0.95_2_nu": float(stats.f.ppf(COVERAGE_NOMINAL, 2, NU))}}
    p_all = out["line-coverage"]["prob_inside_if_correct"]
    for d in SNR_DB:
        pd, pq = pd_ncf(d), pd_quadrature(d)
        blo, bhi = band(n, pd, PD_BAND_LEVEL)
        inside = prob_inside(n, pd, blo, bhi)
        p_all *= inside
        out[f"detection-{d}dB"] = {"snr_db": d, "lambda": 2.0 * 10 ** (d / 10), "pd_ncf": pd, "pd_quadrature": pq,
                                   "pd_abs_difference": abs(pd - pq), "band_level": PD_BAND_LEVEL,
                                   "band": [blo, bhi], "prob_inside_if_correct": inside}
    out["quadrature_agrees"] = all(out[f"detection-{d}dB"]["pd_abs_difference"] <= PD_QUADRATURE_TOLERANCE
                                   for d in SNR_DB)
    out["chance_failure_of_a_correct_system_on_the_five_statements"] = 1.0 - p_all
    out["critical_F_1-P_FA_2_nu"] = float(stats.f.isf(P_FA, 2, NU))
    out["mutant_m2_critical_F_1-P_FA_1_nu"] = float(stats.f.isf(P_FA, 1, NU))
    return out


# ------------------------------------------------------------------------------------------- fixtures (R4-4)

def kaiser_sinc(L: int, n: int, beta: float, cutoff: float) -> tuple[np.ndarray, int]:
    c = (n - 1) // 2
    j = np.arange(-c, c + 1)
    return L * 2 * cutoff * np.sinc(2 * cutoff * j) * np.kaiser(n, beta), -c


def true_line(tones, n_in: int, L: int, M: int, taps: np.ndarray, j0: int, out_bin: int) -> complex:
    """True complex amplitude on one output bin: reference lm_image_components, C16 zone reflection, coherent sum."""
    fs_out = FS_IN * L / M
    n_out = n_in * L // M
    total, found = 0j, False
    for c, a, phi in tones:
        cs = K.lm_image_components(Fr(c, n_in) * FS_IN, FS_IN, L, M, taps, j0=j0, amplitude=a, phase_rad=phi)
        for comp in cs.components:
            fa, direction, _ = RF.zone_fold(comp.frequency_hz, fs_out)
            if fa * n_out / fs_out != out_bin:
                continue
            s = complex(comp.amplitude)
            total += complex(s.real, 0.0) if (fa == 0 or 2 * fa == fs_out) else (s.conjugate() if direction < 0
                                                                                  else s)
            found = True
    if not found:
        raise ValueError("no component on the designated bin")
    return total


class Fixture:
    """One pre-registered fixture: the clean capture, the plan, the designated bin and its true value."""

    def __init__(self, name: str, L: int, M: int, u: int, tones, proto, weights: str, designated_bin: int):
        self.name, self.L, self.M, self.u, self.tones = name, L, M, u, tuple(tones)
        self.taps, self.j0 = proto
        self.weights, self.bin = weights, designated_bin
        self.n_in, self.n_out = M * u, L * u
        self.decl = RS.declare_ratio(FS_IN, FS_IN * L / M, max_ratio_denominator=1000)
        self.plan = RS.plan_converter_stimulus(self.decl, [c for c, _, _ in self.tones], u)
        self.clean = R.mock_polyphase(R.tone_input(self.n_in, list(self.tones)), self.taps, self.j0, L, M,
                                      self.n_out)
        self.truth = true_line(self.tones, self.n_in, L, M, self.taps, self.j0, designated_bin)
        self.planned_bins = sorted({c.output_bin for c in self.plan.components})
        mine = [c for c in self.plan.components if c.output_bin == designated_bin]
        if len(mine) != 1 or mine[0].kind != RS.INTENDED or mine[0].tone != 0:
            raise ValueError("the designated line is not the single intended line of tone 0")

    def describe(self) -> dict[str, Any]:
        return {"name": self.name, "L": self.L, "M": self.M, "u": self.u, "n_out": self.n_out,
                "tones": [list(t) for t in self.tones], "prototype_taps": int(self.taps.size), "j0": self.j0,
                "weights": self.weights, "designated_output_bin": self.bin,
                "planned_output_bins": self.planned_bins, "truth": [self.truth.real, self.truth.imag],
                "sigma": SIGMA, "n_ref": N_REF, "nu": NU,
                "clean_capture_sha256": hashlib.sha256(self.clean.tobytes()).hexdigest()}


def coverage_fixture() -> Fixture:
    return Fixture("line-coverage", 3, 2, 32, ((3, 0.5, 0.3), (5, 0.25, -1.1), (6, 0.125, 2.0)),
                   kaiser_sinc(3, 97, 10.0, 0.45 / 3), "hann", 3)


def detection_fixture(snr_db: float) -> Fixture:
    proto = kaiser_sinc(5, 161, 10.0, 0.45 / 5)
    n_out, snr = 80, 10 ** (snr_db / 10)
    unit = true_line(((3, 1.0, 0.3),), 16, 5, 1, proto[0], proto[1], 3)
    a = math.sqrt(4.0 * SIGMA ** 2 * snr / n_out) / abs(unit)
    fx = Fixture(f"detection-{snr_db}dB", 5, 1, 16, ((3, a, 0.3), (5, 0.5, -1.1)), proto, "rectangular", 3)
    fx.snr_db = snr_db
    fx.snr_realised = abs(fx.truth) ** 2 * n_out / (4.0 * SIGMA ** 2)
    if len(fx.planned_bins) != 10:
        raise ValueError("the detection fixture must have exactly 10 planned bins (per-line alpha 1e-3)")
    return fx


def fixtures() -> dict[str, Fixture]:
    out = {"line-coverage": coverage_fixture()}
    for d in SNR_DB:
        out[f"detection-{d}dB"] = detection_fixture(d)
    return out


def streams(root_value: int, n_families: int, family_index: int, n: int):
    """R2-4: SeedSequence(root).spawn(F)[f].spawn(n)[i]."""
    return np.random.SeedSequence(int(root_value)).spawn(n_families)[family_index].spawn(n)


# ------------------------------------------------------------------------------------------- one statement

def run_statement(fx: Fixture, children, *, with_mutants: bool, manifest: list[str] | None = None) -> dict[str, Any]:
    """Evaluate one statement on the given per-capture streams. One trial per capture. Returns counts only: the
    decision against the band is made by ``judge``."""
    is_cov = fx.name == "line-coverage"
    f_cov = float(stats.f.ppf(COVERAGE_NOMINAL, 2, NU))
    f_known = float(stats.f.isf(P_FA, 1, NU))
    truth = np.array([fx.truth.real, fx.truth.imag])
    count = mutant = anomalies = unmodelled = disagree = bad_nu = 0
    errors_seen: dict[str, int] = {}
    digest = hashlib.sha256()
    t0 = time.perf_counter()
    for i, child in enumerate(children):
        rng = np.random.Generator(np.random.PCG64(child))
        y = fx.clean + SIGMA * rng.standard_normal(fx.n_out)            # capture noise first,
        ref = SIGMA * rng.standard_normal(N_REF)                        # then the noise reference (R4-4)
        hy, hr = hashlib.sha256(y.tobytes()).hexdigest(), hashlib.sha256(ref.tobytes()).hexdigest()
        digest.update((hy + hr).encode())
        if manifest is not None:
            manifest.append(f"{fx.name} {i} {hy} {hr}")
        try:
            ls = RS.component_lines(y, fx.plan, fx.decl, settle_out_samples=0, noise_reference=ref,
                                    weights=fx.weights)
        except MeasurementError as exc:
            errors_seen[exc.code] = errors_seen.get(exc.code, 0) + 1
            continue
        ln = ls.lines[fx.bin]
        if ln.output_bin != fx.bin or ln.nu != NU or ln.covariance is None:
            bad_nu += 1
            continue
        anomalies += any(x.status == RS.BLACK_BOX_ANOMALY for x in ls.lines if x.kind == RS.UNPLANNED)
        unmodelled += bool((ls.model_check or {}).get("unmodelled_content_suspected"))
        if is_cov:
            d = np.array([ln.amplitude_complex.real, ln.amplitude_complex.imag]) - truth
            C = np.array(ln.covariance, dtype=np.float64)
            count += bool(float(d @ np.linalg.solve(C, d)) / 2.0 <= f_cov)
            if with_mutants:                                             # m1: Cramer-Rao covariance (2 s2 / N) I
                crb = 2.0 * float(ls.noise["sigma2"]) / fx.n_out
                mutant += bool(float(d @ d) / crb / 2.0 <= f_cov)
        else:
            detected = ln.detected is True and ln.status == RS.LINE_DETECTED
            count += detected
            own = bool(float(stats.f.sf(ln.detection_statistic / 2.0, 2, ln.nu)) < P_FA)
            disagree += own != detected
            if with_mutants:                                             # m2: known-phase threshold F(1, nu)
                mutant += bool(ln.detection_statistic > f_known)
    n = len(children)
    out = {"statement": fx.name, "n_trials": n, "count": int(count),
           "by_product_captures_with_unplanned_anomaly_report": int(anomalies),
           "by_product_note": "reported, not judged; not AC-RS-7 (R4-3)",
           "captures_with_model_check_flag": int(unmodelled),
           "records_without_nu_1000": int(bad_nu), "measurement_errors": errors_seen,
           "arrays_sha256_chain": digest.hexdigest(), "seconds": time.perf_counter() - t0}
    if not is_cov:
        out["decision_cross_check_disagreements"] = int(disagree)
        out["snr_db"], out["snr_realised"] = fx.snr_db, fx.snr_realised
    if with_mutants:
        out["mutant_count"] = int(mutant)
    return out


def judge(rec: dict[str, Any], dsg: dict[str, Any]) -> dict[str, Any]:
    """PASS / FAIL / ERROR of one statement against its pre-registered band (R4-4)."""
    lo, hi = dsg[rec["statement"]]["band"]
    broken = (rec["records_without_nu_1000"] or rec["measurement_errors"]
              or rec.get("decision_cross_check_disagreements", 0))
    verdict = "ERROR" if broken else ("PASS" if lo <= rec["count"] <= hi else "FAIL")
    out = dict(rec, band=[lo, hi], verdict=verdict)
    if "mutant_count" in rec:
        out["mutant_exposed"] = not (lo <= rec["mutant_count"] <= hi)
    return out


def run_statements(roots: dict[str, int], n: int, *, binding: bool, with_mutants: bool,
                   recorded: set[int] = frozenset(), manifest: list[str] | None = None,
                   progress: Callable[[str], None] | None = None) -> list[dict[str, Any]]:
    """All five statements on one pair of roots, in the pre-registered order. The root check comes first: no
    random number is drawn from a refused root."""
    check_roots(roots, binding=binding, recorded=recorded)
    if binding and n != N_TRIALS:
        raise Refusal("TRIAL_COUNT", f"binding mode needs n = {N_TRIALS}, got {n}")
    dsg = design(n)
    out = []
    with config.use(config.load(CFG)):
        fxs = fixtures()
        plan = [("line-coverage", roots["line-coverage"], 1, 0)]
        plan += [(f"detection-{d}dB", roots["detection"], len(SNR_DB), k) for k, d in enumerate(SNR_DB)]
        for name, r, nf, fi in plan:
            rec = judge(run_statement(fxs[name], streams(r, nf, fi, n), with_mutants=with_mutants,
                                      manifest=manifest), dsg)
            rec["root"] = int(r)
            out.append(rec)
            if progress:
                progress(f"{name}: count {rec['count']} of {n}, band {rec['band']}, {rec['verdict']}, "
                         f"{rec['seconds']:.1f} s")
    return out


def criterion_outcome(statements: list[dict[str, Any]]) -> dict[str, Any]:
    """AC-RS-8 at criterion level (R4-4): never PASS in this evaluation."""
    verdicts = [s["verdict"] for s in statements]
    if "ERROR" in verdicts:
        outcome = "ERROR"
    elif "FAIL" in verdicts:
        outcome = "FAIL"
    else:
        outcome = "UNEVALUATED (partial)"
    return {"AC-RS-8": outcome,
            "AC-RS-8 statements evaluated": {s["statement"]: s["verdict"] for s in statements},
            "AC-RS-8 statements not evaluated": ["latency coverage", "ripple coverage"],
            "AC-RS-7": "UNEVALUATED", "AC-RS-10": "UNEVALUATED",
            "rule": "a partly runnable criterion is never PASS; a failed evaluated statement stands as FAIL"}


# ------------------------------------------------------------------------------------------- freeze and run

def environment() -> dict[str, str]:
    return {"python": platform.python_version(), "implementation": platform.python_implementation(),
            "numpy": np.__version__, "scipy": scipy.__version__, "platform": platform.platform()}


def _write_once(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "x", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    except FileExistsError:
        raise Refusal("ALREADY_WRITTEN", f"{path} exists; results are written once and never overwritten") from None


def _dump(obj: Any) -> str:
    return json.dumps(obj, indent=1, sort_keys=True) + "\n"


def default_out_dir(mode: str, repo: Path = REPO) -> Path:
    return Path(repo) / "results" / "m2.4" / mode


def freeze(mode: str, *, out_dir: Path | None = None, repo: Path = REPO, git: Callable[[], dict] | None = None,
           label: str | None = None, n_trials: int = N_TRIALS) -> dict[str, Any]:
    """Write the freeze record once (AC-RS-13, R4-6). Clean tree required."""
    out_dir = Path(out_dir) if out_dir else default_out_dir(mode, repo)
    if mode == "binding" and (n_trials != N_TRIALS or label is not None
                              or out_dir.resolve() != default_out_dir(mode, repo).resolve()):
        raise Refusal("BINDING_PARAMETERS", "binding mode takes no label, trial count or output directory")
    state = (git or (lambda: git_state(repo)))()
    if not state["clean"]:
        raise Refusal("DIRTY_TREE", "the freeze needs a clean committed tree")
    roots = phase_roots(mode, state["commit"], label)
    recorded = recorded_spent_roots([Path(repo) / "results" / "m2.4", out_dir.parent])
    check_roots(roots["calibration"]["roots"], binding=(mode == "binding"), recorded=recorded)
    check_roots(roots["held_out"]["roots"], binding=(mode == "binding"), recorded=recorded)
    if set(roots["calibration"]["roots"].values()) & set(roots["held_out"]["roots"].values()):
        raise Refusal("ROOT_COLLISION", "a held-out root equals a calibration root")
    dsg = design(n_trials)
    if not dsg["quadrature_agrees"]:
        raise Refusal("PD_QUADRATURE", "Pd by SciPy ncf and by the independent quadrature differ by more than "
                                       f"{PD_QUADRATURE_TOLERANCE}")
    with config.use(config.load(CFG)):
        active = config.active()
        cfg = {"version": active.version, "sha256": active.sha256}
        fx = {k: v.describe() for k, v in fixtures().items()}
        det = detection_fixture(6)
        ls = RS.component_lines(det.clean + SIGMA * np.cos(0.7 * np.arange(det.n_out) ** 2), det.plan, det.decl,
                                settle_out_samples=0,
                                noise_reference=SIGMA * np.cos(0.9 * np.arange(N_REF) ** 2), weights="rectangular")
        nu_probe = ls.lines[det.bin].nu                     # deterministic probe (no random number): nu as recorded
    record = {
        "record": "M2.4 freeze record (AC-RS-13)", "mode": mode,
        "evidence": mode == "binding",
        "freeze_commit": state["commit"], "source_sha256_lf": source_hashes(repo), "configuration": cfg,
        "default_configuration_version": config.active().version, "environment": environment(),
        "n_trials": n_trials, "roots": roots,
        "roots_refused": {"spent": sorted(SPENT_ROOTS), "reserved": sorted(RESERVED_ROOTS),
                          "recorded_by_earlier_runs": sorted(recorded)},
        "roots_reserved_and_not_used": {"negative controls (AC-RS-7)": 837007940343446286,
                                        "latency coverage": 4394108686856909906,
                                        "ripple coverage": 8456843351981038264},
        "design": dsg, "fixtures": fx, "declared_nu_per_detection_fixture": NU,
        "nu_recorded_by_production_on_a_deterministic_probe": nu_probe,
        "runnable_table": {k: {"class": v[0], "reason": v[1]} for k, v in RUNNABLE.items()},
        "unevaluated_statements": UNEVALUATED_STATEMENTS,
        "command": " ".join(sys.argv), "written_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    if nu_probe != NU:
        raise Refusal("NU", f"the production record gives nu = {nu_probe}, not {NU}")
    _write_once(out_dir / "freeze_record.json", _dump(record))
    return record


def run(mode: str, *, out_dir: Path | None = None, repo: Path = REPO, git: Callable[[], dict] | None = None,
        n_trials: int = N_TRIALS, progress: Callable[[str], None] | None = None) -> dict[str, Any]:
    """Calibration phase, then the held-out phase once (R4-4, R4-5 step 5). Step 0 (freeze check) comes first."""
    out_dir = Path(out_dir) if out_dir else default_out_dir(mode, repo)
    binding = mode == "binding"
    if mode not in ("binding", "rehearsal"):
        raise Refusal("BAD_MODE", f"unknown mode {mode!r}")
    if binding and n_trials != N_TRIALS:
        raise Refusal("TRIAL_COUNT", f"binding mode needs n = {N_TRIALS}; a test trial count is refused")
    if binding and out_dir.resolve() != default_out_dir(mode, repo).resolve():
        raise Refusal("BINDING_PARAMETERS", "binding mode writes to results/m2.4/binding only")
    state = (git or (lambda: git_state(repo)))()
    if not state["clean"]:
        raise Refusal("DIRTY_TREE", "the run needs a clean committed tree")
    fr_path = out_dir / "freeze_record.json"
    if not fr_path.is_file():
        raise Refusal("NO_FREEZE_RECORD", f"{fr_path} is missing: run --freeze first and commit the record")
    fr = json.loads(fr_path.read_text(encoding="utf-8"))
    if fr.get("mode") != mode:
        raise Refusal("FREEZE_MISMATCH", f"the freeze record is for mode {fr.get('mode')!r}")
    now = source_hashes(repo)
    changed = sorted(k for k in set(now) | set(fr["source_sha256_lf"]) if now.get(k) != fr["source_sha256_lf"].get(k))
    if changed:
        raise Refusal("FREEZE_MISMATCH", f"sources differ from the freeze record: {changed}")
    with config.use(config.load(CFG)):
        if config.active().sha256 != fr["configuration"]["sha256"]:
            raise Refusal("FREEZE_MISMATCH", "configuration hash differs from the freeze record")
    if fr["n_trials"] != n_trials:
        raise Refusal("FREEZE_MISMATCH", f"the freeze record is for n = {fr['n_trials']}")
    if (out_dir / "held_out_started.json").exists() or (out_dir / "held_out_result.json").exists():
        raise Refusal("SECOND_RUN", "a held-out run was already started here; it runs once and is never repeated")
    cal_roots = {k: int(v) for k, v in fr["roots"]["calibration"]["roots"].items()}
    held_roots = {k: int(v) for k, v in fr["roots"]["held_out"]["roots"].items()}
    recorded = recorded_spent_roots([Path(repo) / "results" / "m2.4", out_dir.parent])
    check_roots(cal_roots, binding=binding, recorded=recorded)
    check_roots(held_roots, binding=binding, recorded=recorded)
    if design(n_trials) != fr["design"]:
        raise Refusal("FREEZE_MISMATCH", "bands or Pd recomputed now differ from the freeze record")
    head = {"mode": mode, "evidence": binding, "freeze_commit": fr["freeze_commit"], "run_commit": state["commit"],
            "n_trials": n_trials, "pre_registered_size": n_trials == N_TRIALS, "environment": environment(),
            "configuration": fr["configuration"], "command": " ".join(sys.argv)}
    if not binding:
        head["note"] = "REHEARSAL on throwaway roots: never evidence for any criterion"

    # ---- calibration phase: may be repeated, every run kept (new numbered file)
    k = 1
    while (out_dir / f"calibration_run_{k:03d}.json").exists():
        k += 1
    t0 = time.perf_counter()
    man: list[str] = []
    cal = run_statements(cal_roots, n_trials, binding=binding, with_mutants=True, recorded=recorded, manifest=man,
                         progress=(lambda m: progress("calibration " + m)) if progress else None)
    cal_rec = dict(head, phase="calibration", roots=cal_roots, labels=fr["roots"]["calibration"]["labels"],
                   statements=cal, seconds=time.perf_counter() - t0,
                   decides="nothing: only the held-out counts decide (R4-4)",
                   mutation_exposure={"m1 Cramer-Rao covariance in the coverage decision (must leave the band)":
                                      cal[0]["mutant_exposed"],
                                      "m2 known-phase threshold, 6 dB (must leave the band)": cal[1]["mutant_exposed"],
                                      "m2 known-phase threshold, 9 dB (must leave the band)": cal[2]["mutant_exposed"],
                                      "m2 at 12 and 15 dB (recorded, not required)":
                                      [cal[3]["mutant_exposed"], cal[4]["mutant_exposed"]]},
                   manifest_file=f"calibration_run_{k:03d}_manifest.txt",
                   manifest_sha256=hashlib.sha256("\n".join(man).encode()).hexdigest())
    _write_once(out_dir / f"calibration_run_{k:03d}_manifest.txt", "\n".join(man) + "\n")
    _write_once(out_dir / f"calibration_run_{k:03d}.json", _dump(cal_rec))

    # ---- held-out phase: once. The marker is written before the first held-out number is drawn.
    _write_once(out_dir / "held_out_started.json", _dump(dict(
        head, roots_spent_by_this_run=held_roots,
        note="written before the first held-out number was drawn; a second run is refused")))
    t1 = time.perf_counter()
    man = []
    held = run_statements(held_roots, n_trials, binding=binding, with_mutants=False,
                          recorded=recorded, manifest=man,
                          progress=(lambda m: progress("held-out " + m)) if progress else None)
    result = dict(head, phase="held_out", roots=held_roots, labels=fr["roots"]["held_out"]["labels"],
                  statements=held, outcomes=criterion_outcome(held), seconds=time.perf_counter() - t1,
                  total_seconds=time.perf_counter() - t0, calibration_file=f"calibration_run_{k:03d}.json",
                  runnable_table=fr["runnable_table"], unevaluated_statements=fr["unevaluated_statements"],
                  manifest_file="held_out_manifest.txt",
                  manifest_sha256=hashlib.sha256("\n".join(man).encode()).hexdigest(),
                  written_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    _write_once(out_dir / "held_out_manifest.txt", "\n".join(man) + "\n")
    _write_once(out_dir / "held_out_result.json", _dump(result))
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--freeze", action="store_true", help="write the freeze record (clean tree)")
    ap.add_argument("--binding", action="store_true", help="binding mode: reserved roots, n = 2000, run once")
    ap.add_argument("--rehearsal", action="store_true", help="identical code path on throwaway roots")
    ap.add_argument("--label", help="rehearsal only: another throwaway label base")
    ap.add_argument("--out-dir", help="rehearsal only: another output directory")
    ap.add_argument("--test-trials", type=int, help="rehearsal only: a reduced trial count (refused by --binding)")
    a = ap.parse_args(argv)
    try:
        if a.binding and a.rehearsal:
            raise Refusal("BAD_MODE", "choose --binding or --rehearsal")
        mode = "rehearsal" if a.rehearsal else "binding"
        if not a.rehearsal and not a.binding and not a.freeze:
            raise Refusal("BAD_MODE", "nothing to do: --freeze, --binding or --rehearsal")
        if mode == "binding" and (a.label or a.out_dir or a.test_trials is not None):
            raise Refusal("BINDING_PARAMETERS", "--label, --out-dir and --test-trials are refused in binding mode")
        n = N_TRIALS if a.test_trials is None else a.test_trials
        out = Path(a.out_dir) if a.out_dir else None
        if a.freeze:
            rec = freeze(mode, out_dir=out, label=a.label, n_trials=n)
            print(f"freeze record written for mode {mode} at commit {rec['freeze_commit']}")
            for ph in ("calibration", "held_out"):
                print(f"  {ph} roots: {rec['roots'][ph]['roots']}")
            print("commit the record, then run with the same mode flag (without --freeze)")
            return 0
        res = run(mode, out_dir=out, n_trials=n, progress=lambda m: print(m, flush=True))
        print(json.dumps(res["outcomes"], indent=1))
        print(f"total {res['total_seconds']:.0f} s; evidence: {res['evidence']}")
        return 0
    except Refusal as r:
        print(f"REFUSED {r}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
