# M2.3 implementation plan: aliasing measurement (specification only)

Status: **specification only** (review document 11 §14; revised for review document 12 §14; final readiness revision 3 for review document 13 §§13–18 and the owner's Heritage DSP Protection Policy, Part B). No M2.3 source code,
lab case, configuration or fixture generator exists or may be written until M2.3 is separately authorised. M2.2 is not
finally accepted, and M3 is not authorised. This plan builds on the M2.1 transfer and impulse-response methods and on
the M2.2 detection, statistics, identical-input and governance framework. It does not change them.

Revision history: revision 3 (Part B: final scope, module boundaries, references and their limits, fixtures, algorithms, statistics, error codes, configuration, test architecture, mutations, reporting, cross-platform, heritage profiles, harshness causes, sequence, acceptance criteria). Revision 1 (review document 11, commit 41432e0). Revision 2 (review document 12 §14):
the fold direction is the sign of the folded residual, not the parity of the nearest-multiple index; coherent
collisions with conjugation; the rational-frequency claim corrected and replaced by a derived collision condition and
a reproducible frequency-selection procedure; reference convergence; detection distributions (Rayleigh, Rice,
chi-square, F) with covariance; classification levels for unknown devices; complexity corrected; fixture list
expanded; bibliography re-verified, with established results separated from engineering proposals.

Notation: fs sample rate, N analysis length (samples), f a continuous-time (unfolded) frequency, f0 a fundamental, k
a harmonic order, m an integer multiple of fs. "**Established**" marks a standard mathematical result with a cited
source; "**Proposed**" marks an engineering choice of this plan that needs validation before it is relied on;
"**Verified here**" marks a statement checked numerically in this cycle (script and output recorded in
`docs/reports/M2_2_CYCLE3_CORRECTIVE_REPORT.md` §11).

## 1. Scope

M2.3 measures **aliasing**: spectral content that a discrete-time process has folded across fs/2, and separates it
from intended components and from everything else that can look similar.

In scope: Nyquist folding of static nonlinearities and of harmonic and inharmonic generators; trivial and band-limited
oscillators; wavetable oscillators (interpolation, frame morphing, discontinuous transitions); FM and PM including
feedback FM; waveshaping with and without antialiasing; oversampling stages and their decimation filters; sample-rate
conversion and spectral imaging; time-varying pitch.

Out of scope (milestone boundaries, review document 12 §15): resampler characterisation as such (M2.4); nonlinear
system identification beyond the aliasing it produces (M2.5); oscillator quality metrics other than aliasing (M2.6);
measurement uncertainty budgets beyond the per-measurement confidence intervals defined here (M2.10); product
thresholds and integration (M3, not authorised). Shared infrastructure (the fold calculator, the line estimator, the
reference generator) is specified here once and reused, not reimplemented, by those milestones.

## 2. Folding (review document 12 §14.1)

### 2.1 Fold formula and its domain — Established

A real component cos(2π f t + φ), f ≥ 0, sampled at fs, is indistinguishable from the component at the folded
residual. Define

- m = round(f / fs) (nearest integer; the tie f = (m + ½) fs is treated in §2.3),
- r = f − m fs, the **signed residual**, −fs/2 ≤ r ≤ fs/2,
- f_a = |r| = |f − fs · round(f / fs)|, the observed frequency in [0, fs/2].

This is the formula of review document 12 §14.1. It holds for any f ≥ 0 (every Nyquist zone, not only the first) for
an ideal sampler (Shannon 1949). For a negative frequency f < 0 of a complex exponential, the same definition gives a
signed r; for real signals a component at −f is the conjugate of the component at +f and needs no separate entry.

### 2.2 Fold direction under a sweep — Established; correction of revision 1

With f = k f0 and f0 swept, d f_a / d f0 = k · sign(r) wherever r ≠ 0 and |r| ≠ fs/2. The direction is therefore the
sign of the residual. Equivalently it is the parity of the **Nyquist-zone index** z = floor(2 f / fs) (even z: +k, odd
z: −k). It is **not** the parity of m = round(f / fs): revision 1 stated "the fold index m and the parity of the fold
give the direction", which is wrong. Verified here: over 31 133 (f0, k) pairs (801 values of f0 from 1 to 9 kHz,
k ≤ 39, fs 48 kHz; 106 pairs within 0.001 of a zone width from a zone edge excluded) the parity of round(f / fs)
disagreed with the measured slope sign 12 814 times; the sign of r and the zone parity disagreed 0 times.

### 2.3 Edge cases — Established

| Case | Condition | Observed | Consequence |
|---|---|---|---|
| DC | r = 0 (f = m fs) | a real constant A cos φ | the phase is not observable separately from the amplitude; the slope is undefined (|r| has a corner) |
| Nyquist | \|r\| = fs/2 (f = (m + ½) fs) | A cos φ · (−1)ⁿ | only the cosine part survives: amplitude and phase are confounded; the sine part is lost entirely (sin(π n) = 0) |
| Fold boundary | r changes sign | f_a passes through 0 or fs/2 | sweep tracking must not fit a slope across the boundary; it splits the track at the boundary |
| Even-N DFT | bin N/2 | real | a line at Nyquist is a real coefficient: one degree of freedom (χ²₁, §5) |

Exact boundaries are decided with exact rational arithmetic when f0 / fs is rational (fixtures are defined with
integer bin numbers, §4), never by floating-point comparison with a tolerance.

### 2.4 Signed representations — Established

For complex (analytic or I/Q) signals the observed frequency is r itself (signed, in [−fs/2, fs/2)); there is no
folding about 0. The analyser therefore keeps r, not only f_a, for every predicted component: the sign is needed for
the direction (§2.2) and for the conjugation of collisions (§3).

## 3. Coherent spectral collisions (review document 12 §14.2)

### 3.1 Combination rule — Established

Write a real component as (A/2) e^{jφ} e^{j2πft} + c.c. After sampling, the positive-frequency line at f_a receives
the complex amplitude s = (A/2) e^{jφ} if r > 0, and its conjugate (A/2) e^{−jφ} if r < 0 (the negative-frequency
image folds onto f_a). Components that fold to the same observed frequency add as complex numbers:

C(f_a) = Σ_i s_i,   observed line amplitude 2 |C|.

Powers or magnitudes add only in expectation, and only when the phases are independent and uniformly distributed
(E|C|² = Σ|s_i|²). For deterministic sources (harmonics of one oscillator, sidebands of one FM pair) the phases are
fixed, so the combination is coherent: |Σ|s_i|| ≥ 2|C| ≥ 0 with every value in between reachable, including exact
cancellation. Verified here: a component at bin 1000 (r > 0, A 1, φ 0.3) and one at fs − f (r < 0, A 0.7, φ 1.1) gave
the DFT value 0.63643 − 0.16416 j; the conjugated sum predicts the same to 3 × 10⁻¹³, the power sum predicts a
magnitude of 0.610 instead of 0.657; equal amplitudes with φ₂ = π − φ₁ cancelled to 6 × 10⁻¹³.

### 3.2 Collision classes

- **Harmonic collisions**: folds of different harmonics k₁, k₂ of one f0 coincide when k₁ ≡ ±k₂ (mod q) for
  f0/fs = p/q in lowest terms (§4.1).
