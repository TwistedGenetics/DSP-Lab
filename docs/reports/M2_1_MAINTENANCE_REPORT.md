# M2.1 maintenance report (V-1, V-2)

Review document 11 (`docs/governance/reviews/2026-12-01_11_M2_2_ENGINEERING_CORRECTIVE_ACTIONS.txt`), section 4, decisions Q-1 and Q-2. M2.1 is accepted. This maintenance does not reopen that acceptance. The frozen baseline DSP-LAB-M2.1-BASELINE is unchanged. **The maintenance revisions need independent verification. They are not self-certified.**

| Item | Value |
|---|---|
| Branch | `development/m2-advanced` (not merged into `main`) |
| V-1 commit | `40c6b85da64c2c92ed42f51d2b813e71b76f802e` |
| V-2 commit | `6075dfd859ab0328db446c7d269b578996ba1d82` |
| Evidence | `results/m2.1/maintenance/` (produced at `6075dfd`, clean working tree) |
| Local environment | CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1, Linux x86-64 |
| Configuration | 4.0.0 (default, unchanged); 1.0.0–5.0.0 byte-for-byte unchanged |
| Method revisions changed | `transfer.h-estimate` 4 → 5 (diagnostics only). Nothing else. |

## 1. Baseline identifiers confirmed against the repository (§3)

| Identifier | Recorded | Repository (`git rev-parse`) |
|---|---|---|
| Baseline commit | `7e2070371702822b2221e01a7bb9db6dc348d028` | exists; tree `afd55bf23459483e068223a5ee59bcbd2e304d75` (= manifest `tree`) |
| Implementation commit | `7349a3cfeae556eaab136eb15af413d25dab8e02` | exists; ancestor of `7e20703`; `src` tree `5365b327b795…` |
| Evidence commit | `cf27cfcb0b8767085afcd673949ad4ff306f6d62` | exists; `src` tree `5365b327b795…` |
| Baseline source tree | `5365b327b79547679271e41dacbdf61a7edc791a` | the `src` tree of all three commits above |
| CI run | 46544972242 | evidence in `ci-evidence/run-46544972242-7349a3c…/` |
| Manifest | `docs/governance/baselines/M2_1_BASELINE_MANIFEST.json` | `baseline_manifest.py verify --source head`: 636 files, no problems |
| Remote tags | — | only `v0.2.0-m1` (untouched). The M2.1 baseline tag is an owner action (§6). |

## 2. V-1: the cause when too few frequency bins are usable

**Defect.** Found by the retrospective package and recorded as LIM-77. A non-strict periodic estimate can lose every excited bin as `non_stationary`. It then failed with `INSUFFICIENT_EXCITATION` ("the stimulus does not excite the device adequately"). The same misleading diagnostic appeared when bins were removed by low coherence (Welch) or by low SNR against a noise reference.

**Change.** `transfer.h-estimate` revision 5, `transfer._require_valid_bins`. The per-bin masks, estimates and values are those of revision 4: the masks are applied first, unchanged. When fewer than `min_valid_bins` usable bins (valid or response null) remain, the error now carries:
- `reason_counts`, the counts of every reason, which sum to the number of bins;
- `excited_bins`;
- `primary_reason`;
- the precedence text (`transfer.DIAGNOSTIC_PRECEDENCE`).

The documented precedence is:
1. a non-finite input gives `NON_FINITE`;
2. a stimulus without energy gives `INSUFFICIENT_EXCITATION`;
3. a silent capture is not an error: H = 0, with response nulls and the `silent` state;
4. fewer excited bins than `min_valid_bins` gives `INSUFFICIENT_EXCITATION`;
5. otherwise, the reason that removed the most excited bins is named. Ties are broken in the order `NON_STATIONARY`, `LOW_COHERENCE`, `LOW_SNR`.

`LOW_COHERENCE` and `LOW_SNR` are new error codes. Derivation and limits are in `docs/MEASUREMENT_MATHEMATICS.md`, section "M2.1 maintenance".

**Exact differences against the accepted baseline.** `scripts/review/m2_1_maintenance_diff.py` runs the same 20 scenarios with the baseline code (7349a3c, temporary worktree) and the current code. Both use the same interpreter and the same input arrays (SHA-256 of the input `.npz`: `04aa3aef…a240`). Every returned estimate is compared bit for bit, and every error by code and message. Raw output: `results/m2.1/maintenance/diagnostic_differences.json`.

