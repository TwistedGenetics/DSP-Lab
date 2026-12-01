# M2.2 statistical validation report: cycle 2 (configuration 6.0.0, `impulse.secondary-paths` revision 2)

Review document 11, sections 6, 7 and 10. **Held-out stage D ran once: 12 of 13 pre-registered criteria PASS, and LOC-1 FAILS.** The failure is preserved and reported, and its root cause is identified. Nothing was tuned after the held-out result. Configuration 6.0.0 is a candidate only: it is not approved and not promoted. This report does not certify M2.2.

## 1. Stages and identifiers

| Stage | Commit | Seed root | Result |
|---|---|---|---|
| A development | up to `41432e0` | development seeds only (424242, 515151, 616161, mutation panel 2026120260) | `docs/MEASUREMENT_MATHEMATICS.md` "Revision 2"; `tests/negative/test_secondary_paths_rev2.py` |
| B calibration | `41432e0` (clean) | 2026120201 (new; cycle-1 roots 2026120101 and 2026120199 refused by the script) | `results/m2.2/cycle2/calibration.json`, 1843 s, 11 of 13 PASS (LOC-1 and LOC-2 FAIL) |
| (performance change) | `02f96da` | — | Basis cache, identical values. Routine profile at both commits: identical inputs and outcomes (`routine_equivalence_41432e0_vs_02f96da.json`) |
| C freeze | `df920e31d5071f22bfbe95d09929ef6675fe4c43` | — | `results/m2.2/cycle2/FROZEN.json` |
| D held-out | `df920e3` (clean) | 8621589100574668733 = int(sha256("DSP-LAB M2.2 cycle 2 held-out " + df920e3…)[:16], 16) mod 2⁶³ | `results/m2.2/cycle2/heldout.json`, 1239 s |

**What the freeze record fixes:**
- configuration 6.0.0, SHA-256 `8daa3a178dce…`;
- revision 2, and the LF-normalised SHA-256 of `secondary.py`, `impulse.py`, `transfer.py` and both statistics scripts;
- the 13 criteria (hash `6e3b6ab1…`), unchanged by the calibration failure of LOC-1 and LOC-2;
- sample sizes, bandwidths, the association rule and the CI method;
- the calibration root and result hash, and the held-out seed rule.

The held-out script refuses to run if the configuration or any frozen source differs, or if the freeze record is not committed.

Environment: CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1, linux-x86_64, two worker processes. The cross-platform routine profile runs in `.github/workflows/m2-statistics.yml` (section 7).

## 2. Methods (section 6)

- **Detection categories, per arrival:**
  - TP: a reference arrival associated with a reported secondary arrival;
  - FP: a secondary arrival associated with no reference;
  - FN: an unassociated reference;
  - ambiguous: a reference associated with an ambiguous report;
  - untrusted: `trusted = false`;
  - errors: analysis exceptions, counted and never hidden.
- **Association.** One-to-one (Hungarian; `scipy.optimize.linear_sum_assignment`) on |delay error|. The gate is the kernel's −20 dB resolution half-width (at least 1 sample): beyond it, the report would be another lobe. The gate is not widened per result.
- **Localisation.** For each TP: signed and absolute error in samples, seconds and resolution half-widths; percentiles; and the error standardised by the exact Cramér–Rao standard deviation for white capture noise through the deconvolution, σ_d = (2a²/(nσ²) Σ_k ω_k² |X_k|² M_k)^(−1/2), which does not depend on the regularisation.
- **Confidence intervals.**
  - Clopper–Pearson exact binomial intervals.
  - FP criteria compare counts with the binomial (1 − α) quantile at P_FA = 0.01, with α = `detection_test_alpha` = 10⁻³.
  - One response per seed, so responses are independent draws. Arrivals within one multi-arrival response are not independent; they are pooled only for ASSOC-1 and are also reported per bandwidth.
  - Mutations use the exact one-sided McNemar test.

## 3. Held-out results (stage D, run once)

