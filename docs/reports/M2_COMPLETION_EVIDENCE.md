# M2 completion evidence, prepared for independent milestone acceptance (2026-12-09)

**This is evidence for the independent reviewer and the owner. It is not an acceptance, an approval or a
certification, and it does not claim that any milestone is complete.** It states, per milestone, what was required,
what exists, how it was validated, what is not done, and what an acceptance decision could cover today.
Branch `development/m2-advanced`. Nothing is merged into `main`, promoted or tagged. The default measurement
configuration is 4.0.0; 7.0.0 and 8.0.0 are candidates. **Claude implements; ChatGPT reviews independently; the owner
retains final approval.**

## 1. Summary

| Milestone | Subject | State | Acceptable today? (engineering view) |
|---|---|---|---|
| M2.1 | Transfer, latency and comparator maintenance | accepted baseline (earlier checkpoints) | already accepted |
| M2.2 | Secondary paths and impulse analysis | baseline revision 2 **prepared, not accepted**; F-M2.2-C1 open and scope-restricted | **Yes, bounded**, as recommended since checkpoint 19: the owner's action is outstanding |
| M2.3 | Aliasing and oscillator analysis | Stages A to E implemented as candidates under 8.0.0; gate revision 1 in force; gate revision 2 opt-in, its validation **failed one cell** | **Not as complete.** Stages A to E could be accepted as candidates with revision 1 and the stated limits; statistics and the gate switch-over are outstanding |
| M2.4 | Resampling | production increments 1 and 2; 16 lab cases; **binding run made: the five runnable statistical statements pass** | **No.** Two criteria are not runnable and one cannot yet pass |
| M2.5 | Nonlinear DSP | production increments 1 and 2; 6 lab cases; **no binding experiment run** | **No.** Six criteria are not runnable; the binding run is deferred with reasons |
| M2.6 | Statistical infrastructure | references and seven rounds of pre-registered experiments (one failed, replaced by a new one that passed) | **As a reference library, yes**, with the stated limits; it has no production deliverable of its own |

Validation of the whole tree at this checkpoint: 2875 tests pass (1 cost skip; 1 expected failure, F-M2.2-C1,
retained); validate-lab 198 of 198; CRLF suite the same; binding CI run 48205530198 passes on Linux x64, macOS ARM64
and Windows x64 with the comparator. A first regression on the merged head failed one test (two lab-case identifiers
the report schema rejects); it was fixed with a guard test before the CI run.

## 2. M2.2 (unchanged since checkpoint 19)

- Package: `docs/governance/baselines/M2_2_OWNER_ACCEPTANCE_PACKAGE.md`; record `M2_2_ACCEPTANCE_RECORD.md` reads
  PREPARED, NOT ACCEPTED. Baseline commit `24f0de92…`, manifest SHA-256 `0e61ac92…5d5d`, integrity 11 of 11.
- Restrictions that stay: F-M2.2-C1 open (strict xfail in every run since), the 2.5 kHz restriction, frozen
  algorithms unmodified, 7.0.0 not promoted.
- Outstanding: the owner's acceptance; the tag is the owner's to create.

## 3. M2.3 aliasing and oscillator analysis

| Stage | Delivered | Evidence |
|---|---|---|
| A exact folding | `analysis/folding.py` | analytic tests; LAB cases |
| B line measurement (C19) | `analysis/lines.py` rev 1, frozen | `docs/reports/M2_3_STAGE_B_EVIDENCE.md`; LAB-LINE (6) |
| C identification (C20) | `analysis/aliasing.py`, `runner/line_gate.py` rev 1, `runner/aliasing_entry.py` | LAB-ALIAS (7); design committed before code |
| D oscillator models | `runner/oscillator_models.py` | LAB-OSC (8); 30 tests, 8 mutations |
| E nonlinear, quantiser, anti-aliased, oversampled, image role | `runner/nonlinear_models.py`; additive `IMAGE` role | LAB-NLA (9); 48 tests, 10 mutations |
| Gate revision 2 | `line_gate.evaluate(..., revision=2)`; opt-in `gate_revision=2` in the entry point | 50 + 36 tests, 17 mutations; E-G2 |

- **Gate validation E-G2 (pre-registered, one run): FAILED as registered.** Interval claims were within tolerance in
  37 of 38 judged cases; the one outside is rectangular weighting with an unmodelled neighbour as strong as the
  target at 2.5 bins (46 of 465 missed, tolerance 40; revision 1: 52 of 500). The two reporting rules held without
  exception: no non-detection without its limit, nothing reported as absent, no claim less restrictive than
  revision 1 in 27 000 records. Against strong unmodelled neighbours revision 1 stated 3956 intervals and missed
  2439; revision 2 withheld all 4000.
- **Review package:** `docs/M2_3_GATE_REVIEW_PACKAGE.md` (rules, evidence, open questions with measured comparisons,
  the switch-over change, the four lab cases it would re-specify).
