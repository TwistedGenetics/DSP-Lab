# DSP-Lab status (branch development/m2-advanced)

Checkpoint: round 16 in progress at `85c68b7` (2026-12-10; s2-s4 done, s5-s23 open; routine CI 48596594255 passed). Instructions: `docs/tasks/ROUND_16.md`; round 13's restrictions (s14-16), round 14's s1, s17-19 and round 15's instructions stand. Previous checkpoint: round 15 closed at `44fb623` (`docs/reports/ROUND_15_REPORT.md`; regression record `results/checkpoint22/`: 3160 passed, validate-lab 198/198). Decisions outstanding: `docs/governance/DECISION_SHEET_R15.md` (round 16 update). Limitations: LIM-117, LIM-118 (`TB2_NATIVE_VALIDATION_R16.md` s4).

## Now
- Round 16 s3-s4 done; no uncommitted work; nothing promoted, defaulted or integrated; product repo read only (checkpoint 7, `7657b14`). Test Build 2 shipped (`b341dba`: checkpoint 6 engine, 24 slots, none of round 15's changes); experimental work targets Test Build 3; no TB2 rebuild. Not possible here: building UADE for an OctaMED emulator reference (owner decision B9), M2.5 scaling above 2 workers (2-CPU machine).

## Implemented, awaiting review
- Round 16 s3: `docs/reports/TB2_NATIVE_VALIDATION_R16.md` (native evidence; 24 vs 32 slots kept apart; 192 kHz only extrapolated; macOS paced NEW-026 void) and `docs/product/TWISTED_TRACKER_HANDOVER_R16.md` (TB3 target, native matrix). Round 16 s4: song replacement through the product engine, LAB-PB008-R16-01..05 (`PRODUCT_TEST_TWISTED_TRACKER_10.md` s1); product test spec PB008-SR-01..05 (handover R16 s5).
- Round 14-15 items (`ROUND_14_REPORT.md`, `ROUND_15_REPORT.md`; `round15_candidate.diff` applies to checkpoint 7): provisionally supported where `docs/tasks/ROUND_16.md` says; none accepted.

## Outstanding (round 14-16 instructions)
- Round 16, open (`docs/tasks/ROUND_16.md`): s5 release candidates; s6 active-tail comparison (off / 24 / 32 slots; 2 / 3 / 400 ms; dense MIDI; saturation; 44.1-192 kHz, small/standard buffers, mean / p99 / worst, missed deadlines, max voices); s7 `refineSliceOnsets` (false preceding-event association; A vs B; new examples only for new material); s8 pre-roll (close-out recommendation if unjustified); s9 guard quarter cap vs < 4 G for short percussion + review list; s10 STOP effects-tail investigation; s11 browser ownership, retire-list saturation and fallback; s12 PF-007 code-42 hazard, namespace vs discriminator, every load/save path; s13 UADE build plan only; s14-s19 M2.2 evidence index, M2.3 CS-1..CS-8, M2.4 final comparison and preregistration candidate, M2.5 exit-status review, M2.6 table (ν ≥ 50), M2.7-M2.10 progress and 6 citations; s20 integration standards; s21 decision sheet (rest); s22-s23 CI summary, deliverables 2 and 5-20, round 16 report. Its restrictions (saved and manual slice points untouched, CHOPPAGE intact, no truncation of intentional reverb/delay tails without an approved spec, no added latency, no limiting, no installs or local computing without approval) stand.
- No release length approved (0.5 / 2 / 3 ms; 2 primary, 3 alternative; also used at STOP); flam significance; slice-point pair; guard 1 or 2 ms; `edge` thresholds and the -60 dB floor provisional, not binding; the -40 dB absolute criterion stays rejected; no adaptive or pitch-dependent release without compelling evidence. Owner samples and Simpler renders (local only; ROUND_14.md s6).
- Twisted Tracker: review of the round 15 diff (it carries round 14's 32 slots and guard rules onto checkpoint 6); test-only integration in **Test Build 3** (Test Build 2 shipped without it), with Diagnostics lines for `tailStats()` (product UI); native measurements (handover R16 s3 matrix) at its next scheduled build, no separate build; bounded processing only if native headroom is short; pool not enlarged; 1e-5 tolerance provisional. Production browser protection off; browser 3 vs 5 ms by listening, product to repeat with the improved design. STOP experimental, not measured with effects. Saved slice points never moved. C14 (new, reviewer): an instrument replaced in place leaves its tails reading the new data.
- Abrupt tail termination not eliminated universally (keys one sample apart, about 41+ in 1 ms; TB2 natively: 29 cuts at 24 slots). Guard: notes under 4 G unprotected (documented); one gain for stereo; A500 8-bit residue at C-1/C-2; gapped slice ends.
- OctaMED / PF-023: emulator or hardware reference (B9); halving rounding, split-track slides, the 7.0 player, the Soundstudio manual; PAL provisional, NTSC kept; volume A and B both kept, neither a default; A500/A1200/A4000/8CH GRIT unchanged; no integration until validated and approved.
- PF-007: reconciled spec awaits review; v40 and SAVE MOD legacy await the owner; songs without new fades keep their playback.
- M2.2 revision 2: review and owner acceptance; no promotion. M2.3: revision 1 default; no calibration without approval. M2.4: design choice, then preregistration, then owner permission; E-T2 not run; no reserved seeds/roots; AC-RS-7 retained.
- M2.5: D1-D7 and exit code 4 (review); cross-platform hashes and round 13-16 tests on macOS/Windows at the next justified binding run; scaling above 2 workers; 11.6 h run unauthorised. M2.6 reference-only. M2.7-M2.10: no new milestones; 6 citations open.

## Waiting on
- Jamie: decision sheet A1-A6 (listening) and B1-B12 (incl. B9, building UADE for the OctaMED reference).
- ChatGPT: decision sheet C1-C14.
- Twisted Tracker session: handover R16; Test Build 3 (test-only) and its native measurements.

## Next (continuation)
- `/start DSP-Lab` resumes round 16 on `development/m2-advanced` at `85c68b7`: continue `docs/tasks/ROUND_16.md` from s5; don't repeat s3-s4 or round 15's experiments. Engine tests need the driver builds (product test 09 s10: checkpoint 7, and checkpoint 7 + `round15_candidate.diff`; `DSP_LAB_TT_CP6` / `DSP_LAB_TT_C15`).

## Accepted
- Nothing new accepted in rounds 14-16. Earlier decisions: `docs/governance/OWNER_DECISIONS.md`; earlier rounds: `docs/reports/ROUND_8_REPORT.md` to `ROUND_15_REPORT.md`.

## Decided
- Keep the 3 ms drum retrigger correction; no 808/909 attack changes; 808/909 comparison closed unless owner testing finds a defect or new evidence requires it (OWNER-029, OWNER-030; round 14 s9, round 15 s17).
- Gate revision 1 stays the default; AC-RS-7 "count <= 9" retained; the absolute -40 dB step criterion is not universal, no binding thresholds before audibility is validated (OWNER-029, OWNER-030).
- Heritage sequencer protection off by default; heritage renders bit-identical when off; the 11.6 h M2.5 binding run is not launched (OWNER-030; round 14 s13).
- 8CH GRIT stays unchanged; an OctaMED-authentic model is a separate experiment, not a default; a fixed-duration raised-cosine release is provisionally preferred over pitch- or class-dependent ones (rounds 13-15).
- ChatGPT, round 15 (provisional): `skipUnsounded` supported; 32 slots for test-only integration; guard keeps output-time, after-quantisation, one stereo gain, no loops, region-end and heritage off; PF-007 1 ms EFx table, EF0 no-op, E30 fixed at activation, format gate preferred; PAL provisional for OctaMED; OctaMED models registered as PF-023.
- ChatGPT, round 16 (provisional): Test Build 2 not rebuilt, Test Build 3 is the target; `setSong` tail drop, STOP study and `refineSliceOnsets` supported for further test-only work; 32 slots still supported, pool not enlarged; P2 (M2.4) of interest only, not selected.
