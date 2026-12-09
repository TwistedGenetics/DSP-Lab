# M2.3 line-claim gate: scope experiment E-G4 (exploratory)

**Authority.** OWNER-029 ("Review the scope of Hann resolution-cell claims. Clearly distinguish resolved components
from unresolved spectral content."). Companion of `docs/M2_3_GATE_SCOPE_REVIEW.md`.

**Status of this note.** Sections 1 to 7 are the pre-registration, committed **before** the script
(`scripts/m2_3/gate_scope_experiment.py`) exists. The result is appended as section 8 after one run. Exploratory
research, **not binding evidence**: no reserved root, no acceptance decision, no switch-over rests on it. E-G2 and
E-G3 are not re-run; their verdicts stand. No gate code is changed. Revision 1 stays the default.

**Frozen specification under test.** Gate revision 2.1 as committed at `d7b8737`
(`src/dsp_lab/runner/line_gate.py`, SHA-256 after CRLF→LF
`0a821b2941bbaff619597589a409958afef8b2540209349ea0f21f309ad3f131`) and the descriptive labels of
`src/dsp_lab/runner/line_scope.py` at `d26ebde` (SHA-256 after CRLF→LF
`aa2df1674f4babb53ca5108c31778a0b9224d190f9bc0c621811dd2d7449feac`). The script asserts both hashes.

## 1. Why another experiment (what committed E-G3 cannot show)

1. **The cell edge.** E-G3 sampled an unmodelled hann neighbour at 1 and 1.5 bins (population X) and at 2.5 bins and
   beyond (U, H). Nothing between 1.5 and 2.5 bins: not 1.75 (inside, kernel 0.062), not 2 (the edge, kernel 0), not
   2.36 (the largest side lobe, kernel 0.0267, the worst case of the beyond-cell bound).
2. **The same records with the neighbour modelled and unmodelled.** E-G3 population M (modelled) used a 20 dB
   neighbour and other draws than U, H, X. The distinction "resolved component (modelled)" against "unresolved
   content (unmodelled)" was never measured on one record.
3. **Above 0 dB at the first side lobe.** E-G3 H62 and H63 (2.5 bins, 6 and 12 dB) were flagged in every record;
   0 dB was stated (U34). 3 dB is unsampled.
4. **The labels.** `resolved`, `cell` did not exist.

## 2. Question

For a hann claim that revision 2.1 states without condition, how often does the interval miss the target's own
amplitude and phase, by scope label, when a second component sits at 1, 1.5, 1.75, 2, 2.36, 3 or 4 bins, (A) left
out of the model and (B) included in it?

## 3. Design

Common (as E-G3 section 3): fs = 1; configuration 8.0.0 (candidate); hann; N = 1024; white Gaussian noise of standard
deviation 1; an independent white reference of 2048 samples given to `lines.measure` and to the gate; target at
f_A = 13713/102400 with ρ = 8 (amplitude 8 sd, sd = √λ_max of the single-line covariance block); a second sinusoid
at f_A + d/N, L dB relative to the target; both phases uniform on (−π, π] per record.

**Cells (14), in this order:** d ∈ (1, 3/2, 7/4, 2, 59/25, 3, 4) × L ∈ (0, 3) dB; index = 2·(position of d) +
(position of L).

**Per record, two fits of the same samples:** model A = [f_A] (second component unmodelled); model B =
[f_A, f_A + d/N] (modelled). For each: `lines.measure(x, 1, model, noise=ref, weighting="hann")`,
`line_gate.evaluate(m, noise=ref, revision=3)`, `line_scope.classify(m, record)`. Only the target line is scored.

**Trials.** T = 400 records per cell. *Sizing:* E-G3 took 100 s for 22 200 records with one fit and three gate
evaluations (4.5 ms per record) on the shared machine; here 5600 records with two fits, two evaluations and two
classifications, estimated 40 to 80 s. *Run-time clause:* a pilot of 10 records per cell is timed on the throwaway
root **6035531749766371957** (label "DSP-LAB M2.3 gate scope experiment E-G4 pilot timing (throwaway; not
evidence)"); it prints the time only. If the extrapolated run exceeds 300 s, T is reduced to the largest multiple of
100 that fits (at least 100), before the evidence root is touched. The T used is recorded.

**Seed root 5476898373276628824** = int(SHA-256(label)[:16 hex], 16) mod 2⁶³, label "DSP-LAB M2.3 gate scope
experiment E-G4 (exploratory, OWNER-029; not binding evidence)". Streams SeedSequence(root, spawn_key = (25, cell
index)). The script asserts that neither root appears as an integer in `docs/MATHEMATICAL_CONTRACTS.md`,
`docs/M2_4_PREREGISTRATION.md`, `docs/M2_5_PREREGISTRATION.md`, `docs/PARALLEL_PROGRAMME.md`, the two binding
harnesses, the E-G2 and E-G3 scripts, or any file under `results/m2.4/`. Checked by hand before this commit against
every tracked file of the repository (2553 files; decimal and hexadecimal): neither root occurs.

