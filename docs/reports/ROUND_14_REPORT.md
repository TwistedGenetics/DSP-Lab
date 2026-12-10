# Round 14 report: the flam, the end guard in the engine, tails under saturation, browser and PF-007 specifications, OctaMED from the player source, M2 review answers (2026-12-10)

Follows `ROUND_13_REPORT.md`, under the round 14 instructions (TASK.md, kept as `docs/tasks/ROUND_14.md`). Branch
`development/m2-advanced`, continued from round 13's checkpoint (10b434a). No completed experiment was repeated, and round
12 and 13 listening sets were kept, not regenerated.
- Nothing was merged into `main`, promoted, tagged or integrated into a product.
- The product repository (Twisted Tracker, `b3.1/checkpoint-5` ea44c8c) was read only and is unchanged. Candidates are
  DSP-Lab diffs on scratch copies. No product build was requested.
- No production DSP, default, heritage baseline or acceptance criterion was changed. AC-RS-7 is unchanged. No reserved
  seed or root was spent, and E-T2 was not run. The 11.6 h M2.5 run was not launched.
- **Claude implements; ChatGPT reviews independently; the owner retains final approval.** Provisional reviewer support is
  not taken as acceptance.

Validation: see section 9.

## 1. PB-008 (s2; full report `PRODUCT_TEST_TWISTED_TRACKER_08.md`)

- **The flam is mostly an artefact of round 13's slice placement.** With the product's own slicer (`detectSlices`, run
  through a DSP-Lab driver):
  - 90 % of re-chops change the peak by 0.0 dB at 0.5, 2 and 3 ms, against +4.7 to +5.2 dB with round 13's points;
  - no next hit begins within 2 ms of a slice point;
  - the carried part starts with the new hit, so it is a layering of at most 0.5-3 ms, not a second onset.
- **It cannot happen in the default slice playback,** which stops at the slice end (checked on the engine). It needs
  PLAY THRU, 9xx or a whole-loop retrigger.
- The worst cases come from slice points the product places inside a hit (36 of 159).
- Musical significance is for listening: a new product-rendered set of the 16 worst events (section 8). **No adaptive
  algorithm is proposed.** If it is heard, the fix belongs in the slicer.
- Candidates kept: 0.5, 2 (primary) and 3 ms (alternative). Neither 2 nor 3 ms is approved.

## 2. Natural termination guard (s3)

- **Implemented in the engine** (`end_guard_candidate.diff`):
  - output time, read each sample at the voice's current speed;
  - a gain after the 8/12-bit conversion;
  - decided once by `edge`;
  - never on loops;
  - no guard on notes under 4 G.
- Bit-identical when off (310 of 310).
- **Every listed limitation was measured:**
  - Pitch slides, vibrato and arpeggio, reverse, START/END: the same as a constant pitch (-49 to -54 dB at 2 ms, from
    -5 to -10 dB today).
  - C-1 to C-5: -49 to -54 dB. At C-1 this replaces round 13's -25 dB, which came from the faded copy's steps.
  - 12-bit (S950): equal to 16-bit. 8-bit (A500): clean from C-3, -25 to -34 dB at C-1/C-2.
  - Band-limited step settling: removed (CLEAN -24 → -88 dB after the end).
  - Stereo: one gain for both channels, so a clean channel is faded with a clicking one.
- **Quarter cap:** the "substantial energy change" does not occur in the engine (at most -1.4 dB). The cap still
  reshapes every blip under 8 ms, so the proposal is **no guard below 4 G**. Listening decides.
- **Slice ends:** a guard there would dip 117 of 159 seamless in-order joints, so region ends are off by default in the
  candidate.
- Thresholds stay provisional and are not binding.

## 3. Active tails (s4)

- Source review: the round 13 candidate meets the retained requirements. **One defect:** an undefined shift when the
  quick slots are 32.
- **Saturation found and characterised.** With 24 quick slots, tails are cut:
  - by the sequencer alone (400 ms fades with Mxx on more than 12 tracks);
  - by a chord of 17 or more keys on a tick where 16 tracks take over;
  - by 33 or more simultaneous keys.
