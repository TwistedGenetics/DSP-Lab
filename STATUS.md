# DSP-Lab status (branch development/m2-advanced)

Checkpoint: round 15 closed at `44fb623` (2026-12-10; routine CI 48533505331 passed; regression record `results/checkpoint22/`: 3160 passed, validate-lab 198/198). Report: `docs/reports/ROUND_15_REPORT.md` (PB-008: `PRODUCT_TEST_TWISTED_TRACKER_09.md`; handover: `docs/product/TWISTED_TRACKER_HANDOVER_R15.md`, incremental to R14's). Instructions: `docs/tasks/ROUND_15.md`; round 13's restrictions (s14-16) and round 14's s1, s17-19 stand. Decisions outstanding: `docs/governance/DECISION_SHEET_R15.md`. Limitations: LIM-117.

## Now
- Round 15 closed: no uncommitted work; nothing promoted, defaulted or integrated; product repo read only (checkpoint 6, `c4ec656`). No experiment failed. Not possible here: building UADE for an OctaMED emulator reference (refused by this session's permission policy; owner decision B9), M2.5 scaling above 2 workers (2-CPU machine).

## Implemented, awaiting review
- Round 14's items (`ROUND_14_REPORT.md`): reviewed in round 15, provisionally supported where `docs/tasks/ROUND_15.md` says; none accepted.
- `round15_candidate.diff` on checkpoint 6: 32 quick slots, `tailStats()` counters, guard region switch (off) and < 4 G option, STOP study (release first; long fades end within it; delayed notes never start), `setSong` drops tails (fixes a checkpoint 6 study defect), `refineSliceOnsets`. Bit-identical when off.
- Slice-point study (correct the slicer, not the player) + A/B listening pair; browser 3 vs 5 ms model; cost matrix and native plan.
- PF-007 reconciled spec (format gate; code-42 loader hazard); OctaMED evidence status + PF-023 validation plan.
- M2.3 decision package; M2.4 final comparison (exact; no seeds); M2.5 D1-D7 evidence, exit-code audit, cross-platform comparator (not in CI); M2.6 decision table; M2.7-M2.10 citations (7 of 13).

## Outstanding (round 14 and 15 instructions)
- No release length approved (0.5 / 2 / 3 ms; 2 primary, 3 alternative; also used at STOP); flam significance; slice-point pair; guard 1 or 2 ms; `edge` thresholds and the -60 dB floor provisional, not binding; the -40 dB absolute criterion stays rejected; no adaptive or pitch-dependent release without compelling evidence. Owner samples and Simpler renders (local only; ROUND_14.md s6).
- Twisted Tracker: review of the round 15 diff (it carries round 14's 32 slots and guard rules onto checkpoint 6); test-only integration in Test Build 2, with Diagnostics lines for `tailStats()` (product UI); native measurements (product test 09 s6 matrix) at its next scheduled build, no separate build; bounded processing only if native headroom is short; pool not enlarged; 1e-5 tolerance provisional. Production browser protection off; browser 3 vs 5 ms by listening, product to repeat with the improved design. STOP experimental, not measured with effects. Saved slice points never moved.
- Abrupt tail termination not eliminated universally (keys one sample apart, about 41+ in 1 ms). Guard: notes under 4 G unprotected (documented); one gain for stereo; A500 8-bit residue at C-1/C-2; gapped slice ends.
- OctaMED / PF-023: emulator or hardware reference (B9); halving rounding, split-track slides, the 7.0 player, the Soundstudio manual; PAL provisional, NTSC kept; volume A and B both kept, neither a default; A500/A1200/A4000/8CH GRIT unchanged; no integration until validated and approved.
- PF-007: reconciled spec awaits review; v40 and SAVE MOD legacy await the owner; songs without new fades keep their playback.
- M2.2 revision 2: review and owner acceptance; no promotion. M2.3: revision 1 default; no calibration without approval. M2.4: design choice, then preregistration, then owner permission; E-T2 not run; no reserved seeds/roots; AC-RS-7 retained.
- M2.5: D1-D7 and exit code 4 (review); cross-platform hashes and round 13-15 tests on macOS/Windows at the next justified binding run; scaling above 2 workers; 11.6 h run unauthorised. M2.6 reference-only. M2.7-M2.10: no new milestones; 6 citations open.

## Waiting on
- Jamie: decision sheet A1-A6 (listening) and B1-B12 (incl. B9, building UADE for the OctaMED reference).
- ChatGPT: decision sheet C1-C13.
- Twisted Tracker session: the R15 handover; Test Build 2 (test-only) and its native measurements.

## Next (continuation)
- `/start DSP-Lab` resumes here, on `development/m2-advanced` at the round 15 checkpoint; don't repeat round 15's experiments. Wait for round 16 instructions or the reviews above; then set lengths from listening, native measurements from Test Build 2, E-T2 only after approval, a binding CI run only when cross-platform M2.5 evidence is wanted.

## Accepted
- Nothing new accepted in rounds 14-15. Earlier decisions: `docs/governance/OWNER_DECISIONS.md`; earlier rounds: `docs/reports/ROUND_8_REPORT.md` to `ROUND_14_REPORT.md`.

## Decided
- Keep the 3 ms drum retrigger correction; no 808/909 attack changes; 808/909 comparison closed unless owner testing finds a defect or new evidence requires it (OWNER-029, OWNER-030; round 14 s9, round 15 s17).
- Gate revision 1 stays the default; AC-RS-7 "count <= 9" retained; the absolute -40 dB step criterion is not universal, no binding thresholds before audibility is validated (OWNER-029, OWNER-030).
- Heritage sequencer protection off by default; heritage renders bit-identical when off; the 11.6 h M2.5 binding run is not launched (OWNER-030; round 14 s13).
- 8CH GRIT stays unchanged; an OctaMED-authentic model is a separate experiment, not a default; a fixed-duration raised-cosine release is provisionally preferred over pitch- or class-dependent ones (rounds 13-15).
- ChatGPT, round 15 (provisional): `skipUnsounded` supported; 32 slots for test-only integration; guard keeps output-time, after-quantisation, one stereo gain, no loops, region-end and heritage off; PF-007 1 ms EFx table, EF0 no-op, E30 fixed at activation, format gate preferred; PAL provisional for OctaMED; OctaMED models registered as PF-023.
