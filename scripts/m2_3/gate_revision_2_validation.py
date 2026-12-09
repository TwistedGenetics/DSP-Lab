"""M2.3 line-claim gate revision 2, validation experiment E-G2: revision 1 and revision 2 side by side on synthetic
populations with known truth.

Pre-registration: docs/M2_3_GATE_REVISION_2_VALIDATION.md sections 1 to 7 (commit d5b9069), before this script.
Exploratory research, NOT binding evidence; no reserved root.

Judged (revision 2 only): G1 a stated interval covers the truth (exact binomial test per cell and claim), G2 no
non-detection without a limit or as absent (count 0), G3 never less restrictive than revision 1 (count 0).
Reported, not judged: everything about revision 1, every withhold rate, and the three open design questions
(Q-H hann threshold 2 or 3 bins; Q-N N < 512 conditional or withheld; Q-A anisotropy bound 1e-3 or 1e-2).

Seed root 8617061222415404649; streams SeedSequence(root, spawn_key=(23, cell index)).
Pilot (timing only; nothing simulated is printed or stored): --pilot, throwaway root 2977320995366384904.

Run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python \
     scripts/m2_3/gate_revision_2_validation.py
The script refuses to overwrite an existing result file.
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
import scipy.stats  # noqa: E402

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import lines as L  # noqa: E402
from dsp_lab.errors import MeasurementError  # noqa: E402
from dsp_lab.reference import distributions as D  # noqa: E402
from dsp_lab.runner import line_gate as G  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "research" / "m2_3"
NAME = "gate_revision_2_validation"
SEED_LABEL = "DSP-LAB M2.3 gate revision 2 validation experiment E-G2 (exploratory, OWNER-027; not binding evidence)"
PILOT_LABEL = "DSP-LAB M2.3 gate revision 2 validation E-G2 pilot timing (throwaway; not evidence)"


def _root(label: str) -> int:
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16) % (1 << 63)


SEED_ROOT, PILOT_ROOT = _root(SEED_LABEL), _root(PILOT_LABEL)
SPENT = {2026120101, 2026120199, 2026120201, 2026120260, 2026120301, 2026120310, 2026120330, 2026120390, 2026120408,
         424242, 515151, 616161, 8621589100574668733, 202612039001, 6811335227627918038, 20261201,
         1716288729057577909, 20261202, 2026120401, 2026120402, 2026120403, 0x4D325F35, 8688658170942165211,
         1309319215251134699, 569177142998195345, 3476959494557341653,
         6720007954351585845, 6578885290113052349, 7532007681253041688, 4369278130279365780,
         4946591704028248134, 1058174003571135471, 3236298130695892696, 5357519435059469170,
         6243691988499733736, 2439252599816443446, 5390672648421093896, 7750783221241440966, 7840993215975546327,
         4363811741964249049, 5095159411090736761}                    # the last two: E6-T2 and its pilot
RESERVED = {837007940343446286, 5275324496601373807, 4867512506078119994, 4394108686856909906, 8456843351981038264,
            1237220207295204858, 1371141928125753100, 3639307289535041094, 3908729496994581303, 705931587789708071,
            491674386282860425, 6946862995386537270, 3292170249665418337, 752266532224825752, 2183645625617922479,
            7232007805453073452, 6276149275515170723, 7837581508907984706}
SEED_DOCS = ("docs/MATHEMATICAL_CONTRACTS.md", "docs/M2_4_PREREGISTRATION.md", "docs/M2_5_PREREGISTRATION.md",
             "docs/PARALLEL_PROGRAMME.md")


def listed_roots() -> set[int]:
    out: set[int] = set()
    for rel in SEED_DOCS:
        out.update(int(s) for s in re.findall(r"(?<![\d.])\d{6,19}(?![\d.])", (ROOT / rel).read_text(encoding="utf-8")))
    return out


assert SEED_ROOT == 8617061222415404649 and PILOT_ROOT == 2977320995366384904 and SEED_ROOT != PILOT_ROOT
for _r in (SEED_ROOT, PILOT_ROOT):
    assert _r not in SPENT | RESERVED and _r not in listed_roots(), "root already spent or reserved"

CONFIG_VERSION = "8.0.0"
TRIALS = 500
PILOT_TRIALS = 20
BUDGET_S = 150.0
NOMINAL_MISS = 0.05
N_REF = 2048
FA = F(13713, 102400)
JUDGED_TESTS = 100                       # 50 cells of S, M, U, Z x 2 interval claims (pre-registration section 5)
ALPHA_C = 0.05 / JUDGED_TESTS
# literals of pre-registration rule G2 (typed here, not imported from the gate)
ST_NOT_DETECTED = "not detected at the stated detection limit (not absent)"
ST_NOT_ASSESSED = "not assessed (no statement about presence or absence)"
STATED = ("permitted", "approximate")
RANK = {"permitted": 0, "approximate": 1, "conditional": 2, "withheld": 3, "not_assessed": 3}
HANN_VARIANT_BINS = F(3)
ANISO_VARIANT = 1e-2
LINES_OUT: list[str] = []


def log(msg: str) -> None:
    print(msg, flush=True)
    LINES_OUT.append(msg)


# ------------------------------------------------------------------------------------------------ cells
def cells() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for n in (256, 1024, 4096):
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
    assert len(out) == 54 and sum(c["population"] != "E" for c in out) == 50
    for i, c in enumerate(out):
        c["index"] = i
        c["judged_G1"] = c["population"] in ("S", "M", "U")
    return out


def design(cell: dict[str, Any]) -> dict[str, Any]:
    """Model frequencies, true components and the true covariance block of the target (sigma = 1); no random number."""
    n, w, pop = cell["n"], cell["weighting"], cell["population"]
    model = [FA]
    f_true_nb = None
    if pop in ("M", "U", "E"):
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
        if pop in ("U", "E"):                                 # deterministic bias of the target, largest over phase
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


def g3_violations(c1: dict[str, Any], c2: dict[str, Any]) -> int:
    bad = 0
    pairs = [(c1["presence"]["status"], c2["presence"]["status"]),
             (c1["amplitude_interval"]["status"], c2["amplitude_interval"]["status"]),
             (c1["non_detection"]["status"], c2["non_detection"]["status"])]
    if c2["phase_interval"]["status"] != "not_applicable":
        pairs.append((c1["amplitude_interval"]["status"], c2["phase_interval"]["status"]))
    for a, b in pairs:
        if (a == "not_applicable") != (b == "not_applicable"):
            bad += 1
        elif a != "not_applicable" and RANK[b] < RANK[a]:
            bad += 1
    return bad


def variant_statuses(cell: dict[str, Any], c2: dict[str, Any]) -> dict[str, dict[str, str]]:
    """Statuses of the target's claims under each one-constant variant, derived from the revision-2 record."""
    base = {k: c2[k]["status"] for k in ("presence", "amplitude_interval", "phase_interval", "non_detection")}
    hann3 = dict(base)
    if (cell["weighting"] == "hann" and cell["population"] in ("M", "E")
            and (F(cell["d_bins"]) + (F(cell.get("model_frequency_error_bins", 0)))) < HANN_VARIANT_BINS):
        hann3 = {k: (v if v == "not_applicable" else "withheld") for k, v in base.items()}
    aniso = dict(base)
    an = c2["phase_interval"].get("anisotropy")
    if ("PHASE_COVERAGE_NOT_SHOWN" in c2["conditions"] and "PHASE_LOW_SNR" not in c2["conditions"]
            and an is not None and an <= ANISO_VARIANT):
        aniso["phase_interval"] = max(base["amplitude_interval"], "approximate", key=RANK.get)
    short = dict(base)
    if "NEIGHBOUR_CHECK_NOT_ASSESSED" in c2["conditions"]:
        short = {k: ("withheld" if v == "conditional" else v) for k, v in base.items()}
    return {"hann3": hann3, "aniso1e-2": aniso, "short_withheld": short}


