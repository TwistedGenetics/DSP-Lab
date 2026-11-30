# M2.1 response to owner decisions D7, D8 and engineering decisions E1–E4

| | |
|---|---|
| Responds to | "DSP-Lab — Owner Decisions D7/D8 and Independent Engineering Direction", 2026-11-30 21:38, archived verbatim as `docs/governance/reviews/2026-11-30_5_OWNER_DECISIONS_D7_D8_ENGINEERING_DIRECTION_E1_E4.txt` (SHA-256 `a14d20a2b3997fb411e0f9f356c584275bb83cbceec7f2c6cdfb46e8fe57b301`); and the product owner's authorisation of configuration 4.0.0 (question and answer archived verbatim as `…_6_OWNER_APPROVAL_CONFIGURATION_4_0_0.txt`, `2c2c49499bdce420ef4214b228c9fb12fb3c714d00767e379b47c619c1a27b19`) |
| Previous submission | corrective actions at `6f4ccf3`, report `c29dc33` (both preserved unchanged) |
| Source commit | **`420ac013e2e4daec27f6c6634734af66e41c53d9`** (code, tests, configuration, documentation). Later commits hold CI evidence, results, this report and one read-only evidence script. |
| CI evidence | Run **46525839776**, success on all jobs, committed by the CI bot as `6a544c4` in `ci-evidence/run-46525839776-420ac01…/` |
| Configuration | **4.0.0** (`1ea98024dc38fa6ed616c56aab37a9bcbfde9d111ce602ee92fd20d6afffdb14`), default by owner decision OWNER-023; 1.0.0, 2.0.0, 3.0.0 unchanged |
| Method revisions | `transfer.h-estimate` 2 → **3** (E2 error budget, E3 qualification); `impulse.response` 2, `transfer.linearity-assessment` 2 (unchanged) |
| Status | Stopped at the M2.1 independent acceptance checkpoint (E4). M2.1 is not formally accepted; M2.2 not started; nothing merged into `main`. |

## Results at a glance (CI run 46525839776 at `420ac01`)

| | macOS arm64 | Windows x64 | Linux x64 |
|---|---|---|---|
| pytest | 688 passed, 0 failed (`6f4ccf3`: 661) | 688 passed | 688 passed |
| `validate-lab` | 114/114 PASS (65 M1 + 49 M2.1; `6f4ccf3`: 109) | 114/114 PASS | 114/114 PASS |
| M1 cases under 1.0.0 vs default 4.0.0 | 296 checks, 0 changed, max measured difference 0.0 | same | same |
| M1 cases vs pre-configuration code `614ab90` | 264 checks, 0 changed, max measured difference 0.0 | same | same |
| Exit codes | all 0 | all 0 | all 0 |

Cross-platform comparison: compatible, configuration 4.0.0 identical on all platforms, 844 checks, 492 measured values bitwise identical, **0 verdict mismatches**, largest spread 0.0111 of a tolerance (unchanged M1 case LAB-FFT-004).

**All M1 measurements unchanged:** on one machine, all 296 measured values of the 65 M1 cases are identical between `eec62d4` and `420ac01` under 1.0.0, and identical under 4.0.0 and 1.0.0 (`results/m2.1/engineering-direction/m1_values_same_machine_eec62d4_vs_420ac01.json`).

## 1. Decisions recorded

| Decision | Where recorded | Implementation |
|---|---|---|
| D7 → **OWNER-021**: 3.0.0 approved as the M2 development default; seven settings provisional | `docs/governance/OWNER_DECISIONS.md`; `approvals.json` (3.0.0, hash-matched) | LIM-59's procedural departure closed |
| D8 → **OWNER-022**: bit-identical repeats stay `unverified`; no artificial noise; future provenance requirement | Owner register; `docs/M2_BACKLOG.md` **M2-REQ-008** (all eight provenance items) | §2 |
| Configuration 4.0.0 → **OWNER-023**: default subject to successful validation; thresholds provisional | Owner register; `approvals.json` (4.0.0, hash-matched, with the validation condition) | §5, §6; validation evidence above |
| E1–E4 | `docs/governance/ENGINEERING_APPROVALS.md` row 5 | §3–§5; E4 respected (stop here) |

