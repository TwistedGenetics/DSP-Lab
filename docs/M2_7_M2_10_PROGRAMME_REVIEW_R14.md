# M2.7 to M2.10: review of the remaining requirements against the approved programme (round 14)

| | |
|---|---|
| Authority | TASK.md round 14, section 15: review the remaining M2.7–M2.10 requirements against the existing approved programme. Identify dependencies on earlier M2 acceptance decisions, work that can safely proceed independently, outstanding scientific specifications, required validation evidence and opportunities to avoid duplicated research. "Do not invent additional milestones or expand programme scope. Prioritise completing existing scientific acceptance work" |
| Status | **Review only.** No milestone, scope, plan, contract, configuration or code is changed. Nothing is authorised by this note |
| Sources | `docs/M2_IMPLEMENTATION_PLAN.md` §8 (roadmap and stage gate); `docs/M2_7_M2_10_RESEARCH_INDEX.md`; the four research plans (sections 6 to 10 of each); `docs/IMPLEMENTATION_ROADMAP.md`; `docs/PARALLEL_PROGRAMME.md` (rounds 5 to 9); OWNER-016; STATUS.md |
| Labels | **[fact]** stated in the sources · **[inf]** this review's reading · **[rec]** recommendation, not adopted |

## 1. Where M2.7 to M2.10 stand

- **Authorised [fact]:** bounded research and specification only (checkpoint 18 §7, continued by checkpoint 19). "Do
  not divert resources from the critical production and acceptance path."
  - Each M2 stage needs its own authorisation (M2 plan §8).
  - No M2.7 to M2.10 implementation is authorised.
