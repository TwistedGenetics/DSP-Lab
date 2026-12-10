# Decisions outstanding after round 15 (TASK.md section 16)

**Superseded by `DECISION_SHEET_R16.md` at the round 16 checkpoint (four groups, C15 added). Round 16 update (2026-12-10):** Test Build 2 has shipped (`1.01.0-beta.3.1-test.2`, checkpoint 6 engine, 24 slots); experimental integrations now target the next authorised build, Test Build 3. New: C14. Native evidence: `docs/reports/TB2_NATIVE_VALIDATION_R16.md`. The rest of the sheet is unchanged until the round 16 checkpoint.

One sheet for everything genuinely open. **Part A needs listening. Part B is the owner's to decide without listening.
Part C belongs to the independent engineering reviewer (and, for conventions, the integration authority) and is listed
only so it is not lost: the owner is not asked to approve it.** Nothing is pre-decided by DSP-Lab.

Listening files (each starts and ends in silence; links pinned to the round 15 commit and checked through the GitHub API,
round 15 report s7):

| Set | Folder |
|---|---|
| Round 12: bass and keyboard examples, B/E1 and the blind A/B (61 files) | `results/product/twisted_tracker/2026-12-09_pb008_round12/listening/` |
| Round 13: real material (8) | `results/product/twisted_tracker/2026-12-09_pb008_round13/listening/` |
| Round 14: flam comparisons (4) | `results/product/twisted_tracker/2026-12-10_pb008_round14/listening/` |
| Round 14: OctaMED E1-E3 (10) | `results/research/octamed_r14/listening/` |
| **Round 15: late slice points A/B (2, new)** | `results/product/twisted_tracker/2026-12-10_pb008_round15/listening/` |

## A. Owner: decisions that need listening

| # | Question | Options | Files |
|---|---|---|---|
| A1 | Anti-click release length (retrigger, note-off, and now STOP) | 2 ms (primary), 3 ms (alternative), 0.5 ms (comparison) | round 12, round 13 |
| A2 | Is the slice-point flam heard at 2-3 ms in the worst cases? | yes / no | round 14 flam set |
| A3 | Late slice points: does B (refined points) sound right, and better than A? Is the earlier burst part of the hit? | B better / no difference / A better | **round 15 pair** |
| A4 | End-of-sample guard length | 1 ms / 2 ms | the sets above, as round 14 asked |
| A5 | Browser audition release | 3 ms / 5 ms (with the improved design both are equally robust; 5 ms ends cleaner, 3 ms overlaps less when navigating fast) | none yet: product test build |
| A6 | OctaMED E1-E3: is an authentic option worth pursuing; volume A (authentic shared) or B (independent), or both as options; PAL or NTSC (PAL provisional) | pursue / drop; A / B / both; PAL / NTSC | OctaMED set |

## B. Owner: decisions that do not need listening

