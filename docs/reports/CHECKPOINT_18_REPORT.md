# Checkpoint 18 report: continued accelerated parallel development

Response to `docs/governance/reviews/2026-12-02_18_CONTINUED_ACCELERATED_PARALLEL_DEVELOPMENT.txt` (SHA-256
615ecde5…). Branch `development/m2-advanced`. Nothing was merged into `main`, promoted, tagged or integrated into a
product, and no product repository was read or changed. **Claude implements; ChatGPT reviews independently; the owner
retains final approval.**

This checkpoint contains **implementation and validation evidence** (checkpoint 18 §10):
- M2.3 Stage C implemented, with the LIM-101 restrictions enforced;
- the schema-3 controlled implementation, inactive;
- Music Production Mode guard revision 2;
- the M2.2 acceptance record with the final integrity verification;
- complete pre-registration packages for M2.4 and M2.5;
- M2.6 investigations;
- bounded plans for M2.7–M2.10.

Validation:
- **Final regression on committed source:** `7642559`: 2242 passed, 1 xfailed; validate-lab 159/159 PASS.
- **Binding CI:** run **46900908593** on `8f69fc2` passes on Linux x64, macOS ARM64 and Windows x64; the comparator
  finds them compatible. Details in §10.

## §1 M2.2 bounded acceptance: prepared for owner approval

- **Record:** `docs/governance/baselines/M2_2_ACCEPTANCE_RECORD.md`. It states **PREPARED, NOT ACCEPTED** until the
  owner completes its §6. No tag was created. Tag creation (`m2.2-baseline` at `24f0de9`) would be the owner's action.
- **Final manifest integrity verification:** `results/m2.2/acceptance/manifest_integrity_r2.json`, clean tree,
  **11 of 11 checks hold**:
  - manifest SHA-256 `0e61ac92…` as published, unchanged since `d3dd401`;
  - baseline and source trees;
  - **all 1302 evidence files, 22 fixtures and 10 enforcement files at both the baseline commit and HEAD**;
  - all 9 frozen source hashes;
  - the held-out file, identical to revision 1 and not rerun;
  - revision 1 byte-identical;
  - CI evidence verdicts 146/146 on each platform;
  - configurations 1.0.0–7.0.0, with 4.0.0 the default;
  - gate demonstration 14/14 and the 2.5 kHz restriction in the gate;
  - F-M2.2-C1 strict xfail retained;
  - tag absent.
- **Preserved:**
  - both baseline revisions;
  - all historical evidence;
  - gate enforcement;
  - F-M2.2-C1 as open and scope-restricted;
  - the 2.5 kHz minimum validated upper frequency.
- **Configurations:** 7.0.0 is not promoted; 4.0.0 is unchanged.
- **Tests:** LAB-ACR-001/002 keep the record from pre-empting the owner.

## §2 M2.3 Stage C (aliasing identification) and Stage D preparation

**Controlled process:**
- the design (`docs/M2_3_STAGE_C_DESIGN.md`) and contract C20 were committed **before** the code (`7f09e85`);
- amendment 1 was recorded during implementation, before any statistics;
- statistics are deferred to a pre-registered study (R15 step 11).

**Implemented (`67d3998`):**
- `analysis/aliasing.py` (`aliasing.identify` revision 1):
  - plan roles (intended, alias, edge) on the Stage A folding;
  - Stage B measurement of every predicted line and probe;
  - a model-consistency F test with Bonferroni correction;
  - the plan §7 statuses: `model_consistent`, `model_inconsistent`, `collision_unresolved`, `not_identifiable`,
    `below_noise_floor` and `black_box_anomaly`;
  - a reference-based spectral error for coherent naive oscillators.
- `runner/aliasing_entry.py`: gated results; aggregates from permitted lines only, with excluded lines listed; sweep
  fold-origin attribution.
- `signals/oscillators.py`: fixture devices.

**LIM-101 explicitly enforced (`runner/line_gate.py`, gate revision 1):**

