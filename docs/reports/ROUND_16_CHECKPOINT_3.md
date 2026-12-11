# Round 16 engineering checkpoint 3 (answers the round 16 CP2 engineering and owner direction) — 2026-12-10

**For independent engineering review (ChatGPT), then the owner.**
- The direction is archived verbatim as review document 22 (`docs/governance/reviews/2026-12-10_22_…`, SHA-256
  `d10de40b…`, register row 21). Its reviewer directions and the owner's decisions are recorded apart in
  `docs/governance/CP2_DECISIONS_R16.md` (R-# rows; OWNER-031 for P1–P8).
- **Kept apart throughout:** engineering recommendation, verified acceptance, owner authorisation and production
  release approval. The only acceptances recorded are the owner's (OWNER-031 P4: M2.2 revision 2 and M2.6 R-1, each
  bounded). No production release, promotion, merge, tag, default or product change by DSP-Lab.
- The product repository was read only (`b3.1/checkpoint-7` at `2bc3a66`, product checkpoint 10); its session was not
  interrupted. L1–L5 are still open; no listening preference was inferred.

## 1. Commits (`development/m2-advanced`, from `99e5ebd`)

| Commit | What |
|---|---|
| `6be3472` | TASK.md: the direction, verbatim |
| `5457733` | Direction recorded: review document 22, register row 21, OWNER-031, `CP2_DECISIONS_R16.md` |
| `1f68c58` | M2.2 and M2.6 closure (s3) |
| `10ba87d` → `917cd0e` → `67b8591` → `c1701a4` → `e2342e2` | E-T2 D-1 remediation (s2): labels before roots; roots, protection and tests; revised freeze; hashes and mutations |
| `c1ebeb2` | Verifications: M24-ET2-06 tolerance diff (s11), C16 mapping (s10) |
| `ba3de56` | M2.5 i9 package safeguards and guard cancel fix (s5) |
| `48aa1fe` | PR-AUD-001 comparison and specification; handover R16 part 4 (s7, s8) |
| `e35c24c` | LIM-121; scaling-package mechanics re-test |
| `5970c31` | M2.3 S8 gap fixed (F-R16-5): the verdict reader refuses an empty aggregate |
| `f47be2a` | this report's draft; binding run 1 (48667778828) |
| `b698ed9`, `6d201ae` | the two platform fixes found by binding run 1 (s11) |
| `61cc3f3` | report update; binding run 2 (48675690850) |
| *(this report)* | checkpoint 3 |

## 2. Completed engineering directions

| Direction | Done | Where |
|---|---|---|
| s1 Owner decision register | P1–P8 recorded with every condition; L1–L5 open | OWNER-031; `CP2_DECISIONS_R16.md` |
| s2 D-1 | Exposed roots retired (both round-13 stage roots); replacement roots by a committed, non-selective procedure; revised freeze; three protection layers; deterministic tests; superseded and replacement hashes. **E-T2 not run** | s5 below |
| s3 M2.2 | Owner's bounded acceptance recorded; immutable baseline record; proposed tag prepared, **not created** | s4 below |
| s3 M2.6 | R-1 acceptance recorded with every limitation; CQ-25..34 reviewed; six statistical questions submitted one by one | s4 below |
| s4 M2.3 S7–S9 | S7 and S9 were already implemented as submitted. **S8 gap found and fixed (F-R16-5, verified):** the report text said "nothing counted", but `aggregate_for_verdict` returned the stored 0.0, so a threshold verdict on an empty aggregate would have passed; it now raises `NO_QUALIFYING_MEASUREMENTS` (case ERROR). M23-CS-R16-09; fails with the check removed. Revision 1 stays the default; no lab case calls the reader | `M2_3_CLAIM_SCOPE_CS_R16.md` (new section); s11 (198/198) |
| s5 Exit codes | INCOMPLETE 4 and ABORTED 3 as approved. The four checks hold: an incomplete record is rehearsal-only and refused in binding and unit modes; only 0 and 1 are complete, and every consumer asserting completion uses (0, 1); the consumer audit (`M2_5_EXIT_CODE_4_R16.md` s3) plus the two new consumers (scaling package, guard) recognise the contract; no record format changed, so completed records stay readable. The round 13–16 M2.5 tests now pass on macOS and Windows (binding run 48646114431) | `M2_5_EXIT_CODE_4_R16.md`; s7 below |
| s5 i9 package | Windows environment checks, cancellation, memory limit, process cleanup, Music Production Mode safeguards, exact manual instructions. **Not run on the owner's machines** | s7 below |
| s6 Slicing | Standing restrictions recorded (R-SL). No new slicing research (no new hypothesis) | — |
| s7 PR-AUD-001 | Concurrency argument, hazard-pointer comparison, 512 MB evaluation, R-PA-1..14, stages; sent through handover R16 part 4 | s8 below |
| s8 Test Build 3 | Outstanding requirements listed against product checkpoint 10 | s9 below |
| s9 OctaMED / UADE | **Blocked**: this workspace cannot reach the UADE source host | s10 below |
| s10 C16 | Mapping verified against the engine settings; four gaps for the reviewer | s6 below |
| s11 Tolerance | M24-ET2-06's diff verified on all five conditions | `M24_ET2_06_TOLERANCE_VERIFICATION_R16.md` |
| s12 Standing rules | The three `CLAUDE.md` rules retained (unchanged) | R-RULES |
| s13 CI cost | All code changes batched into one binding run; a second binding run only for the two platform-specific test fixes it found (s11, s12) | — |
| s14 Priority 7, M2.7–M2.10 | **Not started this checkpoint** (priorities 1–6 first); nothing new to report | — |