| Criterion | Verdict | Result |
|---|---|---|
| FP-1 trusted false positives, all modes | PASS | 9/1600 responses (0.56 %, CI 0.26–1.07 %); limit 30 |
| FP-2 per mode and per bandwidth | PASS | direct 0/800; sweep 9/800; 10 kHz 6/310 (limit 10), 5 kHz 3/172 (limit 7), 2.5 kHz 0/151, 20 kHz 0/167 |
| FP-3 per noise kind | PASS | misestimated reference 5/343, quantisation 2/163, white 2/356, coloured 0/382, hum 0/356 |
| FP-4 no analysis errors | PASS | 0 |
| PD-1 direct, every a/σ consistent with theory | PASS | all 9 levels |
| PD-2 sweep 10 kHz, a/σ ≥ 8 | PASS | 160/160, lower bound 0.977 |
| PD-3 narrow band (a/σ = 10) | PASS | 2.5 kHz 60/60 (lower bound 0.940); 5 kHz 59/60 (0.911); 10 kHz 60/60; 20 kHz 60/60. 1.25 kHz (not judged): 55/60 |
| ASSOC-1 multi-arrival | PASS | 213/213 references associated (lower bound 0.983); 0 of 84 trials with a trusted FP |
| **LOC-1** efficiency (p95 of \|standardised error\| ≤ 3) | **FAIL** | 1.25 kHz 3.75; 2.5 kHz 3.62; 5 kHz 3.16; 10 kHz 3.04; 20 kHz 0 (integer delays); the multi family is similar |
| LOC-2 no bias (\|mean standardised\| ≤ 3/√n) | PASS | the largest is 1.25 kHz: −0.34 (limit 0.40) |
| EST-1 level error | PASS | every a/σ ≥ 8 within 1.5 × the first-order noise limit |
| RES-1 no confident wrong estimate | PASS | 0 |
| MUT-1 noise reference biased low exposed | PASS | 68 to 0 discordant responses, p = 3.4·10⁻²¹ |

**Localisation in samples (held-out, bandwidth family, a/σ = 10):**

| Bandwidth | RMS | 95th percentile | Max | Resolution half-width |
|---|---|---|---|---|
| 1.25 kHz | 1.15 | 1.94 | 2.36 | 17 |
| 2.5 kHz | 0.69 | 1.27 | 1.68 | 9 |
| 5 kHz | 0.33 | 0.68 | 0.94 | 4 |
| 10 kHz | 0.20 | 0.39 | 0.59 | 2 |
| 20 kHz | 0 | 0 | 0 | 2 |

**Comparison with cycle 1** (held-out at 3186c76, revision 1, ±1-sample association):
- At 2.5 kHz, detection went from 31/40 to 60/60.
- The cycle-1 "delay error 1.02–2.18 samples" cases are TPs under the resolution gate. Their spread is now measured against the CRB (LOC-1) instead of being counted as misses.

**Untrusted reports** (no criterion; reported):
- 81 of 1600 echo-free responses carry a false report, of which 72 are untrusted only.
- These are mostly direct responses analysed with a noise reference whose level is 3 dB low or 3 dB high ("misestimated"). The untrusted flag (below σ + 20 dB) marks them.

## 4. Failed cases (`results/m2.2/cycle2/heldout_failed_cases.json`)

- **9 trusted FP responses.**
  - 8 are finite-length linear-phase FIR or resampler responses (5 and 10 kHz sweeps), with a false arrival 16–32 samples before or after the main path, i.e. at the filter's end taps (LIM-71). The paired-echo rule did not pair them; in most of them the mirror is inside the main cluster.
  - 1 is a far noise exceedance (3307 samples, misestimated reference).
- **6 missed references:** 5 at 1.25 kHz (not judged) and 1 at 5 kHz.
- **39 localisation exceedances** (|standardised| > 3) across the bandwidths.

## 5. Root cause of the LOC-1 failure (`scripts/m2_2/cycle2_analysis.py`)

The analyser fits arrivals by **unweighted** least squares on the reconstruction. The reconstruction noise is coloured: its power is |G_k|² nσ², with G = X* M/(|X|² + β max|X|²). The maximum-likelihood (noise-weighted) fit would reach the CRB; the unweighted fit is unbiased but loses efficiency. The predicted standard deviation of the unweighted delay estimate, relative to the CRB, matches the observed spread:

| Bandwidth | Predicted sd / CRB | Observed RMS of the standardised error |
|---|---|---|
| 1.25 kHz | 2.01 | 2.23 |
| 2.5 kHz | 1.76 | 1.97 |
| 5 kHz | 1.58 | 1.54 |
| 10 kHz | 1.42 | 1.54 |

