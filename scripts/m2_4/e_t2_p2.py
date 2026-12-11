"""E-T2, package P2: two-stage tail calibration of the M2.4 trusted-detection gate. EXPLORATORY; NEVER evidence for
AC-RS-7, which stays UNEVALUATED with "count <= 9 of 2000" unchanged.

Registered by docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md sections 1-12 (frozen, SHA-256 after CRLF -> LF
d3f4e580...), as revised BEFORE any E-T2 random number by docs/M2_4_E_T2_PREREGISTRATION_P2.md sections 1-9 (reviewer
decision C9, round 16: package P2 = (24, 52) + per-family cap 18 + per-family band L3x), with the stage roots replaced
after deviation D-1 by docs/M2_4_E_T2_D1_ROOT_REPLACEMENT.md sections 1-6 (reviewer direction R-D1, round 16 CP2; the
two round-13 roots are retired and refused in every mode). Nothing here may change a root, size, band or rule; a
change is a new registration with new roots.

Modes
  --freeze                          write results/m2.4/e_t2_d1/freeze_record_f_r16_8.json ONCE on a clean committed tree
                                    (hashes of the frozen texts, this script and every source it runs or reads, the
                                    closure of F-R16-8 option B); commit that record
  --run --authorisation OWNER-NNN   THE run: clean tree, freeze record matching every hash, the owner's decision
                                    OWNER-NNN in docs/governance/OWNER_DECISIONS.md naming E-T2 and the SHA-256 of
                                    that freeze record (after the reviewer verified it). Writes results/m2.4/e_t2_d1/. An interrupted run is resumed by the same command on the same
                                    tree (checkpoints per stage and family; fixed streams, so the result equals an
                                    uninterrupted one); a finished run is refused
  --rehearsal --label TEXT --n1 N --n2 N --out-dir DIR
                                    the same code on a throwaway label (never a registered or recorded root) with
                                    reduced sizes; NOTHING is judged (outcome "NOT JUDGED"); never evidence

Exit codes (the M2.5 convention of round 16): 0 the run or rehearsal completed (the outcome is in the record);
2 refused; 4 crashed or interrupted (no result.json; resume with the same command).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Callable

import numpy as np

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("m2_4_binding_evaluation", Path(__file__).with_name(
    "binding_evaluation.py"))
H = importlib.util.module_from_spec(_spec)
sys.modules.setdefault(_spec.name, H)
_spec.loader.exec_module(H)

# ------------------------------------------------------------------------------------ registered constants (s4, s5)
REGISTRATION = "docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md"
REGISTRATION_SHA256 = "d3f4e5802c202c095fc34a151be31a3140f8fe7c37d09f10828f205b58daa158"
REVISION = "docs/M2_4_E_T2_PREREGISTRATION_P2.md"
REVISION_START, REVISION_END = b"\n## 1. ", b"\n## 10. "            # at the start of a line
REVISION_D1 = "docs/M2_4_E_T2_D1_ROOT_REPLACEMENT.md"
REVISION_D1_START, REVISION_D1_END = b"\n## 1. ", b"\n## 7. "
STAGE_LABELS = {   # D-1 replacement (REVISION_D1 s4); computed by scripts/m2_4/e_t2_d1_roots.py at 10ba87d
    1: "DSP-LAB M2.4 round 16 E-T2 P2 tail calibration stage 1, D-1 replacement (exploratory; never evidence for "
       "AC-RS-7)",
    2: "DSP-LAB M2.4 round 16 E-T2 P2 tail calibration stage 2, D-1 replacement (exploratory; never evidence for "
       "AC-RS-7)"}
STAGE_ROOTS = {1: 909210084152639390, 2: 6826032830462266669}
# Retired after D-1 (REVISION_D1 s2): the round-13 registered roots. Never drawn again, in any mode.
RETIRED_LABELS = {
    1: "DSP-LAB M2.4 round 13 E-T2 tail calibration stage 1 (exploratory; never evidence for AC-RS-7)",
    2: "DSP-LAB M2.4 round 13 E-T2 tail calibration stage 2 (exploratory; never evidence for AC-RS-7)"}
RETIRED_ROOTS = frozenset({583969405450107196, 1733417345344713010})
PROTECT_ENV = "DSP_LAB_PROTECT_EXPERIMENT_STREAMS"
TEST_LABEL = "DSP-LAB M2.4 round 13 E-T2 harness tests (throwaway; never evidence)"
TEST_ROOT = 1511315349492644234
N_PER_FAMILY = {1: 2000, 2: 4000}
ALPHA_T = 1e-3
FAMILIES = H.NEGATIVE_CONTROL_FAMILIES
HANN_FAMILIES = ("noise-only", "band-limited", "transition-tone")
LAW_LEVELS = (0.1, 0.01)
# T2-A, package P2 (s5.2 with the (24, 52) option)
STAGE1_REJECT_AT, STAGE2_REJECT_AT = 24, 52
# L1, L2 (pooled, stage 1, of 12 000) and L3 (per family, stage 1, q < 0.1 of 2000)
L1_BAND, L2_BAND = (1024, 1259), (82, 161)
L3_BAND = {f: ((144, 240) if f in FAMILIES[:3] else (144, 239)) for f in FAMILIES}
# H1, H2 (per planned-absent bin of the hann families, of 2000) and H3 (pooled hann trusted captures, of 6000)
H1_BAND, H2_BAND, H3_MAX = (147, 257), (5, 41), 16
# P2: per-family cap and band L3x, both stages (6000 a family), evaluated once at the end of stage 2
CAP_REJECT_AT = 18
L3X_BAND = {f: ((484, 660) if f in FAMILIES[:3] else (483, 660)) for f in FAMILIES}
NEAR = 1e-12                       # s11: p-values within this relative distance of a threshold are counted
OUT_DIR = REPO / "results" / "m2.4" / "e_t2_d1"
SUPERSEDED_FREEZE = REPO / "results" / "m2.4" / "e_t2" / "freeze_record.json"     # D-1: kept byte-identical
SUPERSEDED_D1_FREEZE = OUT_DIR / "freeze_record.json"                # F-R16-8 option B: kept byte-identical
FREEZE_FILE = "freeze_record_f_r16_8.json"
# F-R16-8 option B (round 17 direction s2): every repository file the run imports or reads beyond the harness's
# SOURCES, found by scripts/m2_4/e_t2_closure_audit.py (static import closure and an audited runtime pass). The
# configuration index and approvals are read by config.load(CFG) and decide which file is loaded and whether it loads.
EXTRA_SOURCES = ("scripts/m2_4/e_t2_p2.py",
                 "src/dsp_lab/__init__.py", "src/dsp_lab/analysis/__init__.py", "src/dsp_lab/reference/__init__.py",
                 "src/dsp_lab/signals/__init__.py", "src/dsp_lab/analysis/validation.py", "src/dsp_lab/config.py",
                 "src/dsp_lab/errors.py", "src/dsp_lab/configs/index.json", "src/dsp_lab/configs/approvals.json")


class Interrupted(RuntimeError):
    """Raised by a test hook to simulate an interruption between families."""


# ------------------------------------------------------------------------------------------- frozen texts, hashes
def registration_sha256(repo: Path = REPO) -> str:
    text = (Path(repo) / REGISTRATION).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(text[text.index(b"## 1. Question"):text.index(b"## 13. Results")]).hexdigest()


def revision_sha256(repo: Path = REPO) -> str:
    """The frozen part of the P2 revision: from its section 1 up to (not including) its section 10."""
    text = (Path(repo) / REVISION).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(text[text.index(REVISION_START) + 1:text.index(REVISION_END) + 1]).hexdigest()


def revision_d1_sha256(repo: Path = REPO) -> str:
    """The frozen part of the D-1 root replacement: from its section 1 up to (not including) its section 7."""
    text = (Path(repo) / REVISION_D1).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(text[text.index(REVISION_D1_START) + 1:text.index(REVISION_D1_END) + 1]).hexdigest()


def frozen_hashes(repo: Path = REPO) -> dict[str, Any]:
    src = dict(H.source_hashes(repo))
    src.update({s: H.lf_sha256(Path(repo) / s) for s in EXTRA_SOURCES})
    return {"registration_sections_1_12_sha256_lf": registration_sha256(repo),
            "revision_p2_sections_1_9_sha256_lf": revision_sha256(repo),
            "revision_d1_sections_1_6_sha256_lf": revision_d1_sha256(repo), "sources_sha256_lf": src,
            "configuration": H.CFG}


def protected_roots() -> frozenset[int]:
    """Roots no test, rehearsal or mutant may draw: the registered stage roots, the retired ones and the harness's
    reserved roots."""
    return frozenset(STAGE_ROOTS.values()) | RETIRED_ROOTS | frozenset(H.RESERVED_ROOTS)


def assert_drawable(root: int, mode: str) -> None:
    """Called immediately before a stream is built (REVISION_D1 s5). Retired roots: never. Protected roots: only in
    the registered run, never while pytest is loaded or the protection variable is set, whatever else was bypassed."""
    r = int(root)
    if r in RETIRED_ROOTS:
        raise H.Refusal("RETIRED_ROOT", f"root {r} was retired after deviation D-1")
    if r in protected_roots() and (mode != "run" or "pytest" in sys.modules or os.environ.get(PROTECT_ENV)):
        raise H.Refusal("PROTECTED_STREAM", f"root {r} is registered or reserved; not drawn under test or rehearsal")


# ------------------------------------------------------------------------------------------------- one capture
def capture_stats(fx: Any, y: np.ndarray, ref: np.ndarray, *, hann: bool) -> dict[str, Any]:
    """Statistics of one capture (s4.1): q = m * smallest p of the m tests (rectangular), the gate's decision, the
    harness's own cross-check and, for the hann arm, the planned-absent hann p-values. Integrity flags are returned,
    never raised (s5.1)."""
    out: dict[str, Any] = {"error": None}
    try:
        ls = H.RS.component_lines(y, fx.plan, fx.decl, settle_out_samples=0, noise_reference=ref,
                                  weights="rectangular")
        rec = H.GT.trusted_detections(ls, planned_absent_bins=fx.absent_bins, alpha_trusted=ALPHA_T)
    except H.MeasurementError as exc:
        out["error"] = exc.code
        return out
    absent = set(fx.absent_bins)
    ps = [t.p_value for t in rec.lines]
    out["evaluable"] = bool(rec.evaluable and rec.tests == fx.m and all(p is not None for p in ps))
    out["nu_ok"] = all(x.nu == H.NU for x in ls.lines if x.kind == H.RS.UNPLANNED or x.output_bin in absent)
    own, any_detected = H.own_trusted_bins(ls, fx.absent_bins, ALPHA_T)
    out["cross_check_ok"] = sorted(own) == list(rec.trusted_bins)
    out["trusted"] = bool(rec.capture_trusted)
    out["orphan"] = bool(rec.capture_trusted and not any_detected)
    out["q"] = fx.m * min(ps) if out["evaluable"] else float("nan")
    out["q_rule_ok"] = (not out["evaluable"]) or ((out["q"] < ALPHA_T) == out["trusted"])
    out["near_threshold"] = sum(abs(out["q"] - a) <= NEAR * a for a in (ALPHA_T,) + LAW_LEVELS) if out["evaluable"] \
        else 0
    if hann:
        try:
            lh = H.RS.component_lines(y, fx.plan, fx.decl, settle_out_samples=0, noise_reference=ref, weights="hann")
            rh = H.GT.trusted_detections(lh, planned_absent_bins=fx.absent_bins, alpha_trusted=ALPHA_T)
        except H.MeasurementError as exc:
            out["hann_error"] = exc.code
            return out
        pr = {t.output_bin: t.p_value for t in rec.lines if t.family == H.GT.FAMILY_UNPLANNED}
        ph = {t.output_bin: t.p_value for t in rh.lines if t.family == H.GT.FAMILY_UNPLANNED}
        pa = {t.output_bin: t.p_value for t in rh.lines if t.family == H.GT.FAMILY_PLANNED_ABSENT}
        out["hann_evaluable"] = bool(rh.evaluable and rh.tests == fx.m and sorted(pa) == list(fx.absent_bins)
                                     and all(v is not None for v in pa.values()))
        out["hann_unplanned_identical"] = set(pr) == set(ph) and all(
            pr[b] is not None and ph[b] is not None and abs(pr[b] - ph[b]) <= NEAR * pr[b] for b in pr)
        out["hann_p"] = [pa.get(b, float("nan")) for b in fx.absent_bins]
        out["hann_trusted"] = bool(rh.capture_trusted)
        thresholds = LAW_LEVELS + (ALPHA_T / fx.m,)
        out["hann_near_threshold"] = sum(abs(p - a) <= NEAR * a for p in out["hann_p"] for a in thresholds)
    return out


def run_family(fx: Any, children, *, hann: bool, manifest: list[str]) -> dict[str, Any]:
    """One family of one stage: per-capture statistics (s11) and the counts of s5."""
    n = len(children)
    q = np.full(n, np.nan)
    hp = np.full((n, len(fx.absent_bins)), np.nan) if hann else None
    integ = {"measurement_errors": 0, "not_evaluable": 0, "nu_not_1000": 0, "cross_check_disagreements": 0,
             "trusted_without_detection": 0, "q_rule_mismatch": 0}
    if hann:
        integ.update({"hann_errors_or_not_evaluable": 0, "hann_unplanned_p_differs": 0})
    trusted = hann_trusted = near = 0
    t0 = time.perf_counter()
    for i, child in enumerate(children):
        rng = np.random.Generator(np.random.PCG64(child))
        y = fx.clean + H.SIGMA * rng.standard_normal(fx.n_out)                # capture noise first,
        ref = H.SIGMA * rng.standard_normal(H.N_REF)                          # then the noise reference
        manifest.append(f"{fx.name} {i} {hashlib.sha256(y.tobytes()).hexdigest()} "
                        f"{hashlib.sha256(ref.tobytes()).hexdigest()}")
        s = capture_stats(fx, y, ref, hann=hann)
        if s["error"] is not None:
            integ["measurement_errors"] += 1
            continue
        integ["not_evaluable"] += not s["evaluable"]
        integ["nu_not_1000"] += not s["nu_ok"]
        integ["cross_check_disagreements"] += not s["cross_check_ok"]
        integ["trusted_without_detection"] += s["orphan"]
        integ["q_rule_mismatch"] += not s["q_rule_ok"]
        q[i] = s["q"]
        trusted += s["trusted"]
        near += s["near_threshold"]
        if hann:
            if "hann_error" in s or not s["hann_evaluable"]:
                integ["hann_errors_or_not_evaluable"] += 1
                continue
            integ["hann_unplanned_p_differs"] += not s["hann_unplanned_identical"]
            hp[i] = s["hann_p"]
            hann_trusted += s["hann_trusted"]
            near += s["hann_near_threshold"]
    out = {"family": fx.name, "n": n, "tests_per_capture": fx.m, "trusted": int(trusted),
           "q_below": {str(a): int(np.sum(q < a)) for a in LAW_LEVELS}, "integrity": integ,
           "p_values_within_1e-12_of_a_threshold": int(near), "seconds": time.perf_counter() - t0}
    if hann:
        out["hann"] = {"absent_bins": list(fx.absent_bins), "trusted": int(hann_trusted),
                       "p_below_per_bin": {str(a): {str(b): int(np.sum(hp[:, j] < a))
                                                    for j, b in enumerate(fx.absent_bins)} for a in LAW_LEVELS}}
    return {"counts": out, "q": q, "hann_p": hp}


# -------------------------------------------------------------------------------------------- decision (pure)
def integrity_ok(fams: list[dict[str, Any]]) -> bool:
    return all(v == 0 for f in fams for v in f["integrity"].values())


def stage1_rules(s1: list[dict[str, Any]]) -> dict[str, Any]:
    """L1, L2, L3, H1, H2, H3 on stage-1 counts (s5.3, s5.4): the names of the rules that reject."""
    by = {f["family"]: f for f in s1}
    bad = []
    pooled = {a: sum(f["q_below"][str(a)] for f in s1) for a in LAW_LEVELS}
    if not L1_BAND[0] <= pooled[0.1] <= L1_BAND[1]:
        bad.append("L1")
    if not L2_BAND[0] <= pooled[0.01] <= L2_BAND[1]:
        bad.append("L2")
    for f in FAMILIES:
        lo, hi = L3_BAND[f]
        if not lo <= by[f]["q_below"]["0.1"] <= hi:
            bad.append(f"L3 {f}")
    for f in HANN_FAMILIES:
        hb = by[f]["hann"]["p_below_per_bin"]
        for b, c in hb["0.1"].items():
            if not H1_BAND[0] <= c <= H1_BAND[1]:
                bad.append(f"H1 {f} bin {b}")
        for b, c in hb["0.01"].items():
            if not H2_BAND[0] <= c <= H2_BAND[1]:
                bad.append(f"H2 {f} bin {b}")
    if sum(by[f]["hann"]["trusted"] for f in HANN_FAMILIES) > H3_MAX:
        bad.append("H3")
    return {"pooled_q_below": {str(a): v for a, v in pooled.items()}, "rejecting": bad}


def family_rules(s1: list[dict[str, Any]], s2: list[dict[str, Any]]) -> list[str]:
    """P2's cap and L3x per family over both stages: the names of the families that fail."""
    a, b = {f["family"]: f for f in s1}, {f["family"]: f for f in s2}
    out = []
    for f in FAMILIES:
        k = a[f]["trusted"] + b[f]["trusted"]
        c = a[f]["q_below"]["0.1"] + b[f]["q_below"]["0.1"]
        lo, hi = L3X_BAND[f]
        if k >= CAP_REJECT_AT or not lo <= c <= hi:
            out.append(f)
    return out


