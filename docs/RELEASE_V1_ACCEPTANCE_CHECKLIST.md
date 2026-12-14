# DSP-Lab V1.0 release acceptance checklist (fixed; V1.0 direction s14)

One row per requirement, each with a measurable condition. Status values: **PASS**, **FAIL**, **NOT RUN**,
**BLOCKED** (waits for a named decision), **N/A** (with justification). A passing subset is never recorded as the
whole: a row is PASS only when its full condition holds. This list is fixed; rows are not added to make a release
look complete or removed to hide a gap. Status below is **after D6c at the final source commit `a698181`** (binding run 49339345877, `RELEASE_V1_0.md` s6C; comparison and payload correspondence on the recovered evidence s6D; D6b statuses at `4d14679`, D6 at `33f6a89`, pre-validation at `5b308b8`); before that: **1.0.0 pre-validation** (`RELEASE_V1_0.md`; code `71c9075`, package `1.0.0`; the final source
commit is not fixed yet); evidence is in `results/v1.0/prevalidation/` unless stated. RC2 statuses: `RELEASE_V1_RC2.md`
and this file at `e7ca824`; RC1 statuses: `RELEASE_V1_RC.md` and this file at `569b620`.

| ID | Requirement | Measurable condition | Status at `a698181` (final: D6c, s6D, final acceptance row 28, V2 OWNER-035) | Evidence / next step |
|---|---|---|---|---|
| V1-AC-01a | M1 core accepted within scope | formal acceptance recorded | **PASS** | engineering approval 3 (`fc6cf25`) |
| V1-AC-01b | M2.1 advanced baseline accepted | formal acceptance and baseline recorded | **PASS** | review 7; `governance/baselines/M2_1_BASELINE.md` |
| V1-AC-01c | M2.2 bounded baseline | owner acceptance, restrictions enforced (2.5 kHz; F-M2.2-C1) | **PASS** (bounded) | OWNER-031 P4; LAB-BL22R2-001..005 pass at `71c9075` |
| V1-AC-01d | M2.3 opt-in claim scope accepted | reviewer accepts `M2_3_FINAL_ACCEPTANCE_ENTRY_V1.md` | **PASS** (bounded) | reviewer final bounded acceptance of A1 on the submitted evidence (ENGINEERING_APPROVALS row 28); FA-05, FA-06 PASS. Before: reviewer support (A1, rows 24–26); bounded record `RELEASE_V1_0_ACCEPTANCE_RECORDS.md` A1; final acceptance on the complete D6c evidence |
| V1-AC-01e | M2.4 production statistics accepted within scope | reviewer accepts increments 1–2; E-T2/AC-RS-7 excluded and UNEVALUATED | **PASS** (bounded) | reviewer final bounded acceptance of A2 (row 28); E-T2 and AC-RS-7 stay excluded and UNEVALUATED; FA-07 PASS. Before: reviewer support (A2); record A2; E-T2 and AC-RS-7 excluded and UNEVALUATED |
| V1-AC-01f | M2.5 evaluation, parallel processing and resource protection accepted | reviewer accepts; CRL-T1..T6 pass on Windows; 11.6-h evaluation excluded | **PASS** (bounded) | reviewer final bounded acceptance of A3 (row 28); 11.6-h evaluation excluded; FA-08 (Windows CRL-T1..T6, T3b, T9 passed, none skipped), FA-09 PASS. Before: D6c run 49339345877 at `a698181`: CRL-T1..T6, T3b, T9 pass on Windows (no skip), SCL and LAB-MPM pass on all three; record A3; reviewer R3 |
| V1-AC-01g | M2.6 bounded reference library | owner acceptance within scope | **PASS** (bounded) | OWNER-031 P4 |
| V1-AC-01h | Product validation interface accepted | reviewer accepts `tg.product-validation/1` | **PASS** (bounded) | reviewer final bounded acceptance of A4 (row 28); FA-10 PASS. Before: reviewer support (A4); record A4 |
| V1-AC-02 | Correct installation | `smoke_install.py`: bundle checksums, new prefix, locked dependencies, wheel, `pip check`, version, `config verify`, smoke run: PASS on all three platforms | **PASS** | D6c run 49339345877 at `a698181`: clean install from each leg's bundle of the final commit, 23/23 on Linux x64, macOS ARM64, Windows x64 (job logs); this workspace 23/23 |
| V1-AC-03 | Correct command-line operation | every documented command exits as documented (23 rows) on all three platforms | **PASS** | D6c run 49339345877 at `a698181`: 23/23 documented commands per platform, version `dsp-lab 1.0.0` |
| V1-AC-04 | Correct report generation | JSON reports validate against `dsp-lab.report/2`; HTML written; re-render works | **PASS** | D6c run 49339345877 at `a698181`: report schema tests and smoke rows "analyse", "report" pass on every leg |
| V1-AC-05 | Configuration integrity | `dsp-lab config verify`: 8/8 OK; index default 4.0.0; E-T2-frozen configuration files unchanged | **PASS** | D6c run 49339345877 at `a698181`: `config verify` exit 0 per leg; equivalence 264/906/1503 checks identical on every leg |
| V1-AC-06 | Dependency integrity | `check_locks.py` consistent for the three platforms; `pip check` clean; installs only with `--require-hashes` | **PASS** | D6c run 49339345877 at `a698181`: lock check exit 0 per leg |
| V1-AC-07 | Test inventory consistency | `scripts/review/test_inventory.py --check` exit 0 | **PASS** | D6c run 49339345877 at `a698181`: Linux leg "inventory up to date" |
| V1-AC-08 | Licence inventory | every distribution has licence information; bundled-library items already reviewed; internal use only (OWNER-001, OWNER-014) | **PASS** | D6c run 49339345877 at `a698181`: licence inventory exit 0 per leg |
| V1-AC-09 | Complete deterministic regression | the full pytest suite on all three platforms with no failure | **PASS** | D6c run 49339345877 at `a698181`: Linux 3267 passed, macOS 3267 passed, Windows 3270 passed, **0 failed** on every platform, 1 strict xfail each; D6 and D6b failures kept as history |
| V1-AC-10 | 198/198 lab validation cases | `dsp-lab validate-lab` 198 PASS on all three platforms | **PASS** | D6c run 49339345877 at `a698181`: 198/198 on every platform |
| V1-AC-11 | Strict expected failure preserved | F-M2.2-C1 remains one strict XFAIL | **PASS** | D6c run 49339345877 at `a698181`: one strict xfail per leg |
| V1-AC-12 | Supported cross-platform operation | binding run's cross-platform comparison passes | **PASS** (comparison run outside CI on the binding run's evidence, s6D; method accepted by the reviewer, row 28) | D6c run 49339345877 at `a698181`: the three legs' artifacts (SHA-256 equal to GitHub's digests) compared with `compare_platforms.py` at `a698181`: compatible, agreement within platform tolerance, exit 0; 1901 checks, 0 verdict mismatches, case verdicts equal (`ci-evidence/run-49339345877-a698181…/comparison/`); the CI comparison job itself did not start ("an Actions budget is preventing further use"); D6 and D6b comparisons passed (compatible, all verdicts equal); per-leg M2.1 baseline regression identical on all three |
| V1-AC-13 | Shared product validation demonstrated | reference integration derived PASS with hashes recomputed; negative control derived FAIL; on all three platforms | **PASS** | D6c run 49339345877 at `a698181`: INT-PVI tests and the smoke's product rows pass on every leg |
| V1-AC-14 | No unresolved critical defect | every V1.0 finding fixed with a reproducing test, or explicitly not a defect | **PASS** | F-V1-1..4, 6..15 fixed with reproducing tests and passing on all three platforms at D6c; F-V1-5 deferred to V1.1 by the reviewer (outside V1.0) |
| V1-AC-15 | Accurate unsupported-condition reporting | M23-UC-1..4 declared; UNSUPPORTED never counted as PASS; POSIX CPU ceiling refused, never claimed | **PASS** | D6c run 49339345877 at `a698181`: no failure on any leg; CRL-T8 (POSIX refusal) on Linux and macOS |
| V1-AC-16 | Computing safeguards | LAB-MPM-001..015 and SCL-01..06 pass on all three platforms; CRL-T1..T6 pass on Windows; CRL-T7/T8 pass | **PASS** | D6c run 49339345877 at `a698181`: Windows CRL-T1..T6, T3b, T9, SCL-01..06, SCL-08, LAB-MPM-015/015b pass with no containment test skipped; Linux and macOS LAB-MPM, SCL-01..08, CRL-S, T7, T8 pass |
| V1-AC-17 | Complete release documentation | install, operations, interface, product instructions, checklist, roadmap, owner sheet; commands verified | **PASS** | install, operations, interface, product instructions, checklist, roadmap, owner sheet, release report `RELEASE_V1_0.md`, acceptance records |
| V1-AC-18 | Reproducible release evidence | bundle rebuilt from the commit is byte-identical (REL-01); manifest and SHA256SUMS; **release version identity** set | **PASS** | bundle at `a698181` byte-identical on rebuild (REL-01), tied to the commit by content, version 1.0.0 (REL-05/06); D6c run 49339345877 at `a698181`: each leg built version 1.0.0 from `a698181` with a consistent RECORD; payload correspondence PASS for all six pairs (s6D): Linux = macOS = this workspace (payload manifest `c6015b71…` byte-identical), Windows P1/P2 only; final bundle rebuilt with identical `SHA256SUMS.txt` (`c3d2d073…`, `RELEASE_V1_0.md` s4) |
| V1-AC-19 | Heritage protections | no heritage code or reference changed; heritage engines only under P2/P3 in manifests | **PASS** | no heritage source or reference changed in V1.0 (`git diff df713f4 a698181`: release scripts, scaling package memory query, E-T2 closure audit paths, tests, workflow, docs) |
| V1-AC-20 | Owner approvals | V1 (boundary), D6 (run), V2 (release and tag) | **PASS** | V2 approved by the owner (OWNER-035: release of 1.0.0 at `a698181`, `SHA256SUMS.txt` `c3d2d073…`, payload manifest `c6015b71…`, tag `v1.0.0`), conditional on final engineering acceptance, which is recorded (row 28; FA-01..FA-17 17/17). Before: V1 (OWNER-032), D6/D6b/D6c (OWNER-032..034) approved; V2 withheld until final acceptance |

