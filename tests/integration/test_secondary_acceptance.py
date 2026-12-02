"""Gate enforcement across acceptance paths (review document 16, section 19 step 2).

The measurement-validity gate (dsp_lab.runner.measurement_gate) must not be silently bypassable: raw secondary-path
observations stay accessible for research but never appear as unrestricted accepted measurements, out-of-scope results
show their restriction, and nothing uncertain or invalid is reported as PASS. Paths covered: the Python API
(dsp_lab.runner.secondary_acceptance, the sanctioned entry point), the CLI (``transfer --secondary-paths``), report
generation (JSON, HTML, console), evidence comparison (scripts/review/compare_platforms.py) and the source tree (no
production module calls the analysis except through the entry point). Ground truth is the device definition of each
fixture; the F-M2.2-C1 capture is the retained fixture tests/fixtures/m2_2/retained/finding-F-M2.2-C1.npz.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.analysis import impulse, secondary as S, transfer
from dsp_lab.cli import main
from dsp_lab.io import write_wav_float32
from dsp_lab.reporting import html as H
from dsp_lab.reporting.report import overall_label
from dsp_lab.runner import measurement_gate as G
from dsp_lab.runner import secondary_acceptance as A
from dsp_lab.runner.policy import ERROR, FAIL, PASS, Tolerance
from dsp_lab.signals import processors as P

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "dsp_lab"
FIX = ROOT / "tests" / "fixtures" / "m2_2" / "retained"
CFG = "7.0.0"
FS = 48000.0
REF = "review document 16 section 19 step 2"


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


DS = _load("ds_acceptance", "scripts/m2_2/detection_statistics.py")


def _c1_arrays():
    e = next(x for x in json.loads((FIX / "manifest.json").read_text(encoding="utf-8"))["fixtures"]
             if x["id"] == "finding-F-M2.2-C1")
    with np.load(FIX / e["file"]) as z:
        return z["x"], z["y"], z["ref"], e


def _c1_result():
    x, y, ref, e = _c1_arrays()
    with config.use(config.load(CFG)):
        est = transfer.estimate_aperiodic(x, y, FS, noise=ref, strict=False)
        return A.analyse_and_gate(impulse.deconvolve(est, beta=e["beta"]), est)


def _sweep_result(f2: float, seed: int = 7):
    dev = lambda s: P.echoes(P.delay(s, 40), [(250, 0.3)])          # noqa: E731 - main path + echo (gain 0.3)
    with config.use(config.load(CFG)):
        ir, est = DS.capture_sweep(dev, np.random.default_rng(seed), 1e-5, "white", f2=f2)
        return A.analyse_and_gate(ir, est)


# ------------------------------------------------------------------------------------------- Python API

def test_out_of_scope_capture_withholds_every_claim_although_the_raw_result_looks_like_absence():
    """LAB-ACC-001 (F-M2.2-C1): the retained 1.2 kHz capture holds an echo (gain 0.3, 250 samples) that the frozen
    analyser does not report. Raw, no secondary arrival is observed, so an ungated absence check would PASS; gated,
    every claim is withheld and the absence and presence checks are ERROR."""
    res = _c1_result()
    raw_secondary = [a for a in res.analysis.arrivals if a["interpretation"]["class"] == S.SECONDARY]
    assert raw_secondary == []                                   # the danger: raw output reads as "no echo"
    assert "OUTSIDE_VALIDATED_BANDWIDTH" in res.validity.codes and res.validity.upper_valid_hz < 2500.0
    assert res.absence == A.WITHHELD and res.presence == A.WITHHELD and res.estimates is None
    assert res.record()["claims"] == {"absence": "withheld", "presence": "withheld", "estimates": "withheld",
                                      "cause": "withheld"}
    assert "outside the validated scope" in res.record()["scope"]
    assert A.absence_check(res, "no secondary path", REF).verdict == ERROR
    assert A.presence_check(res, "echo present", REF).verdict == ERROR


def test_in_scope_echo_is_valid_and_verdicts_pass_through():
    """LAB-ACC-002: the same device measured to 5 kHz: valid; presence established by the echo at 250 samples;
    absence not established (FAIL, not ERROR); estimates permitted."""
    res = _sweep_result(5000.0)
    assert res.validity.status == G.VALID
    assert res.presence == A.ESTABLISHED and [round(d) for d in res.record()["supporting_arrivals"]] == [250]
    assert res.absence == A.NOT_ESTABLISHED
    assert A.presence_check(res, "echo present", REF).verdict == PASS
    assert A.absence_check(res, "no secondary path", REF).verdict == FAIL
    est = res.estimates
    assert est is not None and abs(est["arrivals"][0]["amplitude_rel"] - 0.3) < 0.01


@pytest.mark.parametrize("verdict", [PASS, FAIL])
def test_claim_check_never_passes_on_a_withheld_claim_or_an_invalid_measurement(verdict):
    """LAB-ACC-003: a check resting on a withheld claim, or on an invalid measurement, is ERROR whatever the ungated
    comparison gave."""
    tol = Tolerance("abs", 1.0, "samples", "test tolerance")
    res = _c1_result()                                           # every claim withheld
    measured = 250.0 if verdict == PASS else 0.0
    for claim in G.CLAIMS:
        c = A.claim_check(res, "delay", claim, "samples", measured, 250.0, tol, REF)
        assert c.verdict == ERROR and "withheld" in c.reason and f"ungated result: {verdict}" in c.reason
    x = np.zeros(4096)
    x[0] = 1.0
    with config.use(config.load(CFG)):                       # silent response: not assessable, so invalid
        inv = A.analyse_and_gate(impulse.direct_impulse(x, np.zeros(4096), FS), noise=np.zeros(4096))
    assert inv.validity.status == G.INVALID
    assert A.claim_check(inv, "delay", "estimates", "samples", 1.0, 1.0, tol, REF).verdict == ERROR


def test_raw_observations_remain_accessible_and_unchanged():
    """LAB-ACC-004: the gate result keeps the full analysis for research; gating changes none of it."""
    res = _c1_result()
    x, y, ref, e = _c1_arrays()
    with config.use(config.load(CFG)):
        est = transfer.estimate_aperiodic(x, y, FS, noise=ref, strict=False)
        direct = S.analyse(impulse.deconvolve(est, beta=e["beta"]), est)
    assert json.dumps(res.analysis.summary(), sort_keys=True, default=str) == \
        json.dumps(direct.summary(), sort_keys=True, default=str)
    assert np.array_equal(res.analysis.residual, direct.residual)


def test_gate_mutation_removing_the_bandwidth_scope_is_detected(monkeypatch):
    """LAB-ACC-005 (mutation): with the validated-bandwidth scope removed from the gate, the F-M2.2-C1 capture no
    longer withholds absence, and LAB-ACC-001's criterion detects it."""
    monkeypatch.setattr(G, "MIN_VALIDATED_UPPER_HZ", 0.0)
    res = _c1_result()
    assert "OUTSIDE_VALIDATED_BANDWIDTH" not in res.validity.codes
    assert res.absence != A.WITHHELD or res.presence != A.WITHHELD   # LAB-ACC-001 would fail


