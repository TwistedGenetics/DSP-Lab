# Checkpoint 19 report: M2 completion work and product-testing preparation

Response to `docs/governance/reviews/2026-12-02_19_ENGINEERING_DIRECTION_ACCELERATED_PARALLEL_DEVELOPMENT.txt`
(SHA-256 9ea4b29c…) and to the owner's instruction of 2026-12-08 (prioritise the existing M2 milestones, prepare for
practical testing of Twisted Tracker, minimise CI consumption, no new scope or infrastructure, no configuration of the
owner's Mac or PC). Branch `development/m2-advanced`. Nothing was merged into `main`, promoted, tagged or integrated
into a product; repository visibility and settings are unchanged; no product repository was read or changed.
**Claude implements; ChatGPT reviews independently; the owner retains final approval.**

**This checkpoint is partial.** Of the twelve deliverables in checkpoint 19 §16, six are delivered, two are delivered
in part and four are not done. The reason is recorded in §9: a usage limit stopped all seven parallel workstreams on
2026-12-02, and on resumption only the work the owner prioritised was continued.

| # | Deliverable (§16) | State |
|---|---|---|
| 1 | M2.2 final owner acceptance action | **delivered** (§1); acceptance itself is the owner's |
| 2 | M2.3 Stage D oscillator reference models | **delivered and validated** (§2) |
| 3 | Stage E preparation | **in part**: the existing preparation note only; no new work |
| 4 | Line-claim gate revision 2 | **not done**; revision 1 stays in force |
| 5 | Schema 3 activation readiness | **not done**; schema 3 stays inactive |
| 6 | M2.4 mathematical review and recommendations | **delivered** (§4) |
| 7 | M2.5 recommendations, A6/A8, C21 and CQ-R4-2 | **delivered**, with one refuted check kept (§5) |
| 8 | M2.6 round 5 | **not done** |
| 9 | M2.7–M2.10 round 2 | **not done** |
| 10 | Production guard strengthening | **not done**; deprioritised (no owner-machine configuration is wanted) |
| 11 | Tiered CI with CRLF pre-validation | **delivered** (in use since checkpoint 18; used here, §8) |
| 12 | Repository visibility report | **delivered** (§7) |

Added under the owner's instruction of 2026-12-08: **product audio testing aids** for clicks, retriggering and audio
regression (§3).

Validation:
- **Final regression on committed source** `c550fce`: 2308 passed, 1 xfailed (F-M2.2-C1, strict, retained);
  validate-lab 167/167 PASS. Record: `results/checkpoint19/full_regression_c550fce.txt`.
- **CRLF suite** on the same commit: 2308 passed, 1 xfailed.
- **Binding CI:** run **48123790097** on `12e5cd5` passes on Linux x64, macOS ARM64 and Windows x64; the comparator
  finds them compatible (§8).

## §1 M2.2 baseline revision 2: owner acceptance action prepared

- **Package:** `docs/governance/baselines/M2_2_OWNER_ACCEPTANCE_PACKAGE.md`. It states what is being accepted
  (commit `24f0de92…`, manifest SHA-256 `0e61ac92…5d5d`), the restrictions that stay (F-M2.2-C1 open, the 2.5 kHz
  restriction, strict xfail, both revisions and all evidence preserved, frozen algorithms unmodified, 7.0.0 not
  promoted, 4.0.0 default) and the two ways to accept.
- **Record:** `M2_2_ACCEPTANCE_RECORD.md` still reads **PREPARED, NOT ACCEPTED**. The independent recommendation is
  not treated as owner acceptance.
- **Integrity at this checkpoint:** `results/m2.2/acceptance/manifest_integrity_r2_checkpoint19.json`, clean tree,
  11 of 11 checks hold.
- No tag exists; `m2.2-baseline` at `24f0de9` is the owner's to create.

## §2 M2.3 Stage D: oscillator reference models (implemented, candidate)

**Process:** the design `docs/M2_3_STAGE_D_DESIGN.md` was committed before the code (`2977f7f`). Amendment 1 was
recorded during implementation (below). Stages A, B and C are unchanged. Configuration 8.0.0 stays a candidate.

**Implemented (`3a3092f`):**
- `runner/oscillator_models.py` (revision 1), declared device models built only from the independent reference
  library (`reference/series.py`, `reference/kernels.py`):
  - series models for saw, square, triangle and pulse (PWM by duty);
  - band-limited models;
  - hard sync;
  - phase and frequency modulation (Bessel sidebands);
  - wavetable playback with hold and linear interpolation;
  - exact sampled-line models, and an alias-error reference.