**Released:** tag `v1.0.0` (object `c0dd0d98…`) verified at `a698181` on 14 Dec 2026; V1.0 complete, phase closed.

**Final, at `a698181`: 27 of 27 rows PASS (01c, 01d–01f, 01g and 01h bounded), 0 FAIL, 0 NOT RUN, 0 BLOCKED; every acceptance
condition satisfied, no condition weakened.** Final engineering acceptance: ENGINEERING_APPROVALS row 28 (bounded, on the
submitted evidence), with DSP-Lab's checks FA-01..FA-17 17/17 PASS; owner V2: OWNER-035. Rows 12 and 18 rest on the
comparison and payload correspondence run by DSP-Lab outside CI on the binding run's digest-verified evidence (method
accepted, row 28); GitHub's comparison and evidence jobs of run 49339345877 never ran.

After the D6c evidence recovery (s6D): 22 rows PASS, 0 FAIL, 0 NOT RUN, 5 BLOCKED; not releasable yet.
Rows 01d–01f and 01h wait for the reviewer's final engineering acceptance (A1–A8 submitted on the complete evidence);
row 20 for V2 after it. Rows 12 and 18 rest on a comparison run by DSP-Lab outside CI (reviewer to confirm the route).

Before the recovery: **Overall at `a698181` (D6c): 20 rows PASS, 0 FAIL; not releasable yet.** Row 12 (cross-platform comparison) and the
cross-leg half of row 18 are NOT RUN because the comparison and evidence jobs were not started (Actions budget);
rows 01d–01f and 01h wait for final engineering acceptance; row 20 for V2.

After D6b: **Overall after D6b: not releasable yet.** Every row that needs platform evidence passes on all three platforms at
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
