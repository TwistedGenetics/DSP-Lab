# M2.1 corrective-action completion report (LAB-M2-001 to LAB-M2-010)

| | |
|---|---|
| Responds to | "TWISTED GENETICS DSP-LAB — M2.1 Independent Engineering Review and Corrective Action Authorisation", 2026-11-30, archived verbatim as `docs/governance/reviews/2026-11-30_4_M2_1_INDEPENDENT_REVIEW_CORRECTIVE_ACTIONS.txt` (SHA-256 `72ae6d89d7ef78ca06e7a72fd0805dca9283de0e96dab506368d5ed7b450be79`). Reviewed commit `eec62d4`, report commit `f643874`, verdict "Conditional acceptance — corrective actions required before M2.2". |
| Branch | `development/m2-advanced` (not merged into `main`) |
| Corrected source commit | **`6f4ccf376869435dfa66a718498e7e9728d60a3d`** (code, tests, configuration, documentation). Later commits hold CI evidence, results, this report and one read-only review script. |
| CI evidence | Run **46512999470** (success on all jobs), committed by the CI bot as `987e7e2` in `ci-evidence/run-46512999470-6f4ccf3…/` |
| Configuration | **3.0.0** (`4d73289714cd22e62bfa89199d944d91afbf4a509e7dc66020042d91f5e5f0cd`, canonical-JSON SHA-256), a strict superset of 2.0.0 (`b7d6184b…7a8d`) and 1.0.0 (`f4b840f3…d32b5`), both unchanged |
| Method revisions | `transfer.h-estimate` 1 → **2**, `impulse.response` 1 → **2**, `transfer.linearity-assessment` 1 → **2** |
| Status | Submitted to the corrective-action review checkpoint. **M2.1 is not formally accepted** (that is the reviewer's and owner's decision). M2.2 has not been started. |

## Results at a glance (actual, CI run 46512999470 at `6f4ccf3`)

| | macOS arm64 | Windows x64 | Linux x64 |
|---|---|---|---|
| pytest | 661 passed, 0 failed (eec62d4: 602) | 661 passed, 0 failed | 661 passed, 0 failed |
| `validate-lab` | 109/109 PASS (65 M1 + 44 M2.1; eec62d4: 95) | 109/109 PASS | 109/109 PASS |
| M1 cases vs pre-configuration code `614ab90` | 264 checks compared, 0 changed, max measured difference 0.0 | same | same |
| M1 cases under 1.0.0 vs default 3.0.0 | 296 checks compared, 0 changed, max measured difference 0.0 | same | same |
| Exit codes | all 0 (pytest, validate-lab, config verify, lock check, licence inventory) | all 0 | all 0 |

**Cross-platform comparison** (`compare_platforms.py`, same-revision mode): compatible; configuration 3.0.0 identical on all platforms; 803 checks compared, 458 measured values bitwise identical, **0 verdict mismatches**; largest spread 0.0111 of a check's tolerance (LAB-FFT-004, unchanged M1 case; limit 0.1). Python 3.13.17, NumPy 2.5.3, SciPy 1.18.1 on all three runners (`ci-evidence/run-46512999470-…/comparison/cross_platform_comparison.md`).

**Corrective-action suite:** 14 new lab cases (LAB-TF-026…034, LAB-TF-N06…N10) with 241 checks; 26 CLI tests; 15 mutation and regression tests; 3 configuration tests. Every new fixture passes on all three platforms; every mutation is caught.

**No failed tests** occurred in the final CI run, so there is no failed-test evidence to preserve from it. Failures met during development are listed in §4 with their dispositions.

---

## 1. Disposition table