| Scenario | 7349a3c (revision 4) | revision 5 | primary reason | Classification |
|---|---|---|---|---|
| periodic, clean | estimate | estimate | — | identical estimate |
| periodic, notch (response null) | estimate | estimate | — | identical estimate |
| periodic, silent capture | estimate | estimate | — | identical estimate |
| periodic non-strict, sign alternation | INSUFFICIENT_EXCITATION | NON_STATIONARY | non_stationary | **diagnostic difference** |
| periodic non-strict, amplitude modulation | INSUFFICIENT_EXCITATION | NON_STATIONARY | non_stationary | **diagnostic difference** |
| periodic non-strict, gating | INSUFFICIENT_EXCITATION | NON_STATIONARY | non_stationary | **diagnostic difference** |
| periodic strict, sign alternation | NON_STATIONARY | NON_STATIONARY | — | identical error |
| periodic strict, amplitude modulation | NON_STATIONARY | NON_STATIONARY | — | identical error |
| periodic, low SNR vs noise reference | INSUFFICIENT_EXCITATION | LOW_SNR | low_snr | **diagnostic difference** |
| periodic, spectral gap + time variance | INSUFFICIENT_EXCITATION | NON_STATIONARY | non_stationary | **diagnostic difference** |
| periodic, single tone | INSUFFICIENT_EXCITATION | INSUFFICIENT_EXCITATION | not_excited | message changed |
| periodic, no stimulus energy | INSUFFICIENT_EXCITATION | INSUFFICIENT_EXCITATION | — | identical error |
| periodic, non-finite stimulus | NON_FINITE | NON_FINITE | — | identical error |
| Welch, clean | estimate | estimate | — | identical estimate |
| Welch, independent output | INSUFFICIENT_EXCITATION | LOW_COHERENCE | low_coherence | **diagnostic difference** |
| Welch, single tone | INSUFFICIENT_EXCITATION | INSUFFICIENT_EXCITATION | not_excited | message changed |
| aperiodic, clean burst | estimate | estimate | — | identical estimate |
| aperiodic, low SNR vs noise reference | INSUFFICIENT_EXCITATION | LOW_SNR | low_snr | **diagnostic difference** |
| aperiodic, gated tone burst | estimate | estimate | — | identical estimate |
| aperiodic, windowed tone (min_valid_bins 200) | INSUFFICIENT_EXCITATION | INSUFFICIENT_EXCITATION | not_excited | message changed |

Summary of the 20 scenarios:
- 6 estimates are bitwise identical.
- 4 errors are identical.
- 7 error codes changed. Every one moved from `INSUFFICIENT_EXCITATION` to the measured cause.
- 3 messages changed and gained reason counts; the code is unchanged.
- No estimate changed.

**Tests.**
- Lab case `LAB-TF-N13`.
- `tests/negative/test_m2_1_maintenance.py`, 15 tests:
  - positive: enough usable bins, and response nulls count as usable;
  - negative: eight precedence cases, including ties and fewer excited bins than the minimum;
  - full-path tests for periodic strict and non-strict, Welch and aperiodic;
  - a mixed case: a spectral gap plus time variance;
  - unchanged valid and silent estimates.

**Mutation.** `test_mutation_revision_4_diagnostic_is_caught` reinstates the revision-4 rule (every shortfall is `INSUFFICIENT_EXCITATION`). The V-1 full-path tests then fail, as they should.

## 3. V-2: method metadata in the comparator

**Defect.** Recorded as LIM-78. `scripts/review/compare_platforms.py` compared the report registries across platforms, but never checked `environment.json` against the report. A copy of the 7349a3c evidence with `transfer.h-estimate` changed from 4 to 3 in one `environment.json` was accepted. It was 1 of the 28 injected defects (`results/m2.1/verification/comparator_7349a3c.json`).

**Change.** A new guard, `method_metadata`, runs before the cross-platform method guard. For each evidence directory it checks:
- the `environment.json` registry equals the report's `environment.analyzer_methods`, in presence and in content;
- each method field embedded in a result carries the registry's revision;
- no method identifier is given more than once: the JSON loader now records duplicate keys, which `json` otherwise drops silently;
- no method is embedded with several revisions;
- every revision is an integer ≥ 1: bool, float, string, null, 0 and negative values are rejected.

