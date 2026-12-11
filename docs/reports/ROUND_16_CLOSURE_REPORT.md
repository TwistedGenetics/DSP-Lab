# Round 16 closure report (round 17 direction s1, R4-CLO) — 2026-12-11

Branch `development/m2-advanced`. Answers `docs/tasks/ROUND_16.md` and its four directions (`ROUND_16_DIRECTION.md`,
CP1, CP2, CP3) as reviewed at checkpoint 4 (`7ce338b`) by the round 17 direction (register row 23,
`governance/CP4_DECISIONS_R16.md`).

**What this closure is.** An administrative closure of round 16: every round 16 item is placed in one of seven
categories, and every open item moves into round 17 under its existing identifier and restrictions. It implies **no**
acceptance of unfinished experiments, unverified performance or production functionality, and no owner or release
approval. Nothing was repeated to produce it.

Labels used throughout: **accepted** (owner acceptance on record), **decided** (reviewer decision on record; an
engineering decision, not acceptance), **delivered** (DSP-Lab work submitted), **open**.

## 1. Final evidence for round 16

| Evidence | Result |
|---|---|
| CI `m1-core` **48771203772** (push of `dbc5004`, the last round 16 code commit; Linux leg) | **success**: 3212 passed, 33 skipped, 1 xfailed (the strict XFAIL F-M2.2-C1, kept); validate-lab **198/198** PASS; pytest, validate-lab, configuration verify, lock check and licence inventory exit 0; configuration-equivalence comparisons 264 and 884 checks, 0 changed; inventory step "up to date". Log and summary retained: `results/round16_closure/ci_48771203772_linux-x64.log`, `ci_48771203772_summary.json` (artifacts not downloadable here, LIM-122) |
| Full local regression at `dbc5004` | 3211 passed, 34 skipped, 1 xfailed (`results/checkpoint25/`) |
| Last binding three-platform run | 48675690850 at `61cc3f3` (checkpoint 3). **No binding run on the final round 16 source**: one consolidated run is prepared (R4-BIND) and waits on owner D6 |
| Heritage references | 152 of 152 original renders pass at the Test Build 3 source: the product's committed native log (macOS and Windows at `411fc73`; Linux at `b93777f`, same source), verified from that evidence and not re-run by DSP-Lab (`product/TWISTED_TRACKER_TB3_SUPPORT_R16.md` s1); none overwritten or regenerated |

The 48771203772 run is regression evidence on one platform, not the binding validation.

## 2. Round 16 items by category

### 2.1 Completed and accepted

| Item | Status | Record |
|---|---|---|
| M2.2 revision 2 | **accepted** by the owner, bounded (2.5 kHz condition, strict XFAIL, evidence integrity, UNGATED rejected); tag `m2.2-baseline` not created (D7) | OWNER-031 P4; `M2_2_BASELINE.md` |
| M2.6 R-1 | **accepted** by the owner as a reference-only library; noise colours withheld; never a production gate | OWNER-031 P4; `M2_6_ACCEPTANCE_PACKAGE.md` |
| C16 engine-profile mapping (G-1..G-4; Amiga P2, 8CH GRIT P2 option, S950/S1000 P3, CLEAN P4, limiter P4 stage, OctaMED separate P2, no P1) | **decided**, closed | CP3 s5; mapping document s5 |
| M2.6 Q-1..Q-6 | **decided** (reference-only; no production gate) | `M2_6_CQ_REVIEW_R16.md` s3 |
| LIM-21 cross-platform recomputation convention (1e-8 relative where the contract permits; counts and verdicts exact; never heritage renders, hashes or thresholds) | **decided**, documented | CP3 s6; LIM-21 |
| Exit codes INCOMPLETE 4 / ABORTED 3; S7–S9 | **decided** (approved) | CP2 s5, s3 |
| `refineSliceOnsets` | **decided**: rejected for production; experiment kept as history | CP2 s6 |
| PR-AUD-001 architecture | **decided**: end-of-block quiescence snapshot; no parallel hazard pointers | CP3 s4 |

### 2.2 Completed with restrictions

