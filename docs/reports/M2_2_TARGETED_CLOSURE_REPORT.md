# M2.2 targeted closure report (review document 13)

**Submitted for independent verification and owner decision. This report is not an acceptance, approval or certification.**
- Configuration 7.0.0 is unchanged: a candidate, not approved, not the default, not promoted.
- The frozen implementation (`adfe0c2`; `results/m2.2/cycle3/FROZEN.json`) is unchanged: the frozen-source hashes were re-verified at `b6038c5`, `9d40d29` and `aa6a997`.
- Nothing is merged into `main`. No tag was created.
- No M2.3 production code or M3 work exists.
- No product repository was accessed.

| Item | Value |
|---|---|
| Repository / branch | TwistedGenetics/DSP-Lab, `development/m2-advanced` |
| Baseline at receipt of review document 13 | `abed788` (= remote; `main` `0195b44`) |
| Closure implementation commit | `aa6a997`. Its `[evidence]` run 46758461987 passed on three platforms, evidence commit `6373175`. See §9 for the earlier runs. |
| Review document 13 | `docs/governance/reviews/2026-12-01_13_M2_2_FINAL_CLOSURE_M2_3_TRANSITION.txt` (register row 13) |
| Owner policy received during the closure | Heritage DSP Protection Policy (register row 14) |

## 1. Mutation closure (§4)

The three mutations that classification-level fixtures did not expose (LIM-85) are now tested against the documented mathematical contract. Every expected value is derived independently of the analyser in `scripts/m2_2/mutation_contract.py`:
- the kernel K = M W is rebuilt from the stimulus spectrum, β and the mask;
- the derivative basis is evaluated by direct cosine summation and checked against finite differences;
- the local mismatch is rebuilt from the device truth;
- the Taylor moments of the true arrivals give an analytic check.

The tests are in `tests/negative/test_mismatch_contract_mutations.py` (57 tests) and the results in `results/m2.2/closure/mutation_contract.json`. The earlier unsuccessful fixtures are kept unchanged (`results/m2.2/cycle3/mutation_fixtures.json`).

**§4.1 Amplitude (c₀) and §4.2 Delay (c₁).** The fixture is a composite arrival: true arrivals 0.4 at 300 and 0.2 at 301 (or 299), modelled as one arrival at 300.33 (or 299.67), at 5 kHz and 2.5 kHz with σ = 10⁻⁵.

| Check | Result |
|---|---|
| Basis D_k: analyser against direct summation, at positive and negative fractional delay | ≤ 5.4 × 10⁻¹⁵ relative |
| Basis D_k: against finite differences (k = 1–3) | ≤ 3.2 × 10⁻⁴; same sign |
| Shift envelopes Env_k | identical to the documented definition |
| Coefficients c₀–c₃ against the independent projection | within 2.5 standard errors |
| Coefficients against the Taylor moments | within 2.2 % |
| Sign of c₁ | the side of the weaker arrival (+ for 301, − for 299) |
| c₀ | positive (the modelled amplitude is below the sum of the true arrivals) |
| Standard errors, detection, upper bounds, expansion validity | as defined (relative error < 10⁻¹³) |
| Correct analyser: θ(t) ≥ Σ_k u_k Env_k(t − d) outside the main lobe | holds at all four fixtures (0 samples below the bound beyond 4 standard errors) |
| `ignore_amplitude` at 5 kHz, ±1 | θ below the bound by 620 noise-detection thresholds (27.6 % of the bound) 4 samples from the arrival; reported u₀ = 0 although c₀ is detected |
| `ignore_delay` at 5 kHz, ±1 | 77 noise thresholds (4.4 %) 5 samples from the arrival; reported u₁ = 0 although c₁ is detected |
| Compensation | Classification unchanged in every fixture: the composite is ambiguous for other reasons, and c₂ dominates the bound (the amplitude term is 48 % and the delay term 4 % of the bound at the violation). At 2.5 kHz other threshold terms exceed the bound by 29 %, so the omission is not observable there. **No classification sensitivity is claimed.** |

