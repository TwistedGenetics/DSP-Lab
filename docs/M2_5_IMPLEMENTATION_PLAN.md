# M2.5 implementation plan: nonlinear DSP analysis (specification only)

Status: **specification and research only** (Workstream D of owner directive 15, "Accelerated Parallel Research and
Development Programme", `docs/governance/reviews/2026-12-01_15_OWNER_ACCELERATED_PARALLEL_PROGRAMME.txt` §3). No
M2.5 source code, lab case, configuration or production fixture generator exists or may be written until M2.5 is
separately authorised. M2.2 closure and the M2.3 authorisation checkpoint are not affected. M3 is not authorised.

Revision 1, branch `research/m2.5-nonlinear` from `4d9e57a`. The structure follows `docs/M2_3_IMPLEMENTATION_PLAN.md`
Part B. The shared conventions are `docs/MATHEMATICAL_CONTRACTS.md` (proposed, C1–C13). This plan does not edit them;
the changes it needs are in N17.

Labels:
- **Established**: a standard mathematical result or published method, with a cited source;
- **Proposed**: an engineering choice of this plan that needs validation before it is relied on;
- **Verified here**: checked numerically in this cycle by a script in `scripts/research/m2_5/`, with its output in
  `results/research/m2_5/` (N3.9 lists every such claim, its script and its number).

Bibliographic records in N19 were checked on 2026-12-01. For most of the papers and standards, only the record (and
the abstract, where shown) was read, not the full text. A formula attributed to such a source is therefore also
derived in this plan, and verified here where it matters.

Notation: fs sample rate; N analysis length; f0 fundamental; A drive amplitude (peak, C4); g a memoryless
nonlinearity; b_k the cosine coefficient of g(A cos u) (so g(A cos u) = Σ_k b_k cos ku); c_k a cosine-phase complex
amplitude (C3); ψ_k = arg c_k − k arg c_1 the relative harmonic phase (N17.1).

## N1. Final scope and boundaries

M2.5 characterises the **in-band, intended-order** behaviour of nonlinear processors:
- what the nonlinearity does to amplitude, harmonics and intermodulation, as a function of level and frequency;
- how far a device departs from its best linear approximation;
- whether the nonlinearity has memory, or the device is time-variant.

It does not identify nonlinear models: no Volterra kernels, no block-structure estimation. Memory and dynamic
nonlinearity are **detected**, not modelled.

| Capability | In M2.5 | Boundary |
|---|---|---|
| A. Static transfer curves | Estimate y = g(x) for devices consistent with memorylessness. Clip levels c₊ and c₋, knee and asymmetry, DC shift versus level, smoothness class (decay of b_k) | Curves with attack/release (compressors, limiters, gates): M2.8 |
| B. Harmonic distortion versus level and frequency | Per-order complex amplitudes with confidence intervals, relative phase ψ_k, level and frequency sweeps, local level slopes. Full-order THD with noise separation (M2-REQ-005, LIM-05). Folded orders labelled using M2.3 (M2-REQ-003, LIM-06) | The M1 THD (`distortion.harmonic-ls` rev 1) stays unchanged; M2.5 adds a method. Folded (aliased) content: M2.3 C |
| C. Intermodulation | Two-tone: a modulation layout (SMPTE RP 120 frequencies) and a close equal-level pair (difference-frequency and CCIF-type layouts). Multitone: random-phase multisines, odd and random-odd designs. Every product line individually, plus named aggregates | Standard conformance (AES17-2020 §6.3.5/6.3.6, IEC 60268-3) is **not claimed** until the texts are read (N18) |
| D. Waveshaping, saturation, clipping | Hard, soft, asymmetric and one-sided clipping; polynomial and Chebyshev waveshapers; biased (asymmetric) saturation; DC shift | Waveshaped *oscillators* (phase distortion, wavefolding as a sound source): M2.6 |
| E. Nonlinear residual and BLA | BLA from periodic random-phase multisines, with confidence. Noise, total and stochastic nonlinear variances. Residual y − BLA·x. Odd and even detection lines | The H estimator itself is M2.1 (periodic steady state); M2.5 adds realisations and statistics |
| F. Oversampling and ADAA as measured properties | Small-signal linear response (droop, delay); in-band deviation from the ideal static curve; latency; behaviour of the ill-conditioning fallback | Folded residual: M2.3 C. Characterisation of the up/down filters: M2.4 |
| G. Memory effects, dynamic nonlinearity | **Detection only**: relative-phase test, level-versus-frequency test, periodicity test | Identification: not planned. Envelope-dependent gain: flagged and referred to M2.8 |
| H. Nonlinear measurement validity | Coherent plans, settling, level dependence, time variance, noise and leakage floors, stimulus purity, folding collisions, sweep synchronisation | Uncertainty budget: M2.10 |

**Boundaries in detail.**
- **M2.1** (`transfer.linearity-assessment` rev 2): that method labels a device `level_dependent`, `time_varying` or
  `lti_consistent`. M2.5 never changes those labels. It quantifies the behaviour behind them, and addresses LIM-41
  (noise-sensitive sweep harmonic test) and LIM-45 (nonlinearity labelled, not quantified) with separate methods. The
  M2.1 opt-in acausal-energy test stays as accepted.
- **M1 THD**: unchanged. On coherent fixtures, M2.5's harmonic profile must reproduce the M1 THD within the M1
  tolerances. This is a regression check, not a replacement.
- **M2.3**: owns folding, the fold calculator, collisions, the line estimator and the quantiser references. Every
  M2.5 frequency plan is checked with the fold calculator. An M2.5 line that is a fold is labelled and left to M2.3.
  An IMD product that collides with a fold takes M2.3's status `collision_unresolved` (N5.1; verified example in
  N3.4).
- **M2.4**: characterises the resampling filters of oversampled processors. M2.5 takes their responses as declared
  inputs.
- **M2.6**: oscillators, including nonlinear synthesis methods used as sound sources.
- **M2.8**: dynamics. The rule: if the gain depends on signal history longer than one stimulus period (an envelope),
  the device belongs to M2.8. M2.5 reports `dynamic_nonlinearity_suspected` and does not estimate time constants.
- **M2.10**: uncertainty budgets. M2.5 gives per-measurement statistical intervals only
  (`uncertainty.status = statistical_only`, C8).
- **M2.11**: non-finite output, overflow and recovery of nonlinear processors.

**Characterisation first** (Heritage DSP Protection Policy; OWNER-005). Every M2.5 output is an objective
characterisation: values, uncertainty, validity and trust. Distortion, saturation, clipping and quantisation are
never defects in themselves. Profile evaluation is a separate layer (N13).

## N2. Module boundaries and shared-primitive dependencies

| Module (planned) | Responsibility | May import | Must not import |
|---|---|---|---|
| `dsp_lab/reference/nonlinear.py` | Exact references not already planned in M2.3 `reference/aliasing.py`: multi-tone product enumeration (exact rationals); finite-F BLA expectations; swept-sine delay and synchronisation; ADAA1 linear response and polynomial kernels; a-priori quadrature tail bounds | NumPy, standard library, `dsp_lab.reference.aliasing` (M2.3) | `dsp_lab.analysis`, `dsp_lab.runner`, `dsp_lab.signals`, SciPy (C10; existing import test) |
| `dsp_lab/analysis/nonlinear.py` | Harmonic profile versus level and frequency; IMD; static curve; memory tests; periodicity (time-variance) test; validity record | `analysis.lines` (M2.3), `analysis.transfer` and `analysis.linearity` (M2.1, read only), `analysis.spectrum`, `config`, `errors` | `dsp_lab.reference` |
| `dsp_lab/analysis/bla.py` | Multisine BLA over realisations and periods: noise, total and stochastic variances; detection lines | `analysis.transfer` (periodic estimator), `analysis.lines`, `config`, `errors` | `dsp_lab.reference` |
| `dsp_lab/analysis/sweep_harmonics.py` | Synchronised-sweep deconvolution, harmonic response separation, noise-referenced thresholds | `analysis.impulse` (M2.1), `analysis.spectrum`, `config`, `errors` | `dsp_lab.reference` |
| `dsp_lab/signals/` additions | Synchronised exponential sweep (**new function**; `exponential_sweep` stays byte-for-byte unchanged); coherent two-tone; odd and random-odd multisine designs; stepped-level sequences | as today | analysis |
| `dsp_lab/signals/processors.py` additions | Mock devices: polynomial, asymmetric clip, biased tanh, Hammerstein, Wiener, slew limiter, ADAA1 (with and without fallback), oversampled nonlinearity with declared FIR. Coordinate with M2.3 C, so there is one implementation | as today | analysis |
| `dsp_lab/runner/cases_m2_5.py` | Lab cases | analysis, reference (expected values), policy | — |
| `dsp_lab/runner/measurement_gate.py` (extension) | Nonlinear validity conditions; the profile layer is shared with M2.3 R13 | analysis results only | analysis internals |
| `scripts/m2_5/` | Calibration and held-out archives, mutation fixtures, performance | all | — |

**Shared primitives** (C13). M2.5 creates no parallel implementation of any of them.

| Primitive | Owner | M2.5 use | Status at this revision | Provisional research reference used here |
|---|---|---|---|---|
| FFT, windows, PSD (C1, C5, C7) | `analysis/spectrum.py` | every line and noise estimate | implemented | `numpy.fft` and own direct sums (`_common.direct_dft_bins`) |
| Fold calculator, exact plans (C2) | M2.3 `reference/aliasing.py` | plan feasibility, labelling folds, IMD–fold collisions | planned | `two_tone_imd_polynomial.folded_prediction` (**provisional, research only**) |
| Line estimator with covariance (C3, C8) | M2.3 `analysis/lines.py` | harmonics, IMD products, multitone lines | planned | coherent rectangular-window bins (`_common.complex_amplitude_from_bin`); no covariance (**provisional**) |
| Chebyshev expansion, clip and staircase coefficients, periodic quadrature | M2.3 `reference/aliasing.py` (R2, R3) | ground truth for every static fixture | planned | V1, V2, V5 scripts (**provisional**) |
| Convergence records (C10) | Workstream F | quadrature references | not started | the records in V2 and V5 (format to be replaced) |
| Validity, trust and gate (C9) | `runner/measurement_gate.py` | nonlinear conditions | implemented (M2.2 scope) | — |
| Profiles, finding classes | heritage policy, evaluation layer (M2.3 R13) | N13 | planned | — |
| Periodic H estimator, linearity labels | M2.1 `analysis/transfer.py`, `analysis/linearity.py` | BLA and level labels | implemented, accepted | — |

**Independence.** Expected values in M2.5 tests come from `reference` (exact rationals, closed forms) or from
converged, independently computed quadrature. They never come from the analyser. The research scripts here import
neither `dsp_lab.analysis` nor `dsp_lab.reference`; each JSON records `imports_dsp_lab_analysis: false`. V4 imports
`dsp_lab.signals.generators`, a stimulus generator, only to observe its output.

## N3. Independent references, applicability and convergence limits

### N3.1 Polynomial nonlinearities: Chebyshev (binomial) expansion — Established; Verified here (V1)

cos^n u = 2^{−n} Σ_{j=0..n} C(n, j) cos((n − 2j)u), from the binomial expansion of ((e^{ju} + e^{−ju})/2)^n. So for
g(x) = Σ a_n x^n and x = A cos(u + φ):
- b_k = Σ_{n ≥ k, n − k even} a_n A^n 2^{1−n} C(n, (n − k)/2) for k ≥ 1;
- b_0 = Σ_{n even} a_n A^n 2^{−n} C(n, n/2), the DC shift;
- c_k = b_k e^{jkφ} (cosine phase, C3).

The expansion is finite (k ≤ deg g) and exact in rational arithmetic. The same identity gives the Chebyshev
waveshaper: T_n(cos u) = cos nu. It produces a pure n-th harmonic only at A = 1. At A = 1/2, T₅ gives
(b₁, b₃, b₅) = (15/16, −15/32, 1/32) (Le Brun 1979 for the synthesis use; record verified, text not read).

- **Applicability:** polynomial g; finite order. A sampled period of P samples recovers every order exactly only when
  P > 2 deg g (no fold). With P = 2 deg g, the top order sits at Nyquist, and its error was 5.9 × 10⁻² in V1.
- **Verified here (V1):** five polynomials (cubic, asymmetric cubic, quintic, asymmetric quintic with offset, T₅), 4
  amplitudes, 3 drive phases, P = 64. Maximum |c_k(exact) − c_k(direct DFT)| = 8.4 × 10⁻¹⁵, and 9.9 × 10⁻¹⁵ with
  `numpy.fft.rfft`. The C3 sine-phase conversion φ_sin = arg c + π/2 is consistent to 3.5 × 10⁻¹² rad; the worst case
  is the smallest coefficients.

### N3.2 Hard clipping (symmetric, asymmetric, one-sided): closed form — Proposed derivation; Verified here (V2)

Write clip(x) = x − (x − c₊)₊ + (−x − c₋)₊. For x = A cos u and c < A, let t = arccos(c/A). The pulse (A cos u − c)₊
has the coefficients
- p₀ = (A/π)(sin t − t cos t);
- p₁ = (A/π)(t − sin t cos t);
- p_k = (2A/π)[sin((k−1)t)/(2(k−1)) + sin((k+1)t)/(2(k+1)) − cos t sin(kt)/k] for k ≥ 2.

The negative-side pulse is the same function shifted by π, with coefficients (−1)^k p_k(t₋). Hence:
- DC = p₀(t₋) − p₀(t₊);
- b₁ = A − p₁(t₊) − p₁(t₋);
- b_k = −p_k(t₊) + (−1)^k p_k(t₋).

Symmetric clipping (t₊ = t₋) removes the even orders. Then, for odd k ≥ 3,
b_k = (2A/π)[sin((k+1)t)/(k(k+1)) − sin((k−1)t)/(k(k−1))], and b₁ = (A/π)(π − 2t − sin 2t) + (4c/π) sin t.

**A-priori tail bound — Established.** Integrating by parts twice gives |b_k| ≤ V/(πk²), where V is the total
variation of the derivative over one period. For any clip of A cos u, V = 4A: clipping does not add variation to
−A sin u.

- **Verified here (V2):** six configurations (symmetric c/A = 0.9, 0.5, 0.1; asymmetric 0.6/0.9; one-sided 0.3; no
  clipping):
  - closed form against adaptive quadrature with the kinks as break points, k ≤ 41: maximum error 1.7 × 10⁻¹⁵;
  - compact symmetric formula against the general one: 1.1 × 10⁻¹⁶;
  - square-wave limit c → 0: relative error 1.6 × 10⁻¹⁰;
  - max k²|b_k| = 1.2405 ≤ 4/π = 1.2732 (c = 0.5, odd k ≤ 401);
  - DC shift −0.0680 (c₊ = 0.6, c₋ = 0.9) and −0.1827 (one-sided, c₊ = 0.3).
- **Convergence finding (Verified here; this drives N17.2).** The periodic trapezoidal rule (an L-point DFT of one
  period) converges algebraically for a kink. Only one configuration (c = 0.5, where t = π/3) showed a clean order 2;
  the others showed observed orders between −1.7 and 5.3. The ratio of the true error of a(2L) to the successive
  difference |a(L) − a(2L)| ranged from 0.03 to **2.20**: a successive-difference rule can *understate* the error by
  more than 2×. The a-priori bound (V/π)Σ_{m≥1}[(mL−k)⁻² + (mL+k)⁻²] held in every row (L = 2⁷…2¹⁶). Non-smooth
  references must therefore use the closed form or the tail bound.

### N3.3 Smooth saturation (tanh and other analytic g): periodic quadrature — Established; Verified here (V5)

For analytic g, the trapezoidal rule converges geometrically, at the rate of the coefficient decay (Trefethen and
Weideman 2014; record verified). For g = tanh(d·), g(A cos u) is analytic in the strip |Im u| < η, with
η = asinh(π/(2dA)), the nearest singularity of tanh. So |b_k| = O(e^{−(η−ε)k}).

- **Verified here (V5):**
  - fitted decay rates 1.8624, 0.72129 and 0.19527 against η = 1.8623, 0.72123 and 0.19511 (dA = 0.5, 2, 8);
  - trapezoid against adaptive quadrature: ≤ 1.8 × 10⁻¹⁵ for k ≤ 31;
  - required L for an error below 10⁻¹⁴: 64, 128 and 256 points respectively. Successive differences are
    conservative here: they equal the error of the coarser grid;
  - even orders and DC of symmetric tanh: ≤ 7.6 × 10⁻¹⁷;
  - a biased tanh(2(x + 0.3)) − tanh(0.6) gives DC −0.3204 and b₂ = −0.2232 (asymmetric saturation).
- **Applicability:** memoryless analytic g. For large drive, η → 0 and the required L grows as about K + 37/η for
  10⁻¹⁶ at orders k ≤ K (e^{−(L−K)η} ≤ 10⁻¹⁶; an extrapolation from V5, not separately verified). The reference is
  "converged" (M2.3 R3 vocabulary), with a convergence record.

### N3.4 Two-tone and multitone products of polynomials: exact combinatorics — Established; Verified here (V3)

By the multinomial theorem, for x = A₁ cos(u₁ + φ₁) + A₂ cos(u₂ + φ₂), the term x^n contributes, for each
(r₁, s₁, r₂, s₂) with sum n,

  n!/(r₁! s₁! r₂! s₂!) (A₁/2)^{r₁+s₁} (A₂/2)^{r₂+s₂}

to the coefficient E(m₁, m₂) of e^{j(m₁u₁ + m₂u₂)}, where m_i = r_i − s_i. The product at m₁f₁ + m₂f₂ > 0 has
c = 2E(m₁, m₂)e^{j(m₁φ₁ + m₂φ₂)} and order q = |m₁| + |m₂|. A term a_n x^n contributes only to orders q ≤ n with
q ≡ n (mod 2), with amplitude ∝ A₁^{n₁}A₂^{n₂}, n₁ + n₂ = n.

For a cubic, this gives the familiar forms:
- IM2: a₂A₁A₂;
- IM3 at 2f₁ − f₂: (3/4)a₃A₁²A₂;
- fundamental: a₁A₁ + a₃((3/4)A₁³ + (3/2)A₁A₂²), including cross-compression;
- DC: a₂(A₁² + A₂²)/2.