1.0.0, 2.0.0 and 3.0.0 are unchanged: files, `index.json` entries, hashes (checked by `config verify` on all platforms and by the frozen test record) and approval entries. The corrective-action report and evidence of `c29dc33` are untouched; new evidence is in `results/m2.1/engineering-direction/`.

## 2. D8 — deterministic repeats

The analyzer rule is unchanged: a repeat bit-identical to the primary capture is `unverified`, so it supports no classification. What changed is the fixtures. In `6f4ccf3` I had added noise to the repeat capture only, in LAB-TF-024 and in one CLI test, so that a deterministic re-render would count as a repeat. D8 forbids that, so it is removed:
- **LAB-TF-024** is back to deterministic renders, as at `eec62d4`. Its biquad control is now classified **`insufficient_evidence`** (repeat `unverified`, level test evaluated and not exceeded, sweep test not exceeded) instead of `lti_consistent`. Its title now says so. The tanh checks are unchanged.
- **New LAB-TF-036** keeps the `lti_consistent` path covered without separating renders. It models *physical* captures: every capture (primary, repeat and level alike) carries its own converter noise (RMS 1e-7, −140 dBFS) and has a noise-only reference. Results: repeat deviation 4.4e-5, level deviation 3.8e-4 (limits 0.01), coverage 1.0, classification `lti_consistent`. The same capture submitted twice is `unverified`.
- LAB-TF-N07's genuine-evidence case and the CLI LTI test use the same measurement-chain model, with noise in every capture.

M2-REQ-008 states that verified independent renders may count only as repeatability evidence, never as proof of time invariance or linearity.

## 3. E1 — LAB-TF-011 notch grid

- LAB-TF-011 is unchanged on its documented grid N = 2^16. Its tolerance is unchanged, and its measured values are identical to those at `6f4ccf3` and `eec62d4`.
- **New characterisation fixture LAB-TF-035** measures the same notch on the revision-2 default grid N = 2^17. Nothing is hidden there:

| Grid | Worst IR-ramp error | Where | \|H\| there | Max error on all other conditioned bins | Error at 1004.88 Hz |
|---|---|---|---|---|---|
| N = 2^16 (documented) | 1.10e-7 samples | 999.76 Hz, 0.33 bin below the zero | −52.2 dB | 5.1e-9 | 2.05e-10 |
| N = 2^17 (default) | **1.28e-6 samples** (above the 1e-6 bound) | 1000.12 Hz, 0.33 bin above the zero | −58.2 dB | 5.4e-8 | 2.05e-10 |

The fixture checks three things on the default grid:
- every conditioned bin except the two straddling the zero is within the unchanged 1e-6 bound;
- the largest error falls on one of those two bins;
- the aperiodic result needs no qualification.

The values themselves are recorded as measurements. A per-bin, condition-dependent error estimate is backlog requirement **M2-REQ-009**, for the uncertainty stage.

## 4. E2 — group-delay error components and accuracy requirement

**Separation of errors.** Every group delay now carries an `error_budget` with three parts:
- **implementation**: the computed value minus the exact formula on the same grid. For the phase difference the metadata gives `phase_error_sensitivity_samples_per_rad` = N/(2π), so the grid dependence is visible.
- **discretisation**: (Δω²/6)·φ‴ + O(Δω⁴), not estimated.
- **total measurement error**: not estimated, and no accuracy is claimed.

The derived implementation check `tf_phase_rad / dw` is **retained unchanged** in every LAB-TF case. Discretisation and total error are recorded per case, as before.

