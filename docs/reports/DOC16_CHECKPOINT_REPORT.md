# Review document 16 checkpoint: consolidated report (§20)

**Branch:** `development/m2-advanced`. **Base:** `1cef54d`, reviewed head `c52e434` plus the contract consolidation. **Date:** 2026-12-02.
**Scope:** review document 16, §19 steps 1–11 (`docs/governance/reviews/2026-12-01_16_M2_2_ACCEPTANCE_TRANSITION_M2_3_IMPLEMENTATION.txt`).
**Not done, by instruction:**
- no configuration promotion; 7.0.0 stays a candidate and 4.0.0 stays the default;
- no merge into `main`, no tag, no product integration;
- M3 not started;
- no unrestricted M2.2 corrective cycle; F-M2.2-C1 is not fixed.

## 1. Commits

| Commit | Content | Kind |
|---|---|---|
| `1cef54d` | Contracts consolidated: decisions on P1–P13, C14–C18, reference-library ownership (C13); independence test extended | contracts |
| `f607e71` | Evidence comparator: F-M2.1-A1 and A2 corrected; secondary-path gate guards | **production tooling** (comparator) |
| `882ad6c` | Measurement-validity gate enforced on every acceptance path | **production** (runner, reporting, CLI) |
| `ca729b9` | M2.3 Stage A: exact folding primitives; shared reference infrastructure | **production** (`analysis/folding.py`) and reference |
| `0b209a3`, merge `a0895de` | M2.6 round 2: `reference/series.py`, efficiency investigation | reference and research |
| `100c5ac`, `8c76d7f`, merge `43b9634` | M2.4 round 2: `reference/kernels.py`, failed-check investigation | reference and research |
| `1aa5c1f`, `7c2fcbc`, `7e190a1`, merge `3a68a07` | M2.5 round 2: `reference/nonlinear.py`, sweep k = 2 investigation | reference and research |
| `0e05617` | M2.2 transition report; contract decisions on round-2 questions; LIM-96/97 corrected, LIM-99/100 | documentation |
| `6c8bd9e` | Windows readiness, round-2 integration record, final comparator sweep, report draft | tooling, documentation |
| `0cdc61c` | Comparator: remaining sweep findings; sweep script | production tooling |
| `499e104` | Protected addendum restored; correction record moved to its own report | documentation |
| `f34f060` | Stage A test made rounding-tolerant (macOS ARM64 finding) | test |
| `3a62e0b` | CI evidence of run 46786927017 (written by CI) | evidence |
| final commit | This report completed; full-run record of `499e104` | documentation, evidence |

**Production code changed in this checkpoint** (everything else is reference, research, tests or documentation):
- `runner/secondary_acceptance.py` (new) and `runner/transfer_cmd.py`;
- `reporting/html.py`, `reporting/report.py` (`overall_label`) and `cli.py` (summary line);
- `analysis/folding.py` (new; a primitive with no `METHOD_ID`);
- `scripts/review/compare_platforms.py` (evidence tooling).

No frozen M2.2 source changed; all nine SHA-256 values were re-verified against `results/m2.2/cycle3/FROZEN.json`. No configuration file changed.

## 2. M2.2 readiness (§19 steps 2–3)

- **Gate enforcement.** Before this checkpoint the gate was not called by any production path. The CLI printed an unqualified absence note, even outside the validated bandwidth. Now:
  - there is one sanctioned entry point;
  - the CLI, JSON and HTML carry the gate record, restrictions and withheld claims;
  - estimates the gate withholds carry no metric value;
  - results without a gate record render UNGATED, and the comparator rejects them (`UNGATED_RESULT`, `GATE_MISMATCH`);
  - an AST scan forbids direct calls to the analysis in production modules.

  On the retained F-M2.2-C1 capture, the raw result shows no echo, so an ungated absence check would PASS. The gated result withholds every claim, and the absence check is ERROR. Tests: LAB-ACC-001…012.