- **Verified here (V3):**
  - three polynomials (cubic, quintic, asymmetric quintic), coherent bins (263, 331) of N = 4096 (collision-free up to
    order 5, checked in integers): 13, 18 and 31 products with maximum error 5.6 × 10⁻¹⁷ (direct DFT) and
    1.2 × 10⁻¹⁶ (rfft); content outside the predicted bins ≤ 5.7 × 10⁻¹⁷;
  - all nine cubic closed forms are exact in rational arithmetic;
  - **level slopes:** the 2f₁ − f₂ product of g = x − x³/3 + x⁵/5 (equal tones A) has slope 3.0000, 2.9995, 2.949,
    2.419 and −0.342 dB/dB at A = 0.001, 0.01, 0.1, 0.3 and 0.5. The slope equals the order only asymptotically, and
    it can become negative where the a₃ and a₅ contributions cancel.
- **Fold collisions (Verified here, using the provisional fold calculation).** With the close pair 19 + 20 kHz at
  fs = 48 kHz, a cubic's products above fs/2 fold onto the same observed bins:
  - 3f₁ (57 kHz) and f₁ + f₂ (39 kHz) both land on 9 kHz;
  - 2f₁ + f₂ (58 kHz) and 2f₁ (38 kHz) both land on 10 kHz.

  The DFT matched the coherent folded sum with conjugation (C3, M2.3 §3.1) to 5.9 × 10⁻¹⁷. At fs = 192 kHz the same
  layout is collision-free. The SMPTE-frequency layout (60 Hz + 7 kHz, 4:1) at 48 kHz is collision-free to order 3.
- **Multitone:** exact enumeration costs O(F^q) combinations. For F tones only counting arguments are used (N3.6),
  not enumeration.
- **Standards.**
  - SMPTE RP 120-2005 (verified): 60 Hz and 7 kHz, each within ±3 %; the high tone 12 dB ± 1 dB below the low tone;
    the reading is a "percentage modulation of the high-frequency component after removal of the low-frequency
    component" (demodulation).
  - AES17-2020 has §6.3.5 "Difference-frequency distortion" and §6.3.6 "Modulation distortion" (table of contents
    verified). Their definitions were not read.
  - An Audio Precision note describes demodulation (SMPTE), selective (MOD), DFD (IEC 60118/60268) and CCIF methods,
    and states that DFD and CCIF differ by 6.02 dB through their reference.

  DSP-Lab's selective-line quantities are therefore **Proposed** DSP-Lab definitions (N5.2). No standard conformance
  is claimed.

### N3.5 Exponential swept sine: harmonic delay and synchronisation — Established; Verified here (V4)

For x(t) = sin φ(t), φ(t) = 2πf₁L(e^{t/L} − 1), L = T/ln(f₂/f₁) (Farina 2000), the instantaneous frequency is
f₁e^{t/L}. Since k f₁e^{t/L} = f₁e^{(t + L ln k)/L}, harmonic k follows the fundamental's trajectory advanced by

  Δt_k = L ln k = T ln(k)/ln(f₂/f₁),