**§4.3 Mask M.** The masks, each with β = 10⁻³ and β = 0.1, are:
- all bins active;
- the default sweep mask, whose inactive bins are not excited;
- a contiguous hole at 3–4 kHz;
- every fifth bin from 0.5 to 8 kHz (discontinuous);
- a 21-bin notch at 3 kHz;
- a band-pass above 2 kHz and a low band below 3 kHz (asymmetric);
- 30 % random.

| Check | Result |
|---|---|
| Analyser kernel = independent M W; masked-bin count; time representation; peak normalisation | exact (0 difference; peak relative error < 10⁻¹²), all 16 cases |
| Validated reconstruction of a pure delay = irfft(K e^{−jωD}); content in masked bins | ≤ 3.9 × 10⁻¹⁰; ≤ 7 × 10⁻¹⁶ |
| `ignore_M` (K = W) on the 12 extensive cases | non-zero on masked bins (up to 0.999); model error 4.1–134 % |
| Negative controls (all active, default mask) | mutant model error < 10⁻³: the mutation needs masked, excited bins |
| End to end: main path + echo (0.3, 250 samples later), σ = 10⁻⁵, 12 extensive cases | correct analyser: one trusted secondary arrival at 250 in 12 of 12; `ignore_M`: echo ambiguous and untrusted in 12 of 12 |

The earlier notch fixtures masked less than 0.1 % of in-band bins. That is why the mutation was not exposed before.

**§4.4 Closure matrix (all ten mutations).** Columns: operation, independent expected result, correct result, mutant result, observable, test identifier, level, limitations.
- Full matrix: `results/m2.2/closure/mutation_closure_matrix.json`, `.md`.
- Generator: `scripts/m2_2/mutation_closure_matrix.py`.

| Mutation | Level | Exposed by |
|---|---|---|
| disable, underestimate, overestimate, ignore_W, sidelobes_as_arrivals, suppress_genuine, promote_ambiguous | classification | `test_kernel_model_mutation_fixtures.py` (cycle 3, unchanged) |
| ignore_amplitude, ignore_delay | contract (threshold bound, reported upper bound) | `test_mismatch_contract_mutations.py::test_mutant_violates_documented_bound_materially` |
| ignore_M | contract (K = M W, reconstruction model) and classification | `::test_ignore_M_violates_kernel_contract`, `::test_ignore_M_end_to_end` |

**Result: 10 of 10 exposed**, two of them at contract level only. Each counterexample capture is stored as a lossless fixture (§5).

## 2. M2.1 maintenance addendum (§5)

`docs/reports/M2_1_MAINTENANCE_ADDENDUM.md` maps every V-1 and V-2 item to its test and evidence. Current test log: `results/m2.1/maintenance/v1_v2_closure_tests.txt`, with 133 passed and 3 strict expected failures.
- **Retained:** the 16 of 16 bitwise-identical valid estimates; the 28 injected evidence defects, re-run at `b4ea68b` with all 28 rejected with their expected codes and 884 checks compared on the unmodified evidence.
- **Gap F-M2.1-A1:** while verifying duplicate-key rejection, I found that duplicate keys outside the method registry are accepted in evidence without a manifest when the first occurrence conflicts.
- **Gap F-M2.1-A2:** a wrong-typed field ends in an uncaught exception and exit status 1, the documented code for "disagreement".

Both gaps fail closed or need manifest-less evidence. They are recorded as strict expected failures with proposed fixes and a decision request. The accepted comparator was not changed, and M2.1 is not reopened.

## 3. Accepted scope (§7)

Statistical claims hold for the tested generator population only. The population is defined in `scripts/m2_2/detection_statistics_v3.py` and frozen in `FROZEN.json`; the results are in `results/m2.2/cycle3/heldout.json`, root 6811335227627918038, run once.

| Item | Population |
|---|---|
| Echo-free responses (FP) | 4000: 2000 direct, 2000 sweep. Ten device kinds (identity, delay, all-pass, composite, peaking, high-Q, linear-phase FIR, minimum-phase FIR, oversampling round trip, resampler); five noise kinds (white, coloured, quantisation, hum, misestimated reference); sweeps to 2.5, 5, 10, 20 kHz |
| Single echoes, bandwidth family | 60 per band at 1.25, 2.5, 5, 10, 20 kHz; a/σ = 10; delays 30–1000 samples |
| Multi-arrival family | 2–3 echoes, a/σ 10–20, at 2.5–20 kHz |
| Detection (fn family) | per level a/σ = 3…20: 200 direct, 40 sweep |
| Resolution | per separation 1–12 samples: 20 direct, 20 sweep |
| Detector mutation | 150 |