- **Transition report.** `docs/reports/M2_2_ACCEPTANCE_TRANSITION_REPORT.md` records exact hashes, the stored held-out result (14/14 criteria; not rerun), the validated scope and restrictions, and the owner decisions requested.
- **Findings.**
  - **LIM-99:** under schema 2 a measurement-only report carries `overall: PASS`. It is now *displayed* as NOT_EVALUATED; changing the JSON field needs a new schema version (owner decision).
  - **LIM-100:** gate enforcement is architectural, not language-level.

## 3. M2.1 corrections (§19 step 4)

- **F-M2.1-A1 corrected.** Duplicate keys are rejected anywhere, in every evidence file and at every nesting depth, with or without a manifest. The code is `DUPLICATE_KEY`, naming the file and field; the registry case keeps `METHOD_REGISTRY_INVALID`.
- **F-M2.1-A2 corrected.**
  - The evidence shape is validated at load (`MALFORMED_EVIDENCE`, naming the field). Report fields the schema leaves untyped are checked (`INVALID_REPORT`, naming the field).
  - An invalid report stops the comparison.
  - Any exception is `INTERNAL_ERROR` with exit 2. Exit 1 now means only a compatible comparison that disagrees.
- **Demonstration and tests.**
  - The three strict expected failures passed (XPASS) before their markers were removed (`results/m2.1/maintenance/a1_a2_fix_demonstration_xpass.txt`).
  - 50 new comparator cases.
  - Every stored three-platform CI run is still accepted.
- **Type sweep.** A sweep of 1055 field-type replacements found further cases in two passes; all are fixed and have tests. The final pass rejected every one with exit 2, none accepted and none `INTERNAL_ERROR` (`results/m2.1/maintenance/comparator_field_sweep_final.json`).
- **The M2.1 numerical baseline is unchanged.**

## 4. Contracts (§19 step 5)

- **P1–P13** were decided in `1cef54d`:
  - adopted: P1–P4 and P6–P9, P11–P13;
  - partly adopted: P5;
  - needs research: P10.
- **New contracts:** C14 (discontinuities), C15 (multirate time), C16 (kernels and folding), C17 (phase), C18 (estimator covariance).
- **Round 2.** The workstreams raised 23 questions. They are decided, or marked [open], in "Round-2 decisions of the integration authority". Examples:
  - C18 now carries the derived constant R_Hann = 2.3427919, re-verified by quadrature;
  - the C16 hold row is corrected;
  - shared convergence records and `ReferenceNotConverged`;
  - the per-line comparison floor;
  - the folding interface.
- **Open items:**
  - whether a stated libm-accuracy model qualifies as "certified";
  - where the sandwich/CRB reference lives;
  - the effective-degrees-of-freedom rule;
  - the non-coherent window choice.

## 5. M2.3 progress (§19 step 7)

- **Stage A (folding primitives): implemented.** `analysis/folding.py` (production) covers:
  - exact rational fold with ties up, signed residual and direction as sign(r);
  - exact DC and Nyquist;
  - signed complex fold;
  - planned components with origin labels;
  - coherent summation with conjugation;
  - real edge lines;
  - collision records with bounds and non-separability;
  - harmonic collision structure.

  References:
  - `reference/folding.py`: zone reflection, and a brute-force sampled DFT with exact phase reduction;
  - `reference/phase.py` and `reference/convergence.py`.

  Tests (30) include five mutants and the plan's 1995-case collision rule.
- **Stages B–F:** not started. These are component measurement (`analysis/lines.py`), aliasing identification, oscillator references, nonlinear and modulation fixtures, and acceptance.
- **Configuration.** No candidate configuration yet: Stage A has no settings, and 8.0.0 will be introduced with Stage B. The default is unchanged, and the method registry is unchanged (the primitive has no `METHOD_ID`).

## 6. M2.4–M2.6 progress (§19 step 8; research, not production)

