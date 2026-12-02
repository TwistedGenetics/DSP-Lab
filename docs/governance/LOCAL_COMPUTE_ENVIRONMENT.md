# Optional local compute environment (owner's Windows i9, 64 GB, and MacBook Pro M2 Max, 96 GB)

Checkpoint 17 §7 adds the MacBook (section 8). **Music Production Mode protection is mandatory there** and applies on
the i9 as well: every heavy local workload runs under `scripts/local/production_guard.py` (section 8.2). Section 9
covers compatibility with the owner's shared Local/Cloud/Hybrid build infrastructure. Nothing here is configured yet;
every item is confirmed on the machine itself.

This guide implements owner directive 15, §10. It is **optional**.
- **What the machine would do:** extended statistical validation, parallel numerical workloads, large fixture generation, mutation testing, benchmarking and reference-archive storage.
- **What it does not replace:** GitHub-hosted runners stay the routine cross-platform validation (`m1-core`, `m2-statistics`).
- **No assumptions:** nothing here assumes the machine is configured.
- **No runner:** nothing here installs a self-hosted runner. A persistent runner connected to the repository needs a reviewed security architecture and explicit owner authorisation.

## 0. Readiness checklist (review document 16, §19 step 10)

Each item is checked on the machine itself. Nothing is assumed from this container.

