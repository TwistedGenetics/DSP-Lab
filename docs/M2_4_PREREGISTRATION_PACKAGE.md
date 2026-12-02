# M2.4 AC-RS-1 … AC-RS-14 pre-registration package: review index (checkpoint 18 §4)

Status: **submitted for independent mathematical review; nothing evaluated.** No calibration or held-out data exist; no root has been used. Owner approval is required for criteria, α, n, SNRs and roots.

**Sources.** P = `docs/M2_4_PREREGISTRATION.md` (§ = round-3 text, R2-x = revision 2); J = `results/research/m2_4/round4_preregistration_package.json` (section S1–S7; script `scripts/research/m2_4/round4_preregistration_package.py`, clean tree `aed465a`, result `bf47598`, 9/9 claims); J3c = `round3_conditioning.json`; J3p = `round3_preregistration_power.json`; I = `docs/M2_4_PRODUCTION_INTERFACE.md`; tests in `tests/analytic/`.

| Criterion | Sample size | Power / MDE | Tolerance + derivation | Conditioning bounds | Reference independence | Mutation coverage | Seeds |
|---|---|---|---|---|---|---|---|
| AC-RS-1 references, 3 platforms | 612 items (R2-C1) | deterministic, exhaustive (R2-C1) | own a-priori bounds (§AC-RS-1, R3.1) | J3c, J S3 | R2-C1; `test_reference_independence.py`; J S6 | 31-entry map, 0 missing (J S5); R2-C1 | none (R2-C1) |
| AC-RS-2 component map | every bin of LAB-RS-001…014 (R2-C2) | MDE ≤ 1.09 × 10⁻⁹ at intended lines (J S2, PK-MDE) | ε_rel = 10⁻⁹, ε_abs = ε_ref + ε_meas, statuses (R2-1) | `fir_response` ≤ 9 × 10⁵ taps; `reference_limited` table (R2-1, J S2) | R2-C2; I §2.2, §2.5 | R2-C2; J S5 | none |
| AC-RS-3 prototype recovery | every tap (R2-C3) | MDE one ulp (R2-C3) | bitwise, coverage = 1 (§AC-RS-3) | exact integers | R2-C3; I §2.3 | R2-C3; J S5 | none |
| AC-RS-4 band figures | every declared band (R2-C4) | MDE 0.01 dB gap (R2-C4) | gap ≤ 0.01 dB, enclosure (§AC-RS-4) | certificate record (R3.5) | R2-C4; I §2.4 | R2-C4; J S5 | none |
| AC-RS-5 FD, latency, round trips | 119 + 150 grid points × 33 ν, Farrow N = 3, 5, 3409 round trips (R2-C5) | MDE = device + reference bound (J S3) | a-priori bounds; exact latency (§AC-RS-5) | **certified on full ranges, 0 raises** (J S3, PK-COND) | R2-C5; I §2.6 | R2-C5; J S5 | none |
| AC-RS-6 defective converters | 11 (R2-C6) | by construction (R2-C6) | 11/11 + check disabled (§AC-RS-6) | N07 exact criterion (R2-3) | R2-C6; I §3.2 | N03 written, N07 tested; 9 production-time (R2-C6) | none (Weyl) |
| AC-RS-7 false reports | 2000 × 6 families (R2-4) | 0.916 at 0.3 %; FWER ≤ 0.029 (J S1, PK-FP) | count ≤ 9, CP at α/6 (R2-4; J3p) | band-limited control below ε_abs (R2-C7) | truth by construction (R2-C7) | production-time (R2-C7) | 837007940343446286 (R2-5) |
| AC-RS-8 coverage, detection | 2000 × 3 families; 2000 × 4 SNRs (R2-4) | 0.883 at 0.93 (PK-COV); ≥ 0.883 vs Pd − 0.05 (PK-DET) | [1874, 1924]; 99.9 % band at **Pd(ν), noncentral F** (R2-4) | exact or certified truths (R2-C8) | R2-C8 | production-time; χ² band exposed (R2-4, R2-C8) | 5275324496601373807, 4394108686856909906, 8456843351981038264, 4867512506078119994 (R2-5) |
| AC-RS-9 collisions | every planned collision (R2-C9) | MDE as AC-RS-2 | 100 % flagged; coherent sum (§AC-RS-9) | as AC-RS-2 | R2-C9 | R2-C9; J S5 | none |
| AC-RS-10 profiles | H04 × P1–P4 (R2-C10) | bitwise identity | identical records (§AC-RS-10) | n/a | identity contract (C9) | production-time (R2-C10) | none |
| AC-RS-11 mutation suite | every listed mutant (R2-C11) | deterministic | 0 unexposed (§AC-RS-11) | n/a | n/a | J S5 + production-time list | none |
| AC-RS-12 no regression | full suite, hashes (R2-C12) | any byte change | unchanged (§AC-RS-12) | n/a | n/a | n/a | none |
| AC-RS-13 records | freeze and run records (R2-C13) | each refusal shown once | complete; ν and Pd(ν) quadrature added (R2-C13) | n/a | n/a | refusals on scratch copy | spent root for the refusal demo |
| AC-RS-14 performance | 1 timing per file (R2-C14) | n/a | < 60 s; measured 0.4–4.3 s (R2-C14) | n/a | n/a | n/a | none |

**Cross-cutting items.**
- Reserved roots and the complete spent list checked: R2-5, J S4 (0 collisions; development root 7837581508907984706 for unit tests only).
- Round-3 decisions answered: ε_abs and `reference_limited` R2-1 (`multirate.per_line_check`, exact); `GUARD_RELATIVE_ACCURACY` R2-2; Thiran criterion exact R2-3.
- Original failed research checks ZL-3, FD-4a, FD-5 preserved: `round2_failed_checks.json` and every earlier result file byte-identical to their committed blobs before and after the round-4 run (J S7, PK-PROV).
- Production interfaces and specified mock-converter fixtures: I; `tests/analytic/m2_4_mock_converters.py` (bitwise-identical to the round-3 templates, `test_m2_4_mock_converter_fixtures.py`).
- Evaluation order: P §3 (unchanged).
- Questions for the integration authority: `docs/M2_4_IMPLEMENTATION_PLAN.md`, "Round 4 (checkpoint 18)", R4.7.