**Accuracy requirement for absolute claims.** `analyzer_tolerances.values.gd_absolute_numerical_accuracy_samples` = **1 × 10⁻⁶ samples** (new in 4.0.0).
- *Where it applies:* the 15 checks that claim an absolute group delay of a pure delay (LAB-TF-026 ×12, LAB-TF-027 ×2, LAB-TF-032 ×1), plus three checks in seconds (LAB-TF-031, bound / Fs).
- *What it replaces:* those checks used the derived bound, which ranged from 6.5e-4 to 0.042 samples depending on N. The fixed requirement is between 650 and 42 000 times tighter. Nothing was relaxed.
- *Mathematical justification:*
  - A pure delay has no discretisation error.
  - The FFT phase error per bin is about ε_H ≲ log₂N·ε. The phase-difference error is then at most ε_H·N/(2π), which is 7.4e-10 samples at N = 2^20.
  - The IR ramp of a delay D rounds to about ε·D.
  - The worst measured error is 2.2e-11 samples (LAB-TF-026, aperiodic, N = 2^16).
  - By the linear model the requirement would be reached near N ≈ 2^30. At that point it fails visibly rather than loosening.
- *Not a measurement accuracy:* it is a numerical requirement on exact, noise-free fixtures (LIM-63).
- *Finer grids cannot weaken it:* `test_finer_grid_does_not_loosen_the_absolute_accuracy_requirement` checks LAB-TF-027 on N = 2^16 and on N = 2^18. Both use the same 1e-6 bound; the derived bound would have been 4 times looser on the finer grid.

## 5. E3 — IR-ramp wrap sensitivity as a qualification criterion

**Statistic (derivation in `MEASUREMENT_MATHEMATICS.md`).**
- Circular data cannot place a sample at |t| > N/4: it could belong at t or at t ∓ N.
- Moving those samples by one period leaves H_k unchanged on the DFT grid. It changes the ramp numerator by −N·Σ_{|t|>N/4} sign(t) h(t) e^{−jω_k t}.
- That gives the exact per-bin identity **s_k = N·|Re{Σ_{|t|>N/4} sign(t) h(t) e^{−jω_k t}/H_k}|** (the wrap sensitivity).
- By the triangle inequality it is bounded by the **wrap bound w_k = N·‖h_{|t|>N/4}‖₁/|H_k|**.

**Criterion.** A bin is qualified when **w_k ≤ L**, with L = `measurement_validity.transfer.max_ir_ramp_wrap_sensitivity_samples` = **1 × 10⁻⁶ samples** (new in 4.0.0).
- Unqualified bins carry no group-delay value; their raw values, s_k and w_k are saved as artifacts.
- Possible statuses: `qualified`, `partially_qualified`, `unqualified`, `not_required`.
- The CLI reports metric `group_delay_qualification` and a note.

**Justification of L.**
- The IR ramp is claimed exact up to rounding, and the lab bound for that claim is `gd_ir_ramp_samples` = 1e-6 samples.
- If a bin's value may change by more than that claimed accuracy under an assignment the data cannot decide, it cannot be shown to meet the claim. So it is not presented as a trusted measurement.
- Equivalently, a qualified bin has outer content ‖h_{|t|>N/4}‖₁ ≤ L·|H_k|/N.
- The two keys are separate settings in different categories. They are equal by design.

**Why w_k and not s_k.** s_k can cancel by chance in a single bin; w_k cannot. Evidence:
- On the LAB-TF-039 device, s_k ≤ 1e-6 on all 2049 bins, including the near-null bin 85, whose IR-ramp error is 8.3e-5 samples. w_k rejects that bin alone.
- On a float32-quantised capture, 17 bins had s_k ≤ 1e-6 with errors up to 3.7e-5 samples; w_k qualifies none.

**It is a qualification criterion, not an error bound.** The evidence, from fixtures and `results/m2.1/engineering-direction/qualification_evidence.json`:

