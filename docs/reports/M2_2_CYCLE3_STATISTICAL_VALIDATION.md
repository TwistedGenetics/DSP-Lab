# M2.2 cycle-3 statistical validation (configuration 7.0.0)

Review document 12 §§7, 10, 11. Status: **evidence for independent verification; not self-certified.** The verdicts
below are the pre-registered criteria evaluated by the frozen script; they are not an approval of 7.0.0.

| Item | Value |
|---|---|
| Candidate | configuration 7.0.0 (`c0db2209bba1ad3f3a6518cfc87594f0fdb0b39d503330378bcf1edd9ea26016`), `impulse.secondary-paths` revision 3 |
| Script | `scripts/m2_2/detection_statistics_v3.py` (generation revision 1); cycle-1 and cycle-2 helpers reused unchanged |
| Calibration | root 202612039001 (new), commit `34e5e07` (clean), `results/m2.2/cycle3/calibration.json` |
| Freeze | commit `adfe0c2`, `results/m2.2/cycle3/FROZEN.json` (criteria SHA-256 `8da41f76…a0fdb`, calibration result SHA-256 `2d43eae6…`) |
| Held-out | root 6811335227627918038 = int(sha256("DSP-LAB M2.2 cycle 3 held-out adfe0c2…")[:16], 16) mod 2⁶³; run once at `adfe0c2` (clean); `results/m2.2/cycle3/heldout.json` |
| Spent / inspected roots refused | 2026120101, 2026120199, 2026120201, 8621589100574668733 |
| Platform of the binding runs | Linux x86-64, CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1 (development container), 2 workers |
| Cross-platform | CI `m2-statistics`: routine run 46715519135 (387 captures); held-out run 46722330710 (§6) |

## 1. Identical-input design (§10)

Every trial is a capture specification (family, seed, parameters). `generate` makes each capture once — stimulus,
device output, noise reference — and writes it to an archive: `manifest.json` plus NumPy `.npz` shards (little-endian
float64, lossless and portable). The manifest records, per capture, the fixture identifier, family, capture mode,
seed, generator revision, sample rate, configuration identifier, ground truth, data type, dimensions and the SHA-256 of
each array (stimuli are stored once and referenced by hash); and the SHA-256 of each shard file. `analyse` verifies
every file and array hash before it analyses anything, and each worker re-verifies the arrays it loads; an archive that
does not verify is refused (`tests` of the tooling: a one-ulp change of one sample was detected). Generation
reproducibility (the same specification gives the same bytes on another machine) is separated from analyser
reproducibility (the same bytes give the same results on another platform):

- generation: the routine archive generated in the development container (Python 3.13.18) and by CI on Linux x64
  (Python 3.13.17) were **bit-identical, 387 of 387 captures** (run 46715519135, `results/m2.2/cycle3/ci/`); the
  held-out archive was not: every sweep capture (3134) differed at rounding level on the CI runner of run
  46722330710 (CPU-dependent SIMD transcendental functions in the sweep stimulus; direct captures identical; LIM-94);
- analysis: the CI archive was analysed on macOS ARM64, Windows x64 and Linux x64 (§6).

Archive sizes: routine ≈ 38 MB, calibration and held-out 668 MB each. The full archives are not committed (LIM-92);
their per-capture digests are (`results/m2.2/cycle3/archive/*-captures.json`), so any regeneration can be verified.

## 2. Pre-registered criteria and false-positive statements (§7)

The 13 cycle-2 criteria are kept with their meaning (FP-1 … MUT-1; `ACCEPTANCE_V2`). FP-1 to FP-3 test **consistency
with the design false-alarm probability** P_FA = 1 % (count ≤ the binomial (1 − α) quantile at P_FA, α =
`detection_test_alpha` = 0.001): passing them is a **failure to reject** H0: p ≤ P_FA, not evidence that the rate is
below 1 %. The cycle-2 result is not redefined.

**FP-5 (new, pre-registered before the calibration run).** The claim "the trusted false-positive rate per echo-free
response is below 1 %" is tested one-sided: H0: p ≥ 0.01 against H1: p < 0.01, rejected when the one-sided 95 %
Clopper–Pearson upper bound of the pooled rate is below 0.01. Sample size n = 4000 echo-free responses (2000 direct,
2000 sweep): the test passes when at most 29 responses carry a trusted false arrival (upper bound at 29: 0.987 %; at
30: 1.016 %). Size at p = 1 %: 0.043. Power: 0.999 at p = 0.4 %, **0.978 at 0.5 %**, 0.929 at 0.56 % (the cycle-2
held-out rate, 9/1600), 0.475 at 0.75 %. The four statements are kept apart in every result: (i) failure to reject a
null (FP-1…3), (ii) evidence that the rate is below the target (FP-5 passed), (iii) an observed rate below the target
(reported, not a claim), (iv) a confidence interval consistent with the target (reported).

