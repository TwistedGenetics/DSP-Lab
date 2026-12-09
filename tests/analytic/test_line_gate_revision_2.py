"""M2.3 line-claim gate, revision 2 (docs/M2_3_GATE_REVISION_2_DESIGN.md).

Each new rule on both sides of its boundary; mutation exposure (M1 to M8); revision 1 unchanged; no claim of absence
for a withheld or undetected line. No new seed root: the noise draws are the Stage C analytic fixture streams
(label below; streams 0, 30, 31, 32, 33 as in tests/analytic/test_aliasing_stage_c.py; deterministic fixtures, not
statistical evidence). Expected constants come from the committed M2.6 round-4 result and from closed forms here."""
from __future__ import annotations

import copy
import functools
import hashlib
import json
import math
import re
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest
from scipy import signal as sps

from dsp_lab import config
from dsp_lab.analysis import aliasing as A, folding, lines as L
from dsp_lab.reference import estimators as RE, series
from dsp_lab.runner import line_gate as G
from dsp_lab.signals import oscillators as O

ROOT = Path(__file__).resolve().parents[2]
FS = F(48000)
N = 8192
BIN = FS / N
SEED_LABEL = "DSP-LAB M2.3 Stage C analytic test fixtures (deterministic, not statistical evidence)"
SEED = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % 2**63
SIG = 1e-4
AMPS = series.saw_series(np.arange(1, 20))
F0 = F(1997)
CLAIMS = ("presence", "amplitude_interval", "phase_interval", "non_detection")
RANK = {G.NOT_APPLICABLE: -1, G.PERMITTED: 0, G.APPROXIMATE: 1, G.CONDITIONAL: 2, G.WITHHELD: 3, G.NOT_ASSESSED: 3}
# revision-1 source at bf8bf42 (LF line endings): body of evaluate, and colour_test + detection_limit
R1_BODY_SHA256 = "13e73b1fa6afa65084b0e986f6f1f1bf43c4d42138c897bb5722df5745e608fd"
R1_HELPERS_SHA256 = "438935aa8b4f14551e8595eacfcc3b8a46e52b233123c846b3e9d43bf9da7027"


def _cfg():
    return config.use(config.load("8.0.0"))


@pytest.fixture(autouse=True)
def cfg():
    with _cfg():
        yield


def rng(*k: int) -> np.random.Generator:
    return np.random.default_rng([SEED, *k])


def saw_model(amps=AMPS):
    return [folding.component(k * F0, complex(amps[k - 1]), f"harmonic {k}") for k in range(1, 20)]


@functools.cache
def base():
    r = rng(0)
    return O.additive(F0, FS, N, AMPS) + SIG * r.standard_normal(N), SIG * r.standard_normal(N)


def _ar1(n: int, phi: float, r: np.random.Generator) -> np.ndarray:
    return sps.lfilter([1.0], [1.0, -phi], r.standard_normal(n))


@functools.cache
def fixtures() -> dict:
    """The Stage C C-4/C-5 situations as (measurement, noise reference or None)."""
    out = {}
    with _cfg():
        x, nz = base()
        for wt in ("hann", "rectangular"):
            out[f"reference_{wt}"] = (A.identify(x, FS, saw_model(), probes=[F(7001)], noise=nz,
                                                 weighting=wt).measurement, nz)
        out["residual_hann"] = (A.identify(x, FS, saw_model(), probes=[F(7001)]).measurement, None)
        r = rng(30)
        xc = O.additive(F0, FS, N, AMPS) + 1e-3 * _ar1(N, 0.7, r)
        nc = 1e-3 * _ar1(N, 0.7, r)
        out["coloured"] = (A.identify(xc, FS, saw_model(), noise=nc).measurement, nc)
        f1 = F(1000)
        f2 = f1 + F(2, 10) * BIN
        r = rng(31)
        xu = O.static_line(f1, FS, N, 0.3) + O.static_line(f2, FS, N, 0.2j) + SIG * r.standard_normal(N)
        nu_ = SIG * r.standard_normal(N)
        out["unresolved"] = (L.measure(xu, FS, [f1, f2], noise=nu_), nu_)
        xs = O.additive(F0, FS, 96, AMPS) + SIG * rng(32).standard_normal(96)
        out["short_residual"] = (A.identify(xs, FS, saw_model(), weighting="rectangular").measurement, None)
        amps = AMPS.copy()
        amps[12] = amps[12] * 2e-5
        r = rng(33)
        xl = O.additive(F0, FS, N, amps) + SIG * r.standard_normal(N)
        nl = SIG * r.standard_normal(N)
        out["low_snr"] = (A.identify(xl, FS, saw_model(amps), noise=nl).measurement, nl)
        m, nz0 = out["reference_hann"]
        m2 = copy.copy(m)
        m2.noise = {**m.noise, "dof": 30.0}
        out["short_record"] = (m2, nz0)
    return out


