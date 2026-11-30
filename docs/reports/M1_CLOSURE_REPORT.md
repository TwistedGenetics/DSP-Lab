# M1 closure report: DSP-Lab core

| | |
|---|---|
| Milestone | M1, core measurement laboratory |
| Independent engineering acceptance | ChatGPT, formal M1 acceptance of **`fc6cf25e823c71c442b27934051f2e9a8fc2b979`**, 2026-11-30 (`docs/governance/ENGINEERING_APPROVALS.md`, approval 3) |
| Product-owner decisions | OWNER-001 to OWNER-014, 2026-11-30 (`docs/governance/OWNER_DECISIONS.md`) |
| **Final closure source commit** | **`422c3e0`** (`422c3e0…`, full SHA in `git log`): LAB-M1-013, decision records, version 0.2.0 |
| Final CI run | [46477318863](https://github.com/TwistedGenetics/DSP-Lab/actions/runs/46477318863): **success** on macOS arm64, Windows x64 and Linux x64, plus the new `cross-platform comparison` job. Evidence in `ci-evidence/run-46477318863-422c3e0…/` (commit `5d33391`) |
| Checkpoint tag | `v0.2.0-m1` (annotated), on the commit that adds this report |
| Package version | `0.2.0` |
| Measurement configuration | `dsp-lab-m1` **1.0.0**, SHA-256 `f4b840f30eb935d1580dc7d1bd90724cff2f31b4ef96ea1a24c4227b9d0d32b5`, approved by the owner as the provisional M1 reference configuration (OWNER-004) |
| Merge | Pull request `development/m1-core` → `main`, merge commit (history preserved), after green checks. See §7. |

## 1. Changes since the accepted commit `fc6cf25`

| Commit | Content |
|---|---|
| `4efbb36` | Final acceptance report and evidence (docs and results only; reviewed with `fc6cf25`) |
| `422c3e0` | LAB-M1-013 comparator safeguards; analyzer method registry in reports; owner-decision and approval records; OWNER-004 approval record; final proprietary LICENSE; `.github/dependabot.yml`; CI job `cross-platform comparison`; version 0.2.0 |
| `5d33391` | CI evidence of run 46477318863 (bot) |
| (this commit) | This closure report |

Measurement behaviour is unchanged. On every platform, CI re-ran the pre-configuration code (`614ab90`) and found all 264 of its checks identical in tolerance, expected value and verdict, with every measured value bitwise identical (largest difference 0.0). The 296 checks of `fc6cf25` give the same verdicts at `422c3e0`. Report content changed only by adding `environment.analyzer_methods`, the approved configuration status text, and tool version `0.2.0`.

## 2. LAB-M1-013: implementation and validation

**Finding:** incompatible measurement configurations could trigger a fallback to default platform tolerances in `scripts/review/compare_platforms.py`.

**Implementation (`422c3e0`).** The comparator first establishes compatibility and refuses with **exit code 2** (incompatible), naming the problem code. It never substitutes fallback tolerances.

| Rejected | Code |
|---|---|
| Missing directory or mandatory file (`validate-lab.json`, `pytest-junit.xml`, `environment.json`, `exit-codes.txt`, `pip-freeze.txt`); unreadable JUnit/environment | `MISSING_EVIDENCE` |
| Unparsable JSON, NaN literals, invalid against its own schema version, no results, summary/count mismatch, duplicate test IDs | `INVALID_REPORT` |
| `environment.json`, `ci-run.json` SHA or `pip-freeze` versions disagreeing with the report | `INCONSISTENT_EVIDENCE` |
| Fewer than two directories | `TOO_FEW_PLATFORMS` |
| Mixed schema versions | `SCHEMA_MISMATCH` |
| Schema-1 reports without `--allow-legacy-v1 --legacy-config VERSION` | `LEGACY_NOT_ALLOWED` |
| Duplicate platform identifier | `DUPLICATE_PLATFORM` |
| Different source commits in `same-revision` mode (`--mode version-regression` must be chosen explicitly); missing commit | `COMMIT_MISMATCH` |
| Report from a modified working tree | `WORKING_TREE_MODIFIED` |
| Different configuration hash, version or id | `CONFIG_HASH_MISMATCH` |
| Same hash but different overrides, settings or source | `CONFIG_INCOMPATIBLE` |
| Different analyzer method registry or revisions; registry present in some reports only; embedded method revisions differ | `METHOD_REVISION_MISMATCH` |
| Check missing on a platform (in `version-regression` mode: a reference check missing in newer evidence) | `MISSING_CHECKS` |
| Unit differs | `UNIT_MISMATCH` |
| Tolerance kind, unit, profile, category or setting differs, or bound differs beyond 1e-9 relative | `TOLERANCE_MISMATCH` |
| Measured or expected value status differs | `VALUE_STATUS_MISMATCH` |
| Expected values differ beyond the configured platform tolerance (non-numeric: must be equal) | `EXPECTED_MISMATCH` |

Compatible evidence that disagrees exits **1**: a verdict mismatch, a spread above `platform_numerical.max_spread_fraction_of_tolerance`, or a differing value without a numeric tolerance. Only agreement exits **0**. Platform settings come only from the reports' recorded configuration. For schema-1 evidence they come from an explicitly named built-in configuration, and the output states that configuration identity could not be verified. Reports written before the analyzer registry are compared on tool version and embedded method fields, with a note.

**Disclosure:** the tolerance-bound equality rule was first set to 1e-12 relative. It rejected the accepted M1 evidence, where macOS LAB-THD-007 bounds differ by 1.6e-12 relative because `1 - inside/total` cancels in the leakage reference. The rule was raised to 1e-9 after that observation. The reasoning is recorded in the script and in `docs/MEASUREMENT_CONFIGURATION.md`.

**Validation:**

| Evidence | Result |
|---|---|
| `tests/integration/test_compare_platforms.py` | **47 tests**, all passing on three platforms. Positive: accepted evidence, `version-regression` mode, legacy with explicit configuration, CLI outputs. Negative: 23 single-defect fixtures, duplicate platform, single platform, mixed schemas, missing directory, registry mismatch and partial presence, `version-regression` reference checks and configuration. FAIL (exit 1): verdict disagreement, spread above limit. Mutation: 11 guards disabled one at a time, each letting its defect through, plus a test showing that disabling the configuration guard would reach a numerical comparison. |
| Accepted M1 evidence (run 46461359176) | compatible, 296 checks, exit 0 |
| Legacy evidence of `614ab90` (run 46443199131) | exit 2 `LEGACY_NOT_ALLOWED` without flags; exit 0 with `--allow-legacy-v1 --legacy-config 1.0.0` |
| CI job `cross-platform comparison`, run 46477318863 | **compatible, agreement within platform tolerance**: 296 checks, 230 bitwise identical, 0 verdict mismatches, largest spread 0.0111 of tolerance (limit 0.1). Output in `ci-evidence/run-46477318863-…/comparison/` |

## 3. Final CI results (run 46477318863, commit `422c3e0`)

| Platform | Python | Fresh hashed install | pytest | validate-lab | Config verify | Lock check | Licence inventory | Equivalence with `614ab90` |
|---|---|---|---|---|---|---|---|---|
| macOS arm64 (macos26 20261123.0526.1) | 3.13.17 | yes | **500 passed** | **65/65 PASS** | OK | consistent | OK | 264/264 identical |
| Windows x64 (win22 20261123.376.1) | 3.13.17 | yes | **500 passed** | **65/65 PASS** | OK | consistent | OK | 264/264 identical |
| Linux x64 (ubuntu24 20261122.23.1) | 3.13.17 | yes | **500 passed** | **65/65 PASS** | OK | consistent | OK | 264/264 identical |
| Cross-platform comparison | 3.13.17 | yes | – | compatible, within tolerance | – | – | – | – |

Test inventory: 500 = 451 accepted at `fc6cf25` (all IDs unchanged) + 47 comparator + 2 approval-record tests. Lab cases: 65 (296 checks). Analyzer mutations: 26.

## 4. Measurement configuration

- Version 1.0.0, SHA-256 `f4b840f3…d32b5`; the file and its `index.json` entry are unchanged since `99db6a2`.
- The owner approval (OWNER-004) is recorded separately in `src/dsp_lab/configs/approvals.json`. Every report now shows the status "approved by the product owner as the provisional M1 reference configuration (OWNER-004, 2026-11-30)…".
- A test fails if an approval record names a different hash, or if the file or index entry changes.

## 5. Dependency lock (reference environment)

CPython **3.13.17**. Hashed locks `requirements/runtime.lock.txt` and `requirements/dev.lock.txt`; all three platforms verified by `--require-hashes` installs in run 46477318863.

| Package | Version | Role |
|---|---|---|
| numpy | 2.5.3 | runtime |
| scipy | 1.18.1 | runtime |
| pytest | 9.1.1 | test |
| iniconfig | 2.3.0 | test |
| packaging | 26.3 | test |
| pluggy | 1.6.0 | test |
| pygments | 2.21.0 | test |
| colorama | 0.4.6 | test, Windows only |
| jsonschema | 4.26.0 | test and comparison |
| jsonschema-specifications | 2025.9.1 | test |
| referencing | 0.37.0 | test |
| rpds-py | 2026.6.3 | test |
| attrs | 26.1.0 | test |
| setuptools | 84.2.1 | editable-install build backend |
| pip | 26.2.2 (bundled with CPython 3.13.17) | installer |

GitHub Actions are pinned by commit SHA: checkout v7.0.1, setup-python v7.1.0, upload-artifact v7.0.2, download-artifact v8.0.2.

## 6. Repository settings (OWNER-008, OWNER-010)

The implementer's API proxy refuses branch protection, rulesets and Dependabot-alert endpoints (403), although the token has admin permission. `docs/governance/REPOSITORY_SETTINGS.md` gives the exact owner actions, web and command line, with the protection payload in `docs/governance/branch-protection-main.json`:

- **Branch protection on `main`:** pull request required; **0** required approvals (single owner); dismiss stale approvals; required checks `macos-arm64`, `windows-x64`, `linux-x64`, `cross-platform comparison`, branches up to date; conversation resolution; no bypass; no force push; no deletion.
- **Dependency graph and Dependabot alerts:** enable. Optionally enable security update pull requests; never auto-merge them.

`.github/dependabot.yml` (weekly Actions update pull requests; pip version pull requests disabled in favour of the hashed-lock procedure) takes effect on `main` after the merge. Auto-merge is off in the repository settings.

## 7. Controlled merge

1. Tag `v0.2.0-m1` (annotated) on the closure-report commit.
2. Pull request `development/m1-core` → `main`. CI (`m1-core`) runs on the pull request: three platforms plus the comparison.
3. Merge with a **merge commit** only after every check is green; no squash or rebase, so the complete commit history is preserved.
4. Because branch protection could not be configured by the implementer, the merge does not bypass any protection. It follows the protected-branch procedure manually: pull request, green required checks, no unresolved conversations.

The result of the pull request (number, checks, merge commit) is recorded in `docs/governance/ENGINEERING_APPROVALS.md` notes and in the M2 implementation plan's starting point.

**Outcome (recorded after the closure-report commit, on `development/m2-advanced`):**

- Pull request **#1** was opened through the REST API. Run 46478886786 passed `macos-arm64`, `windows-x64`, `linux-x64` and `cross-platform comparison`; the evidence job is skipped on pull requests by design.
- #1 was **merged with a merge commit**: `0195b443905586cc323fb379f30aa9e3769931aa`, parents `beaf816` (old `main`) and `e21e937`. Its tree is identical to `e21e937`, and the history is preserved.
- The implementer's push of the annotated tag was **refused by the API proxy (HTTP 403)** and not retried. The product owner then created and pushed **`v0.2.0-m1`**: tag object `fd5469fb5d09463542bececcfecb7e174bfa3963`, target `e21e9371058c98e7eb890de8a19975cc04f925c0`. ChatGPT verified the remote annotated tag independently, and the implementer confirmed it with `git ls-remote`. Owner action 3 is complete. The tag is fixed: it is not to be recreated, deleted or moved.
- `development/m2-advanced` was created from `0195b44`.

## 8. Outstanding limitations

All open items are in `docs/LIMITATIONS_REGISTER.md`. Those that carry into M2:

- LIM-01/02: no echo, impulse-response or group-delay analyzer (M2.1, M2.2).
- LIM-05/06: full-band THD is an estimate; aliasing is not identified (M2.3, M2.5).
- LIM-08/09: no per-measurement uncertainty; provisional validity thresholds (M2.10).
- LIM-12: no stereo metrics, and DSP-022 detection only (M2.7, M2.11).
- LIM-04: pitch scope, deferred by OWNER-012.
- LIM-22/24/25: CI-only macOS and Windows evidence; Dependabot alerts pending the owner; evidence growth (mitigated by opt-in).
- LIM-30/31: profiles beyond `transparent` undefined; no baselines (OWNER-005, OWNER-011).

## 9. M2 deferred requirements

`docs/M2_BACKLOG.md`: M2-REQ-001 (impulse-response and residual-echo analyzer), REQ-002 (uncertainty), REQ-003 (alias identification), REQ-004 (uncertainty-based validity thresholds), REQ-005 (noise-separated full-band THD), REQ-006 (stereo and DSP-022 recovery), REQ-007 (pitch beyond the harmonic comb, deferred by OWNER-012). The M2 roadmap M2.1 to M2.12 from the owner authorisation is planned in `docs/M2_IMPLEMENTATION_PLAN.md` on branch `development/m2-advanced`.

## 10. Reproduction

```bash
git clone https://github.com/TwistedGenetics/DSP-Lab.git && cd DSP-Lab
git checkout v0.2.0-m1
scripts/bootstrap.sh                       # Windows: .\scripts\bootstrap.ps1
OUT_DIR=out/m1 scripts/run_m1_checks.sh    # Windows: .\scripts\run_m1_checks.ps1
.venv/bin/dsp-lab config list              # 1.0.0, OWNER-004 status
.venv/bin/python scripts/review/compare_platforms.py ci-evidence/run-46477318863-*/m1-results-* --out out/compare
.venv/bin/python scripts/review/pre_config_equivalence.py out/m1/validate-lab.json --out out/m1/config-equivalence.json
.venv/bin/python -m pytest tests/integration/test_compare_platforms.py
```