| Finding | Severity | Reproduced on `eec62d4` | Root cause | Correction | New tests | Disposition |
|---|---|---|---|---|---|---|
| LAB-M2-001 Periodic group-delay ambiguity | High | Yes: delays 37, 37 + 4096, 37 + 8192 all reported as 37 samples, no ambiguity field (§2.1) | Mathematical: periodic data determine delay modulo P; the result model had no notion of absolute vs modulo, and the aperiodic default grid let the phase-difference value alias | Ambiguity metadata on every group delay and IR peak time; aperiodic grid N ≥ 4·max(len x, len y); IR-ramp wrap sensitivity | LAB-TF-026, -027, -031, -032, -033; `test_periodic_group_delay_is_never_reported_as_absolute_latency`, `test_both_group_delay_methods_are_reported_with_their_validity`; 2 mutations | **Corrected; mathematical limitation documented** (LIM-52) |
| LAB-M2-002 Signed index for odd FFT lengths | Medium | Yes: N = 5, 7, 1001 gave −3, −4, −501 instead of +2, +3, +500 | `t[N//2:] -= N` is one sample short of the centre for odd N | `t[(N+1)//2:] -= N`; even-N midpoint convention reported | LAB-TF-028, -032; 1 mutation | **Corrected** |
| LAB-M2-003 Frequency-specific stationarity masking | High | Yes: global deviation −51.9 dB passed the −40 dB limit; bin 300 reported "valid" with error 0.269 | Only a global RMS check over all bins | Per-bin period-consistency mask (`non_stationary`), global check kept; "not assessable" bins counted | LAB-TF-029; 1 threshold-disabled mutation | **Corrected; limitation documented** (LIM-54) |
| LAB-M2-004 Periodic stimulus validation in the CLI | High | Yes: a stream whose first period was at half amplitude gave exit 0 and \|H\| = 2.0 for a unity device | The CLI took `x[:period]` as the template without checking the rest | `validate_periodic_stimulus`: template or complete stream of identical periods; `STIMULUS_NOT_PERIODIC`, `LENGTH_MISMATCH` | LAB-TF-N06; 6 CLI tests; 1 mutation | **Corrected** |
| LAB-M2-005 Linearity evidence integrity | High | Yes: the tanh device with identical files as repeat and level evidence was `lti_consistent` (CLI and library) | Evidence was never validated; a missing common band counted as "exceeded" | Evidence statuses (evaluated, rejected, insufficient, unverified); stimulus equivalence and level difference; coverage; repeat provenance; `insufficient_evidence`; `INVALID_EVIDENCE` | LAB-TF-N07; 5 CLI tests; 2 regression tests; 1 mutation and 2 threshold-disabled mutations | **Corrected; limitations documented** (LIM-57, LIM-58) |
| LAB-M2-006 Contradictory report classifications | Medium | Yes: `measurements.transfer.applicability` = `not_evaluated` while the classification and metric said `lti_consistent` | The transfer summary was serialised before the assessment | Assessment first; one classification and interpretation in JSON, metrics, artifacts and HTML; time-varying results `diagnostic_only` | 2 CLI tests | **Corrected** |
| LAB-M2-007 Truncation detection | High | Yes: the review's counterexample (tail RMS −106.0 dB, tail peak −66.0 dB) was accepted | Only the RMS of the whole tail was judged | Tail peak and short-window RMS criteria (peak- or noise-referenced), convergence diagnostic, finite-capture statement | LAB-TF-N08, -N09; 1 mutation and 1 threshold-disabled mutation | **Corrected; limitation documented** (LIM-55) |
| LAB-M2-008 Invalid-bin IR reconstruction | High | Yes: −30.5 dB "echo" from masked bins at t = 500 with no trust information; with stronger interference the **reported IR peak was the interference** (t = 500, value −2.0) | Raw regularised IR used as the only reconstruction | Raw and validated reconstructions, invalid-bin contribution, trust floors (masked content and noise IR), masking-kernel sidelobe; reported peak from the validated reconstruction | LAB-TF-N10, -030; 1 mutation | **Corrected; limitation documented** (LIM-56) |
| LAB-M2-009 Boundary coverage | Medium | Partly: no defect in the estimators at the listed boundaries; **one new defect F3** in the odd-period multisine generator (RMS 0.24975 instead of 0.25; bin (P−1)/2 treated as Nyquist) | Coverage gap; F3: `k == p // 2` treated as Nyquist for odd p | Generator fixed; boundary fixtures; IR-ramp time aliasing exposed and now self-reported | LAB-TF-028, -031, -032, -033, -034; generator regression test | **Corrected; numerical constraints documented** (LIM-52, LIM-53) |
| LAB-M2-010 Silently ignored arguments | Medium | Yes: periodic + `--noise`, cross-spectral + `--noise`, aperiodic + `--period`, impulse + `--beta` all exit 0 with the argument ignored | No per-mode argument table | `SUPPORTED` table; `UNSUPPORTED_ARGUMENT`; supplied and applied settings recorded; periodic `--noise` implemented | 11 CLI tests | **Corrected** |
| D6 (OWNER-020) | — | — | — | Both methods reported where applicable, with validity range, modulus, absolute status, resolution note and (IR ramp, periodic) wrap sensitivity; both arrays saved | CLI tests above; LAB-TF-031, -033 | **Implemented** |

Procedure steps 1–12 of the authorisation document are covered for every finding: reproduction (§2, `results/m2.1/corrective/reproduction_before_eec62d4.json`), root cause and design (§2), implementation (`6f4ccf3`), independent fixture (§2, references named per fixture), negative or mutation test (§1 table), before/after (§2 and `reproduction_after_6f4ccf3.json`), preservation of M1 and M2.1 tests (§4), evidence and configurations preserved (§5), new configuration version and hash (§5), residual limitations (§7), disposition (this table).

## 2. Findings in detail

Reproduction method for every finding: `scripts/review/m2_1_corrective_reproduction.py` runs the same probes against two source trees and writes JSON. "Before" = a worktree of `eec62d4` with configuration 2.0.0; "after" = `6f4ccf3` with 3.0.0, same machine, Python 3.13.18, NumPy 2.5.3, SciPy 1.18.1. The script only reads fields that exist in both versions and records "field absent" otherwise.

### 2.1 LAB-M2-001 — periodic group-delay ambiguity (High)

**Reproduction.** Periodic multisine, P = 4096, 3 warm-up periods, pure delays D = 37, 4133 (= 37 + P) and 8229 (= 37 + 2P):

| | Before (`eec62d4`) | After (`6f4ccf3`) |
|---|---|---|
| Phase-difference median, all three delays | 37.0 samples | 37.0 samples |
| IR-ramp median, all three delays | 37.0 | 37.0 |
| IR peak time | 37 | 37 |
| `absolute` / `modulus_samples` | field absent | **false / 4096** for both methods and for the IR peak (`peak_time_absolute: false`) |
| Aperiodic impulse record (32 768 samples), D = 20 000 | phase difference: **no value** (0 bins); IR ramp 20 000; N = 65 536 | both methods **20 000.0, absolute: true**; N = 131 072 |

