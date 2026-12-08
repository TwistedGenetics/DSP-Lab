"""Resampling and sample-rate-conversion measurement (M2.4 production, increment 1).

Normative documents: docs/M2_4_PRODUCTION_INTERFACE.md (sections 1, 2.1 to 2.5, 2.8) and
docs/M2_4_PRODUCTION_INCREMENT_1.md (scope, decided readings and acceptance checks, committed before this module).
Authorised by OWNER-025, subject to independent review. Measurement layer only (C9): no verdict, profile or
recommendation is produced here, and no record contains a predicted value or a pass/fail. Characteristic (heritage)
behaviour is measured like any other behaviour and is never classed as a defect.

INDEPENDENCE (C13): this module never imports ``dsp_lab.reference``, ``dsp_lab.signals`` or ``dsp_lab.runner``.
Each function uses a derivation that differs from its reference (``reference/multirate.py``, ``reference/kernels.py``);
the two are compared in tests/analytic/test_m2_4_production_increment_1.py.

Conventions (interface section 1):
* Ratio: fs_out / fs_in = L / M with gcd(L, M) = 1; rates are exact rationals.
* Prototype: taps h[j] on high-rate indices j0 .. j0 + len(h) - 1 at fs_hi = L fs_in; y[n] = sum_k x[k] h[nM - kL]
  (raw gain L; band figures are in dB re L^2).
* Time (C15): t = 0 is input sample 0 = output sample 0; output sample n sits at input time n M / L. Field suffixes
  ``_in_samples``, ``_out_samples``, ``_high_rate_samples``, ``_hz``, ``_db``, ``_rad``.
* Phase (C3, C17): complex amplitudes c in x(t) = Re{c exp(j 2 pi f t)}, |c| peak, phases in (-pi, pi]; lines at 0 Hz
  and fs/2 are real (C16). Every line record carries ``phase_convention``.

Implemented: ``declare_ratio`` (2.1), ``plan_converter_stimulus`` (2.2, route B), ``recover_prototype`` (2.3, route
A), ``band_figures`` (2.4), ``component_lines`` (2.5, route B). Deferred: 2.6 and 2.7.

Error codes: the three ``RESAMPLE_*`` codes below are PROPOSED (interface section 2.8). They are string constants of
this module until the integration authority registers them in ``dsp_lab.errors`` (a protected file).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Callable, Sequence

import numpy as np

from dsp_lab import errors
from dsp_lab.analysis import folding, lines
from dsp_lab.errors import MeasurementError

METHOD_ID = "resampling.converter"
METHOD_REVISION = 1

# Proposed error codes (to be registered in dsp_lab.errors by the integration authority).
RESAMPLE_RATIO_INVALID = "RESAMPLE_RATIO_INVALID"
RESAMPLE_PLAN_INFEASIBLE = "RESAMPLE_PLAN_INFEASIBLE"
RESAMPLE_PHASE_COVERAGE_INSUFFICIENT = "RESAMPLE_PHASE_COVERAGE_INSUFFICIENT"
PROPOSED_ERROR_CODES = (RESAMPLE_RATIO_INVALID, RESAMPLE_PLAN_INFEASIBLE, RESAMPLE_PHASE_COVERAGE_INSUFFICIENT)

# Component classes (plan R5.3) and statuses.
INTENDED, IMAGE, DECIMATION_ALIAS, FOLDED_IMAGE = "intended", "image", "decimation_alias", "folded_image"
COMPONENT_KINDS = (INTENDED, IMAGE, DECIMATION_ALIAS, FOLDED_IMAGE)
UNPLANNED, MIXED = "unplanned", "mixed"
PROTOTYPE_RECOVERED, PROTOTYPE_NOT_RECOVERABLE = "prototype_recovered", "prototype_not_recoverable"
BAND_CERTIFIED, BAND_TONE_SAMPLED = "band_figure_certified", "band_figure_tone_sampled"
STOPBAND_UPPER_BOUND_ONLY = "stopband_upper_bound_only"
COLLISION_UNRESOLVED, NOT_IDENTIFIABLE = "collision_unresolved", "not_identifiable"
LINE_DETECTED, BELOW_NOISE_FLOOR, BLACK_BOX_ANOMALY = "line_detected", "below_noise_floor", "black_box_anomaly"
DETECTION_WITHHELD = "detection_withheld_no_noise_reference"
PHASE_CONVENTION = "cosine"
TIME_ORIGIN = "t = 0 at input sample 0 = output sample 0; output sample n at input time n M / L (C15)"

_U = 2.0 ** -53
#: Structural minimum of grid cells per tap: at 2 the scaled cell half-width (pi/G)(len/2) is <= pi/4 < 1, so the
#: Taylor terms of the enclosure decrease (docs/M2_4_PRODUCTION_INCREMENT_1.md section 3). Not an accuracy threshold.
MIN_GRID_CELLS_PER_LOBE = 2
MAX_TAYLOR_ORDER = 32
#: Implementation limit: taylor_order * grid_size complex values are held in memory.
MAX_GRID_WORK = 1 << 25
#: Error of the computed roots of unity assumed for the FFT rounding model (the trigonometric budget 16 u of the
#: reference floating-point model). PROVISIONAL: see the implementation note, section 3.
FFT_WEIGHT_ERROR = 16.0 * _U


def _gamma(k: int) -> float:
    return k * _U / (1.0 - k * _U)


def _is_int(v: Any) -> bool:
    return isinstance(v, (int, np.integer)) and not isinstance(v, (bool, np.bool_))


def _euclid(a: int, b: int) -> int:
    """Greatest common divisor by Euclid's algorithm (written out: the reference uses math.gcd)."""
    a, b = abs(a), abs(b)
    while b:
        a, b = b, a % b
    return a


# ===================================================================================== 2.1 ratio declaration

@dataclass(frozen=True)
class ConverterDeclaration:
    """A declared converter ratio: fs_out / fs_in = L / M in lowest terms; fs_high_rate_hz = L fs_in = M fs_out."""
    fs_in_hz: Fraction
    fs_out_hz: Fraction
    L: int
    M: int
    fs_high_rate_hz: Fraction


def _classify_rate(v: Any, name: str) -> tuple[str, Fraction | None]:
    if isinstance(v, (bool, np.bool_)):
        return "bad_type", None
    if _is_int(v):
        return "ok", Fraction(int(v))
    if isinstance(v, Fraction):
        return "ok", v
    if isinstance(v, (float, np.floating)):
        return ("float", None) if math.isfinite(float(v)) else ("non_finite", None)
    return "bad_type", None


