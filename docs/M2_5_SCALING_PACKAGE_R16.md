# M2.5: multicore scaling package for the owner's Windows i9 (round 16, TASK.md s4 M2.5)

**Prepared, not run on the owner's machine.** Local computing, dependency installation and the 11.6-hour binding
evaluation all wait for the owner's authorisation (P5). A run would be exploratory and never evidence for a criterion.

## What it is

`scripts/m2_5/scaling_package.py`:
- **Portability.** It runs on Windows, macOS and Linux and uses the standard library only, so nothing is installed
  beyond the pinned environment that DSP-Lab already uses.
- **What it runs.** It drives the harness's own command line (`binding_evaluation.py`, unit mode) on one throwaway
  label, with reduced n. Records go to a scratch directory **outside** the repository.
- **Per worker count (1, 2, 4, 8)** it reports:
  - the record's canonical SHA-256, without timing, parallel block or platform. **Identity across worker counts is
    required.**
  - wall clock;
  - peak total resident memory of the process tree (sampled every second);
  - CPU utilisation;
  - the exit code, using the round 16 table: 0/1 complete; 2, 3, 4 incomplete.
- **Recovery at the largest worker count**, each followed by a restart on the same checkpoints:
  - a worker killed at about 40 %: exit 3, no record;
  - the whole run cancelled at about 40 %: SIGTERM, or CTRL_BREAK_EVENT on Windows.

  Each restart must give the 1-worker record hash.
- **The result.** It writes `scaling_package_result.json` in the scratch directory and prints PASS or FAIL.

## Safeguards (round 16 CP2 direction s5, R-I9; added at checkpoint 3)

