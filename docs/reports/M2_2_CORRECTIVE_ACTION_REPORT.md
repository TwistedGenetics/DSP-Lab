# M2.2 corrective-action report (review document 11)

**Status: M2.2 has stopped at its final-review checkpoint for independent verification.** Nothing here is self-certified.
- M2.2 is not finally accepted.
- Configuration 6.0.0 is a candidate: not approved, not the default, not promoted.
- 5.0.0 stays an immutable frozen candidate (D-M2.2-1).
- Nothing has been merged into `main`.
- No M2.3 source code exists and M3 has not started.
- No product repository has been touched.

## 1. Commits (branch `development/m2-advanced`)

| Commit | Content |
|---|---|
| `cf7369d` | Review document 11 archived; register row 10 |
| `40c6b85`, `6075dfd`, `6d29a67` | M2.1 maintenance V-1 and V-2, with report and evidence (`docs/reports/M2_1_MAINTENANCE_REPORT.md`) |
| `41432e0` | F-M2.2-5: `impulse.secondary-paths` revision 2, candidate 6.0.0, tests, mutation suite, cycle-2 statistics, statistics workflow, M2.3 plan |
| `02f96da` | Cycle-2 calibration result; mismatch-basis cache (performance only; identical values); owner protection instructions |
| `df920e3` | Cycle-2 freeze record |
| this push | Held-out result, failed cases, root cause, mutation and performance results, reports and registers |

## 2. F-M2.2-5: the fixed kernel-model margin (§5, D-M2.2-2)

**Defect.** The fixed −40 dB margin masked genuine echoes at a/σ = 10 near the main path in narrow-band reconstructions. These were four cycle-1 held-out misses at 2.5 kHz.

**Research.** Covariance J Σ Jᵀ, residual-dependent, noise-aware, bandwidth- and position-dependent alternatives were evaluated (`docs/MEASUREMENT_MATHEMATICS.md`, "Revision 2").
- Under a correct model the least-squares residual is (I − P)n. J Σ Jᵀ therefore predicts a variance *reduction* near an arrival and cannot justify a margin.
- The adopted term is measured from the data: a local fit of each arrival's residual plus its weaker neighbours, by κ_d and its first three derivatives in d.
  - The derivatives are the Taylor expansion of a short path dispersion.
  - Coefficients are used only above the detection level, at their upper confidence bound.
  - They are propagated through the derivatives' shift envelopes.
  - The validity of the expansion is tested; if it fails, the dense-region bound applies.
- Each arrival's own lobe is excluded from its own threshold.
- A paired-echo rule (Wheeler 1939) classifies arrivals symmetric about the main path as ambiguous.

**Simply removing the term was rejected.** Disabling it splits dispersive echoes into fragments (development fixtures) and adds false or missed arrivals in the mutation panel (7 worse items against 3 better).

**References verified** (`docs/MEASUREMENT_MATHEMATICS.md`):
- Kay 1993;
- Bendat and Piersol 2010;
- Pintelon and Schoukens 2012;
- Mallat and Zhang 1993;
- Kirkeby and Nelson, JAES 47(7/8):583–595, 1999;
- Farina, AES 108th Convention, 2000;
- Wheeler, Proc. IRE 27(6):359–384, 1939.

**Compatibility.** Configuration 5.0.0 selects the revision-1 rule. Under revision 2, validate-lab with 5.0.0 gives the same 1291 checks and 863 measured values as `6075dfd`, all bit-identical. 1.0.0–5.0.0 are byte-for-byte unchanged.

## 3. Detection, localisation and association (§6), and fixtures (§7)

**Statistics (`scripts/m2_2/detection_statistics_v2.py`):**
- one-to-one association with a resolution-width gate;
- TP, FP, FN, ambiguous, untrusted and errors counted separately;
- localisation statistics in samples, seconds and resolution widths, and standardised by the exact CRB.

**Fixtures in the cycle-2 families:**
- bandwidths 1.25, 2.5, 5, 10 and 20 kHz;
- both polarities, fractional reconstructions and multiple arrivals;
- noise kinds: white, coloured, quantisation, hum (periodic) and a misestimated reference (±3 dB);
- main-path errors: composite main, strong high-Q and resampler;
- echo-free devices, including linear-phase FIRs and oversampling.

**Development regression fixtures** (`tests/negative/test_secondary_paths_rev2.py`; not held-out evidence):
- the cycle-1 failed cases;
- dispersive echoes;
- paired FIR echoes.

**Not added** in this cycle:
- discontinuous bands, as a statistical family (they appear only as the mutation-panel notch device);
- echoes beyond the support or at very large ratios, as dedicated families.

## 4. Validation stages (§10)

Full detail is in `docs/reports/M2_2_STATISTICAL_VALIDATION_REPORT.md`.
- **Calibration** (new root 2026120201): 11 of 13 PASS.
- **Freeze** at `df920e3`. The criteria are unchanged.
- **Held-out** (root derived from the freeze commit), run once: **12 of 13 PASS. LOC-1 FAIL.**
  - Trusted FPR 0.56 % (CI 0.26–1.07 %).
  - 2.5 kHz detection 60/60.
  - Multi-arrival association 213/213.
  - Root cause of LOC-1: the unweighted least-squares fit is unbiased but inefficient on coloured reconstruction noise. The predicted loss of 1.4–2.0× the CRB matches the observed 1.5–2.2×.

**Not fixed in this cycle** (no post-freeze tuning): the remedy is a noise-weighted fit, which needs a new held-out set.

## 5. Mutation suite (§8)