and after deconvolution it appears at −Δt_k. For the phase, kφ(t) = φ(t + Δt_k) − 2πf₁L(k − 1). The harmonic copies
are phase-synchronised for every k **if and only if f₁L is an integer**. That is the synchronised swept sine of
Novák et al. (2015; the abstract states that "a synchronization procedure is necessary for the proper analysis of
higher harmonics"), and the reason for the rounding of L in Novák et al. (DAFx-09). The derivation is given here
because the papers' texts were not read.

For a sine drive, the Chebyshev mapping of N3.1 gives the harmonic responses. With y = x + a₂x² + a₃x³:
- the k = 1 response is 1 + 3a₃/4;
- the k = 2 response is −(a₂/2)·j (a cosine-type term);
- the k = 3 response is −a₃/4.

- **Verified here (V4).** f₁ = 40 Hz, f₂ = 4 kHz, fs = 48 kHz:
  - the identity holds to 6.0 × 10⁻¹¹ on the sample grid;
  - without the phase term, the identity holds to 5.9 × 10⁻¹¹ when f₁L = 17, and fails by ≥ 0.68 when
    f₁L = 17.37.
- **Deconvolution check** (a₂ = 0.1, a₃ = −0.2; tapered band 160 Hz–3.2 kHz; analytic band-limited response; peak
  location on a 10⁻⁴-sample grid with parabolic refinement):

  | k | peak-time error (samples) | relative gain error | phase error (rad) |
  |---|---|---|---|
  | 1 | −1.3 × 10⁻⁵ | 7.9 × 10⁻⁶ | −5.7 × 10⁻⁶ |
  | 2 | −3.7 × 10⁻³ | 5.6 × 10⁻⁴ | −5.4 × 10⁻⁴ |
  | 3 | −3.7 × 10⁻⁶ | 1.1 × 10⁻⁶ | −1.1 × 10⁻⁶ |

  These are the synchronised-sweep results: every phase agreed with the prediction within 5.4 × 10⁻⁴ rad. For the
  non-synchronised sweep, the measured phases matched the prediction *including* the extra −2πf₁L(k − 1) term
  (−2.325 rad for k = 2, +1.634 rad for k = 3), within 3.3 × 10⁻⁴ rad. So harmonic phases from a non-synchronised
  sweep are wrong by a known amount.
- **Open (k = 2).** The k = 2 errors are two to three orders of magnitude larger than for k = 1 and k = 3. Removing the DC term a₂/2 did not
  change it (ad-hoc check). The cause is not established; a hypothesis is the onset step of the cosine-type
  component (cos 2φ(0) = 1). See N18.
- **Source observation (V4).** The repository generator `signals.generators.exponential_sweep` equals the Farina form
  exactly (difference 0.0). None of the four M2.1/M1 fixture sweeps is synchronised: f₁L = 29.648, 5.697, 2.848 and
  0.988. That is consistent with M2.1 using the sweep only for an energy diagnostic (R-NOVAK-2015 note in
  `docs/RESEARCH_LIBRARY.md`).

### N3.6 BLA and multisine nonlinear-distortion detection — Established (concept); Proposed (finite-F formula); Verified here (V7)

The BLA of a nonlinear device depends on the stimulus class and level (Pintelon and Schoukens 2012; Schoukens, Vaes
and Pintelon 2016; records verified). For Gaussian input, Bussgang (1952) gives a cross-correlation proportional to
the input autocorrelation, so a memoryless g has BLA E[g′(x)]. For a cubic that is a₁ + 3a₃σ².

**Finite-F exact expectation (Proposed derivation).** Take an odd multisine of F equal tones of amplitude A, with
independent uniform phases, and no DC or Nyquist bin. The phase-cancelling third-order combinations are the self
term, (3/4)a₃A³, and one pair term, (3/2)a₃A³, for each other tone. Every other combination has zero mean, and even
orders land on even bins only. So

  G_BLA = a₁ + a₃A²(3F/2 − 3/4),

which is the Bussgang value a₁ + (3/2)a₃FA² plus −(3/4)a₃A².

- **Verified here (V7), Monte Carlo over independent realisations**, with the standard error from the realisation
  means:

  | F | realisations | exact | Bussgang | Monte Carlo | z vs exact | z vs Bussgang |
  |---|---|---|---|---|---|---|
  | 5 | 20 000 | 0.966250 | 0.962500 | 0.966210 (SE 7.4 × 10⁻⁵) | −0.54 | +50.1 |
  | 21 | 4 000 | 0.846250 | 0.842500 | 0.846798 (SE 4.7 × 10⁻⁴) | +1.17 | +9.19 |
  | 201 | 400 | −0.503750 | −0.507500 | −0.503525 (SE 5.3 × 10⁻³) | +0.04 | +0.74 (not discriminating) |

- **Detection lines (Established parity argument; the design of odd and random-odd multisines is attributed to
  Pintelon and Schoukens 2012, book not read here).**
  - A product of an odd number of odd bins is odd; of an even number, even.
  - **Verified here (V7):** random-odd design (one of every 3 consecutive odd bins left out, P = 4096, 134 tones).
    - With only an even-order term, the odd detection lines are ≤ 1.9 × 10⁻¹⁷; with only an odd-order term, the even
      bins are ≤ 3.2 × 10⁻¹⁷.
    - A linear device leaves both ≤ 1.6 × 10⁻¹⁷.
    - White noise fills both equally: rms 3.1 × 10⁻⁶ on each.

### N3.7 ADAA as a measured property — Established (from the definition); Verified here (V8)

ADAA1 (Parker, Zavalishin and Le Bivic 2016; Bilbao, Esqueda, Parker and Välimäki 2017; records verified) computes
y[n] = (F(x[n]) − F(x[n−1]))/(x[n] − x[n−1]), and falls back to f((x[n] + x[n−1])/2) when the increment is small.
Consequences that follow directly from the definition:
- **Linear interval.** Where f is linear, y is the two-tap mean. So H(ω) = e^{−jω/2} cos(ω/2): a half-sample delay and
  a droop of 20 log₁₀ cos(πf/fs). An ADAA processor has a measurable linear response even at small levels.
- **Polynomial kernel.** For f = x³ the divided difference is exact:
  y = (x[n]³ + x[n]²x[n−1] + x[n]x[n−1]² + x[n−1]³)/4. It is symmetric in its two samples and adds no new orders.

- **Verified here (V8):**
  - |H − e^{−jω/2}cos(ω/2)| ≤ 2.7 × 10⁻¹⁵ (identity, and hard clip inside its linear region);
  - delay 0.500000 samples;
  - droop −0.001, −0.656, −3.014 and −7.793 dB at f/fs = 0.0045, 0.122, 0.250 and 0.366;
  - cubic kernel against exact enumeration: 1.4 × 10⁻¹⁶;
  - ψ₃ stays in {0, π} (1.5 × 10⁻¹⁶), but |c₁| falls from 0.38391 to 0.32276 between f/fs = 0.0045 and 0.122
    (static cubic: 0.384). By N5.6, ADAA1 therefore shows memory through level-versus-frequency, not through ψ_k.
- **Division form.** Its error against the exact kernel grows as the increment shrinks: 4.2 × 10⁻¹¹ at a minimum
  increment of 2.4 × 10⁻⁷ with no fallback. A fallback threshold of 10⁻³ trades this for a midpoint error of
  2.9 × 10⁻⁸.

### N3.8 Oversampled nonlinear processing and quantisers — dependencies

- **Oversampled nonlinearity:** the reference is the unfolded spectrum (N3.1–N3.3) times the declared decimation
  filter's response at each fold. This is M2.3 R3's reference, used unchanged. Filter choice is discussed by Kahles,
  Esqueda and Välimäki (2019; record verified).
- **Quantisers (8-bit and other staircases):** M2.3 R3's staircase reference, used unchanged.

M2.5 adds no new reference for either.

### N3.9 Summary of references and "Verified here" claims

| ID | Claim | Status | Script (`scripts/research/m2_5/`) | Result |
|---|---|---|---|---|
| V1 | Polynomial harmonics by Chebyshev expansion; C3 sine conversion; P > 2 deg g | Established; Verified here | `chebyshev_polynomial_harmonics.py` | max error 8.4 × 10⁻¹⁵; conversion 3.5 × 10⁻¹² rad; P = 2 deg g error 5.9 × 10⁻², P = 2 deg g + 1 error 7.8 × 10⁻¹⁷ |
| V2 | Hard clip (symmetric, asymmetric, one-sided, DC) closed form; tail bound; trapezoid convergence | Proposed derivation; Verified here | `hard_clip_harmonics.py` | vs quadrature 1.7 × 10⁻¹⁵; tail bound held in every row; successive-difference ratio up to 2.20 |
| V3 | Two-tone products by multinomial enumeration; cubic closed forms; level slopes; fold collisions | Established; Verified here | `two_tone_imd_polynomial.py` | 5.6 × 10⁻¹⁷; closed forms exact; slopes 3.000 → −0.342; collisions at 9 and 10 kHz (19/20 kHz, fs 48 kHz) |
| V4 | Δt_k = T ln k/ln(f₂/f₁); synchronisation iff f₁L ∈ ℤ | Established; Verified here | `exp_sweep_harmonic_delay.py` | identity 6.0 × 10⁻¹¹; peak ≤ 3.7 × 10⁻³ samples; phase ≤ 5.4 × 10⁻⁴ rad |
| V5 | tanh quadrature converges geometrically at η = asinh(π/(2dA)) | Established; Verified here | `smooth_saturation_quadrature.py` | rates match η within 0.1 %; vs quadrature 1.8 × 10⁻¹⁵ |
| V6 | ψ_k ∈ {0, π} for memoryless g, delay-invariant; Hammerstein and slew limiter violate it; Wiener and linear-phase post-filters need the frequency test; C3 offset (k−1)π/2; loop area = πA Im c₁ | Proposed; Verified here | `relative_harmonic_phase.py` | see N5.6 table |
| V7 | Finite-F BLA of a cubic; detection-line parity; periodicity separates NL from TV and noise | Proposed (formula, statistic); Verified here | `multisine_bla.py` | z = −0.54 vs exact, +50.1 vs Bussgang (F = 5); see N5.7 |
| V8 | ADAA1 linear response; cubic kernel; ψ invariance; division-form conditioning | Established; Verified here | `adaa_measured_properties.py` | 2.7 × 10⁻¹⁵; delay 0.500000; kernel 1.4 × 10⁻¹⁶ |

Each script runs in about 0.1–7 s, single-threaded (`OMP_NUM_THREADS=1`). Commands are in N3.10.

### N3.10 Verification record

- Environment: CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1, Linux x86_64, worktree `/home/claude/wt/m2.5`, base commit
  `4d9e57a`. Each JSON records interpreter, library versions, platform, commit, a dirty-tree flag, command and
  thread settings.
- Command (from the worktree root), for each script S:
  `OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_5/S.py`.
- Outputs: `results/research/m2_5/{chebyshev_polynomial_harmonics, hard_clip_harmonics, smooth_saturation_quadrature,
  two_tone_imd_polynomial, exp_sweep_harmonic_delay, relative_harmonic_phase, multisine_bla,
  adaa_measured_properties}.json`.
- Random numbers: only V7 uses them (seed root `0x4D325F35`, PCG64). That root is a **research root**. It must be
  excluded from M2.5 calibration and held-out roots (N6).
- Recorded warnings: adaptive quadrature in V2 reported round-off warnings for 237 of 252 coefficient integrals at
  the 10⁻¹⁵ absolute request. The achieved agreement with the closed form (1.7 × 10⁻¹⁵) shows that they did not
  affect the comparison. They are recorded in the JSON.

## N4. Fixtures

Every fixture's truth is exact (rational or closed form) or a converged reference with a convergence record. IDs are
planned, not implemented. Product links are planning only (M2.3 R17); no product code is read.

| Group | Fixture | Truth | Purpose |
|---|---|---|---|
| Correct | F-NL-01: polynomials (cubic, quintic, asymmetric with offset), 4 levels, 2 frequencies | N3.1 exact | harmonic profile, DC shift, static-curve inversion |
| Correct | F-NL-02: Chebyshev waveshapers T₃, T₅ at A = 1 and A = 1/2 | N3.1 exact | level-dependent purity |
| Correct | F-NL-03: hard clip, symmetric c/A ∈ {0.9, 0.5, 0.1}; asymmetric 0.6/0.9; one-sided | N3.2 exact | clip parameters, 1/k² class, DC shift |
| Correct | F-NL-04: tanh at dA = 0.5, 2, 8; biased tanh | N3.3 converged | smoothness class, asymmetry |
| Correct | F-NL-05: two-tone polynomial, collision-free plan; SMPTE-frequency layout; close pair at 192 kHz | N3.4 exact | IMD lines, cross-compression, level slopes |
| Correct | F-NL-06: odd and random-odd multisines through a cubic, F = 5, 21, 201 | N3.6 finite-F exact; parity | BLA with CI, detection lines |
| Correct | F-NL-07: synchronised sweep through a polynomial | N3.5 exact | harmonic responses: delay, gain, phase |
| Correct | F-NL-08: ADAA1 of identity, hard clip and cubic | N3.7 exact | linear response, kernel, fallback |
| Correct | F-NL-09: 2×/4×/8× oversampled tanh and clip with declared FIR (shared with M2.3 C) | N3.8 | in-band deviation, latency |
| Memory | F-NL-10: Hammerstein, Wiener, linear-phase post-filter, slew limiter | exact periodic steady state (DFT-domain filtering; iteration for the limiter) | memory tests (N5.6) |
| Defective | D-NL-01: asymmetric clip declared symmetric (c₋ = 0.9 but declared 0.6) | N3.2 | DC shift and even orders detected |
| Defective | D-NL-02: clip level 0.45 instead of the declared 0.5 | N3.2 | clip-parameter estimate outside its CI |
| Defective | D-NL-03: ADAA1 without fallback, driven by a held (constant) input | N3.7 | NON_FINITE (existing code) or cancellation error |
| Defective | D-NL-04: ADAA1 using the antiderivative of a different curve (that of tanh(2x) applied to tanh(x)) | N3.3 + N3.7 | in-band deviation detected |
| Defective | D-NL-05: "transparent" gain with an unintended −100 dBc cubic | N3.1 | detection near threshold (Pd) |
| Defective | D-NL-06: oversampled processor with an uncompensated filter delay | declared filter | latency reported; no distortion claim |
| Negative control | linear gain, biquad, FIR at 3 levels | no products | no nonlinear claim; BLA level-independent |
| Negative control | noise only; linear device plus noise | — | false-positive rate |
| Negative control | leakage only (non-coherent tone, linear device) | window sidelobes | `below_leakage_floor`, no product |
| Negative control | LFO tremolo (time-varying linear) | periodicity | time variance, **not** nonlinear |
| Negative control | pure (fractional) delay before or after a memoryless g | V6 | no memory flagged |
| Negative control | impure stimulus (stimulus with its own harmonics), linear device | stimulus floor | no device distortion claimed |
| Heritage | H-NL-01: 8-bit quantiser on a sine, coherent and not, with and without dither | M2.3 staircase reference | quantisation lines explained; P2 |
| Heritage | H-NL-02: character saturation: biased tanh, exponential-diode-like clip, tanh then one-pole (tape-like Hammerstein) | N3.2/N3.3, exact filtering | P4 character specification |
| Heritage | H-NL-03: 12-bit quantiser with input clipping (sampler-era model; generic, no historical claim) | M2.3 staircase + N3.2 | P3 characterisation |
| Heritage | H-NL-04: one capture evaluated under P1 and P4 | — | identical values, different verdicts |

## N5. Numerical algorithms

### N5.1 Coherent frequency plans (Proposed; exact integer arithmetic, C2)

1. **Harmonic plans.** f₀ = c·fs/N with gcd(c, N) = 1 and K_max·c < N/2. Folds never land on intended harmonic bins
   below order N − K_max (M2.3 §4.1). Fold positions come from the M2.3 calculator.
2. **Two-tone plans.** Integer bins (k₁, k₂). Every (m₁, m₂) with |m₁| + |m₂| ≤ Q is checked in exact integers: is its
   folded bin distinct, non-zero and not Nyquist? V3 shows that (263, 331) at N = 4096 is collision-free to Q = 5,
   and that the 19/20 kHz pair at fs = 48 kHz is not. The search follows M2.3 §4.2: the nearest feasible pair to the
   target within a declared window, ties to the smaller bins. If none is feasible: `NONLINEAR_PLAN_INFEASIBLE`. If
   the user fixes an infeasible layout, the colliding lines are reported as `collision_unresolved`.
3. **Multitone plans.** Odd or random-odd designs on a period P, with a declared group size (3 is Proposed). The
   highest excited bin satisfies Q·k_max < P/2 when the folded content must be kept out of the analysis (V7 used
   3·k_max < P/2).
4. **Settling and clocks.** Discard T_settle, and analyse an integer number of periods. Stimulus and capture share a
   clock (M2.3 §4.2 item 5).

### N5.2 Line estimation for harmonics and IMD products

- **Coherent plans:** rectangular-window DFT bins. These are exact least squares; C4 gives the amplitudes and C3 the
  complex amplitude.
- **Non-coherent frequencies:** the M2.3 line estimator (`analysis/lines.py`), with its covariance, rank and
  condition reporting. M2.5 does not implement its own.
- **Per line:** amplitude with CI; ψ_k (N17.1); level in `_dbc` or `_db_re_<tone>`; order; (m₁, m₂); detection
  statistic.
- **Named IMD aggregates (Proposed; DSP-Lab definitions, no standard claim; each always reported with its component
  lines):**
  - `imd_mod_rss_ratio`: √(Σ_{n=1..Q−1} |c(f₂ + nf₁)|² + |c(f₂ − nf₁)|²)/|c(f₂)|, with c(f₂) the **output** line at f₂;
  - `imd_d2_db_re_output_sum`: |c(f₂ − f₁)|/(|c(f₁)| + |c(f₂)|), in dB;
  - `imd_d3_db_re_output_sum`: √(|c(2f₁ − f₂)|² + |c(2f₂ − f₁)|²)/(|c(f₁)| + |c(f₂)|), in dB.

  Each name carries its reference (N17.4).
- **Stimulus purity.** The stimulus's own content at every product bin is measured from the stored stimulus array
  (or a loopback capture) and propagated through the BLA. A product within its stimulus-propagated level × 10 dB
  (Proposed) gets `stimulus_distortion_limited`.

### N5.3 Separating distortion from noise and leakage

- **Noise sources** (C6), in order of preference:
  1. inter-harmonic bins of a multi-period record. Over M periods, bins not multiple of M contain only noise and time
     variance (N5.7). Degrees of freedom are 2 per bin;
  2. a noise-only capture, through the same window;
  3. repeat captures: sample covariance of each complex line.
- **Detection.** Product phases are deterministic but unknown, so detection uses unknown-phase Rayleigh/χ²₂
  thresholds t = s√(2 ln(M/P_FA)) with a union bound over all tested products (M2.3 §5.1, §5.4). A signed-normal
  threshold is a mutation (N10).
- **Leakage.** Zero for coherent plans. Otherwise the analytic sidelobe level of the declared window at the product's
  distance from every strong line is computed (C5 table). A product below that floor + 6 dB (Proposed) gets
  `below_leakage_floor`.
- **Totals** (C7): identified product power only. Unidentified in-band content is reported separately. THD+N-like
  residuals are reported apart from identified orders.
- **Full-order THD with noise separation (M2-REQ-005).** The noise expectation in the excluded-order windows is
  estimated from the inter-harmonic or noise reference with its degrees of freedom, and subtracted. The interval
  comes from the χ² distribution of the window sums. The estimate is valid only when the noise-subtracted power
  exceeds its upper confidence bound; otherwise it is an upper bound only. This improves on the M1 `not_valid` label
  (LIM-05) without changing M1.

### N5.4 Level sweeps and static-curve estimation

- **Level sweep.**
  - Stepped levels: Proposed −60 to 0 dBFS in 3 dB steps, each a coherent capture after settling.
  - Per order q: L_q(L_in), and the local slope s_q = ΔL_q/ΔL_in with a delta-method CI. **The slope is reported,
    never assumed to equal q** (V3: 3.000 → −0.342 for a quintic's IM3).
  - Onset level: the lowest level at which a product passes detection.
  - Non-monotone dependence: status `level_dependence_non_monotonic`.
- **Static curve by harmonic inversion** (Established identity, Proposed method). T_k(cos u) = cos ku, so
  g(x) = Σ_k b_k(A) T_k(x/A) on |x| ≤ A, **exactly**, given all real b_k. Preconditions:
  - both memory tests of N5.6 pass: ψ_k ∈ {0, π} makes the b_k real, and the frequency test excludes Wiener-type
    input filtering, for which the inversion would return g at a filtered amplitude, not a static curve of the
    device;
  - no order lost to folding (M2.3);
  - a truncation bound Σ_{k>K}|b_k|, using the decay class (1/k² for kinks, V2; geometric for analytic g, V5).
- **Static curve by direct trajectory** (Proposed). A large-amplitude low-frequency sine; y plotted against x after
  delay alignment.
  - The delay is estimated from arg c₁ against its frequency (or the M1/M2.1 latency).
  - **The loop area alone is not evidence of memory:** it equals πA·Im(c₁) (V6, error ≤ 2.6 × 10⁻¹⁵), so a pure delay
    produces a loop (−0.249 for 3.37 samples).
  - Single-valuedness is tested only after delay and BLA phase are removed.
- **Parametric clip estimates** (Proposed). c₊ and c₋ by least squares of the N3.2 closed form against the measured
  b_k over levels, with CI. Smoothness class from the decay of |b_k|: 1/k (jump, quantiser), 1/k² (kink), geometric
  (analytic, rate η).
- **DC shift versus level:** b₀(A) − b₀(0), with CI. For an asymmetric clip it is non-zero (V2: −0.068 for 0.6/0.9).

### N5.5 BLA estimation with confidence; detection lines

- **Robust multisine method** (the concept follows Pintelon and Schoukens 2012; specifics Proposed):
  - R random-phase realisations × P periods (after settling);
  - Ĝ(k) = mean over realisations of the period-averaged Y/X;
  - noise variance from period-to-period variation;
  - total variance from realisation-to-realisation variation;
  - stochastic nonlinear variance σ²_S = σ²_total − σ²_noise/P, reported with its degrees of freedom and set to
    "not resolved" when negative within its CI.
- **CI of Ĝ(k):** the complex mean over R independent realisations, using a circular complex normal model with
  F(2, 2(R−1)) for the region. An asymptotic model, stated as such (C8). Proposed minimum R ≥ 10, P ≥ 2.
- **Detection lines (N3.6).** Even bins measure even-order distortion; odd unexcited bins measure odd-order
  distortion. Each is tested against the noise reference (N5.3). The report gives the even and odd distortion levels
  per frequency band.
- **Level dependence of the BLA:** Ĝ at two or more rms levels. This supports, but does not replace, the M2.1 level
  test.

### N5.6 Memory and dynamic-nonlinearity detection (Proposed; Verified here, V6 and V8)

Two tests are used, because neither alone is sufficient.

1. **Relative-phase test.** dist(ψ_k, {0, π}) is compared with its CI (delta method:
   σ_ψ ≈ √(σ_k²/|c_k|² + k²σ_1²/|c_1|²)) **plus the alias floor** predicted from M2.3's folds. Exceeding it gives
   `memory_detected (phase)`.
2. **Level-versus-frequency test.** At a fixed drive, compare |c_k|/|c_1| (and c_1 against the BLA) at two or more
   frequencies, beyond the CI. Exceeding it gives `memory_detected (frequency)`.

V6 results (A = 0.8, N = 8192, bins 37 and 101, drive phases 0 and 1.3):

| System | max dist(ψ_k, {0, π}), rad | level change between frequencies, re \|c₁\| |
|---|---|---|
| polynomial; tanh | 1.3 × 10⁻¹⁵; 2.0 × 10⁻¹⁴ | 2.7 × 10⁻¹⁶ |
| asymmetric clip (alias floor) | 1.3 × 10⁻⁶ | 2.7 × 10⁻¹⁶ |
| tanh with 3.37-sample delay before / 5.81-sample delay after | 1.4 × 10⁻¹⁴ / 2.1 × 10⁻¹⁴ | 2.5 × 10⁻¹⁶ |
| Wiener (one-pole, a = 0.9, then tanh) | 8.9 × 10⁻¹⁵ (**phase test blind**) | 3.5 × 10⁻² |
| tanh then symmetric FIR [¼, ½, ¼] | 1.9 × 10⁻¹⁴ (**phase test blind**) | 1.5 × 10⁻³ |
| Hammerstein (tanh then one-pole) | 1.28 | 5.0 × 10⁻² |
| slew-rate limiter (step 0.02) | 0.75 | 1.9 × 10⁻² |
| ADAA1 cubic (V8) | 1.5 × 10⁻¹⁶ (**phase test blind**) | \|c₁\| 0.384 → 0.323 |

Notes on the table:
- The asymmetric clip's 1.3 × 10⁻⁶ rad is the aliasing of orders N ± k onto harmonic bins. It stayed within the
  a-priori alias bound at N = 8192, 32768 and 131072 (1.3 × 10⁻⁶, 3.0 × 10⁻⁷ and 1.8 × 10⁻⁹ rad). The phase
  threshold must include this floor, or memoryless aliasing devices fail the test.
- **Statuses:** `memory_detected` (with the test or tests that fired), `memory_not_detected` (**never**
  "memoryless"), `memory_not_tested`.
- **Envelope-like dependence** (gain changing over more than one period; N5.7 periodicity failing with sidebands
  only around strong lines at the envelope rate) is reported as `dynamic_nonlinearity_suspected` and referred to
  M2.8.

### N5.7 Nonlinear versus time-variant behaviour (Established principle; Proposed statistic; Verified here, V7)

A time-invariant system in periodic steady state gives a periodic output, however nonlinear it is. Over M analysed
periods, every non-multiple bin of M (an "inter-harmonic" bin) holds only noise and time variance (Lataire,
Louarroudi and Pintelon 2012 use non-excited frequencies to detect time variation; record verified, method details
not read).

- **Statistic** (Proposed):
  - the inter-harmonic power fraction;
  - the **concentration ratio**: the mean inter-harmonic power within ±w bins of excited lines, divided by its mean
    elsewhere;
  - the period-to-period residual.

  Under locally white noise, the ratio of the two means is F(2n_near, 2n_far)-distributed. That is Established (a
  ratio of independent χ² means), and gives the threshold at P_FA. For coloured noise the comparison uses the
  noise-reference spectrum (C6).
- **Verified here (V7):** M = 8 periods of P = 1024, 26 tones, w = 4; inter-harmonic bins near lines = 5.8 %.

  | Case | inter-harmonic fraction | concentration | period-to-period std |
  |---|---|---|---|
  | cubic | 0 | n/a | 1.1 × 10⁻¹⁶ |
  | LFO gain (0.37 cycles per period) | 1.26 × 10⁻³ | 17.2 | 3.7 × 10⁻² |
  | white noise | 6.8 × 10⁻⁶ | 1.09 | 1.8 × 10⁻³ |
  | cubic + noise | 2.0 × 10⁻⁵ | 1.09 | 1.8 × 10⁻³ |
  | cubic + LFO | 1.26 × 10⁻³ | 8.25 | 3.9 × 10⁻² |

- **Order of decisions:** time variance first (it invalidates steady-state analysis), then nonlinearity. This is the
  same order as M2.1. A time-varying result gives `time_variance_detected` and withholds BLA and product estimates
  through the gate (N5.10).

### N5.8 Swept-sine harmonic separation (Proposed method; Verified here, V4)

1. **Stimulus.** The synchronised sweep (new generator): L = round(f₁T̂/ln(f₂/f₁))/f₁ and T = L ln(f₂/f₁). The stimulus
   array is stored (LIM-94).
2. **Deconvolution.** Regularised spectral division (M2.1 `impulse` conventions) or the analytic inverse of the
   sweep, in a tapered band inside [k_max·f₁, f₂]. The result is the analytic one-sided response.
3. **Separation.** Harmonic k is windowed around −Δt_k between the midpoints to Δt_{k±1}. Feasibility requires
   L ln((k+1)/k) ≥ response length + guard; otherwise `HARMONIC_RESPONSES_OVERLAP`.
4. **Mapping.** The k-th response at input frequency f gives order k at kf. Sine-drive coefficients follow N3.5 and
   are converted to cosine-phase c_k (C3).
5. **Noise.** A noise-only capture is deconvolved identically. This gives a per-time threshold for every window, and
   addresses LIM-41 for M2.5.
6. **Folding.** Order k is valid only for f < fs/(2k). Above that, the folded trajectory is a non-impulsive chirp;
   it is labelled and left to M2.3.
7. **Non-synchronised sweeps** (including the existing generator): amplitudes only, with status
   `sweep_phase_not_meaningful`. `SWEEP_NOT_SYNCHRONISED` is raised only when phases are explicitly requested.

### N5.9 Oversampling and ADAA as measured properties (Proposed)

For each processor, the report gives:
1. the small-signal linear response (M2.1 transfer at a low level): magnitude droop and delay. For ADAA1 the expected
   response e^{−jω/2}cos(ω/2) is a reference, not an error (V8);
2. the in-band harmonic and IMD deviation from the ideal static g, after modelling the measured linear part. It is
   **never** compared with the bare static curve. V8's |c₁| fell from 0.384 to 0.323 by f/fs = 0.122, mostly through
   the linear droop;
3. latency (half a sample per ADAA order; filter group delay for oversampling, M2.4);
4. the folded residual: M2.3;
5. behaviour near the ill-conditioning fallback: error against increment (V8). A non-finite output is `NON_FINITE`
   (an existing code).

No statement about which antialiasing method is "better" is made. For protected engines, see N13.

### N5.10 Measurement validity conditions (gate extension)

| Condition | Effect |
|---|---|
| plan infeasible, or a declared layout colliding | ERROR, or the colliding lines are `collision_unresolved` |
| time variance detected (N5.7) | BLA, products and memory claims withheld |
| not settled (period-to-period deviation in the first analysed periods above the M2.1 limit) | NON_STATIONARY (existing code) |
| stimulus distortion within margin | product claims withheld per line |
| reference not converged (C10, N17.2) | ERROR |
| alias floor above the memory-test threshold | memory claim withheld (`reference_limited`) |
| non-synchronised sweep | phases withheld |

The precedence is M2.3 R7's: input validity > configuration > plan > reference > resolution > statistics.

## N6. Statistical validity criteria (pre-registered before any calibration)

- **Seed roots.** Calibration and held-out roots are derived from the M2.5 freeze commit, as in M2.2 cycle 3 and
  M2.3 R6. The spent M2.2 roots, any M2.3 roots and the research root `0x4D325F35` (N3.10) are excluded. Held-out
  results are never inspected and then reused as fresh evidence (directive 15 §6).
- **False positives** on each negative-control family (linear devices, noise, leakage, LFO, delays, impure stimulus):
  one-sided Clopper–Pearson upper bound < 1 %. With zero events, n ≥ 299 per family, since 0.99^n ≤ 0.05.
- **Detection:** Pd at a/σ = 3…20 within the Marcum-Q interval (M2.3 R5). Thresholds are unknown-phase.
- **Amplitude and phase intervals:** coverage of 95 % within the binomial CP interval. Bias against the
  CRB-standardised error.
- **BLA:** coverage of the Ĝ intervals on F-NL-06. The finite-F mean is reproduced (z within the pre-registered
  interval). The σ²_S estimator's coverage is reported.
- **Memory test:** false-positive rate < 1 % (CP) on memoryless and delayed fixtures, including the aliasing clip.
  Power stated on Hammerstein and slew-limiter fixtures at pre-registered levels.
- **Time-variance test:** false-positive rate < 1 % on NL + noise. Power at LFO depths pre-registered.
- **Sweep:**
  - noise-free peak-time error ≤ 0.01 sample and relative gain error ≤ 10⁻³ (V4 measured ≤ 3.7 × 10⁻³ and
    5.6 × 10⁻⁴; the tolerances are Proposed, with margins of about 2.7× and 1.8×, and need owner approval);
  - with noise: interval coverage.
- **Procedure:** calibration, freeze, held-out, three platforms. No tolerance relaxed after a failure.

## N7. Error codes and statuses (proposed; stable literal strings)

None of the new names collides with `src/dsp_lab/errors.py` or with M2.3 R7 (`ALIAS_PLAN_INFEASIBLE`,
`ALIAS_REFERENCE_NOT_CONVERGED`, `ALIAS_RESOLUTION_INSUFFICIENT`, `PROFILE_UNDEFINED`).

**Exceptions** (the measurement cannot be made):
- `NONLINEAR_PLAN_INFEASIBLE`
- `NONLINEAR_REFERENCE_NOT_CONVERGED`. N17.3 proposes one shared `REFERENCE_NOT_CONVERGED` instead.
- `HARMONIC_RESPONSES_OVERLAP`
- `SWEEP_NOT_SYNCHRONISED`, only when phases are requested
- `INSUFFICIENT_REALISATIONS` (R or P below the minimum)
- `LEVEL_SWEEP_INSUFFICIENT` (fewer valid level steps than required)

Reused existing codes: `NON_FINITE`, `TOO_SHORT`, `BAD_ARGUMENT`, `NON_STATIONARY`, `STIMULUS_NOT_PERIODIC`,
`RATE_MISMATCH`, `CAPTURE_TRUNCATED`, `INSUFFICIENT_EXCITATION`, `LOW_SNR`, `NOT_APPLICABLE`, `RANK_DEFICIENT`,
`ILL_CONDITIONED`, `CONFIG_INVALID`. Reused M2.3 code: `PROFILE_UNDEFINED`.

**Statuses** (the measurement is made; content is reported with a status):
- reused from M2.3 R7: `collision_unresolved`, `not_identifiable`, `below_noise_floor`, `reference_limited`;
- new: `below_leakage_floor`, `stimulus_distortion_limited`, `folded_excluded` (a fold, left to M2.3),
  `memory_detected`, `memory_not_detected`, `memory_not_tested`, `dynamic_nonlinearity_suspected`,
  `time_variance_detected`, `level_dependence_non_monotonic`, `sweep_phase_not_meaningful`,
  `bla_stochastic_variance_not_resolved`.

## N8. Configuration keys (proposed; for a later candidate version)

The keys belong in the next major candidate after the then-current one. M2.3 proposes 8.0.0, and M2.4 may propose
another, so no number is fixed here. Every earlier version stays byte-identical; the new version is not the default
and needs owner approval (C11).

- **`measurement_validity.nonlinear`:** `false_alarm_probability`, `memory_phase_false_alarm_probability`,
  `memory_level_false_alarm_probability`, `time_variance_false_alarm_probability`, `concentration_window_bins` (w),
  `stimulus_distortion_margin_db` (10), `leakage_margin_db` (6), `min_realisations` (10), `min_periods` (2),
  `min_level_steps`, `sweep_guard_s`, and `reference_margin_db` (20) and `reference_tolerance_ratio` (10), with the
  same values as M2.3 (shared if C10 adopts them).
- **`method_defaults.nonlinear`:** `max_order`, `level_range_dbfs`, `level_step_db`, two-tone layouts `modulation`
  (f₁, f₂, amplitude ratio) and `close_pair` (centre, spacing), `multisine_design` (odd or random-odd, group size),
  `multisine_period`, `realisations`, `periods`, `sweep_f1_hz`, `sweep_f2_hz`, `sweep_duration_target_s`,
  `sweep_synchronised` (true), `settle_samples`, and `window_noncoherent` (the open item on the non-coherent window
  in `MATHEMATICAL_CONTRACTS.md`; one shared choice).
- **Profiles:** no new keys. Nonlinear targets per profile enter only with owner approval (N13).

## N9. Test architecture

| Layer | Content |
|---|---|
| `tests/analytic` | Reference module against closed forms (rational equality for polynomial products; V1–V3 become tests); convergence records with tail bounds (V2, V5); swept-sine identity (V4); ADAA1 kernel (V8). SciPy as a cross-check in tests only |
| `tests/negative` | Defective processors D-NL-01…06; mutation counterexamples (N10); contract-level tests where no classification can expose a mutation |
| `tests/integration` | Lab cases `cases_m2_5`; gate conditions (N5.10); profile layer (identical values, different verdicts); M1 THD regression on coherent fixtures |
| Independence | Import-graph tests: `reference` imports NumPy and the standard library only; `analysis` does not import `reference` |
| Statistics | `scripts/m2_5/`: generate once with stored stimuli, analyse on three platforms (M2.2 workflow) |

## N10. Mutation strategy

Each mutation needs a deterministic counterexample, or a contract-level test with an independent expected value. An
unexposed mutation is reported, never claimed.

| Mutation | Exposing fixture or test |
|---|---|
| sine and cosine conventions mixed in ψ_k (offset (k−1)π/2) | contract test, V6 (formula error 3.6 × 10⁻¹⁵ when correct; π for k = 3 when mixed) |
| conjugation omitted for folded products (power or plain sum) | the 19/20 kHz, fs 48 kHz fixture (V3 collisions) |
| DC term of the Chebyshev expansion double-counted | F-NL-01 DC shift |
| IMD amplitude missing the one-sided factor 2 | F-NL-05 |
| cross-compression ignored in the fundamental | F-NL-05 c(f₁) |
| slope assumed equal to order | quintic IM3 (V3) |
| sweep delay using T̂ instead of the synchronised T, or log₁₀ | F-NL-07 (peak displaced) |
| non-synchronised phases accepted | V4 non-synchronised case (−2.325 rad) |
| Bussgang value used for finite F | F-NL-06, F = 5 (z = 50) |
| detection-line parity swapped | F-NL-06 random-odd design |
| non-integer number of periods analysed | false time variance on the cubic |
| absolute instead of relative phases in the memory test | the pure-delay control |
| loop area used as memory evidence | the pure-delay control (V6(d)) |
| ADAA reference without e^{−jω/2}cos(ω/2) | F-NL-08 |
| ADAA fallback removed | D-NL-03 |
| noise floor underestimated by 6 dB; leakage floor ignored; union bound omitted; signed-normal threshold | negative controls (CP bound) |
| profile changes a measured value | H-NL-04 |
| successive-difference convergence accepted for a kink reference | contract test with V2's 2.2× case |

## N11. Computational complexity

| Operation | Cost |
|---|---|
| Coherent harmonic or IMD analysis | one FFT, O(N log N) per capture; a level sweep of S steps is O(S·N log N) |
| Two-tone enumeration | O(C(n+3, 3)) = O(n³) terms per polynomial term n; O(D⁴) in total for degree D; O(D²) products |
| Multitone | exact enumeration O(F^q) (not used); finite-F BLA expectation and parity are O(1) per bin |
| BLA | O(R·P·N_p log N_p) |
| Memory and periodicity tests | O(N log N) |
| Sweep | FFT O(N_fft log N_fft) with N_fft ≥ 4 × the sweep length; fine peak search by direct sums O(B·n_eval) for B band bins |
| Quadrature references | O(L log L); L is a few hundred for analytic g (V5); closed forms O(K) for kinks |
| Non-coherent lines | M2.3 §8 (QR O(Np²)) |

Measured on the research scripts (one thread, the shared 2-CPU machine; reported, not benchmarks):
- V1 < 0.1 s; V2 about 3.6 s, dominated by adaptive quadrature and the tail-bound sums;
- V3 about 0.4 s; V4 about 2.4 s; V5 about 0.3 s; V6 about 0.3 s;
- V7 about 6 s (24 400 multisine realisations); V8 < 0.1 s.

## N12. Cross-platform validation

As M2.3 R12:
- one archive with per-array SHA-256;
- **stimulus arrays stored**: sweeps use transcendental functions, and LIM-94 shows sweep regeneration differs at
  rounding across CPUs;
- analysis on macOS ARM64, Windows x64 and Linux x64;
- outcomes compared, and values within stated tolerances (LIM-98).

Exact-rational references (polynomial harmonics and products, finite-F BLA expectations) are platform-independent by
construction. Quadrature references are recomputed per platform with their convergence records, and compared within
the reference accuracy.

## N13. Heritage profile application

- **Separation.** Measurement → characterisation record (profile-independent) → evaluation under a declared profile
  → verdict and finding class. H-NL-04 proves that the values are identical under P1–P4.
- **P1 (reference / high fidelity):** upper bounds on unintended products (THD, IMD, BLA deviation), with confidence.
- **P2 and P3 (heritage):** quantisation lines, clipping and saturation are characterised. Conformance to the
  documented model and its approved baseline is the criterion, not the absence of distortion.
- **P4 (character):** the designer's documented intended curve or spectrum (static curve, harmonic profile, asymmetry,
  DC shift) is the reference. The measured static curve (N5.4) is compared with it, within approved tolerances.
- **No automatic "fix" recommendations.** Oversampling, ADAA, higher bit depth or a flatter curve are never
  recommended for a protected engine. They may appear only as *optional improvement*, flagged as a protected change
  needing justification and owner approval. `PRV_DSP_DRIVE_OS4` stays held (policy §4).
- **Finding classes:** as the policy §3 table. Intentional saturation is "intentional DSP characteristic" and never
  enters the defect backlog because of fidelity.

## N14. Dependency list

| Dependency | Kind | Needed for | Blocking? |
|---|---|---|---|
| M2.3 line estimator (`analysis/lines.py`) | shared primitive | every non-coherent line; covariances | yes, for production; coherent research uses the provisional reference |
| M2.3 fold calculator | shared primitive | plans, fold labels, collisions, alias floor for N5.6 | yes, for production |
| M2.3 reference module (Chebyshev, clip, staircase, quadrature) | shared primitive | fixture truth | yes; M2.5 adds only N2's items |
| M2.3 statuses, profile layer, gate extensions | shared | N7, N13 | yes |
| M2.1 periodic H, linearity labels, impulse deconvolution | implemented, accepted | BLA, sweep | no |
| M1 distortion, fundamental inference | implemented, accepted | regression | no |
| M2.4 filter characterisation | declared inputs | F-NL-09, D-NL-06 | no (filters can be declared analytically) |
| Workstream F convergence records | shared format | C10 records | no (the research records serve meanwhile) |
| Configuration candidate after M2.3's | governance | N8 | yes, for lab cases |
| AES17-2020, IEC 60268-3 texts | documents | standard-conformant IMD (optional) | no (DSP-Lab definitions meanwhile) |
| M2.10 | later | uncertainty budget | no |

**Can proceed now** (research or reference only, no production):
- the exact references (V1–V8 become analytic tests once authorised);
- fixture definitions;
- generator specifications (synchronised sweep, multisine designs);
- the k = 2 sweep investigation (N18).

**Critical path:** M2.3 `lines.py` and the fold calculator → M2.5 `analysis/nonlinear.py` → statistics.

## N15. Implementation sequence and proposed acceptance criteria

**Sequence** (each step a reviewable checkpoint, after authorisation):
1. Reference additions (N2) with the analytic tests of V1–V8.
2. Generators: synchronised sweep (new function), multisine designs, coherent two-tone plans.
3. Harmonic profile and level sweep (using M2.3 `lines.py`); M1 THD regression.
4. IMD (two-tone, multitone, named aggregates).
5. Static curve, clip parameters, DC shift.
6. BLA with confidence and detection lines.
7. Memory and time-variance tests.
8. Sweep harmonic separation.
9. Oversampling and ADAA properties.
10. Gate conditions and the profile layer (shared with M2.3).
11. Mutation suite.
12. Configuration candidate.
13. Pre-registration, calibration, freeze, held-out, cross-platform run.
14. Completion report and independent review.

**Acceptance criteria** (proposed; to be pre-registered before calibration):
1. Every exact product of F-NL-01…08 is found with the correct order, (m₁, m₂) and status. Amplitudes lie within
   their CI, with coverage 95 % ± binomial. Exact-rational fixtures agree to the numerical floor (≤ 10⁻¹² relative in
   noise-free cases).
2. Negative controls: one-sided CP upper bound < 1 % per family. No nonlinear claim on linear, delayed, leaking,
   time-varying or impure-stimulus controls.
3. Collisions: 100 % reported as `collision_unresolved`; 0 attributions.
4. BLA: the finite-F mean and CI coverage are reproduced. The Bussgang mutation is exposed.
5. Memory and time variance: false-positive and power criteria of N6.
6. Sweep: the N6 delay, gain and phase criteria on synchronised fixtures. Non-synchronised phases are withheld.
7. References: every converged reference meets the C10 margins with a record; non-smooth references use tail bounds
   (N17.2).
8. Profiles: identical characterisation under P1–P4.
9. Mutations: every N10 mutation exposed, or justified at contract level.
10. Cross-platform: 0 outcome differences on identical archived inputs.
11. M1, M2.1, M2.2 (and M2.3, if accepted) results and the default configuration unchanged. Runtime within the
    provisional budgets (`docs/governance/RUNTIME_POLICY.md`).

## N16. Expected limitations

- **Memory is detected, not identified.** A single-tone ψ test is blind to Wiener structures, linear-phase
  post-filters and ADAA1 (V6, V8). Those need the frequency test, and a device can pass both tests and still have
  memory outside the tested frequencies and levels.
- **Static curves by inversion** need memorylessness and every order. Folded orders are lost (M2.3). The truncation
  bound depends on a decay-class assumption.
- **IMD standard conformance is not claimed** (texts not read). The DSP-Lab aggregates differ from the demodulation
  readings (SMPTE RP 120) by construction.
- **The BLA depends on stimulus class, rms level and amplitude distribution.** The finite-F formula is verified for
  a cubic only (V7). Higher orders need their own derivation before use as fixture truth.
- **Sweep:**
  - harmonic phases require synchronisation;
  - even-order (k = 2) errors were two to three orders of magnitude larger than for k = 1 and 3 in V4, for an
    unidentified reason;
  - folding limits order k to f < fs/(2k);
  - noise-referenced thresholds need a noise-only capture.
- **The aliasing floor limits the memory test's resolution** (V6: 1.3 × 10⁻⁶ rad at N = 8192 for an asymmetric clip).
- **The concentration statistic assumes locally white noise.** Coloured noise needs the noise reference.
- **Non-smooth quadrature references converge algebraically and non-monotonically** (V2). Successive differences
  alone are not a valid accuracy record.
- **Loop area reflects only the fundamental's quadrature part** (V6(d)).
- **Long-time-constant dynamics are flagged, not measured** (M2.8).
- **Stimulus purity limits detection** for analogue or impure stimuli. Digital-only until product integration (M3).
- No perceptual claim ("warm", "harsh") is made.

## N17. Proposed contract changes (for coordinated review; `MATHEMATICAL_CONTRACTS.md` is not edited here)

1. **C3, relative harmonic phase.** Define ψ_k = arg c_k − k·arg c_1 (cosine phase), wrapped to (−π, π], with the
   field name `relative_phase_cos_rad`. The M1 sine-phase equivalent is ψ_k − (k−1)π/2 (V6: 3.6 × 10⁻¹⁵). The two
   must never be mixed. For a two-tone product: ψ = arg c − m₁ arg c(f₁) − m₂ arg c(f₂).
2. **C10, non-smooth references.** A convergence record states the smoothness class of the integrand (analytic,
   kink, jump). For kinks and jumps it carries an **a-priori tail bound** (for example V/(πk²)) or uses a closed form.
   Successive differences alone are not accepted: V2 found true error / successive difference up to 2.20. For
   analytic integrands, successive differences are acceptable (V5).
3. **C9, registry.**
   - Add the N7 codes and statuses to the shared registry.
   - Proposed: one generic `REFERENCE_NOT_CONVERGED` shared by all milestones, instead of `ALIAS_…` and
     `NONLINEAR_…` variants (needs M2.3's agreement).
   - Reuse `collision_unresolved` for every coherent collision, including IMD with fold.
4. **C4 and C12, IMD and slope units.** Every IMD ratio names its reference in the field (`_db_re_output_f2`,
   `_db_re_output_sum`, `_dbc`), because published methods differ by their reference (6.02 dB between DFD and CCIF,
   according to the Audio Precision note). Level slopes use `_db_per_db`.
5. **C2 and C13, fold-calculator interface.** The M2.3 fold calculator accepts integer linear combinations
   m₁f₁ + m₂f₂ (+ …) of plan frequencies, not only harmonics k·f₀. That is what M2.5 IMD plans need (V3).
6. **C6, noise source.** Add "inter-harmonic bins of a multi-period periodic record" as a named noise source, with 2
   degrees of freedom per bin, valid only after the time-variance test (N5.7).

## N18. Open questions

1. **Owner:** obtain AES17-2020 and IEC 60268-3:2018 for IMD definitions, or approve DSP-Lab-defined IMD quantities
   without standard conformance.
2. **Integration authority:** where should the shared series references live (Chebyshev, clip, staircase,
   quadrature)? M2.3 `reference/aliasing.py` as planned, or a neutral `reference/series.py`, to avoid two
   implementations?
3. Keep the M2.1 opt-in acausal-energy test unchanged, and add the M2.5 synchronised-sweep method separately?
   Recommended: yes.
4. The synchronised sweep as a **new** generator function. Changing `exponential_sweep` would alter M1 and M2.1
   fixtures.
5. **Product owner:** which character processors have documented intended curves for P4 (planning only)?
6. Confirm the M2.5/M2.8 rule for envelope-dependent devices (N1).
7. Defaults for the random-odd group size, R and P are calibration decisions. They need pre-registration.
8. Investigate the k = 2 sweep accuracy (V4) before relying on even-order sweep phases at the 10⁻³ level.
9. Derive the finite-F BLA expectation for quintic and general polynomials before using it as fixture truth.

## N19. Bibliography (re-verified 2026-12-01; DOI or publisher links)

The records were checked against publisher pages, the AES E-Library, the IEC webstore, MIT DSpace, OpenAlex and
Semantic Scholar. "Text not read" marks entries whose full text was not available in this session. For those, only
the bibliographic identity (and the abstract, where shown) is verified. A record for which a detail was missing is
marked.

Swept-sine methods:
- A. Farina, "Simultaneous Measurement of Impulse Response and Distortion with a Swept-Sine Technique", AES 108th
  Convention, Convention Paper 5093, 2000-02-06. AES E-Library 10211:
  https://aes2.org/publications/elibrary-page/?id=10211 (text not read).
- A. Novák, L. Simon, F. Kadlec, P. Lotton, "Nonlinear System Identification Using Exponential Swept-Sine Signal",
  *IEEE Trans. Instrumentation and Measurement* 59(8):2220–2229, 2010 (online 2009-11-03).
  https://doi.org/10.1109/TIM.2009.2031836 (text not read).
- A. Novák, P. Lotton, L. Simon, "Synchronized Swept-Sine: Theory, Application, and Implementation", *J. Audio Eng.
  Soc.* 63(10):786–798, 2015. https://doi.org/10.17743/jaes.2015.0071 (abstract read; text not read).
- A. Novák, L. Simon, P. Lotton, F. Kadlec, "Modeling of Nonlinear Audio Systems Using Swept-Sine Signals: Application
  to Audio Effects", *Proc. DAFx-09*, Como, 2009. https://www.dafx.de/paper-archive/2009/papers/paper_14.pdf
  (definitions partly read; the equations were garbled in extraction).

System identification, BLA and time variance:
- R. Pintelon, J. Schoukens, *System Identification: A Frequency Domain Approach*, 2nd ed., Wiley-IEEE Press, 2012,
  ISBN 978-0-470-64037-1. https://doi.org/10.1002/9781118287422 (text not read).
- J. Schoukens, M. Vaes, R. Pintelon, "Linear System Identification in a Nonlinear Setting: Nonparametric Analysis of
  the Nonlinear Distortions and Their Impact on the Best Linear Approximation", *IEEE Control Systems Magazine*
  36(3):38–69, 2016. https://doi.org/10.1109/MCS.2016.2535918 (text not read).
- J. Lataire, E. Louarroudi, R. Pintelon, "Detecting a Time-Varying Behavior in Frequency Response Function
  Measurements", *IEEE Trans. Instrumentation and Measurement* 61(8):2132–2143, 2012.
  https://doi.org/10.1109/TIM.2012.2197072 (text not read).
- R. Pintelon, E. Louarroudi, J. Lataire, "Time-Variant Frequency Response Function Measurements on Weakly
  Nonlinear, Arbitrarily Time-Varying Systems Excited by Periodic Inputs", *IEEE Trans. Instrumentation and
  Measurement* 64(10):2829–2837, 2015. https://doi.org/10.1109/TIM.2015.2426351 (text not read).
- N. Hallemans et al., "Detection, Classification, and Quantification of Nonlinear Distortions in Time-Varying
  Frequency Response Function Measurements", *IEEE Trans. Instrumentation and Measurement* 70:1–14 (OpenAlex record
  dated 2020). https://doi.org/10.1109/TIM.2020.3018839 (text not read).
- J. J. Bussgang, "Crosscorrelation Functions of Amplitude-Distorted Gaussian Signals", Technical Report 216,
  Research Laboratory of Electronics, MIT, 26 March 1952. http://hdl.handle.net/1721.1/4847 (the DSpace record did
  not list the author; the author is from the standard citation; text not read).

