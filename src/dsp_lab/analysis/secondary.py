"""Secondary paths and residual echoes in a measured impulse response (M2.2).

Method ``impulse.secondary-paths`` revision 1. Derivations and limits:
docs/MEASUREMENT_MATHEMATICS.md, "M2.2".

Input: an M2.1 :class:`~dsp_lab.analysis.impulse.ImpulseResponse` (direct
capture, aperiodic or periodic deconvolution) and, for a deconvolution, the
:class:`~dsp_lab.analysis.transfer.TransferEstimate` it came from.

1. **Combined measurement kernel.** The validated reconstruction is
   h_v = IDFT(H_reg M) with H_reg = Y X* / (|X|^2 + beta max|X|^2) = H W,
   W = |X|^2 / (|X|^2 + beta max|X|^2). So h_v = h ⊛ kappa with
   kappa = IDFT(K), **K[k] = M[k] W[k]** (the frequency validity mask and the
   regularisation weight acting together; a direct capture has K = 1). One
   arrival of amplitude a at (fractional) delay d is reconstructed as
   a kappa_d, kappa_d = IDFT(K e^{-j w d}). Masking and regularisation are
   never applied as separate scalar amplitude corrections: their combined
   time-domain effect (main lobe, sidelobes, pre-ringing) is the arrival model.
2. **Components** (matching pursuit with exact refinement, "CLEAN"). The main
   arrival is the strongest; (a, d) maximise <h, kappa_d>^2 / ||kappa_d||^2,
   located on a grid and refined by a root of the exact derivative. Further
   components are taken from the residual r = h_v - sum a_i kappa_{d_i} while
   |r| exceeds the threshold, up to ``max_components``; neighbouring
   components are refitted jointly.
3. **Threshold** at time t: the largest of
   * the noise term z sigma(t): sigma(t) = s sqrt(rho(t)) with rho the
     variance profile of capture noise through the same reconstruction, s from
     a noise reference (RMS) or the residual (MAD, iterated outside the
     explained regions); z = Phi^-1(1 - P_FA / (2 M)) bounds the probability of
     a false detection in one response by P_FA over M searched samples (union
     bound; Gaussian marginals);
   * the kernel-model term: margin x sum_i |a_i| E_i(t - d_i), E_i the shift
     envelope of kappa for a fractional arrival and the dilated |kappa| for one
     on the sample grid (the model is trusted to the margin);
   * the numerical floor: numerical_floor_rel x |a_0| max |kappa|;
   * the dense-region term sum_s |r(s)| |kappa|(t - s) over clusters that are
     not modelled (dense), and, beside a dense main path, its extrapolated
     ringing decay envelope plus z sigma(t);
   * inside the main path's support, a CFAR-style background
     z sqrt(sigma^2 + b^2(t)), b^2 the local excess mean square of the residual;
     outside it, the leakage of the residual left inside the support through
     the kernel, sum_s |r(s)| |kappa|(t - s), plus z sigma(t).
4. **Clusters**: component main lobes and above-threshold residual, joined
   across gaps of at most ``cluster_gap_samples``. The cluster of the main
   arrival is the main-path response; the others are isolated.
5. **Classification** (observation-level; never a physical claim):
   * ``secondary_arrival``: an isolated cluster whose content has the shape of
     one arrival through the kernel (shape similarity >= the configured
     minimum), not explained by continued main-path ringing;
   * ``ringing``: main-cluster energy consistent with one dispersive response
     (at least two outward-decaying peaks, no regrowth);
   * ``ambiguous``: ringing, an overlapping arrival or a parallel path cannot be
     told apart (inside the kernel main lobe, a single bump beside the main
     arrival, regrowth, continuation of ringing, or a shape not that of one
     arrival through the kernel);
   * ``reconstruction_artifact``: content of masked bins (raw reconstruction
     only) or circular time aliasing;
   * ``noise``: below the noise-dependent threshold (summarised, not listed).
6. **Layers** kept apart for every arrival: observation (energy, peak,
   margin over the threshold), estimate (delay, amplitude, level, polarity),
   interpretation (class, hypotheses, reasons), physical cause (not
   established from one response; "consistent with declaration" when a
   declared path matches; "confirmed by comparison" only with an independent
   measurement in which the suspected path is absent), and trust.

Results whose trust cannot be established are kept, marked
``trusted: false`` with reasons (diagnostic only), never dropped or promoted.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from statistics import NormalDist
from typing import Any, Sequence

import numpy as np
from scipy.optimize import brentq

from dsp_lab import config, errors
from dsp_lab.analysis import impulse, transfer
from dsp_lab.analysis.validation import as_mono_float64
from dsp_lab.errors import MeasurementError

METHOD_ID = "impulse.secondary-paths"
METHOD_REVISION = 3
# Revision 3 (M2.2 corrective cycle 3, review document 12 section 5, LOC-1): the arrival fit (amplitude and fractional
# delay, matching pursuit and joint refinement) can be weighted by the inverse noise power spectrum of the analysed
# reconstruction (frequency-domain generalised least squares), selected by
# method_defaults.secondary_paths.arrival_fit_weighting: "uniform" (revisions 1 and 2, and every configuration
# without the key, so 5.0.0 and 6.0.0 are unchanged) or "noise_weighted" (configuration 7.0.0; _fit_weights()).
ARRIVAL_FIT_WEIGHTINGS = ("uniform", "noise_weighted")
# Revision 3 also adds the symmetric-mirror test of isolated arrivals (review document 12 section 6), selected by
# method_defaults.secondary_paths.paired_response_rule: "reported_pairs" (revision 2: only pairs among reported
# arrivals, and mirrors outside the searched region) or "symmetric_mirror" (configuration 7.0.0).
PAIRED_RESPONSE_RULES = ("reported_pairs", "symmetric_mirror")
# Revision 3 also bounds the candidate search of the matching pursuit (review document 12 section 9, "bounded candidate
# searches"; a convergence safeguard of section 5), selected by method_defaults.secondary_paths.pruned_arrival_reentry:
# "allowed" (revisions 1 and 2: a pruned arrival excludes only the sample nearest to its delay, so the pursuit can
# select it again from a neighbouring sample; development finding: a high-Q response cycled add -> prune -> re-add 248
# times until the iteration limit, 46 s, reported as the component limit) or "excluded_on_repeat" (configuration
# 7.0.0: when an arrival is pruned - the floor and the other arrivals' model terms explain it - within the resolution
# lobe, +/- the resolution half-width, of an arrival pruned before, the pursuit is cycling there, and that lobe is
# excluded from the further search; a first prune is handled as in revision 2. An iteration-limit stop is reported as
# such). Development finding: excluding the lobe of every pruned arrival changed the main-path model of a converging
# minimum-phase response and produced a trusted false arrival (fp-00703 of the inspected cycle-2 calibration root).
PRUNED_ARRIVAL_REENTRY = ("allowed", "excluded_on_repeat")
# Revision 2 (M2.2 corrective action F-M2.2-5, review document 11 section 5): the model-accuracy term of the
# threshold is selected by method_defaults.secondary_paths.kernel_model_term. "fixed_margin" (the only rule of
# revision 1, and the rule whenever the configuration has no such key, so configuration 5.0.0 gives the results of
# revision 1 unchanged): kernel_model_margin_db x sum_i |a_i| E_i(t - d_i). "measured_mismatch" (configuration
# 6.0.0): a per-arrival model mismatch measured from the residual (mismatch_one in analyse()).
KERNEL_MODEL_TERMS = ("fixed_margin", "measured_mismatch")
MISMATCH_VARIANTS = ("disable", "underestimate", "overestimate", "ignore_amplitude", "ignore_delay",
                     "sidelobes_as_arrivals", "suppress_genuine", "promote_ambiguous")
_MISMATCH_ORDERS = 4               # local mismatch basis: kappa_d and its first three derivatives in d
_MISMATCH_GUARD = 2                # local window: resolution half-width + this many samples each side

SECONDARY = "secondary_arrival"
RINGING = "ringing"
AMBIGUOUS = "ambiguous"
ARTIFACT = "reconstruction_artifact"
NOISE = "noise"
CLASSES = (SECONDARY, RINGING, AMBIGUOUS, ARTIFACT, NOISE)

_MAD_TO_SIGMA = 1.482602218505602    # 1 / Phi^-1(3/4): MAD of a Gaussian times this is sigma
_MAD_SE = 1.1664                     # standard error of the MAD scale x sqrt(N) for Gaussian data (sqrt(1.36))
_GRID_POINTS = 41                    # coarse search over [-1, +1] sample before the exact refinement
_MIN_NOISE_SAMPLES = 64
_PSD_SMOOTH_BINS = 16              # noise-reference power smoothed over +/- this many bins
_NOISE_BANDS = 32                  # logarithmic bands of the aperiodic noise variance profile
_REFINE_ITERS = 40                 # Gauss-Newton iterations of the final joint refinement
_CLUSTER_COMPONENTS = 8            # components per cluster besides its first; beyond, the cluster is dense
_SELECT_WINDOW = 8                 # full-band model selection window (samples each side)
_FRACTIONAL_GAIN = 0.1             # fractional delay kept only if it leaves < this x the integer residual energy
_REGROWTH_LOOKBACK = 3             # regrowth is judged against the preceding three ringing peaks
_BG_WINDOW = 32                    # half-width of the local background window inside the main path's support
_GLOBAL_REFINE_MAX = 16            # all components are refitted jointly after each addition up to this count


def _validity(key: str) -> Any:
    return config.active().validity("secondary_paths", key)


def _method(key: str) -> Any:
    return config.active().method("secondary_paths", key)


def _setting(value: Any, key: str, settings: dict[str, Any], getter) -> float:
    try:
        v = getter(key) if value is None else value
    except MeasurementError as exc:
        raise MeasurementError(errors.CONFIG_INVALID,
                               f"secondary-path analysis needs configuration 5.0.0 or later (setting {key}): "
                               f"{exc.message}") from None
    return transfer._threshold(v, key, settings, getter)


# ============================================================================ kernel and spectral model

@dataclass
class Kernel:
    """The combined measurement kernel K = M W on the one-sided grid of length N."""
    n: int
    K: np.ndarray                     # real, >= 0
    source: str
    beta: float | None
    masked_bins: int
    fit_weights: np.ndarray | None = None   # per-bin inverse noise power (revision 3); None: uniform fit

    def __post_init__(self) -> None:
        n = self.n
        w = np.full(n // 2 + 1, 2.0)
        w[0] = 1.0
        if n % 2 == 0:
            w[-1] = 1.0
        self.weights = w
        self.omega = 2.0 * math.pi * np.arange(n // 2 + 1) / n
        self.active = np.nonzero(self.K > 0.0)[0]
        self._wk = (w * self.K)[self.active]
        self._om = self.omega[self.active]
        self._wko = self._wk * self._om
        self._wko2 = self._wk * self._om * self._om
        self._nyq = (n % 2 == 0) and self.K[-1] > 0.0
        self._e0 = float(np.sum((w * self.K * self.K)[:-1] if n % 2 == 0 else w * self.K * self.K)) / n
        self._kn2 = float(self.K[-1] ** 2) / n if n % 2 == 0 else 0.0
        q = self.fit_weights
        if q is None:                          # uniform fit: the fit uses the physical kernel energy (revisions 1-2)
            self._fe0, self._fkn2, self.fit_w = self._e0, self._kn2, w
        else:                                  # noise-weighted fit: sum_k w_k q_k |R_k - a S_k(d)|^2
            q = np.asarray(q, dtype=np.float64)
            self._wk = (w * self.K * q)[self.active]
            self._wko = self._wk * self._om
            self._wko2 = self._wk * self._om * self._om
            wkq = w * self.K * self.K * q
            self._fe0 = float(np.sum(wkq[:-1] if n % 2 == 0 else wkq)) / n
            self._fkn2 = float(self.K[-1] ** 2 * q[-1]) / n if n % 2 == 0 else 0.0
            self.fit_w = w * q
        self.time = np.fft.irfft(self.K, n)
        a = np.abs(self.time)
        self.peak = float(a[0])
        self.main_lobe_halfwidth = _main_lobe_halfwidth(a)
        # Resolution lobe (-20 dB half-width): where an arrival's own kernel exceeds a tenth of its peak. An isolated
        # cluster separated from the main-path response by at most twice this (the main lobe of the response's last
        # arrival plus its own) cannot be told from the dispersion of that response in a band-limited reconstruction
        # (calibration finding F-M2.2-3). A full-band kernel gives 0, so the rule never applies to it.
        self.resolution_halfwidth = max(self.main_lobe_halfwidth, _main_lobe_halfwidth(a, 0.1))
        # Shift envelope: max over sub-sample shifts s in [-1/2, 1/2] of |kappa_s|, dilated by one sample. An arrival
        # at fractional delay d modelled at the nearest integer position is bounded by it; for a full-band kernel it
        # carries the 1/(pi n) tails of the band-limited interpolator.
        env = a.copy()
        for sh in np.linspace(-0.5, 0.5, 9):
            env = np.maximum(env, np.abs(np.fft.irfft(self.spectrum(float(sh)), n)))
        self.envelope = np.maximum(np.maximum(env, np.roll(env, 1)), np.roll(env, -1))

    def spectrum(self, d: float) -> np.ndarray:
        """One-sided spectrum of kappa_d (irfft convention: real Nyquist term K cos(pi d)). Integer delays are
        cached (read-only arrays)."""
        if isinstance(d, int):
            cache = self.__dict__.setdefault("_cache", {})
            S = cache.get(d)
            if S is None:
                S = self._spectrum(float(d))
                S.setflags(write=False)
                if len(cache) < 4096:
                    cache[d] = S
            return S
        return self._spectrum(d)

    def _spectrum(self, d: float) -> np.ndarray:
        # Performance (cycle 3, profiled): the exponential is evaluated on the active bins only (K = 0 elsewhere, where
        # the product is zero); values on the active bins are computed exactly as before.
        S = np.zeros(self.K.size, dtype=np.complex128)
        a = self.active
        S[a] = self.K[a] * np.exp(-1j * self.omega[a] * d)
        if self.n % 2 == 0:
            S[-1] = self.K[-1] * math.cos(math.pi * d)
        return S

    def derivative(self, d: float, k: int) -> np.ndarray:
        """One-sided spectrum of the k-th derivative of kappa_d with respect to d: (-j w)^k K e^{-j w d}; the real
        Nyquist term K cos(pi d) has the derivative K pi^k cos(pi d + k pi / 2)."""
        S = np.zeros(self.K.size, dtype=np.complex128)
        a = self.active                        # performance: active bins only (K = 0 elsewhere)
        S[a] = self.K[a] * (-1j * self.omega[a]) ** k * np.exp(-1j * self.omega[a] * d)
        if self.n % 2 == 0:
            S[-1] = self.K[-1] * math.pi ** k * math.cos(math.pi * d + k * math.pi / 2.0)
        return S

    def derivative_envelope(self, k: int) -> np.ndarray:
        """Shift envelope of the k-th derivative: max over sub-sample shifts s in [-1/2, 1/2] of the magnitude of
        the k-th derivative of kappa_s in s, dilated by one sample (k = 0: the shift envelope of kappa itself)."""
        cache = self.__dict__.setdefault("_denv", {})
        if k not in cache:
            if k == 0:
                cache[k] = self.envelope
            else:
                env = np.zeros(self.n)
                for sh in np.linspace(-0.5, 0.5, 9):
                    env = np.maximum(env, np.abs(np.fft.irfft(self.derivative(float(sh), k), self.n)))
                cache[k] = np.maximum(np.maximum(env, np.roll(env, 1)), np.roll(env, -1))
        return cache[k]

    def energy(self, d: float) -> float:
        return self._e0 + self._kn2 * math.cos(math.pi * d) ** 2

    def fit_energy(self, d: float) -> float:
        """Energy of kappa_d in the fit metric (the physical energy for a uniform fit)."""
        return self._fe0 + self._fkn2 * math.cos(math.pi * d) ** 2

    def _fit_energy3(self, d: float) -> tuple[float, float, float]:
        cs = math.cos(math.pi * d)
        return (self._fe0 + self._fkn2 * cs * cs, -math.pi * self._fkn2 * math.sin(2.0 * math.pi * d),
                -2.0 * math.pi * math.pi * self._fkn2 * math.cos(2.0 * math.pi * d))

    def _energy3(self, d: float) -> tuple[float, float, float]:
        cs = math.cos(math.pi * d)
        return (self._e0 + self._kn2 * cs * cs, -math.pi * self._kn2 * math.sin(2.0 * math.pi * d),
                -2.0 * math.pi * math.pi * self._kn2 * math.cos(2.0 * math.pi * d))

    def correlate(self, R: np.ndarray, d: np.ndarray | float) -> tuple[np.ndarray, np.ndarray]:
        """<r, kappa_d> and its derivative in d, for real r with one-sided spectrum R (Parseval)."""
        dd = np.atleast_1d(np.asarray(d, dtype=np.float64))
        z = R[self.active][None, :] * np.exp(1j * np.outer(dd, self._om))      # R e^{j w d}
        return (z.real @ self._wk) / self.n, -(z.imag @ (self._wk * self._om)) / self.n

    def _c3(self, Ra: np.ndarray, d: float) -> tuple[float, float, float]:
        z = Ra * np.exp(1j * self._om * d)
        return (float(z.real @ self._wk) / self.n, -float(z.imag @ self._wko) / self.n,
                -float(z.real @ self._wko2) / self.n)

    def fit(self, R: np.ndarray, centre: float) -> tuple[float, float]:
        """(amplitude, delay) of the single arrival best explaining R within +/- 1 sample of ``centre``: the maximum
        of J(d) = <r, kappa_d>^2 / ||kappa_d||^2, from a coarse grid refined by Newton's method on the exact
        stationarity condition g(d) = 2 c c' e - c^2 e' = 0 (bisection safeguard)."""
        Ra = R[self.active]
        grid = centre + np.array([-1.0, -0.5, 0.0, 0.5, 1.0])
        c, _ = self.correlate(R, grid)
        e = np.array([self.fit_energy(g) for g in grid])
        i = int(np.argmax(c * c / e))
        d = float(grid[i])
        lo, hi = centre - 1.0, centre + 1.0

        def gfun(x: float) -> tuple[float, float, float]:
            c0, c1, c2 = self._c3(Ra, x)
            e0, e1, e2 = self._fit_energy3(x)
            return 2.0 * c0 * c1 * e0 - c0 * c0 * e1, 2.0 * c1 * c1 * e0 + 2.0 * c0 * c2 * e0 - c0 * c0 * e2, c0

        ok = False
        x = d
        for _ in range(12):
            g, gp, _c = gfun(x)
            if g == 0.0:
                ok = True
                break
            if not gp < 0.0:
                break
            step = -g / gp
            step = max(-0.5, min(0.5, step))
            xn = min(hi, max(lo, x + step))
            if abs(xn - x) <= 4.0 * np.finfo(float).eps * max(1.0, abs(x)):
                x = xn
                ok = True
                break
            x = xn
        if ok and lo <= x <= hi:
            d = x
        else:  # safeguard: bracket the stationary point next to the best grid point and bisect (Brent)
            a_lo, a_hi = grid[max(i - 1, 0)], grid[min(i + 1, grid.size - 1)]
            g_lo, g_hi = gfun(float(a_lo))[0], gfun(float(a_hi))[0]
            if g_lo > 0.0 > g_hi:
                d = float(brentq(lambda v: gfun(v)[0], a_lo, a_hi, xtol=1e-14, rtol=4.0 * np.finfo(float).eps,
                                 maxiter=200))
        c0, _, _ = self._c3(Ra, d)
        return float(c0 / self.fit_energy(d)), d

    def amplitude_at(self, R: np.ndarray, d: float) -> float:
        c0, _, _ = self._c3(R[self.active], float(d))
        return c0 / self.fit_energy(float(d))

    def local(self, d: float | int, t: np.ndarray) -> np.ndarray:
        """kappa_d at the integer times t."""
        if isinstance(d, int):
            return self.time[(t - d) % self.n]
        return np.fft.irfft(self.spectrum(d), self.n)[t % self.n]

    def select(self, R: np.ndarray, r: np.ndarray, k: int) -> tuple[float, float | int]:
        """Arrival near sample k. For a band-limited kernel: the fractional fit. For a full-band kernel (one-sample
        main lobe) every response is exact on the sample grid, so a fractional delay is kept only when it leaves less
        than _FRACTIONAL_GAIN of the integer arrival's residual energy within +/- _SELECT_WINDOW samples (a genuine
        band-limited arrival); otherwise the arrival is placed on the sample (an int delay, never refitted in time),
        so a dense response is not given interpolation tails it does not have."""
        a_f, d_f = self.fit(R, float(k))
        if self.main_lobe_halfwidth > 0:
            return a_f, d_f
        k = int(k)
        a_i = self.amplitude_at(R, k)
        t = np.arange(k - _SELECT_WINDOW, k + _SELECT_WINDOW + 1)
        rl = r[t % self.n]
        e_f = float(np.sum((rl - a_f * self.local(d_f, t)) ** 2))
        e_i = float(np.sum((rl - a_i * self.local(int(k), t)) ** 2))
        return (a_f, d_f) if e_f < _FRACTIONAL_GAIN * e_i else (a_i, int(k))

    def summary(self) -> dict[str, Any]:
        return {"source": self.source, "n_fft": self.n, "regularization_beta": self.beta,
                "masked_bins": self.masked_bins, "active_bins": int(self.active.size),
                "main_lobe_halfwidth_samples": self.main_lobe_halfwidth,
                "resolution_lobe_halfwidth_samples": self.resolution_halfwidth,
                "peak_sidelobe_db": impulse._kernel_sidelobe_db(self.time),
                "regularization_weight_min_valid": (float(np.min(self.K[self.active])) if self.active.size else None),
                "definition": "K[k] = M[k] W[k], W = |X|^2 / (|X|^2 + beta max|X|^2); kappa = IDFT(K); one arrival "
                              "(a, d) is reconstructed as a kappa_d, kappa_d = IDFT(K e^{-j w d})"}


def _main_lobe_halfwidth(a: np.ndarray, level: float = 0.5) -> int:
    """Half-width of the kernel main lobe at ``level`` x its peak (0.5: -6 dB): the last lag, moving out from 0 while
    |kappa| does not increase, at which |kappa| is still at least that level. A full-band kernel gives 0. (A first-null
    rule would count the broad shallow skirt of a high-pass kernel -- low-frequency bins masked -- as main lobe.)"""
    if a.size < 3 or a[0] <= 0.0:
        return 0
    i = 1
    while i < a.size // 2 and a[i] >= level * a[0] and a[i] <= a[i - 1]:
        i += 1
    return i - 1


def kernel_for(ir: impulse.ImpulseResponse, est: transfer.TransferEstimate | None) -> tuple[Kernel, np.ndarray,
                                                                                         np.ndarray]:
    """(kernel, analysed buffer h, search mask). Deconvolutions use the validated reconstruction on the DFT buffer;
    a direct capture uses its causal part, zero-padded to twice its length, with K = 1."""
    if ir.method == "direct-impulse":
        L = int(ir.causal.size)
        n = transfer.next_pow2(max(8, 2 * L))
        h = np.zeros(n)
        h[:L] = ir.causal
        search = np.zeros(n, dtype=bool)
        search[:L] = True
        return Kernel(n, np.ones(n // 2 + 1), "direct capture (no reconstruction): K = 1", None, 0), h, search
    if est is None:
        raise MeasurementError(errors.BAD_ARGUMENT, "a deconvolved impulse response needs its transfer estimate "
                                                    "(stimulus spectrum and validity masks) for the kernel model")
    if ir.validated is None or est.stimulus_spectrum is None or est.n_fft != ir.raw.size:
        raise MeasurementError(errors.BAD_ARGUMENT, "the transfer estimate does not belong to this impulse response "
                                                    "(DFT length or spectra differ)")
    beta = float(ir.settings.get("regularization_beta", 0.0))
    p = np.abs(est.stimulus_spectrum) ** 2
    pmax = float(np.max(p))
    M = est.magnitude_valid.astype(np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        W = np.where(p > 0.0, p / (p + beta * pmax), 0.0)
    K = M * W
    n = int(est.n_fft)
    search = np.zeros(n, dtype=bool)
    if ir.circular:
        search[:] = True
    else:
        search[:ir.causal.size] = True
    src = ("validated periodic deconvolution (circular, modulo the period)" if ir.circular
           else "validated aperiodic deconvolution (causal region)")
    return Kernel(n, K, src + ": K = M W", beta, int(np.count_nonzero(M == 0.0))), ir.validated.copy(), search


# ============================================================================ noise model

def _inverse_filter(est: transfer.TransferEstimate, kern: Kernel) -> np.ndarray:
    """G = X* M / (|X|^2 + beta max|X|^2): what the validated reconstruction applies to the capture spectrum."""
    X = est.stimulus_spectrum
    p = np.abs(X) ** 2
    denom = p + kern.beta * float(np.max(p))
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(denom > 0.0, np.conj(X) / denom, 0.0) * est.magnitude_valid


def noise_profile(ir: impulse.ImpulseResponse, est: transfer.TransferEstimate | None, kern: Kernel,
                  search: np.ndarray) -> np.ndarray:
    """v1(t): variance at time t of unit-variance white capture noise after the reconstruction. Constant (1) for
    direct captures and periodic data; for an aperiodic deconvolution the noise in the capture window [0, len y) is
    filtered by g = IDFT(G), so v1(t) = sum_{s in [0, len y)} g(t - s)^2 (circular)."""
    n = kern.n
    if ir.method == "direct-impulse" or ir.circular:
        return np.where(search, 1.0, 0.0)
    g = np.fft.irfft(_inverse_filter(est, kern), n)
    win = np.zeros(n)
    win[:int(est.diagnostics.get("capture_samples", ir.causal.size))] = 1.0
    return np.maximum(np.fft.irfft(np.fft.rfft(g * g) * np.fft.rfft(win), n), 0.0)


def _smoothed_power(N: np.ndarray, half: int) -> np.ndarray:
    """|N_k|^2 averaged over k-half..k+half (edges reflected): the expected noise power per bin, independent of the
    particular realisation that the per-bin SNR mask was selected on."""
    p = np.abs(N) ** 2
    pad = np.concatenate([p[half:0:-1], p, p[-2:-half - 2:-1]])
    c = np.cumsum(np.concatenate([[0.0], pad]))
    return (c[2 * half + 1:] - c[:-2 * half - 1]) / (2 * half + 1)


def _reference_sigma(ir: impulse.ImpulseResponse, est: transfer.TransferEstimate | None, kern: Kernel, noise: Any,
                     search: np.ndarray, k_up: float) -> tuple[np.ndarray, dict[str, Any]] | None:
    """Upper confidence bound of sigma(t), the capture noise after the reconstruction, from a noise-only capture;
    None without one. The estimate of each noise power is raised by ``k_up`` of its standard errors (from its
    effective number of independent observations), so a short or strongly coloured reference does not lower the
    threshold by its own estimation error.

    Direct capture: RMS of the noise segment aligned with the response (constant); N_eff = N / (1 + 2 sum rho_k)
    from its autocorrelation, sigma raised by k / sqrt(2 N_eff). Periodic: var = (1/N^2) sum_k w_k |G_k|^2 P_k
    (constant, circular), N_eff = (sum c_k |N_k|^2)^2 / sum (c_k |N_k|^2)^2 over the independent bins, sigma raised
    by k / (2 sqrt(N_eff)). Aperiodic: the noise lives in the capture window [0, len y) and the reconstruction
    filter G maps frequency to time (strongly so for sweeps), so the variance is resolved in _NOISE_BANDS
    logarithmic bands: var(t) = sum_b P_b (1 + k / sqrt(m_b)) / len y (g_b^2 * w)(t), g_b = IDFT(G B_b), P_b the
    band's mean power per bin, m_b its number of independent periodogram values. P_k is the reference's power
    spectrum smoothed over +/- _PSD_SMOOTH_BINS independent bins: the reference is never passed through the per-bin
    SNR mask itself, which was selected on that same reference and would bias it low."""
    n = kern.n
    if ir.method == "direct-impulse":
        if noise is None:
            return None
        nz = as_mono_float64(noise, name="noise capture", min_length=1)
        n0 = int(ir.settings["stimulus_index"])
        amp = float(ir.settings["stimulus_amplitude"])
        seg = nz[n0:n0 + ir.causal.size] / amp
        if seg.size == 0:
            return None
        sd = float(np.sqrt(np.mean(seg * seg)))
        neff = _effective_samples(seg)
        up = sd * (1.0 + k_up / math.sqrt(2.0 * neff))
        return np.where(search, up, 0.0), {"estimate": sd, "effective_observations": neff, "upper": up}
    if noise is not None:
        raise MeasurementError(errors.UNSUPPORTED_ARGUMENT, "for a deconvolution, pass the noise capture to the "
                                                            "transfer estimate (its noise spectrum is used)")
    if est is None or est.noise_spectrum is None:
        return None
    G = _inverse_filter(est, kern)
    if ir.circular:
        Pk = _smoothed_power(est.noise_spectrum, _PSD_SMOOTH_BINS)
        c = kern.weights * np.abs(G) ** 2
        var = float(np.sum(c * Pk)) / (n * n)
        raw = c * np.abs(est.noise_spectrum) ** 2
        neff = float(np.sum(raw) ** 2 / np.sum(raw * raw)) if np.sum(raw * raw) > 0 else 1.0
        sd = math.sqrt(var)
        up = sd * (1.0 + k_up / (2.0 * math.sqrt(neff)))
        return np.where(search, up, 0.0), {"estimate": sd, "effective_observations": neff, "upper": up}
    ny = int(est.diagnostics.get("capture_samples", ir.causal.size))
    ratio = max(1, int(math.ceil(n / ny)))                   # zero-padded grid: adjacent bins are not independent
    Pk = _smoothed_power(est.noise_spectrum, _PSD_SMOOTH_BINS * ratio)
    win = np.zeros(n)
    win[:ny] = 1.0
    Wf = np.fft.rfft(win)
    edges = np.unique(np.round(np.logspace(0.0, math.log10(G.size), _NOISE_BANDS)).astype(int))
    edges = np.concatenate([[0], edges[edges < G.size], [G.size]])
    var = np.zeros(n)
    var0 = np.zeros(n)
    m_min = math.inf
    for lo, hi in zip(edges[:-1], edges[1:]):
        if not np.any(G[lo:hi] != 0.0):
            continue
        band = np.zeros(G.size)
        band[lo:hi] = 1.0
        g = np.fft.irfft(G * band, n)
        m_b = max(hi - lo, 2 * _PSD_SMOOTH_BINS * ratio + 1) / ratio
        m_min = min(m_min, m_b)
        pb = float(np.mean(Pk[lo:hi])) / ny
        prof = np.maximum(np.fft.irfft(np.fft.rfft(g * g) * Wf, n), 0.0)
        var0 += pb * prof
        var += pb * (1.0 + k_up / math.sqrt(m_b)) * prof
    sd = np.where(search, np.sqrt(var), 0.0)
    return sd, {"estimate_max": float(np.max(np.sqrt(var0[search]))) if np.any(search) else 0.0,
                "upper_max": float(np.max(sd[search])) if np.any(search) else 0.0,
                "fewest_independent_observations_per_band": m_min}


def _fit_weights(ir: impulse.ImpulseResponse, est: transfer.TransferEstimate | None, kern: Kernel,
                 noise: Any) -> tuple[np.ndarray | None, dict[str, Any]]:
    """Per-bin weights of the noise-weighted arrival fit (revision 3; review document 12 section 5): q_k = 1 / S_k,
    S_k the noise power of the analysed buffer in bin k, normalised to median 1 over the active bins (the scale does
    not change the minimiser). Deconvolution: S_k = |G_k|^2 P_k, G the inverse filter actually applied and P_k the
    capture noise power - the reference's power spectrum smoothed over +/- _PSD_SMOOTH_BINS independent bins when a
    noise capture was given, otherwise white (P_k constant). Since K = G X M on the active bins, K_k^2 q_k =
    M_k |X_k|^2 / P_k: the fit is the capture-domain weighted least squares, whose relative-delay bound is the one
    verified by scripts/m2_2/crb_verification.py. Direct capture (K = 1): S_k = P_k from the aligned noise segment;
    without a reference white noise is assumed, for which the uniform fit already is the maximum-likelihood fit.

    Assumptions (documented, not hidden): stationary capture noise, independent between bins - exact for periodic
    (circular) data, approximate for zero-padded aperiodic buffers and for coloured noise in finite windows, where
    neighbouring bins are correlated (the weighted fit stays unbiased; its efficiency is measured, not assumed).
    Safeguards: only active bins (K > 0: excited, valid, not masked) carry weight; a non-finite or non-positive noise
    power on an active bin means the weighting is not defensible, and the uniform fit is used with the reason
    recorded - no floor or clipping value is introduced."""
    n = kern.n
    act = kern.K > 0.0
    info: dict[str, Any] = {"method": "noise_weighted"}
    if ir.method == "direct-impulse":
        if noise is None:
            info.update(applied=False, noise_spectrum="none",
                        reason="no noise reference: white capture noise is assumed, for which the uniform fit is the "
                               "maximum-likelihood fit")
            return None, info
        nz = as_mono_float64(noise, name="noise capture", min_length=1)
        n0 = int(ir.settings["stimulus_index"])
        seg = nz[n0:n0 + ir.causal.size] / float(ir.settings["stimulus_amplitude"])
        if seg.size == 0:
            info.update(applied=False, noise_spectrum="none", reason="empty noise segment")
            return None, info
        ratio = max(1, int(math.ceil(n / seg.size)))
        S = _smoothed_power(np.fft.rfft(seg, n), _PSD_SMOOTH_BINS * ratio)
        source = f"noise reference (smoothed over +/- {_PSD_SMOOTH_BINS} independent bins)"
    else:
        G = _inverse_filter(est, kern)
        if est.noise_spectrum is None:
            P = np.ones(G.size)
            source = "white capture noise assumed (no noise reference)"
        else:
            ny = int(est.diagnostics.get("capture_samples", ir.causal.size))
            ratio = max(1, int(math.ceil(n / ny)))
            P = _smoothed_power(est.noise_spectrum, _PSD_SMOOTH_BINS * ratio)
            source = f"noise reference (smoothed over +/- {_PSD_SMOOTH_BINS} independent bins)"
        S = np.abs(G) ** 2 * P
    Sa = S[act]
    if not np.all(np.isfinite(Sa)) or not np.all(Sa > 0.0):
        bad = int(np.count_nonzero(~(np.isfinite(Sa) & (Sa > 0.0))))
        info.update(applied=False, noise_spectrum=source,
                    reason=f"noise power not positive and finite on {bad} active bins: weighting not defensible; "
                           "uniform fit used")
        return None, info
    q = np.zeros(S.size)
    q[act] = 1.0 / Sa
    q[act] /= float(np.median(q[act]))
    info.update(applied=True, noise_spectrum=source, active_bins=int(np.count_nonzero(act)),
                weight_dynamic_range_db=float(10.0 * math.log10(float(np.max(q[act])) / float(np.min(q[act])))),
                assumption="stationary capture noise, bins treated as independent (exact for periodic data, "
                           "approximate for zero-padded aperiodic buffers)")
    return q, info


def _effective_samples(x: np.ndarray) -> float:
    """N / (1 + 2 sum_k rho_k), the autocorrelation summed up to its first non-positive value."""
    nx = x.size
    if nx < 4:
        return float(nx)
    xc = x - np.mean(x)
    f = np.fft.rfft(xc, 2 * nx)
    ac = np.fft.irfft(np.abs(f) ** 2, 2 * nx)[:nx]
    if ac[0] <= 0.0:
        return float(nx)
    rho = ac / ac[0]
    s = 0.0
    for k in range(1, min(nx - 1, 4096)):
        if rho[k] <= 0.0:
            break
        s += rho[k]
    return max(1.0, nx / (1.0 + 2.0 * s))


# ============================================================================ helpers

def _runs(mask: np.ndarray, circular: bool) -> list[tuple[int, int]]:
    """Half-open runs [a, b) of True; a circular run that wraps is returned as (a, b) with b > n."""
    n = mask.size
    if not np.any(mask):
        return []
    if np.all(mask):
        return [(0, n)]
    idx = np.flatnonzero(np.diff(np.concatenate(([0], mask.astype(np.int8), [0]))))
    runs = [(int(idx[i]), int(idx[i + 1])) for i in range(0, idx.size, 2)]
    if circular and len(runs) > 1 and runs[0][0] == 0 and runs[-1][1] == n:
        first = runs.pop(0)
        last = runs.pop()
        runs.append((last[0], n + first[1]))
    return runs


def _rel_times(t: np.ndarray, centre: float, n: int, circular: bool) -> np.ndarray:
    """Signed times of the samples t relative to ``centre`` (modulo n, in (-n/2, n/2], when circular)."""
    r = np.asarray(t, dtype=np.float64) - centre
    if circular:
        r = (r + n / 2.0) % n - n / 2.0
        r = np.where(r == -n / 2.0, n / 2.0, r)
    return r


def _peaks(m: np.ndarray) -> list[int]:
    """Indices of local maxima of a non-negative sequence (not below the inner neighbour, above the outer one)."""
    if m.size == 0:
        return []
    inner = np.concatenate([[True], m[1:] >= m[:-1]])
    outer = np.concatenate([m[:-1] > m[1:], [True]])
    return np.flatnonzero((m > 0.0) & inner & outer).tolist()


def _dilate(mask: np.ndarray, w: int, circular: bool) -> np.ndarray:
    """True within w samples of any True sample (moving window by cumulative sums; circular for periodic data)."""
    n = mask.size
    if w <= 0 or not np.any(mask):
        return mask.copy()
    if w >= n:
        return np.ones(n, dtype=bool)
    m = mask.astype(np.int64)
    ext = np.concatenate([m[-w:], m, m[:w]]) if circular else np.concatenate([np.zeros(w, np.int64), m,
                                                                                np.zeros(w, np.int64)])
    c = np.concatenate([[0], np.cumsum(ext)])
    return (c[2 * w + 1:] - c[:-2 * w - 1]) > 0


def _bridge_oscillation(mask: np.ndarray, x: np.ndarray, gap: int, circular: bool) -> np.ndarray:
    """Join two neighbouring occupied runs across a zero crossing of the response: the sign of x at the end of the
    first run differs from the sign at the start of the second, and the gap is no longer than the shorter run. A
    slowly oscillating response dips below the floor around every zero crossing for several samples; those dips
    are not gaps between arrivals. Isolated arrivals (short runs, longer gaps) stay separate."""
    runs = _runs(mask, circular)
    if len(runs) < 2:
        return mask
    n = mask.size
    out = mask.copy()
    pairs = list(zip(range(len(runs) - 1), range(1, len(runs))))
    if circular:
        pairs.append((len(runs) - 1, 0))
    for i, j in pairs:
        (a0, a1), (b0, b1) = runs[i], runs[j]
        start = b0 + (n if j == 0 and i == len(runs) - 1 else 0)
        g = start - a1
        if g <= gap or g > min(a1 - a0, b1 - b0):
            continue
        if np.sign(x[(a1 - 1) % n]) * np.sign(x[start % n]) < 0.0:
            out[np.arange(a1, start) % n] = True
    return out


def _bridge(mask: np.ndarray, gap: int, circular: bool) -> np.ndarray:
    """Fill False runs of length <= gap that lie between True samples."""
    out = mask.copy()
    if gap <= 0 or not np.any(mask):
        return out
    n = mask.size
    for a, b in _runs(~mask, circular):
        length = b - a
        if length > gap:
            continue
        if not circular and (a == 0 or b == n):
            continue
        out[np.arange(a, b) % n] = True
    return out


def _cluster_gap(c1: tuple[int, int], c2: tuple[int, int], n: int, circular: bool) -> int:
    """Samples strictly between two clusters (runs [a, b), b exclusive and possibly > n on a circle)."""
    (a1, b1), (a2, b2) = c1, c2
    if circular:
        return int(min((a1 - b2) % n, (a2 - b1) % n))
    return int(max(a1 - b2, a2 - b1, 0))


def _cdist(a: float, b: float, n: int, circular: bool) -> float:
    d = a - b
    if circular:
        d = (d + n / 2.0) % n - n / 2.0
    return abs(d)


def _signed_rel(d: float, d0: float, n: int, circular: bool) -> float:
    r = d - d0
    if circular:
        r = (r + n / 2.0) % n - n / 2.0
        if r == -n / 2.0:
            r = n / 2.0
    return r


def _db(x: float) -> float | None:
    if x is None or not math.isfinite(x):
        return None
    return 20.0 * math.log10(x) if x > 0.0 else -math.inf


def _edb(x: float) -> float | None:
    if x is None or not math.isfinite(x):
        return None
    return 10.0 * math.log10(x) if x > 0.0 else -math.inf


# ============================================================================ result

@dataclass
class SecondaryPathAnalysis:
    status: str                                   # "assessed" | "not_assessable"
    sample_rate: float
    circular: bool
    period: int | None
    settings: dict[str, Any]
    kernel: dict[str, Any]
    main: dict[str, Any] | None
    arrivals: list[dict[str, Any]]                # every non-main component, classified, with trust
    ringing: dict[str, Any]
    noise: dict[str, Any]
    thresholds: dict[str, Any]
    trust: dict[str, Any]
    reconstruction_artifacts: list[dict[str, Any]]
    declared_paths: list[dict[str, Any]]
    diagnostics: dict[str, Any] = field(default_factory=dict)
    # Preserved arrays (raw measurement, analysed reconstruction, model and residual), on the analysis buffer.
    raw: np.ndarray | None = None
    observed: np.ndarray | None = None
    model: np.ndarray | None = None
    residual: np.ndarray | None = None
    threshold: np.ndarray | None = None
    noise_sigma: np.ndarray | None = None        # sigma(t) used by the noise term (0 where noise-free)
    search: np.ndarray | None = None
    components: list[tuple[float, float]] = field(default_factory=list)   # (amplitude, delay) incl. main first

    def by_class(self, cls: str) -> list[dict[str, Any]]:
        return [a for a in self.arrivals if a["interpretation"]["class"] == cls]

    def detections(self) -> list[dict[str, Any]]:
        """Reported secondary arrivals (class secondary_arrival), trusted or not."""
        return self.by_class(SECONDARY)

    def summary(self) -> dict[str, Any]:
        counts = {c: len(self.by_class(c)) for c in (SECONDARY, RINGING, AMBIGUOUS)}
        counts[ARTIFACT] = len(self.reconstruction_artifacts) + len(self.by_class(ARTIFACT))
        return {"status": self.status, "method_id": {"id": METHOD_ID, "revision": METHOD_REVISION},
                "circular": self.circular, "period": self.period, "settings": self.settings,
                "kernel": self.kernel, "main_arrival": self.main, "class_counts": counts,
                "arrivals": self.arrivals, "ringing": self.ringing, "noise": self.noise,
                "thresholds": self.thresholds, "trust": self.trust,
                "reconstruction_artifacts": self.reconstruction_artifacts,
                "declared_paths": self.declared_paths, "diagnostics": self.diagnostics,
                "residual": self.diagnostics.get("residual_summary")}


# ============================================================================ analysis

def analyse(ir: impulse.ImpulseResponse, est: transfer.TransferEstimate | None = None, *, noise: Any = None,
            declared_paths: Sequence[dict[str, Any]] | None = None, time_variance_detected: bool | None = None,
            false_alarm_probability: float | None = None, kernel_model_margin_db: float | None = None,
            numerical_floor_rel: float | None = None, ringing_regrowth_margin_db: float | None = None,
            ringing_continuation_margin_db: float | None = None, min_arrival_shape_similarity: float | None = None,
            min_quiet_fraction: float | None = None, max_components: int | None = None,
            cluster_gap_samples: int | None = None, max_noise_passes: int | None = None,
            noise_scale_upper_k: float | None = None, kernel_model_term: str | None = None,
            arrival_fit_weighting: str | None = None, paired_response_rule: str | None = None,
            pruned_arrival_reentry: str | None = None, _model_kernel: Kernel | None = None,
            _mismatch_variant: str | None = None) -> SecondaryPathAnalysis:
    """Detect, locate, quantify and classify secondary arrivals in ``ir``. ``noise``: a noise-only capture for a
    direct impulse (deconvolutions take the noise from ``est``). ``declared_paths``: expected parallel paths,
    each {"name": str, "relative_delay_samples": float, "tolerance_samples": float (optional)}.
    ``time_variance_detected``: external evidence (for example a linearity assessment). ``_model_kernel`` exists
    only for mutation tests (an arrival model that differs from the true measurement kernel), and so does
    ``_mismatch_variant`` (one of MISMATCH_VARIANTS: a deliberately wrong model-mismatch term, review document 11
    section 8). ``kernel_model_term``: "fixed_margin" or "measured_mismatch" (default: the configuration's
    method_defaults.secondary_paths.kernel_model_term; "fixed_margin" when the configuration has none)."""
    settings: dict[str, Any] = {}
    pfa = _setting(false_alarm_probability, "false_alarm_probability", settings, _validity)
    km_db = _setting(kernel_model_margin_db, "kernel_model_margin_db", settings, _validity)
    nf_rel = _setting(numerical_floor_rel, "numerical_floor_rel", settings, _validity)
    regrow_db = _setting(ringing_regrowth_margin_db, "ringing_regrowth_margin_db", settings, _validity)
    cont_db = _setting(ringing_continuation_margin_db, "ringing_continuation_margin_db", settings, _validity)
    shape_min = _setting(min_arrival_shape_similarity, "min_arrival_shape_similarity", settings, _validity)
    quiet_frac = _setting(min_quiet_fraction, "min_quiet_fraction", settings, _validity)
    max_comp = int(_setting(max_components, "max_components", settings, _method))
    gap = int(_setting(cluster_gap_samples, "cluster_gap_samples", settings, _method))
    passes = int(_setting(max_noise_passes, "max_noise_passes", settings, _method))
    k_up = _setting(noise_scale_upper_k, "noise_scale_upper_k", settings, _validity)
    if kernel_model_term is None:
        try:
            kernel_model_term = str(_method("kernel_model_term"))
        except MeasurementError:
            kernel_model_term = "fixed_margin"        # configurations before 6.0.0: the rule of revision 1
    if kernel_model_term not in KERNEL_MODEL_TERMS:
        raise MeasurementError(errors.BAD_THRESHOLD, f"kernel_model_term {kernel_model_term!r} is not one of "
                                                     f"{KERNEL_MODEL_TERMS}")
    measured = kernel_model_term == "measured_mismatch"
    if arrival_fit_weighting is None:
        try:
            arrival_fit_weighting = str(_method("arrival_fit_weighting"))
        except MeasurementError:
            arrival_fit_weighting = "uniform"         # configurations before 7.0.0: the fit of revisions 1 and 2
    if arrival_fit_weighting not in ARRIVAL_FIT_WEIGHTINGS:
        raise MeasurementError(errors.BAD_THRESHOLD, f"arrival_fit_weighting {arrival_fit_weighting!r} is not one of "
                                                     f"{ARRIVAL_FIT_WEIGHTINGS}")
    if arrival_fit_weighting != "uniform":
        settings["arrival_fit_weighting"] = arrival_fit_weighting
    if paired_response_rule is None:
        try:
            paired_response_rule = str(_method("paired_response_rule"))
        except MeasurementError:
            paired_response_rule = "reported_pairs"   # configurations before 7.0.0: the rule of revision 2
    if paired_response_rule not in PAIRED_RESPONSE_RULES:
        raise MeasurementError(errors.BAD_THRESHOLD, f"paired_response_rule {paired_response_rule!r} is not one of "
                                                     f"{PAIRED_RESPONSE_RULES}")
    if paired_response_rule != "reported_pairs":
        settings["paired_response_rule"] = paired_response_rule
    if pruned_arrival_reentry is None:
        try:
            pruned_arrival_reentry = str(_method("pruned_arrival_reentry"))
        except MeasurementError:
            pruned_arrival_reentry = "allowed"        # configurations before 7.0.0: the search of revisions 1 and 2
    if pruned_arrival_reentry not in PRUNED_ARRIVAL_REENTRY:
        raise MeasurementError(errors.BAD_THRESHOLD, f"pruned_arrival_reentry {pruned_arrival_reentry!r} is not one "
                                                     f"of {PRUNED_ARRIVAL_REENTRY}")
    if pruned_arrival_reentry != "allowed":
        settings["pruned_arrival_reentry"] = pruned_arrival_reentry
    if measured:
        settings["kernel_model_term"] = kernel_model_term
    if _mismatch_variant is not None and (_mismatch_variant not in MISMATCH_VARIANTS or not measured):
        raise MeasurementError(errors.BAD_ARGUMENT, f"mismatch variant {_mismatch_variant!r}: one of "
                                                    f"{MISMATCH_VARIANTS}, with the measured mismatch term only")
    trust_db = float(config.active().validity("transfer", "min_snr_db"))
    settings["trust_margin_db (transfer.min_snr_db)"] = trust_db
    if not 0.0 < pfa < 0.5 or km_db > 0.0 or nf_rel <= 0.0 or regrow_db < 0.0 or cont_db < 0.0 \
            or not 0.0 < shape_min <= 1.0 or not 0.0 < quiet_frac < 0.5 or max_comp < 1 or gap < 0 or passes < 1 \
            or k_up < 0.0:
        raise MeasurementError(errors.BAD_THRESHOLD, "secondary-path settings out of range: "
                                                     + ", ".join(f"{k}={v}" for k, v in settings.items()))

    kern, h, search = kernel_for(ir, est)
    fit_info: dict[str, Any] | None = None
    fit_wvec: np.ndarray | None = None
    if arrival_fit_weighting == "noise_weighted":
        # The matching pursuit, its thresholds and the measured mismatch work on the reconstruction with the uniform
        # fit; once the set of arrivals has converged, all their parameters are re-estimated jointly by the
        # noise-weighted fit (final refinement). A weighted fit inside the pursuit leaves a larger time-domain
        # residual next to an arrival than the uniform fit, which the pursuit then models and prunes again in a
        # loop (development finding: a dispersive echo at 5 kHz reached the iteration limit, 0.2 s -> 23 s).
        q, fit_info = _fit_weights(ir, est, kern, noise)
        if q is not None:
            fit_wvec = kern.weights * q
            fit_info["stage"] = ("final joint re-estimation of the converged arrivals: the reported amplitudes and "
                                 "delays (main arrival and modelled arrivals); detection, thresholds and "
                                 "classification use the uniform fit")
    mk = _model_kernel or kern
    n = kern.n
    circ = bool(ir.circular)
    fs = float(ir.sample_rate)
    P = n if circ else None
    base = dict(sample_rate=fs, circular=circ, period=P, settings=settings, kernel=kern.summary(),
                raw=ir.raw.copy(), observed=h.copy(), search=search)
    if not np.any(np.isfinite(h[search]) & (h[search] != 0.0)) or kern.active.size == 0:
        why = ("no non-zero sample: the impulse response has no arrival (absent peak, LAB-M2-013); nothing is "
               "assessed and no arrival is reported" if kern.active.size else "no valid frequency bin")
        return SecondaryPathAnalysis("not_assessable", main=None, arrivals=[], ringing={}, noise={},
                                     thresholds={}, trust={"trusted": False, "reasons": [why]},
                                     reconstruction_artifacts=[], declared_paths=[], diagnostics={"reason": why},
                                     model=np.zeros(n), residual=h.copy(), **base)

    H = np.fft.rfft(h)
    v1 = noise_profile(ir, est, kern, search)
    vmax = float(np.max(v1[search])) if np.any(search) else 0.0
    rho = np.where(search, v1 / vmax, 0.0) if vmax > 0.0 else np.where(search, 1.0, 0.0)
    sref_rec = _reference_sigma(ir, est, kern, noise, search, k_up)
    sref, sref_info = (sref_rec if sref_rec is not None else (None, None))
    m_search = int(np.count_nonzero(search & (rho > 0.0))) or int(np.count_nonzero(search))
    z = NormalDist().inv_cdf(1.0 - pfa / (2.0 * m_search))
    km = 10.0 ** (km_db / 20.0)
    sq = np.sqrt(rho)
    use = search & (rho > 1e-6)
    hw = mk.main_lobe_halfwidth
    hl = mk.resolution_halfwidth
    kabs = np.abs(mk.time)
    kdil = np.maximum(np.maximum(kabs, np.roll(kabs, 1)), np.roll(kabs, -1))    # true-kernel envelope (+/- 1)
    idx_search = np.flatnonzero(search)
    n_pk = int(idx_search[np.argmax(np.abs(h[idx_search]))])
    a_main0, d_main0 = mk.select(H, h, n_pk)

    def S(d: float) -> np.ndarray:
        return mk.spectrum(d)

    def comp_term(cs: list[list[float]]) -> np.ndarray:
        """sum_i |a_i| E_i(t - d_i): model accuracy of the modelled arrivals. E_i is the shift envelope of kappa for a
        fractional arrival (its delay is estimated) and the dilated kernel envelope for an arrival placed on the
        sample grid (its delay is exact)."""
        frac = [(a, d) for a, d in cs if not isinstance(d, int)]
        ints = [(a, d) for a, d in cs if isinstance(d, int)]
        out = np.zeros(n)
        for group, envl in ((frac, mk.envelope), (ints, kdil)):
            if not group:
                continue
            if len(group) <= 8:
                for a, d in group:
                    out += abs(a) * np.roll(envl, int(round(d)) % n)
            else:
                train = np.zeros(n)
                for a, d in group:
                    train[int(round(d)) % n] += abs(a)
                out += np.maximum(np.fft.irfft(np.fft.rfft(train) * np.fft.rfft(envl), n), 0.0)
        return out

    def dense_term(r: np.ndarray, mask: np.ndarray) -> np.ndarray:
        """Leakage bound of unmodelled (dense) content: sum_s |r(s)| |kappa|(t - s) over the dense regions."""
        if not np.any(mask):
            return np.zeros(n)
        return np.maximum(np.fft.irfft(np.fft.rfft(np.where(mask, np.abs(r), 0.0)) * np.fft.rfft(kdil), n), 0.0)

    mw = (hl if hl > 0 else 0) + _MISMATCH_GUARD          # half-width of the local mismatch window
    variant = _mismatch_variant
    env_k = [mk.derivative_envelope(k) for k in range(_MISMATCH_ORDERS)] if measured else []
    if variant == "sidelobes_as_arrivals":
        lobe = np.zeros(n, dtype=bool)
        lobe[np.arange(-hw - 1, hw + 2) % n] = True
        env_k = [np.where(lobe, e, 0.0) for e in env_k]
    mm_scale = {"underestimate": 0.1, "overestimate": 10.0}.get(variant or "", 1.0)
    basis_cache: dict[tuple[float, int], tuple[np.ndarray, np.ndarray | None]] = {}
    own_lobe = np.arange(-hw, hw + 1)

    def mismatch_one(i: int, cs: list[list[float]], r: np.ndarray, sig: np.ndarray,
                     report: bool = False) -> tuple[np.ndarray, dict]:
        """Measured model-mismatch envelope of modelled arrival i (configuration 6.0.0, F-M2.2-5). The local data of
        arrival i alone, e = r + the weaker modelled arrivals within +/- mw samples (they may be its model error), is
        fitted on t in [d_i - mw, d_i + mw] (every sample of the analysed buffer: the window models arrival i, it does
        not search) by sum_k c_k D_k, D_k the k-th derivative of kappa_d in d (k = 0..3). For an exact arrival e is
        noise and every c_k is zero in expectation: c_0 and c_1 are amplitude and delay errors (zero after the
        least-squares fit of an isolated arrival), c_2 and c_3 the second and third moments of a short dispersion of
        the path. se_k = sigma_W sqrt([(B^T B)^-1]_kk), sigma_W the largest sigma(t) in the window. A coefficient is a
        measured mismatch when |c_k| > z se_k (the detection level of the analysis); it is then raised to its upper
        confidence bound u_k = |c_k| + z se_k, otherwise u_k = 0, and the leakage of the mismatch is
        sum_k u_k Env_k(t - d_i), Env_k the shift envelope of D_k. A mismatch below the detection level is not
        bounded by the term; its largest possible leakage, sum_k z se_k Env_k, is reported (undetected bound).
        The derivative expansion holds for a short dispersion only. Its validity is tested: when the residual of
        the four-term fit, q, exceeds the noise (sum q^2 > sigma_W^2 (m + z sqrt(2 m)), m = window samples - 4), the
        mismatch is not small and the term is instead the leakage bound used for dense regions, applied to the local
        mismatch e - c_0 kappa_d - c_1 D_1 on the window: sum_s |.|(s) |kappa|(t - s)."""
        a, d = cs[i]
        c = int(round(d))
        t = np.arange(c - mw, c + mw + 1)
        tm = t % n
        e = r[tm].copy()
        if variant == "suppress_genuine":         # mutation: the arrival's whole kernel envelope is "model error"
            return np.abs(a) * np.roll(env_k[0], c % n), {"delay": float(d), "amplitude": float(a),
                                                           "variant": "suppress_genuine"}
        reach = mw
        for j, (aj, dj) in enumerate(cs):
            if j != i and abs(aj) <= abs(a) and _cdist(dj, d, n, circ) <= reach:
                e += aj * mk.local(dj, t)
        key = (float(d), c)
        cached = basis_cache.get(key)
        if cached is None:        # the basis depends on the delay only (performance: identical values, review s.12)
            B = np.stack([np.fft.irfft(mk.derivative(float(d), k), n)[tm] for k in range(_MISMATCH_ORDERS)],
                         axis=1)
            try:
                G = np.linalg.pinv(B.T @ B)
            except np.linalg.LinAlgError:
                G = None
            cached = (B, G)
            if len(basis_cache) < 8192:
                basis_cache[key] = cached
        B, G = cached
        if G is None:
            return np.zeros(n), {"samples": int(t.size), "fit": "failed"}
        try:
            coef = np.linalg.lstsq(B, e, rcond=None)[0]
        except np.linalg.LinAlgError:
            return np.zeros(n), {"samples": int(t.size), "fit": "failed"}
        sw = float(np.max(sig[tm])) if np.ndim(sig) else float(sig)
        se = sw * np.sqrt(np.maximum(np.diag(G), 0.0))
        detected = np.abs(coef) > z * se
        u = np.where(detected, np.abs(coef) + z * se, 0.0)
        q = e - B @ coef
        dof = max(t.size - _MISMATCH_ORDERS, 1)
        taylor_valid = float(q @ q) <= sw * sw * (dof + z * math.sqrt(2.0 * dof))
        if variant == "ignore_amplitude":
            u[0] = 0.0
        if variant == "ignore_delay":
            u[1] = 0.0
        out = np.zeros(n)
        if taylor_valid or variant in ("ignore_amplitude", "ignore_delay"):
            for k in range(_MISMATCH_ORDERS):
                if u[k] > 0.0:
                    out += u[k] * np.roll(env_k[k], c % n)
        else:
            mloc = np.zeros(n)
            mloc[tm] = np.abs(e - B[:, :2] @ coef[:2])
            kd = kdil if variant != "sidelobes_as_arrivals" else np.where(np.abs(np.fft.fftfreq(n) * n) <= hw + 1,
                                                                            kdil, 0.0)
            out = np.maximum(np.fft.irfft(np.fft.rfft(mloc) * np.fft.rfft(kd), n), 0.0)
        if not report:                         # performance: the reported diagnostics only at the end
            return mm_scale * out, {}
        und = sum(z * se[k] * np.roll(env_k[k], c % n) for k in range(_MISMATCH_ORDERS))
        far = np.ones(n, dtype=bool)
        far[(c + own_lobe) % n] = False
        far &= search & (sig > 0.0) if np.ndim(sig) else search
        sig_far = sig if np.ndim(sig) else np.full(n, float(sig))
        und_rel = float(np.max(und[far] / (z * sig_far[far]))) if np.any(far) and float(sw) > 0.0 else None
        return mm_scale * out, {"delay": float(d), "amplitude": float(a), "coefficients": coef.tolist(),
                                "standard_errors": se.tolist(), "detected": detected.tolist(),
                                "upper_bounds": u.tolist(), "sigma_window": sw, "samples": int(t.size),
                                "undetected_bound_max_rel_noise_threshold": und_rel,
                                "derivative_model_valid": bool(taylor_valid),
                                "fit_residual_rel_noise": float(q @ q) / (sw * sw * dof) if sw > 0.0 else None}

    def model_terms(cs: list[list[float]], r: np.ndarray, sig: np.ndarray) -> list[np.ndarray]:
        """Per-arrival model-accuracy terms (measured mismatch); all zero for the 'disable' mutation."""
        if variant == "disable":
            return [np.zeros(n) for _ in cs]
        return [mismatch_one(i, cs, r, sig)[0] for i in range(len(cs))]

    def threshold_term(cs: list[list[float]], terms: list[np.ndarray]) -> np.ndarray:
        """Threshold contribution of the measured terms: each arrival's term outside its own main lobe. Inside it no
        further arrival can be resolved, and the arrival itself is tested against the other arrivals' terms only (its
        own noise-limited bound z se_k would otherwise mask a weak arrival); sub-components inside the lobe are
        handled by the pruning rule, which uses the full terms."""
        out = np.zeros(n)
        for (_a, d), m in zip(cs, terms):
            m = m.copy()
            m[(int(round(d)) + own_lobe) % n] = 0.0
            out += m
        return out

    def layout(r: np.ndarray, anchors: list[float], floor: np.ndarray) -> dict[str, Any]:
        """Occupancy: residual above the noise/numerical floor plus the main lobes at the anchors (arrivals, dense
        regions), joined across gaps of at most ``gap``; its clusters and the cluster of each anchor."""
        occ = search & (np.abs(r) > floor)        # ``floor`` here: noise/numerical floor and model-accuracy term
        for d in anchors:
            c = int(round(d))
            occ[np.arange(c - hw, c + hw + 1) % n] = True
        occ = _bridge(occ & search, gap, circ) & search
        occ = _bridge_oscillation(occ, h, gap, circ) & search
        runs = _runs(occ, circ)
        lab = np.full(n, -1)
        for ci, (a_, b_) in enumerate(runs):
            lab[np.arange(a_, b_) % n] = ci
        cl: list[int | None] = []
        reach = hw + gap + 1
        offsets = sorted(range(-reach, reach + 1), key=lambda o: (abs(o), o))
        for d in anchors:
            c = int(round(d)) % n
            li = int(lab[c])
            if li < 0:
                # The anchor lies outside the searched region (the main arrival of a band-limited deconvolution can be
                # placed just before t = 0, in the unsearched acausal part): its cluster is the searched cluster its
                # main lobe reaches (calibration finding F-M2.2-2: the main-path response was otherwise taken for an
                # isolated cluster and its strongest member reported as a secondary arrival).
                li = next((int(lab[(c + o) % n]) for o in offsets if lab[(c + o) % n] >= 0), -1)
            cl.append(li if li >= 0 else None)
        return {"occ": occ, "runs": runs, "label": lab, "anchor_cluster": cl}

    def refine(cs: list[list[float]], R: np.ndarray, which: list[int], iters: int,
               wvec: np.ndarray | None = None) -> np.ndarray:
        """Joint least-squares refinement of the listed arrivals (damped Gauss-Newton on amplitudes and fractional
        delays; integer-placed arrivals keep their delay). R is the residual spectrum; the error is
        sum_k w_k |R_k|^2 / N (Parseval). Converges when no delay moves by more than 1e-13 samples."""
        if not which:
            return R
        wt = (mk.fit_w if wvec is None else wvec) / n
        cache: dict[tuple[type, float], np.ndarray] = {}

        def Sc(d: float) -> np.ndarray:
            """S(d), reused within this refinement (performance: the spectra of an accepted step are those of the
            next Jacobian; identical values)."""
            key = (type(d), d)
            v = cache.get(key)
            if v is None:
                v = S(d)
                if len(cache) < 512:
                    cache[key] = v
            return v

        def contrib(params: list[list[float]]) -> np.ndarray:
            out = np.zeros_like(R)
            for a, d in params:
                out = out + a * Sc(d)
            return out

        cur = [list(cs[j]) for j in which]
        base = R + contrib(cur)                         # residual without the group
        err = float(np.sum(wt * np.abs(R) ** 2))
        for _it in range(iters):
            cols = []
            kinds = []
            for gi, (a, d) in enumerate(cur):
                Sd = Sc(d)
                cols.append(Sd)
                kinds.append((gi, 0))
                if not isinstance(d, int):
                    dS = -1j * mk.omega * Sd
                    if n % 2 == 0:
                        dS[-1] = -math.pi * mk.K[-1] * math.sin(math.pi * d)
                    cols.append(a * dS)
                    kinds.append((gi, 1))
            Jm = np.array(cols)
            Jw = Jm.conj() * wt
            A = np.real(Jw @ Jm.T)
            b = np.real(Jw @ R)
            try:
                delta = np.linalg.lstsq(A, b, rcond=None)[0]
            except np.linalg.LinAlgError:
                break
            step = 1.0
            accepted = False
            for _half in range(12):
                new = [list(c) for c in cur]
                for (gi, kind), dv in zip(kinds, delta):
                    if kind == 0:
                        new[gi][0] = float(new[gi][0] + step * dv)
                    else:
                        new[gi][1] = float(new[gi][1] + max(-0.5, min(0.5, step * dv)))
                Rn = base - contrib(new)
                en = float(np.sum(wt * np.abs(Rn) ** 2))
                if en <= err * (1.0 + 1e-12) + 1e-300:
                    accepted = True
                    break
                step *= 0.5
            if not accepted:
                break
            dmax = max((abs(new[gi][1] - cur[gi][1]) for gi, kind in kinds if kind == 1), default=0.0)
            amax = max(abs(new[gi][0] - cur[gi][0]) for gi in range(len(cur)))
            cur, R, err = new, Rn, en
            if dmax <= 1e-13 and amax <= 1e-15 * max(abs(c[0]) for c in cur):
                break
        for gi, j in enumerate(which):
            cs[j] = cur[gi]
        return R

    def background(r: np.ndarray, sig: np.ndarray, floor: np.ndarray, anchor: float) -> np.ndarray:
        """Threshold inside the main path's support: z sqrt(sigma^2 + b^2), b^2 = max(0, local mean square of the
        residual - sigma^2) over +/- _BG_WINDOW samples outside a +/- (main-lobe + 2) guard (a CFAR-style background).
        The support is the region around the main arrival where b exceeds the noise/numerical floor's rms: there
        the main path's own sub-threshold ringing adds to the noise. Zero elsewhere (there the leakage term applies)."""
        sup, b2 = support(r, sig, floor, anchor)
        return np.where(sup & search, z * np.sqrt(sig * sig + b2), 0.0)

    def support(r: np.ndarray, sig: np.ndarray, floor: np.ndarray, anchor: float) -> tuple[np.ndarray, np.ndarray]:
        """(main path's support, b^2): the region around the main arrival where the residual's local mean square over
        +/- _BG_WINDOW samples (outside a +/- (hw + 2) guard, searched samples only) exceeds the noise/numerical
        floor's power, dilated by the window."""
        g = hw + 2
        w = max(_BG_WINDOW, 2 * g)
        r2 = np.where(search, r * r, 0.0)
        m1 = search.astype(np.float64)

        def wsum(v: np.ndarray) -> np.ndarray:
            ext = np.concatenate([v[-w:], v, v[:w]]) if circ else np.concatenate([np.zeros(w), v, np.zeros(w)])
            c = np.concatenate([[0.0], np.cumsum(ext)])
            idx = np.arange(n) + w
            return (c[idx + w + 1] - c[idx - w]) - (c[idx + g + 1] - c[idx - g])
        cnt = wsum(m1)
        ms = np.where(cnt > 0.0, wsum(r2) / np.maximum(cnt, 1.0), 0.0)       # mean over searched samples only
        base = np.maximum(sig, floor / max(z, 1.0))
        b2 = np.maximum(ms - sig * sig, 0.0)
        hot = search & (b2 > base * base)
        sup = np.zeros(n, dtype=bool)
        if not np.any(hot):
            return sup, b2
        ka = int(round(anchor)) % n
        for a_, b_ in _runs(_dilate(hot, w, circ), circ):
            ix = np.arange(a_, b_) % n
            if ka in set(ix.tolist()):
                sup[ix] = True
        return sup, b2

    def leak_term(r: np.ndarray, sig: np.ndarray, floor: np.ndarray, anchor: float) -> np.ndarray:
        """Outside the main path's support: leakage of the residual left inside it (below its elevated threshold, or
        unmodelled at the component limit) through the kernel, sum_s |r(s)| |kappa|(t - s), plus z sigma(t)
        (calibration finding F-M2.2-4: the band-edge sidelobe tail of such residual, ~4600 samples from a dispersive
        main path, was reported as 42 secondary arrivals). Zero inside the support, where the background applies."""
        sup, _b2 = support(r, sig, floor, anchor)
        if not np.any(sup):
            return np.zeros(n)
        return np.where(search & ~sup, dense_term(r, sup & search) + z * sig, 0.0)

    def run(s: float | np.ndarray) -> dict[str, Any]:
        """Matching pursuit. ``cs`` are the modelled arrivals (cs[0] the main arrival while it is modelled); a cluster
        that needs more than _CLUSTER_COMPONENTS further arrivals is dense: its arrivals are returned to the data,
        it is no longer searched, and its leakage is bounded by the true kernel envelope."""
        cs: list[list[float]] = [[a_main0, d_main0]]
        main_modelled = True
        R = H - a_main0 * S(d_main0)
        sig = s if isinstance(s, np.ndarray) else s * sq
        num = nf_rel * abs(a_main0) * mk.peak
        floor = np.maximum(z * sig, num)
        dense_anchors: list[float] = []
        main_anchor = d_main0
        limited = False
        limit_kind: str | None = None
        settled = False
        reach = 2 * hw + 3
        reentry_lobe = max(1, hl) if pruned_arrival_reentry == "excluded_on_repeat" else 0
        pruned_positions: list[int] = []
        cycle_exclusions = 0
        ring_cache: dict[str, Any] = {}
        exhausted: set[int] = set()
        iterations = 0
        while True:
            r = np.fft.irfft(R, n)
            # prune modelled arrivals that no longer stand above the floor and the others' model terms
            start = 1 if main_modelled else 0
            pruned = False
            if len(cs) > start:
                if measured:
                    terms = model_terms(cs, r, sig)
                    total = np.sum(terms, axis=0)
                else:
                    total = comp_term(cs)
                drop = []
                for j in range(start, len(cs)):
                    a, d = cs[j]
                    k_ = int(round(d)) % n
                    if measured:
                        lim = max(float(floor[k_]), float(total[k_]) - float(terms[j][k_]))
                    else:
                        own = abs(a) * float((mk.envelope if not isinstance(d, int) else kdil)[0])
                        lim = max(float(floor[k_]), km * max(float(total[k_]) - own, 0.0))
                    if abs(a) * mk.peak <= lim:
                        drop.append(j)
                for j in reversed(drop):
                    R = R + cs[j][0] * S(cs[j][1])
                    exhausted.add(int(round(cs[j][1])) % n)
                    if reentry_lobe:
                        c0 = int(round(cs[j][1]))
                        if any(_cdist(float(c0), float(p_), n, circ) <= reentry_lobe for p_ in pruned_positions):
                            exhausted.update((c0 + o) % n for o in range(-reentry_lobe, reentry_lobe + 1))
                            cycle_exclusions += 1
                        pruned_positions.append(c0)
                    del cs[j]
                if drop:
                    pruned = True
                    r = np.fft.irfft(R, n)
            tk_run = threshold_term(cs, model_terms(cs, r, sig)) if measured else km * comp_term(cs)
            occ_thr = np.maximum(floor, tk_run)
            anchors = [main_anchor] + [d for _a, d in (cs[1:] if main_modelled else cs)] + dense_anchors
            lay = layout(r, anchors, occ_thr)
            cl = lay["anchor_cluster"]
            mc = cl[0]
            own = cs[1:] if main_modelled else cs
            ocl = cl[1:1 + len(own)]
            counts: dict[int, int] = {}
            for c in ocl:
                if c is not None:
                    counts[c] = counts.get(c, 0) + 1
            newly = [c for c, m in counts.items() if m >= _CLUSTER_COMPONENTS]
            if newly:
                keep = []
                for (a, d), c in zip(own, ocl):
                    if c in newly:
                        R = R + a * S(d)
                        dense_anchors.append(d)
                    else:
                        keep.append([a, d])
                if main_modelled and mc in newly:
                    R = R + cs[0][0] * S(cs[0][1])
                    main_modelled = False
                cs = ([cs[0]] + keep) if main_modelled else keep
                settled = False
                continue
            dense_lab = {cl[i] for i in range(1 + len(own), len(cl)) if cl[i] is not None}
            if not main_modelled and mc is not None:
                dense_lab.add(mc)
            dmask = np.isin(lay["label"], list(dense_lab)) if dense_lab else np.zeros(n, dtype=bool)
            theta = np.maximum(np.maximum(floor, tk_run), dense_term(r, dmask))
            theta = np.maximum(theta, background(r, sig, floor, main_anchor))
            theta = np.maximum(theta, leak_term(r, sig, floor, main_anchor))
            if not main_modelled and mc is not None:
                key = tuple(lay["runs"][mc])
                if ring_cache.get("key") != key:
                    ring_cache["key"] = key
                    ring_cache["env"] = _decay_envelope(r, floor, lay["label"] == mc, float(round(main_anchor)),
                                                        a_main0, n, circ, hw, 10.0 ** (regrow_db / 20.0))
                theta = np.maximum(theta, ring_cache["env"] + z * sig)     # ringing envelope plus noise threshold
            # matching pursuit: the largest residual magnitude among the samples above the threshold
            cand = np.where(search & ~dmask & (np.abs(r) > theta), np.abs(r), 0.0)
            if exhausted:
                cand[list(exhausted)] = 0.0
            # A candidate whose fitted arrival is below the floor changes nothing but the exhausted set. When this pass
            # pruned nothing, the next pass would recompute identical arrays (residual, model terms, layout,
            # threshold), so the next candidate is taken from the same array (performance, review document 12
            # section 9: identical results, the same iteration count; when this pass pruned, the next pass may prune
            # again, so it is recomputed as before).
            outcome = None
            while outcome is None:
                k = int(np.argmax(cand))
                if cand[k] <= 0.0:
                    outcome = "none"
                    break
                settled = False
                iterations += 1
                if len(cs) + (0 if main_modelled else 1) >= max_comp or iterations > 4 * max_comp:
                    limited = True
                    limit_kind = "components" if len(cs) + (0 if main_modelled else 1) >= max_comp else "iterations"
                    outcome = "limit"
                    break
                a, d = mk.select(R, r, k)
                if abs(a) * mk.peak <= float(floor[k]):
                    exhausted.add(k)      # the residual there is not an arrival of the kernel's shape above the floor
                    if pruned:
                        outcome = "recompute"
                    else:
                        cand[k] = 0.0
                    continue
                outcome = "add"
            if outcome == "none":
                if settled or len(cs) <= 1:
                    break
                R = refine(cs, R, list(range(len(cs))), _REFINE_ITERS)
                if main_modelled:
                    main_anchor = cs[0][1]
                settled = True
                continue
            if outcome == "limit":
                break
            if outcome == "recompute":
                continue
            cs.append([a, d])
            R = R - a * S(d)
            which = (list(range(len(cs))) if len(cs) <= _GLOBAL_REFINE_MAX else
                     sorted(({0} if main_modelled else set()) |
                            {j for j in range(len(cs)) if _cdist(cs[j][1], d, n, circ) <= reach}))
            R = refine(cs, R, which, 8)
            if main_modelled:
                main_anchor = cs[0][1]
        fit_est: list[list[float]] | None = None
        if fit_wvec is not None and cs:
            # Noise-weighted re-estimation of the converged arrivals, on a copy: the reported amplitudes and delays
            # come from it; detection, thresholds and classification stay on the uniform fit, whose residual is the
            # one the thresholds (background, leakage, model terms) are defined for. Development finding (cycle 3,
            # ringing fixtures): classifying on the weighted fit's residual raised the main-path background term
            # and turned 5 of 12 genuine echoes 40 samples beyond an all-pass response into ambiguous.
            fit_est = [list(c) for c in cs]
            refine(fit_est, R, list(range(len(fit_est))), _REFINE_ITERS, wvec=fit_wvec)
        r = np.fft.irfft(R, n)
        if main_modelled:
            a0, d0 = cs[0]
            others = cs[1:]
        else:
            others = cs
            Rm = H.copy()
            for a, d in others:
                Rm = Rm - a * S(d)
            a0, d0 = mk.select(Rm, np.fft.irfft(Rm, n), int(round(main_anchor)))
        anchors = [d0] + [d for _a, d in others] + dense_anchors
        modelled_ = ([[a0, d0]] if main_modelled else []) + [list(c) for c in others]
        tk_fin = (threshold_term(modelled_, model_terms(modelled_, r, sig)) if measured else
                  km * comp_term(modelled_))
        lay = layout(r, anchors, np.maximum(floor, tk_fin))
        cl = lay["anchor_cluster"]
        dense_lab = {cl[i] for i in range(1 + len(others), len(cl)) if cl[i] is not None}
        if not main_modelled and cl[0] is not None:
            dense_lab.add(cl[0])
        dmask = np.isin(lay["label"], list(dense_lab)) if dense_lab else np.zeros(n, dtype=bool)
        modelled = ([[a0, d0]] if main_modelled else []) + [list(c) for c in others]
        tk = threshold_term(modelled, model_terms(modelled, r, sig)) if measured else km * comp_term(modelled)
        mm_info = ([mismatch_one(i, modelled, r, sig, report=True)[1] for i in range(len(modelled))]
                   if measured and variant != "disable" else None)
        td = dense_term(r, dmask)
        tb = background(r, sig, floor, d0)
        theta = np.maximum(np.maximum(np.maximum(floor, tk), td), tb)
        tl = leak_term(r, sig, floor, d0)
        theta = np.maximum(theta, tl)
        return {"main": (a0, d0), "main_modelled": main_modelled, "others": [list(c) for c in others],
                "R": R, "r": r, "theta": theta, "thr_noise": z * sig, "thr_num": num, "thr_kernel": tk,
                "thr_dense": td, "thr_background": tb, "thr_leak": tl, "floor": floor, "limited": limited,
                "limit_kind": limit_kind, "iterations": iterations,
                "cycle_exclusions": cycle_exclusions, "fit_estimates": fit_est, "sigma": sig, "layout": lay,
                "dense_clusters": sorted(dense_lab), "dense_mask": dmask,
                "mismatch": mm_info}

    def mad_scale(resid: np.ndarray, occ: np.ndarray) -> float | None:
        ns = use & ~_dilate(occ, hw + gap, circ)
        if np.count_nonzero(ns) < _MIN_NOISE_SAMPLES:
            return None
        u = resid[ns] / sq[ns]
        est_ = float(_MAD_TO_SIGMA * np.median(np.abs(u - np.median(u))))
        # upper confidence bound: the MAD scale of N_eff Gaussian samples has a standard error of about 1.17/sqrt(N_eff)
        return est_ * (1.0 + k_up * _MAD_SE / math.sqrt(_effective_samples(u)))

    # Noise scale: from the reference, or a robust estimate of the residual iterated outside the explained regions
    # (first pass: residual after the main arrival alone, its main lobe excluded).
    if sref is not None:
        s_noise: float | None = float(np.max(sref[search])) if np.any(search) else 0.0
        noise_method = ("noise reference: smoothed power spectrum propagated through the reconstruction (band-resolved "
                        "time profile)" if ir.method != "direct-impulse" else "noise reference: RMS of the noise capture")
        res = run(sref)
        passes_done = 1
    else:
        noise_method = "robust residual (MAD), iterated outside the explained regions"
        occ0 = np.zeros(n, dtype=bool)
        occ0[np.arange(int(round(d_main0)) - hw, int(round(d_main0)) + hw + 1) % n] = True
        s_noise = mad_scale(np.fft.irfft(H - a_main0 * S(d_main0), n), occ0)
        res = run(s_noise or 0.0)
        passes_done = 1
        num_floor = nf_rel * abs(a_main0) * mk.peak
        smax = float(np.max(sq[use])) if np.any(use) else 0.0
        while s_noise is not None and passes_done < passes:
            s_new = mad_scale(res["r"], res["layout"]["occ"])
            if s_new is None or abs(s_new - s_noise) <= 0.01 * s_noise:
                break
            if z * max(s_new, s_noise) * smax <= num_floor:      # both below the numerical floor: no change
                s_noise = s_new
                break
            s_noise = s_new
            res = run(s_noise)
            passes_done += 1

    a0, d0 = res["main"]
    main_modelled = res["main_modelled"]
    others = res["others"]
    r, theta, floor, lay = res["r"], res["theta"], res["floor"], res["layout"]
    occ, clusters = lay["occ"], lay["runs"]
    cl = lay["anchor_cluster"]
    main_ci = cl[0]
    oth_cl = cl[1:1 + len(others)]
    dense = set(res["dense_clusters"])
    model = h - r

    def arrival(a: float, d: float) -> np.ndarray:
        return a * np.fft.irfft(S(d), n)

    def region(ci: int) -> np.ndarray:
        a_, b_ = clusters[ci]
        return np.arange(a_, b_) % n

    def cluster_signal(ci: int) -> np.ndarray:
        """Reconstruction-domain content of a cluster: residual plus its modelled arrivals (main included)."""
        t = region(ci)
        x = r[t].copy()
        if main_modelled and ci == main_ci:
            x += arrival(a0, d0)[t]
        for (a, d), c in zip(others, oth_cl):
            if c == ci:
                x += arrival(a, d)[t]
        return x

    if main_modelled:
        main_energy = a0 * a0 * mk.energy(d0)
    else:
        t = region(main_ci)
        tp = int(round(d0))
        lobe = np.abs(_rel_times(t, float(tp), n, circ)) <= hw
        main_energy = float(np.dot(r[t][lobe], r[t][lobe])) or a0 * a0 * mk.energy(d0)

    noise_info = {"method": noise_method, "sigma_scale": s_noise, "estimable": s_noise is not None,
                  "reference_estimate": sref_info,
                  "z": z, "searched_samples": m_search, "false_alarm_probability": pfa,
                  "threshold_rule": "z sigma(t), z = Phi^-1(1 - P_FA / (2 M)) (union bound over the M searched "
                                    "samples; Gaussian marginals)",
                  "variance_profile": ("constant" if ir.method == "direct-impulse" or circ else
                                       "white capture noise through the reconstruction filter (aperiodic)"),
                  "passes": passes_done}
    if s_noise is not None and np.any(search):
        smax = float(np.max(res["sigma"][search]))
        noise_info.update({"sigma_max": smax, "sigma_max_db_re_main": _db(smax / abs(a0)),
                           "threshold_max_db_re_main": _db(z * smax / abs(a0))})
    sub = search & ~occ
    if np.any(sub):
        k = int(np.flatnonzero(sub)[np.argmax((np.abs(r) / theta)[sub])])
        noise_info["largest_sub_threshold_residual"] = {
            "time_samples": k, "level_db_re_main": _db(abs(r[k]) / abs(a0)),
            "margin_to_threshold_db": _db(abs(r[k]) / theta[k]), "class": NOISE,
            "note": "below the detection threshold: not distinguishable from noise or model error"}

    # ------------------------------------------------------------------ main-path response
    ringing, flags, extra = _ringing(main_modelled, others, oth_cl, main_ci, clusters, r, floor, cluster_signal,
                                     arrival, a0, d0, main_energy, hw, n, circ, fs, regrow_db, mk)
    ringing["main_path_model"] = (
        "sparse: the main-path response is explained by the main arrival and at most "
        f"{_CLUSTER_COMPONENTS - 1} further arrivals, estimated jointly" if main_modelled else
        "dense: more than a few arrivals would be needed; the main arrival is the best single arrival of the "
        "main-path response (reported, not subtracted) and pre/post-ringing is measured on the response itself "
        "around its peak (it includes the measurement kernel's own ringing)")

    # ------------------------------------------------------------------ trust (global)
    trust_reasons: list[str] = []
    assumptions: list[str] = []
    tv = _time_variance(ir, est, time_variance_detected)
    if tv["status"] == "violated":
        trust_reasons.append("time variance detected: " + tv["evidence"])
    elif tv["status"] == "not_assessed":
        assumptions.append("time invariance assumed: " + tv["evidence"])
    if est is not None and est.diagnostics.get("tail", {}).get("truncated"):
        trust_reasons.append("capture truncated: response energy near the end of the capture")
    aliasing = None
    if circ:
        quiet = _runs(~occ, True)
        longest = max((b_ - a_ for a_, b_ in quiet), default=0)
        aliasing = {"longest_quiet_interval_samples": int(longest),
                    "required_samples": int(math.ceil(quiet_frac * n)), "suspected": bool(longest < quiet_frac * n),
                    "rule": "periodic data: the response must leave a quiet interval of at least min_quiet_fraction "
                            "of the period; otherwise it may be longer than the period and wrap onto itself"}
        if aliasing["suspected"]:
            trust_reasons.append("circular time aliasing suspected: no quiet interval of min_quiet_fraction of the "
                                 "period (the response may be longer than the period)")
    if s_noise is None:
        trust_reasons.append("noise floor not estimable (too few samples outside the explained regions)")
    if res["limited"] and pruned_arrival_reentry == "excluded_on_repeat" and res["limit_kind"] == "iterations":
        trust_reasons.append(f"matching-pursuit iteration limit ({4 * max_comp}) reached before convergence: content "
                             "above the threshold remains unmodelled; its leakage through the kernel is bounded like a "
                             "dense region")
    elif res["limited"]:
        trust_reasons.append(f"component limit ({max_comp}) reached: content above the threshold remains unmodelled; "
                             "its leakage through the kernel is bounded like a dense region")

    # ------------------------------------------------------------------ arrivals
    entries: list[tuple[float, float, int | None, str | None]] = []   # (a, d, cluster, origin)
    for (a, d), c in zip(others, oth_cl):
        entries.append((a, d, c, "modelled"))
    entries += extra                                                     # regrowth peaks of a dense main response
    isolated_dense = [c for c in dense if c != main_ci]
    for c in isolated_dense:                                             # one estimate per dense isolated cluster
        t = region(c)
        k = int(t[np.argmax(np.abs(r[t]))])
        rc = np.where(lay["label"] == c, r, 0.0)
        a, d = mk.select(np.fft.rfft(rc), rc, k)
        entries.append((a, d, c, "dense"))

    arrivals: list[dict[str, Any]] = []
    fit_index: list[int | None] = []                    # index into `others` of each arrival (modelled ones only)
    for ei, (a, d, ci, origin) in enumerate(entries):
        fit_index.append(ei if ei < len(others) and origin == "modelled" else None)
        rel = _signed_rel(d, d0, n, circ)
        k = int(round(d)) % n
        thr_nf = max(float(res["thr_noise"][k]), float(res["thr_num"]))
        obs: dict[str, Any] = {"cluster": ci, "origin": origin,
                               "cluster_samples": None if ci is None else [int(clusters[ci][0]),
                                                                          int(clusters[ci][1] - 1)],
                               "peak_time_samples": k,
                               "level_over_noise_threshold_db": _db(abs(a) * mk.peak / thr_nf),
                               "threshold_basis": _basis(res, k)}
        e_ = {"delay_samples": rel, "delay_s": rel / fs, "time_samples": (d % n) if circ else d,
              "amplitude_rel": a / a0, "level_db_re_main": _db(abs(a / a0)),
              "polarity": "same" if a / a0 > 0 else "inverted",
              "arrival_energy_db_re_main": _edb(a * a * mk.energy(d) / main_energy),
              "delay_absolute": not circ, "delay_modulus_samples": P}
        reasons: list[str] = []
        if ci is not None and ci == main_ci:
            cls = flags.get((round(d, 9)), RINGING)
            if cls == AMBIGUOUS:
                reasons.append(flags.get(("why", round(d, 9)), "not separable from the main-path response"))
                hyps = ["overlapping arrival (echo or parallel path)", "dispersion of the main path (ringing)"]
            else:
                hyps = ["dispersion of the main path (filter ringing)", "arrivals too close to be resolved"]
        else:
            x = cluster_signal(ci) if ci is not None else np.zeros(0)
            e_cl = float(np.dot(x, x))
            members = [(aa, dd) for aa, dd, cc, _o in entries if cc == ci]
            sa, sd = max(members, key=lambda m: abs(m[0]))
            # Shape test: similarity of the cluster content x (its samples T) to one arrival of the kernel's shape,
            # s = <x, kappa_d|T>^2 / (||kappa_d|T||^2 ||x||^2) in [0, 1] (Cauchy-Schwarz) at the least-squares single
            # arrival (a, d) fitted to x alone; 1 - s is the fraction of the cluster energy orthogonal to that shape.
            # It is 1 for an exact arrival however the cluster truncates the kernel's sidelobes. It replaces the energy
            # of the strongest jointly fitted member over the cluster energy: members of opposite sign cancel, so that
            # ratio exceeded 1 for a derivative-like (dispersive) residual and passed the test (calibration finding
            # F-M2.2-1: all-pass c = 0.37 ... 0.61 through a 100 Hz - 10 kHz sweep gave ratio 10.4).
            sim = 0.0
            if e_cl > 0.0 and ci is not None:
                xf = np.zeros(n)
                xf[region(ci)] = x
                _fa, fd = mk.select(np.fft.rfft(xf), xf, int(round(sd)) % n)
                kr = np.fft.irfft(S(fd), n)[region(ci)]
                ek = float(np.dot(kr, kr))
                sim = min(1.0, float(np.dot(x, kr)) ** 2 / (ek * e_cl)) if ek > 0.0 else 0.0
            e_["cluster_energy_db_re_main"] = _edb(e_cl / main_energy)
            obs["kernel_shape_similarity"] = sim
            if (a, d) != (sa, sd):
                cls = RINGING
                reasons.append(f"dispersion of the isolated arrival at {_signed_rel(sd, d0, n, circ):.6g} samples "
                               "(same cluster)")
                hyps = ["dispersion of a secondary arrival"]
            else:
                cls = SECONDARY
                side_rec = ringing.get("post" if rel > 0 else "pre", {})
                ext = side_rec.get("decay_extrapolation")
                edge = side_rec.get("edge")
                if edge is not None and abs(rel) <= 2.0 * edge["distance_samples"]:
                    # within the main-path response's own extent beyond its edge: a fragment of that response if not
                    # stronger than its outermost peaks plus the noise threshold
                    lim_e = abs(a0) * 10.0 ** (edge["peak_level_db"] / 20.0) + float(res["thr_noise"][k])
                    if abs(a) <= lim_e:
                        cls = RINGING
                        reasons.append(f"within the main-path response's extent beyond its edge and not above its "
                                       f"outermost peaks plus the noise threshold ({_db(lim_e / abs(a0)):.1f} dB): a "
                                       "fragment of that response near the floor")
                    elif _db(abs(a) / lim_e) <= cont_db:
                        cls = AMBIGUOUS
                        reasons.append(f"within {cont_db:g} dB above the outermost peaks of the adjacent main-path "
                                       "response plus the noise threshold: a fragment of it or a weak arrival")
                if cls == SECONDARY and ext is not None:
                    # the ringing envelope plus the noise threshold at that time: a fragment of ringing with noise
                    # can reach it; an arrival must exceed it
                    lim = abs(a0) * 10.0 ** (_envelope_db(ext, abs(rel)) / 20.0) + float(res["thr_noise"][k])
                    lvl = _db(lim / abs(a0))
                    lev = _db(abs(a / a0))
                    if abs(a) <= lim:
                        cls = RINGING
                        reasons.append(f"level {lev:.1f} dB re main does not exceed the extrapolated decay envelope of "
                                       f"the main-path ringing plus the noise threshold ({lvl:.1f} dB): continuation "
                                       "of that ringing")
                    elif lev <= lvl + cont_db:
                        cls = AMBIGUOUS
                        reasons.append(f"level {lev:.1f} dB re main is within {cont_db:g} dB above the extrapolated "
                                       f"decay envelope of the main-path ringing plus the noise threshold "
                                       f"({lvl:.1f} dB): continuation of ringing or a weak arrival")
                if cls == SECONDARY and abs(a) * mk.peak <= float(theta[k]):
                    cls = AMBIGUOUS
                    reasons.append(f"not above the final threshold at its position ({_basis(res, k)}; "
                                   f"{_db(float(theta[k]) / abs(a0 * mk.peak)):.1f} dB re main): terms established "
                                   "after it was modelled (dense-region or main-path leakage) explain it as well")
                if cls == SECONDARY and hl > 0 and main_ci is not None and ci is not None:
                    g_main = _cluster_gap(clusters[ci], clusters[main_ci], n, circ)
                    if g_main <= 2 * hl:
                        cls = AMBIGUOUS
                        reasons.append(f"{g_main} samples from the main-path response, within the kernel's resolution "
                                       f"width ({2 * hl} samples: twice the -20 dB main-lobe half-width): an arrival "
                                       "or the dispersion of that response cannot be told apart in this band-limited "
                                       "reconstruction")
                if cls == SECONDARY and sim < shape_min:
                    cls = AMBIGUOUS
                    reasons.append(f"isolated energy not of the shape of one arrival through the kernel (shape "
                                   f"similarity {sim:.3f} < {shape_min:g}): a dispersive echo, a delayed resonance, "
                                   "a fragment of main-path dispersion or interference")
                if cls == RINGING:
                    hyps = ["continuation or fragment of the main-path ringing"]
                elif cls == SECONDARY:
                    hyps = (["echo or reflection (delayed copy)", "delayed parallel path"] if rel > 0 else
                            ["faster parallel path (arrives before the main path, for example leakage around a "
                             "processing path with latency)", "pre-echo"])
                else:
                    hyps = ["secondary arrival", "continuation of main-path ringing", "interference"]
        if circ:
            reasons.append(f"periodic data: delay known only modulo the period ({P} samples); representatives "
                           f"{rel:.6g} + k x {P}")
        t_res = list(trust_reasons)
        sig_k = float(res["sigma"][k])
        if cls in (SECONDARY, AMBIGUOUS) and sig_k > 0.0 and abs(a) < sig_k * 10.0 ** (trust_db / 20.0):
            t_res.append(f"below the noise trust floor (sigma + {trust_db:g} dB)")
        if cls == RINGING:
            t_res.append("class ringing: not a reported secondary arrival")
        if cls == AMBIGUOUS:
            t_res.append("ambiguous classification")
        if origin != "modelled":
            t_res.append("estimate from a dense (unmodelled) region: parameters are indicative")
        arrivals.append({
            "observation": obs, "estimate": e_,
            "interpretation": {"class": cls, "model": "single arrival through the measurement kernel (a kappa_d)",
                               "hypotheses": hyps, "reasons": reasons},
            "physical_cause": {"status": "not_established",
                               "note": "echo, reflection and delayed parallel path give the same impulse response; "
                                       "a cause is confirmed only by independent evidence (compare_for_cause)"},
            "trust": {"trusted": not t_res, "reasons": t_res, "assumptions": assumptions,
                      "scope": ("relative delay modulo the period" if circ else "relative and absolute delay")}})

    if measured:
        # Paired echoes (configuration 6.0.0): arrivals at +tau and -tau about the main arrival are what passband
        # amplitude or phase ripple of the main path produces (paired-echo theory: a ripple of period 1/tau in
        # frequency gives echoes at +/- tau). An isolated arrival with a mirror partner, within the combined delay
        # uncertainty, is not claimed as a secondary arrival: ambiguous, with both hypotheses (F-M2.2-5 development:
        # the end taps of linear-phase FIR responses, exposed once the fixed margin no longer masked them).
        d1n = float(np.linalg.norm(np.fft.irfft(mk.derivative(0.0, 1), n)))
        R_fin = np.fft.rfft(r)
        cand = [i for i, x in enumerate(arrivals) if x["interpretation"]["class"] in (SECONDARY, AMBIGUOUS)
                and x["observation"]["cluster"] != main_ci]

        def dse(x: dict[str, Any]) -> float:
            k_ = int(x["observation"]["peak_time_samples"])
            a_ = abs(float(x["estimate"]["amplitude_rel"]) * a0)
            return float(res["sigma"][k_]) / (a_ * d1n) if a_ > 0.0 and d1n > 0.0 else math.inf
        for i in cand:
            xi = arrivals[i]
            ti = float(xi["estimate"]["delay_samples"])
            for j in cand:
                xj = arrivals[j]
                tj = float(xj["estimate"]["delay_samples"])
                if j == i or ti * tj >= 0.0:
                    continue
                tol = z * math.hypot(dse(xi), dse(xj)) + 0.5
                if abs(abs(ti) - abs(tj)) <= tol and xi["interpretation"]["class"] == SECONDARY:
                    xi["interpretation"]["class"] = AMBIGUOUS
                    xi["interpretation"]["reasons"].append(
                        f"paired with the arrival at {tj:.6g} samples (symmetric about the main arrival within "
                        f"{tol:.3g} samples, the combined delay uncertainty): consistent with passband amplitude or "
                        "phase ripple of the main path (paired echoes) or with a genuine pre- and post-echo pair; "
                        "not separable from one response")
                    xi["interpretation"]["hypotheses"] = ["paired echoes of main-path ripple",
                                                          "pre- and post-echo pair"]
                    xi["trust"]["trusted"] = False
                    xi["trust"]["reasons"].append("ambiguous classification")
                    break
            if xi["interpretation"]["class"] != SECONDARY:
                continue
            km_ = int(round(d0 - ti)) % n        # the mirror position: probed when it lies outside the searched region
            if search[km_]:
                continue
            ki = int(xi["observation"]["peak_time_samples"])
            am, dm = mk.fit(R_fin, float(km_))
            if abs(am) * mk.peak > z * float(res["sigma"][ki]):
                xi["interpretation"]["class"] = AMBIGUOUS
                xi["interpretation"]["reasons"].append(
                    f"its mirror position about the main arrival ({-ti:.6g} samples) lies outside the searched region "
                    f"and holds an arrival-shaped component above the noise threshold there "
                    f"({_db(abs(am / a0))} dB re main): consistent with paired echoes of main-path ripple; not "
                    "separable from one response")
                xi["interpretation"]["hypotheses"] = ["paired echoes of main-path ripple", "pre- and post-echo pair"]
                xi["trust"]["trusted"] = False
                xi["trust"]["reasons"].append("ambiguous classification")
    if measured and paired_response_rule == "symmetric_mirror":
        # Symmetric mirror (revision 3, review document 12 section 6). A linear-phase main path (finite symmetric FIR,
        # windowed-sinc resampler) has a response symmetric about its centre: its end taps and its passband ripple
        # appear as features at +tau and -tau of EQUAL magnitude (same sign for a symmetric response, opposite sign for
        # pure phase ripple - Wheeler 1939), whether or not the mirror feature was itself reported (it may lie inside
        # the main-path cluster). For each isolated arrival still classified secondary, the content at the mirror
        # position, x = observed - main arrival model, is fitted by one arrival there (one pre-located test, so its
        # level is the single-test quantile z1 = Phi^-1(1 - P_FA), not the union bound of the search). The arrival is
        # ambiguous when the mirror amplitude is significant (|a_m| / se_m > z1) and the two magnitudes are equal
        # within z sqrt(se^2 + se_m^2), se = sigma / ||kappa||. Symmetry is not taken as proof of filter ringing: a
        # genuine echo with an equal mirror feature is not separable from one response, hence ambiguous (both
        # hypotheses), never dropped; an echo without such a mirror stays a secondary arrival.
        z1 = NormalDist().inv_cdf(1.0 - pfa)
        knorm = math.sqrt(mk.energy(0.0))
        xo = h - a0 * np.fft.irfft(mk.spectrum(float(d0)), n)
        XO = np.fft.rfft(xo)
        for xi in arrivals:
            if xi["interpretation"]["class"] != SECONDARY or xi["observation"]["cluster"] == main_ci:
                continue
            ti = float(xi["estimate"]["delay_samples"])
            ki = int(xi["observation"]["peak_time_samples"])
            ai = abs(float(xi["estimate"]["amplitude_rel"]) * a0)
            cm = float(d0 - ti)
            am, dm = mk.fit(XO, cm)
            km_ = int(round(dm)) % n
            sig_i = float(res["sigma"][ki])
            sig_m = float(res["sigma"][km_]) if res["sigma"][km_] > 0.0 else sig_i
            if sig_i <= 0.0 or knorm <= 0.0:
                continue
            se_i, se_m = sig_i / knorm, sig_m / knorm
            rel_m = _signed_rel(dm, d0, n, circ)
            tol = z * math.hypot(se_i / (ai * d1n) if ai > 0 else math.inf, se_m / (abs(am) * d1n) if am else math.inf) + 0.5
            if (abs(abs(rel_m) - abs(ti)) <= tol and rel_m * ti < 0.0 and abs(am) / se_m > z1
                    and abs(ai - abs(am)) <= z * math.hypot(se_i, se_m)):
                kind = "symmetric" if am * float(xi["estimate"]["amplitude_rel"]) * a0 > 0 else "skew-symmetric"
                xi["interpretation"]["class"] = AMBIGUOUS
                xi["interpretation"]["reasons"].append(
                    f"{kind} mirror feature at {rel_m:.6g} samples of equal magnitude within uncertainty "
                    f"({_db(abs(am / a0))} vs {_db(ai / abs(a0))} dB re main): consistent with the end taps or the "
                    "passband ripple of a linear-phase main path, or with a genuine pre- and post-echo pair; not "
                    "separable from one response")
                xi["interpretation"]["hypotheses"] = ["symmetric main-path response (linear-phase end taps or ripple)",
                                                      "genuine pre- and post-echo pair"]
                xi["trust"]["trusted"] = False
                xi["trust"]["reasons"].append("ambiguous classification")
    if variant == "promote_ambiguous":
        for x in arrivals:                     # mutation: ambiguous arrivals reported as trusted secondary arrivals
            if x["interpretation"]["class"] == AMBIGUOUS:
                x["interpretation"]["class"] = SECONDARY
                x["trust"]["reasons"] = [q for q in x["trust"]["reasons"] if q != "ambiguous classification"]
                x["trust"]["trusted"] = not x["trust"]["reasons"]
    artifacts = _raw_only(ir, kern, search, theta, a0, d0, n, circ, max_comp)
    declared = _declared(declared_paths, arrivals, theta, r, a0, d0, n, circ, main_ci, clusters, fs, settings)
    for dp in declared:
        if dp.get("matched_arrival") is not None:
            arr = arrivals[dp["matched_arrival"]]
            arr["physical_cause"] = {"status": "consistent_with_declaration", "declared_path": dp["name"],
                                     "misalignment_samples": dp["misalignment_samples"],
                                     "note": "the arrival is where a declared parallel path is expected: consistency "
                                             "with a declaration, not confirmation"}
            if arr["interpretation"]["class"] == SECONDARY:
                arr["interpretation"]["hypotheses"] = ([f"delayed parallel-path leakage ({dp['name']})"]
                                                       + arr["interpretation"]["hypotheses"])

    a0m, d0m, energy_m = a0, d0, main_energy          # the main arrival as reported
    fe = res.get("fit_estimates")
    if fe is not None:
        # reported estimates from the noise-weighted fit (classification above used the uniform fit)
        if main_modelled:
            a0w, d0w = fe[0]
            oth_w = fe[1:]
        else:
            a0w, d0w = a0, d0
            oth_w = fe
        main_energy_w = a0w * a0w * mk.energy(d0w)
        for xi, fi in zip(arrivals, fit_index):
            if fi is None:
                continue
            aw, dw = oth_w[fi]
            relw = _signed_rel(dw, d0w, n, circ)
            xi["estimate"].update({"delay_samples": relw, "delay_s": relw / fs,
                                   "time_samples": (dw % n) if circ else dw, "amplitude_rel": aw / a0w,
                                   "level_db_re_main": _db(abs(aw / a0w)),
                                   "polarity": "same" if aw / a0w > 0 else "inverted",
                                   "arrival_energy_db_re_main": _edb(aw * aw * mk.energy(dw) / main_energy_w),
                                   "fit": "noise_weighted"})
        a0m, d0m, energy_m = a0w, d0w, main_energy_w
    main = {"time_samples": (d0m % n) if circ else d0m, "time_s": ((d0m % n) if circ else d0m) / fs,
            "amplitude": a0m, "polarity": "positive" if a0m > 0 else "negative",
            "time_absolute": not circ, "time_modulus_samples": P, "energy": energy_m,
            "kernel_peak_value": a0m * mk.peak, "modelled": main_modelled}
    thr_summary = {"noise_max_db_re_main": _db(float(np.max(res["thr_noise"][search])) / abs(a0)),
                   "numerical_db_re_main": _db(res["thr_num"] / abs(a0)), "kernel_model_margin_db": km_db,
                   "rule": "theta(t) = max(z sigma(t), numerical floor, margin x sum_i |a_i| E(t - d_i), "
                           "sum over dense regions |r(s)| |kappa|(t - s))"}
    if fit_info is not None:
        thr_summary["arrival_fit_weighting"] = fit_info
    if measured:
        thr_summary.update({
            "kernel_model_term": "measured_mismatch", "kernel_model_margin_db": None,
            "kernel_model_margin_db_unused": km_db,
            "rule": "theta(t) = max(z sigma(t), numerical floor, sum_i sum_k u_ik Env_k(t - d_i) outside the main "
                    "lobe of arrival i (measured mismatch, u_ik the upper confidence bound of the k-th derivative "
                    "coefficient of the local residual of arrival i), sum over dense regions |r(s)| |kappa|(t - s), "
                    "main-path background and leakage)",
            "measured_mismatch": res["mismatch"], "mismatch_window_halfwidth_samples": mw,
            "mismatch_variant": variant,
            "kernel_derivative_norm": float(np.linalg.norm(np.fft.irfft(mk.derivative(0.0, 1), n)))})
    resid = {"max_abs_db_re_main": _db(float(np.max(np.abs(r[search]))) / abs(a0)),
             "rms_db_re_main": _db(float(np.sqrt(np.mean(r[search] ** 2))) / abs(a0)),
             "component_limit_reached": res["limited"]}
    trusted_any = any(a["trust"]["trusted"] for a in arrivals if a["interpretation"]["class"] == SECONDARY)
    trust = {"trusted": not trust_reasons, "reasons": trust_reasons, "assumptions": assumptions,
             "time_variance": tv, "time_aliasing": aliasing, "any_trusted_secondary_arrival": trusted_any}
    diag = {"modelled_arrivals": len(others) + (1 if main_modelled else 0), "clusters": len(clusters),
            "dense_clusters": len(dense), "main_cluster": main_ci, "residual_summary": resid,
            "noise_passes": passes_done,
            "acausal_region": ("not searched: negative time of an aperiodic deconvolution holds non-causal content "
                               "(nonlinear products under sweeps), not arrivals of a causal device"
                               if ir.method == "deconvolution" else None)}
    if pruned_arrival_reentry == "excluded_on_repeat":
        diag["pursuit"] = {"iterations": res["iterations"], "limit": res["limit_kind"],
                           "lobes_excluded_after_repeated_prune": res["cycle_exclusions"]}
    comps = [(float(a0), float(d0))] + [(float(a), float(d)) for a, d in others]
    return SecondaryPathAnalysis("assessed", main=main, arrivals=arrivals, ringing=ringing, noise=noise_info,
                                 thresholds=thr_summary, trust=trust, reconstruction_artifacts=artifacts,
                                 declared_paths=declared, diagnostics=diag, model=model, residual=r.copy(),
                                 threshold=theta, noise_sigma=res["sigma"].copy(), components=comps, **base)


