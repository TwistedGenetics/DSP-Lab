# M2.2 corrective cycle 3 report (review document 12)

**Status: stopped at the independent review checkpoint.** Nothing here is self-certified.
- M2.2 is not finally accepted.
- Configuration 7.0.0 is a candidate: not approved, not the default (4.0.0 remains), not promoted. 1.0.0–6.0.0 are
  byte-for-byte unchanged; 6.0.0 is preserved as an immutable candidate.
- Nothing has been merged into `main`; no tag was pushed; no history was rewritten.
- No M2.3 production code exists; M3 has not started.
- No product repository was read or modified.

Companion documents: `M2_2_CYCLE3_STATISTICAL_VALIDATION.md`, `M2_2_PERFORMANCE_REPORT.md`,
`M2_2_MUTATION_VALIDATION.md`, `M2_2_FINAL_ACCEPTANCE_PACKAGE.md`; `docs/M2_3_IMPLEMENTATION_PLAN.md` (revision 2),
`docs/MEASUREMENT_MATHEMATICS.md` ("Revision 3"), `docs/MEASUREMENT_CONFIGURATION.md` (7.0.0),
`docs/LIMITATIONS_REGISTER.md` (LIM-85…92), `docs/governance/OWNER_REPOSITORY_PROTECTION.md` (§17 re-check).

## 1. Baseline and changes since the previous review (§3)

Baseline: branch `development/m2-advanced` at `bb29268` (end of the review-document-11 work: cycle-2 held-out,
LOC-1 FAIL; configuration 6.0.0 frozen candidate; M2.1 V-1/V-2 delivered).

| Commit | Content |
|---|---|
| `45d2f03` | Review document 12 archived (`docs/governance/reviews/2026-12-01_12_M2_2_CYCLE3_DIRECTION.txt`), register row 12 |
| `94ee92d` | CRB verification (full Fisher, independent weighted reference estimator) |
| `6667a3e`, `e1cfb08`, `9e7057e`, `b5a3a39` | Revision 3: noise-weighted fit; symmetric-mirror rule; identical-output optimisations; performance script |
| `1701181` | Targeted mutation counterexamples (script) |
| `0a5407f`, `cdda51a` | Bounded pursuit search; identical-output shortcut; configuration 7.0.0; identical-input statistics (v3), archive, CI workflow |
| `2ef878b` | Weighted estimates only (classification on the uniform fit); counterexample tests; M2.3 specification revision 2 |
| `dd19478` | Development evidence; routine CI statistics on identical inputs |
| `34e5e07` | Estimator comparison; CI evidence; configuration, mathematics and limitations documents |
| `fed0144` | Stage B calibration (all 14 criteria PASS); performance report |
| `adfe0c2` | Stage C freeze |
| `0616867` | Stage D held-out, run once (all 14 criteria PASS); cross-platform held-out run triggered |
| `4a6f727` | Reports, M2.3 specification readiness, governance re-check |
| this push | CI held-out evidence (run 46722330710), LIM-93/94, report updates |

Checkpoint pushes: `9e7057e`, `dd19478`, `0616867`, and this push.

## 2. LOC-1 (§5)

**Bound verified first.** `scripts/m2_2/crb_verification.py` (`results/m2.2/cycle3/crb_verification.json`, 200 trials
per condition, 1.25–10 kHz, delays 40 and 300, white and AR(1) noise): the full four-parameter Fisher bound on the
relative delay (main amplitude and delay as nuisance parameters, polarity included through the signed amplitude) is
within 5.6 % of the single-parameter bound; an independent capture-domain weighted least-squares estimator (SciPy
`least_squares`, started at the truth — an attainability check, not a detector) attains it: sd/bound 0.94–1.10; a
weighting spectrum that is wrong (white instead of AR(1)) costs 0–4 %; unweighted least squares in the
reconstruction domain — what revisions 1–2 do — gives 1.06–2.26, the cycle-2 LOC-1 failure. Multiple arrivals
(multi family), masking (masked bins have zero weight) and integer placement (full-band kernels: zero error on
integer truths) are covered by the statistical families; the selection effect (only reported arrivals are
standardised) is stated, not corrected.