| Observation | Value | Meaning |
|---|---|---|
| Arrival at P + 100 (LAB-TF-038) | qualified (w ≤ 7.8e-11); value = folded device's; deviation from the absolute device's group delay **4096 samples** | A whole-period fold is invisible to w_k; only `absolute: false` and an aperiodic capture reveal it |
| Per-bin actual error / s_k | up to 100 (clean P = 4096 peaking), 168 (LAB-TF-039 device), 411 (float32) | s_k is no per-bin error bound |
| LAB-TF-010 device (RBJ low-pass Q 10) | computed error 1.6e-7 on conditioned bins, yet unqualified (w up to 8.9e3) | Conservative: genuine content beyond N/4 raises w_k |
| LAB-TF-037, echo at 1537 | computed values within 1e-6, unqualified | Correctly so: it cannot be told from an echo at 1537 − P |
| Noise inside \|t\| < N/4 | not in w_k; under stationary noise it is about w_k/4 | Only a heuristic link to noise |

**Fixtures required by E3.**

| Requirement | Fixture | Outcome |
|---|---|---|
| High-Q filters | LAB-TF-033 (RBJ peaking Q 30, P 4096); LAB-TF-031 (P = 1001) | unqualified on every bin; raw values kept (actual errors 27.7 and 2.8e-5 samples) |
| Long-decay all-pass | LAB-TF-033 (pole radius 0.999) | unqualified; raw error 1075 samples |
| Circularly aliased responses | LAB-TF-038 (arrival at P + 100; feedback comb D 1000, g 0.8) | fold qualified but labelled modulo P, aperiodic capture shows the arrival; comb unqualified (raw error 3.6e3 samples) |
| Delayed secondary arrivals | LAB-TF-037 (echo at 537: qualified, accurate; echo at 1537: unqualified, no value; aperiodic capture absolute and accurate) | as stated |
| Near-null response bins | LAB-TF-039 (RBJ notch Q 2, zero 0.001 bin from bin 85) | only bin 85 (−86.5 dB) unqualified, and its value does miss the bound (8.3e-5); every qualified bin ≤ 3.8e-10 |
| Clean, fast-decaying responses | LAB-TF-031 (P = 3000, 4095, 4800), LAB-TF-009, LAB-TF-037 (echo 537) | qualified on every bin, errors ≤ 3e-11 |

**Unreliable measurements cannot silently receive a valid classification.**
- In every fixture above, no unqualified bin carries a reported value.
- Mutation tests that present every IR-ramp value as qualified, or that relax L through an unvalidated override, make LAB-TF-028, -031, -032, -033, -037, -038 and -039 fail.
- A CLI test measures a long-decay all-pass periodically with `--group-delay-method ir-ramp`. The metric reads `unqualified`, the reported arrays carry no value, the raw, sensitivity and bound arrays are saved, and a note says it is not an error bound.
- A float32-quantised periodic capture is not qualified on any bin, and its raw values do miss the claim (error up to 8.2e-5 samples).

The criterion can still let through a value that is wrong by a whole-period fold (LIM-62). That value is never labelled absolute.

**Thresholds tested below, at and above** (`tests/negative/test_e2_e3_thresholds.py`).
- *L, synthetic:* values one ulp below, at and one ulp above 1e-6 are qualified, qualified and unqualified.
- *L, measured:* the limit is set to the measured w of bin 85 of the LAB-TF-039 device (1.30e-5). The bin is unqualified one ulp below it, qualified at it and qualified one ulp above it; the raw values never change.
- *L = 0 and negative L:* a zero limit qualifies only exactly insensitive bins; a negative limit is ERROR `BAD_THRESHOLD`.
- *Accuracy requirement, synthetic:* a check at one ulp below, at and above 1e-6 gives PASS, PASS, FAIL.
- *Accuracy requirement, measured:* the requirement is set to LAB-TF-026's largest error. The case gives FAIL one ulp below, PASS at it and PASS one ulp above.

