# DSP-Lab V1.0 (1.0.0): final release package — status after the owner's V1 and D6 approvals (OWNER-032)

**Not a release.** Nothing was published, tagged or promoted, nothing ran on the owner's machines, E-T2 was not run,
no product repository was changed and no workflow was added or activated. Four things are kept apart: submitted
implementation evidence · independent engineering verification · owner authorisation · release acceptance.

| | |
|---|---|
| Owner decisions | OWNER-032 (14 Dec 2026): **V1 approved**, **D6 approved** (one run, at the final 1.0.0 source commit), **V2 withheld** |
| Package version | **`1.0.0`** everywhere (`pyproject.toml`, `__version__`, both commands, file names, manifest; REL-05) |
| Intended final source commit | **not yet fixed**: the code at `71c9075` plus whatever the reviewer's pre-validation conditions require (s5). Its message will carry `[evidence]`, so its push is the one D6 run |
| Distribution | `.venv/bin/python scripts/release/build_release.py --label 1.0.0 --out dist/1.0.0` from a clean checkout of the source commit (REL-01: byte-identical on rebuild); internal use only (OWNER-014) |
| Install | `docs/INSTALL_V1.md` (verify `SHA256SUMS.txt`, then `install.sh` / `install.ps1` into a new prefix) |
| Acceptance entries | `RELEASE_V1_RC2_ACCEPTANCE_ENTRIES.md` A1–A8 (unchanged since RC2; the reviewer's answer is not in the repository, s5) |
| Checklist | `RELEASE_V1_ACCEPTANCE_CHECKLIST.md` (the fixed 27 rows, at 1.0.0 pre-validation) |
| Records | `results/v1.0/` (pre-validation records in `prevalidation/`) |

## 1. Owner decisions recorded (OWNER-032)

V1: the fixed scope of `RELEASE_V1_RC2.md` s1; E-T2 execution, AC-RS-7 acceptance, the 11.6-hour evaluation,
M2.7–M2.10 and OctaMED/UADE research are V1.1 and are not described as done anywhere. D6: one consolidated binding run
on GitHub-hosted runners (Linux x64, macOS ARM64, Windows x64), estimated gross $0.60–$1.00 accepted within the
monthly limit, after the pre-validation engineering conditions are met, validating the 1.0.0 distribution against its
exact source commit. V2: withheld until the binding evidence and independent engineering acceptance are presented.
Local MacBook and i9 computing, self-hosted runners and the TG-Development Build Manager stay off; Music Production
Mode protections are mandatory; no additional V1.0 features.

## 2. What was done since RC2

| Commit | Change |
|---|---|
| `d8b2fcf` | TASK.md (owner message, verbatim) |
| `22613e2` | OWNER-032; decision sheet answered; owner message archived (`reviews/2026-12-14_25_…`, SHA-256 `97015e49…`) |
| `9b58fda` | **Version 1.0.0**: `pyproject.toml` and the `__version__` line (the only line ET2-ISO-03 allows to differ); installers and install docs; **F-V1-9** fixed (REL-06) |
| `bb1e832` | Install, operations and README wording for 1.0.0 (not a release until V2) |
| `71c9075` | **F-V1-10** fixed (ET2-ISO-02 on a CRLF checkout) |

| ID | Finding | Label | State |
|---|---|---|---|
| F-V1-9 | the release builder wrote "release candidate: not a release…" into every manifest, so a 1.0.0 bundle would have called itself a release candidate after V2 | verified | fixed: the status depends on the version kind and never states its own approval; REL-06 (fails on the RC2 builder) |
| F-V1-10 | ET2-ISO-02's "no version line" control removed the line with a regular expression that does not match CRLF bytes, so on a Windows checkout the control was vacuous and the test failed; the isolation check itself (`version_normalised`) handles CRLF and was correct | verified, reproduced (`crlf_suite.sh` at `bb1e832`: 1 failed, record kept) | fixed in the test: the line is removed from the LF form and the removal is asserted; ET2-ISO-01..03 pass on LF and CRLF checkouts at `71c9075`. Would have failed the Windows leg of D6 |

No acceptance requirement or test was weakened. `src/dsp_lab/cli.py`, the other M2.2 enforcement files and the 23
E-T2-frozen files are unchanged (except the permitted version line). No heritage code or reference changed.

## 3. Pre-validation at 1.0.0 (Linux x64, this workspace, CPython 3.13.18; not binding evidence)

| Check | Result | Record (`results/v1.0/prevalidation/`) |
|---|---|---|
| Full pytest at `9b58fda` | 3262 passed, 41 skipped, 1 xfailed (F-M2.2-C1, strict), 0 failed. One skip more than RC2: the M2.1 baseline history test, because this clone was shallow; after fetching the baseline commits it passes (6/6) | `full_regression_9b58fda.txt` |
| Full pytest at `71c9075` | **3263 passed, 40 skipped (the same 40 as RC2, each with its reason), 1 xfailed, 0 failed**; validate-lab 198/198 with all 1160 measurements identical to RC2 | `full_regression_71c9075.txt`, `validate_lab_comparison_rc2_71c9075.json` |
| CI, routine `m1-core` Linux run 49252703872 at `71c9075` | **success**: 3263 passed, 40 skipped, 1 xfailed; validate-lab 198/198; configuration equivalence, M2.1 baseline regression and inventory checks pass; the binding-only release smoke correctly skipped (routine, not binding) | GitHub Actions |
| CRLF suite (`crlf_suite.sh`) at `bb1e832` | **1 failed** (F-V1-10), 3262 passed, 40 skipped, 1 xfailed; the failed record is kept | `crlf_suite_bb1e832_FAILED.txt` |
| CRLF and LF, `test_m2_4_e_t2_isolation.py` at `71c9075` | 3/3 and 3/3 | this report |
| Lab self-validation | 198/198 PASS at `9b58fda` and `71c9075`; verdicts, tolerances, expected values and all 1160 numeric measurements identical to RC2 | `validate_lab_comparison_rc2_9b58fda.json`, `validate-lab_linux_x64_71c9075.json` |
| Configurations, locks, licences (at `71c9075`) | `config verify` 8/8 OK; locks consistent for macos-arm64, windows-x64, linux-x64; 14 distributions with licence information (locks unchanged since RC2) | `config_verify_71c9075.txt`, `check_locks_71c9075.txt`, `licenses_linux_x64_71c9075.json` |
| Bundle at `bb1e832` | built twice, `SHA256SUMS.txt` identical (REL-01); superseded by the bundle at the final source commit | `bundle_bb1e832/` |
| Clean install and documented commands | 23/23 PASS (version row: `dsp-lab 1.0.0`) | `smoke_linux_x64_bb1e832.json` |
| Archive content | PASS: 3425 files, no cache, environment, temporary or credential paths, no secret patterns; wheel holds the package only (99 files) | `archive_audit_bb1e832.json` |

## 4. Bundle and checksums

The final bundle is built at the final source commit, after the reviewer's conditions (s5), and its `SHA256SUMS.txt`
goes here and into V2. The pre-validation bundle at `bb1e832` (superseded) is in `prevalidation/bundle_bb1e832/`.

## 5. The consolidated run (D6): prepared, not started

**Why not started.** D6 runs "once the outstanding pre-validation engineering conditions have been satisfied"
(OWNER-032), and the RC1 final direction s8 requires the workflow review (entry A8) before D6. The reviewer's answer to
RC2 — the brief "V1.0 Final Validation and Release Completion" (14 Dec 2026, reviewed head `e7ca824`) — holds both,
but it is not in the repository. Running D6 without it could spend the single authorised run on a source the reviewer
then asks to change. **Needed: that brief, pasted.**

**When it is in hand:** apply its conditions; full local regression and the CRLF suite on the committed head; commit
the final source with `[evidence]` in its message; push (that push is the one binding run: three platforms,
`fail-fast: false`, full regression including CRL-T1..T6 and T9 on Windows, LAB-MPM, SCL, INT-PVI, REL, ET2-ISO; the
198 cases; strict F-M2.2-C1; configuration integrity and equivalence; locks; licences; release bundle and 23-command
clean-install smoke per platform; product interface; cross-platform comparison LAB-M1-013; evidence commit); no other
push to the branch until it ends; build the bundle locally at the same commit and compare checksums with the Linux leg.
On a platform failure: keep the evidence, find and reproduce the cause, fix it with a regression test, run the focused
validation, and repeat the binding run only if the corrected source requires it. No criterion is relaxed.

**Cost.** Estimated gross $0.60–$1.00 (CI_BUDGET rates, not billing). December so far, estimated gross from job
timings: **≈ $42.33** over 73 runs (`results/v1.0/ci_usage_2026-12-14.json`; not billing, plan allowance not
subtracted). That is more than half the $72–78 planning figure before mid-month, so CI_BUDGET s4.5 applies: no
discretionary runs; only D6, which the owner authorised.

## 6. Cross-platform results

**NOT RUN** (D6 not started). The last three-platform binding evidence is still run 48675690850 (round 16).

## 7. Engineering acceptance evidence

Entries A1–A8 (`RELEASE_V1_RC2_ACCEPTANCE_ENTRIES.md`) stand as submitted at RC2. The reviewer's decisions on A1–A4,
A8, the M24-ET2D1-06 scope change, F-V1-5 and the E-T2 freeze verification are in the missing brief; none is recorded
here as accepted. F-V1-9 and F-V1-10 are new for the reviewer.

## 8. Unresolved release blockers

1. The reviewer's RC2 brief (s5): pre-validation conditions, A8 before D6, decisions A1–A4.
2. D6 evidence on all three platforms (checklist rows 02–04, 09, 10, 12–14, 16).
3. The final source commit and the bundle built at it (row 18 at 1.0.0).
4. Independent engineering acceptance of the D6 evidence (rows 01d–01f, 01h).
5. Owner V2 (row 20).

## 9. Owner approval V2 (to be asked only when 1–4 are done)

"Approve the release of DSP-Lab 1.0.0 at commit `<final source commit>`, bundle `SHA256SUMS.txt` SHA-256 `<…>`, and a tag on
that commit (proposed name `v1.0.0`)." Not asked yet: the evidence it would rest on does not exist.
