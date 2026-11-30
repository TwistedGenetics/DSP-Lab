# M1 independent review response — LAB-M1-001 … LAB-M1-008

> **Update 2026-11-30 (acceptance round):** the follow-up conditions LAB-M1-009..012 from the acceptance response are answered in [M1_FINAL_ACCEPTANCE_REPORT.md](M1_FINAL_ACCEPTANCE_REPORT.md). The validity thresholds discussed below now live in measurement configuration 1.0.0 with unchanged values.

| | |
|---|---|
| Review | ChatGPT, "DSP-LAB — M1 independent engineering review", received 2026-11-30 |
| Branch | `development/m1-core` (not merged; no pull request) |
| Reviewed commit | `1283e53` (M1 completion report) |
| Code commit under test | **`614ab90`** (all source, tests, schemas, scripts, CI) |
| CI evidence | `ci-evidence/run-46443199131-614ab9054a2ce95536d663688dadac5842984917/` (committed by the workflow as `8c57202`) |
| Local evidence | `results/m1/linux-x86_64/` and `results/m1/review/` (generated at `614ab90`, working tree clean) |
| Scope | M1 corrections only. M2 not started. No other repository read or modified. No baseline promoted. Draft acceptance thresholds still unapproved. |

## 1. Summary

| ID | Finding | Classification | Correction (commit) | New automated tests | Result at `614ab90` |
|---|---|---|---|---|---|
| LAB-M1-001 | Fundamental identification | **Confirmed** (THD analysed the wrong octave) | Inferred fundamental separated from dominant frequency; explicit status, hints, ambiguity; THD uses the inferred fundamental (`8a11064`, `d462fca`) | 7 lab cases, 49 pytest tests, 2 mutations | PASS on all platforms |
| LAB-M1-002 | Fractional latency validity | **Confirmed** | Weighted RMS phase-fit residual; LATENCY_MODEL_INVALID (`19c9781`, `8fba494`) | 5 lab cases shared with 004 (LAB-LAT-006, -007, -N03, -N04, -N05), 30 pytest tests (shared with 004), 1 mutation | PASS |
| LAB-M1-003 | Harmonic model rank and conditioning | **Confirmed** (silent min-norm and rank-deficient fits) | N ≥ 2K+1, N_eff ≥ 2(2K+1), LAPACK rank, condition number ≤ 1e6 (`5fdd0bf`, label fix `614ab90`) | 3 lab cases, 14 pytest tests, 2 mutations | PASS |
| LAB-M1-004 | Ambiguous latency peaks | **Confirmed** | Secondary/main correlation-peak ratio outside the main lobe; LATENCY_AMBIGUOUS; LAB-LAT-003 stimulus corrected (`19c9781`, `d462fca`) | see 002; 1 mutation | PASS |
| LAB-M1-005 | Limited harmonic-order THD | **Confirmed** (THD under-reported by 1.3 % with only a count to show it) | THD labelled order-limited; excluded-order spectral estimate; full-band estimate (`8a11064`) | 1 lab case, 4 pytest tests, 1 mutation | PASS |
| LAB-M1-006 | Band-power accuracy | **Confirmed** (+10 % bias for edges on bin centres) | Fractional edge-bin weighting (default), inclusive kept; characterisation (`269bfd4`, `8fba494`, `e61e845`) | 1 lab case, 34 pytest tests, 1 mutation, characterisation script | PASS |
| LAB-M1-007 | Test identifier correction | **Confirmed** (12 case mappings and the spectrum record changed) | MEAS-FFT no longer DSP-001; IDs restricted to the six implemented in M1, enforced at registration (`d462fca`) | 3 pytest tests | PASS |
| LAB-M1-008 | Cross-platform evidence | **Confirmed** (artifacts were not retrievable) | CI commits per-platform evidence back to the branch; comparison script (`e61e845`, `614ab90`) | comparison script exit status | 4 environments, 63/63 cases and 311/311 tests each; identical verdicts |

**Overall (actual):** pytest **311 passed**, 0 failed, 0 skipped, 0 errors; `validate-lab` **63/63 PASS** (264 checks), exit 0. This holds on macOS arm64, Windows x64 and Linux x64 in CI, and on the local Linux sandbox. All 152 original pytest tests and all 46 original lab cases are still present and passing (checked by test name and case ID against the `c5d9a73` evidence). The 159 new pytest tests are 134 in six new modules, 17 new registry parametrisations and 8 new mutations. The changes to existing tests are listed in §10.

## 2. LAB-M1-001 — Fundamental frequency identification

