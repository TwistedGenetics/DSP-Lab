# M2.2 development baseline: proposal (`DSP-LAB-M2.2-BASELINE`)

**This is a proposal, not an accepted baseline.** It supersedes the withdrawn proposal of `5b47e18`. It was proposed by the implementer under review document 13 §11. It needs independent review and an owner decision. The tag `m2.2-baseline` is proposed and not created. Like M2.1, it would be a validated development baseline of the laboratory: not a product measurement baseline, not a release, and not certification.

## Identity

| Item | Value |
|---|---|
| Baseline identifier | `DSP-LAB-M2.2-BASELINE` (proposed) |
| Proposed baseline commit | **`92e0fffdbe52c64dbeeb52ce9d0f8b8f2064e09c`** (targeted closure report, final CI), tree `9b70f097338b080024f4898dd8ecc67b1e044e72` |
| Implementation commit | `aa6a99735f27ea1152cc01a751c58e396ad8d297`; its `src/` tree `01e06084…` is identical to the baseline commit's |
| Frozen M2.2 method | `impulse.secondary-paths` revision 3, frozen at `adfe0c2` (`results/m2.2/cycle3/FROZEN.json`); frozen sources unchanged |
| Validation evidence | CI run [46758461987](https://github.com/TwistedGenetics/DSP-Lab/actions/runs/46758461987), committed by the CI bot as `6373175`; statistical held-out run 46722330710 and `results/m2.2/cycle3/heldout.json` |
| Measurement configuration | Default **4.0.0** (unchanged); M2.2 candidate **7.0.0** `c0db2209…6026` (not approved, not the default) |
| Manifest | [`M2_2_BASELINE_MANIFEST.proposed.json`](M2_2_BASELINE_MANIFEST.proposed.json), SHA-256 (LF-normalised) `8f4e8751dccdcddf1e5d0e52d38e2f8b23e78145502907bd7c488780bf9f95f1`; 1100 evidence files and 22 retained-fixture files |

## Validation results recorded in the manifest

| Platform | pytest | validate-lab cases | Checks |
|---|---|---|---|
| Linux x64 | 1001 passed, 4 strict expected failures | 146/146 PASS | 1291/1291 |
| macOS ARM64 | 1001 passed, 4 strict expected failures | 146/146 PASS | 1291/1291 |
| Windows x64 | 1001 passed, 4 strict expected failures | 146/146 PASS | 1291/1291 |

The statistical held-out results show all 14 pre-registered criteria passing. All ten mutations are exposed (`docs/reports/M2_2_TARGETED_CLOSURE_REPORT.md`).

## Scope and conditions (proposed)

The baseline covers the tested generator population with an upper valid frequency of at least 2.5 kHz. Gate-enforced restrictions apply: LIM-86, 88, 90, 93, 94 and 95.

Open decisions:
- F-M2.2-C1 (LIM-95);
- the comparator gaps F-M2.1-A1 and F-M2.1-A2 (LIM-96, LIM-97).

The M1 and M2.1 baselines and their manifests are unchanged.

## After acceptance (owner)

Record the acceptance in `ENGINEERING_APPROVALS.md`. Then create the annotated tag `m2.2-baseline` on the baseline commit (`OWNER_REPOSITORY_PROTECTION.md`). Promoting 7.0.0 or changing the default is a separate decision.