- **FM sideband collisions**: sidebands fc + n fm (amplitude J_n(β), Jacobi–Anger, DLMF 10.12) that fold onto each other
  or onto in-band sidebands; their relative phases are fixed by the Bessel signs ((−1)ⁿ J_n for negative n).
- **Intended–alias collisions**: a fold landing on an in-band intended component (§4.1, condition p | m).
- **Alias–alias collisions**: two folds from different zones.
- **Constructive / destructive interference and phase-dependent cancellation**: consequences of §3.1; a measured line
  can be smaller than either contribution.

### 3.3 Identifiability — Proposed (rule); Established (counting)

One observed complex line gives two real numbers; k colliding contributions have 2k unknowns (amplitude and phase
each). A single steady-state measurement therefore cannot separate colliding contributions. They become separable
only with additional conditions that move them apart: a change of f0 separates contributions whose slopes k · sign(r)
differ (§2.2); a change of the device's internal phase relation (where the device exposes it) separates them in phase;
a change of drive level separates contributions with different level dependence. The analyser reports a colliding
line as "**collision: contributions not separable**" with the list of predicted contributors, and gives the bound
||s₁| − |s₂|| ≤ |C| ≤ |s₁| + |s₂| when predicted amplitudes are available. It never attributes the full observed level to
one contributor.

## 4. Rational frequency ratios and frequency selection (review document 12 §14.3)

### 4.1 Collision conditions — Established (derivation here; verified here)

Let f0 / fs = p / q with gcd(p, q) = 1. Then every fold of every harmonic lies on the grid fs / q, and:

1. **Fold onto an intended harmonic.** The fold of harmonic k with nearest multiple m, f_a = |kp − mq| fs / q,
   coincides with an intended harmonic j f0 = j p fs / q (0 ≤ j f0 ≤ fs/2) if and only if p divides |kp − mq|, that is
   if and only if **p | m**. (m = 0 is the intended harmonic itself.)
2. **Fold onto another fold.** Harmonics k₁ ≠ k₂ fold to the same frequency if and only if q | (k₁ − k₂) or
   q | (k₁ + k₂).

So revision 1's statement that "with rational f0/fs every fold lands on the harmonic grid" is true only for p = 1
(f0 an integer fraction fs/q). For p > 1 a fold collides with an intended harmonic only when its zone multiple m is a
multiple of p. Verified here: the rule "collision ⇔ p | m" agreed with a direct check in all 1995 cases (p/q = 1/37,
3/100, 7/480, 5/96, 11/300; k = 1…399).

### 4.2 Frequency-selection procedure — Proposed (reproducible)

Inputs: fs; capture length N; target fundamental f_target; K_max, the highest harmonic order whose predicted level
exceeds the measurement floor (from the device model, e.g. 1/k for a sawtooth, or from a reference, §6); the minimum
bin separation Δ required by the analysis (Δ = 1 for a rectangular-window coherent analysis of steady-state data; at
least the main-lobe half-width in bins for a windowed analysis); the duration T_settle of the device's start-up
transient.

1. Use coherent sampling: f0 = c fs / N for an integer c. Every component of the periodic steady state then lies on
   a DFT bin and leakage is zero for a rectangular window (Harris 1978).
2. Require gcd(c, N) = 1 and K_max < N / 2. Then (from §4.1 with p = c, q = N) the folded bins
   b_k = min(kc mod N, N − (kc mod N)), k = 1 … K_max, are all distinct, none equals an intended harmonic bin, and none
   is DC or Nyquist. (Verified here for N = 4096, c ∈ {93, 255, 1001, 2047}, all K_max = N/2 − 1.)
3. Compute the minimum separation d(c) = min over pairs of |b_k − b_l| (including the intended bins). Among the c with
   |c − N f_target / fs| ≤ W (a declared search half-width in bins) and d(c) ≥ Δ, choose the c closest to
   N f_target / fs; ties go to the smaller c. If none qualifies, increase N (longer capture) and repeat; if N is at its
   declared maximum, report "frequency selection infeasible" with the best d(c) found.
4. Record c, N, f0 = c fs / N exactly (as the rational c/N), K_max, Δ, d(c), and the predicted (k, m, sign r, bin)
   table in the measurement record.
5. Discard T_settle at the start of the capture and analyse an integer number of periods N after it; the stimulus and
   capture clocks must be the same (a digital loop or a locked interface); otherwise coherence is not achievable and
   the analysis falls back to windowed estimation with the separation Δ of the chosen window.

Where the device fixes f0 (a pitch table), the same procedure chooses N instead of c. A non-coherent ("irrational")
f0 is never chosen as such: it does not remove collisions (they become near-collisions within the resolution), and it
introduces leakage.

## 5. Detection thresholds and estimator covariance (review document 12 §14.5)

### 5.1 Estimated quantities and their distributions — Established

For a line at a known frequency, white Gaussian noise of variance σ², and N samples of a coherent (or orthogonal)
design, the least-squares estimates of the cosine and sine coefficients (a, b) are independent normal with variance
2σ²/N each (Rife and Boorstyn 1974; Kay 1993). The quantities that can be tested differ in distribution:

| Quantity | Distribution under H0 (no line) | Under H1 (line amplitude A) | Threshold for false-alarm P per test |
|---|---|---|---|
| a signed real coefficient (DC, Nyquist, or a known-phase component) | N(0, s²) | N(A, s²) | s · Φ⁻¹(1 − P/2) (two-sided) |
| complex coefficient (a, b) | bivariate normal | bivariate normal, mean (A cos φ, A sin φ) | as below |
| unknown-phase amplitude Â = √(a² + b²) | Rayleigh(s) | Rice(A, s) (Rice 1944) | s √(2 ln(1/P)) |
| Â² / s² | χ²₂ (exponential) | non-central χ²₂(λ = A²/s²) | 2 ln(1/P) |
| periodogram bin (white noise) | (σ²) · χ²₂ / 2 | non-central | as above |
| averaged periodogram, K independent segments | χ²_{2K} / 2K (Welch 1967; overlap reduces the effective K) | non-central | from the χ²_{2K} quantile |
| unknown σ (estimated from N − p residual degrees of freedom) | (Â²/2)/(σ̂² · 2/N) ~ F(2, N − p) | non-central F | F quantile |

with s² = 2σ²/N. The M2.2 threshold z = Φ⁻¹(1 − P_FA/(2M)) belongs to the first row only (a signed scalar, two-sided,
union bound over M tests). Applied to an unknown-phase amplitude it **understates the false-alarm probability**:
verified here (N = 4800, 20 000 trials) P(Â > 4s) = 4.0 × 10⁻⁴ against the Rayleigh value 3.4 × 10⁻⁴ and the
signed-normal two-sided value 6.3 × 10⁻⁵ — a factor of about 5. M2.3 uses the Rayleigh / χ²₂ threshold
t = s √(2 ln(M / P_FA)) for unknown-phase lines (union bound over M tested frequencies).

### 5.2 Coloured noise — Established

For a noise power spectral density S(f) the variance of each coefficient at f is approximately S(f) · (fs/N) ×
(window noise-equivalent bandwidth factor) for N large (Kay 1993). The noise level per frequency comes from the
noise-reference capture smoothed over independent bins, as in M2.1/M2.2; the threshold is then per frequency.

