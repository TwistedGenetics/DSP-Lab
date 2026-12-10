# M2.6 statistical measurement infrastructure: acceptance package (round 13)

**For the independent reviewer, then the owner. Nothing in this document is accepted, adopted or integrated, and
Claude accepts nothing.** It answers TASK.md section 13 ("Complete the outstanding acceptance package. Preserve
reference-only status until independent review and approval. Do not integrate unapproved reference algorithms into
production products"), which round 12 could not do (stopped on a usage limit; LIM-114). It is self-contained: it
restates what `docs/M2_6_IMPLEMENTATION_PLAN.md` (rounds 2 to 7), `docs/M2_6_SHARED_STATISTICS_CATALOGUE.md` and
`docs/reports/M2_COMPLETION_EVIDENCE.md` §6 say, and re-verifies it at commit `435936e` (section 6). No
experiment was re-run, no seed was used, and no file of the reference library, its tests, scripts or results was
changed in round 13.

## 1. What is offered for acceptance, and what is not

**Offered: M2.6 as a reference library with stated limits** (the scope of directive 19 §8, "Statistical
measurement infrastructure"; the engineering view of `M2_COMPLETION_EVIDENCE.md` since round 9):

| Part | Files | Role |
|---|---|---|
| Oscillator-spectrum reference | `src/dsp_lab/reference/series.py` (round 2) | Fourier series of the trivial waveforms, step-plus-ramp discontinuities and hard sync, coherently sampled naive saw (exact DFT), Bessel J_n, FM and PM sideband sets, Kepler–Bessel feedback FM, N-bit phase accumulators, band-limited additive synthesis |
| Line-estimator reference | `src/dsp_lab/reference/estimators.py` (rounds 3 to 6) | known-frequency weighted least squares: design matrix, weightings, exact sandwich covariance (white and coloured noise), residual law and Satterthwaite dof, canonical line correlation, bias map, amplitude intervals (delta, exact Rice), Cramér–Rao bounds; phase intervals (delta, arcsin, calibrated, conditional, calibrated with an estimated scale); detection probability; the local-probe procedure LP and its exact law; Imhof and von Mises tails |
| SciPy-free distributions | `src/dsp_lab/reference/distributions.py` (round 6; public names, code in the round-6 block of `estimators.py`) | regularised incomplete beta; central F, Student t, binomial (CDF, survival, quantile); Clopper–Pearson; noncentral F |
| Map of shared statistics | `docs/M2_6_SHARED_STATISTICS_CATALOGUE.md` | 32 functions across M2.3 to M2.6, which are duplicates and which are intended independent pairs |
| Tests | 8 files, **283 tests** (section 3) | deterministic: closed forms, brute force, exact rationals, SciPy as a second independent route, mutations |
| Research evidence | `scripts/research/m2_6/` (14 scripts and `_common.py`), `results/research/m2_6/` (14 results, 7 run logs) | exploratory investigations and four pre-registered exploratory experiments (section 4) |

**Not offered, and not covered by an acceptance of this package:**

1. **The oscillator and wavetable analyser** of the original M2.6 specification (plan R1 to R22: tuning, phase
   reset, band-limitation, mipmaps, hard sync, FM, unison, drift …). It was never authorised and **does not exist**;
   nothing in `dsp_lab.analysis` measures an oscillator under M2.6. An acceptance of the reference library is not an
   acceptance of that milestone scope.
2. **Any production use of a reference algorithm.** The calibrated phase intervals, the estimated-scale phase interval,
   procedure LP and the distribution functions are **references and proposals**: none is wired into the measurement
   gate (`runner/line_gate.py`), `analysis/lines.py` or any lab verdict (check A5, section 6). Gate revision 1 stays
   the default (LIM-107). Adopting any of them is a separate, reviewed change (questions in section 7).
3. **Binding statistical evidence.** Every M2.6 experiment is **exploratory**: pre-registered and run once, never on
   a reserved binding root, never a binding acceptance experiment. No M2.6 binding experiment exists or is proposed.
4. **Any product.** No product repository was read or changed for M2.6; no reference algorithm is in Twisted
   Tracker, the plugins or any other product, and acceptance would not put one there.

## 2. Reference-only status: how it is kept

| Rule | Where it is enforced | Verified in round 13 |
|---|---|---|
| A production analyser never imports `dsp_lab.reference` (C13) | `tests/analytic/test_reference_independence.py::test_production_analysis_does_not_import_the_reference_library` | A4: no violation |
| The reference layer imports NumPy and the standard library only: no SciPy, no `analysis`, `runner` or `signals` | the same file, two more tests | A4: no violation |
| `reference.estimators` and `reference.distributions` are used only by tests, research scripts and review scripts | none before round 13 | A5: no module under `src/` outside `dsp_lab.reference` imports either |
| `reference.series` supplies expected spectra only | none before round 13 | A5: imported only by `runner/oscillator_models.py`, `runner/cases_m2_3_stage_c.py` and `runner/cases_m2_3_stage_d.py` (M2.3 Stages C and D, authorised by checkpoint 19, candidates under 8.0.0), where the series give the exact spectrum a **fixture** device is declared to emit (declared models, `docs/M2_3_STAGE_D_DESIGN.md` §1) and the exact values its lab cases are checked against; the analysers (`analysis/aliasing.py`, `analysis/lines.py`) import no reference |
| No proposal of M2.6 is named in production code | none before round 13 | A5: `calibrated_phase_ci`, `calibrated_phase_ci_estimated_scale`, `conditional_phase_ci`, `local_probe_estimate`, `local_probe_law`, `segment_reference_law`, `rice_cdf`, `detection_probability` appear nowhere under `src/` outside `dsp_lab.reference` |

A5 is a check of this repository only. It cannot see other repositories; the statement that no product contains an
M2.6 algorithm rests on the fact that no M2.6 work ever wrote to one (`docs/PARALLEL_PROGRAMME.md` branch policy;
every M2.6 round's "Files" table).

## 3. Deterministic validation (tests)

| Test file | Tests | Round | What it establishes |
|---|---|---|---|
| `tests/analytic/test_reference_series.py` | 57 | 2 | series against quadrature and closed forms; Bessel identities; sampling convergence; exact naive-saw DFT |
| `tests/analytic/test_reference_estimators.py` | 76 | 3 | design and covariance against brute force; residual law; Satterthwaite dof; canonical correlation; Rice inversion; CRB |
| `tests/analytic/test_reference_estimators_round4.py` | 34 (8 mutations) | 4 | coloured-noise covariance, exact residual projection, weighting rule, low-SNR coverage forms, detection |
| `tests/analytic/test_reference_estimators_round5.py` | 36 (5 mutations) | 5 | phase intervals (calibrated, conditional), LP law |
| `tests/analytic/test_reference_estimators_round6.py` | 24 (7 mutations) | 6 | LP estimate and declared check; estimated-scale phase interval |
| `tests/analytic/test_reference_distributions.py` | 25 (5 mutations) | 6 | F, t, binomial, noncentral F, Clopper–Pearson against SciPy on stated grids |
| `tests/analytic/test_m2_6_shared_statistics.py` | 28 | 5 | agreement of the duplicate implementations listed in the catalogue |
| `tests/analytic/test_reference_independence.py` | 3 | M1, C13 | the layer rules of section 2 |

- **Round 13, this machine** (CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1, Linux x86-64, at `60eaed6`, rebased as `3b5fcb4`; the reference
  files are unchanged since, check A1): `pytest` on the eight files: **283 passed** in 56.4 s (a shared 2-CPU machine under
  load).
- **CI** (binding run 48420391273 on `69a71ac`, evidence commit `8f77cb4`; read from the committed
  `pytest-junit.xml` of each platform): the same 283 tests **pass on Linux x64, macOS ARM64 and Windows x64**.
  `git diff 69a71ac 435936e` touches no file of the M2.6 deliverables (the SHA-256 of all 48 is identical before
  and after this round's rebase onto the other session's commits).

## 4. Statistical evidence (exploratory; each run once; failures kept)

| Experiment | Question | Pre-registered | Root (spent) | Result | Verdict as registered |
|---|---|---|---|---|---|
| E5-P (round 5) | phase-interval coverage at low SNR, known covariance | plan §5.3, before the code | 3236298130695892696 | `round5_phase_coverage.json` at `74ab2bb`, 376 s | **PASS** (P1–P4, C1–C3): the delta interval under-covers below SNR 5.5 (0.882 at 1.5); the calibrated arcsin interval covers 0.9765–0.9805 at every SNR tested (predicted 0.976–0.977) |
| E6-LP (round 6) | coloured noise without a reference: does a rule fixed in advance separate valid from invalid conditions? | plan §6.1 (`d8cac93`) | 6243691988499733736 (pilot 2439252599816443446) | `round6_local_probe_validation.json` at `ae198dc`, 21.5 s | **PASS** (A1–A4): 16 of 24 cells allowed (coverage 0.944–0.960), 8 withheld, each as bad as predicted (worst 0.623). Post hoc, labelled: the record's own tests do not license LP |
| E6-T (round 6) | estimated-scale phase interval, 12 cells | plan §6.2 (`26ae100`) | 5390672648421093896 | `round6_phase_estimated_scale.json` at `b921a8d`, 2.7 s | **FAIL** (T4 only: a wrong prediction about another interval). **Kept as failed** |
| E6-T2 (round 7) | the same interval on 48 cells, new rules, new root | plan §7.1 (`d7ae9f9`) | 4363811741964249049 (pilot 5095159411090736761) | `round7_phase_estimated_scale_grid.json` at `0d26c31`, 18.7 s | **PASS** (U1, U2): coverage ≥ 0.95 within 0.007 in all 48 cells; E6-T stays failed |

Exploratory investigations without an acceptance rule (rounds 1 to 4): FM sidebands, frequency CRB, phase
accumulators, trivial-waveform series, wavetable interpolation (round 1); estimator efficiency (round 2, a superseded
first run kept); effective dof and window selection (round 3); coloured-noise covariance, exact residual, weighting
rule, dof at small N − 2p, low-SNR coverage maps, detection under overlap (round 4). Their numbers are inputs to
LIM-101, LIM-104 and the catalogue, not acceptance evidence.

Every result records its commit; the four experiments record a clean work tree and the SHA-256 of their script,
which equals the script in the repository today (check A2). Every seed root used by an M2.6 result (10 roots, incl.
3 throwaway pilots) is listed as spent in `docs/MATHEMATICAL_CONTRACTS.md`, and none is one of the 12 reserved
binding roots of M2.5 (check A3).

## 5. Exactness classes and stated limits

- Classes (C10): **exact**, **certified** (an a-priori bound, or a proof cited, CQ-27 accepted), **converged with
  record** (`ConvergenceRecord`). The distribution functions are **converged with record, not certified** (an
  enclosure property recalled from memory proved false for b < 1 and was withdrawn before the first commit; plan
  §6.8 item 3). Agreement with SciPy is 10⁻⁹ or better on the stated grids; outside them nothing is claimed (CQ-33).
- The phase intervals assume an **isotropic block and a known ν**; a Satterthwaite ν, a residual-based scale and an
  anisotropic block are not tested (E6-T2 limits). LIM-104 and LIM-107 stand.
- LP has **no validated licence from the record alone**; only a declared worst-case noise colour checked with
  `local_probe_declared_check` licenses it (contracts, round-6 decisions), and who declares it is open (CQ-30).
  LIM-101 stands: production results under coloured noise stay withheld.
- All experiments ran once on one machine (Linux x86-64, Python 3.13.18, NumPy 2.5.3); the deterministic tests run on
  three platforms in CI. Monte Carlo resolutions are stated per experiment (for example 0.007 per cell in E6-T2).
- Eleven research-script copies of Clopper–Pearson are not rewired (their results are committed evidence).
- `distributions.py` re-exports code that lives in `estimators.py`, because an existing guard test forbids
  reference-to-reference imports (CQ-29).

## 6. Verification in round 13

`scripts/review/m2_6_acceptance_check.py` (read-only; no random numbers) → `results/research/m2_6/acceptance/
round13_acceptance_check.json`, run at `435936e` on a clean tree: **A1 to A5 all PASS.**

| Check | Holds |
|---|---|
| A1 | all 48 deliverables of the plan's "Files" tables exist; SHA-256 after CRLF → LF recorded (`series.py` `04f359c9…`, `estimators.py` `f4a76ee0…`, `distributions.py` `9d5c0003…`, catalogue `bb23437c…`; all 48 in the record) |
| A2 | the four experiments carry the verdicts of section 4; each record says its work tree was clean; each script is unchanged since its run |
| A3 | 10 seed roots, all listed as spent in the contracts; none of the 12 reserved M2.5 binding roots |
| A4 | the C13 layer rules hold |
| A5 | reference-only status, as in section 2 |

**Not verified:** the commits named in the results (`74ab2bb`, `ae198dc`, `b921a8d`, `0d26c31`) were not checked out
and re-run (by rule, experiments are not re-run); the results' numbers were not recomputed; the CI runs were read from
committed evidence, not from GitHub; no other repository was opened.

## 7. Questions for the independent reviewer (all open; none is decided here)

| ID | Question | Engineering recommendation |
|---|---|---|
| R-1 | Accept M2.6 as a **reference library** (section 1, offered), bounded by sections 1 (not offered) and 5? | Accept: the deterministic tests pass on three platforms, the one failed experiment is kept and replaced by a new one, and nothing is wired into production |
| CQ-33 | Is "converged with record" sufficient for the distribution functions that check SciPy-based verdicts? | Yes for checking on the stated grids; state the grids wherever a verdict relies on them |
| CQ-29 | Widen the guard to allow `estimators.py` to import `distributions.py`, or keep the code in `estimators.py`? | Keep as delivered until a code round needs the change (no behaviour depends on it) |
| CQ-30 | Who declares the worst-case noise colour of a device class that licenses LP, and where is it recorded? | The owner, per device class, in the lab-case configuration; until then the gate withholds |
| CQ-31 | Keep the record slope test as a withholding test? | No production use before a pre-registered conditional-coverage experiment |
| CQ-25, CQ-32 | Adopt the calibrated arcsin interval (known scale) and `calibrated_phase_ci_estimated_scale` (estimated scale) as the references a later `lines.py` phase claim is verified against; minimum ν? | Adopt as references; production adoption is a gate revision with its own review |
| CQ-28 | With an estimated scale, no phase interval is certified | E6-T2 answers it empirically for the model of the proof; certification remains open |
| CQ-34 | Add a shared `binomial_band` helper? | Later round, if a new script needs it |

## 8. What acceptance would authorise, and what it would not

**It would authorise:** recording M2.6 as an accepted reference library of the laboratory (in
`docs/governance/ENGINEERING_APPROVALS.md`, by the integration authority, in a new commit); treating `series.py`,
`estimators.py` and `distributions.py` as fixed references whose later changes need their tests and a note in the
plan.

**It would not authorise:** wiring any reference function into `analysis/`, `runner/line_gate.py` or a lab verdict;
switching the gate from revision 1; licensing LP; the oscillator/wavetable analyser; any product change; a binding
experiment; changing any earlier result, including the failed E6-T.

## 9. Acceptance statement (for the owner, after the reviewer)

> My decision on M2.6 as a **reference library** (`reference/series.py`, `reference/estimators.py`,
> `reference/distributions.py`, the shared statistics catalogue and the tests and exploratory results listed in
> `results/research/m2_6/acceptance/round13_acceptance_check.json`), with the limits of sections 1 and 5, no
> production integration, and E6-T kept as failed, is:
>
> **Decision:** **accept with conditions** — R-1 as a bounded reference-only library
>
> **Conditions or notes:** within the limits of sections 1 and 5 and section 10; noise-colour declarations and their
> production gates withheld; ν ≥ 50 and the coverage tolerances never production gates; every limitation, unsupported
> population and failed experiment (E6-T) kept. **Owner:** Twisted Genetics (OWNER-031, P4) **Date (UTC):** 2026-12-10

A decision given in the chat has the same effect; the integration authority transcribes it. *Transcribed by Claude
from OWNER-031 (P4), round 16 checkpoint 2 direction, `reviews/2026-12-10_22_…` (SHA-256 `d10de40b…`).*

## 10. Round 16: reviewer decision C11 and the final acceptance entry

- **Reviewer (conditional, round 16 checkpoint 1, C11):** "Recommend M2.6 R-1 as a bounded reference-only library.
  Keep statistical limitations explicit." This is a recommendation and is not acceptance. R-1's final acceptance is
  the owner's (P4 of `docs/governance/DECISION_SHEET_R16_OWNER.md`), through the statement in section 9.
- **Re-verified at `28b5573` (clean tree, 2026-12-10, Linux, CPython 3.13.18):**
  - checks A1–A5 PASS (`results/research/m2_6/acceptance/round16_acceptance_check.json`);
  - the 48 deliverables have the same SHA-256 as in round 13;
  - the eight test files: **283 passed**;
  - nothing in M2.6 changed since round 13.
- **Preserved, as the direction requires:**
  - E6-T stays FAIL (A2);
  - LIM-101 (coloured noise) and LIM-104 (phase below SNR 5.5; Satterthwaite ν untested) stay open;
  - the oscillator / wavetable analyser is neither implemented nor accepted;
  - no reference function is wired into `analysis/`, `runner/line_gate.py` or a lab verdict (A5).
- **Provisional thresholds stay provisional and are not gates:** ν ≥ 50 (CQ-32) and the LP calibration ratio
  0.95 ± 0.005 (CQ-30). No production measurement gate uses either.
- **Remaining conditions:**
  - C11 names R-1 only. CQ-25 to CQ-34 stay as proposed in `M2_6_ACCEPTANCE_DECISION_TABLE_R15.md` until the
    reviewer confirms them row by row.
  - The CQ-30 colour declaration is the owner's (P4).
  - A gate use of CQ-32 needs a preregistered Satterthwaite-ν experiment first. None is proposed.

## 11. Round 16 checkpoint 2: owner acceptance (closure record)

- **Status: ACCEPTED (bounded, reference-only)** by the owner on 2026-12-10, OWNER-031 P4, as transcribed in section 9.
  The reviewer's recommendation (C11) and the round 16 re-verification (section 10, `28b5573`) precede it. This is
  the acceptance of a laboratory reference library. It is not a production measurement gate, a release or a
  certification.
- **Unchanged by acceptance:** the 48 deliverables (round 13 SHA-256), the eight test files, E6-T FAIL, LIM-101 and
  LIM-104 open, no wiring into `analysis/`, `runner/line_gate.py` or any lab verdict (A5).
- **Withheld by the owner:** every device-class noise-colour declaration (CQ-30) and every production gate that would
  depend on one. Without a declaration the gate keeps withholding LP results (LIM-101).
- **Never production gates (reviewer R-M26):** ν ≥ 50 (CQ-32) and the coverage tolerances, including the LP
  calibration ratio 0.95 ± 0.005 (CQ-30) and the E6 coverage bands.
- **CQ-25 to CQ-34:** reviewed against these restrictions in `M2_6_CQ_REVIEW_R16.md`. Its unresolved statistical
  questions go to the reviewer one by one.