def _regrowth(mag: np.ndarray, peaks: list[int], gain: float) -> list[int]:
    """Peaks (indices into ``peaks``' positions) that exceed every one of the preceding _REGROWTH_LOOKBACK peaks by
    the factor ``gain``: energy re-appearing in a decaying response."""
    out = []
    for j in range(1, len(peaks)):
        prev = max(mag[peaks[i]] for i in range(max(0, j - _REGROWTH_LOOKBACK), j))
        if mag[peaks[j]] > gain * prev:
            out.append(peaks[j])
    return out


def _envelope_db(ext: dict[str, Any], dist: np.ndarray | float) -> np.ndarray | float:
    """Decay envelope (dB re main) at distance ``dist`` from the main arrival: the fitted main-path decay, and the same
    decay restarted at every regrowth peak, raised by the largest peak deviation above the fit."""
    b0, b1, dev = ext["intercept_db"], ext["slope_db_per_sample"], ext["max_peak_above_fit_db"]
    lvl = b0 + b1 * np.asarray(dist, dtype=np.float64)
    for d_a, l_a in ext.get("regrowth_anchors", []):
        lvl = np.where(np.asarray(dist) >= d_a, np.maximum(lvl, l_a + b1 * (np.asarray(dist) - d_a)), lvl)
    out = lvl + dev
    return float(out) if np.ndim(out) == 0 else out