- **Not done:** revision 2 as default (waits for review and one change first); a pre-registered statistical study of
  identification (R15 step 11); plan steps 5 to 12; clip and quantiser identification at non-coherent fundamentals.
- **Limits:** LIM-101, LIM-104, LIM-107, LIM-110, LIM-111.

## 4. M2.4 resampling

- **Production:** `analysis/resampling.py` (ratio, stimulus plan, prototype recovery, certified band figures,
  component lines, fractional delay, latency, round trips); `signals/resamplers.py` (templates, 11 defects, 5
  heritage fixtures in a separate registry, never given a defect status).
- **Deterministic validation:** 147 tests in the two increment files (25 mutations); 16 lab cases LAB-RS.
- **Pre-registration:** Revision 4 (freeze candidate), insertions only, no threshold, α, n, SNR or family changed.

| Criterion | State |
|---|---|
| AC-RS-1, 3, 4, 9, 12, 13, 14 | runnable; deterministic evidence in the lab cases, tests and CI |
| AC-RS-2, 5, 6, 11 | partly runnable (missing: interface 2.7; one case over `max_lines`; N10 caught only by a general check). Never PASS while partial |
| AC-RS-8 | five of seven statements runnable. **Binding run (once, 2026-12-09, clean tree `6d68b1a`, 443 s): all five PASS on the held-out roots** (line coverage 1896 of 2000, band 1874 to 1924; detection 442, 1300, 1953, 2000 at 6, 9, 12, 15 dB, each inside its band). The criterion stays **UNEVALUATED (partial)**: latency and ripple coverage do not exist yet. Record: `results/m2.4/binding/` |
| AC-RS-7 | **not runnable, and as written it would fail by design**: 1.01 % of captures carry an unplanned anomaly, the false-alarm level of 8.0.0, against a rule of at most 9 in 2000. It presupposes an M2.4 gate that does not exist |
| AC-RS-10 | not runnable (no profiles) |

- **For review:** Revision 4; calibration inside the binding command after the freeze; regenerated stimuli with
  per-array hashes instead of archived stimuli; the FFT rounding model behind "certified"; AC-RS-7.

## 5. M2.5 nonlinear DSP

- **Production:** `analysis/nonlinear_lines.py` (harmonic plan and measurement, THD, THD+N, capture threshold),
  `analysis/imd.py`, `analysis/static_curve.py`; fixtures with exact answers; characteristic and defect fixtures
  kept apart.
- **Deterministic validation:** 86 tests in the two increment files (37 mutations); 6 lab cases LAB-NL, including the
  full A1 grid (146 captures, 2740 lines).
- **The 19 + 20 kHz conflict is resolved** as the owner required before any binding experiment: the refusal rule
  stands; at 48 kHz the pair is measured at Q = 3; the refusals at Q = 4 and 5 are tested
  (`docs/M2_5_IMD_FIXTURE_RESOLUTION.md`).

| Criterion | State |
|---|---|
| A1, A1(D), A2, A4(a), A5(a), A10(a) | runnable, deterministic; evidence in the lab cases and tests |
| A3(a, b, c), A4(b, c) | statistical, harness ready; **binding run not made** |
| A5(b), A6, A7, A8, A9, A10(b, c) | not runnable (functions or profiles missing) |

- **Why the binding experiment was not run** (no reserved M2.5 root is spent):
  1. its pre-registered gate A8 is not runnable;
  2. Revision 4 fixes parameters the earlier text left open, which the reviewer should confirm first;
  3. a reduced rehearsal showed a possible bias (t = −2.17 and −2.77, tanh at SNR 0.1); if real, A3(b) fails at
     n = 2000, and it should be understood on exploratory roots first;
  4. A3 at full size is about five hours of computation.
- Rehearsals (throwaway roots, never evidence): A4(b, c) at full size passed; A3 only at n = 100.

## 6. M2.6 statistical infrastructure

| Item | Outcome |
|---|---|
| Reference estimators, exact laws, effective degrees of freedom (rounds 2 to 4) | delivered; recorded failures of earlier checks kept |
| E5-P, phase interval at low SNR | PASS: the delta interval under-covers below SNR 5.5; a calibrated interval covers at every SNR tested |
| E6-LP, coloured noise | PASS: a rule fixed in advance separated valid from invalid conditions; the record's own tests do not license the procedure (post hoc, labelled) |
| E6-T, estimated-scale interval | **FAIL as registered** (rule T4, a wrong prediction about another interval); kept |
| E6-T2, the same interval, new experiment | PASS (48 cells, T = 10 000) |
| Shared functions | one Clopper–Pearson; SciPy-free F, t, noncentral F, binomial; catalogue of 32 functions |

- **Not done:** adoption of any of this by production code (that is the gate switch-over); the eleven script copies
  of Clopper–Pearson are not rewired (their results are committed evidence).

## 7. Cross-cutting evidence

