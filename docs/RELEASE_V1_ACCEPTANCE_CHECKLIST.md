# DSP-Lab V1.0 release acceptance checklist (fixed; V1.0 direction s14)

One row per requirement, each with a measurable condition. Status values: **PASS**, **FAIL**, **NOT RUN**,
**BLOCKED** (waits for a named decision), **N/A** (with justification). A passing subset is never recorded as the
whole: a row is PASS only when its full condition holds. This list is fixed; rows are not added to make a release
look complete or removed to hide a gap. Status below is at **release candidate 1** (`RELEASE_V1_RC.md`); evidence is
in `results/v1.0-rc/` unless stated.

| ID | Requirement | Measurable condition | Status at RC1 | Evidence / next step |
|---|---|---|---|---|
| V1-AC-01a | M1 core accepted within scope | formal acceptance recorded | **PASS** | engineering approval 3 (`fc6cf25`) |
| V1-AC-01b | M2.1 advanced baseline accepted | formal acceptance and baseline recorded | **PASS** | review 7; `governance/baselines/M2_1_BASELINE.md` |
| V1-AC-01c | M2.2 bounded baseline | owner acceptance, restrictions enforced (2.5 kHz; F-M2.2-C1) | **PASS** (bounded) | OWNER-031 P4; LAB-BL22R2-001..005 pass |
| V1-AC-01d | M2.3 opt-in claim scope accepted | reviewer accepts `M2_3_FINAL_ACCEPTANCE_ENTRY_V1.md` | **BLOCKED** | reviewer (R1) |
| V1-AC-01e | M2.4 production statistics accepted within scope | reviewer accepts increments 1–2; E-T2/AC-RS-7 excluded and UNEVALUATED | **BLOCKED** | reviewer (R2) |
| V1-AC-01f | M2.5 evaluation, parallel processing and resource protection accepted | reviewer accepts; CRL-T1..T6 pass on Windows; 11.6-h evaluation excluded | **BLOCKED** | Windows evidence (D6), then reviewer (R3) |
| V1-AC-01g | M2.6 bounded reference library | owner acceptance within scope | **PASS** (bounded) | OWNER-031 P4 |
| V1-AC-01h | Product validation interface accepted | reviewer accepts `tg.product-validation/1` | **BLOCKED** | reviewer (R4) |
| V1-AC-02 | Correct installation | `smoke_install.py`: bundle checksums, new prefix, locked dependencies, wheel, `pip check`, version, `config verify`, smoke run: PASS on all three platforms | Linux x64 **PASS**; macOS, Windows **NOT RUN** | `smoke_linux_x64.json`; D6 |
| V1-AC-03 | Correct command-line operation | every documented command exits as documented (23 rows) on all three platforms | Linux **PASS** 23/23; others **NOT RUN** | same; D6 |
| V1-AC-04 | Correct report generation | JSON reports validate against `dsp-lab.report/2`; HTML written; re-render works | Linux **PASS**; others **NOT RUN** | full regression (schema tests), smoke rows "analyse", "report"; D6 |
| V1-AC-05 | Configuration integrity | `dsp-lab config verify`: 8/8 OK; index default 4.0.0; E-T2-frozen configuration files unchanged | **PASS** (Linux); three-platform at D6 | smoke "configurations verified"; E-T2 verifier 27/27 |
| V1-AC-06 | Dependency integrity | `check_locks.py` consistent for the three platforms; `pip check` clean; installs only with `--require-hashes` | **PASS** | `check_locks.txt`; smoke install row |
| V1-AC-07 | Test inventory consistency | `scripts/review/test_inventory.py --check` exit 0 | **PASS** | at the RC commit |
| V1-AC-08 | Licence inventory | every distribution has licence information; bundled-library items already reviewed; internal use only (OWNER-001, OWNER-014) | **PASS** | `licenses_linux_x64.json` (14 distributions; 4 known bundled-library items, unchanged dependencies) |
| V1-AC-09 | Complete deterministic regression | the full pytest suite on all three platforms with no failure | Linux **PASS** (local 3253 passed; CI 49186867652: 3254 passed, 39 skipped, 1 xfailed); macOS, Windows **NOT RUN** | `full_regression_*.txt`; D6 |
| V1-AC-10 | 198/198 lab validation cases | `dsp-lab validate-lab` 198 PASS on all three platforms | Linux **PASS** 198/198; others **NOT RUN** | `validate-lab_linux_x64.json`; D6 |
| V1-AC-11 | Strict expected failure preserved | F-M2.2-C1 remains one strict XFAIL | **PASS** (Linux: 1 xfailed) | full regression |
| V1-AC-12 | Supported cross-platform operation | binding run's cross-platform comparison passes | **NOT RUN** | D6 |
| V1-AC-13 | Shared product validation demonstrated | reference integration derived PASS with hashes recomputed; negative control derived FAIL; on all three platforms | Linux **PASS**; others **NOT RUN** | INT-PVI-01..07; smoke rows; D6 |
| V1-AC-14 | No unresolved critical defect | every V1.0 finding fixed with a reproducing test, or explicitly not a defect | **PASS** | F-V1-2 (M23-V1-01..03), F-V1-3 (CI-DIAG-V1-03), F-V1-4 (LAB-BL22R2-005) fixed; F-V1-1 is a decision, row 18 |
| V1-AC-15 | Accurate unsupported-condition reporting | M23-UC-1..4 declared; UNSUPPORTED never counted as PASS; POSIX CPU ceiling refused, never claimed | **PASS** (Linux) | M23-V1-05, INT-PVI-04, CRL-T8 |
| V1-AC-16 | Computing safeguards | LAB-MPM-001..015 and SCL-01..06 pass on all three platforms; CRL-T1..T6 pass on Windows; CRL-T7/T8 pass | Linux **PASS**; Windows and macOS **NOT RUN** | `M2_5_RESOURCE_PROTECTION_IMPLEMENTATION_V1.md`; D6 |
| V1-AC-17 | Complete release documentation | install, operations, interface, product instructions, checklist, roadmap, owner sheet; commands verified | **PASS** (verified on Linux; other platforms through rows 02–03) | `INSTALL_V1.md`, `OPERATIONS_GUIDE_V1.md` |
| V1-AC-18 | Reproducible release evidence | bundle rebuilt from the commit is byte-identical (REL-01); manifest and SHA256SUMS; **release version identity** set | bundle **PASS**; version identity **BLOCKED** | F-V1-1 (reviewer option A/B/C) |
| V1-AC-19 | Heritage protections | no heritage code or reference changed; heritage engines only under P2/P3 in manifests | **PASS** | no change to heritage sources; INT-PVI-03 |
| V1-AC-20 | Owner approvals | V1 (boundary), D6 (run), V2 (release and tag) | **BLOCKED** | owner sheet |

**Overall at RC1: not releasable.** Rows 01d–01f, 01h, 18 and 20 wait for decisions; rows 02–04, 09, 10, 12, 13 and
16 wait for the consolidated run (D6) on macOS and Windows. No row has failed.
