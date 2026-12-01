# Runtime policy: secondary-path analysis (provisional)

Review document 13 §8. The owner adopted these budgets as provisional targets. They apply to `impulse.secondary-paths` under configuration 7.0.0, method revision 3.

## Budgets

| Budget | Target | Measured | Evidence |
|---|---|---|---|
| Per capture, median | ≤ 1 s | 0.022 s | held-out phase, 7174 captures, `results/m2.2/cycle3/heldout.json` (`runtime`) |
| Per capture, p99 | ≤ 10 s | 0.87 s | same |
| Per capture, safeguard | 60 s | max 49.9 s (a mutated-detector row, `mutation-07148`); slowest unmutated capture 6.3 s (`fp-02336`) | same |
| Worst designed stress case | — (21.3 s accepted, review document 13 §8) | 21.3 s median, 22.1 s max (sweep 10 kHz, high-Q peaking, Q 30) | `results/m2.2/cycle3/performance.json` (`worst_case_rev3`) |
| Batch, about 7000 captures, two cores | ≤ 30 min | 493 s on 2 workers (development machine); CI, one archive on three platforms: Linux x64 1356 s, macOS ARM64 559 s, Windows x64 1057 s | `heldout.json`; CI run 46722330710 (`results/m2.2/cycle3/ci/`) |

The batch figures include capture verification and summary statistics.

## Measurement conditions

| Item | Development machine (`performance.json`, held-out phase) | CI (run 46722330710) |
|---|---|---|
| Hardware | Intel Xeon @ 2.30 GHz, 2 cores, 7 GB RAM | GitHub-hosted standard runners (`ubuntu-24.04` x86_64, `macos-latest` ARM64, `windows-2022` AMD64) |
| Interpreter | CPython 3.13.18 | CPython 3.13.17 (pinned) |
| Libraries | NumPy 2.5.3, SciPy 1.18.1 | pinned lock files (`requirements/runtime.lock.txt`, `requirements/dev.lock.txt`) |
| Workers | 2 processes | 2 processes per platform |
| Capture lengths | direct: 4096 samples (DFT 8192); sweep: 8192 + 2048 padding (DFT 65536) | same archive |
| Bins | 4097 (direct) and 32769 (sweep) one-sided bins | same |
| Memory (peak heap) | typical sweep 21–32 MiB; dense 30 echoes 371 MiB; high-Q Q 30 245 MiB | not recorded |

Per-case timings and peak heap are in the `rows` of `results/m2.2/cycle3/performance.json`. Those timings were measured with the machine otherwise idle. An earlier panel at `b5a3a39` ran next to another process and is indicative only.

## Guard

The guard sits at the orchestration layer, in `src/dsp_lab/runner/runtime_guard.py`; it is not part of the analyser.

- **How it runs.** One measurement runs in a child process with a wall-clock budget. The default budget is the 60 s safeguard.
- **Outcome.** The child process's complete result is returned. Otherwise the run is reported as `timeout` or `error`, with no result. The child computes the same outcome as a direct run. Its arrays agree to rounding, not necessarily bit for bit, because NumPy SIMD reductions can round differently for differently aligned arrays (macOS ARM64, CI run 46755003723; LIM-98).
- **No silent fallback.** The analyser never reads the clock, so no wall-clock-dependent result can arise. There is no partial or fallback result.

Tests in `tests/integration/test_runtime_guard.py`:
- **LAB-RT-001:** a run over budget gives a visible timeout and no result.
- **LAB-RT-002:** for budgets of 60 s and 600 s, the guarded result has the same classes, trust and arrivals as the direct result. Arrays and estimates agree within 10⁻⁹ (relative).
- **LAB-RT-003:** errors are reported, not swallowed.
- **LAB-RT-004:** the budgets are as listed above.

The guard has also been checked under the `spawn` start method, which Windows and macOS use.

The analyser's own pursuit bounds (LIM-90) are separate from the guard. When a limit is reached, the analysis is reported as untrusted with `limit_kind`. The measurement gate then makes it invalid (`PURSUIT_LIMIT`).

## Status

These budgets are provisional. The worst designed stress case, the high-Q resonator at 21.3 s, is inside the safeguard.

If a capture exceeds the safeguard in production use, it is reported, not retried with different settings. Promoting the targets to acceptance criteria needs owner approval.