1. **Classification:** Confirmed.
2. **Original source:** `src/dsp_lab/analysis/frequency.py` at `1283e53`: `coarse_frequency` (line 127) takes the largest BH4 bin (line 139), and `estimate_frequency` (line 175) refines that dominant peak. `src/dsp_lab/analysis/distortion.py` line 117 used that dominant frequency as the THD fundamental.
3. **Reproduction:** `PYTHONPATH=src python scripts/review/reproduce_review_findings.py` (output before: `results/m1/review/reproduce_review_findings_before_1283e53.txt`; after: `…_after_614ab90.txt`).
   * Before: 220 Hz with amplitudes [0.3, 1.0, 0.5] gave a dominant frequency of 440 Hz, and `measure_distortion` reported a fundamental of 440 Hz with **THD 0.0 %**. 660 Hz is not a harmonic of 440 Hz, so the whole distortion vanished. A missing-fundamental signal (H2..H6 of 110 Hz) reported 220 Hz.
   * After: dominant 440 Hz is reported as such. The inferred fundamental is 220 Hz with presence "weak", and THD is 372.678 % (= √(1² + 0.5²)/0.3). The missing-fundamental signal gives inferred fundamental 110 Hz, presence "missing", and THD raises `NO_FUNDAMENTAL`.
4. **Mathematics:** a harmonic signal's spectrum has peaks at h·f0. The largest peak is h_s·f0, which equals f0 only if the fundamental is the strongest partial. Any c = f0/m explains the same peaks (they become orders m·h), so "explains the most power" alone always prefers a sub-octave. Choosing the highest c among the candidates that explain essentially all explainable power (within 1 % of the peak power) resolves the sub-octaves. A *higher* candidate m·c that loses only a little power (≤ 20 % of peak power) is a genuine competing reading, for example missing-fundamental 100 Hz versus 200 Hz with a weak 300 Hz partial. It is reported as `ambiguous`, never silently picked.
5. **Correction:** new `src/dsp_lab/analysis/fundamental.py` (`infer_fundamental`). It uses BH4 peak picking (−60 dB), candidates f_p/k for k ≤ 10 refined by power-weighted least squares over matched peaks, the selection and ambiguity rules above, and an explicit `f0_hint` (±3 %; `HINT_INCONSISTENT` if no series near the hint explains ≥ 50 % of peak power). The final fit is a Hann-weighted variable-projection fit of the matched orders. Output fields: `status` (resolved / resolved_by_hint / ambiguous), `reliable`, `presence` (dominant / weak / missing), `strongest_harmonic_order`, fundamental level re strongest, `alternatives`, `unexplained_peaks`, and fit diagnostics. `measure_distortion` now uses the inferred fundamental. It raises `AMBIGUOUS_FUNDAMENTAL` (unless hinted) or `NO_FUNDAMENTAL` (fundamental absent), and reports `fundamental_status`, `fundamental_presence` and `strongest_harmonic_order`. `dsp-lab analyse` reports `dominant_frequency_hz` and `fundamental_hz` separately. `--expect-frequency` checks the fundamental and is ERROR while the fundamental is ambiguous. `--fundamental` is the hint.
6. **New tests:** lab cases `LAB-FRQ-006` (H2/H3 strongest; dominant ≠ fundamental; THD relative to the true fundamental), `LAB-FRQ-007` (sawtooth 55 Hz, square 110 Hz, triangle 440 Hz), `LAB-FRQ-008` (missing fundamental), `LAB-FRQ-009` (inharmonic interferer at 1234.5678 Hz), `LAB-FRQ-010` (hint resolves ambiguity), `LAB-FRQ-N04` (ambiguity reported; THD ERROR), `LAB-FRQ-N05` (missing-fundamental THD ERROR; inconsistent hint ERROR). pytest `tests/analytic/test_fundamental_inference.py` (49 tests) includes a property test over 38 signals: 3 fundamentals × 7 harmonic patterns (sine, saw, square, H2-strongest, H3-strongest, missing, −40 dB fundamental) × with/without an interferer, restricted to combinations whose harmonics stay below Nyquist. The property: a "resolved" result must be the right fundamental to 1e-4 cent, otherwise the result must say "ambiguous" or raise. It also has a CLI test (ambiguous file → exit 2; with `--fundamental 200` → exit 0). Mutations: "fundamental = dominant peak" turns `LAB-FRQ-006` into FAIL; "ambiguity ignored" turns `LAB-FRQ-N04` into FAIL.
7. **Actual results (local, `614ab90`):** all 38 property signals resolved correctly (none needed the ambiguous path). Inferred-fundamental errors: H2-strongest −1.9e-13 cent; H3-strongest 0; sawtooth 55 Hz 1.4e-7 cent; square 1.6e-10; triangle 1.5e-12; missing fundamental 0; with interferer 2.2e-10 (interferer listed at 1234.5661 Hz). The ambiguous spectrum is reported as ambiguous with the 200.001 Hz alternative. Hints 200/100 Hz give 200 Hz (dominant) and 100 Hz (missing). THD with hint 200 Hz is 0.8000000004 (expected 0.8). THD for H2/H3-strongest signals: 3.72677996249965 and 5.59016994374947, matching the definition to ≤ 1.3e-15.
8. **Commits:** `8a11064` (analyzer), `d462fca` (cases, analyse/CLI), `4e2b16f` (tests).
9. **Remaining limitations:** harmonic-comb model only. Partials are assumed exactly harmonic: stretched or inharmonic partials such as piano or bells are not modelled. It is not a perceptual, polyphonic or missing-fundamental-salience model. The margins (1 % tie, 20 % ambiguity, 50 % explained, −60 dB peaks, −60 dB "missing") are engineering choices, documented and configurable, not standards. A spectrum whose partials are all even multiples of f is reported as fundamental 2f (resolved) because nothing in the spectrum indicates f. Inference costs up to ~3 s for 100-harmonic signals at N = 65536.

