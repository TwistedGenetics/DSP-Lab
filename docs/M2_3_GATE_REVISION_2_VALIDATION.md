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

## 8. Result (single run; `results/research/m2_3/gate_revision_2_validation.json` and `…_run1.log`, produced at `58ccabb`, tree clean, 44.8 s)

**Verdicts, as registered: G1 FAIL, G2 PASS, G3 PASS. Overall: FAIL (G1, one cell).** Nothing was re-run and no rule
was changed. T = 500 was kept (pilot of 20 records per cell on the throwaway root: extrapolated 46.5 s). All 54
variant derivations agreed with the gate run with the constant changed. No measurement was refused.

- **G1.** 38 (cell, claim) pairs had at least one stated claim and were judged; 37 are within the binomial
  tolerance. **One is outside: cell U28** (rectangular weights, N = 1024, an unmodelled neighbour of the target's
  own amplitude 2.5 bins away; deterministic bias up to 1.02 standard deviations): revision 2 stated the amplitude
  interval in 465 records and it missed the truth in **46 (0.099)**; the tolerance at n = 465 is 40 misses
  (Clopper–Pearson lower bound 0.059 > 0.05). Revision 1 on the same records: 52 of 500 (0.104). The residual check
  flagged 35 of the 500 records.
- **G2.** 0 violations in 4380 non-detected line records. Every "not detected" carried a positive finite limit;
  nothing was reported as absent. No `not_assessed` case arose in these populations (the limit was always
  computable), so branch (b) of the rule was not exercised here; it is exercised by the deterministic tests.
- **G3.** 0 claims less restrictive than revision 1.

**Every cell.** k/n = misses / claims. "stated" = status permitted or approximate. Bias = deterministic worst-phase
bias of the target from the neighbour, in standard deviations. Withheld counts are of 500 records. Revision 1 makes
no phase claim. "cond." = revision-2 claims with status conditional (N < 512).

