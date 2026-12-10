# M2.6 reference library: responses to R-1 and CQ-25 to CQ-34 (round 14)

| | |
|---|---|
| Authority | TASK.md round 14, section 14: "Prepare concise responses to outstanding review items R-1 and CQ-25 through CQ-34. Preserve reference-only status. Do not integrate these algorithms into production products or change their acceptance status without review and approval" |
| Status | **Responses for the independent reviewer, then the owner. Nothing is accepted, adopted or integrated.** M2.6 stays a reference library, unaccepted. No file of the library, its tests, scripts or results is changed. No experiment, root or seed |
| Answers | `docs/M2_6_ACCEPTANCE_PACKAGE.md` section 7; the CQ texts are in `docs/M2_6_IMPLEMENTATION_PLAN.md` (CQ-25 to CQ-28 in §5.8, CQ-29 to CQ-34 in §6.9) |
| Checked this round | `git diff 84f496b HEAD` (84f496b is where the package entered this branch) is empty for `src/dsp_lab/reference/`, the catalogue, the eight M2.6 test files and `scripts/research/m2_6/`. The deliverables are therefore unchanged since the package. The 283 tests were **not** re-run (untouched) |
| Labels | **[fact]** committed evidence · **[rec]** engineering recommendation, not adopted · **[open]** needs a reviewer or owner decision |

## R-1. Accept M2.6 as a reference library?

- **[rec] Accept, with these conditions:**
  - scope: package section 1, "offered" only;
  - the limits of section 5 attached;
  - E6-T kept as failed;
  - no production integration;
  - the oscillator/wavetable analyser explicitly not accepted.
- **Evidence [fact]:**
  - 283 deterministic tests pass, locally and on three platforms (CI 48420391273);
  - read-only check A1 to A5 PASS;
  - four exploratory experiments, each run once: E5-P PASS, E6-LP PASS, E6-T **FAIL** (kept), E6-T2 PASS;
  - 10 spent roots, none reserved.
- **What acceptance would not do:**
  - wire any function into `analysis/`, `runner/line_gate.py` or a lab verdict;
  - switch the gate from revision 1;
  - license LP;
  - change any product.
- **[open]** Reviewer recommendation, then the owner's decision (package section 9). The integrator records it.

## CQ-25. Phase interval for a later `lines.py` revision (known scale)

- **[fact] E5-P:**
  - the delta interval under-covers below SNR 5.5 (0.882 at 1.5);
  - the calibrated arcsin interval (q = 2.2668) covers 0.9765 to 0.9805 at every SNR tested (predicted 0.976 to 0.977);
  - its width is × 1.157.
- **[rec]**
  - Adopt the calibrated arcsin interval as **the reference** that a future phase claim is checked against.
  - Do not adopt the "floor at ρ̂ ≥ 1.1" variant: it is not valid below its floor.
  - Until a gate revision is reviewed, the gate keeps today's rule: no phase interval below 5.5, at best `approximate`
    (LIM-104).
  - Production adoption is a gate revision with its own review.

## CQ-26. Pre-registered LP experiment before any production use

- **[fact]** Done in round 6: E6-LP, pre-registered and run once, A1 to A4 PASS.
  - 16 of 24 cells allowed (coverage 0.9435 to 0.9600).
  - 8 withheld, as predicted (worst 0.623).
  - Post hoc: the record's own tests do not license LP. Decision recorded (contracts, "Round-7 decisions"): LP is licensed
    only by a declared colour checked with `local_probe_declared_check`.
- **[rec]** Close CQ-26 as answered. Its remaining parts are CQ-30 (who declares) and CQ-31 (the slope test). The
  tolerance on the calibration ratio is set in CQ-30 (0.95 ± 0.005).
- LIM-101 stands: the gate withholds under coloured noise.

## CQ-27. "Certified bound" by a proved inequality as an exactness class

- **[fact]** Accepted by the integration authority, subject to independent review: `docs/MATHEMATICAL_CONTRACTS.md`
  "Round-6 decisions", "accepted as an exactness class, with the proof cited".
- It is used by:
  - `calibrated_phase_ci` and `conditional_phase_ci`;
  - the estimated-scale interval (catalogue S39).
- **[rec]** Reviewer confirmation only. Each such function must cite its proof in the docstring, and its numerical
  parts carry a `ConvergenceRecord` (as delivered).

## CQ-28. With an estimated scale, no phase interval is certified

- **Answered for the model of the proof.** `calibrated_phase_ci_estimated_scale` is certified by proof (plan §6.3a)
  under three assumptions [fact]:
  - an independent χ²_ν scale;
  - an isotropic block;
  - a known ν.