Ten mutations; 202 paired items. Exposed at p < 0.05: `ignore W` (permissive) and `suppress genuine echoes` (conservative). Not exposed:
- `disable`, p = 0.17;
- `overestimate`, p = 0.062;
- `promote ambiguous`, p = 0.058;
- `underestimate`, `ignore amplitude`, `ignore delay`, `ignore M` and `sidelobes`.

**The requirement that the suite expose every mutation is not met.** The cause is the panel's low power where the measured mismatch is non-zero. Details are in the statistical report, §6.

## 6. Configuration (§9)

- 6.0.0 = 5.0.0 plus `method_defaults.secondary_paths.kernel_model_term = measured_mismatch`.
- SHA-256 `8daa3a178dce5c50c966163542886045be7d21de6027ebc651837764e086cbd2`.
- Documented in `docs/MEASUREMENT_CONFIGURATION.md`.
- Not approved and not promoted. The default stays 4.0.0.

## 7. Performance (§12; `scripts/m2_2/performance.py`, `results/m2.2/cycle2/performance.json`)

Median of 3 runs per analysis, linux-x86_64; rule 1 = revision-1 fixed margin, rule 2 = revision-2 measured mismatch:

| Case | Rule 1 | Rule 2 |
|---|---|---|
| Direct, one echo | 0.01 s | 0.03 s |
| Sweep, one echo (1.25–20 kHz) | 0.08–0.14 s | 0.14–0.27 s |
| Dense, 30 echoes (direct / sweep) | 0.13 / 1.0 s | 1.1 / 6–7 s |
| **Worst case: high-Q peaking, Q 30, 10 kHz sweep** | **1.0 s** | **67–77 s** |

The FFT sizes, components, clusters, noise passes and fallback windows are in the JSON. The per-delay basis cache reduced the worst case from 79 s to 67 s with identical values. The cost grows with the number of modelled arrivals times the MP iterations, because every arrival's term is re-evaluated each iteration.

This is a **performance limitation** (LIM-83) to resolve before any product use: incremental update of only the terms whose windows changed. No dependency was added.

## 8. Protection of earlier work (§13)

- **M2.1 baseline regression** (same runner, at `6075dfd` and again at the final state): 884 checks, 599 values, 0 differences.
- **Identified diagnostic differences:** `docs/reports/M2_1_MAINTENANCE_REPORT.md` §2. Full equivalence is not claimed.
- **Unchanged:** test IDs, configuration files 1.0.0–5.0.0, report schema 2, cycle-1 results and failed-CI evidence.
- **New:** `results/m2.2/cycle2/` only.

## 9. Platforms

CI run 46672475909 at `0dbf7f0`, success on macOS ARM64, Windows x64 and Linux x64; evidence in `ci-evidence/run-46672475909-0dbf7f0…/` (commit `5cd699a`):
- pytest: 838 passed on every platform.
- validate-lab: 146/146 PASS on every platform.
- Cross-platform comparison: compatible; 1291 checks, 889 bitwise identical; largest spread 0.0111 of tolerance.
- Same-runner regression against M2.1 (7349a3c): 884 checks and 599 values, 0 differences, on every platform.
- M1 and M2.1 cases under 5.0.0 versus the default: 893 checks, 0 differences.

Earlier runs are preserved:
- 46640883585 at `6d29a67` failed on Windows (CRLF manifest-hash bug, fixed in `af2e0a9`).
- 46671852363 at the merge `ba4df54` failed the same way, before the fix.

**m2-statistics** run 46672475749 (routine profile, scale 0.05, at `0dbf7f0`) succeeded on all three platforms. The comparison job (log; the artifact download is blocked by the session proxy) found **no verdict differences**.

- **Analyser outcome differences: 0** among trials with identical inputs.
- **Input digests differed** in 110 of 160 echo-free trial comparisons, and in all bandwidth (30) and multi-arrival (16) comparisons. The seeded draws are the same, but the generated captures differ in low-order bits between platforms (floating-point signal generation). Outcomes of those trials are therefore not attributed to the analyser.

Decision on inputs (section 11): the digests are recorded. Archiving the Linux reference captures and reusing them on every platform, which would separate generation from analysis completely, is recommended for the extended profile. It is not implemented (LIM-75 is narrowed, not closed). The held-out itself ran on one platform.

## 10. Owner actions (§15, Q-4)

- `docs/governance/OWNER_REPOSITORY_PROTECTION.md`:
  - ruleset for `main` (pull requests and CI required, no force push, no deletion, no bypass);
  - dependency graph and Dependabot;
  - Actions permissions;
  - verification commands.
- Baseline tag commands: `docs/reports/M2_1_MAINTENANCE_REPORT.md` §6.

## 11. Limitations and risks

`docs/LIMITATIONS_REGISTER.md`, LIM-71, LIM-72 and LIM-79 to LIM-84:
- localisation efficiency;
- mutation coverage;
- worst-case runtime;
- the engineering status of the dense-region envelope;
- untrusted reports with a misestimated noise reference;
- end-tap pre/post-echoes of finite linear-phase responses.

## 12. Reproduction

All commands are in the two reports and in each script's docstring. Local environment: CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1.

## 13. Decision requests

1. **F-M2.2-5.** Accept revision 2 (measured mismatch) as the corrective direction, or reject it.
2. **LOC-1.** Choose between a cycle 3 (noise-weighted fit, larger mutation panel, new held-out set, incremental term updates for performance) and accepting the documented limitations.
3. **Configuration 6.0.0.** Decide on approval and promotion; neither is requested before the cycle-3 decision.
4. **Owner actions.** Repository ruleset and security features; the M2.1 baseline tag.
