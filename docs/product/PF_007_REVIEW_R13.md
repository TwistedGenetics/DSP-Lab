# PF-007 (EFx / E3x per-step fade-out): DSP-Lab review for the specification, round 13 (2026-12-10)

For independent review. Reviews the product's `docs/engineering/PF_007_FADE_COMMAND_SPEC.md` (checkpoint 4, b20bb52), read
only. Nothing is implemented in the product; nothing here approves implementation. The measurements are in product test
07 (`docs/reports/PRODUCT_TEST_TWISTED_TRACKER_07.md`, sections 2 and 4).

## 1. Keep the two things apart

| | Automatic anti-click (PB-008) | Creative fade (PF-007) |
|---|---|---|
| Written in the song | Never | Yes, on the step |
| When it acts | Every cut or replacement, when the setting is on | Only where written |
| Length | One fixed length, about 2-3 ms (listening decides) | 1-400 ms (EFx) or 1-15 ticks (E3x) |
| Heritage models | Off by default; heritage renders bit-identical when off | Allowed as a written musical choice |
| Shape | Raised cosine | Raised cosine up to about 5 ms by these data; longer is a musical choice |

They share the preallocated tail mechanism and nothing else. The spec says the same; DSP-Lab agrees.

## 2. The EFx table: start at 1 ms

The spec's table starts at 0.5 ms. At 0.5 ms a sub-bass cut keeps about 22 dB more energy above 5 kHz than at 2 ms:
sub note-off medians -50 dB against -72 dB re the note.

Proposed table (x -> ms): 1 = 1, 2 = 2, 3 = 3, 4 = 4, 5 = 5, 6 = 8, 7 = 12, 8 = 20, 9 = 30, A = 50, B = 75, C = 100,
D = 150, E = 250, F = 400.
- The first five are the anti-click range measured in rounds 12 and 13 (1, 2, 3, 4 and 5 ms).
- The rest are the spec's own values.
- 0.5 ms is dropped. 4 ms is added because the round-13 data put the best single length at 2-3 ms, with 4 ms as the next
  candidate.

## 3. Long fades and consecutive triggers

**Today's take-over cuts dead and clicks worse than no release at all.** Measured in product test 07, section 4: four
tracks, a note every 9.8 ms, 1 624 take-overs. Largest step at a note:

| Fade | Today's study code | 1 ms take-over fade (candidate) | No release at all (hard cut) |
|---|---|---|---|
| 30 ms | 0.027 | 0.0011 | 0.032 |
| 100 ms | 0.090 | 0.0034 | 0.032 |
| 400 ms | 0.099 | 0.0037 | 0.032 |

Figures for the looped sub. With a decaying hit: 0.068, 0.0042 and 0.061 at 400 ms.

**Larger pool or bounded take-over?**
- A fade of length F at a line spacing T needs F/T tails per track. At 400 ms and 9.8 ms that is 41 a track, and 820 for
  20 voices, every one of which may be rendering at once.
- A third tail a track removed 4 of 1 624 take-overs.
- **Recommendation:** keep two tails a track and make the take-over a 1 ms raised-cosine fade. That is the spec's own
  promise ("takes over the older one with a 1 ms fade"); today's study code does not do it yet.
- DSP-Lab's candidate does it with 24 shared quick slots. It never cut a take-over in these tests, and it is bit-identical
  to today when nothing is taken over. Diff: `scripts/product/twisted_tracker/tail_active_candidate.diff`.

**Build-up.**
- Many overlapping long fades add level; that is what the user wrote.
- In these tests peak level was the same with and without the fade (in-phase retriggers).
- With different material, the sum of up to two tails a track plus the new note is the bound, as the spec says.

## 4. Envelope and other commands

The spec's rules are clear and DSP-Lab has no objection:
- whichever reaches silence first, the fade or the envelope's release;
- ECx and C00 win at their tick;
- EDx delays the fade with the note;
- no fade-in;
- no timing change.

Add a measured test: a release still running when the fade ends must end at the fade's end, with no step. The fade's
gain reaches about 0 there.

## 5. Import and export

| Case | Requirement | Test |
|---|---|---|
| ProTracker MOD import containing E3x (glissando) or EFx (invert loop) | Must play exactly as today. Use the "fade commands" marker, or clean the commands at import | Render bit-identical to the current build |
| MED/OctaMED import | Already writes neither (spec section 7) | Existing import tests unchanged |
| SAVE MOD | Must drop E3x and EFx. EFx would be read as invert loop, which **rewrites sample data** on a real Amiga | Exported file contains no E3/EF; the "effects left out" note names them |
| Unsupported effects | Reported to the user, not silently dropped | The note lists each dropped command and its count |
| Songs without the commands | Bit-identical in every model | The 152 heritage renders plus a new set with the commands absent |
| Heritage playback | Changes only where the user writes a fade | Heritage renders with the command absent: bit-identical |

## 6. Questions for the reviewer and the owner

1. The EFx table in section 2 (from 1 ms, 4 ms added, 0.5 ms dropped).
2. The 1 ms take-over fade with two tails a track (recommended), or larger pools (not recommended: no gain at fast lines).
3. The long-fade shape. Proposal unchanged: raised cosine throughout in the first version.
4. The import marker, or a clean-up at import (the spec's open point).
