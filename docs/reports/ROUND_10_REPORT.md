# Round 10 report: Beta 3 audio investigation, gate revision 2.1, A3 bias, AC-RS-7 brief (2026-12-09)

Follows `ROUND_9_REPORT.md`, under OWNER-028. Branch `development/m2-advanced`. Nothing was merged into `main`,
promoted, tagged or integrated into a product; the product repository was read only and is unchanged; no repository
setting was changed; no product build was requested. **Claude implements; ChatGPT reviews independently; the owner
retains final approval.**

Validation:
- **Regression on committed source** `14ecb4c`: 2935 passed, 1 skipped (a cost skip), 1 xfailed (F-M2.2-C1, strict,
  retained); validate-lab 198/198 PASS; CRLF suite the same. Record:
  `results/checkpoint19/full_regression_14ecb4c.txt`.
- **Binding CI:** run **48339549119** on `b409274` passes on Linux x64 (19 min), macOS ARM64 (15 min) and Windows x64
  (32 min, under the new 60-minute limit; 35 of 40 last round); the comparator finds them compatible. Evidence
  commit `134c007`.

## 1. Twisted Tracker Beta 3: the three owner-reported problems

Full report with commands, versions and limits: `PRODUCT_TEST_TWISTED_TRACKER_04.md`. Listening files:
`results/product/twisted_tracker/2026-12-09_beta3_release/listening/`. Offline renders from the product's engine
sources at `release/private-beta-3` (dc5f2e6), Beta 2, and seven historical versions, built on Linux. **The assistant
cannot listen; whether a measured step is the click heard is the owner's judgement.**

| Report | Finding | Intentional? |
|---|---|---|
| Click when triggering samples | The first trigger of a sample is clean (largest step -81 to -88 dB re peak in 16-bit modes; -31 to -45 dB in 8-bit modes, which is the first 8-bit level). The step appears when a sound is **cut**: a new note on the same track (-7 to -19 dB), key release (-5 to -15), the fifth held key stealing a voice (-10 to -19), stop (-5 to -15). Loop seams are clean. All 187 renders are bit-identical between Beta 2 and Beta 3, so this is not new in Beta 3 | The hard cut is classic tracker behaviour and is written as such in the source. Heritage-protected: measured, not judged |
| Transients on 808 and 909 | All 46 single hits are identical to the Beta 2 reference; every drum starts from zero. The 909 kick's leading edge is 0.07 / 0.22 / 0.31 of peak at ATTACK 0 / default / 100: it follows the control | Designed attacks, not discontinuities, on this evidence |
| Amiga 8-bit worse than before | Renders are bit-identical from v0.22 to Beta 3 (v0.25 to v0.94 changed six pair renders in level only). v0.14 to v0.22 changed level (x2) and added grit. Two properties dominate the residual: 8CH GRIT is applied after volume and pan, so quiet material is hit hardest (a -40 dBFS tone has residual +1 dB re signal; at volume 16 it is silence); 8-bit conversion truncates, leaving -54.5 dBFS of DC | Both read as deliberate character. No change recommended without an owner decision |

Native build evidence was reviewed (`PRIVATE_BETA_3.md`, `DSP_LAB_BETA_3_CROSS_PLATFORM.md`): the product's own 152
heritage renders pass on macOS and Windows within 1e-5. That is pass or fail only; the largest difference was not
recorded, and the two DSP-Lab drivers were not in that build. The cross-build tolerance stays provisional. No build
was requested.

## 2. M2.3 gate: revision 2.1 passes its experiment; revision 1 stays the default

- Revision 2.1 corrects the failure kept from round 9: with rectangular weights a claim is at best conditional and
  leaves the aggregates. Revisions 1 and 2 are unchanged and still selectable.
- E-G3 (pre-registered, one run): **PASS as registered.** Limits: T = 300 by the registered run-time clause, not
  500; for hann it equals revision 2, so the pass says little new there; a hann population declared out of scope
  before the run misses 0.13 to 0.68 of its claims.
- No switch-over. Documents: `docs/M2_3_GATE_REVISION_2_CORRECTION.md`, review package section 10.

## 3. M2.4: AC-RS-7 goes to the reviewer

`docs/M2_4_AC_RS_7_REVIEW_BRIEF.md`. From the committed records: 182 unplanned anomalies in 20 000 binding captures;
each of the twenty sets of 2000 exceeds 9. Not decided here. Engineering recommendation: keep "count <= 9" and
define "trusted" at a stricter per-capture level (alpha_T = 0.001).

## 4. M2.5: the A3 bias is real, small and understood; binding run not made

- Cause: the standard error is computed from the same power estimate, which gives the standardised error an
  expectation of about -1/sqrt(SNR W_C) (-0.027 at SNR 0.1). Confirmed by E-A3B (pre-registered, one run).
- Consequence: A3(b) as written would pass with probability 0.900 per phase, not 0.975.
- The five-hour binding experiment was **not** run. Revision 5 is proposed, not applied
  (`docs/M2_5_A3_BIAS_INVESTIGATION.md`).
- Kept on the record: E-A3B took 18.7 minutes against a 15-minute target; most captures used an in-script replica of
  the production arithmetic, equal to production on all 28 500 cross-checked captures.

## 5. Evidence and housekeeping

- `M2_COMPLETION_EVIDENCE.md` section 7a (round-10 addendum); `LIM-112`; OWNER-028 recorded.
- Windows CI job limit 40 to 60 minutes (`.github/workflows/m1-ci.yml`).
- Seeds spent this round are listed in `docs/MATHEMATICAL_CONTRACTS.md`; no reserved root was used. Failed
  experiments R5-C21-a, E6-T and E-G2 (rule G1) remain as recorded.

## 6. CI and expenditure

One binding run this round (48339549119); no other CI run. Estimated gross usage at list rates, before the plan's
included allowance (not the actual charge): December 31.14 USD of the 60 USD budget; mean binding run 0.69 USD.
Record: `results/ci/ci_usage_2026-12-09b.json`.

## Decisions requested

1. **Owner, listening:** is the click in `1_sample_cut_clicks.wav` the one heard? If so, should a short fade apply
   outside the Amiga models, or only for keyboard audition? (Heritage: owner only.)
2. **Owner:** which earlier version sounded better for Amiga 8-bit, and on what material? Should 8CH GRIT or the
   8-bit truncation change at all?
3. **Reviewer:** M2.5 Revision 5 (R5-1, R5-1', or accept the 10 % risk) before the A3 binding run.
4. **Reviewer:** AC-RS-7; gate revision 2.1 and its two scope questions.
5. **Owner (open since checkpoint 19):** accept M2.2 baseline revision 2 (recommended).
6. **Product session, next scheduled build only:** include the two DSP-Lab drivers so the native cross-build
   difference is measured.