## 6. Configuration 4.0.0

- **File and hash:** `src/dsp_lab/configs/measurement-config-4.0.0.json`, canonical-JSON SHA-256 **`1ea98024dc38fa6ed616c56aab37a9bcbfde9d111ce602ee92fd20d6afffdb14`**.
- **Superset:** 4.0.0 is a strict superset of 3.0.0 (`test_config_4_0_0_is_a_strict_superset_of_3_0_0`). It adds exactly two settings:

| Setting | Exact value | Category |
|---|---|---|
| `measurement_validity.transfer.max_ir_ramp_wrap_sensitivity_samples` | **1e-06** samples | measurement validity (qualification criterion, E3) |
| `analyzer_tolerances.values.gd_absolute_numerical_accuracy_samples` | **1e-06** samples | analyzer tolerance (numerical accuracy requirement for absolute claims, E2) |

- **Status:** both values are provisional engineering values pending formal measurement uncertainty analysis (OWNER-023).
- **Major version:** both keys are required from major 4 (`REQUIRED_FROM_MAJOR[4]`).
- **Default and approval:** `index.json` default is 4.0.0. The `approvals.json` entry is OWNER-023, "subject to successful validation". The validation is the CI run above together with the M1 equivalence evidence.
- **Unchanged:** no existing tolerance, threshold or method default changed.
- **Report output:** report schema `dsp-lab.report/2` is unchanged; new fields are additive. Report limitations gain one E3 statement under 4.0.0.

## 7. Changes to existing tests and fixtures

No tolerance was widened. Every change below either follows D8/E2/E3 or tightens a check.

| Case / test | Change | Reason |
|---|---|---|
| LAB-TF-024 | Deterministic renders restored; biquad control expects `insufficient_evidence` and checks the unverified repeat and the evaluated level test | D8 |
| `tf_checks` (all LAB-TF cases with the IR ramp) | The ramp accuracy check uses every computed value (`raw_samples`); identical numbers and bounds; qualification recorded | E3: the check verifies the computation; qualification is reported separately |
| LAB-TF-026, -027, -031 (seconds), -032 | Absolute-claim checks use the fixed 1e-6-sample requirement instead of the derived bound (0.00065–0.042 samples) | E2 (tighter) |
| LAB-TF-028, -032 | Signed-index checks on computed values, plus a qualification check (D beyond P/4 is unqualified) | E3 |
| LAB-TF-031, -033 | The "wrap sensitivity covers the error" check is removed: it read as an error bound, which E3 rules out. Replaced by: qualification status, no reported value on unqualified bins, raw values kept. The error-to-sensitivity ratio is recorded as an observation | E3 |
| LAB-TF-N07, `test_transfer_cli.py` LTI test | Genuine evidence through the measurement-chain model, with noise in every capture | D8 |
| Configuration tests | Default 4.0.0; 3.0.0 approval recorded; 4.0.0 superset, authorisation and required-key tests | D7, OWNER-023 |

On Linux CI, comparing `6f4ccf3` with `420ac01`:
- **M2.1 cases:** no verdict changed. The only changed checks are those listed above; measured values of retained checks are identical.
- **M1 cases:** differences at the 1e-16 level, the same pattern as between earlier runs. They come from the runner hosts: values are identical on one machine (§ at a glance). Diff: `results/m2.1/engineering-direction/lab_case_diff_6f4ccf3_vs_420ac01_linux.json`.

## 8. New tests

| Group | Tests |
|---|---|
| Lab cases | **LAB-TF-035** (E1), **-036** (D8), **-037**, **-038**, **-039** (E3) |
| `tests/negative/test_e2_e3_thresholds.py` (19 items) | both limits below/at/above (synthetic and measured); zero and negative limits; 7 disabled-qualification mutations; 2 relaxed-limit overrides; CLI unqualified result; s ≤ w and float32 non-qualification; accuracy-requirement margins; finer grid cannot loosen the requirement |
| Configuration | 4.0.0 superset, OWNER-023 record, required keys from major 4; 3.0.0 OWNER-021 record |