def decide_stage1(s1: list[dict[str, Any]]) -> dict[str, Any]:
    """s5.5 steps 1-3 (P2). ``continue`` is True iff stage 2 is to be drawn. Clarification 4a: when stage 1 stops on
    the level, the law and hann rules are still computed and REPORTED, labelled descriptive, never judged."""
    k1 = sum(f["trusted"] for f in s1)
    rules = stage1_rules(s1)
    if not integrity_ok(s1):
        return {"K1": k1, "outcome": "ERROR", "continue": False, "reason": "stage-1 integrity (s5.1)",
                "stage_1_rules_descriptive": rules}
    if k1 >= STAGE1_REJECT_AT:
        return {"K1": k1, "outcome": "FAIL (level)", "continue": False,
                "reason": f"K1 = {k1} >= {STAGE1_REJECT_AT}", "stage_1_rules_descriptive": rules}
    if rules["rejecting"]:
        kinds = sorted({"law" if r[0] == "L" else "hann" for r in rules["rejecting"]})
        return {"K1": k1, "outcome": f"FAIL ({' and '.join(kinds)})", "continue": False,
                "reason": "rejecting: " + ", ".join(rules["rejecting"]), "stage_1_rules": rules}
    return {"K1": k1, "outcome": None, "continue": True, "stage_1_rules": rules}


