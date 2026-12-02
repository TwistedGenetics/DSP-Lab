"""M2.3 Stage C: aliasing identification and LIM-101 enforcement (docs/M2_3_STAGE_C_DESIGN.md, contract C20).

C-1 plan; C-2 identification; C-3 sweep and static spur; C-4 negative controls; C-5 LIM-101 enforcement; C-6
reference-based spectral error; C-7 mutation exposure; plus separation (no runner/reference import, no verdict).
Expected values come from dsp_lab.reference (series.py, folding.py) or from closed forms written here, never from the
analyser. Noise draws use a label-derived fixture root (not statistical evidence)."""
from __future__ import annotations

import ast
import copy
import hashlib
import math
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest
from scipy import signal as sps

from dsp_lab import config
from dsp_lab.analysis import aliasing as A, folding
from dsp_lab.errors import MeasurementError
from dsp_lab.reference import folding as RF, series
from dsp_lab.runner import aliasing_entry as E, line_gate as G
from dsp_lab.signals import oscillators as O

ROOT = Path(__file__).resolve().parents[2]
FS = F(48000)
N = 8192
SEED_LABEL = "DSP-LAB M2.3 Stage C analytic test fixtures (deterministic, not statistical evidence)"
SEED = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % 2**63
SIG = 1e-4
AMPS = series.saw_series(np.arange(1, 20))          # reference saw coefficients 2j/(pi k), k = 1..19


@pytest.fixture(autouse=True)
def cfg():
    with config.use(config.load("8.0.0")):
        yield


def rng(*k: int) -> np.random.Generator:
    return np.random.default_rng([SEED, *k])


def saw_model(f0: F, K: int = 19, scale: dict[int, float] | None = None) -> list[folding.Component]:
    scale = scale or {}
    return [folding.component(k * f0, complex(AMPS[k - 1]) * scale.get(k, 1.0), f"harmonic {k}")
            for k in range(1, K + 1)]


def capture(f0: F, K: int = 19, *, sig: float = SIG, stream: int = 0, extra: np.ndarray | None = None):
    r = rng(stream)
    x = O.additive(f0, FS, N, AMPS[:K]) + sig * r.standard_normal(N)
    if extra is not None:
        x = x + extra
    return x, sig * r.standard_normal(N)


def statuses(res: dict) -> list[str]:
    return [ln["status"] for ln in res["lines"]]


# ------------------------------------------------------------------------------------------------------- C-1
@pytest.mark.parametrize("f0", [F(1997), F(2000), F(48000, 49), F(123457, 100), F(3000)])
def test_c1_plan_roles_and_collisions_against_independent_fold(f0):
    """C-1: observed frequency, zone and conjugation of every contribution equal reference.folding.zone_fold; roles
    follow f versus fs/2; coincident observed frequencies are grouped."""
    pl = A.plan(saw_model(f0), FS)
    seen = {}
    for p in pl:
        for c, role in zip(p.contributions, p.roles):
            f = F(c["frequency_hz"])
            fa, direction, zone = RF.zone_fold(f, FS)
            assert fa == p.observed
            assert c["direction"] in (direction, 0) or RF.edge_kind(f, FS) != "interior"
            expect = A.EDGE if (2 * f == FS or (2 * f > FS and RF.edge_kind(f, FS) != "interior")) else (
                A.INTENDED if 2 * f < FS else A.ALIAS)
            assert role == expect, (f, role, expect)
            seen.setdefault(fa, []).append(c["origin"])
    assert all(len(v) == len(next(p for p in pl if p.observed == k).contributions) for k, v in seen.items())
    assert sum(len(v) for v in seen.values()) == 19


# ------------------------------------------------------------------------------------------------------- C-2
def _expected_line(p: A.PlannedLine) -> complex:
    tot = 0j
    for c in p.contributions:
        f = F(c["frequency_hz"])
        k = int(c["origin"].split()[1])
        a = complex(AMPS[k - 1])
        fa, direction, zone = RF.zone_fold(f, FS)
        kind = RF.edge_kind(f, FS)
        tot += complex(a.real, 0) if kind != "interior" else (a if direction > 0 else a.conjugate())
    return tot


