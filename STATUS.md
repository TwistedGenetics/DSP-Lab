# DSP-Lab status (branch development/m2-advanced)

Checkpoint: round 13 closed at `10b434a` (2026-12-10). Report: `docs/reports/ROUND_13_REPORT.md` (PB-008: `PRODUCT_TEST_TWISTED_TRACKER_07.md`). Instructions: `docs/tasks/ROUND_13.md`; its restrictions (s14-16: no workstation interference, Music Production Protection kept, existing infrastructure only, CI minimised, estimated vs billed reported) stand.

## Now
- Round 13 delivered. Everything is waiting on review, listening or owner decisions. No defaults, baselines or product changed.

## Implemented, awaiting review
- PB-008: one fixed raised cosine of 2-3 ms fits all material; conditional lengths not justified. Real breaks click on about 8 % of hard cuts; 0.5 ms or more fixes them. New real-material listening set (8 files).
- End guard (experimental): output time, `edge` trigger, capped at a quarter of the note, never on loops. Active-tail candidate (`scripts/product/twisted_tracker/tail_active_candidate.diff`): idle cost removed, 1 ms take-over fade, key-voice take-over; bit-identical when nothing is taken over.
- 808/909: 2 ms raised cosine measures the same as the 3 ms correction. PF-007 review: `docs/product/PF_007_REVIEW_R13.md`. OctaMED experimental model and research: `docs/OCTAMED_SPLIT_CHANNEL_RESEARCH_R13.md`.
- M2.3 claim-scope package; M2.4 E-T2 pre-registration and L0 law check; M2.5 hang fix, evidence 9/9, Revision 5 package; M2.6 acceptance package.

## Outstanding (round 13 instructions)
- No release duration approved before listening. Relative click criteria provisional; the -40 dB absolute criterion stays rejected. Ableton Simpler comparison; owner samples (local only).
- Twisted Tracker: coordinate the candidate, end guard and PF-007 points; native measurements at its next scheduled authorised build (no redundant builds); 1e-5 tolerance provisional.
- End guard under moving pitch; guard order inside 8- and 12-bit models.
- OctaMED: Soundstudio manual's mixing-rate page in full; PAL or NTSC; emulator or hardware references. No integration before authenticity and compatibility review.
- M2.2 revision 2: formal acceptance pending review and owner approval; no automatic promotion. M2.4: E-T2 not run; no binding experiment or reserved roots before approval; AC-RS-7 retained.
- M2.5: cross-platform record hashes and round-13 tests on macOS/Windows (need a binding run); scaling above 2 workers; family-level `--jobs` hang (default path); 11.6 h run not launched. M2.6: reference-only until review and approval.

## Waiting on
- Jamie: listening (round 12 B/E1 sets and blind A/B, then round 13 real set); samples and Simpler renders; M2.2 acceptance; OctaMED-authentic option yes/no; E-T2 permission; M2.5 D5 and D8.
- ChatGPT: M2.3 package; E-T2 (23, 52) or (24, 52) and the hann arm; M2.5 D1-D7; M2.6 R-1, CQ-25-34; PB-008 conclusions and the `edge` rule; PF-007 review.
- Twisted Tracker session: the candidate, and a test-only build at its next scheduled build.

## Next
- Set the release length from listening. Re-measure natively once a test build exists. E-T2 after approval. A binding CI run when cross-platform M2.5 evidence is wanted.

## Accepted
- Nothing new from ChatGPT or Jamie since round 12. Earlier decisions: `docs/governance/OWNER_DECISIONS.md`; earlier rounds' work: `docs/reports/ROUND_8_REPORT.md` to `ROUND_12_REPORT.md`.

## Decided
- Keep the 3 ms drum retrigger correction; no 808/909 attack changes (OWNER-029, OWNER-030; round 13 instruction).
- Gate revision 1 stays the default; AC-RS-7 "count <= 9" retained (OWNER-029, OWNER-030).
- The absolute -40 dB step criterion is not universal; no binding thresholds before audibility is validated (OWNER-030).
- Heritage sequencer protection off by default; heritage renders bit-identical when off (OWNER-030).
- The 11.6 h M2.5 binding run is not launched yet (OWNER-030; round 13 instruction).
- 8CH GRIT stays unchanged; an OctaMED-authentic model is a separate experiment (round 13 instruction).