- Fixture devices in `signals/oscillators.py` (naive, synced, PM, FM, wavetable). These are test devices, not
  references.
- Lab cases **LAB-OSC-001…007 and N01**, all PASS: frequency-dependent aliasing, PM/FM sidebands, wavetable
  interpolation, band-limited devices, harmonic collisions, convergence, and rejection of invalid requests.
- `tests/analytic/test_oscillator_models_stage_d.py`: 30 tests, including 8 mutations that must be detected.

**Amendment 1 (honest correction):** my acceptance test expected the triangle's folded series to converge as 1/M².
That expectation was wrong; the rate is 1/M for both waveform classes. The test and the design were corrected; the
implementation was not changed to fit a test.

**Limits:**
- These are analytic acceptance results on deterministic fixtures, not a statistical study.
- No oversampled or anti-aliased **product** oscillator has been measured.
- The gate is still revision 1, so the LIM-101 restrictions apply to every line claim.

## §3 Product audio testing aids (owner instruction, 2026-12-08)

**Purpose:** measure clicks, retrigger behaviour and render-to-render differences in WAV renders of a product,
without touching the product's repository.

- `analysis/discontinuity.py` (`time.discontinuities` revision 1):
  - **clicks:** second-difference prediction error against a local scale (block 97th percentile), so that
    intentionally rough material (8-bit, held samples, low-rate playback) sets its own scale;
  - each event is classed `onset_from_silence`, `stop_into_silence` or `within_signal`;
  - **dropouts** (runs of exact zeros inside signal);
  - **retrigger:** at each trigger, whether the old voice was cut, the step size, and how much of the old voice
    remains after 1 ms and 5 ms;
  - **compare:** difference between two renders, with optional alignment.
- `scripts/product/audio_check.py`: `clicks`, `retrigger`, `compare`, and `golden record|verify` for regression.
- `tests/analytic/test_discontinuity.py`: 15 tests with 4 mutations.
- `docs/PRODUCT_AUDIO_TESTING.md`: which renders are needed and how to read the output.

**Heritage policy:** the tool reports measurements and gives **no verdict**. Aliasing, quantisation steps, sample-and-
hold texture and hard voice cuts are reported as characteristics, not as defects. A click criterion per sound profile
would be a product acceptance criterion, which is the owner's.

**Limits (LIM-105):**
- the threshold and block sizes are provisional and uncalibrated: no false-alarm or detection study exists;
- a jump smaller than the signal's own local roughness is not separated;
- the retrigger analysis assumes identical hits;
- offline renders cannot show real-time buffer under-runs.

**Blocker: nothing has been measured on Twisted Tracker.** The 808 and 909 clicking is neither reproduced nor
diagnosed. Two things are missing:
1. **Which product "Twisted Tracker" is.** The name matches no repository in the lab's records.
2. **Renders**, as listed in `docs/PRODUCT_AUDIO_TESTING.md` §2, or explicit authorisation to read that repository.
   Standing instructions forbid access to product repositories.

## §4 M2.4 resampling: mathematical review (merged, `8ed9c2f`)

- `docs/M2_4_MATHEMATICAL_REVIEW.md`; `scripts/research/m2_4/round5_statistics_review.py`. The nine claims were
  declared before the script existed; 9 of 9 verified by three routes. No seed was used.
- **Findings:**
  - the AC-RS-7 rule is "count ≤ 9", with size 0.004837 per family and family-wise level ≤ 0.0290;
  - a **correct** system fails at least one of the 13 held-out statements with probability about 2.9 %;
  - the 15 dB detection band has no power against over-detection;
  - there is no certified FIR or Lagrange group-delay reference;
  - round-trip magnitude is not judged, and rejection figures are not reported;
  - the certificate-to-grid gap (0.0122 and 0.0150 dB) exceeds the 0.01 dB target on deep stopbands.
- **Decided:** detection fixtures use a noise reference with ν ≥ 1000. The rest is open for independent review
  (`docs/MATHEMATICAL_CONTRACTS.md`, round-5 decisions).

## §5 M2.5 nonlinear DSP: recommendations (merged, `8fc1085`)

