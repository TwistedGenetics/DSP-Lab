# DSP-Lab V1.0 release acceptance checklist (fixed; V1.0 direction s14)

One row per requirement, each with a measurable condition. Status values: **PASS**, **FAIL**, **NOT RUN**,
**BLOCKED** (waits for a named decision), **N/A** (with justification). A passing subset is never recorded as the
whole: a row is PASS only when its full condition holds. This list is fixed; rows are not added to make a release
look complete or removed to hide a gap. Status below is **after D6b** (binding run 49306526011 at `6427cb1`, `RELEASE_V1_0.md` s6B; D6 statuses at `33f6a89`, pre-validation at `5b308b8`); before that: **1.0.0 pre-validation** (`RELEASE_V1_0.md`; code `71c9075`, package `1.0.0`; the final source
commit is not fixed yet); evidence is in `results/v1.0/prevalidation/` unless stated. RC2 statuses: `RELEASE_V1_RC2.md`
and this file at `e7ca824`; RC1 statuses: `RELEASE_V1_RC.md` and this file at `569b620`.

| ID | Requirement | Measurable condition | Status after D6b | Evidence / next step |
|---|---|---|---|---|
| V1-AC-01a | M1 core accepted within scope | formal acceptance recorded | **PASS** | engineering approval 3 (`fc6cf25`) |
| V1-AC-01b | M2.1 advanced baseline accepted | formal acceptance and baseline recorded | **PASS** | review 7; `governance/baselines/M2_1_BASELINE.md` |
| V1-AC-01c | M2.2 bounded baseline | owner acceptance, restrictions enforced (2.5 kHz; F-M2.2-C1) | **PASS** (bounded) | OWNER-031 P4; LAB-BL22R2-001..005 pass at `71c9075` |
| V1-AC-01d | M2.3 opt-in claim scope accepted | reviewer accepts `M2_3_FINAL_ACCEPTANCE_ENTRY_V1.md` | **BLOCKED** | reviewer support (A1); final engineering acceptance after the binding evidence |
| V1-AC-01e | M2.4 production statistics accepted within scope | reviewer accepts increments 1–2; E-T2/AC-RS-7 excluded and UNEVALUATED | **BLOCKED** | reviewer support (A2); final acceptance after the binding evidence |
| V1-AC-01f | M2.5 evaluation, parallel processing and resource protection accepted | reviewer accepts; CRL-T1..T6 pass on Windows; 11.6-h evaluation excluded | **BLOCKED** (Windows evidence now complete) | D6b run 49306526011 at `6427cb1`: CRL-T1..T6, T3b and T9 PASS on Windows; SCL-01..06, SCL-08, LAB-MPM-015/015b PASS; final reviewer acceptance (R3) |
| V1-AC-01g | M2.6 bounded reference library | owner acceptance within scope | **PASS** (bounded) | OWNER-031 P4 |
| V1-AC-01h | Product validation interface accepted | reviewer accepts `tg.product-validation/1` | **BLOCKED** | reviewer support (A4); final acceptance after the binding evidence |
| V1-AC-02 | Correct installation | `smoke_install.py`: bundle checksums, new prefix, locked dependencies, wheel, `pip check`, version, `config verify`, smoke run: PASS on all three platforms | **PASS** at `6427cb1` (all three); final commit NOT RUN | D6b run 49306526011 at `6427cb1`: clean install 23/23 per platform; payload correspondence PASS (LIM-129); the F-V1-15 commit changes one test file (D6c) |
| V1-AC-03 | Correct command-line operation | every documented command exits as documented (23 rows) on all three platforms | **PASS** at `6427cb1` (all three); final commit NOT RUN | D6b run 49306526011 at `6427cb1`: 23/23 documented commands per platform, version `dsp-lab 1.0.0` |
| V1-AC-04 | Correct report generation | JSON reports validate against `dsp-lab.report/2`; HTML written; re-render works | **PASS** at `6427cb1` (all three) | D6b run 49306526011 at `6427cb1`: report schema tests and smoke rows "analyse", "report" pass on every leg |
| V1-AC-05 | Configuration integrity | `dsp-lab config verify`: 8/8 OK; index default 4.0.0; E-T2-frozen configuration files unchanged | **PASS** at `6427cb1` (all three) | D6b run 49306526011 at `6427cb1`: `config verify` exit 0; equivalence with the pre-configuration code (264 checks), configuration 1.0.0 (906) and 5.0.0 (1503) identical on every leg (W-3) |
| V1-AC-06 | Dependency integrity | `check_locks.py` consistent for the three platforms; `pip check` clean; installs only with `--require-hashes` | **PASS** at `6427cb1` (all three) | D6b run 49306526011 at `6427cb1`: lock check exit 0 per leg |
| V1-AC-07 | Test inventory consistency | `scripts/review/test_inventory.py --check` exit 0 | **PASS** | D6b run 49306526011 at `6427cb1`: Linux leg inventory step; `--check` at the F-V1-15 commit |
| V1-AC-08 | Licence inventory | every distribution has licence information; bundled-library items already reviewed; internal use only (OWNER-001, OWNER-014) | **PASS** at `6427cb1` (all three) | D6b run 49306526011 at `6427cb1`: licence inventory exit 0 per leg |
| V1-AC-09 | Complete deterministic regression | the full pytest suite on all three platforms with no failure | **FAIL** at `6427cb1` (Windows, 1 test) | D6b run 49306526011 at `6427cb1`: Linux 3267 passed 0 failed; macOS 3267 passed 0 failed; Windows 3269 passed, **1 failed** (REL-07, F-V1-15: test-only, fixed and reproduced locally); D6 at `495c7c9` kept (FAIL); needs D6c |
| V1-AC-10 | 198/198 lab validation cases | `dsp-lab validate-lab` 198 PASS on all three platforms | **PASS** at `6427cb1` (all three) | D6b run 49306526011 at `6427cb1`: 198/198 per platform |
| V1-AC-11 | Strict expected failure preserved | F-M2.2-C1 remains one strict XFAIL | **PASS** at `6427cb1` (all three) | D6b run 49306526011 at `6427cb1`: one strict xfail per leg |
| V1-AC-12 | Supported cross-platform operation | binding run's cross-platform comparison passes | **PASS** at `6427cb1` | D6b run 49306526011 at `6427cb1`: compatible, agreement within platform tolerance (1901 checks, all verdicts equal); M2.1 baseline regression identical on every leg |
| V1-AC-13 | Shared product validation demonstrated | reference integration derived PASS with hashes recomputed; negative control derived FAIL; on all three platforms | **PASS** at `6427cb1` (all three) | D6b run 49306526011 at `6427cb1`: INT-PVI tests and the smoke's product rows pass on every leg |
| V1-AC-14 | No unresolved critical defect | every V1.0 finding fixed with a reproducing test, or explicitly not a defect | **NOT RUN** (F-V1-15 fix not binding-validated) | F-V1-11..14 fixed and passing on every platform at D6b; F-V1-15 (REL-07 on Windows, test-only) fixed with a local reproduction; F-V1-5 deferred to V1.1 by the reviewer |
| V1-AC-15 | Accurate unsupported-condition reporting | M23-UC-1..4 declared; UNSUPPORTED never counted as PASS; POSIX CPU ceiling refused, never claimed | **PASS** at `6427cb1` (all three) | D6b run 49306526011 at `6427cb1`: M23-V1-05, INT-PVI-04/08 pass on every leg; CRL-T8 (POSIX refusal) on Linux and macOS |
| V1-AC-16 | Computing safeguards | LAB-MPM-001..015 and SCL-01..06 pass on all three platforms; CRL-T1..T6 pass on Windows; CRL-T7/T8 pass | **PASS** at `6427cb1` (all three) | D6b run 49306526011 at `6427cb1`: Linux and macOS: LAB-MPM, SCL-01..08, CRL-S/T7/T8 pass; Windows: CRL-T1..T6, T3b, T9, SCL-01..06, SCL-08, LAB-MPM-015/015b pass; no containment test skipped on Windows |
| V1-AC-17 | Complete release documentation | install, operations, interface, product instructions, checklist, roadmap, owner sheet; commands verified | **PASS** (verified on Linux; other platforms through rows 02–03) | `INSTALL_V1.md`, `OPERATIONS_GUIDE_V1.md`, interface docs, `M2_4_E_T2_ISOLATED_CHECKOUT.md` |
| V1-AC-18 | Reproducible release evidence | bundle rebuilt from the commit is byte-identical (REL-01); manifest and SHA256SUMS; **release version identity** set | **NOT RUN** (at the final source commit) | D6b run 49306526011 at `6427cb1`: Linux, macOS and this workspace payloads identical file for file; Windows P1/P2 only (LIM-129); final bundle after D6c |
| V1-AC-19 | Heritage protections | no heritage code or reference changed; heritage engines only under P2/P3 in manifests | **PASS** | no heritage source or reference changed (`git diff df713f4 71c9075`: version line, release scripts and two test files only); INT-PVI-03 |
| V1-AC-20 | Owner approvals | V1 (boundary), D6 (run), V2 (release and tag) | **BLOCKED** (V2) | V1 and D6 approved (OWNER-032); V2 withheld until the binding evidence and engineering acceptance are presented |