**Root cause (mathematical limitation).** A periodic steady state is invariant under a shift of whole periods, so D, D + P and D + 2P produce identical analysed periods and therefore identical H (LAB-TF-026 checks bitwise equality of H across the three delays, max difference 0 against `exact_float_abs`). No estimator can separate them; the defect was that the result never said so. A second, related ambiguity: the phase-difference method resolves a per-bin step 2πτ/N only below `max_phase_step_rad` = π/2, i.e. |τ| < N/4. With the revision-1 aperiodic grid N = next_pow2(len x + len y), a delay inside the capture window could exceed 3N/4 and alias to D − N with no flag. LAB-TF-027 constructs this: len x = 1024, len y = 60 000, D = 50 000, N = 65 536 → the phase-difference value is **−15 536** (= D − N).

**Correction.**
- Every `GroupDelay` carries `absolute`, `modulus_samples`, `representative_range_samples` and an `ambiguity` record (basis, bin width, resolution note). Periodic and Welch results are never absolute (modulus = P, or the Welch segment). Aperiodic results are absolute only when the capture window [−len x, len y) lies inside the method's representative range.
- The aperiodic default grid is N = next_pow2(max(len x + len y, 4·max(len x, len y))), so both methods are absolute by default (LAB-TF-027: default N = 262 144 gives 50 000, absolute).
- IR peak times carry `peak_time_absolute` (periodic: false, with `peak_time_modulus_samples`).
- The IR ramp on periodic/Welch data reports its **wrap sensitivity**: the largest change of τ when samples beyond |t| = N/4 are moved by one period. This exposes time aliasing (see §2.9).
- CLI: metrics `group_delay_absolute`, `group_delay_modulus_samples`, `ir_peak_time_absolute`; a note says "known only modulo P samples; not an absolute latency".

**Independent references.** Construction (D mod P, D − N) and modular arithmetic; no analyzer output is used as a reference.

**After.** LAB-TF-026 (38 checks), LAB-TF-027 (9 checks) PASS on all platforms. Mutations "periodic delay reported as absolute" and "phase-difference range ignored" are caught.

**Residual.** The ambiguity is inherent (LIM-52). An absolute latency needs an aperiodic capture.

### 2.2 LAB-M2-002 — signed index for odd FFT lengths (Medium)

**Reproduction.** IR-ramp delay of a unit impulse at circular index m, by DFT length N:

| N, m | Before | After | Correct representative |
|---|---|---|---|
| 5, 2 | −3 | **2** | 2 |
| 7, 3 | −4 | **3** | 3 |
| 1001, 500 | −501 | **500** | 500 |
| 8, 3 | 3 | 3 | 3 |
| 8, 4 | −4 | −4 | −4 (documented midpoint convention) |

**Root cause.** `n[N//2:] -= N` places the boundary at ⌊N/2⌋; for odd N the last positive index (N−1)/2 becomes −(N+1)/2.

**Correction.** `centred_time_index(N)`: `t[(N+1)//2:] -= N`. Odd N is symmetric (−(N−1)/2 … (N−1)/2). For even N the sample at N/2 is equally +N/2 or −N/2; the convention −N/2 is kept and reported as `midpoint_sample` (with its energy fraction) in the IR-ramp ambiguity record.

**Independent reference.** `_centred_reference(m, N) = (m + N//2) % N − N//2` (modular arithmetic) and the DFT of a delayed impulse by direct evaluation of e^{−jωm}. LAB-TF-028 covers N = 5, 7, 1001, 4095, 8, 4096, 4800, impulses at both sides of the circular boundary, at 0 and at N − 1, and a periodic measurement with P = 1001, D = 500. LAB-TF-032 covers D = 2047, 2048 (−2048 by convention) and 1023 at P = 4096.

**After.** All PASS; mutation "eec62d4 signed index for odd N" is caught.

### 2.3 LAB-M2-003 — frequency-specific stationarity masking (High)

**Reproduction.** Unity device plus c·(q + 1)·cos(2π·300n/P), c = 0.0006, q the period index (P = 4096, 5 periods):

| | Before | After |
|---|---|---|
| Global period deviation | −51.9 dB (passes −40 dB) | −51.9 dB (unchanged, still reported) |
| Bin 300 | `valid`, H = 1.206 − 0.173j, error 0.269 vs the device gain 1 | **`non_stationary`**, no H |
| Bins flagged | 0 | 1 |

**Root cause.** The only stationarity test was the RMS deviation over all bins, which a strong stable component dominates.

**Correction (derivation in `MEASUREMENT_MATHEMATICS.md`).** For each excited bin, d_k = sqrt(mean_p |Y_p[k] − Ȳ[k]|²), judged against max(|Ȳ[k]|, f) with f = max|Ȳ| · 10^(response_null_db/20); bins above `max_period_deviation_db` (unchanged −40 dB) are masked `non_stationary`. The global check stays an ERROR. Diagnostics report the flagged count, the bins at the floor ("not assessable") and an evidence statement that variation identical in every analysed period, or slower than the analysed span, cannot be detected.

**Independent reference.** Construction: unity device, so every other valid bin must have H = 1 (checked against `tf_complex_rel`), and the same component held constant must stay valid (control).

**After.** LAB-TF-029 PASS; with the period-deviation limit disabled through an UNVALIDATED override the case FAILS. **Residual:** LIM-54.

### 2.4 LAB-M2-004 — periodic stimulus validation (High)

**Reproduction (CLI).**

| Stimulus | Before | After |
|---|---|---|
| Stream, first period at half amplitude, unity device | **exit 0, median \|H\| = 2.0** | exit 2, `STIMULUS_NOT_PERIODIC` |
| Well-formed stream | exit 0, \|H\| = 1.0 | exit 0, \|H\| = 1.0 |
| Declared period 2000 for a 2048-sample periodic stream | exit 2, `LENGTH_MISMATCH` (by accident of length) | exit 2, `STIMULUS_NOT_PERIODIC` |