def _decay_envelope(r: np.ndarray, floor: np.ndarray, region: np.ndarray, centre: float, a0: float, n: int,
                    circ: bool, hw: int, gain: float) -> np.ndarray:
    """Extrapolated decay envelope of a dense main-path response beyond its region, on each side with at least three
    outward peaks above the floor: 20 log10 |peak / a0| fitted linearly against distance, raised by the largest
    peak deviation above the fit. Zero where no decay model exists."""
    env = np.zeros(n)
    tau_all = (np.arange(n) - centre + n / 2.0) % n - n / 2.0 if circ else np.arange(n) - centre
    tau = tau_all[region]
    mag = np.where(np.abs(r[region]) > floor[region], np.abs(r[region]), 0.0)
    for sign in (-1.0, 1.0):
        sel = np.flatnonzero((sign * tau) > hw + 0.5)
        if sel.size < 3:
            continue
        order = sel[np.argsort(np.abs(tau[sel]), kind="stable")]
        m = mag[order]
        pk = _peaks(m)
        rg = _regrowth(m, pk, gain)
        anchors = [(float(abs(tau[order[i]])), float(20.0 * np.log10(m[i] / abs(a0)))) for i in rg]
        if rg:
            pk = [i for i in pk if i < rg[0]]
        if len(pk) < 3:
            continue
        dist = np.abs(tau[order[pk]])
        lv = 20.0 * np.log10(m[pk] / abs(a0))
        A = np.vstack([np.ones_like(dist), dist]).T
        (b0, b1), *_ = np.linalg.lstsq(A, lv, rcond=None)
        if not b1 < 0.0:
            continue
        dev = float(np.max(lv - (b0 + b1 * dist)))
        level = _envelope_db({"intercept_db": float(b0), "slope_db_per_sample": float(b1), "max_peak_above_fit_db": dev,
                              "regrowth_anchors": anchors}, np.abs(tau_all))
        beyond = (sign * tau_all) > float(np.max(np.abs(tau[order])))
        env = np.where(beyond, np.maximum(env, abs(a0) * 10.0 ** (level / 20.0)), env)
    return env