## 3. Owner decision register (OWNER-031)

P1 TB3 experimental contents (subject to the pre-build checks); P2 v40 with one-time v39 backup, SAVE MOD keeps
legacy E3/EF and reports excluded fades, staged original-sample ownership (subject to the cap's validation); P3
material locally when convenient; P4 M2.2 rev. 2 and M2.6 R-1 accepted within their restrictions, noise colours
withheld; P5a E-T2 only after the D-1 freeze is independently verified; P5b i9 preparation (execution needs its own
authorisation); P5c deferred; P6 UADE in the cloud workspace (provenance and licensing); P7 deferred; P8 profiles
(subject to mapping verification). **OWNER-031 does not authorise the E-T2 run**: the script now requires an owner
decision naming the verified freeze record's SHA-256 (tested, M24-ET2D1-05).

## 4. M2.2 and M2.6 acceptance records

- **M2.2:** `docs/governance/baselines/M2_2_ACCEPTANCE_RECORD.md` §6 completed (bounded acceptance, restrictions
  listed); **immutable record** `docs/governance/baselines/M2_2_BASELINE.md` (commit `24f0de9`, tree and `src/` tree
  checked on the remote; manifest SHA-256 `0e61ac92…`; the 2.5 kHz restriction, strict F-M2.2-C1, I-1..I-11 and the
  UNGATED rejection), pinned by LAB-ACR-003 and LAB-ACR-004. The manifest is unedited. **Proposed tag**
  `m2.2-baseline` at `24f0de9`, with the exact commands, for the owner; not created (I-11 still holds).
- **M2.6:** `docs/M2_6_ACCEPTANCE_PACKAGE.md` §9 transcribed and §11 added (accepted, reference-only; E6-T FAIL,
  LIM-101, LIM-104 kept; no device-class noise colour; ν ≥ 50 and coverage tolerances never production gates).
  `docs/M2_6_CQ_REVIEW_R16.md`: no CQ row conflicts with the restrictions; CQ-30 is settled by the owner (withheld);
  **Q-1 to Q-6 go to the reviewer, one decision each** (CQ-25 over-coverage, CQ-27 exactness class, CQ-28 scope,
  CQ-31 slope test, CQ-32 minimum ν, CQ-33 "converged with record").

## 5. Revised E-T2 freeze record (for independent verification before execution)

`docs/M2_4_E_T2_D1_ROOT_REPLACEMENT.md` (frozen sections 1–6; s7 holds the record):

| | Superseded | Replacement |
|---|---|---|
| Freeze record | `results/m2.4/e_t2/freeze_record.json`, `49b52d08…` (kept byte-identical) | `results/m2.4/e_t2_d1/freeze_record.json`, **`c530bc23fd46976e6ce3abfa7e2ec5902a13551de61876d730506cde10cc5de5`**, freeze commit `67b8591` |
| Stage 1 root | 583969405450107196 (retired; exposed) | **909210084152639390** |
| Stage 2 root | 1733417345344713010 (retired; never drawn) | **6826032830462266669** |
| Design | registration s1-12 `d3f4e580…`, P2 s1-9 `afe65c2a…` | **identical hashes** (methodology, hypotheses, multiplicity, acceptance unchanged) |
| Sources | 14 files | the same 14; only `e_t2_p2.py` differs |

- **Non-selective:** the labels were committed (`10ba87d`) before their roots were computed; one computation, no
  collision, no suffix (`scripts/m2_4/e_t2_d1_roots.py`).
- **Protection, three layers:** (1) the script refuses retired roots always and never draws a registered, retired or
  reserved root under pytest or with the protection variable set; (2) `tests/conftest.py` makes `SeedSequence` and
  `default_rng` refuse every protected root for the whole test session, independently of the scripts; (3) the run's
  authorisation must name the freeze record's SHA-256.
- **Evidence:** M24-ET2D1-01..07 and M24-ET2P2-01..10 pass; eight hand mutations (including the D-1 mutant) all
  caught or equivalent, with an extra out-of-repository guard that never fired. **No replacement or retired root has
  drawn a number.**

## 6. C16 mapping verification

`docs/product/TWISTED_TRACKER_C16_MAPPING_VERIFICATION_R16.md`, from the product source at `2bc3a66` (read only):
six models, four options, the limiter and the future OctaMED model all map to P2, P3 or P4; none to P1. **Verified.**
Gaps for the reviewer, none decided here: **G-1** Amiga models with STEPPED or 8-BIT off (proposed: the profile
follows the model); **G-2** 8CH GRIT has 2 reference renders, A500 only (and it is on in the app's default);
**G-3** the 30 CLEAN renders are P4 yet inside the immutable 152; **G-4** the LED filter applies to CLEAN.

## 7. M2.5 i9 scaling package

`docs/M2_5_SCALING_PACKAGE_R16.md`: preflight (Windows-specific checks; `--preflight-only`), its own production-mode
watchdog, memory limit (default the guard's budget), cancellation, cleanup with leftover detection, low priority,
exit codes 0/1/2/3/4, and **exact manual PowerShell instructions**.

- **F-R16-2 (verified, fixed).** A guard stop killed the package but left the harness and its workers running (they
  sit in their own process group). Shown with the previous script; fixed; SCL-05.
- **F-R16-3 (verified, fixed).** Ctrl+C on the guard ended the guard but not its workload. Shown with the previous
  guard (both LAB-MPM-014 cases failed and the workload survived); fixed; LAB-MPM-014. The guard returns 130 and
  revokes the permission.
- Tests: SCL-01..06 (stand-in harness; SCL-06 the macOS memory reading), LAB-MPM-014. On the Windows CI runner they execute the Windows paths
  (PowerShell CIM, CTRL_BREAK_EVENT, taskkill) for the first time (s11).
- Mechanics re-test with the real harness after the change (clean worktree at `ba3de56`, n = 4, 1 and 2 workers):
  identical record hash `cba550b2…`; worker-failure and cancellation recoveries PASS; no leftover process
  (`results/research/m2_5/scaling_package_mechanics_test_r16_cp3.json`). Not scaling evidence.

## 8. PR-AUD-001 architecture comparison

`docs/product/PR_AUD_001_ARCHITECTURE_COMPARISON_R16_CP3.md`:
- **F-R16-4 (inferred from reading; design correction).** Checkpoint 2 retired sample data when an action replaced it.
  The product's undo republishes data it holds, so retirement must wait for the last message-thread owner (versions,
  ring, undo and redo steps). Corrected as rule O-2.
- Guarantees G-1..G-9 argued (no use-after-free, consistent snapshot, transfers never missed, no ABA, no invalid
  transition, audio real-time safety, bounded memory, undo / song / instrument replacement, shutdown), with the
  product properties they rest on listed for checking.
- **Hazard pointers:** not exact with tail take-overs, because a tail must keep reading data after it becomes
  unreachable, so classic re-validation cannot apply; a fix converges on the block snapshot. Higher per-event cost.
  Their one advantage (reclaim while the audio is idle) is matched by the stopped flag. **Recommendation: the
  quiescence snapshot**, for the reviewer's selection.
- **512 MB:** a bound, not an allowance. Never binds for ordinary samples; binds for any single stereo sample above
  about 48 min at 44.1 kHz (24 min stretched), and when many long samples are replaced while all sound. Two options
  for the owner with the reviewer: fixed 512 MB, or the larger of 512 MB and the largest loaded sample + 64 MB; both
  capped at 1/8 of physical memory.
- R-PA-1..14 with a test each; stages A (**done by the product, NEW-030**), A2, B, C, D. Sent as handover R16 part 4.

## 9. Test Build 3: outstanding requirements

From product checkpoint 10 (read only) against the s8 list (handover R16 part 4):

| Item | State |
|---|---|
| 32-slot release engine, diagnostic counters | in the build, every study off (product CP10 s5) |
| Synchronised setters (P-2) | holds while nothing calls a setter (verified at `2bc3a66`); applies first if Diagnostics exposes one |
| Safe browser buffer reclamation (P-4) | **open**: `reclaimPreviewBuffers()` still not called (verified). Not blocking a test-only build; required before production protection |
| Native performance preparation (P-1) | done: p50/p95/p99/p99.9 in the matrix (verified) |
| STOP effects-tail investigation | **open** on both sides: TB3's native run should include STOP with reverb and delay inserts; DSP-Lab's offline comparison is still to do |
| PF-007 code 42, every load/save path | **open**; not in TB3 (no format change), owed before PF-007 integration |
| 152 heritage renders | 152/152 at `b93777f` (product); **to repeat at the TB3 commit** (P-3) |
| Test Build 2 not rebuilt; tails not truncated; no experimental default; no universal real-time claim | standing; nothing here changes them |
| Product's own pre-build blocker | the independent review of product checkpoint 9 is not in the product repository (product CP10 s5) |

## 10. UADE reference progress

**Blocked.** The workspace's network allowlist refuses `gitlab.com` (HTTP 403, checked once on 2026-12-10, not
retried). No source fetched, nothing built, no render. Route 2 of the plan stands: the owner attaches the UADE 3.05
release archive and the bencode-tools release it names; DSP-Lab then records provenance, licences and hashes, and
builds here. Nothing else in OctaMED research changed; no integration and no hardware-equivalence claim.

## 11. Regression, laboratory validation and cross-platform evidence

- **Full local regression** at `5970c31` (the checkpoint's code), clean worktree, shared 2-CPU Linux, CPython 3.13.18,
  NumPy 2.5.3, SciPy 1.18.1: **3204 passed**, 34 skipped (32 product-driver, 1 shallow clone, 1 cost; as in CI),
  1 xfailed (F-M2.2-C1, strict), 13 min 8 s (`results/checkpoint24/full_regression_5970c31.txt`). Checkpoint 2 had
  3187 passed; the 17 new tests are M24-ET2D1-01..07, SCL-01..05, LAB-MPM-014 (×2), LAB-ACR-003..004 and
  M23-CS-R16-09.
- **validate-lab** at `5970c31`: **198/198 PASS**, every verdict unchanged (revision 1 the default; CS-8).
- **Targeted:** the E-T2 mutation set (s5), the guard and package regressions against the previous code (s7), the S8
  mutation (M23-CS-R16-09 fails with the check removed).
- **Binding run 1, 48667778828 on `f47be2a` (kept on record, `ci-evidence/run-48667778828-…`):** Linux 3205 passed;
  validate-lab **198/198 on all three platforms**; cross-platform comparison **compatible**. Two tests failed, one per
  platform, both new this checkpoint and both in the tests, not in a measurement:
  - **F-R16-6 (macOS, SCL-05; cause inferred, fix verified by run 2):** the package's preflight refused on the macOS runner.
    The likely cause: macOS has no `SC_AVPHYS_PAGES`, so available memory was unknown and the fail-safe check refused.
    Fixed by reading `vm_stat` (free + inactive + speculative pages); SCL-06 tests the parser; the test now prints the
    failing check.
  - **F-R16-7 (Windows, M24-ET2D1-06; verified):** the test hashed the superseded freeze record's raw bytes; a Windows
    checkout has CRLF line endings (raw `0ae546e3…`; after CRLF → LF `49b52d08…`, the recorded value). Fixed in the
    test only; the script and both freeze records are unchanged, and the run's authorisation check already used the
    CRLF → LF hash.
  - Windows executed SCL-01..05 and LAB-MPM-014 (both cases) and they **passed**: the first execution of the
    package's and the guard's Windows paths (PowerShell CIM listing, CTRL_BREAK_EVENT, taskkill, cleanup).
- **Full local regression after the two fixes** at `6d201ae` (code; rebased onto the evidence commit): **3205 passed**,
  34 skipped, 1 xfailed, 13 min 40 s (`results/checkpoint24/full_regression_6d201ae.txt`).
- **Binding run 2, 48675690850 on `61cc3f3`: PASS on all three platforms** (`ci-evidence/run-48675690850-…`).

  | Platform | pytest | validate-lab |
  |---|---|---|
  | Linux x64 | 3206 passed, 33 skipped, 1 xfailed | 198/198 PASS |
  | macOS ARM64 | 3206 passed, 33 skipped, 1 xfailed | 198/198 PASS |
  | Windows x64 | 3204 passed, 34 skipped, 1 xfailed | 198/198 PASS |

  Cross-platform comparison: **compatible**, identical case verdicts. F-R16-6 is therefore **verified fixed on macOS**
  (SCL-05 and SCL-06 pass there) and F-R16-7 on Windows; SCL-01..06 and LAB-MPM-014 pass on all three.

## 12. GitHub Actions consumption

Estimated gross usage at list rates (Linux $0.006, Windows $0.010, macOS $0.062 a minute), before included minutes:

| Run | Jobs (minutes, rounded up) | Minutes | Estimate |
|---|---|---|---|
| 48667778828 (binding 1) | macOS 14, Windows 33, Linux 34, comparison 1, evidence 1 | 83 | $1.41 |
| 48675690850 (binding 2) | macOS 18, Windows 28, Linux 34, comparison 1, evidence 1 | 82 | $1.61 |
| **Total** | | **165** | **about $3.02** |

- The m2-statistics workflow was skipped (no minutes). Every other push was docs-only or `[skip ci]`; no routine run.
- **Actual billed expenditure:** the run's timing API reports 0 billable milliseconds for every job, which is
  consistent with included minutes; the account's bill is not visible from this session.
- The second binding run is due to F-R16-6 and F-R16-7: a fix for a macOS or Windows failure can only be shown on
  that platform, and the workflow has no cheaper single-platform binding run.
- **Local machines:** none used. Session machine: two full regressions (13 min each), the scaling mechanics test
  (about 6 min, twice), the guard and package regressions against the previous code (about 2 min).

## 13. Remaining risks and genuine blockers

- **Blockers:** E-T2 (the reviewer's verification of the revised freeze, then an owner decision naming its hash);
  UADE (source archives); i9 scaling (the owner's P5b execution authorisation, PC idle); PR-AUD-001 product work (the
  reviewer's selection; the cap option with the owner); native TB3 evidence (the product's build, which waits for its
  checkpoint 9 review); L1–L5 (one listening session).
- **Risks:** the PR-AUD-001 argument rests on product properties not yet checked in the product (captures only from
  the adopted version; no transfer outside a block; every replacing path through O-2); G-3 of C16 (CLEAN renders vs
  P4); the scaling package's Windows paths are exercised by a stand-in harness only until the i9 run; the test
  inventory (`docs/TEST_INVENTORY.md`) is out of date since round 13 (generator check fails; not enforced by CI).

## 14. What the reviewer is asked to decide

- **E-T2:** verify the revised freeze record (s5).
- **PR-AUD-001:** select the mechanism (quiescence snapshot recommended; F-R16-4 correction).
- **C16:** gaps G-1..G-4.
- **M2.6:** Q-1..Q-6, each on its own.
- **M24-ET2-06:** whether to write the 10⁻⁸ convention into LIM-21 itself (wording only).

Owner (only these): UADE source archives (P6); the i9 execution authorisation (P5b) when convenient; the cap option
(P2, after the reviewer); creating the `m2.2-baseline` tag if wanted; L1–L5.