**Root cause.** The CLI passed `x[:period]` to the estimator; nothing checked that the stream was periodic, complete, or matched the capture.

**Correction.** `transfer.validate_periodic_stimulus(x, P, capture_length)`: x is either one period (template) or the complete played stream — a whole number of periods, each equal to the first within `max_stimulus_period_deviation` (1e-6 of the stimulus peak), as long as the capture. Errors: `STIMULUS_NOT_PERIODIC` (wrong period, incomplete period, inconsistent amplitude or phase) or `LENGTH_MISMATCH`. The CLI records which contract was met (`settings.applied.stimulus_contract`).

**Tests.** LAB-TF-N06 (template and stream accepted; half-amplitude period, period 2000, period 1024, incomplete period, one-sample phase shift, stream/capture length mismatch rejected). CLI: template and full stream give bitwise-identical H; five malformed stimuli give the expected codes. Mutation "periodic stimulus taken as its first period, unchecked" is caught.

### 2.5 LAB-M2-005 — linearity evidence integrity (High)

**Reproduction.** tanh device (strongly nonlinear):

| | Before | After |
|---|---|---|
| CLI, capture file given as `--repeat`, primary files as level evidence | exit 0, **`lti_consistent`** | exit 2, `INVALID_EVIDENCE` |
| Library `assess(repeat=(e, e), level=(e, e))` | **`lti_consistent`** | `insufficient_evidence` |

**Root cause.** The assessment compared estimates without checking that the evidence was evidence: identical stimuli passed as a level test, an identical capture passed as a repeat, and a deviation of `None` (no common bins) counted as "exceeded", so insufficient evidence became `time_varying` or `level_dependent`.

**Correction (linearity r2).**
- Every test has a status. `evaluated`; `rejected` (different grids; level stimulus not a scaled copy, residual r = ‖x_b − g x_a‖/‖g x_a‖ > `max_stimulus_shape_deviation` = 1e-4 with g = ⟨x_a, x_b⟩/⟨x_a, x_a⟩; level difference |20 log10|g|| < `min_level_difference_db` = 6 dB); `insufficient` (no common valid bin, or coverage < `min_common_coverage` = 0.9); `unverified` (level stimuli not supplied; repeat bit-identical to the primary).
- Only `evaluated` tests support a classification. Order: time_varying > level_dependent > lti_consistent (repeat **and** level evaluated) > `insufficient_evidence` > not_evaluated. A level-dependent result without an evaluated repeat carries a caveat.
- Measured levels (dBFS RMS), gain and level difference are recorded; declared levels are kept separately.
- CLI: the capture file as its own repeat → `INVALID_EVIDENCE`; any rejected evidence → `INVALID_EVIDENCE` with the reasons; evidence estimates are computed on the primary grid; file hashes of the evidence are recorded, including whether the repeat's content equals the capture's.

**Tests.** LAB-TF-N07 (17 checks: identical stimuli, reshaped stimulus, different grids rejected; no stimuli and bit-identical repeat unverified; no common band insufficient; genuine evidence → `level_dependent` with a measured level difference of 20 log10(0.1) dB). CLI: 5 tests. Regressions: `test_bit_identical_repeat_estimate_is_not_time_invariance_evidence`, `test_no_common_band_is_insufficient_not_time_varying` (eec62d4: `time_varying`). Mutations: stimulus check removed; level-difference and shape thresholds disabled.

**Residual.** LIM-57 (bit-identical repeats, decision D8), LIM-58 (exact scaled copies only).

### 2.6 LAB-M2-006 — contradictory report classifications (Medium)

**Reproduction.** Before: `measurements.applicability.classification` = `lti_consistent`, metric `applicability` = `lti_consistent`, `measurements.transfer.applicability` = **`not_evaluated`**. After: all three equal (`insufficient_evidence` for the same probe).

**Root cause.** `est.summary()` was serialised before `linearity.assess` set `est.applicability`.

**Correction.** The assessment runs before any summary or artifact is written. Every artifact carries `interpretation` and `diagnostic_only`; metrics `result_interpretation` and `diagnostic_only` are added; a time-varying result gets the first note "DIAGNOSTIC ONLY: …" in JSON and HTML.

**Tests.** `test_classification_is_identical_in_json_metrics_artifacts_and_html` (tanh, `level_dependent` everywhere, no `not_evaluated` in the HTML results), `test_time_varying_result_is_diagnostic_only_everywhere` (2 Hz LFO device).

### 2.7 LAB-M2-007 — truncation detection (High)

