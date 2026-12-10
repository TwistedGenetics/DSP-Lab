# Round 15 report: checkpoint 6 reviewed, the candidate on it, STOP, slice points, browser, PF-007 reconciled, M2 decision packages (2026-12-10)

Follows `ROUND_14_REPORT.md`, under the round 15 instructions (TASK.md). Branch `development/m2-advanced`, continued from
round 14's checkpoint (`3edf57f`). No completed experiment was repeated without a new reason: round 14's guard study was
re-run once, on checkpoint 6's own guard, to reconcile the two implementations. Round 12-14 listening sets were kept, not
regenerated.
- Nothing was merged into `main`, promoted, tagged or integrated into a product.
- The product repository (Twisted Tracker `b3.1/checkpoint-6`, code `c4ec656`) was read only and is unchanged. The
  product session was active today and was not interrupted. Candidates are DSP-Lab diffs on scratch copies. No product
  build was requested.
- No production DSP, default, heritage baseline or acceptance criterion was changed. AC-RS-7 is unchanged. No reserved
  seed or root was spent, and E-T2 was not run. The 11.6 h M2.5 run was not launched.
- **Claude implements; ChatGPT reviews independently; the owner retains final approval.** Provisional reviewer support is
  not taken as acceptance.

## 1. Completed work, by TASK.md section

| s | Work | Where |
|---|---|---|
| 2 | Checkpoint 6 reviewed. `skipUnsounded` verified independently (bursts bit-identical to the study off). `stopAtOnset` kept study-only. Pre-roll not proposed. **Slicer correction preferred to playback complexity**, with a candidate (`refineSliceOnsets`, new slicing only) and an A/B listening pair | product test 09 s1, s3, s5 |
| 3 | Checkpoint 6's guard reproduces round 14's reference values (310/310 bit-identical off; 294/310 within 1 dB). Region-end switch (off) and the < 4 G rule added as options. Remaining cases: the A500 residue comes from the 8-bit data; short samples under 4 G are explicitly unprotected; stereo, settling and gapped slice ends measured | product test 09 s7 |
| 4 | 32 slots put on checkpoint 6 without replacing its newer changes; saturation counters published for Diagnostics; cost matrix and native measurement plan; bounded alternatives listed for use only if native headroom is short | product test 09 s2, s3, s6 |
| 5 | 3 vs 5 ms in the same improved implementation (model): no cuts at any rate with two 1 ms take-over slots; 5 ms as robust as 3 ms | product test 09 s8 |
| 6 | STOP hard cut registered under PB-008; experimental STOP release built and validated (C1-C8: no latency, no new notes, repeated STOP, STOP/PLAY, restart, project replacement, heritage, saturation, long fades) | product test 09 s4 |
| 7 | OctaMED evidence status; PF-023 registered with a validation plan; PAL provisional; A and B kept; emulator route found but not run | `docs/OCTAMED_PF023_R15.md` |
| 8 | One reconciled PF-007 specification (format gate, code-42 loader hazard found, E30 fixed at activation, two SAVE MOD counts, v40, backups, STOP, saturation) | `docs/product/PF_007_RECONCILED_SPEC_R15.md` |
| 9 | M2.2 revision 2: unchanged, hashes and limitations kept; awaits review and the owner | — |
| 10 | M2.3 final decision package (D1-D7) and the requirements that would stop conditional measurements being read as unconditional (CS-1 to CS-8) | `docs/M2_3_CLAIM_SCOPE_DECISION_PACKAGE_R15.md` |
| 11 | M2.4 final comparison: registered design against A, B, C, P1, P2, exact (global and per-family false rejection, thresholds, power, dof defects, hann, cost) | `docs/M2_4_E_T2_FINAL_COMPARISON_R15.md` |
| 12 | M2.5 D1-D7 final evidence; exit-code and incomplete-result audit; cross-platform comparison prepared (not run) | `docs/M2_5_ACCEPTANCE_EVIDENCE_R15.md` |
| 13 | M2.6 acceptance decision table; library verified unchanged since its package | `docs/M2_6_ACCEPTANCE_DECISION_TABLE_R15.md` |
| 14 | M2.7-M2.10: independent work progressed without new milestones (7 of 13 citation records confirmed; conventions and owner inputs put in the decision sheet) | `docs/M2_7_M2_10_PROGRESS_R15.md` |
| 15 | Incremental handover for checkpoint 6 and Test Build 2 | `docs/product/TWISTED_TRACKER_HANDOVER_R15.md` |
| 16 | One decision sheet: listening (A), owner without listening (B), reviewer (C) | `docs/governance/DECISION_SHEET_R15.md` |