Waveshaping, clipping and antialiasing:
- M. Le Brun, "Digital Waveshaping Synthesis", *J. Audio Eng. Soc.* 27(4):250–266, April 1979. AES E-Library 3212:
  https://www.aes.org/e-lib/browse.cfm?elib=3212 (the record page did not list the author; the author is from the
  search index; abstract read).
- J. D. Parker, V. Zavalishin, E. Le Bivic, "Reducing the Aliasing of Nonlinear Waveshaping Using Continuous-Time
  Convolution", *Proc. DAFx-16*, Brno, 2016. https://dafx.de/paper-archive/details/vem_XXF5qBbfiWOH2RVVAA (abstract
  read).
- S. Bilbao, F. Esqueda, J. D. Parker, V. Välimäki, "Antiderivative Antialiasing for Memoryless Nonlinearities",
  *IEEE Signal Processing Letters* 24(7):1049–1053, 2017. https://doi.org/10.1109/LSP.2017.2675541 (text not read).
- F. Esqueda, S. Bilbao, V. Välimäki, "Aliasing Reduction in Clipped Signals", *IEEE Trans. Signal Processing*
  64(20):5255–5267, 2016. https://doi.org/10.1109/TSP.2016.2585091 (text not read).
- J. Kahles, F. Esqueda, V. Välimäki, "Oversampling for Nonlinear Waveshaping: Choosing the Right Filters", *J. Audio
  Eng. Soc.* 67(6):440–449, 2019. https://doi.org/10.17743/jaes.2019.0012 (text not read).
