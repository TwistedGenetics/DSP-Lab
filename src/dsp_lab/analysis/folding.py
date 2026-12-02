"""Exact folding primitives for aliasing analysis (M2.3 Stage A; contracts C2, C3, C16 in docs/MATHEMATICAL_CONTRACTS.md).

Production primitive, owned by the integration authority (C13). Frequencies are exact rationals (``fractions.Fraction``
or ``int``, in Hz); a float frequency is refused (BAD_ARGUMENT), because fold boundaries (DC, Nyquist, ties) must be
decided exactly, never by a floating-point comparison with a tolerance (M2.3 plan section 2.3).

Fold (C2, plan section 2.1). For a real component at f >= 0 sampled at fs:
    m = round(f / fs) with ties up (m = floor(f / fs + 1/2)),   r = f - m fs  (signed residual, -fs/2 <= r < fs/2),
    f_a = |r|  (observed frequency in [0, fs/2]).
Direction (plan section 2.2). Under a sweep of f, d f_a / d f = sign(r) (0 at DC; undefined at Nyquist, where |r| has a
corner): the sign of the residual, NOT the parity of m.

Coherent summation (C3, C16, plan section 3.1). A real component with cosine-phase complex amplitude c (x(t) =
Re{c e^{j2 pi f t}}, peak amplitude |c|) contributes c to the line at f_a when r > 0 and conj(c) when r < 0. At f_a = 0
(DC) and f_a = fs/2 (Nyquist) the sampled line is real and receives Re(c) = |c| cos(arg c). Contributions to one line
add as complex numbers, never as powers; the observed line is Re{C e^{j2 pi f_a t}} with C the sum (real at DC and
Nyquist). One steady-state line cannot separate colliding contributions (plan section 3.3): the record lists the
contributors and the bounds max(0, 2 max|s_i| - sum|s_i|) <= |C| <= sum |s_i|.

Signed (complex) signals (plan section 2.4): an analytic or I/Q component at f (any sign) is observed at r itself in
[-fs/2, fs/2); there is no fold about 0 (``fold_complex``).

This module defines no METHOD_ID: it is a primitive, not a measurement method, and leaves the analyser method registry
of every report unchanged. Measurement methods built on it (Stage B onward) carry their own identifiers under a new
candidate configuration. The independent reference is dsp_lab.reference.folding (zone reflection and a brute-force
sampled DFT), which this module never imports.
"""
from __future__ import annotations

import cmath
import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Iterable, Sequence

from dsp_lab import errors
from dsp_lab.errors import MeasurementError

PRIMITIVE_ID = "aliasing.folding"
PRIMITIVE_REVISION = 1

DC, INTERIOR, NYQUIST = "dc", "interior", "nyquist"

Rational = Fraction | int


def rational(v: Any, name: str = "frequency") -> Fraction:
    """Exact rational from an int or Fraction; floats, bools and other types are refused (BAD_ARGUMENT)."""
    if isinstance(v, bool) or not isinstance(v, (int, Fraction)):
        raise MeasurementError(errors.BAD_ARGUMENT, f"{name} must be an exact rational (int or fractions.Fraction), "
                                                    f"got {type(v).__name__} {v!r}: fold boundaries are decided "
                                                    "exactly (contract C2)", value=repr(v))
    return Fraction(v)


def _fs(fs: Any) -> Fraction:
    q = rational(fs, "sample rate")
    if q <= 0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"sample rate must be positive, got {q}")
    return q


@dataclass(frozen=True)
class Fold:
    """The fold of one real frequency: nearest multiple m, signed residual r, observed f_a, kind and direction."""
    frequency: Fraction
    sample_rate: Fraction
    m: int
    residual: Fraction
    observed: Fraction
    kind: str              # dc | interior | nyquist
    direction: int         # sign(r): +1, -1, or 0 at DC; at Nyquist the sign of r (-1) but the slope is undefined

    @property
    def slope_defined(self) -> bool:
        """d f_a / d f exists (False at DC and at Nyquist, where |r| has a corner)."""
        return self.kind == INTERIOR

    @property
    def zone(self) -> int:
        """Nyquist-zone index floor(2 f / fs) (even zone: direction +1, odd zone: -1, away from zone edges)."""
        return math.floor(2 * self.frequency / self.sample_rate)