## 2. New evidence (the main findings)

- **Defect in checkpoint 6's tail study (verified):** a project loaded while tails sound plays the new song's data at
  the tails' old positions: +8.0 dB re the note with 400 ms tails, -25.8 dB with 2 ms. Study-only; the app is
  unaffected. Fixed in the candidate (`setSong` drops tails; LAB-PB008-R15-11).
- **`skipUnsounded` (verified):** with it, a burst of 1 to 64 keys at one sample is bit-identical to the study switched
  off. Without it, bursts stack and, at 40 keys, still cut (24 slots: 4 cuts; 32 slots: 0).
- **STOP (verified):** today's hard cut is a step of +36 dB re the sound's own (sub bass); a 2 ms release leaves +3.0 dB
  and 3 ms +1.0 dB, with the output before STOP bit-identical, no pending note started and nothing after the release
  but settling. A 400 ms creative fade that played on for 400 ms after STOP now ends within 3 ms. A defect in the
  candidate's first version (release after the channel reset) was found by measurement and fixed before publishing
  (LAB-PB008-R15-12).
- **Late slice points (verified mechanism; musical reading unknown):** the slicer's 1 dB walk-back stops in the dip of a
  two-stage hit. In re-ordered default slice playback this puts a ghost of the next hit at the end of 74 of 155 slices,
  leading the new hit by about 8 ms. It also takes a median -3.8 dB of each moved hit's first 20 ms away from it. No
  release, `stopAtOnset` or pre-roll up to 3 ms removes a ghost that is inside the slice; correcting the points does.
  The C++ candidate and the Python reference agree on all 163 points.
- **PF-007 loader hazard (verified by code reading; consequence inferred):** today's three cell loaders set a command
  code ≥ 42 to 0, and two keep the parameter. The proposed inert legacy code 42 would play as an arpeggio in any loader
  path not raised with it.
- **Cost (indicative):** every tail busy at 192 kHz averages about 51 % of real time on the shared machine (14 % with the
  study off); with key floods 84-85 %, and blocks miss their deadlines. Native measurement decides.
- **Browser (model):** the improved design removes every cut down to 0.5 ms switching; the two lengths then differ only
  in end residue and overlap.
- **M2.4 (exact):** only the L3x band protects one family against a reference-dof defect (0.83-0.89, against 0.19-0.26
  registered); only the cap moves tail-only inflation (× 3: 0.66). P2 keeps the global bound (0.012015) below the
  registered 0.012505.
- **M2.5 (code reading):** exit code 1 means FAIL, STOPPED or a crash; only the record tells them apart. No record is
  ever written by an incomplete run.

## 3. Unresolved limitations

LIM-117 (new; summary): nothing heard; no native figures; saturation still cuts for keys one sample apart; STOP not
measured with effects; slice correction rule needs listening for two-stage onsets; very short samples unprotected under
the < 4 G rule; A500 8-bit residue; browser is a model; no OctaMED emulator reference (the build was not permitted
here); E-T2 not run; M2.5 cross-platform evidence needs a binding run; 6 citations unconfirmed. LIM-101 to LIM-116 stand.

## 4. Decisions requiring approval

All in `docs/governance/DECISION_SHEET_R15.md`:
- **Owner, listening (A1-A6):** release length 2 / 3 / 0.5 ms (also used at STOP); the flam; **the late slice-point
  pair (new)**; guard 1 / 2 ms; browser 3 / 5 ms; OctaMED.
- **Owner, other (B1-B12):** M2.2 revision 2; E-T2 permission once preregistered; M2.5 D5 and D8; M2.6 R-1 and CQ-30;
  PF-007 v40 and SAVE MOD legacy; **permission to build UADE for an OctaMED emulator reference (new)**; samples and
  Simpler renders; M2.7-M2.10 inputs; STOP behaviour and the round 15 diff in Test Build 2.