| Safeguard | What it does | Regression test |
|---|---|---|
| Preflight (Windows-specific where it matters) | Refuses with exit 2, before anything starts, unless: production mode is clear and you have permitted local computing (guard `status` / `permit`); 64-bit CPython 3.13 with the locked NumPy 2.5.3 and SciPy 1.18.1; the process listing works (Windows: PowerShell CIM sees this process) and `taskkill` exists; enough logical CPUs for the largest worker count; the memory limit within the guard's budget (half of physical memory) and the estimated peak (0.4 + 0.45 GiB a worker: about 4 GiB at 8) within the limit; that estimate + 2 GiB actually free; 2 GiB free disk; a scratch directory that is empty, outside the repository, outside OneDrive / Dropbox / iCloud / Google Drive and outside protected audio locations. `--preflight-only` prints the checks and stops. Available memory: Windows `GlobalMemoryStatusEx`, Linux `SC_AVPHYS_PAGES`, macOS `vm_stat` (free + inactive + speculative) | SCL-04, SCL-06 |
| Its own production-mode watchdog | Every 5 s during each harness run the package checks production mode itself, independently of the guard around it, and stops the run | SCL-02 |
| Memory limit | `--max-memory-gb` (default: the guard's budget, 32 GiB on a 64 GiB i9; `DSPLAB_MEMORY_BUDGET_GIB` lowers it). The harness tree is stopped if its resident memory exceeds it | SCL-01 |
| Cancellation | Ctrl+C, SIGTERM and (Windows) CTRL_BREAK to the package stop the current harness tree first, then write a partial result marked ABORTED (exit 3, never evidence) | SCL-05 |
| Process cleanup | After every harness run, any process of its tree still alive is killed and reported; a leftover fails the run | SCL-01, 02, 03, 05 |
| Low priority | The harness runs at BELOW_NORMAL on Windows (its workers inherit it) and niceness 10 on POSIX, even if started outside the guard | — |
| Guard cancel | Ctrl+C on the guard, or SIGTERM / SIGHUP / CTRL_BREAK to it, now stops its workload before the guard exits (130); the stop revokes the permission and the request stays queued | LAB-MPM-014 |

Exit codes of the package: 0 PASS, 1 FAIL, 2 refused by the preflight, 3 ABORTED (cancelled, production mode or
memory limit), 4 crashed (its harness trees are stopped first). The guard returns 75 when production mode stopped
it and 130 when you cancelled it.

**Two defects found and fixed while adding these (verified on Linux; Windows by CI):**
- **F-R16-2 (package).** The package started the harness in its own process group, so a guard stop (SIGTERM or
  CTRL_BREAK to the package's group) killed the package and left the harness and its workers running. Shown with the
  previous script and the stand-in harness: after SIGTERM the package exited (−15) and both stayed alive. Fixed by the
  package's stop handlers and cleanup; SCL-05.
- **F-R16-3 (guard).** Ctrl+C on the guard ended the guard but not its workload (the workload has its own process
  group or session, and an untimed wait is not interruptible on Windows). Shown with the previous guard: both
  LAB-MPM-014 cases failed and the workload outlived the guard. Fixed by waiting in short slices and stopping the
  workload on Ctrl+C or a stop signal; LAB-MPM-014.

## Exact manual instructions (Windows i9, PowerShell)

**Nothing here runs without your explicit local-computing authorisation for P5b, given when the PC is idle.** The
steps install nothing. If the DSP-Lab environment is not yet on the i9 (`.venv` with the locked packages), setting it
up is an installation (`docs/governance/LOCAL_COMPUTE_ENVIRONMENT.md` s1) and needs your separate approval first.

1. **Make the PC idle.** Close Ableton and any music application. Leave the machine alone while it runs (the guard
   and the package stop it anyway if a music application starts).
2. **Update the repository** (in your DSP-Lab folder):
   ```
   git fetch origin
   git checkout development/m2-advanced
   git pull --ff-only
   git rev-parse HEAD
   ```
3. **Point Python at the sources:** `$env:PYTHONPATH = "src"`
4. **Check the guard:** `.\.venv\Scripts\python.exe scripts\local\production_guard.py status`
   (exit 0 = clear and permitted; 77 = not yet permitted; 75 = production mode active: stop here).
5. **Give the permission (this is the authorisation):**
   `.\.venv\Scripts\python.exe scripts\local\production_guard.py permit --note "M2.5 scaling package (P5b)"`
6. **Preflight only (starts nothing):**
   `.\.venv\Scripts\python.exe scripts\m2_5\scaling_package.py --scratch D:\dsplab-scratch --preflight-only`
   Every line must say `ok`. If one says `FAIL`, stop and send the output.
7. **Run it under the guard:**
   ```
   .\.venv\Scripts\python.exe scripts\local\production_guard.py run -- .\.venv\Scripts\python.exe scripts\m2_5\scaling_package.py --scratch D:\dsplab-scratch
   ```
   It runs 1, 2, 4 and 8 workers, then two recovery checks at 8 (eight harness runs in all). Time on the i9 is
   unknown; expect minutes per run.
8. **To stop it at any time:** press Ctrl+C in that window, or start a music application, or run
   `production_guard.py enter` in another window. Everything stops within about 5–15 s, and the permission is
   revoked. Optional check in Task Manager: no `python.exe` from the run remains (the package also checks and
   reports it).
9. **Send back** `D:\dsplab-scratch\scaling_package_result.json`. If the result is FAIL or ABORTED, also send the
   `*.stdout.txt` and `*.stderr.txt` files from the same folder.
10. **Clean up:** delete `D:\dsplab-scratch`. Nothing else was written; the repository is unchanged.

## Mechanics test here (not scaling evidence)

This session's shared 2-CPU Linux machine, n = 4, 1 / 2 / 4 workers
(`results/research/m2_5/scaling_package_mechanics_test_r16.json`):
- the record hash was **identical** for 1, 2 and 4 workers;
- the worker-failure recovery passed, and so did the cancellation recovery;
- peak memory was about 0.42, 1.14 and 1.78 GB.

Timing is meaningless on two shared CPUs, so no speed-up is claimed.

**Not shown:**
- scaling above 2 workers (it needs the i9, P5b);
- the Windows paths with the real harness. From checkpoint 3, SCL-01..05 and LAB-MPM-014 run on the Windows CI
  runner with the stand-in harness, which executes the PowerShell CIM listing, CTRL_BREAK_EVENT, `taskkill` and the
  cleanup checks; the real harness on Windows remains for the first i9 run.
