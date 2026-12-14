# DSP-Lab V1.0 release candidate 2 (answers the V1.0 RC1 final engineering direction of 14 December 2026)

**A release candidate for independent review, not a release.** Nothing was published, tagged, promoted or run on
the owner's machines; E-T2 was not run; no product repository was changed; no workflow was added or activated (the
existing binding-only release-smoke step was corrected, s2). Four things kept apart: submitted implementation
evidence · independent engineering verification · owner authorisation · release acceptance.

| | |
|---|---|
| Release-candidate source commit | **`df713f41b25cde5ff7c7511cacc6f1a59ccda61b`** on `development/m2-advanced` (records follow in a later commit that changes no code) |
| Reviewed starting point | `569b620` (the head reviewed by the direction) |
| Package version | **`1.0.0rc2`** everywhere (`pyproject.toml`, `__version__`, both commands, file names, manifest; REL-05) |
| Distribution | `.venv/bin/python scripts/release/build_release.py --label 1.0.0rc2 --out dist/1.0.0rc2` from a clean checkout of the source commit; byte-identical on rebuild (REL-01); internal use only (OWNER-014) |
| Bundle checksums | s4 (`results/v1.0-rc2/bundle/SHA256SUMS.txt`) |
| Install | `docs/INSTALL_V1.md` (verify `SHA256SUMS.txt`, then `install.sh` / `install.ps1` into a new prefix) |
| Engineering acceptance entries | `docs/RELEASE_V1_RC2_ACCEPTANCE_ENTRIES.md` (A1 M2.3 · A2 M2.4 · A3 M2.5 · A4 interface · A5 version identity · A6 cross-platform · A7 installation · A8 release-smoke workflow) |
| Checklist | `docs/RELEASE_V1_ACCEPTANCE_CHECKLIST.md` (the fixed 27 rows, updated from evidence only) |
| E-T2 isolation | `docs/M2_4_E_T2_ISOLATED_CHECKOUT.md` |
| Owner approvals | `docs/governance/DECISION_SHEET_R16_OWNER.md`, "After release candidate 2" (V1, D6, V2) |

## 1. Release boundary (direction s1; owner V1)

Inside V1.0: M1 core; M2.1 advanced baseline; M2.2 bounded baseline; M2.3 opt-in claim scope; M2.4 production
statistics (increments 1–2); M2.5 production evaluation and parallel processing; M2.6 bounded reference library;
`tg.product-validation/1`; reproducible installation; computing safeguards; operational documentation; versioned
evidence and configuration management. Outside: E-T2 execution; AC-RS-7 acceptance; the 11.6-hour binding
evaluation; M2.7–M2.10; OctaMED reference research; POSIX CPU-rate enforcement; the M2.3 default switch;
product-specific experiments. Deferred items are not described as completed or accepted anywhere in this candidate.

## 2. What was done, in the direction's order (s16)

| # | Item | Result | Commit |
|---|---|---|---|
| 1 | F-V1-1: E-T2 in a dedicated immutable checkout (option B) | pinned at `569b620`, branch `experiment/e-t2-b71d6f34`; fresh clone verified: freeze verifier 27/27, closure audit 8/8, 18 guarded tests (0 guard events, canary 3/3), isolation check 13/13; freeze `b71d6f34…`, roots, D-1 and superseded records, locks and environment preserved; no stream drawn; authorised execution procedure documented | `aae587e` |
| 2 | Version identity | `1.0.0rc2`; only `src/dsp_lab/__init__.py`'s version line differs from the freeze, so the development checkout cannot run E-T2 (ET2-ISO-03); M2.2 baseline unaffected | `973ca38` |
| 3 | Bounded acceptance evidence | entries A1 (M2.3) and A2 (M2.4) | records commit |
| 4 | Windows resource-protection review | F-V1-7 and F-V1-8 fixed; entry A3 | `aa42996`, `1b367df`, `f286d38` |
| 5 | Product validation interface review | F-V1-6 fixed; entry A4 | `24f6d86` |
| 6 | Release-smoke workflow review | W-1 and W-2 fixed; entry A8 | `1aa15ad` |
| 7 | Distribution rebuilt | `1.0.0rc2` bundle, reproducible, archive audit clean (A7) | at `df713f4` |
| 8 | D6 prepared | s5 | — |
| 9–10 | Final checklist; stable package | after D6 and V2 only | — |

### Findings