## 4. Definitions

- **Stated without condition:** status `permitted` or `approximate` (as E-G3).
- **Miss (amplitude):** the target's true amplitude is outside `amplitude_interval` of the line record. **Miss
  (phase):** |wrap(phase_rad − ψ)| > t_{0.975, ν}·u_phase_rad (as E-G3). The truth is the target's own amplitude and
  phase, not the cell quantity: this is the reading "the claim is about the line".
- **Label:** `line_scope.classify(...)["lines"][0]["claims"][claim]["label"]`.

## 5. Rules (judged; each reported alone; all three must hold for PASS)

Nominal miss rate 0.05. Family: 8 cells with d ≥ 2 × 2 fits × 2 interval claims = 32 tests; per-test level
α_c = 0.05/32. The tolerance k_max(n) is the largest k whose one-sided Clopper–Pearson lower bound at 1 − α_c is
≤ 0.05; it is computed from the binomial law before any random number is drawn.

- **K1 (beyond the cell, unmodelled; fit A).** For each cell with d ≥ 2 and each interval claim: with n the records
  in which the claim is stated without condition and k the misses, k ≤ k_max(n) when n ≥ 1. A pair with n = 0 states
  nothing and is listed.
- **K2 (modelled; fit B).** The same for fit B in the cells with d ≥ 2.
- **K3 (the labels are what the specification says; count must be 0).** Over every record of all 14 cells and both
  interval claims of the target, the number of: (a) fit-A claims stated without condition whose label is not
  `resolved`; (b) fit-B claims stated without condition in a cell with d < 2; (c) fit-B claims stated without
  condition whose label is not `cell` for 2 ≤ d < 4 or not `resolved` for d = 4; (d) claims not stated without
  condition whose label is `resolved` or `cell`; (e) stated claims without `unresolved_content_excluded` equal to
  False.

**Not judged, reported:** the cells with d < 2 under fit A (in-cell unmodelled content: outside what revision 2.1
claims to cover, as population X of E-G3); residual-check flags; the miss count of the plain interval on all
records; the deterministic bias κ·K(d) in sd and the phase-averaged miss rate it predicts.

## 6. What I expect (none is a rule)

- Bias (sd) at 0 dB / 3 dB: 4.0 / 5.65 at 1 bin; 1.36 / 1.92 at 1.5; 0.50 / 0.70 at 1.75; 0 at 2, 3, 4;
  0.21 / 0.30 at 2.36. Predicted miss of an interval stated on every record: 0.65 / 0.83; 0.16 / 0.27;
  0.064 / 0.079; 0.050; 0.053 / 0.055.
- Fit A, d < 2: stated claims labelled `resolved` miss far above nominal at 1 and 1.5 bins. At 1.75 bins the excess
  is probably too small to see with T = 400.
- Fit A, d ≥ 2 and fit B, d ≥ 2: nominal. K1 could fail only at 2.36 bins, where the predicted rate is 0.053 to
  0.055; with about 100 to 270 stated claims per cell the tolerance is far above that.
