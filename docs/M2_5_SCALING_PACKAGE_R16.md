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

## How the owner would run it (after permitting it; under the Music Production Mode guard)

```
python scripts/local/production_guard.py permit --note "M2.5 scaling package (P5)"
python scripts/local/production_guard.py run -- python scripts/m2_5/scaling_package.py --scratch D:\dsplab-scratch
```

- With `PYTHONPATH=src` and the pinned environment. The script sets OMP / OPENBLAS / MKL threads to 1 for the
  harness.
- The guard refuses or stops the run whenever production mode is active, and never resumes by itself.
- The default size (A3, n = 40, block 2, 480 units) should take minutes per worker count on an 8-core machine.
- Send back the JSON file.

## Mechanics test here (not scaling evidence)

This session's shared 2-CPU Linux machine, n = 4, 1 / 2 / 4 workers
(`results/research/m2_5/scaling_package_mechanics_test_r16.json`):
- the record hash was **identical** for 1, 2 and 4 workers;
- the worker-failure recovery passed, and so did the cancellation recovery;
- peak memory was about 0.42, 1.14 and 1.78 GB.

Timing is meaningless on two shared CPUs, so no speed-up is claimed.

**Not shown:**
- scaling above 2 workers (it needs the i9, P5);
- the Windows paths of the script (process listing through PowerShell CIM, CTRL_BREAK_EVENT, `taskkill`). These are
  written to the documented interfaces but have **not been executed**. The first Windows run is also their test.