- Anti-click (2-3 ms) tails never saturate from the sequencer.
- **`tail_active_candidate_r14.diff`:** 32 slots (2 x 16 tracks, the sequencer's maximum within 1 ms) and the safe mask.
  No sequencer-only case cuts; 41 or more simultaneous key notes still do. **Abrupt termination is therefore not
  eliminated universally.**
- **Worst-case cost** (per block; indicative, shared 2-CPU):
  - saturated at 48 kHz / 256: candidate 33 % of real time, today's study 21 %, study off 11 %;
  - at 192 kHz / 256: 98 %;
  - bound: 92 sample-voice renders a sample.
  Native figures belong to the next scheduled build.

## 4. Sample browser (s5)

`docs/product/BROWSER_RELEASE_DESIGN_R14.md`:
- Today every stop, pause, switch, restart and seek is a hard cut.
- Design: two preview tails, no delay, a 1 ms take-over for rapid navigation, and a retire list so a buffer is freed on
  the message thread only after its tail ends (today's immediate free would be a read after free once tails exist).
- 3 vs 5 ms from round 13's data: 5 ms provisional (stop residue -84 against -78 dB; +0.2-0.7 dB more overlap).
- Production browser unchanged.

## 5. PF-007 (s7)

`docs/product/PF_007_ENGINEERING_SPEC_R14.md`:
- The round 14 EFx table (from 1 ms; **differs from the product's spec, which starts at 0.5 ms**).
- EF0 does nothing. E30 lasts the rest of the step, fixed at its start.
- Every listed investigation has a specification.
- Saturation is validated (section 3): 32 quick slots.
- **New:** `Player::stop()` cuts sequencer voices dead. Proposal: end them over the anti-click release.
- MOD import keeps its sound; SAVE MOD leaves out E3x/EFx with a count. Separate from anti-click.

## 6. OctaMED-authentic experiment (s8; `docs/OCTAMED_AUTHENTIC_EXPERIMENT_R14.md`, `ROUND_14_OCTAMED.md`)

- **The 5-8 channel player's own source was found and read:** `pro8player.a` 6.0 (1995), with two older copies agreeing.
  It was read, not run.
- Verified from it:
  - period 227 (HQ 124) with no PAL/NTSC check: 15 625 Hz (HQ 28 604 Hz) on PAL, and the manual's figures are NTSC;
  - one mix buffer a tick;
  - no interpolation, the fraction dropped each buffer (0.2-17.6 cents flat);
  - an 8-bit wrapping pair sum;
  - one volume register per pair;
  - one-shots lose up to a buffer at the end.
- Unknown: halving rounding, volume slides on split tracks, the 7.0 player.
- The Soundstudio manual's section is still not obtained (archive copies refuse automated reading).
- **Volume A** (shared per pair): authentic for OctaMED songs; a partner track moves with its pair.
  **Volume B** (independent): keeps existing songs' mix, and costs 3.7-6.7 dB of error ratio per halving of volume.
- Neither is a default. 8CH GRIT is unchanged.
- Listening examples: A500, 8CH GRIT, OctaMED standard and HQ (K-weighted loudness matched), and A vs B (section 8).

## 7. M2 (s10-s15)

- **M2.2:** the revision 2 package is unchanged and awaits owner acceptance. No promotion.
- **M2.3:** concise answers (`docs/M2_3_CLAIM_SCOPE_REVIEW_RESPONSES_R14.md`). Resolution-cell content is distinguished
  from an independently resolved line; `model_resolved` and labelled conditional aggregates are proposed rather than
  extending R-2. Revision 1 stays the default; no calibration.
- **M2.4** (`docs/M2_4_E_T2_CLARIFICATIONS_R14.md`; exact arithmetic, no seeds or roots):
  - (23, 52): size 0.009336, power 0.9944 (all doubled), 0.0819 (one family doubled).
  - (24, 52): size 0.008053, power 0.9943.
  - Overall false rejection ≤ 0.012505.
  - **Individual families are not adequately protected** against reference-dof defects (0.19-0.26) or rare anomalies.
  - Provisional supplementary options, without extra captures:
    - B: a per-family band, which raises the reference-dof power to 0.83-0.89;
    - C: a per-family cap of 17 of 6 000;
    - combined (P1): overall 0.01257.
  - AC-RS-7 unchanged.
- **M2.5:**
  - **The family-level `--jobs` hang is fixed.** A dead worker left `Pool.map` waiting forever. The default path now uses
    `ProcessPoolExecutor.map` and stops with exit 3 and no record. The record order is unchanged.
  - Regression test M25-PAR-R14-01: FAIL before (120 s timeout), PASS after.
  - Review evidence for D1-D7 and the nine listed items (`docs/M2_5_REVIEW_EVIDENCE_R14.md`), with two new tests
    (M25-REV-R14-01, 02).
  - Scaling above 2 workers and the cross-platform hashes remain outstanding: the first needs a bigger machine, the
    second a binding run.
- **M2.6:** responses to R-1 and CQ-25-34 (`docs/M2_6_REVIEW_RESPONSES_R14.md`). Reference-only. CQ-32's ν ≥ 50 floor is
  provisional.
- **M2.7-M2.10:** programme review (`docs/M2_7_M2_10_PROGRAMME_REVIEW_R14.md`): dependencies, independent work, open
  specifications, evidence and duplication. No new milestone.

## 8. Listening files

**Not regenerated:** round 12's 61 files and round 13's 8.

**New** (every file starts and ends in digital silence; checked on GitHub through the API, section 9):

| Set | Files | Folder (pinned to the commit in section 9) |
|---|---|---|
| PB-008 flam (product engine) | 4: hard cut, 0.5, 2, 3 ms | `results/product/twisted_tracker/2026-12-10_pb008_round14/listening/` |
| OctaMED | 10: E1 and E2 x A500 / 8CH GRIT / OctaMED std / HQ; E3 volume A vs B | `results/research/octamed_r14/listening/` |

## 9. Validation, CI and expenditure

**Full regression** on a clean checkout of `72f50ed`, which contains all of round 14's tested code (later commits are
documents only):
- 3138 passed, 2 skipped, 1 xfailed (F-M2.2-C1, retained);
- validate-lab 198/198;
- config, lock and licence checks pass;
- record: `results/checkpoint21/full_regression_72f50ed.txt`.

The 31 new tests are LAB-PB008-R14-01..08, M24-ET2-R14-01..07, M25-PAR-R14-01..03, M25-REV-R14-01..02 and
LAB-OMED-R14-01..10. The two skips are round 13's:
- the shallow clone cannot reach the M2.1 baseline commit (CI runs it);
- one is a cost skip.

**CI.**
- The round's work was batched into **one push** (TASK.md s17).
- The TASK.md commit was pushed alone with `[skip ci]`.
- Round 13's last run (48440029761) finished successfully at 00:49.
- No binding run, no `[evidence]` or `[full-ci]`.
- Estimated usage and the routine run's result: section 9a.

### 9a. Routine CI result and expenditure (after the push)

- **Routine CI:** run 48449250599 (m1-core, Linux x64) on `4c3fcd3` **passed**. All steps succeeded, including the M2.1
  baseline regression. m2-statistics 48449250556 was skipped by its path filter.
- **Estimated gross usage** at list rates, before the plan's included minutes:
  - this round's one routine run: 30 Linux minutes, about **0.18 USD**;
  - no run was cancelled (round 13 lost about 0.28 USD to cancellations);
  - round 13's last run (48440029761, 22 minutes, about 0.13 USD) completed at the start of this round and is counted
    in round 13.
- **December so far:** 34.56 USD of the 60 USD budget (routine-tier view 24.57 USD). Record:
  `results/ci/ci_usage_2026-12-10b.json`.
- **Actual billed expenditure is not known here.** Account billing is not reachable from the session, and the plan's
  included allowance is not subtracted (LIM-103).
- **Listening links** checked on GitHub through the API at `4c3fcd3`:
  - the 14 new WAVs match the committed files (git blob hash and size), and each starts and ends in digital silence;
  - round 12's 61, round 13's 8 and the anticlick set's 3 are present and unchanged at the new tip.
  - Links: [PB-008 flam set](https://github.com/TwistedGenetics/DSP-Lab/tree/4c3fcd39e6cf0d1af0f0ca66b5f55af533cdbcdb/results/product/twisted_tracker/2026-12-10_pb008_round14/listening),
    [OctaMED set](https://github.com/TwistedGenetics/DSP-Lab/tree/4c3fcd39e6cf0d1af0f0ca66b5f55af533cdbcdb/results/research/octamed_r14/listening).

## Decisions requested

1. **Owner, listening:**
   - round 12 B/E1 and the blind A/B;
   - round 13's real set;
   - round 14's flam set (is the worst-case layering heard at 2-3 ms?);
   - the OctaMED E1-E3.
   Then the release length (0.5, 2 or 3 ms), and the guard length 1 or 2 ms.
2. **Owner:** M2.2 revision 2 acceptance. E-T2 permission after review. M2.5 D5 and D8. M2.6 acceptance after review.
   OctaMED: continue the authentic option? A, B or both? PAL or NTSC as the default clock?
3. **Owner / product session:**
   - the handover (`docs/product/TWISTED_TRACKER_HANDOVER_R14.md`);
   - a test-only build at the next scheduled build;
   - STOP behaviour;
   - v40.
4. **Reviewer:**
   - the end guard: the short-sample rule, region ends off, one gain for stereo;
   - 32 quick slots;
   - the browser design;
   - PF-007's table, EF0/E30, STOP and heritage gain;
   - M2.3 answers;
   - M2.4: (23, 52) or (24, 52), options A/B/C/P1/P2, the hann arm;
   - M2.5 D1-D7 and the exit code of a family that raises;
   - M2.6 R-1 and CQ table;
   - OctaMED: is reading the source enough to count these points as verified, or is an emulator run needed?
