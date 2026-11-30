# Outstanding limitations register (M1, M2.1)

Status at the end of M1: every row is an **accepted or open limitation**, not a defect waiting for a silent fix. Each row names the evidence and the milestone (or owner decision) that would close it. Rows closed during M1 are listed at the end for traceability.

Thresholds are quoted from measurement configuration 1.0.0 (`docs/MEASUREMENT_CONFIGURATION.md`).

## Open: methods and scope

| ID | Limitation | Impact | Evidence | Closure |
|---|---|---|---|---|
| LIM-01 | **Latency is a bulk-delay estimator, not an echo or impulse-response analyzer.** Echoes below about -30 dB, delayed leakage, secondary paths and oversampling ringing pass undetected unless they push the secondary/main correlation ratio to 0.5 or more, or the phase residual above 0.05 rad. Example: a single -34 dB echo (g = 0.02) leaves a residual of 0.014 rad and is accepted. | A "valid" latency does not show that a response is free of echoes | `tests/negative/test_latency_validity.py` (weak-echo case), review response §LAB-M1-002 | **M2-REQ-001**: the impulse response is measured in M2.1 (the -34 dB echo is visible and checked in LAB-TF-016); automatic detection with thresholds and false-positive rates is **M2.2** |
| LIM-02 | ~~Group delay versus frequency is not measured.~~ **Addressed by M2.1 (pending review):** `dsp-lab transfer` and `dsp_lab.analysis.transfer` measure group delay versus frequency (DSP-004). The bulk-latency estimator still rejects dispersive devices as `LATENCY_MODEL_INVALID`, by design. | Latency remains a single-number estimator | LAB-LAT-N03; LAB-TF-008, -010, -015 | M2.1 review |
| LIM-03 | Band-pass stimuli without low-frequency content are rejected as cycle-ambiguous (`LATENCY_AMBIGUOUS`) | Some stimuli are unusable for latency | LAB-LAT-N05 | Documented; stimulus guidance |
| LIM-04 | Fundamental inference is a harmonic-comb model: exact harmonics only. Not perceptual, not polyphonic, no missing-fundamental salience. Stretched or inharmonic partials are not modelled. A spectrum of only even multiples of f is reported as 2f. | Wrong or ambiguous fundamental for inharmonic or polyphonic material (reported as `ambiguous`, never silently) | `tests/analytic/test_fundamental_inference.py` | Owner decision on M2 pitch scope |
| LIM-05 | THD is limited-order (cap 50). The full-band value is an **estimate** labelled `exact` / `estimate` / `not_valid`. It cannot separate noise, non-harmonic tones or unresolved harmonics (spacing below 7 bins) from excluded orders. It is labelled `not_valid` when estimated noise exceeds 0.1 of the excluded-order power or harmonics are unresolved. | No validated full-order THD for low f0 with noise | LAB-THD-007, LAB-THD-008, `tests/analytic/test_thd_order_limit.py` | Raise `--max-harmonic` for exact orders; M2 for noise-separated estimates |
| LIM-06 | Aliased harmonics are not identified. They count in THD+N only when they fall in band. | THD of aliasing processors is understated | Method description (`distortion.py`) | M2 |
| LIM-07 | Band power: components within the window main lobe of a band edge (Hann ~2 bins, BH4 ~3, rectangular several) are counted partially. Narrow bands are statistically noisy. A band edge exactly on a bin boundary can count the adjacent bin with a float64-rounding fraction of up to ~2 ulp(Fs/2)/df (about 6e-13 at N = 4097). | Edge-adjacent tones mis-weighted; rounding-level edge effect | LAB-FFT-007, LAB-FFT-008, `results/m1/review/band_power_characterization.*` | Documented; M2 uncertainty |
| LIM-08 | No per-measurement uncertainty (`uncertainty.status = not_estimated`). Lab tolerances are a-priori numerical or statistical bounds. | Results carry no confidence intervals | Report schema | M2 uncertainty budget |
| LIM-09 | Validity thresholds (secondary 0.5, residual 0.05 rad, condition 1e6, effective observations 2×, tie 1 %, ambiguity 20 %, explained 50 %, peaks -60 dB, estimate contamination 0.1) are **provisional engineering settings**, not standards and not product acceptance criteria. | Borderline signals depend on engineering choices | `docs/MEASUREMENT_CONFIGURATION.md` | Owner approval of a configuration version; derive from an uncertainty budget (M2) |
| LIM-10 | Condition numbers above about 1e8 are lower bounds (Gram eigenvalues). Inner search iterations check rank and observations only. | Severity of extreme ill-conditioning under-reported (still ERROR) | `tests/negative/test_fit_conditioning.py` | Documented |
| LIM-11 | Sample peak only. True peak (DSP-023) and loudness (DSP-024) are not implemented. | No inter-sample peak or LUFS figures | n/a | Later milestone |
| LIM-12 | WAV input only, per-channel analysis, no stereo or inter-channel metrics. DSP-022 covers finite-sample detection only, not recovery. | Limited I/O | `io.py`, DSP-ID audit | M2 |
| LIM-13 | "Independent FFT" means an independent analysis layer on NumPy's pocketfft, validated against a direct DFT and closed forms. It is not a from-scratch FFT. | Shared FFT implementation with NumPy | LAB-FFT-001 | Accepted |