# ------------------------------------------------------------------------------------------- CLI and reports

def _write(tmp: Path, x, y, ref) -> list[str]:
    paths = []
    for name, a in (("x", x), ("y", y), ("n", ref)):
        write_wav_float32(str(tmp / f"{name}.wav"), np.asarray(a, dtype=np.float64), FS)
        paths.append(str(tmp / f"{name}.wav"))
    return paths


def _run_cli(tmp: Path, x, y, ref, *extra: str) -> tuple[int, dict, str]:
    xs, ys, ns = _write(tmp, x, y, ref)
    code = main(["--config", CFG, "transfer", xs, ys, "--noise", ns, "--secondary-paths", *extra,
                 "--json", str(tmp / "t.json"), "--html", str(tmp / "t.html")])
    return code, json.loads((tmp / "t.json").read_text(encoding="utf-8")), (tmp / "t.html").read_text(encoding="utf-8")


def test_cli_out_of_scope_result_shows_its_restriction_everywhere(tmp_path, capsys):
    """LAB-ACC-006: ``transfer --secondary-paths`` on the F-M2.2-C1 capture: the gate statement is the first note;
    the JSON gate record, the claim metrics, the HTML and the console all show the restriction; no metric states an
    established claim; the report is NOT_EVALUATED and is never displayed as PASS."""
    x, y, ref, e = _c1_arrays()
    code, rep, html = _run_cli(tmp_path, x, y, ref, "--beta", str(e["beta"]))
    r = rep["results"][0]
    v = r["measurements"]["secondary_paths_validity"]
    assert code == 0 and r["verdict"] == "NOT_EVALUATED"
    assert v["status"] == "restricted" and "OUTSIDE_VALIDATED_BANDWIDTH" in [c["code"] for c in v["conditions"]]
    assert set(v["claims"].values()) == {"withheld"} and v["permitted_claims"] == []
    assert r["notes"][0].startswith("SECONDARY PATHS RESTRICTED") and "outside the validated scope" in r["notes"][0]
    m = {x["metric"]: x for x in r["metrics"]}
    assert m["secondary_paths_absence"]["value"] == "withheld" and m["secondary_paths_presence"]["value"] == "withheld"
    assert not any(x.get("value") == "established" for x in r["metrics"])
    assert "UNGATED" not in html and "Secondary paths RESTRICTED" in html and "OUTSIDE_VALIDATED_BANDWIDTH" in html
    assert rep["summary"]["overall"] == "PASS"                     # schema dsp-lab.report/2 field, unchanged ...
    assert overall_label(rep["summary"]) == "NOT_EVALUATED"         # ... but never displayed as PASS
    assert "Overall: NOT_EVALUATED" in capsys.readouterr().out
    big = html.split('<div class="big">', 1)[1].split("</div>", 1)[0]
    assert "NOT_EVALUATED</span>" in big and "PASS</span>" not in big