- `docs/M2_5_ENGINEERING_RECOMMENDATIONS.md`, `docs/M2_5_C21_CQR42_REVIEW.md`, two research scripts with results.
- **Findings:**
  - mutant M-A8d cannot be exposed on the pre-registered plans; M-A8c is equivalent or ambiguous; the definition of
    M-A6b must be fixed;
  - the "floor + 6 dB" rule of N5.3 has a worst-case false-claim rate of 1.6 %; an additive threshold (B + 4.60 s)
    is recommended in its place;
  - the closed-form cross-check does not distinguish a mid-rise from a mid-tread quantiser, so a sample-level check
    is added (decided);
  - C21: extending the convention to the start time is proposed. **Check R5-C21-a was REFUTED by its own criterion
    (7.9 × 10⁻⁹ against 10⁻⁹) and is recorded so.** The proposal stays open.
- No binding experiment was run. No reserved seed was consumed. Exploratory root 4369278130279365780 is spent.
- No threshold was changed retrospectively; nothing had been evaluated against N5.3.

## §6 Not done

| Item | State of the work | Consequence |
|---|---|---|
| Gate revision 2 (§4 of the checkpoint) | nothing committed | LIM-101 and LIM-104 restrictions stay. A withheld measurement is still never evidence of absence |
| Schema 3 activation patch | one partial, unreviewed commit on `work/schema3-activation`; not merged | schema 3 inactive; decisions D1–D5 still pending |
| M2.6 round 5 | nothing committed | shared statistics catalogue and coloured-noise procedure outstanding |
| M2.7–M2.10 round 2 | nothing committed | low priority |
| Guard revision 3 | nothing committed | revision 2 stays; it is deployed on no owner machine and is not a security sandbox |
| Stage E | preparation note only | nonlinear and quantiser aliasing identification not started |

## §7 Repository visibility (no change)

`docs/governance/REPOSITORY_VISIBILITY_REPORT.md`: the repository is **private**; no public event appears in the
event history; the licence is proprietary. Recommendation: keep it private. Private repositories are billed for CI.

## §8 CI and expenditure

- Routine pushes: none in this checkpoint. All work was validated locally and pushed once.
- **One binding run** on the evidence commit `12e5cd5`: run **48123790097**.
  - Linux x64, macOS ARM64 and Windows x64 all pass (Linux: 2308 passed, 1 xfailed; validate-lab 167/167).
  - The cross-platform comparison passes.
  - Evidence: `ci-evidence/run-48123790097-12e5cd5…` (commit `5a7aa72`).
  - It passed at the first attempt; the CRLF suite had been run beforehand.
- Estimated gross usage: this run about $0.98; December to date $24.61 against the $60 budget
  (`results/ci/ci_usage_2026-12-08.json`). These are estimates before the plan's included minutes, not actual charges.

## §9 Process record

- Seven parallel workstreams were started on 2026-12-02. A usage limit stopped all of them within minutes; most
  uncommitted work was lost. Recorded in `docs/PARALLEL_PROGRAMME.md` with the lesson: at most two or three agents,
  each committing early.
- Two defects in my own tests were found and corrected in this checkpoint (the triangle convergence expectation, §2;
  early drafts of the click statistic, which mis-scored 8-bit texture and were replaced before commit).

## Decisions requested from the owner

1. **M2.2 baseline revision 2:** accept, or not (`M2_2_OWNER_ACCEPTANCE_PACKAGE.md`). Recommendation: accept with the
   stated restrictions.
2. **Twisted Tracker:** name the product or repository, and either supply the renders listed in
   `docs/PRODUCT_AUDIO_TESTING.md` §2 or authorise read access to that repository.
3. **Click criteria per sound profile** (once measurements exist): a product acceptance decision.
4. **M2.5:** family-wise α = 0.05 (recommended); power 0.80 at n = 2000 (recommended) or 0.99 at n = 4000; profile
   tolerances for P1–P4 as recommended in `M2_5_ENGINEERING_RECOMMENDATIONS.md` §4.
5. **M2.4:** accept a 2.9 % chance that a correct system fails a held-out statement (recommended), or pay for more
   trials.
6. **Schema 3 activation (D1–D5):** not ready for decision; listed so that it is not lost.
7. **Repository visibility:** keep private (recommended).

For independent review: the round-5 decisions in `docs/MATHEMATICAL_CONTRACTS.md`, the Stage D design and amendment,
and the open M2.4 and C21 items.