| LIM-101 restriction | Enforcement |
|---|---|
| White-noise assumption | `NOISE_MODEL_UNVERIFIED`: no reference, so non-detection is withheld and intervals are conditional |
| Coloured-noise covariance | `COLOURED_NOISE_AT_LINE`: a local-to-mean PSD F test on the noise reference (size checked: 0.048 at a nominal 0.05). Every claim at the line is withheld |
| Effective dof | `RESIDUAL_DOF_INSUFFICIENT` (N − 2p < 50) withholds everything; `DOF_APPROXIMATE` labels hann residual fits |
| Short records | `SHORT_RECORD` (noise dof < 50) withholds intervals and non-detection |
| Unresolved components | `UNRESOLVED_COMPONENT` withholds every claim |
| Detection and interval limits | `LOW_SNR` withholds the interval. Non-detection is stated only with its A₉₀ detection limit |
| **Withheld ≠ absent** | No status "absent" exists. A withheld line is never counted and is listed; `below_noise_floor` reads "not detected (not absent)" |

- **Evidence:** C-1…C-7 in `tests/analytic/test_aliasing_stage_c.py` (30 tests, including **9 mutations, all
  detected**), plus lab cases LAB-ALIAS-001…006 and N01 under 8.0.0. Results include:
  - 19 lines identified against the independently folded reference;
  - collisions and edges never attributed;
  - sweep attribution of harmonics 13–19, while a static spur stays a black-box anomaly;
  - negative controls with no alias claim;
  - naive-saw spectral error equal to the exact DFT reference to 1e-9.
- **Preserved:** Stage A (`folding.py`) and Stage B (`lines.py`, configuration 8.0.0, statistics and evidence) are
  unchanged. 8.0.0 is not promoted.
- **Stage D:** `docs/M2_3_STAGE_D_PREPARATION.md` maps the available independent references (M2.5 nonlinear, the
  CQ-R4-2 binding reference, M2.6 statistics), fixtures and open questions.
- **Limitations:**
  - **LIM-104** (new): the phase interval at SNR 3–5.5 under-covers. Stage C claims no phase interval.
  - Stricter gate rules proposed by M2.6 (R1, R5, R6) are open for gate revision 2.

## §3 Report schema 3: recommended decisions implemented, inactive

- **D1–D5** are implemented as recommended, with D2 reconsidered: **no PASS unless an applicable check passed**.
  Otherwise the result is NOT_EVALUATED, with exit 0, or exit 3 when evaluation is required.
- **Implementation:**
  - candidate schema `schemas/candidates/dsp-lab-report-3.schema.json` (revision 2; revision 1 preserved);
  - `dsp_lab/reporting/schema3.py` (`ACTIVE = False`);
  - comparator-revision prototype `compare_platforms_s3.py` (MIGRATION_MISMATCH);
  - migration tool revision 2.
- **Tests:** LAB-RS3I-001…006 and LAB-RS3-001…008.
- **Sweep revision 2:** 137 of 137 stored reports migrate, no overall changes, no original changes.
- **Unchanged:** the writer, console, HTML and comparator (r2-protected). Historical schemas and evidence are
  preserved, and no baseline contract was changed.
- **Explicit evaluation** is specified for acceptance and certification workflows.
- **Activation** needs the owner's approval of D1–D5 and a new baseline revision (procedure in the proposal).

## §4 M2.4 resampling

The complete AC-RS-1…14 package is ready for independent mathematical review (`docs/M2_4_PREREGISTRATION_PACKAGE.md`).
Each criterion has:
- sample size;
- power or minimum detectable effect;
- tolerances;
- conditioning bounds;
- reference independence;
- mutation coverage;
- reserved roots.

**Finding:** round 3's detection bands were the ν → ∞ limit. Revision 2 uses the noncentral F(2, ν) at the
design-fixed ν. Nothing had been evaluated.

**Other changes:** `per_line_check` (exact) was added, and a production interface specification
(`docs/M2_4_PRODUCTION_INTERFACE.md`) written.

