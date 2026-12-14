# Diagnostic workflow: implementer's review at V1.0 (V1.0 direction s9)

**Still inactive.** `docs/ci/proposed/m1-diagnostic.yml` and its activation patch are unchanged; activation stays one
commit after the reviewer approves the diff. No workflow was added, changed or run. `m1-core` and `locks` are
unchanged.

| V1.0 s9 requirement | Proposal | Finding |
|---|---|---|
| Manual invocation only | `workflow_dispatch` only | meets |
| Explicit platform selection | `platform`: choice of linux-x64 / macos-arm64 / windows-x64; one job | meets |
| Safely validated test selection | `scripts/review/diagnostic_inputs.py`: node IDs under `tests/` only, strict pattern, existing files, no options, no `..`, ASCII, ≤ 20 | meets (CI-DIAG-R17-01) |
| No untrusted shell interpolation | inputs reach the job only as environment variables; no `${{ inputs.* }}` in any `run:`; pytest started from Python with the validated file's tokens | meets (CI-DIAG-R17-02). **F-V1-3 (fixed, not in the workflow file):** the free-text `reason` was not validated; it is printed with `printf '%s'` (no shell risk) inside a Markdown code fence, so a reason containing three backticks could close the fence and add Markdown to the summary. `validate_reason` now limits it to 1–200 printable ASCII characters without backticks; a hostile reason refuses the run before anything installs (CI-DIAG-V1-03) |
| Minimal permissions | `permissions: contents: read`; checkout with `persist-credentials: false`; no secrets | meets |
| Appropriate timeout | 20 minutes (bootstrap about 5; CRL-T1..T6 about 2) | meets |
| No production deployment | none | meets |
| No automatic acceptance promotion | no evidence job, no comparison job, no commit; artifact `diagnostic-…` kept 7 days | meets |
| No substitution for binding validation | summary headed "DIAGNOSTIC ONLY: not binding, not evidence, not cross-platform acceptance"; binding evidence only from m1-core binding runs | meets |
| No redundant workflow | one small manual job; m1-core binding runs keep their meaning | meets |

Requested of the reviewer: approval of the activation diff as it stands (with F-V1-3's validator change). First use
after activation: CRL-T1..T6 and the Windows paths of LAB-MPM and SCL on `windows-x64` (about $0.05 estimated gross,
CI_BUDGET list rates; not billing).