**Reproduction (the review's counterexample).** Main path 1.0, capture 200 000 samples, echo 0.0005 at n = 195 000:

| | Before | After |
|---|---|---|
| Tail RMS re peak | −106.0 dB (passes −100 dB) | −106.0 dB (still reported) |
| Tail peak re peak | −66.0 dB (not judged) | −66.0 dB > −100 dB → failed criterion |
| Estimate | **accepted** | ERROR `CAPTURE_TRUNCATED` |

**Root cause.** The tail RMS dilutes an isolated arrival by the tail length (20 log10(g/√n_tail)).

**Correction.** Three statistics of the tail, each with a limit: RMS (unchanged), peak (`capture_tail_peak_max_db` = −100 dB) and the largest RMS over `tail_window_samples` (256) windows. With a noise capture each is compared with the same statistic of the noise capture's final window (`tail_above_noise_max_db` = 6 dB for the RMS values, `tail_peak_above_noise_max_db` = 6 dB for the peak). A noise capture that is digitally silent over the final window falls back to the peak-referenced rule (recorded). A capture-convergence diagnostic reports max|H(full) − H(without the tail)|/max|H|. Every result states that a finite capture cannot prove there is no later echo.

**Tests.** LAB-TF-N08 (closed-form tail RMS and peak checked; peak criterion named; estimate refuses). LAB-TF-N09: a 256-sample, 4σ tone burst near the end of a noisy capture passes the whole-tail RMS (0.3 dB above noise) and the tail peak, and is caught only by the short-window RMS. Mutations: tail-peak limit disabled; short-window statistic replaced by the whole-tail RMS.

**Residual.** LIM-55: passing never proves the absence of later echoes; with equal RMS and peak limits the short-window RMS adds nothing in the peak-referenced rule (it matters with a noise reference).

### 2.8 LAB-M2-008 — invalid-bin IR reconstruction (High)

**Reproduction.** Identity device plus an 18 kHz Gaussian-windowed burst at n = 500 (σ = 50 samples), the burst also supplied as the noise-only capture:

| | Before | After |
|---|---|---|
| Burst 0.03: bins masked `low_snr` | 501 (N = 32 768) | 1003 (N = 65 536) |
| Raw IR at t = 500 | 0.0300 (−30.5 dB), no trust information | 0.0300, raw trust floor 0.30 (masked content 0.0305; noise-IR floor × 10^(20/20)) → **not trusted** |
| Validated IR at t = 500 | — | 0.0016 |
| **Burst 2.0 (stronger than the direct path)** — reported IR peak | **t = 500, value −2.0 (the interference)** | **t = 0, value 0.952** (validated reconstruction), raw peak flagged below its trust floor |

**Root cause.** The raw regularised IR was the only reconstruction and its peak was reported; masked-bin content had no time-domain bound.

**Correction (reconstruction policy, derivation in `MEASUREMENT_MATHEMATICS.md`).** Zeroing masked bins was investigated rather than adopted blindly: it convolves the response with the masking kernel k_M = IDFT(M). Both reconstructions are therefore kept and quantified:
- raw h = IDFT(H_reg) (revision 1, unchanged, saved as `ir_raw`);
- validated h_v = IDFT(H_reg·M) (saved as `ir_validated`); its masking ringing is the kernel's peak sidelobe, reported (`masking_kernel_peak_sidelobe_db`);
- invalid-bin contribution c = h − h_v (saved); max|c| is the raw IR's trust floor, its energy ratio is reported;
- with a noise capture, the noise spectrum through the same reconstruction gives the noise-IR floors of raw and validated; a feature must exceed them by `min_snr_db` (20 dB) to be trusted; each valid bin's residual noise is ≤ 10^(−20/20) of |H| (statistical);
- regularisation bias on valid bins (unchanged);
- the reported peak (time, value) comes from the validated reconstruction; the raw peak is reported beside it with `raw_peak_above_trust_floor`.
The validated peak value 0.952 (instead of 1.0) is the band-limiting effect of removing the masked 18 kHz band; it is visible in the artifacts and the kernel sidelobe.

**Independent reference.** LAB-TF-030: identity device, multisine with bins 400–599 unexcited; the validated IR equals the direct cosine synthesis (no FFT) of the masked, regularisation-weighted spectrum at t = 0, 1, 2, 10, 100, 1000 and P/2 within `ir_abs`.

**Tests.** LAB-TF-N10 (both burst amplitudes: masking, trust floors, reported peak at t = 0, raw = validated + contribution within `ir_abs`, raw peak of the strong burst flagged). Mutation "raw IR peak reported instead of the validated one" is caught. **Residual:** LIM-56 (statistical noise floor; no echo detection until M2.2).

### 2.9 LAB-M2-009 — boundary coverage (Medium)

**Coverage added** (all PASS on all platforms; no tolerance widened):

| Requirement | Fixture |
|---|---|
| Odd, even and non-power-of-two FFT lengths | LAB-TF-028 (N = 5, 7, 1001, 4095, 8, 4096, 4800); LAB-TF-031 (P = 1001, 4095, 4800, 3000, RBJ peaking, full response/phase/group-delay checks) |
| Circular boundaries | LAB-TF-028 (both sides of ⌈N/2⌉, 0 and N−1) |
| Delays near N/2 | LAB-TF-032 (D = 2047, 2048, 1023 at P = 4096; phase difference correctly absent beyond P/4); LAB-TF-028 (P = 1001, D = 500) |
| Near-Nyquist bins | LAB-TF-032 (RBJ high-pass 15 kHz, last 9 bins up to Nyquist, Nyquist bin valid) |
| Short and long captures | LAB-TF-034 (256 and 2^18 samples, one-pole low-pass, both methods absolute) |
| Several sample rates | LAB-TF-031 (44.1, 96, 192 kHz; group delay in seconds = D/Fs) |
| High Q, sharp phase, severe nulls | LAB-TF-033 (RBJ peaking Q = 30 +12 dB, all-pass pole radius 0.999, RBJ notch Q = 50) |

**Defects and constraints found.**
- **F3 (defect, fixed):** `multisine_components` treated bin ⌊P/2⌋ as a Nyquist bin for odd P (phase 0, mean square A² instead of A²/2). P = 1001 gave RMS 0.24975 instead of 0.25 (before) → 0.25 (after). No existing fixture used an odd period. Regression test `test_odd_period_multisine_has_the_requested_rms_and_no_false_nyquist_bin`.
- **IR-ramp time aliasing (constraint, now reported):** on periodic data the IR ramp is exact only for a response that decays within the buffer. Measured errors against the closed form, with the new self-reported wrap sensitivity:

| Device, P | Closed-form \|h(P/2)\| | Actual IR-ramp error (samples) | Reported wrap sensitivity |
|---|---|---|---|
| RBJ peaking 1 kHz Q 1.41, P = 1001 | 3.6e-9 | 2.8e-5 | 0.12 |
| same, P = 3000 / 4095 / 4800 | < 1e-23 | 3.0e-11 / 2.8e-11 / 3.2e-11 | 3.1e-8 / 5.6e-11 / 7.6e-11 |
| RBJ peaking Q 30, P = 4096 | 7.6e-5 | 27.7 | 366 |
| All-pass r = 0.999, P = 4096 | 5.2e-4 | 1075 | 1832 |
| RBJ notch Q 50, P = 4096 | (rings at the null) | 0.0047 | 9.0 |

  The fixtures decide by construction (closed-form decay) whether the ramp may be held to its 1e-6 bound; where it may not, they check that the analyzer flags it (sensitivity above the bound) and that the flag covers the actual error. The phase-difference checks carry accuracy there.
- **IR-ramp rounding near unit-circle zeros (constraint, LIM-53):** with the new aperiodic grid (N = 2^17) LAB-TF-011's notch would fail its unchanged 1e-6-sample ramp bound (1.28e-6) because a bin falls 0.12 Hz from the zero, where |H| is −58 dB; on its documented grid N = 2^16 the worst bin is 0.24 Hz away (−52 dB) and the error is 1.10e-7. At matching frequencies both grids agree (2.05e-10 at 1004.88 Hz). LAB-TF-011 therefore keeps its documented grid (`n_fft = 2^16`, per the fixture's `L_IMP` definition); the tolerance was **not** widened. Evidence: `results/m2.1/corrective/notch_grid_probe.json`.