When a committed run manifest (`../MANIFEST.json`) lists the directory, the guard also checks:
- the manifest commit against the report commit;
- the SHA-256 of `environment.json` and `validate-lab.json`;
- the per-platform `analyzer_methods`, when recorded.

The CI manifest writer now records `analyzer_methods` per platform. The new codes are `METHOD_METADATA_INCONSISTENT` and `METHOD_REGISTRY_INVALID`. Legacy handling is kept. A directory with no registry in either file, or a manifest written before file hashes, is noted, not rejected.

**Results.**

| Check | Result | Evidence |
|---|---|---|
| Defect injection on the 7349a3c evidence (28 defects) | **28/28 rejected** (before: 27/28). The V-2 defect is now rejected with `METHOD_METADATA_INCONSISTENT`. | `results/m2.1/maintenance/comparator_after.json` |
| All 14 committed CI evidence sets, as committed | Same status as recorded at the time for all 8 runs that recorded one. Run 46544081348 (7fb3793, failed run) is still `DISAGREEMENT`; the other 13 are compatible and agree. | `results/m2.1/maintenance/comparator_all_evidence.json` |
| New tests | 23 passed. They cover: positive evidence with and without a manifest; legacy schema 1 and pre-registry schema 2; a mismatch in either file; a registry missing from either file; an extra method; duplicate keys; a duplicate embedded identifier; six unsupported revision values; an unsupported embedded revision; an embedded revision that disagrees with the registry; manifest hash, commit and registry mismatches; and the mutation test. | `tests/integration/test_compare_platforms_method_metadata.py` |
| Mutation: guard removed | The V-2 defect is accepted again (exit 0) | same file, `test_disabling_the_method_metadata_guard_lets_the_defects_through` |

**CI finding and fix (CI run 46640883585 for `6d29a67`, Windows x64 failed, Linux and macOS passed; evidence preserved in `ci-evidence/run-46640883585-…`).** On the Windows checkout, git autocrlf turns stored LF into CRLF, so the raw SHA-256 of committed evidence no longer matched its manifest. Two LAB-M1-013 positive tests were then rejected with `METHOD_METADATA_INCONSISTENT`. Evidence produced on Windows, on the other hand, is stored and hashed with its CRLF. The guard now accepts either the raw content hash or the content hash with CRLF normalised to LF. Regression test: `test_crlf_checkout_of_committed_evidence_is_consistent`. After the fix:
- 71 comparator tests pass;
- all 15 committed evidence sets give their recorded status;
- 28 of 28 injected defects are still rejected.

**One existing test fixture changed.** `test_analyzer_registry_mismatch_and_partial_presence` (LAB-M1-013) edited the report registry of pre-registry evidence without editing `environment.json`. Under V-2 that fixture is itself internally inconsistent. The test now edits both files together. Its assertions are unchanged, and it now also asserts that the new code is absent, so it still exercises the cross-platform guard alone.

## 4. Regression against the M2.1 baseline (§13)

`scripts/review/pre_config_equivalence.py --commit 7349a3c --require-identical-measurements` runs validate-lab of the baseline code and of `6075dfd` on the same machine. Result: `results/m2.1/maintenance/baseline_regression_7349a3c.json`.
- **884 checks compared. Changed tolerance, expected value or verdict: 0. Numeric values compared: 599. Measurement differences: 0. Maximum absolute difference: 0.0.**
- 29 cases exist only in the newer code: LAB-SP-001…025, LAB-SP-N01…N03 and LAB-TF-N13.

**This is not full equivalence, and it is not claimed.** What differs from the baseline:
1. The diagnostics of the 10 scenarios listed in section 2.
2. The report metadata: `environment.analyzer_methods["transfer.h-estimate"]` is now 5.
3. Two new error codes.
4. A new lab case.
5. The comparator rejects evidence it used to accept: internally inconsistent method metadata.

The measured values, checks, tolerances and verdicts of the accepted M2.1 cases are identical.

Local runs at `6075dfd`:
- pytest: **826 passed**;
- validate-lab: **146/146 PASS**;
- baseline manifest verification: 636 files, no problems.

Cross-platform CI evidence for these commits will be recorded in `ci-evidence/` when the branch CI has run (section 8).

