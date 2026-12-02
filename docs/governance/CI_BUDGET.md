# GitHub Actions budget (checkpoint 17, section 7; updated for checkpoint 18, section 9)

## 0. Checkpoint 18 update

- **Budget enforcement.** The owner has configured a **$60 additional monthly Actions budget** with spending
  protection and email notifications. GitHub therefore enforces the cap; this document only tracks usage.
- **Estimated gross usage vs actual charges.** Every figure below and in `results/ci/ci_usage_*.json` is
  **estimated gross usage**: job minutes, rounded up per job, times the published rates, before the plan's included
  allowance. It is **not** the charge. The actual charges are in the owner's GitHub billing record, which the
  development session cannot read. `ci_usage.py` labels its output that way (`definitions`).
- **Visibility.** It was verified without being changed: `gh api repos/TwistedGenetics/DSP-Lab` reports
  `visibility: private` (2026-12-02). Checkpoint 18 notes that the owner's earlier direction was to keep the
  repository **public**. That is a discrepancy for the owner to resolve. Standard GitHub-hosted runners are free for
  public repositories, so the visibility decides whether these minutes are billed at all. Nothing here changes
  repository settings.
- **Coverage.** Tiered CI continues (§3). Every acceptance and checkpoint submission still has a full binding
  three-platform run.

The repository is **private** (`gh api repos/TwistedGenetics/DSP-Lab` gives `visibility: private`), so GitHub-hosted
minutes are billed. The owner allows **$60 per month on top of the plan's included allowance**.

## 1. Rates

Source: docs.github.com, "Actions runner pricing" and "GitHub Actions billing", read 2026-12-02. These rates have
applied since 2026-01-01.

| Runner used here | Per minute |
|---|---|
| Linux 2-core x64 (`ubuntu-24.04`) | $0.006 |
| Windows 2-core x64 (`windows-2022`) | $0.010 |
| macOS 3/4-core (`macos-latest`, arm64) | $0.062 |

- **Rounding:** each job is rounded up to a whole minute.
- **Included compute:** expressed in dollars per month. GitHub Free includes $12 and GitHub Pro $18. The owner's plan is
  not visible from the development session.
- **Not counted:** storage (artifacts, cache).

## 2. Measured usage (estimate)

- **Method:** `scripts/review/ci_usage.py` gives each job's duration from the REST jobs API, rounded and multiplied by
  the rate. Neither the account billing endpoints nor the run-timing endpoint is usable from the session. The result is
  therefore an **estimate**, not the billing record.
- **Record:** `results/ci/ci_usage_2026-12-02.json`, covering every run GitHub lists, from 2026-11-30 13:40 to
  2026-12-02 01:24 UTC.

| Month | Runs with billed jobs | Estimated gross | Estimated under the routine tier (§3) |
|---|---|---|---|
| 2026-11 (30 Nov only) | 25 | $6.41 | $3.50 |
| 2026-12 (1–2 Dec) | 32 | **$19.23** | $9.24 |

**m1-core:** 50 runs, 21 of them binding.
- A binding run costs $0.49 on average and $0.90 at most.
- A routine run cost the same ($0.49), because it ran all three platforms. Linux alone costs $0.04.
- macOS is about 10 times the Linux rate and drives the cost.

**m2-statistics:** a full routine-profile run on three platforms cost about $1.03 (run 46722330710).

**December to date:** about $19.23 gross. That is more than either plan's included allowance, so additional spend has
probably begun. The owner can confirm on the billing page.

## 3. Consolidation (in effect from the commit that adds this document)

The `m1-core` workflow is changed as follows. LAB-CIB-001..003 pin the policy by evaluating the workflow's own
expressions, and a mutation of each part fails them.

- **Routine push** to a development branch:
  - runs the **Linux x64** job only;
  - a newer routine push to the same branch **cancels** the older run;
  - no cross-platform comparison runs.
