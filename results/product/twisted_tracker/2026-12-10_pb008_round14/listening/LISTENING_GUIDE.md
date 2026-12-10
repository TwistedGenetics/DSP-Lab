# PB-008 round 14 listening set: the slice-point "flam"

Rendered by Twisted Tracker's own engine (read-only checkout `b3.1/checkpoint-5` ea44c8c, CLEAN, 48 kHz) with its own
test-only release tail (raised cosine). Script: `scripts/product/twisted_tracker/pb008_r14_flam_listening.py`. Material:
Sonic Pi's CC0 break loops (`loop_mika`, `loop_compus`). Round 12's and round 13's sets are kept and not regenerated.

**The assistant cannot listen. Nothing here says what is audible.**

| File | Release at the slice point |
|---|---|
| `pb008_r14_flam_hard_cut.wav` | none (today) |
| `pb008_r14_flam_0p5ms.wav` | 0.5 ms |
| `pb008_r14_flam_2ms.wav` | 2 ms (the primary engineering candidate) |
| `pb008_r14_flam_3ms.wav` | 3 ms |

Each file holds the same 16 excerpts in the same order. Each excerpt is 120 ms of the break before the slice point and
250 ms after it, with 300 ms of silence between excerpts. There is no gain change. The material peaks at 0.5, so the
files peak at -12 to -8 dBFS. Every file starts and ends in digital silence.

These are the **worst** events found with the product's own slice points, not typical ones. The break plays on past its
slice (PLAY THRU), and at the slice point:

| Excerpts | What happens at the slice point |
|---|---|
| 1-8 | a different hit of the break comes in (a re-chop). The release carries the old break's next few milliseconds under it |
| 9-12 | the same slice comes in again (the break played in order). The release doubles the first milliseconds |
| 13-16 | a note-off. The release lets the first milliseconds of the old break's next part through |

What to listen for:
- Excerpts 1-8: a doubled or smeared attack ("flam") at 2 or 3 ms that is not there at the hard cut or 0.5 ms.
- Excerpts 9-12: a louder or harder attack.
- Excerpts 13-16: a tick after the note-off.

Measured on these renders: sample peak in the 10 ms after the slice point re the hard cut, in dB.

| Excerpt | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.5 ms | +2.5 | +1.5 | +1.5 | 0.0 | 0.0 | +1.5 | 0.0 | 0.0 | +6.5 | +3.3 | +3.3 | +4.3 |
| 2 ms | +7.2 | +1.6 | +1.6 | +3.6 | +3.6 | +2.5 | +2.2 | +2.2 | +6.6 | +5.4 | +5.4 | +4.3 |
| 3 ms | +7.5 | +1.6 | +1.6 | +3.8 | +3.8 | +2.7 | +2.5 | +2.5 | +6.6 | +5.5 | +5.5 | +4.3 |

Excerpts 2-3, 4-5, 7-8 and 10-11 are the same point in a loop that repeats, so they are identical pairs. In excerpts
13-16 the hard cut is silent after the cut, so a peak ratio there means nothing. Full index:
`flam_listening_index.json`.

How typical these are: in 151 slice-point events with the product's slice points, 90 % change the peak by 0.0 dB at 2 ms
(product test 08, section 1).