- Empirically [fact]:
  - E6-T T1 to T3 met (12 cells);
  - E6-T2 U1 and U2 PASS: coverage ≥ 0.95 within 0.007 in all 48 cells, ν = 4 to 100, ρ = 0 to 8 (worst 0.9475 at
    ν = 8, ρ = 0).
- **[open], not certified and not tested:**
  - a Satterthwaite ν;
  - a residual-based scale (not independent of the estimate);
  - an anisotropic block.
  These are the gate's real conditions. LIM-104 stands.

## CQ-29. Allow `estimators.py` to import `distributions.py`?

- **[rec]** Keep the code as delivered. The functions live in `estimators.py` and are re-exported by
  `distributions.py`. No behaviour depends on the layout. Widening the guard test is a code change: do it only when
  a code round needs it.

## CQ-30. Who declares the worst-case noise colour that licenses LP, and where?

- **[rec]**
  - **The owner** declares it, per device class.
  - It is recorded in the lab-case configuration (a new, versioned configuration with owner approval; C11).
  - It is checked with `local_probe_declared_check` at tolerance 0.95 ± 0.005.
  - Until a declaration exists, the gate withholds (LIM-101).
- **[open]** Owner decision. No configuration is changed here.

## CQ-31. Keep the record slope test as a withholding test?

- **[fact]** In one allowed cell it rejected 48 % of records, and the kept ones covered 0.928 (post hoc, one cell).
- **[rec]**
  - Diagnostic only. No production use as a withholding test.
  - Any use as a licence or withholding rule needs a pre-registered conditional-coverage experiment first. That is
    not authorised this round, and not proposed for it.

## CQ-32. Adopt `calibrated_phase_ci_estimated_scale` as the estimated-scale reference; minimum ν

- **[rec]** Adopt it as **the reference**, not as a gate rule.
- **Minimum ν:**
  - **As a reference under its model:** ν ≥ 4, the smallest ν tested in E6-T2, all cells ≥ 0.95 within 0.007 [fact].
  - **For gate use with a Satterthwaite ν:** no minimum can be certified from current evidence (CQ-28).
  - Provisional engineering floor: **ν ≥ 50**, the gate's range, where E6-T2 gives 0.9494 to 0.9501 at ρ = 0 with an
    exact χ²_ν scale. It is labelled provisional and is not derived. A pre-registered test with a Satterthwaite ν
    would be needed before any gate use.
- **Cost of the interval [fact]:** at ν = 50 it is the whole circle in 20 % of trials at ρ = 3 and 3.6 % at ρ = 4.

## CQ-33. Is "converged with record" sufficient for the distribution functions?

- **[rec] Yes, for checking SciPy-based verdicts on the stated grids.**
  - Agreement is 10⁻⁹ or better there [fact].
  - Every verdict that relies on them states the grid.
  - Outside the grids nothing is claimed.
- **[fact]** They are not certified. An enclosure property recalled from memory was false for b < 1 and was withdrawn
  before the first commit.

## CQ-34. A shared `binomial_band` helper?

- **[fact]** Four script-local copies of a central binomial band now exist:
  - `scripts/m2_4/trusted_gate_power.py`;
  - `scripts/m2_4/e_t2_design_check.py`;
  - `scripts/research/m2_4/round5_statistics_review.py`;
  - `scripts/m2_4/e_t2_power_r14.py`, this round.
  The last is deliberately independent for E-T2 cross-checks. Each is tested against SciPy.
- **[rec]** Add the helper (quantile form) in the next round that writes a new band-based script. Do not rewire
  committed evidence scripts: their results are committed evidence.

## Summary for the reviewer

| Item | Response | Who decides |
|---|---|---|
| R-1 | accept as a bounded reference library | reviewer, then owner |
| CQ-25, CQ-32 | adopt as references only; gate unchanged; provisional ν ≥ 50 floor, not certified | reviewer |
| CQ-26 | close: answered by E6-LP | reviewer |
| CQ-27 | confirm the integration authority's acceptance | reviewer |
| CQ-28 | answered for the model of the proof; open for Satterthwaite ν, residual scale, anisotropy | reviewer |
| CQ-29, CQ-34 | no change now | reviewer |
| CQ-30 | owner declares colour per device class in configuration | owner |
| CQ-31 | diagnostic only | reviewer |
| CQ-33 | sufficient on stated grids | reviewer |

Reference-only status is unchanged. No algorithm is integrated into any product or production path.