### 5.3 Correlated fitted components — Established

When the fitted frequencies are not orthogonal over N samples (non-coherent frequencies, spacing below a few bins, a
window), the estimate θ̂ of all 2M coefficients has covariance Σ = σ² (XᵀX)⁻¹ (Gaussian linear model). The test for
line i uses its 2 × 2 block: T_i = θ̂_iᵀ Σ_ii⁻¹ θ̂_i ~ χ²₂ under H0 (F(2, N − 2M) with σ estimated). The
union bound over M lines remains valid (conservative) under correlation. Confidence intervals of each amplitude use
the same block (delta method for the magnitude, exact Rice inversion when the SNR is low). A pair whose correlation
coefficient exceeds a declared limit (Proposed: |ρ| > 0.9) is reported as "not separately resolvable" rather than as
two lines.

### 5.4 Multiple testing — Proposed

M (number of tested frequencies) includes every predicted fold and every bin searched for unexpected lines; the
union bound (Bonferroni) is used and recorded. Statistical validation of the false-positive rate follows the M2.2
cycle-3 procedure (one-sided Clopper–Pearson; pre-registered sample size with power).

## 6. Independent reference convergence (review document 12 §14.4)

A 64× oversampled simulation is **not** ground truth by assumption. Reference requirements:

1. **Closed form first** — Established where available: additive (band-limited) synthesis with exact harmonic
   amplitudes; Bessel amplitudes for FM/PM (Jacobi–Anger; Chowning 1973); Chebyshev expansion for polynomial
   waveshaping; Fourier series of trivial waveforms (sawtooth 1/k, square odd 1/k, triangle odd 1/k²). The folded
   spectrum is then computed by §2–§3 exactly (rational arithmetic for frequencies, float64 for amplitudes).
2. **Periodic steady state by quadrature** — Established: for a memoryless nonlinearity g of a sinusoid, the unfolded
   harmonic amplitudes are the Fourier coefficients of g(A cos θ) over one period; computed with an L-point DFT, they
   carry an aliasing error equal to the sum of the coefficients beyond L/2 folded back. Proposed convergence rule:
   double L until max_k |a_k(L) − a_k(2L)| ≤ ε_ref for all k ≤ K_max, with ε_ref at most one tenth of the measurement
   tolerance, and bound the tail by the known decay of the waveform (1/k for a jump, 1/k² for a kink).
3. **Stateful systems** (filters with nonlinearities, oscillators with internal state, feedback FM) — Proposed:
   simulate at L · fs with L = 64, 128, 256 …; band-limit to fs/2 with a decimation filter whose stopband
   attenuation at every fold of interest is below ε_ref; require convergence of every reported line between successive
   L (same rule as 2), and of the reference's own residual aliasing estimate. Account for: band limitation of the
   reference oscillator (its own aliasing at L fs), reference nonlinearity, the anti-alias filter's passband ripple
   and group delay, resampling accuracy (kernel length and window), float64 precision (accumulation over N L
   operations), filter transients (discard the start-up), and phase alignment (fit a common delay before comparing
   complex amplitudes).
4. A reference is accepted for a fixture only when the convergence record shows it is more accurate than the device
   under test by at least 20 dB at every reported line, and more accurate than the measurement tolerance by a factor
   of 10 (Proposed values, to be justified with the first fixtures).

## 7. Classification levels and unknown devices (review document 12 §14.6)

| Level | Claim | Evidence required |
|---|---|---|
| Model-informed alias identification | "this line is the fold of harmonic k from zone m" | device model predicts the unfolded component; frequency within resolution of the prediction; level consistent with the reference; sweep slope k · sign(r) confirmed |
| Reference-based spectral error | "the device output differs from the reference by E at f" | a converged reference (§6) of the same intended signal; aligned in time and level |
| Fold-origin attribution | "(k, m) is the origin" | as model-informed, plus no other candidate (k′, m′) within the resolution, or the sweep separating candidates |
| Black-box spectral anomaly | "an unexplained line at f, level L" | line detected (§5); not explained by the intended model, leakage, noise, imaging or the reconstruction; **no claim of aliasing** |
| Not uniquely identifiable | "collision / insufficient evidence" | §3.3, §2.3 edge cases, unresolved pairs, or time variance faster than the frame |

For unknown or complex synthesisers (wavetable morphing, feedback FM at high index, chaotic or noise-driven
generators), an unexpected line is reported at the black-box level unless the evidence of a higher level exists. The
analyser never upgrades a black-box anomaly to "aliasing" without the sweep or model evidence.

## 8. Computational complexity (review document 12 §14.7)

Revision 1 stated O(N log N + M N). That is incorrect for a general dense joint least-squares fit. With p = 2M real
parameters (Golub and Van Loan 2013):

- forming XᵀX: O(N p²); Xᵀy: O(N p); Cholesky of XᵀX: O(p³) — total O(N M² + M³); numerically the normal equations
  square the condition number, so the default solver is QR of X (Householder, O(N p²)) or, for rank-deficient or
  ill-conditioned designs, SVD / column-pivoted QR (O(N p²) as well) with a declared rank threshold; the numerical
  rank and condition number are reported (§5.3);
- coherent frequencies on DFT bins: the design is orthogonal and the fit is the DFT itself — O(N log N) total, exact;
- known non-coherent frequencies: the entries of XᵀX have closed forms (Dirichlet kernels), so forming it costs
  O(M²) instead of O(N M²); Xᵀy costs O(N M) directly or O(N log N + M) with a non-uniform FFT; the solve stays
  O(M³) or less with banded structure when the frequencies are well separated and a window makes XᵀX near-banded —
  a Proposed optimisation that must be checked against the exact dense solve on every fixture class before use.

Memory: O(N p) for X with QR, O(p²) with closed-form normal equations. The oversampled references (§6) dominate
fixture generation, not analysis.

## 9. Measurements and records

Per stimulus condition: the predicted table (k, m, sign r, f_a, bin, predicted amplitude) and the measured table
(amplitude with confidence interval, phase where meaningful, test statistic and threshold, class level of §7,
evidence); total folded power relative to intended power in the full band and below a declared frequency; the worst
fold; folded power as a function of f0 (sweep); noise and leakage floors used; trust and validity flags
(time variance, insufficient resolution, collision, not identifiable, frequency selection infeasible).

## 10. Fixtures (review document 12 §14.8)

Every fixture's ground truth is analytic or a converged independent reference (§6); production DSP is never its own
reference. Fixture IDs are planned, not implemented.