def with_line(m: L.LineMeasurement, i: int, **changes) -> L.LineMeasurement:
    m2 = copy.copy(m)
    m2.lines = copy.deepcopy(m.lines)
    m2.lines[i].update(changes)
    return m2


def claim(g: dict, i: int) -> dict:
    return g["claims"][i]


def codes(g: dict) -> set[str]:
    return {c["code"] for c in g["conditions"]}


def strings(o) -> list[str]:
    if isinstance(o, str):
        return [o]
    if isinstance(o, dict):
        return [s for k, v in o.items() for s in strings(k) + strings(v)]
    if isinstance(o, (list, tuple)):
        return [s for v in o for s in strings(v)]
    return []


ALLOWED = ("not absent", "never absence", "never as absent", "presence or absence", "is not absence")


def absence_or_origin_claims(g: dict) -> list[str]:
    """Strings of a gate record that state absence, or name aliasing, outside the fixed negated phrases."""
    bad = []
    for s in strings(g):
        t = s.lower()
        for a in ALLOWED:
            t = t.replace(a, "")
        if re.search(r"absen|alias|no component|free of|clean", t):
            bad.append(s)
    return bad


# ------------------------------------------------------------------------------------ constants and derivations
def test_phase_threshold_is_the_committed_round4_number():
    """LIM-104: the gate constant equals the reference constant and the committed result; the result shows 0.933 at
    SNR 3 and validity (0.95 +- 0.005) only from about 5.45."""
    d = json.loads((ROOT / "results/research/m2_6/round4_statistics.json").read_text(encoding="utf-8"))
    ph = d["L_low_snr_coverage"]
    assert G.PHASE_MIN_SNR == RE.PHASE_DELTA_MIN_SNR == ph["phase_delta_min_snr_constant"] == 5.5
    delta = ph["phase"]["delta"]
    assert 5.0 < delta["valid_from_rho_within_0p005"] <= G.PHASE_MIN_SNR
    cov = dict(zip(np.round(delta["rho"], 6).tolist(), delta["coverage"]))
    assert abs(cov[3.0] - 0.9334) < 5e-4 and cov[3.0] < 0.945
    assert all(c >= 0.945 for r, c in cov.items() if r >= G.PHASE_MIN_SNR)
    assert any(c < 0.945 for r, c in cov.items() if 3.0 <= r < G.PHASE_MIN_SNR)
    assert G.PHASE_MAX_ANISOTROPY == 1e-3
    at, _ = RE.phase_interval_coverage(G.PHASE_MIN_SNR, method="delta")      # exact, independent of the gate
    at3, _ = RE.phase_interval_coverage(3.0, method="delta")
    assert abs(at - 0.95) <= 0.005 and abs(at3 - 0.9334) < 5e-4


@pytest.mark.parametrize("name,side,corr", [("rectangular", 0.2172, 0.2172), ("hann", 0.02671, 1 / 6)])
def test_main_lobe_half_width_is_derived_from_the_weights(name, side, corr):
    """Design 3.1: H_w is the first zero of the transform of lines.weights; beyond it the coupling is bounded by the
    side lobes, and the noise correlation (transform of w^2) by the stated value."""
    n = 512
    w = L.weights(name, n)
    d = np.arange(1, 8 * 400 + 1) / 400.0                       # 0.0025 to 8 bins
    E = np.exp(-2j * np.pi * np.outer(d, np.arange(n)) / n)
    W = np.abs(E @ w) / w.sum()
    first_zero = d[np.argmax(W < 1e-9)]
    H = float(G.main_lobe_half_width(name))
    assert first_zero == pytest.approx(H, abs=1e-12)
    assert np.all(np.diff(W[d <= H]) < 0)                       # monotonic main lobe
    assert W[d >= H].max() == pytest.approx(side, rel=2e-3)
    W2 = np.abs(E @ w**2) / (w**2).sum()
    assert W2[d >= H].max() == pytest.approx(corr, rel=2e-3)
    assert G.main_lobe_half_width("kaiser") is None