### 2.10 LAB-M2-010 — silently ignored arguments (Medium)

**Reproduction.** Before: periodic + `--noise`, cross-spectral + `--noise`, aperiodic + `--period`, impulse + `--beta` all exit 0 with the argument ignored and no record. After: cross-spectral + `--noise`, aperiodic + `--period` and impulse + `--beta` exit 2 `UNSUPPORTED_ARGUMENT` naming the option and why; periodic + `--noise` is **implemented** (per-bin SNR of the period mean against mean_p|N_p|²/M) and recorded.

**Per-mode table** (`transfer_cmd.SUPPORTED`):

| Option | aperiodic | impulse | periodic | cross-spectral |
|---|---|---|---|---|
| `--period` | rejected | rejected | required | rejected |
| `--noise` | applied | applied | **applied (new)** | rejected (coherence mask) |
| `--repeat`, `--level-*` | applied | applied | applied | applied |
| `--beta` | applied | rejected (no deconvolution) | applied | rejected (no IR) |
| `--sweep-harmonics` | applied (opt-in, OWNER-018) | rejected | rejected | rejected |
| `--group-delay-method` | applied | applied | applied | applied |

Every report records `measurements.settings.supplied` and `.applied` (mode, n_fft, group-delay method and its source, period, noise-reference use, β, evidence used, periodic stimulus contract).

**Tests.** 9 parametrised rejections, `test_periodic_noise_is_applied_and_recorded`, `test_supplied_and_applied_settings_are_recorded`.

## 3. Derivations and independent references

The mathematics of every correction is in `docs/MEASUREMENT_MATHEMATICS.md`, section "Corrective actions (method revisions 2)". References used by the new fixtures, none of which call the analyzer under test:
- construction (pure delays, D mod P, D − N, unity devices, scaled stimuli, closed-form tail statistics 20 log10 g and 20 log10(g/√n));
- modular arithmetic for the signed index; direct evaluation of e^{−jωm};
- `dsp_lab.reference.transfer` (NumPy and standard library only): `rational_response`, `rational_group_delay`, `onepole_lowpass_*`, RBJ coefficients;
- direct cosine synthesis (no FFT) for the masked reconstruction (LAB-TF-030).
The independence tests (`tests/analytic/test_transfer_reference.py`) still pass: analyzers import neither references nor processors.

## 4. Changes to existing tests and fixtures

Existing identifiers are retained (OWNER-017). Every change below is required by a corrected behaviour; no tolerance, expected value or check was removed or relaxed.

| File / case | Change | Reason |
|---|---|---|
| LAB-TF-011 (`cases_m2_1.tf_notch`) | Analysed with `n_fft = 2^16`, the grid documented in the fixture definition (`L_IMP` comment) | LAB-M2-001 doubled the default aperiodic grid; see §2.9 (LIM-53). Numbers identical to `eec62d4` |
| LAB-TF-024 | Repeat capture gets an independent Gaussian noise realisation (RMS 1e-9, seed 20261130); level stimuli supplied | A bit-identical re-render is no longer accepted as a repeat (LAB-M2-005). Expected classifications unchanged |
| LAB-TF-025 | Level stimuli supplied | Level evidence now needs its stimuli (LAB-M2-005). Expected classifications unchanged |
| `aperiodic_run`, `_biquad_body` | Optional `n_fft` parameter | For LAB-TF-011 |
| `test_transfer_cli.py::test_repeat_and_level_evidence_classify_an_lti_device` | Repeat WAV gets independent noise (1e-6) | Same as LAB-TF-024 |
| `test_transfer_cli.py::test_aperiodic_sweep_report_artifacts_and_accuracy` | Expects configuration 3.0.0 | Default moved (D7) |
| `test_transfer_mutations.py::_no_padding` | `n // 8` instead of `n // 2` | The default N is now ≥ 4·max(len x, len y); `n // 2` no longer drops below len x + len y, so the mutation would not inject the bug |
| `test_measurement_config.py` | Default test renamed to 3.0.0 (still loads 1.0.0 and 2.0.0 with their hashes); `RELEASED` gains 3.0.0; case-module list gains `cases_m2_1_ca.py` | Default moved; new fixtures scanned for literal tolerances |
| `test_config_cli.py` | Default marker `* 3.0.0`; 2.0.0 listed; verify includes 3.0.0 | Default moved |

