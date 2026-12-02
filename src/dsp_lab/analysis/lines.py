"""Spectral line measurement at known exact frequencies (M2.3 Stage B; contract C19).

Normative definition: docs/M2_3_STAGE_B_PREREGISTRATION.md section 1 (committed before this module). Production
module owned by the integration authority (C13). It measures; it never judges: no verdict is produced here (verdicts
belong to lab cases and to the evaluation layer), and dsp_lab.runner and dsp_lab.reference are never imported.

Signal model (C3: cosine phase, peak amplitude, frame origin n = 0 at the first analysed sample):

    x[n] = sum_k Re{c_k exp(j 2 pi f_k n / fs)} + e[n],    n = 0 .. N-1,

with f_k exact rationals in [0, fs/2] (observed frequencies, folded by Stage A, dsp_lab.analysis.folding) and fs an
exact rational. An interior line has regressors cos(theta) and -sin(theta) with c = a + jb; DC and Nyquist have one real
regressor (1 and (-1)^n) and report a signed real value (C16). theta_n = 2 pi ((p n) mod q) / q for f/fs = p/q, reduced
exactly in integer arithmetic (P12).

Estimator: weighted least squares by Householder QR of diag(sqrt w) X ('rectangular' w = 1; 'hann'
w_n = sin^2(pi (n + 1/2) / N)), numerical rank and condition number from the singular values of R, iterative
refinement recorded. Covariance under white noise: sigma^2 B B^T with B = (X^T W X)^-1 X^T W (sandwich). Noise level:
a noise reference (nu = N_ref - 1) or the residual with the exact unbiased denominator d = N - 2p + tr(GS) and the
Satterthwaite dof nu = d^2 / (N - 2p + tr((GS)^2)), G = B B^T, S = X^T X (provisional, M2.6 round 3).

Per line: estimate, covariance block, delta-method uncertainties and interval (flagged low_snr below the configured
ratio), the unknown-phase statistic theta_i^T Sigma_ii^-1 theta_i against F(k_i, nu) with the union bound over the M
lines ('detected' is statistical evidence, not an acceptance verdict), and resolution: a pair whose largest canonical
correlation under the design-only covariance (pre-registration amendment 1) exceeds max_line_correlation is
not_separately_resolvable and its detection decision is withheld (None).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Iterable, Sequence

import numpy as np
from scipy import linalg as sla
from scipy import stats

from dsp_lab import config, errors
from dsp_lab.analysis import folding
from dsp_lab.errors import MeasurementError

METHOD_ID = "spectrum.lines"
METHOD_REVISION = 1

WEIGHTINGS = ("rectangular", "hann")
RESOLVED, NOT_RESOLVABLE = "resolved", "not_separately_resolvable"
OK, UNMODELLED = "ok", "unmodelled_content_suspected"
_INT64_SAFE = 1 << 62


@dataclass(frozen=True)
class LineRequest:
    """A line to measure: its exact observed frequency (Hz) and a label (for example the Stage A contributions)."""
    frequency: Fraction
    label: str


def request(f: Any, label: str = "") -> LineRequest:
    return LineRequest(folding.rational(f, "line frequency"), str(label))


def requests_from_lines(lines: Iterable[folding.Line]) -> list[LineRequest]:
    """Requests from Stage A folded lines (one per observed frequency; collisions already summed there)."""
    out = []
    for ln in lines:
        lab = " + ".join(c["origin"] for c in ln.contributions)
        out.append(LineRequest(ln.observed, lab))
    return out


def weights(name: str, n: int) -> np.ndarray:
    """Weighting sequence of the contract: rectangular w = 1; hann w_n = sin^2(pi (n + 1/2) / N)."""
    if name == "rectangular":
        return np.ones(n)
    if name == "hann":
        return np.sin(np.pi * (np.arange(n) + 0.5) / n) ** 2
    raise MeasurementError(errors.BAD_ARGUMENT, f"unknown weighting {name!r}; one of {WEIGHTINGS}")


def _phase_index(f: Fraction, fs: Fraction, n: int) -> tuple[np.ndarray, int]:
    """k_n = (p n) mod q for f/fs = p/q, exactly; theta_n = 2 pi k_n / q."""
    r = f / fs
    p, q = r.numerator % r.denominator, r.denominator
    idx = np.arange(n, dtype=np.int64)
    if p * max(n - 1, 0) < _INT64_SAFE:
        return (p * idx) % q, q
    return np.array([(p * i) % q for i in range(n)], dtype=object).astype(np.float64), q   # exact in Python ints


def _kind(f: Fraction, fs: Fraction) -> str:
    if f == 0:
        return folding.DC
    return folding.NYQUIST if 2 * f == fs else folding.INTERIOR


def design_matrix(n: int, fs: Any, freqs: Sequence[Any]) -> tuple[np.ndarray, list[tuple[int, str]], list[str]]:
    """Regressors of C19 with exact phase reduction: (X, columns as (line index, 'a'|'b'), kinds)."""
    fs = folding.rational(fs, "sample rate")
    cols, meta, kinds = [], [], []
    for i, f in enumerate(freqs):
        f = folding.rational(f, "line frequency")
        kind = _kind(f, fs)
        kinds.append(kind)
        if kind == folding.DC:
            cols.append(np.ones(n))
            meta.append((i, "a"))
        elif kind == folding.NYQUIST:
            cols.append(1.0 - 2.0 * (np.arange(n) % 2))
            meta.append((i, "a"))
        else:
            k, q = _phase_index(f, fs, n)
            th = 2.0 * np.pi * (np.asarray(k, dtype=np.float64) / q)
            cols += [np.cos(th), -np.sin(th)]
            meta += [(i, "a"), (i, "b")]
    return np.column_stack(cols) if cols else np.zeros((n, 0)), meta, kinds


@dataclass
class LineMeasurement:
    """Measurement record (no verdict)."""
    fs: Fraction
    n: int
    weighting: str
    lines: list[dict[str, Any]]
    pairs: list[dict[str, Any]]
    numerical: dict[str, Any]
    noise: dict[str, Any]
    model_check: dict[str, Any] | None
    status: str
    settings: dict[str, Any]
    theta: np.ndarray = field(repr=False)
    covariance: np.ndarray = field(repr=False)
    columns: list[tuple[int, str]] = field(repr=False)
    residual: np.ndarray = field(repr=False)

    def summary(self) -> dict[str, Any]:
        return {"method": {"id": METHOD_ID, "revision": METHOD_REVISION}, "fs_hz": str(self.fs), "n": self.n,
                "weighting": self.weighting, "status": self.status, "lines": self.lines, "pairs": self.pairs,
                "numerical": self.numerical, "noise": self.noise, "model_check": self.model_check,
                "settings": self.settings,
                "content": "measurement only: no acceptance verdict (contract C19)"}


def canonical_correlations(G: np.ndarray, meta: list[tuple[int, str]], nlines: int) -> np.ndarray:
    """rho[i, j] = largest canonical correlation between the coefficients of lines i and j under covariance G:
    the largest singular value of L_i^-1 G_ij L_j^-T with G_ii = L_i L_i^T (pre-registration amendment 1)."""
    idx = [[k for k, (li, _) in enumerate(meta) if li == i] for i in range(nlines)]
    chol = [np.linalg.cholesky(G[np.ix_(c, c)]) for c in idx]
    rho = np.zeros((nlines, nlines))
    for i in range(nlines):
        for j in range(i + 1, nlines):
            m = sla.solve_triangular(chol[i], G[np.ix_(idx[i], idx[j])], lower=True)
            m = sla.solve_triangular(chol[j], m.T, lower=True).T
            rho[i, j] = rho[j, i] = min(1.0, float(np.linalg.svd(m, compute_uv=False)[0]))
    return rho


def _settings(weighting: str | None) -> dict[str, Any]:
    c = config.active()
    keys_v = ("false_alarm_probability", "max_line_correlation", "max_condition_number", "rank_rtol",
              "refinement_tolerance_rel", "model_check_alpha", "min_samples", "low_snr_ratio")
    keys_m = ("weighting", "ci_level", "max_lines", "max_refinement_steps")
    s = {k: c.validity("lines", k) for k in keys_v} | {k: c.method("lines", k) for k in keys_m}
    if weighting is not None:
        s["weighting"] = weighting
    s["configuration"] = {"version": c.version, "sha256": c.sha256}
    return s


def _check_signal(a: Any, name: str, min_n: int) -> np.ndarray:
    x = np.asarray(a, dtype=np.float64)
    if x.ndim != 1:
        raise MeasurementError(errors.BAD_ARGUMENT, f"{name} must be one-dimensional")
    if not np.all(np.isfinite(x)):
        raise MeasurementError(errors.NON_FINITE, f"{name} contains non-finite samples")
    if x.size < min_n:
        raise MeasurementError(errors.TOO_SHORT, f"{name} has {x.size} samples; at least {min_n} are required",
                               n=int(x.size), min_samples=min_n)
    return x


def _close_pairs(A: np.ndarray, meta: list[tuple[int, str]], top: int = 3) -> list[dict[str, Any]]:
    g = A.T @ A
    d = np.sqrt(np.maximum(np.diag(g), 1e-300))
    c = np.abs(g / np.outer(d, d))
    out = {}
    for i in range(len(meta)):
        for j in range(i + 1, len(meta)):
            li, lj = meta[i][0], meta[j][0]
            if li != lj:
                out[(li, lj)] = max(out.get((li, lj), 0.0), float(c[i, j]))
    return [{"lines": list(k), "column_cosine": v} for k, v in sorted(out.items(), key=lambda kv: -kv[1])[:top]]


def measure(x: Any, fs: Any, requests: Sequence[LineRequest | Any], *, noise: Any = None,
            weighting: str | None = None) -> LineMeasurement:
    """Measure the requested lines in x (contract C19). ``noise``: a noise-only capture for sigma^2 (otherwise the
    residual is used). ``weighting`` overrides method_defaults.lines.weighting."""
    st = _settings(weighting)
    if st["weighting"] not in WEIGHTINGS:
        raise MeasurementError(errors.BAD_ARGUMENT, f"unknown weighting {st['weighting']!r}; one of {WEIGHTINGS}")
    x = _check_signal(x, "signal", int(st["min_samples"]))
    if noise is not None:
        noise = _check_signal(noise, "noise reference", int(st["min_samples"]))
    fs = folding.rational(fs, "sample rate")
    if fs <= 0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"sample rate must be positive, got {fs}")
    reqs = [r if isinstance(r, LineRequest) else request(r) for r in requests]
    if not reqs:
        raise MeasurementError(errors.BAD_ARGUMENT, "no line requested")
    if len(reqs) > int(st["max_lines"]):
        raise MeasurementError(errors.BAD_ARGUMENT, f"{len(reqs)} lines requested; at most {st['max_lines']}")
    freqs = [r.frequency for r in reqs]
    for f in freqs:
        if f < 0 or 2 * f > fs:
            raise MeasurementError(errors.BAD_ARGUMENT, f"line frequency {f} Hz is outside [0, fs/2]; fold it first "
                                                        "(dsp_lab.analysis.folding)", frequency=str(f))
    if len(set(freqs)) != len(freqs):
        dup = sorted({str(f) for f in freqs if freqs.count(f) > 1})
        raise MeasurementError(errors.BAD_ARGUMENT, f"duplicated line frequencies {dup}: coincident contributions must "
                                                    "be summed coherently by Stage A (folding.lines) first")
    n = x.size
    X, meta, kinds = design_matrix(n, fs, freqs)
    p = X.shape[1]
    if p >= n:
        raise MeasurementError(errors.INSUFFICIENT_OBSERVATIONS, f"{p} coefficients for {n} samples")
    w = weights(st["weighting"], n)
    sw = np.sqrt(w)
    A = X * sw[:, None]
    yw = x * sw

    Q, R = np.linalg.qr(A, mode="reduced")
    sv = np.linalg.svd(R, compute_uv=False)
    rank = int(np.sum(sv > float(st["rank_rtol"]) * sv[0]))
    cond = float(sv[0] / sv[-1]) if sv[-1] > 0 else math.inf
    numerical = {"coefficients": p, "numerical_rank": rank, "rank_rtol": float(st["rank_rtol"]),
                 "condition_number": cond, "max_condition_number": float(st["max_condition_number"])}
    if rank < p:
        raise MeasurementError(errors.RANK_DEFICIENT, f"design rank {rank} < {p}: lines are not separable at this "
                                                      "record length (merge or re-plan them)",
                               closest_pairs=_close_pairs(A, meta), **numerical)
    if cond > float(st["max_condition_number"]):
        raise MeasurementError(errors.ILL_CONDITIONED, f"design condition number {cond:.3g} exceeds "
                                                       f"{st['max_condition_number']:.3g}",
                               closest_pairs=_close_pairs(A, meta), **numerical)
    theta = sla.solve_triangular(R, Q.T @ yw)
    corrections = []
    for _ in range(int(st["max_refinement_steps"])):
        delta = sla.solve_triangular(R, Q.T @ (yw - A @ theta))
        theta = theta + delta
        nt = float(np.linalg.norm(theta))
        corrections.append(float(np.linalg.norm(delta)) / nt if nt > 0 else 0.0)
    numerical["refinement_relative_corrections"] = corrections
    numerical["refinement_tolerance_rel"] = float(st["refinement_tolerance_rel"])
    numerical["a_priori_relative_accuracy"] = cond * p * np.finfo(float).eps
    if corrections and corrections[-1] > float(st["refinement_tolerance_rel"]):
        raise MeasurementError(errors.ILL_CONDITIONED, f"iterative refinement did not converge (last relative "
                                                       f"correction {corrections[-1]:.3g})", **numerical)

    # covariance structure (sigma^2 excluded): G = B B^T with B = (A^T A)^-1 A^T diag(sqrt w)
    Rinv = sla.solve_triangular(R, np.eye(p))
    M = Rinv @ Rinv.T
    K = A.T @ (A * w[:, None])                      # X^T W^2 X
    G = M @ K @ M
    G = 0.5 * (G + G.T)
    S = X.T @ X
    GS = G @ S
    d = n - 2 * p + float(np.trace(GS))
    nu_res = d * d / (n - 2 * p + float(np.trace(GS @ GS)))
    resid = x - X @ theta
    rss = float(resid @ resid)
    if d <= 0:
        raise MeasurementError(errors.INSUFFICIENT_OBSERVATIONS, f"residual degrees of freedom {d:.3g} <= 0")
    s2_res = rss / d
    if noise is not None:
        s2 = float(np.var(noise, ddof=1))
        nu = float(noise.size - 1)
        noise_rec = {"source": "reference", "sigma2": s2, "dof": nu, "n_reference": int(noise.size)}
        if s2 > 0:
            F = s2_res / s2
            pm = float(stats.f.sf(F, nu_res, nu))
        else:
            F, pm = (math.inf if s2_res > 0 else 1.0), (0.0 if s2_res > 0 else 1.0)
        model = {"statistic_F": F, "dof": [nu_res, nu], "p_value": pm, "alpha": float(st["model_check_alpha"]),
                 "unmodelled_content_suspected": pm < float(st["model_check_alpha"])}
    else:
        s2, nu = s2_res, nu_res
        noise_rec = {"source": "residual", "sigma2": s2, "dof": nu, "dof_rule": "Satterthwaite (provisional)"}
        model = None
    noise_rec.update({"residual_sigma2": s2_res, "residual_denominator": d, "residual_dof_satterthwaite": nu_res,
                      "noise_model": "white"})
    cov = s2 * G
    status = UNMODELLED if (model and model["unmodelled_content_suspected"]) else OK

    # resolution (pre-registration amendment 1): largest canonical correlation between the coefficient vectors of
    # two lines under the design-only covariance structure G; invariant to each line's phase origin
    nlines = len(reqs)
    rho = canonical_correlations(G, meta, nlines)
    lim = float(st["max_line_correlation"])
    pairs, unresolved = [], set()
    for i in range(nlines):
        for j in range(i + 1, nlines):
            if rho[i, j] > lim:
                pairs.append({"lines": [i, j], "correlation": float(rho[i, j]), "status": NOT_RESOLVABLE,
                              "spacing_bins": float(abs(freqs[i] - freqs[j]) * n / fs)})
                unresolved.update((i, j))

    alpha = float(st["false_alarm_probability"]) / nlines
    level = float(st["ci_level"])
    tq = float(stats.t.ppf(0.5 + level / 2.0, nu)) if math.isfinite(nu) else float(stats.norm.ppf(0.5 + level / 2))
    out_lines = []
    for i, r in enumerate(reqs):
        idx = [k for k, (li, _) in enumerate(meta) if li == i]
        th = theta[idx]
        C = cov[np.ix_(idx, idx)]
        rec: dict[str, Any] = {"index": i, "label": r.label, "frequency_hz": str(r.frequency),
                               "frequency_hz_float": float(r.frequency), "bin": float(r.frequency * n / fs),
                               "kind": kinds[i]}
        if kinds[i] == folding.INTERIOR:
            a, b = float(th[0]), float(th[1])
            amp = math.hypot(a, b)
            if amp > 0:
                g = np.array([a, b]) / amp
                h = np.array([-b, a]) / amp ** 2
                u_amp = float(math.sqrt(max(g @ C @ g, 0.0)))
                u_ph = float(math.sqrt(max(h @ C @ h, 0.0)))
                phase = math.atan2(b, a)
            else:
                u_amp, u_ph, phase = float(math.sqrt(max(np.trace(C) / 2.0, 0.0))), None, None
            rec.update({"amplitude": amp, "complex_amplitude": [a, b], "phase_rad": phase,
                        "phase_convention": "cosine", "u_amplitude": u_amp, "u_phase_rad": u_ph,
                        "covariance": C.tolist(), "dof_statistic": 2})
        else:
            a = float(th[0])
            amp, u_amp = abs(a), float(math.sqrt(max(C[0, 0], 0.0)))
            rec.update({"amplitude": amp, "signed_value": a, "phase_rad": None, "phase_convention": "real line (C16)",
                        "u_amplitude": u_amp, "u_signed_value": u_amp, "covariance": C.tolist(),
                        "dof_statistic": 1})
        lo = max(0.0, amp - tq * u_amp)
        rec["amplitude_interval"] = {"level": level, "low": lo, "high": amp + tq * u_amp, "method": "delta (t, nu)",
                                     "low_snr": bool(u_amp == 0.0 and amp == 0.0) or (u_amp > 0 and
                                                                                     amp / u_amp < float(
                                                                                         st["low_snr_ratio"]))}
        k = rec["dof_statistic"]
        try:
            T = float(th @ np.linalg.solve(C, th)) if np.all(np.diag(C) > 0) else math.inf
        except np.linalg.LinAlgError:
            T = math.inf
        pval = float(stats.f.sf(T / k, k, nu)) if math.isfinite(T) else 0.0
        rec["detection"] = {"statistic": T, "distribution": f"F({k}, nu) on statistic/{k}", "p_value": pval,
                            "alpha_per_line": alpha, "union_bound_lines": nlines,
                            "detected": None if i in unresolved else bool(pval < alpha),
                            "note": "statistical evidence, not an acceptance verdict"}
        rec["resolution"] = NOT_RESOLVABLE if i in unresolved else RESOLVED
        rec["max_correlation_with_other_lines"] = float(rho[i].max()) if nlines > 1 else 0.0
        out_lines.append(rec)
    return LineMeasurement(fs, n, st["weighting"], out_lines, pairs, numerical, noise_rec, model, status,
                           {k: v for k, v in st.items()}, theta, cov, meta, resid)
