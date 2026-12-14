# DSP-Lab V1.0 release acceptance checklist (fixed; V1.0 direction s14)

One row per requirement, each with a measurable condition. Status values: **PASS**, **FAIL**, **NOT RUN**,
**BLOCKED** (waits for a named decision), **N/A** (with justification). A passing subset is never recorded as the
whole: a row is PASS only when its full condition holds. This list is fixed; rows are not added to make a release
look complete or removed to hide a gap. Status below is at **1.0.0 pre-validation** (`RELEASE_V1_0.md`; code `71c9075`, package `1.0.0`; the final source
commit is not fixed yet); evidence is in `results/v1.0/prevalidation/` unless stated. RC2 statuses: `RELEASE_V1_RC2.md`
and this file at `e7ca824`; RC1 statuses: `RELEASE_V1_RC.md` and this file at `569b620`.

| ID | Requirement | Measurable condition | Status at 1.0.0 pre-validation | Evidence / next step |
|---|---|---|---|---|
| V1-AC-01a | M1 core accepted within scope | formal acceptance recorded | **PASS** | engineering approval 3 (`fc6cf25`) |
| V1-AC-01b | M2.1 advanced baseline accepted | formal acceptance and baseline recorded | **PASS** | review 7; `governance/baselines/M2_1_BASELINE.md` |
| V1-AC-01c | M2.2 bounded baseline | owner acceptance, restrictions enforced (2.5 kHz; F-M2.2-C1) | **PASS** (bounded) | OWNER-031 P4; LAB-BL22R2-001..005 pass at `71c9075` |
| V1-AC-01d | M2.3 opt-in claim scope accepted | reviewer accepts `M2_3_FINAL_ACCEPTANCE_ENTRY_V1.md` | **BLOCKED** | entry A1 of `RELEASE_V1_RC2_ACCEPTANCE_ENTRIES.md` ready; reviewer (R1): the answer to RC2 is not in the repository |
| V1-AC-01e | M2.4 production statistics accepted within scope | reviewer accepts increments 1–2; E-T2/AC-RS-7 excluded and UNEVALUATED | **BLOCKED** | entry A2 ready; reviewer (R2) |
| V1-AC-01f | M2.5 evaluation, parallel processing and resource protection accepted | reviewer accepts; CRL-T1..T6 pass on Windows; 11.6-h evaluation excluded | **BLOCKED** | entry A3 (F-V1-7, F-V1-8 fixed); CRL-T1..T6 and T9 on Windows at D6, then reviewer (R3) |
| V1-AC-01g | M2.6 bounded reference library | owner acceptance within scope | **PASS** (bounded) | OWNER-031 P4 |
| V1-AC-01h | Product validation interface accepted | reviewer accepts `tg.product-validation/1` | **BLOCKED** | entry A4 (F-V1-6 fixed, INT-PVI-08); reviewer (R4) |
| V1-AC-02 | Correct installation | `smoke_install.py`: bundle checksums, new prefix, locked dependencies, wheel, `pip check`, version, `config verify`, smoke run: PASS on all three platforms | Linux x64 **PASS** (1.0.0 bundle at `bb1e832`, pre-validation); macOS, Windows **NOT RUN** | `smoke_linux_x64_bb1e832.json`; again at the final source commit and on every platform at D6 |
| V1-AC-03 | Correct command-line operation | every documented command exits as documented (23 rows) on all three platforms | Linux **PASS** 23/23 (version row `dsp-lab 1.0.0`); others **NOT RUN** | same; D6 |
| V1-AC-04 | Correct report generation | JSON reports validate against `dsp-lab.report/2`; HTML written; re-render works | Linux **PASS**; others **NOT RUN** | full regression at `71c9075` (schema tests), smoke rows "analyse", "report"; D6 |
| V1-AC-05 | Configuration integrity | `dsp-lab config verify`: 8/8 OK; index default 4.0.0; E-T2-frozen configuration files unchanged | **PASS** (Linux); three-platform at D6 | smoke "configurations verified" 8/8; default 4.0.0; E-T2-frozen configuration files unchanged (ET2-ISO-03) |
| V1-AC-06 | Dependency integrity | `check_locks.py` consistent for the three platforms; `pip check` clean; installs only with `--require-hashes` | **PASS** | `run_m1_checks` lock check at `71c9075` (consistent for the three platforms); smoke install row |
| V1-AC-07 | Test inventory consistency | `scripts/review/test_inventory.py --check` exit 0 | **PASS** | `test_inventory.py --check` exit 0 at `71c9075` (REL-06 added) |
| V1-AC-08 | Licence inventory | every distribution has licence information; bundled-library items already reviewed; internal use only (OWNER-001, OWNER-014) | **PASS** | licence inventory at `71c9075` (dependencies unchanged since RC2: same locks); RC2 record `results/v1.0-rc2/licenses_linux_x64.json` |
| V1-AC-09 | Complete deterministic regression | the full pytest suite on all three platforms with no failure | Linux **PASS** (local and CI 49252703872 at `71c9075`: 3263 passed, 40 skipped, 1 xfailed, 0 failed); macOS, Windows **NOT RUN**; CRLF suite at `bb1e832` **failed 1** (F-V1-10, fixed; targeted CRLF rerun 3/3) | `full_regression_71c9075.txt`, `crlf_suite_bb1e832_FAILED.txt`; D6 |
| V1-AC-10 | 198/198 lab validation cases | `dsp-lab validate-lab` 198 PASS on all three platforms | Linux **PASS** 198/198 (verdicts and 1160 measurements identical to RC2); others **NOT RUN** | `validate_lab_comparison_rc2_9b58fda.json`; D6 |
| V1-AC-11 | Strict expected failure preserved | F-M2.2-C1 remains one strict XFAIL | **PASS** (Linux: 1 xfailed) | full regression |
| V1-AC-12 | Supported cross-platform operation | binding run's cross-platform comparison passes | **NOT RUN** | D6 |
| V1-AC-13 | Shared product validation demonstrated | reference integration derived PASS with hashes recomputed; negative control derived FAIL; on all three platforms | Linux **PASS**; others **NOT RUN** | INT-PVI-01..08; smoke rows; D6 |
| V1-AC-14 | No unresolved critical defect | every V1.0 finding fixed with a reproducing test, or explicitly not a defect | **NOT RUN** | F-V1-1 (option B), F-V1-2..4, F-V1-6, F-V1-8, F-V1-9 (REL-06), F-V1-10 (ET2-ISO-02 on CRLF) fixed with reproducing tests; F-V1-7 fixed, its Windows test CRL-T9 runs only at D6; F-V1-5 (E-T2 resume, outside V1.0) reported for a reviewer decision |
| V1-AC-15 | Accurate unsupported-condition reporting | M23-UC-1..4 declared; UNSUPPORTED never counted as PASS; POSIX CPU ceiling refused, never claimed | **PASS** (Linux) | M23-V1-05, INT-PVI-04, INT-PVI-08, CRL-T8 |
| V1-AC-16 | Computing safeguards | LAB-MPM-001..015 and SCL-01..06 pass on all three platforms; CRL-T1..T6 pass on Windows; CRL-T7/T8 pass | Linux **PASS**; Windows and macOS **NOT RUN** | LAB-MPM-001..016, SCL-01..07, CRL-S1..S5, CRL-T7/T8 pass on Linux; CRL-T1..T6, T9 on Windows at D6 |
| V1-AC-17 | Complete release documentation | install, operations, interface, product instructions, checklist, roadmap, owner sheet; commands verified | **PASS** (verified on Linux; other platforms through rows 02–03) | `INSTALL_V1.md`, `OPERATIONS_GUIDE_V1.md`, interface docs, `M2_4_E_T2_ISOLATED_CHECKOUT.md` |
| V1-AC-18 | Reproducible release evidence | bundle rebuilt from the commit is byte-identical (REL-01); manifest and SHA256SUMS; **release version identity** set | **NOT RUN** (at the final source commit) | version identity `1.0.0` set (REL-05) and the manifest status fixed (F-V1-9, REL-06); pre-validation bundle at `bb1e832` byte-identical on rebuild; the final bundle waits for the final source commit |
| V1-AC-19 | Heritage protections | no heritage code or reference changed; heritage engines only under P2/P3 in manifests | **PASS** | no heritage source or reference changed (`git diff df713f4 71c9075`: version line, release scripts and two test files only); INT-PVI-03 |
| V1-AC-20 | Owner approvals | V1 (boundary), D6 (run), V2 (release and tag) | **BLOCKED** (V2) | V1 and D6 approved (OWNER-032); V2 withheld until the binding evidence and engineering acceptance are presented |

**Overall at 1.0.0 pre-validation: not releasable.** Rows 01d–01f and 01h wait for the reviewer (the answer to RC2
is not in the repository); row 20 waits for V2; rows 02–04, 09, 10, 12, 13, 14 and 16 wait for D6 on macOS and
Windows; row 18 moved from PASS to NOT RUN because it now names the final source commit, which is not fixed yet.
No row has failed. The CRLF suite failure (F-V1-10) is kept as evidence and fixed.

At RC2: Rows 01d–01f, 01h and 20 wait for decisions (reviewer R1–R4; owner V1, D6,
V2); rows 02–04, 09, 10, 12, 13, 14 and 16 wait for the consolidated run (D6) on macOS and Windows. No row has failed.
Row 18 moved from BLOCKED to PASS (F-V1-1 resolved by option B; version 1.0.0rc2); row 14 moved from PASS to NOT RUN
(F-V1-7 can only be reproduced on Windows).
