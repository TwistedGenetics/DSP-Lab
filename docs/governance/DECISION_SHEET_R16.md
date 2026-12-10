# Decisions outstanding at the round 16 checkpoint (TASK.md s6)

Replaces `DECISION_SHEET_R15.md` as the one current sheet. That file is kept as the record of round 15. The decisions
are the same, except for C15 (new). They are now in TASK.md s6's four groups, and related questions are merged so
the owner is asked as few times as possible. **Nothing here is pre-decided by DSP-Lab.** Group 3 belongs to the
independent engineering reviewer and is not for the owner. Group 4 lists the implementers' own choices so that any of
them can be objected to.

Listening files: as in `DECISION_SHEET_R15.md` (rounds 12-15; links checked in the round 15 report s7). No new
listening files this round.

## 1. Owner: listening (one session covers all six)

| # | Question | Options | Files | Merged from |
|---|---|---|---|---|
| L1 | Anti-click release length: retrigger, note-off **and STOP**. While listening, note whether a loud full mix sounds quieter just after a mass retrigger (C15) | 2 ms (primary) / 3 ms / 0.5 ms | rounds 12, 13 | A1 |
| L2 | Slice points: is the 2-3 ms flam heard; do the refined points (B) sound right and better than A; is the early burst part of the hit | flam yes/no; B better / no difference / A better | round 14 flam set; round 15 pair | A2, A3 |
| L3 | End-of-sample guard length | 1 ms / 2 ms | sets above | A4 |
| L4 | Browser audition release (both equally robust with the improved design) | 3 ms / 5 ms | product test build (none yet) | A5 |
| L5 | OctaMED: pursue an authentic option; volume A or B or both; PAL or NTSC | pursue / drop; A / B / both; PAL / NTSC | OctaMED set | A6 |

s5's measurements found no difference between 2 ms and 3 ms apart from the window length (product test 10 s3), so
L1 stays a listening decision.

## 2. Owner: product, commercial and authorisation decisions (no listening)

| # | Question | Options | Depends on | Merged from |
|---|---|---|---|---|
| P1 | **Twisted Tracker Test Build 3 contents.** Checkpoint 7 already holds the round 15 candidate, test-only (`f741f1f`). Ship it in Test Build 3 test-only, including the STOP release as a test option | yes / no | reviewer C1 | B12 |
| P2 | **PF-007 file format.** v40 for songs with fades (warning and one-time v39 backup); SAVE MOD writes imported E3/EF back, or leaves them out with a count | v40 / none; write back / leave out | reviewer C6, C14 | B7, B8 |
| P3 | **Material.** Owner samples and Ableton Simpler renders, used locally only and never committed | supply / not | — | B10 |
| P4 | **M2 acceptances, after the reviewer:** M2.2 revision 2 (after C13); M2.6 R-1 (after C11); M2.6 CQ-30 noise-colour declaration per device class | accept / not yet; declare / leave LP withheld | C11, C13 | B1, B5, B6 |
| P5 | **Compute authorisations.** E-T2 run once preregistered (32-50 CPU minutes, after C9); M2.5 D5 (A3/A4 before A8); M2.5 D8, the machine for scaling above 2 workers and the binding run | yes / no; an otherwise idle machine with more cores (for example your Windows i9, run by hand, no self-hosted runner) / a binding CI run / later | C9, C10 | B2, B3, B4 |
| P6 | **OctaMED reference.** Allow DSP-Lab to build UADE (with `bencode-tools`) from source here, or supply renders made elsewhere | allow / supply / neither | — | B9 |
| P8 | **Engine acceptance profiles.** The mapping of each Twisted Tracker setting to P2, P3 or P4 (none to P1 unless declared); the product's 152 heritage renders as the immutable P2/P3 references | approve / change | reviewer C16 | TASK.md s4 (new) |
| P7 | **M2.7-M2.10 inputs.** Q10-4 target accuracies; R8-1 one attack-time convention per profile; R7-4 perceptual width (out of scope by default); R9-1 ISO 3382-1 / IEC 61260-1 conformance (needs licensed copies) | per item | — | B11 |

## 3. Independent engineering reviewer (ChatGPT; not for the owner)

C1-C15, with evidence, pinned sources, regressions, limitations, proposed acceptance criteria and blocking for each:
`docs/governance/C1_C15_REVIEW_EVIDENCE_R16.md`. New this round:
- **C15:** the release and the product's safety limiter.
- **C16:** engine-specific acceptance profiles (`docs/product/TWISTED_TRACKER_ENGINE_PROFILES_R16.md`, TASK.md s4).
- **C14:** now measured. The proposal is today's behaviour for anti-click tails; an ownership-based or data-change-only
  drop before long fades.

## 4. Software implementation (the implementers'; listed so they can be objected to)

| # | Choice | By | Note |
|---|---|---|---|
| S1 | Preservation tolerance 10⁻⁶ (float rounding is below 10⁻⁷ at these levels); window [e − 2, e + L + 2 ms] for the 64-sample band-limited step | DSP-Lab | test-only; not a product requirement |
| S2 | Driver hooks TT_BLOCKRND, TT_ALLOC (glibc interposition, with a self-test), TT_STATS, `i` modes, TT_DROPOF | DSP-Lab | DSP-Lab code only |
| S3 | `static_assert (std::atomic<int>::is_always_lock_free)` beside `tailStats()` | product session | recommended (handover R16 s6) |
| S4 | Study setters set under the engine lock if Diagnostics ever exposes them | product session | requirement for Test Build 3's Diagnostics |
| S5 | `placeInstrument` to swap (free the old data after the lock), as the other paths do | product session | pre-existing; PR-AUD-001's area |
| S6 | After C8: CS-1..CS-8 on the opt-in revision first; after C10: exit code 4 with its regression test; CQ-34's shared band only when a new band script is written | DSP-Lab | each waits for its reviewer decision |
