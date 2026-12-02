# M2.5 A1–A10 pre-registration package: review index (checkpoint 18)

**Status: submitted for independent review. Not adopted, not frozen, nothing evaluated.** Authority: independent
engineering checkpoint 18, §5. This file is an index only: it lists, for every criterion, where each required item
is stated and where its number is computed. The criteria themselves are in `docs/M2_5_PREREGISTRATION.md`
(Revision 1 = §1–§10, checkpoint 17; Revision 2 = "Revision 2 (checkpoint 18)", sections R2-1 … R2-8). The owner's
approval is needed for α, n, the detection SNRs and the roots (contract round-3 decisions, "Pre-registrations").

## Files (branch `research/m2.5-round4`)

| File | Role | SHA-256 (first 16) |
|---|---|---|
| `docs/M2_5_PREREGISTRATION.md` | the criteria (Revisions 1 and 2) | `342c746705f47edc` |
| `scripts/research/m2_5/round3_preregistration_numbers.py` | Revision 1 numbers (unchanged) | `67b902b540ace1f7` |
| `results/research/m2_5/round3_preregistration_numbers.json` | Revision 1 numbers (unchanged) | `2d49458dfa9c28ff` |
| `scripts/research/m2_5/round4_preregistration_package.py` | Revision 2 numbers (commit `13f5176`) | `d570ab14286cf4bf` |
| `results/research/m2_5/round4_preregistration_package.json` | Revision 2 numbers (clean-tree run; commit `0595322`) | `378e2427a1102c63` |
| `docs/M2_5_PRODUCTION_INTERFACE_SPEC.md` | interfaces of the modules the criteria evaluate | (this round) |

Reproduction (deterministic, about 7 s):
`OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_5/round4_preregistration_package.py`.

JSON keys used below: `SD` = `statistical_design`; `DM` = `deterministic_mutation_margins`; `DG` =
`deterministic_grid`; `SM` = `statistical_mutants`; `RI` = `reference_independence`; `RL` =
`reference_limited_under_P13`.

## Items per criterion

Columns: (1) sample size; (2) power; (3) tolerance and derivation; (4) reference independence; (5) mutation
coverage; (6) characteristic-versus-defect separation (Heritage); (7) reserved seed roots. "R2-3 Ax" is the
criterion's block in Revision 2; "§6 Ax" is its Revision 1 block.

| Crit. | (1) | (2) | (3) | (4) | (5) | (6) | (7) | Completeness |
|---|---|---|---|---|---|---|---|---|
| A1 | R2-3 A1; `DG` (146 captures, 2740 lines) | deterministic; margins `DM` | §6 A1 item 3; R2-3 A1; R2-2(b), (n); `RL` | R2-3 A1; `RI` | `DM` M-A1a…f; R2-2(a) | R2-5 (class I) | none (R2-4) | complete; R2-2(n) needs CQ-R4-2 |
| A1(D) | R2-3 A1 (4 captures) | deterministic | R2-2(f); `defect_D_NL_05` | as A1 | the defect is the test (margin 1.0e8) | R2-5 (class D) | none | complete |
| A2 | R2-3 A2 (138 captures) | deterministic | §6 A2 item 3; R2-3 A2 | R2-3 A2; `RI` | `DM` M-A2a, M-A2b; M-A2c structural; R2-2(l) | R2-5 (class I) | none | complete |
| A3 | §6 A3 item 5; R2-2(e) | `SD` "A3a coverage", "A3b bias t-test", "A3c null validity" | §6 A3 item 3; R2-2(d), (e) | R2-3 A3 | `SM` "A3_by_family_snr" (M-A3a, b, c) | R2-5 (class I; null families class C) | §5 A3; R2-4 | complete |
| A4 | §6 A4 item 5; R2-3 A4 | `SD` "A4b coverage", "A4c detection" (both shift directions) | §6 A4 item 3; R2-2(c), (k) | R2-3 A4; `RI` | `imd` (M-A4b, c, d, e); `SM` "M-A4f_via_A4c"; R2-2(g) | R2-5 (class I) | §5 A4; R2-4 | complete |
| A5 | §6 A5 item 5; R2-3 A5 | `SD` "A5b coverage" | §6 A5 item 3; `a5_truncation` | R2-3 A5; `RI` | `a5_truncation` (M-A5c); M-A5b via M-A1c; M-A5a, d structural | R2-5 (class I) | §5 A5; R2-4 | complete |
| A6 | §6 A6 item 5 | `SD` "A6a coverage", "A6b exposure" | §6 A6 item 3; R2-2(j) (SE ≤ 0.0078) | R2-3 A6 | R2-2(h); M-A6a, M-A6b **[open]** (need the estimator) | R2-5 ((a) class I incl. H-NL-02; (b) class D) | §5 A6; R2-4 | complete except mutation exposure probabilities (open, stated) |
| A7 | §6 A7 item 5; R2-3 A7 | deterministic | §6 A7 item 3 | R2-3 A7; `RI` | `a7` (M-A7a, c); M-A7b structural | R2-5 (class I and D) | none | complete |
| A8 | §6 A8 item 5 | `SD` "A8 false positives" (incl. all-families pass) | §6 A8 item 3; R2-2(i) | R2-3 A8 | `SM` M-A8a, M-A8b; M-A8c, d **[open]** | R2-5 (class C) | §5 A8; R2-4 | complete except M-A8c/d exposure (open, stated) |
| A9 | §6 A9; R2-3 A9 | from each criterion | R2-3 A9 | isolated `sys.path` (§6 A9 item 4) | the suite itself | R2-5 (mutants) | §5 A9; R2-4 | complete; open mutants measured in development runs |
| A10 | §6 A10 | deterministic (equality) | §6 A10 item 3 | R2-3 A10 (consistency, not accuracy) | M-A10a structural | R2-3 A10 | none | complete |

## Corrections a reviewer should check first (Revision 2, R2-2)

1. (a) The round-3 plans fold no order ≤ K; plan P3 = (2¹⁴, 1001) is added so that M-A1e/M-A1f are exposable.
2. (c) The 19 + 20 kHz layout at 192 kHz collides at order 5 ((3, 2) onto (5, 0) at 95 kHz).
3. (d) The A3(b) threshold 3.2 is kept, but it is not the Bonferroni quantile (2.995) as round 3 stated.
4. (e) A3(c) is replaced by a testable null-validity rate.
5. (n) Under the adopted P13 rule, every clip and quantiser line is `reference_limited` against its closed form;
   the proposal makes the direct-sum sampled DFT of `reference/folding.py` the binding A1 reference for kink and jump
   fixtures (CQ-R4-2).

## Seeds

Twelve roots reserved (Revision 1 §5), re-derived and re-checked against the checkpoint-18 spent list and the five
M2.4 reserved calibration roots (`roots` in the JSON: all equal, distinct, no collision). No root was derived,
reserved or spent in round 4.