**Not done or changed:** no binding evaluation was begun, and the original failed checks are preserved.

## §5 M2.5 nonlinear DSP

- **C2:** the mechanism was acknowledged; the original failed outcome is preserved.
- **V1b, investigated without changing its criterion:**
  - V1b-R1 (half-sample end time) was **established** on 98 new points, under rules committed before the run
    (`5e490bb`);
  - the competitor K1 was **refuted**;
  - **V1b stays FAILED**;
  - convention C21 is adopted, subject to review.
- **A1–A10:** the complete package is in `docs/M2_5_PREREGISTRATION_PACKAGE.md`. **Finding:** under P13 every clip and
  quantiser line is `reference_limited` against its closed form. The direct-sum sampled DFT becomes the binding
  reference (CQ-R4-2).
- **Production interface specification:** `docs/M2_5_PRODUCTION_INTERFACE_SPEC.md`.

## §6 M2.6 statistics (exploratory, root 6720007954351585845)

- **Coloured noise:**
  - with φ = 0.9 the white interval covers 0.35–0.67;
  - the PSD-ratio rule holds within 1.5 % only for tapered weights, N ≥ 256 and lines ≥ 4 bins from the band edges;
  - a same-estimator segment reference (K ≥ 8) restores 0.951 coverage.
- **Exact [X, WX] projection:** exact for any weights. Its cost is +0.2 % in interval length at N − 2p = 50.
- **Window rule:** lowest variance whose bias is ≤ 0.2 standard deviations. At d = 4 bins the largest admissible q is
  9, 36, 55 and 81 dB for rectangular, hann, kaiser(8) and blackman_harris4.
- **Degrees of freedom:** **N − 2p ≥ 50 is justified, conservatively, for rectangular and hann** (≤ +0.003 t,
  ≈ +0.005 F); tapers need 100–200.
- **Low SNR:**
  - amplitude delta method valid from SNR 2.9;
  - phase delta method only from 5.44 (LIM-104); a new arcsin phase interval is valid from 1.02;
  - the Rice inversion is exact with σ known.
- **Overlapping components:** with both lines modelled, false alarms stay nominal and power falls by 1 − ρ². An
  unmodelled neighbour breaks the false-alarm rate unless it is far enough away.
- **M1 estimator:** preserved.

## §7 M2.7–M2.10 (bounded research, low priority)

There are four plans and an index (`docs/M2_7_M2_10_RESEARCH_INDEX.md`). Four verification scripts reproduce:
- correlation and coherence;
- the compressor static curve;
- the Schroeder decay;
- spectral random error.

**Effort ranges:** 8–30 h, 10–35 h, 15–45 h and 30–90 h.

**Not done:** none of the plan questions is adopted, and no M3 work was started.

## §8 Local computing and Music Production Mode (guard revision 2)

| Mandatory requirement | Implementation | Test |
|---|---|---|
| Persistent mode across restarts | `enter` / `leave`: the owner-controlled flag file survives restarts and is the primary protection; application detection is supplementary | LAB-MPM-008 |
| Manual permission before resuming | refused (exit 77) on a fresh machine and after every enter, leave and stop, until `permit`; `permit` is refused while the mode is active | LAB-MPM-008, 009, 011 |
| Safe stopping | process-group SIGTERM (Windows CTRL_BREAK), 10 s grace, then SIGKILL (`taskkill /T /F`); stop logged; permission revoked | LAB-MPM-005, 010 |
| Preserve or requeue interrupted requests | queue (command, directory, commit); `queue`, `requeue ID`, `drop ID`; never re-run automatically | LAB-MPM-010, 011 |
| No changes to Ableton, Core Audio or interface drivers | the guard reads only the process list and its own state; commands naming audio, driver or application locations are refused (exit 73) | LAB-MPM-012 |
| No overwriting of production plug-ins | plug-in folders (macOS, Windows, Linux) are protected paths, including the benchmark `--out` | LAB-MPM-012 |
| No unnecessary background processes | no daemon, service or launch agent; the watchdog exists only during a workload | LAB-MPM-013 |
| No persistent self-hosted runner | none exists | — |