- **Binding run:**
  - triggered by `[evidence]` or `[full-ci]` in the head commit message, a manual run, a pull request, or a push to
    `main`;
  - runs the **full three-platform matrix**, the cross-platform comparison (LAB-M1-013) and, for `[evidence]` or a
    manual run with `commit_evidence`, the evidence commit;
  - never cancelled or replaced: each binding run has its own concurrency group.

**Acceptance coverage is unchanged.** Every baseline, acceptance submission and checkpoint report cites binding runs
only, and a binding run is exactly the former full run. A routine push no longer gets early macOS or Windows feedback.
Platform-specific problems therefore show up at the next binding run, which must precede any submission.

**Unchanged:**
- `m2-statistics` runs only when its marker is present or manually; otherwise its jobs are skipped at no cost.
- `hashed-locks` runs only when lock inputs change.
- Pushes that touch only evidence, results or documentation still trigger nothing (`paths-ignore`).

## 4. Operating rules (development session)

1. **Batch commits.** Push only when a CI result is needed. Documentation, results and evidence pushes cost nothing.
2. **Before a binding run,** complete the full local regression on the committed head (checkpoint 17 §8). Do not use a
   binding run to discover failures.
   - Also run `scripts/review/crlf_suite.sh` (checkpoint 18). It runs the suite on a checkout with CRLF line endings,
     which reproduces a Windows checkout's bytes on Linux.
   - Tests that hashed raw checkout bytes failed two binding runs on Windows only (46874452029, 46895070009).
   - The macOS-only defect class (process priority) has no local reproduction; it is confirmed only by a binding run.
3. **Use `[full-ci]`** only when a platform-specific change needs early macOS or Windows evidence. **Use `[evidence]`**
   for the binding run of a submission.
4. **Run `scripts/review/ci_usage.py`** at each checkpoint and report the month's estimate in the checkpoint report.
5. **Planning figure:** $72–78 per month in total ($60 plus the plan's $12–18), which is about 100 binding runs
   (≈ $0.50 each) and a few full statistics runs. At more than half the budget before mid-month, stop discretionary
   `[full-ci]` runs and tell the owner.

## 5. Not done (owner settings)

- No budget or spending limit was changed. A spending limit on Actions is the owner's setting. Setting the limit for
  the additional amount to $60 enforces the cap at GitHub's side: jobs stop when it is reached.
- No self-hosted runner. Local machines run validation manually (see `LOCAL_COMPUTE_ENVIRONMENT.md`). Their results are
  supporting evidence, not binding CI.

## 5a. Checkpoint 17 binding runs (update, 13:00 UTC)

- **Runs:** three binding runs, about $2.57 in total (estimate).
  - 46874452029: $0.74, failed on Windows and macOS.
  - 46878161358: $0.96, failed on macOS.
  - 46881590286: $0.87, passed on all three platforms.
- **Cause of the two failures:** platform-specific defects (Windows CRLF, macOS priority) that no Linux run could
  expose.
- **Estimated gross spend:**
  - December to date: $21.79 (`results/ci/ci_usage_2026-12-02_1300.json`);
  - under the routine tier: $11.81.

## 5b. Checkpoint 18 binding runs (update, 14:40 UTC)

- **Runs:** two binding runs, about $1.84 estimated gross.
  - 46895070009: $0.89, failed on Windows in one merged research test (CRLF hashing).
  - 46900908593: $0.95, passed on all three platforms.
- **Estimated gross, December to date:** $23.63 (`results/ci/ci_usage_2026-12-02_1440.json`). This is not the actual
  charge (§0).
- **Pre-check added:** `scripts/review/crlf_suite.sh` (rule 2) removes the Windows line-ending class from future
  binding attempts.

## 6. Limitations

- These figures are estimates: queue time is excluded and job rounding is modelled.
- The included allowance is not subtracted.
- Cancellation savings are not modelled.
- The run history GitHub lists starts on 2026-11-30.
