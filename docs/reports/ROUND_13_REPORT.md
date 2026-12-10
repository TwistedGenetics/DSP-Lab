# Round 13 report: one release length, the end-of-sample guard, active tails, OctaMED authenticity, M2 review packages (2026-12-10)

Follows `ROUND_12_REPORT.md`, under the round 13 instructions (TASK.md). Branch `development/m2-advanced`.
- Nothing was merged into `main`, promoted, tagged or integrated into a product.
- The product repository was read only and is unchanged. Candidate changes are DSP-Lab diffs, built on scratch copies.
- No production DSP, default or heritage baseline was changed. No repository setting was changed. No product build was
  requested.
- **Claude implements; ChatGPT reviews independently; the owner retains final approval.**

Validation:
- **Full regression** on a clean checkout of `895dd85`, which contains all of the round's tested code:
  - 3107 passed, 2 skipped, 1 xfailed (F-M2.2-C1, retained);
  - validate-lab 198/198;
  - config, lock and licence checks pass;
  - record: `results/checkpoint20/full_regression_895dd85.txt`.
  - One skip is new: the clone is shallow, so the M2.1 baseline test cannot reach commit 7349a3c. CI runs it.
- **Routine CI:** run 48436481979 on `566bd7f` passes (Linux x64).
- **No binding run this round.** The macOS and Windows coverage of the new tests is the last binding run's (48420391273,
  round 12) for unchanged code only.
- The listening-script commit `e30819e` came after the regression. It adds no tested code; its routine run is 48440029761.

## 1. PB-008 (full report: `PRODUCT_TEST_TWISTED_TRACKER_07.md`)

**Material.** Real recordings for the first time. These are CC0 samples bundled with Sonic Pi (three basses, two long
kicks, cymbal and rides, snare, kick, hat, four breakbeat loops), used locally and never committed. There are still no
owner samples and no Ableton renders.

- **One length is enough on these measures.**
  - A single fixed raised-cosine release of **2 to 3 ms** serves every class measured.
  - Conditional lengths (pitch-following, class, level gate) gain nothing on low sounds. The pitch rules do **worse**
    on bass material: 59 or 47 of 72 note-offs pass, against 72 of 72 at a fixed 2 ms. Most of the failures are tones
    at 110 and 220 Hz given too short a fade; one real bass was misjudged by its zero-crossing rate.
  - The cost of a longer release is overlap, the sum of two sounds and never a change to the new one. It is up to about
    +4 dB when a drum replaces a full-level bass, and +6 dB under a quiet hat. No limiting and no fade-in.
  - 0.5 ms keeps kick and snare peaks exactly as today, but treats a sub cut 20 to 30 dB less. Listening decides between
    0.5, 2 and 3 ms.
- **Real breaks do click.** A hard cut fails on 8 of 107 real slice points and 10 of 107 mid-sound cuts. The synthetic
  jungle set showed none. 0.5 ms removes them all.
  - At a slice point the release also carries the first milliseconds of the old loop's next hit, a short flam to listen
    for.
- **The reconstruction stands for the product.** 108 real-material events through the product's own tail: within
  -0.3 to +2.1 dB.
- **End-of-sample guard:**
  - It works in all five playback models, forward and reverse, at START/END offsets.
  - Use **output time**: a source-frame guard collapses at high pitch, to -11 dB at C-5 against -38 dB.
  - Trigger it on the **value or slope** at the end (the `edge` rule). It is the only rule of three that catches a steep
    zero-crossing ending and leaves decayed or gentle endings untouched.
  - Cap it at a quarter of the note for very short samples. Never apply it to loops.
- **Active tails** (DSP-Lab candidate diff for the product session):
  - busy-mask tracking, a 1 ms take-over fade, key-voice coverage;
  - **bit-identical to today** when nothing is taken over;
  - idle overhead removed: today +6 to 9 %, candidate within noise;
  - anti-click use: +1 to 5 % against today's +6 to 19 %.
- **Take-over:** today's take-over is a cut that clicks **worse than no release at all**: step 0.099 against a hard cut's
  0.032. The 1 ms fade gives 0.0037. A larger pool does not help at fast lines, because 400 ms at 9.8 ms needs 41 tails
  a track.