- **Delivered [fact]:** round 1 only (`3c126c7`, merged as `2f378a4`, per `docs/PARALLEL_PROGRAMME.md`; neither commit
  is in this branch's squashed history):
  - four research plans and the index;
  - four verification scripts V7-1, V8-1, V9-1 and V10-1, each run once;
  - two roots spent: 6578885290113052349 and 7532007681253041688.
  - Round 2 was started in round 5, stopped by the usage limit, and never resumed. Nothing was committed.
- **Not delivered:** any code under `src/`, any lab case, any contract change, any pre-registration.

## 2. Dependencies on earlier M2 acceptance decisions

State of each earlier stage (STATUS.md; round-13 report):
- M2.1 accepted.
- M2.2 revision 2 awaits the owner.
- M2.3 claim-scope questions open; revision 1 stays the default.
- M2.4: E-T2 not run; AC-RS-7 UNEVALUATED.
- M2.5: Revision 5 decisions D1 to D8 open.
- M2.6: R-1 open.

| Stage | Needs (plan §9 or §10) | Earlier decision it waits on | Blocking? [inf] |
|---|---|---|---|
| M2.7 | M2.1 transfer, Welch G, coherence; M2.4 fractional-delay fixtures and `reference/kernels.py`; M2.10 derived thresholds | none for the deterministic part (M2.1 accepted; `reference/kernels.py` exists). M2.4 fixtures are unaccepted production increments, so F7-05 must use the reference kernel, not the production one | **least blocked** |
| M2.8 | M2.3 line amplitude at the stimulus frequency (C19); M2.5 harmonic analysis; M2.7 linking metrics; M2.10 thresholds | **M2.3:** cell scope and conditional aggregates decide what a "gain at f" claim may state. **M2.5:** Revision 5 | static-curve closed forms no; any stated uncertainty yes |
| M2.9 | M2.1 IR; M2.2 arrivals and trust; M2.4 kernels for modulated delays; M2.6 Jacobi–Anger references; M2.7 coherence; M2.10 capture-length and PNR rules | **M2.2:** owner acceptance. **M2.6:** R-1 (`series.py` as an accepted reference). M2.7 coherence definition | EDC and decay closed forms no; early reflections and modulation yes |
| M2.10 | everything earlier: C19 covariance and ν; LIM-101; M2.4–M2.6 criteria as inputs; M2.7–M2.9 bias laws | **M2.3** (C19 scope, white-noise claims); **M2.6** CQ-28 and CQ-30 (scale and dof, colour declaration); **owner Q10-4** (target accuracies) | a staged start (M1 + M2.1 + C19) is possible; derived thresholds wait on Q10-4 |

**Inconsistency to resolve [fact].** The M2 plan's row for M2.10 says "depends on all earlier stages". The M2.10
research plan proposes a staged authorisation. That is a reviewer and owner decision, not a new milestone.

## 3. Work that can safely proceed independently (no production change, no acceptance decision needed)

[rec] Low cost, specification only, in this order:
1. **Contract questions.** The integration authority decides Q7-1 to Q7-4, Q8-1, Q8-2, Q9-1 and Q9-2 (field names,
   index order, M/S scaling, codes). These are conventions, and they are independent of M2.3 to M2.6.
2. **Owner inputs** that block derivations later:
   - Q10-4: target accuracies, coverage criteria and the coverage deficit δ per profile;
   - R8-1: one house attack-time convention per profile;
   - R7-4: perceptual width out of scope (the plan's default);
   - R9-1: whether ISO 3382-1 / IEC 61260-1 conformance is wanted (licensed copies needed).
3. **Source confirmation** of the 13 "Unconfirmed" citations (index), where an open copy exists. No standard text is
   assumed.

**Not proposed now** [rec]:
- any M2.7 to M2.10 code, fixture module, lab case or pre-registration;
- the round-2 research that was never resumed.
TASK.md s. 15 puts the existing acceptance work first (section 6).

**Once a stage is authorised** [inf]: M2.7's deterministic fixtures (F7-01 to F7-05, F7-07 to F7-13, F7-16) and
M2.8's static-curve fixtures (F8-01 to F8-04) depend only on accepted M1 and M2.1. M2.9's exact-decay fixtures (F9-01,
F9-02, F9-05, F9-06) depend only on M2.1. These are the parts least exposed to open M2.3 to M2.6 decisions.

## 4. Outstanding scientific specifications (from each plan's sections 6 and 8)

| Stage | Open specification | Needs |
|---|---|---|
| M2.7 | effective-N model for the ρ interval under autocorrelation; null law of γ̂² with overlapped segments (needs ν_eff, V10-1); family-wise rule across bins; M/S scaling (1/2 against 1/√2); crosstalk reference (AES17 unconfirmed) | pre-registered coverage and false-positive studies on held-out roots |
| M2.8 | coverage of fitted T, R, W, τ (C18 covariance); α, n and roots for the "knee present", "linked", "program-dependent release" and "lookahead" decisions; crossing-time interpolation rule (an M2.10 resolution component); periodic-state reference for detector ripple (R8-2); fixed point for feedback compressors (R8-3) | pre-registration; owner convention R8-1 |
| M2.9 | decay-time variance for noise-like tails (Polack model); choice of noise-compensation method by a pre-registered bias/variance study; instability false-alarm and miss rates; standard texts (R9-1); streaming EDC for very long tails (R9-3, runtime policy) | pre-registration; owner R9-1 |
| M2.10 | budget record (Q10-1); per-family coverage studies sized by δ; dependence of windowed bins; multiplicity; coloured-noise dof (LIM-101) | owner Q10-4; M2.3 and M2.6 decisions |

## 5. Required validation evidence (as already specified; nothing added)

- **Per stage (each plan §7, "proposed, not adopted"):**
  - deterministic fixtures within a-priori numerical bounds;
  - every defect fixture rejected by its named case, and every characteristic fixture characterised without a defect
    class (Heritage policy);
  - a named mutation exposed for each estimator and convention;
  - statistical criteria pre-registered and evaluated once on held-out label-derived roots;
  - earlier results and the default configuration unchanged;
  - identical verdicts on the three CI platforms.
- **Stage gate (M2 plan §8):**
  - stage plan update, then reviewable commits;
  - local tests, then a three-platform `[evidence]` CI run and a cross-platform comparison;
  - a completion report, then independent review, then the owner's authorisation of the next stage.
- **M2.10 specifically:**
  - no interval without a validated model (C8);
  - every `budget` record backed by a pre-registered coverage study in its domain;
  - thresholds changed only in new configuration versions with owner approval (C11).
  - LIM-40 stays open until then (OWNER-016).

## 6. Avoiding duplicated research

| Topic | Already exists | [rec] for M2.7 to M2.10 |
|---|---|---|
| Multiplicity across bins and tests | C19 union bound; the M2.4 Bonferroni gate and the E-T2 per-family analysis (`M2_4_E_T2_CLARIFICATIONS_R14.md`) | one documented rule (union bound or Holm) cited by M2.7, M2.8 and M2.10; no new derivation |
| Detection limits | M2.2 threshold; gate minimum detectable level (LIM-86); C19 F-test; M2.4 trusted gate | Q10-3: one vocabulary (`decision_threshold`, `detection_limit`); no new detector |
| Degrees of freedom | M2.6 Satterthwaite ν and residual law (`reference/estimators.py`); V10-1 ν_eff for Welch | reuse the M2.6 reference functions once R-1 is decided; M2.7 coherence significance uses V10-1's ν_eff |
| Coloured noise | M2.6 LP and E6-LP; CQ-30 (who declares); M2.3 white-noise-conditional claims | one coloured-noise line of work (LIM-101). No separate M2.10 study before CQ-30 and the M2.3 decision |
| Binomial intervals and bands | `reference/distributions.py` `clopper_pearson`; 11 script copies; four band copies (CQ-34) | coverage studies use the shared helpers; add `binomial_band` once (CQ-34) |
| Sideband and kernel references | M2.6 `series.py` (FM/PM, Jacobi–Anger); M2.4 `reference/kernels.py`; M2.5 `nonlinear_lines.py` | M2.9 modulation and modulated delays, and M2.8 gain-modulation distortion, reuse them; no new references |
| Coherence and cross-spectra | M2.1 Welch G and coherence | M2.7 reuses it per path; M2.9 stereo decay reuses M2.7's definition (plans already say so) |
| Completed verification | V7-1 to V10-1, one run each, results committed | not repeated; their spent roots never reused as evidence |

## 7. Priority (existing acceptance work first; no new milestone)

1. Close the open acceptance decisions that M2.8 to M2.10 depend on:
   - M2.2 owner acceptance;
   - M2.3 claim scope (`M2_3_CLAIM_SCOPE_REVIEW_RESPONSES_R14.md`);
   - M2.4 E-T2 approval and run (`M2_4_E_T2_CLARIFICATIONS_R14.md`);
   - M2.5 D1 to D8;
   - M2.6 R-1 and CQ-25 to CQ-34 (`M2_6_REVIEW_RESPONSES_R14.md`).
2. In parallel, at no compute cost: the contract questions and owner inputs of section 3.
3. Then, if the reviewer and owner authorise a stage:
   - M2.7 has the fewest open dependencies;
   - M2.10 can start staged with M1 and M2.1 budgets.
   Effort ranges stay as in the index (planning ranges, not commitments).

## 8. Not covered

- No plan was re-derived and no verification script was re-run.
- The original M2.6 milestone scope (oscillator and wavetable analyser) stays unimplemented and unauthorised (M2.6
  package section 1). It is not reassigned here.