def declare_ratio(fs_in_hz: int | Fraction, fs_out_hz: int | Fraction, *,
                  max_ratio_denominator: int) -> ConverterDeclaration:
    """Declare a converter ratio (interface 2.1). Rates are exact (int or Fraction, in Hz).

    Errors, in order of precedence: BAD_ARGUMENT (a rate that is not a number); BAD_SAMPLE_RATE (not finite or not
    positive); CONFIG_INVALID (``max_ratio_denominator`` not an integer >= 1); RESAMPLE_RATIO_INVALID (a float rate:
    a ratio is declared exactly, never by decimal rounding; or L or M above ``max_ratio_denominator``).
    """
    kinds = [(_classify_rate(v, n), n, v) for v, n in ((fs_in_hz, "fs_in_hz"), (fs_out_hz, "fs_out_hz"))]
    for (kind, _), name, v in kinds:
        if kind == "bad_type":
            raise MeasurementError(errors.BAD_ARGUMENT, f"{name} must be an int or a fractions.Fraction, got "
                                                        f"{type(v).__name__}", value=repr(v))
    for (kind, q), name, v in kinds:
        if kind == "non_finite" or (kind == "ok" and q <= 0) or (kind == "float" and float(v) <= 0):
            raise MeasurementError(errors.BAD_SAMPLE_RATE, f"{name} must be finite and positive, got {v!r}",
                                   value=repr(v))
    if not _is_int(max_ratio_denominator) or int(max_ratio_denominator) < 1:
        raise MeasurementError(errors.CONFIG_INVALID, "max_ratio_denominator must be an integer >= 1, got "
                                                      f"{max_ratio_denominator!r}")
    for (kind, _), name, v in kinds:
        if kind == "float":
            raise MeasurementError(RESAMPLE_RATIO_INVALID, f"{name} = {v!r} is a float: declare the rate as an exact "
                                                           "rational (int or fractions.Fraction)", value=repr(v))
    fs_in, fs_out = kinds[0][0][1], kinds[1][0][1]
    num = fs_out.numerator * fs_in.denominator
    den = fs_out.denominator * fs_in.numerator
    g = _euclid(num, den)
    L, M = num // g, den // g
    limit = int(max_ratio_denominator)
    if L > limit or M > limit:
        raise MeasurementError(RESAMPLE_RATIO_INVALID, f"reduced ratio L/M = {L}/{M} exceeds max_ratio_denominator "
                                                       f"= {limit}", L=L, M=M, max_ratio_denominator=limit)
    return ConverterDeclaration(fs_in, fs_out, L, M, L * fs_in)


def _check_decl(decl: Any) -> ConverterDeclaration:
    if not isinstance(decl, ConverterDeclaration):
        raise MeasurementError(errors.BAD_ARGUMENT, "decl must be a ConverterDeclaration (use declare_ratio)")
    ok = (_is_int(decl.L) and _is_int(decl.M) and decl.L >= 1 and decl.M >= 1
          and isinstance(decl.fs_in_hz, Fraction) and isinstance(decl.fs_out_hz, Fraction)
          and decl.fs_in_hz > 0 and decl.fs_out_hz > 0)
    if not ok or _euclid(decl.L, decl.M) != 1 or decl.fs_out_hz * decl.M != decl.fs_in_hz * decl.L \
            or decl.fs_high_rate_hz != decl.L * decl.fs_in_hz:
        raise MeasurementError(RESAMPLE_RATIO_INVALID, "inconsistent or non-reduced converter declaration "
                                                       f"(L/M = {getattr(decl, 'L', None)}/{getattr(decl, 'M', None)})")
    return decl


# ===================================================================================== 2.2 stimulus plan (route B)

@dataclass(frozen=True)
class PlannedComponent:
    """One component of one tone at the output. ``tone`` indexes ``ConverterPlan.tone_bins``; ``unfolded_bin`` is the
    output bin of the component before the fold about fs_out/2, in 0 .. N_out - 1; ``output_bin`` in 0 .. N_out/2;
    ``conjugated``: the folded line carries the conjugate amplitude (C16); ``kind``: component class (plan R5.3)."""
    tone: int
    image_index: int
    unfolded_bin: int
    output_bin: int
    conjugated: bool
    kind: str


@dataclass(frozen=True)
class ConverterPlan:
    """Coherent route-B plan: N_in = M u input samples, N_out = L u output samples, one period of every tone."""
    n_in_samples: int
    n_out_samples: int
    u: int
    components: tuple[PlannedComponent, ...]
    collisions: tuple[tuple[int, ...], ...]
    self_meetings: tuple[int, ...]
    tone_bins: tuple[int, ...] = ()

    @property
    def separable(self) -> bool:
        return not self.collisions and not self.self_meetings


def _fold_rate(decl: ConverterDeclaration) -> Fraction:
    """The rate at which the high-rate components fold: the OUTPUT rate."""
    return decl.fs_out_hz


def _unfolded_frequencies(c: int, decl: ConverterDeclaration, u: int) -> list[tuple[int, Fraction]]:
    """(i, f_i) with f_i = c fs_in / (M u) + i fs_in, i = 0 .. L - 1: the components of the high-rate domain."""
    f0 = Fraction(c, decl.M * u) * decl.fs_in_hz
    return [(i, f0 + i * decl.fs_in_hz) for i in range(decl.L)]


def _component_kind(image_index: int, f: Fraction, fs_out: Fraction) -> str:
    folded = 2 * f > fs_out            # strictly above the output Nyquist frequency (reading 1 of the note)
    if image_index == 0:
        return DECIMATION_ALIAS if folded else INTENDED
    return FOLDED_IMAGE if folded else IMAGE


def _conjugated(fo: folding.Fold) -> bool:
    return fo.kind == folding.INTERIOR and fo.residual < 0


def _collision_groups(by_bin: dict[int, list[PlannedComponent]]) -> tuple[tuple[int, ...], ...]:
    groups = {tuple(sorted({c.tone for c in comps})) for comps in by_bin.values()}
    return tuple(sorted(g for g in groups if len(g) > 1))


def _components_by_bin(components: Sequence[PlannedComponent]) -> dict[int, list[PlannedComponent]]:
    by_bin: dict[int, list[PlannedComponent]] = {}
    for comp in components:
        by_bin.setdefault(comp.output_bin, []).append(comp)
    return by_bin


