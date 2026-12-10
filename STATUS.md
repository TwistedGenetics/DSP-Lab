# DSP-Lab status (branch development/m2-advanced)

Checkpoint: round 14 delivered (2026-12-10). Report: `docs/reports/ROUND_14_REPORT.md` (PB-008: `PRODUCT_TEST_TWISTED_TRACKER_08.md`; handover: `docs/product/TWISTED_TRACKER_HANDOVER_R14.md`). Instructions: `docs/tasks/ROUND_14.md` (TASK.md); round 13's restrictions (s14-16) and round 14's s17-19 stand.

## Now
- Round 14 delivered, awaiting review, listening and owner decisions. No defaults, baselines or product changed.

## Implemented, awaiting review
- PB-008: flam measured with the product's own slicer (small and rare; not possible in default slice playback); product-rendered flam listening set (4 files).
- End guard in the engine: `end_guard_candidate.diff` (output time, after 8/12-bit conversion, slides/vibrato covered, bit-identical off; region ends off; no guard below 4 G).
- Active tails: `tail_active_candidate_r14.diff` (32 quick slots, safe mask); saturation characterised; per-block worst-case cost.
- Browser release design (5 ms provisional, 3 ms alternative); PF-007 engineering specification (EF0/E30 defined; STOP finding).
- OctaMED from the player source (pro8player 6.0): periods, mixing and pair volume verified by reading; volume A/B; 10 listening files.
- M2.3 answers; M2.4 E-T2 clarifications and per-family options (exact, no seeds); M2.5 `--jobs` hang fixed with a regression test, review evidence D1-D7; M2.6 R-1/CQ-25-34 responses; M2.7-M2.10 programme review.

## Outstanding (round 14 instructions)
- No release length approved (0.5 / 2 / 3 ms); guard length 1 or 2 ms; `edge` thresholds and the -60 dB floor provisional; the -40 dB absolute criterion stays rejected. Owner samples and Simpler renders (local only).
- Twisted Tracker: native verification at its next scheduled authorised build (no redundant builds); 1e-5 tolerance provisional.
- Abrupt tail termination not eliminated universally (41+ simultaneous key notes cut, even with 32 slots).
- OctaMED: Soundstudio manual's mixing-rate section; emulator or hardware reference; halving rounding, volume slides, the 7.0 player. No integration.
- M2.2 revision 2: owner acceptance, no promotion. M2.4: E-T2 not run; no reserved seeds/roots; AC-RS-7 retained.
- M2.5: cross-platform hashes and round-13/14 tests on macOS/Windows (binding run); scaling above 2 workers; 11.6 h run not launched. M2.6 reference-only.

## Waiting on
- Jamie: listening (round 12 B/E1 and blind A/B, round 13 real set, round 14 flam set, OctaMED E1-E3); M2.2 acceptance; E-T2 permission; M2.5 D5, D8; OctaMED A/B and PAL/NTSC; STOP behaviour; samples and Simpler renders.
- ChatGPT: end guard rules, 32 slots, browser design, PF-007 table/EF0/E30/STOP; M2.3; M2.4 thresholds and options; M2.5 D1-D7; M2.6 R-1/CQ; OctaMED source-reading vs emulator.
- Twisted Tracker session: the handover; a test-only build at its next scheduled build.

## Next
- Set the release and guard lengths from listening. Native measurements once a test build exists. E-T2 after approval. A binding CI run when cross-platform M2.5 evidence is wanted.

## Accepted
- Nothing new accepted in round 14. Earlier decisions: `docs/governance/OWNER_DECISIONS.md`; earlier rounds: `docs/reports/ROUND_8_REPORT.md` to `ROUND_13_REPORT.md`.

## Decided
- Keep the 3 ms drum retrigger correction; no 808/909 attack changes; 808/909 comparison closed unless owner testing finds a defect (OWNER-029, OWNER-030; round 14 s9).
- Gate revision 1 stays the default; AC-RS-7 "count <= 9" retained (OWNER-029, OWNER-030).
- The absolute -40 dB step criterion is not universal; no binding thresholds before audibility is validated (OWNER-030).
- Heritage sequencer protection off by default; heritage renders bit-identical when off (OWNER-030).
- The 11.6 h M2.5 binding run is not launched (OWNER-030; round 14 s13).
- 8CH GRIT stays unchanged; an OctaMED-authentic model is a separate experiment (round 13, 14 instructions).