def check_variants(cell: dict[str, Any], m: Any, ref: np.ndarray, derived: dict[str, dict[str, str]]) -> None:
    """The derivation against the gate itself with one constant changed (restored afterwards). Aborts on mismatch."""
    keys = ("presence", "amplitude_interval", "phase_interval", "non_detection")
    old = G.MAIN_LOBE_HALF_WIDTH_BINS["hann"]
    try:
        G.MAIN_LOBE_HALF_WIDTH_BINS["hann"] = HANN_VARIANT_BINS
        got = G.evaluate(m, noise=ref, revision=2)["claims"][0]
    finally:
        G.MAIN_LOBE_HALF_WIDTH_BINS["hann"] = old
    assert {k: got[k]["status"] for k in keys} == derived["hann3"], (cell, "hann3")
    old_a = G.PHASE_MAX_ANISOTROPY
    try:
        G.PHASE_MAX_ANISOTROPY = ANISO_VARIANT
        got = G.evaluate(m, noise=ref, revision=2)["claims"][0]
    finally:
        G.PHASE_MAX_ANISOTROPY = old_a
    assert {k: got[k]["status"] for k in keys} == derived["aniso1e-2"], (cell, "aniso")
    assert G.MAIN_LOBE_HALF_WIDTH_BINS["hann"] == F(2) and G.PHASE_MAX_ANISOTROPY == 1e-3


