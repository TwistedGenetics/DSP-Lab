# M2.1 final corrective-action disposition report (LAB-M2-011 to LAB-M2-014)

| | |
|---|---|
| Responds to | "DSP-LAB — M2.1 Independent Acceptance Review and Final Engineering Direction" (2026-12-01): conditional acceptance of `420ac013e2e4daec27f6c6634734af66e41c53d9` with report `18327477295b2d3621ef83705db881a0e2b4e203`. Archived verbatim as `docs/governance/reviews/2026-12-01_7_M2_1_ACCEPTANCE_REVIEW_FINAL_DIRECTION.txt` (SHA-256 `8f76353a76f2f844882b27a22e40c5c4e4ba4f7466b29da485045f4b7d53e7c1`). |
| Source commits | **`7fb37939164a89ff3050833b4f105a32a43da29e`** (corrections, fixtures, tests, documentation, M2.2 plan); **`7349a3cfeae556eaab136eb15af413d25dab8e02`** (one fixture check made independent of rounding, after a macOS CI failure; §4) |
| CI | Run **46544972242** at `7349a3c`: success on every job (evidence commit `cf27cfc`). Run 46544081348 at `7fb3793`: macOS failure, kept as evidence (commit `a55c354`). |
| Configuration | 4.0.0 unchanged (`1ea98024…db14`); 1.0.0–3.0.0 unchanged |
| Method revisions | `transfer.h-estimate` 3 → **4** (LAB-M2-011, -012); `impulse.response` 2 → **3** (LAB-M2-013); linearity unchanged |
| Status | Stopped at the final M2.1 corrective-action checkpoint. M2.1 is not formally accepted. M2.2 is planned only (`docs/M2_2_IMPLEMENTATION_PLAN.md`) and not implemented. Nothing merged into `main`. |

## Regression results (CI run 46544972242)

| | macOS arm64 | Windows x64 | Linux x64 |
|---|---|---|---|
| pytest | 721 passed, 0 failed (`420ac01`: 688) | 721 passed | 721 passed |
| `validate-lab` | 117/117 PASS (`420ac01`: 114) | 117/117 PASS | 117/117 PASS |
| M1 under 1.0.0 vs default 4.0.0 | 296 checks, 0 changed, max difference 0.0 | same | same |
| M1 vs pre-configuration code | 264 checks, 0 changed, max difference 0.0 | same | same |

- **Cross-platform comparison:** compatible. 884 checks compared, 532 bitwise identical, 0 verdict mismatches, largest spread 0.0111 of a tolerance.
- **M1 measurements:** all 296 values of the 65 M1 cases are identical to `eec62d4` on one machine (`results/m2.1/final/m1_values_same_machine_eec62d4_vs_7349a3c.json`).
- **All existing cases (Linux CI run of `420ac01` vs Linux CI run of `7349a3c`):** no verdict, tolerance key or bound formula changed. 69 checks in 29 cases (LAB-FRQ, LAB-THD, LAB-TF) differ at rounding level; the largest is 1.5e-8 cents in LAB-FRQ-008, against a bound of 1e-4 cents. Data-derived bounds differ by at most 1.1e-15 relative. The FRQ and THD code did not change and its values are identical on one machine, so these differences come from the two CI runner instances, not from the corrections (`lab_case_diff_420ac01_vs_7349a3c_linux.json`).

## Dispositions

Reproduction: `scripts/review/m2_1_final_reproduction.py`, run unchanged on a worktree of `420ac01` (`results/m2.1/final/reproduction_before_420ac01.json`) and on the corrected code (`reproduction_after_7349a3c.json`; recorded HEAD `cf27cfc`, whose analyzer code is identical to `7349a3c`).

