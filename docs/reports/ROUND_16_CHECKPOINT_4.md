# Round 16 engineering checkpoint 4: closure candidate (answers the round 16 CP3 direction) — 2026-12-11

**For independent engineering review (ChatGPT), then the owner.**
- The CP3 direction is archived verbatim as review document 23 (`docs/governance/reviews/2026-12-11_23_…`, SHA-256
  `4efd10d6…`, register row 22); its reviewer directions are tabled in `docs/governance/CP3_DECISIONS_R16.md`
  (R3-#). It created no owner decision; OWNER-031 stands.
- **Kept apart throughout:** engineering recommendation, verified acceptance, owner authorisation and production
  release approval. No acceptance is recorded here. Nothing promoted, merged, tagged, defaulted or integrated; E-T2,
  the i9 run and the 11.6 h run not started; no install or local computing; product repository read only
  (`b3.1/checkpoint-7` at `1a391ea`, the Test Build 3 source); its session not interrupted.
- This is offered as **Round 16's closure candidate**: every non-blocked deliverable is done; the blocked ones are
  listed apart (s10). If the reviewer prefers, the next document is the round 16 report itself.

## 1. Commits (`development/m2-advanced`, from `2821d35`)

| Commit | Content |
|---|---|
| `06d2e57` | TASK.md: the CP3 direction verbatim |
| `dc5feb1` | review 23, `CP3_DECISIONS_R16.md`, register row 22, LIM-21 convention, M2.6 Q-1…Q-6, C16 closed, PR-AUD-001 selection |
| `9910910`, `1cfcc88` | E-T2 freeze verification script, outer stream guard, records |
| `44a07a6` | test inventory regenerated; generator counts class and async tests; INV-01…02; one step in `m1-core` |
| `8aaa8e7` | UADE dependency acquisition manifest |
| `a6f7410` | TB3 support (STOP with effects, PF-007 paths, browser, native spec); PR-AUD-001 staged handover; driver `TT_SENDS`; PB008-SFX-01…03 |
| `6f36891` | handover R16 part 5 |
| `dbc5004` | M2.7–M2.10 contracts and citations; expected outcomes; MX-EO-01 |
| `0d45f0f` | SUP-GRIT-R1 specification and probe; integration record standard; owner sheet after CP3 |
| this commit | LIM-122, LIM-123, this report, changelog |

## 2. Completed engineering decisions (recorded, not re-opened)

- R3-ACC: OWNER-031's bounded acceptances preserved; no tag made.
- R3-Q1…Q6 recorded in `M2_6_CQ_REVIEW_R16.md` s3; no experiment or gate change.
- R3-PA: quiescence snapshot recorded as selected (`PR_AUD_001_ARCHITECTURE_COMPARISON_R16_CP3.md` s7).
- R3-C16, G-1…G-4, general mapping: closed (`TWISTED_TRACKER_C16_MAPPING_VERIFICATION_R16.md` s5).
- R3-TOL: LIM-21 now states the 10⁻⁸ relative recomputation convention with every exclusion (heritage renders,
  hashes, acceptance thresholds) and keeps the failed CI evidence; no tolerance changed anywhere.

## 3. Final E-T2 verification evidence (R3-ET2; not run)

`M2_4_E_T2_D1_ROOT_REPLACEMENT.md` s7.4; `scripts/m2_4/e_t2_d1_verify_freeze.py` (written apart from the harness);
records in `results/m2.4/e_t2_d1_verification/`. **28 of 29 checks pass:** raw and LF hash `c530bc23…` (no CR in the
file; committed once); all 14 frozen sources identical at the freeze commit, HEAD and the working tree; registration,
P2 and D-1 sections match; both roots re-derived from the s4 labels; labels committed in `10ba87d` with neither root
anywhere in that tree, roots in `917cd0e`, freeze in `67b8591`; nothing but the freeze record ever committed under the
output directory, no workflow calls the script, no owner decision names the hash; the three protection layers
statically; the 17 E-T2 tests under an independent outer guard (canary control 3 of 3 logged): 0 guard events; every
changed name of the script is a D-1 item and every statistical constant and decision function is unchanged (AST).

**F-R16-8 (verified; pre-existing):** the script loads `analysis/validation.py`, `config.py`, `errors.py` (and four
package `__init__` files) that the freeze does not cover; all are unchanged since before the CP1 freeze (V2f). Options:
(a) keep the freeze and re-run V2f at the execution commit; (b) add them to `EXTRA_SOURCES` and re-freeze (new hash,
roots and design unchanged). Engineering recommendation (b). **The reviewer decides before any owner authorisation.**

## 4. M2.7–M2.10 progress (R3-M27; research and specification only)

`docs/M2_7_M2_10_CONTRACTS_R16.md`: dependencies restated against today's baselines (M2.2's 2.5 kHz minimum inherited
by M2.7 and M2.9; C19 and M2.5 make parts of M2.8 experimental; M2.6 R-1 reference-only); measurement contracts per
milestone with pending conventions and provisional codes; explicit unsupported conditions; uncertainty status rules;
deterministic regression requirements RR-1…7; 16 open mathematical and engineering questions; experimental versus
production acceptance. **Citations:** 8 remaining records confirmed at catalogue level (ISO 3382-1:2009, ISO
3382-2:2008, IEC 61260-1:2014, AES17-2020, Jot and Chaigne 1991, Zölzer 2011, Bendat and Piersol 2010, the
Giannoulis et al. record); no normative content read, no conformance claimed, no standard bought (P7). **Expected
outcomes:** 22 new values, each reproduced by an independent direct computation (MX-EO-01).

