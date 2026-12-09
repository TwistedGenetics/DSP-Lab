# DSP-Lab status (branch development/m2-advanced)

Updated 2026-12-09 after round 12 (`37901aa`). Latest report: `docs/reports/ROUND_12_REPORT.md`.

## Now
- Round 12 closed: PB-008 product test 06, OctaMED primary evidence, M2 review work. No defaults changed.

## Open items
- PB-008 release lengths provisional (bass 3 ms, drums 0.5-1 ms, breaks none); criteria unvalidated until listening. See `docs/reports/PRODUCT_TEST_TWISTED_TRACKER_06.md`.
- Not covered by the product's study tail: key-voice take-over, samples ending away from zero.
- 808/909 2 ms raised-cosine tail not evaluated.
- Stopped on a usage limit: M2.3 review package, M2.6 acceptance package, M2.5 timing and final review package, M2.4 E-T2 (draft in `wt/m2.4-r12`, uncommitted, not run).
- Native cross-platform product measurement outstanding; 1e-5 tolerance provisional.

## Waiting on
- Jamie: listening verdict (`B_bass_retrigger` set, then blind A/B); a few own samples (local only) and Simpler renders; M2.2 baseline revision 2 acceptance (`docs/M2_2_BASELINE_REVISION_2_ACCEPTANCE.md`); 8CH GRIT decision.
- ChatGPT review: M2.4 gate validation and five answers (`docs/M2_4_TRUSTED_GATE_POWER.md`); M2.5 Revision 5 and parallel mode; M2.3 labels.
- Twisted Tracker session: next scheduled native build with the DSP-Lab drivers and a test-only release path.

## Next
- Resume the stopped M2 workstreams (limit resets 2026-12-13).
- Re-measure the product's anti-click implementation once a test build exists.

## Done recently
- Round 12: product test 06; 61 listening files verified on GitHub; production-guard race fixed (CI 48420391273 green on 3 platforms).
- Round 11: product test 05 (release study); gate scope review; M2.4 trusted-gate candidate; M2.5 Revision 5.
- Round 10: product test 04 (Beta 3 reports); gate revision 2.1; M2.5 A3 bias explained.
- Round 9: M2.4 binding run (five AC-RS-8 statements PASS); completion evidence.
- Round 8: per-drum fades evaluated; 3 ms retained.

## Decided
- Keep the 3 ms drum retrigger correction; no 808/909 attack changes (OWNER-029, OWNER-030).
- Gate revision 1 stays the default; AC-RS-7 "count <= 9" retained (OWNER-029, OWNER-030).
- The absolute -40 dB step criterion is not universal; no binding thresholds before audibility is validated (OWNER-030).
- Heritage sequencer protection off by default; heritage renders bit-identical when off (OWNER-030).
- The 11.6 h M2.5 binding run is not launched yet (OWNER-030).