| Finding | Reproduced on `420ac01` | Root cause | Correction | After | Tests | Disposition |
|---|---|---|---|---|---|---|
| **LAB-M2-011** Phase-difference boundary (High) | Review counterexample: N = 4096, D = 1536, `max_phase_step_rad` = 2.4 rad gave **−512** on all 2047 bins. At the default π/2 with D = ±1024 (N/4), bins reported **both +1024 and −1024**; for D = 1024 the median was −1024. Metadata range fixed at ±1024 whatever the step. | The derivative used the principal angle across two bins. It wraps when the two accepted steps sum beyond π, and at exactly π the sign comes from rounding. | τ_k = −(d_{k−1} + d_k)/(2Δω) from the two independently resolved principal increments, never re-wrapped, with step range (0, π) enforced. Metadata range \|τ\| ≤ s·N/(2π) computed from the configured step s. Equals −Δφ/(2Δω) of the reported unwrapped phase. | 1536 on all 2047 bins; range ±1564.56. D = ±1024: only the correct sign. D = ±1025: no value. | LAB-TF-040 (16 checks); 14 pytest (counterexample, quarter-period ±, boundaries for five step values, (0, π) enforcement, metadata from the configured step, unwrapped-phase consistency, mutation reverting the estimator) | **Corrected** |
| **LAB-M2-012** Zero-mean periodic stationarity (Medium) | Opposing periods (x, −x, x, −x): global deviation −∞ dB passed. Every bin was then masked and the error was **INSUFFICIENT_EXCITATION**, a misattributed cause. A silent capture also gave −∞ dB. | 20·log10(dev/0) was mapped to −∞ for every zero mean. | Three states, globally and per bin: `nonzero_mean` (ratio); `zero_mean_with_variation` (+∞ → **NON_STATIONARY**, "the analysed periods cancel"); `silent` (no value, not assessable, `bins_silent`). | Opposing periods → NON_STATIONARY. Silent capture → `silent`. Ordinary capture unchanged. | LAB-TF-N11 (9 checks, including odd-count opposing periods and per-bin agreement); 2 pytest including a mutation | **Corrected** |
| **LAB-M2-013** IR trust, M2.1 part (High for M2.2) | Silent capture: direct and periodic IR reported a **peak at t = 0, value 0**. | `argmax` of an all-zero response is 0. | `peak_present: false`, with no time and no value, when no non-zero sample exists. Raw and validated peaks reported separately. CLI metric `ir_peak_present` and a note. A genuine arrival at t = 0 is still reported. | Peak absent for direct, aperiodic and periodic reconstruction. Raw and validated responses kept. | LAB-TF-N12 (15 checks); 3 pytest including a mutation and a CLI test | **Corrected (M2.1 part).** The M2.2 part is in the M2.2 plan as binding acceptance criteria R13-1 … R13-5 (LIM-66). |
| **LAB-M2-014** Zero-valued arguments (Low) | `impulse --beta 0`, `cross-spectral --beta 0`, `aperiodic --period 0` and `impulse --period 0` exited 0 with the argument ignored. `periodic --period 0` said "--period is required". | `v not in (None, False)` is true for 0, because 0 == False in Python. | `is_supplied(v)`: v is not None and v is not False. `--period` in periodic mode must be an integer ≥ 2 (BAD_ARGUMENT). | Unsupported zero-valued options → UNSUPPORTED_ARGUMENT. Invalid periods → BAD_ARGUMENT naming the value. `aperiodic --beta 0` applied and recorded (supplied 0.0, applied 0.0). | 11 pytest: 8 parametrised CLI negatives, `is_supplied` truth table, zero applied where supported, membership-test mutation | **Corrected** |

## Configuration and preservation

- **Configuration:** no new threshold; 4.0.0 retained as directed. The phase-step range (0, π) is a mathematical validity condition, already enforced in `420ac01`. Both 1e-6-sample limits remain provisional.
- **Preserved:**
  - configurations 1.0.0–4.0.0, their hashes and approvals;
  - all earlier reports, `ci-evidence/` and `results/`; new evidence is in `results/m2.1/final/`;
  - every case identifier.
- **New:** LAB-TF-040, LAB-TF-N11, LAB-TF-N12.

## Failure met in CI (preserved)

Run 46544081348 at `7fb3793` failed on macOS arm64 only (LAB-TF-040 and three tests that depend on it). At D = ±N/4 the adjacent step equals the configured maximum, so rounding decides acceptance per bin:

| Platform | Bins accepted at D = +1024 | at D = −1024 |
|---|---|---|
| macOS arm64 | 1985 | 2017 |
| Linux x64 | 2047 | 2045 |
| Windows x64 | 2047 | 2047 |

- **What failed:** the fixture had asserted at least 2040 bins. That was a statement about rounding, not about the estimator.
- **What did not fail:** every reported value was correct on every platform.
- **Fix (`7349a3c`):** at exactly N/4 the checks are now "no value of the opposite sign" and "every value equals D". Strictly inside N/4 every interior bin is still required (deterministic, margin 1.5e-3 rad). No tolerance changed.
- **Limitation:** recorded as LIM-64.

## Residual limitations (new)

- **LIM-64:** acceptance exactly at the phase-step boundary depends on rounding; accepted values are always correct.
- **LIM-65:** a silent capture is measured as H = 0 with stationarity `silent` and an absent peak, not refused.
- **LIM-66:** secondary-path trust is deferred to M2.2.

## M2.2 plan (documentation only)

`docs/M2_2_IMPLEMENTATION_PLAN.md` covers:
- scope (M2-REQ-001 items 2, 3, 4, 6) and method (main-path model including the masking kernel and regularisation weight; residual detection; noise-, kernel- and trust-floor thresholds);
- the binding acceptance criteria R13-1 … R13-5 from LAB-M2-013;
- fixture families with false-positive and false-negative rates evaluated separately;
- configuration 5.0.0, which would need owner approval;
- the stopping point.

It is not implemented.

## Reproduction

```bash
git checkout 7349a3cfeae556eaab136eb15af413d25dab8e02 && scripts/bootstrap.sh
.venv/bin/python -m pytest                                    # 721 passed
.venv/bin/python -m dsp_lab validate-lab --out-dir /tmp/lab   # 117/117 PASS (configuration 4.0.0)
git worktree add /tmp/r420 420ac013e2e4daec27f6c6634734af66e41c53d9
PYTHONPATH=/tmp/r420/src .venv/bin/python scripts/review/m2_1_final_reproduction.py --label before --out before.json
PYTHONPATH=src          .venv/bin/python scripts/review/m2_1_final_reproduction.py --label after  --out after.json
.venv/bin/python -m dsp_lab validate-lab --select LAB-TF-040 LAB-TF-N11 LAB-TF-N12 --json /tmp/sel.json
```