def decide_final(s1: list[dict[str, Any]], s2: list[dict[str, Any]]) -> dict[str, Any]:
    """s5.5 step 4 with P2: integrity, then T2-A, then the cap and L3x (every failing rule is named)."""
    k1, k2 = sum(f["trusted"] for f in s1), sum(f["trusted"] for f in s2)
    if not integrity_ok(s2):
        return {"K1": k1, "K2": k2, "outcome": "ERROR", "reason": "stage-2 integrity (s5.1)"}
    level = k1 + k2 >= STAGE2_REJECT_AT
    fam = family_rules(s1, s2)
    parts = (["level"] if level else []) + ([f"family: {', '.join(fam)}"] if fam else [])
    return {"K1": k1, "K2": k2, "K1_plus_K2": k1 + k2, "families_failing_cap_or_L3x": fam,
            "outcome": f"FAIL ({'; '.join(parts)})" if parts else "PASS"}


# ---------------------------------------------------------------------------------------------- run machinery
def _npy(arr: np.ndarray) -> bytes:
    buf = io.BytesIO()
    np.save(buf, arr, allow_pickle=False)
    return buf.getvalue()


def _write_bytes_once(path: Path, data: bytes) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "xb") as fh:
            fh.write(data)
    except FileExistsError:
        raise H.Refusal("ALREADY_WRITTEN", f"{path} exists; results are written once") from None
    return hashlib.sha256(data).hexdigest()