- The residual check flags roughly a third of the records at 0 dB (E-G3: 409 of 1200) and more at 3 dB, so n is
  smaller than T under fit A.

## 7. Discipline and limits stated in advance

One run on a clean committed tree; the result is committed as it comes out, including a failure. Later analysis is
labelled post hoc. Nothing in sections 1 to 6 changes after the script exists. Limits: white noise with a long
reference; one N, one ρ, one target frequency, two levels; T = 400 resolves about 0.09 against 0.05 per cell; the
stated claims of fit A are selected by the residual check, whose power is not calibrated; a PASS of K1 is evidence
about these cells only and decides nothing about the acceptability of the resolution-cell scope.

## 8. Result (single run; `results/research/m2_3/gate_scope_experiment_e_g4.json` and `…_run1.log`, produced at `4147f55`, tree clean, 27 s)

**Verdicts, as registered: K1 PASS, K2 PASS, K3 PASS. Overall: PASS.** One run; nothing re-run; no rule changed.
T = 400 as registered (pilot: 20 s extrapolated against a budget of 300 s). k/n = misses / claims stated without
condition for the target; "flagged" = residual check, fit A, of 400.

| d (bins) | L | bias A (sd) | pred. | flagged A | **fit A (unmodelled): amplitude** | fit A: phase | label A | **fit B (modelled): amplitude** | fit B: phase | label B |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0 dB | 4.00 | 0.654 | 219 | **115/179 (0.642)** | 113/147 (0.769) | resolved | none stated | none | – |
| 1 | 3 dB | 5.65 | 0.770 | 398 | 1/2 | 1/1 | resolved | none stated | none | – |
| 1.5 | 0 dB | 1.36 | 0.161 | 161 | **37/237 (0.156)** | 31/230 (0.135) | resolved | none stated | none | – |
| 1.5 | 3 dB | 1.92 | 0.270 | 390 | 3/10 | 1/10 | resolved | none stated | none | – |
| 1.75 | 0 dB | 0.50 | 0.064 | 136 | 11/264 (0.042) | 16/263 (0.061) | resolved | none stated | none | – |
| 1.75 | 3 dB | 0.70 | 0.079 | 386 | 0/14 | 1/14 | resolved | none stated | none | – |
| 2 | 0 dB | 0.00 | 0.050 | 145 | 9/255 (0.035) | 11/253 | resolved | 15/400 (0.037) | 18/398 | cell |
| 2 | 3 dB | 0.00 | 0.050 | 382 | 1/18 | 0/18 | resolved | 13/400 (0.033) | 19/398 | cell |
| 2.36 | 0 dB | 0.21 | 0.053 | 137 | 13/263 (0.049) | 12/262 | resolved | 15/400 (0.037) | 21/398 | cell |
| 2.36 | 3 dB | 0.30 | 0.055 | 382 | 1/18 | 0/17 | resolved | 14/400 (0.035) | 30/397 (0.076) | cell |
| 3 | 0 dB | 0.00 | 0.050 | 131 | 18/269 (0.067) | 12/268 | resolved | 22/400 (0.055) | 18/399 | cell |
| 3 | 3 dB | 0.00 | 0.050 | 391 | 0/9 | 0/9 | resolved | 23/399 (0.058) | 17/396 | cell |
| 4 | 0 dB | 0.00 | 0.050 | 140 | 8/260 (0.031) | 19/259 (0.073) | resolved | 16/400 (0.040) | 27/399 (0.068) | resolved |
| 4 | 3 dB | 0.00 | 0.050 | 386 | 0/14 | 0/14 | resolved | 19/400 (0.048) | 25/398 (0.063) | resolved |

- **K1.** 16 judged pairs (fit A, d ≥ 2), all within tolerance. Closest: 4 bins, 0 dB, phase 19/259 (tolerance 24 at
  n = 259 by the registered formula).
- **K2.** 16 judged pairs (fit B, d ≥ 2), all within tolerance. Closest: 2.36 bins, 3 dB, phase 30/397 (0.076;
  tolerance 34 at n = 397).