- M. Holters, "Antiderivative Antialiasing for Stateful Systems": as in the M2.3 bibliography (not re-verified here).

Numerical analysis:
- L. N. Trefethen, J. A. C. Weideman, "The Exponentially Convergent Trapezoidal Rule", *SIAM Review* 56(3):385–458,
  2014. https://doi.org/10.1137/130932132 (text not read).

Standards and measurement practice:
- AES17-2020, *AES standard method for digital audio engineering — Measurement of digital audio equipment* (revision
  of AES17-2015), 2020-11-21 printing. Table of contents (§6.3.5 "Difference-frequency distortion", §6.3.6
  "Modulation distortion", Annex B.5.2) read on the preview page: https://aes.org/publications/standards/preview.cfm?ID=21.
  The definitions were not read.
- IEC 60268-3:2018, *Sound system equipment — Part 3: Amplifiers*, edition 5.0, 2018-04-25:
  https://webstore.iec.ch/en/publication/32788. The distortion clauses were not read.
- SMPTE RP 120-2005, "Measurement of Intermodulation Distortion in Analog Audio Systems" (revision of RP 120-1994;
  reaffirmed 2010; stable). https://pub.smpte.org/doc/rp120/20050406-pub/rp0120-2005_stable2015.pdf (read: test
  frequencies, ratio and meter description).
- Audio Precision, "More about IMD" (technical note, vendor source): https://www.audioprecision.com/news/more-about-imd
  (read: SMPTE, MOD, DFD and CCIF method descriptions, and the 6.02 dB difference between DFD and CCIF).

Statistics and estimation: Rice 1944, Rife and Boorstyn 1974, Harris 1978, Kay 1993/1998, Clopper and Pearson 1934,
Golub and Van Loan 2013, as in the M2.3 bibliography (`docs/M2_3_IMPLEMENTATION_PLAN.md` §15; not re-verified here).

## Round 2 (review document 16)

Status: **independent reference library and research only.** Authority: review document 16 §§7 and 10
(`docs/governance/reviews/2026-12-01_16_M2_2_ACCEPTANCE_TRANSITION_M2_3_IMPLEMENTATION.txt`), contract C13 (the M2.5
workstream owns `src/dsp_lab/reference/nonlinear.py`). M2.5 production measurement code is still **not** authorised:
this round adds no `dsp_lab.analysis` or `dsp_lab.runner` code, no lab case and no configuration. Branch
`research/m2.5-round2` from `1cef54d`; worktree `/home/claude/wt/m2.5-r2`. Labels as in round 1 (Established,
Proposed, Verified here). Sections N1–N19 above are left as written; where this round supersedes one of them, the
paragraph says so.

### R2.1 `reference/nonlinear.py`: contents and exactness classes

Conventions (module docstring; every function states units, phase convention and exactness):
- drive x = A cos(θ + φ); output g(A cos u) = b₀ + Σ b_k cos ku, u = θ + φ;
- line k: c_k = b_k e^{jkφ}, cosine phase, |c_k| peak (C3, C17); ψ_k = arg c_k − k arg c₁ is 0 or π for every output
  of the module;
- two-tone frequencies are exact `Fraction`s (C2); nothing is folded (folding is `reference/folding.py`, integration
  authority);
- imports: NumPy, the standard library and `dsp_lab.reference.analytic` (for the M1 `thd_ratio` and
  `thdn_ratio_deterministic`, referenced rather than duplicated). No SciPy, no FFT, no analyser import.

| Function | Content | Exactness (C10/C13) |
|---|---|---|
| `chebyshev_cosine_coefficients` | b₀…b_D of a polynomial g by the Chebyshev (binomial) expansion of cos^n, rational arithmetic | exact |
| `chebyshev_t_power_coefficients` | power-basis coefficients of T_n (waveshaper fixtures) | exact |
| `complex_amplitudes` | c_k = b_k e^{jkφ} (C3) | exact |
| `clip_cosine_coefficients` | symmetric, asymmetric and one-sided hard clip, with DC shift; levels may lie on either side of zero | exact |
| `clip_mean_square`, `clip_derivative_variation` | closed-form mean square (full-order THD, truncation power); total variation V of the derivative (V ≤ 4A) | exact |
| `staircase_cosine_coefficients`, `staircase_mean_square`, `staircase_variation` | any staircase S(A cos u) by exact piecewise integration; jump class (1/k) | exact |
| `uniform_quantiser_staircase` | mid-tread or mid-rise uniform quantiser, optional saturation (B-bit) | exact |
| `coefficient_decay_bound` | \|b_k\| ≤ V/(πk²) (kink) or V/(πk) (jump) | certified bound |
| `kink_trapezoid_error_bound` | L-point trapezoid error of a kink-class function: (V/π)Σ_m[(mL−k)⁻² + (mL+k)⁻²], finite sum plus integral tail, rounded outward | certified bound |
| `bounded_variation_trapezoid_error_bound` | L-point trapezoid error of a jump-class function by Koksma's inequality, 2(V + 4kM)D*, D* = (½ + \|δ − ½\|)/L | certified bound |
| `periodic_trapezoid_cosine_coefficients` | the rule itself (direct sums, exact argument reduction) | numerical rule (see Q2) |
| `strip_halfwidth` | η = min_z acosh((\|z/A − 1\| + \|z/A + 1\|)/2), the Bernstein-ellipse parameter of the nearest singularity | exact |
| `smooth_saturation_coefficients`, `tanh_saturation_coefficients` | analytic g (tanh, biased tanh, arctan, …) by the doubled periodic trapezoid with a `QuadratureRecord`: smoothness class, L sequence, successive differences, η and its source, tolerance, declared ε_ref | converged with record |
| `two_tone_products` | every product (m₁, m₂) of a polynomial driven by two tones: exact `Fraction` frequency m₁f₁ + m₂f₂, exact coefficient, C3 amplitude | exact |
| `harmonic_thd`, `harmonic_thdn` | limited-order THD and THD+N by the M1 definitions; DC excluded as in M1 | exact (given exact lines) |
| `harmonic_tail_power`, `full_order_thd` | exact power above order K and full-order THD by Parseval from an exact mean square | exact |

Design points:
- **Near-peak accuracy.** As a clip or threshold level approaches the peak, arccos(c/A) loses relative accuracy and
  the pulse formula cancels. The crossing angle uses t = 2 asin(√((A − c)/(2A))), and the pulse terms switch to
  cancellation-free power series for small t (Verified here: relative agreement ≤ 1e-11 with a cancellation-free
  quadrature at c/A = 1 − 10⁻⁴, 1 − 10⁻⁸ and 1 − 10⁻¹²).
- **No alias-sum bound for jumps.** The 1/k decay makes Σ\|b_{mL±k}\| diverge, so the jump class uses Koksma's
  inequality, O(1/L), instead.
- **Two-tone labels.** Each conjugate pair is listed once, as the positive-frequency member, or, at frequency 0,
  the member with m₁ > 0 (or m₁ = 0 and m₂ > 0). At frequency 0 the realised DC contribution is Re{c}. Labels that
  share a frequency are not merged: they add as complex numbers (C3, C16), which is a collision decision for the
  caller or `folding.py`.
- **THD+N** excludes DC, as M1 does (M1 fits and removes DC). Folding is not applied: these are values of the
  continuous-time output.
- **Analytic convergence criterion.** The doubling stops when the successive difference D ≤ tolerance and
  e^{−ηL/2} ≤ ½ (when η is known). Under the geometric model D then bounds the error of the finer grid. The
  declared accuracy is ε_ref = D + 8 eps max\|y\|. This is "converged with record", not certified. The record type is
  local and provisional until `reference/convergence.py` exists (Q1).

### R2.2 Tests (`tests/analytic/test_reference_nonlinear.py`)

- **Command:** `OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_nonlinear.py`.
- **Environment:** CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1, pytest 9.1.1, Linux x86_64, on the shared 2-CPU
  machine.
- **Result:** 49 test functions, **102 items, 102 passed**, in 0.67–1.07 s over three runs. Together with
  `test_reference_independence.py`: 105 passed in 1.18–1.75 s. The full suite was not run (instruction).

| Function | Unit (closed form) | Boundary | Second, distinct computation |
|---|---|---|---|
| Chebyshev | cubic and quadratic closed forms; T₅ at A = ½ gives (15/16, −15/32, 1/32); T_n at A = 1 gives the pure n-th harmonic, n ≤ 9 (rational equality) | degree 0 and 1; A = 0; negative A; trailing zeros; float inputs exact | direct DFT of one sampled period, P = 2·deg + 1 and 64, exact phase reduction, 5 polynomials × 4 amplitudes × 3 phases (per line, rtol 1e-12); NumPy `poly2cheb` (rtol 1e-13); `cheb2poly` for T_n; P = 2·deg shown to fail |
| hard clip | half-wave rectifier series; symmetric compact formula; square-wave limit | c ≥ A (identity, exactly); A = 0; levels meeting (constant); max_order 0 and 1; invalid levels | adaptive quadrature split at the kinks, 8 configurations, k ≤ 41 (rtol 1e-9, floor 1e-14·A); Parseval with the tail bound, K = 2000; closed-form mean square against quadrature (1e-12); V against a sampled total variation; trapezoid within the certified bound at L = 64…4096, two offsets |
| staircase | 3-level mid-tread and 2-level square wave by hand | drive below the first threshold; A = 0 on a threshold (half-jump, C14); threshold at the peak; saturation | piecewise quadrature (rtol 1e-9); sampled DFT within the Koksma bound at L = 256, 2048 and 16384; Parseval tail ≤ V²/(2π²K); \|b_k\| ≤ V/(πk), k ≤ 3000 |
| smooth saturation | odd symmetry (DC and even orders < 1e-15) | A = 0; k = 1; non-convergence raises `ReferenceNotConverged` (code `REFERENCE_NOT_CONVERGED`) | quadrature, k ≤ 31, tanh at dA = 0.5, 2, 8, arctan at d = 0.5, 2, 8, biased tanh; decay rate against η (below) |
| two-tone | nine cubic closed forms (rational equality) | degree 0 and 1; A₁ = A₂ = 0; float frequency rejected (C2); order filter | direct DFT of a coherent frame (N = 256, bins 4 and 19, collision-free to order 5, checked in integers): per line, nothing outside the predicted bins (< 1e-15); exact repeated convolution of the Laurent polynomial (rational equality, every label); A₂ = 0 reproduces Chebyshev; f₂ = 2f₁ coincidences, including frequency 0, summed per bin against the DFT |
| THD, THD+N | cubic THD exactly; equal to `analytic.thd_ratio` and `thdn_ratio_deterministic` | no fundamental; linear (THD 0); band limit K = 2 | THD from a sampled period's DFT; full-order clip and quantiser THD against quadrature-only values (rel 1e-10 and 1e-9); limited-order THD converges to the full-order value from below |

**Verified here (η).** The geometric-rate estimate is verified by fitting the decay of independently computed
coefficients (FFT of 16384 samples, in the test only):
- tanh(dx): simple poles, \|b_k\| ~ e^{−ηk}. Rates fitted over the upper half of the orders above the rounding
  floor agree with asinh(π/(2dA)) within 1e-5 (measured ≤ 2.4e-7). A fit from k = 5 is biased by the next pole pair,
  asinh(3π/(2dA)): 9.9e-4 at dA = 8;
- arctan(dx): logarithmic branch points, \|b_k\| ~ e^{−ηk}/k. The k-weighted fit agrees with asinh(1/(dA)) within
  1e-5 (measured ≤ 1.1e-7);
- biased tanh: η equals \|Im arccos(z/A)\| computed by `cmath` (a second formula) to 1e-12.

**P6.** Successive differences understate the hard-clip error, while the a-priori bound holds. With the test's own
parameters and k ≤ 15:

| Configuration | grid | true error of b(L) | successive difference | ratio | certified bound (max over k) |
|---|---|---|---|---|---|
| symmetric c = 0.9 | offset 0, L = 512 → 1024 | 8.70e-7 | 1.90e-7 | **4.57** | 4.00e-6 |
| one-sided c₊ = 0.3 | offset ½, L = 2048 → 4096 | 3.89e-8 | 6.60e-9 | **5.89** | 2.50e-7 |

Round 1 saw ratios up to 2.20. By contrast, for tanh the error of the finer grid stays below the final successive
difference (tested at dA = 0.5, 2, 8).

**Mutation tests in the test file** (`monkeypatch`; each also checks that the unmutated formula passes the same
check):

| # | Mutation | Caught by |
|---|---|---|
| 1 | wrong Chebyshev coefficient (C(3, 1) + 1) | direct DFT; NumPy `poly2cheb` |
| 2 | missing Chebyshev DC term | DFT bin 0 |
| 3 | sign error in asymmetric clipping ((−1)^k → +1) | quadrature, per line |
| 4 | missing clip DC term | quadrature at k = 0 (asymmetric and one-sided) |
| 5 | missing multinomial factor | direct DFT; repeated convolution |
| 6 | quantiser threshold sign lost | quadrature |
| 7 | trapezoid factor 2 lost (k ≥ 1) | quadrature (tanh) |
| 8 | M1 THD+N with A² instead of A²/2 | time-domain residual power by quadrature |

The P6 test (record accepted on successive differences for a kink) and the P = 2·deg sampling test show the checks
can fail.

**Source-level mutants** (`scripts/research/m2_5/round2_reference_mutants.py`, results in
`results/research/m2_5/round2_reference_mutants.json`; about 16 s). Each mutant is a copy of `src/` with one formula
changed, run against the unmodified test file:
- control (unmutated): 102 passed;
- **10 of 10 killed**: wrong Chebyshev coefficient (14 failures); missing Chebyshev DC (7); missing clip DC (15);
  asymmetric-clip sign (22); missing multinomial factor (9); missing IMD factor 2 (10); quantiser threshold sign
  (14); trapezoid factor 2 (17); tanh η without the factor 2 (4); clip variation 4A → 2A (7).

The runs use `-c /dev/null -W error`, because the project's `pythonpath = ["src"]` would otherwise put the unmutated
source first. A first attempt without this flag passed every mutant, which was spurious. A mutation harness for this
repository must isolate `sys.path` in this way.

### R2.3 Sweep investigation: the k = 2 deficit (open item 8, N18.8)

Script `scripts/research/m2_5/round2_sweep_k2.py`, results `results/research/m2_5/round2_sweep_k2.json` (about 15 s).

