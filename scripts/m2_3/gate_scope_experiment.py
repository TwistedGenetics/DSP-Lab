"""M2.3 line-claim gate, scope experiment E-G4: hann claims of gate revision 2.1 by scope label, with a second
component at 1 to 4 bins, left out of the model (fit A) and included in it (fit B), on the same records.

Pre-registration: docs/M2_3_GATE_SCOPE_EXPERIMENT_E_G4.md sections 1 to 7 (commit 5c60464), before this script.
Exploratory research, NOT binding evidence; no reserved root; no gate code changed; E-G2 and E-G3 not re-run.

Judged: K1 stated claims of fit A in the cells with d >= 2 within the binomial tolerance; K2 the same for fit B;
K3 the labels are those of the specification (count 0). Reported, not judged: d < 2 under fit A.

Seed root 5476898373276628824; streams SeedSequence(root, spawn_key=(25, cell index)).
Pilot (timing only; nothing simulated is printed or stored): --pilot, throwaway root 6035531749766371957.

Run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python \
     scripts/m2_3/gate_scope_experiment.py
The script refuses to overwrite an existing result file and refuses a dirty tree (except with --pilot).
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import datetime as _dt  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import platform  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from collections import Counter  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

import numpy as np  # noqa: E402
import scipy  # noqa: E402
import scipy.integrate  # noqa: E402
import scipy.stats  # noqa: E402

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import lines as L  # noqa: E402
from dsp_lab.reference import distributions as D  # noqa: E402
from dsp_lab.runner import line_gate as G, line_scope as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "research" / "m2_3"
NAME = "gate_scope_experiment_e_g4"
SEED_LABEL = "DSP-LAB M2.3 gate scope experiment E-G4 (exploratory, OWNER-029; not binding evidence)"
PILOT_LABEL = "DSP-LAB M2.3 gate scope experiment E-G4 pilot timing (throwaway; not evidence)"
GATE_SHA256 = "0a821b2941bbaff619597589a409958afef8b2540209349ea0f21f309ad3f131"
SCOPE_SHA256 = "aa2df1674f4babb53ca5108c31778a0b9224d190f9bc0c621811dd2d7449feac"


def _root(label: str) -> int:
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16) % (1 << 63)


def _sha_lf(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_text(encoding="utf-8").replace("\r\n", "\n").encode()).hexdigest()


SEED_ROOT, PILOT_ROOT = _root(SEED_LABEL), _root(PILOT_LABEL)
SEED_FILES = ("docs/MATHEMATICAL_CONTRACTS.md", "docs/M2_4_PREREGISTRATION.md", "docs/M2_5_PREREGISTRATION.md",
              "docs/PARALLEL_PROGRAMME.md", "scripts/m2_4/binding_evaluation.py", "scripts/m2_5/binding_evaluation.py",
              "scripts/m2_3/gate_revision_2_validation.py", "scripts/m2_3/gate_revision_2_1_validation.py")
SEED_DIRS = ("results/m2.4",)


def listed_roots() -> set[int]:
    """Every integer of 6 to 19 digits, and every hexadecimal literal, in the files that list spent or reserved
    roots (documents, the two binding harnesses, the E-G2 and E-G3 scripts, the M2.4 records)."""
    paths = [ROOT / rel for rel in SEED_FILES]
    for d in SEED_DIRS:
        paths += sorted(p for p in (ROOT / d).rglob("*") if p.is_file())
    out: set[int] = set()
    for p in paths:
        text = p.read_text(encoding="utf-8", errors="replace")
        out.update(int(s) for s in re.findall(r"(?<![\d.])\d{6,19}(?![\d.])", text))
        out.update(int(s, 16) for s in re.findall(r"0x[0-9A-Fa-f]+", text))
    return out


assert SEED_ROOT == 5476898373276628824 and PILOT_ROOT == 6035531749766371957 and SEED_ROOT != PILOT_ROOT
_LISTED = listed_roots()
assert 2539821435512410541 in _LISTED and 5275324496601373807 in _LISTED      # the scan sees spent and reserved roots
for _r in (SEED_ROOT, PILOT_ROOT):
    assert _r not in _LISTED, "root already spent or reserved"
assert _sha_lf("src/dsp_lab/runner/line_gate.py") == GATE_SHA256, "gate source is not the frozen text"
assert _sha_lf("src/dsp_lab/runner/line_scope.py") == SCOPE_SHA256, "scope helper is not the frozen text"

CONFIG_VERSION = "8.0.0"
TRIALS = 400
PILOT_TRIALS = 10
BUDGET_S = 300.0
NOMINAL_MISS = 0.05
N = 1024
N_REF = 2048
RHO = 8.0
FA = F(13713, 102400)
DISTANCES = ("1", "3/2", "7/4", "2", "59/25", "3", "4")
LEVELS_DB = (0.0, 3.0)
JUDGED_TESTS = 32                        # 8 cells with d >= 2, two fits, two interval claims (section 5)
ALPHA_C = 0.05 / JUDGED_TESTS
STATED = ("permitted", "approximate")
CLAIMS = (("amplitude", "amplitude_interval"), ("phase", "phase_interval"))
LINES_OUT: list[str] = []


def log(msg: str) -> None:
    print(msg, flush=True)
    LINES_OUT.append(msg)


def cells() -> list[dict[str, Any]]:
    out = []
    for d in DISTANCES:
        for lv in LEVELS_DB:
            out.append({"index": len(out), "d_bins": d, "neighbour_db": lv, "in_cell": F(d) < 2,
                        "judged": F(d) >= 2})
    assert len(out) == 14 and sum(c["judged"] for c in out) * 4 == JUDGED_TESTS
    return out


def design(cell: dict[str, Any]) -> dict[str, Any]:
    """Amplitudes, the neighbour frequency and the deterministic bias of fit A (sigma = 1); no random number."""
    X, meta, _ = L.design_matrix(N, F(1), [FA])
    wt = L.weights("hann", N)
    B = np.linalg.inv(X.T @ (X * wt[:, None])) @ (X * wt[:, None]).T
    sd = math.sqrt(float(np.linalg.eigvalsh(B @ B.T)[-1]))
    amp = RHO * sd
    fn = FA + F(cell["d_bins"]) / N
    a_n = amp * 10.0 ** (cell["neighbour_db"] / 20.0)
    t = np.arange(N)
    ph = 2.0 * math.pi * float(fn) * t
    bias = float(a_n * np.linalg.svd(B @ np.column_stack([np.cos(ph), -np.sin(ph)]), compute_uv=False)[0] / sd)
    return {"sd": sd, "amplitude": amp, "neighbour_frequency": fn, "neighbour_amplitude": a_n, "bias_sd": bias, "t": t}


def k_max(n: int) -> int:
    """Largest miss count whose one-sided Clopper-Pearson lower bound at 1 - alpha_c is <= the nominal miss rate."""
    lo, hi = 0, n
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if D.clopper_pearson(mid, n, 1.0 - ALPHA_C, "lower")[0] <= NOMINAL_MISS:
            lo = mid
        else:
            hi = mid - 1
    return lo


def phase_averaged_miss(delta: float) -> float:
    q = float(scipy.stats.norm.isf(0.025))

    def f(th: float) -> float:
        s = delta * math.cos(th)
        return float(scipy.stats.norm.cdf(-q - s) + scipy.stats.norm.cdf(-q + s))
    return float(scipy.integrate.quad(f, 0.0, math.pi)[0] / math.pi)


def k3_violations(fit: str, cell: dict[str, Any], status: str, lab: dict[str, Any]) -> list[str]:
    d = F(cell["d_bins"])
    out = []
    if status in STATED:
        if fit == "A" and lab["label"] != S.RESOLVED:
            out.append("a")
        if fit == "B" and d < 2:
            out.append("b")
        if fit == "B" and d >= 2 and lab["label"] != (S.CELL if d < 4 else S.RESOLVED):
            out.append("c")
        if lab.get("unresolved_content_excluded") is not False:
            out.append("e")
    elif lab["label"] in (S.RESOLVED, S.CELL):
        out.append("d")
    return out


def run_cell(root: int, cell: dict[str, Any], trials: int) -> dict[str, Any]:
    ds = design(cell)
    g = np.random.default_rng(np.random.SeedSequence(root, spawn_key=(25, cell["index"])))
    t, A = ds["t"], ds["amplitude"]
    models = {"A": [FA], "B": [FA, ds["neighbour_frequency"]]}
    c: Counter[str] = Counter()
    conds: dict[str, Counter[str]] = {"A": Counter(), "B": Counter()}
    for _ in range(trials):
        psi = g.uniform(-math.pi, math.pi)
        phn = g.uniform(-math.pi, math.pi)
        x = g.standard_normal(N)
        ref = g.standard_normal(N_REF)
        x = x + A * np.cos(2.0 * math.pi * float(FA) * t + psi)
        x = x + ds["neighbour_amplitude"] * np.cos(2.0 * math.pi * float(ds["neighbour_frequency"]) * t + phn)
        c["records"] += 1
        for fit, model in models.items():
            m = L.measure(x, F(1), model, noise=ref, weighting="hann")
            rec = G.evaluate(m, noise=ref, revision=3)
            sc = S.classify(m, rec)
            ln, cl, lb = m.lines[0], rec["claims"][0], sc["lines"][0]
            assert F(ln["frequency_hz"]) == FA
            iv = ln["amplitude_interval"]
            miss = {"amplitude": not (iv["low"] <= A <= iv["high"]), "phase": None}
            if ln["phase_rad"] is not None and ln["u_phase_rad"] is not None:
                hw = float(scipy.stats.t.ppf(0.975, m.noise["dof"])) * ln["u_phase_rad"]
                miss["phase"] = abs(math.remainder(ln["phase_rad"] - psi, 2.0 * math.pi)) > hw
            c[f"{fit}.all_records.amplitude.miss"] += bool(miss["amplitude"])
            c[f"{fit}.residual_check.{lb['residual_check']}"] += 1
            c[f"{fit}.detected"] += ln["detection"]["detected"] is True
            for code in cl["conditions"]:
                conds[fit][code] += 1
            for name, key in CLAIMS:
                st = cl[key]["status"]
                lab = lb["claims"][key]
                for v in k3_violations(fit, cell, st, lab):
                    c[f"K3_violation_{v}"] += 1
                kind = "stated" if st in STATED else st
                c[f"{fit}.{name}.{kind}"] += 1
                c[f"{fit}.{name}.label.{lab['label']}"] += 1
                if kind == "stated" and miss[name] is not None:
                    c[f"{fit}.{name}.stated.miss"] += bool(miss[name])
                    c[f"{fit}.{name}.{lab['label']}.miss"] += bool(miss[name])
    return {**cell, "amplitude": A, "target_sd": ds["sd"], "neighbour_kappa_sd": ds["neighbour_amplitude"] / ds["sd"],
            "bias_sd_worst_phase_fit_A": ds["bias_sd"],
            "predicted_miss_if_stated_on_every_record_fit_A": phase_averaged_miss(ds["bias_sd"]),
            "counts": dict(sorted(c.items())), "conditions": {k: dict(sorted(v.items())) for k, v in conds.items()}}


def provenance(started: float) -> dict[str, Any]:
    def git(*a: str) -> str | None:
        try:
            return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, timeout=20,
                                  check=True).stdout.strip()
        except Exception:  # noqa: BLE001 - provenance only
            return None
    status = git("status", "--porcelain")
    text = Path(__file__).read_text(encoding="utf-8").replace("\r\n", "\n")
    return {"script": str(Path(__file__).resolve().relative_to(ROOT)),
            "script_sha256_lf": hashlib.sha256(text.encode()).hexdigest(),
            "gate_sha256_lf": GATE_SHA256, "scope_sha256_lf": SCOPE_SHA256,
            "command": " ".join([os.path.basename(sys.executable), *sys.argv]), "python": sys.version.split()[0],
            "numpy": np.__version__, "scipy": scipy.__version__,
            "platform": f"{platform.system()}-{platform.machine()}", "git_head": git("rev-parse", "HEAD"),
            "git_branch": git("rev-parse", "--abbrev-ref", "HEAD"),
            "worktree_clean": None if status is None else status == "",
            "utc_finished": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
            "wall_time_s": round(time.perf_counter() - started, 3)}


def rate(k: int, n: int) -> str:
    return f"{k}/{n}" + (f" ({k / n:.3f})" if n else "")


def main() -> None:
    started = time.perf_counter()
    cs = cells()
    pilot = "--pilot" in sys.argv[1:]
    status = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True,
                            check=True).stdout.strip()
    if status and not pilot:
        raise SystemExit("working tree is not clean: E-G4 runs once on a clean committed tree")
    with config.use(config.load(CONFIG_VERSION)):
        if pilot:
            t0 = time.perf_counter()
            for cell in cs:
                run_cell(PILOT_ROOT, cell, PILOT_TRIALS)                   # result discarded
            dt = time.perf_counter() - t0
            print(f"pilot (throwaway root {PILOT_ROOT}; nothing simulated is reported): {dt:.2f} s for "
                  f"{PILOT_TRIALS} records per cell; extrapolated {dt * TRIALS / PILOT_TRIALS:.1f} s at T = {TRIALS} "
                  f"(budget {BUDGET_S:g} s)")
            return
        out_path = RESULTS / f"{NAME}.json"
        if out_path.exists():
            raise SystemExit("result exists: results are never overwritten")
        trials = TRIALS
        if "--trials" in sys.argv[1:]:                       # only for the registered run-time clause
            trials = int(sys.argv[sys.argv.index("--trials") + 1])
            assert trials % 100 == 0 and 0 < trials <= TRIALS
        kmax_table = {n: k_max(n) for n in (50, 100, 200, 400)}
        log(f"E-G4 gate scope experiment; seed root {SEED_ROOT}; T = {trials} per cell; {len(cs)} cells; "
            f"per-test level 1 - 0.05/{JUDGED_TESTS}; k_max(n) for n = 50, 100, 200, 400: {kmax_table}")
        rows = [run_cell(SEED_ROOT, cell, trials) for cell in cs]
    judged = []
    k3: Counter[str] = Counter()
    for r in rows:
        cn = r["counts"]
        for k, v in cn.items():
            if k.startswith("K3_violation_"):
                k3[k[-1]] += v
        parts = []
        for fit in ("A", "B"):
            for name, _ in CLAIMS:
                n, k = cn.get(f"{fit}.{name}.stated", 0), cn.get(f"{fit}.{name}.stated.miss", 0)
                row = {"cell": r["index"], "d_bins": r["d_bins"], "neighbour_db": r["neighbour_db"], "fit": fit,
                       "rule": "K1" if fit == "A" else "K2", "claim": name, "stated": n, "missed": k,
                       "labels": {lab: cn.get(f"{fit}.{name}.label.{lab}", 0) for lab in S.LABELS},
                       "judged": bool(r["judged"] and n >= 1)}
                if n >= 1:
                    row["cp_lower"] = D.clopper_pearson(k, n, 1.0 - ALPHA_C, "lower")[0]
                    row["k_max"] = k_max(n)
                    row["within_tolerance"] = row["cp_lower"] <= NOMINAL_MISS
                    assert row["within_tolerance"] == (k <= row["k_max"])
                judged.append(row)
                v = "" if not row["judged"] else (" ok" if row["within_tolerance"] else " FAIL")
                labs = ",".join(f"{lab}={c}" for lab, c in row["labels"].items() if c)
                parts.append(f"{fit} {name[:3]} {rate(k, n)}{v} [{labs}]")
        log(f"  cell {r['index']:2d} d={r['d_bins']:>5} L={r['neighbour_db']:g}dB bias={r['bias_sd_worst_phase_fit_A']:.2f}sd "
            f"pred={r['predicted_miss_if_stated_on_every_record_fit_A']:.3f} all A {cn['A.all_records.amplitude.miss']}"
            f" B {cn['B.all_records.amplitude.miss']} | flagged A {cn.get('A.residual_check.excess', 0)}"
            f" B {cn.get('B.residual_check.excess', 0)} | " + " | ".join(parts))
    fail = {rule: [x for x in judged if x["judged"] and x["rule"] == rule and not x["within_tolerance"]]
            for rule in ("K1", "K2")}
    verdict = {"K1": not fail["K1"], "K2": not fail["K2"], "K3": sum(k3.values()) == 0}
    verdict["PASS"] = all(verdict.values())
    for rule in ("K1", "K2"):
        log(f"{rule}: {sum(x['judged'] and x['rule'] == rule for x in judged)} judged (cell, claim) pairs, "
            f"{len(fail[rule])} outside the tolerance: "
            f"{[(x['cell'], x['claim'], x['missed'], x['stated']) for x in fail[rule]]}")
    log(f"K3 violations {dict(sorted(k3.items()))} (total {sum(k3.values())})")
    log(f"verdicts {verdict}")
    payload = {"purpose": " ".join(__doc__.splitlines()[:2]),
               "status": "exploratory research; pre-registered in docs/M2_3_GATE_SCOPE_EXPERIMENT_E_G4.md (commit "
                         "5c60464); single run; not binding evidence; E-G2 and E-G3 not re-run",
               "design": {"configuration": CONFIG_VERSION, "trials_per_cell": trials, "registered_trials": TRIALS,
                          "n": N, "weighting": "hann", "rho": RHO, "noise_reference_samples": N_REF,
                          "target_frequency": str(FA), "nominal_miss_rate": NOMINAL_MISS,
                          "judged_tests": JUDGED_TESTS, "per_test_alpha": ALPHA_C, "k_max_examples": kmax_table,
                          "fits": {"A": "model [f_A]: second component unmodelled",
                                   "B": "model [f_A, f_A + d/N]: second component modelled"}},
               "seed": {"label": SEED_LABEL, "root": SEED_ROOT, "pilot_label": PILOT_LABEL, "pilot_root": PILOT_ROOT,
                        "streams": "SeedSequence(root, spawn_key=(25, cell index))",
                        "checked_against_integers_in": list(SEED_FILES) + [d + "/**" for d in SEED_DIRS],
                        "integers_scanned": len(_LISTED)},
               "verdict": verdict, "judged_rows": judged, "K3_violations": dict(sorted(k3.items())),
               "cells": rows, "provenance": provenance(started)}

    def clean(o: Any) -> Any:
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, F):
            return str(o)
        if isinstance(o, np.generic):
            return o.item()
        return o
    RESULTS.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(clean(payload), indent=1) + "\n", encoding="utf-8")
    log(f"wrote {out_path.relative_to(ROOT)}")
    (RESULTS / f"{NAME}_run1.log").write_text("\n".join(LINES_OUT) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
