"""M2.3 Stage C lab self-validation: aliasing identification and LIM-101 enforcement (LAB-ALIAS-001 .. 006, N01).

Pinned to the candidate configuration 8.0.0 (default 4.0.0 unchanged; 8.0.0 not promoted). Contract C20; design
docs/M2_3_STAGE_C_DESIGN.md (acceptance C-1 .. C-6 analytic; statistics deferred to a pre-registered study).

Independence: the declared device models use the reference saw coefficients (dsp_lab.reference.series.saw_series);
folded expectations use dsp_lab.reference.folding.zone_fold; the naive-saw spectral error uses the exact DFT of
dsp_lab.reference.series.naive_saw_dft. The devices are dsp_lab.signals.oscillators fixtures. The analyser
(dsp_lab.analysis.aliasing, gated by dsp_lab.runner.line_gate) is never its own reference; the verdicts are the lab's.
Noise draws use a label-derived fixture root (not statistical evidence).

This module is imported at the end of dsp_lab.runner.cases_m2_1_ca.
"""
from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction as Fr
from typing import Any

import numpy as np
from scipy import signal as sps

from dsp_lab import errors
from dsp_lab.analysis import aliasing as A, folding
from dsp_lab.reference import folding as RF, series
from dsp_lab.runner import aliasing_entry as E, line_gate as G
from dsp_lab.runner.cases import T
from dsp_lab.runner.cases_m2_1 import exact
from dsp_lab.runner.framework import CaseBody, case, check, expect_error
from dsp_lab.signals import oscillators as O

CFG = "8.0.0"
FS = Fr(48000)
N = 8192
SIG = 1e-4
SEED_LABEL = "DSP-LAB M2.3 Stage C lab cases (deterministic fixtures, not statistical evidence)"
SEED = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % 2**63
AMPS = series.saw_series(np.arange(1, 20))
J_STAT = ("Seeded capture (sigma 1e-4, label-derived fixture root): a standardised complex error beyond 6 has "
          "probability < 1e-7 per line for a correct estimator with the stated covariance.")
J_POW = ("Identified alias power of a correct estimator differs from the closed form sum (2/(pi k))^2/2 by about "
         "2 |c| u per line (u ~ 2e-6): bound 1e-4 relative (10 times that).")
J_REF = ("Exact reference: DFT of one period of the coherently sampled naive saw (C14 half-jump); float64 rounding "
         "of the WLS fit and the reference, bound 1e-9 relative.")


def _s(v: Any) -> str:
    return json.dumps(v)


def al(case_id: str, title: str, provenance: str, kind: str = "analytic"):
    return case(case_id, title, area="ALIAS", kind=kind, dsp_ids=(), provenance=provenance, config=CFG)


def _rng(*k: int) -> np.random.Generator:
    return np.random.default_rng([SEED, *k])


def _model(f0: Fr, K: int = 19, scale: dict[int, float] | None = None) -> list[folding.Component]:
    scale = scale or {}
    return [folding.component(k * f0, complex(AMPS[k - 1]) * scale.get(k, 1.0), f"harmonic {k}")
            for k in range(1, K + 1)]


def _capture(f0: Fr, K: int = 19, stream: int = 0, extra: np.ndarray | None = None):
    r = _rng(stream)
    x = O.additive(f0, FS, N, AMPS[:K]) + SIG * r.standard_normal(N)
    return (x + extra if extra is not None else x), SIG * r.standard_normal(N)


def _expected(contribs: list[dict]) -> complex:
    tot = 0j
    for c in contribs:
        f = Fr(c["frequency_hz"])
        a = complex(AMPS[int(c["origin"].split()[1]) - 1])
        _, direction, _ = RF.zone_fold(f, FS)
        tot += complex(a.real, 0) if RF.edge_kind(f, FS) != "interior" else (a if direction > 0 else a.conjugate())
    return tot


@al("LAB-ALIAS-001", "Identification without collisions: an over-extended additive saw (f0 1997 Hz, 19 harmonics, "
    "13..19 fold) gives 19 model_consistent lines matching the independently folded reference; identified alias "
    "power equals the closed form", "reference saw series and zone-reflection fold; seeded white noise")