- **Integration.** No Twisted Genetics build-management repository exists among the owner's repositories (checked).
  The interface is documented for adoption (`LOCAL_COMPUTE_ENVIRONMENT.md` §9):
  - the flag file, or `enter` / `leave`;
  - `permit` on the owner's instruction;
  - `status`, `queue`, `requeue`;
  - exit codes 73, 75 and 77.
  Whether the shared infrastructure drives it this way is **to be confirmed by the owner**.
- **Machines:** not assumed configured; there are checklists for the Mac and the i9.

## §9 GitHub expenditure

- **Budget:** the owner's $60 budget, with spending protection and email notifications, is recorded.
- **Units:** this repository reports **estimated gross usage** (list rates, before the included allowance), never
  actual charges. Those are in the owner's billing record (`CI_BUDGET.md` §0; `ci_usage.py` definitions).
- **Visibility, verified without change: PRIVATE.** Checkpoint 18 notes the earlier direction to keep it public. This
  is an **owner decision**. While private, every run is billed; standard runners are free on public repositories.
- **Tiered CI:** continued. Routine pushes run Linux only.
- **This checkpoint's binding runs:** two (§10), about $1.84 estimated gross. December to date: $23.63 estimated
  gross (`results/ci/ci_usage_2026-12-02_1440.json`).

## §10 Governance and validation

- **Final regression on committed source:** clean checkout of `7642559`
  (`results/checkpoint18/full_regression_7642559.txt`):
  - pytest 2242 passed, 1 xfailed (F-M2.2-C1, strict);
  - validate-lab 159/159 PASS (152 earlier cases + 7 LAB-ALIAS);
  - configuration, lock and licence checks: exit 0.
- **Binding CI:** run **46900908593** on `8f69fc2` (evidence `5ef4911`).
  - Linux x64, macOS ARM64 and Windows x64 (CPython 3.13.17): 2242 passed and 1 xfailed each; validate-lab 159/159
    PASS.
  - Configuration-equivalence and M2.1-baseline regression steps pass.
  - Comparator compatible: 1458 checks, case verdicts identical, largest spread 0.0111 of tolerance. No LAB-ALIAS or
    LAB-LINE check is among the 25 largest.
- **One earlier binding attempt failed.** Its evidence is kept.
  - Run 46895070009 on `52f88e8`, Windows x64 only: a research test merged this round (M2.5 round 4) hashed the raw
    checkout bytes of four committed files, which have CRLF endings under git autocrlf.
  - This is the same defect class as in checkpoint 17, and my integration check did not catch it.
  - Fixed in `3694823` with LF normalisation; the recorded hashes and files are unchanged.
  - Validate-lab passed on all three platforms in both runs.
- **New pre-check:** `scripts/review/crlf_suite.sh` runs the suite on a CRLF checkout. It reproduces the exact SHA-256
  values the Windows runner reported, and passes on the fixed head. It is now an operating rule before every binding
  run (`CI_BUDGET.md` §4).
- **Preserved:**
  - immutable evidence (r1 and r2 baseline tests pass);
  - the Heritage policy: no product repository touched; characteristic versus defect fixtures kept separate; a
    black-box line is never called aliasing.
- **Not done:** main merge, promotion, acceptance tag, product change, M3.

## Decisions requested

1. **M2.2:** owner decision in `M2_2_ACCEPTANCE_RECORD.md` §6, and the tag if accepted.
2. **Schema 3:** owner approval of D1–D5 before activation (new baseline revision).
3. **Pre-registration reviews:** M2.4 AC-RS-1…14 and M2.5 A1–A10.
4. **Stage C:** review of the design, contract C20 and the evidence. Review of C21 and the round-4 decisions.
5. **Owner items:**
   - the A8 target;
   - accuracy targets per profile (Q10-4);
   - the Music Production Mode integration interface;
   - the repository visibility (public as previously directed, or private).
