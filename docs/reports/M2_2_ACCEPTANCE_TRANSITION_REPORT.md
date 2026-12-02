# M2.2 acceptance transition report (bounded)

**Authority:** review document 16, §19 step 3 (`docs/governance/reviews/2026-12-01_16_M2_2_ACCEPTANCE_TRANSITION_M2_3_IMPLEMENTATION.txt`, SHA-256 c4a12e820da08aa90a7b8357a2b8945ebd5c2212457e732bb751a95423029ff5).
**Status:** prepared for the bounded final acceptance review. This report is not an acceptance. It does not promote 7.0.0, change the default configuration, merge into `main` or create a tag.
**Statistics:** not rerun. Every statistical figure below is read from the stored, hash-identified results.

## 1. What is being reviewed

The M2.2 secondary-path and residual-echo analysis is configuration candidate **7.0.0**, method `impulse.secondary-paths` revision 3. It is reviewed together with the measurement-validity gate that enforces its accepted limitations. Doc 16 accepted the evidence for a bounded final review. It kept F-M2.2-C1 open as a scope-restricted defect and deferred its algorithm fix.

## 2. Exact identity

### Configurations

| Item | Value |
|---|---|
| Candidate configuration 7.0.0 | SHA-256 `c0db2209bba1ad3f3a6518cfc87594f0fdb0b39d503330378bcf1edd9ea26016`; status: candidate, not approved, not the default |
| Default configuration (unchanged) | 4.0.0, SHA-256 `1ea98024dc38fa6ed616c56aab37a9bcbfde9d111ce602ee92fd20d6afffdb14` |
| Method | `impulse.secondary-paths` revision 3 (`analysis/secondary.py`) |

### Frozen sources

Recorded in `results/m2.2/cycle3/FROZEN.json` (SHA-256 with LF line endings `d3e2acbef787c6ef9cc49d583830b5586e51a745124210d406b4e9cd3f3a8a80`). All nine were re-verified on 2026-12-02, LF-normalised, both at commit 1cef54d and in the working tree of this checkpoint: **unchanged**.

| File | SHA-256 (LF) |
|---|---|
| `src/dsp_lab/analysis/secondary.py` | `d2b1390b4e1076f9ef89222fcc2643ecf7a9625d585deab80d3e561e740007f0` |
| `src/dsp_lab/analysis/impulse.py` | `22d7ce6d42a59b455ad098a115c27dffaf2b34782fd4e6b8fd151bfe7b96bdb5` |
| `src/dsp_lab/analysis/transfer.py` | `42dae2c970a77aab9ad9a3f7768bb6b7cbbcae017bf2ce47c0a4dfcbc8c64c2f` |
| `src/dsp_lab/signals/generators.py` | `b8debaaa628c749a3273297cac2f6aebcbd98acdc5f75f75892527bfb5858309` |
| `src/dsp_lab/signals/processors.py` | `d6521baec73fab02dc72c0c3d4233abf971e426ba50f23eb89e46cd5d02639cb` |
| `src/dsp_lab/reference/transfer.py` | `86f23ba6429774799cc3cb5fe59ef651973bbf58c8a4627fc10a5591e87955c4` |
| `scripts/m2_2/detection_statistics.py` | `493d720eb0e2ab8e692cc551befb0f740340c0f00b52707952ac921b43e0d511` |
| `scripts/m2_2/detection_statistics_v2.py` | `cfc1f8302ecded438b2ac5169d7d9e45796a31258440ae4f73f61fa731ca2f06` |
| `scripts/m2_2/detection_statistics_v3.py` | `fa62fbd6b42060543680286d3523be1a5fa4229ca3179b4b24312eb2783149ce` |

### Commits and evidence