**Results with intervals.**
- **Trusted false arrivals:** 2/4000. FP-5 one-sided 95 % Clopper–Pearson upper bound 0.157 % < 1 %. Direct mode 0/2000 (CI [0, 0.18 %]); sweep 2/2000. Both false arrivals were at 5 kHz with coloured noise.
- **Detection:** conditional on the declared a/σ. PD-1 lies within the theoretical interval at every level; PD-3 at 2.5 kHz is 58/60 (CP lower 0.885).
- **Localisation:** LOC-1 p95 |z| 1.61–2.08 ≤ 3.
- **Ambiguous or untrusted reporting (FP-U):** 361/4000 = 9.0 % (CI 8.2–10.0 %). Minimum-phase FIRs 112/424 = 26.4 % (22.3–30.9 %); linear-phase FIRs 10.6 %; other kinds 4.9–8.3 %.
- **Cross-platform:** 0 outcome differences in 7174 captures on three platforms (run 46722330710).

**Assumptions.**
- The noise reference is representative and stationary (LIM-91).
- Bins are independent in the weighted fit.
- The deconvolution is linear and time-invariant.
- Detection probabilities are conditional on the generator's a/σ.

**Scope restriction added by this closure.** The upper valid frequency must be ≥ 2.5 kHz (F-M2.2-C1, §4). The held-out 1.25 kHz family tested weak echoes only, at a/σ = 10, so it is kept as characterisation.

## 4. Limitations and findings (§§6, 10)

The **measurement-validity gate** (`src/dsp_lab/runner/measurement_gate.py`) runs at the orchestration layer and leaves the frozen analyser unchanged. A verdict resting on a withheld claim, or on an invalid measurement, becomes ERROR, never PASS. Tests: `tests/integration/test_measurement_gate.py`, LAB-GATE-001…008.

| Limitation | Enforcement | Evidence |
|---|---|---|
| LIM-86 sensitivity | `RESTRICTED_SENSITIVITY`: negative result withheld where θ ≥ 20 dB over the noise threshold; regions, thresholds and minimum detectable levels reported | dispersive echo: 51.7 dB, absence → ERROR |
| LIM-88 truncated FIR | `PRE_MAIN_TRUSTED_ARRIVAL`: cause withheld; the arrival supports no presence claim. Answer to §6: **yes**, an explicit validity warning is possible without altering the frozen algorithm | both recorded cases (stored captures) caught |
| LIM-90 limit | `PURSUIT_LIMIT`: limit visible, analysis untrusted, gate invalid; every verdict → ERROR | `max_components` stop |
| LIM-93 conditioning | `ILL_CONDITIONED_PAIR`: estimates withheld | stored held-out captures `fp-02140`, `fp-03935` |
| LIM-94 inputs | `identical_inputs` requires SHA-256 digests (`DigestRequired` otherwise); stored references in tiers 1–2 | LAB-GATE-008 |

**F-M2.2-C1 (new defect in the frozen implementation; decision requested).**

*Identification.* With an upper valid frequency below about 1.6 kHz, a strong echo (gain 0.1–0.3) can be missed and the main path mis-estimated, by up to 6.4 % in amplitude and 1.1 samples in delay. The analysis is still reported **trusted**.
- Below 2.5 kHz: 55 of 160 cases failed (sweeps 1.0–1.5 kHz; none at 1.6–2.2 kHz).
- From 2.5 to 20 kHz: 0 of 128 failed.
- Evidence: `results/m2.2/closure/narrowband_finding.json`; strict expected failure `tests/negative/test_narrowband_finding.py`.

