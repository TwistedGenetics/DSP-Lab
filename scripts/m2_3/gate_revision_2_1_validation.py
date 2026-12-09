"""M2.3 line-claim gate revision 2.1 (code revision 3), validation experiment E-G3: revisions 1, 2 and 2.1 side by
side on synthetic populations with known truth. A NEW experiment; E-G2 is not re-run and its verdict stands.

Pre-registration: docs/M2_3_GATE_REVISION_2_1_VALIDATION.md sections 1 to 7 (commit ba9c98e), before this script.
Exploratory research, NOT binding evidence; no reserved root.

Judged (revision 2.1 only): G1 an interval stated without condition covers the truth (exact binomial test per cell
and claim), G2 no non-detection without a limit or as absent (count 0), G3 never less restrictive than revision 1 or
revision 2 (count 0), G4 nothing stated with rectangular weights and hann statuses equal to revision 2 (count 0).
Reported, not judged: conditional claims, revisions 1 and 2, populations Z, E and X.

Seed root 2539821435512410541; streams SeedSequence(root, spawn_key=(24, cell index)).
Pilot (timing only; nothing simulated is printed or stored): --pilot, throwaway root 9075624579332800218.

Run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python \
     scripts/m2_3/gate_revision_2_1_validation.py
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
from dsp_lab.errors import MeasurementError  # noqa: E402
from dsp_lab.reference import distributions as D  # noqa: E402
from dsp_lab.runner import line_gate as G  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "research" / "m2_3"
NAME = "gate_revision_2_1_validation"
SEED_LABEL = "DSP-LAB M2.3 gate revision 2.1 validation experiment E-G3 (exploratory, OWNER-028; not binding evidence)"
PILOT_LABEL = "DSP-LAB M2.3 gate revision 2.1 validation E-G3 pilot timing (throwaway; not evidence)"


def _root(label: str) -> int:
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16) % (1 << 63)


SEED_ROOT, PILOT_ROOT = _root(SEED_LABEL), _root(PILOT_LABEL)
SEED_FILES = ("docs/MATHEMATICAL_CONTRACTS.md", "docs/M2_4_PREREGISTRATION.md", "docs/M2_5_PREREGISTRATION.md",
              "docs/PARALLEL_PROGRAMME.md", "scripts/m2_4/binding_evaluation.py", "scripts/m2_5/binding_evaluation.py",
              "scripts/m2_3/gate_revision_2_validation.py")
SEED_DIRS = ("results/m2.4",)


def listed_roots() -> set[int]:
    """Every integer of 6 to 19 digits, and every hexadecimal literal, in the files that list spent or reserved
    roots (documents, the two binding harnesses, the E-G2 script, the M2.4 records)."""
    paths = [ROOT / rel for rel in SEED_FILES]
    for d in SEED_DIRS:
        paths += sorted(p for p in (ROOT / d).rglob("*") if p.is_file())
    out: set[int] = set()
    for p in paths:
        text = p.read_text(encoding="utf-8", errors="replace")
        out.update(int(s) for s in re.findall(r"(?<![\d.])\d{6,19}(?![\d.])", text))
        out.update(int(s, 16) for s in re.findall(r"0x[0-9A-Fa-f]+", text))
    return out


assert SEED_ROOT == 2539821435512410541 and PILOT_ROOT == 9075624579332800218 and SEED_ROOT != PILOT_ROOT
_LISTED = listed_roots()
assert 8617061222415404649 in _LISTED and 5275324496601373807 in _LISTED      # the scan sees spent and reserved roots
for _r in (SEED_ROOT, PILOT_ROOT):
    assert _r not in _LISTED, "root already spent or reserved"

CONFIG_VERSION = "8.0.0"
TRIALS = 500
PILOT_TRIALS = 20
BUDGET_S = 150.0
NOMINAL_MISS = 0.05
N_REF = 2048
FA = F(13713, 102400)
JUDGED_TESTS = 62                        # hann cells of S (9), M (6), U (8), H (8) x 2 interval claims (section 5)
ALPHA_C = 0.05 / JUDGED_TESTS
ST_NOT_DETECTED = "not detected at the stated detection limit (not absent)"
ST_NOT_ASSESSED = "not assessed (no statement about presence or absence)"
STATED = ("permitted", "approximate")
RANK = {"permitted": 0, "approximate": 1, "conditional": 2, "withheld": 3, "not_assessed": 3}
CLAIMS4 = ("presence", "amplitude_interval", "phase_interval", "non_detection")
LINES_OUT: list[str] = []


def log(msg: str) -> None:
    print(msg, flush=True)
    LINES_OUT.append(msg)


# ------------------------------------------------------------------------------------------------ cells
def cells() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for n in (256, 1024, 4096):                                              # 0-53: the E-G2 cells, same order
        for w in ("rectangular", "hann"):
            for rho in (3.0, 6.0, 20.0):
                out.append({"population": "S", "n": n, "weighting": w, "rho": rho})
    for w, ds in (("rectangular", ("1/2", "1", "3/2", "5/2")), ("hann", ("1", "3/2", "2", "5/2", "3", "4"))):
        for d in ds:
            out.append({"population": "M", "n": 1024, "weighting": w, "rho": 8.0, "d_bins": d, "neighbour_ratio": 10.0})
    for n, ds, levels in ((1024, ("5/2", "13/2"), (0.0, 20.0, 40.0)), (256, ("5/2",), (0.0, 20.0))):
        for w in ("rectangular", "hann"):
            for d in ds:
                for lv in levels:
                    out.append({"population": "U", "n": n, "weighting": w, "rho": 8.0, "d_bins": d,
                                "neighbour_db": lv, "neighbour_ratio": 10.0 ** (lv / 20.0)})
    for n in (256, 1024, 4096):
        for w in ("rectangular", "hann"):
            out.append({"population": "Z", "n": n, "weighting": w, "rho": 0.0})
    for d in ("2", "5/2", "3", "4"):
        out.append({"population": "E", "n": 1024, "weighting": "hann", "rho": 8.0, "d_bins": d,
                    "neighbour_ratio": 100.0, "model_frequency_error_bins": "1/100"})
    assert len(out) == 54
    new = (("R", "rectangular", (("3/2", 0.0), ("3/2", 20.0), ("3", 0.0), ("3", 20.0), ("33/2", 0.0), ("33/2", 20.0),
                                 ("201/2", 20.0), ("201/2", 40.0))),
           ("H", "hann", (("5/2", 6.0), ("5/2", 12.0), ("3", 0.0), ("3", 20.0), ("33/2", 0.0), ("33/2", 20.0),
                          ("201/2", 20.0), ("201/2", 40.0))),
           ("X", "hann", (("1", -6.0), ("1", 0.0), ("3/2", 0.0), ("3/2", 6.0))))
    for pop, w, pairs in new:
        for d, lv in pairs:
            out.append({"population": pop, "n": 1024, "weighting": w, "rho": 8.0, "d_bins": d, "neighbour_db": lv,
                        "neighbour_ratio": 10.0 ** (lv / 20.0)})
    assert len(out) == 74
    for i, c in enumerate(out):
        c["index"] = i
        c["judged_G1"] = c["population"] in ("S", "M", "U", "R", "H")
    assert sum(c["judged_G1"] and c["weighting"] == "hann" for c in out) * 2 == JUDGED_TESTS
    return out


def design(cell: dict[str, Any]) -> dict[str, Any]:
    """Model frequencies, true components and the true covariance block of the target (sigma = 1); no random number."""
    n, w, pop = cell["n"], cell["weighting"], cell["population"]
    model = [FA]
    f_true_nb = None
    if pop in ("M", "U", "E", "R", "H", "X"):
        f_true_nb = FA + F(cell["d_bins"]) / n
        if pop == "M":
            model.append(f_true_nb)
        elif pop == "E":
            model.append(f_true_nb + F(cell["model_frequency_error_bins"]) / n)
    X, meta, _ = L.design_matrix(n, F(1), model)
    wt = L.weights(w, n)
    Mi = np.linalg.inv(X.T @ (X * wt[:, None]))
    B = Mi @ (X * wt[:, None]).T                              # estimator: theta = B x
    Gm = B @ B.T                                              # true covariance for sigma = 1
    idx = [k for k, (li, _) in enumerate(meta) if li == 0]
    GL = Gm[np.ix_(idx, idx)]
    ev = np.linalg.eigvalsh(GL)
    sd = math.sqrt(float(ev[-1]))
    amp = cell["rho"] * sd
    t = np.arange(n)
    out = {"model": model, "amplitude": amp, "sd": sd, "design_anisotropy": float(ev[-1] / ev[0] - 1.0),
           "neighbour_frequency": f_true_nb, "neighbour_amplitude": None, "bias_sd": None, "t": t}
    if f_true_nb is not None:
        a_n = amp * cell["neighbour_ratio"]
        out["neighbour_amplitude"] = a_n
        if pop in ("U", "E", "R", "H", "X"):                  # deterministic bias of the target, largest over phase
            ph = 2.0 * math.pi * float(f_true_nb) * t
            Bc = B[idx] @ np.column_stack([np.cos(ph), -np.sin(ph)])
            out["bias_sd"] = float(a_n * np.linalg.svd(Bc, compute_uv=False)[0] / sd)
    return out


def k_max(n: int) -> int:
    """Largest miss count whose one-sided Clopper-Pearson lower bound at 1 - alpha_c is <= the nominal miss rate."""
    lo, hi = 0, n
    while lo < hi:                                            # the lower bound is increasing in k
        mid = (lo + hi + 1) // 2
        if D.clopper_pearson(mid, n, 1.0 - ALPHA_C, "lower")[0] <= NOMINAL_MISS:
            lo = mid
        else:
            hi = mid - 1
    return lo


def phase_averaged_miss(delta: float) -> float:
    """Miss rate of a 95 % interval whose centre is shifted by delta standard deviations in a direction that is
    uniform relative to the amplitude direction (correction note section 2)."""
    q = float(scipy.stats.norm.isf(0.025))

    def f(th: float) -> float:
        s = delta * math.cos(th)
        return float(scipy.stats.norm.cdf(-q - s) + scipy.stats.norm.cdf(-q + s))
    return float(scipy.integrate.quad(f, 0.0, math.pi)[0] / math.pi)


# ------------------------------------------------------------------------------------------------ per record
def g2_violation(line: dict[str, Any], claim: dict[str, Any]) -> str | None:
    if line["detection"]["detected"] is True:
        return None
    nd = claim["non_detection"]
    st, lim, stm = nd.get("status"), nd.get("detection_limit_amplitude"), nd.get("statement")
    if claim["presence"].get("value") is not None:
        return "e"
    if st in ("permitted", "conditional"):
        ok = isinstance(lim, float) and math.isfinite(lim) and lim > 0.0 and stm == ST_NOT_DETECTED
        return None if ok else "a"
    if st == "not_assessed":
        return None if (stm == ST_NOT_ASSESSED and lim is None) else "b"
    if st == "withheld":
        return None if (stm is None and lim is None) else "c"
    return "d"


def less_restrictive(a: str, b: str) -> bool:
    """True when status b is less restrictive than status a, or not_applicable does not coincide."""
    if (a == "not_applicable") != (b == "not_applicable"):
        return True
    return a != "not_applicable" and RANK[b] < RANK[a]


def g3_violations(c1: dict[str, Any], c2: dict[str, Any], c3: dict[str, Any]) -> tuple[int, int]:
    """(against revision 1, against revision 2)."""
    pairs = [(c1["presence"]["status"], c3["presence"]["status"]),
             (c1["amplitude_interval"]["status"], c3["amplitude_interval"]["status"]),
             (c1["non_detection"]["status"], c3["non_detection"]["status"])]
    if c3["phase_interval"]["status"] != "not_applicable":
        pairs.append((c1["amplitude_interval"]["status"], c3["phase_interval"]["status"]))
    a = sum(less_restrictive(x, y) for x, y in pairs)
    b = sum(less_restrictive(c2[k]["status"], c3[k]["status"]) for k in CLAIMS4)
    return a, b


def run_cell(root: int, cell: dict[str, Any], trials: int) -> dict[str, Any]:
    ds = design(cell)
    n, w, pop = cell["n"], cell["weighting"], cell["population"]
    g = np.random.default_rng(np.random.SeedSequence(root, spawn_key=(24, cell["index"])))
    t = ds["t"]
    A = ds["amplitude"]
    c: Counter[str] = Counter()
    conds: dict[str, Counter[str]] = {"r1": Counter(), "r2": Counter(), "r3": Counter()}
    nd_status: dict[str, Counter[str]] = {"r1": Counter(), "r2": Counter(), "r3": Counter()}
    for _ in range(trials):
        psi = g.uniform(-math.pi, math.pi)
        phn = g.uniform(-math.pi, math.pi)
        x = g.standard_normal(n)
        ref = g.standard_normal(N_REF)
        if A > 0:
            x = x + A * np.cos(2.0 * math.pi * float(FA) * t + psi)
        if ds["neighbour_frequency"] is not None:
            x = x + ds["neighbour_amplitude"] * np.cos(2.0 * math.pi * float(ds["neighbour_frequency"]) * t + phn)
        try:
            m = L.measure(x, F(1), ds["model"], noise=ref, weighting=w)
        except MeasurementError as exc:
            c[f"refused:{exc.code if hasattr(exc, 'code') else type(exc).__name__}"] += 1
            continue
        r1 = G.evaluate(m, noise=ref)
        r2 = G.evaluate(m, noise=ref, revision=2)
        r3 = G.evaluate(m, noise=ref, revision=3)
        for ln, c1, c2, c3 in zip(m.lines, r1["claims"], r2["claims"], r3["claims"]):
            v = g2_violation(ln, c3)
            if v is not None:
                c[f"G2_violation_{v}"] += 1
            a, b = g3_violations(c1, c2, c3)
            c["G3_violations_vs_r1"] += a
            c["G3_violations_vs_r2"] += b
            if ln["detection"]["detected"] is not True:
                c["non_detected_lines_all"] += 1
            if w == "rectangular":
                c["G4a_rectangular_stated"] += sum(c3[k]["status"] in STATED for k in CLAIMS4)
            else:
                c["G4b_hann_differs_from_r2"] += sum(c3[k]["status"] != c2[k]["status"] for k in CLAIMS4)
        ln, c1, c2, c3 = m.lines[0], r1["claims"][0], r2["claims"][0], r3["claims"][0]
        iv = ln["amplitude_interval"]
        amp_miss = not (iv["low"] <= A <= iv["high"])
        ph_miss = None
        if pop != "Z" and ln["phase_rad"] is not None and ln["u_phase_rad"] is not None:
            hw = float(scipy.stats.t.ppf(0.975, m.noise["dof"])) * ln["u_phase_rad"]
            ph_miss = abs(math.remainder(ln["phase_rad"] - psi, 2.0 * math.pi)) > hw
        c["detected"] += ln["detection"]["detected"] is True
        c["records"] += 1
        c["residual_check_flagged_target"] += "UNMODELLED_NEIGHBOUR_SUSPECTED" in c2["conditions"]
        c["all_records.amplitude.miss"] += bool(amp_miss)
        tags = [("r1", "amplitude", c1["amplitude_interval"]["status"], amp_miss),
                ("r2", "amplitude", c2["amplitude_interval"]["status"], amp_miss),
                ("r2", "phase", c2["phase_interval"]["status"], ph_miss),
                ("r3", "amplitude", c3["amplitude_interval"]["status"], amp_miss),
                ("r3", "phase", c3["phase_interval"]["status"], ph_miss)]
        for rev, claim, st, miss in tags:
            kind = "stated" if st in STATED else st
            c[f"{rev}.{claim}.{kind}"] += 1
            if miss is not None and kind in ("stated", "conditional"):
                c[f"{rev}.{claim}.{kind}.miss"] += bool(miss)
        for rev, cl in (("r1", c1), ("r2", c2), ("r3", c3)):
            c[f"{rev}.presence.{cl['presence']['status']}"] += 1
            nd_status[rev][cl["non_detection"]["status"]] += 1
            for code in cl["conditions"]:
                conds[rev][code] += 1
    bias = ds["bias_sd"]
    return {**{k: v for k, v in cell.items()}, "amplitude": A, "target_sd": ds["sd"],
            "design_anisotropy": ds["design_anisotropy"], "bias_sd_worst_phase": bias,
            "predicted_miss_if_stated_on_every_record": None if bias is None else phase_averaged_miss(bias),
            "counts": dict(sorted(c.items())), "conditions": {k: dict(sorted(v.items())) for k, v in conds.items()},
            "non_detection_status": {k: dict(sorted(v.items())) for k, v in nd_status.items()}}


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
        raise SystemExit("working tree is not clean: E-G3 runs once on a clean committed tree")
    with config.use(config.load(CONFIG_VERSION)):
        if pilot:
            t0 = time.perf_counter()
            for cell in cs:
                run_cell(PILOT_ROOT, cell, PILOT_TRIALS)                   # result discarded
            dt = time.perf_counter() - t0
            print(f"pilot (throwaway root {PILOT_ROOT}; nothing simulated is reported): {dt:.2f} s for "
                  f"{PILOT_TRIALS} records per cell; extrapolated {dt * TRIALS / PILOT_TRIALS:.1f} s at T = {TRIALS}")
            return
        out_path = RESULTS / f"{NAME}.json"
        if out_path.exists():
            raise SystemExit("result exists: results are never overwritten")
        trials = TRIALS
        if "--trials" in sys.argv[1:]:                       # only for the registered run-time clause
            trials = int(sys.argv[sys.argv.index("--trials") + 1])
            assert trials % 100 == 0 and 0 < trials <= TRIALS
        kmax_table = {n: k_max(n) for n in (50, 100, 200, 500)}
        log(f"E-G3 gate revision 2.1 validation; seed root {SEED_ROOT}; T = {trials} per cell; {len(cs)} cells; "
            f"per-test level 1 - 0.05/{JUDGED_TESTS}; k_max(n) for n = 50, 100, 200, 500: {kmax_table}")
        rows = [run_cell(SEED_ROOT, cell, trials) for cell in cs]
    g1_rows = []
    tot: Counter[str] = Counter()
    for r in rows:
        cn = r["counts"]
        for k, v in cn.items():
            if k.startswith(("G2_violation_", "G3_violations", "G4")):
                tot["G2" if k.startswith("G2") else k] += v
        tag = (f"{r['population']}{r['index']:02d} N={r['n']:4d} {r['weighting'][:4]} rho={r['rho']:g}"
               + (f" d={r['d_bins']}" if "d_bins" in r else "")
               + (f" L={r['neighbour_db']:g}dB" if "neighbour_db" in r else "")
               + (f" bias={r['bias_sd_worst_phase']:.2f}sd" if r["bias_sd_worst_phase"] is not None else ""))
        parts = []
        for claim in ("amplitude", "phase"):
            n, k = cn.get(f"r3.{claim}.stated", 0), cn.get(f"r3.{claim}.stated.miss", 0)
            row = {"cell": r["index"], "population": r["population"], "weighting": r["weighting"], "claim": claim,
                   "stated": n, "missed": k, "judged": bool(r["judged_G1"] and n >= 1)}
            if n >= 1:
                row["cp_lower"] = D.clopper_pearson(k, n, 1.0 - ALPHA_C, "lower")[0]
                row["k_max"] = k_max(n)
                row["within_tolerance"] = row["cp_lower"] <= NOMINAL_MISS
                assert row["within_tolerance"] == (k <= row["k_max"])
            g1_rows.append(row)
            verdict = "" if not row["judged"] else (" ok" if row["within_tolerance"] else " FAIL")
            nc, kc = cn.get(f"r3.{claim}.conditional", 0), cn.get(f"r3.{claim}.conditional.miss", 0)
            parts.append(f"r3 {claim[:3]} stated {rate(k, n)}{verdict} cond {rate(kc, nc)}")
        n1, k1 = cn.get("r1.amplitude.stated", 0), cn.get("r1.amplitude.stated.miss", 0)
        n2, k2 = cn.get("r2.amplitude.stated", 0), cn.get("r2.amplitude.stated.miss", 0)
        log(f"  {tag}: r1 amp {rate(k1, n1)} | r2 amp {rate(k2, n2)} | " + " | ".join(parts)
            + f" | withheld amp r3 {cn.get('r3.amplitude.withheld', 0)} phase r3 {cn.get('r3.phase.withheld', 0)}"
              f" | flagged {cn.get('residual_check_flagged_target', 0)} | detected {cn.get('detected', 0)}"
              f" | nd r3 {r['non_detection_status']['r3']}")
    failed = [x for x in g1_rows if x["judged"] and not x["within_tolerance"]]
    g3 = tot["G3_violations_vs_r1"] + tot["G3_violations_vs_r2"]
    g4 = tot["G4a_rectangular_stated"] + tot["G4b_hann_differs_from_r2"]
    verdict = {"G1": not failed, "G2": tot["G2"] == 0, "G3": g3 == 0, "G4": g4 == 0}
    verdict["PASS"] = all(verdict.values())
    log(f"G1: {sum(x['judged'] for x in g1_rows)} judged (cell, claim) pairs, {len(failed)} outside the tolerance: "
        f"{[(x['cell'], x['claim'], x['missed'], x['stated']) for x in failed]}")
    log(f"G2 violations {tot['G2']}; G3 violations vs r1 {tot['G3_violations_vs_r1']}, vs r2 "
        f"{tot['G3_violations_vs_r2']}; G4 (a) {tot['G4a_rectangular_stated']}, (b) {tot['G4b_hann_differs_from_r2']}; "
        f"non-detected lines examined {sum(r['counts'].get('non_detected_lines_all', 0) for r in rows)}")
    log(f"verdicts {verdict}")
    payload = {"purpose": " ".join(__doc__.splitlines()[:2]),
               "status": "exploratory research; pre-registered in docs/M2_3_GATE_REVISION_2_1_VALIDATION.md "
                         "(commit ba9c98e); single run; not binding evidence; E-G2 not re-run",
               "design": {"configuration": CONFIG_VERSION, "trials_per_cell": trials, "registered_trials": TRIALS,
                          "noise_reference_samples": N_REF, "target_frequency": str(FA),
                          "nominal_miss_rate": NOMINAL_MISS, "judged_tests": JUDGED_TESTS, "per_test_alpha": ALPHA_C,
                          "k_max_examples": kmax_table},
               "seed": {"label": SEED_LABEL, "root": SEED_ROOT, "pilot_label": PILOT_LABEL, "pilot_root": PILOT_ROOT,
                        "streams": "SeedSequence(root, spawn_key=(24, cell index))",
                        "checked_against_integers_in": list(SEED_FILES) + [d + "/**" for d in SEED_DIRS],
                        "integers_scanned": len(_LISTED)},
               "verdict": verdict, "G1": g1_rows, "G2_violations": tot["G2"],
               "G3_violations": {"vs_revision_1": tot["G3_violations_vs_r1"],
                                 "vs_revision_2": tot["G3_violations_vs_r2"]},
               "G4_violations": {"a_rectangular_stated": tot["G4a_rectangular_stated"],
                                 "b_hann_differs_from_revision_2": tot["G4b_hann_differs_from_r2"]},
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