def fold(f: Rational, fs: Rational) -> Fold:
    """Fold of a real component at f (f >= 0) sampled at fs (C2, plan sections 2.1-2.3)."""
    f, fs = rational(f), _fs(fs)
    if f < 0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"a real component has a frequency >= 0 (got {f}); its negative-"
                                                    "frequency image is the conjugate and needs no separate entry; "
                                                    "use fold_complex for analytic (I/Q) components")
    m = math.floor(f / fs + Fraction(1, 2))          # round half up
    r = f - m * fs
    fa = abs(r)
    kind = DC if fa == 0 else (NYQUIST if fa * 2 == fs else INTERIOR)
    direction = 0 if r == 0 else (1 if r > 0 else -1)
    return Fold(f, fs, m, r, fa, kind, direction)


def fold_complex(f: Rational, fs: Rational) -> Fraction:
    """Observed frequency of an analytic (complex) component at f of any sign: r in [-fs/2, fs/2), no fold about 0
    (plan section 2.4)."""
    f, fs = rational(f), _fs(fs)
    return f - math.floor(f / fs + Fraction(1, 2)) * fs


def fold_slope(k: int, f0: Rational, fs: Rational) -> int | None:
    """d f_a / d f0 for harmonic k of f0: k * sign(r), or None where undefined (DC or Nyquist)."""
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise MeasurementError(errors.BAD_ARGUMENT, f"harmonic number must be an integer >= 1, got {k!r}")
    fo = fold(k * rational(f0, "fundamental"), fs)
    return k * fo.direction if fo.slope_defined else None


# ----------------------------------------------------------------------------------------- components and lines

@dataclass(frozen=True)
class Component:
    """A planned real component (C2, P5): exact frequency the device realises, cosine-phase complex amplitude
    (peak amplitude |c|, C3), and its origin label (for example 'harmonic 3', 'IMD (2, -1)', 'sideband -2')."""
    frequency: Fraction
    amplitude: complex
    origin: str


def component(f: Rational, amplitude: complex | float, origin: str) -> Component:
    a = complex(amplitude)
    if not (math.isfinite(a.real) and math.isfinite(a.imag)):
        raise MeasurementError(errors.BAD_ARGUMENT, f"component {origin!r}: amplitude {amplitude!r} is not finite")
    return Component(rational(f), a, str(origin))


def harmonics(f0: Rational, amplitudes: Sequence[complex | float], start: int = 1) -> list[Component]:
    """Components k f0 (k = start, start + 1, ...) with the given cosine-phase amplitudes; zero amplitudes are kept
    (a planned component with amplitude 0 still occupies its line in the plan)."""
    f0 = rational(f0, "fundamental")
    if f0 <= 0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"fundamental must be positive, got {f0}")
    return [component(k * f0, a, f"harmonic {k}") for k, a in enumerate(amplitudes, start=start)]


def contribution(c: Component, fs: Rational) -> tuple[Fold, complex]:
    """The fold of a component and what it contributes to its observed line (C16 coherent-summation row)."""
    fo = fold(c.frequency, fs)
    if fo.kind != INTERIOR:
        return fo, complex(c.amplitude.real, 0.0)      # the sampled line is real: |c| cos(arg c)
    return fo, (c.amplitude if fo.residual > 0 else c.amplitude.conjugate())