def plan_converter_stimulus(decl: ConverterDeclaration, tone_bins: Sequence[int], u: int, *,
                            collisions_intended: bool = False) -> ConverterPlan:
    """Coherent stimulus plan of route B (interface 2.2): tone t at input bin c_t of N_in = M u samples.

    Derivation: the exact unfolded frequencies c_t fs_in / (M u) + i fs_in are folded at fs_out by
    ``analysis.folding.fold``; bins come from the signed residual; collisions from grouping equal folded bins.

    ``collisions_intended`` (an addition to the interface signature): with u < 2T + 2 no separable plan of T tones
    is guaranteed, and the plan is refused (RESAMPLE_PLAN_INFEASIBLE) unless the caller declares the collisions
    intended. Collisions and self-meetings are always listed, never hidden.

    Errors: BAD_ARGUMENT (u, tone list); RESAMPLE_RATIO_INVALID (declaration); RESAMPLE_PLAN_INFEASIBLE (a bin
    outside 0 .. N_in/2; u < 2T + 2 without ``collisions_intended``).
    """
    if not _is_int(u) or int(u) < 1:
        raise MeasurementError(errors.BAD_ARGUMENT, f"u must be an integer >= 1, got {u!r}")
    u = int(u)
    if isinstance(tone_bins, (str, bytes)) or not hasattr(tone_bins, "__iter__"):
        raise MeasurementError(errors.BAD_ARGUMENT, "tone_bins must be a sequence of integers")
    tones = list(tone_bins)
    if not tones or not all(_is_int(c) for c in tones):
        raise MeasurementError(errors.BAD_ARGUMENT, "tone_bins must be a non-empty sequence of integers")
    tones = [int(c) for c in tones]
    if len(set(tones)) != len(tones):
        raise MeasurementError(errors.BAD_ARGUMENT, "duplicated tone bins: one entry per tone")
    decl = _check_decl(decl)
    n_in, n_out = decl.M * u, decl.L * u
    for c in tones:
        if c < 0 or 2 * c > n_in:
            raise MeasurementError(RESAMPLE_PLAN_INFEASIBLE, f"input bin {c} is outside the record (0 .. N_in/2 = "
                                                             f"{Fraction(n_in, 2)})", tone_bin=c, n_in_samples=n_in)
    if u < 2 * len(tones) + 2 and not collisions_intended:
        raise MeasurementError(RESAMPLE_PLAN_INFEASIBLE, f"u = {u} < 2T + 2 = {2 * len(tones) + 2}: no separable "
                                                         "plan is guaranteed; enlarge u or declare the collisions "
                                                         "intended", u=u, tones=len(tones))
    fs_fold = _fold_rate(decl)
    bin_width = decl.fs_out_hz / n_out
    comps: list[PlannedComponent] = []
    for t, c in enumerate(tones):
        for i, f in _unfolded_frequencies(c, decl, u):
            fo = folding.fold(f, fs_fold)
            ob, rb = fo.observed / bin_width, fo.residual / bin_width
            if ob.denominator != 1 or rb.denominator != 1:
                raise MeasurementError(RESAMPLE_PLAN_INFEASIBLE, f"component {i} of tone bin {c} does not fall on "
                                                                 "an output bin", frequency_hz=str(f))
            rb_i = int(rb)
            comps.append(PlannedComponent(tone=t, image_index=i, unfolded_bin=rb_i if rb_i >= 0 else rb_i + n_out,
                                          output_bin=int(ob), conjugated=_conjugated(fo),
                                          kind=_component_kind(i, f, decl.fs_out_hz)))
    by_bin = _components_by_bin(comps)
    selfs = []
    for t in range(len(tones)):
        bins = [c.output_bin for c in comps if c.tone == t]
        if len(set(bins)) != len(bins) or any(b == 0 or 2 * b == n_out for b in bins):
            selfs.append(t)
    return ConverterPlan(n_in, n_out, u, tuple(comps), _collision_groups(by_bin), tuple(selfs), tuple(tones))


# ===================================================================================== 2.3 prototype recovery (route A)

@dataclass(frozen=True)
class PrototypeRecovery:
    """Route-A result. ``taps[i]`` is h[j0 + i] in the device's raw tap gain (no 1/L); an unrecovered tap is NaN
    (withheld, never 0). ``phase_coverage``: fraction of the M tap residues (j mod M) read by the impulses.
    ``unassigned_peak_abs``: largest |output sample| that no impulse response of the declared support explains
    (a measured value, not a verdict)."""
    taps: np.ndarray = field(repr=False)
    j0_high_rate_samples: int
    phase_coverage: Fraction
    residues_covered: tuple[int, ...]
    status: str
    taps_recovered: np.ndarray = field(repr=False, default=None)
    unassigned_peak_abs: float = 0.0
    L: int = 1
    M: int = 1


def _polyphase_tap_index(n: np.ndarray, k0: int, L: int, M: int) -> np.ndarray:
    """High-rate tap index read by output samples n for an impulse at input sample k0, from the polyphase
    decomposition y[n] = sum_m x[floor(nM/L) - m] h[mL + phi_n], phi_n = (nM) mod L (Crochiere and Rabiner):
    the impulse is the term m = floor(nM/L) - k0, so the index is m L + phi_n."""
    nm = n * M
    phi = nm % L
    m = nm // L - k0
    return m * L + phi