## Open: M2.1 (transfer functions and impulse responses)

| ID | Limitation | Impact | Evidence | Closure |
|---|---|---|---|---|
| LIM-40 | The M2.1 validity settings (excitation −60 dB, null −120 dB, coherence 0.5, SNR 20 dB, period deviation −40 dB, tail −100 dB / noise + 6 dB, acausal 1e-6, level and repeat 0.01, phase step π/2) are **provisional engineering judgement**, not derived from an uncertainty budget. | Borderline measurements depend on engineering choices | `docs/MEASUREMENT_CONFIGURATION.md` (2.0.0) | Accepted provisionally by the owner (OWNER-016); M2.10 uncertainty budget |
| LIM-41 | The sweep negative-time (harmonic) test is noise-sensitive: capture noise also lands at negative time after deconvolution. It has no noise-floor reference, so it is opt-in on the command line (`--sweep-harmonics`) and meaningful only for high-SNR captures. The 10 ms guard excludes regularisation-kernel pre-ringing; a longer kernel could exceed it. | False `level_dependent` on noisy sweeps if enabled | `impulse.deconvolve` diagnostics; LAB-TF-019, -024 | M2.5 (synchronised sweeps, noise-referenced harmonic separation) |
| LIM-42 | The phase-difference group delay has a resolution-dependent discretisation error, (Δω²/6)·φ‴. It is reported, not corrected; for example 7.4 samples at the sharpest features of LAB-TF-017 (P = 4096). The exact IR-ramp method needs a fully valid spectrum. | Coarse-resolution group delay near sharp phase features is approximate | `measurements.*gd_phase_difference_discretisation_samples` in every LAB-TF case | Use a longer DFT or the IR-ramp method; uncertainty in M2.10 |
| LIM-43 | Without a noise-only capture, truncation is judged against −100 dB re the capture peak. A real capture whose noise floor is above that (16-bit or analogue) is reported `CAPTURE_TRUNCATED` unless a noise capture is supplied. | Conservative false ERROR on noisy captures without a noise reference | `test_noise_reference_switches_the_truncation_rule_and_masks_low_snr` | Supply `--noise`; M2.10 |
| LIM-44 | In periodic mode, the period-consistency limit (−40 dB) cannot separate noise from non-stationarity. A periodic capture with per-period SNR below about 40 dB is rejected as `NON_STATIONARY` even when the device is LTI. | Synchronous averaging of noisy periodic captures is not usable at the default setting | LAB-TF-022, -023 | M2.10 (noise-aware limit) |
| LIM-45 | Linearity classification uses two levels and one repeat. Deviations are relative to max\|H\|, so a level dependence confined to low-level bins (more than 40 dB below the maximum) can stay under the 1 % limit. Nonlinearity is labelled, not quantified. | `lti_consistent` is weak evidence; not a proof | LAB-TF-024, -025 | M2.5 |
| LIM-46 | No uncertainty is reported for H, phase, group delay or IR (`not_estimated`). Lab tolerances are a-priori numerical bounds. | Results carry no confidence intervals | Report schema | M2.10 |
| LIM-47 | All M2.1 validation uses synthetic float64 captures from mock processors. No plugin, product or hardware was measured. In the CLI tests, float32 WAV quantisation limits agreement to about 1e-7. | Real-capture behaviour (noise, clock drift, converters) is untested beyond the synthetic defects | `tests/integration/test_transfer_cli.py` | M3 onwards (separate authorisation) |
| LIM-48 | Single-input single-output only: no multichannel or MIMO transfer functions, no inter-channel phase. | Stereo devices are measured channel by channel | `transfer_cmd.py --channel` | M2.7 |
| LIM-49 | The reference partial-fraction routine refuses repeated poles. The fixtures avoid them, and closed forms are used for combs. | Reference coverage | `test_repeated_or_unstable_poles_are_refused` | Extend if a fixture needs repeated poles |
| LIM-50 | Configuration 2.0.0 is the index default on `development/m2-advanced`, which departs from the documented procedure (default changes need owner approval) until the owner decides. | Procedure | `docs/MEASUREMENT_CONFIGURATION.md` "Version 2.0.0" | **Closed:** the owner approved 2.0.0 as the M2 development default (OWNER-015) |
| LIM-51 | Fixtures 21–25 are negative-kind cases numbered LAB-TF-021…025, following the specification's fixture list, not the LAB-*-Nxx convention. The defective-device fixtures use LAB-TF-N01…N05. | Naming convention | `docs/TEST_INVENTORY.md` | **Closed:** identifiers retained by owner decision (OWNER-017) |

## Open: environment and reproducibility