| ID | Finding | Label | State |
|---|---|---|---|
| F-V1-5 | an interrupted E-T2 run cannot be resumed as documented: its own outputs make the tree unclean (`DIRTY_TREE`), and committing them changes the recorded commit (`RESUME_MISMATCH`); pre-existing, outside V1.0 | verified (predicate), not executed (it would draw a protected stream) | reported; options for the reviewer in `M2_4_E_T2_ISOLATED_CHECKOUT.md` s6; nothing changed |
| F-V1-6 | a supplied PASS stood over missing, unverified or failed (DSP-Lab report) evidence in `tg.product-validation/1` | verified, reproduced (4 cases) | fixed, INT-PVI-08 |
| F-V1-7 | in a Windows venv the job-object trampoline could run its workload outside the job (redirector race) | inferred (code and CPython's documented venv behaviour); not reproducible here | fixed, fail closed; CRL-S5 Linux PASS, CRL-T9 Windows NOT RUN |
| F-V1-8 | a cancel during workload start left the workload running (guard and scaling package) | verified, reproduced | fixed, LAB-MPM-016, SCL-07 |
| W-1 | the release-smoke step's label `rc-ci` would be refused by the RC2 builder | verified | fixed |
| W-2 | a release-smoke failure skipped the platform's regression and lab checks | verified (workflow semantics) | fixed: continue, then fail the job |

One freeze test changed scope (M24-ET2D1-06, entry A5), for the reviewer to confirm. No baseline-enforcement test
was weakened; `src/dsp_lab/cli.py` and the other M2.2 enforcement files are unchanged.

## 3. Regression and validation at RC2 (Linux x64, this workspace, CPython 3.13.18)

| Check | Result | Record (`results/v1.0-rc2/`) |
|---|---|---|
| Full pytest suite at `df713f4` | **3262 passed, 40 skipped, 1 xfailed (F-M2.2-C1, strict), 0 failed**, 13 min 53 s; skips state their reason (Windows-only CRL-T1..T6 and T9, product driver builds, one stated cost skip) | `full_regression_df713f4….txt` |
| CI | routine m1-core Linux run **49198253008 success** at `64f08c9` (code identical to `df713f4`): 3262 passed, 40 skipped, 1 xfailed; validate-lab 198/198; configuration equivalence, M2.1 baseline regression and inventory checks pass; the binding-only release-smoke step correctly skipped. Estimated gross ≈ $0.16 (26 Linux minutes at the CI_BUDGET rate; not billing) | GitHub Actions |
| Full pytest suite at the version commit `973ca38` | 3258 passed, 39 skipped, 1 xfailed, 0 failed | `full_regression_973ca38….txt` |
| Lab self-validation | **198/198 PASS**; verdicts and check records identical to RC1 except durations and one temporary path | `validate-lab_linux_x64.json`, `validate_lab_comparison_rc1_rc2.json` |
| E-T2 isolation | dedicated checkout 27/27 + 8/8 + 18 guarded + 13/13; development checkout cannot run E-T2 | `results/m2.4/e_t2_d1_verification/isolated_checkout_569b620/` |
| Release bundle `1.0.0rc2` | built at `df713f4`, byte-identical on rebuild | `bundle/RELEASE_MANIFEST.json`, `bundle/SHA256SUMS.txt` |
| Clean install and documented commands | **23/23 PASS** (version row now exact: `dsp-lab 1.0.0rc2`) | `smoke_linux_x64.json` |
| Archive content | no caches, environments, temporary files or credential patterns; wheel holds the package only | `archive_audit.json` |
| Locks | consistent for macos-arm64, windows-x64, linux-x64 | `check_locks.txt` |
| Licences | 14 distributions, same 4 bundled-library items | `licenses_linux_x64.json` |
| Test inventory | up to date | — |

## 4. Bundle checksums (`1.0.0rc2`, source `df713f4`)

```
d761e85906942f4363d4298b838e4820724e5a51f54563a7d863edf5b258a3a4  .python-version
c9bb211fdd3fdefa0f4b0a3f3fe7c53c230e865d66adf011ca2c4e2849bed34d  RELEASE_MANIFEST.json
423922e4e9ec09e41f9a7230888a6a6403ff1939e26c907b7ff9f0ec1a406c3b  check_python.py
f0b4c4870822632794d4b57b3c905e6a80a241f26df2344013ab0458d86752de  dev.lock.txt
74d41c666d8cccba5218b79e02e9c372c9dd3ac91a20867f3e42150b5196eb22  dsp-lab-1.0.0rc2-source.tar.gz
018a349b9b2a3f1a08883850caa7dddca08d20a71462320ace17acfe48ebfe7c  dsp_lab-1.0.0rc2-py3-none-any.whl
ea53149bd198f480e7a766eba349cb0f41aa91a0fac821886fdaf662f87c01f8  install.ps1
021120c8d21c6563bc055186597f1eee64fbf863f22899feeaca5e4754407441  install.sh
ae9660701652e894ff533aa09836961e70af43f05c9c5c0acbd180cfd443c191  runtime.lock.txt
```

The bundle itself is not committed (AGENTS rule 8; the source archive alone is ~140 MB compressed): rebuild it from
the commit and check it against these sums.

## 5. Consolidated validation run (owner D6), prepared, not started

- **What:** one manual binding run of `m1-core` on `development/m2-advanced`, whose code is the RC2 source
  (later commits change only `docs/` and `results/`):
  `gh workflow run m1-ci.yml --ref development/m2-advanced -f commit_evidence=true`
- **Matrix:** Linux x64 (ubuntu-24.04), macOS ARM64 (macos-latest), Windows x64 (windows-2022), `fail-fast: false`.
- **Checks per platform (recorded independently):** full regression (including CRL-T1..T6 and T9 on Windows,
  LAB-MPM, SCL, INT-PVI, REL, ET2-ISO), the 198 lab cases, the strict F-M2.2-C1 expected failure, configuration
  integrity and equivalence (1.0.0 and 5.0.0 re-runs, M2.1 baseline regression), dependency locks, the release
  bundle and clean-install smoke (23 commands, exact version), report generation, the product interface
  (reference integration and negative control); then the cross-platform comparison (LAB-M1-013) and the evidence
  commit to `ci-evidence/`. Licence inventory on every platform; test inventory on the Linux leg.
- **Cost:** estimated gross ≈ $0.60–$1.00 at CI_BUDGET rates (not billing; actual billing recorded separately
  afterwards).
- **On a platform failure:** keep the failed evidence, find the cause, reproduce it where possible, correct it with a
  regression test, run the focused validation, and repeat the binding run only where the corrected source requires
  it. No criterion is relaxed to get a green run.

## 6. Cross-platform evidence

None new for macOS and Windows (routine CI is Linux-only). Everything platform-specific is **NOT RUN** until D6:
`install.ps1`, CRL-T1..T6 and T9, the Windows and macOS legs of every row. The last three-platform binding evidence
is still run 48675690850 at `61cc3f3` (round 16).

## 7. Known limitations (V1.0 scope)

LIM-117..125 stand (LIM-124 updated for option B); LIM-126..128 added. RP-L1..L5 stand: no Windows evidence yet; Fast Startup behaviour
of the boot identity unknown; nested jobs; no POSIX CPU ceiling; hybrid CPUs approximate. Added: O-1 (POSIX: a guard
killed with SIGKILL cannot end its workload); the interface's collection counts are not linked to evidence files;
the source archive is the whole tracked repository (553 MB uncompressed, 88 lab listening WAVs). M23-UC-1..4 and
M23-L1..L6 unchanged. E-T2, AC-RS-7 and the M2.5 binding evaluation are outside V1.0.

## 8. Outstanding release blockers

1. Reviewer: entries A1–A4 and A8, the M24-ET2D1-06 scope change, F-V1-5's option, the E-T2 freeze verification.
2. Owner: V1, then D6.
3. D6 evidence on macOS and Windows (checklist rows 02–04, 09, 10, 12–14, 16).
4. After D6: the final `1.0.0` version commit, the bundle rebuilt at that commit, the checklist completed from
   evidence, and owner V2 (release, version, commit, bundle SHA-256, tag).

## 9. What the reviewer is asked to decide

1. A1 M2.3 bounded acceptance. 2. A2 M2.4 increments 1–2 within scope. 3. A3 the resource-protection review,
including the F-V1-7 and F-V1-8 fixes (Windows evidence at D6). 4. A4 the interface with the F-V1-6 rules.
5. A5 version identity and the M24-ET2D1-06 scope change. 6. A8 the corrected release-smoke step, before D6.
7. F-V1-5: option (a) or (b) for an interrupted E-T2 run (no effect on V1.0). 8. The E-T2 freeze verification
(unchanged request; now against the dedicated checkout).
