# DSP-Lab V1.0 release candidate 1 (answers the V1.0 direction of 13 December 2026)

**A release candidate for independent review, not a release.** Nothing was published, tagged, promoted or run on the
owner's machines; E-T2 was not run; no product repository was changed; no workflow was activated or added.
Four things kept apart: engineering recommendation · verified acceptance · owner authorisation · release approval.

| | |
|---|---|
| Source commit (RC1) | **`ab497215aaff07f9146286777d118c27769019d7`** on `development/m2-advanced` (records follow in a later commit that changes no code) |
| Reviewed starting point | `7fd0100` (round 17 checkpoint 1); no uncommitted or newer local work existed |
| Proposed release version | **1.0.0** (this candidate: label `v1.0-rc1`). The package itself still says `0.3.0.dev1`: the string lives in an E-T2-frozen file (F-V1-1, reviewer option A/B/C) |
| Distribution | reproducible bundle from the commit: `.venv/bin/python scripts/release/build_release.py --label v1.0-rc1 --out dist/v1.0-rc1` (wheel, whole-repository source archive, hashed locks, installers, manifest, SHA256SUMS; byte-identical on rebuild); internal use only (OWNER-014) |
| Install | `docs/INSTALL_V1.md` (bundle into an isolated prefix, or source checkout) |
| Use | `docs/OPERATIONS_GUIDE_V1.md` (every command verified at this candidate on Linux x64) |
| Checklist | `docs/RELEASE_V1_ACCEPTANCE_CHECKLIST.md` (fixed, 27 rows) |
| Roadmap | `docs/RELEASE_V1_ROADMAP.md` (critical path; V1.1 deferrals) |
| Owner decisions | `docs/governance/DECISION_SHEET_R16_OWNER.md`, "After the V1.0 release candidate" |

## 1. What was completed in this delivery