@dataclass
class Line:
    """One observed line: its frequency and kind, the coherent sum C and every contribution."""
    observed: Fraction
    kind: str
    amplitude: complex                    # C: Re{C e^{j 2 pi f_a t}} is the line (real at DC and Nyquist)
    contributions: list[dict[str, Any]] = field(default_factory=list)

    @property
    def peak_amplitude(self) -> float:
        return abs(self.amplitude)

    @property
    def collision(self) -> bool:
        return len(self.contributions) > 1

    def bounds(self) -> tuple[float, float]:
        """Bounds on |C| from the contribution magnitudes alone (plan section 3.3)."""
        mags = [abs(c["contribution"]) for c in self.contributions]
        total = math.fsum(mags)
        return max(0.0, 2.0 * max(mags, default=0.0) - total), total

    def record(self) -> dict[str, Any]:
        lo, hi = self.bounds()
        return {"observed_hz": str(self.observed), "observed_hz_float": float(self.observed), "kind": self.kind,
                "line_amplitude": [self.amplitude.real, self.amplitude.imag], "peak_amplitude": self.peak_amplitude,
                "phase_convention": "cosine",
                "phase_rad": cmath.phase(self.amplitude) if self.kind == INTERIOR and self.amplitude != 0 else None,
                "collision": self.collision,
                "separable_from_one_steady_state": not self.collision,
                "peak_amplitude_bounds_from_contributions": [lo, hi],
                "contributions": [{**c, "contribution": [c["contribution"].real, c["contribution"].imag],
                                   "frequency_hz": str(c["frequency_hz"]), "residual_hz": str(c["residual_hz"])}
                                  for c in self.contributions]}


def lines(components: Iterable[Component], fs: Rational) -> list[Line]:
    """Observed lines of a set of real components: fold each, group by observed frequency (exactly), sum
    coherently. Sorted by observed frequency."""
    fs = _fs(fs)
    out: dict[Fraction, Line] = {}
    for c in components:
        if not isinstance(c, Component):
            raise MeasurementError(errors.BAD_ARGUMENT, f"lines() needs Component records, got {type(c).__name__}")
        fo, s = contribution(c, fs)
        ln = out.setdefault(fo.observed, Line(fo.observed, fo.kind, 0j))
        ln.amplitude += s
        ln.contributions.append({"origin": c.origin, "frequency_hz": c.frequency, "m": fo.m, "residual_hz": fo.residual,
                                 "direction": fo.direction, "conjugated": fo.kind == INTERIOR and fo.residual < 0,
                                 "contribution": s})
    return [out[k] for k in sorted(out)]


# ----------------------------------------------------------------------------------------- collision conditions

def harmonic_collisions(f0: Rational, fs: Rational, kmax: int) -> dict[str, Any]:
    """Collision structure of harmonics 1..kmax of f0, with f0/fs = p/q in lowest terms (plan section 4.1).

    Found directly from the exact folds:
      onto_intended  (k, j): the fold of harmonic k (m != 0) lands on the intended harmonic j f0 (j >= 0 an integer;
                     j f0 <= fs/2 holds because every observed frequency does)
      coincident     (k1, k2), k1 < k2: harmonics k1 and k2 are observed at the same frequency
    and, for cross-checking, from the closed-form conditions of plan section 4.1:
      rule_onto_intended   k with m != 0 and p | m
      rule_coincident      (k1, k2) with q | (k1 - k2) or q | (k1 + k2)
    The two descriptions agree exactly (tests/analytic/test_folding.py)."""
    if isinstance(kmax, bool) or not isinstance(kmax, int) or kmax < 1:
        raise MeasurementError(errors.BAD_ARGUMENT, f"kmax must be an integer >= 1, got {kmax!r}")
    f0, fs = rational(f0, "fundamental"), _fs(fs)
    if f0 <= 0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"fundamental must be positive, got {f0}")
    ratio = f0 / fs
    p, q = ratio.numerator, ratio.denominator
    folds = {k: fold(k * f0, fs) for k in range(1, kmax + 1)}
    onto_intended = []
    for k, fo in folds.items():
        j = fo.observed / f0
        if fo.m != 0 and j.denominator == 1:
            onto_intended.append((k, int(j)))
    rule_onto = [k for k, fo in folds.items() if fo.m != 0 and fo.m % p == 0]
    by_obs: dict[Fraction, list[int]] = {}
    for k, fo in folds.items():
        by_obs.setdefault(fo.observed, []).append(k)
    coincident = sorted((a, b) for ks in by_obs.values() for i, a in enumerate(ks) for b in ks[i + 1:])
    rule_coincident = [(a, b) for a in range(1, kmax + 1) for b in range(a + 1, kmax + 1)
                       if (a - b) % q == 0 or (a + b) % q == 0]
    return {"p": p, "q": q, "onto_intended": onto_intended, "coincident": coincident,
            "rule_onto_intended": rule_onto, "rule_coincident": rule_coincident}