def alias_identification() -> CaseBody:
    f0 = Fr(1997)
    x, nz = _capture(f0, stream=1)
    res = E.identify(x, FS, _model(f0), noise=nz)
    checks = [exact("statuses", _s([l["status"] for l in res["lines"]]), _s([A.MODEL_CONSISTENT] * 19)),
              exact("roles (from the zone-reflection fold)", _s([l["role"] for l in res["lines"]]),
                    _s([role for _, role in sorted((RF.zone_fold(k * f0, FS)[0],
                                                    A.ALIAS if 2 * k * f0 > FS else A.INTENDED)
                                                   for k in range(1, 20))]))]
    for ln in res["lines"]:
        v = ln["value"]
        got = complex(v[0], v[1] if len(v) > 1 else 0.0)
        z = abs(got - _expected(ln["contributions"])) / (math.sqrt(2) * ln["u_amplitude"])
        checks.append(check(f"{ln['observed_hz']} Hz ({ln['contributions'][0]['origin']}): standardised error", "",
                            z, 0.0, T("abs", 6.0, "", J_STAT), "reference saw series, zone-reflection fold"))
    closed = sum(0.5 * (2 / (math.pi * k)) ** 2 for k in range(13, 20))
    ag = res["aggregates"]
    checks += [check("identified alias power (relative error)", "", abs(ag["identified_alias_power"] / closed - 1),
                     0.0, T("abs", 1e-4, "", J_POW), "closed form"),
               exact("worst identified alias", _s(ag["worst_identified_alias"]["origins"]), _s(["harmonic 13"])),
               exact("excluded lines", _s(ag["excluded_lines"]), _s([]))]
    return CaseBody({"device": "additive saw, harmonics 1..19, no band limiting", "f0": "1997", "fs": str(FS), "n": N},
                    checks, {}, measurements={"aggregates": {k: v for k, v in ag.items() if k != "excluded_lines"}})


@al("LAB-ALIAS-002", "Collisions and edges are never attributed: f0 = fs/24 puts every alias on an intended "
    "harmonic (collision_unresolved) and harmonic 12 on fs/2 (not_identifiable); no alias power is counted",
    "exact folding (C2, C16)")
def alias_collisions() -> CaseBody:
    f0 = Fr(2000)
    x, nz = _capture(f0, stream=2)
    res = E.identify(x, FS, _model(f0), noise=nz)
    mixed = [l for l in res["lines"] if l["role"].startswith("mixed")]
    edge = [l for l in res["lines"] if l["role"] == A.EDGE]
    checks = [exact("mixed lines", len(mixed), 7), exact("mixed statuses", _s(sorted({l["status"] for l in mixed})),
                                                         _s([A.COLLISION])),
              exact("edge line status", _s([l["status"] for l in edge]), _s([A.NOT_IDENTIFIABLE])),
              exact("identified alias power", res["aggregates"]["identified_alias_power"], 0.0),
              exact("mixed lines listed as excluded",
                    _s(sorted({l["observed_hz"] for l in mixed} - {e["observed_hz"] for e in
                                                                   res["aggregates"]["excluded_lines"]})), _s([]))]
    return CaseBody({"device": "additive saw, f0 = fs/24", "fs": str(FS), "n": N}, checks, {})


@al("LAB-ALIAS-003", "Sweep: harmonics 13..19 are attributed to their fold origin over three fundamentals (same zone "
    "and direction, slope k sign(r)); a static spur is a black_box_anomaly in every condition and never attributed",
    "exact folding; reference saw series; seeded white noise")
def alias_sweep() -> CaseBody:
    conds = []
    for i, f0 in enumerate((Fr(1997), Fr(2003), Fr(2011))):
        x, nz = _capture(f0, stream=10 + i, extra=O.static_line(Fr(15001, 2), FS, N, 0.01))
        conds.append({"f0": f0, "x": x, "components": _model(f0), "noise": nz})
    s = E.identify_sweep(conds, FS, probes=[Fr(15001, 2)])
    att = s["attributions"]
    spur = [[l["status"] for l in c["lines"] if l["observed_hz"] == "15001/2"] for c in s["conditions"]]
    checks = [exact("attributed origins", _s(sorted(o for o, a in att.items() if a["status"] == E.FOLD_ORIGIN)),
                    _s(sorted(f"harmonic {k}" for k in range(13, 20)))),
              exact("static spur status per condition", _s(spur), _s([[A.BLACK_BOX]] * 3)),
              exact("static spur is no attribution candidate", _s(any("15001" in o for o in att)), _s(False)),
              exact("zone and direction constant per attributed origin",
                    _s(sorted({len({(r["m"], r["direction"]) for r in a["conditions"]}) for a in att.values()})),
                    _s([1]))]
    return CaseBody({"device": "additive saw + static spur 7500.5 Hz", "f0": ["1997", "2003", "2011"], "fs": str(FS),
                     "n": N}, checks, {})


