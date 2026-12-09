"""M2.3 line-claim gate, revision 2.1 (code revision 3; docs/M2_3_GATE_REVISION_2_CORRECTION.md).

R-1 (LEAKAGE_NOT_BOUNDED, gate) and R-2 (conditional claims out of the aggregates, opt-in entry point) on both sides
of each boundary; the window numbers of the correction note recomputed by two routes; revision 3 never less
restrictive than revisions 2 and 1; revisions 1 and 2 and the default entry-point output unchanged; no claim of
absence; mutations GM1 to GM5 (gate) and EM1 to EM5 (entry point). No new seed root: the fixtures are those of
tests/analytic/test_line_gate_revision_2.py and test_aliasing_entry_gate_revision_2.py (deterministic fixture
streams, not statistical evidence) plus two records drawn from the second file's fixture root, streams 40 and 41."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import types
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest
from scipy import integrate, stats

import aliasing_entry_frozen_df9acef as FROZEN
import test_aliasing_entry_gate_revision_2 as TE
import test_line_gate_revision_2 as TG
from dsp_lab import config
from dsp_lab.analysis import aliasing as A, folding, lines as L
from dsp_lab.runner import aliasing_entry as E, line_gate as G
from dsp_lab.signals import oscillators as O

ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "src" / "dsp_lab" / "runner" / "line_gate.py"
ENTRY = ROOT / "src" / "dsp_lab" / "runner" / "aliasing_entry.py"
CLAIMS = ("presence", "amplitude_interval", "phase_interval", "non_detection")
RANK = TG.RANK
STATED = (G.PERMITTED, G.APPROXIMATE)
FA = F(13713, 102400)                       # the E-G2 target frequency (cycles per sample)
# revision-2 source of line_gate.py at a27cad3 (LF): from the "revision 2" banner to the end of _evaluate_r2
R2_SOURCE_SHA256 = "54be1adcfcf953dc0518c38d4f89358d35eae3ebb9c4a31711f7e717695d1584"
GATE_FIXTURES = ["reference_hann", "reference_rectangular", "residual_hann", "coloured", "unresolved",
                 "short_residual", "low_snr", "short_record"]


@pytest.fixture(autouse=True)
def cfg():
    with config.use(config.load("8.0.0")):
        yield


def statuses(g: dict) -> list[dict[str, str]]:
    return [{k: c[k]["status"] for k in CLAIMS if k in c} for c in g["claims"]]


def text(o) -> str:
    return json.dumps(o, default=repr)


# ------------------------------------------------------------------------------ window numbers of the note (§2)
def estimator(n: int, w: str):
    X, meta, _ = L.design_matrix(n, F(1), [FA])
    wt = L.weights(w, n)
    B = np.linalg.inv(X.T @ (X * wt[:, None])) @ (X * wt[:, None]).T
    return X, B, math.sqrt(float(np.linalg.eigvalsh(B @ B.T)[-1]))


def leak_numeric(n: int, w: str, d: float) -> float:
    """Largest singular value of B_L C: worst-phase shift of the estimate per unit neighbour amplitude."""
    _, B, _ = estimator(n, w)
    ph = 2 * math.pi * (float(FA) + d / n) * np.arange(n)
    return float(np.linalg.svd(B @ np.column_stack([np.cos(ph), -np.sin(ph)]), compute_uv=False)[0])


def leak_closed(n: int, w: str, d: float) -> float:
    """|W(d)| / W(0) from the closed forms (no design matrix)."""
    dirichlet = lambda x: abs(math.sin(math.pi * x) / (n * math.sin(math.pi * x / n)))   # noqa: E731
    if w == "rectangular":
        return dirichlet(d)
    # hann w_n = sin^2(pi (n + 1/2) / N): terms at 0 and +-1 bin
    k = np.arange(n)
    wt = np.sin(math.pi * (k + 0.5) / n) ** 2
    return float(abs(np.sum(wt * np.exp(-2j * math.pi * d * k / n))) / wt.sum())


def a50(n: int, w: str, d: float) -> float:
    """Neighbour amplitude (sigma = 1) at which the ratio of expected local and mean residual PSD is the critical
    ratio of the residual check, one line (correction note section 2). inf outside the local band."""
    X, B, _ = estimator(n, w)
    ph = 2 * math.pi * (float(FA) + d / n) * np.arange(n)
    x = np.cos(ph)
    r = x - X @ (B @ x)
    seg = min(2 ** int(math.floor(math.log2(n / 16))), G.COLOUR_MAX_SEGMENT)
    S, half = n // seg, seg // 2
    P = (np.abs(np.fft.rfft(r[:S * seg].reshape(S, seg), axis=1)) ** 2).sum(axis=0)
    dof = np.full(half + 1, 2.0 * S)
    dof[0] = dof[half] = S
    wP = dof / S * P
    c = int(round(float(FA) * seg))
    lo, hi = max(0, c - G.COLOUR_HALF_BINS), min(half, c + G.COLOUR_HALF_BINS)
    loc = list(range(lo, hi + 1))
    rest = [b for b in range(1, half) if b < lo or b > hi]
    dl, dm = dof[loc].sum(), dof[rest].sum()
    crit = float(stats.f.isf(G.COLOUR_ALPHA / 2, dl, dm))
    den = wP[loc].sum() / dl - crit * wP[rest].sum() / dm
    return math.sqrt(seg * (crit - 1) / den) if den > 0 else math.inf


def phase_averaged_miss(delta: float, q: float = stats.norm.isf(0.025)) -> float:
    f = lambda th: stats.norm.cdf(-q - delta * math.cos(th)) + stats.norm.cdf(-q + delta * math.cos(th))  # noqa: E731
    return integrate.quad(f, 0, math.pi)[0] / math.pi


@pytest.mark.parametrize("w,d,want", [("rectangular", 1.5, 0.213), ("rectangular", 2.5, 0.128),
                                      ("rectangular", 6.5, 0.0498), ("rectangular", 100.5, 0.0039),
                                      ("hann", 1.0, 0.5), ("hann", 1.5, 0.170), ("hann", 2.5, 0.0243),
                                      ("hann", 6.5, 0.00119), ("hann", 100.5, 3.2e-7)])
def test_leakage_table_by_two_routes(w, d, want):
    num, closed = leak_numeric(1024, w, d), leak_closed(1024, w, d)
    assert num == pytest.approx(want, rel=0.03)
    # the image term (the component at -f) is the only difference between the two routes
    assert num == pytest.approx(closed, rel=0.05, abs=2e-3 if w == "rectangular" else 1e-8)


def test_envelopes_and_largest_side_lobes():
    rect = max(leak_closed(1024, "rectangular", d) for d in np.linspace(1, 2, 201))
    hann = max(leak_closed(1024, "hann", d) for d in np.linspace(2, 3, 201))
    assert rect == pytest.approx(0.217, abs=1e-3) and hann == pytest.approx(0.0267, abs=1e-4)
    # zeros at the main-lobe edge used by revision 2, and at integer spacings
    assert leak_closed(1024, "rectangular", 1.0) < 1e-12 and leak_closed(1024, "hann", 2.0) < 1e-12
    # envelope: rectangular falls as 1/d, hann as 1/d^3 (half-integer spacings are the side-lobe peaks)
    for w, power in (("rectangular", 1), ("hann", 3)):
        ratio = leak_closed(4096, w, 8.5) / leak_closed(4096, w, 16.5)
        assert ratio == pytest.approx((16.5 / 8.5) ** power, rel=0.03)


def test_bias_that_passes_the_residual_check():
    """The numbers of the note: a50 in standard deviations and the bias at a50; rectangular above one standard
    deviation at 2.5 bins, hann about a fifth; outside the band the check does not bound the amplitude."""
    got = {}
    for w in ("rectangular", "hann"):
        sd = estimator(1024, w)[2]
        for d in (2.5, 6.5, 100.5):
            a = a50(1024, w, d)
            got[w, d] = (a / sd, a * leak_numeric(1024, w, d) / sd)
    assert got["rectangular", 2.5] == pytest.approx((10.6, 1.36), rel=0.02)
    assert got["rectangular", 6.5] == pytest.approx((10.4, 0.52), rel=0.02)
    assert got["hann", 2.5] == pytest.approx((8.6, 0.21), rel=0.02)
    assert got["hann", 6.5][1] == pytest.approx(0.010, rel=0.05)
    assert math.isinf(got["rectangular", 100.5][0]) and math.isinf(got["hann", 100.5][0])
    assert got["rectangular", 2.5][1] > 1.0 > 0.3 > got["hann", 2.5][1]
    # amplitude that biases one standard deviation outside the band
    assert 1 / leak_numeric(1024, "rectangular", 100.5) == pytest.approx(253, rel=0.02)
    assert 1 / leak_numeric(1024, "hann", 100.5) == pytest.approx(3.1e6, rel=0.03)


def test_phase_averaged_miss_rate_formula():
    assert phase_averaged_miss(0.0) == pytest.approx(0.05, abs=1e-9)
    for delta, want in ((0.19, 0.052), (0.21, 0.053), (0.40, 0.059), (1.02, 0.112), (1.36, 0.162)):
        assert phase_averaged_miss(delta) == pytest.approx(want, abs=6e-4)
    # second route: direct average over a phase grid
    th = (np.arange(4000) + 0.5) * math.pi / 4000
    q = stats.norm.isf(0.025)
    direct = float(np.mean(stats.norm.cdf(-q - 1.02 * np.cos(th)) + stats.norm.cdf(-q + 1.02 * np.cos(th))))
    assert direct == pytest.approx(phase_averaged_miss(1.02), abs=1e-7)


# ------------------------------------------------------------------------------------------------ R-1 in the gate
def test_revision_3_identity_and_table():
    assert (G.REVISION_2_1, G.REVISION_2_1_LABEL) == (3, "2.1")
    assert G.LEAKAGE_BOUNDED_WEIGHTINGS == frozenset({"hann"})
    assert G.leakage_bounded("hann") and not G.leakage_bounded("rectangular") and not G.leakage_bounded("blackman")
    assert set(G.UNMODELLED_CONDITIONAL_CODES) == {"LEAKAGE_NOT_BOUNDED", "NEIGHBOUR_CHECK_NOT_ASSESSED"}
    assert G.GATE_REVISION == 1
    m, nz = TG.fixtures()["reference_hann"]
    g = G.evaluate(m, noise=nz, revision=3)
    assert g["gate"] == {"id": "line-claims", "revision": 3, "label": "2.1", "base_revision": 2}
    for bad in (0, 4, 2.1, "3", None):
        with pytest.raises(ValueError):
            G.evaluate(m, noise=nz, revision=bad)


def test_rectangular_every_stated_claim_becomes_conditional_and_nothing_else_moves():
    m, nz = TG.fixtures()["reference_rectangular"]
    g2, g3 = G.evaluate(m, noise=nz, revision=2), G.evaluate(m, noise=nz, revision=3)
    seen = set()
    for c2, c3 in zip(g2["claims"], g3["claims"]):
        for k in CLAIMS:
            a, b = c2[k]["status"], c3[k]["status"]
            seen.add((k, a))
            assert b == (G.CONDITIONAL if a in STATED else a)
        assert G.LEAKAGE_QUALIFIER in c3["qualifiers"] and "LEAKAGE_NOT_BOUNDED" in c3["conditions"]
        assert c3["conditions"][:-1] == c2["conditions"]
        assert G.conditional_on_no_unmodelled_component(c3) and not G.conditional_on_no_unmodelled_component(c2)
        # a conditional non-detection keeps its statement and its limit
        if c3["non_detection"]["status"] == G.CONDITIONAL:
            assert c3["non_detection"]["statement"] == G.NOT_DETECTED_STATEMENT
            assert c3["non_detection"]["detection_limit_amplitude"] > 0
    # every kind of starting status occurred on this fixture
    assert {("presence", G.PERMITTED), ("amplitude_interval", G.PERMITTED), ("amplitude_interval", G.WITHHELD),
            ("phase_interval", G.APPROXIMATE), ("phase_interval", G.WITHHELD), ("non_detection", G.PERMITTED),
            ("non_detection", G.NOT_APPLICABLE)} <= seen
    assert not any(s in STATED for row in statuses(g3) for s in row.values())
    cond = [c for c in g3["conditions"] if c["code"] == "LEAKAGE_NOT_BOUNDED"]
    assert len(cond) == 1 and cond[0]["lines"] == "all" and "alias" not in cond[0]["detail"]
    assert g3["conditions"][:-1] == g2["conditions"]
    assert g3["scope"]["leakage_bounded"] is False and g3["scope"]["resolution_cell_half_width_bins"] == "1"
    G.check_output_r2(g3)


@pytest.mark.parametrize("name", ["reference_hann", "residual_hann", "coloured", "low_snr", "short_record",
                                  "unresolved"])
def test_hann_claims_are_exactly_those_of_revision_2(name):
    m, nz = TG.fixtures()[name]
    assert m.weighting == "hann"
    g2, g3 = G.evaluate(m, noise=nz, revision=2), G.evaluate(m, noise=nz, revision=3)
    assert text(g3["claims"]) == text(g2["claims"]) and text(g3["conditions"]) == text(g2["conditions"])
    assert not any(c["code"] == "LEAKAGE_NOT_BOUNDED" for c in g3["conditions"])
    assert g3["scope"]["leakage_bounded"] is True and g3["scope"]["resolution_cell_half_width_bins"] == "2"
    for k in ("colour_test", "residual_check", "separation", "record", "rule"):
        assert text(g3[k]) == text(g2[k])
    assert g3["rules"][:len(g2["rules"])] == g2["rules"] and len(g3["rules"]) == len(g2["rules"]) + 2


def test_unknown_weighting_stays_withheld_and_gets_no_leakage_condition():
    m, nz = TG.fixtures()["reference_hann"]
    m2 = copy.copy(m)
    m2.weighting = "blackman"
    g3 = G.evaluate(m2, noise=nz, revision=3)
    codes = {c["code"] for c in g3["conditions"]}
    assert "WINDOW_NOT_CHARACTERISED" in codes and "LEAKAGE_NOT_BOUNDED" not in codes
    assert all(s in (G.WITHHELD, G.NOT_APPLICABLE) for row in statuses(g3) for s in row.values())
    assert g3["scope"]["leakage_bounded"] is False and g3["scope"]["resolution_cell_half_width_bins"] is None


def test_not_assessed_stays_not_assessed_under_rectangular_weights(monkeypatch):
    args, kw = TE.fixtures()["noise_only"]
    m = A.identify(*args, noise=kw["noise"], weighting="rectangular").measurement
    monkeypatch.setattr(G, "detection_limit", lambda *a, **k: None)
    g3 = G.evaluate(m, noise=kw["noise"], revision=3)
    nd = [c["non_detection"] for c in g3["claims"] if c["non_detection"]["status"] != G.NOT_APPLICABLE]
    assert nd and all(x["status"] == G.NOT_ASSESSED and x["statement"] == G.NOT_ASSESSED_STATEMENT for x in nd)


@pytest.mark.parametrize("name", GATE_FIXTURES)
def test_never_less_restrictive_and_earlier_revisions_unchanged(name):
    m, nz = TG.fixtures()[name]
    before1, before2 = text(G.evaluate(m, noise=nz)), text(G.evaluate(m, noise=nz, revision=2))
    g3 = G.evaluate(m, noise=nz, revision=3)
    g1, g2 = G.evaluate(m, noise=nz), G.evaluate(m, noise=nz, revision=2)
    assert text(g1) == before1 == text(G._evaluate_r1(m, noise=nz))
    assert text(g2) == before2 == text(G._evaluate_r2(m, noise=nz))
    assert g1["gate"] == {"id": "line-claims", "revision": 1} and g2["gate"] == {"id": "line-claims", "revision": 2}
    assert "scope" not in g2 and "revision_2_1" not in g2["constants"]
    for c1, c2, c3 in zip(g1["claims"], g2["claims"], g3["claims"]):
        for k in CLAIMS:
            assert RANK[c3[k]["status"]] >= RANK[c2[k]["status"]]
            assert (c3[k]["status"] == G.NOT_APPLICABLE) == (c2[k]["status"] == G.NOT_APPLICABLE)
        for k in ("presence", "amplitude_interval", "non_detection"):
            assert RANK[c3[k]["status"]] >= RANK[c1[k]["status"]]
    assert not TG.absence_or_origin_claims(g3)
    G.check_output_r2(g3)
    json.dumps(g3, default=repr)


def test_revision_2_source_is_the_a27cad3_text():
    src = GATE.read_text(encoding="utf-8").replace("\r\n", "\n")
    i = src.index("# ----------------------------------------------------------------------------------------------- "
                  "revision 2\n")
    j = src.index("\n\n\n# ------------------------------------------------------------------------------- revision 2.1")
    assert hashlib.sha256((src[i:j] + "\n").encode()).hexdigest() == R2_SOURCE_SHA256
    TG.test_revision_1_source_is_unchanged() if hasattr(TG, "test_revision_1_source_is_unchanged") else None


# --------------------------------------------------------------------------------------- R-2 in the entry point
def short_sine(n: int, weighting: str = "hann") -> tuple[tuple, dict]:
    r = TE.rng(40 if n == 511 else 41)
    fl = F(10003, 10)
    x = O.static_line(fl, TE.FS, n, 0.5j) + TE.SIG * r.standard_normal(n)
    return ((x, TE.FS, [folding.component(fl, 0.5j, "sine")]),
            {"probes": [F(5000)], "noise": TE.SIG * r.standard_normal(2048), "weighting": weighting})


def ident(spec, module=E, **extra) -> dict:
    args, kw = spec
    return module.identify(*args, **kw, **extra)


def counted_power(res: dict) -> float:
    ag = res["aggregates"]
    return ag["identified_alias_power"] + ag["intended_power"] + ag.get("identified_image_power", 0.0)


@pytest.mark.parametrize("name", sorted(TE.fixtures()))
def test_default_output_is_still_the_frozen_output_and_revision_2_is_not_touched_by_revision_3(name):
    want = text(TE.run(name, FROZEN))
    r2 = text(TE.run(name, gate_revision=2))
    r3 = TE.run(name, gate_revision=3)
    assert text(TE.run(name)) == want and text(TE.run(name, gate_revision=1)) == want
    assert text(TE.run(name, gate_revision=2)) == r2
    assert "gate_revision_2_1" not in json.loads(r2) and json.loads(r2)["gate"] == {"id": "line-claims", "revision": 2}
    assert r3["gate"]["revision"] == 3 and r3["gate"]["label"] == "2.1"
    assert not TE.claims_of_absence(r3)
    if not conditional_lines(r3):                 # the revision-2 invariants of the opt-in result hold as they are
        TE.check_r2({**r3, "gate": {"id": G.GATE_ID, "revision": 2}})
    json.dumps(r3, default=repr)


def conditional_lines(res: dict) -> list[dict]:
    return [ln for ln in res["lines"] if G.conditional_on_no_unmodelled_component(ln["claims"])]


@pytest.mark.parametrize("name", ["saw", "saw_residual_noise", "noise_only", "images", "images_one_inconsistent",
                                  "unmodelled_neighbour"])
def test_hann_long_record_aggregates_and_lines_equal_revision_2(name):
    r2, r3 = TE.run(name, gate_revision=2), TE.run(name, gate_revision=3)
    assert not conditional_lines(r3)
    assert text(r3["aggregates"]) == text(r2["aggregates"]) and text(r3["lines"]) == text(r2["lines"])
    assert set(r3) - set(r2) == {"gate_revision_2_1"}


def test_rectangular_lines_are_listed_and_never_counted():
    r2, r3 = TE.run("saw_rectangular", gate_revision=2), TE.run("saw_rectangular", gate_revision=3)
    ag2, ag3 = r2["aggregates"], r3["aggregates"]
    assert ag2["identified_alias_power"] > 0 and ag2["intended_power"] > 0 and ag2["worst_identified_alias"]
    assert ag3["identified_alias_power"] == 0.0 and ag3["intended_power"] == 0.0
    assert ag3["identified_image_power"] == 0.0 and ag3["image_lines"] == []
    assert ag3["worst_identified_alias"] is None and ag3["alias_to_signal_db"] is None
    listed = {e["observed_hz"]: e for e in ag3["excluded_lines"]}
    n_cond = 0
    for l2, l3 in zip(r2["lines"], r3["lines"]):
        if not l3["contributions"]:
            continue
        assert l3["observed_hz"] in listed                       # every modelled line is listed
        if l3["amplitude"] is not None and l3["claims"]["presence"]["value"] == "detected" \
                and l3["status"] != E.WITHHELD and len({c["role"] for c in l3["contributions"]}) == 1:
            assert listed[l3["observed_hz"]]["why"] == E.CONDITIONAL_NOT_COUNTED
            assert l3["claims"]["amplitude_interval"]["status"] == G.CONDITIONAL
            assert l3["amplitude"] == l2["amplitude"] and l3["amplitude_interval"] == l2["amplitude_interval"]
            n_cond += 1
    assert n_cond >= 15
    # no line is reported below the noise floor: the conditional non-detection is withheld
    assert not any(ln["status"] == A.BELOW_FLOOR for ln in r3["lines"])
    probe = next(ln for ln in r3["lines"] if ln["role"] == A.PROBE)
    assert probe["status"] == E.WITHHELD and "gate revision 2.1" in probe["reason"]
    assert r3["gate_revision_2_1"]["scope"]["leakage_bounded"] is False


@pytest.mark.parametrize("n,counted", [(511, False), (512, True)])
def test_short_record_boundary_of_the_aggregate_rule(n, counted):
    """N = 511: the residual check cannot run, the claims are conditional and the line is listed, not counted.
    N = 512: the check runs and the line is counted. Revision 2 counts both."""
    spec = short_sine(n)
    r2, r3 = ident(spec, gate_revision=2), ident(spec, gate_revision=3)
    assert r2["aggregates"]["intended_power"] == pytest.approx(0.125, rel=1e-3)
    has = any(c["code"] == "NEIGHBOUR_CHECK_NOT_ASSESSED" for c in r3["gate_conditions"])
    assert has is (not counted)
    if counted:
        assert r3["aggregates"]["intended_power"] == r2["aggregates"]["intended_power"]
        assert r3["aggregates"]["excluded_lines"] == []
    else:
        assert r3["aggregates"]["intended_power"] == 0.0
        assert [e["why"] for e in r3["aggregates"]["excluded_lines"]] == [E.CONDITIONAL_NOT_COUNTED]
        assert r3["lines"][0]["amplitude"] == r2["lines"][0]["amplitude"] is not None
    assert not TE.claims_of_absence(r3)


def test_image_lines_with_a_conditional_claim_go_to_the_image_list():
    args, kw = TE.fixtures()["images"]
    r2 = E.identify(*args, **kw, weighting="rectangular", gate_revision=2)
    r3 = E.identify(*args, **kw, weighting="rectangular", gate_revision=3)
    assert r2["aggregates"]["identified_image_power"] > 0
    ag = r3["aggregates"]
    assert ag["identified_image_power"] == 0.0 and ag["image_lines"] == [] and ag["intended_power"] == 0.0
    assert [e["why"] for e in ag["excluded_image_lines"]] == [E.CONDITIONAL_NOT_COUNTED] * 2
    assert [e["role"] for e in ag["excluded_lines"]] == [A.INTENDED]
    assert ag["identified_alias_power"] == 0.0


def test_sweep_uses_revision_3_in_every_condition_and_attributes_nothing_new():
    conds = TE.sweep_conditions()
    s2 = E.identify_sweep(conds, TE.FS, probes=[F(15001, 2)], gate_revision=2)
    s3 = E.identify_sweep(conds, TE.FS, probes=[F(15001, 2)], gate_revision=3)
    assert s3["gate"] == {"id": G.GATE_ID, "revision": 3, "label": "2.1"}
    assert [c["gate"]["revision"] for c in s3["conditions"]] == [3, 3, 3]
    assert text(s3["attributions"]) == text(s2["attributions"])          # hann, N = 8192: nothing conditional
    sr = E.identify_sweep(conds, TE.FS, probes=[F(15001, 2)], gate_revision=3, weighting="rectangular")
    assert all(a["status"] == "not_attributed" for a in sr["attributions"].values())
    assert s2["gate"] == {"id": G.GATE_ID, "revision": 2}


# --------------------------------------------------------------------------------------------------- mutations
def gate_mutant(old: str, new: str) -> types.ModuleType:
    src = GATE.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert src.count(old) == 1, f"mutation site not unique or missing: {old!r}"
    mod = types.ModuleType("line_gate_mutant")
    mod.__dict__["__name__"] = "line_gate_mutant"
    import sys
    sys.modules["line_gate_mutant"] = mod                     # dataclass needs the module to be importable
    try:
        exec(compile(src.replace(old, new), "line_gate_mutant", "exec"), mod.__dict__)   # noqa: S102 - test only
    finally:
        del sys.modules["line_gate_mutant"]
    return mod


def entry_mutant(old: str | None = None, new: str | None = None, gate: types.ModuleType | None = None):
    src = ENTRY.read_text(encoding="utf-8").replace("\r\n", "\n")
    if old is not None:
        assert src.count(old) == 1, f"mutation site not unique or missing: {old!r}"
        src = src.replace(old, new)
    mod = types.ModuleType("aliasing_entry_mutant")
    exec(compile(src, "aliasing_entry_mutant", "exec"), mod.__dict__)   # noqa: S102 - test only
    if gate is not None:
        mod.G = gate
    return mod


def rect_states_nothing(Gm) -> None:
    m, nz = TG.fixtures()["reference_rectangular"]
    g3 = Gm.evaluate(m, noise=nz, revision=3)
    assert not any(s in STATED for row in statuses(g3) for s in row.values())
    assert any(s == G.CONDITIONAL for row in statuses(g3) for s in row.values())
    assert all("LEAKAGE_NOT_BOUNDED" in c["conditions"] for c in g3["claims"])


def test_gm1_rectangular_added_to_the_bounded_table():
    rect_states_nothing(G)
    with pytest.raises(AssertionError):
        rect_states_nothing(gate_mutant('LEAKAGE_BOUNDED_WEIGHTINGS = frozenset({"hann"})',
                                        'LEAKAGE_BOUNDED_WEIGHTINGS = frozenset({"hann", "rectangular"})'))


def test_gm2_approximate_claims_left_stated():
    with pytest.raises(AssertionError):
        rect_states_nothing(gate_mutant("                if st in (PERMITTED, APPROXIMATE):\n                    "
                                        "c[k][\"status\"] = CONDITIONAL",
                                        "                if st in (PERMITTED,):\n                    "
                                        "c[k][\"status\"] = CONDITIONAL"))


def test_gm3_withheld_instead_of_conditional_is_refused_by_the_output_check():
    Gm = gate_mutant("                    c[k][\"status\"] = CONDITIONAL", "                    c[k][\"status\"] = WITHHELD")
    args, kw = TE.fixtures()["noise_only"]
    m = A.identify(*args, noise=kw["noise"], weighting="rectangular").measurement
    assert G.evaluate(m, noise=kw["noise"], revision=3)["claims"][0]["non_detection"]["status"] == G.CONDITIONAL
    with pytest.raises(RuntimeError, match="non-detection record"):
        Gm.evaluate(m, noise=kw["noise"], revision=3)


def test_gm4_condition_code_not_recorded_on_the_claim():
    Gm = gate_mutant('            c["conditions"] = list(c["conditions"]) + [LEAKAGE_NOT_BOUNDED]\n', "")
    with pytest.raises(AssertionError):
        rect_states_nothing(Gm)
    args, kw = TE.fixtures()["saw_rectangular"]                # and the entry point would count the lines again
    with config.use(config.load("8.0.0")):
        assert counted_power(entry_mutant(gate=Gm).identify(*args, **kw, gate_revision=3)) > 0
        assert counted_power(E.identify(*args, **kw, gate_revision=3)) == 0.0


def test_gm5_rule_applied_to_every_weighting():
    Gm = gate_mutant("    unbounded = hw is not None and not leakage_bounded(m.weighting)\n",
                     "    unbounded = hw is not None\n")
    m, nz = TG.fixtures()["reference_hann"]
    assert text(G.evaluate(m, noise=nz, revision=3)["claims"]) == text(G.evaluate(m, noise=nz, revision=2)["claims"])
    assert text(Gm.evaluate(m, noise=nz, revision=3)["claims"]) != text(G.evaluate(m, noise=nz, revision=2)["claims"])


def test_em1_aggregate_rule_removed():
    Em = entry_mutant("        if (r3 and counted and len(roles) == 1", "        if (False and counted and len(roles) == 1")
    args, kw = TE.fixtures()["saw_rectangular"]
    assert counted_power(E.identify(*args, **kw, gate_revision=3)) == 0.0
    assert counted_power(Em.identify(*args, **kw, gate_revision=3)) > 0
    assert Em.identify(*args, **kw, gate_revision=3)["aggregates"]["worst_identified_alias"] is not None


def test_em2_short_record_code_dropped_from_the_aggregate_rule():
    Gm = gate_mutant("UNMODELLED_CONDITIONAL_CODES = (LEAKAGE_NOT_BOUNDED, NEIGHBOUR_CHECK_NOT_ASSESSED)",
                     "UNMODELLED_CONDITIONAL_CODES = (LEAKAGE_NOT_BOUNDED,)")
    spec = short_sine(511)
    assert ident(spec, gate_revision=3)["aggregates"]["intended_power"] == 0.0
    assert ident(spec, entry_mutant(gate=Gm), gate_revision=3)["aggregates"]["intended_power"] > 0.1


def test_em3_entry_point_calls_revision_2_for_revision_3():
    Em = entry_mutant("G.evaluate(rec.measurement, noise=noise, revision=gate_revision) if r2",
                      "G.evaluate(rec.measurement, noise=noise, revision=2) if r2")
    args, kw = TE.fixtures()["saw_rectangular"]
    with pytest.raises(KeyError):                             # no scope: the revision-2 record has none
        Em.identify(*args, **kw, gate_revision=3)


def test_em4_default_switched_to_revision_3():
    src = ENTRY.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert src.count("gate_revision: int = 1)") == 3          # the two public signatures and _gated_status
    mod = types.ModuleType("aliasing_entry_mutant")
    exec(compile(src.replace("gate_revision: int = 1)", "gate_revision: int = 3)"), "m", "exec"),   # noqa: S102
         mod.__dict__)
    assert text(TE.run("saw_rectangular")) == text(TE.run("saw_rectangular", FROZEN))
    assert text(TE.run("saw_rectangular", mod)) != text(TE.run("saw_rectangular", FROZEN))
    assert E.identify.__kwdefaults__["gate_revision"] == 1 and E.identify_sweep.__kwdefaults__["gate_revision"] == 1
    assert G.evaluate.__kwdefaults__["revision"] == 1


def test_em5_sweep_passes_revision_2_on_for_revision_3():
    Em = entry_mutant("noise=c.get(\"noise\"), weighting=weighting, gate_revision=3))",
                      "noise=c.get(\"noise\"), weighting=weighting, gate_revision=2))")
    s = Em.identify_sweep(TE.sweep_conditions(), TE.FS, probes=[F(15001, 2)], gate_revision=3)
    assert [c["gate"]["revision"] for c in s["conditions"]] == [2, 2, 2]            # the test above requires 3