def recover_prototype(captures: Sequence[np.ndarray], decl: ConverterDeclaration, *,
                      impulse_positions_in_samples: Sequence[Sequence[int]], j0_high_rate_samples: int,
                      taps_len: int, min_phase_coverage_fraction: Fraction | int = Fraction(1)) -> PrototypeRecovery:
    """Read the prototype taps from impulse captures (interface 2.3). ``captures[i]`` is the output for unit
    impulses at input samples ``impulse_positions_in_samples[i]``; every capture starts at output sample 0.

    Errors, in order: BAD_ARGUMENT, LENGTH_MISMATCH (captures against position lists), NON_FINITE, CONFIG_INVALID
    (``min_phase_coverage_fraction`` outside (0, 1]), RESAMPLE_RATIO_INVALID, CAPTURE_TRUNCATED (a response starts
    before output sample 0, ends after the capture, or two responses overlap), RESAMPLE_PHASE_COVERAGE_INSUFFICIENT
    (coverage below ``min_phase_coverage_fraction``; the default 1 is the plan R8 value).
    """
    if isinstance(captures, np.ndarray) and captures.ndim == 1:
        raise MeasurementError(errors.BAD_ARGUMENT, "captures must be a sequence of 1-D arrays (one per impulse set)")
    caps = [np.asarray(c, dtype=np.float64) for c in captures]
    pos_sets = [list(p) for p in impulse_positions_in_samples]
    if not caps:
        raise MeasurementError(errors.BAD_ARGUMENT, "no capture")
    if len(caps) != len(pos_sets):
        raise MeasurementError(errors.LENGTH_MISMATCH, f"{len(caps)} captures for {len(pos_sets)} impulse position "
                                                       "sets", captures=len(caps), position_sets=len(pos_sets))
    for c in caps:
        if c.ndim != 1 or c.size == 0:
            raise MeasurementError(errors.BAD_ARGUMENT, "every capture must be a non-empty 1-D array")
    for ps in pos_sets:
        if not ps or not all(_is_int(p) for p in ps) or len(set(int(p) for p in ps)) != len(ps):
            raise MeasurementError(errors.BAD_ARGUMENT, "every impulse position set must be a non-empty list of "
                                                        "distinct integers")
    if not _is_int(j0_high_rate_samples) or not _is_int(taps_len) or int(taps_len) < 1:
        raise MeasurementError(errors.BAD_ARGUMENT, "j0_high_rate_samples must be an integer and taps_len an "
                                                    "integer >= 1")
    for c in caps:
        if not np.all(np.isfinite(c)):
            raise MeasurementError(errors.NON_FINITE, "a capture contains non-finite samples")
    if isinstance(min_phase_coverage_fraction, (bool, float)) or not isinstance(min_phase_coverage_fraction,
                                                                              (int, Fraction)) \
            or not (0 < Fraction(min_phase_coverage_fraction) <= 1):
        raise MeasurementError(errors.CONFIG_INVALID, "min_phase_coverage_fraction must be an exact rational in "
                                                      f"(0, 1], got {min_phase_coverage_fraction!r}")
    decl = _check_decl(decl)
    L, M, j0, n_taps = decl.L, decl.M, int(j0_high_rate_samples), int(taps_len)
    taps = np.full(n_taps, np.nan)
    got = np.zeros(n_taps, dtype=bool)
    residues: set[int] = set()
    unassigned = 0.0
    for y, ps in zip(caps, pos_sets):
        n = np.arange(y.size, dtype=np.int64)
        owner = np.zeros(y.size, dtype=bool)
        for k0 in (int(p) for p in ps):
            # support of this impulse response on the output axis (integers n with a tap of the declared support)
            first = -((-(k0 * L + j0)) // M)
            last = (k0 * L + j0 + n_taps - 1) // M
            if last >= first and (first < 0 or last >= y.size):
                raise MeasurementError(errors.CAPTURE_TRUNCATED,
                                       f"the response of the impulse at input sample {k0} occupies output samples "
                                       f"{first} .. {last}, outside the capture 0 .. {y.size - 1}",
                                       impulse_in_samples=k0, first_out_samples=first, last_out_samples=last,
                                       capture_out_samples=int(y.size))
            j = _polyphase_tap_index(n, k0, L, M)
            residues.add(int(j[0] % M))
            rel = j - j0
            ok = (rel >= 0) & (rel < n_taps)
            if np.any(ok & owner):
                raise MeasurementError(errors.CAPTURE_TRUNCATED, "overlapping impulse responses: an output sample "
                                                                 "reads taps of two impulses (space the impulses "
                                                                 "by S with S L >= taps_len, or use separate "
                                                                 "captures)", impulse_in_samples=k0)
            owner |= ok
            new = ok & ~got[np.clip(rel, 0, n_taps - 1)]
            taps[rel[new]] = y[new]
            got[rel[ok]] = True
        if np.any(~owner):
            unassigned = max(unassigned, float(np.max(np.abs(y[~owner]))))
    covered = tuple(sorted(residues))
    coverage = Fraction(len(covered), M)
    if coverage < Fraction(min_phase_coverage_fraction):
        raise MeasurementError(RESAMPLE_PHASE_COVERAGE_INSUFFICIENT,
                               f"impulses cover {len(covered)} of {M} prototype phases (coverage {coverage}); "
                               f"at least {Fraction(min_phase_coverage_fraction)} is required",
                               phase_coverage=str(coverage), residues_covered=list(covered), M=M)
    status = PROTOTYPE_RECOVERED if (coverage == 1 and bool(np.all(got))) else PROTOTYPE_NOT_RECOVERABLE
    return PrototypeRecovery(taps, j0, coverage, covered, status, got, unassigned, L, M)


# ===================================================================================== 2.4 certified band figures

@dataclass(frozen=True)
class BandSpec:
    """A declared band of the prototype response, in cycles per high-rate sample (0 <= lo <= hi <= 1/2, exact)."""
    name: str
    kind: str                                   # "passband" | "stopband"
    lo_cycles_per_high_rate_sample: Fraction
    hi_cycles_per_high_rate_sample: Fraction


@dataclass(frozen=True)
class BandFigure:
    """Band figure of declared or recovered taps (no verdict). Levels in dB re L^2 (10 log10(|H|^2 / L^2)).

    passband: ``refined_extremum_db`` = refined peak-to-peak ripple (a point estimate, a lower bound of the true
    ripple); ``certified_bound_db`` = certified upper bound of the ripple, 10 log10(upper / lower).
    stopband: ``refined_extremum_db`` = refined peak level; ``certified_bound_db`` = certified upper bound of it.
    ``gap_db`` = certified_bound_db - refined_extremum_db. ``rounding_term_power_re_l2``: the largest rounding bound
    of a computed point value of |H|^2, as linear power re L^2. The ``*_power`` fields are in squared raw tap gain.
    """
    name: str
    kind: str
    grid_size: int
    refined_extremum_db: float
    certified_bound_db: float
    gap_db: float
    rounding_term_power_re_l2: float
    dc_gain_over_L: float
    status: str
    refined_max_db: float = math.nan
    refined_min_db: float = math.nan
    certified_upper_db: float = math.nan
    certified_lower_db: float = math.nan
    refined_max_power: float = math.nan
    refined_min_power: float = math.nan
    certified_upper_power: float = math.nan
    certified_lower_power: float = math.nan
    taylor_order: int = 0
    n_expansion_points: int = 0
    lo_cycles_per_high_rate_sample: Fraction = Fraction(0)
    hi_cycles_per_high_rate_sample: Fraction = Fraction(0)
    level_reference: str = "dB re L^2 (raw prototype gain L)"
    method: str = ("FFT derivative sums on a centred, scaled index; one-sided Taylor enclosure clipped to the band; "
                   "own rounding term (FFT model provisional); Brent refinement")


def _brent_min(f: Callable[[float], float], a: float, b: float, *, rel: float = 1e-12, abs_frac: float = 1e-9,
               maxiter: int = 100) -> tuple[float, float]:
    """Brent's derivative-free minimisation on [a, b] (golden section with parabolic interpolation; Brent 1973,
    'Algorithms for Minimization without Derivatives', chapter 5). Own implementation (no SciPy in the method path).
    """
    golden = 0.3819660112501051
    eps_abs = abs_frac * (b - a)
    x = w = v = a + golden * (b - a)
    fx = fw = fv = f(x)
    d = e = 0.0
    for _ in range(maxiter):
        mid = 0.5 * (a + b)
        tol1 = rel * abs(x) + eps_abs
        tol2 = 2.0 * tol1
        if abs(x - mid) <= tol2 - 0.5 * (b - a):
            break
        p = q = r = 0.0
        if abs(e) > tol1:
            r = (x - w) * (fx - fv)
            q = (x - v) * (fx - fw)
            p = (x - v) * q - (x - w) * r
            q = 2.0 * (q - r)
            if q > 0:
                p = -p
            else:
                q = -q
            r, e = e, d
        if abs(p) < abs(0.5 * q * r) and q * (a - x) < p < q * (b - x):
            d = p / q
            t = x + d
            if t - a < tol2 or b - t < tol2:
                d = tol1 if x < mid else -tol1
        else:
            e = (b - x) if x < mid else (a - x)
            d = golden * e
        t = x + d if abs(d) >= tol1 else x + (tol1 if d > 0 else -tol1)
        ft = f(t)
        if ft <= fx:
            if t < x:
                b = x
            else:
                a = x
            v, fv, w, fw, x, fx = w, fw, x, fx, t, ft
        else:
            if t < x:
                a = t
            else:
                b = t
            if ft <= fw or w == x:
                v, fv, w, fw = w, fw, t, ft
            elif ft <= fv or v == x or v == w:
                v, fv = t, ft
    return x, fx


def _weighted_taps(h: np.ndarray, order: int) -> tuple[np.ndarray, np.ndarray, int, list[float], list[float]]:
    """W[k] = (j'/J)^k h for k = 0 .. order (centred index j' = j - len//2, J = max |j'|, at least 1), with
    S_k >= sum |W[k]| (so |d^k H / d theta^k| <= S_k, theta = omega J) and the 2-norms of W[k]."""
    n = h.size
    jc = np.arange(n, dtype=np.int64) - n // 2
    J = max(1, int(np.max(np.abs(jc))))
    xs = jc.astype(np.float64) / J
    W = np.empty((order + 1, n))
    W[0] = h
    for k in range(1, order + 1):
        W[k] = W[k - 1] * xs
    S = [math.fsum(np.abs(W[k])) * (1.0 + _gamma(2 * k + 2)) for k in range(order + 1)]
    norms = [math.sqrt(math.fsum(W[k] * W[k])) * (1.0 + _gamma(2 * k + 4)) for k in range(order + 1)]
    return W, jc, J, S, norms


def _fft_rounding_factor(G: int) -> float:
    """Per-entry bound factor of the FFT rounding model: |y_hat - y|_inf <= factor * ||x||_2 (Higham, Accuracy and
    Stability of Numerical Algorithms, 2nd ed., Theorem 24.2: relative 2-norm error t eta / (1 - t eta), t = log2 G,
    eta = mu + gamma_4; ||y||_2 = sqrt(G) ||x||_2). PROVISIONAL for pocketfft (implementation note, section 3)."""
    t = math.log2(G)
    eta = FFT_WEIGHT_ERROR + _gamma(4)
    return t * eta / (1.0 - t * eta) * math.sqrt(G) * (1.0 + 8.0 * _U)


def _grid_derivative_sums(h: np.ndarray, G: int, order: int) -> dict[str, Any]:
    """D[k][i] = sum_j (j'/J)^k h[j] exp(-j 2 pi i j' / G) by FFT (k = 0 .. order - 1), with the per-entry rounding
    bound e[k] of each (FFT model plus the rounding of forming W[k])."""
    W, jc, J, S, norms = _weighted_taps(h, order)
    D = np.empty((order, G), dtype=np.complex128)
    pos = np.mod(jc, G)
    for k in range(order):
        buf = np.zeros(G)
        buf[pos] = W[k]
        D[k] = np.fft.fft(buf)
    fac = _fft_rounding_factor(G)
    e = [fac * norms[k] + _gamma(2 * k + 2) * S[k] for k in range(order)]
    return {"D": D, "e": e, "S": S, "W": W, "jc": jc, "J": J}


def _direct_derivative_sums(W: np.ndarray, jc: np.ndarray, S: list[float], nu: Fraction,
                            order: int) -> tuple[np.ndarray, list[float]]:
    """The same sums at an exact rational frequency nu (a band edge) by direct summation, the phase (j' p mod q)/q
    reduced exactly in integers; rounding bound gamma_{len+8} S_k (sin/cos within 4 ulp) plus that of W[k]."""
    p, q = nu.numerator, nu.denominator
    t = np.array([((int(j) * p) % q) / q for j in jc], dtype=np.float64)
    ph = np.cos(2.0 * np.pi * t) - 1j * np.sin(2.0 * np.pi * t)
    D = np.array([ph @ W[k] for k in range(order)])
    e = [(_gamma(W.shape[1] + 8) + _gamma(2 * k + 2)) * S[k] * (1.0 + 8.0 * _U) for k in range(order)]
    return D, e


def _power_derivatives(D: np.ndarray, order: int) -> np.ndarray:
    """g^(m) = d^m |H|^2 / d theta^m, m = 0 .. order - 1, by the Leibniz rule from H^(k) = (-j)^k D[k]."""
    g = np.zeros((order,) + D.shape[1:])
    for m in range(order):
        acc = np.zeros(D.shape[1:], dtype=np.complex128)
        for k in range(m + 1):
            acc = acc + math.comb(m, k) * ((-1j) ** k) * ((1j) ** (m - k)) * D[k] * np.conj(D[m - k])
        g[m] = acc.real
    return g


def _derivative_rounding(e: list[float], S: list[float], order: int) -> list[float]:
    """Global rounding bounds E_m (m >= 1) of the computed g^(m): product rule on |H^(k)| <= S_k with errors e_k,
    plus the float evaluation of the Leibniz sum."""
    out = [0.0]
    for m in range(1, order):
        acc = 0.0
        for k in range(m + 1):
            acc += math.comb(m, k) * (e[k] * S[m - k] + S[k] * e[m - k] + e[k] * e[m - k]
                                      + _gamma(m + 8) * S[k] * S[m - k])
        out.append(acc * (1.0 + 16.0 * _U))
    return out


def _taylor_remainder(S: list[float], order: int, w: np.ndarray) -> np.ndarray:
    """Remainder of the Taylor polynomial of order ``order`` - 1 over an extent w (in theta): w^K / K! times
    sup |g^(K)| <= sum_k C(K, k) S_k S_{K-k}."""
    bK = math.fsum(math.comb(order, k) * S[k] * S[order - k] for k in range(order + 1))
    return bK * w ** order / math.factorial(order)


def _side_spread(g: np.ndarray, Em: list[float], S: list[float], order: int, w: np.ndarray, side: int,
                 sense: int) -> np.ndarray:
    """One-sided spread of g over [0, w] on the given side (+1 right, -1 left): for sense = +1 the amount by which
    g can exceed g_0, for sense = -1 the amount by which it can fall below. Only the terms of the right sign count."""
    out = np.zeros(g.shape[1])
    for m in range(1, order):
        term = sense * (side ** m) * g[m]
        out = out + (np.maximum(term, 0.0) + Em[m]) * w ** m / math.factorial(m)
    return np.where(w > 0, out + _taylor_remainder(S, order, w), 0.0)


def _power_at(h: np.ndarray, jc: np.ndarray, nu: float) -> float:
    """Point value |H(nu)|^2 by direct summation (used by the refinement only: a point estimate, not a bound)."""
    ph = 2.0 * np.pi * np.mod(nu * jc, 1.0)
    return float(abs(np.dot(h, np.cos(ph) - 1j * np.sin(ph))) ** 2)


def _db(power: float, L: int) -> float:
    if power <= 0.0:
        return -math.inf
    return 10.0 * math.log10(power / float(L) ** 2) if math.isfinite(power) else math.inf


def _refine(h: np.ndarray, jc: np.ndarray, nus: np.ndarray, vals: np.ndarray, lo: float, hi: float,
            candidates: int, sense: int) -> float:
    """Largest (sense = +1) or smallest (sense = -1) value of |H|^2 found by Brent refinement around the
    ``candidates`` best local extrema of the point values, never worse than the best point value."""
    s = sense * vals
    best = float(np.max(s))
    n = s.size
    if n >= 2:
        left = np.concatenate(([-np.inf], s[:-1]))
        right = np.concatenate((s[1:], [-np.inf]))
        peaks = np.flatnonzero((s >= left) & (s >= right))
        peaks = peaks[np.argsort(-s[peaks], kind="stable")][:candidates]
        for i in peaks:
            a, b = max(lo, float(nus[max(i - 1, 0)])), min(hi, float(nus[min(i + 1, n - 1)]))
            if b > a:
                _, fv = _brent_min(lambda v: -sense * _power_at(h, jc, v), a, b)
                best = max(best, -fv)
    return sense * best


def band_figures(taps: np.ndarray, bands: Sequence[BandSpec], *, L: int, grid_cells_per_lobe: int,
                 taylor_order: int, refinement_candidates: int) -> tuple[BandFigure, ...]:
    """Certified band figures of prototype taps (interface 2.4): an enclosure of |H|^2 over each band and a refined
    point estimate. Grid: the smallest power of two G >= max(64, grid_cells_per_lobe * len(taps)).

    Errors, in order: BAD_ARGUMENT (taps not a non-empty 1-D array; empty, malformed or overlapping bands),
    NON_FINITE, CONFIG_INVALID (grid_cells_per_lobe < MIN_GRID_CELLS_PER_LOBE, taylor_order outside
    1 .. MAX_TAYLOR_ORDER, refinement_candidates < 1, grid work above MAX_GRID_WORK), RESAMPLE_RATIO_INVALID (L).
    """
    h = np.asarray(taps, dtype=np.float64)
    if h.ndim != 1 or h.size == 0:
        raise MeasurementError(errors.BAD_ARGUMENT, "taps must be a non-empty 1-D array")
    specs = list(bands) if not isinstance(bands, BandSpec) else [bands]
    if not specs:
        raise MeasurementError(errors.BAD_ARGUMENT, "no band declared")
    for b in specs:
        if not isinstance(b, BandSpec) or b.kind not in ("passband", "stopband"):
            raise MeasurementError(errors.BAD_ARGUMENT, "bands must be BandSpec records of kind 'passband' or "
                                                        "'stopband'")
        lo, hi = b.lo_cycles_per_high_rate_sample, b.hi_cycles_per_high_rate_sample
        for v in (lo, hi):
            if isinstance(v, bool) or not isinstance(v, (int, Fraction)):
                raise MeasurementError(errors.BAD_ARGUMENT, f"band {b.name!r}: edges must be exact rationals")
        if not (0 <= lo <= hi <= Fraction(1, 2)):
            raise MeasurementError(errors.BAD_ARGUMENT, f"band {b.name!r}: need 0 <= lo <= hi <= 1/2 cycles per "
                                                        "high-rate sample")
    order_b = sorted(specs, key=lambda b: (b.lo_cycles_per_high_rate_sample, b.hi_cycles_per_high_rate_sample))
    for b1, b2 in zip(order_b, order_b[1:]):
        if b2.lo_cycles_per_high_rate_sample < b1.hi_cycles_per_high_rate_sample:
            raise MeasurementError(errors.BAD_ARGUMENT, f"bands {b1.name!r} and {b2.name!r} overlap")
    if not np.all(np.isfinite(h)):
        raise MeasurementError(errors.NON_FINITE, "taps contain non-finite values")
    if not _is_int(grid_cells_per_lobe) or int(grid_cells_per_lobe) < MIN_GRID_CELLS_PER_LOBE:
        raise MeasurementError(errors.CONFIG_INVALID, f"grid_cells_per_lobe must be an integer >= "
                                                      f"{MIN_GRID_CELLS_PER_LOBE} (grid below c * len), got "
                                                      f"{grid_cells_per_lobe!r}")
    if not _is_int(taylor_order) or not (1 <= int(taylor_order) <= MAX_TAYLOR_ORDER):
        raise MeasurementError(errors.CONFIG_INVALID, f"taylor_order must be an integer in 1 .. {MAX_TAYLOR_ORDER}")
    if not _is_int(refinement_candidates) or int(refinement_candidates) < 1:
        raise MeasurementError(errors.CONFIG_INVALID, "refinement_candidates must be an integer >= 1")
    K = int(taylor_order)
    G = 64
    while G < int(grid_cells_per_lobe) * h.size:
        G *= 2
    if G * K > MAX_GRID_WORK:
        raise MeasurementError(errors.CONFIG_INVALID, f"grid {G} x order {K} exceeds the implementation limit "
                                                      f"{MAX_GRID_WORK}", grid_size=G, taylor_order=K)
    if not _is_int(L) or int(L) < 1:
        raise MeasurementError(RESAMPLE_RATIO_INVALID, f"L must be an integer >= 1, got {L!r}")
    L = int(L)

    sums = _grid_derivative_sums(h, G, K)
    W, jc, J, S = sums["W"], sums["jc"], sums["J"], sums["S"]
    if len(S) <= K:                                  # S_K is needed by the remainder
        raise MeasurementError(errors.BAD_ARGUMENT, "internal: derivative bounds missing")
    e_grid = sums["e"]
    Em_grid = _derivative_rounding(e_grid, S, K)
    dc_gain = math.fsum(h) / L
    scale = 2.0 * math.pi * J * (1.0 + 8.0 * _U)     # cycles per sample -> theta, rounded up
    half = Fraction(1, 2 * G)
    out = []
    for b in specs:
        lo, hi = Fraction(b.lo_cycles_per_high_rate_sample), Fraction(b.hi_cycles_per_high_rate_sample)
        i_lo, i_hi = math.ceil(lo * G), math.floor(hi * G)
        cells = np.arange(i_lo, i_hi + 1, dtype=np.int64)
        D_edge, e_edge = _direct_derivative_sums(W, jc, S, lo, K)
        D_edge2, _ = _direct_derivative_sums(W, jc, S, hi, K)
        Em_edge = _derivative_rounding(e_edge, S, K)
        width = hi - lo
        # expansion points in increasing frequency: lower edge, grid points inside the band, upper edge
        D = np.concatenate((D_edge[:, None], sums["D"][:, cells % G], D_edge2[:, None]), axis=1)
        nus = np.concatenate(([float(lo)], cells / G, [float(hi)]))
        a_ext = [Fraction(0)] + [min(half, Fraction(int(i), G) - lo) for i in cells] + [min(half, width)]
        b_ext = [min(half, width)] + [min(half, hi - Fraction(int(i), G)) for i in cells] + [Fraction(0)]
        a_w = np.array([float(v) for v in a_ext]) * scale
        b_w = np.array([float(v) for v in b_ext]) * scale
        is_edge = np.zeros(nus.size, dtype=bool)
        is_edge[[0, -1]] = True
        e0 = np.where(is_edge, e_edge[0], e_grid[0])
        g = _power_derivatives(D, K)
        mag = np.abs(D[0])
        E0 = 2.0 * mag * e0 + e0 * e0 + _gamma(6) * (mag + e0) ** 2
        up = np.zeros(nus.size)
        dn = np.zeros(nus.size)
        for Em, sel in ((Em_grid, ~is_edge), (Em_edge, is_edge)):
            gs = g[:, sel]
            up[sel] = np.maximum(_side_spread(gs, Em, S, K, b_w[sel], +1, +1),
                                 _side_spread(gs, Em, S, K, a_w[sel], -1, +1))
            dn[sel] = np.maximum(_side_spread(gs, Em, S, K, b_w[sel], +1, -1),
                                 _side_spread(gs, Em, S, K, a_w[sel], -1, -1))
        infl = 1.0 + _gamma(4 * K + 8)
        upper = float(np.max(g[0] + (E0 + up) * infl)) * (1.0 + 4.0 * _U)
        lower = max(0.0, float(np.min(g[0] - (E0 + dn) * infl)) * (1.0 - 4.0 * _U))
        ref_max = _refine(h, jc, nus, g[0], float(lo), float(hi), int(refinement_candidates), +1)
        ref_min = max(0.0, _refine(h, jc, nus, g[0], float(lo), float(hi), int(refinement_candidates), -1))
        rounding = float(np.max(E0))
        if b.kind == "passband":
            refined = _db(ref_max, L) - _db(ref_min, L) if ref_min > 0 else math.inf
            bound = _db(upper, L) - _db(lower, L) if lower > 0 else math.inf
            status = BAND_CERTIFIED
        else:
            refined, bound = _db(ref_max, L), _db(upper, L)
            status = STOPBAND_UPPER_BOUND_ONLY if ref_max <= rounding else BAND_CERTIFIED
        gap = bound - refined if (math.isfinite(bound) and math.isfinite(refined)) else math.inf
        out.append(BandFigure(
            name=b.name, kind=b.kind, grid_size=G, refined_extremum_db=refined, certified_bound_db=bound,
            gap_db=gap, rounding_term_power_re_l2=rounding / float(L) ** 2, dc_gain_over_L=dc_gain, status=status,
            refined_max_db=_db(ref_max, L), refined_min_db=_db(ref_min, L), certified_upper_db=_db(upper, L),
            certified_lower_db=_db(lower, L), refined_max_power=ref_max, refined_min_power=ref_min,
            certified_upper_power=upper, certified_lower_power=lower, taylor_order=K,
            n_expansion_points=int(nus.size), lo_cycles_per_high_rate_sample=lo, hi_cycles_per_high_rate_sample=hi))
    return tuple(out)


# ===================================================================================== 2.5 component lines (route B)

@dataclass(frozen=True)
class ComponentLine:
    """One measured output line (no predicted value, no verdict).

    ``amplitude_complex``: cosine-phase complex amplitude at the C15 origin (real for a line on DC or Nyquist, C16).
    ``covariance``: the C19 sandwich covariance of (Re, Im) at the same origin (2 x 2; 1 x 1 for a real line), or
    None when no noise estimate applies. ``nu``: its degrees of freedom. ``detected``: the C19 decision (statistical
    evidence, not acceptance), None when withheld. ``amplitude_numerical_bound``: first-order conditioning estimate
    of the numerical error of the read (cond * p * eps * ||theta||, as analysis.lines states it), not a certificate.
    """
    frequency_hz: Fraction
    output_bin: int
    kind: str
    contributors: tuple[tuple[int, int], ...]
    amplitude_complex: complex
    amplitude_abs: float
    phase_rad: float | None
    covariance: tuple[tuple[float, ...], ...] | None
    nu: float | None
    detection_statistic: float | None
    detected: bool | None
    status: str
    phase_convention: str = PHASE_CONVENTION
    line_kind: str = folding.INTERIOR
    contributor_kinds: tuple[str, ...] = ()
    amplitude_numerical_bound: float = 0.0


@dataclass(frozen=True)
class ComponentLineSet:
    """Route-B measurement of one coherent capture: one record per output bin 0 .. N_out/2 (measurement only)."""
    lines: tuple[ComponentLine, ...]
    fs_out_hz: Fraction
    n_out_samples: int
    settle_out_samples: int
    weights: str
    status: str
    noise: dict[str, Any] = field(default_factory=dict)
    numerical: dict[str, Any] = field(default_factory=dict)
    model_check: dict[str, Any] | None = None
    phase_convention: str = PHASE_CONVENTION
    time_origin: str = TIME_ORIGIN
    method: tuple[str, int] = (METHOD_ID, METHOD_REVISION)
    content: str = "measurement only: no predicted value and no acceptance verdict"

    def by_bin(self) -> dict[int, ComponentLine]:
        return {ln.output_bin: ln for ln in self.lines}


def _to_origin(value: complex, cov: np.ndarray | None, output_bin: int, n_out: int, settle: int,
               line_kind: str) -> tuple[complex, np.ndarray | None]:
    """Move a line read on the frame starting at output sample ``settle`` to the C15 origin (output sample 0):
    c_0 = c_frame exp(-j 2 pi b settle / N), the phase (b settle mod N)/N reduced exactly. A Nyquist line changes
    sign for odd ``settle``; a DC line is unchanged."""
    if line_kind == folding.DC:
        return value, cov
    if line_kind == folding.NYQUIST:
        return (-value if settle % 2 else value), cov
    frac = ((output_bin * settle) % n_out) / n_out
    cs, sn = math.cos(2.0 * math.pi * frac), -math.sin(2.0 * math.pi * frac)
    out = value * complex(cs, sn)
    if cov is None:
        return out, None
    R = np.array([[cs, -sn], [sn, cs]])
    return out, R @ cov @ R.T


def _unplanned_kind() -> str:
    """Kind of a line that the plan does not predict: never an image or alias class (plan R5.3, item 5)."""
    return UNPLANNED


def _contributors(comps: Sequence[PlannedComponent]) -> tuple[tuple[int, int], ...]:
    return tuple((c.tone, c.image_index) for c in comps)


def _line_value(rec: dict[str, Any]) -> complex:
    if "complex_amplitude" in rec:
        return complex(rec["complex_amplitude"][0], rec["complex_amplitude"][1])
    return complex(rec["signed_value"], 0.0)


def component_lines(capture: np.ndarray, plan: ConverterPlan, decl: ConverterDeclaration, *,
                    settle_out_samples: int, noise_reference: np.ndarray | None,
                    weights: str) -> ComponentLineSet:
    """Measure every output bin of a coherent route-B capture (interface 2.5; note, readings 5 and 6).

    The capture holds ``settle_out_samples`` output samples followed by exactly N_out = L u analysed samples and
    starts at output sample 0. Planned bins are measured on the analysed frame by ``analysis.lines.measure``
    (contract C19) with the requested weights; unplanned bins are measured on the residual of that fit with
    rectangular weights. The active configuration must define the ``lines`` groups (8.0.0 or later).

    Errors, in order: BAD_ARGUMENT, NON_FINITE, RESAMPLE_RATIO_INVALID, LENGTH_MISMATCH (capture length differs from
    settle + N_out), then those of ``analysis.lines.measure`` (CONFIG_INVALID, TOO_SHORT, RANK_DEFICIENT,
    ILL_CONDITIONED, ...). NON_STATIONARY is not raised by this increment (one period cannot test stationarity).
    """
    y = np.asarray(capture, dtype=np.float64)
    if y.ndim != 1:
        raise MeasurementError(errors.BAD_ARGUMENT, "capture must be one-dimensional")
    if not isinstance(plan, ConverterPlan):
        raise MeasurementError(errors.BAD_ARGUMENT, "plan must be a ConverterPlan (use plan_converter_stimulus)")
    if not _is_int(settle_out_samples) or int(settle_out_samples) < 0:
        raise MeasurementError(errors.BAD_ARGUMENT, "settle_out_samples must be an integer >= 0")
    if weights not in lines.WEIGHTINGS:
        raise MeasurementError(errors.BAD_ARGUMENT, f"unknown weights {weights!r}; one of {lines.WEIGHTINGS}")
    if not np.all(np.isfinite(y)):
        raise MeasurementError(errors.NON_FINITE, "capture contains non-finite samples")
    decl = _check_decl(decl)
    if plan.n_out_samples != decl.L * plan.u or plan.n_in_samples != decl.M * plan.u or not plan.components:
        raise MeasurementError(errors.BAD_ARGUMENT, "the plan does not belong to this declaration")
    settle, n_out = int(settle_out_samples), plan.n_out_samples
    if y.size != settle + n_out:
        raise MeasurementError(errors.LENGTH_MISMATCH, f"capture has {y.size} samples; settle + N_out = "
                                                       f"{settle} + {n_out} are required",
                               n=int(y.size), settle_out_samples=settle, n_out_samples=n_out)
    frame = y[settle:]
    fs = decl.fs_out_hz
    by_bin = _components_by_bin(plan.components)
    planned = sorted(by_bin)
    unplanned = [b for b in range(n_out // 2 + 1) if b not in by_bin]

    def freq(b: int) -> Fraction:
        return Fraction(b, n_out) * fs

    m1 = lines.measure(frame, fs, [lines.LineRequest(freq(b), f"bin {b}") for b in planned],
                       noise=noise_reference, weighting=weights)
    bound1 = float(m1.numerical["a_priori_relative_accuracy"]) * float(np.linalg.norm(m1.theta))
    records: dict[int, ComponentLine] = {}

    def build(b: int, rec: dict[str, Any], *, kind: str, kinds: tuple[str, ...],
              contributors: tuple[tuple[int, int], ...], status_fn: Callable[[bool | None, dict[str, Any]], str],
              with_statistics: bool, nu: float | None, bound: float) -> ComponentLine:
        cov = np.array(rec["covariance"], dtype=np.float64) if with_statistics else None
        value, cov = _to_origin(_line_value(rec), cov, b, n_out, settle, rec["kind"])
        interior = rec["kind"] == folding.INTERIOR
        detected = rec["detection"]["detected"] if with_statistics else None
        return ComponentLine(
            frequency_hz=freq(b), output_bin=b, kind=kind, contributors=contributors,
            amplitude_complex=value, amplitude_abs=abs(value),
            phase_rad=(math.atan2(value.imag, value.real) if (interior and value != 0) else None),
            covariance=(tuple(tuple(float(v) for v in row) for row in cov) if cov is not None else None),
            nu=(float(nu) if with_statistics else None),
            detection_statistic=(float(rec["detection"]["statistic"]) if with_statistics else None),
            detected=detected, status=status_fn(detected, rec), line_kind=rec["kind"], contributor_kinds=kinds,
            amplitude_numerical_bound=bound)

    for b, rec in zip(planned, m1.lines):
        comps = by_bin[b]
        kinds = tuple(c.kind for c in comps)
        contributors = _contributors(comps)

        def planned_status(detected: bool | None, r: dict[str, Any], _n: int = len(contributors)) -> str:
            if _n > 1:
                return COLLISION_UNRESOLVED
            if r["kind"] != folding.INTERIOR or r["resolution"] != lines.RESOLVED or detected is None:
                return NOT_IDENTIFIABLE
            return LINE_DETECTED if detected else BELOW_NOISE_FLOOR

        records[b] = build(b, rec, kind=(kinds[0] if len(set(kinds)) == 1 else MIXED), kinds=kinds,
                           contributors=contributors, status_fn=planned_status, with_statistics=True,
                           nu=m1.noise["dof"], bound=bound1)

    numerical = {"planned": m1.numerical}
    if unplanned:
        m2 = lines.measure(m1.residual, fs, [lines.LineRequest(freq(b), f"unplanned bin {b}") for b in unplanned],
                           noise=noise_reference, weighting="rectangular")
        bound2 = (bound1 + 2.0 * _gamma(len(m1.theta) + 2) * float(np.sum(np.abs(m1.theta)))
                  + float(m2.numerical["a_priori_relative_accuracy"]) * float(np.linalg.norm(m2.theta)))
        have_noise = noise_reference is not None
        numerical["unplanned"] = m2.numerical

        def unplanned_status(detected: bool | None, r: dict[str, Any]) -> str:
            if not have_noise:
                return DETECTION_WITHHELD
            if detected is None:
                return NOT_IDENTIFIABLE
            return BLACK_BOX_ANOMALY if detected else BELOW_NOISE_FLOOR

        for b, rec in zip(unplanned, m2.lines):
            records[b] = build(b, rec, kind=_unplanned_kind(), kinds=(), contributors=(),
                               status_fn=unplanned_status, with_statistics=have_noise,
                               nu=(m2.noise["dof"] if have_noise else None), bound=bound2)
    return ComponentLineSet(lines=tuple(records[b] for b in sorted(records)), fs_out_hz=fs, n_out_samples=n_out,
                            settle_out_samples=settle, weights=weights, status=m1.status, noise=dict(m1.noise),
                            numerical=numerical, model_check=m1.model_check)
