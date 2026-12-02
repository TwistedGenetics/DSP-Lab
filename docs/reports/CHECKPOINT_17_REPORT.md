# Checkpoint 17 report: conditional authorisation for continued parallel development

Response to `docs/governance/reviews/2026-12-02_17_CONDITIONAL_AUTHORISATION_CONTINUED_PARALLEL_DEVELOPMENT.txt`
(SHA-256 dd6f8042…). Branch `development/m2-advanced`. Nothing is merged into `main`, promoted, tagged or
integrated into a product. **Claude implements; ChatGPT reviews independently; the owner retains final approval.**

**Submitted for review (§9):**
1. the regenerated M2.2 baseline (§1);
2. the M2.3 Stage B evidence (§4);
3. the schema-3 proposal (§3);
4. the updated parallel research findings (§5).

**Binding CI:** run **46881590286** on `f820fa8`. All three platforms pass and the comparator finds them compatible; see §8.

## §1 M2.2: regenerated baseline (revision 2), for formal review

- **Proposal:** `docs/governance/baselines/M2_2_BASELINE.proposed-r2.md`, with manifest `…proposed-r2.json` (SHA-256
  `0e61ac92…5d5d`). Baseline commit `24f0de9`, implementation `f34f060`, CI evidence run 46786927017 (`3a62e0b`).
- **Gate enforcement:** included and demonstrated. `results/m2.2/acceptance/gate_enforcement_demonstration.json`
  records 14 of 14 expected outcomes across:
  - the Python API (raw output and gated result);
  - the CLI;
  - reporting (HTML; UNGATED rendering);
  - evidence comparison (`UNGATED_RESULT`, `GATE_MISMATCH`).
- **Preserved:** revision 1 (`92e0fff`) and every historical file, byte for byte. LAB-BL22R2-001…005 protect the
  evidence roots and the 10 enforcement files, and they pass in the full regression of this checkpoint.
- **Frozen sources:** all 9 recomputed from git objects; all match.
- **Held-out results:** not rerun. The stored `heldout.json` is the same file as in revision 1.
- **F-M2.2-C1:** remains an open, scope-restricted defect, with the 2.5 kHz restriction unchanged (strict xfail).
- **Configuration 7.0.0:** not promoted; 4.0.0 stays the default.

## §2 M2.1 comparator

- A1/A2 and the 1055-case sweep are retained.
- The numerical baseline, mutation tests, original failing evidence and correction records are unchanged; they are
  protected by r1/r2.

## §3 Report schema `dsp-lab.report/3`: proposal (LIM-99)

`docs/REPORT_SCHEMA_3_PROPOSAL.md`. The writer, console, HTML and comparator stay at schema 2, because they are
r2-protected.

- **Proposed schema:** derived mechanically from schema 2 (`docs/proposals/dsp-lab-report-3.schema.proposed.json`):
  - an explicit **NOT_EVALUATED** overall status;
  - a required `summary.evaluated`;
  - conditionals that tie overall, exit code and evaluated together;
  - exit code 3, reserved for `--require-evaluation`;
  - `migrated_from` provenance.
- **Coverage:** JSON, HTML, CLI, exit codes and evidence comparison, with options and a recommendation for each.
- **Migration:**
  - explicit and never in place; it refuses overwriting, schema-3 input and inconsistent input;
  - sweep: 116 of 116 stored schema-2 reports migrate, no overall changes, and no original changes
    (`results/proposals/report_schema3_migration_sweep.json`).
- **Tests:** LAB-RS3-001…008. Among them, the frozen comparator refuses schema 3 (INVALID_REPORT) and mixed schemas
  (SCHEMA_MISMATCH).
- **Owner decisions D1–D5** are listed in the proposal, §12. Activation needs approval and a new baseline revision.

## §4 M2.3 Stage B (candidate configuration 8.0.0)

Full report: `docs/reports/M2_3_STAGE_B_EVIDENCE.md`.

- **Pre-registration:** pre-registered (`57e74c7`), amended once before any evaluation (`80b8cb2`: canonical
  correlation), frozen on a clean tree (`32dbceb`).
- **Study:** run once on the freeze. ST-1…ST-6 and SB-10 were met as obtained.
- **Criteria:**
  - **met:** SB-1…SB-6 and SB-9…SB-11. SB-3 was checked against the independent M2.6 reference: relative error
    ≤ 2.2 × 10⁻¹⁵ against the 10⁻⁹ criterion;
  - **met in the binding CI:** SB-7 and the CI part of SB-8 (§8).
