"""E-T1: exploratory validation of the M2.4 trusted-detection gate (NEVER evidence; no reserved root).

Registered BEFORE this file existed: docs/M2_4_PREREGISTRATION.md Revision 5, R5-6 (frozen section, SHA-256 after
CRLF -> LF in docs/M2_4_TRUSTED_DETECTION_GATE.md section 10). Nothing here may change a root, size, band or rule.

    python scripts/m2_4/trusted_gate_exploratory.py            # ONE run, clean committed tree

Null part: the six negative-control fixtures of R5-3, 2000 captures each, on root 4003493905734016557.
  T1: pooled trusted captures in [4, 22].
Planted part: identity fixture plus one line on the unplanned bin 20 at lambda_80 = 28.2427, 2000 captures, on root
  2372105274857577282.  T2: captures with bin 20 trusted in [1540, 1658].
T3: no error, no capture that is not evaluable, every nu = 1000, no cross-check disagreement, every trusted capture
  is a detection capture.  PASS iff T1, T2 and T3.

Safety: both roots are in the harness's SPENT_ROOTS (it refuses them in every mode); this script accepts exactly
these two roots, re-derived from their labels, and no other. It refuses a dirty tree, a changed Revision 5 section
and a second run (the start marker is written before the first random number). Results are written once.
The fixtures, the per-capture code and the decision functions are those of scripts/m2_4/binding_evaluation.py.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Callable

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("m2_4_binding_evaluation", Path(__file__).with_name(
    "binding_evaluation.py"))
H = importlib.util.module_from_spec(_spec)
sys.modules.setdefault(_spec.name, H)
_spec.loader.exec_module(H)

# ------------------------------------------------------------------------------------------- registered constants
NULL_LABEL = "DSP-LAB M2.4 round 11 trusted-gate exploratory E-T1 null negative-controls (never evidence)"
PLANTED_LABEL = "DSP-LAB M2.4 round 11 trusted-gate exploratory E-T1 planted anomaly (never evidence)"
NULL_ROOT, PLANTED_ROOT = 4003493905734016557, 2372105274857577282
N_TRIALS = 2000
T1_BAND = (4, 22)
T2_BAND = (1540, 1658)
LAMBDA_80 = 28.2427
PLANTED_BIN, PLANTED_PHASE = 20, 0.7
R5_HEADING = b"## Revision 5 (draft for independent review"
R5_SECTION_SHA256 = "8d7dc1e05275c555778d5f42c62979f196df4cfaa01f7f834cd6a1fce3a067fb"
OUT_DIR = REPO / "results" / "m2.4" / "trusted_gate_exploratory"


def r5_section_sha256(repo: Path = REPO) -> str:
    text = (Path(repo) / "docs" / "M2_4_PREREGISTRATION.md").read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(text[text.index(R5_HEADING):]).hexdigest()


def planted_amplitude() -> float:
    return H.SIGMA * math.sqrt(2.0 * LAMBDA_80 / 64)


def decide(null: list[dict[str, Any]], planted: dict[str, Any], *, registered: bool) -> dict[str, Any]:
    """T1, T2, T3 and the outcome (R5-6). Outside the registered size nothing is judged."""
    pooled = sum(r["count"] for r in null)
    t3 = not any(H.negative_control_broken(r) for r in null + [planted])
    out = {"pooled_trusted_captures": pooled, "T1_band": list(T1_BAND),
           "designated_bin_trusted_count": planted["designated_bin_trusted_count"], "T2_band": list(T2_BAND),
           "T3_integrity": t3}
    if not registered:
        out["outcome"] = "NOT JUDGED (not the registered size or roots)"
        return out
    out["T1"] = T1_BAND[0] <= pooled <= T1_BAND[1]
    out["T2"] = T2_BAND[0] <= planted["designated_bin_trusted_count"] <= T2_BAND[1]
    out["outcome"] = "PASS" if (out["T1"] and out["T2"] and t3) else "FAIL"
    return out


def run(*, out_dir: Path | None = None, n_trials: int = N_TRIALS, labels: tuple[str, str] | None = None,
        repo: Path = REPO, git: Callable[[], dict] | None = None,
        progress: Callable[[str], None] | None = None) -> dict[str, Any]:
    out_dir = Path(out_dir) if out_dir else OUT_DIR
    registered = labels is None and n_trials == N_TRIALS and out_dir.resolve() == OUT_DIR.resolve()
    if labels is None and not registered:
        raise H.Refusal("REGISTERED_PARAMETERS", "the registered roots run with n = 2000 into the default directory "
                                                 "only; a test run needs its own throwaway labels")
    null_label, planted_label = labels or (NULL_LABEL, PLANTED_LABEL)
    roots = {"null": H.root(null_label), "planted": H.root(planted_label)}
    if registered:
        if roots != {"null": NULL_ROOT, "planted": PLANTED_ROOT}:
            raise H.Refusal("ROOT_MISMATCH", "the labels do not give the registered roots")
    else:                                # a throwaway test label: the harness lists apply in full
        H.check_roots(roots, binding=False)
    if set(roots.values()) & H.RESERVED_ROOTS or roots["null"] == roots["planted"]:
        raise H.Refusal("RESERVED_ROOT", "a reserved root or a collision")
    state = (git or (lambda: H.git_state(repo)))()
    if not state["clean"]:
        raise H.Refusal("DIRTY_TREE", "the run needs a clean committed tree")
    if r5_section_sha256(repo) != R5_SECTION_SHA256:
        raise H.Refusal("FREEZE_MISMATCH", "the Revision 5 section differs from its frozen hash")
    head = {"experiment": "E-T1 (exploratory; never evidence for any criterion)", "registered": registered,
            "commit": state["commit"], "n_trials": n_trials, "labels": {"null": null_label, "planted": planted_label},
            "roots": roots, "revision_5_section_sha256_lf": R5_SECTION_SHA256, "alpha_trusted": H.ALPHA_TRUSTED,
            "source_sha256_lf": dict(H.source_hashes(repo), **{
                "scripts/m2_4/trusted_gate_exploratory.py": H.lf_sha256(Path(__file__))}),
            "environment": H.environment(), "command": " ".join(sys.argv)}
    H._write_once(out_dir / "started.json", H._dump(dict(
        head, note="written before the first random number was drawn; a second run is refused")))
    t0 = time.perf_counter()
    man: list[str] = []
    null = []
    with H.config.use(H.config.load(H.CFG)):
        fxs = H.negative_control_fixtures()
        for f, (name, fx) in enumerate(fxs.items()):
            rec = H.judge_negative_control(H.run_negative_control(
                fx, H.streams(roots["null"], len(fxs), f, n_trials), with_mutants=True, manifest=man))
            null.append(rec)
            if progress:
                progress(f"null {name}: trusted {rec['count']} of {n_trials} (configured level "
                         f"{rec['captures_with_a_detection_at_the_configured_level']}), {rec['seconds']:.0f} s")
        planted = H.run_negative_control(fxs["identity"], H.streams(roots["planted"], 1, 0, n_trials),
                                         planted=(PLANTED_BIN, planted_amplitude(), PLANTED_PHASE), manifest=man)
        if progress:
            progress(f"planted: bin {PLANTED_BIN} trusted in {planted['designated_bin_trusted_count']} of "
                     f"{n_trials}, {planted['seconds']:.0f} s")
        fixtures = {k: v.describe() for k, v in fxs.items()}
    result = dict(head, fixtures=fixtures, null=null, planted=planted, lambda_80=LAMBDA_80,
                  decision=decide(null, planted, registered=registered),
                  reported_not_judged={
                      "per_family_counts_against_limit_9 (rehearsal of R5-1, never evidence)":
                          {r["family"]: [r["count"], r["verdict"]] for r in null},
                      "captures_with_a_detection_at_the_configured_level":
                          {r["family"]: r["captures_with_a_detection_at_the_configured_level"] for r in null},
                      "mutant_m3_alpha_x10_exposed": {r["family"]: r["mutant_m3_alpha_x10_exposed"] for r in null},
                      "mutant_m4_gate_removed_exposed": {r["family"]: r["mutant_m4_gate_removed_exposed"]
                                                         for r in null},
                      "planted_captures_trusted_on_any_bin": planted["count"]},
                  manifest_file="manifest.txt", manifest_sha256=hashlib.sha256("\n".join(man).encode()).hexdigest(),
                  seconds=time.perf_counter() - t0, written_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    H._write_once(out_dir / "manifest.txt", "\n".join(man) + "\n")
    H._write_once(out_dir / "result.json", H._dump(result))
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.parse_args(argv)
    try:
        res = run(progress=lambda m: print(m, flush=True))
    except H.Refusal as r:
        print(f"REFUSED {r}", file=sys.stderr)
        return 2
    print(json.dumps(res["decision"], indent=1))
    print(f"total {res['seconds']:.0f} s; exploratory, never evidence")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