def test_cli_raw_summary_is_labelled_and_withheld_estimates_carry_no_value(tmp_path):
    """LAB-ACC-007: a 1.2 kHz sweep in which this capture does detect the echo (250 samples, trusted): out of scope,
    so the raw summary is labelled as observations, the strongest-arrival estimates carry no metric value
    (value_status 'withheld', withheld_by named) and the observation is kept as raw_value."""
    x = DS.sweep_stimulus(1200.0)
    xp = np.concatenate([x, np.zeros(DS.SW_PAD)])
    rng = np.random.default_rng(3)
    y = P.echoes(P.delay(xp, 40), [(250, 0.3)]) + 1e-5 * rng.standard_normal(xp.size)
    code, rep, html = _run_cli(tmp_path, x, y, 1e-5 * rng.standard_normal(xp.size))
    r = rep["results"][0]
    raw = r["measurements"]["secondary_paths"]
    assert raw["content"] == A.RAW_LABEL
    assert [round(a["estimate"]["delay_samples"]) for a in raw["arrivals"]
            if a["interpretation"]["class"] == S.SECONDARY and a["trust"]["trusted"]] == [250]   # observed ...
    for name in ("strongest_secondary_arrival_db_re_main", "strongest_secondary_arrival_delay_samples"):
        mm = next(x for x in r["metrics"] if x["metric"] == name)
        assert mm["value"] is None and mm["value_status"] == "withheld"                         # ... not accepted
        assert "OUTSIDE_VALIDATED_BANDWIDTH" in mm["withheld_by"] and mm["raw_value"] is not None
    assert r["measurements"]["secondary_paths_validity"]["claims"]["presence"] == "withheld"
    assert "not accepted" in html


def test_html_marks_a_secondary_result_without_a_gate_record_as_ungated(tmp_path):
    """LAB-ACC-008: a report whose secondary-path result has no gate record (older reports, or a bypass) renders as
    UNGATED, its observations not accepted; the `report` re-render path shows the same."""
    x, y, ref, e = _c1_arrays()
    _run_cli(tmp_path, x, y, ref, "--beta", str(e["beta"]))
    rep = json.loads((tmp_path / "t.json").read_text(encoding="utf-8"))
    del rep["results"][0]["measurements"]["secondary_paths_validity"]
    assert A.ungated_records(rep) == ["MEAS-TF"]
    assert "UNGATED secondary-path result" in H.render(rep)
    (tmp_path / "old.json").write_text(json.dumps(rep), encoding="utf-8")
    main(["report", str(tmp_path / "old.json"), "--html", str(tmp_path / "old.html")])
    assert "UNGATED secondary-path result" in (tmp_path / "old.html").read_text(encoding="utf-8")


# ------------------------------------------------------------------------------------------- evidence comparison

CP = _load("cp_acceptance", "scripts/review/compare_platforms.py")
CUR = ROOT / "ci-evidence" / "run-46629162522-8eab3f48b1815d2bde4e6ac6079f3934eac06e5b"
PLATS = ("m1-results-macos-arm64", "m1-results-windows-x64", "m1-results-linux-x64")


def _evidence_with_secondary(tmp: Path, gate: list[dict | None]) -> list[Path]:
    """Copy accepted evidence (no manifest: the edit would break its hashes) and attach a secondary-path result with
    the given gate record (None: no record) to one record per platform."""
    dirs = []
    for p, g in zip(PLATS, gate):
        shutil.copytree(CUR / p, tmp / p)
        f = tmp / p / "validate-lab.json"
        rep = json.loads(f.read_text(encoding="utf-8"))
        m = rep["results"][0].setdefault("measurements", {})
        m["secondary_paths"] = {"status": "assessed", "arrivals": []}
        if g is not None:
            m["secondary_paths_validity"] = g
        f.write_text(json.dumps(rep, indent=1), encoding="utf-8")
        dirs.append(tmp / p)
    return dirs