| Item | Restriction | Record |
|---|---|---|
| Offline STOP with reverb and delay | **accepted within the tested scope** (tails kept; host block sizes bit-identical; A1200 and S950 unchanged; 48 kHz, synthetic material, one Linux machine; no listening; native not measured). The ≈ −144 dBFS residual in the 2 ms release is investigated only if reproducible and meaningful | R4-TB3; TB3 support s2; LIM-123 |
| F-R16-10, O-4a, R-PA-15..17 | **accepted subject to implementation verification**; command queue before stage D | R4-PA |
| SUP-GRIT-R1 (226 renders) | test design **supported**; not an authorisation to render (D8) | R4-GRIT |
| M2.7–M2.10 contracts | **accepted as the starting point** for development; no production contract | R4-M27 |
| M2.3 claim scope CS-1..CS-8 | opt-in only; revision 1 default; final acceptance package in round 17 | CP2 C8; R4-M23 |
| Round 15 candidate in Test Build 3 | test-only (C1 conditional); production browser protection off; STOP experimental, off by default | C1; R4-TB3 |
| Test Build 2 native validation | for TB2 as built; TB2 never rebuilt | `TB2_NATIVE_VALIDATION_R16.md` |
| i9 scaling package | mechanics validated on CI stand-ins only; never i9 evidence | CP3 s10; R4-M25 |
| PF-007 reconciled specification | conditionally accepted (C6); v40 + one-time v39 backup (OWNER-031 P2) | C6; R4-PF7 |

### 2.3 Engineering conditions outstanding (reviewer or DSP-Lab)

| ID | Condition | Next |
|---|---|---|
| R4-ET2 / F-R16-8 | reviewer's own verification of the option B freeze `b71d6f34…` (DSP-Lab evidence 27/27, closure audit 8/8, F-R17-1) | reviewer, then D1 |
| R4-PA | product implementation verified against the architecture at every stage; bounded audio-thread command queue before stage D | handover addendum (round 17) |
| R4-CAP | overflow behaviour refuse-or-defer; separate accounting of temporary allocations, undo-held versions and replacement transactions | handover addendum; D2, D3 |
| R4-CPU / F-R16-11 | enforceable CPU ceiling design (Job Objects CPU-rate control, process-tree containment) | round 17 |
| R4-CI | diagnostic workflow diff for review before activation | round 17 |
| R4-M23 | M2.3 final acceptance package (198 verdicts unchanged; limitations; migration requirements) | round 17 |
| C1–C16, CP2, CP3 residual conditions | as listed in their tables (no reopening of accepted work) | standing |

### 2.4 Awaiting owner authorisation

D1 E-T2 run naming `b71d6f34…` (after the reviewer) · D2 retirement ceiling · D3 overflow behaviour · D4 UADE
sources · D5 i9 execution · D6 binding run · D7 `m2.2-baseline` tag · D8 SUP-GRIT-R1 generation · L1–L5 listening.
One current sheet: `governance/DECISION_SHEET_R16_OWNER.md`, section "After checkpoint 4".

### 2.5 Awaiting product implementation (Twisted Tracker session; DSP-Lab read-only)

