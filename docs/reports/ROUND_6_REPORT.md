# Round 6 report: M2 progress and practical audio measurement (2026-12-08)

Follows `CHECKPOINT_19_REPORT.md` and `PRODUCT_TEST_TWISTED_TRACKER_01.md`, under the owner's instructions of
2026-12-08 (OWNER-024 and the continuation instruction). Branch `development/m2-advanced`. Nothing was merged into
`main`, promoted, tagged or integrated into a product; the product repository was not touched in this round; no
repository setting was changed. **Claude implements; ChatGPT reviews independently; the owner retains final approval.**

Validation:
- **Final regression on committed source** `a279d7f`: 2452 passed, 1 xfailed (F-M2.2-C1, strict, retained);
  validate-lab 167/167 PASS; CRLF suite 2452 passed, 1 xfailed. Record:
  `results/checkpoint19/full_regression_a279d7f.txt`.
- **Binding CI:** run **48146449403** on `91a2e3d` passes on Linux x64, macOS ARM64 and Windows x64 (2452 passed, 1 xfailed
  on each; validate-lab 167/167); the comparator finds them compatible. Evidence commit `aa3a72c`. First attempt.

## 1. M2.3 aliasing and oscillator analysis

- **Gate revision 2: implemented beside revision 1, not in force** (`docs/M2_3_GATE_REVISION_2_DESIGN.md`, committed
  before the code). It only restricts revision 1:
  - a phase interval is withheld below SNR 5.5 and is never more than `approximate`;
  - lines closer than the weight's main-lobe half-width are withheld (`OVERLAPPING_COMPONENTS`);
  - a residual check flags a suspected unmodelled neighbour without naming its origin;
  - a non-detection carries its detection limit, or is `not_assessed`. Nothing is reported as absent.
- 50 tests, 8 mutations. Revision 1 results are unchanged. Stage D (oscillator models) is as reported at checkpoint 19.
- **Not done:** wiring revision 2 into the aliasing entry point (it waits for review); Stage E.

## 2. M2.4 resampling and M2.5 nonlinear DSP

- **Pre-registrations, Revision 3 addenda** (insertions only; no evaluation data exist): the round-5 decisions are
  now in the documents that will be frozen (detection fixtures with ν ≥ 1000; quantiser sample-level check; the
  additive capture threshold and the mutant definitions as proposals; the refuted C21 check kept).
- **Blocked on approval:** production code for M2.4 and M2.5 and their binding experiments. They need the owner's
  three choices (below) and the independent review of Revision 3.

## 3. M2.6 statistics

- **Shared statistics catalogue** (`docs/M2_6_SHARED_STATISTICS_CATALOGUE.md`): 32 functions mapped across M2.3–M2.6.
  Clopper–Pearson exists in eleven script copies; they agree to rounding. Nothing was rewired.
- **Phase interval at low SNR (LIM-104).** Experiment E5-P was pre-registered, amended before its script, and run
  once: all rules passed.
  - The existing delta-method interval covers 0.882, 0.911, 0.933 and 0.941 at SNR 1.5, 2, 3 and 4 (nominal 0.95).
  - The new calibrated interval covers 0.976–0.977 at every SNR tested.
  - Limits: isotropic, known covariance only. It is a reference, not yet used by the gate.
- **Coloured noise:** a procedure is written and its exact law implemented. It is not validated by experiment; its
  own table shows the covariance up to 2.5 times too large where the spectrum is steep.
- Honest notes: E5-P took 376 s against the two-minute rule; the amendment text gives the constant as ≈ 2.265, the
  computed value is 2.2668.

## 4. Practical audio measurement

| Capability | State |
|---|---|
| Retrigger behaviour | `repeat_hit_steps`: step at each repeated hit over the first-hit onset. Tests reproduce the drum mechanism and its predicted jump |
| Click detection | `recurring` separates per-cycle waveform flanks from isolated jumps. Characterised (LIM-106): reliable in smooth low material, **blind in bright or noisy material** |
| Oscillator aliasing | `audio_measure.py aliasing`: harmonics, predicted fold frequencies, and unexplained lines kept separate. Naive saw against the exact model: 8.7 × 10⁻¹³ dB |
| Distortion | `audio_measure.py distortion`: THD and THD+N with harmonic levels |
| Resampling quality | `audio_measure.py resample`: level error and image lines. 44.1→48 kHz first image: −32.7 dB (hold), −65.4 dB (linear), within 0.01 dB of the kernel spectrum |
| Audio regression | **310 Twisted Tracker reference renders retained** in the repository (35.5 MB), with `verify`, `unpack` and `compare` |

- Every tool reports measurements with a note that aliasing, imaging and quantisation can be intentional. None gives
  a verdict.
- A defect in my own new comparison tool (wrong sample index for stereo files) was caught by its test before commit.
- **Not done:** the new aliasing, distortion and resampling tools have not been run on Twisted Tracker. Only drum and
  one sample render exist; tonal synth and sampler-pitch renders would need new drivers.
- On a double-precision band-limited saw the gate reports 12 lines "detected" at about −335 dBc, because rounding
  error is not white noise. Summaries therefore count only lines above a provisional −120 dB display floor.

## 5. CI and expenditure

- Two runs since checkpoint 19: one routine Linux run (product test 01) and one binding run (48146449403).
- Estimated gross usage, December to date: $25.79 against the $60 budget (`results/ci/ci_usage_2026-12-08_2015.json`);
  these two runs about $1.18. Estimates before included minutes, not actual charges.
- A local full regression was stopped at 98 % by a time limit I set too short, and was run again in full.

## Decisions requested from the owner

1. **M2.4 and M2.5: authorise production implementation and binding experiments**, with: family-wise α = 0.05;
   power 0.80 at n = 2000 (or 0.99 at n = 4000); accepting a 2.9 % chance that a correct resampler fails one held-out
   statement. All three as recommended, or say otherwise.
2. **M2.2 baseline revision 2:** accept or not (still open from checkpoint 19).
3. **A tolerance for cross-platform render comparison** is needed before a macOS or Windows build of Twisted Tracker
   can be compared with the retained reference. No recommendation yet: it needs one measured cross-platform pair.

For independent review: gate revision 2 design and open questions (hann 2 or 3 bins; N < 512 conditional or
withheld; anisotropy bound), E5-P, the catalogue, Revision 3 of both pre-registrations.