@al("LAB-ALIAS-004", "Negative controls report no alias claim: noise only; a band-limited saw with probes at the "
    "would-be alias frequencies (below_noise_floor with a detection limit, never absent); a non-coherent sine",
    "construction; seeded white noise")
def alias_negative_controls() -> CaseBody:
    r = _rng(20)
    noise_only = E.identify(SIG * r.standard_normal(N), FS, _model(Fr(1997)), noise=SIG * r.standard_normal(N))
    f0 = Fr(1997)
    x, nz = _capture(f0, K=12, stream=21)
    bl = E.identify(x, FS, _model(f0, K=12), probes=[FS - k * f0 for k in range(13, 20)], noise=nz)
    probes = [l for l in bl["lines"] if l["role"] == A.PROBE]
    f = Fr(10003, 10)
    r2 = _rng(22)
    sine = E.identify(O.static_line(f, FS, N, 0.5j) + SIG * r2.standard_normal(N), FS,
                      [folding.component(f, 0.5j, "tone")], probes=[Fr(2000)], noise=SIG * r2.standard_normal(N))
    all_lines = noise_only["lines"] + bl["lines"] + sine["lines"]
    checks = [exact("noise only: no model_consistent line",
                    _s(A.MODEL_CONSISTENT in [l["status"] for l in noise_only["lines"]]), _s(False)),
              exact("probes below the noise floor", _s([l["status"] for l in probes]), _s([A.BELOW_FLOOR] * 7)),
              exact("probe statements", _s(sorted({l["claims"]["non_detection"]["statement"] for l in probes})),
                    _s(["not detected (not absent)"])),
              check("largest probe detection limit A90", "amplitude",
                    max(l["claims"]["non_detection"]["detection_limit_amplitude"] for l in probes), 0.0,
                    T("abs", 1e-4, "amplitude", "A90 at sigma 1e-4, N 8192, hann: about 1e-5; bound 1e-4"),
                    "construction"),
              exact("sine: statuses", _s([l["status"] for l in sine["lines"]]),
                    _s([A.MODEL_CONSISTENT, A.BELOW_FLOOR])),
              exact("alias power in all controls", _s([noise_only["aggregates"]["identified_alias_power"],
                                                       bl["aggregates"]["identified_alias_power"],
                                                       sine["aggregates"]["identified_alias_power"]]), _s([0.0] * 3)),
              exact("no status 'absent' anywhere", _s("absent" in [l["status"] for l in all_lines]), _s(False))]
    return CaseBody({"controls": ["noise only", "band-limited saw + probes", "non-coherent sine"], "fs": str(FS),
                     "n": N}, checks, {})


@al("LAB-ALIAS-005", "LIM-101 enforcement: coloured noise, an unresolved pair, too few residual dof and low SNR each "
    "withhold their claims; withheld lines are listed, never counted and never reported absent",
    "construction; seeded white and AR(1) noise")
