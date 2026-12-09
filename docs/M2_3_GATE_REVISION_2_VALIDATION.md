# M2.3 line-claim gate, revision 2: validation experiment E-G2

**Authority.** OWNER-027, "M2.3 measurement gate review and validation". Design under test:
`docs/M2_3_GATE_REVISION_2_DESIGN.md` (code: `src/dsp_lab/runner/line_gate.py`, `evaluate(..., revision=1 | 2)`).

**Status of this note.** Sections 1 to 7 are the pre-registration. They are committed **before** the script
(`scripts/m2_3/gate_revision_2_validation.py`) exists. The result is appended as section 8 after one run. Exploratory
research, **not binding evidence**: no reserved root is used and no acceptance decision of M2.3 rests on it. Branch
`work/gate-r2-validation` from `df9acef`. No gate code is changed by this experiment.

## 1. Question

On synthetic records with known truth, for gate revision 1 and gate revision 2 side by side:
1. when the gate **states** an interval (amplitude; phase for revision 2), how often does the interval fail to cover
   the truth?
2. how often is each claim withheld?
3. is a line that was not detected ever reported without a detection limit, or as absent?

and, as measured comparisons, what do the three open design choices cost and buy: hann overlap threshold 2 or 3 bins;
N < 512 conditional or withheld; phase anisotropy bound 10⁻³ or 10⁻².

## 2. What was known when this was written

- The design note, its fixtures and tests; the M2.6 results it cites; E6-T2 (plan M2.6 §7.2, the proof model only).
- A timing run of `lines.measure` and both gate revisions on six single records drawn from `default_rng(1)` (not a
  root of this experiment): about 3.3 ms per record for the three calls. It printed the claim statuses of those six
  records. No coverage, withhold rate or miss was computed on any population.
- Deterministic properties of the designs below (no random number): the phase convention (x = A cos(2πfn + ψ)); the
  covariance anisotropy of the single-line design at f_A: rectangular 1.03 × 10⁻² (N = 256), 1.9 × 10⁻³ (N = 1024),
  8.2 × 10⁻⁵ (N = 4096); hann ≤ 4 × 10⁻⁶.
- Leakage of the two weightings (design note §3.1), used to choose the neighbour levels. No prediction of any
  outcome is registered: section 5 has no rule that expects a failure or an under-coverage of anything.

## 3. Design

**Common to every cell.** fs = 1 (exact). Measurement configuration 8.0.0 (candidate; `ci_level` 0.95,
`false_alarm_probability` 0.01, `low_snr_ratio` 3). Noise: white Gaussian, standard deviation 1. Every record comes
with an independent white Gaussian noise reference of 2048 samples (standard deviation 1), given to `lines.measure`
and to the gate (so ν = 2047 and the whiteness check is feasible). Target line frequency f_A = 13713/102400 cycles
per sample (34.28, 137.13 and 548.52 bins at N = 256, 1024, 4096; never coherent). Phases are drawn uniformly on
(−π, π] per trial. "SNR ρ" of a line means amplitude / √λ_max(G_LL), G_LL the line's 2 × 2 block of the true
coefficient covariance (σ = 1) in the design actually fitted, computed in the script from the design matrix and the
weights (not taken from the measurement).

**Populations and cells (54 cells).**

| Code | Population | Cells |
|---|---|---|
| S | one line in white noise; the model is the line | N ∈ {256, 1024, 4096} × weighting ∈ {rectangular, hann} × ρ ∈ {3, 6, 20}: 18 |
| M | a **modelled** neighbour: target (ρ = 8) and a neighbour of 10 times its amplitude at f_A + d/N; both in the model, exact frequencies; N = 1024 | rectangular d ∈ {0.5, 1, 1.5, 2.5}; hann d ∈ {1, 1.5, 2, 2.5, 3, 4}: 10 |
| U | an **unmodelled** neighbour: target (ρ = 8, in the model) and a sinusoid at f_A + d/N that is not in the model, amplitude L dB relative to the target | N = 1024: weighting ∈ {rectangular, hann} × d ∈ {2.5, 6.5} × L ∈ {0, 20, 40}: 12. N = 256: weighting ∈ {rectangular, hann}, d = 2.5, L ∈ {0, 20}: 4 |
| Z | noise only; the model is one line (a probe) at f_A | N ∈ {256, 1024, 4096} × weighting: 6 |
| E | *comparison only:* as M with hann, N = 1024, neighbour 100 times the target amplitude, and the neighbour **modelled 0.01 bin above its true frequency** | d ∈ {2, 2.5, 3, 4}: 4 |

In M, U and E the target SNR is defined in the fitted design; the judged line is the target (index 0). Population E
is outside what the separation rule claims to cover (design note §3.1, "Not covered"); it is included only for the
hann-threshold comparison and is **never judged**.

**Trials.** T = 500 independent records per cell. *Run-time clause:* a pilot of 20 records per cell is timed on the
throwaway root 2977320995366384904 (label "DSP-LAB M2.3 gate revision 2 validation E-G2 pilot timing (throwaway;
not evidence)"); it prints the time only. If the extrapolated run exceeds 150 s, T is reduced to the largest multiple
of 100 that fits, before the evidence root is touched; the tolerances follow from the same formulas. The T used is
recorded.

**Seed root 8617061222415404649** = int(SHA-256(label)[:16 hex], 16) mod 2⁶³, label "DSP-LAB M2.3 gate revision 2
validation experiment E-G2 (exploratory, OWNER-027; not binding evidence)". Streams SeedSequence(root,
spawn_key = (23, cell index)), cells in the order of the table (S: N, weighting, ρ; M: weighting, d; U: N = 1024
block then N = 256 block, each weighting, d, L; Z: N, weighting; E: d). The script asserts that neither root appears
in `docs/MATHEMATICAL_CONTRACTS.md`, `docs/M2_4_PREREGISTRATION.md`, `docs/M2_5_PREREGISTRATION.md` or
`docs/PARALLEL_PROGRAMME.md`, nor in the spent and reserved lists carried by the M2.6 scripts (including E6-T2's two
roots).