## 5. PR-AUD-001 handover status (R3-PA, R3-CAP)

`PR_AUD_001_STAGED_HANDOVER_R16.md`, sent as handover R16 part 5:
- Ten design assumptions checked against the product code (V-1…V-10): single message-thread writer verified;
  voices read by instrument index (capture is new code); several paths mutate sample data in place.
- **F-R16-10 (verified premise, inferred argument):** the message thread starts, moves and ends player slots under the
  lock (166 player sites by the product's own tool). Rule O-4a keeps the argument valid in stages B–C; R-PA-15 (all
  player driving through an audio-thread command queue) is a precondition of stage D; R-PA-16, R-PA-17 add tests.
- The verified sample-replacing path inventory for stage A2; cap scenarios 1–6 (undo-held data is owned and bounded by
  History's 200 steps / 384 MiB, not by the cap); two owner decisions (cap; overflow behaviour). No product change.

## 6. Test Build 3 support findings (R3-TB3)

`TWISTED_TRACKER_TB3_SUPPORT_R16.md`, after reading the product's Test Build 3 report:
- **Heritage 152 at the build commit:** passed on the macOS and Windows runners at `411fc73` (product's committed
  excerpt); Linux 152/152 at the same source.
- **Offline STOP with reverb and delay:** the returns keep ringing after STOP (−60 dB in 1.4–1.8 s); the 2 / 3 ms
  release changes only the first 5 ms (later windows within 0.03 dB); bit-identical across host block sizes; heritage
  A1200 and S950 bit-identical with the study on. Observation: the 2 ms release leaves a residue of about −144 dBFS
  RMS (3 ms: exact zero); cause unknown.
- **PF-007 code 42:** one parser, three cell loaders (two keep the parameter), four entry points, one writer; SAVE MOD
  drops every command above 15 with one warning; the path table and regression set for the implementation.
- **Browser:** BR-1…BR-8 (`reclaimPreviewBuffers()` is not called by anything: verified).
- **Diagnostic synchronisation:** no study setter is reachable from application code; P-2 holds.
- **Native performance:** a measurement specification; Test Build 3's profile output is unreadable here (LIM-122),
  so the product is asked to commit it. The native 192 kHz and small-buffer cells stay unmeasured.
- Guard comparisons: none needed (no new question).

## 7. C16 G-2, integration standards, owner sheet

- `TWISTED_TRACKER_G2_GRIT_COVERAGE_SPEC_R16.md`: SUP-GRIT-R1, 226 renders, separately versioned, made by the product;
  a probe shows **GRIT changes even a single track** (A500 / A1200 / A4000, 8-BIT on, +0.006–0.007 dB) and interacts
  with LED, which the 150 GRIT-off references cannot show.
- `PRODUCT_INTEGRATION_RECORD_STANDARD_R16.md` (ROUND_16.md s20): the seven-field record and reusable procedures.
- `DECISION_SHEET_R16_OWNER.md`, appended (s21): listening L1–L5 unchanged; owner D1–D8; reviewer items apart.

## 8. Test inventory (R3-INV)

`TEST_INVENTORY_VERIFICATION_R16.md`: the check failed after round 13 only because the inventory stopped being
regenerated and nothing enforced it; 16 modules added and one grown since; no module, function or lab case lost
(`LAB-RS-H02/H03` were renamed in `a537d1b` with the reason recorded); the generator now counts class and async
tests (none exist). One step (about 1 s) in `m1-core`'s Linux leg; no new workflow. Now 119 modules.

## 9. Regression, laboratory and cross-platform evidence; computing

| Evidence | Result |
|---|---|
| Targeted local regression before the push | 22 passed, 29 skipped (product-driver tests need driver builds) |
| Full local regression at `dbc5004` | **3211 passed**, 34 skipped (product-driver builds and platform-only cases), 1 xfailed (the strict XFAIL F-M2.2-C1, kept) in 709 s (`results/checkpoint25/full_regression_dbc5004.txt`) |
| CI `m1-core` 48767996900 (push of `a6f7410`, Linux leg; includes the new inventory step) | **success** in 19.3 min: 3211 passed, 33 skipped, 1 xfailed; `validate-lab`, configuration verify, lock and licence checks exit 0; configuration-equivalence and accepted-M2.1-baseline steps pass; the new inventory step printed "inventory up to date" |
| Cross-platform binding run | **not started**: ROUND_16.md s22 requires approval for a binding run; one consolidated run at closure is proposed (owner D6) to carry the new tests to macOS and Windows |

**GitHub Actions (estimated gross, CI_BUDGET rates; not verified billing):** one Linux run, 20 billable-rounded minutes × $0.006 = **about $0.12**. Round 16
running total of estimated gross usage: checkpoint 3's ~$3.02 plus this. Verified account billing is not readable from
the session.

**Lightweight platform diagnostic option (R3-CI; investigated, not implemented):** a `workflow_dispatch` input
`platform` (one of the three) and `select` (a pytest `-k` expression or test IDs) for `m1-core`, running only that leg
and selection, with no evidence commit and never counted as binding. A five-minute macOS check would cost about $0.31
gross, Windows about $0.05. It replaces nothing mandatory. Implementing it changes a workflow, so it waits for
approval (ROUND_16.md s22).

**i9 package against R3-I9's first-run list:** preflight-only, explicit permission, Production Mode cancellation,
process-tree cleanup, memory limit, worker counts 1/2/4/8 and record-hash identity are all in the package's manual.
**F-R16-11 (inferred gap):** the CPU limit is realised only as low priority (BELOW_NORMAL / nice 10) plus the worker
cap; there is no hard CPU-rate cap. The reviewer decides whether that suffices; nothing was changed.

## 10. Remaining owner decisions and genuine blockers

| Blocked item | Waits on |
|---|---|
| E-T2 run | reviewer's verification (incl. F-R16-8), then owner D1 naming the hash |
| UADE reference generation | owner D4 (three archives, or allowing two hosts) |
| i9 scaling (and the 11.6 h run, deferred) | owner D5; reviewer on F-R16-11 |
| PR-AUD-001 implementation | product session, stages A2–D; owner D2, D3 before cap-dependent behaviour |
| Native TB3 performance analysis | the product committing the profile output (handover part 5) |
| Listening L1–L5 | owner |
| SUP-GRIT-R1 renders | reviewer review, then owner D8; made by the product |
| Cross-platform evidence for this round's new tests | owner D6 |

Continuing without a blocker: nothing outstanding in DSP-Lab beyond the items above.

## 11. Round 16 deliverables (ROUND_16.md s23): where each stands

| # | Deliverable | Where | State |
|---|---|---|---|
| 1 | Test Build 2 native measurement analysis | `TB2_NATIVE_VALIDATION_R16.md` (checkpoint 1) | delivered |
| 2 | Round 15 candidate source-review evidence | `PRODUCT_TEST_TWISTED_TRACKER_10.md` s4; `C1_C15_REVIEW_EVIDENCE_R16.md` | delivered |
| 3 | Song replacement regression evidence | product test 10 s1; LAB-PB008-R16 tests | delivered |
| 4 | Improved automatic slicing evaluation | `TWISTED_TRACKER_TB3_READINESS_R16.md` (false association); `refineSliceOnsets` rejected for production (CP2) | delivered; closed |
| 5 | STOP effects-tail investigation | `TWISTED_TRACKER_TB3_SUPPORT_R16.md` s2 (offline); native STOP with effects is product side | offline delivered; native open |
| 6 | Browser ownership and saturation validation | earlier rounds' model and product checkpoint 8; requirements BR-1…8 (TB3 support s4) | delivered as requirements; product implements |
| 7 | Natural termination short-sample comparison | quarter cap or none under 4 G: product side, owner L3 | waits on L3 |
| 8 | Active-tail performance assessment | TB3 readiness s2.1 (lab); native rows need TB3's profile output | lab delivered; native blocked (LIM-122) |
| 9 | PF-007 compatibility recommendation | `PF_007_RECONCILED_SPEC_R15.md`, C6, OWNER-031 P2; path table (TB3 support s3) | delivered |
| 10 | OctaMED emulator reference build plan | `OCTAMED_UADE_BUILD_PLAN_R16.md`; `OCTAMED_UADE_DEPENDENCY_MANIFEST_R16.md` | delivered; build blocked (D4) |
| 11 | M2.2 independent acceptance evidence index | `M2_2_ACCEPTANCE_RECORD.md`, `M2_2_BASELINE.md` | delivered; owner-accepted (bounded) |
| 12 | M2.3 claim-scope decision requirements | `M2_3_CLAIM_SCOPE_CS_R16.md` | delivered |
| 13 | M2.4 final preregistration candidate | `M2_4_E_T2_PREREGISTRATION_P2.md`, D-1 replacement, verification (s3) | delivered; run blocked |
| 14 | M2.5 acceptance and failure-status review | `M2_5_EXIT_CODE_4_R16.md`, scaling package | delivered; runs blocked |
| 15 | M2.6 acceptance recommendation package | `M2_6_ACCEPTANCE_PACKAGE.md`, `M2_6_CQ_REVIEW_R16.md` | delivered; owner-accepted (reference only) |
| 16 | M2.7–M2.10 development progress | `M2_7_M2_10_CONTRACTS_R16.md` (s4) | delivered |
| 17 | Updated owner decision sheet | `DECISION_SHEET_R16_OWNER.md` (appended) | delivered |
| 18 | Incremental Test Build 3 handover | `TWISTED_TRACKER_HANDOVER_R16.md` parts 1–5 | delivered |
| 19 | Regression and CI expenditure summary | s9 and checkpoints 1–3 | delivered |
| 20 | Outstanding limitations and required approvals | LIM-117…LIM-123; s10 | delivered |

## 12. What the reviewer is asked to decide

F-R16-8 (a or b); F-R16-10 and O-4a with R-PA-15…17; the cap recommendation's overflow behaviour before it goes to the
owner; the TB3 support findings; the M2.7–M2.10 contracts as the basis for later work; SUP-GRIT-R1's size; F-R16-11;
the CI diagnostic option; whether this checkpoint closes round 16.