**Numeric effect on the existing M2.1 cases** (Linux CI, `eec62d4` vs `6f4ccf3`, `results/m2.1/corrective/lab_case_diff_eec62d4_vs_6f4ccf3_linux.json`): all 30 existing M2.1 cases PASS before and after, no verdict change. Aperiodic cases now run on the finer default grid, so their measured values changed at the rounding level (for example LAB-TF-004 complex error 1.96e-14 → 1.97e-14). **The derived phase-difference implementation bound `tf_phase_rad / dw` depends on the grid:** with Δω halved, its value in samples doubles (LAB-TF-004: 0.0104 → 0.0209 samples; the measured values are about 1e-10). The configured key `tf_phase_rad` (1e-6 rad) and the formula are unchanged; this is reported so the reviewer can judge it. The M1 cases are unaffected: on one machine, the code of `eec62d4` and `6f4ccf3` give identical values for all 296 measured values of the 65 M1 cases under 1.0.0 (`m1_values_same_machine_eec62d4_vs_6f4ccf3.json`); differences between the two Linux CI runs at the 1e-16 level therefore come from the runner hosts.

**Failures met during development** (all resolved before the final commit; none in CI):
- LAB-TF-011 IR-ramp bound on the new grid → investigated (§2.9), fixture kept on its documented grid.
- First draft of LAB-TF-031/033 held the IR ramp to its bound on time-aliased responses (errors 2.8e-5 to 1075 samples) → diagnosed as time aliasing; wrap-sensitivity self-report added and the fixtures check it instead (§2.9).
- First draft of LAB-TF-N09 (3σ burst): short-window ratio 5.92 dB, just under the 6 dB limit → fixture amplitude raised to 4σ (the limit was not changed).
- Silent final window of a noise capture raised `BAD_ARGUMENT` in the new truncation rule → fallback to the peak-referenced rule, recorded in the result.
- The literal-tolerance scan flagged `2π/N` written inside two tolerance bounds → moved outside the bound expression.

## 5. Configuration 3.0.0 and compatibility

- File `src/dsp_lab/configs/measurement-config-3.0.0.json`; canonical-JSON SHA-256 **`4d73289714cd22e62bfa89199d944d91afbf4a509e7dc66020042d91f5e5f0cd`** (recorded in `index.json` and in the frozen test record; `dsp-lab config verify` OK on all platforms).
- Strict superset of 2.0.0: every 2.0.0 value identical (`test_config_3_0_0_is_a_strict_superset_of_2_0_0`). Seven new keys, all provisional engineering judgement with written justification (`docs/MEASUREMENT_CONFIGURATION.md` "Version 3.0.0"): `capture_tail_peak_max_db` −100, `tail_peak_above_noise_max_db` 6, `max_stimulus_period_deviation` 1e-6, `min_level_difference_db` 6, `max_stimulus_shape_deviation` 1e-4, `min_common_coverage` 0.9, `tail_window_samples` 256. **No analyzer tolerance was added or changed.**
- Major version because the new keys are required (`REQUIRED_FROM_MAJOR[3]`); under 2.0.0 the corrected transfer methods stop with `CONFIG_INVALID` rather than run with hidden defaults (`test_transfer_methods_need_configuration_3_0_0`).
- 1.0.0 and 2.0.0 files, hashes and approvals (OWNER-004, OWNER-015/016) are unchanged. Historical results and evidence (`ci-evidence/`, `results/m1`, `results/m2.1` before this work) are untouched; new evidence is in new files only.
- **Default.** `index.json` default is 3.0.0 on `development/m2-advanced`, pending owner decision **D7** (§9). There is no approval entry for 3.0.0 (`test_config_3_0_0_awaits_owner_approval_and_2_0_0_approval_is_unchanged`).
- Report schema `dsp-lab.report/2` unchanged (OWNER-019). New fields are additive inside `measurements`; report limitations gain four corrective-action statements under 3.0.0.

## 6. Files and commits

| Commit | Content |
|---|---|
| `1975d68` | Review archived verbatim; engineering approvals register row 4; owner decisions cite the archive |
| **`6f4ccf3`** | All corrections, fixtures, tests, configuration 3.0.0, documentation (`[evidence]`) |
| `987e7e2` | CI evidence of run 46512999470 (bot commit) |
| (this commit) | This report; after-evidence and comparison files in `results/m2.1/corrective/`; the review script `scripts/review/m2_1_case_diff.py` (reads reports only) |