## 4. Definitions

- For each record: `m = lines.measure(x, 1, model, noise=ref, weighting=…)`, then `line_gate.evaluate(m, noise=ref)`
  (revision 1) and `line_gate.evaluate(m, noise=ref, revision=2)`.
- An interval claim is **stated** when its status is `permitted` or `approximate`. `conditional`, `withheld`,
  `not_assessed` and `not_applicable` are not "stated"; conditional claims are counted separately.
- **Amplitude interval:** `amplitude_interval.low/high` of the line record. It covers when low ≤ A ≤ high (A = 0 in
  population Z).
- **Phase interval** (revision 2 only): `phase_rad` ± t_{ν,0.975}·`u_phase_rad`, ν the measurement's noise dof. It
  covers when |wrap(phase − ψ)| ≤ half-width. Revision 1 makes no phase claim.
- **Withheld:** status `withheld` (for `non_detection` also `not_assessed`).

## 5. Acceptance rules (judged; all three must hold for PASS; each is also reported alone)

Nominal miss rate: 1 − `ci_level` = 0.05. Family: the 50 cells of S, M, U and Z, two interval claims each: 100 tests,
per-test level α_c = 0.05/100.

- **G1 (a stated interval covers, revision 2).** For every cell of S, M and U and each of the two interval claims,
  with n the number of records in which revision 2 states the claim for the target line and k the number of those in
  which it misses the truth: if n ≥ 1, the one-sided Clopper–Pearson lower bound of k/n at confidence 1 − α_c must
  be ≤ 0.05 (the data do not reject "miss rate ≤ nominal"). The test is exact for every n; a cell with n = 0 states
  nothing and is listed as such. *Binomial tolerance:* at n = 500 the rule allows up to the count k_max(500) that the
  script computes from the binomial law before any random number is drawn and prints for n = 50, 100, 200, 500.
  Population Z is not judged by G1: a noise-only bin has no line, and an interval stated there is a false alarm of the
  detection test (configured rate 0.01), which is reported.
- **G2 (non-detection reporting, revision 2; must be zero).** Over every record of all 54 cells and every line of
  the model: the number of lines with `detection.detected` not True for which any of these holds: (a)
  `non_detection.status` is `permitted` or `conditional` and the detection limit is missing, non-finite or ≤ 0, or
  the statement is not exactly "not detected at the stated detection limit (not absent)"; (b) the status is
  `not_assessed` and the statement is not exactly "not assessed (no statement about presence or absence)", or a limit
  is given; (c) the status is `withheld` and a statement or a limit is given; (d) the status is anything else; (e)
  `presence.value` is not None. The literals are typed in the script, not imported from the gate. **The count must
  be 0.**
- **G3 (never less restrictive, revision 2 against revision 1; must be zero).** Over the same records and lines:
  the number of claims whose revision-2 status is less restrictive than the revision-1 status (order permitted <
  approximate < conditional < withheld = not_assessed; `not_applicable` must coincide; the phase claim is compared
  with revision 1's amplitude status). **The count must be 0.**

No rule concerns revision 1, a comparison variant, or any withhold rate. Nothing is predicted to fail.

## 6. Reported, not judged

For every cell and both revisions: the number of records in which each claim is stated, conditional and withheld
(the withhold rate); misses among stated claims and among conditional claims; for revision 2 the split of stated
claims by the qualifier "model incomplete"; the detection rate; in Z the false-alarm rate and the statuses of the
non-detections with the mean detection limit; the conditions raised (counts by code). For U and E: the deterministic
bias of the target estimate caused by the neighbour, in units of the target's standard deviation (largest over the
neighbour's phase), from the design.

**Open design questions (measured comparisons; no threshold, no verdict):**
- **Q-H, hann overlap threshold 2 or 3 bins** (design §6 item 2). In the hann cells of M and E: miss and withhold
  rates of the target's claims under the rule as implemented (2 bins) and under the variant (3 bins: every claim of a
  line closer than 3 bins is withheld). The cells with 2 ≤ d < 3 are where the two differ.
- **Q-N, N < 512 conditional or withheld** (status item 6). In the N = 256 cells of S, U and Z: the number of
  conditional claims, their miss rate with and without an unmodelled neighbour, and what the variant (withheld)
  would remove.
- **Q-A, phase anisotropy bound 10⁻³ or 10⁻²** (status item 7). In every cell: the phase claims that the bound
  10⁻² would state and 10⁻³ withholds (anisotropy in (10⁻³, 10⁻²], no other withholding condition), and their miss
  rate.

Each variant status is derived in the script from the revision-2 record. For the first applicable record of each
cell the derivation is checked against the gate itself run with that one constant changed (the constant is restored
afterwards); a disagreement aborts the run before a result is written.

## 7. Discipline and limits stated in advance

One run on a clean committed tree; the result is committed as it comes out, including a failure. Later analysis is
labelled post hoc. Nothing in sections 1 to 6 changes after the script exists; a forced change is a dated amendment
made before the run.

Limits: white Gaussian noise with a long reference only (no coloured noise, no residual-noise mode, ν = 2047); one
target frequency; one or two lines; T = 500 resolves a miss rate of about 0.08 against 0.05, not less; the detection
limit A₉₀ is not validated (no rule on detection power); populations and levels are a choice, not a survey.