**FP-U (characterisation, not judged).** Responses with an untrusted secondary report or an ambiguous report, overall
and per device kind, with Clopper–Pearson intervals — so that excessive untrusted or ambiguous reporting is visible.

Sample sizes per phase (scale 1): FP 2000 + 2000; bandwidth 60 per bandwidth (1.25–20 kHz); multi 84 trials; FN 200
direct and 40 sweep per a/σ level (9 levels); resolution 20 per separation and mode; mutation 150 paired responses.

## 3. Results

| Criterion | Calibration (root 202612039001) | Held-out (root 6811335227627918038) |
|---|---|---|
| FP-1 trusted false arrivals, all modes (limit 61 of 4000) | PASS 6 | **PASS 2** |
| FP-2 per mode / bandwidth | PASS (direct 0/2000, sweep 6/2000) | **PASS** (direct 0/2000, sweep 2/2000) |
| FP-3 per noise kind | PASS (5 of the 6 with a ±3 dB misestimated reference) | **PASS** (2/861 coloured) |
| FP-4 analysis errors | PASS 0 | **PASS 0** |
| PD-1 direct detection vs theory (99.9 %) | PASS | **PASS** (a/σ = 6: 166 in [165, 193]; 7: 193 in [192, 200]) |
| PD-2 sweep a/σ ≥ 8 (CP lower ≥ 0.95) | PASS 160/160 (0.977) | **PASS 160/160 (0.977)** |
| PD-3 per bandwidth TP (CP lower ≥ 0.85) | PASS 59–60/60 (≥ 0.911) | **PASS** 58/60 at 2.5 kHz (0.885), 60/60 elsewhere |
| ASSOC-1 multi-arrival TP and trusted FP | PASS 208/208, 0 trials | **PASS 207/207, 0 trials** |
| LOC-1 p95 \|z\| ≤ 3 per bandwidth | PASS 1.56–2.26 | **PASS 1.61–2.08** |
| LOC-2 \|mean z\| ≤ 3/√n | PASS | **PASS** (largest 0.218 vs 0.416 at 1.25 kHz) |
| EST-1 level error rms | PASS | **PASS** (direct a/σ 8: 1.15 vs 1.63 dB) |
| RES-1 resolution amplitude errors | PASS 0 | **PASS 0** |
| MUT-1 noise reference biased low | PASS (51 vs 0 discordant) | **PASS** (39 vs 0, p = 1.8e-12) |
| **FP-5 one-sided < 1 %** | PASS (upper 0.296 %) | **PASS (upper 0.157 %)** |

All 14 pre-registered criteria pass in both phases. The cycle-2 held-out failed LOC-1 (p95 |z| up to 3.6); with
noise-weighted estimates the p95 is 1.61–2.08 on the fresh held-out set.

**Held-out details.**
- Trusted false arrivals: `fp-02152` (2× oversampling round trip, 183 taps; 5 kHz sweep; coloured noise; delays 5132
  and 5184 samples) and `fp-03002` (linear-phase FIR 17 taps; 5 kHz; coloured; 3835 samples) — both far in the
  late, noise-dominated part of the capture.
- FP-U: 361 of 4000 responses (9.0 %) have an untrusted or ambiguous report: 177 untrusted secondary, 219 ambiguous;
  minimum-phase FIRs contribute 112 of 424 (26 %).
- Localisation rms (samples) by bandwidth: 0.47 (1.25 kHz), 0.35 (2.5), 0.22 (5), 0.12 (10); 20 kHz is a full-band
  kernel, where arrivals are placed on the sample grid and the integer truths give zero error (LOC-1/LOC-2 hold
  trivially there).
- 1.25 kHz (characterisation only, not judged): TP 52/60.
- Runtime: 493 s for 7174 captures; per capture median 0.022 s, p99 0.87 s, max 49.9 s (a paired mutation capture,
  analysed twice).

**Calibration details.** Trusted false arrivals 6/4000 (5 with a misestimated reference at 1430–2600 samples, 1 hum);
FP-U 376 (9.4 %); runtime 493 s, p99 1.18 s, max 33.2 s.

