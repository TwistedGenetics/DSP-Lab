"""M2.4 production increment 2: ``fractional_delay_error``, ``latency``, ``round_trip`` and the batched unplanned
bins of ``component_lines`` against the independent references (``reference/kernels.py``, ``reference/multirate.py``).

Acceptance checks F1-F4, L1-L5, R1-R4, U1-U2, the defect table (N02, N07, N08, N10), the heritage fixtures (H01, H04,
H05) and the production mutations of docs/M2_4_PRODUCTION_INCREMENT_2.md (committed before the production code).
Deterministic only: no random numbers, no seed root is spent. The "noise reference" of U2 is a declared Weyl sequence.
The error propagation T1/T2 of the note is written here independently of the production bound fields.
"""
from __future__ import annotations

import inspect
import math
import warnings
from fractions import Fraction as F

import numpy as np
import pytest

import test_m2_4_production_increment_1 as T1
import test_reference_kernels_validation as V
from dsp_lab import config, errors
from dsp_lab.analysis import resampling as RS
from dsp_lab.analysis import transfer as TR
from dsp_lab.errors import MeasurementError
from dsp_lab.reference import kernels as K
from dsp_lab.reference import multirate as MR
from dsp_lab.signals import resamplers as R

FS = 48000.0
FS_IN = V.FS_IN
U = 2.0 ** -53
IMPULSE = [(0, 1.0, 0.0)]            # "tones" of a unit-impulse period for the declared device bounds: S_x = 1
MEASUREMENT_STATUSES = {RS.LINE_DETECTED, RS.BELOW_NOISE_FLOOR, RS.NOT_IDENTIFIABLE, RS.COLLISION_UNRESOLVED,
                        RS.DETECTION_WITHHELD}
decl, code_of = T1.decl, T1.code_of


@pytest.fixture(autouse=True)
def _cfg():
    with config.use(config.load("8.0.0")):
        yield


# ===================================================================================== helpers: estimates, propagation

def impulse_period(P: int) -> np.ndarray:
    x = np.zeros(P)
    x[0] = 1.0
    return x


def periodic_estimate(xp: np.ndarray, y_period: np.ndarray) -> TR.TransferEstimate:
    """M2.1 periodic estimate of a device in periodic steady state: one warm-up and two analysed periods."""
    return TR.estimate_periodic(xp, np.tile(y_period, 3), FS, warmup_periods=1)


def device_eps(est: TR.TransferEstimate, e_inf: float) -> np.ndarray:
    """T1, device term: an output error of at most e_inf per sample is at most N e_inf per bin of Y."""
    return est.n_fft * e_inf / np.abs(est.stimulus_spectrum)


def propagate(est: TR.TransferEstimate, eps: np.ndarray, method: str, tau_abs: np.ndarray):
    """T2, written independently of the production code: (magnitude, phase delay, group delay) bounds per bin."""
    N = est.n_fft
    mag = np.abs(est.H)
    k = np.arange(mag.size)
    with np.errstate(divide="ignore", invalid="ignore"):
        dphi = 0.5 * np.pi * eps / mag
        pd = dphi * N / (2.0 * np.pi * np.where(k > 0, k, 1))
        if method == "phase-difference":
            gd = np.full(mag.size, np.nan)
            gd[1:-1] = (dphi[:-2] + 2.0 * dphi[1:-1] + dphi[2:]) * N / (4.0 * np.pi)
        else:
            full = 2.0 * np.nansum(eps) - eps[0] - eps[-1]
            gd = (0.25 * N * full + tau_abs * eps) / (mag - eps)
    return eps, pd, gd


def all_nu(est: TR.TransferEstimate) -> np.ndarray:
    return np.arange(est.bins) / est.n_fft


def within(value: np.ndarray, expected: np.ndarray, tol: np.ndarray, where: np.ndarray) -> tuple[bool, float]:
    """(all inside, largest |value - expected| / tol) over the bins of ``where``; a NaN value there is a failure."""
    v, e, t = value[where], np.broadcast_to(expected, value.shape)[where], np.broadcast_to(tol, value.shape)[where]
    if v.size == 0 or not np.all(np.isfinite(v)):
        return False, math.inf
    r = np.abs(v - e) / t
    return bool(np.all(r <= 1.0)), float(np.max(r))


# ===================================================================================== F1: linear-phase FIR

FIR = {
    "odd5_delay_2": np.array([0.1, 0.25, 1.0, 0.25, 0.1]),
    "even6_delay_5_2": np.array([0.1, 0.3, 1.0, 1.0, 0.3, 0.1]),
    "even2_delay_1_2": np.array([0.5, 0.5]),
    "odd9_delay_4": np.array([0.02, -0.05, 0.1, 0.3, 1.0, 0.3, 0.1, -0.05, 0.02]),
}


def _f1(taps: np.ndarray, method: str, P: int = 64) -> dict:
    D = F(taps.size - 1, 2)
    xp = impulse_period(P)
    est = periodic_estimate(xp, R.mock_fd(xp, taps))
    nu = all_nu(est)
    fe = RS.fractional_delay_error(est, D, nu_cycles_per_sample=nu, group_delay_method=method)
    href = K.fir_response(taps, nu, 0)
    eps = device_eps(est, R.device_rounding_bound("mock_fd", taps, 1, 0, IMPULSE)) + K.fir_response_error_bound(taps)
    t_mag, t_pd, t_gd = propagate(est, eps, method, np.abs(fe.group_delay_error_samples) + float(D))
    amp = np.real(href * np.exp(2j * np.pi * nu * float(D)))          # real amplitude of the linear-phase response
    k = np.arange(est.bins)
    ok_m, r_m = within(fe.magnitude_error, np.abs(href) - 1.0, fe.magnitude_error_numerical_bound + t_mag,
                       est.magnitude_valid)
    pos = est.phase_valid & (amp > 0) & (k > 0) & fe.phase_delay_anchored_at_dc
    ok_p, r_p = within(fe.phase_delay_error_samples, 0.0, fe.phase_delay_error_numerical_bound_samples + t_pd, pos)
    judged = np.isfinite(fe.group_delay_error_samples)
    ok_g, r_g = within(fe.group_delay_error_samples, 0.0, fe.group_delay_error_numerical_bound_samples + t_gd, judged)
    return {"ok": ok_m and ok_p and ok_g and fe.numerical_bound_status == RS.BOUND_ROUNDING_MODEL
            and fe.method == method and fe.delay_samples == D,
            "ratios": (r_m, r_p, r_g), "fe": fe, "est": est, "judged": (int(np.sum(pos)), int(np.sum(judged)))}


@pytest.mark.parametrize("name", list(FIR))
@pytest.mark.parametrize("method", ["phase-difference", "ir-ramp"])
def test_f1_linear_phase_fir_delay_errors_match_the_exact_delay(name, method):
    res = _f1(FIR[name], method)
    assert res["ok"], res["ratios"]
    fe, est = res["fe"], res["est"]
    assert res["judged"][0] >= est.bins - 3 and res["judged"][1] >= est.bins - 4
    assert np.isnan(fe.phase_delay_error_samples[0]) and np.isfinite(fe.magnitude_error[0])   # reading 2
    assert fe.dc_polarity == 1 and not fe.group_delay_absolute and fe.group_delay_modulus_samples == 64.0
    assert fe.phase_convention == "cosine" and "verdict" in fe.content


