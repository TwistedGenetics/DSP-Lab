# DSP-Lab V1.0 (1.0.0): **released internally** — tag `v1.0.0` at `a698181` (accepted, row 28; V2, OWNER-035)

**Not a release.** Nothing was published, tagged or promoted, nothing ran on the owner's machines, E-T2 was not run,
no product repository was changed and no workflow was added or activated. Four things are kept apart: submitted
implementation evidence · independent engineering verification · owner authorisation · release acceptance.

| | |
|---|---|
| Owner decisions | OWNER-032 (14 Dec 2026): **V1 approved**, **D6 approved** (one run, at the final 1.0.0 source commit), **V2 withheld** |
| Package version | **`1.0.0`** everywhere (`pyproject.toml`, `__version__`, both commands, file names, manifest; REL-05) |
| Final 1.0.0 source commit | **`a6981814a659b0aa2751b4a7638bb1abea0be2a3`** (D6c, s6C: all three platforms pass); D6 (`495c7c9`) and D6b (`6427cb1`) kept as failed evidence |
| Distribution | `.venv/bin/python scripts/release/build_release.py --label 1.0.0 --out dist/1.0.0` from a clean checkout of the source commit (REL-01: byte-identical on rebuild); internal use only (OWNER-014) |
| Install | `docs/INSTALL_V1.md` (verify `SHA256SUMS.txt`, then `install.sh` / `install.ps1` into a new prefix) |
| Acceptance entries | `RELEASE_V1_RC2_ACCEPTANCE_ENTRIES.md` A1–A8; reviewer direction of 14 Dec 2026 (`docs/tasks/V1_0_D6_RELEASE_VALIDATION_DIRECTION.md`, approvals register row 24): conditional recommendations, s7 |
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

**Final bundle at `a698181`:** `.venv/bin/python scripts/release/build_release.py --label 1.0.0 --out dist/1.0.0` from a
clean worktree of the commit, built at D6c and rebuilt on 14 Dec 2026 with an identical `SHA256SUMS.txt` (REL-01;
`results/v1.0/d6c_a698181/bundle_local/`); every file checks against it; payload manifest `c6015b71…`, identical to
the Linux and macOS D6c legs (s6D). `SHA256SUMS.txt` (its own SHA-256
`c3d2d073731a6d23c582cc30a0e37970edc341193f63170100d2ec359fd57381`):

```
d761e85906942f4363d4298b838e4820724e5a51f54563a7d863edf5b258a3a4  .python-version
85e020531a91034edc93fae57c8e371f210e367d5b8133a8681862d16100b7ba  RELEASE_MANIFEST.json
423922e4e9ec09e41f9a7230888a6a6403ff1939e26c907b7ff9f0ec1a406c3b  check_python.py
f0b4c4870822632794d4b57b3c905e6a80a241f26df2344013ab0458d86752de  dev.lock.txt
9b4ffd61d63ca32cd0b67a5ea4e23005a0dd47085b95e2ad6e8ed24a3958e14f  dsp-lab-1.0.0-source.tar.gz
b3e1edda4bfbd295c580aa80836d58a67833206d576be1e534b0e352b320333e  dsp_lab-1.0.0-py3-none-any.whl
074f57f16fae5d5cc715f871bf890b97199c90eb449132172c174277a4eb6f19  install.ps1
56c089ef5d69f6e99778f7b262bf7f7cf3e2e5e6ca5fc4e12c57a051b60f7ba2  install.sh
ae9660701652e894ff533aa09836961e70af43f05c9c5c0acbd180cfd443c191  runtime.lock.txt
```

Clean install and the 23 commands passed on this bundle here at D6c (s6C), and the same bytes need no repeat. The
bundle is not committed (OWNER-009: bundle files are not retained) and not published (OWNER-014); it can be rebuilt
byte-for-byte from the commit with the command above.

## 5. Reviewer direction, A8 preflight and the consolidated run (D6)

The reviewer's direction (14 Dec 2026, reviewed head `5b308b8`) is archived verbatim
(`docs/tasks/V1_0_D6_RELEASE_VALIDATION_DIRECTION.md`; `governance/reviews/2026-12-14_26_…`, SHA-256 `a624c77c…`).
It asks for a focused preflight against the actual implementation and workflow before D6.

### 5.1 Preflight against `.github/workflows/m1-ci.yml` (read at this commit; nothing changed)