## 3. LAB-M1-002 — Fractional latency validity

1. **Classification:** Confirmed.
2. **Original source:** `src/dsp_lab/analysis/latency.py` at `1283e53`, lines 116–132. The phase slope was fitted and only |d| ≤ 0.5 was checked; how well the fit matched was never measured.
3. **Reproduction:** same script. Before: a first-order all-pass (a = 0.5) returned latency 0.6459 samples, and a comb y = x + 0.5·x[n−37] returned 0.0047 samples, both as valid results. After: both raise `LATENCY_MODEL_INVALID`, with phase residual 0.3507 rad and 0.3327 rad respectively.
4. **Mathematics:** for a pure delay L + d, the cross-spectrum G = Y·X* after removing the integer lag has phase −ω·d at every bin. The |G|-weighted least-squares slope through the origin gives d. The weighted RMS residual √(Σ|G|(φ + ωd)² / Σ|G|) is ≈ 1e-15 rad for any gain-shaped linear-phase delay, including linear-phase FIRs. It is large when group delay varies with frequency (all-pass, IIR) or with multi-path (comb, echoes). For the all-pass, group delay is (1 − a²)/(1 + 2a cos ω + a²), from 1/3 to 3 samples at a = 0.5, so no single latency exists.
5. **Correction:** `measure_latency` computes `phase_residual_rms_rad` always, including in integer-only mode. Above `max_phase_residual_rad` (default 0.05 rad, CLI `--max-phase-residual`), or with |d| > 0.5, it raises `LATENCY_MODEL_INVALID` with full diagnostics. `strict=False` returns `reliable=False` with the reasons instead. The limit 0.05 rad (≈ 2.9°) is an engineering choice: exact delays give ~1e-15 rad and the dispersive fixtures give 0.07–0.55 rad.
6. **New tests:** `LAB-LAT-006` (all-pass: fitted d and residual equal the closed form `reference.analytic.allpass1_response` / `pure_delay_fit_from_response` within 1e-9), `LAB-LAT-007` (broadband: noise, exponential sweep), `LAB-LAT-N03` (all-pass, 4th-order Butterworth), `LAB-LAT-N04` (comb g = 0.1, 0.3, 0.7; echoes 1.0/0.95 and 1.0/0.3). `LAB-LAT-003` now also checks the residual (≤ 1e-9 rad). pytest `tests/negative/test_latency_validity.py` (30 tests): pure integer and fractional delays, linear-phase FIR, all-pass with a = 0.3, 0.5, −0.4 against the closed form, IIR, six multi-path responses, integer-only mode, invalid limits, and a CLI exit-2 test with diagnostics. Mutation: model check disabled turns `LAB-LAT-N03` into FAIL.
7. **Actual results:** measured all-pass d = −0.35408942690181083 against closed form −0.3540894269018109; residual 0.350720564993218 against 0.35072056499321796. Residuals: Butterworth 0.2348 rad, comb g = 0.1 0.07085 rad, g = 0.3 0.209 rad, echo 0.3 0.2078 rad (all `LATENCY_MODEL_INVALID`). Pure fractional delays 0.25 / 0.5 / 37.75 / 100.125 samples give exact latency with residual ≤ 1.7e-15 rad. A 64-tap linear-phase FIR gives 31.5 samples with residual ~2e-15 rad.
8. **Commits:** `19c9781`, `8fba494` (references), `d462fca`, `4e2b16f`.
9. **Remaining limitations:** a weak echo is not detected. g = 0.02 (−34 dB) gives a residual of 0.014 rad, accepted; this is documented and tested. The residual is weighted by |G|, so dispersion confined to weak bins counts little. Bins below −20 dB of the peak are excluded. Group delay versus frequency for dispersive devices is M2 scope.

## 4. LAB-M1-003 — Harmonic model rank and conditioning