def _stage(stage: int, root: int, n: int, fxs: dict[str, Any], out_dir: Path, header: dict[str, Any],
           progress: Callable[[str], None] | None, interrupt_after: int | None,
           mode: str = "rehearsal") -> list[dict[str, Any]]:
    """One stage, family by family, resuming from completed checkpoints (s5.5 step 5)."""
    ck = out_dir / "checkpoints"
    res = []
    for f, (name, fx) in enumerate(fxs.items()):
        base = ck / f"stage{stage}_{f}_{name}"
        meta = base.with_suffix(".json")
        if meta.exists():
            done = json.loads(meta.read_text(encoding="utf-8"))
            if done["header"] != header or done["root"] != root or done["counts"]["n"] != n:
                raise H.Refusal("CHECKPOINT_MISMATCH", f"{meta.name} belongs to another run")
            for key, sha in done["arrays_sha256"].items():
                if hashlib.sha256((ck / key).read_bytes()).hexdigest() != sha:
                    raise H.Refusal("CHECKPOINT_DAMAGED", f"{key} does not match its checkpoint hash")
            res.append(done["counts"])
            if progress:
                progress(f"stage {stage} {name}: resumed from its checkpoint")
            continue
        if interrupt_after is not None and f >= interrupt_after:
            raise Interrupted(f"test hook: interrupted before stage {stage} family {f}")
        man: list[str] = []
        assert_drawable(root, mode)
        r = run_family(fx, H.streams(root, len(fxs), f, n), hann=(stage == 1 and name in HANN_FAMILIES),
                       manifest=man)
        arrays = {f"{base.name}_q.npy": _npy(r["q"]), f"{base.name}_manifest.txt": ("\n".join(man) + "\n").encode()}
        if r["hann_p"] is not None:
            arrays[f"{base.name}_hann_p.npy"] = _npy(r["hann_p"])
        shas = {k: _write_bytes_once(ck / k, v) for k, v in arrays.items()}
        H._write_once(meta, H._dump({"header": header, "root": root, "counts": r["counts"], "arrays_sha256": shas}))
        res.append(r["counts"])
        if progress:
            progress(f"stage {stage} {name}: trusted {r['counts']['trusted']} of {n}, q<0.1 "
                     f"{r['counts']['q_below']['0.1']}, {r['counts']['seconds']:.0f} s")
    return res