| Group | Fixture | Ground truth | Priority |
|---|---|---|---|
| Trivial oscillators | naive sawtooth; naive square; PWM (duty 10 %, 25 %, 50 %, swept); triangle | Fourier series, folds §2–§4 | high (Paula BLEP oscillator change) |
| Band-limited references | additive band-limited saw/square/triangle | exact sums below fs/2 | high (reference for all oscillator fixtures) |
| Band-limited oscillators | BLIT (Stilson and Smith 1996); PolyBLEP (Välimäki and Huovilainen 2007); minBLEP (Brandt 2001); DPW (Välimäki et al. 2010) | converged reference (§6.3) | high (Paula BLEP) |
| Wavetables | interpolation (truncation, linear, cubic, windowed-sinc); frame morphing (crossfade between frames); discontinuous wavetable transitions (frame jump at a non-zero sample) | converged reference; the jump as a step-plus-ramp model | high (HELIX and MUTATOR wavetable engines, to be confirmed by the owner) |
| FM / PM | sine carrier and modulator, β = 1, 5, 10, rational and coherent-selected ratios | Bessel J_n(β) (Chowning 1973; DLMF 10.12) | high (MUTATOR / HELIX FM, to be confirmed) |
| Feedback FM | single-operator self-feedback (Tomisawa 1981) | converged reference only (no closed form) | medium |
| Waveshaping | hard clipping; soft clipping (tanh, cubic) at 3 drives | quadrature reference (§6.2); Esqueda et al. 2016 | high (Paula 4× drive) |
| Antialiased waveshaping | first- and second-order ADAA (Parker et al. 2016; Bilbao et al. 2017); stateful ADAA (Holters 2019/2020) | quadrature / converged reference | medium |
| Oversampled nonlinear | 2×, 4×, 8× with known decimation filters | product of the unfolded spectrum and the filter's stopband at each fold (§6.3) | high (Paula 4× drive) |
| Sample-rate conversion | windowed-sinc and polyphase converters, 44.1↔48 kHz, 2×, 3/2 | the kernel's frequency response (Smith; Crochiere and Rabiner 1981) | high (CRAFTY band-limited SRC) — the converter's own characterisation is M2.4; M2.3 uses it only as an aliasing / imaging source |
| Spectral imaging | zero-stuffed upsampling without / with interpolation filter | images at m fs_low ± f | medium |
| Time-varying pitch | linear and exponential glides; vibrato | instantaneous-frequency fold tracks (§2.2), frame-wise steady state only where the frame condition holds | medium |
| Negative controls | noise only; a linear device; leakage only (non-coherent sine through a linear device); imaging-only upsampler; a time-varying gain | no alias may be reported | high |