def _basis(res: dict[str, Any], k: int) -> str:
    terms = {"noise": float(res["thr_noise"][k]), "numerical floor": float(res["thr_num"]),
             "kernel model": float(res["thr_kernel"][k]), "dense-region leakage": float(res["thr_dense"][k]),
             "main-path background": float(res["thr_background"][k])}
    return max(terms, key=terms.get)


def _time_variance(ir: impulse.ImpulseResponse, est: transfer.TransferEstimate | None,
                   external: bool | None) -> dict[str, Any]:
    if external is True:
        return {"status": "violated", "evidence": "declared by the caller (for example a linearity assessment)"}
    if est is not None and est.estimator == "periodic":
        st = est.diagnostics.get("stationarity", {})
        pb = est.diagnostics.get("per_bin_stationarity", {})
        if st.get("global_state") == "zero_mean_with_variation" or pb.get("bins_non_stationary", 0) > 0:
            return {"status": "violated",
                    "evidence": f"periodic estimate: {pb.get('bins_non_stationary', 0)} non-stationary bins, global "
                                f"state {st.get('global_state')}"}
        return {"status": "verified_over_analysed_periods",
                "evidence": f"periodic estimate: no non-stationary bin over {pb.get('periods_analysed')} periods"}
    if external is False:
        return {"status": "verified_externally", "evidence": "declared by the caller"}
    return {"status": "not_assessed", "evidence": "a single aperiodic or direct capture carries no repeat evidence"}