*Explanation.*
1. An exact two-arrival model exists: the reconstruction matches it within the noise.
2. The pursuit fits the main path first. The narrow-band kernel decays slowly, −31 dB at the 250-sample echo lag, so the unmodelled echo biases the main-path fit.
3. The main arrival's local residual then fails the derivative-expansion test. Its mismatch term falls back to the dense-region bound Σ|m||κ|, which at the echo lag exceeds the echo (residual/threshold 0.95, with the echo 10⁴ above the noise threshold).
4. So the echo never becomes a candidate, the bias stays, and nothing marks the main-path model as invalid.

*Affected evidence.* None of the pre-registered criteria are affected:
- The held-out 1.25 kHz family is single echoes at a/σ = 10. Its 8 misses lie near the main path, with main estimates within 10⁻⁴, which is consistent with noise-limited sensitivity, not this mechanism.
- The multi-arrival and false-positive populations start at 2.5 kHz.
- Claims for strong echoes below 2.5 kHz were never made.

*Enforced now.* `OUTSIDE_VALIDATED_BANDWIDTH` withholds every claim below 2.5 kHz (LIM-95).

*Decision requested.* Either
- **(a)** accept M2.2 with this scope restriction and correct the algorithm in a later authorised revision, which would need a new configuration and held-out set; or
- **(b)** authorise a corrective revision before acceptance.

The frozen implementation was not modified.

**Retained bounded limitations.** LIM-86, 87, 88, 89, 90, 91, 92, 93 and 94, plus the new LIM-95, 96 and 97, are listed with their state in `docs/LIMITATIONS_REGISTER.md`, section "M2.2 targeted closure".

## 5. Runtime and retention policies (§§8, 9)

**Runtime** (`docs/governance/RUNTIME_POLICY.md`). The provisional budgets are adopted and met:

| Budget | Target | Measured |
|---|---|---|
| Per capture, median | ≤ 1 s | 0.022 s |
| Per capture, p99 | ≤ 10 s | 0.87 s |
| Safeguard | 60 s | max 49.9 s (a mutated-detector row; slowest unmutated capture 6.3 s) |
| About 7000 captures on two cores | ≤ 30 min | 493 s on the development machine; 559–1356 s on CI |
| Worst designed stress case | 21.3 s accepted | 21.3 s |

The policy records hardware, interpreter, libraries, workers, capture lengths, bins and peak heap memory (3–371 MiB).

The guard (`src/dsp_lab/runner/runtime_guard.py`) returns either the complete result or a visible `timeout` or `error` with no result. It has been checked under fork and spawn. The result has the same outcome as a direct run, with arrays equal to rounding. It is not bit-identical: on macOS ARM64 the child process's residual differed at rounding level (LIM-98, §9).

**Retention** (`docs/governance/EVIDENCE_RETENTION_POLICY.md`).
- **Tier 1** (git): commits, hashes, generator specifications, seeds, truth, digests, criteria, summaries, failed-case metadata, reproduction.
- **Tier 2:** 21 lossless captures, 4.5 MB, in `tests/fixtures/m2_2/retained/`. They cover failed held-out cases, instability, boundary, representative calibration, mutation counterexamples, LIM-88 and F-M2.2-C1. Each is verified against the committed per-capture digests; re-analysis reproduces the recorded outcomes (`tests/integration/test_retained_fixtures.py`).
- **Tier 3** (670 MB per phase): the storage options and costs are investigated in the policy. Recommendation: owner-created release assets plus a copy on the owner's workstation. No self-hosted runner was installed or configured.

## 6. M2.2 baseline manifest (§11)

The manifest follows the M2.1 methodology and is produced by `scripts/review/m2_2_baseline_manifest.py`, which calls `scripts/review/baseline_manifest.py` unchanged. It covers:
- commit, tree and source trees;
- the 7.0.0 hash and status;
- the method registry;
- the frozen record and criteria hash;
- calibration and held-out result hashes and verdicts;
- capture-digest hashes;
- the test-inventory hash;
- fixture hashes;
- the CI evidence and platform results;
- the limitations-register hash;
- mutation, performance and compatibility evidence;
- open findings.

It is written to `docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed.json` with `"status": "proposed"` and `"accepted_by": null`.

The proposed baseline commit is the commit that contains this version of the report. A commit cannot name its own hash, so the manifest records it. The manifest itself is committed immediately after. Its other references:
- implementation `aa6a997`;
- evidence commit `6373175`;
- CI run 46758461987.

