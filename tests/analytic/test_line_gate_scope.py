"""M2.3 line-claim scope labels (docs/M2_3_GATE_SCOPE_REVIEW.md; dsp_lab.runner.line_scope; OWNER-029).

The window numbers of the review note recomputed (kernel, threshold distances, coupling of modelled pairs, the
E-G3 out-of-scope rows from the committed result file); the descriptive labels on both sides of every boundary
(modelled neighbour exactly at 2h bins, hann and rectangular, a single line, the line's own image, short record, no
noise reference, flagged residual); the helper changes nothing (gate and entry-point sources are the d7b8737 text;
records identical before and after); mutations SM1 to SM4.

No new seed root: the fixtures are those of tests/analytic/test_line_gate_revision_2.py plus records drawn from that
file's fixture root, streams 60 to 63 (deterministic fixture streams, not statistical evidence).

Mutations applied BY HAND to src/dsp_lab/runner/line_scope.py and reverted (round 11), with the test that failed:
  H1  ``if sp is not None and sp < limit`` -> ``sp <= limit``
      caught by test_modelled_neighbour_boundary_at_twice_the_half_width, test_own_image_boundary and
      test_rectangular_claims_are_conditional_never_resolved_or_cell (its hann control at 4 bins)
  H2  ``if st == G.CONDITIONAL`` branch tested after the stated branch with ``st in STATED + (G.CONDITIONAL,)``
      caught by test_rectangular_claims_are_conditional_never_resolved_or_cell (RuntimeError from the assertion of
      a bounded weighting), test_short_record_and_missing_reference_are_conditional_with_their_reasons and
      test_labels_follow_the_statuses_on_every_fixture (reference_rectangular, residual_hann)
  H3  ``lab["unresolved_content_excluded"] = False`` -> ``True``
      caught by test_an_unflagged_in_cell_neighbour_is_labelled_resolved_and_never_excluded,
      test_single_line_is_resolved_relative_to_the_model_and_the_cell_caveat_stays and
      test_labels_follow_the_statuses_on_every_fixture
(While a hand mutation was in place the matching source mutant below also failed, on its 'site not unique' guard.)
The same three, and a fourth, are kept as source mutants below (SM1 to SM4).
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import sys
import types
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest
from scipy import integrate, stats

import test_line_gate_revision_2 as TG
from dsp_lab import config
from dsp_lab.analysis import lines as L
from dsp_lab.runner import line_gate as G, line_scope as S
from dsp_lab.signals import oscillators as O

ROOT = Path(__file__).resolve().parents[2]
SCOPE = ROOT / "src" / "dsp_lab" / "runner" / "line_scope.py"
CLAIMS = ("presence", "amplitude_interval", "phase_interval", "non_detection")
STATED = (G.PERMITTED, G.APPROXIMATE)
FA = F(13713, 102400)
# runner/line_gate.py and runner/aliasing_entry.py at d7b8737 (round-10 integration), SHA-256 after CRLF -> LF
GATE_SHA256 = "0a821b2941bbaff619597589a409958afef8b2540209349ea0f21f309ad3f131"
ENTRY_SHA256 = "5efe0ab43cd7cd69c1cd8bfd528b68be9216c32f2d0b692cd6dd311ad771431c"
FIXTURES = ["reference_hann", "reference_rectangular", "residual_hann", "coloured", "unresolved", "short_residual",
            "low_snr", "short_record"]


@pytest.fixture(autouse=True)
def cfg():
    with config.use(config.load("8.0.0")):
        yield


def labels(sc: dict, i: int) -> dict[str, str]:
    return {k: sc["lines"][i]["claims"][k]["label"] for k in CLAIMS}


def stated_labels(sc: dict, i: int) -> set[str]:
    return {v["label"] for v in sc["lines"][i]["claims"].values() if v["status"] in STATED}


def pair(spacing: F, weighting: str = "hann", stream: int = 60, n: int = TG.N):
    """Two modelled lines ``spacing`` bins apart in white noise, with a noise reference; nothing unmodelled."""
    r = TG.rng(stream)
    f1 = F(1000)
    f2 = f1 + spacing * TG.FS / n
    x = (np.asarray(O.static_line(f1, TG.FS, n, 0.3)) + np.asarray(O.static_line(f2, TG.FS, n, 0.2j))
         + TG.SIG * r.standard_normal(n))
    nz = TG.SIG * r.standard_normal(2048)
    m = L.measure(x, TG.FS, [f1, f2], noise=nz, weighting=weighting)
    return m, G.evaluate(m, noise=nz, revision=3)


def single(bins: F, weighting: str = "hann", stream: int = 61, n: int = TG.N, reference: bool = True,
           neighbour: tuple[float, float] | None = None):
    """One modelled line at ``bins`` bins; optionally an UNMODELLED cosine (offset in bins, amplitude)."""
    r = TG.rng(stream)
    f = bins * TG.FS / n
    x = np.asarray(O.static_line(f, TG.FS, n, 0.3)) + TG.SIG * r.standard_normal(n)
    if neighbour is not None:
        x = x + neighbour[1] * np.cos(2 * np.pi * (float(bins) + neighbour[0]) * np.arange(n) / n)
    nz = TG.SIG * r.standard_normal(2048) if reference else None
    m = L.measure(x, TG.FS, [f], noise=nz, weighting=weighting)
    return m, G.evaluate(m, noise=nz, revision=3)


# ------------------------------------------------------------------------ numbers of the review note (sections 1-3)
def kernel(d: float) -> float:
    """Hann kernel |W(d)| / W(0), continuous form (review note equation 2)."""
    if d == 0:
        return 1.0
    if abs(d) == 1:
        return 0.5
    return abs(math.sin(math.pi * d) / (math.pi * d * (1 - d * d)))


def kernel_from_weights(n: int, d: float) -> float:
    w = L.weights("hann", n)
    return float(abs(np.sum(w * np.exp(-2j * math.pi * d * np.arange(n) / n))) / w.sum())


def leak_ls(n: int, d: float) -> np.ndarray:
    """Singular values of B_L C: shift of the fitted line per unit amplitude of an unmodelled neighbour."""
    X, _, _ = L.design_matrix(n, F(1), [FA])
    wt = L.weights("hann", n)
    B = np.linalg.inv(X.T @ (X * wt[:, None])) @ (X * wt[:, None]).T
    ph = 2 * math.pi * (float(FA) + d / n) * np.arange(n)
    return np.linalg.svd(B @ np.column_stack([np.cos(ph), -np.sin(ph)]), compute_uv=False)


@pytest.mark.parametrize("d,want", [(0.25, 0.960), (0.5, 0.849), (0.75, 0.686), (1.0, 0.500), (1.25, 0.320),
                                    (1.5, 0.170), (1.75, 0.062), (1.9, 0.020), (2.36, 0.0267), (2.5, 0.0243),
                                    (3.41, 0.0084), (4.43, 0.0038)])
def test_hann_kernel_table_by_three_routes(d, want):
    assert kernel(d) == pytest.approx(want, abs=6e-4)
    assert kernel_from_weights(1024, d) == pytest.approx(kernel(d), rel=1e-4, abs=1e-7)
    sv = leak_ls(1024, d)
    assert sv[0] == pytest.approx(kernel(d), rel=2e-3, abs=2e-6) and sv[1] == pytest.approx(sv[0], rel=2e-3, abs=2e-6)


def test_kernel_zeros_side_lobes_and_envelope():
    for d in (2, 3, 4, 5):
        assert kernel(d) < 1e-15 and kernel_from_weights(1024, d) < 1e-12
    grid = np.arange(2.0, 8.0, 0.0005)
    k = np.array([kernel(float(x)) for x in grid])
    assert k.max() == pytest.approx(0.0267, abs=1e-4) and grid[k.argmax()] == pytest.approx(2.36, abs=0.005)
    assert np.all(k <= 1 / (math.pi * grid * (grid**2 - 1)) + 1e-15)            # the envelope is an upper bound
    for lo, peak, at in ((3, 0.0084, 3.41), (4, 0.0038, 4.43), (5, 0.0020, 5.44)):
        sel = (grid >= lo) & (grid < lo + 1)
        assert k[sel].max() == pytest.approx(peak, abs=6e-5) and grid[sel][k[sel].argmax()] == pytest.approx(at, abs=0.01)


def threshold_distance(kappa: float, eps: float) -> float:
    """Smallest D >= 2 with sup_{d >= D} K(d) <= eps / kappa (review note section 2.2; exact kernel)."""
    grid = np.arange(2.0, 60.0, 0.0005)
    k = np.array([kernel(float(x)) for x in grid])
    sup = np.maximum.accumulate(k[::-1])[::-1]
    return float(grid[np.argmax(sup <= eps / kappa)])


@pytest.mark.parametrize("kappa,row", [(4, (2.48, 2.00, 2.00)), (8, (2.75, 2.00, 2.00)), (16, (3.65, 2.69, 2.00)),
                                       (80, (5.74, 4.62, 3.65)), (800, (13.57, 9.66, 7.67))])
def test_threshold_distance_table(kappa, row):
    for eps, want in zip((0.1, 0.25, 0.5), row):
        got = threshold_distance(kappa, eps)
        assert got == pytest.approx(want, abs=0.006)
        env = max(2.0, (kappa / (math.pi * eps)) ** (1 / 3))           # cube-root reading of the envelope
        assert got <= env + 0.45                                       # the exact value is never much above it
    # monotone in the level and in the tolerance; cube-root growth: 10 x the amplitude costs about 10^(1/3) in bins
    assert threshold_distance(800, 0.25) / threshold_distance(80, 0.25) == pytest.approx(10 ** (1 / 3), rel=0.05)
    assert 0.25 / 0.0267 == pytest.approx(9.4, abs=0.05)               # resolved from 2 bins on up to 9.4 sd


def test_in_cell_content_has_no_usable_distance():
    """Largest neighbour (in sd) that biases by 0.25 sd inside the cell: below detectability until the last
    quarter bin."""
    got = {d: 0.25 / kernel(d) for d in (0.5, 1.0, 1.5, 1.75)}
    assert got[0.5] == pytest.approx(0.29, abs=0.005) and got[1.0] == pytest.approx(0.5)
    assert got[1.5] == pytest.approx(1.47, abs=0.01) and got[1.75] == pytest.approx(4.0, abs=0.02)


def phase_averaged_miss(delta: float) -> float:
    q = stats.norm.isf(0.025)
    f = lambda th: stats.norm.cdf(-q - delta * math.cos(th)) + stats.norm.cdf(-q + delta * math.cos(th))  # noqa: E731
    return integrate.quad(f, 0, math.pi)[0] / math.pi


def test_cost_of_a_bias_fraction():
    want = {0.1: 0.0506, 0.25: 0.0536, 0.5: 0.0645, 1.0: 0.110, 2.0: 0.288, 4.0: 0.654}
    for eps, miss in want.items():
        assert phase_averaged_miss(eps) == pytest.approx(miss, abs=6e-4)


@pytest.mark.parametrize("d,corr", [("2", 1 / 6), ("9/4", 0.141), ("5/2", 0.091), ("3", 0.0), ("7/2", 0.020),
                                    ("4", 0.0), ("9/2", 0.008), ("5", 0.0)])
def test_coupling_of_two_modelled_hann_lines(d, corr):
    """Section 2.3: unbiased from 2 bins on; canonical correlation up to 1/6 below 4 bins, below 0.01 from 4."""
    n = 1024
    X, meta, _ = L.design_matrix(n, F(1), [FA, FA + F(d) / n])
    wt = L.weights("hann", n)
    B = np.linalg.inv(X.T @ (X * wt[:, None])) @ (X * wt[:, None]).T
    C = B @ B.T
    a, b, ab = C[:2, :2], C[2:, 2:], C[:2, 2:]
    cc = math.sqrt(max(float(np.linalg.eigvals(np.linalg.inv(a) @ ab @ np.linalg.inv(b) @ ab.T).real.max()), 0.0))
    assert cc == pytest.approx(corr, abs=6e-4)
    if F(d) >= 4:
        assert cc < 0.01
    X1, _, _ = L.design_matrix(n, F(1), [FA])
    B1 = np.linalg.inv(X1.T @ (X1 * wt[:, None])) @ (X1 * wt[:, None]).T
    sd, sd1 = math.sqrt(np.linalg.eigvalsh(a)[-1]), math.sqrt(np.linalg.eigvalsh(B1 @ B1.T)[-1])
    assert 1 - 1e-6 <= sd / sd1 <= 1.004


def test_e_g3_out_of_scope_rows_are_the_committed_numbers():
    """Section 3 of the note, from the committed E-G3 result only: bias = kappa K(d); the stated-claim miss rates
    0.134, 0.272, 0.675 are the '0.13 to 0.68'; beyond the cell 66/1389."""
    d = json.loads((ROOT / "results/research/m2_3/gate_revision_2_1_validation.json").read_text(encoding="utf-8"))
    cells = {c["index"]: c for c in d["cells"]}
    want = {70: (1.0, 4, 80, 294, 6), 71: (1.0, 8, 85, 126, 172), 72: (1.5, 8, 24, 179, 120), 73: (1.5, 16, 0, 0, 300)}
    rates = []
    for i, (dist, kappa, miss, stated, flagged) in want.items():
        c = cells[i]
        assert c["population"] == "X" and c["weighting"] == "hann" and float(F(c["d_bins"])) == dist
        assert c["rho"] * c["neighbour_ratio"] == pytest.approx(kappa, rel=0.01)
        assert c["bias_sd_worst_phase"] == pytest.approx(kappa * kernel(dist), rel=0.01)
        assert c["predicted_miss_if_stated_on_every_record"] == pytest.approx(
            phase_averaged_miss(c["bias_sd_worst_phase"]), abs=1e-6)
        k = c["counts"]
        assert (k.get("r3.amplitude.stated.miss", 0), k.get("r3.amplitude.stated", 0),
                k["residual_check_flagged_target"]) == (miss, stated, flagged)
        if stated:
            rates.append(miss / stated)
    assert [round(r, 3) for r in sorted(rates)] == [0.134, 0.272, 0.675]
    beyond = [cells[i]["counts"] for i in (34, 37, 64, 66, 68, 69)]
    assert (sum(k["r3.amplitude.stated.miss"] for k in beyond), sum(k["r3.amplitude.stated"] for k in beyond)) \
        == (66, 1389)
    strong = [cells[i]["counts"]["residual_check_flagged_target"] for i in (62, 63, 65, 67, 35, 36, 38, 39)]
    weak = [cells[i]["counts"]["residual_check_flagged_target"] for i in (34, 37, 64, 66)]
    assert sum(strong) == 2400 and sum(weak) == 409


# ----------------------------------------------------------------------------------------------- the labels
def test_constants_and_threshold_are_derived_from_the_main_lobe():
    assert S.resolved_spacing("hann") == 2 * G.main_lobe_half_width("hann") == F(4)
    assert S.resolved_spacing("rectangular") == F(2) and S.resolved_spacing("kaiser") is None
    assert S.LABELS == ("resolved", "cell", "conditional", "not_stated")


def test_modelled_neighbour_boundary_at_twice_the_half_width():
    """Hann, two modelled lines: exactly 4 bins apart is resolved, a thousandth of a bin less is cell; 2 bins is
    still cell; inside the main lobe nothing is stated."""
    eps = F(1, 1000)
    want = {F(4): "resolved", F(4) + eps: "resolved", F(6): "resolved", F(4) - eps: "cell", F(3): "cell",
            F(2): "cell", F(2) - eps: None}
    for sp, lab in want.items():
        m, g = pair(sp)
        sc = S.classify(m, g)
        for i in (0, 1):
            ln = sc["lines"][i]
            assert ln["nearest_modelled"]["spacing_bins"] == str(sp) and ln["nearest_modelled"]["kind"] == "modelled line"
            assert ln["nearest_modelled"]["other"] == 1 - i
            if lab is None:
                assert set(labels(sc, i).values()) == {"not_stated"}
                assert "OVERLAPPING_COMPONENTS" in g["claims"][i]["conditions"]
            else:
                assert g["claims"][i]["amplitude_interval"]["status"] == G.PERMITTED
                assert stated_labels(sc, i) == {lab}
                assert labels(sc, i)["presence"] == labels(sc, i)["amplitude_interval"] == lab
                assert labels(sc, i)["non_detection"] == "not_stated"          # detected: not applicable
                assert ln["residual_check"] == "passed"
        assert sc["resolved_spacing_bins"] == "4" and sc["main_lobe_half_width_bins"] == "2"


def test_rectangular_claims_are_conditional_never_resolved_or_cell():
    for sp in (F(4), F(3), F(2), F(1)):
        m, g = pair(sp, "rectangular")
        sc = S.classify(m, g)
        for i in (0, 1):
            got = labels(sc, i)
            assert got["presence"] == got["amplitude_interval"] == "conditional"
            assert not set(got.values()) & {"resolved", "cell"}
            r = sc["lines"][i]["claims"]["amplitude_interval"]
            assert "LEAKAGE_NOT_BOUNDED" in r["reason"] and "unresolved_content_excluded" not in r
    mh, gh = pair(F(4), "hann")
    assert stated_labels(S.classify(mh, gh), 0) == {"resolved"}             # same record design, hann: resolved


def test_single_line_is_resolved_relative_to_the_model_and_the_cell_caveat_stays():
    m, g = single(F(1001, 4))
    sc = S.classify(m, g)
    assert len(sc["lines"]) == 1 and stated_labels(sc, 0) == {"resolved"}
    near = sc["lines"][0]["nearest_modelled"]
    assert near["kind"] == "own image" and near["other"] is None and near["spacing_bins"] == str(F(1001, 2))
    for k in ("presence", "amplitude_interval", "phase_interval"):
        c = sc["lines"][0]["claims"][k]
        assert c["unresolved_content_excluded"] is False and c["statement"] == S.CELL_STATEMENT
        assert "not a statement that the cell holds a single component" in c["reason"]
    assert sc["counts"]["amplitude_interval"] == {"resolved": 1, "cell": 0, "conditional": 0, "not_stated": 0}


def test_own_image_boundary():
    """A line b bins from DC is 2b bins from its image: 2 bins from DC (spacing 4) is resolved, just below is cell,
    below 1 bin from DC (spacing < 2) everything is withheld."""
    for b, lab in ((F(2), "resolved"), (F(2) - F(1, 1000), "cell"), (F(3, 2), "cell"), (F(1), "cell")):
        m, g = single(b, stream=62)
        sc = S.classify(m, g)
        assert sc["lines"][0]["nearest_modelled"] == {"spacing_bins": str(2 * b), "spacing_bins_float": float(2 * b),
                                                     "kind": "own image", "other": None}
        assert stated_labels(sc, 0) == {lab}, (b, sc["lines"][0])
    m, g = single(F(999, 1000), stream=62)
    assert set(labels(S.classify(m, g), 0).values()) == {"not_stated"}


def test_short_record_and_missing_reference_are_conditional_with_their_reasons():
    m, g = single(F(31, 2), n=511, stream=63)                               # N < 512: residual check not feasible
    sc = S.classify(m, g)
    assert sc["lines"][0]["residual_check"] == "not_feasible"
    c = sc["lines"][0]["claims"]["amplitude_interval"]
    assert c["label"] == "conditional" and "NEIGHBOUR_CHECK_NOT_ASSESSED" in c["reason"]
    m2, g2 = single(F(31, 2), n=512, stream=63)                             # N = 512: stated again
    assert stated_labels(S.classify(m2, g2), 0) == {"resolved"}
    m3, g3 = single(F(1001, 4), reference=False)                            # no noise reference
    c3 = S.classify(m3, g3)["lines"][0]["claims"]
    assert c3["presence"]["label"] == c3["amplitude_interval"]["label"] == "conditional"
    assert "NOISE_MODEL_UNVERIFIED: white noise" in c3["amplitude_interval"]["reason"]
    assert "LEAKAGE_NOT_BOUNDED" not in c3["amplitude_interval"]["reason"]
    assert c3["non_detection"]["label"] == "not_stated"


def test_a_flagged_residual_states_nothing_and_is_reported():
    m, nz = TG.neighbour(1e-2)                                              # strong unmodelled neighbour, 3 bins
    g = G.evaluate(m, noise=nz, revision=3)
    sc = S.classify(m, g)
    assert 2 in g["residual_check"]["excess_lines"]
    assert sc["lines"][2]["residual_check"] == "excess" and set(labels(sc, 2).values()) == {"not_stated"}
    assert sc["lines"][0]["residual_check"] == "passed"


def test_an_unflagged_in_cell_neighbour_is_labelled_resolved_and_never_excluded():
    """The stated limit (population X): one modelled line, an unmodelled component 1 bin away at the noise level of
    the estimate. The record shows nothing, so the label is 'resolved' (relative to the model) and the claim still
    says that unresolved content is not excluded. The label must never be read as protection."""
    sd = TG.SIG * math.sqrt(2 * 1.5 / TG.N)                                 # hann: variance 2 sigma^2 (3/2) / N
    clean_m, clean_g = single(F(1001, 4))
    m, g = single(F(1001, 4), neighbour=(1.0, 4 * sd))
    assert g["residual_check"]["excess_lines"] == []
    sc = S.classify(m, g)
    assert stated_labels(sc, 0) == {"resolved"}
    assert all(v["unresolved_content_excluded"] is False for v in sc["lines"][0]["claims"].values()
               if v["status"] in STATED)
    shift = abs(complex(*m.lines[0]["complex_amplitude"]) - complex(*clean_m.lines[0]["complex_amplitude"]))
    assert shift == pytest.approx(4 * sd * kernel(1.0), rel=0.02)            # the bias is kappa K(1) = 2 sd


@pytest.mark.parametrize("name", FIXTURES)
def test_labels_follow_the_statuses_on_every_fixture(name):
    m, nz = TG.fixtures()[name]
    g = G.evaluate(m, noise=nz, revision=3)
    sc = S.classify(m, g)
    json.dumps(sc)                                                           # serialisable
    assert [ln["index"] for ln in sc["lines"]] == [c["index"] for c in g["claims"]]
    for ln, cl in zip(sc["lines"], g["claims"]):
        for k in CLAIMS:
            lab, st = ln["claims"][k], cl[k]["status"]
            assert lab["status"] == st and lab["reason"]
            if st in STATED:
                assert lab["label"] in ("resolved", "cell") and lab["unresolved_content_excluded"] is False
                assert m.weighting == "hann"
            elif st == G.CONDITIONAL:
                assert lab["label"] == "conditional"
            else:
                assert lab["label"] == "not_stated"
            if st not in STATED:
                assert "unresolved_content_excluded" not in lab
    for k in CLAIMS:
        assert sum(sc["counts"][k].values()) == len(m.lines)
    assert "absent" not in json.dumps(sc).replace("absence", "")


def test_other_revisions_and_foreign_records_are_refused():
    m, nz = TG.fixtures()["reference_hann"]
    for rev in (1, 2):
        with pytest.raises(ValueError, match="revision 2.1"):
            S.classify(m, G.evaluate(m, noise=nz, revision=rev))
    m2, g2 = pair(F(4))
    with pytest.raises(ValueError, match="does not belong"):
        S.classify(m, g2)


# ------------------------------------------------------------------------------- nothing existing is changed
def sha_lf(path: Path) -> str:
    return hashlib.sha256(path.read_text(encoding="utf-8").replace("\r\n", "\n").encode()).hexdigest()


def test_gate_and_entry_point_sources_are_the_d7b8737_text():
    """The helper is a new module; the gate and the entry point are byte-identical (after CRLF -> LF) to the
    round-10 integration, so every revision-1, -2 and -2.1 result and every public signature is what it was."""
    assert sha_lf(ROOT / "src/dsp_lab/runner/line_gate.py") == GATE_SHA256
    assert sha_lf(ROOT / "src/dsp_lab/runner/aliasing_entry.py") == ENTRY_SHA256
    gate_src = (ROOT / "src/dsp_lab/runner/line_gate.py").read_text(encoding="utf-8")
    entry_src = (ROOT / "src/dsp_lab/runner/aliasing_entry.py").read_text(encoding="utf-8")
    assert "line_scope" not in gate_src and "line_scope" not in entry_src     # nothing calls the helper
    assert G.GATE_REVISION == 1                                               # revision 1 is still the default


@pytest.mark.parametrize("name", FIXTURES)
def test_classification_changes_no_record_and_no_measurement(name):
    m, nz = TG.fixtures()[name]
    before = {rev: json.dumps(G.evaluate(m, noise=nz, revision=rev), sort_keys=True, default=repr) for rev in (1, 2, 3)}
    assert json.dumps(G.evaluate(m, noise=nz), sort_keys=True, default=repr) == before[1]      # the default
    g3 = G.evaluate(m, noise=nz, revision=3)
    lines_before = copy.deepcopy(m.lines)
    first = S.classify(m, g3)
    assert json.dumps(g3, sort_keys=True, default=repr) == before[3]          # the record passed in is untouched
    assert m.lines == lines_before
    for rev in (1, 2, 3):
        assert json.dumps(G.evaluate(m, noise=nz, revision=rev), sort_keys=True, default=repr) == before[rev]
    assert S.classify(m, g3) == first                                         # deterministic


# --------------------------------------------------------------------------------------------------- mutations
def scope_mutant(old: str, new: str) -> types.ModuleType:
    src = SCOPE.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert src.count(old) == 1, f"mutation site not unique or missing: {old!r}"
    mod = types.ModuleType("line_scope_mutant")
    sys.modules["line_scope_mutant"] = mod
    try:
        exec(compile(src.replace(old, new), "line_scope_mutant", "exec"), mod.__dict__)   # noqa: S102 - test only
    finally:
        del sys.modules["line_scope_mutant"]
    return mod


def test_sm1_boundary_taken_as_strictly_greater():
    Sm = scope_mutant("if sp is not None and sp < limit:", "if sp is not None and sp <= limit:")
    m, g = pair(F(4))
    assert stated_labels(S.classify(m, g), 0) == {"resolved"} and stated_labels(Sm.classify(m, g), 0) == {"cell"}


def test_sm2_threshold_taken_as_the_half_width():
    Sm = scope_mutant("DISJOINT_CELL_FACTOR = 2 ", "DISJOINT_CELL_FACTOR = 1 ")
    m, g = pair(F(3))
    assert stated_labels(S.classify(m, g), 0) == {"cell"} and stated_labels(Sm.classify(m, g), 0) == {"resolved"}


def test_sm3_unresolved_content_claimed_excluded():
    Sm = scope_mutant('lab["unresolved_content_excluded"] = False', 'lab["unresolved_content_excluded"] = True')
    m, g = single(F(1001, 4))
    bad = Sm.classify(m, g)["lines"][0]["claims"]["amplitude_interval"]
    good = S.classify(m, g)["lines"][0]["claims"]["amplitude_interval"]
    assert bad["unresolved_content_excluded"] is True and good["unresolved_content_excluded"] is False


def test_sm4_own_image_ignored():
    Sm = scope_mutant('if r["kind"] == folding.INTERIOR:', "if False:")
    m, g = single(F(3, 2), stream=62)
    assert stated_labels(S.classify(m, g), 0) == {"cell"} and stated_labels(Sm.classify(m, g), 0) == {"resolved"}