| ID | Limitation | Impact | Evidence | Closure |
|---|---|---|---|---|
| LIM-20 | Seeded noise streams are identical only for the same NumPy version (PCG64 via `default_rng`). Statistical lab cases use fixed seeds and 5σ bounds. | Changing the NumPy pin can move statistical results (within bounds) | Lock pins numpy 2.5.3 | Re-verify on every dependency update (`docs/DEPENDENCY_MANAGEMENT.md`) |
| LIM-21 | Cross-platform agreement (checked by `compare_platforms.py`, which since LAB-M1-013 rejects incompatible evidence) is evidence for the three CI environments (GitHub-hosted runner images, reference Python 3.13.17). It does not prove equivalence on other machines. Same-OS, different-CPU runs differ at the 1e-15 to 1e-8 level in noise-dependent values. Example: CI Linux versus the build sandbox Linux on identical code, largest measured-value difference 1.6e-8 and a 3.5e-15 relative difference in two computed tolerances, with no verdict change. | Results are reproducible to stated tolerances, not bit-for-bit across machines | `scripts/review/compare_platforms.py`, `scripts/review/compare_lab_checks.py` | Accepted; platform tolerances in configuration |
| LIM-22 | macOS and Windows were never run interactively by the implementer. Their evidence is CI only. | Evidence limited to CI runner images | `ci-evidence/` | Owner or tester run on target hardware before release |
| LIM-23 | Python 3.12 and other 3.13 patch releases are not reference environments. | Results from them are flagged `is_reference_version: false` | `scripts/check_python.py` | Policy (LAB-M1-009) |
| LIM-24 | No automated security monitoring of dependencies | Advisories must be noticed manually | `docs/DEPENDENCY_MANAGEMENT.md` | Owner: enable Dependabot alerts |
| LIM-25 | CI evidence committed to the branch grows the repository by about 115 to 156 KB (compressed) per evidence run. Evidence commits are now opt-in (`[evidence]`). | Repository growth | `docs/DEPENDENCY_MANAGEMENT.md` | Owner: branch protection on `main`; evidence retention decision |
| LIM-26 | The lock files embed a generation timestamp. A change to the lock workflow or generator with unchanged pins therefore produces a timestamp-only regeneration commit (example: `8c98c65`, which shows identical hashes 48 minutes after `396fde5` and so also demonstrates reproducible generation). | Noise commits on the branch | `git diff 99db6a2 8c98c65` (three header lines only) | Housekeeping: drop the timestamp or ignore header-only changes (M2) |

## Open: governance

| ID | Limitation | Closure |
|---|---|---|
| LIM-30 | `acceptance-draft-0.1` targets (transparent profile) are provisional, not universal release requirements, and not owner-approved. The modern, character, vintage and hardware profiles are undefined. | Owner approval per profile |
| LIM-31 | No baselines exist, and none has been approved. Regression comparison thresholds are undefined. | M5, with explicit owner approval |
| LIM-32 | Licence status is provisional (proprietary notice). Distribution obligations are not yet active. Future GPL/AGPL components (Pedalboard, pluginval, JUCE under AGPL) need boundary decisions. | Owner, see `docs/THIRD_PARTY_LICENSES.md` |
| LIM-33 | Lab tolerances were chosen by the implementer. Two bounds (development findings F4 and F5) were relaxed after observation during M1 development, with rationale recorded. None was changed in the review or acceptance rounds. | Independent review; any change needs a new configuration version |
| LIM-34 | No product has been measured. There are no listening, certification, benchmark or real-time claims. | M3 onwards |

## Closed during M1 (traceability)

| Former limitation | Closed by |
|---|---|
| Lock files without hashes | LAB-M1-010: hashed locks, `--require-hashes` installs on three platforms |
| Actions pinned by tag; Node.js 20 deprecation warnings | LAB-M1-010: SHA-pinned v7/v8 actions (Node 24) |
| Python `>=3.12` declared, patch not pinned | LAB-M1-009: 3.13 only, reference 3.13.17 |
| Placeholder licence field | LAB-M1-011: proprietary notice and `LicenseRef` expression |
| Hard-coded validity thresholds | LAB-M1-012: versioned configuration recorded in every report |
| Dominant component treated as fundamental; ambiguous latency accepted; unchecked fit conditioning; unflagged order-limited THD; biased band edges | LAB-M1-001 to 006 (review response) |
| Reference `white_noise_band_power_stats` treated the last bin of odd N as a Nyquist bin (latent; no earlier use touched it) | Development finding F9 (acceptance round), found by the new endpoint tests |
| Cross-platform comparator could fall back to default platform tolerances when reports disagreed | LAB-M1-013 (M1 closure): explicit rejection rules, exit code 2, CI job `cross-platform comparison`, 47 positive, negative and mutation tests |
| Group delay versus frequency not measured (LIM-02) | M2.1 transfer analyzer (DSP-004), pending independent review |
| Unregularised deconvolution accepted masked bins with rounding-level energy (development finding F1, M2.1) | `impulse.deconvolve` requires every bin to pass the masks when beta = 0; regression test `test_unregularised_deconvolution_needs_full_excitation` |
| Reference partial fractions accepted numerically split double poles on macOS (development finding F2, M2.1; CI run 46486961712, macOS only) | `reference.transfer.POLE_SEPARATION_MIN = 1e-6` (root finders split an m-fold root by ~eps^(1/m)); platform-independent regression test `test_numerically_split_double_pole_is_refused_on_every_platform` |
