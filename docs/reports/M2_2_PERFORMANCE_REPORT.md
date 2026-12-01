# M2.2 performance report (corrective cycle 3)

Review document 12 §9. Stage A (development). Status: **evidence for independent review**; the runtime budget below is
a proposal for an owner decision, not a mandatory threshold.

| Item | Value |
|---|---|
| Analyser | `impulse.secondary-paths` revision 3; revisions 1 and 2 reproduced by configurations 5.0.0 and 6.0.0 |
| Final panel | `results/m2.2/cycle3/performance.json` (commit `34e5e07`, analyser code of `2ef878b`; Linux x86-64, CPython 3.13.18, NumPy 2.5.3; run alone on a 2-core development container) |
| Earlier panels | cycle 2: `results/m2.2/cycle2/performance.json` (commit 41432e0); before the cycle-3 search changes: `results/m2.2/cycle3/performance_b5a3a39.json` (analyser of b5a3a39; that panel ran concurrently with another analysis process, so its times are indicative only) |
| Equivalence evidence | `results/m2.2/cycle3/equivalence/` (`scripts/m2_2/equivalence_check.py`) |
| Reproduce | `PYTHONPATH=src python scripts/m2_2/performance.py --out performance.json`; `python scripts/m2_2/equivalence_check.py --tree A --out a.json` per tree, then `--compare a.json b.json` |

Times are the median of three runs of one analysis (`analyse` only; capture generation and deconvolution excluded),
with the peak Python heap from `tracemalloc` on a fourth run.

## 1. Profiling first (review document 12 §9)

The worst case of cycle 2 (high-Q peaking, Q 30, 1 kHz, 10 kHz sweep: 77 s) was profiled with cProfile on the
revision-2 analyser (b5a3a39, 45 s in that environment):

- `refine` (joint Gauss–Newton refinement): 256 calls, 25.2 s cumulative (12.4 s own time: complex Jacobian
  products over 32 769 bins);
- `mismatch_one` / `model_terms` (measured mismatch per arrival): 4002 / 515 calls, 15.2 s;
- spectrum and derivative evaluation: 19 393 / 8 329 calls, 6.3 s / 3.4 s; FFTs 10.5 s.

A trace of the matching pursuit showed why `refine` was called 256 times: the pursuit **added and pruned the same
arrival 248 times**, each time one sample away from the pruned position (the admission test, with the arrival's own
lobe excluded from the threshold, is weaker than the retention test, which uses the full model terms). It stopped
only at the iteration limit 4 × 64 and then reported "component limit (64) reached" although only 9 arrivals were
modelled. The time was therefore a convergence failure, not a cost of the measured term itself.

## 2. Changes

| Change | Kind | Output effect | Evidence |
|---|---|---|---|
| Active-bin spectrum and derivative evaluation | optimisation, all revisions | bitwise identical | e1cfb08 → 9e7057e, 18 of 18 panel outputs |
| Reported mismatch diagnostics computed once at the end | optimisation | bitwise identical | same |
| Per-refinement cache of S(d) | optimisation | bitwise identical | 9e7057e → b5a3a39, 18 of 18 |
| Next candidate taken from the same array after a below-floor candidate when the pass pruned nothing | optimisation (early convergence of identical recomputation) | bitwise identical, same iteration count | 28 of 28 panel outputs with and without it (`0a5407f_without_shortcut_vs_0a5407f.json`), including the high-Q case with the bounded search (29.3 s → 21.9 s) |
| Bounded search (`pruned_arrival_reentry = excluded_on_repeat`, configuration 7.0.0 only) | method change (convergence safeguard, "bounded candidate searches") | changes outputs only where the pursuit cycles | development data: 5 of 1797 captures changed, no trusted outcome changed (corrective report §4) |

No mathematical safeguard was removed. Configurations 5.0.0 and 6.0.0 give bitwise-identical outputs before and after
all cycle-3 changes (14 of 14 panel settings, `1701181_vs_2ef878b.json`). Under the revision-3 selections, the
estimates differ by design (noise-weighted re-estimation), not by optimisation.

Considered and not implemented, with reasons: incremental mismatch-envelope updates and recalculation of affected
terms only (the cycling, not the term, was the dominant cost; an incremental update would change floating-point
summation order and needs a tolerance study); restricting the refinement's Jacobian products to active bins (changes
BLAS summation order — not bitwise; a ~2.5× gain at 10 kHz is available if a tolerance-based equivalence is
accepted); factorisation reuse across Gauss–Newton steps (the normal matrix changes every step).