| Cell | N | w | parameters | bias | r1 amp. stated | **r2 amp. stated** | **r2 phase stated** | r2 amp. cond. | r2 phase cond. | amp. withheld r1 / r2 | phase withheld r2 | detected |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S00 | 256 | rect | ρ = 3 |  | 13/282 | – | – | 13/282 | – | 218 / 218 | 500 | 272 |
| S01 | 256 | rect | ρ = 6 |  | 20/498 | – | – | 20/498 | – | 2 / 2 | 500 | 500 |
| S02 | 256 | rect | ρ = 20 |  | 16/499 | – | – | 16/499 | – | 1 / 1 | 500 | 500 |
| S03 | 256 | hann | ρ = 3 |  | 16/295 | – | – | 16/295 | 1/6 | 205 / 205 | 494 | 285 |
| S04 | 256 | hann | ρ = 6 |  | 31/499 | – | – | 31/499 | 18/347 | 1 / 1 | 153 | 500 |
| S05 | 256 | hann | ρ = 20 |  | 21/500 | – | – | 21/500 | 29/500 | 0 / 0 | 0 | 500 |
| S06 | 1024 | rect | ρ = 3 |  | 16/279 | 16/279 | – | – | – | 221 / 221 | 500 | 275 |
| S07 | 1024 | rect | ρ = 6 |  | 34/499 | 34/499 | – | – | – | 1 / 1 | 500 | 499 |
| S08 | 1024 | rect | ρ = 20 |  | 19/500 | 19/500 | – | – | – | 0 / 0 | 500 | 500 |
| S09 | 1024 | hann | ρ = 3 |  | 14/279 | 14/279 | 1/2 | – | – | 221 / 221 | 498 | 267 |
| S10 | 1024 | hann | ρ = 6 |  | 26/500 | 26/500 | 25/354 | – | – | 0 / 0 | 146 | 500 |
| S11 | 1024 | hann | ρ = 20 |  | 28/499 | 28/499 | 23/499 | – | – | 1 / 1 | 1 | 500 |
| S12 | 4096 | rect | ρ = 3 |  | 16/283 | 16/283 | 1/2 | – | – | 217 / 217 | 498 | 277 |
| S13 | 4096 | rect | ρ = 6 |  | 23/498 | 23/498 | 20/352 | – | – | 2 / 2 | 148 | 498 |
| S14 | 4096 | rect | ρ = 20 |  | 24/500 | 24/500 | 19/500 | – | – | 0 / 0 | 0 | 500 |
| S15 | 4096 | hann | ρ = 3 |  | 17/296 | 17/296 | 0/6 | – | – | 204 / 204 | 494 | 289 |
| S16 | 4096 | hann | ρ = 6 |  | 22/499 | 22/499 | 21/361 | – | – | 1 / 1 | 139 | 500 |
| S17 | 4096 | hann | ρ = 20 |  | 26/500 | 26/500 | 27/500 | – | – | 0 / 0 | 0 | 500 |
| M18 | 1024 | rect | d = 1/2 |  | 20/500 | – | – | – | – | 0 / 500 | 500 | 500 |
| M19 | 1024 | rect | d = 1 |  | 32/500 | 32/500 | – | – | – | 0 / 0 | 500 | 500 |
| M20 | 1024 | rect | d = 3/2 |  | 18/500 | 18/500 | – | – | – | 0 / 0 | 500 | 500 |
| M21 | 1024 | rect | d = 5/2 |  | 23/499 | 23/499 | – | – | – | 1 / 1 | 500 | 500 |
| M22 | 1024 | hann | d = 1 |  | 19/500 | – | – | – | – | 0 / 500 | 500 | 500 |
| M23 | 1024 | hann | d = 3/2 |  | 19/500 | – | – | – | – | 0 / 500 | 500 | 500 |
| M24 | 1024 | hann | d = 2 |  | 28/500 | 28/500 | 28/500 | – | – | 0 / 0 | 0 | 500 |
| M25 | 1024 | hann | d = 5/2 |  | 32/500 | 32/500 | 17/497 | – | – | 0 / 0 | 3 | 500 |
| M26 | 1024 | hann | d = 3 |  | 21/500 | 21/500 | 33/499 | – | – | 0 / 0 | 1 | 500 |
| M27 | 1024 | hann | d = 4 |  | 27/499 | 27/499 | 34/496 | – | – | 1 / 1 | 4 | 500 |
| U28 | 1024 | rect | d = 5/2, 0 dB | 1.02 | 52/500 | 46/465 | – | – | – | 0 / 35 | 500 | 500 |
| U29 | 1024 | rect | d = 5/2, 20 dB | 10.25 | 381/466 | – | – | – | – | 34 / 500 | 500 | 464 |
| U30 | 1024 | rect | d = 5/2, 40 dB | 102.47 | 498/498 | – | – | – | – | 2 / 500 | 500 | 500 |
| U31 | 1024 | rect | d = 13/2, 0 dB | 0.40 | 32/500 | 29/445 | – | – | – | 0 / 55 | 500 | 500 |
| U32 | 1024 | rect | d = 13/2, 20 dB | 3.98 | 333/496 | – | – | – | – | 4 / 500 | 500 | 495 |
| U33 | 1024 | rect | d = 13/2, 40 dB | 39.85 | 497/497 | – | – | – | – | 3 / 500 | 500 | 500 |
| U34 | 1024 | hann | d = 5/2, 0 dB | 0.19 | 25/500 | 16/315 | 18/313 | – | – | 0 / 185 | 187 | 500 |
| U35 | 1024 | hann | d = 5/2, 20 dB | 1.94 | 146/499 | – | – | – | – | 1 / 500 | 500 | 500 |
| U36 | 1024 | hann | d = 5/2, 40 dB | 19.40 | 497/500 | – | – | – | – | 0 / 500 | 500 | 500 |
| U37 | 1024 | hann | d = 13/2, 0 dB | 0.01 | 17/498 | 11/324 | 17/321 | – | – | 2 / 176 | 179 | 500 |
| U38 | 1024 | hann | d = 13/2, 20 dB | 0.09 | 25/500 | – | – | – | – | 0 / 500 | 500 | 500 |
| U39 | 1024 | hann | d = 13/2, 40 dB | 0.95 | 62/500 | – | – | – | – | 0 / 500 | 500 | 500 |
| U40 | 256 | rect | d = 5/2, 0 dB | 1.03 | 52/499 | – | – | 52/499 | – | 1 / 1 | 500 | 500 |
| U41 | 256 | rect | d = 5/2, 20 dB | 10.32 | 376/470 | – | – | 376/470 | – | 30 / 30 | 500 | 470 |
| U42 | 256 | hann | d = 5/2, 0 dB | 0.19 | 17/500 | – | – | 17/500 | 35/498 | 0 / 0 | 2 | 500 |
| U43 | 256 | hann | d = 5/2, 20 dB | 1.94 | 138/499 | – | – | 138/499 | 135/471 | 1 / 1 | 29 | 499 |
| Z44 | 256 | rect | ρ = 0 |  | 6/6 | – | – | 6/6 | – | 494 / 494 | 500 | 5 |
| Z45 | 256 | hann | ρ = 0 |  | 5/5 | – | – | 5/5 | – | 495 / 495 | 500 | 4 |
| Z46 | 1024 | rect | ρ = 0 |  | 1/1 | 1/1 | – | – | – | 499 / 499 | 500 | 1 |
| Z47 | 1024 | hann | ρ = 0 |  | 7/7 | 7/7 | – | – | – | 493 / 493 | 500 | 7 |
| Z48 | 4096 | rect | ρ = 0 |  | 6/6 | 6/6 | – | – | – | 494 / 494 | 500 | 6 |
| Z49 | 4096 | hann | ρ = 0 |  | 9/9 | 9/9 | – | – | – | 491 / 491 | 500 | 7 |
| E50 | 1024 | hann | d = 2 | 1.31 | 86/500 | – | – | – | – | 0 / 500 | 500 | 500 |
| E51 | 1024 | hann | d = 5/2 | 0.27 | 31/500 | – | – | – | – | 0 / 500 | 500 | 500 |
| E52 | 1024 | hann | d = 3 | 0.33 | 23/500 | – | – | – | – | 0 / 500 | 500 | 500 |
| E53 | 1024 | hann | d = 4 | 0.13 | 28/500 | – | – | – | – | 0 / 500 | 500 | 500 |