def run_cell(root: int, cell: dict[str, Any], trials: int, *, record: bool) -> dict[str, Any]:
    ds = design(cell)
    n, w, pop = cell["n"], cell["weighting"], cell["population"]
    g = np.random.default_rng(np.random.SeedSequence(root, spawn_key=(23, cell["index"])))
    t = ds["t"]
    A = ds["amplitude"]
    c: Counter[str] = Counter()
    conds: dict[str, Counter[str]] = {"r1": Counter(), "r2": Counter()}
    nd_status: dict[str, Counter[str]] = {"r1": Counter(), "r2": Counter()}
    limits: list[float] = []
    aniso_seen: list[float] = []
    for j in range(trials):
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
        if not record:
            continue
        for ln, c1, c2 in zip(m.lines, r1["claims"], r2["claims"]):
            v = g2_violation(ln, c2)
            if v is not None:
                c[f"G2_violation_{v}"] += 1
            c["G3_violations"] += g3_violations(c1, c2)
            if ln["detection"]["detected"] is not True:
                c["non_detected_lines_all"] += 1
        ln, c1, c2 = m.lines[0], r1["claims"][0], r2["claims"][0]
        iv = ln["amplitude_interval"]
        amp_miss = not (iv["low"] <= A <= iv["high"])
        ph_miss = None
        if pop != "Z" and ln["phase_rad"] is not None and ln["u_phase_rad"] is not None:
            hw = float(scipy.stats.t.ppf(0.975, m.noise["dof"])) * ln["u_phase_rad"]
            ph_miss = abs(math.remainder(ln["phase_rad"] - psi, 2.0 * math.pi)) > hw
        var = variant_statuses(cell, c2)
        if j == 0:
            check_variants(cell, m, ref, var)
            if c2["phase_interval"].get("anisotropy") is not None:
                aniso_seen.append(c2["phase_interval"]["anisotropy"])
        det = ln["detection"]["detected"]
        c["detected"] += det is True
        c["records"] += 1
        tags = [("r1", "amplitude", c1["amplitude_interval"]["status"], amp_miss),
                ("r2", "amplitude", c2["amplitude_interval"]["status"], amp_miss),
                ("r2", "phase", c2["phase_interval"]["status"], ph_miss),
                ("hann3", "amplitude", var["hann3"]["amplitude_interval"], amp_miss),
                ("hann3", "phase", var["hann3"]["phase_interval"], ph_miss),
                ("aniso1e-2", "phase", var["aniso1e-2"]["phase_interval"], ph_miss),
                ("short_withheld", "amplitude", var["short_withheld"]["amplitude_interval"], amp_miss),
                ("short_withheld", "phase", var["short_withheld"]["phase_interval"], ph_miss)]
        for rev, claim, st, miss in tags:
            kind = "stated" if st in STATED else st
            c[f"{rev}.{claim}.{kind}"] += 1
            if miss is not None and kind in ("stated", "conditional"):
                c[f"{rev}.{claim}.{kind}.miss"] += bool(miss)
        if c2["amplitude_interval"]["status"] in STATED:
            q = "model_incomplete" if "model incomplete" in c2["qualifiers"] else "no_model_qualifier"
            c[f"r2.amplitude.stated.{q}"] += 1
            c[f"r2.amplitude.stated.{q}.miss"] += bool(amp_miss)
        # phase claims that only the anisotropy bound separates (Q-A)
        if var["aniso1e-2"]["phase_interval"] in STATED and c2["phase_interval"]["status"] not in STATED:
            c["QA.extra_phase_claims"] += 1
            c["QA.extra_phase_claims.miss"] += bool(ph_miss)
        for rev, cl in (("r1", c1), ("r2", c2)):
            c[f"{rev}.presence.{cl['presence']['status']}"] += 1
            nd_status[rev][cl["non_detection"]["status"]] += 1
            for code in cl["conditions"]:
                conds[rev][code] += 1
        lim = c2["non_detection"].get("detection_limit_amplitude")
        if lim is not None:
            limits.append(float(lim))
    out = {**{k: v for k, v in cell.items()}, "amplitude": A, "target_sd": ds["sd"],
           "design_anisotropy": ds["design_anisotropy"], "bias_sd_worst_phase": ds["bias_sd"],
           "gate_anisotropy_first_record": aniso_seen[0] if aniso_seen else None,
           "counts": dict(sorted(c.items())), "conditions": {k: dict(sorted(v.items())) for k, v in conds.items()},
           "non_detection_status": {k: dict(sorted(v.items())) for k, v in nd_status.items()},
           "mean_detection_limit": float(np.mean(limits)) if limits else None,
           "mean_detection_limit_over_sd": float(np.mean(limits)) / ds["sd"] if limits else None}
    return out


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
    with config.use(config.load(CONFIG_VERSION)):
        if "--pilot" in sys.argv[1:]:
            t0 = time.perf_counter()
            for cell in cs:
                run_cell(PILOT_ROOT, cell, PILOT_TRIALS, record=True)     # result discarded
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
        log(f"E-G2 gate revision 2 validation; seed root {SEED_ROOT}; T = {trials} per cell; 54 cells; "
            f"per-test level 1 - 0.05/{JUDGED_TESTS}; k_max(n) for n = 50, 100, 200, 500: {kmax_table}")
        rows = [run_cell(SEED_ROOT, cell, trials, record=True) for cell in cs]
    g1_rows = []
    g2 = g3 = 0
    for r in rows:
        cn = r["counts"]
        g2 += sum(v for k, v in cn.items() if k.startswith("G2_violation_"))
        g3 += cn.get("G3_violations", 0)
        tag = (f"{r['population']}{r['index']:02d} N={r['n']:4d} {r['weighting'][:4]} rho={r['rho']:g}"
               + (f" d={r['d_bins']}" if "d_bins" in r else "")
               + (f" L={r['neighbour_db']:g}dB" if "neighbour_db" in r else "")
               + (f" bias={r['bias_sd_worst_phase']:.2f}sd" if r["bias_sd_worst_phase"] is not None else ""))
        parts = []
        for claim in ("amplitude", "phase"):
            n, k = cn.get(f"r2.{claim}.stated", 0), cn.get(f"r2.{claim}.stated.miss", 0)
            row = {"cell": r["index"], "population": r["population"], "claim": claim, "stated": n, "missed": k,
                   "judged": bool(r["judged_G1"] and n >= 1)}
            if n >= 1:
                row["cp_lower"] = D.clopper_pearson(k, n, 1.0 - ALPHA_C, "lower")[0]
                row["k_max"] = k_max(n)
                row["within_tolerance"] = row["cp_lower"] <= NOMINAL_MISS
                assert row["within_tolerance"] == (k <= row["k_max"])
            if r["judged_G1"]:
                g1_rows.append(row)
            verdict = "" if not row["judged"] else (" ok" if row["within_tolerance"] else " FAIL")
            parts.append(f"r2 {claim[:3]} {rate(k, n)}{verdict}")
        n1, k1 = cn.get("r1.amplitude.stated", 0), cn.get("r1.amplitude.stated.miss", 0)
        log(f"  {tag}: r1 amp {rate(k1, n1)} | " + " | ".join(parts)
            + f" | withheld amp r1 {cn.get('r1.amplitude.withheld', 0)} r2 {cn.get('r2.amplitude.withheld', 0)}"
              f" phase r2 {cn.get('r2.phase.withheld', 0)} | cond amp r2 {cn.get('r2.amplitude.conditional', 0)}"
              f" (miss {cn.get('r2.amplitude.conditional.miss', 0)}) | detected {cn.get('detected', 0)}"
              f" | nd r2 {r['non_detection_status']['r2']}")
    failed = [x for x in g1_rows if x["judged"] and not x["within_tolerance"]]
    verdict = {"G1": not failed, "G2": g2 == 0, "G3": g3 == 0}
    verdict["PASS"] = all(verdict.values())
    log(f"G1: {sum(x['judged'] for x in g1_rows)} judged (cell, claim) pairs, {len(failed)} outside the tolerance: "
        f"{[(x['cell'], x['claim'], x['missed'], x['stated']) for x in failed]}")
    log(f"G2 violations {g2}; G3 violations {g3}; non-detected lines examined "
        f"{sum(r['counts'].get('non_detected_lines_all', 0) for r in rows)}")
    log(f"verdicts {verdict}")
    payload = {"purpose": " ".join(__doc__.splitlines()[:2]),
               "status": "exploratory research; pre-registered in docs/M2_3_GATE_REVISION_2_VALIDATION.md "
                         "(commit d5b9069); single run; not binding evidence",
               "design": {"configuration": CONFIG_VERSION, "trials_per_cell": trials, "registered_trials": TRIALS,
                          "noise_reference_samples": N_REF, "target_frequency": str(FA),
                          "nominal_miss_rate": NOMINAL_MISS, "judged_tests": JUDGED_TESTS, "per_test_alpha": ALPHA_C,
                          "k_max_examples": kmax_table,
                          "variants": {"hann3": "main-lobe half-width 3 bins for hann",
                                       "aniso1e-2": "phase anisotropy bound 1e-2",
                                       "short_withheld": "NEIGHBOUR_CHECK_NOT_ASSESSED withholds instead of "
                                                         "conditional"}},
               "seed": {"label": SEED_LABEL, "root": SEED_ROOT, "pilot_label": PILOT_LABEL, "pilot_root": PILOT_ROOT,
                        "streams": "SeedSequence(root, spawn_key=(23, cell index))",
                        "refused_spent": sorted(SPENT), "refused_reserved": sorted(RESERVED),
                        "refused_listed_in": list(SEED_DOCS)},
               "verdict": verdict, "G1": g1_rows, "G2_violations": g2, "G3_violations": g3, "cells": rows,
               "provenance": provenance(started)}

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
