# Optional local compute environment (owner's Windows i9, 64 GB)

This guide implements owner directive 15, §10. It is **optional**.
- **What the machine would do:** extended statistical validation, parallel numerical workloads, large fixture generation, mutation testing, benchmarking and reference-archive storage.
- **What it does not replace:** GitHub-hosted runners stay the routine cross-platform validation (`m1-core`, `m2-statistics`).
- **No assumptions:** nothing here assumes the machine is configured.
- **No runner:** nothing here installs a self-hosted runner. A persistent runner connected to the repository needs a reviewed security architecture and explicit owner authorisation.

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
    --workers 1 2 4 8 12 16 24 --out results\benchmarks\owner-i9.json
```

The benchmark runs each worker count in a fresh interpreter with the library threads pinned. It records:
- wall time;
- captures per second;
- speed-up relative to the first worker count;
- a digest of every outcome.

It exits 1 if the outcomes differ between worker counts. The result is valid for that machine only. To return it, commit `results/benchmarks/owner-i9.json`, or send it.

**Reference run in the development container (2 CPUs, routine archive of 387 captures).**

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
