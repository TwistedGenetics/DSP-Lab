# Round 7 report: M2.4 and M2.5 production increments, M2.6 round 6, Beta 3 drum evaluation (2026-12-08)

Follows `ROUND_6_REPORT.md`, under OWNER-025. Branch `development/m2-advanced`. Nothing was merged into `main`,
promoted, tagged or integrated into a product; the product repository was read only; no repository setting was
changed. **Claude implements; ChatGPT reviews independently; the owner retains final approval.**

Validation:
- **Final regression on committed source** `1044ec7`: 2626 passed, 1 skipped (a cost skip, by design), 1 xfailed
  (F-M2.2-C1, strict, retained); validate-lab 167/167 PASS; CRLF suite: the same counts. Record:
  `results/checkpoint19/full_regression_1044ec7.txt`.
- **Binding CI:** run **48165037641** on `f96a784` passes on Linux x64, macOS ARM64 and Windows x64; the comparator finds them
  compatible. Evidence commit `549c987`. First attempt.

## 1. Twisted Tracker: Beta 3 drum correction (full report: `PRODUCT_TEST_TWISTED_TRACKER_02.md`)

- **The click is gone:** worst re-hit step 1.9× the drum's own attack, against 26.9× before.
- **Nothing else changed:** 224 of 310 reference renders are bit-identical; the 86 that differ are exactly the re-hit
  renders of kick, toms and rim shot. Single hits are identical.
- **Attack preserved** on every re-hit. The alternative (envelope ramp) loses most of the 909 kick's click.
- **Peak level:** unchanged or lower at 16ths and 32nds. In rolls of 22 ms and faster it rises by up to 4.7 dB
  (absolute peak 1.39 per channel against 0.96).
- **Bass:** kicks within ±1 dB down to 11 ms; low and mid toms lose up to 4.2 dB at 5.5 ms.
- **Real-time:** 0 allocations, block-size independent, +22 % to +27 % cost in the worst case measured.
- The product's own figures and mine agree where they overlap (1.7× and 1.9×; +4.7 dB both).
- **Recommendation: keep the 3 ms correction.** The peak rise in very fast rolls is the owner's call.
- **Cross-build tolerance, provisional: 1 × 10⁻⁵ (−100 dBFS).** A second compiler changes nothing (310 of 310
  bit-identical); fused multiply-add moves the audio by at most 1.2 × 10⁻⁶. No macOS or Windows build has been
  measured (LIM-109).
- The 310 original reference renders are retained unchanged.

## 2. M2.4 resampling: production increment 1

- `analysis/resampling.py`: ratio declaration, stimulus plan, prototype recovery, certified band figures, component
  lines. `signals/resamplers.py`: converter templates, seven defective converters, two heritage fixtures kept apart.
- Against the independent reference: plan agreement exact on more than 2000 ratio pairs; prototype recovery bitwise
  on eight prototypes up to 1281 taps; band figures within 0.0069 dB; line deviation at most 1.5 × 10⁻¹⁶.
- All seven defects are exposed. The heritage fixtures pass against their declared kernels and are never given a
  defect status.
- 87 tests, 13 mutations. One mutation (FFT rounding term omitted) cannot be exposed by any declared check.
- **Not done:** fractional delay, latency and round trips; four defects; three heritage fixtures.

## 3. M2.5 nonlinear DSP: production increment 1

- `analysis/nonlinear_lines.py` (harmonic plan, harmonic measurement, THD, capture threshold) and
  `analysis/static_curve.py` (level sweep, memory tests, static curve, compression); fixtures with exact answers.
- Polynomial harmonics agree to 1.4 × 10⁻¹⁶; clip harmonics to 4 × 10⁻¹⁷ against a direct sum; the quantiser check
  distinguishes mid-rise from mid-tread at sample level.
- The 1 dB compression point is 0.184 dB from the exact root on the 3 dB level grid: an interpolation error of the
  declared grid, reported and not tuned away.
- 37 tests, 17 mutations.
- **Not done:** intermodulation distortion, THD+N, several fixtures. Uncertainty fields are computed but not
  validated.

## 4. M2.6 statistics: round 6

- **Coloured noise (E6-LP, pre-registered, one run): passed.** A rule fixed in advance allowed 16 of 24 conditions
  (coverage 0.944–0.960) and withheld 8, each of which was as bad as predicted (worst coverage 0.623).
  A later look, labelled post hoc, shows the record's own tests cannot license the procedure; it needs a declared
  noise colour. It stays a reference.
- **Estimated-scale phase interval (E6-T, pre-registered, one run): FAILED as registered**, on one of four rules: a
  prediction that the simpler interval under-covers at 16 degrees of freedom was wrong (it covered 0.9498). The new
  interval met its own coverage rules. It is not adopted on a failed experiment.
- **Shared functions:** one Clopper–Pearson interval and SciPy-free F, t, noncentral-F and binomial functions,
  checked against SciPy.

## 5. M2.3

No new work this round. Gate revision 2 waits for independent review before it is switched on. Stage E is not started.

## 6. Limits of this round (LIM-108)

- The M2.4 and M2.5 modules are validated deterministically only. No binding statistical experiment has run, no
  reserved seed is spent, and the modules are not yet connected to lab cases, reports or configuration.
- Everything here awaits independent engineering review, as the authorisation requires.

## 7. CI and expenditure

- One run this round: the binding run 48165037641. All other validation was local.
- Estimated gross usage, December to date: $27.09 against the $60 budget (`results/ci/ci_usage_2026-12-08_2330.json`);
  this run about $1.30. Estimates before included minutes, not actual charges.

## Decisions requested from the owner

1. **Beta 3 drum correction:** accept the 3 ms correction as it is (recommended), or ask the product session for a
   variant that limits the peak in rolls faster than 32nds.
2. **M2.2 baseline revision 2:** accept or not (open since checkpoint 19; recommended: accept).
3. **A real cross-platform render pair** for the tolerance needs the product's CI to run two DSP-Lab drivers on
   macOS and Windows. I have not asked the product session. Say if and when that may be requested.

For independent review: both production increments and their open questions, E6-LP, E6-T, gate revision 2, the
round-7 decisions in `docs/MATHEMATICAL_CONTRACTS.md`.