## 5. Limitations and risks

- **V-1.** Rule 5 names the reason that removed the most bins, not the physical mechanism. Time variance, a clock offset and excessive noise all mark bins `non_stationary`. The message lists all three.
- **V-1.** A mix of causes is reported by counts. Only one code is raised.
- **V-2.** A CI comparison runs before its manifest exists, so in CI the manifest check applies only to committed evidence re-compared later.
- **V-2.** Evidence with no registry is checked from embedded fields only (noted).
- **Risk.** Tools that matched the message text of the old `INSUFFICIENT_EXCITATION` error will see new codes. The codes are stable identifiers; the messages never were.

## 6. Owner action: the M2.1 baseline tag (D-M2.2-4)

Remote tag creation is not available to the implementer: the git proxy refuses tag pushes, and the standing instruction forbids pushing tags. The owner can create the approved tag from their own clone with the commands below. They create the tag only if it does not already exist, and never move one:

```
git fetch origin --tags
git cat-file -e 7e2070371702822b2221e01a7bb9db6dc348d028^{commit} && echo "baseline commit present"
if git rev-parse -q --verify refs/tags/m2.1-baseline >/dev/null; then
  echo "m2.1-baseline already exists: do not move it"
else
  git tag -a m2.1-baseline 7e2070371702822b2221e01a7bb9db6dc348d028 -m "DSP-LAB-M2.1-BASELINE: M2.1 accepted development baseline (CI run 46544972242, configuration 4.0.0)"
  git push origin refs/tags/m2.1-baseline
fi
git ls-remote --tags origin m2.1-baseline     # expect the tag object and, with ^{}, commit 7e20703...
```

`v0.2.0-m1` is not touched. The baseline does not depend on the tag.

## 7. Reproduction

```
PYTHONPATH=src python -m pytest -q tests/negative/test_m2_1_maintenance.py tests/integration/test_compare_platforms_method_metadata.py tests/integration/test_compare_platforms.py
PYTHONPATH=src python -m dsp_lab validate-lab --select LAB-TF-N13
PYTHONPATH=src python scripts/review/m2_1_maintenance_diff.py --out results/m2.1/maintenance/diagnostic_differences.json
PYTHONPATH=src python scripts/review/comparator_m2_1.py --base . --out results/m2.1/maintenance/comparator_after.json --label "compare_platforms.py at $(git rev-parse HEAD)"
PYTHONPATH=src python scripts/review/m2_1_maintenance_comparator.py --out results/m2.1/maintenance/comparator_all_evidence.json
PYTHONPATH=src python -m dsp_lab validate-lab --json /tmp/vl.json
PYTHONPATH=src python scripts/review/pre_config_equivalence.py /tmp/vl.json --out /tmp/regression.json --commit 7349a3cfeae556eaab136eb15af413d25dab8e02 --require-identical-measurements
PYTHONPATH=src python scripts/review/baseline_manifest.py verify docs/governance/baselines/M2_1_BASELINE_MANIFEST.json --source head
```

## 8. Platform evidence

CI run 46672475909 at `0dbf7f0`, success on macOS ARM64, Windows x64 and Linux x64; evidence in `ci-evidence/run-46672475909-0dbf7f0…/` (commit `5cd699a`):
- pytest: 838 passed on every platform.
- validate-lab: 146/146 PASS on every platform.
- Cross-platform comparison: compatible; 1291 checks, 889 bitwise identical; largest spread 0.0111 of tolerance.
- Same-runner regression against M2.1 (7349a3c): 884 checks and 599 values, 0 differences, on every platform.
- M1 and M2.1 cases under 5.0.0 versus the default: 893 checks, 0 differences.

Earlier runs are preserved:
- 46640883585 at `6d29a67` failed on Windows (CRLF manifest-hash bug, fixed in `af2e0a9`).
- 46671852363 at the merge `ba4df54` failed the same way, before the fix.

## 9. Decision requests

1. **V-1.** Accept `transfer.h-estimate` revision 5 as a diagnostics-only maintenance revision of the accepted M2.1 implementation, with configuration 4.0.0 covering revisions 3–5.
2. **V-2.** Accept the `method_metadata` comparator guard and its two new codes, and the fixture correction of one LAB-M1-013 test.
3. **Tag.** The owner creates `m2.1-baseline` (section 6), or declines it.
