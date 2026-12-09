# Round 9 report: gate validation, M2.4 binding run, M2.5 integration, completion evidence (2026-12-09)

Follows `ROUND_8_REPORT.md`, under OWNER-027. Branch `development/m2-advanced`. Nothing was merged into `main`,
promoted, tagged or integrated into a product; the product repository was read only; no repository setting was
changed. **Claude implements; ChatGPT reviews independently; the owner retains final approval.**

Validation:
- **Final regression on committed source** `a537d1b`: 2875 passed, 1 skipped (a cost skip), 1 xfailed (F-M2.2-C1,
  strict, retained); validate-lab 198/198 PASS; CRLF suite the same. Record:
  `results/checkpoint19/full_regression_a537d1b.txt`.
- **A first regression on the merged head failed one test.** Two new M2.4 lab cases had identifiers the report schema
  rejects. The workstream had not run the full suite. Fixed (`a537d1b`) with a fast guard test, then rerun in full.
- **Binding CI:** run **48205530198** on `419edde` passes on Linux x64, macOS ARM64 and Windows x64; the comparator
  finds them compatible. Evidence commit `1c47cc7`.

## 1. Drum correction and cross-platform measurement

- OWNER-027 recorded: 3 ms stays the Beta 3 candidate subject to the owner's listening; fixed per-drum fades not
  recommended; adaptive fades deferred until after Beta 3. No further drum work was done.
- The product session had written six questions for DSP-Lab (its Checkpoint 4). All are answered from product
  test 03 in `docs/product/TWISTED_TRACKER_DRUM_SUBMISSION_RESPONSE.md`.
- **Cross-platform:** the product's Checkpoint 4 states that no native build has run for Beta 3 and that one is
  planned for the release candidate. `TWISTED_TRACKER_CROSS_PLATFORM_REQUEST.md` waits for that build. Nothing was
  triggered. The tolerance stays provisional.

## 2. M2.3 measurement gate: validated, with one failure

- **E-G2 (pre-registered, one run) FAILED as registered**, on one of 38 judged cases: rectangular weighting with an
  unmodelled neighbour as strong as the target at 2.5 bins (46 of 465 intervals missed; tolerance 40).
- The two reporting rules held without exception: nothing reported as absent, every non-detection with its limit.
- Against strong unmodelled neighbours revision 1 stated 3956 intervals and missed 2439; revision 2 withheld all
  4000.
- **Decision:** revision 2 does not become the default on this result. It is available as an explicit option in the
  entry point; the default and all existing outputs are unchanged.
- Review package for the independent reviewer: `docs/M2_3_GATE_REVIEW_PACKAGE.md`.

## 3. M2.4 resampling: integrated; binding run made

- 16 lab cases (LAB-RS); pre-registration Revision 4 (insertions only; no threshold, α, n or family changed).
- **Binding run, made once on a clean tree after the regression and CI (443 s): all five runnable statistical
  statements pass on the held-out roots.**

| Statement (n = 2000) | Held-out count | Pre-registered band |
|---|---|---|
| Line interval coverage | 1896 | 1874 to 1924 |
| Detection at 6 dB | 442 | 394 to 517 |
| Detection at 9 dB | 1300 | 1230 to 1371 |
| Detection at 12 dB | 1953 | 1932 to 1975 |
| Detection at 15 dB | 2000 | 1999 to 2000 |

- **This is not a pass of the criterion.** AC-RS-8 stays "unevaluated (partial)": latency and ripple coverage do not
  exist yet. AC-RS-10 is not runnable.
- **AC-RS-7 is not runnable and would fail as written:** about 1 % of captures carry an unexplained component by
  design of the configuration, against a rule of at most 9 in 2000. The criterion needs a reviewed revision.

## 4. M2.5 nonlinear DSP: conflict resolved, integrated; binding run not made

- **19 + 20 kHz conflict resolved before any binding experiment, as instructed:** the refusal rule stands; at 48 kHz
  the pair is measured at order 3, where no tone shares a bin with another product. Nothing had been evaluated
  against the fixture.
- 6 lab cases (LAB-NL); pre-registration Revision 4; binding harness with rehearsals.
- **The binding experiment was not run. No reserved M2.5 root is spent.** Reasons:
  1. its pre-registered gate (A8) cannot be run yet;
  2. Revision 4 fixes parameters the earlier text left open; the reviewer should confirm them first;
  3. a reduced rehearsal shows a possible bias in one case (t = −2.17 and −2.77); if real, one statement fails at
     full size;
  4. the full run is about five hours.

## 5. M2.6

- **E6-T2 passed** (48 cells, 10 000 trials each): the phase interval with an estimated noise scale is validated as
  a reference. The earlier failed experiment (E6-T) stays recorded as failed.

## 6. Completion evidence

`docs/reports/M2_COMPLETION_EVIDENCE.md`: per milestone, what was required, what exists, how it was validated, what
is not done, and what an acceptance decision could cover today. In short:

| Milestone | Acceptable today? (engineering view) |
|---|---|
| M2.2 | Yes, bounded; the owner's acceptance is outstanding |
| M2.3 | Not as complete; Stages A to E could be accepted as candidates under gate revision 1 |
| M2.4 | No: two criteria not runnable, one cannot yet pass |
| M2.5 | No: six criteria not runnable; binding run deferred |
| M2.6 | Yes, as a reference library with stated limits |

## 7. CI and expenditure

- One run this round (48205530198). Estimated gross usage, December to date: $29.70 against the $60 budget
  (`results/ci/ci_usage_2026-12-09.json`). Estimates before included minutes, not actual charges.
- **The Windows job took 35 of its 40 allowed minutes.** The lab has grown to 198 cases. One more increment will
  time it out. The limit is a line in the workflow file; raising it or trimming the slowest new cases is needed with
  the next code push.

## Decisions requested

1. **M2.5 binding experiment:** wait for independent review of Revision 4 and an investigation of the possible bias
   (recommended), or run it now as it stands.
2. **M2.4 AC-RS-7:** needs a reviewed revision; no owner choice yet, listed so that it is not lost.
3. **M2.2 baseline revision 2:** accept or not (open since checkpoint 19; recommended: accept).
4. **Windows CI time limit:** raise from 40 to 60 minutes in the workflow (recommended), at no extra cost unless
   used.

For independent review: the gate review package, both Revision 4 texts, the M2.4 binding record, the completion
evidence, and the round-9 decisions in `docs/MATHEMATICAL_CONTRACTS.md`.
