# DSP-Lab V1.0: fixed release roadmap, critical path and V1.1 deferrals (V1.0 direction s2, s16)

No completion percentages and no delivery dates: each remaining item names what is done, what is left, what it
waits for and how completion is measured. Effort is given as engineering work in this workspace (S: within one
session; M: one to two sessions), computing as estimated gross GitHub Actions cost at CI_BUDGET list rates (not
billing). The release boundary is the owner's decision.

## 1. Proposed V1.0 boundary (for owner approval)

| In V1.0 | State at RC1 |
|---|---|
| M1 core laboratory | formally accepted (approval 3) |
| M2.1 advanced baseline | formally accepted (review 7) |
| M2.2 bounded measurement baseline (revision 2; 2.5 kHz restriction; strict XFAIL F-M2.2-C1) | owner-accepted, bounded (OWNER-031 P4) |
| M2.3 opt-in claim scope (revision 1 default) | acceptance entry submitted (`M2_3_FINAL_ACCEPTANCE_ENTRY_V1.md`) |
| M2.4 production statistics (increments 1–2: the trusted-detection gate and its interfaces) | implemented and tested; verified acceptance not yet given. **E-T2 and AC-RS-7 not in V1.0** (exploratory; UNEVALUATED) |
| M2.5 evaluation and parallel processing (production increments, exit codes INCOMPLETE 4 / ABORTED 3, resource protection) | implemented and tested on Linux; Windows checks not run; verified acceptance not yet given. **The 11.6-hour binding evaluation not in V1.0** (P5c) |
| M2.6 bounded statistical reference library R-1 | owner-accepted, bounded (OWNER-031 P4) |
| Shared product validation interface `tg.product-validation/1` | implemented and demonstrated; interface review pending |
| Installation, operations documentation, versioned evidence and configuration | delivered (`INSTALL_V1.md`, `OPERATIONS_GUIDE_V1.md`, bundle builder, checklist) |

Proposed for **V1.1** (s4 below): M2.7–M2.10, E-T2 execution and AC-RS-7, the M2.5 binding evaluation, an enforceable
CPU ceiling on POSIX, OctaMED/UADE reference work, an M2.3 default switch, product adoption beyond the reference
integration.

## 2. Remaining V1.0 work

| # | Task | Implemented | Left to code | Depends on | Effort | Computing (gross) | Approval | Done when |
|---|---|---|---|---|---|---|---|---|
| R1 | Reviewer acceptance of M2.3 opt-in | everything; F-V1-2 fixed | nothing unless the review finds a defect | reviewer | — | none | reviewer | entry signed "accepted for scope" |
| R2 | Reviewer acceptance of M2.4 production increments within scope | increments 1–2, tests | nothing unless findings | reviewer | — | none | reviewer | accepted with E-T2/AC-RS-7 excluded |
| R3 | Reviewer acceptance of M2.5 production scope and the resource-protection implementation | increments, exit codes, job objects, G-1 | fixes for any Windows finding of R6 | R6 Windows evidence | S per finding | none | reviewer | accepted; CRL-T1..T6 pass on Windows |
| R4 | Interface review `tg.product-validation/1` | schema, validator, CLI, demo, instructions | review changes, if any | reviewer | S | none | reviewer | accepted as the V1.0 interface |
| R5 | Version identity (F-V1-1) | bundle carries 0.3.0.dev1 + commit | one version commit (`__version__`, `pyproject.toml`) | reviewer picks option A/B/C; option A also needs D1 and the E-T2 run | S | E-T2 ≈ 32 CPU-min in the cloud workspace (no Actions cost) | reviewer (+ owner D1 for A) | the RC bundle is rebuilt as `1.0.0rcN` from a commit that passes the freeze or re-freeze rules |
| R6 | Consolidated release-candidate validation (s15) | binding-only release-smoke step added to m1-core; full regression, 198 cases, comparison already in binding runs | nothing | owner D6; reviewer check of the m1-core step | — | one binding run ≈ $0.5–0.9 (+ ≈ $0.1 for the smoke step) | owner D6 | all three platforms green; smoke 23/23 each; cross-platform comparison passes; evidence retained |
| R7 | Diagnostic workflow (optional for V1.0) | proposal, validator incl. F-V1-3 | one activation commit | reviewer approves the diff | S | ≈ $0.05 per Windows diagnostic | reviewer | only if R6 shows a Windows-only failure to investigate cheaply |
| R8 | Final checklist and release package | checklist, roadmap, bundle builder | fill the checklist from R6; rebuild the bundle at the final commit | R1–R6 | S | none | — | every checklist row PASS or justified N/A |
| R9 | Owner release approval and tag | — | tag only by the owner's instruction | R8 | — | none | owner | owner names the final commit, version and bundle SHA-256 |