1. **Classification:** Confirmed.
2. **Original source:** `src/dsp_lab/analysis/frequency.py` at `1283e53`: `_lstsq` (lines 84–91, LAPACK `gelsy`, rank ignored) and `fit_at_frequency` (line 106).
3. **Reproduction:** same script. Before: 15 harmonics (31 coefficients) fitted to 20 samples returned a minimum-norm "solution" (amplitudes 0.193, 0.121, 0.022 for a 0.5 tone). A model with a harmonic exactly at Nyquist returned 2.59e-5 for the null sine column, with no error. After: `UNDERDETERMINED` and `ILL_CONDITIONED` respectively.
4. **Mathematics:** K harmonics plus DC need p = 2K + 1 coefficients. Identifiability needs N ≥ p. With Hann weights the effective sample size (Σw)²/Σw² = 2N/3. The rule N_eff ≥ 2p leaves at least as many residual degrees of freedom as parameters. Rank is taken from the rank-revealing QR. Conditioning: with columns scaled to their *nominal* norms (√Σw for DC, √(Σw/2) for a unit sinusoid), well-separated harmonics give cond ≈ 1. Relative coefficient error is about cond·ε, so cond ≤ 1e6 keeps it near 2e-10, consistent with the lab's 1e-9 floors.
5. **Correction:** `check_observations`, rank check and `condition_number` in `frequency.py`, applied to every fit. Inner search iterations check observations and rank; final fits also check conditioning. New errors: `UNDERDETERMINED`, `INSUFFICIENT_OBSERVATIONS`, `RANK_DEFICIENT`, `ILL_CONDITIONED`. `FitDiagnostics` (observations, effective observations, parameters, rank, condition number) is returned by `estimate_frequency`, `infer_fundamental` and `measure_distortion`, and appears in `analyse` reports.
6. **New tests:** `LAB-FIT-001` (diagnostics of a well-posed fit: rank 39/39, N_eff = 2N/3, cond = 1), `LAB-FIT-N01` (underdetermined; insufficient observations, Hann and unweighted), `LAB-FIT-N02` (f0 = 0 → `RANK_DEFICIENT`; Nyquist harmonic and f0 = 0.001 Hz over 4096 samples → `ILL_CONDITIONED`). pytest `tests/negative/test_fit_conditioning.py` (14 tests), including the exact N_eff = 2p boundary and a near-Nyquist harmonic 2e-9 below Nyquist (fitted, cond reported between 1e3 and 1e6). Mutations: conditioning check disabled turns `LAB-FIT-N02` into FAIL; observation check disabled turns `LAB-FIT-N01` into FAIL.
7. **Actual results:** cond 1.0000000001 for the 19-harmonic fit; N_eff 43690.67 = 2·65536/3. The error codes are as listed. The near-Nyquist case had cond 1.34e4, and THD was still exact.
8. **Commits:** `5fdd0bf`, `d462fca`, `4e2b16f`, `614ab90` (case label correction).
9. **Remaining limitations:** the 2p and 1e6 limits are engineering choices, not derived from a stated uncertainty budget (M2). Condition numbers above ~1e8 are lower bounds because they come from Gram eigenvalues. Inner search iterations do not compute the condition number, only rank and observations.
10. **Found during this work:** my first conditioning check normalised columns by their *actual* norms. That turned the numerically null Nyquist column, whose samples are sin(πn) ≈ 1e-16, back into a unit column, so it reported cond 1.77 and missed the problem. I found this while probing, before committing, and switched to nominal-norm scaling. `test_nyquist_harmonic_ill_conditioned` guards it.

## 5. LAB-M1-004 — Ambiguous latency peaks