**Hypothesis (formed from exploratory scratch runs before the script; the scratch runs were not kept).** The
deconvolution divides by X(f), the spectrum of the stimulus truncated at T, whose instantaneous frequency there is
f_T. X carries the end-truncation term
E(f) = e^{−j2πfT}/(j4π)·[e^{jφ_T}/(f_T − f) + e^{−jφ_T}/(f_T + f)].
The harmonic copy of order j is the stimulus trajectory shifted by L ln j and continues to j·f_T, so it does not share
this truncation. Order j therefore leaves a chirped echo at τ = T − t_X(f) − L ln j. At the analysis point of a
**lower** order k < j, this echo is read at f* = f_T·k/j, with the stationary-phase level
leak(k, j) = w(f*)\|E(f*)\|/\|X_s(f*)\|·√(f*/L)/∫w df, where \|X_s\| = ½√(L/f).
Order 1 is the stimulus itself, so it leaks nowhere.

**Results.**
- **E0, reproduction.** V4's function reproduces the round-1 JSON exactly (difference 0). The generalised procedure
  agrees with V4 to 1.2e-16.
- **E1, linearity decomposition.** Unit components at τ_k = −L ln k, orders 1–4:
  - leakage only from higher into lower orders: upper triangle 6.9e-5 to 3.3e-4; lower triangle ≤ 8.9e-7;
  - sine-type self-responses ≤ 6.6e-7, cosine-type self-responses ≤ 1.25e-6;
  - sine- and cosine-type components leak equally (ratio 0.9991–1.0018). **This refutes the round-1 onset-step
    hypothesis as the cause of the k = 2 deficit;**
  - the DC rectangle's response ≤ 5.8e-6 over orders 1–5, which agrees with the round-1 ad-hoc check.
- **E2, model.** Measured/predicted = 0.924–0.952 for the five flat-band entries, 0.962 in the taper (k = 3, j = 4),
  and 0.931–0.956 along the j = 3 time profile around τ₂. For V4's cubic, point τ₂ receives the order-3 echo at
  f* = 2.67 kHz: 3.26e-4 of the order-3 level, which is 3.3e-4 relative to k = 2 because \|a₃/4\| = \|a₂/2\|.
  V4's procedure evaluates at the searched peak rather than at τ₂, and reports 5.6e-4. With a₃ = 0 it reports
  6.6e-7, so the whole deficit follows order 3. The step from 3.3e-4 at τ₂ to 5.6e-4 at the searched peak was not
  analysed separately.
- **E3, interventions** (V4 procedure, peak search included; relative gain error per order):

| Case | k = 1 | k = 2 | k = 3 | k = 4 |
|---|---|---|---|---|
| baseline (V4) | 7.9e-6 | **5.6e-4** | 1.1e-6 | — |
| a₃ = 0 (no order above 2) | 9.0e-6 | **6.6e-7** | (absolute 2.1e-8) | — |
| quartic a₄ = 0.2 added | 2.5e-5 | 1.9e-4 | **9.6e-5** | 1.6e-6 |
| f₂ = 8 kHz, band fixed at 160 Hz–3.2 kHz | 4.5e-6 | **3.3e-7** | 3.6e-7 | — |
| raised-cosine fade above 3.4 kHz (out of band) | 2.1e-10 | **1.0e-7** | 2.8e-8 | — |
| control: DC term removed | 7.9e-6 | 5.6e-4 | 2.6e-6 | — |
| control: FFT length ×2; regularisation ×1e-3 and ×1e3 | 7.9e-6 | 5.6e-4 | 1.1e-6 | — |
| control: not synchronised (f₁L = 17.37) | 6.8e-6 | 4.3e-4 | 1.3e-6 | — |

  With the fade, the upper-triangle leakage falls from 3.3e-4 to 7.9e-9; peak-time errors fall to ≤ 3.6e-7 samples
  and phase errors to ≤ 1.1e-7 rad.

**Decision.** The script fixed criteria C1–C6 before its first run, after the exploratory runs; the factors are
generous, not fitted. Two criteria failed in run 1:
- **C1** (reproduction within 1e-12) failed at 4.8e-11, because the generalised procedure used Horner's rule where V4
  uses explicit powers. The procedure was corrected to V4's operation order, which its docstring already claimed. The
  threshold was not changed, and C1 then passed (1.2e-16).
- **C2** failed and **still fails.** The cosine-type order-4 self-response is 1.25e-6 against a 1e-6 threshold. The
  threshold is reported, not relaxed. A post-hoc check (E5, labelled, not part of the decision) shows:
  - raising the lower band edge from 160 to 200 Hz lowers that cell to 6.5e-7, after which it stays at about 6.5–7e-7;
  - the sine-type order 4 falls 7×.

  The cause of that cell is not established. A candidate is the onset step of an isolated cosine-type component,
  which a polynomial's output does not contain because its DC step cancels it.
- Every other criterion passed. That includes every criterion aimed at the k = 2 mechanism: C1, C3, C4, C5a–d (each
  intervention ≥ 10× in the predicted direction: 860×, 86×, 1690× and 5400×), and C6 (controls within 10 %; the
  observed changes were < 0.03 %).

**Conclusion.** Under the pre-set rule (all criteria) the cause is **not formally established**, because C2 failed on
a cell outside the k = 2 mechanism. In substance, every test aimed at the k = 2 deficit supports one mechanism:
leakage of the higher harmonic responses through the stimulus's end truncation. That mechanism is not specific to
even orders or to the cosine-type onset. The decision on the C2 deviation is the reviewer's.

This round's result replaces the hypothesis in N3.5 "Open (k = 2)" and in the N16 sweep limitation. N18.8 is answered
as above.

**Consequences for N5.8** (Proposed, not yet adopted):
1. The synchronised-sweep generator fades the stimulus out with a raised cosine above the analysis band's upper edge
   (E3: k = 2 error 1.0e-7). `exponential_sweep` stays unchanged, and the faded sweep is a new function.
2. A plan check bounds the leakage. For each analysed order k and each present order j > k:
   leak(k, j)·\|b_j\|/\|b_k\|. This uses the stationary-phase formula above, which was verified within 8 % in the flat
   band. With the fade, an empirical bound replaces it.
3. Every analysed order k must have a complete in-band trajectory, k·f₁ ≤ band lower edge. This is an observation:
   order 5, whose copy starts at 200 Hz inside the taper, showed self-error 9.9e-5 and lower-triangle entries up to
   1.2e-5. It has not been tested further.
4. The round-1 N6 tolerances (peak 0.01 sample, gain 1e-3) were set with the k = 2 deficit included. They can be
   tightened only through owner approval and pre-registration.

### R2.4 Proposed production module boundary and acceptance specification (M2.5; for review, not authorised)

**Principle.** Each production analyser computes from captured samples. Its expected values come only from
`reference/nonlinear.py` (plus `folding.py`, `kernels.py` and `series.py` where relevant), and the two use different
derivations:
- production uses coherent DFT and least-squares line estimates through M2.3 `analysis/lines.py`;
- the reference uses closed forms, exact rationals, and records or bounds.

`analysis` never imports `reference` (C13). M1 `distortion.harmonic-ls` rev 1 stays unchanged. Order of work, by
review document 16 §10:

| # | Production module (proposed) | Capability | Reference used in its acceptance | Depends on |
|---|---|---|---|---|
| 1 | `analysis/nonlinear_lines.py` | harmonic amplitude and phase per order with CI; ψ_k (C17); THD (limited order, and full order with the tail estimate); THD+N with noise separation (N5.3) | `chebyshev_cosine_coefficients`, `clip_*`, `staircase_*`, `tanh_saturation_coefficients`, `harmonic_thd`, `harmonic_thdn`, `full_order_thd`, `harmonic_tail_power` | M2.3 `lines.py`, `folding.py` |
| 2 | `analysis/imd.py` | two-tone products per (m₁, m₂) with CI and status; named aggregates (N5.2, Proposed definitions, no standard claim) | `two_tone_products`; folds by `reference/folding.py` | 1; M2.3 fold calculator (integer combinations, C2/P5) |
| 3 | `analysis/static_curve.py` | static transfer curve (harmonic inversion and direct trajectory, N5.4); gain compression G(A) = c₁(A)/A relative to the small-signal gain, with the 1 dB point; clip levels c₊ and c₋; knee; DC shift against level; smoothness class from the decay | b₁(A) from the references at every level; truncation by `harmonic_tail_power`, or Σ_{k>K} V/(πk²) ≤ V/(πK) for kinks | 1; the memory tests (N5.6) as preconditions |
| 4 | `analysis/nonlinear_character.py` | clipping, saturation and waveshaping characterisation: parametric clip fit, tanh-type drive and bias fit, Chebyshev waveshaper purity against level | the same closed forms and records as row 3 | 3 |
| 5 | `analysis/antialias_props.py` | oversampling and ADAA as measured properties (N5.9): small-signal linear response, latency, in-band deviation after the linear model, folded residual (M2.3) | unfolded lines (this module) × declared filter (`kernels.py`); ADAA1 linear response e^{−jω/2}cos(ω/2) (a round-3 reference addition, Q7) | M2.3; M2.4 kernels |
| later | `analysis/bla.py`, `analysis/sweep_harmonics.py` | BLA (N5.5); synchronised-sweep separation (N5.8 with R2.3's rules) | finite-F BLA (cubic only, N18.9); sweep identities (V4) | 1 |

**Acceptance specification** (Proposed; each item pre-registered before calibration, as in N6 and N15):

| Item | Fixture (truth) | Criterion |
|---|---|---|
| A1 lines, noise-free | F-NL-01…05 coherent (exact or converged) | per line (P13): \|ĉ_k − c_k\| ≤ 1e-9\|c_k\| + 1e-13\|c₁\|; ψ_k within 1e-9 rad of 0 or π. The reference error stays ≥ 10× below the tolerance (C10): exact classes to rounding; converged ε_ref ≤ 1e-14 recorded |
| A2 THD, THD+N, noise-free | the same | relative error ≤ 1e-9 against `harmonic_thd`/`harmonic_thdn` at the stated K. Full-order values are labelled as estimates unless the tail is reference-known |
| A3 THD+N with noise | the same, plus noise of known σ | interval coverage 95 % within the CP interval; the noise-subtracted value is valid only above its upper bound (N5.3) |
| A4 IMD | `two_tone_products` plans, collision-free and colliding (19/20 kHz at 48 kHz) | every product found with the correct (m₁, m₂), order and status; coverage 95 %; collisions 100 % `collision_unresolved`, 0 attributions |
| A5 static curve and compression | polynomial, clip and tanh level sweeps | noise-free: max\|ĝ − g\| over \|x\| ≤ 0.95A ≤ truncation bound + 1e-9; compression curve per level within A1; 1 dB point within its CI (CI coverage 95 %) |
| A6 clipping and saturation parameters | D-NL-01/02 (asymmetric declared symmetric; clip level 0.45 vs 0.5) | c₊, c₋ and bias CIs cover the truth at 95 %; both defects exposed |
| A7 oversampling and ADAA | F-NL-08/09; D-NL-03/04/06 | linear response within 1e-9 of the declared H; latency exact; the folded residual is handed to M2.3, with no distortion claim |
| A8 negative controls | linear, delay, leakage, LFO, impure stimulus | one-sided CP upper bound < 1 % per family (n ≥ 299); no nonlinear claim |
| A9 mutations | N10 list plus R2.2 | every mutation exposed or justified at contract level |
| A10 regression | M1, M2.1, M2.2 (and M2.3, if accepted) | results and default configuration unchanged; three-platform outcome equality on archived inputs |

**Intentional distortion versus defects** (Heritage DSP Protection Policy; review document 16 §13). Every module
above stops at measurement and interpretation:
- values, uncertainty, smoothness class, clip levels, ψ_k, and memory or time-variance statuses.

It never issues a verdict. The profile layer (shared with M2.3) evaluates:
- P1 sets upper bounds on unintended products;
- P2 and P3 compare quantisation and clipping with the documented model and its approved baseline;
- P4 compares the measured curve or spectrum with the designer's intended one.

A quantiser's lines, a character clip or a tanh drive are "intentional DSP characteristic" findings when they match
the declared model. A deviation from the declared model is a defect candidate. The fade and band rules of R2.3 apply
to the laboratory stimulus, never to a device. No oversampling, ADAA or bit-depth change is recommended for a
protected engine.

### R2.5 Open contract questions (for the integration authority)

- **Q1.** The local `QuadratureRecord`, provisional until `reference/convergence.py` exists. Should its fields (rule,
  smoothness class, parameter and values, successive differences, η and source, tolerance, ε_ref) form the shared
  record, or should this module migrate to the shared type?
- **Q2.** C13 names three exactness classes. The trapezoid rule itself is labelled "numerical rule": it is not a
  reference value, and its error is a certified bound or a record. Should this fourth label be accepted, or should the
  rule become private?
- **Q3.** `ReferenceNotConverged` is local to this module and carries the shared code `REFERENCE_NOT_CONVERGED` (C9,
  P1). `errors.py` was not edited. Should there be one shared exception type?
- **Q4.** Two-tone labels: one representative per conjugate pair, and frequency-0 labels kept with Re{c} realised.
  Coincident labels are never merged inside the reference. Does this match the input that `folding.py` expects for
  coherent collision summation?
- **Q5.** `reference/nonlinear.py` imports `reference/analytic.py` (the M1 THD definitions). This is permitted by the
  independence test, but it is a dependency inside the reference library. Please confirm it.
- **Q6.** Floors in per-line checks (P13): tests use a relative tolerance plus an absolute floor at the rounding or
  quadrature level, stated per check. Should the floor rule become part of P13?
- **Q7.** Round-3 reference additions:
  - ADAA1 linear response and polynomial kernel (V8);
  - the leakage bound of R2.3 as a sweep-plan reference;
  - the finite-F BLA for quintics (N18.9).
- **Q8.** `docs/TEST_INVENTORY.md` is generated and was not edited. The integration authority regenerates it.

### R2.6 Record of this round

- **Commands** (from the worktree root):
  - `OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_nonlinear.py`;
  - `OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_5/round2_sweep_k2.py`;
  - `OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_5/round2_reference_mutants.py`.

  Each JSON records interpreter, library versions, platform, commit, dirty flag, command and thread settings.
- **Failed or repeated work:**
  - a mid-rise quantiser level off by one step, found by review before the first test run;
  - the first test run had 4 failures:
    - a quadrature floor (2e-15) below quad's own error on an exactly zero arctan line;
    - a sampled-variation check that ignored its O(h) error;
    - the "levels meet" boundary, which returned 0.30000000000000004 and is now exactly constant;
    - a hand-formula floor below the rounding of sin(kt).

    Three of these were test-side tolerances, set afterwards from the cross-check's own accuracy; one was a
    reference change (exact constant output);
  - SciPy quadrature at epsabs 1e-14 raised IntegrationWarnings, so the tolerances became 1e-13/1e-12 (no warnings,
    verified by a test);
  - the first mutant run was shadowed by the project `pythonpath` (R2.2);
  - the sweep script needed three runs: a division by zero for an absent order, then C1 and C2 as above.
- **Not measured:** active agent effort and integration overhead. Only the test and script run times above were
  measured, on the shared 2-CPU machine (load average about 1.3 during the runs).

## Round 3 (checkpoint 17)

Status: **independent reference library and research only.** Authority: independent engineering checkpoint 17, §5
(`docs/governance/reviews/2026-12-02_17_CONDITIONAL_AUTHORISATION_CONTINUED_PARALLEL_DEVELOPMENT.txt`): "Resolve the
failed C2 research criterion without retrospective threshold relaxation; investigate sweep deconvolution limitations;
submit A1 through A10 for pre-registration review". No M2.5 production code is authorised, and this round adds none:
no `dsp_lab.analysis`, `runner` or `signals` code, no lab case and no configuration. Branch `research/m2.5-round3`
from `c1638e8`; worktree `/home/claude/wt/m2.5-r3`. Sections N1–N19 and R2.1–R2.6 above are left as written. Where
this round supersedes one of their statements, R3.7 says so.

### R3.1 C2: cause of the failing cell (pre-registered)

- **Round-2 C2 stays FAILED.** Its threshold, value and label are unchanged. `round2_sweep_k2.py` and
  `round2_sweep_k2.json` are byte-identical: SHA-256 `d7b4e842…a8a682d` and `334c3010…5409430`, checked before this
  round, inside the C2 script (`round2_files_unchanged: true`) and at the end.
- **Pre-registration first.** `results/research/m2_5/round3_c2_preregistration.md` was committed on its own, as
  `4a8a25a`, before the script existed and before any round-3 computation. It fixes the hypotheses, interventions,
  controls, grid, model formula and decision rules. The experiment is deterministic, so no seed was used.
  `scripts/research/m2_5/round3_c2.py` refuses to run if that file differs from its committed version, and it
  records the commit. Result: `results/research/m2_5/round3_c2.json` (commit `3f725cb`). One run, 1.3 s.
- **Hypotheses** (derivation in the pre-registration, §2):
  - **H1.** The isolated order-4 component starts at t = 0 with instantaneous frequency 4f₁ = 160 Hz, which is the
    lower band edge. Its first-order onset echo is stationary at τ₄ exactly at that edge.
  - **H2.** The onset step of a cosine-type component (y(0⁺) = 1), divided twice by the stimulus end-truncation term
    (ON×END), gives a second-order echo stationary at f** = f₁ exp((T_e + t_s − τ_k)/(2L)). That is 400√k Hz for
    t_s = 0, so 800 Hz for k = 4, inside the flat band. Its stationary-phase level is
    pred₂ = w|T_on||E_X|/|X_s|²·√(f**/(2L))/∫w.
  - **H3.** Discretisation (alternative).
  - **H4.** FFT length or regularisation (alternative).
- **Outcome against the pre-registered rules:**

| Rule | Inputs (measured) | Outcome |
|---|---|---|
| R0 reproduction | cosine 0.0 and sine 0.0 difference from round 2; padding control 1.6e-16 | passed |
| H1: sine-type reduction ≥ 3 under onset extension to 120 Hz and to 80 Hz | 9.22× and 9.99× | **established** |
| H2(a): cosine, extension → + end fade, ≥ 3 | 59.3× | |
| H2(b): cosine, extension → + step cancellation, ≥ 3 | 22.4× | |
| H2(c): fade change / pred₂ within [1/1.5, 1.5] | 0.853 (G0: 6.36e-7 vs 7.45e-7); 0.857 (G1: 5.82e-7 vs 6.79e-7) | **established** |
| H3: half-jump onset; 96 kHz versus 48 kHz with matched end time, both within (1/1.15, 1.15) | 0.9992; 1.0078 | **refuted** |
| H4: nfft ×2; β ×1e-3; β ×1e3, each within (1/1.10, 1.10) | 1.0000; 1.0000; 0.972 | **refuted** |
| residuals ≤ 2.5e-7 (cosine; both mechanisms removed) | extension + fade 9.7e-9; extension + step cancellation 2.6e-8 | passed |
| **cause of the cell** | | **ESTABLISHED** |

- **Attribution** (descriptive, vectors). e(G0) = 8.34e-7 + 9.34e-7j (|e| = 1.25e-6) splits into three parts:
  - onset-extension part, 8.15e-7 + 3.56e-7j (H1, with H2's shift from 800 to 693 Hz);
  - end-fade part, 1.0e-8 + 5.82e-7j (H2);
  - residual, 8.5e-9 − 4.8e-9j.
- **Descriptive matrices.** With only the stimulus end faded (G2), the whole C2 region outside row k = 4 drops to
  ≤ 3.9e-8, for both component types. Row 4 keeps the band-edge onset echo of H1 for every component (all onsets at
  t = 0 are stationary at 4f₁ at τ₄): up to 5.7e-7 (sine type) and 6.2e-7 (cosine type).
- **Meaning.** The failing cell is the sum of two mechanisms of an **isolated test component**:
  - the band-edge onset echo;
  - the ON×END echo of its onset step.
  
  A polynomial's output has no onset step: y(0) = g(0), and the even-order cosine steps cancel the DC shift. So
  neither mechanism enters the k = 2 result of round 2, and the round-2 conclusion on H-END is unaffected. The cause
  is identified, but C2 itself is not re-labelled. H2 is new and second order; it also explains the round-2 DC
  rectangle and the "floor" of isolated cosine components (R3.2, S6). **Rule for analyser test design** (lab only):
  isolated test components with an onset step are not representative of device outputs; acceptance fixtures use
  device outputs, or components with smooth onsets below the band.

### R3.2 Sweep deconvolution limitations (derived, verified; laboratory stimuli only)

Script `scripts/research/m2_5/round3_sweep_limits.py`, results `results/research/m2_5/round3_sweep_limits.json`
(about 4.6 s). The verification criteria V1a–V6b were fixed in the script's docstring before its first run. V6b was
formulated after the C2 run had printed DC-rectangle values, so it is a consistency check, not a blind prediction.
Every rule below applies to the laboratory stimulus, its band plan and its evaluation. **None is a requirement on a
device.**

| # | Limitation | Derivation (summary) | Verification | Lab-stimulus rule |
|---|---|---|---|---|
| L1 | **End truncation (H-END)**: order j leaks into order k < j | First-order term −(Y_j/X_s)(E/X_s), stationary at f* = f_T k/j (round 2). Bounding \|E\| over φ_T: **B(k, j) = w(f_T k/j)·jk/(πL(j² − k²)∫w)**. f_T enters only through w, so the leakage is set by L, the band integral and the order ratio. Polynomial: relative error of order k ≤ Σ_{j>k} B(k, j)\|b_j\|/\|b_k\| plus the non-H-END floor | V1a **passed**: measured ≤ B at all 40 flat-band points (6 configurations: f₂ = 4, 5, 6 kHz; f₁L = 9, 17, 34; hi = 3.2 and 2.4 kHz), measured/B = 0.457–0.936. V1c passed: cubic k = 2: 3.26e-4 ≤ 3.50e-4; quartic k = 3: 9.54e-5 ≤ 1.02e-4. V1b (the φ_T-specific P within factor 1.5) **FAILED**: 0.616 at f₂ = 6 kHz. It stays failed; see the post-hoc note below | Plan check: Σ_{j>k} B(k,j)\|b_j\|/\|b_k\| ≤ the leakage budget of order k. No first-order echo lies in band if f₂ > j_max·hi/k_min; otherwise fade (L2) |
| L2 | **Fade length** | A raised-cosine fade from f_a over D = L ln(f_T/f_a) turns the end step into env″ jumps of (π/D)²/2 at both ends: \|E_b(f)\| ≤ ¼(π/D)²[(2π(f_b − f))⁻³ + (2π(f_b + f))⁻³], read at f_b k/j | f₂ = 4 kHz, hi = 3.2 kHz, max upper triangle, measured/predicted: 3250 Hz (D = 88 ms) 7.0e-9/1.3e-8; 3300 Hz 1.9e-8/1.5e-8; 3400 Hz 7.9e-9/2.0e-8; 3600 Hz 2.4e-8/4.5e-8; 3800 Hz (22 ms) 1.30e-7/1.57e-7; 3950 Hz (5.3 ms) 1.40e-6/1.82e-6. Abrupt: 3.26e-4. V2a and V2b passed | Fade above the band (f_a ≥ hi + 50 Hz here) with D long enough that P_fade ≤ budget. A fade shorter than about 20 ms at f₂ = 4 kHz leaves ≥ 1e-7. The floor is about 1e-8 |
| L3 | **Onset (f₁) and the lower band edge** | Order k starts at f_on = k f₁. If f_on > lo, the band weight below the onset is missing: self-error ≈ W(f_on)/∫w, W = ∫_lo^{f_on} w. If f_on ≤ lo, a first-order onset echo remains at the edge (C2 H1) | Sine-type order 4 with the end fade, measured/predicted: lo = 100 Hz 3.10e-4/3.09e-4; 120 Hz 9.44e-5/9.38e-5; 140 Hz 1.31e-5/1.20e-5. Order 5 at lo = 160 Hz: 9.85e-5/9.76e-5 (round 2's 9.9e-5 explained). Onset at or below the edge: 5.8e-7 (0 Hz below), 1.2e-7 (10 Hz), 2.7e-8 (20 Hz ≈ one Fresnel width √(lo/L) = 19.4 Hz), 3.1e-9 (40 Hz), 3.8e-10 (80 Hz). V3a and V3b passed | k_max·f₁ ≤ lo − √(lo/L) (onset at least one Fresnel width below the band). At the edge itself, about 6e-7 |
| L4 | **Record length** (L, nfft) | B ∝ 1/L. The deconvolution's cross-correlation spans 2ns − 1 samples, so nfft < 2ns wraps | measured(k=2, j=3)·L = 1.30e-4, 1.38e-4, 1.27e-4 for f₁L = 9, 17, 34 (V4a, spread 8.6 % < 15 %). nfft ×2, ×4 and ×8 agree within 1e-9 (V4b). ×1 (131072 < 2ns) shifts k = 3 by 4.0e-8 | Leakage scales as 1/L: double the sweep to halve it. nfft ≥ 2ns |
| L5 | **Non-integer alignment** | (a) τ_k·fs is not an integer: the response at τ_k + δ is u·g(δ), g(δ) = Σw e^{j2πfδ}/Σw, so arg g ≈ 2πm₁δ and 1 − \|g\| ≈ 2π²σ_f²δ². (b) A peak search moves the evaluation point by the echo's slope. (c) f₁L ∉ ℤ: phase −2πf₁L(k − 1) | (a) nearest sample: k = 2: δ = 0.20 sample gives phase 0.0445 rad and loss 2.0e-4; k = 3: δ = −0.31 gives −0.068 rad and 4.6e-4. The pulse model holds to 1.3e-9 (V5a); the moments to 1 % and 10 % (V5b). (b) relative error at the searched peak / at exact τ_k: k = 1 7.9e-6/6.2e-6; k = 2 5.6e-4/3.3e-4; k = 3 1.1e-6/2.9e-7. (c) f₁L = 17.37: phase reproduced to 1.2e-9 (V5c) | Evaluate the analytic response at the exact fractional τ_k = −L ln k (direct sums), never at the nearest sample and never at a searched peak when L is known. Synchronised generator (f₁L ∈ ℤ); otherwise phases are withheld (`sweep_phase_not_meaningful`, N5.8) |
| L6 | **DC** | A constant output a₀ over the record is a rectangle. Its echo at τ_k is second order (C2 H2 for a step): ON(rect)×END(X) with level L1, plus END(rect)×ON(X) with level L2, both at f** = √(k f₁ f_T); \|L1 − L2\| ≤ \|echo\| ≤ L1 + L2. A polynomial's even-order DC shift b₀ does not produce it (its step cancels) | Abrupt stimulus, k = 1…4: 3.3e-8, 2.3e-7, 3.8e-7, 5.6e-7, inside the [\|L1 − L2\|/1.5, 1.5(L1 + L2)] envelopes (V6a). With the end fade, L1 vanishes and the measured/L2 ratio is 1.00, 1.00, 0.99 for k = 1–3 (V6b; post-hoc formulation) | Remove the device's static offset before deconvolution (for example the mean of a pre-roll). Budget \|a₀\|(L1 + L2)/\|b_k\| otherwise |

**Post-hoc diagnostic of V1b** (added after the failure; labelled; V1b stays failed). Every V1b failure is at
f₂ = 6 kHz. If the end phase and frequency are taken at (ns − ½)/fs instead of ns/fs, measured/P becomes 0.995–1.025
at all 40 points, in every configuration. (ns − ½)/fs is the continuous end time to which the sampled sum corresponds
under the midpoint rule. With ns/fs the ratios are 0.62–0.95. The round-2 H-END model used ns/fs, and its 0.92–0.95
agreement at f₂ = 4 kHz is the same half-sample convention error, smaller there. B does not depend on φ_T and is
unaffected. The pre-registered C2 model pred₂ also used ns/fs (0.853 and 0.857, inside its factor 1.5). Whether the
midpoint convention tightens pred₂ was not evaluated.

Folding (N5.8 item 6: order k valid for f < fs/(2k)) is unchanged and was not re-examined.

### R3.3 Shared-record mapping (round-2 decision)

- `nonlinear.ReferenceNotConverged` **is** `dsp_lab.reference.convergence.ReferenceNotConverged`: the same class, the
  same code `REFERENCE_NOT_CONVERGED`, an ArithmeticError. `smooth_saturation_coefficients` raises it with the failed
  shared record of the binding order, or with `None` if only one grid was computed.
- `QuadratureRecord` keeps every round-2 field. It gains `coefficient_history` (default `None`) and two methods:
  - `to_convergence_records()`: one shared `ConvergenceRecord` per line (P13), built by `convergence.record`. The
    `parameters` are the grids, the `values` are b_k(L_i), and the per-order differences maximise to the sup-norm
    record;
  - `to_convergence_record()`: the binding order.
  
  Non-convergence, or a failed geometric condition e^{−ηL/2} ≤ ½, withholds acceptance with a reason. An exact zero
  declared accuracy (zero drive) is mapped to `math.ulp(0.0)`, which is a true bound. The rule, η and its source have
  no shared field: they are named in `quantity` and kept on the local record (CQ-R3-1).
- `nonlinear.py` now imports `dsp_lab.reference.convergence`, as permitted by the round-2 decision on imports within
  the reference library. The round-2 test's whitelist was extended by that one module; this is the only change to
  the round-2 test file.

### R3.4 Pre-registration package A1–A10

`docs/M2_5_PREREGISTRATION.md` is a proposal for independent review and has not been evaluated. For each of A1–A10 it
gives: the quantity and estimator, the reference and its exactness class, the threshold and its justification, the
procedure and α, the sample size with power, the fixtures and seeds, the mutations and the evaluation order.

- Statistics: family-wise α = 0.05 with Bonferroni.
- Sample sizes: n = 2000 per coverage family, with power ≥ 0.99 against a true coverage of 0.92 and 0.80–0.86
  against 0.93; n = 1000 per false-positive family (≤ 4 events pass; P(pass) is 0.95 at 0.2 % and 1.5 × 10⁻⁵ at
  2 %).
- Seeds: twelve roots from SHA-256 of stated labels, checked against every spent root
  (`scripts/research/m2_5/round3_preregistration_numbers.py`).
- Heritage: intentional distortion is separated from defects through class-I (characteristic) and class-D (defect)
  fixtures.
- Also included: the refined production module boundary (R2.4 rows 1–5; BLA and sweep later) and a list of open
  items.

### R3.5 ADAA1 reference (Q7; optional item, done)

`reference/nonlinear.py` gains three functions, all **exact**, with units, phase and exactness in their docstrings:
- `adaa1_linear_response(ν)` = e^{−jπν}cos(πν);
- `adaa1_polynomial_kernel(a)`: the exact rational divided difference;
- `adaa1_polynomial_lines(a, A, ν, φ)`: unfolded steady-state lines. The kernel's symmetry makes
  c_m = 2e^{jm(φ − ω/2)}Σ_s R_{m,s}cos((s − m/2)ω), so ψ_m ∈ {0, π}, which proves V8's observation.

They are checked against:
- the ADAA1 division form in exact rational arithmetic with a direct DFT (per line, 1e-12 relative);
- the static Chebyshev lines at ν = 0;
- exact divided differences;
- round 1's V8 droop values (at the exact frequencies 37, 1001, 2049 and 3001 per 8192).

The leakage bound B(k, j) of R3.2 is **not** made a reference function this round. It exists in the script only
(Q7, second part: open).

### R3.6 Tests and mutations

- **Command:** `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q
  tests/analytic/test_reference_nonlinear_round3.py tests/analytic/test_reference_nonlinear.py
  tests/analytic/test_reference_independence.py`.
- **Result:** 156 passed (51 new, 102 round-2, 3 independence) in 1.4–1.9 s. `tests/analytic/test_folding.py`
  (shared convergence tests, unchanged) passed 30. The full suite was not run (instruction).
- **In-file checks:**
  - mutations: record values of the next order (with independent recomputation); ADAA1 kernel without 1/(n + 1);
    ADAA1 delay sign;
  - guards: a failed quadrature never maps to an accepted record; the geometric condition withholds acceptance.
- **Source-level mutants** (`scripts/research/m2_5/round3_reference_mutants.py`, isolated `sys.path`, about 19 s):
  - control: 153 passed;
  - **10 of 10 killed**: ADAA1 kernel 1/(n+1) (28 failures); rotation sign (23); linear-response delay sign (9); DC
    doubled (8); mapping takes the next order (4); geometric condition ignored (1); non-convergence ignored (1);
    exception without record (1); history not recorded (9); zero accuracy passed (1).

### R3.7 Superseded statements (insertions only; the earlier text stays)

- **R2.3 "Decision"**: "The cause of that cell is not established. A candidate is the onset step…". Superseded by
  R3.1: the cause is established, as H1 + H2. C2 stays failed.
- **R2.3 consequence 2**: "verified within 8 % in the flat band". Refined by R3.2: the deviation is the half-sample
  end-time convention (post hoc). B is the φ_T-free envelope.
- **R2.3 consequence 3**: "an observation… not tested further". Superseded by R3.2 L3: the missing-band model is
  verified, and the rule is now k_max·f₁ ≤ lo − √(lo/L).
- **R2.5 Q1 and Q3**: answered by the round-2 decision and implemented (R3.3). **Q7**: the ADAA1 parts are done
  (R3.5); the leakage-bound reference is open; the quintic finite-F BLA is open.
- **N16 "Sweep"**: the unidentified k = 2 limitation was replaced in round 2. The round-3 limits L1–L6 add to it.

### R3.8 Open contract questions (for the integration authority)

- **CQ-R3-1.** `ConvergenceRecord` has no field for the rule, the analytic rate (η and its source) or the requested
  tolerance. They are written into `quantity`. Should the shared record gain an optional notes or metadata field?
- **CQ-R3-2.** `convergence.record` requires a declared accuracy > 0. Exact zeros are mapped to `math.ulp(0.0)`.
  Accept this, or allow 0 for exactly-zero values?
- **CQ-R3-3.** Granularity: the mapping gives one shared record per line (P13), plus a binding-order summary. Is that
  the intended unit, or one record per reference call?
- **CQ-R3-4.** The local exception name aliases the shared class; it is not a subclass. Is that acceptable for every
  workstream (catching and identity)?
- **CQ-R3-5.** Analytic models of sampled truncation: should the contracts state the midpoint correspondence (end
  time (ns − ½)/fs; compare the C14 half-jump convention)? Post hoc, it moved the H-END model from 0.62–0.95 to
  0.995–1.025.
- **CQ-R3-6.** Should the sweep stimulus rules (fade, band edges, exact-τ_k evaluation, nfft ≥ 2ns, DC removal) become
  a contract entry for lab stimuli, or stay in the M2.5 plan?
- **CQ-R3-7.** ADAA1 references are placed in `reference/nonlinear.py`, which the C13 table does not list. Please
  confirm.
- **CQ-R3-8.** The A1–A10 roots of `docs/M2_5_PREREGISTRATION.md` §5 should be checked against the other workstreams'
  round-3 roots and registered as reserved (not spent).
- **CQ-R3-9.** `docs/TEST_INVENTORY.md` was not edited. The new test file needs the integration authority's
  regeneration.

### R3.9 Record of this round

- **Commits** (branch `research/m2.5-round3`):
  - `4a8a25a`: pre-registration, on its own;
  - `3f725cb`: C2 script and result;
  - `0ce0cd6`: sweep limits;
  - `400b911`: shared-record mapping;
  - `080d323`: A1–A10 proposal and numbers;
  - `ad0a392`: ADAA1 and mutants;
  - this plan section.
- **Environment:** CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1, Linux x86_64, shared 2-CPU machine;
  `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`. Each JSON records interpreter, libraries, platform, commit, dirty
  flag, command and threads. `round3_c2.json` records the pre-registration commit and the file's SHA-256 (`b0c0d9dd…`).
- **Commands** (from the worktree root; prefix `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src
  /tmp/venvt/bin/python`): `scripts/research/m2_5/round3_c2.py`; `round3_sweep_limits.py`;
  `round3_preregistration_numbers.py`; `round3_reference_mutants.py`; and the pytest command of R3.6.
- **Failed or repeated work:**
  - C2: one run. R0 passed exactly, so there was no repeat.
  - Sweep limits: two runs. Run 1: V1b failed. Run 2 added the labelled post-hoc diagnostic, and a discriminating
    version of a descriptive DC check: in run 1 that check used only the faded stimulus, where it could not
    discriminate. All run-1 values were unchanged (checked field by field).
  - Pre-registration numbers: four runs while choosing sample sizes for power: coverage n from 1000 to 2000, the
    exposure design added, then detection n from 1000 to 2000. No data were involved: these are design
    calculations. The committed JSON is from the fourth run.
  - Shared-record mapping:
    - the first patch attempt aborted on a no-op anchor check before writing anything;
    - one new test first assumed that tanh(8x) at K = 31 records two grids with `max_points = 64`. The initial grid
      is already 64, so no record exists there; the test now uses 256, corrected before its first run.
  - ADAA1: one first-run test failure, test-side: the round-1 droop values had been compared at rounded frequencies
    (0.122 against the exact 1001/8192; difference 1.8e-3 dB).
  - One commit message stated 32 ADAA1 test items instead of 39. It was amended before anything was pushed.
- **Not changed:** `MATHEMATICAL_CONTRACTS.md`, `errors.py`, configurations, `TEST_INVENTORY.md`, the registers,
  other reference modules, and the round-2 scripts and results. Nothing was pushed.

## Round 4 (checkpoint 18)

Status: **research, pre-registration and specification only.** Authority: independent engineering checkpoint 18, §5
(`docs/governance/reviews/2026-12-02_18_CONTINUED_ACCELERATED_PARALLEL_DEVELOPMENT.txt`): "Continue research and
production specification preparation. The mechanism reported for the C2 failure is acknowledged. Preserve the
original failed outcome. Investigate V1b without retrospectively changing its criterion. Submit the complete A1–A10
pre-registration package for independent review." Branch `research/m2.5-round4` from `25efbcf`; worktree
`/home/claude/wt/m2.5-r4`. No production code, lab case or configuration; `reference/nonlinear.py` is unchanged.
Earlier sections are left as written; R4.6 lists what this round supersedes.

### R4.1 V1b: pre-registered re-check V1b-R1 and competitor K1

- **V1b stays FAILED** (0.616 at f₂ = 6 kHz). Its criterion is not re-evaluated. `round3_sweep_limits.py` and `.json`
  and the round-2 sweep files are byte-identical (checked by the script before and after the run, and by
  `tests/analytic/test_m2_5_round4_facts.py`).
- **Order of work.**
  1. `bd901ff`: analytic design script (end times, frequencies and phases only; no FFT, no deconvolution).
  2. `5e490bb`: pre-registration `results/research/m2_5/round4_v1b_r1_preregistration.md`, with the design JSON.
  3. `f2a948c`: experiment script. The script refuses a dirty tree or a changed pre-registration.
  4. `00560f3`: result of the one official run (clean tree at `f2a948c`, 2.7 s).
- **New conditions** (none used in round 3):
  - G1: f₂ ∈ {4.5, 5.5, 7, 8} kHz × f₁L ∈ {13, 25};
  - G2: two end-phase scans, (6.5 kHz, 21) and (7.5 kHz, 15), with ns₀ + m, m = 0…7. φ_T moves by 2πf_T/fs per sample
    while f_T is constant to 4 × 10⁻⁴;
  - G3: a partial raised-cosine end fade (f_a = 4 kHz, depth r = 0.5 and 0.25).
  
  98 flat-band points; 54 discriminate between the conventions (|ln P_mid/P_ns| ≥ ln 1.25, fixed by design before
  the run).
- **Reproduction gate R0:** all 60 round-3 S1 rows reproduced with relative difference 0.0.

| Rule (pre-registered) | Measured | Outcome |
|---|---|---|
| V1b-R1 (H-mid): every point ρ_mid = measured/P_mid within [1/1.10, 1.10] | 98/98; ρ_mid 0.970–1.040 (G1 0.989–1.033; G2 0.970–1.040; G3 1.013–1.023) | **ESTABLISHED** |
| K1 (phase-independent amplitude factor): supported iff every G2 spread of ρ_ns ≤ 1.10; refuted iff every spread > 1.25 | spreads 1.99–3.30 (7 of 7 (k, j) scans) | **REFUTED** |
| S (secondary): exact discrete tail (x/sin x per term) better than midpoint and within ln 1.05 | median \|ln ρ\| 0.0009 vs 0.0217; max 0.0115 | **SUPPORTED** |
| CQ-R3-5 may be proposed iff V1b-R1 ESTABLISHED and K1 REFUTED | | **may be proposed** |
| descriptive: the original V1b rule (P_ns, factor 1.5) on the new points | fails at 19 of 98 points; ρ_ns 0.454–1.987 | (no decision) |

- **Interpretation.** The H-END leakage of a sampled sweep follows the end phase at (ns − ½)/fs, not at ns/fs. Within a
  scan where f_T is fixed and only the end phase moves, measured/P_ns swings by factors 2–3.3, while measured/P_mid
  stays within 4 %. This excludes an f_T-dependent amplitude factor (K1). The exact tail of the sampled sum (phase at
  the midpoint, magnitude (Ω/2)/sin(Ω/2) relative to 1/Ω, Ω = 2π(f_T ∓ f)/fs) removes the remaining 2–4 %: the
  median error falls to 0.09 %.
- **Proposal for CQ-R3-5 (for the integration authority; not adopted here).** "Analytic models of a truncated
  sampled sum place the truncation at the midpoint (ns − ½)/fs. Where the model's accuracy must be better than a few
  percent, each end term carries the exact discrete factor (Ω/2)/sin(Ω/2)." Evidence: V1b-R1, K1 and S above, and the
  identity test `test_sampled_tail_has_midpoint_phase_and_x_over_sin_x_magnitude` (with an end-time mutant). The
  C14 half-jump convention is the same statement for a sample on a jump.
- **Limits.**
  - G3 tests a partial fade that keeps a scaled end step. The full-fade model S2 (env″ jumps) was not re-examined.
  - Whether the midpoint convention tightens the C2 model pred₂ (0.853, 0.857) is still not evaluated.
  - Only the H-END first-order term was tested.

### R4.2 A1–A10 pre-registration package (Revision 2)

- `docs/M2_5_PREREGISTRATION.md` gains "Revision 2 (checkpoint 18)" and a revision log. The round-3 text is kept:
  11 inline **[Rev. 2: …]** markers were inserted, and deleting them restores the round-3 text exactly (checked).
- The review index is `docs/M2_5_PREREGISTRATION_PACKAGE.md`.
- The numbers come from `scripts/research/m2_5/round4_preregistration_package.py` (clean-tree run at `13f5176`,
  result `0595322`, 7 s).
- **For every criterion** Revision 2 states: sample size, power, tolerance with derivation, reference independence,
  mutation coverage, Heritage class and seeds.
- **Findings** (before any evaluation; R2-2):
  - (a) the round-3 plans fold no order ≤ K, so M-A1e and M-A1f were unexposable. Plan P3 = (2¹⁴, 1001) is added;
  - (b) F-NL-02 at A = 1 has c₁ = 0;
  - (c) 19 + 20 kHz at 192 kHz collides at order 5;
  - (d) the A3(b) threshold 3.2 is not the Bonferroni quantile (2.995);
  - (e) A3(c) was untestable and is replaced;
  - (f) D-NL-05 had no criterion and is assigned to A1(D);
  - (g) M-A4f is exposed by A4(c), not by A8 (0.075);
  - (h) M-A6a is assigned to A6(a);
  - (i) A8: all 12 families pass with probability 0.957 at 0.1 %, but only 0.52 at 0.2 %. Design target 1e-3 per
    capture;
  - (n) under the adopted P13 rule every clip and quantiser line is `reference_limited` against its closed form
    (α_k = 1.6 × 10⁻⁸ for a clip at N = 2¹⁴; up to 1.1 × 10⁻² for the 8-bit quantiser). The proposal is the direct-sum
    sampled DFT as the binding reference for those lines (CQ-R4-2).
- **Seeds.** No new root. The twelve reserved roots were re-derived and checked against the checkpoint-18 spent list
  and the M2.4 reserved roots.

### R4.3 Production interface specification

`docs/M2_5_PRODUCTION_INTERFACE_SPEC.md` (text only). It gives signatures, units, conventions, error codes, statuses
and record fields for:
- `analysis/nonlinear_lines.py`, `imd.py`, `static_curve.py`, `nonlinear_character.py` and `antialias_props.py`, on
  `lines.measure` (revision 1) and `folding` (revision 1);
- `signals/` signatures;
- a criterion-to-function map.

### R4.4 Tests

- **Command.** `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q
  tests/analytic/test_m2_5_round4_facts.py tests/analytic/test_reference_nonlinear_round3.py
  tests/analytic/test_reference_nonlinear.py tests/analytic/test_reference_independence.py tests/analytic/test_folding.py`.
- **Result.** 215 passed in 2.9 s: 29 new, 51 + 102 from rounds 2–3, 3 independence, 30 folding. The new file passed
  on its first run. The full suite was not run.
- **New tests.** Two are in-file mutation checks:
  - the "no fold" plan check applied to P3 must fail;
  - an end term placed at N instead of N − ½ must break the tail identity.

### R4.5 Open contract questions (for the integration authority)

- **CQ-R4-1** (CQ-R3-5). Adopt the midpoint end-time convention, with the optional exact discrete factor (R4.1)?
  The pre-registered precondition (V1b-R1 ESTABLISHED, K1 REFUTED) is met.
- **CQ-R4-2.** Under P13, a sampled infinite series makes every kink or jump line `reference_limited` against its
  closed form. Should the direct-sum sampled DFT of `reference/folding.py` be the binding A1 reference for those
  lines, with closed form + α_k as the model-level self-check? And is an alias bound α_k a "reference bound" in the
  sense of P13?
- **CQ-R4-3.** Add the proposed codes `NONLINEAR_PLAN_INFEASIBLE` and `LEVEL_SWEEP_INSUFFICIENT`, and the statuses
  `phase_not_meaningful`, `phase_undefined_no_fundamental`, `estimate` and `withheld`, to `errors.py` and the status
  list at the production authorisation?
- **CQ-R4-4.** `docs/TEST_INVENTORY.md` was not edited; `test_m2_5_round4_facts.py` needs regeneration of the
  inventory.
- **CQ-R4-5.** The A8 design target of 1e-3 false claims per capture: is it acceptable as configuration data
  (`false_alarm_probability`), with the union bound per capture?

### R4.6 Superseded statements (insertions only)

- **R3.2, the post-hoc note on V1b.** The half-sample diagnostic is now a pre-registered result on new conditions
  (R4.1). V1b itself stays failed.
- **R3.8 CQ-R3-5.** Its precondition, a pre-registered re-check, is met (R4.1, CQ-R4-1).
- **R3.4 and `docs/M2_5_PREREGISTRATION.md` Revision 1.** Completed and corrected by Revision 2 (R4.2). The round-3
  text is marked, not deleted.

### R4.7 Record of this round

- **Commits** (branch `research/m2.5-round4`):
  - `bd901ff` design script;
  - `5e490bb` V1b-R1 pre-registration and design JSON;
  - `f2a948c` V1b-R1 script;
  - `00560f3` V1b-R1 result;
  - `60a57c0`, `88d8a7d` package script and numbers;
  - `13f5176`, `0595322` reference-limited counts;
  - `22a76ea` pre-registration Revision 2;
  - `9b21e30` index, specification, tests;
  - this plan section.
- **Environment.** CPython 3.13, NumPy 2.5.3, SciPy 1.18.1, Linux x86_64, shared 2-CPU machine;
  `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`. Each JSON records interpreter, libraries, platform, commit, dirty flag
  and command.
- **Failed or repeated work:**
  - **Design script.** One development run before its commit, from a dirty tree; that output was deleted. The
    committed JSON is from a clean-tree run.
  - **V1b-R1.** One `--r0-only` development run on round-3 configurations (R0 exact), then the single official run.
    No repeat.
  - **Package script.**
    - Development run 1 stopped with a ZeroDivisionError. Cause: F-NL-02 at A = 1 has no fundamental. This was a
      specification gap, now R2-2(b).
    - Development run 2 completed, but the bias-for-power bisection returned 0.459 for both power targets. SciPy's
      noncentral-t cdf returns NaN at large noncentrality; it is now treated as 0.
    - A third development run (dirty) checked the fix. Then came the clean run `88d8a7d`.
    - The reference-limited addition was first run on a tree with an uncommitted documentation edit. That run was
      discarded (identical values) and re-run clean with the edit stashed (`0595322`).
  - **Pre-registration markers.** The first insertion attempt aborted on an anchor assertion before writing anything.
  - **Revision 2 commit.** Amended once to make two sentences precise (the tanh reference-limited lines; the A2
    capture count) before any later commit. Nothing was pushed.
- **Not changed:**
  - `MATHEMATICAL_CONTRACTS.md`, `errors.py`, configurations, `TEST_INVENTORY.md`, `LIMITATIONS_REGISTER.md`;
  - `analysis/*`, `runner/*`, `signals/*`, `reference/*`;
  - every earlier result file (round 1 to round 3, byte-identical);
  - `ci-evidence/`, `results/m2.2/`, `docs/reports/`, `docs/governance/`.

  No tag was created and nothing was pushed.

## Round 5 (checkpoint 19)

Status: **research and recommendations only.** Authority: independent engineering checkpoint 19, §7
(`docs/governance/reviews/2026-12-02_19_ENGINEERING_DIRECTION_ACCELERATED_PARALLEL_DEVELOPMENT.txt`). Branch
`research/m2.5-round5` from `b4af6d9`. No production code; `reference/nonlinear.py` and the pre-registration are
unchanged; no binding experiment was begun and no reserved root was used. The original **C2 and V1b outcomes stay
FAILED**. Earlier sections are left as written.

### R5.1 Mutation exposure for A6 and A8

Reference-side prototypes; `scripts/research/m2_5/round5_mutation_exposure.py` → `round5_mutation_exposure.json`.
Details and open items O1–O4: `docs/M2_5_ENGINEERING_RECOMMENDATIONS.md` §1.
- **M-A6a:** exposed by A6(a) with probability 1.0 (forced symmetric fit 1960–2400 SE from the true levels); not
  exposed by A6(b). Resolved.
- **M-A6b:** exposure depends only on the interval scale ratio r; 1.0 if σ̂² is omitted (r = 166); not reliably exposed
  for 0.90 < r < 1.12. The definition must be fixed (O2).
- **A6(b) feasibility:** SE(ĉ) = 4–6 × 10⁻⁵ at SNR 40 dB against the limit 0.0078. Resolved for the stated SNR
  definition (O1).
- **M-A8c:** exposed (1.0) only if the leakage control uses an unmodelled fundamental and enough leakage (rectangular
  weights, or Hann with SNR ≥ 80 dB); an equivalent mutant if the fundamental is fitted jointly. Open: fixture (O3).
- **M-A8d:** not exposable on the pre-registered plans at realistic noise (needs SNR ≥ 140 dB at N = 2¹⁴).
  Recommended: a deterministic noise-free check (O4).
- **R5-MC** (root 4369278130279365780, n = 4000): linearised SE SUPPORTED (sd/SE 0.989, 0.991 ± 0.011; coverage
  0.9535, 0.9508 ± 0.0034).

### R5.2 Engineering recommendations

`docs/M2_5_ENGINEERING_RECOMMENDATIONS.md`; numbers from `round5_recommendations.py` → `round5_recommendations.json`.
- A8 target 10⁻³ per capture, derived from 12 families and a 0.95 family-wise pass probability (bound 1.04 × 10⁻³).
- One measurement accuracy for all profiles; U₉₅ ≤ T/4; structural separations computed for P2–P4.
- Detection threshold B + s√(2 ln(M/α)). **Finding:** the N5.3 "floor + 6 dB" rule has a worst-case per-line
  false-claim probability of 1.6 % (630 × α_line) and should be replaced.
- n = 2000 (coverage) and 1000 (A8) kept, with halved and doubled alternatives.
- Intervals z·s + B with bounds added linearly; reference accuracy and when the direct sum binds.
- Three owner decisions, listed at the end of that document.

### R5.3 Review of C21 and CQ-R4-2

`docs/M2_5_C21_CQR42_REVIEW.md`. C21 is half of an exact midpoint identity (the start moves to −½/fs too) and a
first-order endpoint statement; limits stated. CQ-R4-2: no counter-example to the alias bound (worst measured/bound
0.47 for clips, 0.018 for quantisers); the closed-form cross-check cannot detect a wrong quantiser rule
(mid-rise for mid-tread undetected in 16 of 16 cases), so a sample-level comparison is recommended.

### R5.4 Not done, failed or repeated (honest record)

- **R5-C21-a REFUTED by its own criterion** (7.9 × 10⁻⁹ against 10⁻⁹): recorded as failed; the cause is only
  hypothesised post hoc (argument rounding) and not tested.
- **R5-C21-b not run** (scope narrowed by the coordinator): the chirp correction in the review is a derivation only.
- **Task 4 (deterministic development tests under `tests/analytic/`) not delivered**; no test was added in round 5.
- No addendum to the pre-registration was written; O2–O4 are proposals for a reviewed revision.
- The work was interrupted by a usage limit after the exposure script was drafted and resumed on 2026-12-08. Each
  script was run once, on a clean tree, at the commit of the script; no development run preceded either.
- The exposure script took 69 s (most of it the Monte Carlo fit), above the "seconds" guideline.

### R5.5 Record

- **Commits:** `9e161d4` rules; `1888acf`, `51097b2` exposure script and result; `0df162e`, `9c0063e` recommendation
  numbers; then the documents and this section.
- **Seeds:** one new exploratory root, 4369278130279365780 (label in `round5_preregistration.md`), now spent.
- **Environment:** CPython 3.13, NumPy 2.5.3, SciPy 1.18.1, Linux x86_64, single thread.
- **Not changed:** contracts, `errors.py`, configurations, inventory, limitations register, `analysis/*`,
  `reference/*`, the pre-registration, every earlier result file.