def check_authorisation(ref: str, repo: Path = REPO) -> None:
    """The owner's decision must name E-T2 and the SHA-256 (CRLF -> LF) of the freeze record in OUT_DIR, i.e. the one
    the reviewer verified (OWNER-031 P5a; REVISION_D1 s5). A decision naming E-T2 alone authorises nothing."""
    text = (Path(repo) / "docs" / "governance" / "OWNER_DECISIONS.md").read_text(encoding="utf-8")
    row = [ln for ln in text.splitlines() if ln.startswith(f"| {ref} |")]
    if not re.fullmatch(r"OWNER-\d{3}", ref or "") or not row or "E-T2" not in row[0]:
        raise H.Refusal("NOT_AUTHORISED", f"no owner decision {ref!r} naming E-T2 in OWNER_DECISIONS.md (P5)")
    fz = Path(OUT_DIR) / FREEZE_FILE
    if not fz.exists() or H.lf_sha256(fz) not in row[0]:
        raise H.Refusal("NOT_AUTHORISED", f"owner decision {ref!r} does not name the SHA-256 of {fz.name} in "
                                          f"{Path(OUT_DIR).name}/ (the reviewer-verified freeze record)")


def freeze(*, out_dir: Path = OUT_DIR, repo: Path = REPO, git: Callable[[], dict] | None = None) -> dict[str, Any]:
    state = (git or (lambda: H.git_state(repo)))()
    if not state["clean"]:
        raise H.Refusal("DIRTY_TREE", "the freeze needs a clean committed tree")
    if registration_sha256(repo) != REGISTRATION_SHA256:
        raise H.Refusal("FREEZE_MISMATCH", "sections 1-12 of the registration differ from their frozen hash")
    rec = {"experiment": "E-T2, package P2 (exploratory; never evidence for AC-RS-7)", "freeze_commit": state["commit"],
           **frozen_hashes(repo), "stage_roots": {str(k): v for k, v in STAGE_ROOTS.items()},
           "retired_roots": sorted(RETIRED_ROOTS),
           "supersedes": [
               {"freeze_record": "results/m2.4/e_t2/freeze_record.json", "sha256_lf": H.lf_sha256(SUPERSEDED_FREEZE),
                "reason": "deviation D-1 (registered stage-1 streams drawn by a test mutant; output deleted unread); "
                          "roots retired by reviewer direction R-D1"},
               {"freeze_record": "results/m2.4/e_t2_d1/freeze_record.json",
                "sha256_lf": H.lf_sha256(SUPERSEDED_D1_FREEZE),
                "reason": "F-R16-8 option B (round 17 direction s2): the manifest did not cover seven imported files "
                          "and two configuration files read at load; roots, labels and design unchanged"}],
           "environment_at_freeze": H.environment(),
           "note": "commit this record; --run refuses any file whose hash differs from it"}
    H._write_once(Path(out_dir) / FREEZE_FILE, H._dump(rec))
    return rec