def _ringing(main_modelled, others, oth_cl, main_ci, clusters, r, floor, cluster_signal, arrival, a0, d0,
             main_energy, hw, n, circ, fs, regrow_db, mk) -> tuple[dict[str, Any], dict[Any, Any], list[Any]]:
    """Pre- and post-ringing of the main-path response (the main cluster), ambiguity flags, and (dense case)
    indicative entries for regrowth peaks.

    Sparse main response: x = cluster content minus the main arrival model a0 kappa_d0. Dense: x = the response
    itself around its peak sample (nothing is subtracted). pre / post: before / after the main arrival outside the
    kernel main lobe; energies relative to the main arrival's energy. Peaks come from the deconvolved
    (component-domain) sequence -- modelled arrivals at their times plus residual samples above the noise floor --
    taken outward from the main arrival on each side: two or more peaks without regrowth are one dispersive
    response (ringing); a single bump separated from the main lobe by a dip, a regrowth by more than ``regrow_db``
    over every earlier peak, or a modelled arrival inside the kernel main lobe (resolution limit) is ambiguous."""
    flags: dict[Any, Any] = {}
    extra: list[Any] = []
    out: dict[str, Any] = {"definition": "sparse: x = main-cluster content minus the main arrival model a0 kappa_d0; "
                                         "dense: x = the response itself around its peak sample. pre: before the "
                                         "main arrival, post: after it, outside the kernel main lobe; energies "
                                         "relative to the main arrival energy"}
    if main_ci is None:
        return out, flags, extra
    a_, b_ = clusters[main_ci]
    t = np.arange(a_, b_)
    if main_modelled:
        x = cluster_signal(main_ci) - arrival(a0, d0)[t % n]
        centre = d0
    else:
        x = r[t % n].copy()
        centre = float(round(d0))
    tau = _rel_times(t, centre, n, circ)
    lobe = np.abs(tau) <= hw + 0.5
    pre = (tau < 0) & ~lobe
    post = (tau > 0) & ~lobe
    above = np.abs(x) > floor[t % n]

    def side_stats(m: np.ndarray) -> dict[str, Any]:
        e = float(np.dot(x[m], x[m]))
        d: dict[str, Any] = {"energy_rel": e / main_energy, "energy_db_re_main": _edb(e / main_energy),
                             "samples": int(np.count_nonzero(m))}
        mm = m & above
        d["extent_samples"] = float(np.max(np.abs(tau[mm]))) if np.any(mm) else 0.0
        d["peak_db_re_main"] = _db(float(np.max(np.abs(x[mm]))) / abs(a0)) if np.any(mm) else None
        return d

    out["pre"] = side_stats(pre)
    out["post"] = side_stats(post)
    if main_modelled:
        el = float(np.dot(x[lobe], x[lobe]))
        out["main_lobe_residual_energy_db_re_main"] = _edb(el / main_energy)
    else:
        out["main_lobe_residual_energy_db_re_main"] = None
    out["main_lobe_halfwidth_samples"] = hw
    ep, eq = out["pre"]["energy_rel"], out["post"]["energy_rel"]
    out["pre_to_post_energy_db"] = (10.0 * math.log10(ep / eq)) if ep > 0 and eq > 0 else None
    if ep > 0 and eq > 0 and abs(10.0 * math.log10(ep / eq)) <= 3.0:
        note = "pre- and post-ringing of similar energy: consistent with linear-phase filtering"
    elif ep == 0 and eq > 0:
        note = "post-ringing only: consistent with causal minimum-phase or recursive filtering"
    elif ep > 0:
        note = "pre-ringing present: consistent with linear- or mixed-phase filtering"
    else:
        note = "no ringing above the threshold"
    out["interpretation"] = note + " (model-based; the physical cause is not established)"

    # deconvolved (component-domain) sequence of the main cluster
    zseq = np.where(np.abs(r[t % n]) > floor[t % n], r[t % n], 0.0)
    pos_of: dict[int, list[float]] = {}
    for (a, d), c in zip(others, oth_cl):
        if c != main_ci:
            continue
        pos = (int(round(d)) - a_) % n
        if pos < zseq.size:
            zseq[pos] += a
            pos_of.setdefault(pos, []).append(round(d, 9))
        if hw >= 1 and abs(_signed_rel(d, d0, n, circ)) <= hw + 0.5:
            flags[round(d, 9)] = AMBIGUOUS
            flags[("why", round(d, 9))] = ("inside the measurement kernel's main lobe of the main arrival: an "
                                           "overlapping arrival cannot be separated from main-path dispersion "
                                           "(resolution limit)")
    gain = 10.0 ** (regrow_db / 20.0)
    for side, sel in (("pre", pre), ("post", post)):
        order = np.flatnonzero(sel)
        order = order[np.argsort(np.abs(tau[order]), kind="stable")]       # outward
        mag = np.abs(zseq[order])
        peaks = _peaks(mag)
        flagged: list[int] = []
        why = ""
        if len(peaks) == 1:
            i = peaks[0]
            # sparse main path: one modelled arrival on this side; dense: a bump separated from the main lobe by a dip
            if main_modelled or (i > 0 and float(np.min(mag[:i])) < mag[i] / gain):
                flagged.append(i)
                why = ("a single arrival beside the main arrival: an overlapping arrival (echo or parallel path) or "
                       "short main-path dispersion; not separable")
        elif len(peaks) >= 2:
            flagged = _regrowth(mag, peaks, gain)
            why = (f"regrowth of more than {regrow_db:g} dB over the preceding {side}-ringing peaks: an arrival "
                   "overlapping the main-path response (its own dispersion overlaps that response), or a multi-mode "
                   "response; not separable")
        for i in flagged:
            pos = int(order[i])
            ds = pos_of.get(pos, [])
            if not ds and not main_modelled:                 # dense: indicative entry at the regrowth peak
                d = float(t[pos])
                extra.append((float(zseq[pos]), d, main_ci, "dense-regrowth"))
                ds = [round(d, 9)]
            for key in ds:
                flags[key] = AMBIGUOUS
                flags[("why", key)] = why
        keep = [i for i in peaks if not flagged or i < flagged[0]]          # the main path's own decay
        anchors = [(float(abs(tau[order[i]])), float(20.0 * np.log10(mag[i] / abs(a0)))) for i in flagged]
        if keep:
            outer = keep[-3:]
            out[side]["edge"] = {"distance_samples": float(np.max(np.abs(tau[order[peaks]]))),
                                 "peak_level_db": float(20.0 * np.log10(float(np.max(mag[outer])) / abs(a0)))}
        out[side]["peaks"] = len(peaks)
        out[side]["regrowth_peaks"] = len(flagged)
        if len(keep) >= 3:
            dist = np.abs(tau[order[keep]])
            lv = 20.0 * np.log10(mag[keep] / abs(a0))
            A = np.vstack([np.ones_like(dist), dist]).T
            (b0, b1), *_ = np.linalg.lstsq(A, lv, rcond=None)
            if b1 < 0.0:
                out[side]["decay_extrapolation"] = {
                    "intercept_db": float(b0), "slope_db_per_sample": float(b1),
                    "max_peak_above_fit_db": float(np.max(lv - (b0 + b1 * dist))), "regrowth_anchors": anchors,
                    "decay_db_per_ms": float(b1) * fs / 1000.0, "t60_ms": -60.0 / float(b1) / fs * 1000.0,
                    "peaks_used": len(keep),
                    "fit": "least squares of 20 log10 |peak / a0| against distance from the main arrival"}
    return out, flags, extra