| Role | Commit / identifier |
|---|---|
| Stage B calibration | `fed01444bb592c7d61c630c1cd50e7d33bb1112a` |
| Stage C freeze | `adfe0c2dcccdaf1843af201b5e421b77e4a046ec` |
| Stage D held-out (run once) | `0616867` |
| Closure implementation | `aa6a99735f27ea1152cc01a751c58e396ad8d297`; `src` tree `01e0608491b8df704cda6ac12a7dc0bc9f98292f`, identical at 1cef54d |
| Binding CI run | 46758461987 on aa6a997, evidence commit `6373175aebb094ff0fe6372365aad1bd219cdac9`. On each of linux-x64, macos-arm64 and windows-x64: 146/146 lab cases and 1291/1291 checks PASS under the default configuration |
| Proposed baseline | `92e0fffdbe52c64dbeeb52ce9d0f8b8f2064e09c` (tree `9b70f097338b080024f4898dd8ecc67b1e044e72`). Manifest `docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed.json` (file SHA-256 `8f4e8751dccdcddf1e5d0e52d38e2f8b23e78145502907bd7c488780bf9f95f1`), regenerated in `984e31c`. Status: proposed; `accepted_by` null |
| Reviewed head (doc 16) | `c52e434` |
| Gate and runtime guard | `src/dsp_lab/runner/measurement_gate.py` and `runtime_guard.py`, unchanged since aa6a997 |

### Held-out validation

`results/m2.2/cycle3/heldout.json` (SHA-256 LF `1aaaf5ae103ea2b7c5caf532f4fe6474fa3476a247a481866819a8a6b54a6b01`):
- archive manifest `941358de5ae5fabec30e55e0dda836de4c6ad768bdf457b2dc425309106c42ad`;
- captures `28a63e522ec5d2e7ee950ade24311a2a618d409354bd45386bcd10bf3a066409`: 7174 captures, hashes verified before analysis;
- seed root 6811335227627918038.

## 3. Statistical result (stored; not rerun)

All 14 pre-registered criteria PASS in the held-out phase, which ran once (α = 0.001, binding):

| Group | Criteria |
|---|---|
| False-alarm rate | FP-1 to FP-5 (FP-5: one-sided Clopper–Pearson 95 % upper bound < 1 % over n = 4000 echo-free responses) |
| Detection | PD-1 to PD-3 |
| Association | ASSOC-1 |
| Localisation | LOC-1, LOC-2 |
| Level estimation | EST-1 |
| Resolution | RES-1 |
| Mutation exposure | MUT-1 |

FP-1 to FP-3 test consistency with P_FA. They are not evidence that the rate is below P_FA; FP-5 is that evidence.

## 4. Validated scope and restrictions

A claim drawn from an M2.2 result is valid only within this scope. The gate enforces it (§5).

| Restriction | Condition | Effect | Source |
|---|---|---|---|
| Validated bandwidth | upper valid frequency ≥ 2.5 kHz for deconvolved captures; a direct impulse response is full band | below 2.5 kHz: every claim is withheld (`OUTSIDE_VALIDATED_BANDWIDTH`) | F-M2.2-C1: 55 of 160 narrow-band cases fail, 0 of 128 at ≥ 2.5 kHz (`results/m2.2/closure/narrowband_finding.json`) |
| Sensitivity | threshold ≥ 20 dB above max(zσ, numerical floor) anywhere in the searched range | absence withheld; regions and levels reported | LIM-86 |
| Unresolved arrivals | ambiguous or untrusted secondary arrivals present | absence withheld; no presence or cause claim rests on them | LIM-87, LIM-88 |
| Pre-main trusted arrival | a trusted arrival before the main path | cause withheld | LIM-88 |
| Ill-conditioned pair | components < 1 sample apart, opposite sign, \|a_i + a_j\| < 0.5 max | estimates withheld | LIM-93 |
| Pursuit limit | the analysis stopped at its iteration or component limit | invalid: no claim | LIM-90 |
| Physical cause | always | not established by one measurement | method design |

**Open defect F-M2.2-C1** (narrow-band self-masking) is retained as a scope restriction. The strict expected failure `tests/negative/test_narrowband_finding.py::test_f_m2_2_c1_strong_echo_in_narrow_band` stays in place, and the algorithm fix is deferred (doc 16).

## 5. Gate enforcement (doc 16 §19 step 2)