def run(*, mode: str, out_dir: Path | None = None, label: str | None = None, n1: int | None = None,
        n2: int | None = None, authorisation: str | None = None, repo: Path = REPO,
        git: Callable[[], dict] | None = None, progress: Callable[[str], None] | None = None,
        interrupt_after: tuple[int, int] | None = None) -> dict[str, Any]:
    """``mode`` "run" (registered) or "rehearsal" (throwaway label, reduced sizes, nothing judged)."""
    state = (git or (lambda: H.git_state(repo)))()
    if not state["clean"]:
        raise H.Refusal("DIRTY_TREE", "the run needs a clean committed tree")
    if registration_sha256(repo) != REGISTRATION_SHA256:
        raise H.Refusal("FREEZE_MISMATCH", "sections 1-12 of the registration differ from their frozen hash")
    if mode == "run":
        if label is not None or n1 is not None or n2 is not None or out_dir is not None:
            raise H.Refusal("REGISTERED_PARAMETERS", "the run takes no label, size or directory")
        check_authorisation(authorisation or "", repo)
        out_dir = OUT_DIR
        fz = json.loads((out_dir / FREEZE_FILE).read_text(encoding="utf-8")) if (out_dir / FREEZE_FILE).exists() \
            else None
        if fz is None or {k: fz.get(k) for k in frozen_hashes(repo)} != frozen_hashes(repo):
            raise H.Refusal("FREEZE_MISMATCH", "no freeze record, or a frozen text or source differs from it")
        roots, sizes = dict(STAGE_ROOTS), dict(N_PER_FAMILY)
        if {s: H.root(lb) for s, lb in STAGE_LABELS.items()} != roots:
            raise H.Refusal("ROOT_MISMATCH", "the labels do not give the registered roots")
    elif mode == "rehearsal":
        if not label or out_dir is None or not n1 or not n2 or authorisation:
            raise H.Refusal("REHEARSAL_PARAMETERS", "a rehearsal needs --label, --n1, --n2 and --out-dir only")
        out_dir = Path(out_dir)
        if out_dir.resolve() == OUT_DIR.resolve() or label in STAGE_LABELS.values():
            raise H.Refusal("REGISTERED_PARAMETERS", "a rehearsal never uses the registered labels or directory")
        if label in RETIRED_LABELS.values():
            raise H.Refusal("RETIRED_ROOT", "a rehearsal never uses a retired label")
        roots = {1: H.root(label), 2: H.root(f"{label} stage 2")}           # the test label's stage 1 is s4.3's
        H.check_roots({f"stage {s}": r for s, r in roots.items()}, binding=False)
        if set(roots.values()) & RETIRED_ROOTS:
            raise H.Refusal("RETIRED_ROOT", "a root retired after deviation D-1")
        if set(roots.values()) & (set(STAGE_ROOTS.values()) | {TEST_ROOT}) and label != TEST_LABEL:
            raise H.Refusal("RESERVED_ROOT", "an E-T2 root")
        sizes = {1: int(n1), 2: int(n2)}
    else:
        raise H.Refusal("BAD_MODE", "mode is run or rehearsal")
    if (out_dir / "result.json").exists():
        raise H.Refusal("ALREADY_RUN", "result.json exists: E-T2 runs once")
    header = {"experiment": "E-T2, package P2 (exploratory; never evidence for AC-RS-7)", "mode": mode,
              "commit": state["commit"], "roots": {str(k): v for k, v in roots.items()},
              "n_per_family": {str(k): v for k, v in sizes.items()}, **frozen_hashes(repo)}
    started = out_dir / "started.json"
    if started.exists():
        if json.loads(started.read_text(encoding="utf-8"))["header"] != header:
            raise H.Refusal("RESUME_MISMATCH", "started.json belongs to another commit, size or root")
    else:
        H._write_once(started, H._dump({"header": header, "environment": H.environment(), "command": " ".join(
            sys.argv), "note": "written before the first random number; the same command on the same tree resumes"}))
    t0 = time.perf_counter()
    with H.config.use(H.config.load(H.CFG)):
        fxs = H.negative_control_fixtures()
        stop = (lambda s: interrupt_after[1] if interrupt_after and interrupt_after[0] == s else None)
        s1 = _stage(1, roots[1], sizes[1], fxs, out_dir, header, progress, stop(1), mode)
        d1 = decide_stage1(s1)
        s2 = _stage(2, roots[2], sizes[2], fxs, out_dir, header, progress, stop(2), mode) if d1["continue"] else None
        fixtures = {k: v.describe() for k, v in fxs.items()}
    decision = d1 if s2 is None else {**decide_final(s1, s2), "stage_1": d1}
    judged = mode == "run"
    if not judged:
        decision = {**decision, "outcome_if_registered": decision["outcome"],
                    "outcome": "NOT JUDGED (rehearsal: throwaway label, reduced sizes; never evidence)"}
    ck = out_dir / "checkpoints"
    result = {"header": header, "fixtures": fixtures, "stage_1": s1, "stage_2": s2, "decision": decision,
              "checkpoint_files_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                          for p in sorted(ck.iterdir())},
              "reported_not_judged": {
                  "per_family_trusted_stage_1_against_9 (wording rehearsal of AC-RS-7; never evidence)":
                      {f["family"]: f["trusted"] for f in s1},
                  "lower_tail_K1": sum(f["trusted"] for f in s1)},
              "environment": H.environment(), "seconds": time.perf_counter() - t0,
              "written_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    H._write_once(out_dir / "result.json", H._dump(result))
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--freeze", action="store_true")
    g.add_argument("--run", action="store_true")
    g.add_argument("--rehearsal", action="store_true")
    ap.add_argument("--authorisation", help="run only: the owner's decision ID (OWNER-NNN) naming E-T2")
    ap.add_argument("--label")
    ap.add_argument("--n1", type=int)
    ap.add_argument("--n2", type=int)
    ap.add_argument("--out-dir", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.freeze:
            rec = freeze()
            print(f"freeze record written at {rec['freeze_commit']}; commit it")
            return 0
        res = run(mode="run" if a.run else "rehearsal", out_dir=a.out_dir, label=a.label, n1=a.n1, n2=a.n2,
                  authorisation=a.authorisation, progress=lambda m: print(m, flush=True))
    except H.Refusal as r:
        print(f"REFUSED {r}", file=sys.stderr)
        return 2
    except Exception as exc:                                    # noqa: BLE001 - incomplete: resume with the command
        traceback.print_exc(file=sys.stderr)
        print(f"CRASHED (incomplete; no result.json; exit code 4): {type(exc).__name__}: {exc}", file=sys.stderr)
        return 4
    print(json.dumps(res["decision"], indent=1))
    print(f"total {res['seconds']:.0f} s; exploratory, never evidence")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
