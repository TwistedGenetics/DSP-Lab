# Independent engineering review: evidence package for C1-C15 (round 16, TASK.md s1)

| | |
|---|---|
| For | ChatGPT, the independent engineering reviewer. **Nothing here is approved, accepted or adopted, and Claude decides none of it.** Each "proposed decision" is the implementer's engineering proposal. Provisional reviewer support from earlier rounds is noted and is not acceptance |
| Items | C1-C14 of `DECISION_SHEET_R15.md` (`85c68b7`), plus **C15** (new this round: the release and the product's safety limiter) |
| Pinned sources | DSP-Lab `development/m2-advanced`. Each item names the commit of the file it cites. Product: Paula-s-Revenge read only. `c4ec656` = checkpoint 6 code. `7657b14` = checkpoint 7 before the candidate. `f741f1f` = the round 15 candidate put in, test-only. `f80ab40` = `b3.1/checkpoint-7` head, engine as `f741f1f` |
| Regression basis | Round 15 full record `results/checkpoint22/full_regression_0683253.txt`: 3160 passed, validate-lab 198/198. Routine CI 48596594255 (round 16 s4, `85c68b7`) passed. Round 16 engine tests LAB-PB008-R16-06..13: locally 17 of 17 pass with the four driver builds; CI has no driver builds, so they are skipped there (as rounds 13-15's engine tests are). Round 16's routine CI run is in the checkpoint report |
| Labels | **verified** (measured or read here) · **inferred** · **unknown** |

Each item gives: the proposed decision and its justification; the evidence; the sources; the regressions; the
limitations and risks; the recommended acceptance criteria; and whether it blocks other work.

---

## C1. The round 15 candidate (32 slots, `tailStats`, guard options, STOP study, `setSong` drops tails, `refineSliceOnsets`)

- **Proposed decision.** Accept the candidate as the test-only engine for Test Build 3. Nothing here is a default, and
  the 2 against 3 ms release length is left to listening (A1).
- **Evidence.**
  - **Round 15 (verified).** Studies off: 36 renders bit-identical to checkpoint 6, and again with checkpoint 6's tail
    study on. The guard's 310-render set is bit-identical with the guard off. The STOP release: C1-C8.
  - **Round 16 s4 (verified).** `setSong` drops the tails, so a loaded project is silent (0.0) in every case.
  - **Round 16 s5 (verified), at 44.1-192 kHz in CLEAN below the limiter.** The incoming note is preserved: the study's
    contribution does not depend on the incoming note to within 4.2 × 10⁻⁷. It is 0.0 outside [e − 2, e + L + 64].
    Same-sample event order and voice stealing are unchanged.
  - **Live and offline (verified).** 2,576 renders, bit-identical at every block size.
  - **Audio thread (verified).** No allocation, free, mutex lock or `write()` inside `render` (hook with a positive
    control).
  - **Product integration (verified).** `f741f1f` is byte-identical to the diff applied to `7657b14`.
  - **Source review (product test 10 s4).** Every change is off unless a study sets it, and no app code calls a study
    setter. `Player` grows by 20,704 bytes of fixed storage.
- **Sources.** `scripts/product/twisted_tracker/round15_candidate.diff` (`7bdb4b7`); product test 09 (`0683253`) s2-s4;
  product test 10 s1-s4 (this round); `release_preservation.json`.
- **Regressions.** LAB-PB008-R15-01..13; LAB-PB008-R16-01..11.
- **Limitations and risks.**
  - Nothing heard, no native figures.
  - Saturation still cuts for keys one sample apart (about 41+ within 1 ms).
  - Two interactions do not come from the candidate's own code: the safety limiter (C15) and A500 GRIT (heritage, off
    by default).
  - **Recommended:** add `static_assert (std::atomic<int>::is_always_lock_free)` beside `tailStats`. Any Diagnostics
    control that sets a study must do so under the engine lock.
- **Recommended acceptance criteria (for Test Build 3).**
  - Studies off: bit-identical to Test Build 2's engine in the product's 152 heritage renders and DSP-Lab's s3 set.
  - Studies on: LAB-PB008-R16-06, 08, 09 and 10 pass on the build's own source.
  - The native matrix (handover R16 s3) shows no missed deadline at 44.1 and 48 kHz with 256-sample blocks under the
    anti-click loads.
- **Blocks.** Test Build 3's test-only integration and the native measurements.

## C2. `skipUnsounded` into the candidate; `stopAtOnset` study-only; pre-roll not proposed

- **Proposed decision.** As stated. `skipUnsounded` has provisional reviewer support (round 15).
- **Evidence (verified).**
  - With `skipUnsounded`, a burst of 1-64 keys at one sample is bit-identical to the study off. Without it, 40 keys
    still cut (24 slots: 4; 32 slots: 0).
  - `stopAtOnset` cannot remove a ghost that lies inside a slice. Pre-roll up to 3 ms removes none.
  - Round 16 s5: every preservation test runs with `skipUnsounded`.
- **Sources.** Product test 09 (`0683253`) s1, s3, s5.
- **Regressions.** LAB-PB008-R15-04, 05, 11; LAB-PB008-R16-06.
- **Limitations.** A key replaced before it sounded leaves no tail: correct by design, and by the same rule no tail
  protects it.
- **Recommended acceptance criteria.**
  - Simultaneous keys: bit-identical to the study off for 1-64 keys.
  - `stopAtOnset` stays study-only.
  - Pre-roll closed unless s8 finds a justification.
- **Blocks.** Nothing (part of C1).

## C3. The natural-termination guard: the < 4 G rule against checkpoint 6's quarter cap; `edge` thresholds provisional

- **Proposed decision.**
  - Keep the quarter cap as the study default. It protects very short notes (end step −12.7 dB against −5 dB
    unprotected, for an energy change of −1.3 dB).
  - Keep the < 4 G rule as an evaluated option.
  - Keep the thresholds provisional and not binding.
  - Keep region ends off.
- **Evidence (verified, product test 09 s7).**
  - Under the < 4 G rule, notes under 4 ms (G = 1) or 8 ms (G = 2) at the played pitch are unprotected.
  - Band-limited step settling is removed (CLEAN after-end energy −24 → −84 dB at C-3).
  - The A500 residue comes from the 8-bit data (−25.9 dB, against −42.8 dB with 16-bit data).
  - Stereo uses one gain (a clean channel changes by −40.6 dB re itself).
- **Sources.** `pb008_r14_guard.py` (`3b09f71`); product test 09 (`0683253`) s7.
- **Regressions.** The round 14-15 guard tests within the 3160.
- **Limitations.** The rule is unheard (A4: guard 1 or 2 ms). The A500 residue is heritage; no fix is proposed.
- **Recommended acceptance criteria.**
  - Guard off: 310/310 bit-identical.
  - Guard on: no end step above the note's own level in CLEAN at C-1 to C-3.
  - Heritage untouched unless `heritageToo`.
- **Blocks.** Test-only guard integration (the choice of rule).

## C4. Sample browser: the improved design's requirements

- **Proposed decision.** Adopt the requirements for the product's own implementation:
  - ownership moves with a take-over;
  - a 5-entry retire list;
  - a buffer is freed only when unread;
  - the new audition starts at full level at its event (no latency);
  - nothing is allocated on the audio thread.

  Production browser protection stays off. The 3 or 5 ms choice is listening (A5).
- **Evidence (model, verified as a model).** `browser_r15_model.py`: 0 cuts down to 0.5 ms switching in both lengths;
  0 buffers freed while read; at most 4 fades at once.
- **Sources.** `browser_r15_model.py` (`d90b3e2`); product test 09 (`0683253`) s8.
- **Regressions.** LAB-PB008-R15-07, 08, 09.
- **Limitations.**
  - A model, not the product's code: the product's study tool must repeat it with the improved design.
  - The NaN-fill read-after-free test is the product's.
- **Recommended acceptance criteria.** On the product's code: 0 cuts at a switch every 0.5, 1 and 2 ms; 0
  read-after-free under NaN fill; the retire list never full in 10⁴ random navigations.
- **Blocks.** The product's browser work (TASK.md round 16 s11).

## C5. Bounded processing alternatives, only if native headroom is insufficient

- **Proposed decision.** Keep all four alternatives unbuilt until the native figures exist; do not enlarge the pool.
  The four are: a per-block tail budget; one long fade per track; take-overs without band-limited steps; fewer
  take-overs at 176.4/192 kHz.
- **Evidence (indicative, shared 2-CPU Linux).** Every tail busy at 192 kHz: about 51 % of real time, with missed
  blocks. With floods: 84-85 %. At 48 kHz: 17-45 %.
- **Sources.** `pb008_r15_cost.py` (`d90b3e2`); product test 09 (`0683253`) s6.
- **Regressions.** None (no code).
- **Limitations.** No native figure. Each alternative changes sound or saturation and would be measured before any
  proposal.
- **Recommended acceptance criteria.** Decided by the native matrix: an alternative is considered only for a
  rate/block cell where the worst block exceeds 100 % or p99 exceeds 70 %. These thresholds are proposed here and are
  not a specification.
- **Blocks.** Nothing now. It depends on Test Build 3's native measurements (s6).

## C6. PF-007 reconciled specification

- **Proposed decision.** Accept:
  - the format gate in place of removal (legacy E3/EF kept, inert until a song opens the gate);
  - the code-42 requirements on every loader path;
  - E30 fixed at activation (Bxx/Dxx do not shorten it);
  - heritage fade gain unquantised.

  SAVE MOD legacy and v40 stay with the owner (B-items).
- **Evidence.**
  - **Verified by code reading.** Today's three cell loaders set codes ≥ 42 to 0, and two keep the parameter. An
    unraised loader would play code 42 as an arpeggio.
  - **Inferred.** The player has never played E3/EF, so a song that is never given a fade is unchanged.
- **Sources.** `docs/product/PF_007_RECONCILED_SPEC_R15.md` (`c1648e5`) s6-s8.
- **Regressions.** The spec's s7 tests, to be written by the product. None exist in DSP-Lab.
- **Limitations and risks.**
  - **C14 applies:** long fades are exposed to in-place replacement for up to 400 ms (product test 10 s5).
  - The cost of long fades is native.
- **Recommended acceptance criteria.** The spec's s7 list, in particular:
  - a MOD with E3x/EFx bit-identical before and after;
  - code 42 inert in every loader path;
  - `tailsCut` 0 with 16 tracks of EFF at 32 slots.
- **Blocks.** PF-007 implementation (with C14).

## C7. OctaMED: is reading the source enough for the points marked VERIFIED, pending an emulator

- **Proposed decision.** Accept the source-read points as evidence of `pro8player.a` 6.0's implementation only. Claim
  no hardware equivalence. Make no product integration until PF023-V1..V8 pass, V8 after an emulator or hardware
  reference.
- **Evidence (verified by source reading).** Periods 227 and 124; non-interpolated playback; 8-bit wrapping addition;
  one-shot loss at a buffer boundary. **Unknown:** halving rounding; slides on split tracks (conflicting routines).
- **Sources.** `docs/OCTAMED_PF023_R15.md` (`c1648e5`); `octamed_r14_model.py` (`18c004a`).
- **Regressions.** `tests/analytic/test_research_octamed_r14.py`; `tests/analytic/test_research_octamed_split_model.py`.
- **Limitations.**
  - No emulator: building UADE awaits the owner (B9).
  - The 7.0 player has not been read.
  - Nothing has been heard.
- **Recommended acceptance criteria.** PF023-V1..V7 at the stated tolerances; V8 only with an execution reference;
  A500/A1200/A4000/8CH GRIT bit-identical (152 renders).
- **Blocks.** PF-023 implementation, and B9's plan (TASK.md round 16 s13).

## C8. M2.3 D1-D7 and requirements CS-1 to CS-8

- **Proposed decision.** Adopt D1-D7 as written:
  - rename `resolved` to `model_resolved`;
  - cell measurements stay permitted, with their scope;
  - conditional aggregates are labelled separately;
  - white-noise claims are kept out of unconditional aggregates;
  - R-2 is not extended.

  Then implement CS-1..CS-8 on the opt-in revision first. Revision 1 stays the default.
- **Evidence (verified).** E-G4: `resolved` claims with an unmodelled component at 1 and 1.5 bins missed 115/179 and
  37/237. Census: 252 of 394 claims carry the label. LAB-NLA-008 `r0` and `r1` aggregates are identical.
- **Sources.** `docs/M2_3_CLAIM_SCOPE_DECISION_PACKAGE_R15.md` (`21d3026`); responses R14 (`03df9a8`).
- **Regressions.** `test_m2_3_claim_scope_census_r13.py`; `test_m2_3_conditional_claim_census.py`; 198/198 lab
  cases.
- **Limitations.** The residual check is uncalibrated; there is no coloured-noise population; window choice and
  N > 4096 are open.
- **Recommended acceptance criteria.** CS-1..CS-8 as written, CS-8 above all: revision 1's verdicts unchanged in all
  198 lab cases.
- **Blocks.** M2.8 and M2.10's stated uncertainties; switching the default.

## C9. M2.4 E-T2 design: registered, A, B, C, P1 or P2; the hann arm; clarifications 4a-4c

- **Proposed decision.**
  - **Registered + A** (wording) if no per-family statement is wanted.
  - **P2** if E-T2 must support per-family statements: it keeps the global bound at 0.012015, below the registered
    0.012505, and protects against reference-dof and planned-fit defects (power 0.83 and above).
  - Either choice is re-registered with a new frozen hash before any run.
- **Evidence (exact computation).** Only L3x protects a family against a reference-dof defect (0.83-0.89, against
  0.19-0.26 registered). Only the cap moves tail-only inflation (× 3: 0.66). The run costs about 32-50 CPU minutes.
- **Sources.** `docs/M2_4_E_T2_FINAL_COMPARISON_R15.md` (`21d3026`); `e_t2_final_r15.py` (`a8d4a83`);
  `e_t2_final_r15.json` (`46f9427`).
- **Regressions.** M24-ET2-R15-01..06 (`test_m2_4_e_t2_final_r15.py`).
- **Limitations.** E-T2 has not run, and AC-RS-7 is UNEVALUATED. No reserved seed or root has been spent.
- **Recommended acceptance criteria.** The chosen package is frozen with a new hash, and the preregistration
  candidate (s16) matches it. After that, the owner's run permission is required.
- **Blocks.** The E-T2 preregistration and run (owner B2 after this).

## C10. M2.5 D1-D4, D6, D7; exit code 4 for a crash, or keep 1

- **Proposed decision.**
  - Accept D1-D4, D6 and D7 as evidenced.
  - **Adopt exit code 4** for an uncaught exception, with no record written. Today code 1 means FAIL, STOPPED or a
    crash, and only the record tells them apart. Exit 4 makes the code alone identify an incomplete run.
  - M25-PAR-R14-02 would change from 1 to 4, with a regression test.
- **Evidence (verified).**
  - D1: E-A3R5 VALIDATED 70/70 (660,000 captures).
  - D6: unit mode is bit-identical to serial. 13 tests pass on Linux, macOS ARM64 and Windows x64 (CI 48420391273).
  - D7: damaged or foreign checkpoints are refused by name.
  - No record is written by an incomplete run.
- **Sources.** `docs/M2_5_ACCEPTANCE_EVIDENCE_R15.md` (`21d3026`); `binding_evaluation.py` (`e95e13f`).
- **Regressions.** M25-REV-R14-01; M25-PAR-R13-01..05; M25-PAR-R14-01..03; `test_m2_5_platform_records_r15.py`.
- **Limitations.**
  - Rounds 13-16 tests have run on Linux only.
  - Scaling above 2 workers has not been measured (2-CPU machine).
  - The 11.6 h binding run is unauthorised.
- **Recommended acceptance criteria.** Exit-code table as in s3 of the source, with 4 for a crash. Record hashes are
  equal across Linux, macOS and Windows at the next justified binding run.
- **Blocks.** D2 must be settled before `--freeze`; the binding run (owner D5, D8).

## C11. M2.6 R-1 recommendation; CQ-25 to CQ-34

- **Proposed decision.**
  - Recommend R-1 to the owner as a **bounded reference library** (scope "offered", no production use).
  - Adopt CQ-25 and CQ-32 as references only.
  - Close CQ-26.
  - Confirm CQ-27, CQ-31 and CQ-33.
  - Make no change for CQ-29 and CQ-34.
  - Keep ν ≥ 50 as **provisional, not derived**.
- **Evidence (verified).** 283 deterministic tests pass on three platforms (CI 48420391273). A1-A5, E5-P, E6-LP and
  E6-T2 PASS; E6-T FAIL is kept. CQ-28 coverage is ≥ 0.95 within 0.007 in all 48 cells (ν = 4-100).
- **Sources.** `docs/M2_6_ACCEPTANCE_DECISION_TABLE_R15.md` (`21d3026`).
- **Regressions.** `test_lines_reference_m2_6.py`; `test_m2_6_shared_statistics.py`.
- **Limitations.**
  - LIM-101 (coloured noise).
  - LIM-104 (phase below SNR 5.5; Satterthwaite ν untested).
  - The oscillator / wavetable analyser is not accepted.
- **Recommended acceptance criteria.** R-1's scope statement is printed with every use. A gate use of CQ-32 requires
  a preregistered Satterthwaite-ν experiment first.
- **Blocks.** M2.9 and M2.10 (CQ-28, CQ-30); the owner's R-1 and CQ-30.

## C12. Integration authority: contract conventions Q7-1 to Q9-2 and Q10-1 to Q10-3

- **Proposed decision.** Accept the plans' proposals as the conventions to use when M2.7-M2.10 implementation is
  authorised; change no contract now. Q10-4 is the owner's.
- **Evidence.** Proposals in each plan's s8-9 (M2.7 s9, M2.8 s8, M2.9 s8, M2.10 s2.3-2.6). 7 of 13 citation records
  confirmed in round 15; 6 open (licensed standards and texts).
- **Sources.** `docs/M2_7_M2_10_RESEARCH_INDEX.md` (`3c126c7`); `docs/M2_7_M2_10_PROGRESS_R15.md` (`21d3026`).
- **Regressions.** None (no code).
- **Limitations.** The conventions are unexercised by code, and the standards' texts have not been read.
- **Recommended acceptance criteria.** Each accepted convention enters the contract with a fixture before the first
  M2.7-M2.10 implementation commit.
- **Blocks.** M2.7-M2.10 implementation (also waits on M2.2-M2.6).

## C13. M2.2 revision 2: the independent review before the owner's acceptance

- **Proposed decision.** Recommend acceptance as a **bounded engineering baseline**, with the scope restriction
  (minimum validated upper frequency 2.5 kHz; below it the gate withholds) and F-M2.2-C1 kept as a strict XFAIL.
- **Evidence (verified in round 12; unchanged since).**
  - I-1..I-10 integrity checks hold.
  - 1302 evidence files: 0 mismatches.
  - Held-out 14/14 PASS (the same file as revision 1).
  - Gate demonstration 14/14.
  - Finding: 55 of 160 strong echoes missed at 1.0-1.5 kHz, none at 2.5 kHz or above.
- **Sources.** `docs/M2_2_BASELINE_REVISION_2_ACCEPTANCE.md` (`ae3918e`); manifest (`d3dd401`, SHA-256 `0e61ac92…`).
- **Regressions.** `test_m2_2_proposed_baseline_r2.py`; `test_m2_2_acceptance_record.py`;
  `test_f_m2_2_c1_strong_echo_in_narrow_band` (strict XFAIL).
- **Limitations.** The analyser is not corrected (frozen). LIM-100: direct imports bypass the gate (marked UNGATED,
  rejected).
- **Recommended acceptance criteria.** I-1..I-10 re-verified at the acceptance commit; the XFAIL still strict.
- **Blocks.** M2.9; the owner's acceptance (B1).

## C14. An instrument replaced in place: `dropTailsOf`, or keep today's behaviour

- **Proposed decision.**
  - **Keep today's behaviour for Test Build 3's anti-click tails.** Exposure is at most 3 ms, it is exact for
    parameter-only edits, and the production voice itself jumps at that moment.
  - **Before PF-007's long fades** (exposure up to 400 ms), choose one of:
    - (a) PR-AUD-001 ownership, so the tail finishes on the old data (preferred); or
    - (b) `dropTailsOf` called only on paths that change data, identified by a per-instrument data generation counter.
  - `dropTailsOf` on every replacement is the measured fallback.
- **Evidence (verified, product test 10 s5).**
  - Today, with different data: the tail plays it. Error peak 0.35-0.45, energy +1.9 to +4.4 dB re the tail's own.
  - `dropTailsOf`: no wrong data, but the rest of the tail is cut (peak 0.16-0.25). It also cuts when the data is
    identical, where today is exact.
  - Only the named instrument is dropped.
  - ASan/UBSan: 24 runs, 576 renders, 0 reports.
  - Code reading: every replacement path holds the render's SpinLock, and reads are bounded by the current size.
- **Sources.** `c14_droptailsof_candidate.diff`, `pb008_r16_c14_instrument_replace.py`, `c14_instrument_replace.json`
  (this round).
- **Regressions.** LAB-PB008-R16-12, 13.
- **Limitations.**
  - No threads were run; the lock argument is code reading.
  - The driver does not reproduce the UI's history or mixer-insert swap.
  - Pre-existing: `placeInstrument` frees the old data inside the lock (product scope).
- **Recommended acceptance criteria.**
  - Whichever option is chosen: no tail reads data written after its note started (for (a) and (b)).
  - No allocation or free on the audio thread.
  - Sanitizer-clean across the replacement matrix.
  - Bit-identical when no tail sounds.
- **Blocks.** PF-007's long-fade integration; not Test Build 3's anti-click integration.

## C15 (new). The release and the product's safety limiter

- **Proposed decision.** Record it as a documented interaction and change nothing for Test Build 3. The limiter acts
  only when the mix already exceeds 0.9, where a hard cut also reaches it. Revisit only if listening (A1) or native
  testing finds it audible. An option, **not proposed**: the limiter's detector ignores tail energy. That would be a
  production change to `outputStage`.
- **Evidence (verified, product test 10 s3).**
  - 16 full-level tracks retriggered at once: the release's extra energy deepens the limiter's gain reduction. The
    incoming notes are −0.5 dB (saw) and −0.9 dB (tone) RMS over 10-150 ms, and the difference lasts up to about
    460 ms.
  - The same burst at volume 3 (below the limit) is preserved exactly.
  - The release adds no limiting of its own.
- **Sources.** `release_preservation.json` (`seq_burst16`, `at_limiter`); `Player::outputStage` (`f80ab40`).
- **Regressions.** LAB-PB008-R16-07 (control: the analysis must see it).
- **Limitations.** A stress case; how often music reaches it is unknown. Nothing has been heard.
- **Recommended acceptance criteria.** None now. If revisited: the incoming note's level is within 0.1 dB of the study
  off, for mixes at the limit.
- **Blocks.** Nothing.

---

## Summary for the reviewer

| Item | Proposed | Blocks |
|---|---|---|
| C1, C2 | Accept for Test Build 3 test-only integration | TB3 integration, native matrix |
| C3 | Quarter cap default; < 4 G an option; thresholds provisional | Guard integration |
| C4 | Adopt the browser requirements | Product browser work |
| C5 | Keep unbuilt until native figures | — |
| C6 | Accept the reconciled spec | PF-007 (with C14) |
| C7 | Source evidence for 6.0 only; V1-V8 before integration | PF-023 |
| C8 | D1-D7; CS-1..CS-8 on the opt-in revision first | M2.8, M2.10 |
| C9 | Registered + A, or P2 if per-family statements are needed | E-T2 preregistration |
| C10 | D1-D4, D6, D7; exit code 4 | `--freeze` (D2), binding run |
| C11 | R-1 bounded; references only; ν ≥ 50 provisional | M2.9, M2.10 |
| C12 | Conventions accepted for later use; no contract change now | M2.7-M2.10 implementation |
| C13 | Bounded baseline with the 2.5 kHz restriction | M2.9; owner B1 |
| C14 | Today for anti-click; ownership or data-change-only drop before long fades | PF-007 long fades |
| C15 | Documented interaction; no change | — |
| C16 (TASK.md s4) | Engine-specific acceptance profiles: Amiga and 8CH GRIT P2, Akai P3, CLEAN P4, none P1 unless declared (`docs/product/TWISTED_TRACKER_ENGINE_PROFILES_R16.md`) | Owner P8 |