| Item | Required value or check |
|---|---|
| Python | CPython **3.13.17** (`.python-version`), 64-bit. Another 3.13 patch runs, but its results are non-reference (LAB-M1-009) |
| Locks | `requirements/runtime.lock.txt` SHA-256 `ae9660701652e894ff533aa09836961e70af43f05c9c5c0acbd180cfd443c191`; `requirements/dev.lock.txt` SHA-256 `f0b4c4870822632794d4b57b3c905e6a80a241f26df2344013ab0458d86752de` (the values at this checkpoint; re-check against the checkout). NumPy 2.5.3, SciPy 1.18.1, binary wheels with verified hashes (`scripts\bootstrap.ps1`) |
| Checkout | branch `development/m2-advanced`, never `main`. `git rev-parse HEAD` is the source commit, recorded with every result. `git status --porcelain` must be empty: reports record a modified tree, and the comparator refuses it |
| Configurations | `python -m dsp_lab config verify` prints, among others, `4.0.0 1ea98024dc38fa6ed616c56aab37a9bcbfde9d111ce602ee92fd20d6afffdb14` (default) and `7.0.0 c0db2209bba1ad3f3a6518cfc87594f0fdb0b39d503330378bcf1edd9ea26016` (M2.2 candidate). Any `ERROR` line stops the work |
| Initial validation | `python -m dsp_lab validate-lab --json <dir>\validate-lab.json`: 146/146 PASS, exit 0, under the default 4.0.0. Then the full regression tier (§3) |
| Threads and workers | One BLAS thread per process (§2). Worker count no greater than the logical CPU count; `benchmark_scaling.py` refuses more. The chosen worker count comes from §5, not from the CPU count |
| Memory | Measured per run by the benchmark (§5): parent and largest-worker peak resident memory. Plan for `estimated_peak_total_bytes` of the chosen worker count, with headroom for the OS |
| Storage | A frozen statistical phase archive is about **670 MB** (tier 3, `EVIDENCE_RETENTION_POLICY.md`). The routine archive used for benchmarking is about 38 MB (387 captures). Results JSON is under 10 MB per phase |
| Evidence locations | Archives outside the repository (for example `D:\dsp-lab-archives\<phase>`). Results to be returned go to `results\benchmarks\` or `results\<milestone>\`. Nothing large is committed without the retention policy |
| Reproduction | Every result records its commit, configuration hash, Python, NumPy and SciPy versions, and archive manifest SHA-256. A reproduction re-runs the same command at the same commit on a verified archive and compares outcome digests, not timings |
| Runner | No self-hosted runner and no persistent connection to the repository (§7) |

## 1. One-time setup (PowerShell)

1. **Install CPython 3.13.17**, the reference patch in `.python-version`, from python.org (Windows installer, 64-bit). Use the `py` launcher. Other 3.13 patches run, but results are marked non-reference (LAB-M1-009).
2. **Install Git for Windows.** For identical hashes, keep the default `core.autocrlf=true`: the evidence tools normalise CRLF, and a fresh clone without autocrlf works as well.
3. **Clone and check out the branch to evaluate.** Do not work on `main`.

   ```powershell
   git clone https://github.com/TwistedGenetics/DSP-Lab.git
   cd DSP-Lab
   git checkout development/m2-advanced
   ```
4. **Install from the hashed lock files**, exactly as CI does. This uses binary wheels only and verifies every hash:

   ```powershell
   .\scripts\bootstrap.ps1                    # or: .\scripts\bootstrap.ps1 -Python C:\Path\to\python.exe
   .\.venv\Scripts\python.exe -m dsp_lab env   # records Python, NumPy, SciPy and platform
   ```

## 2. Thread pinning (required for parallel workloads)

NumPy's OpenBLAS starts its own thread pool, up to the number of logical CPUs, in every process. With W worker processes this oversubscribes the CPU (W × threads) and slows the run. Pin the libraries to one thread per process in the shell that starts the workload:

```powershell
$env:OMP_NUM_THREADS = "1"; $env:OPENBLAS_NUM_THREADS = "1"; $env:MKL_NUM_THREADS = "1"
$env:NUMEXPR_NUM_THREADS = "1"; $env:PYTHONPATH = "src"
```

`scripts/review/benchmark_scaling.py` sets these variables itself.

## 3. Tiered testing

| Tier | When | Command |
|---|---|---|
| Targeted | while working on one module | `.\.venv\Scripts\python.exe -m pytest -q tests\<file>.py` |
| Component | at a workstream checkpoint | `.\.venv\Scripts\python.exe -m pytest -q tests\negative tests\integration -k <area>` |
| Full regression | before any acceptance or integration checkpoint | `.\scripts\run_m1_checks.ps1` (the same as CI) |

On the 2-CPU development container the full suite takes about 6.5 minutes (`results/m2.2/closure/full_test_run_7a4e29e.txt`). On a Windows x64 CI runner it takes about 10 minutes. Times on the i9 must be measured there.

## 4. Statistical validation on identical archives

Generate once, verify, then analyse with any worker count. **Parallelism must not change outcomes.** The benchmark below checks this.

```powershell
.\.venv\Scripts\python.exe scripts\m2_2\detection_statistics_v3.py generate routine --archive D:\dsp-lab-archives\routine
.\.venv\Scripts\python.exe scripts\m2_2\detection_statistics_v3.py verify --archive D:\dsp-lab-archives\routine
.\.venv\Scripts\python.exe scripts\m2_2\detection_statistics_v3.py analyse routine --archive D:\dsp-lab-archives\routine `
    --workers 16 --out D:\dsp-lab-results\statistics-routine.json
```

**Spent and frozen roots.** The cycle-3 calibration and held-out roots are spent. Re-running them gives **reproductions**, which are useful as cross-machine evidence. They are **not** fresh independent evidence and must never be presented as such (directive 15 §6).

A new held-out phase needs a new pre-registered root and a freeze. That is part of an authorised milestone, not something to run ad hoc.

## 5. Scaling benchmark (measure; do not assume)

```powershell
.\.venv\Scripts\python.exe scripts\review\benchmark_scaling.py --archive D:\dsp-lab-archives\routine `
    --out results\benchmarks\owner-i9.json