**Overall after D6b: not releasable yet.** Every row that needs platform evidence passes on all three platforms at
`6427cb1` except row 09 (one Windows failure in REL-07, a test-only defect, F-V1-15, fixed). Rows 02, 03, 09, 14
and 18 need the fixed commit validated (D6c, owner authorisation); rows 01d–01f and 01h wait for final engineering
acceptance; row 20 for V2.

After D6: **Overall after D6: not releasable.** Rows 09, 14 and 16 **FAIL** at `495c7c9` (Linux SCL-05; Windows M24-ET2D1-08,
REL-05, CRL-T3); the corrections change the source, so rows 02, 03 and 18 must be repeated at the corrected final
commit in one more binding run (D6b, owner authorisation; F-V1-14 needs the reviewer first). Rows 01d–01f and 01h
wait for final engineering acceptance, row 20 for V2. Passing at `495c7c9` on all three platforms: 02–08, 10–13.

**Overall at 1.0.0 pre-validation: not releasable.** Rows 01d–01f and 01h wait for the reviewer (the answer to RC2
is not in the repository); row 20 waits for V2; rows 02–04, 09, 10, 12, 13, 14 and 16 wait for D6 on macOS and
Windows; row 18 moved from PASS to NOT RUN because it now names the final source commit, which is not fixed yet.
No row has failed. The CRLF suite failure (F-V1-10) is kept as evidence and fixed.

At RC2: Rows 01d–01f, 01h and 20 wait for decisions (reviewer R1–R4; owner V1, D6,
V2); rows 02–04, 09, 10, 12, 13, 14 and 16 wait for the consolidated run (D6) on macOS and Windows. No row has failed.
Row 18 moved from BLOCKED to PASS (F-V1-1 resolved by option B; version 1.0.0rc2); row 14 moved from PASS to NOT RUN
(F-V1-7 can only be reproduced on Windows).