# ------------------------------------------------------------------------------------------ revision 1 unchanged
def test_revision_1_source_is_unchanged():
    """The revision-1 decision code is the text committed at bf8bf42 (hashes taken with LF line endings)."""
    src = (ROOT / "src/dsp_lab/runner/line_gate.py").read_text(encoding="utf-8").replace("\r\n", "\n")
    i = src.index("def _evaluate_r1(")
    j = src.index('"""\n', src.index('"""', i) + 3) + 4
    body = src[j:j + re.search(r"\n\n\n(?=\S)", src[j:]).start()].rstrip() + "\n"
    assert hashlib.sha256(body.encode()).hexdigest() == R1_BODY_SHA256
    helpers = src[src.index("def colour_test"):src.index("def _low_snr_lines")]
    assert hashlib.sha256(helpers.encode()).hexdigest() == R1_HELPERS_SHA256
    assert (G.GATE_REVISION, G.MIN_RESIDUAL_MARGIN, G.MIN_NOISE_DOF, G.LOW_SNR_RATIO_DEFAULT, G.COLOUR_ALPHA,
            G.COLOUR_HALF_BINS, G.DETECTION_LIMIT_PD) == (1, 50, 50, 3.0, 0.001, 4, 0.9)


R1_EXPECTED = {     # condition codes of revision 1 on the existing fixtures (as asserted by the Stage C tests)
    "reference_hann": {"LOW_SNR"}, "reference_rectangular": {"LOW_SNR"},
    "residual_hann": {"NOISE_MODEL_UNVERIFIED", "DOF_APPROXIMATE", "LOW_SNR"},
    "unresolved": {"UNRESOLVED_COMPONENT"}, "short_record": {"SHORT_RECORD", "LOW_SNR"},
}


@pytest.mark.parametrize("name", ["reference_hann", "reference_rectangular", "residual_hann", "coloured",
                                  "unresolved", "short_residual", "low_snr", "short_record"])
def test_revision_1_results_are_unchanged_on_the_existing_fixtures(name):
    """The default is revision 1; it equals the explicit revision 1 and the untouched revision-1 function, has the
    revision-1 keys only, and is not altered by a revision-2 evaluation of the same measurement."""
    m, nz = fixtures()[name]
    before = G.evaluate(m, noise=nz)
    assert before["gate"] == {"id": "line-claims", "revision": 1}
    assert set(before) == {"gate", "constants", "conditions", "colour_test", "claims", "rule"}
    assert all(set(c) == {"index", "presence", "amplitude_interval", "non_detection", "qualifiers", "conditions"}
               for c in before["claims"])
    snapshot = json.dumps(before, sort_keys=True)
    G.evaluate(m, noise=nz, revision=2)
    assert json.dumps(G.evaluate(m, noise=nz), sort_keys=True) == snapshot
    assert json.dumps(G.evaluate(m, noise=nz, revision=1), sort_keys=True) == snapshot
    assert json.dumps(G._evaluate_r1(m, noise=nz), sort_keys=True) == snapshot
    if name in R1_EXPECTED:
        assert codes(before) == R1_EXPECTED[name]
    if name == "coloured":
        assert "COLOURED_NOISE_AT_LINE" in codes(before)
    if name == "short_residual":
        assert "RESIDUAL_DOF_INSUFFICIENT" in codes(before)
    if name == "low_snr":
        assert sum("LOW_SNR" in c["conditions"] for c in before["claims"]) == 1


def test_unknown_revision_is_rejected():
    m, nz = fixtures()["reference_hann"]
    with pytest.raises(ValueError):
        G.evaluate(m, noise=nz, revision=4)       # 3 is revision 2.1 since round 10


# ---------------------------------------------------------------------------- never less restrictive (hard rule 3)
def never_weaker(m, nz) -> bool:
    g1, g2 = G.evaluate(m, noise=nz), G.evaluate(m, noise=nz, revision=2)
    ok = {c["code"] for c in g1["conditions"]} <= {c["code"] for c in g2["conditions"]}
    for c1, c2 in zip(g1["claims"], g2["claims"]):
        for k in ("presence", "amplitude_interval", "non_detection"):
            ok &= RANK[c2[k]["status"]] >= RANK[c1[k]["status"]]
        if c2["phase_interval"]["status"] != G.NOT_APPLICABLE:
            ok &= RANK[c2["phase_interval"]["status"]] >= max(RANK[c1["amplitude_interval"]["status"]], 1)
        ok &= set(c1["conditions"]) <= set(c2["conditions"])
    return bool(ok)


@pytest.mark.parametrize("name", sorted(["reference_hann", "reference_rectangular", "residual_hann", "coloured",
                                         "unresolved", "short_residual", "low_snr", "short_record"]))
def test_revision_2_is_never_less_restrictive_than_revision_1(name):
    assert never_weaker(*fixtures()[name])


