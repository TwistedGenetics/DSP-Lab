# V1.0 release candidate 2: engineering acceptance entries (V1.0 RC1 final direction s3–s10)

Prepared for independent sign-off. **Submitted implementation evidence only:** none of these entries is the
reviewer's verification, an owner authorisation or a release approval. Source: **`df713f4`** (package `1.0.0rc2`).
Linux x64 evidence from this workspace (CPython 3.13.18) in `results/v1.0-rc2/`; macOS ARM64 and Windows x64 are
**NOT RUN** until the consolidated run (owner D6). A skipped or unexecuted platform-specific test is never counted
as passed.

## A1. M2.3 bounded acceptance (opt-in claim scope; direction s3, R1)

| Item to confirm | Result at RC2 | Evidence |
|---|---|---|
| F-V1-2 corrected | yes: an empty aggregate refuses every numeric quantity, all four conditions | M23-V1-01 (reproduced 4 failures before the fix, RC1) |
| Empty below-frequency aggregates cannot produce a successful verdict | refused; returned only when a line lies below the declared frequency; no declared frequency refused | M23-V1-02 |
| Non-numeric values rejected | lists, label tables and text are not verdict quantities | M23-V1-03 |
| Empty cases and runs | ERROR, never PASS; all-NOT_EVALUATED never shown as PASS | M23-V1-04 |
| Unsupported conditions M23-UC-1..4 reported | declared in `runner/claim_scope_domain.py`, assessable per call, never claimed | M23-V1-05 |
| Revision 1 remains the default | index default `4.0.0`; no configuration or report change for the opt-in | M23-V1-06; `config verify` 8/8 |
| All 198 lab verdicts unchanged | 198/198 PASS; every verdict and every check record identical to RC1 except durations and one temporary-directory path in LAB-IO-N01's messages | `validate-lab_linux_x64.json`, `validate_lab_comparison_rc1_rc2.json` |
| M23-L1..L6 enforced | L1 and L3 by code (aggregate counting; UC flags); L2, L4–L6 stand as recorded limitations; none changed | `M2_3_ACCEPTANCE_PACKAGE_R17.md` s3 |
| MG-1..MG-9 mandatory before default migration | none started; MG-7 still blocked: the configuration index is one of the 23 E-T2-frozen files, and under F-V1-1 option B the development checkout may differ from the freeze only in the version line (ET2-ISO-03) | ET2-ISO-03 |

Scope for sign-off: the opt-in path only, revision 1 default, within M23-L1..L6. Not requested: a default switch.
Recommendation (engineering): accept within this scope.

## A2. M2.4 production statistical increments 1–2 (direction s4, R2)

| Item | Result | Evidence |
|---|---|---|
| Increment 1 (declare ratio, converter stimulus plan, prototype recovery, certified bounds, line classification) | acceptance checks fixed before code (`2a1ce10`); 87 passed, 1 skipped (stated cost); 13/13 mutants rejected | `M2_4_PRODUCTION_INCREMENT_1.md` Status |
| Increment 2 (frequency-response, latency, rational delay, update batching) | acceptance checks fixed before code (`9c8d096`); 60 passed; 12/12 mutants rejected | `M2_4_PRODUCTION_INCREMENT_2.md` Status |
| Still holding at RC2 | both increment test files pass in the full regression at `df713f4`; no M2.4 production file changed since RC1 | full regression record |
| Explicit exclusions | E-T2 results (not run); AC-RS-7 **UNEVALUATED** ("count <= 9 of 2000" unchanged); unsupported statistical populations; unvalidated production thresholds; AC-RS-6 not claimed (increment 2, reading 10) | as listed |

Recommendation (engineering): accept increments 1–2 within their demonstrated, deterministic scope, with the
exclusions above. Accepted statistical reference work is not reopened (no new defect found).

## A3. M2.5 production evaluation, parallel processing and resource protection (direction s5, R3)