def test_c2_identification_without_collisions():
    """C-2: f0 = 1997 Hz, 19 harmonics (13..19 fold): every line single, model_consistent, measured amplitude equal to
    the independently folded reference within the C19 numerical bound plus noise; alias power equals the closed form."""
    f0 = F(1997)
    x, nz = capture(f0)
    res = E.identify(x, FS, saw_model(f0), noise=nz)
    assert statuses(res) == [A.MODEL_CONSISTENT] * 19
    pl = A.plan(saw_model(f0), FS)
    for p, ln in zip(pl, res["lines"]):
        v = ln["value"]
        got = complex(v[0], v[1] if len(v) > 1 else 0.0)
        assert abs(got - _expected_line(p)) <= 6 * math.sqrt(2) * ln["u_amplitude"] + 1e-12, (p.observed, got)
    alias_closed = sum(0.5 * (2 / (math.pi * k)) ** 2 for k in range(13, 20))
    int_closed = sum(0.5 * (2 / (math.pi * k)) ** 2 for k in range(1, 13))
    ag = res["aggregates"]
    assert ag["identified_alias_power"] == pytest.approx(alias_closed, rel=1e-3)
    assert ag["intended_power"] == pytest.approx(int_closed, rel=1e-3)
    assert ag["worst_identified_alias"]["origins"] == ["harmonic 13"]
    assert ag["excluded_lines"] == []


def test_c2_collisions_and_edges_are_never_attributed():
    """C-2: f0 = fs/24 = 2000 Hz: every alias lands on an intended harmonic (mixed collision) and harmonic 12 sits on
    fs/2 (edge); no alias power is counted, every mixed line is listed as excluded."""
    f0 = F(2000)
    x, nz = capture(f0)
    res = E.identify(x, FS, saw_model(f0), noise=nz)
    mixed = [ln for ln in res["lines"] if ln["role"].startswith("mixed")]
    assert len(mixed) == 7 and all(ln["status"] == A.COLLISION for ln in mixed)
    edge = [ln for ln in res["lines"] if ln["role"] == A.EDGE]
    assert len(edge) == 1 and edge[0]["status"] == A.NOT_IDENTIFIABLE
    assert res["aggregates"]["identified_alias_power"] == 0.0
    assert res["aggregates"]["worst_identified_alias"] is None
    assert {e["observed_hz"] for e in res["aggregates"]["excluded_lines"]} >= {ln["observed_hz"] for ln in mixed}


def test_c2_wrong_model_is_inconsistent_not_identified():
    """C-2: the declared harmonic-13 amplitude 1.5 times too large: that alias line is model_inconsistent (no alias
    claim, not counted)."""
    f0 = F(1997)
    x, nz = capture(f0)
    res = E.identify(x, FS, saw_model(f0, scale={13: 1.5}), noise=nz)
    ln = next(l for l in res["lines"] if l["contributions"][0]["origin"] == "harmonic 13")
    assert ln["status"] == A.MODEL_INCONSISTENT
    assert res["aggregates"]["worst_identified_alias"]["origins"] != ["harmonic 13"]


# ------------------------------------------------------------------------------------------------------- C-3
def _sweep(f0s=(F(1997), F(2003), F(2011)), spur=True):
    conds = []
    for i, f0 in enumerate(f0s):
        extra = O.static_line(F(15001, 2), FS, N, 0.01) if spur else None
        x, nz = capture(f0, stream=10 + i, extra=extra)
        conds.append({"f0": f0, "x": x, "components": saw_model(f0), "noise": nz})
    return conds


def test_c3_sweep_attributes_moving_aliases_and_never_a_static_spur():
    """C-3: three fundamentals; harmonics 13..19 are attributed (same zone and direction, slope k sign(r)); a static
    spur measured as a probe is a black_box_anomaly in every condition and never attributed."""
    s = E.identify_sweep(_sweep(), FS, probes=[F(15001, 2)])
    assert sorted(s["attributions"]) == [f"harmonic {k}" for k in range(13, 20)]
    assert all(a["status"] == E.FOLD_ORIGIN for a in s["attributions"].values())
    for c in s["conditions"]:
        spur = [l for l in c["lines"] if l["observed_hz"] == "15001/2"]
        assert spur and spur[0]["status"] == A.BLACK_BOX and spur[0]["role"] == A.PROBE
    for a in s["attributions"].values():
        assert len({(r["m"], r["direction"]) for r in a["conditions"]}) == 1


