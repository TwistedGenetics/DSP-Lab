# Round 12 report: PB-008 on musical material, OctaMED primary evidence, M2 review work (2026-12-09)

Follows `ROUND_11_REPORT.md`, under OWNER-030. Branch `development/m2-advanced`. Nothing was merged into `main`,
promoted, tagged or integrated into a product. The product repository was read only and is unchanged; no production
DSP and no heritage baseline was changed. No repository setting was changed; no product build was requested.
**Claude implements; ChatGPT reviews independently; the owner retains final approval.**

**Three M2 workstreams stopped early on a usage limit** of the model they ran on (it resets 2026-12-13). Their
committed work is merged; what they did not finish is listed in section 4. Nothing unfinished is presented as done.

Validation:
- **Full regression on a clean checkout of `ab9d03b`:** 3069 passed, 1 skipped (cost), 1 xfailed (F-M2.2-C1,
  retained); validate-lab 198/198; CRLF suite the same. Record: `results/checkpoint19/full_regression_ab9d03b.txt`.
- **Binding CI:** run **48420391273** on `69a71ac` (`ab9d03b` plus its regression record) passes on Linux x64, macOS ARM64 and Windows x64; the comparator
  finds them compatible. Evidence commit `8f77cb4`.
- **A defect found and fixed this round** (not caused by it): routine CI run 48412739918 failed one test of 3068,
  `test_stop_revokes_permission_and_request_is_requeued`. The cause was a race in the production guard's state write
  (`scripts/local/production_guard.py`): two writers shared one temporary file name. Each write now has its own
  temporary file. Regression test `tests/integration/test_production_guard_state_race.py`: it failed 3 of 3 runs
  before the fix and passes after; it is now proven on all three platforms by the binding run.

## 1. PB-008 (full report: `PRODUCT_TEST_TWISTED_TRACKER_06.md`)

