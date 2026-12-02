"""Independent reference: multirate index maps, round-trip rules, plan residues and latency units (contracts C13
(planned module ``reference/multirate.py``, owner: M2.4 workstream) and C15).

INDEPENDENCE RULE (C10, C13): NumPy and the standard library only. Never imports ``dsp_lab.analysis``,
``dsp_lab.runner``, ``dsp_lab.signals`` or SciPy, and never calls an FFT. Everything here is integer or exact
rational arithmetic (``fractions.Fraction``), except ``round_trip_taps``, whose float convolution carries a stated
a-priori bound.

Contents (M2.4 plan R3 and R2.4; round 3 implements the round-2 proposal):
* REF-PROTO, prototype recovery index maps. For the polyphase converter y[n] = sum_k x[k] h[nM - kL] (prototype h
  at the high rate fs_h = L fs_in), an impulse at input position k0 gives y[n] = h[nM - k0 L]: output n reads the
  prototype tap at high-rate index j = nM - k0 L. The taps read by one impulse are those with j = -k0 L (mod M);
  with gcd(L, M) = 1, impulses on every residue of k0 mod M recover every tap. One capture with impulses spaced
  S input samples, S = 1 (mod M) and S L >= len(h), recovers them without overlap.
* REF-RT and REF-RT-LP, round trips. Up by L, filter h, filter g, down by L is LTI with taps p[m] = (h * g)[mL]
  (absolute high-rate indices). For symmetric h and g, p is symmetric (exact linear phase) iff the sampled set
  {mL} is symmetric about the centre of h * g, i.e. both end gaps are equal, or p has a single tap; with both
  filters starting at index 0 this is "L divides len(h) + len(g) - 2" (M2.4 PP-6).
* REF-NYQ: a Nyquist(L) prototype has h[c + mL] = 0 for m != 0; the interpolator then passes the input samples
  (y[nL + c] = h[c] x[n]).
* REF-LM-PLAN (an M2.4 planning rule, P5): coherent design N_in = M u, N_out = L u. The L components of input bin c
  lie at the unfolded output bins c + i M u (i = 0..L-1) and fold onto bins = +-c (mod u); two tones c1, c2 share a
  bin iff c1 = +-c2 (mod u); a tone meets itself, DC or Nyquist iff 2c = 0 (mod u).
* C15 latency units: ``_in_samples`` (fs_in), ``_out_samples`` (fs_out = L fs_in / M), ``_high_rate_samples``
  (L fs_in) and ``_s``; common origin: output sample n_out sits at input time n_out M / L input samples and t = 0 is
  input sample 0. Delay sign: y(t) = g x(t - tau), tau > 0 is a delay.

Conventions: L/M is the reduced ratio fs_out / fs_in (gcd(L, M) = 1; a non-reduced pair is refused). Taps h[j] live
on high-rate indices j0 .. j0 + len(h) - 1, as in ``reference/kernels.py``. Phase convention (C3, C17): no function
here returns a phase; the index maps fix time origins only (t = 0 at input sample 0, C15).

Exactness classes (C10): **exact** for every function except ``round_trip_taps`` (exact structure; float
convolution within the returned a-priori bound gamma_{min(len)} (|h| * |g|) per tap).
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any, Iterable, Sequence

import numpy as np

__all__ = [
    "EXACTNESS",
    "LATENCY_UNITS",
    "prototype_index",
    "impulse_residue_classes",
    "phase_coverage",
    "spaced_impulse_positions",
    "recover_prototype",
    "round_trip_support",
    "round_trip_taps",
    "round_trip_linear_phase",
    "nyquist_taps_residual",
    "tone_output_bins",
    "plan_collisions",
    "output_sample_input_time",
    "convert_delay",
    "latency_record",
    "linear_phase_prototype_latency",
    "per_line_check",
]

_U = 2.0 ** -53

#: Exactness class of every public function (C10).
EXACTNESS: dict[str, str] = {
    "prototype_index": "exact",
    "impulse_residue_classes": "exact",
    "phase_coverage": "exact",
    "spaced_impulse_positions": "exact",
    "recover_prototype": "exact",
    "round_trip_support": "exact",
    "round_trip_taps": "exact",
    "round_trip_linear_phase": "exact",
    "nyquist_taps_residual": "exact",
    "tone_output_bins": "exact",
    "plan_collisions": "exact",
    "output_sample_input_time": "exact",
    "convert_delay": "exact",
    "latency_record": "exact",
    "linear_phase_prototype_latency": "exact",
    "per_line_check": "exact",
}

#: C15 coordinate suffixes, in a fixed order.
LATENCY_UNITS = ("in_samples", "out_samples", "high_rate_samples", "s")


# ===================================================================================== argument checks

def _int(v: Any, name: str, minimum: int | None = None) -> int:
    if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
        raise ValueError(f"{name} must be an integer")
    v = int(v)
    if minimum is not None and v < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return v


def _ratio(L: Any, M: Any) -> tuple[int, int]:
    """Reduced positive ratio L/M (RESAMPLE_RATIO_INVALID semantics: a non-reduced pair is refused, because the
    index maps and residue rules below assume gcd(L, M) = 1)."""
    L, M = _int(L, "L", 1), _int(M, "M", 1)
    if math.gcd(L, M) != 1:
        raise ValueError(f"L/M = {L}/{M} is not reduced (gcd {math.gcd(L, M)}); pass the reduced ratio")
    return L, M


def _rational(v: Any, name: str) -> Fraction:
    if isinstance(v, (bool, np.bool_)):
        raise ValueError(f"{name} must be a number")
    if isinstance(v, (int, np.integer, Fraction)):
        return Fraction(v)
    f = float(v)
    if not math.isfinite(f):
        raise ValueError(f"{name} must be finite")
    return Fraction(f)


# ===================================================================================== REF-PROTO

def prototype_index(n_out: Any, k0: int, L: int, M: int) -> Any:
    """High-rate prototype index read by output sample n for an impulse at input position k0: j = n M - k0 L
    (REF-PROTO; y[n] = h[j] when j lies in the tap support, else 0).

    Units and coordinates (C15): n_out in ``_out_samples`` (int or integer array), k0 in ``_in_samples``, j in
    ``_high_rate_samples`` on the prototype's absolute index axis (the same axis as ``j0`` of the taps).

    Phase convention (C3, C17): n/a (an index map; t = 0 at input sample 0).

    Exactness (C10): exact (integer arithmetic). Smoothness class: n/a.
    """
    L, M = _ratio(L, M)
    k0 = _int(k0, "k0")
    if isinstance(n_out, (int, np.integer)) and not isinstance(n_out, (bool, np.bool_)):
        return int(n_out) * M - k0 * L
    n = np.asarray(n_out)
    if n.dtype.kind not in "iu":
        raise ValueError("n_out must be integer")
    return n.astype(np.int64) * M - k0 * L


def impulse_residue_classes(positions: Iterable[int], L: int, M: int) -> tuple[int, ...]:
    """Residues j mod M of the prototype taps read by impulses at the given input positions: j = -k0 L (mod M).

    Units and coordinates (C15): positions in ``_in_samples``; residues of ``_high_rate_samples`` indices mod M.

    Phase convention (C3, C17): n/a.

    Exactness (C10): exact (integer arithmetic). Smoothness class: n/a.
    """
    L, M = _ratio(L, M)
    return tuple(sorted({(-_int(k, "position") * L) % M for k in positions}))


def phase_coverage(positions: Iterable[int], L: int, M: int) -> Fraction:
    """Fraction of the M prototype phases (tap residues mod M) recovered by impulses at the given positions; 1 means
    every tap is recoverable (the R5.2 route-A condition; below 1: RESAMPLE_PHASE_COVERAGE_INSUFFICIENT).

    Units and coordinates (C15): positions in ``_in_samples``; result dimensionless, exact.

    Phase convention (C3, C17): n/a.

    Exactness (C10): exact. Smoothness class: n/a.
    """
    L, M = _ratio(L, M)
    return Fraction(len(impulse_residue_classes(positions, L, M)), M)


def spaced_impulse_positions(L: int, M: int, taps_len: int) -> tuple[tuple[int, ...], int]:
    """Impulse positions for one capture that recovers the whole prototype: q S for q = 0..M-1 with the smallest
    spacing S >= 1 such that S = 1 (mod M) and S L >= taps_len (consecutive impulse responses occupy disjoint
    high-rate index ranges, and q S = q (mod M) covers every residue). Returns (positions, S).

    Units and coordinates (C15): positions and S in ``_in_samples``; taps_len in ``_high_rate_samples``.

    Phase convention (C3, C17): n/a.

    Exactness (C10): exact (integer arithmetic). Smoothness class: n/a.
    """
    L, M = _ratio(L, M)
    taps_len = _int(taps_len, "taps_len", 1)
    s = 1
    while s * L < taps_len:
        s += M
    return tuple(q * s for q in range(M)), s


def recover_prototype(y: Sequence[float], positions: Iterable[int], L: int, M: int, j0: int, taps_len: int, *,
                      n0: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Read the prototype taps from the output of one capture with impulses (amplitude 1) at the given input
    positions: tap j is y[n] where n M - k0 L = j for one impulse k0 (REF-PROTO). Returns (taps, covered): taps[i]
    holds h[j0 + i] (NaN where no output sample reads it) and covered is the boolean mask.

    The capture's output samples are y[0], y[1], ... at output indices n0, n0 + 1, ... A tap that two impulses would
    read from the same output sample means overlapping responses: ValueError (use ``spaced_impulse_positions`` or
    separate captures, one call each).

    Units and coordinates (C15): positions in ``_in_samples``; n0 in ``_out_samples``; j0, taps_len in
    ``_high_rate_samples``. Taps are returned in the device's raw tap gain (no 1/L).

    Phase convention (C3, C17): n/a (t = 0 at input sample 0; y indexed from output sample n0).

    Exactness (C10): exact: the recovered taps are the output samples themselves, bitwise (no arithmetic on values).
    Smoothness class: n/a.
    """
    L, M = _ratio(L, M)
    j0, taps_len, n0 = _int(j0, "j0"), _int(taps_len, "taps_len", 1), _int(n0, "n0")
    yv = np.asarray(y, dtype=np.float64)
    if yv.ndim != 1:
        raise ValueError("y must be 1-D")
    pos = [_int(p, "position") for p in positions]
    n = np.arange(n0, n0 + yv.size, dtype=np.int64)
    taps = np.full(taps_len, np.nan)
    owner = np.full(yv.size, -1, dtype=np.int64)
    for idx, k0 in enumerate(pos):
        j = n * M - k0 * L - j0
        ok = (j >= 0) & (j < taps_len)
        clash = ok & (owner >= 0)
        if np.any(clash):
            raise ValueError("overlapping impulse responses: an output sample reads taps of two impulses")
        owner[ok] = idx
        taps[j[ok]] = yv[ok]
    covered = ~np.isnan(taps)
    return taps, covered