- **Reviewer (C1-C13):** the candidate; the < 4 G rule; the browser requirements; the bounded alternatives; PF-007;
  OctaMED evidence; M2.3, M2.4, M2.5 (incl. exit code 4), M2.6; contract conventions; M2.2.

## 5. Twisted Tracker coordination

The handover is incremental. One diff carries everything for Test Build 2, test-only. No separate native build for
DSP-Lab. Production keeps every experimental path disabled. The product session's own GUI corrections (PG-016 to
PG-019) are untouched.

## 6. Validation

**Tests added (25):** LAB-PB008-R15-01..13, M24-ET2-R15-01..06 and M25-XPL-R15-01..06. Three of the 13 PB-008 tests
render through the product engine and skip without the driver builds (locally: 13 of 13 pass with them). Hand mutations: three of the
M2.5 comparator (each caught).

**Full regression:** section 6a.

**CI.**
- The TASK.md commit was pushed alone with `[skip ci]`.
- The round's work is batched into one push (TASK.md s17).
- No binding run, no `[evidence]`, no `[full-ci]`, no workflow change.
- Usage: section 6b.

### 6a. Full regression (local, clean worktree)

On a clean checkout of `0683253`, which holds all of round 15's tested code (later commits are documents and results):
- **3160 passed**, 5 skipped, 1 xfailed (F-M2.2-C1, retained), 12 min 28 s;
- **validate-lab 198/198**; config, lock and licence checks pass;
- record: `results/checkpoint22/full_regression_0683253.txt`.

The skips: round 13's two (the shallow clone cannot reach the M2.1 baseline commit, which CI runs; one cost skip) and
the three PB-008 engine tests, which need the product driver builds (they pass locally with them).

### 6b. Routine CI result and expenditure (after the push)

- **Routine CI:** run 48533505331 (m1-core, Linux x64) on `33fcc5f` **passed** (18 min). All steps succeeded, including
  the M2.1 baseline regression that the shallow local clone skips. m2-statistics 48533505355 was skipped by its path
  filter. Cross-platform and evidence jobs were skipped, as for every routine push.
- **Estimated gross usage** at list rates, before the plan's included minutes:
  - this round's one routine run: 19 Linux minutes, about **0.11 USD**;
  - no run was cancelled; the TASK.md push was `[skip ci]`.
- **December so far:** 34.67 USD of the 60 USD budget (routine-tier view 24.69 USD). Record:
  `results/ci/ci_usage_2026-12-10c.json`.
- **Actual billed expenditure is not known here.** Account billing is not reachable from the session, and the plan's
  included allowance is not subtracted (LIM-103).

## 7. Listening links

Checked through the GitHub API at the pushed commit `33fcc5f`: **all 88 listening WAVs on GitHub match the committed
files (git blob hash and size)**: round 12's 61, round 13's 8, round 14's 4 (flam) and 10 (OctaMED), the anticlick set's
3, and round 15's 2 (new). Round 15's two files start and end in 300 ms of digital silence (checked sample by sample).

- [Round 12: bass and keyboard examples, B/E1, blind A/B](https://github.com/TwistedGenetics/DSP-Lab/tree/33fcc5f44938d9a8590111ef4c4136248cfe0b5c/results/product/twisted_tracker/2026-12-09_pb008_round12/listening)
- [Round 13: real material](https://github.com/TwistedGenetics/DSP-Lab/tree/33fcc5f44938d9a8590111ef4c4136248cfe0b5c/results/product/twisted_tracker/2026-12-09_pb008_round13/listening)
- [Round 14: flam comparisons](https://github.com/TwistedGenetics/DSP-Lab/tree/33fcc5f44938d9a8590111ef4c4136248cfe0b5c/results/product/twisted_tracker/2026-12-10_pb008_round14/listening)
- [Round 14: OctaMED comparisons](https://github.com/TwistedGenetics/DSP-Lab/tree/33fcc5f44938d9a8590111ef4c4136248cfe0b5c/results/research/octamed_r14/listening)
- [Round 15: late slice points A/B (new)](https://github.com/TwistedGenetics/DSP-Lab/tree/33fcc5f44938d9a8590111ef4c4136248cfe0b5c/results/product/twisted_tracker/2026-12-10_pb008_round15/listening)
