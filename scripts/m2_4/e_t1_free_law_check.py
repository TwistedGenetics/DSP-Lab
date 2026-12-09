"""L0: the free statistical-law check on the committed E-T1 record (round 13). Post hoc, descriptive, never evidence.

Declared before this file existed: docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md section 10 (commit db82350).
No capture, no root, no random number: it reads two counts per family that the E-T1 result already holds and
compares them with their exact null laws.

    PYTHONPATH=src python scripts/m2_4/e_t1_free_law_check.py

  m3 count          null[f].mutant_m3_alpha_x10_count: the gate at 10 alpha_T, i.e. captures with q < 0.01
                    (0.01/m_f is below every configured per-test detection level of these fixtures, so the
                    detection the gate also requires is implied)
  configured count  null[f].captures_with_a_detection_at_the_configured_level: p < 0.01/m_U (unplanned fit) or
                    p < 0.01/n_P (planned fit) among the tests

E-T1's outcome (PASS as registered) is not re-judged and cannot change.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
E_T1 = REPO / "results" / "m2.4" / "trusted_gate_exploratory" / "result.json"
OUT = REPO / "results" / "research" / "m2_4" / "e_t1_free_law_check.json"
_spec = importlib.util.spec_from_file_location("e_t2_design_check", Path(__file__).with_name("e_t2_design_check.py"))
D = importlib.util.module_from_spec(_spec)
sys.modules.setdefault(_spec.name, D)
_spec.loader.exec_module(D)

POOLED_SIZE, PER_FAMILY_SIZE = 0.001, 0.001 / 6          # declared, section 10
DECLARED_BANDS = {                                         # section 10 table; recomputed and asserted below
    "m3": {"pooled": (85, 157), "family": {f: (6, 39) for f in D.FAMILIES}},
    "configured": {"pooled": (125, 209), "family": {"identity": (6, 39), "integer-delay": (6, 39),
                                                    "single-rate-filter": (6, 39), "noise-only": (18, 65),
                                                    "band-limited": (14, 56), "transition-tone": (14, 56)}},
}


def two_sided_p(pmf, k: int) -> float:
    """Exact two-sided p-value: 2 min(P(K <= k), P(K >= k)), capped at 1."""
    return min(1.0, 2.0 * min(D.cdf(pmf, k), D.sf(pmf, k)))


def bands_and_laws() -> dict:
    rates = {"m3": {f: D.q_rate(f, 0.01) for f in D.FAMILIES},
             "configured": {f: D.configured_rate(f) for f in D.FAMILIES}}
    out = {}
    for kind, rr in rates.items():
        pooled = D.pooled_pmf(rr, 2000)
        fam = {f: D.binom_pmf(2000, v) for f, v in rr.items()}
        out[kind] = {"rates": rr, "pooled_pmf": pooled, "family_pmf": fam,
                     "pooled_band": D.central_band(pooled, POOLED_SIZE),
                     "family_band": {f: D.central_band(p, PER_FAMILY_SIZE) for f, p in fam.items()}}
        assert out[kind]["pooled_band"] == DECLARED_BANDS[kind]["pooled"], (kind, out[kind]["pooled_band"])
        assert out[kind]["family_band"] == DECLARED_BANDS[kind]["family"], (kind, out[kind]["family_band"])
    return out


def evaluate(record: dict, laws: dict) -> dict:
    null = {r["family"]: r for r in record["null"]}
    assert list(null) == list(D.FAMILIES) and all(r["n_trials"] == 2000 for r in null.values())
    key = {"m3": "mutant_m3_alpha_x10_count", "configured": "captures_with_a_detection_at_the_configured_level"}
    res = {}
    for kind, law in laws.items():
        counts = {f: int(null[f][key[kind]]) for f in D.FAMILIES}
        pooled = sum(counts.values())
        lo, hi = law["pooled_band"]
        fam = {}
        for f, k in counts.items():
            flo, fhi = law["family_band"][f]
            fam[f] = {"count": k, "expected": 2000 * law["rates"][f], "band": [flo, fhi],
                      "consistent": flo <= k <= fhi, "two_sided_p": two_sided_p(law["family_pmf"][f], k)}
        res[kind] = {"pooled": {"count": pooled, "expected": 2000 * sum(law["rates"].values()), "band": [lo, hi],
                                "consistent": lo <= pooled <= hi,
                                "two_sided_p": two_sided_p(law["pooled_pmf"], pooled),
                                "ratio_observed_over_expected": pooled / (2000 * sum(law["rates"].values()))},
                     "per_family": fam,
                     "all_consistent": lo <= pooled <= hi and all(v["consistent"] for v in fam.values())}
    # internal consistency of the record: q < 0.01 implies a configured detection; equal for the 31-test families
    res["record_checks"] = {
        "m3_le_configured_every_family": all(null[f][key["m3"]] <= null[f][key["configured"]] for f in D.FAMILIES),
        "m3_eq_configured_31_test_families": all(null[f][key["m3"]] == null[f][key["configured"]]
                                                 for f in ("identity", "integer-delay", "single-rate-filter")),
        "trusted_le_m3_every_family": all(null[f]["count"] <= null[f][key["m3"]] for f in D.FAMILIES)}
    return res


def main() -> int:
    if OUT.exists():
        raise SystemExit("result exists: never overwritten")
    if not D.provenance()["worktree_clean"]:
        raise SystemExit("L0 runs on a clean committed tree only")
    rec = json.loads(E_T1.read_text(encoding="utf-8"))
    laws = bands_and_laws()
    res = evaluate(rec, laws)
    payload = {"check": "L0 (docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md section 10)",
               "status": "post hoc on E-T1 data; descriptive; never evidence; E-T1 outcome unchanged",
               "source": str(E_T1.relative_to(REPO)), "source_commit": rec["commit"],
               "source_sha256_lf": D.hashlib.sha256(E_T1.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
               "declared_sizes": {"pooled": POOLED_SIZE, "per_family": PER_FAMILY_SIZE}, "result": res,
               "provenance": D.provenance()}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=1, default=float) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1, default=float))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
