# M2.6 CQ-25 to CQ-34 against the round 16 checkpoint 2 restrictions

| Item | Value |
|---|---|
| Authority | Round 16 CP2 direction s3 (`reviews/2026-12-10_22_…`, SHA-256 `d10de40b…`): "Review CQ-25–CQ-34 against these restrictions and submit any unresolved statistical questions individually" |
| Restrictions applied | R-1 accepted as a bounded reference-only library (OWNER-031 P4); every limitation, unsupported population and failed experiment kept; ν ≥ 50 and coverage tolerances never production gates; no device-class noise colours without evidence (declarations withheld by the owner) |
| Built on | `M2_6_ACCEPTANCE_DECISION_TABLE_R15.md` (rows), `M2_6_REVIEW_RESPONSES_R14.md` (facts) |
| New computation | none; no experiment was run or repeated |

## 1. Row-by-row check

| Row | Proposed (round 15) | Consistent with the restrictions? | Change made now | Open statistical question |
|---|---|---|---|---|
| CQ-25 | calibrated arcsin phase interval as the reference | yes: reference only; the gate keeps no phase interval below SNR 5.5 (LIM-104) | none | Q-1 |
| CQ-26 | close (E6-LP answered it) | yes: E6-LP's withheld cells and LIM-101 stay recorded | none | — |
| CQ-27 | "certified bound" as an exactness class | yes: a classification, no gate | none | Q-2 |
| CQ-28 | estimated scale certified under its model only | yes: Satterthwaite ν, residual-based and anisotropic scale stay **unsupported populations** | none | Q-3 |
| CQ-29 | imports unchanged | yes | none | — |
| CQ-30 | owner declares LP noise colour per device class; ratio 0.95 ± 0.005 | **resolved by the owner:** declarations withheld (P4). The 0.95 ± 0.005 ratio stays a provisional reference tolerance, not a gate. With nothing declared, `local_probe_declared_check` never licenses LP and the gate withholds (LIM-101) | row status: "declarations withheld (OWNER-031 P4)" | — |
| CQ-31 | slope test diagnostic only | yes: no withholding use; the post hoc 0.928 (one cell) stays recorded | none | Q-4 |
| CQ-32 | estimated-scale interval as a reference; ν ≥ 4 under its model; ν ≥ 50 provisional for any gate use | yes, with the R-M26 wording: ν ≥ 50 is **never** a production gate in this acceptance; any gate use is a new milestone with a preregistered Satterthwaite-ν experiment (none proposed) | wording only (this file) | Q-5 |
| CQ-33 | "converged with record" sufficient on the stated grids | yes: nothing claimed outside the grids | none | Q-6 |
| CQ-34 | shared `binomial_band` added once, in the next script that needs it | yes; not statistical | none | — |

No row conflicts with the restrictions. No row is promoted to a gate. CQ-26 (closed) and CQ-30 (owner) need nothing
from the reviewer; CQ-29 and CQ-34 are engineering only.

## 2. Unresolved statistical questions for the reviewer (one decision each)

**Q-1 (CQ-25). Over-coverage of the reference phase interval.** At nominal 0.95 the calibrated arcsin interval
(q = 2.2668) covers 0.9765–0.9805 at every SNR tested, about ×1.157 wider than the delta interval. Is this
conservative interval acceptable *as the reference* a future phase claim is checked against, or should the reference
be recalibrated toward nominal coverage before any gate revision cites it? (Recommendation: accept as conservative;
recalibration only inside a reviewed gate revision.)

**Q-2 (CQ-27). "Certified bound" as an exactness class.** Each function cites its proof, and numerical parts carry a
`ConvergenceRecord`. Does the reviewer confirm the class as defined in `MATHEMATICAL_CONTRACTS.md` (C10)? (Recommendation:
confirm.)

**Q-3 (CQ-28). Scope of the estimated-scale certification.** Certified by proof for an independent χ²_ν scale and an
isotropic block with known ν; E6-T2 coverage ≥ 0.95 within 0.007 in all 48 cells (ν = 4–100). Satterthwaite ν,
residual-based scale and anisotropic blocks, which are the gate's real conditions, are untested. Does the reviewer
agree the certification scope is exactly the stated model, with the three conditions recorded as unsupported
populations? (Recommendation: agree.)

**Q-4 (CQ-31). Slope test.** It rejected 48 % of records in one allowed cell, and the kept records covered 0.928
(post hoc, one cell). Does the reviewer confirm it stays diagnostic only, with any withholding use requiring a
preregistered conditional-coverage experiment? (Recommendation: confirm; no experiment proposed.)

**Q-5 (CQ-32). Minimum ν.** ν ≥ 4 is the reference's validity under its model. ν ≥ 50 is provisional and not
derived: at ν = 50 and ρ = 3 the interval is the whole circle in 20 % of trials. Does the reviewer accept ν ≥ 4 as the
reference-only floor, and record ν ≥ 50 as a provisional note with no gate status until a preregistered
Satterthwaite-ν experiment exists? (Recommendation: yes.)

**Q-6 (CQ-33). "Converged with record".** Agreement with SciPy-based verdicts is 10⁻⁹ or better on the stated grids,
with no certification and no claim outside them. Is this sufficient for the reference distribution functions?
(Recommendation: sufficient on the stated grids.)

None of these questions blocks R-1's acceptance, which the owner has given within the restrictions above.

## 3. Reviewer decisions (round 16 CP3 direction s3, `CP3_DECISIONS_R16.md` R3-Q1..R3-Q6)

| Q | Decision | Recorded consequence |
|---|---|---|
| Q-1 | Calibrated arcsin interval accepted as a conservative reference | Observed coverage 0.9765–0.9805 at nominal 0.95 and width ×1.157 the delta interval stay documented. Nominal 95 % is not evidence of exact 95 % coverage. Recalibration for any production gate needs a separate reviewed proposal |
| Q-2 | Certified-bound exactness class supported | Only where the proof covers the declared assumptions, numerical error is bounded and the `ConvergenceRecord` is kept; no certification outside the proven domain |
| Q-3 | Certification restricted to the independent χ²_ν scale and isotropic block with known ν | Satterthwaite ν, residual-based scale and anisotropic blocks remain unsupported populations; no extrapolation |
| Q-4 | Slope test diagnostic only | Never withholds or approves measurements; withholding use needs a preregistered conditional-coverage validation; the post-hoc 0.928 under-coverage finding is kept |
| Q-5 | ν ≥ 4 is the reference-only validity floor under the stated model | ν ≥ 50 stays a provisional research note, neither derived nor binding; no production gate |
| Q-6 | Convergence-record classification accepted within the tested grids | SciPy agreement (10⁻⁹ or better) is supporting validation, not proof or certification; no claim beyond the evaluated grids |

These decisions authorise no further statistical experiment and no production gate change. R-1 remains a bounded
reference-only library (OWNER-031 P4); it is not reopened.