# -------------------------------------------------------------------------------------------- phase (LIM-104)
def phase_line(snr: float, aniso: float = 0.0):
    """Line 0 of the reference fixture with an isotropic (or stated) covariance and |c| = snr * sqrt(lambda_max)."""
    m, nz = fixtures()["reference_hann"]
    s2 = 1e-12
    amp = float(m.lines[0]["amplitude"])
    cov = [[s2 * amp**2 / snr**2 / (1.0 + aniso), 0.0], [0.0, s2 * amp**2 / snr**2]]
    cov = (np.array(cov) / s2).tolist()
    return with_line(m, 0, covariance=cov), nz


def phase_status(snr: float, aniso: float = 0.0) -> str:
    m, nz = phase_line(snr, aniso)
    return claim(G.evaluate(m, noise=nz, revision=2), 0)["phase_interval"]["status"]


def test_phase_interval_is_withheld_below_snr_5p5_and_amplitude_is_unaffected():
    assert phase_status(5.5 * (1 + 1e-9)) == G.APPROXIMATE
    assert phase_status(5.5 * (1 - 1e-9)) == G.WITHHELD
    assert phase_status(3.0) == G.WITHHELD                       # the LIM-104 gap: amplitude rule passes at 3
    for snr in (5.5 * (1 - 1e-9), 3.5):
        m, nz = phase_line(snr)
        g1, g2 = G.evaluate(m, noise=nz), G.evaluate(m, noise=nz, revision=2)
        assert "PHASE_LOW_SNR" in claim(g2, 0)["conditions"]
        assert claim(g2, 0)["amplitude_interval"] == claim(g1, 0)["amplitude_interval"] == {"status": G.PERMITTED}
        assert claim(g2, 0)["presence"] == claim(g1, 0)["presence"]
    cond = next(c for c in G.evaluate(phase_line(4.0)[0], revision=2)["conditions"] if c["code"] == "PHASE_LOW_SNR")
    assert cond["limitation"] == "LIM-104"


def test_phase_interval_needs_an_isotropic_block():
    assert phase_status(100.0, 1e-3 * (1 - 1e-6)) == G.APPROXIMATE
    assert phase_status(100.0, 1e-3 * (1 + 1e-6)) == G.WITHHELD
    m, nz = phase_line(100.0, 0.05)
    assert "PHASE_COVERAGE_NOT_SHOWN" in claim(G.evaluate(m, noise=nz, revision=2), 0)["conditions"]


def test_phase_claim_is_never_permitted_and_real_lines_have_none():
    for name, (m, nz) in fixtures().items():
        g = G.evaluate(m, noise=nz, revision=2)
        for r, c in zip(m.lines, g["claims"]):
            ph = c["phase_interval"]["status"]
            assert ph != G.PERMITTED, name
            if c["amplitude_interval"]["status"] == G.WITHHELD:
                assert ph == G.WITHHELD, name
    x, nz = base()
    m = L.measure(x, FS, [F(0), F0, FS / 2], noise=nz)
    g = G.evaluate(m, noise=nz, revision=2)
    assert [c["phase_interval"]["status"] for c in g["claims"]] == [G.NOT_APPLICABLE, G.APPROXIMATE,
                                                                    G.NOT_APPLICABLE]
    m2, nz2 = fixtures()["short_record"]
    assert all(c["phase_interval"]["status"] == G.WITHHELD for c in G.evaluate(m2, noise=nz2, revision=2)["claims"])


# ------------------------------------------------------------------------------------- separation (main lobe)
def pair(spacing_bins: F, weighting: str):
    x, nz = base()
    f1 = F(1000)
    f2 = f1 + spacing_bins * BIN
    y = x + np.asarray(O.static_line(f1, FS, N, 0.3)) + np.asarray(O.static_line(f2, FS, N, 0.2j))
    return L.measure(y, FS, [f1, f2, F0], noise=nz, weighting=weighting), nz


def pair_withheld(spacing_bins: F, weighting: str) -> bool:
    m, nz = pair(spacing_bins, weighting)
    g = G.evaluate(m, noise=nz, revision=2)
    hit = [all(claim(g, i)[k]["status"] in (G.WITHHELD, G.NOT_APPLICABLE) for k in CLAIMS) and
           "OVERLAPPING_COMPONENTS" in claim(g, i)["conditions"] for i in (0, 1)]
    assert hit[0] == hit[1]
    assert "OVERLAPPING_COMPONENTS" not in claim(g, 2)["conditions"]         # the distant line is untouched
    return hit[0]