**Pooled figures (descriptive; pooling was not registered).**

| Population | Revision 1 amplitude | Revision 2 amplitude | Revision 2 phase |
|---|---|---|---|
| S (clean line), stated | 382/7705 (0.050) | 265/5132 (0.052) | 137/2576 (0.053) |
| M (modelled neighbour), stated | 239/4998 (0.048) | 181/3498 (0.052) | 112/1992 (0.056) |
| U, N = 1024 (unmodelled neighbour), stated | **2565/5954 (0.431)** | 102/1549 (0.066) | 35/634 (0.055) |
| U, N = 256, revision 2 conditional (revision 1: stated, same records) | 583/1968 (0.296) | 583/1968 (0.296), conditional | 170/969 (0.175), conditional |

**Reported, not judged.**
- *Withhold rates.* In clean white noise with N ≥ 1024 revision 2 withheld no amplitude claim that revision 1
  stated (the residual check flagged 2 of 8000 clean records, and both were already withheld). Its cost there is the
  phase claim: withheld in all rectangular N = 1024 cells (anisotropy 1.9 × 10⁻³) and below the phase threshold
  (146 of 500 at ρ = 6). With a modelled neighbour it withholds everything inside the main lobe (M18, M22, M23:
  1500 claims that revision 1 stated with 58 misses, 0.039).
- *Unmodelled neighbour, N = 1024.* At 20 and 40 dB revision 2 withheld all 4000 records of the eight cells;
  revision 1 stated 3956 of them and missed in 2439 (0.29 to 1.00 in six cells; 0.050 in U38 and 0.124 in U39,
  where the hann bias is only 0.09 and 0.95 standard deviations). At 0 dB the residual check flagged 35 and 55 of 500
  (rectangular) and 185 and 175 (hann).
- *Qualifier "model incomplete".* In U28 only 4 of the 465 stated intervals carried it (0 missed); the 46 misses
  are all among intervals without any qualifier.
- *Noise-only bins (Z).* 30 detections in 3000 records (0.010; configured 0.01). Every non-detection was reported
  with a limit (mean 4.18 standard deviations of the estimate) or withheld; at N = 256 the status is `conditional`
  (989 records), at N ≥ 1024 `permitted`. An amplitude interval was stated on 23 noise-only records at N ≥ 1024
  (and conditionally on 11 at N = 256); all exclude zero. These are the false alarms plus the records between the
  interval threshold |ĉ|/u = 3 and the detection threshold (about 3.03).
- *Phase near its threshold (ρ = 6, selection at ρ̂ ≥ 5.5).* 66/1067 (0.062) over S10, S13 and S16.

**Open design questions (measured comparisons; no verdict).**