pytest: 661 → 688. Lab cases: 109 → 114.

## 9. Files and commits

| Commit | Content |
|---|---|
| **`420ac01`** | All changes for D7, D8, E1–E3 and configuration 4.0.0; review documents 5 and 6 archived (`[evidence]`) |
| `6a544c4` | CI evidence of run 46525839776 (bot commit) |
| (this commit) | This report; evidence files in `results/m2.1/engineering-direction/`; read-only script `scripts/review/m2_1_qualification_evidence.py` |

**Changed in `420ac01`:**
- *Source:* `analysis/transfer.py` (revision 3: `error_budget`, `ir_ramp_wrap_sensitivity`, `ir_ramp_wrap_bound`, `qualify_ir_ramp`, GroupDelay `raw_samples`, `wrap_sensitivity_samples`, `wrap_bound_samples`, `qualification`), `runner/transfer_cmd.py`, `reporting/report.py`, `config.py`, `configs/` (4.0.0, index, approvals), `runner/cases_m2_1.py`, `runner/cases_m2_1_ca.py`.
- *Tests:* see §8.
- *Documents:* `MEASUREMENT_MATHEMATICS.md`, `MEASUREMENT_CONFIGURATION.md`, `LIMITATIONS_REGISTER.md` (LIM-52, -57, -59 updated; LIM-61…63 new), `M2_BACKLOG.md` (M2-REQ-008, -009), `CHANGELOG.md`, `M2_IMPLEMENTATION_PLAN.md` (§8b), `TEST_INVENTORY.md`, `governance/OWNER_DECISIONS.md`, `governance/ENGINEERING_APPROVALS.md`.

## 10. Residual limitations

- **LIM-61:** the qualification is conservative. In practice, IR-ramp values from noisy periodic captures are never qualified; use the phase difference (the default) or an aperiodic capture.
- **LIM-62:** it is not an error bound; whole-period folds pass it.
- **LIM-63:** no total measurement accuracy is claimed.
- **LIM-53:** near-null rounding is now characterised by LAB-TF-035.
- **LIM-57:** D8 is decided; requirement M2-REQ-008 is open.
- The other M2.1 limitations are unchanged (LIM-40…49, -52, -54…56, -58, -60).

## 11. For the independent reviewer

- **The value of L.** It equals the IR ramp's claimed accuracy, which is conservative. A measurement-oriented, noise-referenced limit is possible after M2.10. The evidence for alternatives is in `qualification_evidence.json`.
- **w_k versus s_k.** I chose w_k because s_k cancels by chance (§5).
- **LAB-TF-024's changed expectation.** It is now `insufficient_evidence`, which is a consequence of D8.
- **Formal acceptance.** Formal acceptance of M2.1 and authorisation of M2.2 are for the review.

## 12. Reproduction

```bash
git checkout 420ac013e2e4daec27f6c6634734af66e41c53d9
scripts/bootstrap.sh
.venv/bin/python -m pytest                                    # 688 passed
.venv/bin/python -m dsp_lab validate-lab --out-dir /tmp/lab   # 114/114 PASS, configuration 4.0.0
.venv/bin/python -m dsp_lab config verify                     # 1.0.0, 2.0.0, 3.0.0, 4.0.0 OK
.venv/bin/python -m pytest tests/negative/test_e2_e3_thresholds.py -v
PYTHONPATH=src .venv/bin/python scripts/review/m2_1_qualification_evidence.py --out q.json
.venv/bin/python -m dsp_lab validate-lab --select LAB-TF-035 LAB-TF-036 LAB-TF-037 LAB-TF-038 LAB-TF-039 --json /tmp/sel.json
```