def _gate(status="valid", codes=(), claims=None):
    return {"gate_revision": 1, "status": status, "permitted_claims": [], "conditions": [{"code": c} for c in codes],
            "claims": claims or {"absence": "established"}}


def test_comparator_rejects_an_ungated_secondary_result():
    """LAB-ACC-009: evidence carrying a secondary-path result without its gate record is UNGATED_RESULT (exit 2)."""
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        dirs = _evidence_with_secondary(Path(t), [_gate(), None, _gate()])
        rc, out = CP.run([str(d) for d in dirs])
    assert rc == 2 and "UNGATED_RESULT" in {p["code"] for p in out["problems"]}


def test_comparator_rejects_different_gate_outcomes_across_platforms():
    """LAB-ACC-010: a restriction present on one platform only is GATE_MISMATCH (exit 2), not a numerical spread."""
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        dirs = _evidence_with_secondary(Path(t), [_gate(), _gate("restricted", ["RESTRICTED_SENSITIVITY"],
                                                                 {"absence": "withheld"}), _gate()])
        rc, out = CP.run([str(d) for d in dirs])
    assert rc == 2 and "GATE_MISMATCH" in {p["code"] for p in out["problems"]}
    with tempfile.TemporaryDirectory() as t:
        dirs = _evidence_with_secondary(Path(t), [_gate(), _gate(), _gate()])
        rc, out = CP.run([str(d) for d in dirs])
    assert not {"GATE_MISMATCH", "UNGATED_RESULT"} & {p["code"] for p in out.get("problems", [])}


# ------------------------------------------------------------------------------------------- source tree

ALLOWED_ANALYSE_CALLERS = {
    "analysis/secondary.py": "the analysis itself",
    "runner/secondary_acceptance.py": "the sanctioned entry point (gate applied)",
    "runner/cases_m2_2.py": "lab self-validation against constructed ground truth (no device claim)",
}


def _analyse_calls(path: Path) -> list[int]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    aliases = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
               and n.module == "dsp_lab.analysis" for a in n.names if a.name == "secondary"}
    direct = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
              and n.module == "dsp_lab.analysis.secondary" for a in n.names if a.name == "analyse"}
    lines = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Attribute) and f.attr == "analyse" and isinstance(f.value, ast.Name) \
                    and f.value.id in aliases:
                lines.append(n.lineno)
            elif isinstance(f, ast.Name) and f.id in direct:
                lines.append(n.lineno)
    return lines


def test_no_production_module_calls_the_analysis_except_through_the_entry_point():
    """LAB-ACC-011 (not silently bypassable): outside the analysis, the entry point and the ground-truth lab cases,
    no module under src/dsp_lab calls secondary.analyse."""
    offenders = {}
    for f in sorted(SRC.rglob("*.py")):
        rel = f.relative_to(SRC).as_posix()
        calls = _analyse_calls(f)
        if calls and rel not in ALLOWED_ANALYSE_CALLERS:
            offenders[rel] = calls
    assert offenders == {}, f"direct secondary.analyse calls bypass the measurement-validity gate: {offenders}"
    assert _analyse_calls(SRC / "runner" / "secondary_acceptance.py")       # the scan does see real calls


def test_the_transfer_command_reports_secondary_paths_only_with_the_gate_record(tmp_path):
    """LAB-ACC-012: every transfer report with a secondary-path result carries the gate record (all three modes that
    compute an impulse response)."""
    x = np.zeros(4096)
    x[0] = 1.0
    y = P.echoes(P.delay(x, 100), [(300, 0.2)])
    for mode in ("impulse", "aperiodic"):
        xs, ys, ns = _write(tmp_path, x, y, 1e-6 * np.random.default_rng(1).standard_normal(4096))
        assert main(["--config", CFG, "transfer", xs, ys, "--mode", mode, "--secondary-paths", "--noise", ns,
                     "--json", str(tmp_path / f"{mode}.json")]) == 0
        rep = json.loads((tmp_path / f"{mode}.json").read_text(encoding="utf-8"))
        assert A.ungated_records(rep) == [], mode
        assert rep["results"][0]["notes"][0].startswith("SECONDARY PATHS"), mode