Source: `analysis/transfer.py`, `analysis/impulse.py`, `analysis/linearity.py`, `runner/transfer_cmd.py`, `signals/generators.py` (F3), `config.py`, `errors.py` (`STIMULUS_NOT_PERIODIC`, `INVALID_EVIDENCE`, `UNSUPPORTED_ARGUMENT`), `reporting/report.py`, `configs/index.json`, `configs/measurement-config-3.0.0.json`, `runner/cases_m2_1.py`, new `runner/cases_m2_1_ca.py`. Tests: new `tests/integration/test_transfer_cli_corrective.py`, `tests/negative/test_corrective_mutations.py`; changes in §4. Scripts: `scripts/review/m2_1_corrective_reproduction.py`, `m2_1_notch_grid_probe.py`, `m2_1_case_diff.py`. CI: step label only. Documents: `MEASUREMENT_MATHEMATICS.md`, `MEASUREMENT_CONFIGURATION.md`, `LIMITATIONS_REGISTER.md` (LIM-52…60), `CHANGELOG.md`, `M2_IMPLEMENTATION_PLAN.md` (§8a), `TEST_INVENTORY.md` (regenerated), `governance/OWNER_DECISIONS.md` (pending D7, D8).

## 7. Residual limitations

New: **LIM-52** (delay ambiguity is mathematical; wrap sensitivity reported, not thresholded), **LIM-53** (IR-ramp rounding near unit-circle zeros depends on grid proximity), **LIM-54** (per-bin stationarity sees only variation within the analysed span), **LIM-55** (a finite capture cannot prove there is no later echo), **LIM-56** (statistical IR noise floors; no echo detection), **LIM-57** (bit-identical repeats unverified), **LIM-58** (level evidence must be an exact scaled copy), **LIM-59** (revision 2 needs 3.0.0; default pending D7), **LIM-60** (noise reference applies to the primary capture only). Still open from M2.1: LIM-40 (provisional thresholds, OWNER-016), LIM-41 (sweep harmonic test noise-sensitive, opt-in), LIM-42 (phase-difference discretisation), LIM-43, LIM-44, LIM-45, LIM-46 (no uncertainty), LIM-47 (synthetic captures only), LIM-48, LIM-49. All validation remains synthetic; no product, plugin or hardware was measured.

## 8. Raw artifacts

In `results/m2.1/corrective/`:
- `reproduction_before_eec62d4.json`, `reproduction_after_6f4ccf3.json` — every probe, both code versions;
- `notch_grid_probe.json` — LAB-TF-011 on both grids;
- `lab_case_diff_eec62d4_vs_6f4ccf3_linux.json` — check-by-check comparison of the CI lab runs;
- `m1_values_same_machine_eec62d4_vs_6f4ccf3.json` — all M1 measured values from both commits on one machine.
In `ci-evidence/run-46512999470-6f4ccf3…/`: per platform `pytest.log`, `pytest-junit.xml`, `validate-lab.json`, `validate-lab.log`, `config-verify.txt`, `config-equivalence.json`, `config-1.0.0-vs-default.json`, `environment.json`, `pip-freeze.txt`, lock and licence checks, `exit-codes.txt`; `comparison/cross_platform_comparison.{json,md}`; `MANIFEST.json`. CI workflow artifacts (90 days): run 46512999470.

## 9. Outstanding decisions

For the product owner (recorded as pending in `docs/governance/OWNER_DECISIONS.md`):
- **D7** — approve configuration 3.0.0 as the M2 development default, with its new validity settings accepted provisionally (as OWNER-016 for 2.0.0). Recommended: approve; the corrected methods cannot run under 2.0.0.
- **D8** — whether a bit-identical repeat with declared provenance (deterministic offline re-render) may count as time-invariance evidence. Recommended: not now (keep `unverified`).

For the independent reviewer:
- whether keeping LAB-TF-011 on its documented grid (§2.9, LIM-53) is acceptable, or a per-bin IR-ramp error estimate should be required;
- whether the grid-dependent derived bound `tf_phase_rad / dw` (§4) should be pinned to a fixed value in samples;
- whether the IR-ramp wrap sensitivity should become a rejection criterion with a configured threshold (LIM-52);
- formal acceptance of M2.1 and authorisation of M2.2.

## 10. Reproduction

```bash
git checkout 6f4ccf376869435dfa66a718498e7e9728d60a3d
scripts/bootstrap.sh                                   # hashed locks, Python 3.13.17
.venv/bin/python -m pytest                              # 661 passed
.venv/bin/python -m dsp_lab validate-lab --out-dir /tmp/lab   # 109/109 PASS, configuration 3.0.0
.venv/bin/python -m dsp_lab config verify               # 1.0.0, 2.0.0, 3.0.0 OK

# before/after probes (old tree as a worktree)
git worktree add /tmp/old eec62d40aea5db2a90006b8b028a0a83b40bcadb
PYTHONPATH=/tmp/old/src .venv/bin/python scripts/review/m2_1_corrective_reproduction.py --label before --out before.json
PYTHONPATH=src          .venv/bin/python scripts/review/m2_1_corrective_reproduction.py --label after  --out after.json
PYTHONPATH=src .venv/bin/python scripts/review/m2_1_notch_grid_probe.py --out notch.json
.venv/bin/python scripts/review/m2_1_case_diff.py OLD/validate-lab.json NEW/validate-lab.json --out diff.json

# single cases
.venv/bin/python -m dsp_lab validate-lab --select LAB-TF-026 LAB-TF-N10 --json /tmp/sel.json
```

Development stops at this checkpoint: no merge into `main`, the `v0.2.0-m1` tag untouched, no other repository modified, M2.2 not started.