@pytest.mark.parametrize("weighting,H", [("rectangular", F(1)), ("hann", F(2))])
def test_lines_inside_the_main_lobe_are_withheld(weighting, H):
    eps = F(1, 1000)
    assert pair_withheld(H - eps, weighting)
    assert not pair_withheld(H, weighting)                       # exactly at the first zero: not overlapping
    assert not pair_withheld(H + eps, weighting)
    m, nz = pair(H - eps, weighting)
    g1, g2 = G.evaluate(m, noise=nz), G.evaluate(m, noise=nz, revision=2)
    assert claim(g1, 0)["presence"] == {"status": G.PERMITTED, "value": "detected"}   # revision 1 permits it
    assert claim(g2, 0)["presence"] == {"status": G.WITHHELD, "value": None}
    assert claim(g2, 0)["non_detection"]["statement"] is None
    rec = g2["separation"]
    assert rec["main_lobe_half_width_bins"] == str(H)
    assert rec["overlaps"] == [{"lines": [0, 1], "kind": "modelled pair", "spacing_bins": float(H - eps)}]


def image_withheld(bin_: F, nyquist: bool = False) -> bool:
    x, nz = base()
    f = FS / 2 - bin_ * BIN if nyquist else bin_ * BIN
    m = L.measure(x, FS, [f, F0], noise=nz)
    g = G.evaluate(m, noise=nz, revision=2)
    return "OVERLAPPING_COMPONENTS" in claim(g, 0)["conditions"] and \
        all(claim(g, 0)[k]["status"] in (G.WITHHELD, G.NOT_APPLICABLE) for k in CLAIMS)


def test_a_line_inside_the_main_lobe_of_its_own_image_is_withheld():
    assert image_withheld(F(999, 1000)) and image_withheld(F(999, 1000), nyquist=True)     # 2b = 1.998 < 2
    assert not image_withheld(F(1)) and not image_withheld(F(1), nyquist=True)             # 2b = 2


def test_an_uncharacterised_window_withholds_everything():
    m, nz = fixtures()["reference_hann"]
    m2 = copy.copy(m)
    m2.weighting = "kaiser"
    g = G.evaluate(m2, noise=nz, revision=2)
    assert "WINDOW_NOT_CHARACTERISED" in codes(g)
    assert all(c[k]["status"] in (G.WITHHELD, G.NOT_APPLICABLE) for c in g["claims"] for k in CLAIMS)
    assert all(c["non_detection"]["statement"] is None and c["presence"]["value"] is None for c in g["claims"])


# -------------------------------------------------------------------------------- unmodelled neighbour (residual)
def neighbour(amplitude: float, offset_bins: float = 3.0, with_reference: bool = True):
    x, nz = base()
    fn = float(3 * F0) + offset_bins * float(BIN)
    y = x + amplitude * np.cos(2 * np.pi * fn * np.arange(N) / float(FS))
    return A.identify(y, FS, saw_model(), noise=nz if with_reference else None).measurement, \
        (nz if with_reference else None)


def neighbour_flagged(amplitude: float, **kw) -> bool:
    m, nz = neighbour(amplitude, **kw)
    g = G.evaluate(m, noise=nz, revision=2)
    c = [c for c in g["conditions"] if c["code"] == "UNMODELLED_NEIGHBOUR_SUSPECTED"]
    return bool(c) and 2 in c[0]["lines"]


def test_an_unmodelled_neighbour_is_flagged_by_the_residual_and_never_classified():
    assert not neighbour_flagged(0.0)
    assert neighbour_flagged(1e-3) and neighbour_flagged(1e-3, with_reference=False)
    m, nz = neighbour(3e-5)                                      # weak: the global model check does not see it
    g1, g2 = G.evaluate(m, noise=nz), G.evaluate(m, noise=nz, revision=2)
    assert "UNMODELLED_CONTENT" not in codes(g1)
    assert claim(g1, 2)["presence"] == {"status": G.PERMITTED, "value": "detected"}
    c2 = claim(g2, 2)
    assert "UNMODELLED_NEIGHBOUR_SUSPECTED" in c2["conditions"]
    assert all(c2[k]["status"] in (G.WITHHELD, G.NOT_APPLICABLE) for k in CLAIMS) and c2["presence"]["value"] is None
    assert not absence_or_origin_claims(g2)                      # never "aliasing", never absence
    cond = next(c for c in g2["conditions"] if c["code"] == "UNMODELLED_NEIGHBOUR_SUSPECTED")
    assert "origin not classified" in cond["detail"]
    far = [c for c in g2["claims"] if "UNMODELLED_NEIGHBOUR_SUSPECTED" not in c["conditions"]]
    assert far and all(c["presence"]["status"] == G.PERMITTED for c in far)