The gate existed at aa6a997, but no production path called it. The `transfer --secondary-paths` command reported arrival counts, and the note "no secondary arrival above the detection threshold", without applying it. That is an unqualified absence claim, made even outside the validated bandwidth. This checkpoint closes the gap. The frozen sources are not modified.

| Path | Enforcement | Tests |
|---|---|---|
| Python API | `dsp_lab.runner.secondary_acceptance` is the sanctioned entry point. `analyse_and_gate` runs the frozen analysis and the gate together. `claim_check`, `absence_check` and `presence_check` route every verdict through `measurement_gate.gate_verdict`. The raw analysis stays accessible as `.analysis` | LAB-ACC-001 to 005 |
| CLI | `transfer --secondary-paths` uses the entry point. The report carries `measurements.secondary_paths_validity` (status, conditions, permitted claims, claim outcomes, scope) and the gate statement as its first note. Estimates the gate withholds carry no metric value (`value_status: "withheld"`; the observation is kept as `raw_value`). The raw summary is labelled as observations | LAB-ACC-006, 007, 012 |
| Report generation | HTML shows a validity block before the metrics, and a RESTRICTED or INVALID banner. A secondary-path result without a gate record renders as **UNGATED** (older reports, the `report` re-render, or a bypass). A report in which no check was evaluated is displayed as NOT_EVALUATED, never PASS (§6) | LAB-ACC-006, 008 |
| Evidence comparison | `compare_platforms.py` rejects a secondary-path result without a well-formed gate record (`UNGATED_RESULT`) and different gate outcomes across platforms (`GATE_MISMATCH`), with exit 2 | LAB-ACC-009, 010 |
| Batch validation | `validate-lab` M2.2 cases compare the analyser with constructed ground truth and make no claim about a device. Their verdicts are analyser self-validation and are exempt by design (`runner/cases_m2_2.py`). No batch device-acceptance command exists | LAB-ACC-011 (allow-list) |
| Future adapters | Must obtain verdicts through the entry point. Outside the analysis itself, the entry point and the ground-truth lab cases, no module under `src/dsp_lab` may call `secondary.analyse` (AST scan) | LAB-ACC-011 |

Demonstration on the retained F-M2.2-C1 capture (1.2 kHz, echo of gain 0.3 at 250 samples):
- **Raw:** no secondary arrival is reported, so an ungated absence check would PASS.
- **Gated:** every claim is withheld, `absence_check` is ERROR, and the CLI report, HTML and console all show `OUTSIDE_VALIDATED_BANDWIDTH` (LAB-ACC-001, 006).
- **Mutation:** removing the bandwidth scope from the gate is detected (LAB-ACC-005).

## 6. Findings recorded at this checkpoint

- **LIM-99: overall display of measurement-only reports.**
  - Schema `dsp-lab.report/2` restricts `summary.overall` to PASS, FAIL or ERROR. A report whose records are all NOT_EVALUATED therefore carries `overall: "PASS"` (exit 0), and before this checkpoint it was displayed as "Overall: PASS".
  - This checkpoint changes only the display: the console and HTML show "NOT_EVALUATED: no check evaluated (measurement only)". The JSON field and exit codes are unchanged.
  - Changing the JSON field needs a new schema version. That is an owner decision; it is not made here.
- **LIM-100: no language-level enforcement.**
  - Python cannot prevent a caller from importing `secondary.analyse` directly. Enforcement is architectural: the source-tree scan, plus report-level and comparator-level detection of ungated results.
  - A research script may still call the analysis directly. Its output is not an accepted measurement, and it is flagged UNGATED if rendered or compared.

## 7. Decisions requested from the owner

1. Bounded final acceptance of M2.2 with the scope in §4 (doc 16 recommendation), or further conditions.
2. Promotion of 7.0.0. It is not requested here and stays a candidate until the owner decides.
3. Approval of the proposed baseline (`92e0fff`, manifest §2), or regeneration at a later commit that includes the gate enforcement of §5.
4. LIM-99: whether to introduce schema `dsp-lab.report/3` with `overall: NOT_EVALUATED`.