An earlier proposal (`5b47e18`, baseline `332cec9`) was withdrawn in `aa6a997` after the macOS finding of §9. It stays in the history.

`tests/integration/test_m2_2_proposed_baseline.py` checks every listed file and fixture against the manifest, and checks that the manifest claims no acceptance.

**Proposed tag:** `m2.2-baseline` on the baseline commit. **Not created.** It is an owner action after acceptance (`OWNER_REPOSITORY_PROTECTION.md`). The M1 and M2.1 manifests are unchanged (`tests/integration/test_m2_1_baseline.py`).

## 7. M2.3 readiness (§§13–18, 20) and the Heritage DSP Protection Policy

`docs/M2_3_IMPLEMENTATION_PLAN.md` revision 3 (Part B, R1–R18) covers:
- final scope A–E and the boundary with M2.4;
- module boundaries and the independence rules;
- each independent reference with its type (exact or converged) and its convergence limits;
- fixtures;
- algorithms;
- statistical criteria;
- error codes and statuses with precedence;
- configuration 8.0.0 keys;
- test architecture;
- mutations;
- the §16 reporting fields;
- cross-platform validation, with stored stimuli;
- causes of harshness (R14: aliasing is not assumed);
- the implementation sequence;
- proposed acceptance criteria;
- product relevance (planning only);
- Paula coordination.

The owner's policy is recorded and applied in `docs/governance/HERITAGE_DSP_PROTECTION_POLICY.md`:
- four validation profiles, proposed for review;
- seven finding classes;
- characterisation separate from pass/fail;
- protected changes need justification and approval;
- a reference-measurement plan for the 8-bit and Akai-style engines, not executed.

`PRV_DSP_BLEP_OSC`, `PRV_DSP_CRAFTY_SRC` and `PRV_DSP_DRIVE_OS4` stay held. The specification stays separate from production code: no M2.3 source exists.

## 8. Repository governance (§19)

Re-checked (`results/m2.2/closure/repo_governance.json`); the state is unchanged:
- `main` is unprotected, with no ruleset or required checks;
- force-push and deletion prevention are absent;
- the `m2.1-baseline` tag is absent;
- the dependency graph and Dependabot cannot be verified (HTTP 403).

A concise owner checklist was added to `docs/governance/OWNER_REPOSITORY_PROTECTION.md`. No settings were changed.

## 9. Final CI results

**Binding run: m1-core 46758461987 on `aa6a997`, matrix result success/success.** Evidence committed by CI in `ci-evidence/run-46758461987-aa6a99735f27ea1152cc01a751c58e396ad8d297/` (commit `6373175`).

| Platform | pytest | validate-lab (default 4.0.0) | Time |
|---|---|---|---|
| Linux x64 | 1001 passed, 4 strict expected failures | 146/146 cases PASS | 419 s |
| macOS ARM64 | 1001 passed, 4 strict expected failures | 146/146 | 373 s |
| Windows x64 | 1001 passed, 4 strict expected failures | 146/146 | 445 s |

The 4 strict expected failures are F-M2.1-A1 ×2, F-M2.1-A2 and F-M2.2-C1.

- **Cross-platform comparison:** compatible; 1291 checks agree within platform tolerance; case verdicts equal.
- **Further CI steps:** M2.1 baseline regression, configuration equivalence and the 5.0.0 superset steps passed.
- **Earlier run:** 46751431354 on `9d40d29` also passed on all three platforms (evidence `0c57c52`).

**Second failure recorded (not suppressed).** Run 46755003723 on `961e89f` failed on macOS ARM64 only: 1 failed, 1005 passed.
- *What failed:* the runtime-guard test LAB-RT-002 asserted that the analysis computed in the guard's child process was bit-identical to a direct run.
- *What was found:* the threshold was identical, but the residual differed at rounding level. NumPy SIMD reductions can round differently for differently aligned arrays in another process.
- *Correction (`aa6a997`):* the test now compares outcomes exactly (classes, trust, arrivals) and values to 10⁻⁹. The guard and the policy no longer claim cross-process bitwise identity.
- *Record:* LIM-98. The proposed baseline manifest of `5b47e18` was withdrawn and regenerated from the run on `aa6a997`.