Product links (Paula's Revenge, its CRAFTY sample-rate conversion, HELIX, MUTATOR) record which future product
measurements each fixture supports; they are taken from review document 12 §14.8 and §16 and the product owner's
descriptions, not from product code, and no product repository is read or modified for M2.3 specification work.

## 11. Mutation strategy

Each mutation must change a fixture outcome in its direction, with a targeted deterministic counterexample where
possible (as in M2.2 cycle 3): fold formula sign; nearest-multiple off by one; fold direction from the parity of m
(the revision-1 error, §2.2); conjugation omitted in collisions (power sum instead of the coherent sum, §3.1);
signed-normal threshold for unknown-phase amplitudes (§5.1); covariance ignored for close lines (§5.3); leakage floor
ignored; noise floor underestimated by 6 dB; sweep-slope test disabled; collision check disabled (§4.1); images
classified as aliases; the Nyquist bin treated as a two-degree-of-freedom line (§2.3). A mutation that no fixture can
expose is reported with evidence for a specification decision, not claimed as exposed.

## 12. Configuration

A new candidate configuration (next major version after the then-current M2.2 candidate) would add
`measurement_validity.aliasing` (false-alarm probability, minimum separation Δ, reference accuracy ratios of §6.4,
correlation limit of §5.3) and `method_defaults.aliasing` (window, settle time, search half-width W, maximum N). Every
earlier setting unchanged; not the default until the owner approves it.

## 13. Acceptance criteria (proposed; to be pre-registered before any calibration)

1. Every analytic fold of the fixtures is found within its confidence interval with the correct (k, m, sign r) and
   class level.
2. Zero aliases in the negative controls; the false-positive rate per control response tested by a pre-registered
   one-sided procedure with a justified sample size.
3. Collisions are reported as not separable, never attributed to one contributor; rational p = 1 coincidences are
   reported as not identifiable.
4. Every mutation exposed by a targeted fixture, or documented as redundant for a specification decision.
5. Identical archived inputs give identical classifications on the three CI platforms.
6. The default configuration and the M1, M2.1 and M2.2 results are unchanged.

## 14. Limitations (expected)

- Inharmonic and chaotic generators have only converged simulated references, no closed form.
- Perceptual relevance is not assessed here.
- Folds below the noise floor are bounded, not measured.
- A single steady-state measurement cannot separate colliding contributions (§3.3).
- Coherent selection requires a shared clock between stimulus and capture; otherwise windowed estimation with lower
  resolution applies.

## Part B: final readiness (revision 3; review document 13 §§13–18, 20; Heritage DSP Protection Policy)

Part B makes the specification ready for an implementation-authorisation decision. It does not authorise implementation. Sections 1–14 stay in force; R-sections refine them and take precedence where they are more specific. "Exact" marks analytic ground truth. "Converged" marks a numerical reference whose own uncertainty must be characterised by the §6 convergence record.

### R1. Final scope

| Capability | In M2.3 | Boundary |
|---|---|---|
| A. Oscillator aliasing: saw, square, pulse (duty-swept), triangle, band-limited (BLIT, PolyBLEP, minBLEP, DPW), wavetable | fold identification, alias-to-signal ratio, worst alias, pitch dependence | timbre and tuning quality other than aliasing: M2.6 |
| B. Wavetable interpolation: nearest, linear, cubic (Hermite, Lagrange), higher-order and windowed-sinc, frame morphing, frame transitions, pitch-dependent content | interpolation images of the table, their folds, transition artifacts | wavetable design quality as such: M2.6 |
| C. Nonlinear DSP: hard clip, soft clip, waveshaping, saturation, distortion, oversampled nonlinear processing, antiderivative antialiasing (ADAA) | folded harmonics of the nonlinearity; the oversampling and ADAA residual | static curves, IMD, system identification: M2.5 |
| D. FM and PM: intended sidebands, folded sidebands, collisions, high index, feedback FM, reference-model limits | separating intended from folded sidebands, and reflection at 0 Hz from folding at fs/2 | operator-envelope behaviour: M2.6 |
| E. Resampling-related artifacts: interpolation images, decimation aliasing, leakage, frequency-response error, reconstruction artifacts | **classification** of these mechanisms, so that none is reported as aliasing | full resampler characterisation: M2.4 |

**Characterisation first (Heritage DSP Protection Policy).** Every M2.3 measurement is an objective characterisation: values, uncertainty, identifiability, validity and trust. A profile-specific evaluation (R13) is applied separately afterwards. Content is never classified as aliasing because it is undesirable or unexpected (§7 black-box level).

### R2. Module boundaries

| Module | Responsibility | May import | Must not import |
|---|---|---|---|
| `dsp_lab/reference/aliasing.py` | Independent references: exact fold calculator (integer and `fractions.Fraction` arithmetic), Fourier-series tables, Bessel J_n (series and backward recurrence, own code), Chebyshev expansions, staircase (quantiser) coefficients, interpolation-kernel spectra, periodic quadrature, convergence records | NumPy, standard library | `dsp_lab.analysis`, `dsp_lab.runner`, `dsp_lab.signals`, SciPy (the M2.1 independence rule, enforced by the existing import test) |
| `dsp_lab/analysis/lines.py` | Shared line estimator: coherent DFT lines; known-frequency windowed least squares by QR / SVD with rank and condition; covariance; Rayleigh / Rice / F statistics | NumPy, SciPy, `dsp_lab.config`, `dsp_lab.errors` | `dsp_lab.reference` |
| `dsp_lab/analysis/aliasing.py` | Frequency plan, prediction from a declared device model, detection, collisions, sweep-slope test, classification levels (§7), report record | `lines`, `transfer` (M2.1), `config`, `errors` | `dsp_lab.reference` |
| `dsp_lab/signals/` (additions) | Coherent multi-tone and sweep stimuli, generators only | as today | analysis |
| `dsp_lab/runner/cases_m2_3.py` | Lab cases: fixture → analysis → verdict | analysis, reference (for expected values), policy | — |
| `dsp_lab/runner/measurement_gate.py` (extension) | Aliasing validity conditions; **profile layer** (R13) | analysis results only | analysis internals |
| `scripts/m2_3/` | Reference convergence, statistics (calibration / held-out archives), mutation fixtures, performance | all | — |

**Interfaces.** The analyser takes a capture, a stimulus plan and an optional declared device model: its type, parameters, and predicted unfolded components with complex amplitudes. It returns a record with the fields of R11. Expected values in tests come from `reference` or from independently converged simulations, never from the analyser.

### R3. Independent references and their limits

| Capability | Reference | Type | Applicability and convergence limit |
|---|---|---|---|
| A trivial saw / square / triangle / pulse | Fourier series: saw (2/π)(−1)^{k+1}/k; square (4/π)/k, k odd; triangle (8/π²)(−1)^{(k−1)/2}/k², k odd; unipolar (0/1) pulse of duty D, centred: (2/(πk)) sin(πkD) | exact | Truncation at K: the tail power is bounded by Σ_{k>K} c_k² (1/k² decay for jumps, so ≤ (2/π)²/K; 1/k⁴ for kinks). **Sampling convention:** a sample falling exactly on a discontinuity takes the half-jump value. The fixture chooses f0 so that no sample does, or models the convention. |
| A band-limited oscillators | Additive band-limited synthesis (the ideal); device versus ideal | exact ideal; device error at level 2 of §7 | PolyBLEP, minBLEP and DPW are discrete-time corrections with no continuous-time spectrum, so their residual is a **reference-based spectral error**, not a fold attribution, unless a converged model of the correction is supplied |
| B nearest / linear / cubic / windowed-sinc readout of a band-limited table | Table spectrum × kernel spectrum: rect → sinc; triangle → sinc²; Keys (1981) cubic and Lagrange closed forms; windowed-sinc by quadrature. Images at multiples of the table rate, then folded at fs | exact (closed-form kernels); converged (windowed sinc) | Holds for a constant phase increment. Frame morphing with a constant coefficient is linear (exact). Time-varying morphing produces modulation sidebands (converged reference). A frame jump is modelled as a step-plus-ramp (exact local model) |
| C polynomial waveshapers, cubic soft clip | Chebyshev expansion: finite, exact | exact | finite order |
| C hard clip of a sine | Closed-form Fourier coefficients of the clipped sine | exact | 1/k² decay; truncation bound as for A |
| C tanh and other smooth saturation | Periodic trapezoidal quadrature of g(A cos θ) | converged (geometric convergence for analytic g) | §6.2 rule; reference accuracy ≥ 20 dB better than the device |
| C quantiser (8-bit and other staircases) | Staircase coefficients by exact piecewise integration | exact | 1/k decay (jumps). The lines of a quantised periodic signal are deterministic and fold: they are **quantisation lines, explained**, not unexplained content |
| C oversampled nonlinear | Unfolded spectrum × the declared decimation filter's response at each fold (from its taps) | exact given the taps | the filter must be declared; an undeclared filter drops to level 2 |
| C ADAA (first and second order) | Converged band-limited ideal nonlinearity; the ADAA1 half-sample averaging approximation as a *Proposed* cross-check | converged | stateful: §6.3 |
| D FM / PM | Jacobi–Anger: sidebands fc + n fm with J_n(β), J_{−n} = (−1)^n J_n | exact | Truncate at \|n\| ≤ β + K, with tail \|J_n(β)\| ≤ (β/2)^n / n! for n > β. Sidebands below 0 Hz **reflect** with a sign change: continuous-time theory, not aliasing. Only folds across fs/2 are aliasing |
| D feedback FM, high index | Converged oversampled simulation (§6.3) | converged | uncertainty characterised; collisions limit identifiability (§3.3) |
| E images, decimation aliasing, zero-order hold | Filter response at m fs_low ± f; ZOH sinc(f/fs) with images | exact given the declared filter | M2.4 characterises the converter itself |
| Collisions | Complex amplitude sums with conjugation (§3.1) | exact | identifiability §3.3 |

The reference module is checked against SciPy and published tables (DLMF 10.12 for J_n) **in tests only**, as an independent cross-check. The reference module itself never imports SciPy.

### R4. Required fixtures (additions to §10)

| Fixture | Purpose |
|---|---|
| Pulse duty sweep 1–50 %; triangle at f0 with no sample on a corner | A: the sampling convention and the 1/k² decay |
| Table readout with nearest, linear, Catmull–Rom, Lagrange-4 and windowed-sinc kernels, at increments 0.37, 1, 2.71 table samples per output sample | B: exact image-and-fold prediction |
| Frame jump at a non-zero sample; constant and swept morph | B: transitions and modulation sidebands |
| 8-bit quantised sine, coherent and non-coherent, with and without dither | C: quantisation lines (explained) versus noise; a heritage-profile fixture |
| FM with fc + n fm < 0 for some n | D: reflection is not aliasing (negative control for a mutation) |
| ZOH reconstruction at a reduced playback rate | E: reconstruction images (heritage vintage-sampler model) |
| One capture of an aliasing character model evaluated under P1 and P2 | R13: identical measured values, different verdicts |
| Negative controls: white and shaped noise; leakage only; imaging-only upsampler; a linear filter with ripple; an intended bright spectrum (1/k harmonics all below fs/2) | No aliasing reported |

### R5. Numerical algorithms

1. **Frequency plan** (§4.2) in exact rational arithmetic. Folds (§2) are computed exactly; collisions are predicted before capture. The result is `ALIAS_PLAN_INFEASIBLE` when no plan within the constraints avoids an unresolved collision.
2. **Line estimation.** Coherent frequencies use DFT bins (orthogonal, exact). Known non-coherent frequencies use windowed least squares by Householder QR, with SVD or pivoted QR when rank-deficient. The declared rank threshold, numerical rank and condition number are reported (§5.3, §8).
3. **Detection.**
   - Known-phase lines: Gaussian.
   - Unknown phase: Rayleigh under H0, Rice under H1. Pd = Q₁(√(2·SNR), √(−2 ln P_FA)) (Marcum Q; SNR as defined in §5.1).
   - Coloured noise: the noise spectrum is estimated from the noise reference.
   - Multiple testing: union bound or Holm (§5.4).
4. **Collisions:** coherent complex sums; not separable from one steady state (§3.3); separated by the sweep when the plan allows.
5. **Sweep-slope test:** a fold of harmonic k moves at k · sign(r) times the fundamental's rate (§2.2).
6. **Classification** into the §7 levels; a black-box anomaly is never upgraded without evidence.
7. **Totals:** identifiable alias power is the sum over identified alias lines. Unidentified content is reported separately, never added in.

### R6. Statistical validity criteria

- **Pre-registration.** Calibration and held-out roots are pre-registered: new roots, derived from the freeze commit as in M2.2 cycle 3, with the spent M2.2 roots excluded.
- **False positives:** for each control family, a one-sided Clopper–Pearson upper bound below 1 %, with a justified n (power stated).
- **Detection:** Pd at a/σ = 3…20 lies inside the Marcum-Q theoretical interval.
- **Amplitude and phase:** CI coverage of 95 % ± binomial interval; bias against the CRB-standardised error.
- **Collisions:** every predicted collision is reported as not separable (0 attributions).
- **Cross-platform:** 0 outcome differences on one identical archive analysed on three platforms.

### R7. Error codes and statuses (proposed; stable literal strings, documented precedence as in V-1)

**Exceptions** (the measurement cannot be made):
- `ALIAS_PLAN_INFEASIBLE`
- `ALIAS_REFERENCE_NOT_CONVERGED`
- `ALIAS_RESOLUTION_INSUFFICIENT`
- `PROFILE_UNDEFINED` (an evaluation under a profile that is not defined or not approved)

Existing codes are reused where they fit: `NON_FINITE`, `TOO_SHORT`, `BAD_ARGUMENT`, `BAD_THRESHOLD`, `NON_STATIONARY`, `RANK_DEFICIENT`, `ILL_CONDITIONED`, `CONFIG_INVALID`, `INSUFFICIENT_OBSERVATIONS`.

**Statuses** (the measurement is made; content is reported with a status):
- `collision_unresolved`
- `not_identifiable`
- `black_box_anomaly`
- `below_noise_floor`
- `time_variance_exceeds_frame`
- `reference_limited`

**Precedence:** input validity > configuration > plan > reference > resolution > statistics.

### R8. Configuration requirements

Candidate **8.0.0** = 7.0.0 plus three blocks. Every earlier version stays byte-identical, 8.0.0 is not the default, and it needs owner approval.

- **`measurement_validity.aliasing`:**
  - `false_alarm_probability`
  - `min_line_separation_bins` (Δ)
  - `reference_margin_db` (20)
  - `reference_tolerance_ratio` (10)
  - `max_line_correlation`
  - `sweep_slope_tolerance`
- **`method_defaults.aliasing`:**
  - `window`
  - `settle_samples`
  - `search_halfwidth_bins` (W)
  - `max_analysis_length`
  - `max_harmonic_order`
  - `reference_oversampling_start` (64)
  - `reference_oversampling_max`
- **`product_acceptance.profiles`:** P1–P4 (R13) as owner-approvable data, mapped onto the existing OWNER-005 profiles (`transparent`/`modern` = P1, `vintage` split into heritage 8-bit and vintage sampler = P2/P3, `character` = P4; `embedded` and `hardware` unchanged; see the policy document). Profiles are read only by the evaluation layer and never by the measurement.

### R9. Test architecture

| Layer | Content |
|---|---|
| `tests/analytic` | Reference module against closed forms. Fold calculator exhaustively against brute-force sampling and DFT for small N. Kernels and Bessel against SciPy and DLMF. Convergence records |
| `tests/negative` | Defective processors; mutation counterexamples; contract-level tests where classification cannot expose a mutation (as in the M2.2 closure) |
| `tests/integration` | End-to-end lab cases; profile layer (identical values, profile-dependent verdicts); gate conditions; identical-input cross-platform comparison; retained fixtures |
| Independence | Import-graph tests: `reference` uses NumPy and the standard library only; `analysis` does not import `reference` |
| Statistics | `scripts/m2_3/` archive, generate-once, analyse on three platforms (M2.2 workflow); the stimulus is stored in the archive (fixes LIM-94 for M2.3) |

### R10. Mutation strategy (additions to §11)

The additional mutations are:
- omitting J_{−n} = (−1)^n J_n;
- treating reflection below 0 Hz as aliasing;
- omitting the interpolation-kernel response;
- leaving quantisation lines unexplained;
- adding unidentified content into the alias total;
- letting the profile change a measured value;
- making the sampling convention at discontinuities wrong;
- ignoring the decimation filter in oversampled predictions.

Each needs a targeted deterministic counterexample, or a contract-level test with an independent expected value and a material violation. An unexposed mutation is reported, never claimed.

### R11. Reporting fields (review document 13 §16)

Per condition:
- intended component frequencies;
- expected folded frequencies, as (k, m, sign r) and exact rational values;
- measured folded frequencies;
- amplitudes with CI;
- phases where meaningful (coherent, aligned);
- total identifiable alias power;
- alias-to-signal ratio (full band and below a declared frequency);
- worst identifiable alias component;
- alias behaviour as a function of f0 (sweep);
- noise floor;
- leakage floor;
- reference uncertainty (convergence record);
- identifiability (status per line);
- measurement validity (gate conditions);
- trust status;
- **unresolved collisions listed explicitly**;
- profile, finding class and verdict, in a separate evaluation block (R13).

### R12. Cross-platform validation

As M2.2 cycle 3:
- one generated archive with per-array and per-capture SHA-256;
- analysis on macOS ARM64, Windows x64 and Linux x64;
- comparison of outcomes with stated estimate tolerances.

Two differences from M2.2:
- the stimulus arrays are stored (generator revision with stored stimulus), so regeneration differences (LIM-94) cannot affect M2.3 inputs;
- frequency plans are exact rationals, identical on every platform.

### R13. Heritage DSP Protection Policy (owner, 2026-12-01; `docs/governance/HERITAGE_DSP_PROTECTION_POLICY.md`)

- **Profiles.** P1 Reference / High Fidelity, P2 Heritage / 8-bit, P3 Heritage / Vintage Sampler, P4 Creative / Character DSP. Each has its own objectives, reference behaviour, acceptance criteria and permitted characteristics. All four are proposed for independent review; none is approved.
- **Separation.** Measurement → characterisation record (profile-independent) → evaluation under a declared profile → verdict and finding class. A test proves the measured values are identical under every profile.
- **Finding classes:**
  - confirmed engineering defect;
  - potential engineering defect;
  - intentional DSP characteristic;
  - historically documented hardware characteristic;
  - unverified emulation characteristic;
  - optional improvement;
  - measurement limitation.

  Intentional characteristics never enter the defect backlog because of inferior conventional fidelity.
- **No automatic "fix" recommendations.** M2.3 reports never recommend band-limiting, oversampling, dithering, a higher bit depth or new interpolation for an engine under P2 or P3. Such options may appear only as *optional improvement*, flagged as a protected change needing justification and owner approval.
- **Heritage fixtures** (R4: quantised playback, ZOH reconstruction, the dual-profile capture) are planned. No product code is read or changed. The reference measurements of Paula's protected engines follow the plan in the policy document and need product integration (M3) and owner authorisation.

### R14. Distinguishing causes of harshness (review document 13 §18)

DSP-Lab must not equate harshness with aliasing. Mechanisms and their discriminating measurements:

| Mechanism | Signature | Measurement |
|---|---|---|
| Aliasing | lines at folded frequencies; a fold moves at k · sign(r) times the fundamental's rate under a pitch sweep (§2.2: the sign of the folded residual, not the parity of m) | M2.3 fold identification and sweep-slope test |
| Insufficient band limitation, imaging | energy near fs/2; images at m fs_low ± f | M2.3 classification E; M2.4 |
| Poor interpolation | images at multiples of the table rate; pitch-dependent | M2.3 B |
| Modulation discontinuities | broadband, time-localised clicks at transitions | time-localised residual and step detection (M2.3 B transitions; M2.6) |
| Nonlinear artifacts | harmonics and IMD growing with level | M2.5 (folded part in M2.3 C) |
| Quantisation | level-dependent lines or noise | M2.3 C quantiser references |
| Intended bright spectrum | strong harmonics below fs/2 | characterised, **not a defect** |
| Frequency-response emphasis | linear high-frequency gain | M2.1 transfer function |

A perceptual statement ("harsh", "buzzy") needs listening evidence. DSP-Lab reports the mechanisms that are present, with their levels, and makes no perceptual claim.

### R15. Implementation sequence (each step a reviewable checkpoint, after authorisation)

1. Reference module and fold calculator with analytic tests.
2. Shared line estimator and statistics on synthetic spectra.
3. A: oscillators.
4. C: nonlinear and quantiser.
5. D: FM / PM.
6. B: wavetable interpolation.
7. E: resampling-artifact classification.
8. Profile layer, finding classes and gate extension.
9. Mutation suite.
10. Configuration 8.0.0 candidate.
11. Pre-registration, calibration, freeze, held-out, cross-platform run.
12. Completion report and independent review.

### R16. Proposed acceptance criteria (to be pre-registered before calibration)

1. Every exact fold of the fixtures is found with the correct (k, m, sign r) and classification level. Frequencies agree with the exact prediction within the estimator resolution; amplitudes lie within their CI, with coverage 95 % ± binomial.
2. Negative controls: one-sided CP upper bound of trusted false alias reports < 1 % per control family. The intended bright spectrum, leakage, imaging, quantisation-explained lines and FM reflection are never reported as aliasing.
3. Collisions: 100 % reported as not separable; 0 attributions.
4. Detection: Pd within the Marcum-Q interval at each pre-registered a/σ.
5. References: every converged reference meets the §6.4 margins, with a convergence record.
6. Profile separation: identical characterisation under P1–P4. Verdicts follow only the profile.
7. Mutations: every R10 and §11 mutation exposed, or justified at contract level.
8. Cross-platform: 0 outcome differences on identical archived inputs.
9. M1, M2.1 and M2.2 results and the default configuration unchanged. Runtime within the provisional budgets (`docs/governance/RUNTIME_POLICY.md`).

### R17. Product relevance (planning only; review document 13 §17)

| Product | M2.3 capabilities that could later support it |
|---|---|
| Paula's Revenge | A (built-in oscillators, acid synthesiser), C (drive and saturation; the held 4× drive oversampling), B and E (wavetable and sample playback, the held BLEP and SRC changes). The heritage engines are evaluated under P2 / P3 only |
| CRAFTY | B (wavetable behaviour, harmonic preservation, interpolation), A (pitch-dependent aliasing), E (SRC investigation; characterisation in M2.4) |
| HELIX | B (wavetable morphing), D (FM / PM), A (oscillator spectral quality) |
| MUTATOR | A, B (hybrid oscillators, wavetable design), D (modulation artifacts), C (nonlinear); embedded performance is outside DSP-Lab's measurement scope |

No product repository is read or modified for this specification.

### R18. Paula coordination (review document 13 §20)

Paula's Revenge is in owner testing (Private Beta 1); its GUI programme continues independently towards Private Beta 2. DSP-Lab work does not delay it.
- `PRV_DSP_BLEP_OSC`, `PRV_DSP_CRAFTY_SRC` and `PRV_DSP_DRIVE_OS4` remain held until validated. Under the heritage policy, if any of them touches a protected engine it is a protected change.
- Formal product integration is M3 and needs separate authorisation.

### R19. Implementation status (review document 16, §19 step 7)

| R15 step | Status | Where |
|---|---|---|
| 1. Reference module and fold calculator with analytic tests | **done** (Stage A). `reference/aliasing.py` (R2) is replaced by C13's split: production `analysis/folding.py` (integration authority); references `reference/folding.py`, `phase.py` and `convergence.py`, with `kernels.py` (M2.4), `series.py` (M2.6) and `nonlinear.py` (M2.5) owned by the workstreams | `tests/analytic/test_folding.py` (LAB-FOLD-001…010, LAB-PHASE-001/002, LAB-CONV-001…003) |
| 2. Shared line estimator and statistics | **implemented, candidate** (Stage B, checkpoint 17 §4). Contract C19; `analysis/lines.py` (`spectrum.lines` revision 1), frozen at `32dbceb`; candidate configuration 8.0.0 (not promoted; default 4.0.0). Pre-registered at `57e74c7` with amendment 1 at `80b8cb2`, both before any evaluation. Study run once on the freeze: ST-1…ST-6 and SB-10 met. SB-3 and SB-4 were checked against the independent M2.6 reference, and so was the canonical ρ | `docs/M2_3_STAGE_B_PREREGISTRATION.md`; `tests/analytic/test_lines.py`; LAB-LINE-001…005, N01; `tests/integration/test_lines_reference_m2_6.py` (LAB-LINE-R01…R03); `results/m2.3/stage_b/statistics.json`; `docs/reports/M2_3_STAGE_B_EVIDENCE.md` |
| 3. A: oscillators | **implemented, candidate (Stage C, checkpoint 18 §2).** Contract C20; `docs/M2_3_STAGE_C_DESIGN.md`, committed before the code (`7f09e85`), with amendment 1. Modules: `analysis/aliasing.py` (`aliasing.identify` revision 1); `runner/line_gate.py` (LIM-101 line-claim gate, revision 1); `runner/aliasing_entry.py`; `signals/oscillators.py`. Analytic acceptance C-1…C-7, including 9 mutations. Statistics deferred to a pre-registered study (step 11). Configuration 8.0.0 unchanged and not promoted | `tests/analytic/test_aliasing_stage_c.py`; LAB-ALIAS-001…006, N01 |
| 3b. A: oscillator reference models | **implemented, candidate (Stage D, checkpoint 19 §3).** Design `docs/M2_3_STAGE_D_DESIGN.md`, committed before the code (`2977f7f`), with amendment 1. `runner/oscillator_models.py` (revision 1): series, band-limited, hard sync, PM/FM, wavetable (hold, linear) and exact sampled models; fixture devices in `signals/oscillators.py`. Analytic acceptance D-1…D-9 with 8 mutations. Stage A, B and C unchanged; 8.0.0 not promoted | `tests/analytic/test_oscillator_models_stage_d.py`; LAB-OSC-001…007, N01 |
| 4. C: nonlinear and quantiser aliasing; image role | **implemented, candidate (Stage E, OWNER-026).** Design `docs/M2_3_STAGE_E_DESIGN.md`, committed before the code (`8b3c22e`). `runner/nonlinear_models.py`; additive `IMAGE` role in `analysis/aliasing.py`; fixture devices in `signals/nonlinear_devices_stage_e.py`. Stages A–D unchanged; 8.0.0 not promoted; statistics deferred | `tests/analytic/test_nonlinear_models_stage_e.py`; LAB-NLA-001…008, N01 |
| 5–12 | not started | — |

Stage A carries no measurement configuration and no `METHOD_ID`. Stage B adds `spectrum.lines` revision 1 to the method registry. It is used only under configuration 8.0.0, in the LAB-LINE cases, and is not wired into any CLI command. The default configuration (4.0.0) is unchanged. Stage C (resampler, wavetable and oscillator fixtures, R15 step 3 onwards) has not started. Preparation of the later stages is limited to the plans of M2.4–M2.6.

## 15. Bibliography (re-verified 2026-12-01 by web search; DOI or publisher links)

Sampling, spectral analysis and estimation:
- C. E. Shannon, "Communication in the Presence of Noise", *Proc. IRE* 37(1):10–21, 1949.
  https://doi.org/10.1109/JRPROC.1949.232969
- S. O. Rice, "Mathematical Analysis of Random Noise", *Bell System Technical Journal* 23(3):282–332, 1944 (concluded
  in 24(1):46–156, 1945). https://doi.org/10.1002/j.1538-7305.1944.tb00874.x
- D. C. Rife and R. R. Boorstyn, "Single-Tone Parameter Estimation from Discrete-Time Observations", *IEEE Trans.
  Information Theory* 20(5):591–598, 1974. https://doi.org/10.1109/TIT.1974.1055282
- F. J. Harris, "On the Use of Windows for Harmonic Analysis with the Discrete Fourier Transform", *Proc. IEEE*
  66(1):51–83, 1978. https://doi.org/10.1109/PROC.1978.10837
- P. D. Welch, "The Use of Fast Fourier Transform for the Estimation of Power Spectra", *IEEE Trans. Audio and
  Electroacoustics* 15(2):70–73, 1967. https://doi.org/10.1109/TAU.1967.1161901 (standard reference; DOI not
  re-checked in this revision)