**Listening files: verified on GitHub.** All 61 WAV files and the answer key match the commit byte for byte (blob
hashes compared through the GitHub API), and an authenticated download returned the full file.
- Folder: [listening, pinned to commit c544c9f](https://github.com/TwistedGenetics/DSP-Lab/tree/c544c9f9918e9bfd2f63b0b8e08a60b1a70d1e5e/results/product/twisted_tracker/2026-12-09_pb008_round12/listening)
- Guide: [LISTENING_GUIDE.md](https://github.com/TwistedGenetics/DSP-Lab/blob/c544c9f9918e9bfd2f63b0b8e08a60b1a70d1e5e/results/product/twisted_tracker/2026-12-09_pb008_round12/listening/LISTENING_GUIDE.md)
- The repository is private: links work when signed in to GitHub.
- The round-11 files had never been committed. The `*.wav` ignore rule excluded them silently. Now fixed.

**Findings**
- **The click at the end of every example in round 11's file 2 was DSP-Lab's.** Each example stopped at 0.64 of full
  scale. Every new file is checked to start and end in silence.
- **Natural termination:** a sample clicks at its own end only if its last value is away from zero. The voice is not
  stopped early, and no filter or resampler state is lost.
  - A 1 to 2 ms guard before the end, applied only in that case, fixes it: -5.5 dB becomes -39 to -53 dB.
  - The product's study tail does not cover this case.
- **Sequencer:** one voice per track; a new note replaces the old one at once, and the envelope cannot help.
- **Shortest effective release (raised cosine; provisional; listening decides):**
  - sustained bass: **3 ms** (2 ms if listening agrees);
  - drums: **0.5 to 1 ms** (the next hit masks the cut);
  - chopped breaks at slice points: **none needed**, nothing measurable at any length.
- **Raised cosine against linear:** linear 5 ms is worse than raised cosine 1 ms.
- **Keyboard audition:** key release is covered by the study at 3 to 5 ms. **Key-voice take-over is not covered**:
  +47 dB above 5 kHz.
- **Browser:** no fade anywhere in its player. A reconstructed 2 to 3 ms release on stop or pause: -61 to -69 dB.
- **The product's implementation behaves as DSP-Lab's reconstruction predicted**, to within -0.6 to +2.5 dB. Other
  checks:
  - Live and offline renders are bit-identical.
  - Peak rise at most +2.0 dB, at 5 ms; no clipping, no limiting.
  - Cost: +14 to 15 % of engine time whenever the switch is on, from an idle loop over all tail slots.
  - A tail taken over is cut dead. That clicks, which matters for PF-007's long fades.
- **Criteria:** the -40 dB absolute step remains rejected as universal. The relative criteria are evaluated on 106
  musical events but are **not validated**: no thresholds are set until listening relates them to audibility.

## 2. Amiga: OctaMED primary evidence

From the OctaMED V2.0 documentation, a primary source:
- in 5 to 8 channel modes only some channels are split (none in 4-channel mode);
- samples are halved when loaded;
- a pair shares one hardware volume register, so volume acts on the mixed pair.

Against that, Twisted Tracker's 8CH GRIT departs in three ways: volume before the 8-bit rounding, rounding after
stereo narrowing, and GRIT on every track whatever the track count. Each is now documented from the original, the
narrowing point from the hardware architecture. No heritage change; the decision is the owner's.

## 3. Drums and PF-007

- **Drums:** 3 ms retained. The 2 ms raised-cosine drum tail was **not evaluated** this round.
- **PF-007, reviewed:**
  - separate creative fades from anti-click;
  - start the EFx table at 1 ms;
  - with fades up to 400 ms, two tails per track will be taken over and clicks will return: implement the specified
    1 ms take-over fade, or size the pool to the longest fade.

## 4. M2

| Item | Done this round | Not done (workstream stopped) |
|---|---|---|
| M2.2 | **Acceptance package for the owner, every hash re-verified** (`docs/M2_2_BASELINE_REVISION_2_ACCEPTANCE.md`) | |
| M2.3 | Census: 1 of 198 lab cases (LAB-NLA-008) has white-noise-conditional claims under revision 2.1 | Review package on labels and conditional aggregates |
| M2.4 | Power analysis and answers to the five review questions (`docs/M2_4_TRUSTED_GATE_POWER.md`) | E-T2 (draft only; not committed, not run) |
| M2.5 | Parallel-safe harness: bit-identical for any block size, worker count and order; 8 hand mutations caught | Measured parallel timing; final review package |
| M2.6 | | Acceptance package |

- **M2.4 key finding:** AC-RS-7 with the trusted gate is loose. A doubled false-report rate passes a family 99 % of
  the time, so the gate's own validation has to carry the burden. Recommended for the reviewer: a two-stage
  validation of 12 000 + 24 000 captures (about 41 minutes, power 0.994 at a doubled rate) and a free check of the
  statistic's law.
- Revision 1 stays the default; AC-RS-7 is retained; no binding run; no reserved root used; no seed spent.

## 5. CI and expenditure

Three runs this round:
- routine 48409181873 (passed);
- routine 48412739918 (failed on the race above; fixed);
- binding 48420391273 (passed).

Estimated gross usage at list rates, before the plan's included allowance (not the actual charge): December
33.84 USD of the 60 USD budget; mean binding run 0.72 USD. Record: `results/ci/ci_usage_2026-12-09d.json`.

## Decisions requested

1. **Owner, listening:** in the bass and keyboard sets, from which file does the click stop? Then the blind A/B set.
   That sets the release length.
2. **Owner:** a few of your own samples (a break that clicks, a sub), used locally and not committed. Also Simpler
   renders of the same retriggers, if you can.
3. **Owner:** accept M2.2 baseline revision 2? The package is ready; recommended.
4. **Owner:** should 8CH GRIT follow the original more closely (volume after the mix, no GRIT on unsplit channels)?
   It is heritage, so the decision is yours; nothing has changed.
5. **Product session:** cover the key-voice take-over; count active tails; fade, do not cut, a taken-over tail; add an
   end-of-sample guard for samples that end away from zero (optional). Then a test-only build for DSP-Lab to re-measure
   at the next scheduled build.
6. **Reviewer:** the M2.4 gate-validation design and the five answers; the M2.5 parallel mode.
7. **The stopped workstreams** resume when the usage limit resets (2026-12-13), or earlier on another model if you
   want: the M2.3 and M2.6 packages, the M2.5 timing and review package, and the M2.4 E-T2 experiment.