def test_c3_unmodelled_spur_blocks_non_detection_and_attribution():
    """C-3: the same sweep without the spur probe: the model check flags unmodelled content, so non-detection claims
    (static-content exclusion) are withheld and nothing is attributed (conservative, never a false attribution)."""
    s = E.identify_sweep(_sweep(), FS)
    assert all(a["status"] == "not_attributed" for a in s["attributions"].values())
    assert all(any(c["code"] == "UNMODELLED_CONTENT" for c in cond["gate_conditions"]) for cond in s["conditions"])


# ------------------------------------------------------------------------------------------------------- C-4
def _no_alias_claim(res: dict) -> None:
    assert res["aggregates"]["identified_alias_power"] == 0.0
    assert res["aggregates"]["worst_identified_alias"] is None
    for ln in res["lines"]:
        assert ln["status"] != "absent"
        if ln["status"] == A.BELOW_FLOOR:
            nd = ln["claims"]["non_detection"]
            assert nd["statement"] == "not detected (not absent)" and nd["detection_limit_amplitude"] > 0


def test_c4_noise_only_with_the_model_declared():
    """C-4: noise only: no line is model_consistent; every predicted line is below the noise floor with a detection
    limit (not absent)."""
    r = rng(20)
    x, nz = SIG * r.standard_normal(N), SIG * r.standard_normal(N)
    res = E.identify(x, FS, saw_model(F(1997)), noise=nz)
    assert A.MODEL_CONSISTENT not in statuses(res)
    assert set(statuses(res)) <= {A.BELOW_FLOOR, A.WITHHELD if hasattr(A, "WITHHELD") else "withheld"}
    _no_alias_claim(res)


def test_c4_band_limited_saw_probes_report_not_detected_never_absent():
    """C-4: band-limited additive saw (harmonics 1..12, none above fs/2) with probes at the would-be alias
    frequencies fs - k f0 (k = 13..19): every probe is below the noise floor with A90; no alias claim."""
    f0 = F(1997)
    x, nz = capture(f0, K=12, stream=21)
    probes = [FS - k * f0 for k in range(13, 20)]
    res = E.identify(x, FS, saw_model(f0, K=12), probes=probes, noise=nz)
    pr = [l for l in res["lines"] if l["role"] == A.PROBE]
    assert len(pr) == 7 and all(l["status"] == A.BELOW_FLOOR for l in pr)
    assert all(l["claims"]["non_detection"]["detection_limit_amplitude"] < 1e-3 for l in pr)
    _no_alias_claim(res)


def test_c4_leakage_only_non_coherent_sine():
    """C-4: a non-coherent sine through a linear device: one intended line, model_consistent; probes elsewhere below
    the floor; no alias claim."""
    f = F(10003, 10)
    r = rng(22)
    x = O.static_line(f, FS, N, 0.5j) + SIG * r.standard_normal(N)
    comps = [folding.component(f, 0.5j, "tone")]
    res = E.identify(x, FS, comps, probes=[F(2000), F(3000, 1) + F(1, 3)], noise=SIG * r.standard_normal(N))
    assert statuses(res) == [A.MODEL_CONSISTENT, A.BELOW_FLOOR, A.BELOW_FLOOR]
    _no_alias_claim(res)


# ------------------------------------------------------------------------------------------------------- C-5
def _ar1(n: int, phi: float, r: np.random.Generator) -> np.ndarray:
    return sps.lfilter([1.0], [1.0, -phi], r.standard_normal(n))


def test_c5_coloured_noise_withholds_claims_at_the_affected_lines():
    """C-5: AR(1) noise (phi = 0.7) in capture and reference: the colour test flags lines; their claims are withheld,
    their gated status is 'withheld', they are excluded from the aggregates and listed."""
    f0 = F(1997)
    r = rng(30)
    x = O.additive(f0, FS, N, AMPS) + 1e-3 * _ar1(N, 0.7, r)
    nz = 1e-3 * _ar1(N, 0.7, r)
    res = E.identify(x, FS, saw_model(f0), noise=nz)
    cond = [c for c in res["gate_conditions"] if c["code"] == "COLOURED_NOISE_AT_LINE"]
    assert cond and len(cond[0]["lines"]) >= 10
    for i in cond[0]["lines"]:
        ln = res["lines"][i]
        assert ln["status"] == E.WITHHELD and ln["amplitude"] is None
        assert all(ln["claims"][k]["status"] == G.WITHHELD for k in ("presence", "amplitude_interval"))
    excl = {e["observed_hz"] for e in res["aggregates"]["excluded_lines"]}
    assert {res["lines"][i]["observed_hz"] for i in cond[0]["lines"] if res["lines"][i]["role"] == A.ALIAS} <= excl