- S. M. Kay, *Fundamentals of Statistical Signal Processing, Vol. I: Estimation Theory*, Prentice Hall, 1993,
  ISBN 0-13-345711-7; *Vol. II: Detection Theory*, Prentice Hall, 1998, ISBN 0-13-504135-X.
- C. J. Clopper and E. S. Pearson, "The Use of Confidence or Fiducial Limits Illustrated in the Case of the Binomial",
  *Biometrika* 26(4):404–413, 1934. https://doi.org/10.1093/biomet/26.4.404 (JSTOR: https://doi.org/10.2307/2331986)
- G. H. Golub and C. F. Van Loan, *Matrix Computations*, 4th ed., Johns Hopkins University Press, 2013,
  ISBN 978-1-4214-0794-4.
- NIST Digital Library of Mathematical Functions, §10.12 (Bessel generating function and Jacobi–Anger expansions).
  https://dlmf.nist.gov/10.12

Resampling and multirate:
- R. E. Crochiere and L. R. Rabiner, "Interpolation and Decimation of Digital Signals — A Tutorial Review", *Proc.
  IEEE* 69(3):300–331, 1981. https://doi.org/10.1109/PROC.1981.11969
- J. O. Smith III, *Digital Audio Resampling Home Page*, CCRMA, Stanford University. https://ccrma.stanford.edu/~jos/resample/

