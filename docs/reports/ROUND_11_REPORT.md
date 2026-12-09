# Round 11 report: outgoing voice termination, 8CH GRIT against OctaMED, M2.3 to M2.5 revisions (2026-12-09)

Follows `ROUND_10_REPORT.md`, under OWNER-029. Branch `development/m2-advanced`. Nothing was merged into `main`,
promoted, tagged or integrated into a product; the product repository was read only and is unchanged; no production
DSP was modified; no repository setting was changed; no product build was requested. **Claude implements; ChatGPT
reviews independently; the owner retains final approval.**

Validation:
- **Regression on committed source** `3bed849`: 3036 passed, 1 skipped (a cost skip), 1 xfailed (F-M2.2-C1, strict,
  retained); validate-lab 198/198 PASS; CRLF suite the same. Record:
  `results/checkpoint19/full_regression_3bed849.txt`. Both workstreams that changed `src/` ran the full suite first.
- **Binding CI:** run **48382978814** on `1fb5659` passes on Linux x64 (26 min), macOS ARM64 (11 min) and Windows x64
  (28 min, limit 60); the comparator finds them compatible. Evidence commit `79c2ea4`.

## 1. Twisted Tracker PB-008: outgoing voice termination

Full report: `PRODUCT_TEST_TWISTED_TRACKER_05.md`. Listening ladders:
`results/product/twisted_tracker/2026-12-09_anticlick/listening/`. **The assistant cannot listen.** Synthetic
material; 48 kHz; engine sources at the Beta 3 release, whose `Player.cpp` is identical at `b3.1/checkpoint-2`.

- **The measurements agree with the owner's listening.** Key release with the envelope on: the event's energy above
  2 kHz falls from +68 dB to +1 dB re the material. A new note on the same track replaces the voice, so the cut
  remains; the envelope's 5 ms attack softens the incoming drum and exposes it (bass cut by kick: +5 dB with the
  envelope off, +17 dB with it on).
- **Method.** The product has no outgoing release and was not changed. A release applied before the model's output
  filters was computed exactly from 214 families of 241 engine renders (the note removed at each sample of the
  release). In CLEAN it equals a direct gain to 1.5e-8.
- **Raised cosine, not linear:** 10 to 25 dB less energy above 2 kHz at equal duration from 1 ms.
- **Shortest effective (provisional): raised cosine 2 ms** where a note follows; **5 ms** where nothing follows.
  Below 0.5 ms neither shape works.
- **Cost:** the incoming note and its timing are untouched. Worst-phase peak in the first 5 ms: +3.4 dB at 2 ms,
  +4.2 dB at 3 ms. Rolls at 10 ms and slower: peak at most +0.9 dB (2 ms) and +2.0 dB (3 ms).
- **Interrupted tails:** the sequencer cannot interrupt a 5 ms tail (shortest tick 9.8 ms); keys and MIDI can. A
  single tail slot that drops the old tail brings the click back (up to -5 dB re peak).
- **The -40 dB step criterion is not validated as proposed:** unattainable for drums and 8-bit models, and it ranks
  linear above cosine. Proposed instead, also provisional: step no more than twice the material's own, and no more
  than +3 dB above 5 kHz.
- **Recommendations** (section 6 of the report): protect keyboard and browser audition in every model; CLEAN
  protection as a song setting; heritage smoothing optional and off by default, bit-identical when off.

## 2. Amiga: 8CH GRIT against OctaMED

Retained unchanged. Compared with published descriptions of 5 to 8 channel mode (not hardware; no product render
used as evidence of the original):

- **Matches:** halving to about 7 bits, with one or two voices in a pair.
- **Departs:** the product quantises after note volume (about 7 dB lost per halving of volume), after stereo
  narrowing (5 to 10 dB worse at the default separation than at full), and in four-track songs (the original
  four-channel mode has no software mix).
- **Not modelled:** the fixed software mixing rate.
- The volume point rests on secondary descriptions; the primary manual could not be retrieved. Owner or hardware
  confirmation is needed before any change.

## 3. Drums

3 ms retained; no attack changed. A raised-cosine 2 ms tail leaves less above 2 kHz than a linear 5 ms one and
overlaps less; proposed for measurement on the drum synth after Beta 3.

## 4. M2.3: scope of hann claims

- A hann claim is an interval for the kernel-weighted content of the line's resolution cell, not for the line alone.
- New opt-in labels (resolved / cell / conditional), called by nothing. "Resolved" means relative to the model:
  claims so labelled missed 115 of 179 with an unmodelled neighbour one bin away.
- E-G4 (pre-registered, one run): PASS, with thin evidence at 3 dB. E-G2's failure is untouched.
- Recommended for review: labelled conditional aggregates. Revision 1 remains the default.

## 5. M2.4: trusted-detection gate

- Candidate implemented opt-in: trusted at alpha_T = 0.001 per capture, one family over planned-absent and unplanned
  tests. The count criterion (9) is retained.
- Revision 5 drafted and hashed. E-T1 on unused exploratory roots: PASS as registered (15 trusted in 12 000, band
  4 to 22). Power against a doubled false rate is only 0.61.
- **No binding run.** AC-RS-7 remains unevaluated until the reviewer settles five points.

## 6. M2.5: Revision 5

- Estimator bias (essentially zero) is now separated from the bias of a standard error taken from the same capture
  (the whole effect).
- **New finding:** A3(b) cannot test the size of the standard error in any variant; A3(a) does.
- R5-2 pre-registered (error of one capture over the standard error of the next); validated on exploratory roots,
  70 of 70 checks.
- **No binding run.** Measured run time is **11.6 hours** on one worker, not five.

## 7. CI and expenditure

One binding run this round (48382978814); no other CI run. Estimated gross usage at list rates, before the plan's
included allowance (not the actual charge): December 32.34 USD of the 60 USD budget; mean binding run 0.70 USD.
Record: `results/ci/ci_usage_2026-12-09c.json`.

## Decisions requested

1. **Owner, listening:** in `2_bass_retriggered_ladder.wav`, from which example is the click gone? That sets the
   release duration and the provisional thresholds.
2. **Owner:** anti-click on keyboard and browser audition in every model (recommended)? CLEAN protection on by
   default for new songs?
3. **Owner:** is OctaMED's volume-after-mix behaviour as described? Hardware or manual evidence would settle it.
4. **Reviewer:** M2.4 gate (five points); M2.5 R5-2; M2.3 labels and conditional aggregates.
5. **Owner:** the A3 binding run is 11.6 hours, not five. Run it after review on an idle machine, or reduce it?
6. **Owner (open since checkpoint 19):** accept M2.2 baseline revision 2 (recommended).
7. **Product session, next scheduled build only:** include the two DSP-Lab drivers; build outgoing release B as a
   test-only path so DSP-Lab can measure the real implementation.
