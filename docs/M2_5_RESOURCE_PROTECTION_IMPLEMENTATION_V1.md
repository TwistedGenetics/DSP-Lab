# M2.5 resource protection: implementation record (V1.0 direction s5; design `M2_5_CPU_RESOURCE_CEILING_R17.md`)

**Implemented; the Windows checks are NOT RUN.** No GitHub-hosted Windows run is authorised at the moment: the
diagnostic workflow is inactive (s9) and the consolidated binding run needs owner D6. CRL-T1..T6 therefore report
SKIPPED ("NOT RUN") on Linux and macOS and are never counted as passed. Nothing ran on the owner's machines; no runner,
service or install was added. The 11.6-hour evaluation stays deferred (P5c).

## 1. What was built

| Requirement (V1.0 s5) | Implementation | Platforms |
|---|---|---|
| Configurable hard CPU-rate ceiling | job CPU rate control `ENABLE \| HARD_CAP`, `CpuRate = n × 100`; profiles `BENCH-LP` (cap 100, no rate control) and `SAFE-n` (5 ≤ n ≤ 100); scaling package default `SAFE-50`; guard `run --profile` (default `BENCH-LP`, so a wrapped package that caps its own harness is not throttled) | Windows; POSIX refuses a cap (scaling package preflight exit 2, guard exit 78) and records "not enforceable on this platform" |
| Configurable worker-count ceiling | `--workers` as before; job active-process limit = largest W + 4 (trampoline, harness, margin 2); a refusal is a `WORKER_LIMIT` abort (exit 3) | Windows (POSIX: the existing worker cap) |
| Configurable memory ceiling | job memory limit = `--max-memory-gb` (guard: the memory budget); the sampled limit stays the early stop; a refused allocation is a `MEMORY_LIMIT` abort (exit 3) | Windows (POSIX: sampled limit, unchanged) |
| Process-tree containment | every descendant in the job; `BREAKAWAY_OK` / `SILENT_BREAKAWAY_OK` never set; `IsProcessInJob` verified before release | Windows (POSIX: process group, unchanged) |
| Kill-on-close | `KILL_ON_JOB_CLOSE`; the job handle is not inheritable, so only the launcher holds it | Windows |
| Race-free workload attachment | trampoline `python -I -c` that runs nothing until exactly `GO\n` arrives on its standard input; assign, verify, then release; end of input → exit 2, nothing run | protocol on every platform (CRL-S2); attachment Windows 
| F-V1-7 (RC2 review, inferred from the code and CPython's documented venv behaviour; not reproduced, no Windows here) | a Windows venv's `python.exe` is a redirector that starts the base interpreter as a child at once, possibly before the assignment, so the interpreter that runs the workload could stay outside the job while `IsProcessInJob` on the redirector passes. Fixed: the trampoline runs on `sys._base_executable` in a Windows venv (as `multiprocessing` does), the job has a unique session-local name (an existing name is refused), and after the release line the trampoline checks its **own** membership of that job and exits 2, nothing run, when it is not in it or cannot tell (fail closed) | CRL-S5 (Linux PASS: fail-closed branch, argument, interpreter choice); CRL-T9 Windows NOT RUN |
| Reliable cancellation | CTRL_BREAK to the workload's process group, grace period, `TerminateJobObject` | Windows (POSIX: SIGTERM, then SIGKILL to the group, unchanged) |
| Reliable child-process cleanup | after every run: job `ActiveProcesses` must be 0, else terminated and counted as a leftover (a failure in the scaling package) | Windows |
| Low-priority scheduling | job priority class `BELOW_NORMAL` for every process | Windows (POSIX: niceness 10, macOS utility QoS, unchanged) |
| Explicit local-computing permission | unchanged `permit`, now bound to the boot | all |
| Persistent Music Production Mode | unchanged flag file; `enter` revokes the permission | all |
| **G-1** | permission bound to the boot identity: Linux `boot_id`, macOS `kern.bootsessionuuid` (fallback `kern.boottime`), Windows kernel boot time (seconds) plus the registry boot counter; mismatch, a missing binding (pre-G-1 state) or an unverifiable identity → not permitted (exit 77); `permit` refused when the identity cannot be determined | all |
| Measurement validity (design s5) | per run: profile, cap, job accounting (user + kernel time, processes, peak job memory, limit messages), system-relative and worker-relative CPU kept apart, `cap_bound`; CPU model and core topology (Windows efficiency classes; macOS performance levels); BENCH-LP points with `cap_bound` true are invalid; SAFE timings flagged not comparable | all (accounting Windows) |
| Exit codes | INCOMPLETE 4 / ABORTED 3 unchanged; scaling package 0/1/2/3/4 unchanged; guard adds 78 (ceiling cannot be applied, nothing started) | all |

Files: `scripts/local/job_control.py` (new, standard library only), `scripts/local/production_guard.py`,
`scripts/m2_5/scaling_package.py`; stand-in `tests/fixtures/m2_5/crl_standin.py`.

## 2. Tests

| ID | Check | Linux (here) | macOS / Windows |
|---|---|---|---|
| CRL-S1 | ctypes layouts = Windows x64 headers (64, 48, 144, 8, 48, 16 bytes); breakaway never applied | PASS | at the next binding run |
| CRL-S2 | trampoline runs nothing before the release line; exit code passes through; EOF or a wrong line → 2, nothing run | PASS | at the next binding run |
| CRL-S3 | the three CPU quantities kept apart; `cap_bound` formula | PASS | — |
| CRL-S4 | profiles BENCH-LP / SAFE-n; everything else refused | PASS | — |
| CRL-T1 | cap 25 %, W = L busy 10 s: ≤ 28 %, bound; **control** without rate control > 28 % | NOT RUN | Windows: NOT RUN (D6 or diagnostic workflow) |
| CRL-T2 | cap 100 %, W = 1: not bound, ≈ 1/L | NOT RUN | NOT RUN |
| CRL-T3 | grandchild in the job; breakaway refused; **control** with BREAKAWAY_OK (inconclusive → SKIP if an enclosing job forbids breakaway) | NOT RUN | NOT RUN |
| CRL-T4 | launcher killed by TerminateProcess: tree gone within 2 s; **control** without KILL_ON_JOB_CLOSE survives | NOT RUN | NOT RUN |
| CRL-T5 | CTRL_BREAK to the package under SAFE-25: exit 3, SIGNAL, no survivors, time to stop recorded | NOT RUN | NOT RUN |
| CRL-T6 | job memory limit 256 MB vs 512 MB allocation: exit 4 + JOB_MEMORY_LIMIT; package aborts MEMORY_LIMIT; **control** without the limit succeeds | NOT RUN | NOT RUN |
| CRL-T7 | cap 0, 101, malformed → exit 2, nothing created; rate control unavailable → preflight `resource_ceiling` fails | PASS | at the next binding run |
| CRL-T8 | POSIX: SAFE-n refused with "not enforceable"; guard `run --profile SAFE-50` exit 78, nothing started; BENCH-LP control runs | PASS | macOS at the next binding run |
| LAB-MPM-015 | restart → refused (77), request queued; identity unavailable → permit and permission refused; pre-G-1 state refused; fresh permit restores | PASS | at the next binding run |
| CRL-S5 | F-V1-7: a trampoline told to check a job refuses (exit 2, nothing run) when it cannot verify membership; job name passed; base interpreter in a Windows venv | PASS | — |
| CRL-T9 | F-V1-7: a trampoline outside its named job exits 2, nothing run; control through `launch_in_job` runs | NOT RUN | Windows: NOT RUN (D6) |
| LAB-MPM-015b | the real boot identity is readable, named and stable; `permit` then `status` valid in this boot | PASS (Linux) | at the next binding run |

Regression: LAB-MPM-001..014 (16 tests) and SCL-01..06 (7) pass on Linux after the change. Their Windows paths now go
through the job (CTRL_BREAK, then `TerminateJobObject` instead of `taskkill /T`): to be shown at the binding run.

## 3. Limitations (recorded, not hidden)

| # | Limitation |
|---|---|
| RP-L1 | No Windows evidence yet: every Windows behaviour above is implemented from the documented API and checked only for layout and logic on Linux |
| RP-L2 | Windows Fast Startup: "Shut down" then power-on resumes the same kernel session and keeps the permission; "Restart" revokes it. A clock step that moves the recorded boot time also revokes it (fail closed) |
| RP-L3 | Nested jobs: the guard's job contains a wrapped scaling package, which nests its own capped job for the harness (Windows 8+). If a runner's enclosing job forbids an operation, the preflight refuses (exit 2) rather than run unprotected |
| RP-L4 | POSIX has no enforceable CPU ceiling here (cgroup v2 `cpu.max` would need delegation; macOS has none); a cap is refused, never claimed |
| RP-L5 | Worker-relative CPU on a hybrid processor is approximate (efficiency classes recorded) |

## 4. What stays blocked

Windows validation (CRL-T1..T6 and the Windows paths of LAB-MPM and SCL): the diagnostic workflow after the reviewer
approves its diff, or the consolidated binding run (owner D6). Then owner D5 (i9), first run as in CP3 s10:
preflight only; cancellation in Production Mode; process-tree cleanup; memory and CPU limits; worker comparisons under
BENCH-LP; record-hash identity.
