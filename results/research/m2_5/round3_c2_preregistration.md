# M2.5 round 3: pre-registration of the C2 cause experiment

Status: **pre-registered, not yet run.** This file is committed on its own, before the script
`scripts/research/m2_5/round3_c2.py` exists and before any round-3 computation of the sweep. The script records the
hash of the commit that adds this file and refuses to run if this file differs from that commit.

Authority: independent engineering checkpoint 17, §5 (M2.5: "Resolve the failed C2 research criterion without
retrospective threshold relaxation"),
`docs/governance/reviews/2026-12-02_17_CONDITIONAL_AUTHORISATION_CONTINUED_PARALLEL_DEVELOPMENT.txt`.

## 0. What is fixed and what is not

- Round-2 criterion **C2 stays FAILED.** Its threshold (1e-6), its value (1.2520991970414404e-06, cosine-type order 4)
  and its label are not changed or re-evaluated. `scripts/research/m2_5/round2_sweep_k2.py` and
  `results/research/m2_5/round2_sweep_k2.json` stay byte-identical (SHA-256 `d7b4e842…a8a682d` and
  `334c3010…5409430`, verified before and after this round).
- The question here is new: **what causes that cell?** The thresholds below are new, apply to the round-3 hypotheses
  only, and are fixed now.
- **Provenance of the hypotheses.** They were formed after round 2, from the round-2 recorded data (the E1 leakage
  matrices, the DC-rectangle responses and the post-hoc E5 band-edge check, all in `round2_sweep_k2.json`) and from
  the derivation in §2. No round-3 configuration was computed before this commit. Because E5 informed the
  hypotheses, no E5 number is used as confirmation; E5's configurations are not repeated as decision quantities.
- **Implementation errors.** If a run fails through an implementation error (an exception, or the reproduction gate R0
  in §5), the error is recorded in `run_history`, the code is corrected, and the run is repeated. No threshold,
  configuration, grid point, model formula or decision rule in this file is changed after the first run.

## 1. The failing cell

Round-2 E1, procedure `round2_sweep_k2.Deconvolver` with its defaults: fs = 48 kHz, f₁ = 40 Hz, f₂ = 4 kHz,
L = 17/f₁ = 0.425 s (f₁L = 17, synchronised), stimulus x(t) = sin φ(t), φ(t) = 2πf₁L(e^{t/L} − 1), n = 0…ns − 1 with
ns = 93945 (T_e = ns/fs = 1.9571875 s; f_T = f₁e^{T_e/L} = 3999.907 Hz); analysis band 160–3200 Hz with a
raised-cosine taper of 15 % of the band at each end; nfft = 524288; regularisation β = 1e-12·max|X|².

Cell: the isolated unit component y(t) = cos(4φ(t)), n = 0…ns − 1, deconvolved; the analytic band-limited response
h(τ) = (2/nfft)Σ_band H(f)e^{j2πfτ}/p₀, p₀ = 2Σw/nfft, evaluated at exactly τ₄ = −L ln 4 (no peak search); error
e = h(τ₄) − u with u = j·e^{−jθ₄}, θ₄ = 2πf₁L·3. |e| = 1.25e-6 (sine-type sin(4φ): 6.61e-7).

## 2. Derivation (stationary phase; no computation)

Write the stimulus spectrum as X = X_s + T_on,X + E_X, with X_s the stationary-phase part (|X_s| = ½√(L/f), group
delay t_X(f) = L ln(f/f₁)), T_on,X the onset term (x(0) = 0, a kink at f₁) and E_X the end term
E_X(f) = e^{−j2πfT_e}/(j4π)·[e^{jφ_T}/(f_T − f) + e^{−jφ_T}/(f_T + f)], φ_T = φ(T_e) (round 2, H-END).
An isolated unit component that starts at time t_s with instantaneous frequency f_on and onset phase 0 carries an
onset term (leading-order integration by parts):
- cosine type: T_on(f) = e^{−j2πf t_s}/(j4π)·[1/(f − f_on) + 1/(f + f_on)] (a unit **step**, ≈ 1/(j2πf) for f ≫ f_on);
- sine type: T_on(f) = −e^{−j2πf t_s}/(4π)·2f_on/(f² − f_on²) (a **kink**; |sine|/|cosine| = f_on/f).

Expanding H ∝ Y/X to second order gives two onset-related echoes at the order-k analysis point τ_k = −L ln k:

**H1, first order: onset echo at the band edge.** T_on/X_s has group delay t_s − t_X(f), so at τ₄ its stationary
frequency is f* = f_on. In the failing configuration the order-4 component starts at t_s = 0 with f_on = 4f₁ = 160 Hz,
**exactly the lower band edge**: the truncated stationary point of the component itself sits where the taper starts
(w = 0, w ~ (f − 160)²). The echo is suppressed but not removed. It affects sine and cosine types alike (the dominant
1/(f − f_on) part is common to both).

**H2, second order: onset step × stimulus end truncation (ON×END).** The cross term −T_on·E_X/X_s² has group delay
t_s + T_e − 2t_X(f), so at τ_k it is stationary at

  f** = f₁·exp((T_e + t_s − τ_k)/(2L)),  i.e. f** = √(k f₁ f_T) = 400√k Hz for t_s = 0

(800 Hz for k = 4: **inside the flat band**, so moving the lower band edge does not remove it). Its level (stationary
phase, Φ″ = 4πL/f):

  pred₂ = w(f**)·|T_on(f**)|·|E_X(f**)|/|X_s(f**)|²·√(f**/(2L))/∫w df.

The cosine type carries it fully (unit step). The sine type carries it reduced by f_on/f** ≈ 0.2. A polynomial's
output has no onset step (y(0) = g(x(0)) = g(0), and the even-order cosine steps cancel against the DC shift), so H2
is a property of the isolated test component, not of a device's output. Hand estimate before any run (order of
magnitude only, not a decision quantity): pred₂ ≈ 1.5e-7 to 7e-7 at τ₄, depending on φ_T.

