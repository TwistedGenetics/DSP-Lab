# Round 8 report: Stage E, M2.4 and M2.5 increment 2, per-drum fade evaluation (2026-12-08)

Follows `ROUND_7_REPORT.md`, under OWNER-026. Branch `development/m2-advanced`. Nothing was merged into `main`,
promoted, tagged or integrated into a product; the product repository was read only; no repository setting was
changed. **Claude implements; ChatGPT reviews independently; the owner retains final approval.**

Validation:
- **Final regression on committed source** `c7fdb1e`: 2792 passed, 1 skipped (a cost skip, by design), 1 xfailed (F-M2.2-C1, strict,
  retained); validate-lab 176/176 PASS; CRLF suite: the same counts. Record:
  `results/checkpoint19/full_regression_c7fdb1e.txt`.
- **Binding CI:** run **48181937094** on `56c4eb2` passes on Linux x64, macOS ARM64 and Windows x64 (validate-lab 176/176 on
  each); the comparator finds them compatible. Evidence commit `565e9a8`. First attempt.

## 1. Twisted Tracker: per-drum fades against 3 ms (full report: `PRODUCT_TEST_TWISTED_TRACKER_03.md`)

- **Recommendation for Beta 3: keep the 3 ms fade.** Do not adopt the per-drum fades as proposed.
- At factory settings the proposal works: roll peak +1.1 dB instead of +4.7 dB, attack kept, click still removed
  (2.0× against 1.9×), and it costs less processing.
- Its fade times are fitted to factory settings. With the drums' own controls moved:
  - TUNE +12: the peak advantage is nearly gone (+3.8 to +4.6 dB);
  - TUNE −12 or TONE 0: the fade's own edge reaches 3.3× the drum's attack (the product's limit is 3×) and its
    broadband edge +14.7 dB. The 3 ms fade stays at 2.1× and +4.9 dB at worst.
- A uniform shorter fade (2, 1.5, 1 ms) is not better either.
- In a full-kit pattern the two corrections peak within 0.06 of each other.
- The idea is right; it needs the fade to follow each drum's settings. That design is the product session's.
- **I cannot listen.** Seven listening files are provided for the owner to confirm or overrule the recommendation.
- The product build itself is unchanged since Checkpoint 2 (310 of 310 renders identical to it). All reference
  renders are retained.

## 2. Cross-platform validation

`docs/product/TWISTED_TRACKER_CROSS_PLATFORM_REQUEST.md` is ready for the product's next scheduled CI build: two
DSP-Lab drivers and one comparison per platform, producing two small JSON files. No separate build, no audio to move.
I have not contacted the product session; the owner passes it on when that build is due. Until then the tolerance
(1 × 10⁻⁵) stays provisional.

## 3. M2.3 Stage E (aliasing for nonlinear, quantiser and converted signals)

- Design committed before code. Declared models: polynomial waveshaper, hard clip, quantiser (both rules), ADAA1,
  oversampled device, and the **image role** for sample-rate-conversion lines.
- Image power is never counted as alias power. Stages A to D are unchanged.
- 9 new lab cases (LAB-NLA), lab now 176/176. 48 tests, 10 mutations.
- Example results: ADAA1 alias reduction predicted −6.742 dB, measured −6.745 dB; quantisation error −49 / −73 /
  −97 dB for 8 / 12 / 16 bits (reported as a characteristic).
- Withheld: clip and quantiser identification at non-coherent fundamentals; all statistics.

## 4. M2.4 resampling: production increment 2

- Fractional-delay error, latency (all four units) and round trips: interface section 2.6 complete.
- Remaining defect and heritage fixtures added; heritage fixtures are never given a defect status.
- 60 tests, 12 mutations. Increment 1's tests pass unchanged.
- Limits: one defect (N10) is caught only by a general check; a batch of unplanned bins is limited to 5 in one case.

## 5. M2.5 nonlinear DSP: production increment 2

- Intermodulation products (`analysis/imd.py`) and THD+N.
- Intermodulation line error 1.0 × 10⁻¹⁶ against exact expansions. 49 tests, 20 mutations.
- **One planned check was not run as written:** the specification refuses the pre-registered 19 + 20 kHz fixture
  because two of its colliding lines hold a tone. The two documents disagree; it needs a reviewed revision.
- The THD+N interval is unvalidated. No named IMD aggregates exist (the specification defines none).

## 6. M2.6

No new work this round. Its next steps are adoption decisions that wait for independent review.

## 7. Limits (LIM-108, LIM-110)

All of the above is validated deterministically only. No binding statistical experiment has run, no reserved seed is
spent, and the M2.4 and M2.5 modules are not yet connected to lab cases, reports or configuration.

## 8. CI and expenditure

- One run this round: the binding run 48181937094. All other validation was local.
- Estimated gross usage, December to date: $28.222 against the $60 budget (`results/ci/ci_usage_2026-12-08_2330b.json`).
  Estimates before included minutes, not actual charges.
- The Linux job took 26 minutes this time (13 to 18 before): the lab now has 176 cases and the Linux job runs them
  under several configurations. Worth watching; nothing was changed for it.

## Decisions requested from the owner

1. **Beta 3 drum correction:** keep 3 ms (recommended), after listening to the seven files; or adopt the per-drum
   fades despite the sensitivity; or ask the product session for fades that follow each drum's settings.
2. **M2.2 baseline revision 2:** accept or not (open since checkpoint 19; recommended: accept).

For independent review: Stage E design, both increment-2 notes, the M2.5 specification conflict, and the round-8
decisions in `docs/MATHEMATICAL_CONTRACTS.md`.
