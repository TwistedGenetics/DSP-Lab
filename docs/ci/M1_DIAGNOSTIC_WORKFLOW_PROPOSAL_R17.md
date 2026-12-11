# Platform-diagnostic workflow: proposal and diff for review (round 17 direction s11, R4-CI)

**Not active.** The workflow exists only as `docs/ci/proposed/m1-diagnostic.yml`; the activation diff is
`docs/ci/proposed/m1-diagnostic.patch` (it adds `.github/workflows/m1-diagnostic.yml` and changes nothing else;
`git apply --check` passes). Activation needs the reviewer's review of this diff, then one commit that applies it.
`m1-core` (`.github/workflows/m1-ci.yml`) is not changed.

## 1. Why a separate file instead of inputs on m1-core

A manual run of m1-core is a **binding** run today (three platforms, comparison, evidence on request). Adding
diagnostic inputs there would make one trigger mean two things and risk a diagnostic satisfying a binding
requirement. A separate, manual-only workflow keeps every existing behaviour unchanged and cannot feed the comparison
or evidence jobs, which live only in m1-core. It is one small job, not a full CI workflow.

## 2. Requirements and how the proposal meets them

| Requirement (s11) | Proposal | Checked by |
|---|---|---|
| Manual platform selection; one platform | `workflow_dispatch` only; `platform` is a choice of the three; one job | CI-DIAG-R17-02 |
| Targeted regression selection | `tests`: up to 20 pytest node IDs under `tests/` | CI-DIAG-R17-01 |
| Clear diagnostic-only status | job name "diagnostic only (not binding)"; step summary headed "DIAGNOSTIC ONLY: not binding, not evidence, not cross-platform acceptance"; artifact named `diagnostic-…`, kept 7 days | CI-DIAG-R17-02 (name, single job) |
| No automatic evidence promotion | `contents: read`; no evidence or comparison job; nothing written to the repository | CI-DIAG-R17-02 |
| Never replaces binding validation | binding evidence comes only from m1-core binding runs (unchanged); this note and the summary say so | governance (CI_BUDGET) |
| No arbitrary shell execution through inputs | inputs reach the job only as environment variables; `scripts/review/diagnostic_inputs.py` validates them (fixed platforms; node IDs matched by a strict pattern, must exist under `tests/`, no option, no `..`, ASCII, at most 20) and writes them to a file; pytest is started from Python with the file's tokens as its argument list, so no input is ever expanded by a shell | CI-DIAG-R17-01 (13 hostile values refused); CI-DIAG-R17-02 (no `${{ inputs. }}` in any `run:`) |
| Existing behaviour preserved | m1-core untouched; actions pinned to the same SHAs as m1-core | CI-DIAG-R17-02 |

## 3. Cost (estimated gross, CI_BUDGET list rates; not billing)

Bootstrap plus a short selection: about 5 minutes. Linux ≈ $0.03, Windows ≈ $0.05, macOS ≈ $0.31 per run. A
diagnostic run never replaces the D6 binding run.

## 4. First intended uses (after activation)

The Windows-only CPU-ceiling checks CRL-T1..T8 (`M2_5_CPU_RESOURCE_CEILING_R17.md`) once implemented, and isolated
platform failures, investigated rather than repeated in a full run (R4-BIND).
