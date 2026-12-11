# M2.5: enforceable CPU ceiling for the Windows i9 package (round 17 direction s7 and s9, R4-CPU, F-R16-11)

**Design for review. Nothing here runs on the owner's machines, installs anything or enables a runner. The 11.6-hour
binding evaluation stays deferred.** Applies to `scripts/m2_5/scaling_package.py` and the guard
`scripts/local/production_guard.py` (`M2_5_SCALING_PACKAGE_R16.md`).

## 1. The gap (F-R16-11, accepted by the reviewer)

Today the CPU "limit" is BELOW_NORMAL priority (POSIX: niceness 10) plus a worker cap. Priority only decides who wins
under contention; an idle machine lets the workload take every core it has workers for. That is not an enforceable
ceiling.

## 2. Three quantities, kept apart in every record

| Quantity | Definition | Who sets it |
|---|---|---|
| **System-relative CPU** | share of all logical processors' cycles, 0–100 %. Windows job CPU-rate control expresses it as cycles per 10 000 (percent × 100) | the ceiling `--cpu-cap-percent` |
| **Worker-relative CPU** | CPU time ÷ (wall time × W) for W workers; 100 % = every worker busy all the time. A ceiling C binds once C < 100 × W ÷ L (L logical processors) | follows from W and C; reported |
| **Scheduling priority** | BELOW_NORMAL (Windows) / niceness 10 (POSIX): order under contention, never a limit | fixed, as now |

On a hybrid i9 (performance and efficiency cores) a cycle share is not a number of "core equivalents"; the record
therefore also stores the CPU model and the core topology, and worker-relative figures are labelled approximate there.

## 3. Mechanisms evaluated (Windows is the target; the package stays standard-library only)

| Mechanism | Enforceable ceiling | Whole process tree | Admin / install | Effect on measurements | Verdict |
|---|---|---|---|---|---|
| Priority class only (today) | no | inherited | none | none while idle | insufficient (F-R16-11) |
| Worker cap only (today) | no (bounds parallelism, not CPU share) | yes | none | none | keep, not sufficient |
| **Job object, CPU rate control, hard cap** (`JOBOBJECT_CPU_RATE_CONTROL_INFORMATION`, `ENABLE \| HARD_CAP`, `CpuRate` = % × 100; Windows 8+) | **yes**: once the job reaches its cycles for the interval, its threads wait for the next one, even with idle cores | **yes**: every descendant joins the job; breakaway not permitted | none (ctypes, `kernel32`) | distorts speed when it binds; a binding cap must be recorded and kept out of scaling comparisons | **selected** |
| Job object, weight-based rate | no (relative weight) | yes | none | varies with other load | rejected |
| Job object, min/max rate | yes (MaxRate) | yes | none | as hard cap | equivalent; hard cap is simpler |
| Job object extended limits (`KILL_ON_JOB_CLOSE`, job memory limit, active-process limit, priority class) | n/a | yes | none | none unless a limit is hit | **selected** for containment, cleanup, memory and process count |
| Affinity mask (`SetProcessAffinityMask`) | per-core only | inherited, not enforced | none | changes the scheduling being measured; fewer cores than workers invalidates a scaling point | rejected for benchmarks |
| Duty-cycle suspend/resume of the tree | coarse | best effort | none | destroys timing | rejected |
| Linux cgroup v2 `cpu.max` (e.g. via `systemd-run --user --scope`) | yes | yes | needs delegation; not on macOS | as hard cap | not the target; possible later |
| macOS `taskpolicy` | no (QoS clamp) | inherited | none | yes | not a ceiling |

On POSIX the package keeps priority and the worker cap and reports `cpu_ceiling: "not enforceable on this platform"`;
it refuses `--cpu-cap-percent` there rather than claim a ceiling it cannot enforce.

## 4. Design (Windows)

**Launch without a race.** The harness is started through a tiny trampoline (`python -I -c …`) that waits on its
standard input before importing anything. The package creates the job object, applies every limit, calls
`AssignProcessToJobObject` on the trampoline's process handle, then writes one line; only then does the trampoline run
the harness. No grandchild can exist before the job does. The package itself stays outside the job, so its watchdog,
production-mode checks and cancellation are never throttled by the cap.

**Limits applied to the job** (all before the release line):

