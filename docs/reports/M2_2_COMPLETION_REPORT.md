# M2.2 completion report: secondary paths and residual echoes

| | |
|---|---|
| Authorisation | "DSP-LAB — M2.1 Acceptance and M2.2 Development Authorisation" (2026-12-01), archived verbatim as `docs/governance/reviews/2026-12-01_8_M2_1_ACCEPTANCE_M2_2_AUTHORISATION.txt` (`a6c2f25d…d888`), register row 7. The later checkpoint document 9 was written from an older repository state; the owner confirmed document 8 as authoritative (document 10, register rows 8 and 9). |
| Branch | `development/m2-advanced`; nothing merged into `main` (`0195b44` unchanged); no tag created or pushed |
| Source state reviewed | **`src/` tree `aa59095f9cc39e6f0838244f1f99def16591eec9`**, frozen at `ece4cb7` and recorded at the freeze commit **`3186c7699c3adf25abf301b265c704418ba247fc`**; unchanged at every later commit (only scripts, tests inventory, results and documents follow) |
| Configuration | 4.0.0 remains the default. **5.0.0** (`199dcff0b42fc6e561c65090a0aee332a75b24509ccf8dc990df435ebe8c41f4`): candidate, strict superset of 4.0.0, frozen for the held-out validation, **not approved** |
| Method | `impulse.secondary-paths` revision 1 (new). M1 and M2.1 method revisions unchanged |
| Status | **Stopped at the M2.2 independent engineering review checkpoint.** Not self-accepted. M2.3 not started; no M3 work; no product repository touched |

## 1. Summary

- A secondary-path analyzer that models arrivals through the **combined kernel K = M·W**, detects them against **noise-dependent thresholds**, keeps **observation, estimate, interpretation and physical cause** apart, classifies **ambiguous** content instead of forcing a class, withholds **trust** with reasons, and preserves the raw, observed, model, residual, threshold and noise arrays.
- **28 lab cases** (LAB-SP-001…025, N01…N03) cover the 22 mandatory fixture classes with **398 checks**. They pass locally (145 cases and 1282 checks in all; pytest 787 passed) and on macOS, Windows and Linux in CI (§9).
- **Detection statistics with a frozen held-out set.** Calibration used seed root 2026120101 (three runs, all kept). Four calibration findings were fixed before the freeze. The freeze then fixed:
  - the thresholds, configuration, analyzer, fixtures, seeds and ten acceptance criteria, at `ece4cb7`;
  - the committed freeze record, `3186c76`.

  The held-out set (root 2026120199) was then run **once**. All ten pre-registered criteria pass:
  - **1/1800** echo-free responses with a false secondary arrival (0.056 %, CI95 0.0014–0.31 %);
  - direct detection agrees with the closed-form probability at every level;
  - sweep detection at a/σ ≥ 8 is 159/160.
- **Regression.** Every M1 and M2.1 check and measured value is identical under 5.0.0 and the default, and identical to the accepted M2.1 baseline implementation `7349a3c` (same-runner re-run in CI).
- **Found after the freeze and not fixed (the held-out set is spent):**
  - F-M2.2-5: the kernel-model term masks echoes under the sidelobes of a narrow-band main path;
  - several characterisation misses.

  All are listed in §8.5 with a proposed corrective plan that would need a new independent validation set.

## 2. Commit inventory

| Commit | Kind | Content | CI |
|---|---|---|---|
| `dbfd977` | governance, test, scripts | M2.1 acceptance archived; immutable M2.1 baseline (manifest, regression test, `--require-identical-measurements`) | 46552891758: **failure** on Linux (LAB-M2-015), kept |
| `4ae5dcd` | **source** | Analyzer, configuration 5.0.0, LAB-SP cases, CLI, tests, statistics script, CI steps | 46564198903: **failure** on Linux, same cause, kept |
| `4999d69` | test, scripts | LAB-M2-015 correction (evidence check reads committed content) | 46564374680 success |
| `bcbada3` | **source** | Calibration findings F-M2.2-1…3; criteria pre-registered | 46570507024 success |
| `1bd7993` | **source** | Calibration finding F-M2.2-4; mutation family; mathematics | 46573383382 success |
| `ece4cb7` | scripts, results, docs | Final calibration run 3; `freeze_record.py`; configuration docs | (pushed with `3186c76`) |
| `3186c76` | freeze record, test | `FROZEN_THRESHOLDS.json`; 5.0.0 hash added to `RELEASED` | 46624761693 success |
| `dd039f7` | results, governance | Held-out result; documents 9 and 10 | docs/results only (CI paths-ignore) |
| `8eab3f4` | scripts, results, docs | Failed-case replay, test inventory, limitations, completion report `[evidence]` | **46629162522 success**, evidence `9373c55` (§9) |