Review of `scripts/local/job_control.py`, the guard (`scripts/local/production_guard.py`) and the scaling package
against `M2_5_CPU_RESOURCE_CEILING_R17.md`. Static review on Linux plus the Linux-runnable tests; **no Windows
execution evidence exists** and none is substituted.

| Point | Implementation (reviewed) | Linux evidence | Windows |
|---|---|---|---|
| CPU-rate limit | `ENABLE \| HARD_CAP`, `CpuRate = n × 100`; BENCH-LP (no rate control) and SAFE-n (5–100) preserved | CRL-S4, CRL-T7 | CRL-T1, T2 NOT RUN |
| Worker limit | active-process limit = W + 4 | — | NOT RUN |
| Memory limit | job memory limit | — | CRL-T6 NOT RUN |
| Process-tree containment, no breakaway | breakaway flags never set; children inherit the job | CRL-S1 | CRL-T3 NOT RUN |
| Kill-on-close | `KILL_ON_JOB_CLOSE`; non-inheritable handle; the trampoline closes its query handle at once | — | CRL-T4 NOT RUN |
| Race-free attachment | trampoline waits for `GO\n`; **F-V1-7 fixed** (below) | CRL-S2, CRL-S5 | CRL-T9 NOT RUN |
| Cancellation, incl. during start | CTRL_BREAK, grace, `TerminateJobObject`; **F-V1-8 fixed** (below) | LAB-MPM-014, LAB-MPM-016, SCL-05, SCL-07 | CRL-T5 NOT RUN |
| Cleanup | active processes must be 0 after a run, else terminated and counted | SCL-03 | NOT RUN |
| Low priority | job priority class BELOW_NORMAL; POSIX niceness 10 | LAB-MPM | NOT RUN |
| Accounting | user/kernel time, processes, peak job memory, limit messages | CRL-S3 | NOT RUN |
| Music Production Mode, explicit resume, boot-bound permission, fail closed | unchanged; G-1 boot identity | LAB-MPM-001..015, 015b | NOT RUN |
| Controlling process killed | Windows: kill-on-close ends the tree; POSIX: no equivalent, the workload outlives a killed guard (observation O-1 below) | — | CRL-T4 NOT RUN |
| Nested jobs | Windows 8+ nesting; a refused limit fails the preflight (exit 2), never runs unprotected (RP-L3) | — | NOT RUN |
| Fast Startup | RP-L2 stands: whether the registry `BootId` in the identity changes on a Fast Startup power-on is **unknown** (no Windows evidence); a Restart revokes | — | NOT RUN (cannot be exercised on a hosted runner) |
| Capped vs unrestricted benchmarking | three CPU quantities kept apart; `cap_bound`; SAFE timings flagged not comparable | CRL-S3 | NOT RUN |

**F-V1-7 (inferred from the code and CPython's documented Windows venv behaviour; not reproduced here).** A Windows
venv's `python.exe` is a redirector that starts the base interpreter as a child immediately. Started that way, the
trampoline's real interpreter (which later starts the workload) could be created before `AssignProcessToJobObject`
and stay outside the job, while `IsProcessInJob` on the redirector still passed: no CPU cap, containment or
kill-on-close for the workload. The guard and the scaling package installed by `install.ps1` run from a venv, so this
is the owner's configuration. Fixed in `aa42996`: the trampoline runs on `sys._base_executable` (as `multiprocessing`
does), the job gets a unique session-local name (an existing name is refused), and after the release line the
trampoline checks its own membership of that job and exits 2 without running anything if it is not in it or cannot
tell. Tests: CRL-S5 (Linux: fail-closed branch, argument, interpreter choice) PASS; CRL-T9 (Windows) NOT RUN.