Synthesis and antialiasing:
- J. M. Chowning, "The Synthesis of Complex Audio Spectra by Means of Frequency Modulation", *J. Audio Eng. Soc.*
  21(7):526–534, 1973. https://www.aes.org/e-lib/browse.cfm?elib=1954
- N. Tomisawa, "Tone Production Method for an Electronic Musical Instrument" (feedback FM), US Patent 4,249,447,
  granted 1981-02-10. https://patents.google.com/patent/US4249447
- T. Stilson and J. O. Smith, "Alias-Free Digital Synthesis of Classic Analog Waveforms", *Proc. ICMC* 1996.
  https://quod.lib.umich.edu/i/icmc/bbp2372.1996.101
- E. Brandt, "Hard Sync Without Aliasing", *Proc. ICMC* 2001, pp. 365–368. http://www.cs.cmu.edu/~eli/papers/icmc01-hardsync.pdf
- V. Välimäki and A. Huovilainen, "Antialiasing Oscillators in Subtractive Synthesis", *IEEE Signal Processing
  Magazine* 24(2):116–125, 2007. https://doi.org/10.1109/MSP.2007.323276
- V. Välimäki and A. Huovilainen, "Oscillator and Filter Algorithms for Virtual Analog Synthesis", *Computer Music
  Journal* 30(2):19 ff., 2006. https://doi.org/10.1162/comj.2006.30.2.19