- **K3.** 0 violations of (a) to (e) in 11 200 fits: every stated fit-A claim was labelled `resolved`; fit B stated
  nothing below 2 bins, `cell` from 2 to below 4 bins and `resolved` at 4; every stated claim carried
  `unresolved_content_excluded: false`.

**What the result means.** Points 1 and 2 follow from the registered rules; the rest is post hoc and labelled so.
1. Beyond the cell (2 bins and more), at 0 and 3 dB, the claims revision 2.1 stated were within tolerance whether the
   second component was modelled or not, including at the cell edge (2 bins) and at the largest side lobe (2.36).
2. The labels behaved as specified on every record.
3. *Post hoc.* **The label `resolved` gives no protection against unresolved content, and the experiment shows it on
   the labels themselves:** with the second component unmodelled at 1 and 1.5 bins (0 dB), claims labelled
   `resolved` missed 115/179 (0.642) and 37/237 (0.156), as the bias κ·K(d) predicts (0.654, 0.161), and as E-G3
   population X (0.675, 0.134). On the same records with the component modelled the gate stated nothing (800 of 800
   withheld by `OVERLAPPING_COMPONENTS`). The record is the same; only the model differs. `resolved` means "resolved
   relative to the model" and nothing more.
4. *Post hoc.* The cell edge is soft on the inside: at 1.75 bins (bias 0.50 sd, predicted 0.064) the stated
   amplitude claims missed 11/264 (0.042), not distinguishable from nominal at this T. The harmful region for a
   0 dB neighbour is about ±1.5 bins, not the whole ±2.
5. *Post hoc.* Pooled, descriptive (pooling was not registered): fit A, d ≥ 2, amplitude 50/1106 (0.045); fit B,
   d ≥ 2, amplitude 137/3199 (0.043); `cell`-labelled (fit B, 2 to 3 bins) 102/2399 (0.043) against
   `resolved`-labelled (fit B, 4 bins) 35/800 (0.044): **no difference in coverage between `cell` and `resolved`
   when the neighbour is modelled**, as the review note section 2.3 expected (the distinction concerns the subject
   of the claim and the independence of two claims, not coverage).
6. *Post hoc.* **The residual check, not the leakage bound, did the work at 3 dB:** it flagged 382 to 398 of 400
   records in every 3 dB cell, at every distance, so only 2 to 18 claims per cell were stated there. K1 at 3 dB is
   therefore nearly empty (as E-G3 H62, H63 at 6 and 12 dB). The gap "2.36 to 2.5 bins above 0 dB as a stated claim"
   is narrowed to a handful of records, not closed.
7. *Post hoc.* With the component modelled inside the cell (fit B, d < 2) the plain interval missed 27, 17, 23, 23,
   22, 15 of 400 (nominal): the joint fit is unbiased there too; revision 2.1 withholds because the two estimates
   are strongly coupled, not because the interval is wrong. Not a proposal to change the rule.

**Slips, left as written.** Section 6 expected a predicted miss of 0.83 at 1 bin and 3 dB; the formula gives 0.770
(an arithmetic slip in an expectation, not a rule). Section 6 expected "more" flags at 3 dB; it was 96 to 99 %.

**Limits.** As registered. One N, one ρ, one frequency, two levels; T = 400; the 3 dB cells of fit A have 2 to 18
stated claims each.

**Seed roots.** **5476898373276628824** spent by E-G4 (streams (25, cell), cells 0 … 13). **6035531749766371957**
spent as a throwaway: once for the timing pilot (10 records per cell; it printed the time only) and once for a dry
run of the reporting code (100 records per cell, written to a temporary directory and deleted; only the exit status
and the JSON keys were looked at). No reserved root used.

**Commands.** `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python
scripts/m2_3/gate_scope_experiment.py --pilot`, then the same without the flag.
**Commits.** `5c60464` pre-registration; `4147f55` script; `2400df1` result; then the commit adding this section.