**First failure recorded (not suppressed).** The `[evidence]` run 46750900630 on `b6038c5` (evidence commit `08d5759`) failed on Windows x64 only: 1 failed, 1000 passed.
- *What failed:* the retained-fixture regression of the calibration capture `fp-02004`.
- *What was found:* Windows reproduced the classes and trust flags exactly, but estimated the delay of an ill-conditioned opposite-sign pair as 2.441 samples against 2.565 recorded.
- *Interpretation:* this is LIM-93 behaviour, larger than the 0.05 previously observed. The measurement gate already withholds these estimates.
- *Correction:* the test (`9d40d29`) no longer compares estimates the gate withholds. It still requires identical classes and trust, and it requires the recorded LIM-93 cases to be flagged.
- *Record:* the observation is added to LIM-93. Earlier m1-core runs of this closure are 46746182663 on `b4ea68b` (success) and 46748691516 on `7a4e29e` (the same Windows failure).

**Local full suite** at `7a4e29e`: 999 passed, 4 strict expected failures; `results/m2.2/closure/full_test_run_7a4e29e.txt`; CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1, Linux x86-64.

## 10. Reproduction

```
PYTHONPATH=src python scripts/m2_2/mutation_contract.py --out results/m2.2/closure/mutation_contract.json
python scripts/m2_2/mutation_closure_matrix.py --out results/m2.2/closure/mutation_closure_matrix.json \
    --markdown results/m2.2/closure/mutation_closure_matrix.md
PYTHONPATH=src python scripts/m2_2/narrowband_finding.py --out results/m2.2/closure/narrowband_finding.json
PYTHONPATH=src python scripts/review/comparator_m2_1.py --base . --out results/m2.1/maintenance/comparator_closure_<commit>.json
PYTHONPATH=src python scripts/m2_2/retain_fixtures.py --heldout <held-out archive> --calibration <calibration archive>
python scripts/review/m2_2_baseline_manifest.py --commit <baseline> --implementation aa6a997 \
    --evidence-commit 6373175 --ci-run 46758461987 --out docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed.json
PYTHONPATH=src python -m pytest -q -rxX tests
```

Archives: `python scripts/m2_2/detection_statistics_v3.py generate|verify` (statistical report §5).

## 11. Owner actions

1. Decide on M2.2 final acceptance for the stated scope (§12).
2. Decide on F-M2.2-C1: option (a) or (b) in §4.
3. Decide on the comparator fixes F-M2.1-A1 and F-M2.1-A2 (M2.1 maintenance).
4. Approve, amend or reject the four heritage validation profiles and the reference-measurement plan, after independent review.
5. Decide tier-3 archive storage (release assets and a workstation copy recommended).
6. Repository protection checklist (§8). After acceptance only: the `m2.2-baseline` tag.
7. Approval of 7.0.0 and any change of the default configuration remain separate owner decisions. They are not requested by this report.

## 12. Acceptance recommendation

**Is M2.2 ready for acceptance?** Yes, for review, with a bounded scope. The recommendation is that the independent reviewer and the owner accept M2.2, as configuration 7.0.0 with method revision 3, for the validated population under these conditions:
1. Upper valid frequency ≥ 2.5 kHz.
2. The gate-enforced restrictions of LIM-86, 88, 90, 93 and 94.
3. A recorded decision on F-M2.2-C1.

All 14 pre-registered held-out criteria passed. All ten mutations are now exposed, two at contract level only. Accepted M1 and M2.1 results are unchanged.

What would make acceptance premature: if the owner requires correct analysis of strong echoes in band-limited captures below 2.5 kHz within M2.2. F-M2.2-C1 then needs a corrective revision, option (b), before acceptance.

**Can M2.3 proceed after approval?** Yes. The specification (revision 3) is ready for an implementation-authorisation decision. Its use of the shared M2.2 framework does not depend on the narrow-band defect, and the M2.3 fixtures declare their own bandwidths. M2.3 production code needs that separate authorisation; M3 is not authorised.

I stop here, at the final M2.2 acceptance checkpoint.