| # | Question | Options | Source |
|---|---|---|---|
| B1 | M2.2 revision 2 acceptance | accept / not yet | M2.2 package (unchanged) |
| B2 | E-T2: permission to run once its final design is preregistered (about 32-50 CPU minutes) | yes / no | `M2_4_E_T2_FINAL_COMPARISON_R15.md` s9 |
| B3 | M2.5 D5: evaluate A3 and A4 before A8 | yes / no | `M2_5_ACCEPTANCE_EVIDENCE_R15.md` |
| B4 | M2.5 D8: the machine for scaling above 2 workers and for the binding run | an idle machine with more cores / a binding CI run / later | the same |
| B5 | M2.6 R-1: accept the reference library (bounded, reference-only), after the reviewer's recommendation | accept / not yet | `M2_6_ACCEPTANCE_DECISION_TABLE_R15.md` |
| B6 | M2.6 CQ-30: declare the worst-case noise colour per device class (licenses LP) | declare / leave LP withheld | the same |
| B7 | PF-007: song format v40 for songs with fades (with the warning and the one-time v39 backup) | v40 / no format change | `PF_007_RECONCILED_SPEC_R15.md` s6 |
| B8 | PF-007: SAVE MOD writes imported E3 / EF back, or leaves them out with a count | write back / leave out | the same |
| B9 | OctaMED evidence: allow DSP-Lab to build UADE (and its `bencode-tools` dependency) from source to obtain an emulator reference, or supply renders made elsewhere | allow / supply / neither | `OCTAMED_PF023_R15.md` s4 |
| B10 | Owner samples and Ableton Simpler renders (used locally only, never committed) | supply / not | round 14 s6 priorities |
| B11 | M2.10 Q10-4: target accuracies and coverage criteria per profile; M2.8 R8-1: one attack-time convention per profile; M2.7 R7-4: perceptual width out of scope (default); M2.9 R9-1: ISO 3382-1 / IEC 61260-1 conformance (needs licensed copies) | per item | `M2_7_M2_10_PROGRESS_R15.md` |
| B12 | Twisted Tracker: STOP behaviour (the anti-click release on STOP, test-only now), and including round 15's diff in **Test Build 3** (round 16: Test Build 2 shipped at `b341dba` without it; no rebuild) | yes / no | `TWISTED_TRACKER_HANDOVER_R15.md` |

## C. Reviewer (not for the owner)

| # | Item | Source |
|---|---|---|
| C1 | Round 15 candidate: 32 slots on checkpoint 6, `tailStats`, the guard's region switch and short rule, the STOP study (release order, long fades shortened, `sounded` required), `setSong` dropping tails, `refineSliceOnsets`'s rule | product test 09 |
| C2 | `skipUnsounded` into the candidate; `stopAtOnset` study-only; pre-roll not proposed | product test 09 s1, s5 |
| C3 | The < 4 G rule against the quarter cap (very short samples left unprotected); the `edge` thresholds stay provisional | product test 09 s7 |
| C4 | Browser: the improved design's requirements (ownership moves with a take-over; 5 retire entries) | product test 09 s8 |
| C5 | Bounded processing alternatives, only if native headroom is insufficient | product test 09 s6 |
| C6 | PF-007 reconciled spec: format gate replacing removal; the code-42 loader requirements; E30 fixed at activation (Bxx/Dxx do not shorten it); heritage fade gain unquantised | `PF_007_RECONCILED_SPEC_R15.md` |
| C7 | OctaMED: is reading the source enough for the points marked VERIFIED, pending an emulator | `OCTAMED_PF023_R15.md` |
| C8 | M2.3 D1-D7 and requirements CS-1 to CS-8 | `M2_3_CLAIM_SCOPE_DECISION_PACKAGE_R15.md` |
| C9 | M2.4: registered, A, B, C, P1 or P2; the hann arm; clarifications 4a-4c | `M2_4_E_T2_FINAL_COMPARISON_R15.md` |
| C10 | M2.5 D1-D4, D6, D7; exit code 4 for a crash or keep 1 | `M2_5_ACCEPTANCE_EVIDENCE_R15.md` |
| C11 | M2.6 R-1 recommendation; CQ-25 to CQ-34 (provisional ν ≥ 50 floor) | `M2_6_ACCEPTANCE_DECISION_TABLE_R15.md` |
| C12 | Integration authority: contract conventions Q7-1 to Q9-2, Q10-1 to Q10-3 (proposals in each M2.7-M2.10 plan's s8-9) | `M2_7_M2_10_RESEARCH_INDEX.md` |
| C13 | M2.2 revision 2: the independent review before the owner's acceptance | M2.2 package |
| C14 | (round 16) An instrument replaced in place (undo of an instrument step, SynthPage/editor/MIDI-out replace, Akai receive, STRETCH) leaves its tails reading the new data, as its voices already do: drop that instrument's tails there (`dropTailsOf`), or keep today's behaviour | product test 10 s1 |