def alias_lim101() -> CaseBody:
    f0 = Fr(1997)
    r = _rng(30)
    ar = lambda: sps.lfilter([1.0], [1.0, -0.7], r.standard_normal(N))  # noqa: E731
    col = E.identify(O.additive(f0, FS, N, AMPS) + 1e-3 * ar(), FS, _model(f0), noise=1e-3 * ar())
    cc = [c for c in col["gate_conditions"] if c["code"] == "COLOURED_NOISE_AT_LINE"]
    flagged = cc[0]["lines"] if cc else []
    f1, f2 = Fr(1000), Fr(1000) + Fr(2, 10) * FS / N
    r3 = _rng(31)
    pair = E.identify(O.static_line(f1, FS, N, 0.3) + O.static_line(f2, FS, N, 0.2j) + SIG * r3.standard_normal(N),
                      FS, [folding.component(f1, 0.3, "a"), folding.component(f2, 0.2j, "b")],
                      noise=SIG * r3.standard_normal(N))
    x96 = O.additive(f0, FS, 96, AMPS) + SIG * _rng(32).standard_normal(96)
    short = E.identify(x96, FS, _model(f0), weighting="rectangular")
    amps = AMPS.copy()
    amps[12] = amps[12] * 2e-5
    r4 = _rng(33)
    weak = E.identify(O.additive(f0, FS, N, amps) + SIG * r4.standard_normal(N), FS,
                      [folding.component(k * f0, complex(amps[k - 1]), f"harmonic {k}") for k in range(1, 20)],
                      noise=SIG * r4.standard_normal(N))
    w13 = next(l for l in weak["lines"] if l["contributions"][0]["origin"] == "harmonic 13")
    checks = [check("coloured noise: lines flagged", "", len(flagged), 10, T("min", 10, "", "AR(1) phi 0.7 colours "
                                                                              "most of the band"), "construction"),
              exact("coloured noise: flagged lines withheld",
                    _s(sorted({col["lines"][i]["status"] for i in flagged})), _s([E.WITHHELD])),
              exact("coloured noise: flagged alias lines excluded from aggregates",
                    _s(sorted({col["lines"][i]["observed_hz"] for i in flagged if col["lines"][i]["role"] == A.ALIAS}
                              - {e["observed_hz"] for e in col["aggregates"]["excluded_lines"]})), _s([])),
              exact("unresolved pair: statuses", _s([l["status"] for l in pair["lines"]]),
                    _s([A.NOT_IDENTIFIABLE] * 2)),
              exact("unresolved pair: claims withheld",
                    _s(sorted({l["claims"]["presence"]["status"] for l in pair["lines"]})), _s([G.WITHHELD])),
              exact("96 samples, residual noise: condition present",
                    _s("RESIDUAL_DOF_INSUFFICIENT" in {c["code"] for c in short["gate_conditions"]}), _s(True)),
              exact("96 samples: no claim made",
                    _s(sorted(set(l["status"] for l in short["lines"]) - {E.WITHHELD, A.NOT_IDENTIFIABLE,
                                                                          A.COLLISION})), _s([])),
              exact("weak alias: LOW_SNR withholds the interval", w13["claims"]["amplitude_interval"]["status"],
                    G.WITHHELD),
              exact("no status 'absent' anywhere",
                    _s("absent" in [l["status"] for res in (col, pair, short, weak) for l in res["lines"]]),
                    _s(False))]
    return CaseBody({"fixtures": ["AR(1) noise", "0.2-bin pair", "96-sample residual fit", "weak alias"],
                     "fs": str(FS)}, checks, {})


@al("LAB-ALIAS-006", "Naive saw at a coherent fundamental (37/509 fs): the reference-based spectral error power "
    "equals the exact DFT reference; no line is attributed", "reference.series.naive_saw_dft (exact, C14)")
def alias_naive_saw() -> CaseBody:
    q, P = 509, 37
    f0 = Fr(P, q) * FS
    n = 4 * q
    K = [k for k in range(1, q) if 2 * k * P < q]
    ck = series.saw_series(np.array(K))
    res = A.spectral_error(O.naive_saw(f0, FS, n), FS, f0,
                           [folding.component(k * f0, complex(a), f"harmonic {k}") for k, a in zip(K, ck)],
                           noise=1e-9 * _rng(40).standard_normal(n))
    X = series.naive_saw_dft(q, P, np.arange(q // 2 + 1))
    want = {k * P: complex(a) for k, a in zip(K, ck)}
    ref = (X[0].real / q) ** 2 + sum(0.5 * abs(2 * X[j] / q - want.get(j, 0j)) ** 2 for j in range(1, q // 2 + 1))
    checks = [check("alias error power (relative error)", "", abs(res["error_power"] / ref - 1), 0.0,
                    T("abs", 1e-9, "", J_REF), "reference.series.naive_saw_dft"),
              exact("lines measured", len(res["lines"]), q // 2 + 1),
              exact("no attribution", _s(res["attribution"]), _s(None))]
    return CaseBody({"device": "naive saw, half-jump", "f0": str(f0), "fs": str(FS), "n": n}, checks, {},
                    measurements={"error_to_intended_db": res["error_to_intended_db"]})


@al("LAB-ALIAS-N01", "Invalid inputs are measurement errors with stable codes: a probe on a predicted line, a probe "
    "above fs/2, an empty model, an intended component off the line grid", "construction", kind="negative")
def alias_errors() -> CaseBody:
    m = _model(Fr(1997))
    z = np.zeros(N)
    checks = [expect_error("probe on a predicted line", lambda: A.identify(z, FS, m, probes=[Fr(1997)]),
                           errors.BAD_ARGUMENT, "design section 2"),
              expect_error("probe above fs/2", lambda: A.identify(z, FS, m, probes=[Fr(30000)]), errors.BAD_ARGUMENT,
                           "design section 1"),
              expect_error("empty model", lambda: A.identify(z, FS, []), errors.BAD_ARGUMENT, "design section 1"),
              expect_error("intended component off the grid",
                           lambda: A.spectral_error(z[:2036], FS, Fr(37, 509) * FS,
                                                    [folding.component(Fr(1000), 1.0, "x")]),
                           errors.BAD_ARGUMENT, "design section 8")]
    return CaseBody({"inputs": "defective"}, checks, {})