| Question | As implemented | Variant | What the data show |
|---|---|---|---|
| Q-H hann threshold | 2 bins: M24 (d = 2) amplitude 28/500, phase 28/500; M25 (d = 2.5) 32/500, 17/497 | 3 bins: the same 1997 claims withheld, 0 stated | No excess miss between 2 and 3 bins with an exactly modelled neighbour (pooled 105/1997 = 0.053). In E (40 dB neighbour modelled 0.01 bin off) the residual check withheld all 2000 records at d = 2, 2.5, 3 and 4, so the two thresholds gave the same output; revision 1 stated them and missed 86/500 (0.172) at d = 2, 31/500 at 2.5, 23/500 at 3, 28/500 at 4 |
| Q-N N < 512 | conditional: clean (S) amplitude 117/2573 (0.045), phase 48/853 (0.056); with an unmodelled neighbour (U40–U43) amplitude 52/499, 376/470, 17/500, 138/499 and phase 35/498, 135/471 | withheld: none of these 4541 amplitude and 1822 phase claims stated | The condition is doing real work: where it is false the conditional claims miss up to 0.80 and nothing in the record shows it. Where it is true they are nominal |
| Q-A anisotropy bound | 10⁻³: the phase claim withheld in every rectangular N = 1024 cell | 10⁻²: 3257 further phase claims, 203 missed (0.062). Clean and modelled cells only (S, M): 117/2357 (0.050); per cell S07 **33/362 (0.091)**, S08 19/500, M19 20/500, M20 23/497, M21 22/496; with an unmodelled neighbour U28 60/457 (0.131), U31 26/443 | Nominal on the pool, but one clean cell (ρ = 6, anisotropy 1.9 × 10⁻³) is at 0.091, exactly at the G1 tolerance (33 misses at n = 362) had it been judged. Anisotropy between 2 × 10⁻³ and 10⁻² was not sampled |

**What the result means.** Points 1 to 3 follow from the registered rules. The rest is post hoc and labelled so.
1. **Revision 2 failed its registered interval-validity rule in one population:** with rectangular weights a weak
   unmodelled neighbour (equal to the target, 2.5 bins away, bias about one standard deviation) is flagged in 7 % of
   records and the stated amplitude interval misses twice as often as nominal. Revision 2 is not better than
   revision 1 there (0.099 against 0.104).
2. In every other judged cell the stated revision-2 intervals are within the tolerance, including the phase
   interval (stated only at ρ̂ ≥ 5.5 and anisotropy ≤ 10⁻³).
3. The reporting rules held without exception: no non-detection without a limit, none as absent, nothing less
   restrictive than revision 1.
4. *Post hoc.* The main measured benefit of revision 2 is against strong unmodelled or mis-modelled neighbours at
   N ≥ 512: revision 1 stated 2565 wrong intervals of 5954 in U (N = 1024) and 86 of 500 in E at d = 2; revision 2
   stated none of the wrong ones at 20 and 40 dB.
5. *Post hoc.* The gap is the neighbour that is too weak for the residual check and strong enough to bias:
   bias 1.02 standard deviations (rectangular, U28) is outside the tolerance; 0.40 (U31, 0.065) and 0.19 (hann, U34,
   0.051) are inside. With hann the same neighbour biases five times less, because the side lobe is −31.5 dB
   instead of −13.3 dB. The design note says the power of the residual check is not calibrated (§3.2); this is the
   measurement of that statement.
6. *Post hoc.* At N < 512 revision 2 gives no protection against an unmodelled neighbour (the check cannot run);
   its claims are conditional and the condition is not verifiable from the record.

**Limits.** As registered (§7). In addition: `not_assessed` did not occur; the residual-noise mode (no reference)
was not exercised, so `DOF_APPROXIMATE`, `NOISE_MODEL_UNVERIFIED` and `MODEL_CHECK_UNSUPPORTED` were never raised
here; one neighbour level per decade.

**Seed roots.** **8617061222415404649** spent by E-G2 (streams (23, cell), cells 0 … 53). **2977320995366384904**
spent as a throwaway: timing only, 20 records per cell, run once; it printed the time and nothing else (its run
also exercised the variant cross-checks, which are assertions without output). No reserved root used.

**Commands.** `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python
scripts/m2_3/gate_revision_2_validation.py --pilot`, then the same without the flag.
**Commits.** `d5b9069` pre-registration; `58ccabb` script; `80442c0` result; then the commit adding this section.