def _raw_only(ir, kern, search, theta, a0, d0, n, circ, max_comp) -> list[dict[str, Any]]:
    """Features of the raw reconstruction that come from masked bins (raw - validated) and exceed the threshold."""
    c = ir.invalid_contribution
    if c is None or c.size != n:
        return []
    a = np.abs(c)
    lm = search & (a > theta) & (a >= np.roll(a, 1)) & (a > np.roll(a, -1))
    idx = np.flatnonzero(lm)
    if idx.size == 0:
        return []
    order = idx[np.argsort(-(a[idx] / theta[idx]))][:max_comp]
    out = []
    for k in order:
        rel = _signed_rel(float(k), d0, n, circ)
        out.append({
            "observation": {"time_samples": int(k), "level_db_re_main": _db(a[k] / abs(a0)),
                            "level_over_threshold_db": _db(a[k] / theta[k]), "source": "raw reconstruction only"},
            "estimate": {"delay_samples": rel, "delay_s": rel / ir.sample_rate},
            "interpretation": {"class": ARTIFACT, "hypotheses": ["content of masked frequency bins"],
                               "reasons": ["present only in the raw reconstruction (raw - validated): masked bins are "
                                           "not validly measured (LAB-M2-008); not a physical arrival"]},
            "physical_cause": {"status": "not_established"},
            "trust": {"trusted": False, "reasons": ["reconstruction artifact"]}})
    return out


