# Critical review of C21 and CQ-R4-2 (M2.5 round 5, checkpoint 19 §7)

**Status: review for the integration authority; no contract text is changed here.** Evidence:
`results/research/m2_5/round5_recommendations.json` (keys `C21`, `alias`), script
`scripts/research/m2_5/round5_recommendations.py`; rules `results/research/m2_5/round5_preregistration.md`.
The original V1b and C2 checks stay FAILED.

## 1. C21: midpoint end time (ns − ½)/fs

**Independent derivation.** For a constant normalised frequency Ω (0 < Ω < 2π), the geometric series gives

  Σ_{n=0}^{ns−1} e^{jΩn} = (e^{jΩ·ns} − 1)/(e^{jΩ} − 1) = [e^{jΩ(ns−½)} − e^{−jΩ/2}] / (2j sin(Ω/2))
            = [(Ω/2)/sin(Ω/2)] · ∫_{−½}^{ns−½} e^{jΩt} dt.

So the sampled sum **is** the continuous integral over [−½, ns − ½], times (Ω/2)/sin(Ω/2). The end term has the phase
of the midpoint ns − ½ and magnitude 1/(2 sin(Ω/2)). The factor is the sum of the alias images of the continuous
endpoint term: Σ_m (−1)^m/(Ω − 2πm) = 1/(2 sin(Ω/2)). This agrees with C21 and with the "exact discrete tail factor".

**Findings.**
1. **C21 names only the end.** The same identity moves the *start* to −½/fs. A model that shifts the end and keeps
   the start at 0 is inconsistent by Ω/2 in the start term's phase. It did not matter in V1b-R1 (faded start); it
   will for an unfaded start. Recommended wording: "a sampled record of ns samples occupies [−½, ns − ½]/fs".
2. **The ns/fs convention errs in phase by Ω/2**, which is 0.03 rad at a frequency offset of 0.01 fs but 0.79 rad at
   0.25 fs; the magnitude factor is 1.0002 and 1.11 there, 1.43 at 0.45 fs. This explains why V1b-R1 saw swings of
   2–3.3 under the ns convention and why "optional" is only safe below about 0.1 fs offset (factor ≤ 1.017).
   **Recommended: make the discrete factor normative above 0.1 fs**, or state the resulting error.
3. **It is a first-order endpoint statement.** For a chirp φ(n) with rate β = φ″, expanding about u = ns − ½ gives the
   relative correction −jβ(1 + cos²(Ω/2))/(8 sin²(Ω/2)) (→ −jβ/Ω² for small Ω). It is in quadrature, so it is a
   first-order *phase* and second-order *magnitude* error. **This correction is derived, not verified**: the
   pre-registered numerical check R5-C21-b was **not run** (scope narrowed).
4. **Limits of validity.** C21 does not hold, or says nothing, when: (i) Ω → 0 or 2π (a stationary point, or an alias
   of one, at the end: the factor diverges; note Ω = 2π(f_T + f)/fs can approach 2π for the sum term);
   (ii) |β|/(4 sin²(Ω/2)) is not small (fast chirp against the offset); (iii) the envelope is zero at the end (full
   fade: the leading term vanishes and the next order, untested S2, governs); (iv) non-uniform or resampled time
   bases. Evidence so far covers 98 points with measured/model 0.970–1.040, one sweep family.

**Check R5-C21-a (identity at β = 0, criterion 1 × 10⁻⁹ of the end term): REFUTED by its own criterion** — largest
deviation 7.9 × 10⁻⁹ over Ω ∈ [0.02, 6.2], ns up to 65536. The identity is algebraic, so the excess is numerical.
*Post hoc, untested:* the size matches the rounding of the argument Ω·n (≈ 4 × 10⁻¹¹ rad at n = 65536, accumulated
over √N terms ≈ 10⁻⁸). The check stays recorded as failed; a re-check would need a new rule with exact phase
reduction. The round-4 identity test (`test_sampled_tail_has_midpoint_phase_and_x_over_sin_x_magnitude`) is
unaffected.

## 2. CQ-R4-2: direct-sum sampled DFT as the binding reference for kink and jump fixtures

**Independent derivation of the alias bound.** With gcd(c, N) = 1 the samples g(A cos(2πcn/N + φ)) visit N equispaced
points of one period, so the DFT bin of order k is c_k + Σ_{m≥1}(c_{mN+k} + conj(c_{mN−k})). Since |c_j| = |b_j| for
every φ, the error is at most Σ_m(|b_{mN+k}| + |b_{mN−k}|) ≤ (V/π)Σ_m[(mN+k)⁻² + (mN−k)⁻²] for a kink: the
function's bound. For a jump |b_j| ≤ V/(πj) is not summable, and the bound must come from Koksma's inequality, O(1/N).

**Counter-example search (R5-ALIAS-a): none found; the bound HOLDS.** Clips: 4 fixtures × N ∈ {256 … 16384} ×
c ∈ {37, 101, 1001} × 2 phases, worst measured/bound 0.47. Quantisers (8 and 12 bit): worst 0.018, so the Koksma
bound is 50 to 1000 times loose.

**Findings.**
1. **Sound, with a narrower meaning than "reference".** On a coherent record the rectangular least-squares estimate
   *is* the DFT bin. The binding check therefore verifies the estimator's algebra, scaling, folding and conjugation
   against an independent algorithm; it does not verify the nonlinearity. That is acceptable (the fixture applies
   the nonlinearity) but it should be stated.
2. **Shared input.** Both sides use the sampled waveform. A fixture-generator error is seen only by the closed-form
   cross-check, at resolution α_k. For clips this is adequate: a clip level wrong by 10⁻⁶ is 71 α_k at N = 2¹⁴.
   **For quantisers it is not**: mid-rise in place of mid-tread changes lines by at most 0.22 α_k (N = 2¹⁴) and
   0.01 α_k (N = 2¹⁰) and is **undetected in all 16 cases**. Recommended: the reference builds the staircase output
   by its own routine from the stored stimulus samples and compares it **sample by sample** with the fixture
   (levels are exactly representable), before any line is computed.
3. **Threshold proximity.** The reference must take the *stored* stimulus samples, not recompute cos, or a sample
   within rounding of a threshold flips a level. Smallest distances found: 1.9 × 10⁻⁸ (12 bit), above the 10⁻⁹ guard
   but only by a factor 19; the guard must be checked per capture, as pre-registered.
4. **ε_ref of the direct sum** is not yet declared. Recommended value and measurement: recommendations §2(f)
   (3 × 10⁻¹⁵|c₁| a priori with an exactly rounded sum; 6.6 × 10⁻¹⁷ measured against `folding.dft_line`).
5. **Limits.** gcd(c, N) = 1 (otherwise only N/gcd points are visited and the bound must use that number);
   coherent records only; memoryless g; the alias bound as a P13 reference bound makes every clip and quantiser
   closed-form line `reference_limited`, as intended.