## 4. Statistical limits

- FP-5 establishes p < 1 % at 95 % confidence for the **generator's population** (device kinds, noise kinds and
  levels, capture modes and bandwidths of §2), not for arbitrary devices or noise (LIM-74 carries over).
- PD-1 at a/σ = 6 and 7 lies at the lower edge of the theoretical interval (166 vs 165; 193 vs 192): consistent, but
  near the edge; the sweep families show no such edge.
- PD-3 at 2.5 kHz: 58/60 with CP lower bound 0.885 (criterion 0.85).
- The multi-arrival family is small (84 trials); per-arrival statistics within a trial are not independent and are
  pooled only for ASSOC-1.
- LOC-1 is conditional on detection (only associated TPs are standardised): a selection effect, reported not
  corrected.
- The binding runs are on one platform; cross-platform agreement on identical inputs is §6 (0 outcome differences
  on three platforms for the CI-generated held-out archive, whose sweep captures differ from the local archive at
  rounding level).

## 5. Reproduction

```
PYTHONPATH=src python scripts/m2_2/detection_statistics_v3.py run calibration --archive /tmp/calib \
    --out results/m2.2/cycle3/calibration.json            # at 34e5e07
PYTHONPATH=src python scripts/m2_2/detection_statistics_v3.py freeze --out results/m2.2/cycle3/FROZEN.json
PYTHONPATH=src python scripts/m2_2/detection_statistics_v3.py run heldout --archive /tmp/heldout \
    --out results/m2.2/cycle3/heldout.json                # at adfe0c2; refuses any change since the freeze
python scripts/m2_2/capture_digests.py /tmp/heldout --out d.json --reference results/m2.2/cycle3/archive/heldout-captures.json
python scripts/m2_2/detection_statistics_v3.py verify --archive /tmp/heldout
```

## 6. Cross-platform agreement on identical inputs

**Routine (run 46715519135, 387 captures of the calibration root).** One archive generated on Linux x64,
bit-identical to the development generation; analysed on macOS ARM64, Windows x64 and Linux x64: identical inputs on
every platform; **0 outcome differences** (classification, trust, association counts, hit classes, mutation flags,
errors); identical verdicts; arrival/main estimates differ in 380 of 387 captures, largest difference 1.2 × 10⁻⁵
(samples or relative amplitude); 21 rows bitwise identical; diagnostics (noise scale, residual metrics) differ at
rounding level in 532 platform pairs. Raw logs: `results/m2.2/cycle3/ci/run-46715519135-*.log`.

**Held-out (run 46722330710, `[statistics-heldout]` on `0616867`).** The CI generate job derived the same root
(6811335227627918038) from the freeze commit and regenerated the 7174 held-out captures; the 668 MB archive was uploaded
as one artifact and analysed on the three platforms.
- *Generation reproducibility (development container vs CI Linux x64):* **not bit-identical** — 4040 captures
  identical (every direct-mode capture: FP 2000, FN 1800, resolution 240), **3134 different (every sweep capture)**.
  The routine run's sweeps had been identical (387/387); the sweep stimulus uses NumPy transcendental functions whose
  SIMD implementation depends on the CPU features of the runner, so the last bits of the stimulus differ between
  machine types. The binding local held-out and the CI held-out therefore analysed inputs that differ at rounding
  level in the sweep captures (LIM-94).
- *Analyser reproducibility (identical archive on macOS ARM64, Windows x64, Linux x64):* identical inputs; **0 outcome
  differences in 7174 captures**; **identical verdicts — all 14 criteria PASS on every platform**, trusted false
  arrivals 2/4000 on every platform (as in the local run); 532 rows bitwise identical; estimate differences in 7079
  captures, typically ≤ 2 × 10⁻⁵, largest 0.054 (fp-02140, macOS) and 0.047 (fp-03935): both are untrusted pairs of
  nearly coincident arrivals of opposite sign (0.14 and 0.66 samples apart, amplitudes ±0.055 and −10.4 / +11.5
  relative to the main arrival) — ill-conditioned joint fits whose estimates move with rounding (LIM-93); their
  classification is identical on every platform.
- Runtime of the held-out analysis (2 workers per runner): Linux 1356 s, macOS 559 s, Windows 1057 s.
Raw logs: `results/m2.2/cycle3/ci/run-46722330710-*.log`. A duplicate dispatch (46722330051) started by the same push
was cancelled before analysing.