The commit message of `4ae5dcd` says "Python 3.12 venv". The local interpreter was CPython **3.13.18** (NumPy 2.5.3, SciPy 1.18.1). This was corrected in the message of `bcbada3`; the pushed history was not rewritten.

## 3. Mathematics

The full derivations are in `docs/MEASUREMENT_MATHEMATICS.md`, section "M2.2". In short:

- **Combined kernel (safeguard 1).**
  - h_v = h ⊛ κ, with κ = IDFT(K) and K = M·W.
  - An arrival is modelled as a·κ_d with κ_d = IDFT(K e^{−jωd}).
  - M and W are never applied as separate scalar corrections. Their combined time-domain effect (main lobe, sidelobes, pre-ringing, W's bias) is the arrival model.
  - LAB-SP-015 shows unbiased amplitudes at β = 1e-3. The mutation "W left out of the kernel" is caught.
- **Fit.**
  - Delay: maximise c(d)²/e(d), using Newton's method with a brentq safeguard.
  - Model selection between integer and fractional delays applies to full-band kernels only.
  - Arrivals are refined jointly by damped Gauss–Newton.
- **Pursuit and model.**
  - Arrivals are found by matching pursuit on r = h_v − model.
  - Clusters are classed as sparse or dense; a dense cluster (≥ 8 components) is summarised rather than decomposed.
- **Threshold θ(t).** θ(t) is the maximum of these terms:
  - noise z·σ(t), with z = Φ⁻¹(1 − P_FA/(2M));
  - numerical floor;
  - kernel model;
  - dense-region leakage;
  - ringing envelope;
  - CFAR background inside the main path's support;
  - main-path leakage outside it.
- **Noise σ(t).** An upper confidence bound (k = 3) from a noise reference, by one of three routes:
  - direct: RMS;
  - periodic: from bins;
  - aperiodic: 32-band profile.

  Without a reference, a robust MAD estimate is used.
- **Classes.**
  - Classes: `secondary_arrival`, `ringing`, `ambiguous`, `reconstruction_artifact`, `noise`.
  - Shape similarity s ∈ [0, 1] (F-M2.2-1).
  - Band-limited resolution width 2·hl (F-M2.2-3).
- **Layers (safeguard 3).** Each arrival has four layers:
  - observation;
  - estimate;
  - interpretation, including hypotheses;
  - physical cause, which is `not_established`, `consistent_with_declaration`, or `confirmed_by_comparison` (the last only through `compare_for_cause`).
- **Ambiguity (safeguard 2).** Content is ambiguous in these cases:
  - inside the −6 dB main lobe;
  - a single bump beside a sparse main path;
  - regrowth above the previous three peaks;
  - continuation of the ringing envelope;
  - shape similarity below 0.8;
  - within the resolution width;
  - not above the final threshold.

  None of these is forced into a physical class.
- **Raw data (safeguard 4).** The raw, observed (validated), model, residual, threshold, noise σ(t) and search arrays are preserved. observed = model + residual exactly (LAB-SP-025).

## 4. Fixture inventory (22 mandatory classes)

| # | Mandatory fixture | Case(s) | Expected result (independent reference) |
|---|---|---|---|
| 1 | Identity | LAB-SP-001 | One main arrival at 0; no secondary arrival, no ringing (direct, aperiodic, periodic) |
| 2 | Pure positive delay | LAB-SP-002 | 100 samples (integer, absolute) and 100.37 (fractional, ideal band-limited delay) |
| 3 | Single echo | LAB-SP-003 | 0.25 at 113: delay, amplitude, polarity, level, energy (construction) |
| 4 | Mandatory 0.02 echo at 37 | LAB-SP-004 | Detected and quantified in direct, aperiodic and periodic captures; the fixed −30 dB ratio rule misses it (mutation) |
| 5 | Multiple paths | LAB-SP-005 | 23: 0.5, 61: −0.25, 149: 0.1, 400: 0.01; every path |
| 6 | Positive/negative polarity | LAB-SP-006 | +0.1 at 50, −0.1 at 90 |
| 7 | Fractional delays | LAB-SP-007 (+002) | Main 10.3, echo 0.05 at 57.65 (relative 47.35) through ideal fractional delays |
| 8 | Overlapping arrivals | LAB-SP-008 | Full band 0.5 at 3 resolved. Band-limited: 0.5 at 1 and 0.5 at 3 ambiguous; 0.3 at 8 ambiguous (resolution width from \|IDFT(M)\|); 0.3 at 12 resolved |
| 9 | High-Q filters | LAB-SP-009 | RBJ peaking and lowpass Q 10: ringing characterised (decay from the pole radius), never an echo |
| 10 | All-pass | LAB-SP-010 | a = 0.999 and r = 0.995: ringing energy (1 − h0²)/h0². a = 0.45 band-limited: ambiguous, never secondary |
| 11 | Minimum-phase | LAB-SP-011 | 8 taps: every tap, ringing energies equal the tap sums. 5 taps band-limited, main arrival before t = 0: no secondary arrival |
| 12 | Linear-phase FIR | LAB-SP-012 | 63-tap Hann sinc: symmetric pre/post-ringing equal to the tap sums; no echo |
| 13 | Oversampling/SRC | LAB-SP-013 | 2× round trip, 127-tap lowpass: ringing, no echo |
| 14 | Masked bands | LAB-SP-014, N01 | Sweep 100 Hz – 10 kHz: kernel sidelobes modelled, not reported; masked-bin interference only in the raw reconstruction (`reconstruction_artifact`) |
| 15 | Regularised reconstruction | LAB-SP-015 | β = 1e-3: W in the kernel, amplitudes unbiased |
| 16 | Gaussian noise | LAB-SP-016 | Echo-free FP within the binomial bound of P_FA over seeded responses; detection consistent with theory |
| 17 | Coloured noise | LAB-SP-017 | AR(1) 0.95 with reference: FP bound; the 0.02 echo at 37 still detected |
| 18 | Quantisation noise | LAB-SP-018 | 16-bit TPDF capture: no false detection; echo at −60 dB detected |
| 19 | Periodic interference | LAB-SP-019 | 50 Hz hum and harmonics at −60 dB: no false detection; amplitude bound Σ hum |
| 20 | Silent | LAB-SP-020 | Not assessable; absent peak; no arrival invented |
| 21 | Time-varying | LAB-SP-021 | Strongly modulated echo refused (strict); untrusted otherwise |
| 22 | Circularly aliased | LAB-SP-022 | Echo at P + 37 reported at 37 modulo P (`delay_absolute: false`); untrusted when there is no quiet interval |
| + | Delayed parallel-path leakage | LAB-SP-023 | Dry leak at −40 dB matched to its declaration (`consistent_with_declaration`) |
| + | Cause only from independent evidence | LAB-SP-024 | `confirmed_by_comparison` only with a second measurement without the path |
| + | Raw data preserved | LAB-SP-025 | observed = model + residual exactly; raw ≠ validated where bins are masked |
| + | Configuration and argument errors | LAB-SP-N02, N03 | 4.0.0 refused (`CONFIG_INVALID`); invalid settings and arguments rejected |

Every expected value comes from the construction: tap lists, ideal delays, pole radii or closed-form energies. None comes from the analyzer itself. Justification strings are attached to every check (`cases_m2_2.J_*`).

**Detection limits are characterised, not assumed.**
- Pd versus a/σ, per capture mode (§8.3).
- Resolution: full band from 3 samples; 10 kHz band (β = 1e-3) from 8 samples (§8.4).
- Bandwidth dependence (§8.4).
- Threshold behaviour near strong arrivals (§8.5).

## 5. Measurement requirements: traceability

| Requirement (document 8) | Where | Evidence |
|---|---|---|
| Secondary arrival detection | `analyse` matching pursuit, classes | LAB-SP-003…007, 016–019; statistics |
| Arrival delay | Fractional fit, `delay_absolute` | LAB-SP-002, 007, 022; EST-2 |
| Relative amplitude and energy | `amplitude_rel`, `level_db_re_main`, arrival/cluster energy | LAB-SP-003, 005; EST-1 |
| Delayed parallel-path leakage | Declared paths | LAB-SP-023 |
| Pre- and post-ringing | Ringing record (energy, peaks, decay, T60, extent) | LAB-SP-009…013 |
| Noise-dependent thresholds | θ(t) terms (§3) | LAB-SP-016…019; FP family |
| Masking-kernel and regularisation artifact rejection | K = M·W model; `reconstruction_artifact` | LAB-SP-014, 015, N01; kernel/W mutations |
| Explicit trust classification | `trusted` + reasons | LAB-SP-020…022; R13-5 |
| Independent FP and FN assessment | Separate seeded families; independent phases | §8 |
| R13-1 kernel and regularisation in the model | `Kernel`, `kernel_for` | LAB-SP-014/015; `test_mutation_kernel_model_removed_is_caught`, `…regularisation_weight_ignored…` |
| R13-2 sidelobes never physical echoes | Kernel model + artifact class | LAB-SP-014, N01 |
| R13-3 distinct classes | Five classes; confusion summary in §8.6 | LAB-SP cases; statistics classes |
| R13-4 FP and FN independent | FP family vs FN family; calibration vs held-out | §8 |
| R13-5 diagnostic-only results preserved | Untrusted arrivals reported, never dropped | LAB-SP-021, 022 |

**Mutation tests.** Each mutation below makes `test_secondary_paths.py` fail:
- kernel model removed;
- W ignored;
- noise term disabled;
- fixed −30 dB ratio;
- biased noise reference;
- isolation rule removed;
- single-arrival ambiguity removed;
- time variance ignored;
- aliasing check removed;
- dense response decomposed;
- shape test disabled (F-M2.2-1).

The F-M2.2-2, F-M2.2-3 and F-M2.2-4 regression tests reproduce the original failure cases directly.

The statistical mutation family adds a noise reference biased 6 dB low: 82 extra false-positive responses out of 150, p = 2e-25.

## 6. Development findings during calibration (all before the freeze)

| ID | Found by | Defect | Correction | Regression test |
|---|---|---|---|---|
| LAB-M2-015 | CI 46552891758 | Baseline evidence test compared the CI workspace output (written into the committed `results/m1/linux-x86_64/`) | Check committed content (git HEAD) | `test_lab_m2_015_preservation_check_reads_commits_not_ci_output` |
| F-M2.2-1 | Calibration run 1 (19/21 FPs) | Shape statistic = energy of the strongest member ÷ cluster energy; opposite members cancel, so the all-pass dispersion residual scored 10.4 | Shape similarity ∈ [0, 1]; key renamed `min_arrival_shape_similarity` (0.8) | `test_f_m2_2_1_…`, LAB-SP-010 |
| F-M2.2-2 | Development check with the new minimum-phase family | Main arrival before t = 0 (unsearched), so no main cluster; the response was reported as a secondary arrival (−6.1 dB) | Anchor takes the searched cluster its lobe reaches | `test_f_m2_2_2_…`, LAB-SP-011 |
| F-M2.2-3 | Same | Kernel-shaped dispersion components 4–6 samples after a band-limited main path reported as secondary arrivals | Ambiguous within 2·hl (−20 dB half-width) of the main-path response; full band unaffected | `test_f_m2_2_3_…`, LAB-SP-008 (expectation changed: 0.3 at 8 now ambiguous, 0.3 at 12 resolved) |
| F-M2.2-4 | Calibration run 2 (response 1532) | Main-path residual below the CFAR threshold leaked through the kernel's band-edge sidelobe tail: 42 false arrivals 4600 samples later | Main-path leakage term outside the support; isolated arrival not above the final threshold → ambiguous; component limit removes trust | `test_f_m2_2_4_…` (regenerates response 1532) |

| Calibration run | Code | FP responses | Criteria |
|---|---|---|---|
| 1 | `4ae5dcd` | 21/1800 (1.17 %) | (criteria not yet pre-registered) |
| 2 | `bcbada3` | 7/1800 (0.39 %) | all PASS except MUT-1 (first design: mutations not exposable by echo-free data; redesigned before the freeze, §8.1) |
| 3 | `1bd7993` | 4/1800 (0.22 %) | all 10 PASS → frozen |

All runs are kept in `results/m2.2/statistics/`: `calibration-run1-4ae5dcd.json`, `calibration-run2-bcbada3.json` and `calibration.json`.

## 7. Configuration 5.0.0: values for owner approval

Thresholds, justifications and effects are given in `docs/MEASUREMENT_CONFIGURATION.md`, "Version 5.0.0". Proposed **false-positive target**: at most **1 %** of echo-free analysed responses report a false secondary arrival (P_FA = 0.01, union bound under Gaussian noise).
- Held-out: 0.056 %, upper CI95 bound 0.31 %.
- Calibration: 0.22 %.

The observed rate is below the target because the noise estimate is an upper confidence bound.

| Setting | Value | Evidence status |
|---|---|---|
| `false_alarm_probability` | 0.01 | Held-out FP-1…3 PASS |
| `noise_scale_upper_k` | 3 | A noise estimate 6 dB low is exposed (MUT-1) |
| `min_arrival_shape_similarity` | 0.8 | χ² argument; F-M2.2-1 fixture |
| `ringing_regrowth_margin_db`, `ringing_continuation_margin_db` | 6 dB | Fixtures LAB-SP-009…013; no held-out false positive attributable to ringing (the one false positive is a noise exceedance 3200 samples after the main path) |
| `min_quiet_fraction` | 0.05 | LAB-SP-022 |
| `numerical_floor_rel` | 1e-10 | Noiseless fixtures |
| `kernel_model_margin_db` | −40 dB | **A priori only.** Not exercised by any fixture (LIM-72). Its cost is visible in §8.5 (F-M2.2-5). Owner decision required |

**Effect on earlier methods: none.** No M1 or M2.1 analyzer reads the new keys. Every M1/M2.1 check and measured value is identical under 5.0.0 and the default (CI step, every platform). Promotion of 5.0.0 to default is **not** requested by this report as a matter of course; it is listed as decision D-M2.2-1.

## 8. Statistical detection evidence

### 8.1 Design (frozen)

The design is in `scripts/m2_2/detection_statistics.py` and is frozen by `results/m2.2/statistics/FROZEN_THRESHOLDS.json`:
- configuration hash;
- analyzer and script SHA-256;
- `src/` tree;
- fixture module hash;
- method revision;
- seed roots;
- the ten criteria verbatim;
- calibration evidence hash.

The held-out phase refuses to run on any mismatch. `freeze_record.py verify` confirmed the held-out result was produced at `3186c76` with the frozen `src/` tree and a clean working tree.

Families: FP (echo-free; 1500 direct + 300 sweep responses), FN (9 levels × 200 direct + 40 sweep), resolution (2 × 12 separations × 20), bandwidth (4 × 40) and mutations (2 × 150, paired).

Criteria FP-1…4, PD-1, PD-2, EST-1, EST-2, RES-1 and MUT-1 are defined in the script's `ACCEPTANCE`. One criterion changed before the freeze: MUT-1 was redesigned after calibration run 2 showed the first version could not be met (§6). Nothing changed after the freeze.

### 8.2 False positives (echo-free responses) — held-out

| Group | False-positive responses | Rate | CI95 |
|---|---|---|---|
| **All** | **1 / 1800** | 0.056 % | 0.0014 – 0.31 % |
| Direct | 1 / 1500 | 0.067 % | |
| Sweep (100 Hz – 10 kHz, β = 1e-3) | 0 / 300 | 0 | 0 – 1.22 % |
| White / coloured / hum / quantisation | 1/621, 0/600, 0/482, 0/97 | | |
| Identity / delay / linear-phase / peaking / all-pass / minimum-phase / oversampling | 0/266, 0/285, 0/254, 0/238, 0/262, 0/261, 1/234 | | |
| Analysis errors | 0 | | |

**The failed case:** response 856, direct, oversampling 2× round trip (167 taps), white noise σ = 5.3e-5. It had one false arrival at 3226.5 samples, −70.5 dB re main, 1.2 dB above the noise threshold. The noise method was the reference RMS. This is consistent with a noise exceedance.

Responses with ≥ 1 ambiguous entry: 211/1800 (11.7 %). Ambiguous entries are not claims and are not counted as false positives.

### 8.3 Detection probability (echo of known delay and polarity) — held-out

Delays were drawn uniformly over 5…1499 samples with random polarity.
- Direct: σ = 1e-3, threshold z = 4.71.
- Sweep: capture σ = 3e-4; a/σ is relative to the IR noise at the echo.

| a/σ | Direct detected (CI95) | Direct consistent with closed form | Direct level error rms | Sweep detected (CI95) | Sweep delay err rms | Sweep level err rms |
|---|---|---|---|---|---|---|
| 3 | 7/200 (1.4–7.1 %) | yes | 5.0 dB | 0/40 (0–8.8 %) | — | — |
| 4 | 39/200 (14–26 %) | yes | 2.7 dB | 3/40 (1.6–20 %) | 0.32 | 2.9 dB |
| 5 | 116/200 (51–65 %) | yes | 1.3 dB | 14/40 (21–52 %) | 0.39 | 1.6 dB |
| 6 | 176/200 (83–92 %) | yes | 1.2 dB | 30/40 (59–87 %) | 0.29 | 1.1 dB |
| 7 | 196/200 (95–99.5 %) | yes | 1.2 dB | 39/40 (87–99.9 %) | 0.26 | 1.1 dB |
| 8 | 200/200 (98.2–100 %) | yes | 0.97 dB | 40/40 (91–100 %) | 0.23 | 0.84 dB |
| 10 | 200/200 | yes | 0.91 dB | 39/40 | 0.17 | 0.64 dB |
| 15 | 200/200 | yes | 0.57 dB | 40/40 | 0.14 | 0.44 dB |
| 20 | 200/200 | yes | 0.50 dB | 40/40 | 0.09 | 0.31 dB |

- **Direct delay errors are 0:** integer delays are exact through model selection.
- **Level errors follow the first-order noise limit 8.69/(a/σ) dB.** EST-1's bound is 1.5× that limit. Values at a/σ ≤ 5 are inflated by selection bias: only noise-boosted echoes are detected.
- **PD-2:** pooled sweep at a/σ ≥ 8 is 159/160, CP lower bound 0.966 ≥ 0.95.

**Every miss at a/σ ≥ 7** (`heldout_failed_cases.json`):

| Mode | Nominal a/σ | Delay (samples) | a/σ against the analysis's noise bound | Explanation |
|---|---|---|---|---|
| Direct | 7 | 663, 304, 270, 1356 | 6.58 – 6.77 | Expected: Pd(7) = 0.975 predicts 5/200 misses |
| Sweep | 7 | 106 | 6.57 | Same |
| Sweep | 10 | **7** | 9.43 | **Not reported at all.** The echo is inside the resolution width and near the main path; the threshold there carries the kernel-model and background terms (LIM-68/69, F-M2.2-5) |

Misses at a/σ 3–6 are counted in the table above (expected by the detection probability).

### 8.4 Resolution and bandwidth — held-out

**Resolution** (two arrivals, 0.5 at separation s):
- Full band: s = 1, 2 ambiguous; from s = 3, 20/20 resolved within 1 % amplitude.
- 10 kHz band: s ≤ 7 ambiguous (resolution width); from s = 8, 20/20 resolved.
- No `secondary_arrival` had an amplitude more than 1 % wrong (RES-1).

**Bandwidth** (one echo at a/σ = 10, delay 20…999, sweep upper frequency f2):

| f2 | −6 dB / −20 dB half-width | Counted as detected | Delay err rms | Level err rms |
|---|---|---|---|---|
| 2.5 kHz | 6 / 9 samples | 31/40 | 0.39 | 0.54 dB |
| 5 kHz | 3 / 4 | 40/40 | 0.35 | 0.74 dB |
| 10 kHz | 1 / 2 | 40/40 | 0.20 | 0.78 dB |
| 20 kHz | 0 / 2 | 40/40 | 0.00 | 0.53 dB |

### 8.5 Failed cases found by the held-out set (no adjustment made)

The 9 bandwidth "misses" at 2.5 kHz fall into two groups (`heldout_failed_cases.json`):

1. **Delay error larger than the ±1-sample matching window (5 cases).** These echoes were reported as secondary arrivals 1.02–2.18 samples from the true delay: 925 → 926.12, 878 → 880.18, 585 → 583.76, 705 → 706.06, 854 → 855.02.
   - At 2.5 kHz the main lobe is 12 samples wide (−6 dB), so the delay precision at a/σ = 10 is of this order.
   - The matching window is part of the frozen script, so the "detected" count and the delay rms at 2.5 kHz (and 5 kHz in calibration: 1 case) understate both detection and delay error.
   - This is a characterisation defect of the statistics, not of the analyzer.
2. **Not reported at all (4 cases: d = 31, 60, 95, 121) — finding F-M2.2-5.**
   - A diagnostic replay of the same responses with the kernel-model term disabled detects 3 of them (60.32, 95.21, 120.97) and reports 31 as ambiguous. This was a diagnostic only; no threshold was changed.
   - Cause: the kernel-model term is −40 dB below the main path's kernel envelope. With a narrow-band kernel, the main path's sidelobes are still at about −50 dB re main 100 samples away, so the term (about −90 dB) exceeds the noise threshold (about −98 dB) and masks echoes of a/σ = 10 under the sidelobes.
   - The same mechanism explains calibration d = 54. Calibration d = 40 was not recovered by the diagnostic either.
   - The held-out sweep miss at a/σ = 10, d = 7 (§8.3) is the band-limited analogue near the main lobe.

**Classification:**
- F-M2.2-5 is a **confirmed detection limit caused by a threshold term whose value has no evidence (LIM-72)**. It is not a false-positive defect, and no pre-registered criterion fails.
- **Proposed corrective plan (not implemented; needs owner direction and a new independent validation set):**
  - Derive the kernel-model margin from the measured model accuracy, for example the fit residual of the main arrival itself, instead of a fixed −40 dB.
  - Or bound it by the noise threshold far from the main lobe.
  - Add a narrow-band fixture with an echo under the main path's sidelobes.
  - Widen the statistics' matching window to the kernel's −6 dB half-width.
  - Evaluate on a fresh seed root. The held-out root 2026120199 is spent and will not be reused for tuning.

### 8.6 Class summary (held-out; R13-3)

| True condition | secondary_arrival | ambiguous / ringing / not listed |
|---|---|---|
| Echo-free responses (1800) | 1 response | 211 responses with ≥ 1 ambiguous entry; all others no claim |
| Echo a/σ ≥ 8 (direct 800, sweep 160) | 800 / 159 | sweep: 1 not listed (d = 7) |
| Two arrivals, separation below the resolution width (full band 40, band-limited 140) | 0 | all ambiguous |
| Two arrivals, separation at or above the width (200 full band, 100 band-limited) | all, amplitude within 1 % | — |

### 8.7 Mutation sensitivity (held-out, paired)

- Noise reference biased 6 dB low: 82 of 150 responses gain false arrivals, none lose them (p = 2.1e-25). Exposed (MUT-1 PASS).
- Kernel-model term disabled: 4 extra, 0 fewer (p = 0.0625). Not exposed by echo-free data; characterisation only (LIM-72).

## 9. Cross-platform CI results

**Run 46629162522** at `8eab3f4` (`src/` tree `aa59095f…`, the frozen tree): success on every job. Evidence commit **`9373c55`** (`ci-evidence/run-46629162522-8eab3f48b1815d2bde4e6ac6079f3934eac06e5b/`). Every platform used CPython 3.13.17 (the reference), the hash-locked dependencies, and a clean working tree at `8eab3f4`.

| | macOS arm64 | Windows x64 | Linux x64 |
|---|---|---|---|
| pytest | 787 passed, 0 failed, 0 skipped | 787 / 0 / 0 | 787 / 0 / 0 |
| `validate-lab` (default 4.0.0, `1ea98024…`) | 145/145 PASS, 1282 checks | same | same |
| LAB-SP cases (pinned 5.0.0) | 28/28 PASS, 398 checks | same | same |
| M1 + M2.1 under 5.0.0 vs default | 884 checks, 0 changed; 599 measured values, max difference 0.0 | same | same |
| Same-runner regression vs `7349a3c` | 884 checks, 0 changed; 599 measured values identical | same | same |
| M1 under 1.0.0 vs default | 296 checks, 0 changed, max difference 0.0 | same | same |
| config verify, lock check, licence inventory | exit 0 | exit 0 | exit 0 |

**Cross-platform comparison** (same-revision mode): compatible.
- 1282 checks compared; 879 are bitwise identical.
- No verdict disagreement.
- The largest spread is 0.0111 of a tolerance, the same maximum as M2.1.

Earlier successful runs at the source commits are listed in §2. The detection statistics were run on Linux only (LIM-75).

## 10. Regression against the M2.1 baseline

| Check | Result |
|---|---|
| M2.1 baseline manifest (636 evidence files, committed content) | Unchanged (`test_m2_1_baseline.py`, every platform) |
| M1 and M2.1 cases under 5.0.0 vs the default, checks and measured values | Identical: local 884 checks, 599 numeric measurements, max difference 0.0; CI every platform |
| Same-runner re-run of `7349a3c` vs this code, every baseline check | Identical tolerance, expected value, verdict and measured value (CI step "Regression against the accepted M2.1 baseline", every platform since `4999d69`) |
| Configurations 1.0.0–4.0.0 | Files, hashes and approvals unchanged; 4.0.0 default |
| M1 test identifiers, M2.1 lab cases | All present. Changes to existing tests: the baseline evidence test (LAB-M2-015). The 1.0.0 CI selection excludes LAB-SP (pinned to 5.0.0) |

## 11. Known limitations

These are LIM-67 to LIM-76 in `docs/LIMITATIONS_REGISTER.md`:
- no-reference noise model;
- resolution;
- composite main paths;
- strong regularisation with coloured noise;
- linear-phase edge fragments;
- unexercised kernel-model term;
- cause only by comparison;
- coverage of the false-positive target;
- single-platform statistics;
- component limit.

Plus F-M2.2-5 (§8.5) and the matching-window characterisation defect (§8.5), proposed for the limitations register when the reviewer confirms them.

## 12. Outstanding owner decisions

| ID | Decision |
|---|---|
| D-M2.2-1 | Approve (or reject) the final values of configuration 5.0.0 and the 1 % false-positive target. Decide whether 5.0.0 becomes the default, or stays a pinned candidate used only by M2.2 analyses |
| D-M2.2-2 | `kernel_model_margin_db`: keep −40 dB as an unvalidated safeguard, or authorise the corrective plan of §8.5 (a new development cycle with a new independent validation set) |
| D-M2.2-3 | Accept the band-limited resolution rule (F-M2.2-3), which trades resolution (from 8 samples at 10 kHz) for no false claims near dispersive main paths |
| D-M2.2-4 | Optional tag `m2.1-baseline` on `7e20703` (owner action; tags are not pushed by the implementer) |
| D-M2.2-5 | Whether the detection statistics should also run in CI on every platform (LIM-75) |

## 13. Reproduction

```bash
python -m dsp_lab validate-lab --select $(python -c "from dsp_lab.runner import selftest; print(' '.join(c.case_id for c in selftest.select() if c.case_id.startswith('LAB-SP-')))")
python -m pytest tests/negative/test_secondary_paths.py tests/integration/test_m2_1_baseline.py
python scripts/m2_2/detection_statistics.py calibration --out cal.json            # ~19 min
python scripts/m2_2/detection_statistics.py heldout --out heldout.json            # refuses unless frozen sources match
python scripts/m2_2/freeze_record.py verify results/m2.2/statistics/heldout.json
python scripts/m2_2/failed_cases.py heldout --out failed.json
python -m dsp_lab --config 5.0.0 transfer stim.wav cap.wav --mode impulse --secondary-paths --declared-path leak=200:2
python scripts/review/baseline_manifest.py verify docs/governance/baselines/M2_1_BASELINE_MANIFEST.json
```

## 14. Stopping point

M2.2 is submitted for independent engineering review. It is not self-accepted:
- the held-out PASS verdicts are evidence, not an approval;
- configuration 5.0.0 is not approved and not the default;
- M2.3 has not started;
- nothing is merged into `main`;
- no tag was created or pushed;
- no product repository (Paula's Revenge, CRAFTY, CHOPPAGE, HELIX or any other) was modified.

The retrospective M2.1 verification package requested by document 9 follows as supplementary documentation (`docs/reports/M2_1_INDEPENDENT_VERIFICATION_PACKAGE.md`).
