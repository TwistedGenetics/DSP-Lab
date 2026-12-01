#!/usr/bin/env python3
"""Mutation closure matrix for the ten model-accuracy mutations (review document 13, section 4.4).

Reads the classification-level results (results/m2.2/cycle3/mutation_fixtures.json, unchanged: earlier fixtures that
did not expose a mutation are kept as recorded) and the contract-level results
(results/m2.2/closure/mutation_contract.json), and writes one row per mutation: operation, independent expected
result, correct result, mutant result, observable, test identifier, level and limitations.

  python scripts/m2_2/mutation_closure_matrix.py --out results/m2.2/closure/mutation_closure_matrix.json \
      [--markdown /tmp/matrix.md]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLASSIFICATION = ROOT / "results" / "m2.2" / "cycle3" / "mutation_fixtures.json"
CONTRACT = ROOT / "results" / "m2.2" / "closure" / "mutation_contract.json"
T_OLD = "tests/negative/test_kernel_model_mutation_fixtures.py::test_targeted_counterexample_exposes_the_mutation"
T_NEW = "tests/negative/test_mismatch_contract_mutations.py"

OPERATION = {
    "disable": "measured-mismatch terms set to zero for every arrival",
    "underestimate": "measured-mismatch terms multiplied by 0.1",
    "overestimate": "measured-mismatch terms multiplied by 10",
    "ignore_amplitude": "upper bound u_0 of the amplitude coefficient set to 0 (derivative branch forced)",
    "ignore_delay": "upper bound u_1 of the delay coefficient set to 0 (derivative branch forced)",
    "ignore_W": "arrival model built with K = M (regularisation W ignored)",
    "ignore_M": "arrival model built with K = W (validity mask M ignored)",
    "sidelobes_as_arrivals": "mismatch envelopes restricted to the main lobe (leakage beyond it not bounded)",
    "suppress_genuine": "the arrival's whole kernel envelope treated as model error",
    "promote_ambiguous": "ambiguous arrivals re-labelled as (trusted) secondary arrivals",
}
EXPECTATION = {
    "one_secondary": "exactly one trusted secondary arrival within the tolerance of the true echo delay",
    "detected_last": "a trusted secondary arrival at the weak echo (truth: device definition)",
    "detected": "a trusted secondary arrival within the tolerance of the true echo delay",
    "no_trusted_false": "no trusted secondary arrival away from every true echo (the FIR has none)",
}
COUNTEREXAMPLE = {
    "disable": "dispersive 3 taps #0 5000 Hz sigma 0.0001",
    "underestimate": "dispersive 3 taps #0 5000 Hz sigma 0.0001",
    "overestimate": "dispersive #0 + echo 0.005 60 later 5000 Hz",
    "ignore_W": "beta 0.1, echo at 250",
    "sidelobes_as_arrivals": "dispersive 3 taps #0 5000 Hz sigma 0.0001",
    "suppress_genuine": "2.5 kHz weak echo at 60",
    "promote_ambiguous": "FIR 61 taps, seed 60",
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--markdown", default=None)
    a = ap.parse_args(argv)
    cls = json.loads(CLASSIFICATION.read_text(encoding="utf-8"))
    con = json.loads(CONTRACT.read_text(encoding="utf-8"))
    rows = []
    for m, op in OPERATION.items():
        s = cls["summary"][m]
        hist = {"classification_fixtures": s["fixtures"], "correct_meets": s["correct_meets"],
                "exposing_fixtures": len(s["exposing_fixtures"])}
        if m in COUNTEREXAMPLE:
            r = next(x for x in cls["rows"] if x["mutation"] == m and x["fixture"] == COUNTEREXAMPLE[m])
            rows.append({
                "mutation": m, "operation": op, "fixture": r["fixture"],
                "independent_expected": f"{EXPECTATION[r['expectation']]}: truth {r['truth']} (device definition)",
                "correct_result": "meets the expectation" if r["correct_meets"] else "does not meet",
                "mutant_result": ("violates the expectation; trusted secondary arrivals "
                                  f"{[d for d, t in r['mutant_detections'] if t]}"),
                "observable": "classification and trust of the reported arrivals",
                "test": f"{T_OLD}[{m}]", "level": "classification", "exposed": bool(r["exposes"]),
                "history": hist, "limitations": None})
        elif m in ("ignore_amplitude", "ignore_delay"):
            ex = [x for x in con["amplitude_delay"] if x["variants"][m]["exposed_at_contract_level"]]
            comp = [x for x in con["amplitude_delay"] if not x["variants"][m]["exposed_at_contract_level"]]
            v = ex[0]["variants"][m]
            rows.append({
                "mutation": m, "operation": op, "fixture": ", ".join(x["fixture"] for x in ex),
                "independent_expected": ("theta(t) >= sum_k u_k Env_k(t - d) outside the main lobe, with c_k, se_k, "
                                         "u_k and Env_k derived independently (direct-summation basis, device "
                                         "truth, Taylor moments)"),
                "correct_result": "satisfies the bound within 4 standard errors of the coefficients",
                "mutant_result": (f"theta below the bound, beyond tolerance, by at least "
                                  f"{min(x['variants'][m]['max_excess_over_tolerance_in_z_sigma'] for x in ex):.0f} noise thresholds and "
                                  f"{min(x['variants'][m]['max_relative_shortfall'] for x in ex) * 100:.1f} % of the bound in each exposing fixture, "
                                  f"{abs(v['at_offset_from_arrival'])} samples from the arrival; reported u_{1 if m == 'ignore_delay' else 0} = 0 "
                                  "although detected"),
                "observable": "detection threshold theta(t) and the reported upper bounds of the measured mismatch",
                "test": f"{T_NEW}::test_mutant_violates_documented_bound_materially",
                "level": "contract", "exposed": bool(ex),
                "history": hist,
                "limitations": ("classification unchanged in every fixture (the composite arrival is ambiguous for "
                                "other reasons; the c_2 term dominates the bound); at 2.5 kHz "
                                f"({', '.join(x['fixture'] for x in comp)}) other threshold terms exceed the bound by "
                                f"{-max(x['variants'][m]['max_relative_shortfall'] for x in comp) * 100:.0f} % and the "
                                "mutation is not observable (compensation)")})
        else:  # ignore_M
            kc = con["kernel_contract"]
            ext = [x for x in con["kernel_contract"]
                   if f"{x['mask']} beta {x['beta']:g}" in con["exposing"]["ignore_M (kernel contract)"]]
            e2e = [x for x in con["end_to_end"] if x["exposes"]]
            rows.append({
                "mutation": m, "operation": op,
                "fixture": f"{len(ext)} mask/regularisation cases (contract), {len(e2e)} (end to end)",
                "independent_expected": ("K = M W from the stimulus spectrum, beta and mask; validated reconstruction "
                                         "of a pure delay = irfft(K e^{-jwD}); end to end: one trusted echo at 250 "
                                         "(device definition)"),
                "correct_result": (f"K = M W exactly; reconstruction error <= "
                                   f"{max(x['validated_rel_error'] for x in kc):.1e}; trusted echo in "
                                   f"{sum(x['correct_meets'] for x in con['end_to_end'])}/{len(con['end_to_end'])}"),
                "mutant_result": (f"K != 0 on masked bins; model error {min(x['mutant_model_rel_error'] for x in ext) * 100:.0f}"
                                  f"-{max(x['mutant_model_rel_error'] for x in ext) * 100:.0f} %; trusted echo lost in "
                                  f"{len(e2e)}/{len(con['end_to_end'])}"),
                "observable": "kernel identity, model of the validated reconstruction, classification of the echo",
                "test": f"{T_NEW}::test_ignore_M_violates_kernel_contract, ::test_ignore_M_end_to_end",
                "level": "contract and classification", "exposed": bool(ext and e2e),
                "history": hist,
                "limitations": ("not observable without masked, excited bins (negative controls: all bins active, "
                                "default sweep mask); the earlier notch fixtures masked < 0.1 % of in-band bins")})
    out = {"purpose": __doc__.splitlines()[0], "sources": {"classification": str(CLASSIFICATION.relative_to(ROOT)),
                                                            "classification_commit": cls["commit"],
                                                            "contract": str(CONTRACT.relative_to(ROOT)),
                                                            "contract_commit": con["commit"]},
           "exposed": sum(r["exposed"] for r in rows), "mutations": len(rows), "rows": rows}
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    if a.markdown:
        lines = ["| Mutation | Operation | Independent expected result | Correct | Mutant | Observable | Test | Level | "
                 "Limitations |", "|---|---|---|---|---|---|---|---|---|"]
        for r in rows:
            lines.append("| " + " | ".join(str(r[k] or "—").replace("|", "/") for k in (
                "mutation", "operation", "independent_expected", "correct_result", "mutant_result", "observable",
                "test", "level", "limitations")) + " |")
        Path(a.markdown).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"exposed {out['exposed']}/{out['mutations']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