**Weighted estimator.** Frequency-domain GLS with q_k = 1/(|G_k|² P_k), P_k from the noise reference smoothed over
±16 bins (Mathematics, Revision 3). Inside the matching pursuit the weighted fit caused a prune/re-add loop (5 kHz
dispersive fixture: 0.2 s → 23 s at the limit), so it was moved to a final re-estimation of the converged arrivals.
Classifying on the weighted fit's residual then turned 5 of 12 genuine echoes beyond an all-pass response into
ambiguous (ringing fixtures at cdda51a); the final design (2ef878b) uses the weighted fit for the **reported
estimates only**, and detection, thresholds and classification on the uniform fit. Safeguards: zero or non-finite
noise power → uniform fit with a recorded reason (test `test_zero_noise_reference_power_falls_back_with_reason`); inactive bins carry no
weight; weight dynamic range reported; Gauss–Newton with step halving and a convergence test (failure keeps the
uniform solution).

**Comparison** (`results/m2.2/cycle3/estimator_comparison.json`, 16 trials per condition — small, indicative):
standardised rms of the delay error, white noise: revision 3 0.89–1.14, reference 0.86–1.10, revision 2 1.27–2.26;
coloured noise with a matching reference at 10 kHz: revision 3 0.65–1.09 vs revision 2 0.73–1.21; misestimated
weighting (AR(1) noise, white reference): no gain (1.01–1.46 vs 1.03–1.46). At 2.5 kHz with coloured noise every
production revision detects only 1–2 of 16 echoes (a sensitivity limitation, LIM-86).

**Statistical result.** LOC-1 passes in calibration (p95 |z| 1.56–2.26) and in the fresh held-out (1.61–2.08), on the
unchanged criterion (§11; the criterion was not modified).

## 3. Filter ringing versus genuine arrivals (§6)

`scripts/m2_2/ringing_fixtures.py` (`results/m2.2/cycle3/ringing_fixtures.json`): 11 families (linear-phase Hann,
truncated rectangular, weak-outer-tap Blackman, minimum-phase, short symmetric, asymmetric exponential, high-Q, all-pass,
2× oversampling, 3/2 polyphase, linear-phase with coloured noise), each echo-free and with a genuine echo (a/σ 15)
inside the filter extent, at its last tap and 40 samples beyond; 5 and 10 kHz; 6 seeds; 528 analyses per analyser.
Measured feature, estimated arrival, classified candidate and physical cause are kept separate in every record (the
cause is never established from one response).

| | Revision 2 (6.0.0) | Revision 3 (7.0.0) |
|---|---:|---:|
| Responses with a trusted false arrival | 4 / 528 | 2 / 528 |
| Genuine echoes detected as trusted secondary | 162 / 396 | 167 / 396 |
| Genuine echoes reported ambiguous | 44 | 46 |

The symmetric-mirror rule removes the end-tap false arrivals of linear-phase FIRs (the 8 cycle-2 held-out false
positives all had an equal mirror). It does not impose symmetry as proof: an echo with an equal pre-echo is ambiguous,
not dropped (test `test_genuine_echo_with_an_equal_symmetric_counterpart_is_ambiguous_not_dropped`). Remaining: a
genuine echo on the mirror side of a truncated FIR breaks the equality and the FIR's own end feature can be trusted
(2 cases, LIM-88); echoes 40 samples beyond minimum-phase, asymmetric and high-Q main paths are not detected by either
revision (the measured-mismatch bound there is about 100× the noise; LIM-86).

## 4. Development comparison on inspected data