- **Regression and CI:** every round since checkpoint 17 ends with a full regression on a clean checkout of the
  committed head, the CRLF suite, and one binding CI run on Linux x64, macOS ARM64 and Windows x64 with the
  cross-platform comparator. Runs since checkpoint 19: 48123790097, 48146449403, 48165037641, 48181937094, and this
  round's (section 1). All passed at the first attempt.
- **Discipline kept:** designs and acceptance rules committed before code and scripts; each experiment run once;
  failed checks and experiments kept as failed (R5-C21-a, E6-T, E-G2 G1); no threshold changed after seeing data; no
  reserved root used outside a binding run; rehearsal results never presented as evidence.
- **Heritage DSP Protection Policy:** characteristic fixtures are kept apart from defect fixtures in every module;
  no measurement labels aliasing, imaging, quantisation or intentional distortion a defect.
- **Limitations register:** LIM-101 to LIM-111 for this work.
- **Historical evidence:** all earlier result files, CI evidence, both M2.2 baseline revisions and the 310 Twisted
  Tracker reference renders are retained unchanged.

## 7a. Round 10 addendum (2026-12-09, OWNER-028)

Sections 1 to 7 are kept as written at round 9. Round 10 changes no acceptance state; it adds this evidence.

| Milestone | Added in round 10 | Effect on what could be accepted |
|---|---|---|
| M2.3 | Gate revision 2.1 (opt-in; rectangular claims at best conditional, excluded from aggregates); E-G3 pre-registered, one run, **PASS as registered**, with limits (T = 300; little new for hann; out-of-scope hann population misses 0.13 to 0.68). Revision 1 remains the default | None yet. A switch-over is a reviewed change; two scope questions are open |
| M2.4 | AC-RS-7 decision brief for the reviewer (182 unplanned anomalies in 20 000 binding captures; every set of 2000 exceeds 9) | None. AC-RS-7 undecided |
| M2.5 | A3 bias explained analytically and confirmed by E-A3B (pre-registered, one run): standardised error has expectation about -1/sqrt(SNR W_C); A3(b) pass probability 0.900 per phase, not 0.975. Revision 5 proposed, not applied; binding experiment not run | None. The five-hour binding run waits for the reviewer's choice |
| Cross-cutting | Windows CI job limit 40 to 60 minutes; product test 04 | See LIM-112 |

## 7b. Round 11 addendum (2026-12-09, OWNER-029)

Round 11 changes no acceptance state.

| Milestone | Added in round 11 | Effect on what could be accepted |
|---|---|---|
| M2.3 | Scope review of hann cell claims; opt-in scope labels; E-G4 (K1 to K3 PASS, thin at 3 dB) | None. Revision 1 default; 2.1 opt-in |
| M2.4 | Trusted-detection gate candidate (alpha_T = 0.001, one family per capture); Revision 5 draft; E-T1 exploratory PASS | None. AC-RS-7 unevaluated; binding path not wired |
| M2.5 | Estimator bias separated from same-capture standard-error bias; R5-2 pre-registered; E-A3R5 validated; A3 run time measured at 11.6 h | None. Binding run not made |

## 7c. Round 12 addendum (2026-12-09, OWNER-030)

Round 12 changes no acceptance state. Three workstreams stopped early on a usage limit; committed work only.

| Milestone | Added in round 12 | Effect on what could be accepted |
|---|---|---|
| M2.2 | Owner acceptance package, re-verified at `bcb76c9` (`docs/M2_2_BASELINE_REVISION_2_ACCEPTANCE.md`) | **Ready for the owner's decision** |
| M2.3 | Census: 1 of 198 lab cases has white-noise-conditional claims under revision 2.1 | None |
| M2.4 | Power analysis: AC-RS-7 with the gate is loose (a doubled rate passes 99 % of the time); recommended gate validation designs; answers to the five questions | None. Reviewer decides first |
| M2.5 | Parallel-safe, bit-identical unit mode for the harness (opt-in) | None. Binding run not launched |

## 8. What independent review is asked to decide

1. M2.2: confirm the recommendation to accept baseline revision 2 (the owner's action follows).
2. M2.3: gate revision 2 (review package); whether Stages A to E can be accepted as candidates under revision 1.
3. M2.4: Revision 4; AC-RS-7; the two AC-RS-13 questions; the partial AC-RS-8 result.
4. M2.5: Revision 4, including the parameters it fixes and the IMD fixture resolution; whether A3 and A4 may be
   evaluated before A8 exists.
5. M2.6: the exactness class "converged with record" for the distribution functions; the declared-colour rule for LP.
6. Round 10: gate revision 2.1 and its two scope questions; AC-RS-7 (brief); the M2.5 Revision 5 choice (R5-1,
   R5-1', or accept the 10 % risk) before the A3 binding run; whether a design cache may be added to frozen
   `analysis/lines.py`.
7. Round 11: the label name and 4-bin threshold, and labelled conditional aggregates (M2.3); alpha_T, the pooled
   family, lambda_neg, the not-evaluable rule (M2.4); R5-2 and its pairing rule, and whether A3(a) alone is an
   acceptable test of the size of the standard error (M2.5).