| Item | Round 16 reference |
|---|---|
| Commit Test Build 3's native profile output; native 32-slot CPU and memory, 44.1–192 kHz, median/p95/p99/max, missed deadlines, underruns, small and conventional buffers | handover part 5; ROUND_16.md s6 (native active-tail rows); CP1 s2 |
| Native STOP with active effects | ROUND_16.md s10; handover part 4 |
| PF-007 code 42 across every load/save path; namespace vs discriminator | ROUND_16.md s12; R4-PF7 |
| Browser retirement and reclamation (BR-1..8); `reclaimPreviewBuffers()` wiring (P-4) | handover part 5; P-4 |
| PR-AUD-001 stages A2–D | handover part 4/5; R4-PA |
| P-3 (the product's committed evidence already shows 152/152 at the TB3 source; TB3 support s1), P-5 | handover s7 |
| Guard quarter cap vs < 4 G for short percussion | ROUND_16.md s9; L3 |
| SUP-GRIT-R1 renders | after D8 |
| Test Build 3 owner testing (NEW-031) | product |

### 2.6 Awaiting external dependencies

| Item | Dependency | Record |
|---|---|---|
| OctaMED / UADE reference build (PF-023, P6) | UADE 3.05, bencode-tools v1.0.1, libzakalwe v1.0.0 sources (hosts refused here; D4) | `OCTAMED_UADE_DEPENDENCY_MANIFEST_R16.md`; R4-UADE |
| Test Build 3 native profile output | product commit (GitHub artifact host refused here) | LIM-122 |
| Normative standards text for M2.7–M2.10 | licensed purchase (owner; P7 deferred) | R4-M27 |

### 2.7 Deferred to round 17

M2.7–M2.10 implementation roadmap and isolated prototypes (R4-M27); shared product integration specification
(R4-INT); CPU enforcement design (R4-CPU); diagnostic workflow (R4-CI); M2.3 acceptance package (R4-M23); 11.6 h M2.5
binding evaluation (P5c, deferred); OctaMED source-level research (R4-UADE).

## 3. Deliverable register (ROUND_16.md s23)

| # | Deliverable | Final round 16 state | Category |
|---|---|---|---|
| 1 | Test Build 2 native measurement analysis | delivered | 2.2 |
| 2 | Round 15 candidate source-review evidence | delivered | 2.2 |
| 3 | Song replacement regression evidence | delivered | 2.2 |
| 4 | Improved automatic slicing evaluation | delivered; refinement rejected for production (decided) | 2.1 |
| 5 | STOP effects-tail investigation | offline accepted within scope; native open | 2.2 / 2.5 |
| 6 | Browser ownership and saturation validation | requirements BR-1..8 delivered; product implements | 2.5 |
| 7 | Natural termination short-sample comparison | waits on L3 and the product | 2.4 / 2.5 |
| 8 | Active-tail performance assessment | lab delivered; native blocked (LIM-122) | 2.5 / 2.6 |
| 9 | PF-007 compatibility recommendation | delivered; implementation validation in round 17 | 2.2 |
| 10 | OctaMED emulator reference build plan | delivered; build blocked (D4) | 2.6 |
| 11 | M2.2 independent acceptance evidence index | accepted (bounded) | 2.1 |
| 12 | M2.3 claim-scope decision requirements | delivered; acceptance package in round 17 | 2.2 / 2.7 |
| 13 | M2.4 final preregistration candidate | delivered; option B freeze `b71d6f34…` awaiting the reviewer, then D1 | 2.3 / 2.4 |
| 14 | M2.5 acceptance and failure-status review | exit codes decided; resource-limit design in round 17; runs blocked (D5) | 2.1 / 2.3 |
| 15 | M2.6 acceptance recommendation package | accepted (reference only) | 2.1 |
| 16 | M2.7–M2.10 development progress | contracts accepted as starting point | 2.2 / 2.7 |
| 17 | Updated owner decision sheet | consolidated after checkpoint 4 | 2.4 |
| 18 | Incremental Test Build 3 handover | parts 1–5 delivered; part 6 (round 17) | 2.5 |
| 19 | Regression and CI expenditure summary | this report s1, s5 | — |
| 20 | Outstanding limitations and required approvals | LIM-117..LIM-124; s2.4 | — |

## 4. Blockers carried into round 17 (existing identifiers and restrictions unchanged)

| Blocker | ID | Unblocks when |
|---|---|---|
| E-T2 execution | R4-ET2, F-R16-8, D1; P5a | reviewer verifies `b71d6f34…`, then the owner names it |
| UADE reference generation | R4-UADE, PF-023, D4 | the three archives arrive or the hosts are allowed |
| i9 scaling, 11.6 h run | R4-M25, F-R16-11, D5; P5c deferred | CPU-ceiling design reviewed, owner permission |
| PR-AUD-001 cap-dependent behaviour | R4-CAP, D2, D3 | owner confirmation, product stage work |
| Native Test Build 3 analysis | R4-TB3, LIM-122 | the product commits its profile output |
| Binding cross-platform evidence | R4-BIND, D6 | owner approval of one consolidated run |
| SUP-GRIT-R1 renders | R4-GRIT, D8 | owner authorisation; product session renders |
| Listening | L1–L5 | one owner session |

## 5. Computing expenditure (estimated gross, CI_BUDGET list rates; not verified billing)

| Period | Estimate |
|---|---|
| Round 16 to checkpoint 3 | about $3.02 |
| Checkpoint 4 (Linux run 48767996900) | about $0.12 |
| Run 48771203772 (Linux, 18 min) | about $0.11 |
| **Round 16 total** | **about $3.25** |

Verified account billing is not readable from this session. No local computing on the owner's machines.

## 6. Limitations

LIM-117 to LIM-123 (round 16) stand; LIM-124 (E-T2 frozen closure) is added at round 17's start.