**F-V1-8 (verified, reproduced).** A cancel arriving between the creation of the workload and the moment the guard
(or the scaling package) held it escaped: the guard raised out of `run_guarded`, the package's handler found no
process to stop, and on POSIX the workload, in its own session, kept running. Fixed in `1b367df` and `f286d38`:
the cancel signals are deferred across the start (handlers, not the signal mask, so the workload inherits nothing
blocked) and then handled as any cancel. LAB-MPM-016 and SCL-07 fail on the old code and pass now.

**O-1 (observation, not changed):** on POSIX nothing ends a workload if the guard process itself is killed with
SIGKILL (no job object); its watchdog dies with it. Recorded for the reviewer with RP-L4; the owner's Windows i9 is
covered by kill-on-close.

Required before Windows resource enforcement is accepted: CRL-T1..T6 **and** CRL-T9 pass at D6. The 11.6-hour
evaluation stays deferred; no local computing on the owner's machines.

## A4. Shared product validation interface `tg.product-validation/1` (direction s6, R4)

| Item | Result | Evidence |
|---|---|---|
| Schema validation | published schema = validator structure | INT-PVI-06 |
| Migration from the candidate schema | /0 read, migrated to a /1 draft that invents nothing and stays invalid until completed; migration deterministic | INT-PVI-05; determinism check (validate twice, key order, migrate twice: identical) |
| Evidence hash recomputation; missing evidence | recomputed with `--evidence-root`; missing, tampered and escaping files refused | INT-PVI-03, INT-PVI-08 |
| Invalid manifest rejection | 7 structural and 15 rule defects rejected | INT-PVI-03 |
| Engine-profile selection | heritage engines only under P2/P3 | INT-PVI-03 |
| Unsupported conditions | UNSUPPORTED / NOT_RUN / SKIP never PASS | INT-PVI-04 |
| Reference integration PASS; negative control FAIL | derived PASS with hashes; broken engine derived FAIL, PASS declaration rejected | INT-PVI-01, INT-PVI-02; smoke rows |
| Deterministic handling | identical results for identical input | ad-hoc check above |
| Supported operating systems | Linux PASS; macOS, Windows NOT RUN | D6 |
| **A supplied PASS cannot override failed or missing evidence** | **was not met: F-V1-6, fixed** | INT-PVI-08 |

**F-V1-6 (verified, reproduced).** On the reference integration's valid PASS manifest, four changes all stayed
VALID with derived PASS before the fix: a PASS result without its evidence; a DSP-Lab report whose own verdict was
FAIL under a result declared PASS (hash updated); no evidence root; no evidence root with a listed file that does not
exist. Fixed in `24f6d86`: a PASS result needs evidence; PASS is derived only when every listed evidence file was
found under the evidence root with its hash; a result whose evidence is a DSP-Lab JSON report is judged by the more
conservative of the report's verdict and the declared one, and a difference is an error. Schema and structure
unchanged; the separate `dsp-lab-product` command retained; `src/dsp_lab/cli.py` untouched.
Residual limitation: reference-collection counts are product-declared and not linked to evidence files in /1.

Product adoption stays independent of the laboratory release; no product repository was changed.

## A5. Release version identity (direction s2)

| Item | Result | Evidence |
|---|---|---|
| E-T2 isolated before the version change | dedicated checkout `569b620` (branch `experiment/e-t2-b71d6f34`): verifier 27/27, closure audit 8/8, 18 guarded tests with 0 guard events, isolation check 13/13; E-T2 not run | `M2_4_E_T2_ISOLATED_CHECKOUT.md`; `results/m2.4/e_t2_d1_verification/isolated_checkout_569b620/` |
| One version | `1.0.0rc2` in `pyproject.toml`, `__version__`, `dsp-lab --version`, `dsp-lab-product --version`, wheel and source-archive names, archive prefix, manifest, install docs, evidence records | REL-05; smoke row "version" now requires the exact manifest version |
| Development checkout cannot run E-T2 | only `src/dsp_lab/__init__.py` differs from the freeze, only in its version line; the script's own predicate reports the mismatch | ET2-ISO-03, M24-ET2D1-06 (scoped, see below) |
| M2.2 baseline and immutable contracts not invalidated | `__init__.py` is not in the M2.2 manifest; LAB-BL22R2-001..005 pass; no enforcement file changed; 198 verdicts identical | full regression at `973ca38` and `df713f4` |
| Baseline-enforcement tests | none weakened |  |