def test_residual_excess_decision_boundary():
    a = 1e-4
    assert G._residual_excess({"ratio": 1.5, "p_value": a * (1 - 1e-9)}, a)
    assert not G._residual_excess({"ratio": 1.5, "p_value": a}, a)
    assert not G._residual_excess({"ratio": 0.5, "p_value": a / 10}, a)        # a deficit is not a neighbour
    assert not G._residual_excess({"ratio": 1.0, "p_value": 0.0}, a)


def test_a_record_too_short_for_the_residual_check_makes_claims_conditional():
    x, nz = base()
    out = {}
    for n in (511, 512):
        m = L.measure(x[:n], FS, [F0, 2 * F0], noise=nz)
        out[n] = G.evaluate(m, noise=nz, revision=2)
        assert G.evaluate(m, noise=nz)["claims"][0]["presence"]["status"] == G.PERMITTED
    assert "NEIGHBOUR_CHECK_NOT_ASSESSED" in codes(out[511]) and not out[511]["residual_check"]["feasible"]
    assert "NEIGHBOUR_CHECK_NOT_ASSESSED" not in codes(out[512]) and out[512]["residual_check"]["feasible"]
    c = claim(out[511], 0)
    assert c["presence"] == {"status": G.CONDITIONAL, "value": "detected"}
    assert c["amplitude_interval"]["status"] == c["phase_interval"]["status"] == G.CONDITIONAL
    assert "conditional on no unmodelled neighbouring component" in c["qualifiers"]
    assert claim(out[512], 0)["presence"]["status"] == G.PERMITTED


# ----------------------------------------------------------------------------- short record: model-check margin
def margin_case(n: int):
    """Four interior lines (p = 8) with a noise reference; the last line is an empty probe."""
    x, nz = base()
    e = (x - O.additive(F0, FS, N, AMPS))[:n]                     # the fixture's own noise draw
    m = L.measure(O.additive(F0, FS, n, AMPS[:3]) + e, FS, [F0, 2 * F0, 3 * F0, F(15001)], noise=nz)
    assert len(m.columns) == 8 and m.lines[3]["detection"]["detected"] is False
    return m, nz


def test_model_check_margin_boundary_n_minus_2p_50():
    m, nz = margin_case(66)                                      # N - 2p = 50
    g = G.evaluate(m, noise=nz, revision=2)
    assert g["record"]["residual_margin"] == 50 and "MODEL_CHECK_UNSUPPORTED" not in codes(g)
    nd = claim(g, 3)["non_detection"]
    assert nd["status"] == G.CONDITIONAL and nd["detection_limit_amplitude"] > 0     # conditional: N < 512
    m, nz = margin_case(65)                                      # N - 2p = 49
    g1, g = G.evaluate(m, noise=nz), G.evaluate(m, noise=nz, revision=2)
    assert g["record"]["residual_margin"] == 49 and "MODEL_CHECK_UNSUPPORTED" in codes(g)
    assert claim(g1, 3)["non_detection"]["status"] == G.PERMITTED                    # revision 1 states it
    assert claim(g, 3)["non_detection"] == {"status": G.WITHHELD, "statement": None,
                                            "detection_limit_amplitude": None}
    assert "model check not supported" in claim(g, 0)["qualifiers"]


def test_residual_and_noise_dof_minimums_are_kept():
    m, nz = fixtures()["short_residual"]
    g = G.evaluate(m, revision=2)
    assert "RESIDUAL_DOF_INSUFFICIENT" in codes(g) and g["record"]["residual_margin"] == 96 - 2 * len(m.columns) < 50
    assert all(c[k]["status"] in (G.WITHHELD, G.NOT_APPLICABLE) for c in g["claims"] for k in CLAIMS)
    base_m, nz = fixtures()["reference_hann"]
    for dof, withheld in ((49.999, True), (50.0, False)):
        m2 = copy.copy(base_m)
        m2.noise = {**base_m.noise, "dof": dof}
        c = claim(G.evaluate(m2, noise=nz, revision=2), 0)
        assert (c["amplitude_interval"]["status"] == G.WITHHELD) is withheld
        assert (c["phase_interval"]["status"] == G.WITHHELD) is withheld


# ---------------------------------------------------------------------------------------- detection sensitivity
def undetected(g: dict, m) -> list[dict]:
    return [c for c, r in zip(g["claims"], m.lines) if r["detection"]["detected"] is False]