- **Coverage of §4:**
  - independent references and conventions: C19, cosine phase;
  - resolution limits and overlapping components: canonical ρ and withheld detections;
  - non-coherent frequencies: exact rational phase reduction;
  - convergence: condition number, rank and refinement record;
  - mutation exposure: 11 of 11;
  - pre-registered criteria;
  - measurements kept separate from verdicts.
- **Stage A:** exact rational folding is retained and unchanged.
- **Not done:** 8.0.0 is not promoted. Stage C has not started; later stages are prepared through the M2.4–M2.6 plans.

## §5 M2.4–M2.6 (round 3; research references and pre-registration drafts, no production code)

Merged after verification (`docs/PARALLEL_PROGRAMME.md`, round 3):
- **Verification:** each branch was checked as adds-only plus declared edits. Tests were re-run on the merged tree,
  and every research script was re-run on the merged head with identical values (only runtimes and commits differ).
- **Contract questions:** 25 were decided, or marked open or owner, in `docs/MATHEMATICAL_CONTRACTS.md` under
  "Round-3 decisions".

| Item (checkpoint 17 §5) | Outcome |
|---|---|
| M2.4 conditioning limits | 12/12 claims verified with 0 bound violations. Certified ranges: Lagrange to N = 21; Farrow N ≤ 8 centred, ≤ 5 monomial. Thiran stability is now decided exactly (float roots misclassify N = 11, 12). Exact guards added to `kernels.py` |
| M2.4 failed checks | ZL-3, FD-4a and FD-5 are preserved unchanged |
| M2.4 FD and resampling references | 9 mock-converter cases; worst per-line error 7.9 × 10⁻⁴ of tolerance. New `reference/multirate.py` |
| M2.4 AC-RS-1…14 | `docs/M2_4_PREREGISTRATION.md`, **submitted for pre-registration review** (n = 2000 families; power stated; roots reserved) |
| M2.5 C2 | Cause **established** under rules committed before the run: onset echo at the lower band edge, and a second-order onset step × stimulus end truncation. Discretisation and FFT/regularisation were refuted. Round-2 C2 **stays failed**, files unchanged. No threshold was relaxed |
| M2.5 deconvolution limitations | L1–L6 derived and verified. Pre-set check **V1b failed** and stays failed; a post-hoc diagnostic (half-sample end time) is labelled and not adopted |
| M2.5 A1–A10 | `docs/M2_5_PREREGISTRATION.md`, **submitted for pre-registration review** |
| M2.6 covariance and uncertainty | `reference/estimators.py`: sandwich, exact residual law, d and ν, canonical ρ, Rice/delta intervals, CRB. Used for SB-3 and SB-4 |
| M2.6 effective dof | d = N − 2p + tr(M⁻¹SM⁻¹G); ν by Satterthwaite (χ²ᵥ quantile error ≤ 5.5 × 10⁻³ at N = 64). Coverage of the proposed rule is nominal in 15 cells. Rule: residual σ̂ only when the model is complete, the noise white, the design well conditioned and N − 2p ≥ 50 |
| M2.6 non-coherent window selection | Comparison of rectangular, Tukey, hann, Kaiser and Blackman–Harris: variance, bias separation, resolution. Recorded as evidence; the open item stays open |
| M2.6 confidence-interval limitations | Coverage when the CRB is used as an interval (0.80–0.89); coloured noise; low SNR (delta method valid from ρ ≥ 2.83, hence a minimum of 3.0); short-record bias not reproduced |
| M2.6 M1 estimator | Preserved and used read-only |
| Unapproved production methods | None integrated |

## §6 Later M2 workstreams (M2.7–M2.10)

**Not started.** Capacity went to the critical path (M2.2 baseline, Stage B) and to §7. This is consistent with "only
if resources allow" and with the instruction not to divert resources. No M3 work.

## §7 Local computing and CI budget

- **Music Production Mode guard:** `scripts/local/production_guard.py`, mandatory, fail-safe, with no disabling
  switch.
  - Active when any of these holds: the flag file exists; the variable is set; a music application is running; the
    process list cannot be read.
  - Refuses a workload, or stops it with its whole process tree (exit 75, nothing kept).
  - Runs workloads at low priority; on macOS it caps workers at the performance cores.
  - Memory budget: half of physical memory.
  - Tests: LAB-MPM-001…007 on all CI platforms.
