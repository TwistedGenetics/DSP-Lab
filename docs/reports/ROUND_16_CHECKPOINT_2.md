# Round 16 engineering checkpoint 2 (answers the checkpoint 1 direction, C1–C16) — 2026-12-10

**For independent engineering review (ChatGPT), then the owner.**
- Nothing is approved, promoted, merged, tagged or integrated by DSP-Lab.
- No production DSP, default, heritage baseline or acceptance criterion changed.
- The product repository was read only, and its development session was not interrupted.
- The direction is archived verbatim as review document 21 (`docs/governance/reviews/2026-12-10_21_…`, SHA-256
  `bfdd4d43…`). It is recorded as conditional engineering decisions in `docs/governance/C1_C16_DECISIONS_R16.md`
  (register row 20).

## 1. Commits

| | Commit |
|---|---|
| DSP-Lab, development | `development/m2-advanced`. Last code commit **`3e5472d`**; evidence and report commits after it touch only `docs/` and `results/`. Binding run in s3 |
| Product, read only | Paula-s-Revenge `b3.1/checkpoint-7` at **`d1067b2`** (checkpoint 8). Since `f80ab40` the engine changed only in `Player.cpp/.h` |
| Test Build 2 | `b341dba`, not rebuilt |

Code and evidence commits this checkpoint:

| Commit | Content |
|---|---|
| `15906f8` | C1–C16 recorded (archive doc 21, register row 20) |
| `14ef728` | M2.5 exit code 4 (C10), tests M25-EXIT-R16-01..04, R14-02 updated, consumer audit |
| `850fab0`, `697f0da` | M2.3 claim scope CS-1..CS-8 (C8): `runner/claim_scope.py`, tests M23-CS-R16-01..08, lab-wide check, CS-8 regression |
| `28b5573` | M2.2 I-1..I-11 re-verified (C13) |
| `78aa592` | M2.6 A1–A5 re-verified (C11) |
| `edd7688`, `afaead8` | M2.4 E-T2 package P2 (C9): preregistration revision, `scripts/m2_4/e_t2_p2.py`, tests M24-ET2P2-01..10, freeze record; deviation D-1 |
| `01c4ea6`, `d22ebe7` | Slice false-association study (ROUND_16.md s7); Test Build 3 readiness review (TASK.md s2) |
| `408eaa4` | PR-AUD-001 sample-ownership design and model (TASK.md s3) |
| `3e5472d`, `8afd1a7` | M2.5 scaling package (not run on the owner's machine); UADE plan |
| `a436480` | Owner decision sheet, handover R16 part 3, LIM-120, changelog |

## 2. Completed engineering directions

| Direction | Delivered | Where |
|---|---|---|
| s1 C1–C16 | Recorded as conditional decisions; engineering recommendation, verified acceptance and owner approval kept apart | `C1_C16_DECISIONS_R16.md` |
| s2 Test Build 3 | Requirement map against checkpoint 8 (13 rows: 3 verified here, 5 product-reported, 5 open or native); slice false-association study; five product requests P-1..P-5 | `docs/product/TWISTED_TRACKER_TB3_READINESS_R16.md` |
| s3 PR-AUD-001 | Sample-ownership design (capture, end-of-block quiescence snapshot, bounded message-thread retirement, fallback over the release); stand-alone model: deterministic C14 case and 5 s stress, plain, ASan + UBSan (also with a forced small retire list) and TSan, all clean | `docs/product/PR_AUD_001_SAMPLE_OWNERSHIP_R16.md` |
| s4 M2.2 | I-1..I-11 all hold at `697f0da`; restriction, strict XFAIL, hashes and UNGATED rejection preserved; owner entry ready | `docs/governance/baselines/M2_2_ACCEPTANCE_RECORD.md` §3, §5 |
| s4 M2.3 | CS-1..CS-7 on the opt-in revision (frozen entry point untouched); CS-8: all 198 lab cases identical (verdicts, 1901 checks, stimulus hashes) | `docs/M2_3_CLAIM_SCOPE_CS_R16.md` |
| s4 M2.4 | P2 preregistration: hypotheses, multiplicity, global ≤ 0.012015 and per-family bounds, power, frozen hashes (freeze record at `edd7688`), exact commands, consumption (32–50 CPU min), criteria. **Not executed** | `docs/M2_4_E_T2_PREREGISTRATION_P2.md` |
| s4 M2.5 | Exit code 4 implemented and tested; every caller, script and workflow audited; portable scaling package (1/2/4/8 workers, hash identity, wall clock, memory, CPU, failure and cancellation recovery) | `docs/M2_5_EXIT_CODE_4_R16.md`, `docs/M2_5_SCALING_PACKAGE_R16.md` |
| s4 M2.6 | A1–A5 PASS at `28b5573`, 283 tests, deliverables unchanged since round 13; final acceptance entry; provisional thresholds stay out of gates | `docs/M2_6_ACCEPTANCE_PACKAGE.md` §10 |
| s5 Heritage | No heritage engine touched. The mapping submitted for C16 (`TWISTED_TRACKER_ENGINE_PROFILES_R16.md`) lists every engine: A500, A1200 and A4000 (P2, each with its own reference renders); 8CH GRIT (P2, OctaMED mixing as its documented model); S950 and S1000 (P3); CLEAN (P4). A future OctaMED-authentic mode is listed as P2 with its own baseline. The 152 references are immutable. Heritage preservation evidence: product checkpoint 8, 152/152 (product-reported); DSP-Lab round 16 (`PRODUCT_TEST_TWISTED_TRACKER_10.md`): with every study off, the candidate is bit-identical to checkpoint 6 in all 16 renders, and the release leaves heritage models untouched unless `heritageToo` is set (D = 0.0) | `TWISTED_TRACKER_ENGINE_PROFILES_R16.md` |
| s6 OctaMED | UADE plan: source and version pins, licences, isolation, the "does the player really run Standard and HQ" test, reproducible rendering, comparison. Nothing built (P6) | `docs/OCTAMED_UADE_BUILD_PLAN_R16.md` |
| s7 CI | Targeted regression during work; code pushes batched into three routine runs; one binding run for this report | s3, s7 |
| s9 Owner sheet | One simplified sheet, L1–L5 and P1–P8, each with plain English, recommendation, alternatives, consequences of approval and of deferral, and whether work is blocked | `docs/governance/DECISION_SHEET_R16_OWNER.md` |

## 3. Regression and laboratory validation

| Check | Result |
|---|---|
| Routine CI on `697f0da` (48627674551, Linux) | success: 3178 passed, 33 skipped, 1 xfailed; validate-lab 198/198 |
| Routine CI on `afaead8` (48632464671, Linux) | success |
| Routine CI on `3e5472d` (48637595677, Linux) | BINDING_RESULTS_PENDING |
| Full local regression on `8afd1a7` (code = `3e5472d`) | LOCAL_RESULTS_PENDING |
| **Binding run** (three platforms, cross-platform comparison, evidence committed) | BINDING_RESULTS_PENDING |
| Targeted, this session (Linux) | M2.5 166 passed; M2.3 119 passed; M2.2 45 passed + 1 strict xfail; M2.6 283 passed; E-T2 P2 10 passed; CS-8 lab regression 198/198 identical |

**Mutation checks (verified):**
- exit code 4: 3 of 3 caught;
- claim scope: 7 of 7;
- E-T2 P2: 7 of 7, after two tests were strengthened. See D-1 in s6.

## 4. Native performance evidence

- **No new native evidence.** DSP-Lab has no native hardware, and no build was requested.
- **Product checkpoint 8 local matrix** (shared machine, indicative):
  - 192 kHz with 32-sample blocks misses deadlines under 400 ms tails (7) and flood (11);
  - 128-sample blocks miss none.
- **Native 32 slots and native 192 kHz stay open (LIM-118)** until Test Build 3 (P1). The matrix should add median
  and p95 (P-1).

## 5. M2 milestone readiness

| Milestone | Engineering state | Remaining condition | Owner |
|---|---|---|---|
| M2.2 rev. 2 | Ready for acceptance: integrity re-verified, C13 recommends | Owner acceptance | P4 |
| M2.3 | CS-1..CS-8 implemented opt-in; revision 1 default unchanged | Reviewer: S7, S8, S9 choices; later a default switch (owner) | — |
| M2.4 | P2 preregistered and frozen; not run | Reviewer: D-1; owner run permission | P5 (a) |
| M2.5 | Exit code 4 done; scaling package ready; cross-platform tests in this binding run | Scaling on the i9; D5 / D8; the 11.6 h run | P5 (b), (c) |
| M2.6 R-1 | Ready for acceptance: A1–A5 re-verified, C11 recommends | Owner acceptance; CQ rows confirmed by the reviewer | P4 |
| M2.7–M2.10 | Unchanged (research and specification only) | — | P7 |

## 6. Remaining technical risks and deviations

1. **Deviation D-1 (E-T2; for the reviewer).** During a mutation check, a mutant that disabled the freeze comparison
   let a test start a registered-size run in a pytest temporary directory. It drew from the registered stage-1 streams
   for about 10 minutes, completing five of six families, and was stopped by hand. The output was deleted unread and
   nothing was committed. The test now stops before any draw. **The reviewer decides** whether the registered roots
   stay. Details: `M2_4_E_T2_PREREGISTRATION_P2.md` §10.3.
2. **Slicing (verified).** `refineSliceOnsets` in its round 15 form moves correct points into preceding events far
   more often than it fixes late ones, on independent material. Keep it test-only (P-5, L2).
3. **PR-AUD-001.** The ownership design is shown on a model only (LIM-120). The behaviour change, sounding notes
   keeping the old sample, needs the owner (P2).
4. **Study setters** are plain writes. Diagnostics must not expose them without synchronisation (P-2).
5. **Standing:**
   - tail saturation can still force cuts (LIM-117);
   - the safety-limiter interaction (C15) and NEW-029 (the limiter's gain reduction carried across a song load);
   - nothing has been heard (L1–L5);
   - the native figures are open (LIM-118).
6. **Scaling package.** Its Windows paths are written but have never been executed (LIM-120). The first i9 run is
   also their test.

## 7. Computing resources

**GitHub Actions, estimated gross usage** at list rates, before included minutes:

| Run | Job | Minutes (rounded up) | Estimate |
|---|---|---|---|
| 48627674551 | Linux x64 | 23 | $0.14 |
| 48632464671 | Linux x64 | 25 | $0.15 |
| 48637595677 | Linux x64 | BINDING_RESULTS_PENDING | |
| binding run | Linux, macOS arm64, Windows x64, comparison, evidence | BINDING_RESULTS_PENDING | |

- The m2-statistics runs were skipped (no minutes). Every other push was docs-only or `[skip ci]`.
- **Actual billed expenditure:** not visible from this session. Included minutes can make it lower.
- **Local machines:** none used. Nothing was installed on the owner's Mac or PC, and no local computing was started.
- **Session machine** (shared 2-CPU Linux):
  - two lab-validation runs and the lab-wide claim-scope check;
  - the slice study (126 files, 252 runs, about 66 s, run twice);
  - the ownership model (about 30 s of stress over five builds and runs);
  - the scaling-package mechanics test, twice, about 3 min each;
  - the full local regression;
  - the M2.2 and M2.6 checks.

## 8. What the reviewer is asked to decide

- **D-1:** the E-T2 roots.
- **The implementer's choices:**
  - S7: a multi-condition line counts nowhere;
  - S8: "nothing counted" printed for an empty aggregate;
  - S9: M2.1's "resolved" vocabulary is not renamed;
  - INCOMPLETE → 4, ABORTED kept at 3 (`M2_5_EXIT_CODE_4_R16.md` §1).
- **PR-AUD-001:** quiescence snapshot or per-slot hazard pointers.
- **Slicing:** whether any refinement (B2, or a limited two-stage rule) is worth pursuing.
- **C16:** the complete profile mapping, as submitted.
- **The CQ-25..34 rows** of M2.6.

Owner decisions are only in `DECISION_SHEET_R16_OWNER.md`.
