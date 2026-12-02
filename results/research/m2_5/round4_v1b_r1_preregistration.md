# M2.5 round 4: pre-registration of V1b-R1 (half-sample end time) and the competing explanation K1

Status: **pre-registered, not yet run.** This file is committed before the experiment script
`scripts/research/m2_5/round4_v1b_r1.py` exists and before any deconvolution of a round-4 condition. The only round-4
computation made before this commit is the analytic design script `scripts/research/m2_5/round4_v1b_r1_design.py`
(commit `bd901ff`), whose output `results/research/m2_5/round4_v1b_r1_design.json` is committed with this file. It
evaluates end times, end frequencies and end phases only: no stimulus FFT, no deconvolution and no measured value.

Authority: independent engineering checkpoint 18, §5 ("Investigate V1b without retrospectively changing its
criterion"), `docs/governance/reviews/2026-12-02_18_CONTINUED_ACCELERATED_PARALLEL_DEVELOPMENT.txt`;
`docs/MATHEMATICAL_CONTRACTS.md`, round-3 decisions, Sweeps: CQ-R3-5 "may be adopted only after a pre-registered
re-check".

## 0. What is fixed and what is not

- **V1b stays FAILED.** Its criterion (every flat-band S1 point: measured/P(k, j) within [1/1.5, 1.5], P with the end
  at ns/fs), its value (0.616 at f₂ = 6 kHz) and its label are not changed or re-evaluated.
  `scripts/research/m2_5/round3_sweep_limits.py` and `results/research/m2_5/round3_sweep_limits.json` stay
  byte-identical; the script checks their SHA-256 before and after its run (values in §6).
- The question here is new and has a new name, **V1b-R1**: does the half-sample end-time hypothesis H-mid predict the
  H-END leakage on conditions that were not used in round 3? A competing explanation, **K1**, is tested with its own
  rule on the same run.
- **Provenance.** H-mid was formed post hoc from the round-3 V1b data (all 40 round-3 flat-band points). No round-3
  configuration is a decision quantity here. The round-3 configurations appear only in the reproduction gate R0.
- **Implementation errors.** If the run stops with an exception or R0 fails, the error is recorded in
  `run_history`, the code is corrected and the run is repeated. No condition, model formula, tolerance or decision
  rule in this file is changed after the first run. A development mode `--r0-only` may be run before the official run;
  it evaluates the round-3 configurations of R0 only and computes nothing for a round-4 condition.
- **One official run, on a clean committed tree.** The script refuses to run its official mode if the worktree is
  dirty or if this file differs from its committed version.
- Deterministic experiment: no random numbers, no seed root spent.

## 1. Set-up (as round 3 S1, `round3_sweep_limits.Sweep`, unchanged unless stated)

fs = 48 kHz; f₁ = 40 Hz; L = (f₁L)/f₁; stimulus x[n] = env[n]·sin φ(n/fs), φ(t) = 2πf₁L(e^{t/L} − 1),
n = 0…ns − 1; ns = ⌊L ln(f₂/f₁)·fs⌋ unless stated; nfft = 2^⌈log₂(4ns)⌉; band [160, 3200] Hz with raised-cosine
tapers of 15 % of the band; regularisation β = 1e-12·max|X|²; the response is evaluated by direct sums at exact
τ_k = −L ln k; component of order j: env^j·sin(jφ) (env ≡ 1 for an abrupt end). Measured quantity: |h(τ_k)| for the
component of order j alone, k < j, k ≤ 4, j = 2…5. **Points:** every (k, j) whose f* = f_T k/j (end at ns/fs) has
grid-interpolated band weight exactly 1.0 (the round-3 rule, `wf(f*) == 1.0`).

## 2. Models (fixed now)

With an end time t_e, f_T(t_e) = f₁e^{t_e/L}, φ_T(t_e) = 2πf₁L(e^{t_e/L} − 1), f* = f_T k/j:

  |E(f; t_e)| = |e^{jφ_T}/(f_T − f) + e^{−jφ_T}/(f_T + f)| / (4π),
  P(k, j; t_e) = w(f*)·|E(f*; t_e)| / |X_s(f*)| · √(f*/L) / ∫w,   |X_s(f)| = √(L/f)/2.

- **P_ns** = P(k, j; ns/fs): the round-3 model (V1b).
- **P_mid** = P(k, j; (ns − ½)/fs): H-mid (identical to round 3's `p_hend_midpoint`).
- **P_disc** (secondary S): P_mid with each of the two terms multiplied by x/sin x, x = π(f_T ∓ f)/fs (the exact tail
  of a sampled geometric sum: phase at the midpoint, magnitude (Ω/2)/sin(Ω/2) relative to 1/Ω).
- For a partial fade to depth r (G3) every prediction is multiplied by r (the end step is r·sin φ_T; the fade starts
  above the band, so X_s and the component's stationary part at f* are unchanged; the fade's env″ jump terms are
  ≤ 1e-9 by S2 and are neglected).

Ratios: ρ_ns = measured/P_ns, ρ_mid = measured/P_mid, ρ_disc = measured/P_disc (each times 1/r in G3).

## 3. Conditions (all new)

Round 3 used f₂ ∈ {4, 5, 6} kHz with f₁L ∈ {9, 17, 34} (abrupt) and f₁L = 17.37 with a full fade (S5). None is reused.

| Group | Conditions | Purpose |
|---|---|---|
| G1 | f₂ ∈ {4.5, 5.5, 7.0, 8.0} kHz × f₁L ∈ {13, 25}; abrupt end | other end frequencies and record lengths |
| G2 | end-phase scans: (f₂, f₁L) ∈ {(6.5 kHz, 21), (7.5 kHz, 15)}; ns = ns₀ + m, m = 0…7; abrupt | φ_T moves by 2πf_T/fs per sample while f_T changes by < 4 × 10⁻⁴ relative |
| G3 | f₂ = 5.5 kHz, f₁L = 13; raised-cosine end fade from f_a = 4 kHz to depth r ∈ {0.5, 0.25}: env = r + (1 − r)(½ + ½cos πz), z = clip((t − t_a)/(T − t_a), 0, 1), T = L ln(f₂/f₁), t_a = L ln(f_a/f₁) | a different fade shape (partial fade keeping a scaled end step) |

**Design numbers** (`round4_v1b_r1_design.json`, analytic, 5 Hz margin inside the analytic flat band
[616, 2744] Hz): 98 points; D = P_mid/P_ns ranges 0.447–1.947; **54 points have |ln D| ≥ ln 1.25**, where the two
conventions cannot both fit within the tolerance below. In the G2 scans the spread max_m D/min_m D per (k, j) is
1.96–3.18 (6.5 kHz) and 1.96–2.68 (7.5 kHz). G = P_disc/P_mid ranges 0.970–1.040.

## 4. Hypotheses and decision rules

**V1b-R1 (H-mid).** The first-order H-END leakage equals P_mid.
- Tolerance: ρ_mid ∈ [1/1.10, 1.10]. Derivation: the midpoint model neglects the discrete magnitude factor, at most
  |ln G| ≤ ln 1.040 on this design (computed before the run), and the residual of second-order terms, ≤ 2.5 % in
  round 3 (post-hoc data of old conditions), taken with a factor 2: ln(1.040 × 1.05) = ln 1.092 ≤ ln 1.10.
- **ESTABLISHED** iff every point of G1 ∪ G2 ∪ G3 has ρ_mid ∈ [1/1.10, 1.10].
- **REFUTED** iff any point has ρ_mid ∉ [1/1.5, 1.5] (V1b's own factor), or more than 10 % of the points have
  ρ_mid ∉ [1/1.10, 1.10].
- **NOT ESTABLISHED** otherwise.

**K1 (competing explanation).** The round-3 deviation is an amplitude factor κ that depends on the sweep and band
(f_T, L, band) but not on the end phase φ_T; that is, P_ns has the right φ_T dependence and is scaled by κ(f_T, L).
Prediction: within a G2 scan family (fixed f₂, L and band; f_T constant to 4 × 10⁻⁴), ρ_ns is constant over m.
- Statistic: for each (k, j) that is a point in all 8 members of a G2 family, S_kj = max_m ρ_ns/min_m ρ_ns.
- **K1 SUPPORTED** iff S_kj ≤ 1.10 for every such (k, j) in both families.
- **K1 REFUTED** iff S_kj > 1.25 for every such (k, j) in both families.
- **K1 INCONCLUSIVE** otherwise.
- (H-mid predicts S_kj = the design spread of D, 1.96–3.18, times at most 1.10².)

**S (secondary, refinement; no bearing on V1b-R1).** The exact discrete tail factor improves on the midpoint model:
**SUPPORTED** iff median|ln ρ_disc| < median|ln ρ_mid| and max|ln ρ_disc| ≤ ln 1.05 over all points; otherwise
**NOT SUPPORTED**.

**Descriptive only (no decision):** the original V1b rule applied to the new points (ρ_ns ∈ [1/1.5, 1.5]); per-group
ranges of ρ_ns, ρ_mid and ρ_disc; ρ_mid against f₂ and f₁L.

**Consequence for CQ-R3-5 (fixed now).** The midpoint end-time convention may be **proposed** to the integration
authority for adoption iff V1b-R1 is ESTABLISHED **and** K1 is REFUTED. Adoption itself is the integration authority's
decision, subject to independent review. In every outcome V1b stays FAILED.

## 5. Reproduction gate R0

The script's deconvolution is a re-implementation of `round3_sweep_limits.Sweep` with two additions (ns override;
partial fade depth). R0: for the six round-3 S1 configurations, the re-implementation reproduces every recorded row of
`round3_sweep_limits.json` (`measured`, `P`, `P_midpoint_post_hoc`, `B`, `f_star_hz`, `weight`) within 1e-12 relative,
and selects the same 40 flat-band points. R0 is an implementation check only. If it fails, §0 "Implementation errors"
applies.

## 6. Files that must stay byte-identical (checked by the script before and after the run)

- `scripts/research/m2_5/round3_sweep_limits.py`
- `results/research/m2_5/round3_sweep_limits.json`
- `scripts/research/m2_5/round2_sweep_k2.py`
- `results/research/m2_5/round2_sweep_k2.json`

Their SHA-256 at this commit are recorded in the script and in its result file.