One freeze test changed scope, for the reviewer to confirm: M24-ET2D1-06 no longer requires the *development* tree to
equal the freeze record byte for byte; it requires equality except the version line of `__init__.py`. The byte-exact
requirement now applies where the run happens: the pin (ET2-ISO-01), the execution checkout (X6) and the E-T2 script
itself. Every other edit of a frozen file still fails both tests (mutation-checked on `errors.py` and on a non-version
edit of `__init__.py`).

## A6. Cross-platform operation (direction s9)

Linux x64: full regression, 198/198, clean install and 23/23 commands, locks, licences, inventory: PASS at `df713f4`.
macOS ARM64 and Windows x64: **NOT RUN** (the routine CI is Linux-only by policy). The last three-platform binding
evidence is still run 48675690850 (round 16), which predates the V1.0 work. Status: **NOT RUN** until D6.

## A7. Installation and distribution (direction s7)

| Item | Result |
|---|---|
| Bundle | `scripts/release/build_release.py --label 1.0.0rc2`: wheel, source archive, two hashed locks, `install.sh`, `install.ps1`, interpreter check, manifest, SHA256SUMS; rebuilt byte-identical (REL-01) |
| Isolated environment, checksums, dependency hashes, existing prefix refused, nothing outside the prefix, no services, no workload activation | `install.sh`: PASS (smoke 23/23 on Linux; guard status 77 after install = no permission); `install.ps1`: NOT RUN |
| Uninstall and rollback | documented (`INSTALL_V1.md` s4) |
| Archive content | no virtual environment, cache, bytecode, temporary or editor file, no credential pattern (GitHub, AWS, Slack, private keys), wheel holds the package only; the source archive is the whole tracked repository (3411 files, 553 MB uncompressed), including 88 lab listening WAVs (100 MB, lab-generated; owner samples are never committed) and product reference renders | `archive_audit.json` |
| Distribution restriction | internal use only (`Private :: Do Not Upload`, OWNER-014); nothing published |

Option for the reviewer, not taken (the direction says retain the existing architecture): a slimmer source archive
without `ci-evidence/` and listening WAVs.

## A8. Binding-only release-smoke workflow step (direction s8; review before D6)

| Item | Result |
|---|---|
| Runs only under binding conditions | manual run, pull request, push to main, or `[evidence]` / `[full-ci]`; routine development pushes skip it (CI 49186867652: skipped as intended) |
| Routine CI not expanded | unchanged for routine pushes |
| Inputs | the platform tag comes from the interpreter, not from user input; the commit message is used only in `if:` expressions, never in a script |
| Permissions | workflow `contents: read`; the step is in the read-only job |
| Isolation | bundle and installation under `RUNNER_TEMP`, new prefix, work directory must be empty |
| Failure is a failing result | `bash -eo pipefail`; smoke exits 1 on any FAIL. **W-2 (fixed, `1aa15ad`):** a smoke failure used to skip that platform's remaining checks (regression, lab cases); the step now continues on error and a final step fails the job, so every check is still recorded |
| Evidence retained | `results/m1/<platform>/release-smoke/` (build output, manifest, SHA256SUMS, `smoke.json`), uploaded with `if: always()` |
| Platform failures reported per platform | one matrix leg per platform, `fail-fast: false`, platform recorded in `smoke.json` |
| **W-1 (fixed, `1aa15ad`)** | the step built with `--label rc-ci`, which the RC2 builder refuses (REL-05); it now uses the package version |

The optional diagnostic workflow stays inactive and is not a V1.0 blocker.