Other terms considered and expected small at τ₄: the first-order end echo of the component itself (stationary at f_T,
outside the band); the stimulus onset echo (stationary at f₁ = 40 Hz); the type-independent cross term T_on,X·E_X
(stationary at √(f₁f_T) = 400 Hz, hand estimate ≤ 5.5e-8); regularisation bias (≤ 1e-10 at β = 1e-12).

## 3. Hypotheses

- **H1 (onset at the band edge).** A material part of the cell is the first-order echo of the component's onset
  truncation, stationary at τ₄ at f_on = 160 Hz, the lower band edge.
- **H2 (ON×END).** A material part of the cell is the second-order echo of the cosine-type component's onset step
  through the stimulus end-truncation term, stationary at f** = 800 Hz, at the level pred₂.
- **H3 (discretisation; alternative).** The cell is a discrete-time effect (onset or end sample convention, or a
  sampling-rate-dependent effect), not a continuous-time one.
- **H4 (numerics; alternative).** The cell is set by FFT length or regularisation.

## 4. Interventions, controls and grid

All configurations are the round-2 defaults (§1) except for the stated change. The quantity is always |e| at exactly
τ₄ for the stated component type, with u unchanged (every intervention leaves the in-band content of the component and
of the stimulus unchanged).

| ID | Change | Purpose |
|---|---|---|
| G0 | none (round-2 configuration), cosine and sine type | baseline; reproduction gate R0 |
| G0p | G0 with the arrays front-padded by P = 16384 zeros (nfft unchanged) | control: padding alone |
| G1 | **onset extension**: the component starts at n_s = −round(L ln(4/3)·fs) (f_on = 120 Hz, onset phase 4φ = −2π·17, value ≈ 1); arrays front-padded by P = 16384; stimulus unchanged (zero before n = 0) | removes H1 only (f* = 120 Hz < band edge); H2 moves to f** = 692.8 Hz |
| G1b | as G1 with n_s = −round(L ln 2·fs) (f_on = 80 Hz, onset phase −2π·34) | H1 dose check |
| G2 | **stimulus end fade**: raised-cosine fade of the stimulus only, from instantaneous frequency 3.4 kHz to T (round-2 E3 formula, t_a = L ln(3400/f₁), env = ½ + ½cos(πz)); component unchanged | removes E_X, so removes H2 |
| G3 | G1 + G2 | both removed (residual) |
| G4 | G1 + **step cancellation**: y ← y − v·e^{−(t − t_s)/τ_d} for t ≥ t_s, v = y[n_s], τ_d = 10 ms | removes the step of H2 by a second route |
| G4b | G0 + step cancellation (t_s = 0) | descriptive only |
| G5 | G0 with the component's first sample halved (C14 half-jump onset), cosine type | H3 (i) |
| G6a | trapezoid convention at 48 kHz: first sample of the component and last sample of stimulus and component halved; ns = 93945 | H3 (ii), reference of the pair |
| G6b | the same at fs = 96 kHz: ns = 187889 (identical continuous end time (ns − 1)/fs), nfft = 1048576 (identical frequency spacing), all other parameters in Hz and s unchanged | H3 (ii) |
| G7 | nfft × 2 | H4 |
| G8, G9 | β × 1e-3, β × 1e3 | H4 |