def test_c5_unresolved_pair_is_withheld_not_absent():
    """C-5: two declared components 0.2 bins apart (hann): not_identifiable, every claim withheld."""
    f1 = F(1000)
    f2 = f1 + F(2, 10) * FS / N
    r = rng(31)
    x = O.static_line(f1, FS, N, 0.3) + O.static_line(f2, FS, N, 0.2j) + SIG * r.standard_normal(N)
    comps = [folding.component(f1, 0.3, "a"), folding.component(f2, 0.2j, "b")]
    res = E.identify(x, FS, comps, noise=SIG * r.standard_normal(N))
    assert statuses(res) == [A.NOT_IDENTIFIABLE] * 2
    for ln in res["lines"]:
        assert all(ln["claims"][k]["status"] == G.WITHHELD for k in ("presence", "amplitude_interval"))
        assert ln["claims"]["non_detection"]["statement"] is None


def test_c5_residual_noise_needs_margin_and_is_unverified():
    """C-5: residual noise: NOISE_MODEL_UNVERIFIED withholds non-detection everywhere; with N - 2p < 50
    RESIDUAL_DOF_INSUFFICIENT withholds every claim."""
    f0 = F(1997)
    x, _ = capture(f0)
    res = E.identify(x, FS, saw_model(f0), probes=[F(7001)])
    codes = {c["code"] for c in res["gate_conditions"]}
    assert "NOISE_MODEL_UNVERIFIED" in codes and "DOF_APPROXIMATE" in codes
    probe = res["lines"][-1]
    assert probe["status"] == E.WITHHELD and probe["claims"]["non_detection"]["statement"] is None
    n = 96                                         # p = 38 coefficients: N - 2p = 20 < 50
    x2 = O.additive(f0, FS, n, AMPS) + SIG * rng(32).standard_normal(n)
    res2 = E.identify(x2, FS, saw_model(f0), weighting="rectangular")
    assert "RESIDUAL_DOF_INSUFFICIENT" in {c["code"] for c in res2["gate_conditions"]}
    assert set(statuses(res2)) <= {E.WITHHELD, A.NOT_IDENTIFIABLE, A.COLLISION}


def test_c5_short_record_withholds_interval_and_non_detection():
    """C-5: a noise dof below 50 (SHORT_RECORD) withholds amplitude intervals and non-detection for every line."""
    f0 = F(1997)
    x, nz = capture(f0)
    m = A.identify(x, FS, saw_model(f0), noise=nz).measurement
    m2 = copy.copy(m)
    m2.noise = {**m.noise, "dof": 30.0}
    g = G.evaluate(m2, noise=nz)
    assert "SHORT_RECORD" in {c["code"] for c in g["conditions"]}
    assert all(c["amplitude_interval"]["status"] == G.WITHHELD for c in g["claims"])


def test_c5_low_snr_withholds_the_interval_and_identification():
    """C-5: a weak alias line (|c|/u < 3): LOW_SNR withholds its interval, so the identification is withheld."""
    f0 = F(1997)
    amps = AMPS.copy()
    amps[12] = amps[12] * 2e-5                     # harmonic 13 alias weak: |c|/u about 0.5
    r = rng(33)
    x = O.additive(f0, FS, N, amps) + SIG * r.standard_normal(N)
    comps = [folding.component(k * f0, complex(amps[k - 1]), f"harmonic {k}") for k in range(1, 20)]
    res = E.identify(x, FS, comps, noise=SIG * r.standard_normal(N))
    ln = next(l for l in res["lines"] if l["contributions"][0]["origin"] == "harmonic 13")
    assert "LOW_SNR" in ln["claims"]["conditions"]
    assert ln["claims"]["amplitude_interval"]["status"] == G.WITHHELD
    assert ln["status"] in (E.WITHHELD, A.BELOW_FLOOR)