def _declared(declared_paths, arrivals, theta, r, a0, d0, n, circ, main_ci, clusters, fs, settings
              ) -> list[dict[str, Any]]:
    if not declared_paths:
        return []
    tol_default = float(_setting(None, "declared_path_tolerance_samples", settings, _method))
    out = []
    for dp in declared_paths:
        try:
            name = str(dp["name"])
            want = float(dp["relative_delay_samples"])
            tol = float(dp.get("tolerance_samples", tol_default))
        except (KeyError, TypeError, ValueError):
            raise MeasurementError(errors.BAD_ARGUMENT, f"declared path {dp!r} needs name, relative_delay_samples "
                                                        "and optionally tolerance_samples") from None
        if not (math.isfinite(want) and math.isfinite(tol) and tol >= 0.0):
            raise MeasurementError(errors.BAD_ARGUMENT, f"declared path {name!r}: non-finite delay or tolerance")
        best = None
        for i, a in enumerate(arrivals):
            if a["interpretation"]["class"] not in (SECONDARY, AMBIGUOUS):
                continue
            dd = a["estimate"]["delay_samples"] - want
            if circ:
                dd = (dd + n / 2.0) % n - n / 2.0
            if abs(dd) <= tol and (best is None or abs(dd) < abs(best[1])):
                best = (i, dd)
        rec: dict[str, Any] = {"name": name, "declared_delay_samples": want, "tolerance_samples": tol}
        if best is not None:
            a = arrivals[best[0]]
            rec.update({"status": "detected", "matched_arrival": best[0], "misalignment_samples": best[1],
                        "misalignment_s": best[1] / fs, "level_db_re_main": a["estimate"]["level_db_re_main"],
                        "class": a["interpretation"]["class"], "trusted": a["trust"]["trusted"]})
        else:
            t0 = d0 + want
            ks = np.arange(int(math.floor(t0 - tol)), int(math.ceil(t0 + tol)) + 1)
            if not circ and (np.any(ks < 0) or np.any(ks >= n)):
                rec.update({"status": "outside_analysed_range", "matched_arrival": None})
            else:
                ks = ks % n
                inside_main = main_ci is not None and any(
                    clusters[main_ci][0] <= kk < clusters[main_ci][1] or
                    clusters[main_ci][0] <= kk + n < clusters[main_ci][1] for kk in ks)
                if inside_main:
                    rec.update({"status": "inside_main_path_response", "matched_arrival": None,
                                "note": "the declared delay falls inside the main-path response: a path there "
                                        "cannot be separated from ringing"})
                else:
                    ub = float(np.max(theta[ks])) / abs(a0)
                    rec.update({"status": "not_detected", "matched_arrival": None,
                                "upper_bound_db_re_main": _db(ub),
                                "note": "no arrival above the detection threshold within the tolerance: the path's "
                                        "level is below this bound (or the path is absent)"})
        out.append(rec)
    return out