def test_every_not_detected_result_carries_its_detection_limit():
    seen = 0
    for name, (m, nz) in fixtures().items():
        g = G.evaluate(m, noise=nz, revision=2)
        for c in undetected(g, m):
            nd = c["non_detection"]
            if nd["status"] in (G.PERMITTED, G.CONDITIONAL):
                seen += 1
                assert nd["statement"] == G.NOT_DETECTED_STATEMENT and "not absent" in nd["statement"]
                assert math.isfinite(nd["detection_limit_amplitude"]) and nd["detection_limit_amplitude"] > 0
                assert nd["detection_limit_pd"] == 0.9 and 0 < nd["alpha_per_line"] < 1 and nd["dof"][1] >= 50
            else:
                assert nd == {"status": G.WITHHELD, "statement": None, "detection_limit_amplitude": None}
            assert c["presence"]["value"] is None
    assert seen >= 2
    m, nz = fixtures()["reference_hann"]
    probe = claim(G.evaluate(m, noise=nz, revision=2), len(m.lines) - 1)["non_detection"]
    r = m.lines[-1]
    lam = (probe["detection_limit_amplitude"] ** 2) / np.linalg.eigvalsh(np.array(r["covariance"])).max()
    from scipy import stats
    fcrit = stats.f.isf(probe["alpha_per_line"], 2, probe["dof"][1])
    assert stats.ncf.sf(fcrit, 2, probe["dof"][1], lam) == pytest.approx(0.9, abs=1e-6)


@pytest.mark.parametrize("bad", [None, 0.0, math.inf, math.nan, -1.0])
def test_no_computable_limit_is_not_assessed_never_not_detected(monkeypatch, bad):
    monkeypatch.setattr(G, "detection_limit", lambda *a, **k: bad)
    m, nz = fixtures()["reference_hann"]
    g = G.evaluate(m, noise=nz, revision=2)
    und = undetected(g, m)
    assert und
    for c in und:
        assert c["non_detection"] == {"status": G.NOT_ASSESSED, "statement": G.NOT_ASSESSED_STATEMENT,
                                      "detection_limit_amplitude": None}
        assert "DETECTION_LIMIT_NOT_COMPUTABLE" in c["conditions"]
    assert "DETECTION_LIMIT_NOT_COMPUTABLE" in codes(g) and not absence_or_origin_claims(g)


def test_output_invariants_reject_a_statement_without_a_limit():
    m, nz = fixtures()["reference_hann"]
    g = G.evaluate(m, noise=nz, revision=2)
    G.check_output_r2(g)
    i = undetected(g, m)[0]["index"]
    for change in ({"detection_limit_amplitude": None}, {"detection_limit_amplitude": 0.0},
                   {"statement": "absent"}, {"status": G.WITHHELD}, {"status": G.NOT_ASSESSED}):
        t = copy.deepcopy(g)
        t["claims"][i]["non_detection"].update(change)
        with pytest.raises(RuntimeError):
            G.check_output_r2(t)
    t = copy.deepcopy(g)
    t["claims"][0]["presence"] = {"status": G.WITHHELD, "value": "detected"}
    with pytest.raises(RuntimeError):
        G.check_output_r2(t)


# --------------------------------------------------------------------------------------------- no claim of absence
def all_r2_records() -> list[tuple[str, dict, L.LineMeasurement]]:
    out = [(k, G.evaluate(m, noise=nz, revision=2), m) for k, (m, nz) in fixtures().items()]
    for label, (m, nz) in (("pair", pair(F(3, 2), "hann")), ("neighbour", neighbour(1e-3)),
                           ("margin", margin_case(65)), ("phase", phase_line(4.0))):
        out.append((label, G.evaluate(m, noise=nz, revision=2), m))
    return out


def test_no_revision_2_output_claims_absence_or_names_an_origin():
    n_withheld = n_undetected = 0
    for label, g, m in all_r2_records():
        assert g["gate"]["revision"] == 2 and len(g["rules"]) == 4
        assert not absence_or_origin_claims(g), label
        json.dumps(g)                                            # serialisable
        for c, r in zip(g["claims"], m.lines):
            det = r["detection"]["detected"]
            if det is not True:
                n_undetected += 1
                assert c["presence"]["value"] is None
                assert c["non_detection"]["statement"] in (None, G.NOT_DETECTED_STATEMENT, G.NOT_ASSESSED_STATEMENT)
            if c["non_detection"]["status"] in (G.WITHHELD, G.NOT_ASSESSED):
                n_withheld += 1
                assert c["non_detection"]["detection_limit_amplitude"] is None
                assert c["non_detection"]["statement"] in (None, G.NOT_ASSESSED_STATEMENT)
            if c["presence"]["status"] == G.WITHHELD:
                assert c["presence"]["value"] is None
    assert n_withheld >= 10 and n_undetected >= 5