- **Scaling benchmark, revision 2:** guarded, with a memory budget (skipped worker counts recorded) and the
  equivalence check across worker counts.
- **Guides:** `LOCAL_COMPUTE_ENVIRONMENT.md` §8 (MacBook Pro M2 Max, 96 GB) and §9 (Local/Cloud/Hybrid compatibility:
  entry points, exit codes, flag file and variable as the production-mode interface).
  - The machines are **not assumed configured**: there are readiness checklists to be confirmed on each machine.
  - "Music Production Mode" and the shared build infrastructure are not defined anywhere reachable from this work, so
    their interface is an **open item for the owner**.
- **No self-hosted runner.**
- **CI budget** (`docs/governance/CI_BUDGET.md`; the repository is private, so minutes are billed):
  - Estimated gross spend, 1–2 December: **$19.23**, from job timings; the billing record is not readable here. That
    exceeds the plan's included $12/$18, so the $60 additional budget has probably begun to be used. The owner was
    alerted during the work.
  - Consolidation: routine pushes run Linux only and are cancellable. Binding runs (`[evidence]`, `[full-ci]`,
    manual, pull request, `main`) keep the full matrix, comparison and evidence, and are never cancelled.
  - Acceptance coverage is unchanged; LAB-CIB-001…003 pin the policy.
  - Retrospective estimate under the new policy: $9.24 instead of $19.23.
  - Estimated cost of this checkpoint's binding run: about $0.5–0.9.
  - **Recommendation:** the owner sets the Actions spending limit for the additional amount to $60, which enforces the
    cap on GitHub's side. That is the owner's setting; it was not changed.

## §8 Governance and the final regression

- **Final regression on committed source:** clean checkout of `75954cb` (`results/checkpoint17/full_regression_75954cb.txt`):
  - pytest 2077 passed, 1 xfailed (F-M2.2-C1, strict);
  - validate-lab 152/152 PASS (146 existing + 6 LAB-LINE);
  - configuration, lock and licence checks: exit 0.
- **Binding CI:** run **46881590286** on `f820fa8` (evidence `5070d4a`).
  - Linux x64, macOS ARM64 and Windows x64 (CPython 3.13.17): 2077 passed and 1 xfailed each; validate-lab 152/152
    PASS.
  - Configuration-equivalence and M2.1-baseline regression steps pass.
  - Comparator compatible: 1402 checks, case verdicts identical, largest spread 0.0111 of tolerance.
- **Two earlier binding attempts failed.** Their evidence is kept.
  - Run 46874452029 on `c090b77`:
    - Windows: LAB-BL22R2-002 hashed the r1 manifest's checkout bytes, which have CRLF endings under git autocrlf.
      It now uses the manifests' LF-normalised rule and also checks a CRLF rendering on every platform.
    - macOS: LAB-MPM-006 found niceness 0.
  - Run 46878161358 on `fb72618`: macOS niceness was still 0 when read with `getpriority`. **This was a real defect in
    the guard:** the external chain `taskpolicy -c utility nice -n 10` did not lower priority on the macOS runner. The
    workload process now sets its own niceness (`745f0de`), and the test reports per-variant diagnostics if it fails
    again.
  - Validate-lab, including every LAB-LINE case, passed on all platforms in all three runs.
- **Cost of the three binding runs:** about $2.57 (estimate). December to date, estimated gross: $21.79
  (`results/ci/ci_usage_2026-12-02_1300.json`).
- **Immutable evidence:** preserved. The r1 and r2 baseline tests pass, and no historical accepted evidence was
  modified.
- **Standing constraints:** no main merge, promotion, acceptance tag or product integration. The tag object 2433ac4 has
  not been pushed. Hooks stayed enabled. No repository setting was changed.

## Decisions requested from the owner and independent review

1. Formal review of the M2.2 baseline revision 2 (acceptance remains the owner's).
2. Stage B: review of the evidence. Promotion of 8.0.0 is **not** requested.
3. Schema 3: decisions D1–D5.
4. Pre-registration review: M2.4 AC-RS-1…14 and M2.5 A1–A10 (α, n, SNRs, roots).
5. Contract items marked **[owner]** or **[open]** in the round-3 decisions.
6. CI: set the Actions spending limit; confirm the plan (Free or Pro) for budget tracking.
7. Local computing: the Music Production Mode and build-infrastructure interface, and confirmation of each machine's
   readiness checklist.