The same archive of 1797 captures of the cycle-2 calibration root (inspected data, scale 0.25) analysed with 6.0.0 and
with 7.0.0: no trusted outcome changed (trusted false arrivals 0 and 0 of 1000); 15 echo-free, 2 FN-family and 6
mutation captures changed only untrusted or ambiguous classifications; LOC-1 FAIL → PASS (p95 |z| 2.33–3.76 → 1.33–2.4);
runtime 283 s → 170 s, slowest capture 77 s → 37 s. The bounded search alone (7.0.0 selections with and without it):
1792 of 1797 captures identical in outcomes and estimates; 5 changed (high-Q and short minimum-phase responses), no
trusted outcome. The first form of the safeguard (exclude every pruned arrival's lobe) was rejected because it
produced a trusted false arrival (fp-00703).

## 5. False-positive statistics (§7)

FP-1…FP-3 keep their cycle-2 meaning (consistency with P_FA, failure to reject). The claim "trusted false-positive
rate < 1 %" is the new pre-registered one-sided FP-5 (n = 4000, k_max 29, power 0.978 at 0.5 %). Held-out: 2 / 4000
trusted false arrivals, one-sided upper bound 0.157 % — FP-5 passes. Untrusted and ambiguous reports are reported
separately (FP-U: 361 / 4000 responses). Details: statistical validation report.

## 6. Mutations (§8)

Seven of ten mutations exposed by deterministic counterexamples, each a test; `ignore_amplitude`, `ignore_delay` and
`ignore_M` not exposed — evidence and a specification-decision request in `M2_2_MUTATION_VALIDATION.md`. The
statistical mutation criterion MUT-1 passes in both phases.

## 7. Performance (§9)

Profiled first: the worst case was a convergence failure (248 add/prune cycles), not the cost of the measured term.
Identical-output optimisations (bitwise, verified) and the bounded search: worst case 77 s (cycle 2) → 21.3 s;
typical 0.1–0.2 s. Budget proposal for an owner decision. Details: performance report.

## 8. Identical-input cross-platform validation (§10)

Archive, hash verification and the generate-once CI workflow are implemented (`detection_statistics_v3.py`,
`capture_digests.py`, `compare_statistics_v3.py`, `.github/workflows/m2-statistics.yml`). Routine run: generation
bit-identical between environments (387/387); identical inputs analysed on three platforms with 0 outcome
differences and identical verdicts. Held-out (run 46722330710): the three platforms analysed one 668 MB archive
with 0 outcome differences in 7174 captures and identical verdicts (all 14 PASS on each); generation differed from
the development container in every sweep capture at rounding level (CPU-dependent SIMD transcendental functions;
LIM-94), so the binding local held-out and the CI held-out are equivalent but not bit-identical evaluations; two
ill-conditioned untrusted arrival pairs carry the largest estimate differences (LIM-93).

## 9. Stages (§11)

Stage A on inspected data and development fixtures only. Stage B on the new root 202612039001: all 14 criteria PASS,
no mandatory failure. Stage C freeze at `adfe0c2`. Stage D held-out (root derived from the freeze commit), run once,
nothing changed afterwards: all 14 criteria PASS.

## 10. M2.1 verification (§13)

V-1: valid estimates bitwise identical between revision 4 (cf7369d) and now in 16 of 16 cases (periodic, noisy
periodic, aperiodic, cross-spectral × 4 devices; `results/m2.1/maintenance/v1_valid_estimates_equivalence.json`);
precedence, multiple causes, stable literal codes and counts equal to the evaluated validity mask are tested
(`tests/negative/test_m2_1_maintenance.py`, `tests/integration/test_m2_1_maintenance_verification.py`). V-2: registry
consistency, duplicate-key rejection, manifest integrity, legacy evidence and CRLF handling tests pass; new tests show
that normalisation cannot conceal a material edit (CRLF plus an edited value is rejected; CR-only endings are not
normalised; escaped line breaks inside JSON strings are untouched). The 28 injected evidence defects: 28 of 28 rejected
with the expected codes by the current comparator (`comparator_cycle3_2ef878b.json`), the unmodified evidence
compatible (884 checks). 91 V-1/V-2 tests pass. The accepted M2.1 baseline is unchanged.

## 11. M2.3 specification (§14) — specification only

`docs/M2_3_IMPLEMENTATION_PLAN.md` revision 2. Numerical checks behind its "verified here" statements (run in the
development container with the M2.2 environment; code in the session record, results quoted in the plan): fold
direction from the residual sign vs round(f/fs) parity (31 133 pairs, 12 814 disagreements for the parity rule, 0 for
the sign / zone parity); rational collision rule p | m (1995 cases, 0 mismatches); coherent coprime bin selection
(N = 4096); conjugated collision sum (agreement 3e-13, cancellation to 6e-13); Rayleigh vs signed-normal
false-alarm rates (20 000 trials).

## 12. Repository governance (§17)

Re-checked through the API (`results/m2.2/cycle3/repo_governance.json`): no ruleset, `main` not protected, no
required checks, no force-push or deletion prevention, the `m2.1-baseline` tag absent; dependency graph and
Dependabot not verifiable (HTTP 403). Owner instructions updated; nothing configured or claimed.

## 13. Open decisions for the reviewer and owner

1. Accept or reject revision 3 / configuration 7.0.0 as the M2.2 candidate for final acceptance (owner).
2. Mutations `ignore_amplitude`, `ignore_delay`, `ignore_M`: redundant at the classification level, or a further
   observable (specification decision).
3. Runtime budget (owner), from the proposal in the performance report.
4. The bounded limitations LIM-85…92, in particular LIM-86 (sensitivity next to dispersive main paths) and LIM-88
   (truncated FIR with a mirror-side echo): acceptable as documented, or corrective work before acceptance.
5. Artifact storage for full-size cross-platform archives (LIM-92).
6. The owner actions of §17.