def test_the_absence_scanner_itself_detects_a_claim_of_absence():
    assert absence_or_origin_claims({"a": ["the line is absent"]}) and absence_or_origin_claims({"x": "aliasing"})
    assert absence_or_origin_claims({"no component": 1})
    assert not absence_or_origin_claims({"a": G.NOT_DETECTED_STATEMENT, "b": G.NOT_ASSESSED_STATEMENT,
                                         "c": list(G.RULES_R2)})


# ------------------------------------------------------------------------------------------------- mutations
def test_m1_phase_threshold_at_the_amplitude_value(monkeypatch):
    """M1: the LIM-104 gap (phase gated at 3 like the amplitude): a phase interval at SNR 4 is stated."""
    assert phase_status(4.0) == G.WITHHELD
    monkeypatch.setattr(G, "PHASE_MIN_SNR", 3.0)
    assert phase_status(4.0) != G.WITHHELD


def test_m2_hann_main_lobe_taken_as_the_rectangular_one(monkeypatch):
    """M2: a hann half-width of 1 bin leaves a pair 1.5 bins apart unprotected; the derivation test also fails."""
    assert pair_withheld(F(3, 2), "hann")
    monkeypatch.setitem(G.MAIN_LOBE_HALF_WIDTH_BINS, "hann", F(1))
    assert not pair_withheld(F(3, 2), "hann")
    with pytest.raises(AssertionError):
        test_main_lobe_half_width_is_derived_from_the_weights("hann", 0.02671, 1 / 6)


def test_m3_separation_rule_disabled(monkeypatch):
    """M3: without the overlap rule, lines 0.5 bins apart (rho <= 0.9) are claimed as in revision 1."""
    assert pair_withheld(F(1, 2), "rectangular") and image_withheld(F(1, 2))
    monkeypatch.setattr(G, "overlapping_lines", lambda m, hw: ((), []))
    assert not pair_withheld(F(1, 2), "rectangular") and not image_withheld(F(1, 2))


def test_m4_residual_check_disabled(monkeypatch):
    """M4: without the residual excess decision, the weak unmodelled neighbour is not flagged."""
    assert neighbour_flagged(3e-5)
    monkeypatch.setattr(G, "_residual_excess", lambda row, alpha: False)
    assert not neighbour_flagged(3e-5)


def test_m5_undetected_reported_as_absent(monkeypatch):
    """M5: a non-detection worded as absence is caught by the scan of every output string."""
    m, nz = fixtures()["reference_hann"]
    assert not absence_or_origin_claims(G.evaluate(m, noise=nz, revision=2))
    monkeypatch.setattr(G, "NOT_DETECTED_STATEMENT", "absent")
    assert absence_or_origin_claims(G.evaluate(m, noise=nz, revision=2))


def test_m6_restriction_replaced_by_overwrite(monkeypatch):
    """M6: if a revision-2 status overwrites instead of restricting, revision 2 becomes weaker than revision 1."""
    assert never_weaker(*fixtures()["short_record"])
    monkeypatch.setattr(G, "_restrict", lambda status, to: status if status == G.NOT_APPLICABLE else to)
    assert not never_weaker(*fixtures()["short_record"])


def test_m7_model_check_margin_disabled(monkeypatch):
    """M7: with the margin at 0 the non-detection at N - 2p = 49 is stated again."""
    m, nz = margin_case(65)
    assert claim(G.evaluate(m, noise=nz, revision=2), 3)["non_detection"]["status"] == G.WITHHELD
    monkeypatch.setattr(G, "MIN_RESIDUAL_MARGIN", 0)
    assert claim(G.evaluate(m, noise=nz, revision=2), 3)["non_detection"]["status"] != G.WITHHELD


def test_m8_anisotropy_rule_disabled_and_limit_check_removed(monkeypatch):
    """M8: (a) without the isotropy rule a phase interval is stated for an anisotropic block; (b) with the output
    check removed and the limit missing, the not-assessed path must still be the one taken (no 'not detected')."""
    assert phase_status(100.0, 0.05) == G.WITHHELD
    monkeypatch.setattr(G, "PHASE_MAX_ANISOTROPY", math.inf)
    assert phase_status(100.0, 0.05) != G.WITHHELD
    monkeypatch.setattr(G, "check_output_r2", lambda res: None)
    monkeypatch.setattr(G, "detection_limit", lambda *a, **k: None)
    m, nz = fixtures()["reference_hann"]
    g = G.evaluate(m, noise=nz, revision=2)
    assert all(c["non_detection"]["statement"] != G.NOT_DETECTED_STATEMENT for c in g["claims"])