## 3. Phases and the critical path

| Phase | Items | Blocked by |
|---|---|---|
| Release-candidate preparation | done at RC1 (this delivery), except R5's version commit | reviewer (F-V1-1) |
| Final validation | R6 (and R7 only if needed) | **owner D6** |
| Owner-dependent | D6; D1 if option A for F-V1-1; the V1.0 boundary itself; R9 | owner |
| Final stable release | R8, R9 | R1–R6 |

**Critical path:** reviewer decisions R1–R5 (they can be made together on this delivery) → version commit (R5) →
owner D6 → one consolidated binding run (R6) → checklist complete (R8) → owner approval and tag (R9). If F-V1-1 option A
is chosen, D1 and the E-T2 run sit on the path before the version commit; options B and C remove them from it.
Nothing in s4 is on the critical path.

## 4. V1.1 roadmap (deferred, not V1.0 blockers)

| Order | Item | Starting point | Gate before it starts |
|---|---|---|---|
| 1 | **M2.10 core** (uncertainty record, ν_eff, detection limits, exact H1 regions) | `M2_7_M2_10_ROADMAP_R17.md` s2.1; prototypes 51/51 | reviewer review of the roadmap; no E-T2-frozen file touched |
| 2 | **M2.9** (EDC, EDT/T20/T30, decay validity, delay taps) | roadmap s2.2 | after M2.10 core |
| 3 | **M2.8** (static curve, attack/release, gain trace) | roadmap s2.3 | after M2.9 |
| 4 | **M2.7** (correlation, ICTD, mono compatibility, crosstalk, coherence) | roadmap s2.4 | after M2.8 |
| — | One preregistered coverage study (U7-1, U7-2, U9-1, overlapped U10-1) | roadmap s4 | reviewer approval of the preregistration; **not executed without it** |
| — | E-T2 execution and its record; AC-RS-7 stays UNEVALUATED until binding evidence | `M2_4_E_T2_EXECUTION_READINESS_V1.md` | reviewer verification, owner D1 |
| — | M2.5 11.6-hour binding evaluation; i9 scaling (BENCH-LP) | `M2_5_SCALING_PACKAGE_R16.md`, resource protection | owner D5, P5c |
| — | POSIX CPU ceiling (cgroup v2 delegation on Linux; none on macOS) | RP-L4 | design review |
| — | OctaMED / UADE reference (PF-023) | `OCTAMED_UADE_DEPENDENCY_MANIFEST_R16.md` | owner D4 (archives) |
| — | M2.3 default switch | MG-1..MG-9 | reviewer, then owner |
| — | Product adoption of `/1` (Twisted Tracker first; SUP-GRIT-R1 after owner D8) | `PRODUCT_INTEGRATION_INSTRUCTIONS_V1.md` | each product session; owner |

Unresolved mathematical questions stay recorded where they are (U9-2 open; Q-1..Q-6 bounds; M23-UC-1..4); no
statistical independence is claimed from uncorrelated spectral bins alone; no ISO/IEC/AES conformance is claimed;
no licensed standard is bought without the owner.