| Requirement (s7) | Job setting | Package behaviour |
|---|---|---|
| Configurable CPU ceiling | CPU rate control `ENABLE \| HARD_CAP`, `CpuRate = round(cap × 100)`; `--cpu-cap-percent` 5–100, default **50** | preflight refuses a value outside the range or a failed `SetInformationJobObject` (exit 2) |
| Configurable worker ceiling | `--workers` list as now; job active-process limit = max workers + harness + margin 2 | a breach fails the run (exit 3) |
| Configurable memory ceiling | job memory limit = `--max-memory-gb` (existing default: the guard's budget) | the sampled limit stays as the early stop; the job limit is the hard backstop (allocation fails → harness exit 4 → package exit 3, memory) |
| Low priority | job priority class BELOW_NORMAL (also enforced on children that try to raise it) | unchanged semantics |
| Process-tree containment | all descendants in the job; `BREAKAWAY_OK` and `SILENT_BREAKAWAY_OK` not set | preflight verifies with `IsProcessInJob` on the trampoline |
| Reliable cancellation | Ctrl+C / CTRL_BREAK as now, then `TerminateJobObject` after the grace period | ABORTED, exit 3, never evidence |
| Reliable cleanup | `KILL_ON_JOB_CLOSE`: closing the last handle (including the package dying) ends every process in the job | after each run: job accounting `ActiveProcesses == 0`, else FAIL |
| Persistent Music Production Mode | unchanged guard flag file; the package's own watchdog unchanged | stop → `TerminateJobObject` |
| Explicit manual permission to resume | unchanged (`permit`) | — |
| No automatic resumption after reboot | no service, task or runner (unchanged); **new:** the permission is bound to the boot session (boot time from the OS) so a reboot revokes it and a queued request needs `permit` again | guard gap G-1 below |

**Accounting recorded per run** (`QueryInformationJobObject`): total user and kernel time, total and peak active
processes, peak job memory, the cap, W, L, CPU model and topology, wall time; derived system-relative and
worker-relative CPU; and `cap_bound` = (CPU time ÷ (wall × L)) ≥ (cap − 2 percentage points).

**Guard gap G-1 (inferred from reading the guard; not tested).** The guard's permission survives a restart in its
state file. Nothing restarts a workload by itself (no daemon), so this is not automatic resumption, but a manually
re-run queue entry after a reboot would not need a fresh `permit`. Proposed: store the boot identifier with the
permission (Windows boot time, Linux `/proc/sys/kernel/random/boot_id`, macOS `kern.boottime`) and treat a mismatch as
"not permitted" (exit 77). Regression test LAB-MPM-015 (planned).

## 5. Keeping performance measurement valid

| Profile | Cap | Use | Rule |
|---|---|---|---|
| **BENCH-LP** | 100 % (job still used for containment, memory, cleanup) | scaling benchmarks (worker counts 1/2/4/8) | the cap never binds; `cap_bound` must be false at every point, else the point is invalid |
| **SAFE-50** (default) | 50 % | non-benchmark computing, mechanics checks | timings recorded but never compared with BENCH-LP results |
| **SAFE-n** | owner-chosen n | as SAFE-50 | named in the record |

Every result records its profile; comparisons are made only within one profile, on one machine, with production mode
clear throughout. The record-hash identity check (results identical across worker counts) is profile-independent and
stays mandatory.

## 6. Validation plan (stand-in workload; authorised environment only)

The stand-in is a pure-Python busy loop in W processes, so no install and no real harness. It runs on a GitHub-hosted
Windows runner, which is the authorised environment. That happens either in a run of the diagnostic workflow, once its
diff (R4-CI) is approved, or in the consolidated binding run (D6). It is never run on the owner's PC.

| ID | Check | Pass |
|---|---|---|
| CRL-T1 | cap 25 % with W = L busy processes for 10 s | system-relative CPU ≤ 25 % + 3 points; `cap_bound` true |
| CRL-T2 | cap 100 % with W = 1 | `cap_bound` false; CPU ≈ 1/L of the system |
| CRL-T3 | a grandchild started by the stand-in | in the job (`IsProcessInJob`); breakaway attempt refused |
| CRL-T4 | package killed abruptly (`TerminateProcess`) | every job process gone within 2 s (`KILL_ON_JOB_CLOSE`) |
| CRL-T5 | CTRL_BREAK to the package during a capped run | ABORTED, exit 3, no survivors; time to stop recorded (watchdog latency under the cap) |
| CRL-T6 | job memory limit 256 MB, stand-in allocates 512 MB | allocation fails inside the job; package exit 3 (memory) |
| CRL-T7 | invalid cap (0, 101) or rate control unavailable | preflight refusal, exit 2, nothing started |
| CRL-T8 | POSIX | `--cpu-cap-percent` refused; record says "not enforceable on this platform" |

Each check has a negative control (the same check with the job setting removed must fail), as for SCL-01..06.

## 7. Sequence and what stays blocked

1. Reviewer reviews this design (including profiles and G-1).
2. Implementation in the package and guard with CRL-T1..T8 and LAB-MPM-015. Until a Windows runner is authorised, the
   Windows checks are not run and are reported as **not run**, never as passed.
3. Validation on a Windows runner (diagnostic workflow or the D6 binding run).
4. Owner D5 (i9 execution permission), with the first run as listed in CP3 s10: preflight-only first; then the
   cancellation test in Production Mode, process-tree cleanup, the memory and CPU limits, worker comparisons under
   BENCH-LP and record-hash identity.

The 11.6-hour binding evaluation stays deferred (P5c).

**Coordination (read only).** TG-Development's Build Manager design (BM-001, 07 s5, at `da600ae`) uses the same
mechanism for Windows jobs: a job object with BELOW_NORMAL priority, a CPU-rate hard cap, a job memory limit and
kill-on-close, without administrator rights. Its development is suspended (BM-OWNER-009), so this package does not
depend on it.