Models: pred₂ (§2) for G0 (t_s = 0, f_on = 160 Hz) and G1 (t_s = n_s/fs, f_on = 4f₁e^{t_s/L}, v = y[n_s]), cosine
type, with T_e = ns/fs, φ_T = φ(T_e), f_T = f₁e^{T_e/L} (the round-2 `end_term_leak` convention), w by linear
interpolation on the analysis grid, ∫w = Σw·fs/nfft.

**Descriptive outputs (not decision quantities):** the full E1-type matrices (orders 1–4, sine and cosine types, DC
rectangle) for G0 and G2; the vector attribution e(G0) = [e(G0) − e(G1)] + [e(G1) − e(G3)] + e(G3); the sine-type
values under every configuration; G4b.

**Seeds.** The experiment is deterministic. No random numbers are drawn and no seed root is used, so no root is spent.

## 5. Decision rules (thresholds fixed now)

Notation: r(A → B) = |e(A)|/|e(B)| (reduction factor from A to B); "changes by a factor < c" means
1/c < |e(B)|/|e(A)| < c.

- **R0 (reproduction gate).** |e(G0)| equals the round-2 values 1.2520991970414404e-06 (cosine) and
  6.610064904287698e-07 (sine) within 1e-12 absolute, and |e(G0p)| equals |e(G0)| within 1e-12 for both types. If R0
  fails, no hypothesis is evaluated in that run (implementation error, §0).
- **H1** — established iff the **sine-type** error falls by r ≥ 3 from G0 to G1 **and** from G0 to G1b. Refuted iff
  it changes by a factor < 1.25 under both. Open otherwise.
- **H2** — established iff all of:
  - (a) cosine type, r(G1 → G3) ≥ 3 (the stimulus end fade removes most of what remains after the extension);
  - (b) cosine type, r(G1 → G4) ≥ 3 (cancelling the step does the same by a different route);
  - (c) the vector change under the fade agrees with the model: |e(G0) − e(G2)|/pred₂(G0) and
    |e(G1) − e(G3)|/pred₂(G1) both lie in [1/1.5, 1.5].

  Refuted iff (a) and (b) both show a factor < 1.25. Open otherwise.
- **H3** — refuted iff |e(G5)|/|e(G0)| and |e(G6b)|/|e(G6a)| (cosine type) both lie within (1/1.15, 1.15).
  Established iff either ratio is ≥ 2 or ≤ 1/2. Open otherwise.
- **H4** — refuted iff each of G7, G8 and G9 changes the cosine-type |e| by a factor < 1.10 relative to G0.
  Established iff any changes it by a factor ≥ 2. Open otherwise.
- **Cause of the cell** — **ESTABLISHED** iff H1 and H2 are established, H3 and H4 are refuted, and both residuals with
  the two mechanisms removed are below a quarter of the round-2 threshold: |e(G3)| ≤ 2.5e-7 and |e(G4)| ≤ 2.5e-7
  (cosine type). Otherwise **NOT ESTABLISHED**, with the status of each hypothesis reported as found. A partial result
  (for example H2 established, H1 open) is reported as such and is not upgraded.

| Outcome | Meaning |
|---|---|
| H1 established, H2 established, residuals small, H3/H4 refuted | the cell is the sum of the band-edge onset echo and the ON×END echo of an isolated test component; both mechanisms are absent from a polynomial's output; round-2 C2 stays failed, with its cause identified |
| H1 refuted | the band edge is not the cause; the lower-band-edge rule derived from it is withdrawn |
| H2 refuted | the step × end cross term is not the cause; the second-order model is withdrawn |
| H3 or H4 established | the cell is a discretisation or numerical artefact; H1/H2 conclusions are not drawn |
| any hypothesis open | reported as open; no cause is claimed for that part |

## 6. Execution

- Command: `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_5/round3_c2.py`.
- Output: `results/research/m2_5/round3_c2.json` with the environment record, the pre-registration commit hash and the
  SHA-256 of this file, every configuration's complex error for both types, the models, each rule's inputs and
  outcome, and `run_history`.
- The script imports neither `dsp_lab.analysis` nor the round-2 script's `main`; it re-implements the round-2
  deconvolution with the same operation order (checked by R0).
