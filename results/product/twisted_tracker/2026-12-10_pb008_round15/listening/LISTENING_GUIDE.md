# Round 15 listening pair: late slice points (PB-008, TASK.md s2 and s16)

Two files, the same re-ordered chop of a CC0 break (Sonic Pi `loop_breakbeat`), played by Twisted Tracker's own engine
(checkpoint 6) exactly as the app plays slices today: SLICE TO KEYS, each slice stops at its own end, no anti-click
study, no guard. **The only difference is where the slice points are.**

| File | Slice points |
|---|---|
| `pb008_r15_slices_A_product_points.wav` | the product's automatic slicer as it is |
| `pb008_r15_slices_B_refined_points.wav` | the same points moved back to the start of each hit's rise (DSP-Lab's candidate; 23 of 24 points move 6.5-8.3 ms earlier) |

What to listen for:
- In A, a point sits in a short dip just after the start of each hit. When the slices are played in a different order,
  each slice ends with the first few milliseconds of the hit that followed it in the recording, then the next slice
  starts. That can sound like a ghost hit, a flam or a "double" just before each new hit, and the new hit can sound
  softer at its start (its first milliseconds belong to the previous slice).
- In B, each slice starts at its hit and ends before the next one.
- Whether the earlier burst in this break is part of the hit (a two-stage attack) or a separate sound is exactly what
  listening has to decide (product test 09, section 5).

Same gain in both files (the break at 0.5 peak; peak -11.9 dBFS); not normalised per file; mono, 48 kHz, 16-bit; each
file starts and ends with 300 ms of digital silence. **Nothing has been heard by DSP-Lab.** Index:
`slice_listening_index.json`.