## 3. Results — typical and worst case

| Case | rev 1 (5.0.0) | rev 2 (6.0.0) | rev 3 (7.0.0) | rev 3 peak heap MiB | rev 3 modelled arrivals |
|---|---:|---:|---:|---:|---:|
| direct, 4096 samples, one echo | 0.011 | 0.018 | 0.019 | 3 | 2 |
| direct, dense (30 echoes) | 0.135 | 0.233 | 0.266 | 14 | 31 |
| sweep 1.25 kHz, one echo | 0.066 | 0.087 | 0.094 | 22 | 1 |
| sweep 2.5 kHz, one echo | 0.100 | 0.147 | 0.142 | 30 | 2 |
| sweep 10 kHz, one echo | 0.138 | 0.186 | 0.192 | 30 | 2 |
| sweep 20 kHz, one echo | 0.140 | 0.194 | 0.208 | 24 | 2 |
| sweep 10 kHz, dense (30 echoes) | 0.843 | 4.191 | 5.262 | 371 | 18 |
| **sweep 10 kHz, high-Q peaking Q 30 (worst case)** | 0.813 | **46.707** | **21.320** | 245 | 9 (iteration limit) |
| sweep 10 kHz, linear-phase FIR 81 taps | 0.087 | 0.120 | 0.127 | 21 | 1 |
| sweep 2.5 kHz, dispersive echo | 0.118 | 0.161 | 0.175 | 32 | 2 |
| sweep 10 kHz, coloured noise, white reference | 1.819 | 1.033 | 1.160 | 117 | 4 |

Times in seconds. Cycle-2 values of revision 2 (different environment): direct dense 1.12 s, sweep dense 7.4 s, high-Q
77.4 s, one echo 0.26 s.

Summary:
- Typical single-echo analyses: 0.1–0.2 s for every revision; revision 3 costs at most ~10 % over revision 2.
- Dense responses: 4–5 s; revision 3 adds the weighted re-estimation (~1 s).
- Worst case (high-Q Q 30): 77 s (cycle 2) → 46.7 s (revision 2 after the identical-output optimisations) → **21.3 s**
  (revision 3, bounded search). It still stops at the iteration limit and is reported untrusted with that reason
  (LIM-90).
- Statistical populations (§4) give the distribution over representative workloads.

## 4. Runtime over the statistical populations

Per-capture analysis times (two worker processes, the same container) are recorded in each statistics result
(`runtime`: median, 99th percentile, maximum, slowest captures):

| Population | Captures | Configuration | Median | p99 | Max | Total |
|---|---:|---|---:|---:|---:|---:|
| Development (cycle-2 calibration root, scale 0.25) | 1797 | 6.0.0 | 0.020 s | 1.18 s | 77.2 s | 283 s |
| same | 1797 | 7.0.0 | 0.025 s | 1.30 s | 37.1 s | 170 s |
| CI routine (calibration root, scale 0.05), Linux / macOS / Windows | 387 | 7.0.0 | — | — | — | 80 / 45 / 78 s |
| Cycle-3 calibration (scale 1) | 7174 | 7.0.0 | see `M2_2_CYCLE3_STATISTICAL_VALIDATION.md` | | | |

## 5. Proposed runtime budget (for an owner decision)

The intended workload is automated product validation: per product build, a set of impulse-response measurements
(tens to a few hundred responses across presets and parameters), each analysed once, in CI or on a developer machine,
plus occasional statistical revalidation (thousands of responses). From the measured distributions, a practical budget
would be:

- per analysis, typical responses (one or a few arrivals, sweep or direct): ≤ 1 s at the 50th percentile;
- per analysis, dense or resonant responses: ≤ 10 s at the 99th percentile of a representative population;
- per analysis, hard cap: the pursuit's iteration limit, currently reached at ≈ 20–40 s for the most resonant
  responses measured; a wall-clock guard (for example 60 s) that reports the analysis as not assessable rather than
  waiting longer would make the worst case explicit;
- statistical revalidation (≈ 7000 captures): ≤ 30 min on a 2-core CI runner.

These numbers are derived from the measurements above and the calibration runtime record; they are a proposal. A
mandatory threshold needs the owner's decision on the product-testing workload (number of responses per build, CI
time per build) — this report does not invent one.
