# M2.5 round 5: rules committed before the round-5 scripts (checkpoint 19 §7)

Status: research rules, committed before any round-5 script is written or run. Exploratory only: nothing here is a
binding acceptance experiment, no reserved root is used, and no A1–A10 threshold is changed. Original C2 and V1b
stay FAILED.

Exploratory root (one, new): label
`"DSP-LAB M2.5 round 5 exploratory A6 linearised standard error check (checkpoint 19 section 7)"`,
root = int(sha256(label)[:16 hex], 16) mod 2^63 = **4369278130279365780**. Checked by hand against every spent or
reserved root in `docs/MATHEMATICAL_CONTRACTS.md` (round-2, -3, -4 "Seeds") and both pre-registrations; the script
re-checks against the lists it can read.

## R5-MC (the only Monte Carlo; script `round5_mutation_exposure.py`)

Purpose: check the *linearised* (delta-method) standard error used in the deterministic A6 exposure calculation.
Population: n = 4000 line-domain trials, asymmetric clip (c+, c−) = (0.6, 0.9), A = 1, phase 0, N = 2^14, orders
k = 0…41, white noise at SNR 40 dB (σ² = 10⁻⁴ × mean square of the noise-free output); line noise drawn from the
exact covariance of the coherent rectangular least-squares estimator (`reference/estimators.wls_covariance`).
Estimator prototype: Gauss–Newton weighted least squares of the closed form `clip_cosine_coefficients`.
- **R5-MC-a (SE):** SUPPORTED iff, for both parameters, (n − 1)s²/SE² lies inside the central 99 % χ²(n − 1)
  interval (s = empirical standard deviation; SE = linearised value). Otherwise NOT SUPPORTED.
- **R5-MC-b (coverage):** SUPPORTED iff, for both parameters, the two-sided 99 % Clopper–Pearson interval of the
  95 % interval coverage contains 0.95. Otherwise NOT SUPPORTED.
A NOT SUPPORTED outcome is recorded and the linearised exposure figures are then labelled unverified.

## R5-C21 (deterministic; script `round5_c21_cqr42_review.py`)

Tail T = Σ_{n ≥ ns} e^{jφ(n)} of a linear chirp φ(n) = Ω₀n + βn²/2 (Abel/smooth-taper regularised), compared with
the C21 model M_mid = −e^{jφ(u)}/(2j sin(φ′(u)/2)), u = ns − ½, and with the ns-convention model
M_ns = −e^{jφ(ns)}/(jφ′(ns)). Derived first-order correction (before running): T/M_mid − 1 ≈ −jβ(1 + cos²(Ω/2))/(8 sin²(Ω/2)),
Ω = φ′(u); call its modulus p.
- **R5-C21-a:** at β = 0 the identity |T/M_mid − 1| ≤ 1e-9 holds at every grid point (ESTABLISHED / REFUTED).
- **R5-C21-b:** at every grid point with 1e-3 ≤ p ≤ 0.1, the measured |T/M_mid − 1| is within [0.8 p, 1.25 p]
  (ESTABLISHED iff all; otherwise NOT ESTABLISHED, recorded).
- Descriptive (no decision): the region where |T/M_mid − 1| > 0.10 (C21 not usable to 10 %), and the same for M_ns.

## R5-ALIAS (deterministic; same script)

Counter-example search for the alias-bound argument of CQ-R4-2. For clips (kink class) and uniform quantisers (jump
class) on grids of N, c (gcd(c, N) = 1), phase and level: r = |direct-sum sampled DFT − closed form| / (α_k + 1e-13).
- **R5-ALIAS-a:** the bound holds iff r ≤ 1 at every grid point; any r > 1 is a counter-example, reported in full.
- Descriptive: the distribution of r (tightness), and whether the closed form + α_k cross-check separates stated
  fixture-generator errors (mid-rise for mid-tread; clip level off by 1e-6) from the correct fixture.

## Deterministic exposure figures (no rule; reported as computed)

A6 (M-A6a, M-A6b) and A8 (M-A8c, M-A8d) exposure probabilities are computed from stated estimator prototypes; where
the pre-registration leaves a fixture parameter undefined, the dependence on it is tabulated and the item is stated
open. No pass/fail rule is attached.