1. **Classification:** Confirmed.
2. **Original source:** `src/dsp_lab/analysis/latency.py` at `1283e53`, line 102 (`argmax |r|`) and line 107 (only the normalised peak ρ is checked).
3. **Reproduction:** same script. Before: a 1 kHz sine delayed 10 samples returned 10 with ρ = 1.0, and noise with echoes at 20 (1.0) and 83 (0.95) returned 20.0005. Both looked fully reliable. After: both raise `LATENCY_AMBIGUOUS`, with secondary/main ratios 0.997 (lag −14, one period) and 0.952 (lag 83).
4. **Mathematics:** ρ measures how much of the response is a delayed stimulus, not whether the delay is unique. The main lobe of |r| is the region around the peak where |r| does not increase. The largest |r| outside it, divided by the peak, is the competing-hypothesis strength. Periodic stimuli (period P) give ratios near (N − P)/N. Repeated impulses give (n − 1)/n. Echoes give the echo gain. Band-pass stimuli without low-frequency content give oscillating correlations, with the carrier-cycle neighbour at the envelope level.
5. **Correction:** `secondary_peak_ratio`, `secondary_peak_lag` and the stimulus' own `stimulus_secondary_ratio` (diagnostic) are computed. A ratio ≥ `max_secondary_ratio` (default 0.5, i.e. < 6 dB peak-to-sidelobe margin; CLI `--max-secondary-ratio`) raises `LATENCY_AMBIGUOUS`. **Correction to an existing case:** the original `LAB-LAT-003` stimulus, a Gaussian burst with carriers at 1, 3, 6, 10 and 15 kHz, all multiples of 1 kHz, has a secondary peak of 0.667, 21 samples from the main one. It is now correctly ambiguous and moved to `LAB-LAT-N05`. `LAB-LAT-003` keeps its ID, delays and 1e-6-sample bound, with a baseband Gaussian pulse (σ = 2.5 samples) as stimulus. A band-pass Gaussian chirp (1–15 kHz) was tried first and rejected because it is also cycle-ambiguous (0.84–0.87). It is now one of the `LAB-LAT-N05` fixtures.
6. **New tests:** `LAB-LAT-N05` (1 kHz sine, impulse train with period 100, former multi-carrier burst, band-pass chirp), `LAB-LAT-N04` (strong comb and echo cases are ambiguous), `LAB-LAT-007` (noise and exponential sweep are unique: ratio < 0.25). pytest: `test_ambiguous_stimuli` asserts high ρ (> 0.8) and ratio ≥ 0.5 together, plus the stimulus ratio. Mutation: ambiguity check disabled turns `LAB-LAT-N05` into FAIL.
7. **Actual results:** secondary ratios: sine 0.997, impulse train 0.875, multi-carrier burst 0.667, chirp 0.869, comb 0.7 0.704, echo 0.95 0.951 (all `LATENCY_AMBIGUOUS`). White noise 0.0276 and exponential sweep 0.0583 (reliable).
8. **Commits:** `19c9781`, `d462fca`, `4e2b16f`.
9. **Remaining limitations:** the monotone main-lobe rule assumes a clean correlation. A noisy capture with small ripples inside a broad main lobe could end the lobe early and over-report ambiguity (fails safe as ERROR). The 0.5 limit is an engineering choice. One fixture I first chose, a comb with g = 0.5, sat at ratio 0.505, right on the limit. It was replaced by g = 0.3 and 0.7 so that no test depends on a borderline value.

## 6. LAB-M1-005 — Limited harmonic-order THD

1. **Classification:** Confirmed. The cap itself is intentional (cost O(N·K²)); the defect was that the result did not clearly say so.
2. **Original source:** `src/dsp_lab/analysis/distortion.py` at `1283e53`: `DEFAULT_MAX_HARMONIC = 50` (line 42), `k_used = min(k_band, max_harmonic)` (line 130). Only `harmonics_excluded_by_cap` (line 157) hinted at it.
3. **Reproduction:** same script. A 55 Hz sawtooth with 300 harmonics gave THD 0.790653 against an analytic full-order THD of 0.801003, an under-report of 1.03 points (1.3 %). THD+N was already full-order (0.801003).
4. **Mathematics:** THD_K = √(Σ_{k=2..K} A_k²)/A₁ is a lower bound of full-band THD. The excluded power Σ_{k>K, in band} A_k²/2 lies in the fit remainder. Integrating the Hann PSD over ±3 bins around each excluded k·f0 captures it to within the Hann energy outside ±3 bins. That fraction is ≤ 7.03e-5 for any fractional tone position, computed by direct DFT (`reference.analytic.hann_energy_outside`).
5. **Correction:** new fields `thd_scope` ("orders 2..50 of 363 in-band orders (limited by max_harmonic=50)"), `thd_order_limit`, `harmonics_in_band`, `thd_is_order_limited`, `excluded_harmonics_power_ratio`, `excluded_harmonics_estimate_method`, `thd_full_band_estimate_ratio`/`_db`. They are in `measure_distortion`, the JSON `measurements`, and as `analyse` metrics. THD+N stays full-order within the band, as documented.
6. **New tests:** `LAB-THD-007` (55 Hz sawtooth, 300 harmonics) and `tests/analytic/test_thd_order_limit.py` (4 tests: flags, raising the cap removes the limit, high-f0 not limited, machine-readable in `analyse` JSON). Mutation: flag forced False turns `LAB-THD-007` into FAIL.
7. **Actual results:** limited THD 0.7906533585305354 against analytic 0.7906533586986964. `thd_is_order_limited` True. 362 in-band orders, 313 excluded. Excluded power ratio 0.0164730634 against analytic 0.0164735493 (−2.9e-5 relative, inside the 7.0e-4 bound). Full-band estimate 0.8010029942 against 0.8010032977 (−3.8e-7 relative). THD+N 0.8010032975 against 0.8010032977.
8. **Commits:** `8a11064`, `d462fca`, `4e2b16f`.
9. **Remaining limitations:** the default cap stays 50, because computing all orders for low f0 is O(N·K²) in time and memory. `--max-harmonic` raises it. The excluded-order estimate is spectral, so it includes any noise in those ±3-bin windows and is approximate for f0 below about 7 bins (windows are narrowed so neighbouring orders are not double-counted). Aliased harmonics remain unidentified (M2).