| Condition | Finding | Label |
|---|---|---|
| A8: required failures reach the final result | Regression, lab, configuration and lock failures fail `run_m1_checks.sh`/`.ps1` (each exit code checked; pwsh keeps python's `$LASTEXITCODE` through `Tee-Object`), so the leg fails. The release smoke is `continue-on-error` so the leg's other checks still run, and the last step fails the leg when its `outcome` is `failure` (W-2); `shell: bash` runs with `-eo pipefail`, so a builder failure inside `\| tee` fails the smoke step. Test inventory runs `always()` on Linux. The comparison job runs `always()` on binding runs and fails on disagreement or incompatible evidence. A failed job makes the workflow fail even though the evidence job succeeds | verified (workflow text) |
| A8: evidence retained | Each leg uploads `results/m1/<tag>/` with `always()` (90 days), including `release-smoke/` (build output, `RELEASE_MANIFEST.json`, `SHA256SUMS.txt`, `smoke.json`); the evidence job (`always()`, manual run with `commit_evidence`) commits every leg and the comparison to `ci-evidence/run-<id>-<sha>/` with a hashed manifest and the matrix result in the message. **The bundle files themselves are not retained**, only their manifest and checksums | verified (workflow text) |
| A8: exact release source | A manual run checks out `github.sha`, the branch head at dispatch; each leg's builder exports `HEAD` with `git archive` and records it as `source_commit`; `ci-run.json` records `GITHUB_SHA`; the comparison requires one commit. The run's head SHA is checked against the intended commit right after dispatch, and nothing is pushed to the branch until the run ends | verified (workflow text); run check at dispatch |
| One trigger | D6 is the manual run (`gh workflow run m1-ci.yml --ref development/m2-advanced -f commit_evidence=true`). The final source commit changes only `docs/`, `*.md` and `results/`, so its push starts no run (`paths-ignore`), and no `[evidence]` push is made | verified |
| Duration | latest binding run 48675690850: Linux 33.5 min, Windows 27.5 min, macOS 17.6 min; job limit 60 min; the suite grew by 43 tests and the smoke adds a few minutes | inferred (no timeout expected) |
| A3: CRL-T1..T6, T9 run on Windows | `windows_only` tests; CRL-T3 skips as "negative control inconclusive" if the runner's own job forbids breakaway. A SKIP is not a PASS: row 16 then stays open for the reviewer | verified (test text); outcome at D6 |
| F-V1-10 on LF and CRLF | ET2-ISO-01..03 pass on both checkouts at `71c9075`; the mutation check shows that on CRLF the old control removed nothing and was not refused, while the corrected control removes the line and is refused on both | verified (`prevalidation/f_v1_10_*`) |
| REL-06 mandatory | an ordinary test in the suite on every platform; no skip marker | verified |

### 5.2 Release identity across build machines (limitation LIM-129, declared before D6)

`git archive` applies the checkout's line-ending conversion (checked here with `core.autocrlf=true`), and the
Windows runner checks out with CRLF, so the Windows leg builds and installs a CRLF variant of the same commit. The
manifest records the build machine (platform string, Python patch), so `SHA256SUMS.txt` differs between machines by
design, and the deflate output of the source archive and the wheel depends on the zlib implementation (this workspace:
zlib-ng 1.3.1; GitHub runners: their own build). Byte identity between this workspace's bundle and the CI legs is
therefore not assumed. The correspondence check after D6 is: every leg's manifest names the final source commit and
version `1.0.0`; the uncompressed payload files are compared by hash; and the distribution built here is shown to
contain exactly the commit (decompressed source archive = `git archive` of the commit; every wheel file = the
committed source or its RECORD entry).

### 5.3 The run

Fix the final source commit; full local regression and the CRLF suite on it; build the bundle here twice (REL-01);
push (no run starts); dispatch the one manual run; check its head SHA; wait; record every leg independently, keep
failed evidence, compare; then fill s3–s8 and the checklist. On a platform failure: keep the evidence, find and
reproduce the cause, fix it with a regression test, run the focused validation; a second binding run needs the owner
(outside OWNER-032). No criterion is relaxed.

**Cost.** Estimated gross $0.60–$1.00 (CI_BUDGET rates, not billing). December so far, estimated gross from job
timings: **≈ $42.33** over 73 runs (`results/v1.0/ci_usage_2026-12-14.json`; not billing, plan allowance not
subtracted), more than half the $72–78 planning figure before mid-month: no discretionary runs, only D6.

## 6. D6 results: run 49271596935 at `495c7c9` — **FAILED on Linux and Windows; macOS passed**

One manual binding run (OWNER-032), dispatched 11:04 UTC at the branch head `495c7c96bfaa…` (run head SHA checked; every
leg's `ci-run.json` and bundle manifest name that commit). Evidence: `ci-evidence/run-49271596935-495c7c9…/`
(committed by the run, `0be8835`); summary `results/v1.0/d6_495c7c9/d6_run_49271596935_summary.json`. Failed
evidence is kept as recorded.

| Check | Linux x64 | macOS ARM64 | Windows x64 |
|---|---|---|---|
| Full regression | **1 failed** (SCL-05), 3262 passed, 40 skipped, 1 xfailed | **3263 passed**, 40 skipped, 1 xfailed | **3 failed + 1 error** (M24-ET2D1-08, CRL-T3 + its teardown, REL-05), 3262 passed, 37 skipped, 1 xfailed |
| 198 lab cases | 198/198 PASS | 198/198 PASS | 198/198 PASS |
| Strict F-M2.2-C1 | 1 xfailed | 1 xfailed | 1 xfailed |
| `config verify`, locks, licences | exit 0, 0, 0 | exit 0, 0, 0 | exit 0, 0, 0 |
| Bundle + clean install + 23 commands | 23/23 PASS | 23/23 PASS | 23/23 PASS |
| Configuration equivalence (1.0.0, 5.0.0), M2.1 baseline regression | skipped (after the failed checks step) | all PASS | skipped (after the failed checks step) |
| Test inventory (Linux leg) | PASS | — | — |
| Windows resource protection | — | — | CRL-T1, T2, T4, T5, T6, **T9** PASS; **CRL-T3 FAIL**; SCL-01..06 PASS (SCL-05 via CTRL_BREAK); LAB-MPM-015/015b PASS |

**Cross-platform comparison (LAB-M1-013): compatible, agreement within platform tolerance**: 1901 checks compared,
1321 bitwise identical, 580 within tolerance, all case verdicts equal. Workflow result: failure (legs), evidence and
comparison jobs succeeded. Estimated gross for the run (CI_BUDGET rates, job minutes rounded up; not billing): **≈ $1.97** (Linux 30 min $0.18, macOS 23 min
$1.43, Windows 35 min $0.35, comparison and evidence $0.01), **above the $0.60–$1.00 estimate given for D6**: the RC2
estimate understated macOS minutes. December so far ≈ $44.51 over 75 runs (`results/v1.0/ci_usage_2026-12-14_after_d6.json`).

### 6.1 Findings from D6 (all reproduced or verified; failed evidence kept)

| ID | Leg | Finding | Label | Correction (not yet binding-validated) |
|---|---|---|---|---|
| F-V1-11 | Linux | the scaling package's memory preflight used free pages (`SC_AVPHYS_PAGES` = MemFree); after the run's file I/O the page cache held most of RAM, so SCL-05 was refused with "2.2 GiB available" on a 16 GB runner. A real safeguard defect (spurious refusal), not a test defect | **verified, reproduced here** (page cache filled: 1.4 GiB "available" with MemAvailable 7.3 GiB; SCL-05 fails on the old code) | MemAvailable from `/proc/meminfo`, free pages only as fallback; SCL-08 (fails on the old code); SCL-05 passes with the cache filled (`902646a`) |
| F-V1-12 | Windows | the E-T2 closure audit (not E-T2-frozen) wrote `src\dsp_lab\…` paths, so every touched file looked unfrozen (M24-ET2D1-08); the audit had never run on Windows | verified (evidence) | POSIX relative paths; M24-ET2D1-09 (`0b77f2e`) |
| F-V1-13 | Windows | REL-05 assumed LF in the wheel `METADATA`; a wheel built on Windows writes CRLF (LIM-129). The version itself was correct | verified (evidence) | the version line is checked exactly after line-ending normalisation, and only one Version line (`bcae8da`) |
| F-V1-14 | Windows | CRL-T3: the `CREATE_BREAKAWAY_FROM_JOB` grandchild started. The stand-in was started with `sys.executable`, which in a Windows venv is the redirector; the redirector runs Python in its **own job with silent breakaway**, nested inside ours, and that inner job granted the breakaway. Whether the granted process stayed in **our** job was not recorded. Also: the helper left its Popen unreaped (the teardown error) | cause **inferred** (CPython launcher behaviour; Microsoft nested-job rules); membership **unknown** | **proposed, for the reviewer:** CRL-T3 starts the stand-in on the base interpreter (only our job; criterion unchanged: refused); new CRL-T3b keeps the production-like redirector path and requires every descendant, including a granted breakaway, to be in our job; the helper reaps its Popen (`a401327`) |

Also observed (workflow, unchanged): on a leg whose checks step fails, the configuration-equivalence and M2.1
baseline steps are skipped, so those legs have no such evidence (W-3, for the reviewer; no workflow change made).

Local validation of the corrections (Linux x64, this workspace; not binding): full regression at `a401327` **3265
passed, 41 skipped** (CRL-T3b is Windows-only), **1 xfailed, 0 failed**; validate-lab 198/198 with all 1160 measurements
identical to RC2; `config verify`, locks and licences exit 0; CRLF suite at `59bcb26` (code = `a401327`) 3265 passed,
41 skipped, 1 xfailed, 0 failed; test inventory current (`results/v1.0/corrected/`). The Windows-only corrections
(F-V1-12 path form, F-V1-13, F-V1-14) can only be shown on Windows: **NOT RUN** until D6b.

### 6.2 Distribution identity (LIM-129 check)

The Linux and macOS legs built **byte-identical** payloads (source archive `03a51cb6…`, wheel `56d87f7f…`, locks,
installers; only the manifest differs, by build machine). The Windows leg's payload differs in every text file (CRLF)
and in both compressed files. This workspace (zlib-ng) built the same uncompressed files but different compressed
bytes; its bundle is tied to the commit by content: decompressed source archive = `git archive` of `495c7c9`, every
wheel file = the committed source, RECORD hashes hold, copied files = committed blobs
(`bundle_correspondence_vs_ci_495c7c9.json`: PASS). So the distribution to approve is the Linux/macOS build of the
final commit (reproducible on standard zlib); Windows installs its own CRLF build of the same commit (LIM-129).

### 6.3 What this means

D6 did not produce passing binding evidence: checklist rows 09, 14 and 16 fail at `495c7c9`. The corrections change
code, so the final source commit changes and the 1.0.0 distribution must be validated again at it. That needs one
more binding run (**D6b**, estimated gross **≈ $2.00** on this run's timings), which is outside OWNER-032: it needs the owner's
authorisation, and F-V1-14's proposed correction needs the reviewer's confirmation first.

## 6A. D6b: reviewer conditions, corrections and preflight (OWNER-033)

The D6 failure review (14 Dec 2026, reviewed head `33f6a89`; `docs/tasks/V1_0_D6B_DIRECTION.md`, approvals row 25)
conditionally supports F-V1-11..14 and LIM-129, and the owner authorised one more binding run, D6b, at ≈ $2.00
estimated gross (OWNER-033). D6's failed evidence stays as committed (`0be8835`, `results/v1.0/d6_495c7c9/`).

| Condition | Done | Commit |
|---|---|---|
| F-V1-11, F-V1-12, F-V1-13 | as submitted | `902646a`, `0b77f2e`, `bcae8da` |
| F-V1-14: membership of the specific controlling job; nested jobs, descendant membership, cleanup, kill on close; helpers reaped; a skip or an inconclusive result never PASS | CRL-T3 (base interpreter, only our job: breakaway must be refused). CRL-T3b (production-like path through the venv redirector, so the redirector's own job is nested in ours): `IsProcessInJob` against **our job handle** for the stand-in, its parent (redirector or trampoline), the grandchild and any granted breakaway; then none of them may survive our job's termination and close (kill on close). A process that cannot be opened counts as not contained; survivors are killed before the verdict; no skip path except "not Windows". Cancellation and kill on close of the nested path are also covered by CRL-T4 (launcher killed: whole job ends) and CRL-T5 (CTRL_BREAK through the guard), both passed on Windows at D6 | `a401327`, `feb1e3c` |
| LIM-129: uncompressed payload correspondence, only permitted differences | `scripts/release/payload_manifest.py` records each leg's payload (every source-archive file, wheel member and copied file) inside the release smoke step and compares two records: identical, or P1 (text file, CRLF vs LF), or P2 (wheel RECORD, each side consistent); anything else fails. REL-07 (five known-defect controls) | `5e558bb`, `97f22fe` |
| W-3: mandatory equivalence and M2.1 checks kept; independent checks run after an unrelated failure; nothing hidden | the four equivalence/baseline steps run `if: !cancelled()` and the lab report exists; the checks step keeps no `continue-on-error`, so its failure still fails the job; the release smoke step records smoke and payload whatever happens and fails if either failed (W-2). WF-01 reads the workflow and detects three known-defect mutations | `97f22fe` |
| A8 preflight again | failure propagation, evidence retention and exact source as in s5.1, plus the W-3 steps and the payload record in the retained evidence; one manual dispatch, nothing pushed until it ends, head SHA checked. The workflow syntax was checked only by WF-01's reader (installing an external workflow linter was blocked here); a syntax error would stop the dispatch before any job runs | this commit |

After D6b: every platform recorded independently; the payload records compared pairwise and with this workspace's
bundle (Linux and macOS expected identical; Windows expected P1/P2 only); the checklist and s3–s9 from the evidence.

## 6B. D6b results: run 49306526011 at `6427cb1` — Linux and macOS PASS; Windows 1 test failed (F-V1-15, in REL-07 itself)

One manual binding run (OWNER-033), dispatched 14:15 UTC at the branch head `6427cb18…` (run head SHA checked; every
leg's `ci-run.json` and bundle manifest name it; the code push carried a `[skip ci]` tip, so no other run started).
Evidence: `ci-evidence/run-49306526011-6427cb1…/` (evidence commit `57a006b`); summary
`results/v1.0/d6b_6427cb1/d6b_run_49306526011_summary.json`.

| Check | Linux x64 | macOS ARM64 | Windows x64 |
|---|---|---|---|
| Full regression | **3267 passed**, 41 skipped, 1 xfailed, **0 failed** | **3267 passed**, 41 skipped, 1 xfailed, **0 failed** | 3269 passed, 37 skipped, 1 xfailed, **1 failed** (REL-07, F-V1-15) |
| 198 lab cases | 198/198 PASS | 198/198 PASS | 198/198 PASS |
| Strict F-M2.2-C1 | 1 xfailed | 1 xfailed | 1 xfailed |
| `config verify`, locks, licences | exit 0, 0, 0 | exit 0, 0, 0 | exit 0, 0, 0 |
| Configuration equivalence (pre-config 264 checks; 1.0.0 906; 5.0.0 1503) and M2.1 baseline regression (884) | all identical | all identical | all identical (ran after the failed checks step: W-3 works) |
| Bundle + clean install + 23 commands | 23/23 PASS | 23/23 PASS | 23/23 PASS |
| Test inventory | PASS | — | — |
| **Windows Job Object containment** | — | — | **CRL-T1, T2, T3, T3b, T4, T5, T6, T9 PASS**: hard CPU cap binds (T1) and does not bind at 100 % (T2); breakaway refused by our job (T3); through the venv redirector the stand-in, its parent, the grandchild and the granted breakaway are all in our specific job and none survives its termination and close (T3b); launcher killed ends the whole job (T4); CTRL_BREAK cancellation through the guard (T5); job memory limit (T6); trampoline outside its job runs nothing (T9). SCL-01..06, SCL-08, LAB-MPM-015/015b PASS; SCL-07 and LAB-MPM-016 are POSIX-signal tests (their Windows path is SCL-05 and LAB-MPM-014, both PASS) |

**Cross-platform comparison:** compatible, agreement within platform tolerance (1901 checks, 1320 bitwise identical,
all case verdicts equal). **Payload correspondence (LIM-129, `payload_comparison/`): PASS for every pair**: Linux =
macOS = this workspace, file for file (3534 source files, 99 wheel members, 6 copied files identical); Windows differs
only by permitted classes: P1 in 2632 source files, 95 wheel members and the 6 copied files (CRLF vs LF, text), P2 in
the wheel RECORD; 902 source files and 3 wheel members byte-identical. Linux and macOS built byte-identical compressed
files too (source archive `5c9e6a85…`, wheel `a2ec4f56…`). Estimated gross for the run ≈ $1.98 (Linux 39 min, macOS
21 min, Windows 44 min); December ≈ $46.49 over 76 runs (estimates, not billing).

| ID | Finding | Label | Correction |
|---|---|---|---|
| F-V1-15 | REL-07 (added for LIM-129 before D6b) asserted the LF form of `pyproject.toml` inside the bundle's source archive; on Windows `git archive` writes the CRLF form, so the assertion failed before the test's comparisons ran. The payload record and comparison themselves worked on Windows (above). A test defect, not a product or distribution defect | **verified, reproduced here** (every git call with `core.autocrlf=true`: REL-07 fails, REL-01..06 pass) | the content is checked in its LF form, exactly, and the P1 control uses the other form; REL-01..07 pass with and without the conversion (`f_v1_15_*`) |

Preflight lesson: the CRLF suite converted the checkout but not `git archive`; the local Windows emulation now also
sets `core.autocrlf=true` for every git call (run before any further binding run).

Preflight for D6c at `dcbd114` (the F-V1-15 commit; Linux x64, this workspace, not binding): full regression **3267 passed,
41 skipped, 1 xfailed, 0 failed**; validate-lab 198/198, all 1160 measurements identical to RC2; config, locks,
licences exit 0; CRLF checkout **with `core.autocrlf=true` for every git call** 3267 passed, 41 skipped, 1 xfailed,
0 failed; test inventory current (`results/v1.0/d6c_preflight_dcbd114/`).

**What it means.** Everything required passed on all three platforms except REL-07 on Windows, a test-only defect now
fixed. The fix changes the source (one test file), so the exact final distribution has not yet had a clean binding run.
OWNER-033 authorised one run. To validate the exact final source and distribution as required, one more run (**D6c**,
≈ $2.00) is needed; alternatively the reviewer could accept D6b's evidence for the unchanged package and the local
reproduction for the test, which would not meet the owner's "exact final source" condition.

## 6C. D6c results: run 49339345877 at `a698181` — **all three platforms PASS; comparison and evidence commit not started (Actions budget)**

One manual binding run (OWNER-034), dispatched 16:47 UTC at the branch head `a6981814…` (run head SHA checked; code
identical to the preflight commit `dcbd114`; targeted doc-reading tests 284 passed at `a698181`). The three platform
jobs **succeeded**. The two follow-on jobs, the cross-platform comparison and the evidence commit, **did not start**:
GitHub annotated both "The job was not started because an Actions budget is preventing further use." The per-platform
evidence was uploaded as run artifacts (kept until 2027-03-14), but the artifact storage host is outside this
session's network allowlist, so the evidence below comes from the job logs and job records fetched through the GitHub
API (`results/v1.0/d6c_a698181/ci_logs/`).

| Check | Linux x64 | macOS ARM64 | Windows x64 |
|---|---|---|---|
| Full regression | **3267 passed**, 41 skipped, 1 xfailed, **0 failed** | **3267 passed**, 41 skipped, 1 xfailed, **0 failed** | **3270 passed**, 37 skipped, 1 xfailed, **0 failed** |
| 198 lab cases | 198/198 PASS | 198/198 PASS | 198/198 PASS |
| `config verify`, locks, licences | exit 0, 0, 0 | exit 0, 0, 0 | exit 0, 0, 0 |
| Equivalence: pre-config (264), config 1.0.0 (906), 5.0.0 (1503); M2.1 baseline (884) | all identical (0 measurements differ) | all identical | all identical |
| Bundle built at `a698181`, version 1.0.0; clean install + 23 commands | 23/23 PASS | 23/23 PASS | 23/23 PASS |
| Payload record (`payload_manifest.py`) | 3643 source files, 99 wheel members, 6 copied; RECORD consistent | same counts; RECORD consistent | same counts; RECORD consistent |
| Test inventory | up to date | — | — |
| **Windows Job Object containment** | — | — | CRL-T1, T2, T3, **T3b**, T4, T5, T6, T9: run and passed (no failure; the only skips on Windows are CRL-T8, SCL-07 and LAB-MPM-016, the POSIX-signal tests, and product driver builds); SCL-01..06, SCL-08, LAB-MPM-015/015b passed |
| Cross-platform comparison (LAB-M1-013) | **NOT RUN** (job not started: Actions budget) | | |
| Evidence commit to `ci-evidence/` | **NOT RUN** (job not started: Actions budget); artifacts retained on GitHub | | |

Estimated gross ≈ $1.78 (Linux 38 min, macOS 21 min, Windows 25 min); December ≈ $48.27 over 77 runs (estimates from
job timings, plan allowance not subtracted; not billing). The run's overall conclusion is failure only because of the
two jobs that never started.

**Local distribution at `a698181`** (this workspace): built twice, `SHA256SUMS.txt` identical (REL-01); contents tied
to the commit (decompressed source archive = `git archive`, wheel files = committed source, RECORD holds, copied files
= blobs: PASS); clean install 23/23; archive audit clean (3643 files, no forbidden paths or secret patterns; wheel holds
the package only). Not yet compared with the legs' payload records (they are in the unretrieved artifacts).

**To finish the evidence:** either re-run only the two jobs that never started (`gh run rerun 49339345877 --failed`;
≈ 2 Linux minutes, ≈ $0.02 estimated; needs the Actions budget raised), which runs the comparison and commits all
three platforms' evidence exactly as designed; or allow the artifact host in this session's network settings so the
same comparison script can be run here on the downloaded evidence (no Actions cost, but not the CI job).
The exact host is `productionresultssa14.blob.core.windows.net` (HTTPS GET; read from the API's redirect, not contacted);
artifact IDs, sizes and SHA-256 digests in `results/v1.0/d6c_a698181/artifact_index.json`. A third route needs no network
permission: the owner downloads the three zips from the run page and attaches them; each is accepted only if its SHA-256
matches the recorded digest.

## 6D. D6c evidence recovery, comparison and payload correspondence (14 Dec 2026; reviewer direction in TASK.md)

No platform suite was repeated and no CI was used. The artifact host was refused by this session's proxy, also after
the owner named it (`artifact_index.json`, attempts), so the owner downloaded the run's three artifacts from the run
page and attached them. Each zip's SHA-256 and size equal GitHub's recorded artifact digest (verified):

| Artifact | Bytes | SHA-256 (= GitHub digest) |
|---|---|---|
| `m1-results-linux-x64` | 739,732 | `a5ac29d384570ace2dd79a8058012627e0e085070f5e8972f9524ce6a0a5a720` |
| `m1-results-macos-arm64` | 739,773 | `f3948e1b9ca16f177d472210819e9841a7f8fb93a05a78f0bd262e509a943e01` |
| `m1-results-windows-x64` | 835,163 | `c04f89da160c5e2e25ab491b3d8747fd15f17b6d54c35d1bf118735808a3fcfc` |

Their contents (each `ci-run.json`: run 49339345877, attempt 1, `GITHUB_SHA` `a698181`) are committed unchanged at
`ci-evidence/run-49339345877-a6981814a659b0aa2751b4a7638bb1abea0be2a3/` (HTML removed, as the CI evidence job does),
with a hashed `MANIFEST.json` that states they were **committed by DSP-Lab, not by the CI evidence job**
(`matrix_result` `success/not-started`).

**Cross-platform comparison (LAB-M1-013), run outside CI on the binding run's evidence:** `compare_platforms.py` from a
worktree at `a698181`, environment from the hashed lock (CPython 3.13.18 here; the legs ran 3.13.17): **compatible;
agreement within platform tolerance, exit 0**. 1901 checks, 1320 bitwise identical, 581 differing within tolerance;
largest spread 0.0111 of the tolerance (limit 0.1); 0 verdict mismatches; case verdicts equal; no problems.
Measurement configuration 4.0.0 (`1ea98024…`) on all three. Every count equals D6b's comparison (run 49306526011).
Output in `comparison/`; log and environment in `results/v1.0/d6c_a698181/recovery/`.

**Payload correspondence (REL-07, LIM-129):** `payload_manifest.py --compare`, six pairs, **all PASS**
(`recovery/payload/`). Linux, macOS and this workspace's bundle: 3643 source files, 99 wheel members and 6 copied
files identical; `payload_manifest.json` byte-identical on all three (SHA-256
`c6015b71849bdebaa8b96d63c226907fd3b31c65e93021227afbbe9361764d29`). Windows against each: P1 only (2713 source,
95 wheel, 6 copied text files, CRLF vs LF) and P2 only for the one wheel RECORD; the rest identical; RECORD consistent
on every side; every manifest names version 1.0.0 and `a698181`.

**Release files:** the Linux and macOS legs' `SHA256SUMS.txt` agree on every file except `RELEASE_MANIFEST.json`,
whose only difference is `build_environment.platform` (LIM-129). The runners' bundle bytes were never retained (A8,
by design), so the distribution is the bundle built here (s4): payload identical to both legs; its source archive and
wheel differ in compressed bytes only (zlib, LIM-129).

Limitation: the comparison and the evidence commit were executed by DSP-Lab, not by the CI jobs, as the reviewer's
direction asks; the reviewer decides whether this satisfies rows 12 and 18 for final acceptance. Checklist: rows 12
and 18 PASS on this evidence.

## 7. Engineering acceptance evidence

Bounded records for A1–A8 and the V1.0 findings at the final commit: `RELEASE_V1_0_ACCEPTANCE_RECORDS.md`. The
reviewer's directions of 14 Dec 2026 (approvals rows 24–26) are conditional recommendations, not independently executed
tests, source-level verification or final acceptance. Final engineering acceptance is pending for every record.

## 8. Unresolved release blockers (after D6c)

1. ~~The D6c cross-platform comparison and evidence commit~~: done on the recovered, digest-verified evidence (s6D);
   rows 12 and 18 PASS; evidence committed (OWNER-009). The reviewer decides whether the outside-CI route is sufficient.
2. Independent final engineering acceptance (rows 01d–01f, 01h; A1–A8) on the complete D6c evidence: **submitted**.
3. Owner V2 (row 20), after item 2.

No product defect is open. F-V1-5 is deferred to V1.1 by the reviewer.

## 9. Owner approval V2 (requested; **approved as OWNER-035**, conditional on final engineering acceptance, which is met: s10)

"Approve the internal release (OWNER-014) of DSP-Lab 1.0.0 at commit `a6981814a659b0aa2751b4a7638bb1abea0be2a3`;
the distribution is the bundle built from that commit by `build_release.py --label 1.0.0` whose `SHA256SUMS.txt` has
SHA-256 `c3d2d073731a6d23c582cc30a0e37970edc341193f63170100d2ec359fd57381` (lines in s4), with payload manifest
`c6015b71849bdebaa8b96d63c226907fd3b31c65e93021227afbbe9361764d29`, identical to the Linux and macOS D6c legs; and an
annotated tag on that commit (proposed `v1.0.0`)."

Change from the earlier draft, for the reviewer: the draft named the Linux and macOS legs' `SHA256SUMS.txt` lines, but
those bundle bytes were never retained (A8), and their `RELEASE_MANIFEST.json` lines differ by build platform. The
request therefore names the reproducible bundle built here and ties it to both legs through the identical payload
manifest. Nothing is published or tagged before final engineering acceptance and this approval.

## 10. Final engineering acceptance, owner V2 and release completion (14 Dec 2026)

**Final engineering acceptance** (reviewer, ENGINEERING_APPROVALS row 28; bounded, on the submitted evidence): bounded
acceptance of A1–A8 supported; the outside-CI comparison and evidence-recovery method accepted for V1.0 with its
provenance; closure of F-V1-1..F-V1-15 supported except F-V1-5 (V1.1). It is **not** a successfully executed GitHub
comparison job: the comparison and evidence jobs of run 49339345877 never ran and the run's conclusion on GitHub stays
"failure". Neither the reviewer nor DSP-Lab verified source code independently or executed tests for this acceptance.

**DSP-Lab final bounded acceptance checks** (`results/v1.0/final_acceptance/`; they read the committed evidence and the
final bundle, and run no test, lab validation or CI): **FA-01..FA-17, 17/17 PASS** — source identity of every leg;
only non-code paths changed since `a698181`; evidence integrity and provenance; per-leg regression (0 failed, one
xfail, exit codes 0); 198/198; the IDs behind A1–A8 (M23-V1, ET2-ISO, M24-ET2D1, CRL-T1..T6/T3b/T9 on Windows with
none skipped, SCL, LAB-MPM, CRL-S, INT-PVI, REL-01..07, WF-01); 23/23 installs; comparison; payload correspondence;
final checksums; no tag trigger. The first run failed FA-02 on `CLAUDE.md` (standing rules added at `b3e3d24`); the
check's definition of non-code was aligned with the workflows' own `paths-ignore` (root `*.md`), and the file stays
listed in the result.

**Checklist:** 27/27 PASS, no condition weakened (`RELEASE_V1_ACCEPTANCE_CHECKLIST.md`). **Owner V2:** OWNER-035; its
condition (final engineering acceptance) is met.

**Distribution:** checksums verified (FA-16): `SHA256SUMS.txt` `c3d2d073731a6d23c582cc30a0e37970edc341193f63170100d2ec359fd57381`,
payload manifest `c6015b71849bdebaa8b96d63c226907fd3b31c65e93021227afbbe9361764d29`, every file matching. The internal
installation package is that bundle (139 MB), prepared in the DSP-Lab workspace; not committed (OWNER-009) and never
published (OWNER-014); rebuildable byte-for-byte from the commit (s4). Instructions: `INSTALL_V1.md` (macOS, Windows,
Linux; s5 checksums), `OPERATIONS_GUIDE_V1.md`, `integration/PRODUCT_INTEGRATION_INSTRUCTIONS_V1.md`,
`integration/PRODUCT_VALIDATION_INTERFACE_V1.md`.

**Tag (verified):** the owner created and pushed the annotated tag `v1.0.0` from his own clone at 20:49 UTC; on GitHub
it is tag object `c0dd0d9858ae4b8e2f960d1fdfa906c8f69a1f63`, which peels to `a6981814a659b0aa2751b4a7638bb1abea0be2a3`
(`results/v1.0/final_acceptance/tag_verification.json`); no workflow ran and no GitHub Release exists. Before that, the
tag DSP-Lab created after acceptance (workspace object `e87d9ac`, discarded) **could not be pushed** by this session's git
proxy (HTTP 403 on `git-receive-pack` for `refs/tags/`; branch pushes work). With the owner's authorisation, one attempt
through the repository API (`POST /git/tags`) was also refused (HTTP 403: write access to that API path is not permitted
through this session's proxy); nothing was created on GitHub. The owner creates the tag from his own clone. No workflow starts on a tag push (FA-17); no CI was used in this completion.

**Limitations:** this exact bundle was installed on Linux x64 only; macOS and Windows installed their own builds of the
same commit (LIM-129); the comparison ran here under CPython 3.13.18 (the legs: 3.13.17).

**V1.0 status: COMPLETE (14 Dec 2026).** Every acceptance condition is satisfied, the owner's V2 is met and the tag is
verified at the exact validated commit. The internal installation package (`DSP-Lab-1.0.0-internal.zip`: the approved
bundle unchanged, plus `INSTALL_V1.md` and the two product integration documents) was delivered to the owner. **The V1.0
development phase is closed.** V1.1 does not start automatically: it needs the owner to open it and the reviewer's
V1.1 roadmap review first.