def compare_for_cause(with_path: SecondaryPathAnalysis, without_path: SecondaryPathAnalysis, arrival_index: int, *,
                      tolerance_samples: float | None = None) -> dict[str, Any]:
    """Independent evidence for the physical cause of one arrival: a second measurement of the same device with the
    suspected path disabled. Confirmed only when the arrival is a trusted secondary arrival in ``with_path``, the
    main arrival is unchanged (delay within the tolerance, level within transfer.max_level_deviation), and
    ``without_path`` shows no arrival there although its detection threshold at that delay lies below the arrival's
    level by at least the trust margin (so the absence is measured, not a loss of sensitivity)."""
    settings: dict[str, Any] = {}
    tol = float(_setting(tolerance_samples, "declared_path_tolerance_samples", settings, _method))
    lvl_dev = float(config.active().validity("transfer", "max_level_deviation"))
    trust_db = float(config.active().validity("transfer", "min_snr_db"))
    reasons: list[str] = []
    if with_path.status != "assessed" or without_path.status != "assessed":
        return {"status": "not_confirmed", "reasons": ["both analyses must be assessed"]}
    if not 0 <= arrival_index < len(with_path.arrivals):
        raise MeasurementError(errors.BAD_ARGUMENT, f"no arrival {arrival_index}")
    arr = with_path.arrivals[arrival_index]
    if arr["interpretation"]["class"] != SECONDARY or not arr["trust"]["trusted"]:
        reasons.append("the arrival is not a trusted secondary arrival in the measurement with the path")
    m1, m2 = with_path.main, without_path.main
    if abs(m1["time_samples"] - m2["time_samples"]) > tol:
        reasons.append("the main arrival moved between the measurements")
    if abs(m2["amplitude"] / m1["amplitude"] - 1.0) > lvl_dev:
        reasons.append(f"the main arrival level changed by more than {lvl_dev:g}")
    rel = arr["estimate"]["delay_samples"]
    for b in without_path.arrivals:
        if b["interpretation"]["class"] in (SECONDARY, AMBIGUOUS) and abs(b["estimate"]["delay_samples"] - rel) <= tol:
            reasons.append("an arrival is still present at that delay without the path")
            break
    d0 = m2["time_samples"]
    n = without_path.threshold.size
    ks = np.arange(int(math.floor(d0 + rel - tol)), int(math.ceil(d0 + rel + tol)) + 1) % n
    thr = float(np.max(without_path.threshold[ks])) / abs(m2["amplitude"])
    if abs(arr["estimate"]["amplitude_rel"]) < thr * 10.0 ** (trust_db / 20.0):
        reasons.append("the measurement without the path is not sensitive enough at that delay to show the absence")
    return {"status": "not_confirmed" if reasons else "confirmed_by_comparison", "reasons": reasons,
            "evidence": {"arrival_delay_samples": rel, "arrival_level_db_re_main": arr["estimate"]["level_db_re_main"],
                         "threshold_without_path_db_re_main": _db(thr)}}