## 7. LAB-M1-006 — Band-power accuracy

1. **Classification:** Confirmed. The edge rule was undocumented and biased for noise; tone behaviour at edges is a limitation, now characterised.
2. **Original source:** `src/dsp_lab/analysis/spectrum.py` at `1283e53`, `band_power` (lines 161–168), which summed bins with f_lo ≤ f_k ≤ f_hi.
3. **Reproduction:** same script. Before: white noise in a 10-bin band whose edges fall on bin centres gave mean/expected 1.0997 ± 0.0102 (2000 seeds), and a coherent tone exactly on the band edge was counted as 0.8333 of its power. After: 1.0016 ± 0.0096 and 0.5000.
4. **Mathematics:** for white noise E[PSD_k] = 2σ²/Fs on every interior bin, for every window. If bin k represents [f_k − df/2, f_k + df/2] and is weighted by its overlap with the band, the expected band power is exactly σ²(f_hi − f_lo)/(Fs/2). The inclusive rule's bias is n_bins·df/(f_hi − f_lo) − 1, up to ±1 bin of the band width. Variance: B = Σc_k|X_k|² with cov(|X_k|², |X_k'|²) = σ⁴|W₂(k − k')|², where W₂ is the DFT of w². This is implemented independently in `reference.analytic.white_noise_band_power_stats`. A coherent tone on an edge under Hann spreads 1/6, 4/6, 1/6 over three bins, so fractional weighting counts 1/6 + 4/6·½ = ½ (inclusive counts 5/6).
5. **Correction:** `band_power(..., edge="fractional")` is now the default (used by THD+N); `edge="inclusive"` reproduces M1. I implemented this because the analytical result (unbiased mean) and the numerical evidence below both support it. For tones near edges no change was made: no edge rule can separate a tone inside the window main lobe, and harmonics near band edges are already counted from the fit (F3 in the completion report).
6. **New tests:** `LAB-FFT-007` (2000 seeds against the exact estimator mean ± 5 standard errors; unbiasedness; tone on edge, inside and outside). pytest `tests/analytic/test_band_power_edges.py` (34 tests): FFT lengths 1024 / 4096 / 8192, sample rates 44.1 / 48 / 96 kHz, rectangular / Hann / BH4 windows, three band geometries, both edge rules against exact statistics; tone transition widths; bad edge mode. Mutation: always-inclusive turns `LAB-FFT-007` into FAIL. Characterisation: `scripts/review/characterize_band_power.py --seeds 2000` produces `results/m1/review/band_power_characterization.{md,json}` covering 27 configurations × 2 rules.
7. **Actual results:** `LAB-FFT-007` fractional mean ratio 1.0016, inclusive 1.0997 (exact 1.1). Characterisation: the exact inclusive bias is +10.0 % for edges on bin centres and −3.3 % for the 13.44-bin arbitrary band, against 0 for fractional. Measured means agree with the exact means everywhere, max |z| = 2.33. That value is for a single-bin band at N = 16384, where the Hann and BH4 rows use the same noise and are strongly correlated. A fresh 4000-seed check of that configuration gave z = 0.6. The single-estimate relative standard deviation ranges from 0.27 (13.44-bin rectangular) to 1.0 (single bin). Tone sweep: captured power is within 1e-3 of fully in or out beyond 1.75 bins (Hann) and 2.5 bins (BH4). The rectangular window had not settled within ±6 bins (leakage 1/d²).
8. **Commits:** `269bfd4`, `8fba494`, `e61e845` (script), `d462fca`, `4e2b16f`.
9. **Remaining limitations and expected uncertainty:** components within ~2 bins (Hann) or ~3 bins (BH4) of an edge are counted partially. Rectangular-window band power suffers leakage from components far outside the band. Narrow bands are statistically noisy: one estimate of a single-bin band has 100 % relative standard deviation (exact value in the characterisation table). The reported `remainder_band_power` carries no per-measurement uncertainty yet (M2).

## 8. LAB-M1-007 — Test identifier correction

1. **Classification:** Confirmed.
2. **Original source:** `src/dsp_lab/runner/analyse.py` line 165 at `1283e53` (`MEAS-FFT` → `["DSP-001"]`). `src/dsp_lab/runner/cases.py`: LAB-FFT-001..005 (DSP-001, lines 91–158), LAB-FFT-006 (DSP-009, line 182), LAB-FRQ-002 (DSP-019, line 292), LAB-THD-004 (DSP-009, line 421), LAB-THD-006 (DSP-008, line 456), LAB-LAT-004 (DSP-004, line 521), LAB-INT-N04 (DSP-019, line 629), LAB-FRQ-N02 (DSP-019, line 748).
3. **Reproduction:** `grep -n "DSP-001\|DSP-004\|DSP-008\|DSP-009\|DSP-019" src/dsp_lab/runner/*.py` at `1283e53`.
4. **Explanation:** DSP-001 is frequency response, "magnitude versus analytic reference", which needs a measured input/output transfer function. An output spectrum alone is not one. DSP-004 (group delay), DSP-008 (aliasing), DSP-009 (noise floor) and DSP-019 (sample-rate consistency of a *processor*) are not implemented in M1 either. The cases that carried those IDs validate analyzer primitives or the analyzers at several rates.
5. **Correction:** `IMPLEMENTED_DSP_IDS` in `runner/framework.py` lists the six M1 measurements, each with its scope: DSP-005, -006, -010, -012, -015, and DSP-022 (finite-sample detection only). `@case` rejects any other ID at registration. MEAS-FFT is renamed "Amplitude spectrum of the signal (not a transfer function)" with no DSP ID. Twelve case mappings were corrected: LAB-FFT-001..006 and LAB-INT-N04 now carry no ID; LAB-FRQ-002, LAB-FRQ-N02, LAB-LAT-004 and LAB-THD-004 lost the unimplemented ID (DSP-019, DSP-019, DSP-004, DSP-009); LAB-THD-006 changed from DSP-005/008 to DSP-005/006.
6. **New tests:** `tests/integration/test_dsp_id_audit.py` (3 tests). It parses all 30 IDs from `docs/DSP_TESTING_STANDARDS.md`, checks every implemented ID exists there with a matching name, checks every case and every `analyse` record claims only implemented IDs, checks that primitives (FFT, IO, FIT) claim none, and checks that MEAS-FFT has none.
7. **Actual results:** pass on all platforms. The full per-case mapping is in `results/m1/linux-x86_64/validate-lab.json` (`dsp_ids`).
8. **Commits:** `d462fca`, `4e2b16f`.
9. **Remaining limitations:** DSP-022 is mapped for finite-sample detection only. Recovery behaviour is not tested in M1, and its scope text says so.

## 9. LAB-M1-008 — Cross-platform evidence

1. **Classification:** Confirmed. The previous report gave only check-run conclusions.
2. **Original source / blocker:** the build sandbox's GitHub proxy answers HTTP 403 ("Access to this GitHub Actions path is not permitted through this proxy") for the Actions artifacts and logs API. That is still true.
3. **Workaround (implemented):** the workflow (`.github/workflows/m1-ci.yml`) writes `ci-run.json` per platform, with run id and attempt, SHA, runner OS and architecture, and runner image name and version. An `evidence` job then downloads the three artifacts and commits them, minus HTML (reproducible with `dsp-lab report`), plus a `MANIFEST.json`, to `ci-evidence/run-<run_id>-<sha>/` on the same branch as `github-actions[bot]`. Pushes made with `GITHUB_TOKEN` do not trigger workflows, and CI ignores evidence/results/docs-only pushes, so this cannot loop. This is raw evidence, not a baseline.
4. **Comparison method:** `scripts/review/compare_platforms.py` compares verdicts per case and per check, measured values bit for bit, and each spread as a fraction of that check's tolerance. It also tabulates environment, dependency versions, JUnit totals and exit codes.
5. **Evidence (actual, code commit `614ab90`, workflow run [46443199131](https://github.com/TwistedGenetics/DSP-Lab/actions/runs/46443199131), evidence commit `8c57202`):**

| Platform | Python | NumPy / SciPy | Runner image | validate-lab | pytest tests / fail / err / skip | Exit codes |
|---|---|---|---|---|---|---|
| macOS arm64 (CI, `RUNNER_ARCH` ARM64) | 3.13.17 | 2.5.3 / 1.18.1 | macos26 20261123.0526.1 (Darwin 25.6.0) | 63/63 PASS, exit 0 | 311 / 0 / 0 / 0 | pytest 0, validate-lab 0 |
| Windows x64 (CI, X64) | 3.13.17 | 2.5.3 / 1.18.1 | win22 20261123.376.1 | 63/63 PASS, exit 0 | 311 / 0 / 0 / 0 | pytest 0, validate-lab 0 |
| Linux x64 (CI, X64) | 3.13.18 | 2.5.3 / 1.18.1 | ubuntu24 20261122.23.1 | 63/63 PASS, exit 0 | 311 / 0 / 0 / 0 | pytest 0, validate-lab 0 |
| Linux x64 (local sandbox) | 3.13.18 | 2.5.3 / 1.18.1 | not CI (pre-installed environment) | 63/63 PASS, exit 0 | 311 / 0 / 0 / 0 | pytest 0, validate-lab 0 |

   Numerical comparison (`results/m1/review/cross_platform_comparison.{md,json}`): 264 checks compared. 208 have bit-identical measured values on all four environments and 56 differ. Case verdicts and check verdicts are identical everywhere, and no check is missing anywhere. The largest spread of any measured value is **1.1 % of that check's tolerance** (LAB-FFT-004, Blackman-Harris window vs SciPy: 1.1e-16 against a 1e-14 bound), then 0.56 % (the same case, flat-top window). Every other spread is ≤ 1.3e-3 of its tolerance; frequency checks are ≤ 4.3e-4 (largest: 4.3e-8 cent on a 1e-4 cent bound) and THD checks ≤ 2.9e-5. pytest and jsonschema versions are identical (9.1.1 / 4.26.0).
6. **New tests / tooling:** the workflow's evidence job, `scripts/review/compare_platforms.py` (exits non-zero on any verdict mismatch or missing check), and `ci-run.json` metadata.
7. **Actual results:** as tabulated. An earlier run (46442280999, code commit `40a4186`, evidence commit `03f416b`) gave the same verdicts. The only code difference is a check label (`614ab90`).
8. **Commits:** `e61e845`, `614ab90`, evidence `03f416b` and `8c57202`.
9. **Remaining limitations:** setup-python's "3.13" gave 3.13.17 on macOS and Windows and 3.13.18 on Linux. The patch version is not pinned. Lock files still carry no hashes. Actions are pinned by tag, not SHA, and carry a Node.js 20 deprecation warning. Seeded noise streams are identical only because the NumPy version is identical. This is numerical *agreement* evidence across these four environments, not a proof of equivalence on other machines.

## 10. Changes to existing tests and cases (justified corrections)

| Item | Change | Justification |
|---|---|---|
| `LAB-LAT-003` | Stimulus changed from a 5-carrier Gaussian burst to a baseband Gaussian pulse (σ = 2.5 samples); 4 residual checks added; delays and 1e-6 bound unchanged | The old stimulus is genuinely ambiguous (secondary 0.667) and is now `LAB-LAT-N05` |
| 12 cases | `dsp_ids` corrected (§8) | LAB-M1-007 |
| `test_analyzer_mutations.py::fractional-sign-flip` | Expected outcome changed from FAIL to ERROR `LATENCY_MODEL_INVALID` | The new pure-delay check catches the sign error (residual 0.128 rad) before the reference comparison is reached. Still never PASS. |
| `test_negative_fixtures_cover_every_area` | Unchanged; the new area `FIT` is additionally covered | — |

No tolerance of an existing case was changed in this round. Tolerances of the new cases are stated a priori in each check's justification. Two of my own test assertions were wrong on first run and corrected before commit: a chirp's correlation is 0.86, not > 0.95, and the comb g = 0.5 sat at the 0.5 limit (§5.9).

## 11. Reproduction

```bash
git clone https://github.com/TwistedGenetics/DSP-Lab.git && cd DSP-Lab && git checkout development/m1-core
git checkout 614ab90                                   # code under test (later commits are evidence/docs only)
scripts/bootstrap.sh                                   # or .\scripts\bootstrap.ps1 on Windows
scripts/run_m1_checks.sh                               # pytest (311) + validate-lab (63) -> results/m1/<platform>/
PYTHONPATH=src python scripts/review/reproduce_review_findings.py      # LAB-M1-001..006 observations
PYTHONPATH=src python scripts/review/characterize_band_power.py --seeds 2000
python scripts/review/compare_platforms.py \
  ci-evidence/run-46443199131-614ab9054a2ce95536d663688dadac5842984917/m1-results-{macos-arm64,windows-x64,linux-x64} \
  results/m1/linux-x86_64 --out results/m1/review/cross_platform_comparison
.venv/bin/dsp-lab validate-lab --select 'LAB-FRQ-0*' 'LAB-FRQ-N*' 'LAB-LAT-*' 'LAB-FIT-*' 'LAB-THD-007' 'LAB-FFT-007'
.venv/bin/python -m pytest -q tests/negative/test_analyzer_mutations.py   # 23 mutations
```

To reproduce the "before" observations, run the reproduction script against `1283e53` (for example `git worktree add ../m1-before 1283e53` and `PYTHONPATH=../m1-before/src`).

## 12. Items for the acceptance review

1. Choice and margins of the fundamental inference (§2.9): tie 1 %, ambiguity 20 %, minimum explained 50 %, −60 dB peaks and "missing" level.
2. Latency limits: phase residual 0.05 rad and secondary ratio 0.5 (§3, §5). The undetected −34 dB echo is a documented limitation.
3. The conditioning limit 1e6 and the N_eff ≥ 2p rule (§4).
4. Fractional band-edge weighting as the new default (§7). M1 results that used the inclusive rule are reproducible with `edge="inclusive"`.
5. The CI write-back of evidence to the development branch (§9) as the standing evidence mechanism.

Owner decisions still outstanding from the completion report: draft acceptance thresholds, licence, supported Python patch versions, and hashed locks / SHA-pinned Actions before M2.
