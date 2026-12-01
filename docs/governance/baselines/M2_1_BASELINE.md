# M2.1 accepted development baseline (`DSP-LAB-M2.1-BASELINE`)

Established on 2026-12-01 as directed by the M2.1 formal acceptance (engineering approval 7, `docs/governance/ENGINEERING_APPROVALS.md`; review document `reviews/2026-12-01_8_M2_1_ACCEPTANCE_M2_2_AUTHORISATION.txt`). This baseline is **a validated development baseline of the laboratory**. It is not a product measurement baseline (OWNER-011), not a release, and not universal DSP certification. Its scope is M2.1, and it carries the documented limitations (`docs/LIMITATIONS_REGISTER.md`) and the open measurement uncertainty requirements (M2.10).

## Identity

| Item | Value |
|---|---|
| Baseline identifier | `DSP-LAB-M2.1-BASELINE` |
| Baseline commit | **`7e2070371702822b2221e01a7bb9db6dc348d028`** (final corrective-action report), tree `afd55bf23459483e068223a5ee59bcbd2e304d75` |
| Implementation commit | `7349a3cfeae556eaab136eb15af413d25dab8e02`; its `src/` tree `5365b327b79547679271e41dacbdf61a7edc791a` is identical to the baseline commit's |
| Validation evidence | CI run [46544972242](https://github.com/TwistedGenetics/DSP-Lab/actions/runs/46544972242), committed by the CI bot as `cf27cfcb0b8767085afcd673949ad4ff306f6d62` under `ci-evidence/run-46544972242-7349a3c…/` |
| Measurement configuration | Default **4.0.0** (`1ea98024dc38fa6ed616c56aab37a9bcbfde9d111ce602ee92fd20d6afffdb14`); 1.0.0, 2.0.0 and 3.0.0 released unchanged (hashes in the manifest) |
| Method revisions | `transfer.h-estimate` 4, `impulse.response` 3, `transfer.linearity-assessment` 2; M1 methods at revision 1 |
| Manifest | [`M2_1_BASELINE_MANIFEST.json`](M2_1_BASELINE_MANIFEST.json), SHA-256 (LF-normalised) `81211580e68728595619400f85005c54996fd24e6217249671f4d69d7866380b` |

## Validation results recorded in the manifest

| Platform | pytest | validate-lab cases | Checks | Configuration |
|---|---|---|---|---|
| macOS arm64 | 721 passed | 117/117 PASS | 884/884 PASS | 4.0.0 |
| Windows x64 | 721 passed | 117/117 PASS | 884/884 PASS | 4.0.0 |
| Linux x64 | 721 passed | 117/117 PASS | 884/884 PASS | 4.0.0 |

Cross-platform comparison: compatible, 884 checks, 532 bitwise identical, 0 verdict disagreements, largest spread 0.0111 of a tolerance. M1 under 1.0.0 vs 4.0.0: 296 checks, 0 changes; against the pre-configuration code: 264 checks, 0 changes. The per-case verdicts of each platform are in the manifest.

## How the baseline is kept immutable

1. **Git content addressing.** The commit and tree hashes above identify the baseline exactly; neither can change.
2. **Evidence manifest.** The manifest lists all 636 files under `ci-evidence/`, `results/`, `docs/reports/` and `docs/governance/reviews/` at the baseline commit, each with the SHA-256 of its LF-normalised content. It was generated from git objects (not the working tree) by `scripts/review/baseline_manifest.py write`, and can be regenerated from the commit and compared.
3. **Regression test.** `tests/integration/test_m2_1_baseline.py` fails if the manifest changes, if any listed file is changed or removed, if a configuration hash changes, or (with git history) if the commit or tree no longer match. It runs in CI on all three platforms.
4. **Regression comparison.** From M2.2 on, CI re-runs `validate-lab` with the baseline implementation (`7349a3c`) on the same runner and requires every baseline check to keep an identical tolerance, expected value and verdict, and identical measured values (`scripts/review/pre_config_equivalence.py --commit 7349a3c… --require-identical-measurements`).

Verify by hand:

```bash
python scripts/review/baseline_manifest.py verify docs/governance/baselines/M2_1_BASELINE_MANIFEST.json
git rev-parse 7e2070371702822b2221e01a7bb9db6dc348d028^{tree}   # afd55bf23459483e068223a5ee59bcbd2e304d75
```

## Optional milestone tag (owner action, not done)

The M1 checkpoint was also marked by an annotated tag (`v0.2.0-m1`, pushed by the product owner, OWNER-006). The implementer does not push tags: the proxy refuses them, and the standing instruction is not to. If the owner wants a tag for this baseline as well, the proposal is an annotated tag `m2.1-baseline` on the baseline commit, from the owner's own clone:

```bash
git tag -a m2.1-baseline 7e2070371702822b2221e01a7bb9db6dc348d028 -m "DSP-LAB-M2.1-BASELINE: M2.1 accepted development baseline (CI run 46544972242, configuration 4.0.0)"
git push origin m2.1-baseline
```

The baseline does not depend on the tag. The existing `v0.2.0-m1` tag is not touched.
