# M2.6 reference library: acceptance decision table (round 15)

| | |
|---|---|
| Authority | TASK.md round 15, section 13 |
| Status | **For the independent reviewer, then the owner. Nothing is accepted or integrated.** Reference-only status is kept. No production integration and no automatic acceptance |
| Built on | `M2_6_REVIEW_RESPONSES_R14.md` (R-1, CQ-25 to CQ-34), `M2_6_ACCEPTANCE_PACKAGE.md` |
| Checked this round | GitHub's compare of `84f496b` (where the package entered this branch) with `b0ed88f` (round 15's start): 26 commits, 68 files, **none** under `src/dsp_lab/reference/`, `scripts/research/m2_6/`, the M2.6 tests or the catalogue. Round 15 changes none of them either. The 283 tests were not re-run (untouched) |

## 1. Decision table

| Item | Supported requirement | Provisional threshold | Remaining scientific limitation | Reviewer decides | Owner decides |
|---|---|---|---|---|---|
| **R-1** accept as a reference library | Bounded reference library, scope "offered" only (package s1); 283 deterministic tests pass on three platforms (CI 48420391273); read-only checks A1-A5 PASS; E5-P, E6-LP, E6-T2 PASS; **E6-T FAIL kept** | — | Oscillator / wavetable analyser **not** accepted; no production use; LP not licensed by the record | Recommendation | **Final acceptance** |
| **CQ-25** phase interval (known scale) | Calibrated arcsin interval (q = 2.2668) as **the reference** a future phase claim is checked against: coverage 0.9765-0.9805 at every SNR tested, width × 1.157 | — | The "floor at ρ̂ ≥ 1.1" variant is invalid below its floor; the gate keeps no phase interval below SNR 5.5 (LIM-104) | Adopt as reference | — |
| **CQ-26** LP experiment | Answered by E6-LP (preregistered, run once, A1-A4 PASS; 16 of 24 cells allowed, 8 withheld as predicted) | Calibration ratio 0.95 ± 0.005 (set in CQ-30) | LIM-101: the gate withholds under coloured noise | Close | — |
| **CQ-27** "certified bound" as an exactness class | Accepted by the integration authority subject to review; each function cites its proof; numerical parts carry a `ConvergenceRecord` | — | — | Confirm | — |
| **CQ-28** estimated scale | Certified by proof under its model (independent χ²_ν scale, isotropic block, known ν); E6-T2: coverage ≥ 0.95 within 0.007 in all 48 cells, ν = 4-100 | — | **Not certified, not tested:** Satterthwaite ν, residual-based scale, anisotropic block: the gate's real conditions (LIM-104) | Agree the scope | — |
| **CQ-29** imports between modules | Keep as delivered (functions in `estimators.py`, re-exported) | — | — | No change | — |
| **CQ-30** who declares the LP noise colour | The owner, per device class, in a versioned lab-case configuration, checked by `local_probe_declared_check` | 0.95 ± 0.005 | Until declared, the gate withholds (LIM-101) | — | **The declaration** |
| **CQ-31** record slope test | Diagnostic only | — | Rejected 48 % of records in one allowed cell, kept ones covered 0.928 (post hoc, one cell); any withholding use needs a preregistered conditional-coverage experiment (not proposed) | Confirm | — |
| **CQ-32** estimated-scale reference; minimum ν | `calibrated_phase_ci_estimated_scale` as the reference (not a gate rule); ν ≥ 4 under its model | **ν ≥ 50 for any gate use: provisional, not derived** | Satterthwaite ν needs a preregistered test before gate use; at ν = 50 the interval is the whole circle in 20 % of trials at ρ = 3 | Adopt as reference; note the floor as provisional | — |
| **CQ-33** "converged with record" | Sufficient for checking SciPy-based verdicts on the stated grids (agreement 10⁻⁹ or better) | — | Not certified; nothing claimed outside the grids | Confirm | — |
| **CQ-34** shared `binomial_band` | Add once, in the next round that writes a new band-based script; committed evidence scripts are not rewired | — | — | No change now. Round 15 wrote no new band copy: `e_t2_final_r15.py` reuses round 14's | — |

## 2. Summary

- **Supported now (pending review):** R-1 as a bounded reference library; CQ-25 and CQ-32 as references only; CQ-26
  closed; CQ-27 and CQ-33 confirmed; CQ-29, CQ-31 and CQ-34 unchanged.
- **Provisional thresholds:** ν ≥ 50 for any future gate use (CQ-32); the LP calibration ratio 0.95 ± 0.005 (CQ-30).
- **Scientific limitations that stay:** LIM-101 (coloured noise), LIM-104 (phase below SNR 5.5 and estimated-scale
  conditions), E6-T failed and kept, the oscillator / wavetable analyser unimplemented and unaccepted.
- **Outstanding reviewer decisions:** every row marked above.
- **Outstanding owner decisions:** R-1's final acceptance; the CQ-30 colour declaration.