# default worker counts: 1 2 4 6 8 (review document 16); more can be listed explicitly, e.g. --workers 1 2 4 6 8 12 16
```

The benchmark runs each worker count in a fresh interpreter with the library threads pinned. Workers start with the `spawn` method, the Windows process model. The child is a separate file (`scripts/review/benchmark_child.py`) so that spawned workers can import it. Worker counts above the logical CPU count are refused unless `--allow-oversubscription` is given, and such runs are labelled.

It records:
- wall time;
- captures per second;
- speed-up relative to the first worker count;
- a digest of every outcome;
- peak resident memory of the parent and of the largest worker, and an upper estimate of the total (`estimated_peak_total_bytes`);
- the archive size on disk.

It exits 1 if the outcomes differ between worker counts.

Revision 2 (checkpoint 17) adds the following:
- **Guard.** The benchmark runs under the Music Production Mode guard. It is refused, or stopped with nothing written,
  with exit 75.
- **Worker cap on macOS.** Worker counts are capped at the performance-core count.
- **Memory control.** Worker counts whose projected or measured peak exceeds half of physical memory are recorded as
  skipped. `DSPLAB_MEMORY_BUDGET_GIB` can only lower that limit.
- **Equivalence check.** `worker_counts_compared` records how many worker counts were run. Identical outcomes are
  claimed only when at least two counts ran. The result is valid for that machine only. To return it, commit `results/benchmarks/owner-i9.json`, or send it.

**Reference run in the development container, review document 16 checkpoint** (2 CPUs, `spawn`, routine archive of 387 captures, 38.9 MB on disk, manifest `b85f18c5…`; source `0cdc61c` with the benchmark scripts as committed next; `results/benchmarks/development-container-2cpu-doc16.json`).

| Workers | Time | Throughput | Speed-up | Peak memory: parent / largest worker / estimated total |
|---|---|---|---|---|
| 1 | 53.6 s | 7.22 captures/s | 1.00 | 369 MiB (in-process) |
| 2 | 29.9 s | 12.96 captures/s | 1.79 | 112 / 367 / ≤ 847 MiB |

Outcomes were identical at both worker counts (digest `4685d79a78e8…`). 4, 6 and 8 workers were refused here (2 logical CPUs). The machine was otherwise idle (load average about 1). The memory figures suggest about 0.4 GB per worker, so 8 workers would need about 3 GB. That is an **estimate to be confirmed on the i9**, not a measurement of it.

**Earlier reference run (round 1, `python -c` child with fork; indicative, shared machine).**

| Workers | Time | Throughput |
|---|---|---|
| 1 | 54.0 s | 7.2 captures/s |
| 2 | 31.4 s | 12.3 captures/s |

Outcomes were identical at both worker counts. The timings are indicative only, because research agents were active on the same machine (`results/benchmarks/development-container-2cpu.json`). They say nothing about the i9.

## 6. Reference-archive storage (tier 3)

If the owner adopts the recommendation in `EVIDENCE_RETENTION_POLICY.md`, the workstation keeps the secondary copy of each frozen phase archive. Before relying on a copy, verify it:

```powershell
.\.venv\Scripts\python.exe scripts\m2_2\detection_statistics_v3.py verify --archive <archive dir>
```

The tier-1 digests in `results/m2.2/cycle3/archive/*-captures.json` identify each capture. A copy whose manifest or shard hashes differ is not the archived evidence.

## 7. Security boundaries

- Run DSP-Lab under a normal user account. It needs no administrator rights after Python and Git are installed.
- Do not store GitHub tokens with write access on the machine for this purpose. Pushing evidence remains a deliberate manual step.
- Product repositories are not needed and are not cloned for DSP-Lab work.
- No self-hosted runner, persistent or temporary, is connected to this repository (checkpoint 17 §7). Local results
  are supporting evidence. Binding CI evidence comes from GitHub-hosted runs (`CI_BUDGET.md`).

## 8. MacBook Pro (Apple M2 Max, 96 GB)

The MacBook is a music-production machine first. DSP-Lab work on it is optional, runs at low priority, and stops
whenever production mode is active.

### 8.1 Readiness checklist (to be confirmed on the Mac)

| Item | Required value or check |
|---|---|
| Python | CPython **3.13.17** universal2 installer from python.org (`.python-version`). `python3.13 -c "import platform; print(platform.machine())"` prints `arm64`. Homebrew or another patch release runs, but its results are non-reference (LAB-M1-009) |
| Install | `PYTHON=$(command -v python3.13) scripts/bootstrap.sh`: hashed locks, binary wheels only. The CI platform `macos-arm64` uses the same wheels |
| Checkout | `development/m2-advanced`; `git status --porcelain` empty. Never `main` |
| Configurations | `.venv/bin/python -m dsp_lab config verify`: every line OK, including 4.0.0 `1ea98024…` (default), 7.0.0 `c0db2209…` and 8.0.0 `de1e0b06…` (candidates) |
| Guard | `.venv/bin/python scripts/local/production_guard.py status` exits 0 only when production mode is off. It prints the worker cap (performance cores, `hw.perflevel0.physicalcpu`; 8 on an M2 Max with a 12-core CPU, to be confirmed) and the memory budget (half of 96 GB = 48 GB) |
| Threads | One BLAS thread per process (§2). On macOS also `VECLIB_MAXIMUM_THREADS=1`; `benchmark_scaling.py` sets it |
| Priority | Workloads run under `taskpolicy -c utility` (QoS clamp), and the workload process sets its own niceness to 10 before it starts (an external `nice` in the taskpolicy chain left niceness at 0 on the macOS CI runner). Recorded in the benchmark output (`guard.low_priority`) |
| Storage | Archives outside the repository and off the audio-project volume, e.g. `~/dsp-lab-archives/<phase>` on the internal disk |
| Runner | None (§7) |

### 8.2 Music Production Mode guard (mandatory; revision 2, checkpoint 18 §8)

**The owner's persistent mode is the primary protection.** Detecting a running music application is a supplementary
safeguard, not a substitute for it.

| Use | Command (from the checkout; `G=".venv/bin/python scripts/local/production_guard.py"`) |
|---|---|
| Turn production mode on: persistent, survives restarts | `$G enter --reason "session"` |
| Turn it off: computing stays OFF | `$G leave` |
| Give permission to resume local computing | `$G permit --note "…"` (refused while production mode is active) |
| Check | `$G status`: exit 0 clear and permitted, 75 production mode, 77 no permission |
| Run a heavy workload | `$G run -- .venv/bin/python -m pytest -q` (likewise for `scripts/run_m1_checks.sh` or a `detection_statistics_v3.py analyse` command) |
| See preserved requests | `$G queue` |
| Run a preserved request again | `$G requeue ID` (needs permission) |
| Remove a preserved request | `$G drop ID` |

**Production mode is active** when any of the following holds:
- the flag file `~/.config/twisted-genetics/music-production-mode` exists (`enter` creates it; it persists across
  restarts until `leave`). `DSPLAB_PRODUCTION_MODE_FLAG` names an *additional* flag path, never a replacement;
- `DSPLAB_MUSIC_PRODUCTION_MODE` or `MUSIC_PRODUCTION_MODE` is 1/true/yes/on;
- a music application is running (supplementary): Ableton Live, Logic Pro, MainStage, GarageBand, Bitwig, REAPER,
  Cubase, Nuendo, Studio One, Pro Tools, FL Studio, Reason, Renoise, MPC, Maschine, Serato, Traktor or Audio Hijack,
  plus any names you add in `~/.config/twisted-genetics/production-apps.txt`;
- the process list cannot be read (fail-safe).

**Manual permission:** local computing never resumes by itself. A workload is refused (exit 77) and its request
kept:
- on a machine with no permission recorded;
- after every `enter`;
- after every `leave`;
- after every stop.

Only a new `permit`, which is refused while production mode is active, allows work again.

**Safe stopping:**
- **Check interval:** while a workload runs, the guard checks every 5 seconds.
- **Stop sequence:** on activation it asks the workload's whole process group to stop (SIGTERM; on Windows
  CTRL_BREAK), waits up to 10 s, then forces it (SIGKILL; `taskkill /T /F`).
- **After a stop:**
  - nothing from the run is kept;
  - the stop is logged in `~/.config/twisted-genetics/dsp-lab/events.jsonl`;
  - the permission is revoked;
  - **the request is preserved** in the queue with its command, directory and commit. It is never re-run
    automatically.

**What the guard never touches:**
- Ableton, Core Audio and interface drivers: the guard only reads the process list and its own state.
- Plug-in, driver and application locations: a command that names a path inside one is refused before it runs
  (exit 73). This covers `/Library/Audio`, `~/Library/Audio`, the Avid and Ableton support folders, `/Applications`
  and `/System` on macOS, and the VST, VST3, Steinberg and Ableton folders and `Windows` on Windows.
- Background processes: there is no daemon, service, launch agent or runner. The guard exists only while it wraps a
  workload, and its watchdog thread ends with it.
- **No bypass:** there is no disabling option, and a variable set to 0 does not clear the flag or a running
  application.

**Tests:**
- LAB-MPM-001..007 cover detection, the fail-safe, refusal and stopping with children, priority and resources.
- LAB-MPM-008..013 cover the persistence and permission lifecycle, the stop that revokes permission and requeues,
  refusal without permission, protected locations, and no leftover threads.
- All of these run on every CI platform, with a temporary home directory.

**On the Mac, confirm once:**
1. `enter`, then restart, then `status` shows 75;
2. `leave`, then `status` shows 77;
3. `permit`, then `status` shows 0;
4. with Live open, `status` shows 75;
5. a `run -- sleep 600` stops within 15 s of `enter`, and `queue` shows it as interrupted.

### 8.3 Scaling and memory on the Mac

```bash
.venv/bin/python scripts/review/benchmark_scaling.py --archive ~/dsp-lab-archives/routine \
    --workers 1 2 4 6 8 --out results/benchmarks/owner-m2max.json
```

- **Outcomes:** they must be identical across worker counts and across machines. Compare `outcome_digest` with the i9
  and CI records.
- **Timings:** valid for the Mac only.
- **Memory:** the 2-CPU container measured about 0.4 GB per worker, so 8 workers need about 3–4 GB. That is far below
  the 48 GB budget. The figure is an estimate until it is measured on the Mac.

## 9. Compatibility with the Local/Cloud/Hybrid build infrastructure

The owner's shared build infrastructure is not defined in DSP-Lab or in any repository available to this work. Its
interface is therefore an **open item for the owner**. DSP-Lab offers the following:

- **Entry points.** Local runs use the same entry points as CI: `scripts/bootstrap.sh` / `bootstrap.ps1`,
  `scripts/run_m1_checks.sh` / `.ps1`, and `python -m dsp_lab …`.
- **Exit codes.** 0 / 1 / 2 as in CI. 75 means refused or stopped because of production mode; a scheduler should
  retry later, not report failure.
- **Production mode (integration interface, checkpoint 18 §8).** No Twisted Genetics build-management repository
  exists among the owner's repositories (checked 2026-12-02), so DSP-Lab offers the interface for it to adopt:
  - **Turn production mode on or off:** the shared infrastructure creates or removes the flag file
    `~/.config/twisted-genetics/music-production-mode`, or calls `production_guard.py enter` / `leave`.
  - **Allow work again:** it calls `permit` only on the owner's instruction.
  - **Read the state:** `status` gives a JSON summary with exit codes 0, 75 and 77.
  - **Requests:** `queue` returns them as JSON; `requeue ID` and `drop ID` act on one.
  - **Exit codes:** 73 means a protected path, 75 retry after production mode ends, 77 waiting for the owner's
    permission. None of them is a test failure.
  - **To confirm with the owner:** how the infrastructure actually drives this.
- **Results.** Results record their commit, a clean-tree flag, the configuration hash and the Python, NumPy and SciPy
  versions. A cloud, local or hybrid run of the same commit can then be compared by outcome digest, never by timing.
- **Scope.** No DSP-Lab component connects to the repository on its own. Any automation that pushes results is the
  owner's, and pushing remains a deliberate step.