| Workstream | Reference module (owner) | Tests | Investigation result |
|---|---|---|---|
| M2.4 | `reference/kernels.py` | 381 (28 mutants) | ZL-3, FD-4a, FD-5: all three pre-declared checks were mis-specified. FD-4a and FD-5 also expose real float64 conditioning limits (Taylor system κ ~10¹⁴ at N = 6; monomial Farrow 1143× worse than centred). Originals kept |
| M2.5 | `reference/nonlinear.py` | 102 (18 mutants) | Sweep k = 2: mechanism (truncated-stimulus deconvolution of higher orders) supported by interventions, but **not formally established**. Pre-set criterion C2 failed (1.25e-6 vs 1e-6) on a cell outside the mechanism; reported, not relaxed |
| M2.6 | `reference/series.py` | 57 (5 mutants) | Hann var/CRB is the constant 2.3427919. Sandwich coverage is nominal in 6 families. New finding: the M1 default call on harmonic signals gives valid but uninformative intervals |

- Each workstream submitted a production module boundary and an acceptance specification. None is authorised.
- M2.6 investigated the estimator-efficiency findings without changing the M1 estimator (§11).
- The integration authority re-ran every test file and research script: numeric results are identical except provenance and timing (`docs/PARALLEL_PROGRAMME.md`, round 2).

## 7. Test results

| Run | Result |
|---|---|
| Full regression, working tree before the commits (2 CPUs, under load) | **1094 passed, 1 expected failure** (F-M2.2-C1), 7 min 2 s (`results/m2.3/checkpoint/full_test_run_doc16_wt.txt`) |
| Comparator and gate suites after the follow-up fixes | 144 passed |
| Reference library at integration | series 57, kernels 381, nonlinear 102, folding 30, independence 3: all passed |
| Full regression on committed head `499e104` (clean tree) | **1645 passed, 1 expected failure**, 7 min 0 s (`results/m2.3/checkpoint/full_test_run_499e104.txt`) |
| CI, binding: run 46786927017 on `f34f060` | **1645 passed, 1 expected failure on each of linux-x64 (5 min 21 s), macos-arm64 (7 min 12 s) and windows-x64 (9 min 31 s)**; validate-lab 146/146; cross-platform comparison compatible |

## 8. Failures and open defects

- **F-M2.2-C1** (narrow-band self-masking): open, scope-restricted, strict expected failure retained. The fix is deferred by doc 16.
- **M2.5 criterion C2** failed in the sweep investigation (research; cause of that cell not established).
- **M2.6 short-record bias** of z = −2.54 is not significant after multiplicity correction and is not claimed as a defect.
- **Comparator type sweep, final pass:** 1055 of 1055 rejected with exit 2; 0 accepted; 0 `INTERNAL_ERROR`.
- **Protected evidence modified, then restored.**
  - Commit `6c8bd9e` appended the A1/A2 correction record to `docs/reports/M2_1_MAINTENANCE_ADDENDUM.md`. That file is evidence protected by the proposed M2.2 baseline manifest.
  - LAB-BL22-003 failed on the full run of the committed head (1644 passed, 1 failed, 1 expected failure). The pre-commit run had passed because the test reads committed content, and HEAD was then still `1cef54d`. CI run 46782532954 on `6c8bd9e` ran the same test.
  - Correction: the addendum is restored byte for byte, and the correction record moves to `docs/reports/M2_1_COMPARATOR_CORRECTION.md`.
  - Lesson recorded: full regression runs are made on the committed head, not only on the working tree.
- **Platform rounding in a Stage A test (macOS ARM64, CI run 46782532954).**
  - `test_exact_cancellation_and_bounds` asserted the magnitude bound exactly equal to 2.0. On macOS ARM64, |e^{0.3j}| rounds to 1 − 2⁻⁵³, giving 1.9999999999999998. The code is correct; the test assumed one platform's `hypot` rounding (the LIM-98 class).
  - The assertion now compares within 4 ε. The exact cancellation itself (sum exactly 0) and every rational fold assertion stay exact, because they are platform-independent.
  - The other Stage A assertions were reviewed for the same assumption.
