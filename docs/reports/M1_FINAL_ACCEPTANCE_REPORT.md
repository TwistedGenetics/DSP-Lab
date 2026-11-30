# M1 final acceptance report: DSP-Lab core

| | |
|---|---|
| Responds to | ChatGPT, "TWISTED GENETICS DSP-LAB — M1 Independent Engineering Acceptance Response" (M1 provisionally accepted, items 1–9), received 2026-11-30 |
| Repository / branch | `TwistedGenetics/DSP-Lab`, `development/m1-core`. Not merged; no pull request; `main` untouched |
| **Final source commit** | **`fc6cf25`** (`fc6cf25e823c71c442b27934051f2e9a8fc2b979`). Every later commit changes only `ci-evidence/`, `docs/` and `results/` |
| Final CI run | [46461359176](https://github.com/TwistedGenetics/DSP-Lab/actions/runs/46461359176): **success** on macOS arm64, Windows x64 and Linux x64. Evidence in `ci-evidence/run-46461359176-fc6cf25…/` (commit `0be8187`) |
| Measurement configuration | `dsp-lab-m1` version **1.0.0**, SHA-256 `f4b840f30eb935d1580dc7d1bd90724cff2f31b4ef96ea1a24c4227b9d0d32b5` |
| Reference environment | CPython 3.13.17, NumPy 2.5.3, SciPy 1.18.1, installed from SHA-256 hashed locks |
| Status | **Awaiting final M1 review and product-owner approval.** M2 has not started. No other Twisted Genetics repository was modified. No baseline was approved. |
| Prepared | 2026-11-30 by Claude (implementer) |

## 1. Results at a glance (actual)

| Platform (final run) | Fresh hashed install | Lock check | Config verify | validate-lab | pytest | Configuration equivalence with `614ab90` | Licence inventory |
|---|---|---|---|---|---|---|---|
| macOS arm64 (macOS 26 image `20261123.0526.1`) | yes (`--require-hashes`, bootstrap.log) | consistent | OK | **65/65 PASS**, exit 0 | **451 passed**, 0 failed, 0 skipped | 264/264 checks identical, 0 changed | 14 dists, all with licence info |
| Windows x64 (`win22 20261123.376.1`) | yes | consistent | OK | **65/65 PASS**, exit 0 | **451 passed** | 264/264 identical | 15 dists, all with licence info |
| Linux x64 (`ubuntu24 20261122.23.1`) | yes | consistent | OK | **65/65 PASS**, exit 0 | **451 passed** | 264/264 identical | 14 dists, all with licence info |
| Linux x64, build sandbox (Python 3.13.18, not a reference environment; pre-installed packages, not a fresh install) | n/a | consistent | OK | 65/65 PASS | 451 passed | 264/264 identical | (sandbox-wide) |

Cross-platform comparison of the four runs (`results/m1/acceptance/cross_platform_comparison.md`):

- 296 checks compared, 0 verdict mismatches, identical case verdicts on all platforms;
- 228 measured values bitwise identical;
- the largest spread is **0.0111 of the check's tolerance** (LAB-FFT-004, 1.1e-16 absolute), within the configured platform limit of 0.1.

Two earlier CI runs of this round **failed**, and their evidence is committed unchanged. Both failures were in new tests whose expectation was wrong, not in an analyzer, tolerance or lab case; validate-lab passed 65/65 on every platform in both runs. See §5, F11 and F12.

## 2. Response to the acceptance conditions

### Item 1: provisional validity defaults are measurement validity settings

**Done.** All the listed values live in `measurement_validity` (and `method_defaults`) of configuration 1.0.0, with values unchanged:

- secondary ratio 0.5;
- RMS phase residual 0.05 rad;
- condition number 1e6;
- effective observations at least 2 × coefficients;
- tie margin 1 %, ambiguity margin 20 %, minimum explained 50 %;
- peak threshold -60 dB.

They are classified as validity settings, not acceptance criteria: a violation is ERROR, never FAIL against a target. The analyzers read them at call time (`frequency.cond_max()`, `latency.validity_defaults()`, `fundamental.defaults()`, `distortion.method_defaults()`). They can be changed with `--config` or a recorded override, are versioned, and are recorded in every report.

They cannot change silently. A released configuration is hash-verified at load. `index.json` is append-only. `tests/analytic/test_measurement_config.py` freezes both the hash and the 1.0.0 values. A valid configuration cannot disable a check: an infinite condition limit, an observation factor below 1 or a secondary ratio above 1 is rejected.

Source: `src/dsp_lab/config.py`, `src/dsp_lab/configs/`, `docs/MEASUREMENT_CONFIGURATION.md`.

### Item 2: weak-echo limitation and the M2 requirement

**Done.** The limitation is accepted and recorded as LIM-01. **M2-REQ-001**, an independent impulse-response and residual-echo analyzer covering secondary paths, delayed leakage, oversampling ringing and weak echoes, is specified in `docs/M2_BACKLOG.md`, including the obligation to detect the M1 -34 dB echo fixture.

The latency estimator is no longer presented as an echo detector anywhere:

- the module docstring (`latency.py`, section "Scope");
- every report's limitations text ("a bulk-delay estimator, not an echo or impulse-response analyzer");
- the limitations register.

### Item 3: LAB-M1-009, Python 3.13

**Done.**

- `requires-python = ">=3.13,<3.14"`; reference patch release **3.13.17** in `.python-version`.
- CI uses `python-version-file: .python-version` and fails if the patch release differs.
- Both bootstrap scripts call `scripts/check_python.py`, which refuses anything except CPython 3.13 and warns on a non-reference patch.
- Reports record `python.reference_version` and `is_reference_version`; all three CI platforms show `true`.
- 3.12 is not claimed. A test shows that its dependency closure differs (it would need `typing-extensions`).

`docs/DEPENDENCY_MANAGEMENT.md` explains why 3.13.17 was chosen and not 3.13.18.

### Item 4: LAB-M1-010, hashed locks, pinned actions, procedures, verification, evidence controls

**Done.**

- **Hashed locks:** `requirements/runtime.lock.txt` and `dev.lock.txt` list every distribution file of each exact pin with its SHA-256, generated by CI from the PyPI JSON API. They cover macOS arm64, Windows x64 and Linux x64 and include all transitive dependencies. `scripts/deps/check_locks.py` verifies offline: exact pins, hashes, `.in`/`pyproject` equality, closure with markers evaluated per target, wheel coverage and licence records. It runs in CI, in `run_m1_checks` and in pytest.
- **Fresh install verified on all three platforms:** each `bootstrap.log` in the final evidence shows `pip install --require-hashes --only-binary=:all: --no-input -r requirements/dev.lock.txt` followed by "Successfully installed …" and `pip check`. Run 46458706352 had an empty Windows transcript; that was fixed in `48ee0b3`.
- **Actions pinned to verified commit SHAs:**

  | Action | Version | Commit |
  |---|---|---|
  | checkout | v7.0.1 | `3d3c42e5…` |
  | setup-python | v7.1.0 | `6d4fd22b…` |
  | upload-artifact | v7.0.2 | `cf430e03…` |
  | download-artifact | v8.0.2 | `9000827c…` |

  Each was resolved with `git ls-remote`, and the tag commit and inputs were confirmed by shallow clone. A test enforces SHA pins in every workflow. The Node.js 20 deprecation warnings of the previous tags are gone (these versions run on Node 24).
- **Procedures** for dependency updates, security patching, reproducible environment creation and action updates are in `docs/DEPENDENCY_MANAGEMENT.md`.
- **Evidence permissions and growth, investigated and implemented:**
  - only two jobs can write;
  - `persist-credentials: false`, with the token used only by the push command;
  - each writer refuses commits outside its scope (`ci-evidence/` or the three lock outputs);
  - evidence commits are serialised per branch and are **opt-in** (`[evidence]` in the commit message, or a manual input);
  - `MANIFEST.json` records sizes and SHA-256.

  Measured growth is about 1.1–1.4 MB uncompressed and 115–156 KB compressed per evidence run. Branch protection on `main` and evidence retention are left to the owner.

### Item 5: LAB-M1-011, licensing

**Done, pending owner confirmation.**

- `LICENSE` holds an internal copyright and proprietary notice, explicitly provisional.
- `pyproject.toml` declares `license = "LicenseRef-Proprietary-TwistedGenetics"`, `license-files = ["LICENSE"]` and the classifier `Private :: Do Not Upload`.
- No open-source licence is granted.

The dependency and third-party inventory has two sources: `requirements/lock-metadata.json` (all pins) and `scripts/deps/license_inventory.py`. The script runs on every CI platform and records each wheel's declared licence, its licence files and the native libraries it actually bundles.

The investigation found that the bundled libraries differ by platform:

- **Linux:** OpenBLAS, libgfortran (GPL-3.0-or-later WITH GCC-exception-3.1) and libquadmath (LGPL-2.1-or-later).
- **macOS:** NumPy bundles nothing (Accelerate). SciPy bundles the GCC runtime and libquadmath.
- **Windows:** NumPy also bundles **`msvcp140.dll`**, which its licence file does not declare.

`docs/THIRD_PARTY_LICENSES.md` records the obligations: none today, because nothing is distributed, and it lists what would apply on distribution. The same document covers the researched future components:

| Component | Licence |
|---|---|
| Pedalboard | GPL-3.0; statically includes JUCE, the VST3 SDK and Rubber Band |
| pluginval | GPL-3.0 |
| JUCE 8 | AGPLv3 or JUCE licence tiers |
| VST3 SDK 3.8+ | MIT |
| CLAP, clap-validator | MIT |
| AudioUnitSDK | Apache-2.0 |
| CMSIS-DSP | Apache-2.0 |
| logue SDK | BSD-3-Clause (submodules to check) |

It also gives a recommended integration boundary for each and four open owner decisions.

### Item 6: LAB-M1-012, versioned measurement configuration

**Done.** One configuration file separates six sections: `analyzer_tolerances` (34 keys), `measurement_validity`, `method_defaults`, `product_acceptance`, `regression_comparison` (empty, no baselines) and `platform_numerical` (used by `compare_platforms.py`).

Every report (schema `dsp-lab.report/2`) records the configuration id, version, status, canonical SHA-256, source, overrides and all settings. Every tolerance records its `category` and `config_key`. The reproduction command pins `--config 1.0.0`.

Previous configurations stay reproducible: released files are immutable and listed in `index.json`. Report schema 1 is archived unchanged. The committed version 1 CI evidence still validates and renders.

**Equivalence proof:** on each CI runner, `scripts/review/pre_config_equivalence.py` runs `validate-lab` with the code of `614ab90`, which predates the configuration, in a git worktree. It compares the result with the current run check by check. On all three platforms, all 264 old checks have identical tolerance kind, bound, unit, expected value and verdict, and every measured value is bitwise identical (largest difference 0.0). The evidence is `config-equivalence.json` per platform. CI fails if any check differs.

### Item 7: additional mathematical checks

**Done.**

**LAB-FFT-008** (22 checks, even N = 1024 and odd N = 1025):

- full-band Parseval conservation (rectangular against mean(x²); Hann against Σw²x²/Σw²);
- additivity across splits inside the DC bin, at its edge and inside the last bin;
- DC-only signal (whole DC bin = c², half its interval = c²/2, nothing above);
- even N: Nyquist-only signal a(-1)ⁿ, whose Nyquist bin is half-width;
- odd N: the highest-bin cosine, whose last bin is a full-width interval ending at Fs/2.

`tests/analytic/test_band_power_endpoints.py` adds 59 tests covering N ∈ {8, 9, 64, 65, 1024, 1025, 4097}, all four windows against SciPy windows, Hann main-lobe splits at DC and Nyquist, narrow endpoint bands against the reference weights, and unbiasedness at the endpoints.

**LAB-THD-008** (10 checks): the full-band THD estimate is labelled as an estimate with a status.

- `exact` when no order is excluded.
- `estimate` when harmonics are resolved and the noise contamination is at most 0.1 (σ 0.01: contamination 2.9e-4; measured noise term within 0.9 % of the expected 1400σ²/N).
- `not_valid` when noise dominates (σ 0.5: contamination 0.41) or harmonics are unresolved (5-bin spacing).

Limited-order THD is unchanged. The contamination by noise, non-harmonic tones and unresolved harmonics is documented in the code, in every report's limitations and as LIM-05. The test module adds 7 tests, including an exact comparison of the noise term with an independent NumPy computation (rel 1e-6). No claim was extended: the label can only *withdraw* standing from the estimate.

Three new analyzer mutations are each caught:

- `psd-odd-n-last-bin-as-nyquist` (LAB-FFT-008 FAIL);
- `band-power-endpoints-unclipped` (LAB-FFT-008 FAIL);
- `full-band-estimate-never-not-valid` (LAB-THD-008 FAIL).

### Item 8: provisional acceptance targets and future profiles

**Done.** `product_acceptance.profiles.transparent` holds the `acceptance-draft-0.1` values from `docs/ACCEPTANCE_CRITERIA.md`, which that document labels "proposed transparent-mode target", with status "not owner-approved". It also lists the targets M1 cannot evaluate. `modern`, `character`, `vintage` and `hardware` exist only as placeholders marked "requires owner approval". There is no blanket THD threshold. Regression comparison is empty, no baseline exists, and promotion requires explicit owner approval (LIM-30, LIM-31). The draft targets are used only to show that injected defects are classified correctly.

### Item 9: deliverables

| Deliverable | Location |
|---|---|
| Full tests and lab validation on three platforms | `ci-evidence/run-46461359176-fc6cf25…/m1-results-{macos-arm64,windows-x64,linux-x64}/`: validate-lab.json, pytest-junit.xml, pytest.log, bootstrap.log, lock-check.txt, config-verify.txt, config-equivalence.json, license-inventory.json, environment.json, pip-freeze.txt, ci-run.json, exit-codes.txt |
| Cross-platform comparison | `results/m1/acceptance/cross_platform_comparison.{md,json}` |
| This report | `docs/reports/M1_FINAL_ACCEPTANCE_REPORT.md` |
| Measurement configuration docs | `docs/MEASUREMENT_CONFIGURATION.md` |
| Dependency licence inventory | `docs/THIRD_PARTY_LICENSES.md`, per-platform `license-inventory.json`, `requirements/lock-metadata.json` |
| Hashed locks | `requirements/*.lock.txt`, `requirements/lock-metadata.json`, `docs/DEPENDENCY_MANAGEMENT.md` |
| Verified cross-platform evidence | as above, plus the failed-run evidence kept in `ci-evidence/run-46458706352-…` and `run-46459908321-…` |
| Outstanding limitations register | `docs/LIMITATIONS_REGISTER.md` |
| M2 requirements recorded (not started) | `docs/M2_BACKLOG.md` |
| Source commit references | §4 |
| Reproduction commands | §6 |

## 3. Test inventory: preserved and added

| | `614ab90` (review response) | `fc6cf25` (final) |
|---|---|---|
| pytest tests | 311 | **451** (+140) |
| Lab cases (validate-lab) | 63 (38 analytic, 25 negative) | **65** (40 analytic, 25 negative) |
| Lab checks | 264 | **296** |
| Analyzer mutations | 23 | **26** |

**All 311 test IDs of `614ab90` still exist and pass.** The ID lists are in `results/m1/acceptance/test-inventory/`; the "removed" list is empty. No lab case was removed and no tolerance value changed. The equivalence proof (item 6) covers all 264 old checks.

Changes to existing tests, all made for the configuration refactor and none weakening a test:

- `tests/integration/test_cli.py::test_validate_lab_records_provenance` now expects the reproduction command to pin `--config 1.0.0`. It also asserts the configuration record and that every tolerance has a category, so it is stricter than before.
- Mutations `fit-conditioning-check-disabled` and `fit-observation-check-disabled` now inject the defect into the accessors `frequency.cond_max()` and `frequency.min_effective_obs_factor()`, which replaced the module constants. Same IDs, same target cases, same expected FAIL.
- `tests/analytic/test_thd_order_limit.py`: tests were appended; none was changed.

New modules:

| Module | Tests | Covers |
|---|---|---|
| `tests/analytic/test_measurement_config.py` | 56 | Immutability, 1.0.0 values equal the 614ab90 defaults, validation rejects 13 kinds of invalid configuration, analyzers read the configuration at call time, report record, historical reports |
| `tests/analytic/test_band_power_endpoints.py` | 59 | Item 7 |
| `tests/integration/test_config_cli.py` | 5 | CLI configuration behaviour |
| `tests/integration/test_dependency_locks.py` | 8 | Lock closure, the 3.12 closure difference, pinned actions, bootstrap flags, licence inventory |

## 4. Commits on `development/m1-core` since the review response (`d863c8a`)

| Commit | Author | Content |
|---|---|---|
| `d060000` | Claude | LAB-M1-010: exact pin inputs, hashed-lock generator, lock workflow |
| `396fde5` | CI bot | Hashed locks generated (run 46449476969) |
| `9c497cb` | CI bot | Evidence of run 46449477049 for `d060000` (success, old unhashed bootstrap) |
| `99db6a2` | Claude | Acceptance conditions: configuration 1.0.0, LAB-FFT-008, LAB-THD-008, Python policy, hashed bootstrap, SHA-pinned actions, licence work, docs |
| `8c98c65` | CI bot | Locks regenerated: **timestamp lines only**, hashes identical (LIM-26) |
| `eb84e92` | CI bot | Evidence of run 46458706352 for `99db6a2`: **failure** (1 Windows test, F11) |
| `48ee0b3` | Claude | Fix the F11 test expectation; Windows bootstrap transcript (F13) |
| `4e971d5` | CI bot | Evidence of run 46459908321 for `48ee0b3`: **failure** (1 test on all platforms, F12) |
| **`fc6cf25`** | Claude | **Final source:** fix the F12 evidence-dependent test |
| `0be8187` | CI bot | Evidence of run 46461359176 for `fc6cf25`: **success** |
| (next) | Claude | This report, licence evidence tables, local sandbox results, cross-platform comparison (`docs/`, `results/` only) |

`git diff fc6cf25 HEAD -- src tests schemas scripts pyproject.toml requirements .github .python-version LICENSE` is empty.

## 5. Findings during this round (failures observed and how each was resolved)

| ID | Where | Observation | Root cause | Resolution | Tolerance changed after observation? |
|---|---|---|---|---|---|
| F9 | New endpoint test (sandbox) | Reference `white_noise_band_power_stats` returned half the expected mean for an odd-N band touching the last bin | The reference treated the last bin as a Nyquist bin for odd N as well | Fixed in `reference/analytic.py` (only even N has a Nyquist bin). Latent: every earlier use (LAB-FFT-007, `test_band_power_edges`, the characterisation script) used even N and interior bands, so no earlier result changed (equivalence proof) | No |
| F10 | LAB-FFT-008 design (sandbox) | "Everything below the last bin" for odd N measured 8.5e-17 (N = 9) and 3.9e-14 (N = 4097) against a planned zero bound of 1e-24 | The band edge Fs/2 - df and the bin's lower interval limit are the same number computed two ways in float64; they differ by about 2 ulp(Fs/2), so the adjacent bin counts with a fraction of up to about 2 ulp(Fs/2)/df | Bound derived from that mechanism: 4 ulp(Fs/2)/df × bin power + 1e-24 (`edge_rounding_ulps`, J_EDGE). Documented as LIM-07 | **Yes.** It is a new check, and its bound was set after seeing the first result, with the rounding mechanism derived. Please scrutinise. |
| F11 | CI run 46458706352, Windows only | `test_config_file_is_used_and_identified` failed | The test expected an unquoted `--config` path; the reproduction command shell-quotes arguments (unchanged `shlex.quote`) and Windows paths contain backslashes | The expectation now quotes the same way (`48ee0b3`) | No |
| F12 | CI run 46459908321, all platforms | `test_historical_v1_reports_remain_valid_and_renderable` failed | The test assumed all committed evidence is schema version 1; the first acceptance-round evidence (version 2) broke that | The test now validates each report against its own version's schema and requires version 1 evidence to exist and render (`fc6cf25`) | No |
| F13 | CI run 46458706352, Windows | `bootstrap.log` held only the transcript frame | Native command output bypassed the PowerShell host | `Invoke-Checked` echoes each command and pipes through `Out-Host`; `bootstrap.sh` uses `set -x` | n/a |
| F14 | Lock workflow | Bot commit `8c98c65` after `99db6a2` | The workflow file changed, so the lock job re-ran; the timestamp header changed while hashes were identical | Recorded as LIM-26; it also demonstrates reproducible lock generation | n/a |
| F15 | Configuration design | Not a failure: `platform_numerical.max_spread_fraction_of_tolerance` (0.1) is a new pass criterion for cross-platform comparison | Earlier comparisons only reported the spread | Set to 0.1 with the earlier evidence (largest spread 0.011) in view; the final spread is 0.0111 | New limit, chosen after seeing data. Please scrutinise. |

## 6. Reproduction commands

```bash
git clone https://github.com/TwistedGenetics/DSP-Lab.git && cd DSP-Lab
git checkout fc6cf25e823c71c442b27934051f2e9a8fc2b979

# Fresh environment from the hashed locks (CPython 3.13; reference 3.13.17)
scripts/bootstrap.sh                                  # macOS / Linux
#   .\scripts\bootstrap.ps1                           # Windows (PowerShell)

# Full evidence set (pytest, validate-lab, config verify, lock check, licence inventory)
OUT_DIR=out/m1 scripts/run_m1_checks.sh               # Windows: .\scripts\run_m1_checks.ps1

# Configuration
.venv/bin/dsp-lab config list
.venv/bin/dsp-lab --config 1.0.0 config show
.venv/bin/dsp-lab config verify

# Lab self-validation with an explicit configuration
.venv/bin/dsp-lab --config 1.0.0 validate-lab --out-dir out/validate-lab

# New checks only
.venv/bin/dsp-lab validate-lab --select 'LAB-FFT-008' 'LAB-THD-008'
.venv/bin/python -m pytest tests/analytic/test_band_power_endpoints.py tests/analytic/test_measurement_config.py \
    tests/analytic/test_thd_order_limit.py tests/integration/test_config_cli.py tests/integration/test_dependency_locks.py

# Equivalence with the pre-configuration code (614ab90), same machine
.venv/bin/python scripts/review/pre_config_equivalence.py out/m1/validate-lab.json --out out/m1/config-equivalence.json

# Lock consistency and licence inventory
.venv/bin/python scripts/deps/check_locks.py
.venv/bin/python scripts/deps/license_inventory.py --out out/m1/license-inventory.json

# Cross-platform comparison of CI evidence
.venv/bin/python scripts/review/compare_platforms.py ci-evidence/run-46461359176-*/m1-results-* --out out/cross_platform

# Same-commit check that later commits are evidence and documentation only
git diff fc6cf25 HEAD -- src tests schemas scripts pyproject.toml requirements .github .python-version LICENSE
```

## 7. Limitations

The full register is `docs/LIMITATIONS_REGISTER.md`: 13 method rows, 7 environment rows and 5 governance rows open, plus a closed list. The ones that matter most for acceptance:

1. Latency is not an echo detector (LIM-01, M2-REQ-001).
2. The full-band THD figure is an estimate with a status, not a measurement (LIM-05).
3. Validity thresholds are provisional engineering settings (LIM-09).
4. No per-measurement uncertainty (LIM-08).
5. Cross-platform agreement is shown for the CI images and the reference interpreter only (LIM-21, LIM-22).
6. Licence status and acceptance profiles await the owner (LIM-30, LIM-32).
7. One new bound (F10) was set after observation.

## 8. Requests

**To the independent reviewer (ChatGPT):**

1. Review the F10 bound (`edge_rounding_ulps`) and its derivation, and the new platform spread limit (F15).
2. Confirm that the equivalence proof (all 264 old checks identical on all three platforms) meets "do not silently change" and "preserve previous configurations".
3. Review the full-band THD estimate labelling rule (noise contamination at most 0.1; resolution requires spacing of at least 2h+1 bins).
4. Confirm M1 can proceed to final acceptance.

**To the product owner:**

1. Confirm the proprietary licence notice.
2. Decide whether configuration 1.0.0 becomes owner-approved (status change only, no new version) or stays provisional.
3. Make the open licensing decisions in `docs/THIRD_PARTY_LICENSES.md`: distribution intent, Pedalboard boundary, JUCE tier.
4. Decide on branch protection for `main` and evidence retention.
5. Approve or decline merging `development/m1-core` to `main`. Claude will not merge and will not start M2 without that approval.