- V. Välimäki, J. Nam, J. O. Smith and J. S. Abel, "Alias-Suppressed Oscillators Based on Differentiated Polynomial
  Waveforms", *IEEE Trans. Audio, Speech, and Language Processing* 18(4):786 ff., 2010.
  https://doi.org/10.1109/TASL.2009.2026507
- J. Nam, V. Välimäki, J. S. Abel and J. O. Smith, "Efficient Antialiasing Oscillator Algorithms Using Low-Order
  Fractional Delay Filters", *IEEE Trans. Audio, Speech, and Language Processing* 18(4):773 ff., 2010.
  https://doi.org/10.1109/TASL.2009.2035039
- V. Lazzarini and J. Timoney, "New Perspectives on Distortion Synthesis for Virtual Analog Oscillators", *Computer
  Music Journal* 34(1):28–40, 2010. https://mural.maynoothuniversity.ie/4104/1/VL_New_perspectives.pdf
- J. D. Parker, V. Zavalishin and E. Le Bivic, "Reducing the Aliasing of Nonlinear Waveshaping Using Continuous-Time
  Convolution", *Proc. DAFx-16*, Brno, 2016. https://dafx.de/paper-archive/details/vem_XXF5qBbfiWOH2RVVAA
- S. Bilbao, F. Esqueda, J. D. Parker and V. Välimäki, "Antiderivative Antialiasing for Memoryless Nonlinearities",
  *IEEE Signal Processing Letters* 24(7):1049–1053, 2017. https://doi.org/10.1109/LSP.2017.2675541
- F. Esqueda, S. Bilbao and V. Välimäki, "Aliasing Reduction in Clipped Signals", *IEEE Trans. Signal Processing*
  64(20):5255–5267, 2016. https://doi.org/10.1109/TSP.2016.2585091
- M. Holters, "Antiderivative Antialiasing for Stateful Systems", *Proc. DAFx-19*, Birmingham, 2019
  (https://dafx.de/paper-archive/details/lp5GcJOo79OBkfcMfN3N_g); extended in *Applied Sciences* 10(1):20, 2020.
  https://doi.org/10.3390/app10010020

Items whose details were not re-checked in this revision are marked; every other entry was matched against a
publisher, DOI registry or indexing record on 2026-12-01. Page ranges that the records did not show are given as in
revision 1 and must be confirmed before the specification is frozen.