def _f1_holds() -> bool:
    try:
        return all(_f1(FIR[n], "phase-difference")["ok"] for n in ("odd5_delay_2", "even6_delay_5_2"))
    except MeasurementError:
        return False


# ===================================================================================== F2: Thiran all-pass, N07

THIRAN = [(1, F(3, 4)), (1, F(3, 2)), (2, F(7, 4)), (2, F(5, 2)), (3, F(21, 8)), (3, F(7, 2))]


def _thiran_estimate(N: int, D: F, P: int = 256, warm: int = 2):
    xp = impulse_period(P)
    y = R.mock_thiran(np.tile(xp, warm + 2), N, D)
    return TR.estimate_periodic(xp, y, FS, warmup_periods=warm), y


def _f2(N: int, D: F, method: str, P: int = 256) -> dict:
    est, y = _thiran_estimate(N, D, P)
    nu = all_nu(est)
    fe = RS.fractional_delay_error(est, D, nu_cycles_per_sample=nu, group_delay_method=method)
    dev = R.thiran_device_bound(N, D, 1, max(1.0, float(np.max(np.abs(y)))), 2 * P)
    assert dev["converged"]
    _, hb = K.thiran_response(N, float(D), nu, return_bound=True)
    eps = device_eps(est, dev["rounding"] + dev["transient"]) + hb
    tp, bp = K.thiran_phase_delay(N, float(D), nu, return_bound=True)
    tg, bg = K.thiran_group_delay(N, float(D), nu, return_bound=True)
    t_mag, t_pd, t_gd = propagate(est, eps, method, np.abs(tg))
    k = np.arange(est.bins)
    ok_m, r_m = within(fe.magnitude_error, 0.0, fe.magnitude_error_numerical_bound + t_mag, est.magnitude_valid)
    ok_p, r_p = within(fe.phase_delay_error_samples, tp - float(D),
                       fe.phase_delay_error_numerical_bound_samples + t_pd + bp, k > 0)
    if method == "ir-ramp":
        h = R.mock_thiran(np.concatenate(([1.0], np.zeros(8 * P - 1))), N, D)
        t = np.arange(h.size)
        alias = 2.0 * float(np.sum((t * np.abs(h))[P // 2:]))                      # T4
        expected, tol = tg - float(D), fe.group_delay_error_numerical_bound_samples + t_gd + bg + alias / (1.0 - eps)
        where = k >= 0
    else:                                   # the central difference of the reference phase on the same grid
        expected, tol = np.full(est.bins, np.nan), np.full(est.bins, np.nan)
        expected[1:-1] = ((k[2:]) * tp[2:] - (k[:-2]) * tp[:-2]) / 2.0 - float(D)
        tol[1:-1] = (fe.group_delay_error_numerical_bound_samples[1:-1] + t_gd[1:-1]
                     + ((k[2:]) * bp[2:] + (k[:-2]) * bp[:-2]) / 2.0)
        where = (k > 0) & (k < est.bins - 1)
    ok_g, r_g = within(fe.group_delay_error_samples, expected, tol, where)
    return {"ok": ok_m and ok_p and ok_g and bool(np.all(fe.phase_delay_anchored_at_dc)), "ratios": (r_m, r_p, r_g),
            "fe": fe, "largest_gd_error": float(np.nanmax(np.abs(fe.group_delay_error_samples)))}


@pytest.mark.parametrize("N,D", THIRAN, ids=[f"N{n}_D{float(d)}" for n, d in THIRAN])
@pytest.mark.parametrize("method", ["phase-difference", "ir-ramp"])
def test_f2_thiran_all_pass_delay_errors_match_the_certified_reference(N, D, method):
    assert K.thiran_is_stable(N, D)
    assert R.thiran_coefficients_fixture(N, D) == K.thiran_coefficients_exact(N, D)
    res = _f2(N, D, method)                                   # no ReferenceNotConverged may occur (it would raise)
    assert res["ok"], res["ratios"]
    # the fixture is a fractional delay in earnest: its group delay leaves D by far more than any tolerance
    assert res["largest_gd_error"] > 1e-3


@pytest.mark.parametrize("N,D", [(2, F(1, 2)), (3, F(3, 2)), (1, F(-1, 2)), (2, F(99, 100))])
def test_n07_unstable_thiran_is_exposed_and_the_stable_side_passes(N, D):
    assert D < N - 1 and not K.thiran_is_stable(N, D)                       # exact reference decision
    xp = impulse_period(256)
    y = R.DEFECTS["N07"](np.tile(xp, 4), N, D)
    huge = bool(np.all(np.isfinite(y)) and np.max(np.abs(y)) > 1e150)
    if huge:
        # Finding of the first run (Status section): a finite capture whose square overflows makes M2.1
        # ``estimate_periodic`` emit an overflow RuntimeWarning before it reaches its NON_STATIONARY decision. The
        # project escalates warnings to errors, so the named code is reached only with that warning not escalated.
        with pytest.raises(RuntimeWarning):
            TR.estimate_periodic(xp, y, FS, warmup_periods=2)
    with warnings.catch_warnings():
        if huge:
            warnings.simplefilter("ignore", RuntimeWarning)
        code = code_of(TR.estimate_periodic, xp, y, FS, warmup_periods=2)
    assert code in (errors.NON_STATIONARY, errors.NON_FINITE)
    stable = F(N) - F(1, 2) if N > 1 else F(3, 4)                           # the other side of D = N - 1
    assert stable > N - 1 and K.thiran_is_stable(N, stable) and _f2(N, stable, "phase-difference")["ok"]
    with pytest.raises(ValueError):
        R.mock_thiran_n07(xp, N, stable)


# ===================================================================================== F3: Lagrange (Farrow), N08

def _f3(N: int, D: float, converter=None, P: int = 64) -> dict:
    xp = impulse_period(P)
    y = (converter or (lambda x: R.mock_farrow(x, D, N)))(xp)
    est = periodic_estimate(xp, y)
    nu = all_nu(est)
    fe = RS.fractional_delay_error(est, D, nu_cycles_per_sample=nu, group_delay_method="phase-difference")
    href = K.lagrange_fd_response(N, D, nu)
    eps = device_eps(est, R.farrow_device_bound(N, D, IMPULSE)) + K.lagrange_fd_response_error_bound(N, D)
    t_mag, t_pd, _ = propagate(est, eps, "phase-difference", 0.0)
    ok_m, r_m = within(fe.magnitude_error, np.abs(href) - 1.0, fe.magnitude_error_numerical_bound + t_mag,
                       est.magnitude_valid)
    k = np.arange(est.bins)
    pv = est.phase_valid & (k > 0)
    omega = 2.0 * np.pi * nu
    with np.errstate(divide="ignore", invalid="ignore"):
        ref_pd = -np.angle(href * np.exp(1j * omega * D)) / omega
        diff = np.angle(np.exp(1j * (fe.phase_delay_error_samples - ref_pd) * omega)) / omega   # modulo 1/nu
    ok_p, r_p = within(diff, 0.0, fe.phase_delay_error_numerical_bound_samples + t_pd, pv)
    return {"ok": ok_m and ok_p, "ratios": (r_m, r_p), "fe": fe, "judged": int(np.sum(pv))}


@pytest.mark.parametrize("N,D", [(1, 0.25), (3, 1.25), (3, 1.5), (5, 2.75), (5, 0.0), (5, 5.0)])
def test_f3_lagrange_magnitude_and_phase_delay_match_the_reference_group_delay_is_reported_only(N, D):
    res = _f3(N, D)
    assert res["ok"], res["ratios"]
    assert res["judged"] >= 29
    # R3-2: the group delay of a Lagrange fixture is reported and NOT judged
    assert np.count_nonzero(np.isfinite(res["fe"].group_delay_error_samples)) >= 25


def test_n08_one_wrong_farrow_coefficient_is_exposed_and_the_correct_farrow_passes():
    N, D = 3, 1.25
    assert _f3(N, D)["ok"]
    bad = _f3(N, D, lambda x: R.DEFECTS["N08"](x, D, N, 1, 1, 1e-6))
    assert not bad["ok"] and max(bad["ratios"]) > 1e3
    # a time-varying delay still equals the reference structure sample by sample (fixture check, not production)
    x = R.tone_input(64, [(3, 0.5, 0.3), (7, 0.25, -1.1)])
    delays = 3.0 * np.mod(np.arange(64) * 0.6180339887498949, 1.0)
    ref, bound = K.farrow_lagrange_filter(np.tile(x, 2), np.tile(delays, 2), N, return_bound=True)
    mine = R.mock_farrow(x, delays, N)
    assert np.all(np.abs(mine - ref[64:]) <= bound[64:] + R.farrow_device_bound(N, 3.0, [(3, 0.5, 0.3), (7, 0.25, 0)]))


# ===================================================================================== F4: boundaries and errors

def _masked_estimate():
    P = 64
    xp = impulse_period(P) - (2.0 / P) * np.cos(2.0 * np.pi * 5 * np.arange(P) / P)       # X[5] = 0: not excited
    taps = FIR["odd5_delay_2"]
    return periodic_estimate(xp, R.mock_fd(xp, taps)), taps


def _f4_masked_holds() -> bool:
    est, taps = _masked_estimate()
    if est.reasons[5] != TR.NOT_EXCITED:
        return False
    fe = RS.fractional_delay_error(est, 2, nu_cycles_per_sample=all_nu(est), group_delay_method="phase-difference")
    withheld = (np.isnan(fe.magnitude_error[5]) and np.isnan(fe.phase_delay_error_samples[5])
                and np.all(np.isnan(fe.group_delay_error_samples[4:7])))
    anchored = bool(np.all(fe.phase_delay_anchored_at_dc[:5]) and not np.any(fe.phase_delay_anchored_at_dc[5:]))
    rest = np.delete(np.arange(1, est.bins), 4)
    return bool(withheld and anchored and np.all(np.isfinite(fe.phase_delay_error_samples[rest]))
                and np.all(np.abs(fe.phase_delay_error_samples[rest]) < 1e-9))


def test_f4_boundaries_withheld_values_grid_and_errors():
    assert _f4_masked_holds()                                   # a masked bin is NaN in every field, never 0
    xp = impulse_period(64)
    taps = FIR["even6_delay_5_2"]
    est = periodic_estimate(xp, R.mock_fd(xp, taps))
    f = lambda nu, d=F(5, 2), **kw: RS.fractional_delay_error(est, d, nu_cycles_per_sample=np.asarray(nu), **kw)
    # grid: both sides of the tolerance 4 u max(1, k)
    k = 10
    assert f([k / 64 * (1 + 2 * U)]).bins[0] == k
    assert code_of(f, [k / 64 * (1 + 16 * U)]) == errors.BAD_ARGUMENT
    assert code_of(f, [(k + 1e-3) / 64]) == errors.BAD_ARGUMENT
    assert f([0.0, 0.5]).bins.tolist() == [0, 32]
    # nu = 1/2 of a type-II filter: a response null there; phase and group delay withheld, magnitude given
    nyq = f([0.5])
    assert np.isnan(nyq.phase_delay_error_samples[0]) and abs(nyq.magnitude_error[0] + 1.0) < 1e-12
    # D as float and as Fraction: the same record; integer D and D = 0 accepted
    a, b = f(all_nu(est), 2.5), f(all_nu(est), F(5, 2))
    for name in ("magnitude_error", "phase_delay_error_samples", "group_delay_error_samples"):
        assert getattr(a, name).tobytes() == getattr(b, name).tobytes()
    z = f(all_nu(est), 0)
    ok = np.isfinite(z.group_delay_error_samples)
    assert np.max(np.abs(z.group_delay_error_samples[ok] - 2.5)) < 1e-9
    # errors
    nu = all_nu(est)
    assert code_of(RS.fractional_delay_error, est.H, 1, nu_cycles_per_sample=nu) == errors.BAD_ARGUMENT
    for bad in (math.inf, math.nan, "2", True, None):
        assert code_of(f, nu, bad) == errors.BAD_ARGUMENT
    for bad_nu in ([], [[0.1]], [0.6], [-0.1], [math.nan]):
        assert code_of(f, bad_nu) == errors.BAD_ARGUMENT
    assert code_of(f, nu, group_delay_method="cepstrum") == errors.BAD_ARGUMENT
    # a DFT length outside the rounding model: values given, bounds withheld (NaN), stated
    xq = impulse_period(60)
    est60 = periodic_estimate(xq, R.mock_fd(xq, FIR["odd5_delay_2"]))
    w = RS.fractional_delay_error(est60, 2, nu_cycles_per_sample=all_nu(est60))
    assert w.numerical_bound_status == RS.BOUND_WITHHELD and np.all(np.isnan(w.magnitude_error_numerical_bound))
    assert np.max(np.abs(w.phase_delay_error_samples[1:])) < 1e-9 and w.method == "phase-difference"
    # negative polarity is reported, and the delay is still read
    inv = periodic_estimate(xp, -R.mock_fd(xp, FIR["odd5_delay_2"]))
    wi = RS.fractional_delay_error(inv, 2, nu_cycles_per_sample=all_nu(inv))
    assert wi.dc_polarity == -1 and np.max(np.abs(wi.phase_delay_error_samples[1:])) < 1e-9


# ===================================================================================== N02: integer compensation

H7 = np.array([1.0, 6.0, 15.0, 20.0, 15.0, 6.0, 1.0]) / 32.0        # raw DC gain 2 = L
G5 = np.array([1.0, 4.0, 6.0, 4.0, 1.0]) / 16.0
G7 = np.array([1.0, 6.0, 15.0, 20.0, 15.0, 6.0, 1.0]) / 64.0


def _n02(g: np.ndarray, declared_residual: F, P: int = 64) -> dict:
    L = 2
    xp = impulse_period(P)
    est = periodic_estimate(xp, R.DEFECTS["N02"](xp, H7, g, L))
    nu = all_nu(est)
    fe = RS.fractional_delay_error(est, declared_residual, nu_cycles_per_sample=nu,
                                   group_delay_method="phase-difference")
    p_ref, m_first, p_bound = MR.round_trip_taps(H7, g, L, return_bound=True)
    d = R.round_trip_integer_compensation_samples(H7.size, g.size, L)
    href = K.fir_response(p_ref, nu, m_first - d)                     # the compensated round trip, exactly
    eps = (device_eps(est, R.round_trip_device_bound(H7, g, L, 0, IMPULSE)) + K.fir_response_error_bound(p_ref)
           + float(np.sum(p_bound)))
    _, t_pd, t_gd = propagate(est, eps, "phase-difference", 0.0)
    amp = np.real(href * np.exp(2j * np.pi * nu * float(declared_residual)))
    k = np.arange(est.bins)
    pos = est.phase_valid & (k > 0) & (np.abs(href) > 1e-6)
    ok_p, r_p = within(fe.phase_delay_error_samples, 0.0, fe.phase_delay_error_numerical_bound_samples + t_pd,
                       pos & (amp > 0))
    judged = np.isfinite(fe.group_delay_error_samples) & (np.abs(href) > 1e-6)
    ok_g, r_g = within(fe.group_delay_error_samples, 0.0, fe.group_delay_error_numerical_bound_samples + t_gd, judged)
    null_meas = np.abs(1.0 - est.H)
    ok_n, r_n = within(null_meas, np.abs(1.0 - href), fe.magnitude_error_numerical_bound + eps, est.magnitude_valid)
    return {"ok": ok_p and ok_g, "null_ok": ok_n, "fe": fe, "pos": pos, "ratios": (r_p, r_g, r_n),
            "null": null_meas, "nu": nu, "href": href}


def test_n02_integer_rounded_compensation_is_exposed_by_a_half_sample_error():
    rt = RS.round_trip(H7, G5, 2, h_j0_high_rate_samples=0, g_j0_high_rate_samples=0)
    assert rt.linear_phase and rt.delay_in_samples == F(5, 2)                 # half-sample round-trip latency
    d = R.round_trip_integer_compensation_samples(7, 5, 2)
    assert d == 3 and rt.delay_in_samples - d == F(-1, 2)
    bad = _n02(G5, F(0))                         # the device claims "compensated": declared residual delay 0
    assert not bad["ok"] and min(bad["ratios"][:2]) > 1e6
    pd = bad["fe"].phase_delay_error_samples[bad["pos"]]
    assert np.max(np.abs(np.abs(pd) - 0.5)) < 1e-9                            # alignment error: half a sample
    assert _n02(G5, F(-1, 2))["ok"]                                           # ... and exactly that
    assert bad["null_ok"], bad["ratios"]                                      # null residual = |1 - P e^{j 2 pi nu d}|
    lowband = (bad["nu"] > 0) & (bad["nu"] < 0.1)
    ideal = np.abs(1.0 - np.exp(-1j * np.pi * bad["nu"]))                     # |1 - e^{-j omega / 2}|, plan R4
    assert np.max(np.abs(bad["null"][lowband] / ideal[lowband] - 1.0)) < 0.15  # passband droop of the short filters
    # the same device is correct when the round-trip latency is a whole number of samples
    rt7 = RS.round_trip(H7, G7, 2, h_j0_high_rate_samples=0, g_j0_high_rate_samples=0)
    assert rt7.delay_in_samples == 3 == R.round_trip_integer_compensation_samples(7, 7, 2)
    good = _n02(G7, F(0))
    assert good["ok"] and good["null_ok"], good["ratios"]


# ===================================================================================== L: latency

def _sym(n: int, seed: int = 0) -> np.ndarray:
    """Generic exactly symmetric taps from a fixed formula (no coincidental equalities)."""
    v = [1.0 + math.fmod(math.sqrt(2.0) * (i + 1) * (seed + 1) + 0.37 * seed, 1.0) for i in range(n)]
    return np.array([v[min(i, n - 1 - i)] for i in range(n)])


def _recovery(taps, j0, L, M) -> RS.PrototypeRecovery:
    return RS.PrototypeRecovery(np.asarray(taps, dtype=np.float64), j0, F(1), tuple(range(M)), RS.PROTOTYPE_RECOVERED,
                                L=L, M=M)


def _same_record(lat: RS.LatencyRecord, ref: dict) -> bool:
    return all(isinstance(getattr(lat, f"latency_{u}"), F) and getattr(lat, f"latency_{u}") == ref[f"latency_{u}"]
               for u in MR.LATENCY_UNITS)


L1_CASES = [(3, 2, 97, -48), (3, 2, 97, 0), (2, 3, 64, 0), (2, 3, 65, -32), (4, 1, 129, 5), (1, 3, 48, -7),
            (5, 7, 10, 0), (160, 147, 1281, -640), (160, 147, 1280, 3), (1, 1, 1, 0)]


def _l1_holds() -> bool:
    for L, M, n, j0 in L1_CASES:
        lat = RS.latency(_recovery(_sym(n), j0, L, M), None, decl(L, M))
        ref = MR.linear_phase_prototype_latency(n, j0, L=L, M=M, fs_in_hz=FS_IN)
        if not (_same_record(lat, ref) and lat.status == RS.LATENCY_EXACT and lat.source == "prototype"
                and lat.latency_bound_s == 0 and lat.definition == "linear_phase_centre"):
            return False
    return True


def test_l1_prototype_latency_equals_the_reference_exactly_in_all_four_units():
    assert _l1_holds()
    assert RS.latency(_recovery(_sym(97), -48, 3, 2), None, decl(3, 2)).latency_s == 0      # centred: latency 0
    # through route A itself (impulse captures of the mock), not only a constructed record
    for name in ("5_7_hold", "8_3_linear", "3_2_sinc97"):
        rec, taps, j0, L, M, _, _ = T1._route_a(name)
        lat = RS.latency(rec, None, decl(L, M))
        if np.array_equal(taps, taps[::-1]):
            assert _same_record(lat, MR.linear_phase_prototype_latency(taps.size, j0, L=L, M=M, fs_in_hz=FS_IN))
        else:
            assert lat.status == RS.LATENCY_DC_GROUP_DELAY


def test_l2_non_symmetric_prototype_gives_the_exact_dc_group_delay_and_withheld_taps_are_refused():
    taps = np.array([0.3, 1.0, 0.45, -0.2, 0.05, 0.011])
    for L, M, j0 in ((3, 2, 0), (2, 3, -2), (1, 1, 4)):
        lat = RS.latency(_recovery(taps, j0, L, M), None, decl(L, M))
        exact = [F(float(v)) for v in taps]
        centroid = sum((j0 + i) * v for i, v in enumerate(exact)) / sum(exact)
        assert _same_record(lat, MR.latency_record(centroid, "high_rate_samples", L=L, M=M, fs_in_hz=FS_IN))
        assert lat.status == RS.LATENCY_DC_GROUP_DELAY and lat.definition == "dc_group_delay"
    d = decl(3, 2)
    withheld = taps.copy()
    withheld[2] = np.nan
    assert code_of(RS.latency, _recovery(withheld, 0, 3, 2), None, d) == errors.NOT_APPLICABLE
    assert code_of(RS.latency, _recovery([1.0, -1.0, 2.0, -2.0], 0, 3, 2), None, d) == errors.NOT_APPLICABLE
    assert code_of(RS.latency, _recovery(taps, 0, 2, 3), None, d) == errors.BAD_ARGUMENT        # other declaration
    assert code_of(RS.latency, None, None, d) == errors.BAD_ARGUMENT
    assert code_of(RS.latency, taps, None, d) == errors.BAD_ARGUMENT
    assert code_of(RS.latency, _recovery(taps, 0, 3, 2), None, (3, 2)) == errors.BAD_ARGUMENT


KS32 = V.kaiser_sinc(3, 97, 10.0, 0.45 / 3)[0]
KS32 = 0.5 * (KS32 + KS32[::-1])                                     # exactly symmetric declaration
T3 = ((3, 0.5, 0.3), (5, 0.25, -1.1), (6, 0.125, 2.0))


def _line_eps(case, ln) -> float:
    """The increment-1 total eps_abs of check C1 for one line (device + read + prediction, times 2)."""
    s_x = sum(abs(a) for _, a, _ in case.tones)
    habs = np.abs(case.taps)
    branch = max(math.fsum(habs[(np.arange(habs.size) + case.j0) % case.L == r]) for r in range(case.L))
    device = R.device_rounding_bound("mock_polyphase", case.taps, case.L, case.j0, case.tones)
    read = max(K._gamma(case.n_out + 16) * 2 * branch * s_x, ln.amplitude_numerical_bound)
    return 2.0 * (device + read + s_x * K.fir_response_error_bound(case.taps))


def _l3(j0: int, tones=T3, **kw):
    case = T1.LineCase(f"lat_{j0}", 3, 2, 32, tones, KS32, j0)
    ls, _ = T1._measure(case)
    d = decl(3, 2)
    lat = RS.latency(None, ls, d, stimulus_phases_rad=[p for _, _, p in tones], **kw)
    by = ls.by_bin()
    num = den = 0.0
    for b in lat.lines_used:
        c = int(by[b].frequency_hz * case.n_in / FS_IN)
        num += c * 0.5 * math.pi * _line_eps(case, by[b]) / by[b].amplitude_abs            # T5
        den += c * c
    tol_in = case.n_in * num / (2.0 * math.pi * den) + float(lat.latency_bound_s * FS_IN)
    exact = MR.linear_phase_prototype_latency(KS32.size, j0, L=3, M=2, fs_in_hz=FS_IN)["latency_in_samples"]
    P = float(lat.modulus_in_samples)
    dist = abs((lat.latency_in_samples - float(exact) + P / 2.0) % P - P / 2.0)             # circular distance
    return lat, dist, tol_in, case


def _l3_holds() -> bool:
    try:
        for j0 in (0, -47, -48, 13):
            lat, dist, tol, _ = _l3(j0)
            if not (dist <= tol and lat.modulus_in_samples == 64 and lat.status == RS.LATENCY_MODULO_PERIOD):
                return False
    except MeasurementError:
        return False
    return True


def test_l3_line_phase_latency_matches_the_exact_latency_modulo_the_period():
    assert _l3_holds()
    lat, dist, tol, case = _l3(0)
    assert tol < 1e-9 and lat.source == "line_phase" and len(lat.lines_used) == 3
    assert 0.0 <= lat.latency_in_samples < 64.0 and lat.latency_bound_s >= 0.0
    for u in MR.LATENCY_UNITS:                                    # the four C15 fields are one delay
        ref = MR.convert_delay(lat.latency_in_samples, "in_samples", u, L=3, M=2, fs_in_hz=FS_IN)
        assert abs(getattr(lat, f"latency_{u}") - ref) <= 2 * math.ulp(ref)
    # one tone: unique, modulo that tone's own period
    one, dist1, tol1, _ = _l3(0, tones=((5, 0.5, 0.7),))
    assert one.modulus_in_samples == F(64, 5) and dist1 <= tol1


def _l4_holds() -> bool:
    tones = ((3, 0.5, 0.3), (5, 0.25, -1.1))
    try:
        lat, dist, _, _ = _l3(0, tones=tones, phase_tolerance_rad=0.99 * math.pi / 4)
    except MeasurementError:
        return False
    if not (dist < 1e-9 and lat.modulus_in_samples == 64):
        return False
    try:
        _l3(0, tones=tones, phase_tolerance_rad=1.01 * math.pi / 4)
    except MeasurementError as e:
        return e.code == errors.LATENCY_AMBIGUOUS
    return False


def test_l4_uniqueness_boundary_model_failure_and_no_usable_line():
    assert _l4_holds()
    case = T1.LineCase("lat", 3, 2, 32, T3, KS32, 0)
    ls, _ = T1._measure(case)
    d = decl(3, 2)
    wrong = [0.3, -1.1 + 0.3, 2.0]
    assert code_of(RS.latency, None, ls, d, stimulus_phases_rad=wrong) == errors.LATENCY_MODEL_INVALID
    assert code_of(RS.latency, None, ls, d) == errors.BAD_ARGUMENT                          # no stimulus phases
    assert code_of(RS.latency, None, ls, d, stimulus_phases_rad=[0.3]) == errors.BAD_ARGUMENT
    assert code_of(RS.latency, None, ls, d, stimulus_phases_rad=wrong, phase_tolerance_rad=-1.0) == errors.BAD_ARGUMENT
    assert code_of(RS.latency, None, ls, decl(2, 3), stimulus_phases_rad=wrong) == errors.BAD_ARGUMENT
    assert code_of(RS.latency, _recovery(KS32, 0, 3, 2), ls, d) == errors.BAD_ARGUMENT      # two sources
    ks41 = V.kaiser_sinc(4, 129, 10.0, 0.45 / 4)
    dc = T1.LineCase("dc_only", 4, 1, 16, ((0, 0.5, 0.0),), *ks41)
    ls_dc, _ = T1._measure(dc)
    assert code_of(RS.latency, None, ls_dc, decl(4, 1), stimulus_phases_rad=[0.0]) == errors.LATENCY_AMBIGUOUS


def test_l5_rational_round_trip_latency_adds_exactly():
    h, g = _sym(97, 1), _sym(64, 2)                      # 3/2 with h, then 2/3 with g: one high rate, 3 fs_in
    d1, d2 = decl(3, 2), RS.declare_ratio(FS_IN * 3 / 2, FS_IN, max_ratio_denominator=1000)
    assert (d2.L, d2.M) == (2, 3) and d2.fs_high_rate_hz == d1.fs_high_rate_hz
    for hj, gj in ((0, 0), (-48, 0), (5, -31)):
        a, b = RS.latency(_recovery(h, hj, 3, 2), None, d1), RS.latency(_recovery(g, gj, 2, 3), None, d2)
        assert _same_record(a, MR.linear_phase_prototype_latency(97, hj, L=3, M=2, fs_in_hz=FS_IN))
        assert _same_record(b, MR.linear_phase_prototype_latency(64, gj, L=2, M=3, fs_in_hz=FS_IN * 3 / 2))
        tau = F(2 * hj + 96, 2) + F(2 * gj + 63, 2)      # high-rate samples
        assert a.latency_s + b.latency_s == tau / (3 * FS_IN)
        assert a.latency_out_samples + b.latency_in_samples == tau / 2      # both at the intermediate rate
        assert a.latency_in_samples + b.latency_out_samples == tau / 3      # both at fs_in: the round-trip delay


# ===================================================================================== R: round trips

ORIGINS = ((0, 0), (1, 0), (0, 2), (-3, 1))


def _r_grid(max_L: int = 6, max_len: int = 12):
    for L in range(1, max_L + 1):
        for nh in range(1, max_len + 1):
            for ng in range(1, max_len + 1):
                for hj, gj in ORIGINS:
                    yield L, nh, ng, hj, gj


def _r_counts(max_L: int = 6, max_len: int = 12) -> dict:
    out = {"cases": 0, "empty": 0, "tap_failures": 0, "rule_disagreements": 0, "linear": 0, "single": 0}
    for L, nh, ng, hj, gj in _r_grid(max_L, max_len):
        h, g = _sym(nh, 1), _sym(ng, 2)
        try:
            p_ref, m_first, b_ref = MR.round_trip_taps(h, g, L, h_j0=hj, g_j0=gj, return_bound=True)
        except ValueError:
            out["empty"] += 1
            if code_of(RS.round_trip, h, g, L, h_j0_high_rate_samples=hj,
                       g_j0_high_rate_samples=gj) != errors.BAD_ARGUMENT:
                out["rule_disagreements"] += 1
            continue
        out["cases"] += 1
        rt = RS.round_trip(h, g, L, h_j0_high_rate_samples=hj, g_j0_high_rate_samples=gj)
        if not (rt.taps.size == p_ref.size and rt.first_tap_in_samples == m_first
                and rt.j0_high_rate_samples == m_first * L and np.all(np.abs(rt.taps - p_ref) <= rt.taps_bound + b_ref)):
            out["tap_failures"] += 1
        rule = MR.round_trip_linear_phase(nh, ng, L, h_j0=hj, g_j0=gj)
        if not (rt.linear_phase == rule["linear_phase"] and rt.single_tap == rule["single_tap"]
                and rt.delay_in_samples == rule["delay_in_samples"]
                and rt.nominal_delay_in_samples == rule["nominal_delay_in_samples"]):
            out["rule_disagreements"] += 1
        out["linear"] += rt.linear_phase
        out["single"] += rt.single_tap
    return out


def test_r1_r2_round_trip_taps_and_linear_phase_rule_on_the_exhaustive_grid():
    c = _r_counts()
    assert c["tap_failures"] == 0 and c["rule_disagreements"] == 0, c
    assert c["cases"] + c["empty"] == 6 * 12 * 12 * 4 and c["cases"] > 3000
    assert 0 < c["single"] < c["linear"] < c["cases"]              # both classes and the exception are exercised
    print("\nround-trip grid:", c)


def _r1_holds() -> bool:
    c = _r_counts(3, 6)
    return c["tap_failures"] == 0


def _r2_holds() -> bool:
    c = _r_counts(4, 6)
    return c["rule_disagreements"] == 0


def test_r3_integer_round_trips_matched_mismatched_single_tap_and_non_symmetric():
    k2, k4 = V.kaiser_sinc(2, 33, 8.0, 0.22), V.kaiser_sinc(4, 65, 8.0, 0.11)
    shapes = [("2x matched", 2, k2[0], k2[0], 0, 0), ("2x mismatched", 2, k2[0], _sym(20, 3), 0, 0),
              ("2x centred", 2, k2[0], k2[0], k2[1], k2[1]), ("4x matched", 4, k4[0], k4[0], 0, 0),
              ("4x mismatched", 4, k4[0], _sym(31, 4), 0, 0), ("4x single tap", 4, _sym(2, 1), _sym(2, 2), 0, 0),
              ("4x single tap late", 4, _sym(2, 1), _sym(2, 2), 3, 3)]
    for name, L, h, g, hj, gj in shapes:
        h, g = 0.5 * (h + h[::-1]), 0.5 * (g + g[::-1])
        rt = RS.round_trip(h, g, L, h_j0_high_rate_samples=hj, g_j0_high_rate_samples=gj)
        rule = MR.round_trip_linear_phase(h.size, g.size, L, h_j0=hj, g_j0=gj)
        assert (rt.linear_phase, rt.single_tap, rt.delay_in_samples) == \
            (rule["linear_phase"], rule["single_tap"], rule["delay_in_samples"]), name
        assert rt.passband_figure is None and "verdict" in rt.content
    assert RS.round_trip(k2[0], k2[0], 2, h_j0_high_rate_samples=k2[1], g_j0_high_rate_samples=k2[1]
                         ).delay_in_samples == 0
    single = RS.round_trip(_sym(2, 1), _sym(2, 2), 4, h_j0_high_rate_samples=3, g_j0_high_rate_samples=3)
    assert single.single_tap and single.delay_in_samples == 2 and single.nominal_delay_in_samples == F(7, 4)
    # a non-symmetric g: not linear phase, and the delay is withheld (None), not a number
    skew = np.array([0.3, 1.0, 0.45, -0.2, 0.05])
    ns = RS.round_trip(H7, skew, 2, h_j0_high_rate_samples=0, g_j0_high_rate_samples=0)
    assert not ns.linear_phase and ns.delay_in_samples is None and ns.symmetry_residual_max_abs > 1e-3
    # errors
    kw = dict(h_j0_high_rate_samples=0, g_j0_high_rate_samples=0)
    assert code_of(RS.round_trip, H7, G5, 0, **kw) == RS.RESAMPLE_RATIO_INVALID
    assert code_of(RS.round_trip, H7, G5, 2.0, **kw) == RS.RESAMPLE_RATIO_INVALID
    assert code_of(RS.round_trip, [], G5, 2, **kw) == errors.BAD_ARGUMENT
    assert code_of(RS.round_trip, H7.reshape(1, -1), G5, 2, **kw) == errors.BAD_ARGUMENT
    assert code_of(RS.round_trip, H7, [1.0, math.inf], 2, **kw) == errors.NON_FINITE
    assert code_of(RS.round_trip, H7, G5, 2, h_j0_high_rate_samples=0.5, g_j0_high_rate_samples=0) == errors.BAD_ARGUMENT
    assert code_of(RS.round_trip, [1.0], [1.0], 4, h_j0_high_rate_samples=1,
                   g_j0_high_rate_samples=0) == errors.BAD_ARGUMENT                       # no tap in the support


def test_r4_round_trip_passband_magnitude_is_reported_and_enclosed_but_not_judged():
    h, hj = V.kaiser_sinc(2, 33, 8.0, 0.22)
    band = (F(0), F(1, 5))
    rt = RS.round_trip(h, h / 2.0, 2, h_j0_high_rate_samples=hj, g_j0_high_rate_samples=hj, passband=band)
    fig = rt.passband_figure
    assert fig is not None and fig.kind == "passband" and fig.status == RS.BAND_CERTIFIED
    p_ref, m_first, b_ref = MR.round_trip_taps(h, h / 2.0, 2, h_j0=hj, g_j0=hj, return_bound=True)
    nus = [band[0] + (band[1] - band[0]) * F(i, 2000) for i in range(2001)]
    dense = np.abs(K.fir_response(p_ref, nus, m_first)) ** 2
    e = K.fir_response_error_bound(p_ref) + float(np.sum(b_ref)) + float(np.sum(rt.taps_bound))
    slack = 2.0 * np.sqrt(dense) * e + e * e
    assert np.all(dense - slack <= fig.certified_upper_power) and np.all(dense + slack >= fig.certified_lower_power)
    assert fig.refined_min_db <= fig.refined_max_db and math.isfinite(fig.certified_bound_db)
    # R3-3 is a proposal: the figure is a reported field; nothing in the record judges it
    assert not any(hasattr(rt, name) for name in ("verdict", "passed", "status"))
    print(f"\nround-trip passband 0..0.2: {fig.refined_min_db:.6f} .. {fig.refined_max_db:.6f} dB re 1, "
          f"certified ripple <= {fig.certified_bound_db:.3e} dB")


# ===================================================================================== U: batched unplanned bins

def _weyl_noise(n: int, scale: float) -> np.ndarray:
    return scale * (np.mod(np.arange(1, n + 1) * 0.6180339887498949, 1.0) - 0.5)


def test_u1_component_lines_beyond_1022_output_samples_matches_the_reference_per_line():
    case = T1.LineCase("poly_3_2_sinc_n1056", 3, 2, 352, T3, *V.kaiser_sinc(3, 97, 10.0, 0.45 / 3))
    assert case.n_out == 1056 > 1022
    ls, plan = T1._measure(case)
    res = T1._per_line(case, ls, plan)                     # asserts every bin 0 .. N_out/2 present exactly once
    assert not [(b, k) for b, k, st, _ in res if st == "fail"]
    assert all(st == "pass" for _, _, st, ln in res if ln.contributor_kinds == ("intended",))
    sizes = ls.numerical["unplanned"]["batch_sizes"]
    assert len(sizes) == 2 and sum(sizes) == ls.numerical["unplanned"]["union_bound_lines"] == 529 - 9
    assert max(sizes) <= config.active().method("lines", "max_lines")
    assert {ln.status for ln in ls.lines if ln.kind == "unplanned"} == {RS.DETECTION_WITHHELD}


def _u2_holds() -> bool:
    case = T1.LINE_CASES["poly_3_2_sinc"]
    d = decl(case.L, case.M)
    plan = RS.plan_converter_stimulus(d, [c for c, _, _ in case.tones], case.u)
    noise = _weyl_noise(4096, 1e-6)
    # the capture carries the same declared deterministic sequence (another stretch of it): every batch then holds
    # content above the rounding level (see test_u2_limitation_... for the noise-free case)
    base = case.capture(None, 0) + _weyl_noise(4096 + case.n_out, 1e-6)[4096:]
    sigma = float(np.std(noise, ddof=1))
    planned = {c.output_bin for c in plan.components}
    target = next(b for b in range(1, case.n_out // 2) if b not in planned)
    n = np.arange(case.n_out)
    original = RS._max_lines_per_fit
    seen = set()
    try:
        for T in range(4, 62, 2):                         # the statistic of the added line crosses both thresholds
            amp = sigma * math.sqrt(2.0 * T / case.n_out)
            y = base + amp * np.cos(2.0 * np.pi * target * n / case.n_out + 0.4)
            RS._max_lines_per_fit = original
            one = RS.component_lines(y, plan, d, settle_out_samples=0, noise_reference=noise, weights="rectangular")
            RS._max_lines_per_fit = lambda: 5
            many = RS.component_lines(y, plan, d, settle_out_samples=0, noise_reference=noise, weights="rectangular")
            if [ln.output_bin for ln in many.lines] != list(range(case.n_out // 2 + 1)):
                return False
            if "batches" not in many.numerical["unplanned"] or "batches" in one.numerical["unplanned"]:
                return False
            for a, b in zip(one.lines, many.lines):
                if (a.status, a.detected, a.kind) != (b.status, b.detected, b.kind):
                    return False
                if abs(a.amplitude_complex - b.amplitude_complex) > a.amplitude_numerical_bound + \
                        b.amplitude_numerical_bound:
                    return False
            seen.add(one.by_bin()[target].status)
    finally:
        RS._max_lines_per_fit = original
    return seen == {RS.BELOW_NOISE_FLOOR, RS.BLACK_BOX_ANOMALY}       # both sides of the detection threshold


def test_u2_batches_give_the_single_fit_and_the_union_bound_over_all_unplanned_bins():
    assert _u2_holds()


def test_u2_limitation_a_batch_at_the_rounding_level_beside_a_lone_line_is_refused_not_misreported():
    """Finding of the first run (Status section). In a noise-free capture a batch that holds only rounding-level
    content, beside another batch with a real unexplained line, fails the relative refinement test of
    ``analysis.lines`` (the line leaks into the batch at the rounding level, which is large against a batch of
    1e-17). The error is raised; no value is reported. The single fit of increment 1 is not affected."""
    case = T1.LINE_CASES["poly_3_2_sinc"]
    d = decl(case.L, case.M)
    plan = RS.plan_converter_stimulus(d, [c for c, _, _ in case.tones], case.u)
    planned = {c.output_bin for c in plan.components}
    target = next(b for b in range(1, case.n_out // 2) if b not in planned)
    y = case.capture(None, 0) + 1e-7 * np.cos(2.0 * np.pi * target * np.arange(case.n_out) / case.n_out)
    kw = dict(settle_out_samples=0, noise_reference=_weyl_noise(4096, 1e-6), weights="rectangular")
    one = RS.component_lines(y, plan, d, **kw)
    assert abs(one.by_bin()[target].amplitude_abs - 1e-7) < 1e-12
    original = RS._max_lines_per_fit
    RS._max_lines_per_fit = lambda: 5
    try:
        assert code_of(RS.component_lines, y, plan, d, **kw) == errors.ILL_CONDITIONED
    finally:
        RS._max_lines_per_fit = original


def test_u_limits_that_are_not_lifted_are_still_refused():
    d = decl(3, 2)
    plan = RS.plan_converter_stimulus(d, [1, 2], 21)                 # N_out = 63 < min_samples = 64
    y = R.mock_polyphase(R.tone_input(42, [(1, 0.5, 0.0), (2, 0.25, 0.0)]), *V.kaiser_sinc(3, 97, 10.0, 0.15), 3, 2, 63)
    assert code_of(RS.component_lines, y, plan, d, settle_out_samples=0, noise_reference=None,
                   weights="rectangular") == errors.TOO_SHORT
    assert RS._unplanned_batches(list(range(512)), 512) == [list(range(512))]
    b = RS._unplanned_batches(list(range(513)), 512)
    assert [len(v) for v in b] == [257, 256] and sum(b, []) == list(range(513))
    assert RS._unplanned_batches([], 512) == []


# ===================================================================================== N10, heritage

def test_n10_read_position_jitter_fails_the_unplanned_line_check_and_is_never_classified():
    base = T1.LINE_CASES["heritage_H03_linear_rho_3_8"]
    case = T1.LineCase("n10", 8, 3, 10, base.tones, base.taps, base.j0,
                       render=lambda x: R.DEFECTS["N10"](x, R.linear_exact, 1, 3, 8, 80, F(610, 987), F(1, 64)))
    ls, plan = T1._measure(case)
    res = T1._per_line(case, ls, plan)
    assert any(st == "fail" and ln.kind == "unplanned" for _, _, st, ln in res)
    unplanned = [ln for ln in ls.lines if not ln.contributors]
    assert unplanned and all(ln.kind == "unplanned" and ln.kind not in RS.COMPONENT_KINDS for ln in unplanned)
    assert all(ln.status == RS.DETECTION_WITHHELD and ln.detected is None for ln in unplanned)  # withheld, not absent
    assert T1._c1_holds(base)                                   # the same playback without jitter passes
    # AC-RS-6 is not claimed for N10: its named status belongs to interface 2.7, which is not implemented
    assert not hasattr(RS, "time_varying_tracks")


def _per_line_widened(case, ls, plan, extra: float):
    pred = T1._predicted(case)
    fir = K.fir_response_error_bound(case.taps)
    amp = {t: abs(a) for t, (_, a, _) in enumerate(case.tones)}
    out = []
    for ln in ls.lines:
        e_ref = math.fsum(amp[t] / case.L * fir for t, _ in ln.contributors) if ln.output_bin in pred else 0.0
        res = MR.per_line_check(ln.amplitude_complex, pred.get(ln.output_bin), eps_rel=T1.EPS_REL,
                                eps_abs_reference=e_ref, eps_abs_measurement=_line_eps(case, ln) - e_ref + extra)
        out.append((res["status"], ln))
    return out


def test_heritage_h01_h04_h05_are_measured_against_their_declared_models_and_never_classed_as_defects():
    assert {"H01", "H04", "H05"} <= set(R.HERITAGE) and not set(R.HERITAGE) & set(R.DEFECTS)
    assert not set(R.HERITAGE.values()) & set(R.DEFECTS.values())
    assert {"N02", "N07", "N08", "N10"} <= set(R.DEFECTS)
    tones = ((1, 0.5, 0.3), (3, 0.25, -1.1), (6, 0.125, 2.0))
    hold4 = R.hold_prototype(4)
    h01 = T1.LineCase("H01", 4, 1, 16, tones, *hold4, render=lambda x: R.HERITAGE["H01"](x, 4))
    h04 = T1.LineCase("H04", 4, 1, 16, tones, *hold4, render=lambda x: R.HERITAGE["H04"](x, 4))
    assert T1._c1_holds(h01) and T1._c1_holds(h04)
    a, _ = T1._measure(h01)
    b, _ = T1._measure(h04)
    # H04: one capture, one characterisation: identical values; the measurement has no profile argument at all
    assert h01.capture().tobytes() == h04.capture().tobytes()
    assert [ln.amplitude_complex for ln in a.lines] == [ln.amplitude_complex for ln in b.lines]
    assert [ln.status for ln in a.lines] == [ln.status for ln in b.lines]
    for fn in (RS.component_lines, RS.latency, RS.round_trip, RS.fractional_delay_error):
        assert not any("profile" in name for name in inspect.signature(fn).parameters)
    images = [ln for ln in a.lines if ln.kind in ("image", "folded_image")]
    assert images and max(ln.amplitude_abs for ln in images) > 1e-2          # strong images: measured, not judged
    # H05: declared bit depth 12; tolerance widened by the declared step q = 2^-(b-1) (note, reading 11)
    bits = 12
    lin8 = R.linear_prototype(8)
    t5 = ((1, 0.5, 0.3), (2, 0.25, -1.1), (4, 0.125, 2.0))
    h05 = T1.LineCase("H05", 8, 3, 10, t5, *lin8, render=lambda x: R.HERITAGE["H05"](x, 3, 8, 80, bits))
    ls, plan = T1._measure(h05)
    res = _per_line_widened(h05, ls, plan, 2.0 ** -(bits - 1))
    assert not [ln.output_bin for st, ln in res if st == "fail"]
    assert any(st == "fail" for st, _ in _per_line_widened(h05, ls, plan, 0.0))     # the quantiser is really there
    y, clean = h05.capture(), R.heritage_linear_playback(R.tone_input(30, list(t5)), 3, 8, 80)
    assert np.max(np.abs(y - clean)) <= 2.0 ** -bits
    for record in (a, b, ls):
        assert {ln.status for ln in record.lines} <= MEASUREMENT_STATUSES
        assert all(ln.kind == "unplanned" for ln in record.lines if not ln.contributors)
        assert not any(hasattr(record, name) for name in ("verdict", "passed", "defect"))
    src = (T1.SRC / "analysis" / "resampling.py").read_text(encoding="utf-8")
    assert "HERITAGE" not in src and "DEFECTS" not in src


# ===================================================================================== module rules

def test_import_boundary_error_codes_and_increment_1_signatures_are_kept():
    names = T1._imports(T1.SRC / "analysis" / "resampling.py")
    assert not any(n.startswith(("dsp_lab.reference", "dsp_lab.signals", "dsp_lab.runner", "scipy")) for n in names)
    sig = T1.SRC / "signals" / "resamplers.py"
    assert set(T1._imports(sig)) <= {"__future__", "math", "fractions", "typing", "numpy"}
    assert RS.PROPOSED_ERROR_CODES == ("RESAMPLE_RATIO_INVALID", "RESAMPLE_PLAN_INFEASIBLE",
                                       "RESAMPLE_PHASE_COVERAGE_INSUFFICIENT")
    assert not any(hasattr(errors, c) for c in RS.PROPOSED_ERROR_CODES)          # still module constants
    for code in ("LATENCY_AMBIGUOUS", "LATENCY_MODEL_INVALID", "NOT_APPLICABLE", "NON_STATIONARY", "NON_FINITE"):
        assert hasattr(errors, code)
    p = inspect.signature(RS.component_lines).parameters
    assert list(p) == ["capture", "plan", "decl", "settle_out_samples", "noise_reference", "weights"]
    assert list(inspect.signature(RS.latency).parameters)[:3] == ["recovery", "lines", "decl"]
    assert list(inspect.signature(RS.round_trip).parameters)[:5] == ["h", "g", "L", "h_j0_high_rate_samples",
                                                                      "g_j0_high_rate_samples"]
    assert list(inspect.signature(RS.fractional_delay_error).parameters)[:3] == ["transfer", "delay_samples",
                                                                                  "nu_cycles_per_sample"]
    rec = RS.latency(_recovery(_sym(9), 0, 3, 2), None, decl(3, 2))
    for u in MR.LATENCY_UNITS:                                   # the four C15 fields are always present
        assert hasattr(rec, f"latency_{u}")
    assert hasattr(rec, "latency_bound_s") and rec.time_origin == RS.TIME_ORIGIN


# ===================================================================================== mutations of the production code

_ORIG_CANDIDATES = RS._consistent_candidates
_ORIG_BATCHES = RS._unplanned_batches
_ORIG_DELAY = RS._declared_delay


def _positions_off_by_one(s, e, L):
    return [m * L + 1 for m in range(-((-s) // L), e // L + 1) if m * L + 1 <= e]


MUTANTS = [
    ("latency_in_and_out_samples_swapped", "_latency_fields",
     lambda tau, d: (tau / d.M, tau / d.L, tau, tau / d.fs_high_rate_hz), _l1_holds),
    ("prototype_centre_without_j0", "_prototype_centre", lambda j0, n: F(n - 1, 2), _l1_holds),
    ("stimulus_phase_ignored", "_stimulus_phase", lambda phases, tone: 0.0, _l3_holds),
    ("ambiguity_test_disabled", "_consistent_candidates", lambda c, used, n: _ORIG_CANDIDATES(c, used, n)[:1],
     _l4_holds),
    ("round_trip_nominal_delay_for_a_single_tap", "_round_trip_delay", lambda mf, ml, s, e, L: F(s + e, 2 * L),
     _r2_holds),
    ("decimation_phase_off_by_one", "_round_trip_positions", _positions_off_by_one, _r1_holds),
    ("rotation_with_the_wrong_sign", "_rotation_turns",
     lambda k, D, N: (-F(k) * D / N) - math.floor(-F(k) * D / N), _f1_holds),
    ("delay_offset_by_one_sample", "_declared_delay", lambda d: _ORIG_DELAY(d) + 1, _f1_holds),
    ("magnitude_error_without_minus_one", "_magnitude_error", lambda mag: mag, _f1_holds),
    ("masked_bin_returned_as_zero", "_withheld", lambda v, keep: np.where(keep, v, 0.0), _f4_masked_holds),
    ("batch_union_bound_not_restored", "_union_detected", lambda det, n_all: det["detected"], _u2_holds),
    ("one_batch_dropped", "_unplanned_batches",
     lambda bins, limit: (lambda b: b[:-1] if len(b) > 1 else b)(_ORIG_BATCHES(bins, limit)), _u2_holds),
]


@pytest.mark.parametrize("name,attr,mutant,check", MUTANTS, ids=[m[0] for m in MUTANTS])
def test_production_mutation_is_detected(name, attr, mutant, check, monkeypatch):
    assert check(), "the check must hold on the unmodified production code"
    monkeypatch.setattr(RS, attr, mutant)
    try:
        survived = check()
    except (MeasurementError, AssertionError, KeyError, IndexError, ValueError):
        survived = False
    assert not survived, f"mutant {name} survives its named check"