The estimates are unbiased (LOC-2 PASS). Their spread is about 1.4–2.2× the bound, so the 95th percentile exceeds 3.

**Remedy (not applied):** a noise-weighted fit (weights ∝ 1/|G|², i.e. the frequency-domain ML estimator; Pintelon and Schoukens) as a new analyser revision. Per section 10 it would need a new calibration and a **new** held-out set. The root 8621589100574668733 is now spent.

## 6. Mutation suite (section 8; development panel, `results/m2.2/cycle2/kernel_model_mutations.json`, at `df920e3`)

202 paired items. An item is worse when the mutant adds a false arrival or misses a reference that the candidate did not.

| Mutation | Intended direction | Worse / better | p | Exposed |
|---|---|---|---|---|
| disable | permissive | 7 / 3 | 0.17 | no |
| underestimate (×0.1) | permissive | 5 / 3 | 0.36 | no |
| overestimate (×10) | conservative | 6 / 1 | 0.062 | no |
| ignore amplitude error | permissive | 0 / 1 | 1 | no |
| ignore delay error | permissive | 1 / 0 | 0.5 | no |
| ignore W | permissive | 53 / 0 | 1.1·10⁻¹⁶ | **yes** |
| ignore M | permissive | 4 / 2 | 0.34 | no |
| sidelobes as arrivals | permissive | 4 / 2 | 0.34 | no |
| suppress genuine echoes | conservative | 15 / 1 | 2.6·10⁻⁴ | **yes** |
| promote ambiguous to trusted | permissive | 14 / 6 | 0.058 | no |

**The suite exposes one permissive and one conservative mutation at p < 0.05, not all ten.** This requirement of section 8 is **not met**.

Most mutations act only where the measured mismatch is non-zero (real dispersion), and the panel has too few such items for power. For example, `disable` is worse on 5 of 24 dispersive items. Recommended for the next cycle: a larger targeted dispersive and composite panel, sized by a power calculation before running it.

An earlier development run of a smaller panel, at `41432e0` with a one-sided metric, exposed `overestimate`, `ignore M` and `promote ambiguous`. That run is not used as evidence.

## 7. Platform comparison

**m2-statistics** run 46672475749 (routine profile, scale 0.05, at `0dbf7f0`) succeeded on all three platforms. The comparison job (log; the artifact download is blocked by the session proxy) found **no verdict differences**.

- **Analyser outcome differences: 0** among trials with identical inputs.
- **Input digests differed** in 110 of 160 echo-free trial comparisons, and in all bandwidth (30) and multi-arrival (16) comparisons. The seeded draws are the same, but the generated captures differ in low-order bits between platforms (floating-point signal generation). Outcomes of those trials are therefore not attributed to the analyser.

Decision on inputs (section 11): the digests are recorded. Archiving the Linux reference captures and reusing them on every platform, which would separate generation from analysis completely, is recommended for the extended profile. It is not implemented (LIM-75 is narrowed, not closed). The held-out itself ran on one platform.

## 8. Reproduction

```
PYTHONPATH=src python scripts/m2_2/detection_statistics_v2.py calibration --out results/m2.2/cycle2/calibration.json   # at 41432e0
PYTHONPATH=src python scripts/m2_2/detection_statistics_v2.py freeze --out results/m2.2/cycle2/FROZEN.json
PYTHONPATH=src python scripts/m2_2/detection_statistics_v2.py heldout --out results/m2.2/cycle2/heldout.json          # at df920e3, once
PYTHONPATH=src python scripts/m2_2/cycle2_analysis.py --out results/m2.2/cycle2/heldout_failed_cases.json
PYTHONPATH=src python scripts/m2_2/kernel_model_mutations.py --out results/m2.2/cycle2/kernel_model_mutations.json
python scripts/m2_2/compare_statistics.py <dir-of-platform-results> --out comparison.json
```

## 9. Decision requests

1. Accept or reject the cycle-2 held-out result with LOC-1 failed. It is an efficiency failure with an identified root cause; detection, false-positive, association, bias and estimation criteria pass.
2. Authorise a cycle 3 (noise-weighted fit, larger mutation panel, new held-out), or accept the localisation spread as a documented limitation (LIM-82).
3. Configuration 6.0.0 remains a candidate. Approval and promotion are owner decisions.