- **Key-voice take-over:** -32 dB above 5 kHz today, -52 dB with the candidate.
- **808/909:** the 2 ms raised-cosine tail is indistinguishable from the 3 ms linear correction. Paired medians are
  within 0.3 dB, including at tuning and tone extremes, and single hits are identical. **The 3 ms correction stays; no
  drum change.**
- **PF-007** (`docs/product/PF_007_REVIEW_R13.md`):
  - EFx from 1 ms (1, 2, 3, 4, 5, 8 ... 400);
  - the 1 ms take-over fade instead of larger pools;
  - bit-identical legacy MOD import;
  - SAVE MOD drops E3x/EFx and reports them;
  - songs without the commands unchanged.

## 2. OctaMED and Amiga authenticity (`docs/OCTAMED_SPLIT_CHANNEL_RESEARCH_R13.md`)

**Evidence.**
- Primary: the OctaMED V4 manual's channel-splitting pages. They confirm the pairs, which channels split in each mode,
  the shared volume register, halving on load and HQ.
- The 15 768 Hz and 28 867 Hz mixing rates come from the OctaMED Soundstudio manual's own text. It was seen in two copies
  through search indexing; neither page could be read in full.
- Derived here: the two figures are the NTSC Paula clock divided by 227 and 124. A PAL machine would mix at 15 625 Hz and
  28 604 Hz. This is not documented.

**Experimental model.** `scripts/research/octamed_split_model.py` is reference only, and 8CH GRIT is unchanged. It splits
by track count, halves 8-bit samples, mixes at the documented rate with no interpolation, and applies one volume per pair
after the mix, hard-panned.

**Measured:**
- **Low-volume distortion is the clearest difference.**
  - GRIT loses 4 to 8.5 dB of signal-to-error per halving of volume. A quiet sub at volume 16 is lost entirely.
  - The authentic model's figure does not depend on volume.
- The authentic mixing rate costs 1 to 3 dB at a sample's own rate. An octave up it costs 6 to 9 dB;
  HQ recovers 2 to 3 dB.
- A four-track song gets GRIT today. OctaMED mixes nothing in 4-channel mode, so the authentic figure is 11 to 25 dB
  better.

**Open questions:**
- Shared volume would change songs that set different volumes on paired tracks.
- PAL or NTSC.
- The mixer's interpolation and rounding, which need hardware or emulator references.

## 3. M2 (summaries: `ROUND_13_M2_3_M2_4.md`, `ROUND_13_M2_5_M2_6.md`)

| Item | Done this round | Not done |
|---|---|---|
| M2.2 | Package unchanged; hashes preserved | Owner's acceptance |
| M2.3 | Claim-scope review package (`docs/M2_3_CLAIM_SCOPE_REVIEW_PACKAGE.md`): census of 36 gated calls, LAB-NLA-008's white-noise-conditional aggregates (100 %; no verdict changes), the cell limitation stated | Calibration experiments (not authorised) |
| M2.4 | E-T2 pre-registration (`docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md`), committed before any script. Power 0.9944 exact, 0.9945 simulated. Overall false rejection <= 0.0125. Cost about 32 to 50 CPU minutes. Free law check L0 on the E-T1 record: 115 of 12 000 at q < 0.01 against 119.3 expected (p = 0.73) | E-T2 itself (awaits review and permission) |
| M2.5 | **Defect fixed:** round 12's unit mode waited forever when a worker died. It now stops with exit 3 and no record; checkpoints are checksummed and a restart resumes (M25-PAR-R13-01..05). Parallel evidence: 9 of 9 PASS; worker count, block size, order and interruption give one record hash. 16 of 16 hand mutations caught. Revision 5 review package (`docs/M2_5_REVISION_5_REVIEW_PACKAGE.md`) | Cross-platform record hashes and the round-13 tests on macOS/Windows need a binding run (not launched). Two workers gave no measurable speed-up on this shared machine; above 2 not measured. Memory about 0.4 GiB per process |
| M2.6 | Acceptance package (`docs/M2_6_ACCEPTANCE_PACKAGE.md`): reference library only, read-only check A1-A5 PASS, 283 tests pass here and on three platforms (CI 48420391273) | Acceptance itself (reviewer, then owner) |

