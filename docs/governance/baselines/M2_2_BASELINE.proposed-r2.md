# M2.2 development baseline: regenerated proposal, revision 2 (`DSP-LAB-M2.2-BASELINE`)

**This is a proposal, not an accepted baseline.** It was regenerated under checkpoint 17 §1 so that the baseline includes the production enforcement of the measurement-validity gate.

Revision 1 ([`M2_2_BASELINE.proposed.md`](M2_2_BASELINE.proposed.md), [`M2_2_BASELINE_MANIFEST.proposed.json`](M2_2_BASELINE_MANIFEST.proposed.json); baseline `92e0fff`) is **preserved byte-identical**, and its tests still run. Revision 2 records revision 1's file hash and supersedes it as the proposal. Formal acceptance requires review of this regenerated baseline and an owner decision.

The tag `m2.2-baseline` is proposed and not created. As with M2.1, this would be a validated development baseline of the laboratory: not a product measurement baseline, not a release, and not certification.

## Identity

| Item | Value |
|---|---|
| Baseline identifier | `DSP-LAB-M2.2-BASELINE` (proposed, revision 2) |
| Proposed baseline commit | **`24f0de92deacfdaada02533f63b147bdf906277d`**, tree `1ec977f55e464f7cc042bbbbddfb4b3de3ab10ac`. This commit holds the gate enforcement demonstration record |
| Implementation commit | `f34f0605aa891cf0bab96caf3958bbd192c5e969`. Its `src/` tree `10b05e75…` is identical to the baseline commit's, and the generator refuses a mismatch |
| Frozen M2.2 method | `impulse.secondary-paths` revision 3, frozen at `adfe0c2`. All 9 frozen sources were recomputed from git objects at the baseline commit against `results/m2.2/cycle3/FROZEN.json`: **all match** |
| Validation evidence | CI run [46786927017](https://github.com/TwistedGenetics/DSP-Lab/actions/runs/46786927017), committed by the CI bot as `3a62e0b`. Held-out results: `results/m2.2/cycle3/heldout.json`, **the same file as revision 1, not rerun** |
| Measurement configuration | Default **4.0.0** (unchanged); M2.2 candidate **7.0.0** `c0db2209…6026` (not approved, not promoted) |
| Manifest | [`M2_2_BASELINE_MANIFEST.proposed-r2.json`](M2_2_BASELINE_MANIFEST.proposed-r2.json), SHA-256 `0e61ac9231c417dd7a1998f3359c98b416a22c13dd593bc8c10e7dd7b0b85d5d`; 1302 evidence files, 22 retained-fixture files and 10 enforcement files |
| Generator | `scripts/review/m2_2_baseline_manifest_r2.py`, which reuses the unchanged revision-1 generators |

## Validation results recorded in the manifest

| Platform | pytest | validate-lab cases | Checks |
|---|---|---|---|
| Linux x64 | 1645 passed, 1 strict expected failure (F-M2.2-C1) | 146/146 PASS | 1291/1291 |
| macOS ARM64 | 1645 passed, 1 strict expected failure | 146/146 PASS | 1291/1291 |
| Windows x64 | 1645 passed, 1 strict expected failure | 146/146 PASS | 1291/1291 |

The cross-platform comparison was compatible: 1291 checks, identical case verdicts. All 14 held-out criteria PASS (stored result), and all ten mutations are exposed.

## Gate enforcement (new in revision 2)

The record is `results/m2.2/acceptance/gate_enforcement_demonstration.json`, produced at `984a281` on a clean tree. All 14 expected outcomes were met:

- **Python API.** On the retained F-M2.2-C1 capture (a real echo of gain 0.3 at 250 samples, 1.2 kHz band), the raw analysis reports no echo, so a naive absence check would PASS. The gated result withholds every claim, and the absence check is ERROR. An in-scope 5 kHz control is valid, and its presence check PASSes.
- **CLI.** The result is restricted (`OUTSIDE_VALIDATED_BANDWIDTH`) and no claim is permitted. The gate statement is the first note. No metric states an established claim. The report is displayed as NOT_EVALUATED, never PASS.
- **Reporting.** HTML shows the restriction banner and condition. The same report without its gate record is rendered UNGATED.
- **Evidence comparison.** A result without a gate record is `UNGATED_RESULT` and different gate outcomes are `GATE_MISMATCH`, both exit 2. Consistent gates are accepted.
- **Source tree.** Outside the entry point and the ground-truth lab cases, no production module calls `secondary.analyse` (LAB-ACC-011).

The enforcement source files and their tests are listed with hashes. LAB-BL22R2-005 fails if any of them changes, which needs a new reviewed baseline revision.

## Scope and conditions (proposed; unchanged from revision 1 except as noted)

- The tested generator population, with an upper valid frequency of **at least 2.5 kHz**. Below that, every claim is withheld (`OUTSIDE_VALIDATED_BANDWIDTH`).
- Gate-enforced restrictions: LIM-86, 88, 90, 93, 94 and 95.
- **F-M2.2-C1** (LIM-95) is retained as an **open, scope-restricted defect**, with its strict expected failure kept.
- F-M2.1-A1 and A2 (LIM-96, 97) are **corrected**. The original failing evidence and the correction records are preserved and hashed.
- New limitations: LIM-99 (overall display; a schema-3 proposal is in preparation) and LIM-100 (enforcement is architectural).
- The M1 and M2.1 baselines and manifests are unchanged, and the M2.1 numerical baseline is unchanged.

## After acceptance (owner)

1. Record the acceptance in `ENGINEERING_APPROVALS.md`.
2. Create the annotated tag `m2.2-baseline` on the baseline commit (`OWNER_REPOSITORY_PROTECTION.md`).

Promoting 7.0.0 or changing the default is a separate decision.