# ------------------------------------------------------------------------------------------------------- C-6
def test_c6_naive_saw_spectral_error_equals_exact_reference():
    """C-6: naive saw at f0 = (37/509) fs, 4 periods of the 509-sample sequence: per-line error and the alias error
    power equal the exact DFT reference (reference.series.naive_saw_dft, C14 half-jump) within 1e-9 relative."""
    q, P = 509, 37
    f0 = F(P, q) * FS
    n = 4 * q
    x = O.naive_saw(f0, FS, n)
    K = [k for k in range(1, q) if 2 * k * P < q]
    intended = [folding.component(k * f0, complex(AMPS_K), f"harmonic {k}")
                for k, AMPS_K in zip(K, series.saw_series(np.array(K)))]
    res = A.spectral_error(x, FS, f0, intended, noise=1e-9 * rng(40).standard_normal(n))
    X = series.naive_saw_dft(q, P, np.arange(q // 2 + 1))
    want = {k * P: complex(a) for k, a in zip(K, series.saw_series(np.array(K)))}
    ref = (X[0].real / q - 0.0) ** 2 + sum(0.5 * abs(2 * X[j] / q - want.get(j, 0j)) ** 2 for j in range(1, q // 2 + 1))
    assert res["error_power"] == pytest.approx(ref, rel=1e-9)
    assert res["attribution"] is None and res["q"] == q


# ------------------------------------------------------------------------------------------------------- C-7
def test_m1_contributions_not_conjugated_on_reflection(monkeypatch):
    """M1: without conjugation of reflected contributions, the alias lines become model_inconsistent (C-2 fails)."""
    def bad(c, fs):
        fo = folding.fold(c.frequency, fs)
        return fo, (c.amplitude if fo.kind == folding.INTERIOR else complex(c.amplitude.real, 0.0))
    monkeypatch.setattr(folding, "contribution", bad)
    f0 = F(1997)
    x, nz = capture(f0)
    res = E.identify(x, FS, saw_model(f0), noise=nz)
    assert statuses(res) != [A.MODEL_CONSISTENT] * 19
    assert A.MODEL_INCONSISTENT in statuses(res)


def test_m2_collisions_treated_as_single(monkeypatch):
    """M2: keeping only the first contribution per line removes every collision status (C-2 collision test fails)."""
    real = A.plan

    def bad(components, fs):
        out = real(components, fs)
        for p in out:
            p.contributions, p.roles = p.contributions[:1], p.roles[:1]
        return out
    monkeypatch.setattr(A, "plan", bad)
    x, nz = capture(F(2000))
    res = E.identify(x, FS, saw_model(F(2000)), noise=nz)
    assert A.COLLISION not in statuses(res)


def test_m3_consistency_test_skipped(monkeypatch):
    """M3: with the consistency test skipped (p = 1), the wrong model is called model_consistent."""
    monkeypatch.setattr(A, "_consistency_p", lambda D, k, nu: 1.0)
    f0 = F(1997)
    x, nz = capture(f0)
    res = E.identify(x, FS, saw_model(f0, scale={13: 1.5}), noise=nz)
    ln = next(l for l in res["lines"] if l["contributions"][0]["origin"] == "harmonic 13")
    assert ln["status"] == A.MODEL_CONSISTENT          # the mutant accepts the wrong model


def test_m4_bonferroni_in_the_consistency_test():
    """M4: a line whose consistency p-value lies between 0.01/M and 0.01 is consistent with the Bonferroni
    correction (as specified) and would be inconsistent without it."""
    f0 = F(1997)
    x, nz = capture(f0, stream=44)
    found = None
    for s in np.linspace(1 + 1e-5, 1 + 3e-4, 300):
        rec = A.identify(x, FS, saw_model(f0, scale={13: float(s)}), noise=nz)
        ln = next(l for l in rec.lines if l["contributions"][0]["origin"] == "harmonic 13")
        if 0.01 / 19 < ln["consistency"]["p_value"] < 0.01:
            found = ln
            break
    assert found is not None
    assert found["consistency"]["alpha"] == pytest.approx(0.01 / 19) and found["status"] == A.MODEL_CONSISTENT


def test_m5_entry_point_must_not_ignore_withheld_claims(monkeypatch):
    """M5: if the entry point ignored the gate (gated status = raw status), coloured-noise lines would report
    model_consistent or below_noise_floor; the specified mapping reports 'withheld'."""
    monkeypatch.setattr(E, "_gated_status", lambda line, claim: (line["status"], []))
    f0 = F(1997)
    r = rng(30)
    x = O.additive(f0, FS, N, AMPS) + 1e-3 * _ar1(N, 0.7, r)
    res = E.identify(x, FS, saw_model(f0), noise=1e-3 * _ar1(N, 0.7, r))
    assert E.WITHHELD not in statuses(res)             # the mutant: withheld information is lost


def test_m6_sweep_needs_two_distinct_fundamentals(monkeypatch):
    """M6: the same fundamental twice is not a sweep: nothing is attributed; the mutant (distinctness check removed)
    would attribute."""
    conds = _sweep(f0s=(F(1997), F(1997)), spur=False)
    s = E.identify_sweep(conds, FS)
    assert all(a["status"] == "not_attributed" for a in s["attributions"].values())
    monkeypatch.setattr(E, "_distinct_fundamentals", lambda f0s: True)
    s2 = E.identify_sweep(conds, FS)
    assert any(a["status"] == E.FOLD_ORIGIN for a in s2["attributions"].values())


def test_m7_colour_test_disabled(monkeypatch):
    """M7: with the colour test disabled, coloured noise no longer withholds anything."""
    monkeypatch.setattr(G, "colour_test", lambda noise, fs, freqs, alpha: {
        "feasible": True, "lines": [{"coloured": False} for _ in freqs]})
    f0 = F(1997)
    r = rng(30)
    x = O.additive(f0, FS, N, AMPS) + 1e-3 * _ar1(N, 0.7, r)
    res = E.identify(x, FS, saw_model(f0), noise=1e-3 * _ar1(N, 0.7, r))
    assert "COLOURED_NOISE_AT_LINE" not in {c["code"] for c in res["gate_conditions"]}


def test_m8_residual_dof_rule_disabled(monkeypatch):
    """M8: with the residual-dof margin at 0, a 96-sample residual fit is no longer withheld."""
    monkeypatch.setattr(G, "MIN_RESIDUAL_MARGIN", 0)
    x2 = O.additive(F(1997), FS, 96, AMPS) + SIG * rng(32).standard_normal(96)
    res2 = E.identify(x2, FS, saw_model(F(1997)), weighting="rectangular")
    assert "RESIDUAL_DOF_INSUFFICIENT" not in {c["code"] for c in res2["gate_conditions"]}


def test_m9_low_snr_interval_not_withheld(monkeypatch):
    """M9: with the low-SNR rule disabled, the weak alias interval is permitted again."""
    monkeypatch.setattr(G, "_low_snr_lines", lambda m: ())
    f0 = F(1997)
    amps = AMPS.copy()
    amps[12] = amps[12] * 2e-5
    r = rng(33)
    x = O.additive(f0, FS, N, amps) + SIG * r.standard_normal(N)
    comps = [folding.component(k * f0, complex(amps[k - 1]), f"harmonic {k}") for k in range(1, 20)]
    res = E.identify(x, FS, comps, noise=SIG * r.standard_normal(N))
    ln = next(l for l in res["lines"] if l["contributions"][0]["origin"] == "harmonic 13")
    assert ln["claims"]["amplitude_interval"]["status"] != G.WITHHELD


# ------------------------------------------------------------------------------------------------ separation
def test_separation_no_runner_or_reference_import_and_no_verdict():
    """analysis/aliasing.py imports neither dsp_lab.runner nor dsp_lab.reference; its records carry no verdict."""
    tree = ast.parse((ROOT / "src" / "dsp_lab" / "analysis" / "aliasing.py").read_text(encoding="utf-8"))
    mods = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    mods += [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    mods += [f"{n.module}.{a.name}" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names]
    assert not any(m.startswith(("dsp_lab.runner", "dsp_lab.reference")) for m in mods), mods
    x, nz = capture(F(1997))
    rec = A.identify(x, FS, saw_model(F(1997)), noise=nz).summary()

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                assert k != "verdict" and v not in ("PASS", "FAIL")
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(rec)


def test_errors_probe_on_predicted_line_and_empty_model():
    with pytest.raises(MeasurementError) as e:
        A.identify(np.zeros(N), FS, saw_model(F(1997)), probes=[F(1997)])
    assert e.value.code == "BAD_ARGUMENT"
    with pytest.raises(MeasurementError):
        A.plan([], FS)