- **No failure was suppressed and no tolerance widened.** The bound comparison above is not a widened measurement tolerance: it corrects a test that demanded bit equality of a platform-dependent rounding.

## 9. Cross-platform results

| CI run | Head | Result |
|---|---|---|
| 46782532954 (push) | `6c8bd9e` | failure. LAB-BL22-003 failed on all three platforms (protected addendum modified, §8). On macOS ARM64 the Stage A bound test also failed (rounding, §8). validate-lab 146/146 everywhere; comparison compatible (1291 checks, 888 bitwise identical, verdicts identical) |
| 46784652626 (manual dispatch with evidence) | `257cd70` (addendum restored) | failure on macOS ARM64 only (the Stage A rounding test); linux-x64 and windows-x64 passed; comparison compatible |
| **46786927017** (push) | **`f34f060`** | **success on all three platforms: 1645 passed, 1 expected failure (F-M2.2-C1) each; validate-lab 146/146 under the default 4.0.0; comparison compatible, with 1291 checks compared, 890 bitwise identical and 401 differing within platform tolerance, case verdicts identical, 0 check-level verdict mismatches.** Evidence `ci-evidence/run-46786927017-f34f060…` (commit `3a62e0b`) |

The two failed runs are kept as evidence in `ci-evidence/`. Neither failure was suppressed: each was diagnosed and corrected as recorded in §8.

## 10. Performance

- Full suite: 7 min 2 s on the 2-CPU container under load (about 6.5 min quiet, earlier record).
- Reference-library tests: under 3 s each, single-threaded.
- **Benchmark in the container** (routine archive, 387 captures, `spawn`):
  - 1 worker: 53.6 s;
  - 2 workers: 29.9 s (speed-up 1.79);
  - peak memory about 0.4 GB per worker;
  - outcomes identical.

  Indicative for this container only (`results/benchmarks/development-container-2cpu-doc16.json`).

## 11. Local (Windows i9) readiness (§19 step 10)

- `docs/governance/LOCAL_COMPUTE_ENVIRONMENT.md` gains a readiness checklist covering:
  - Python 3.13.17 and lock-file hashes;
  - a clean checkout and source commit;
  - configuration hashes;
  - initial validation (146/146);
  - thread and worker settings;
  - memory, storage (about 670 MB per frozen archive) and evidence locations;
  - reproduction rules;
  - no runner.
- `scripts/review/benchmark_scaling.py`:
  - defaults to 1, 2, 4, 6 and 8 workers;
  - refuses oversubscription;
  - uses the `spawn` start method (the Windows process model);
  - runs a separate child file (`benchmark_child.py`), so that spawned workers can import the task. The previous `python -c` child could not have worked under spawn, so it would have failed on Windows;
  - records peak memory per process, an upper estimate of total peak memory, and the archive size;
  - exits 1 if outcomes differ between worker counts.
- The i9 itself is **not measured**: the numbers must come from running the script there. No self-hosted runner is connected.

## 12. Limitations

- LIM-99 and LIM-100 are new.
- LIM-95 (F-M2.2-C1) stays open.
- LIM-96 and LIM-97 are corrected.
- Research results in §6 are workstream findings re-run by the integration authority. They are not independently reviewed.
- Container timings are indicative only.

## 13. Decisions requested from the owner

1. Bounded final acceptance of M2.2 with the scope in the transition report §4; promotion of 7.0.0 (not requested here).
2. Approval or regeneration of the proposed M2.2 baseline. A regeneration would include this checkpoint's gate enforcement.
3. LIM-99: introduce schema `dsp-lab.report/3` with `overall: NOT_EVALUATED`?
4. Contract [open] items (§4).
5. Authorisation of M2.3 Stage B with candidate configuration 8.0.0, and of the production module boundaries proposed for M2.4–M2.6.
6. Pre-registration of the M2.4 (AC-RS-1…14) and M2.5 (A1–A10) acceptance criteria.