# ===================================================================================== REF-RT, REF-RT-LP

def round_trip_support(len_h: int, len_g: int, L: int, *, h_j0: int = 0, g_j0: int = 0) -> dict[str, int]:
    """Support of the round trip up L, h, g, down L: q = h * g occupies high-rate indices s .. e
    (s = h_j0 + g_j0, e = s + len_h + len_g - 2); p[m] = q[mL] has taps at input indices m_first .. m_last
    (the multiples of L in [s, e]); gaps: gap_lo = m_first L - s, gap_hi = e - m_last L.

    Units and coordinates (C15): lengths and s, e, gaps in ``_high_rate_samples``; m_first, m_last in
    ``_in_samples``. n_taps = 0 means no multiple of L lies in [s, e] (the round trip is identically 0).

    Phase convention (C3, C17): n/a (index support; t = 0 at input sample 0).

    Exactness (C10): exact (integer arithmetic). Smoothness class: n/a.
    """
    L = _int(L, "L", 1)
    len_h, len_g = _int(len_h, "len_h", 1), _int(len_g, "len_g", 1)
    s = _int(h_j0, "h_j0") + _int(g_j0, "g_j0")
    e = s + len_h + len_g - 2
    m_first = -((-s) // L)
    m_last = e // L
    n_taps = max(0, m_last - m_first + 1)
    out = {"q_first_high_rate_samples": s, "q_last_high_rate_samples": e, "m_first_in_samples": m_first,
           "m_last_in_samples": m_last, "n_taps": n_taps}
    if n_taps:
        out["gap_lo_high_rate_samples"] = m_first * L - s
        out["gap_hi_high_rate_samples"] = e - m_last * L
    return out


def round_trip_taps(h: Sequence[float], g: Sequence[float], L: int, *, h_j0: int = 0, g_j0: int = 0,
                    return_bound: bool = False) -> Any:
    """Taps of the LTI round trip up L, h, g, down L: p[m] = (h * g)[mL] on absolute high-rate indices (REF-RT,
    M2.4 PP-3). Returns (p, m_first) (and the per-tap bound with ``return_bound=True``): p[i] is the tap at input
    index m_first + i. The round trip of a linear pair only; the nonlinearity between the filters is M2.5.

    Units and coordinates (C15): h on high-rate indices h_j0.., g on g_j0..; p on input-rate indices (the round
    trip is single-rate at fs_in); raw tap gains (no normalisation).

    Phase convention (C3, C17): the response P(nu) = sum_m p[m] exp(-j 2 pi nu m) is referenced to input sample 0.

    Exactness (C10): exact structure; the convolution is a direct sum (``numpy.convolve``, no FFT) with the
    a-priori bound |p_hat[m] - p[m]| <= gamma_{min(len_h, len_g)} (|h| * |g|)[mL] (1 + 4u). Smoothness class: n/a.
    """
    L = _int(L, "L", 1)
    hv, gv = np.asarray(h, dtype=np.float64), np.asarray(g, dtype=np.float64)
    if hv.ndim != 1 or gv.ndim != 1 or hv.size == 0 or gv.size == 0:
        raise ValueError("h and g must be non-empty 1-D sequences")
    if not (np.all(np.isfinite(hv)) and np.all(np.isfinite(gv))):
        raise ValueError("taps must be finite")
    sup = round_trip_support(hv.size, gv.size, L, h_j0=h_j0, g_j0=g_j0)
    if sup["n_taps"] == 0:
        raise ValueError("no multiple of L lies in the support of h * g: the round trip is identically zero")
    q = np.convolve(hv, gv)
    s = sup["q_first_high_rate_samples"]
    idx = np.arange(sup["m_first_in_samples"], sup["m_last_in_samples"] + 1, dtype=np.int64) * L - s
    p = q[idx]
    if not return_bound:
        return p, sup["m_first_in_samples"]
    k = min(hv.size, gv.size)
    bound = (k * _U / (1 - k * _U)) * np.convolve(np.abs(hv), np.abs(gv))[idx] * (1.0 + 4.0 * _U)
    return p, sup["m_first_in_samples"], bound


def round_trip_linear_phase(len_h: int, len_g: int, L: int, *, h_j0: int = 0, g_j0: int = 0) -> dict[str, Any]:
    """REF-RT-LP for symmetric h and g (lengths and origins as given): the round-trip taps p are symmetric (exact
    linear phase) iff gap_lo = gap_hi (the multiples of L in [s, e] are symmetric about the centre (s + e)/2 of
    h * g) or p has a single tap. With h_j0 = g_j0 = 0 this is "L divides len_h + len_g - 2, or len_h + len_g - 1
    <= L" (M2.4 PP-6, 0 disagreements in 2420 cases).

    Returns {"linear_phase": bool, "single_tap": bool, "delay_in_samples": Fraction or None (the centre
    (m_first + m_last)/2 of p, when linear phase), "nominal_delay_in_samples": Fraction (s + e)/(2L), the delay
    the two filters would give without the decimation; equal to delay_in_samples when the rule holds with more than
    one tap}. A single tap gives a pure delay m_first, which differs from the nominal delay.

    Units and coordinates (C15): delays in ``_in_samples`` (t = 0 at input sample 0); lengths and origins in
    ``_high_rate_samples``.

    Phase convention (C3, C17): linear phase means P(nu) = |P| exp(-j 2 pi nu tau) up to sign, tau the delay.

    Exactness (C10): exact (integer and rational arithmetic; the rule is a statement about index sets).
    Smoothness class: n/a. The "iff" holds for generic symmetric taps; special taps (for example constant ones)
    can make p symmetric by coincidence.
    """
    L = _int(L, "L", 1)
    sup = round_trip_support(len_h, len_g, L, h_j0=h_j0, g_j0=g_j0)
    if sup["n_taps"] == 0:
        raise ValueError("no multiple of L lies in the support of h * g: the round trip is identically zero")
    single = sup["n_taps"] == 1
    lp = single or sup["gap_lo_high_rate_samples"] == sup["gap_hi_high_rate_samples"]
    nominal = Fraction(sup["q_first_high_rate_samples"] + sup["q_last_high_rate_samples"], 2 * L)
    delay = Fraction(sup["m_first_in_samples"] + sup["m_last_in_samples"], 2) if lp else None
    return {"linear_phase": lp, "single_tap": single, "delay_in_samples": delay,
            "nominal_delay_in_samples": nominal, "support": sup}


# ===================================================================================== REF-NYQ

def nyquist_taps_residual(h: Sequence[float], j0: int, L: int, centre: int) -> dict[str, float]:
    """Nyquist(L) check of declared taps: the centre tap h[c] and the largest |h[c + mL]| over m != 0 inside the
    support (0 for an exact Nyquist(L) prototype; REF-NYQ, M2.4 PP-4). An interpolator with an exact Nyquist(L)
    prototype passes the input samples: y[nL + c] = h[c] x[n] (with c = 0 mod L for the output grid to align).

    Units and coordinates (C15): j0 and centre in ``_high_rate_samples``; values in raw tap gain.

    Phase convention (C3, C17): n/a.

    Exactness (C10): exact (the taps are read, not computed). Smoothness class: n/a.
    """
    hv = np.asarray(h, dtype=np.float64)
    L, j0, c = _int(L, "L", 1), _int(j0, "j0"), _int(centre, "centre")
    if hv.ndim != 1 or not (j0 <= c < j0 + hv.size):
        raise ValueError("centre must lie inside the tap support")
    m = np.arange(-((c - j0) // L), (j0 + hv.size - 1 - c) // L + 1)
    m = m[m != 0]
    res = float(np.max(np.abs(hv[c + m * L - j0]))) if m.size else 0.0
    return {"centre_tap": float(hv[c - j0]), "max_abs_off_centre_tap": res, "taps_checked": int(m.size)}


# ===================================================================================== REF-LM-PLAN

def tone_output_bins(c: int, L: int, M: int, u: int) -> list[dict[str, Any]]:
    """Output bins of the L components of input bin c in the coherent design N_in = M u, N_out = L u (REF-LM-PLAN):
    component i (g_i = f + i fs_in) sits at the unfolded output bin b_i = c + i M u (mod N_out) and is observed at
    the folded bin min(b_i, N_out - b_i); conjugated when b_i > N_out / 2 (negative residual), real at DC (0) and at
    Nyquist (N_out / 2). Every folded bin is = +-c (mod u).

    Units and coordinates (C2, C15): c is an input bin (f = c fs_in / N_in, 0 <= c <= N_in / 2); bins are output
    bins (f = b fs_out / N_out). Returns one record per i: index, unfolded_bin, bin, kind (dc, interior, nyquist),
    conjugated.

    Phase convention (C3, C17): "conjugated" is the C16 coherent-summation rule (the folded line carries c*).

    Exactness (C10): exact (integer arithmetic). Smoothness class: n/a.
    """
    L, M = _ratio(L, M)
    u, c = _int(u, "u", 1), _int(c, "c", 0)
    n_in, n_out = M * u, L * u
    if 2 * c > n_in:
        raise ValueError("input bin above the input Nyquist bin (c > N_in / 2)")
    out = []
    for i in range(L):
        b = (c + i * M * u) % n_out
        folded = min(b, n_out - b)
        kind = "dc" if folded == 0 else ("nyquist" if 2 * folded == n_out else "interior")
        out.append({"index": i, "unfolded_bin": b, "bin": folded, "kind": kind,
                    "conjugated": kind == "interior" and b > n_out - b})
    return out


def plan_collisions(tones: Sequence[int], u: int) -> dict[str, Any]:
    """REF-LM-PLAN residue rule (an M2.4 planning rule, P5): tones c1 != c2 share output bins iff c1 = +-c2 (mod u);
    a tone meets itself, DC or Nyquist iff 2c = 0 (mod u). Returns {"pairs": [(c1, c2), ...], "self": [c, ...],
    "separable": no pair and no self case}. With T tones a separable plan needs u >= 2T + 2 (M2.4 R5.1).

    Units and coordinates (C2): input bins of the coherent design N_in = M u (the rule does not depend on L or M).

    Phase convention (C3, C17): n/a.

    Exactness (C10): exact (integer arithmetic). Smoothness class: n/a.
    """
    u = _int(u, "u", 1)
    cs = [_int(c, "tone", 0) for c in tones]
    pairs = [(a, b) for i, a in enumerate(cs) for b in cs[i + 1:] if (a - b) % u == 0 or (a + b) % u == 0]
    selfs = [c for c in cs if (2 * c) % u == 0]
    return {"pairs": pairs, "self": selfs, "separable": not pairs and not selfs}


# ===================================================================================== C15 latency units

def output_sample_input_time(n_out: Any, L: int, M: int) -> Fraction:
    """Common time origin (C15): output sample n_out sits at input time n_out M / L input samples (t = 0 is input
    sample 0 and output sample 0).

    Units and coordinates (C15): n_out in ``_out_samples`` (int or Fraction); result in ``_in_samples`` (Fraction).

    Phase convention (C3, C17): line phases of a converter's output are referenced to this common origin.

    Exactness (C10): exact (rational). Smoothness class: n/a.
    """
    L, M = _ratio(L, M)
    return _rational(n_out, "n_out") * M / L


def convert_delay(value: Any, unit_from: str, unit_to: str, *, L: int, M: int, fs_in_hz: Any) -> Any:
    """Convert a delay between the C15 coordinates: tau_s = n_in / fs_in = n_out / fs_out = n_hi / (L fs_in), with
    fs_out = L fs_in / M. So n_out = n_in L / M, n_hi = n_in L, and n_hi / M = n_out.

    Units and coordinates (C15): unit_from, unit_to in ``LATENCY_UNITS`` ("in_samples", "out_samples",
    "high_rate_samples", "s"); fs_in_hz exact (int or Fraction) or float. An exact value (int or Fraction) with an
    exact fs_in_hz gives an exact Fraction; otherwise the exact rational result of the float inputs, correctly
    rounded to a float.

    Phase convention (C3, C17): delay sign as y(t) = g x(t - tau): tau > 0 is a delay; the sign is preserved.

    Exactness (C10): exact (rational arithmetic; floats taken exactly and the result rounded once).
    Smoothness class: n/a.
    """
    L, M = _ratio(L, M)
    if unit_from not in LATENCY_UNITS or unit_to not in LATENCY_UNITS:
        raise ValueError(f"units must be in {LATENCY_UNITS}")
    exact = isinstance(value, (int, np.integer, Fraction)) and not isinstance(value, (bool, np.bool_)) \
        and isinstance(fs_in_hz, (int, np.integer, Fraction)) and not isinstance(fs_in_hz, (bool, np.bool_))
    v = _rational(value, "value")
    fs = _rational(fs_in_hz, "fs_in_hz")
    if fs <= 0:
        raise ValueError("fs_in_hz must be positive")
    to_in = {"in_samples": Fraction(1), "out_samples": Fraction(M, L), "high_rate_samples": Fraction(1, L),
             "s": fs}
    n_in = v * to_in[unit_from]
    res = n_in / to_in[unit_to]
    return res if exact else float(res)


def latency_record(value: Any, unit: str, *, L: int, M: int, fs_in_hz: Any) -> dict[str, Any]:
    """One delay in all four C15 coordinates: {"latency_in_samples", "latency_out_samples",
    "latency_high_rate_samples", "latency_s"} (exact Fractions for exact inputs, else floats), plus the ratio and
    the rule of the common origin. A delay is never reported as a bare number (C15).

    Units and coordinates (C15): as ``convert_delay``.

    Phase convention (C3, C17): y(t) = g x(t - tau); common origin of C15.

    Exactness (C10): exact (as ``convert_delay``). Smoothness class: n/a.
    """
    out: dict[str, Any] = {f"latency_{u}": convert_delay(value, unit, u, L=L, M=M, fs_in_hz=fs_in_hz)
                           for u in LATENCY_UNITS}
    out["ratio_L_over_M"] = f"{L}/{M}"
    out["time_origin"] = "t = 0 at input sample 0; output sample n at input time n M / L (C15)"
    return out


def linear_phase_prototype_latency(taps_len: int, j0: int, *, L: int, M: int, fs_in_hz: Any) -> dict[str, Any]:
    """Latency of an L/M converter whose prototype is symmetric (linear phase) on high-rate indices
    j0 .. j0 + taps_len - 1: the prototype group delay tau_h = j0 + (taps_len - 1)/2 high-rate samples, i.e.
    tau_h / L input samples, tau_h / M output samples and tau_h / (L fs_in) seconds (M2.4 R5.5), as a
    ``latency_record``. For a centred prototype (j0 = -(taps_len - 1)/2) the latency is 0.

    Units and coordinates (C15): taps_len and j0 in ``_high_rate_samples``; record as ``latency_record``.

    Phase convention (C3, C17): intended line of the output = (A/L) |H| exp(j(phi - 2 pi f tau)) at the common
    origin, tau the latency in seconds.

    Exactness (C10): exact (rational). Smoothness class: n/a.
    """
    taps_len, j0 = _int(taps_len, "taps_len", 1), _int(j0, "j0")
    tau_h = Fraction(2 * j0 + taps_len - 1, 2)
    return latency_record(tau_h, "high_rate_samples", L=L, M=M, fs_in_hz=fs_in_hz)


# ===================================================================================== P13 per-line decision (round 4)

def _exact_complex(v: Any, name: str) -> tuple[Fraction, Fraction]:
    z = complex(v)
    if not (math.isfinite(z.real) and math.isfinite(z.imag)):
        raise ValueError(f"{name} must be finite")
    return Fraction(z.real), Fraction(z.imag)


def _nonneg(v: Any, name: str) -> Fraction:
    q = _rational(v, name)
    if q < 0:
        raise ValueError(f"{name} must be >= 0")
    return q


def _le_sqrt_sum(a: Fraction, b: Fraction, r: Fraction, e: Fraction) -> bool:
    """Exact sqrt(a) <= r sqrt(b) + e for a, b, r, e >= 0, by two exact squarings (no square root is taken)."""
    if a <= e * e:
        return True
    lhs = a + e * e - r * r * b          # sqrt(a) > e here: the condition is lhs <= 2 e sqrt(a)
    if lhs <= 0:
        return True
    return lhs * lhs <= 4 * e * e * a


def per_line_check(c_meas: Any, c_pred: Any, *, eps_rel: Any, eps_abs_reference: Any,
                   eps_abs_measurement: Any = 0.0) -> dict[str, Any]:
    """P13 per-line decision with the round-3 rule of the integration authority (checkpoint 17, M2.4 Q3), decided
    exactly. A measured complex line c_meas is compared with its prediction c_pred:

        within  <=>  |c_meas - c_pred| <= eps_rel |c_pred| + eps_abs,   eps_abs = eps_abs_reference + eps_abs_measurement

    * ``eps_abs_reference`` is the line scale times the reference's own a-priori bound (for an L/M line
      sum_t (|A_t| / L) ``kernels.fir_response_error_bound(h)`` over its components; near a Keys zero
      A ``keys_response_error_bound``). ``eps_abs_measurement`` is the declared a-priori rounding of the device
      and of the line read (the round-3 validation construction; M2.4 pre-registration revision 2, R2-1). Neither
      widens any other tolerance.
    * The line is ``reference_limited`` iff eps_abs_reference > eps_rel |c_pred|: the reference cannot certify the
      relative part. Such a line is still checked against the full tolerance, is reported, and is never counted as
      a pass (status "reference_limited" when within, "fail" otherwise).
    * ``c_pred=None`` means "no predicted line at this bin": the check is |c_meas| <= eps_abs and the status is
      "pass" or "fail" (an absent line is an exact zero of the prediction, not a float evaluation).

    Returns {"status": "pass" | "fail" | "reference_limited", "within_tolerance", "reference_limited",
    "predicted_line", "deviation_abs", "tolerance_abs"}; the two floats are informational (rounded), the decision
    is exact.

    Units and coordinates (C2, C15): c_meas, c_pred and both eps_abs in the same amplitude unit (peak, C4); eps_rel
    dimensionless.

    Phase convention (C3, C17): c_meas and c_pred are cosine-phase complex amplitudes at the same origin (C15).

    Exactness (C10): exact. Every float input is converted to its exact rational value and the inequality
    sqrt(a) <= r sqrt(b) + e (a = |c_meas - c_pred|^2, b = |c_pred|^2) is decided by two exact squarings, so the
    outcome on the boundary does not depend on rounding. Smoothness class: n/a (a decision).
    """
    rm, im_m = _exact_complex(c_meas, "c_meas")
    r = _nonneg(eps_rel, "eps_rel")
    e_ref = _nonneg(eps_abs_reference, "eps_abs_reference")
    e_meas = _nonneg(eps_abs_measurement, "eps_abs_measurement")
    e = e_ref + e_meas
    if c_pred is None:
        rp = ip = Fraction(0)
    else:
        rp, ip = _exact_complex(c_pred, "c_pred")
    a = (rm - rp) ** 2 + (im_m - ip) ** 2
    b = rp * rp + ip * ip
    within = _le_sqrt_sum(a, b if c_pred is not None else Fraction(0), r, e)
    limited = c_pred is not None and e_ref * e_ref > r * r * b
    status = "fail" if not within else ("reference_limited" if limited else "pass")
    return {"status": status, "within_tolerance": bool(within), "reference_limited": bool(limited),
            "predicted_line": c_pred is not None, "deviation_abs": math.sqrt(float(a)),
            "tolerance_abs": float(r) * math.sqrt(float(b)) + float(e)}