- The E-T2 power of 0.994 holds only if all six families double. With one family doubled, it is 0.082. This is stated
  in the pre-registration.
- Revision 1 stays the default. AC-RS-7 and "count <= 9" are retained. No binding run, no reserved root, no reserved
  seed.

## 4. Model availability (TASK.md section 14)

The three workstreams stopped in round 12 by a usage limit (M2.3 and M2.6 packages; M2.5 timing and package; M2.4 E-T2) were continued on another available model (this session's), each from its committed state, without restarting completed experiments or discarding pre-registered methods or reserved evidence. The round-12 E-T2 draft had never been committed and was lost with its worktree; it was rewritten from the committed analysis and committed before any script. **Nothing remains blocked by model availability.** One session interruption (a worker restart) stopped the M2.5 agent mid-run; it resumed from its transcript and re-ran its evidence once from a clean tree.

## 5. CI and expenditure

Six routine Linux-only m1-core runs this round. Four were cancelled by newer pushes, one passed (48436481979), and one
was running at the time of writing (48440029761). No binding run, no `[evidence]` or `[full-ci]`.

**Estimated gross usage** at list rates, before the plan's included minutes: about 0.41 USD for the five completed runs
(68 Linux minutes), and about 0.13 USD more for the one still running. December so far: 34.25 USD of the 60 USD budget
(routine-tier view 24.26 USD). Record: `results/ci/ci_usage_2026-12-10.json`.

**Actual billed expenditure is not known here.** Account billing is not reachable from the session, and the plan's
included allowance is not subtracted (LIM-103).

Lesson for next round: the four cancellations cost about 0.28 USD. They came from three sessions pushing code within
minutes of each other. Batching code pushes, or one push at the end, would have avoided most of it.

## Decisions requested

1. **Owner, listening:** the round-12 bass and keyboard sets, then the blind A/B. Then round 13's new real-material set
   (break chops and a real bass, eight files: [folder, pinned to e30819e](https://github.com/TwistedGenetics/DSP-Lab/tree/e30819e6136b09c7d858296843e4f991d3dd691d/results/product/twisted_tracker/2026-12-09_pb008_round13/listening)). This sets 2 or 3 ms, or 0.5 ms.
2. **Owner:** a few of your own samples (a break that clicks, a sub) and Simpler renders of the same retriggers, if you
   can. They are used locally only.
3. **Owner:** M2.2 baseline revision 2 acceptance. The package is ready.
4. **Owner:** an OctaMED-authentic playback option as a separate experiment? 8CH GRIT stays as it is either way. Also,
   for that option, shared volume per pair or per-track volume as a documented departure.
5. **Product session (via the owner):**
   - consider `tail_active_candidate.diff`: busy mask, 1 ms take-over fade, key-voice take-over;
   - the `edge`-triggered output-time end guard (optional, off for heritage);
   - the PF-007 points: EFx from 1 ms, take-over fade, SAVE MOD drops E3x/EFx;
   - a test-only build at the next scheduled build, so that DSP-Lab can measure natively.
6. **Reviewer:**
   - M2.3: the cell scope of a `permitted` hann claim; labelled conditional aggregates, or extend R-2; `model_resolved`;
   - M2.4: approve E-T2 as registered, (23, 52) or (24, 52), and the hann arm;
   - M2.5: D1 to D7 of the Revision 5 package (R5-2, dispersion rule, pairing, clip sentence, A3/A4 before A8, unit mode and checkpoints in binding runs);
   - M2.6: R-1 and CQ-25 to CQ-34 of the acceptance package;
   - PB-008: whether the `edge` rule and the fixed-length conclusion are fit to go to listening.
7. **Owner:** permission for E-T2 (about 32 to 50 CPU minutes on the cloud machine), after review; M2.5 D5 (evaluate before A8) and D8 (machine and time for the 11.6 h A3 run); M2.6 acceptance after the reviewer.