| Direction | Delivered | Record |
|---|---|---|
| s3 M2.3 | final acceptance entry; **F-V1-2 fixed**: an empty below-frequency aggregate (and non-numeric fields) could reach a verdict as 0.0 / an empty list; now refused (M23-V1-01..03, reproduced before the fix); unsupported conditions M23-UC-1..4 declared and assessable per call; compatibility (8 configurations, default 4.0.0, report schema 2) | `M2_3_FINAL_ACCEPTANCE_ENTRY_V1.md` |
| s4 E-T2 | execution-readiness record; 23/23 frozen files unchanged; verifier 27/27 at `58a5647` (and re-run at RC1, s3 below); not run | `M2_4_E_T2_EXECUTION_READINESS_V1.md` |
| s5 M2.5 | Windows job objects (hard CPU cap profiles BENCH-LP / SAFE-n, worker, memory, priority, containment, kill-on-close, race-free trampoline, accounting), G-1 boot-bound permission failing closed, CRL-T1..T8, LAB-MPM-015; exit codes INCOMPLETE 4 / ABORTED 3 unchanged | `M2_5_RESOURCE_PROTECTION_IMPLEMENTATION_V1.md` |
| s6 interface | `tg.product-validation/1`: schema, standard-library validator, `dsp-lab-product validate / migrate / schema`, isolated reference integration (derived PASS; negative control FAIL), compatibility and migration policy, product instructions, TG-Development read-only (BM-OWNER-009 preserved) | `integration/PRODUCT_VALIDATION_INTERFACE_V1.md`, `…INSTRUCTIONS_V1.md` |
| s7 packaging | reproducible bundle builder, `install.sh` / `install.ps1` (checksums first, new prefix only, hashed locks, smoke), clean-install smoke with 23 documented commands, REL-01..04 | `INSTALL_V1.md` |
| s8 documentation | operations guide (13 topics), README | `OPERATIONS_GUIDE_V1.md` |
| s9 diagnostic workflow | reviewed, still inactive; **F-V1-3 fixed** (free-text reason could close the summary's code fence) | `ci/M1_DIAGNOSTIC_WORKFLOW_REVIEW_V1.md` |
| s10 M2.7–M2.10 | V1.1 roadmap in priority M2.10, M2.9, M2.8, M2.7; nothing executed (roadmap review pending) | `RELEASE_V1_ROADMAP.md` s4 |
| s14–s17 | checklist, roadmap and critical path, owner sheet, binding-only release-smoke step in m1-core for D6 | as listed |

**F-V1-4 (found by the full local regression before any push, fixed):** the interface's first version added a
`product` subcommand to `src/dsp_lab/cli.py`, which is an M2.2 baseline gate-enforcement file (LAB-BL22R2-005 failed).
The file was restored byte-identical and the interface got its own entry point (`dsp-lab-product`,
`python -m dsp_lab.integration`). No baseline file is changed at RC1.

## 2. Findings

| ID | Finding | Label | State |
|---|---|---|---|
| F-V1-1 | the package version string is in an E-T2-frozen file | verified | decision for the reviewer (A: run E-T2 first, recommended; B: run E-T2 from a dedicated checkout; C: re-freeze) |
| F-V1-2 | empty below-frequency claim-scope aggregate returned 0.0 to a verdict | verified (reproduced) | fixed, tests |
| F-V1-3 | unvalidated diagnostic reason could add Markdown to the summary (no shell risk) | verified | fixed in the validator, test |
| F-V1-4 | an M2.2 enforcement file was edited during development | verified (caught by LAB-BL22R2-005 locally) | reverted before push |

## 3. Regression and validation at RC1 (Linux x64, this workspace, CPython 3.13.18)

| Check | Result | Record (`results/v1.0-rc/` unless stated) |
|---|---|---|
| Full pytest suite at `ab49721` | **3253 passed, 40 skipped, 1 xfailed (F-M2.2-C1, strict), 0 failed**, 13 min 59 s; skips state their reason (product driver builds, Windows-only CRL-T1..T6, platform-only tests) | `full_regression_ab49721….txt` |
| Earlier full run at `0b1bb0c` | 1 failed (LAB-BL22R2-005, F-V1-4), fixed before any push | not committed (superseded; finding recorded here) |
| Lab self-validation | **198/198 PASS** (`validate-lab`, about 2 min) | `validate-lab_linux_x64.json` |
| E-T2 freeze verifier at `ab49721` | **27/27 PASS** on a clean tracked tree (a first attempt with STATUS.md modified failed F2f, the clean-tree check, as designed) | `results/m2.4/e_t2_d1_verification/verification_v1_rc1_ab49721.json` |
| Release bundle `v1.0-rc1` | built at `ab49721`; byte-identical on rebuild (REL-01); wheel `4aa41d91…`, source archive `7c7d846d…` (140 MB, the whole repository) | `bundle/RELEASE_MANIFEST.json`, `bundle/SHA256SUMS.txt` |
| Clean install + documented commands | **23/23 PASS** (install refuses an existing prefix; checksums; hashed locks; every command exits as documented) | `smoke_linux_x64.json` |
| Locks | consistent for macos-arm64, windows-x64, linux-x64 (CPython 3.13.17) | `check_locks.txt` |
| Licences | 14 distributions, all with licence information; 4 known bundled-library items (GCC runtime, libquadmath in NumPy and SciPy), unchanged | `licenses_linux_x64.json` |
| Test inventory | up to date (`--check` exit 0) | `docs/TEST_INVENTORY.md` |
| CI | routine m1-core Linux run **49186867652 success** at `206dab1` (code identical to `ab49721`): 3254 passed, 39 skipped, 1 xfailed; validate-lab 198/198; configuration equivalence, M2.1 baseline regression and inventory checks pass; the binding-only release-smoke step correctly skipped. Estimated gross ≈ $0.04 (CI_BUDGET rates, not billing) | GitHub Actions |

The bundle itself is not committed (AGENTS rule 8: no binaries in Git; the source archive alone is 140 MB): it is
rebuilt from the commit and checked against `bundle/SHA256SUMS.txt`.

## 4. Cross-platform evidence available

None new for macOS and Windows at RC1: the routine CI is Linux-only by policy. The consolidated run (owner D6) covers
all three platforms with full regression, 198 cases, the release smoke (new binding-only step, for the reviewer to
check first), configuration and dependency verification and the cross-platform comparison. The last three-platform
binding evidence remains run 48675690850 at `61cc3f3` (round 16).

## 5. Known limitations (V1.0 scope)

LIM-117..125 stand. Added: M23-UC-1..4 (claim scope); RP-L1..L5 (resource protection: no Windows evidence yet; Fast
Startup; nested jobs; no POSIX CPU ceiling; hybrid CPUs approximate); the package version string (F-V1-1); the
interface is demonstrated on a reference engine, no product has adopted it; E-T2, AC-RS-7 and the M2.5 binding
evaluation are outside V1.0.

## 6. What the reviewer is asked to decide

1. M2.3 opt-in acceptance (entry s1). 2. M2.4 production increments accepted within scope, E-T2/AC-RS-7 excluded.
3. M2.5 scope and the resource-protection implementation (incl. G-1), Windows evidence to follow at D6.
4. `tg.product-validation/1` as the V1.0 interface. 5. F-V1-1 option. 6. E-T2 freeze verification (unchanged
request). 7. The binding-only release-smoke step in m1-core, before D6. 8. The diagnostic workflow diff with F-V1-3
(optional for V1.0). 9. The V1.1 roadmap order.

## 7. Owner decisions outstanding

V1 release boundary (blocks V1.0) · D6 consolidated run (blocks V1.0) · V2 final release and tag (last) · D1 only for
F-V1-1 option A · D2, D3, D4, D5, D7, D8 and L1–L5 do not block V1.0.
