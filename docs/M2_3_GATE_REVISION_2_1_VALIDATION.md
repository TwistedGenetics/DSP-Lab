# M2.3 line-claim gate, revision 2.1: validation experiment E-G3

**Authority.** OWNER-028 ("Retain gate revision 1 as the default pending correction and validation of revision 2").
Design under test: `docs/M2_3_GATE_REVISION_2_CORRECTION.md` (code: `src/dsp_lab/runner/line_gate.py`,
`evaluate(..., revision=3)`; commits `ae42a13` note, `2de8d85` code and tests).

**Status of this note.** Sections 1 to 7 are the pre-registration. They are committed **before** the script
(`scripts/m2_3/gate_revision_2_1_validation.py`) exists. The result is appended as section 8 after one run.
Exploratory research, **not binding evidence**: no reserved root, no acceptance decision of M2.3 rests on it.
E-G3 is a **new experiment** with a new label and a new root. **E-G2 is not re-run; its verdict (FAIL, rule G1,
cell U28) stands.** No gate code is changed by this experiment.

## 1. Question

On synthetic records with known truth, for gate revisions 1, 2 and 2.1 side by side:
1. when revision 2.1 states an interval **without condition**, how often does the interval miss the truth?
2. how often do its conditional claims miss (reported separately, not judged)?
3. do the reporting rules of E-G2 hold again, and is revision 2.1 never less restrictive than revisions 1 and 2?

## 2. What was known when this was written

- Everything in the E-G2 result (`docs/M2_3_GATE_REVISION_2_VALIDATION.md` section 8), cell by cell.
- The deterministic numbers of the correction note section 2 (leakage, a₅₀, bias at a₅₀, phase-averaged miss
  formula) and the deterministic tests of revision 2.1. No random population has been evaluated under revision 2.1.
- Consequences I can derive in advance, stated so that the result can be read against them. **None is a rule.**
  - With rectangular weights revision 2.1 states nothing without condition (by construction; rule G4 checks it).
    Judged interval claims therefore exist only in hann cells.
  - In hann cells revision 2.1 equals revision 2 (rule G4). On the E-G2 populations the judged claims are therefore
    drawn from the same law as the E-G2 hann cells, all of which were within tolerance. **The judged rule G1 is thus
    not a hard test of R-1 on the old populations**; its new content is the new hann cells (population H), in
    particular 2.5 bins at 6 and 12 dB, where the bias is 0.39 and 0.77 sd if the record is not flagged.
  - Population X (hann, an unmodelled component inside the main lobe) is outside what revision 2.1 claims to cover
    (correction note section 5 item 1). I expect its stated claims to miss far more often than nominal.

## 3. Design

**Common to every cell: exactly as E-G2 section 3.** fs = 1. Configuration 8.0.0 (candidate). White Gaussian noise,
standard deviation 1; an independent white reference of 2048 samples given to `lines.measure` and to the gate.
Target frequency f_A = 13713/102400 cycles per sample. Phases uniform on (−π, π] per trial. "SNR ρ" = amplitude /
√λ_max of the line's true covariance block in the fitted design. sd = that standard deviation.

**Cells (74), in this order.**

| Index | Code | Population | Cells |
|---|---|---|---|
| 0–53 | S, M, U, Z, E | **the 54 cells of E-G2, same definitions, same order** (E-G2 section 3) | 18 + 10 + 16 + 6 + 4 |
| 54–61 | R | rectangular, N = 1024, target ρ = 8, an **unmodelled** sinusoid at f_A + d/N, L dB relative to the target | (d, L) = (3/2, 0), (3/2, 20), (3, 0), (3, 20), (33/2, 0), (33/2, 20), (201/2, 20), (201/2, 40) |
| 62–69 | H | hann, otherwise as R; every d is at or beyond the main lobe | (5/2, 6), (5/2, 12), (3, 0), (3, 20), (33/2, 0), (33/2, 20), (201/2, 20), (201/2, 40) |
| 70–73 | X | hann, otherwise as R; **inside the main lobe; out of scope; never judged** | (1, −6), (1, 0), (3/2, 0), (3/2, 6) |

Why these: R and H put the same neighbours under both weightings, on both sides of rule R-1. d = 3 is a zero of the
rectangular leakage (no bias expected); 3/2 and 5/2 are side-lobe peaks; 33/2 is inside the local band of the
residual check and 201/2 outside it. Rectangular at 5/2 and 13/2 bins is already in U. Rectangular without a
neighbour is in S and M.

**Trials.** T = 500 records per cell. *Run-time clause:* a pilot of 20 records per cell is timed on the throwaway
root **9075624579332800218** (label "DSP-LAB M2.3 gate revision 2.1 validation E-G3 pilot timing (throwaway; not
evidence)"); it prints the time only. If the extrapolated run exceeds 150 s, T is reduced to the largest multiple of
100 that fits, before the evidence root is touched. The T used is recorded.

**Seed root 2539821435512410541** = int(SHA-256(label)[:16 hex], 16) mod 2⁶³, label "DSP-LAB M2.3 gate revision 2.1
validation experiment E-G3 (exploratory, OWNER-028; not binding evidence)". Streams SeedSequence(root,
spawn_key = (24, cell index)). The script asserts that neither root appears as an integer in
`docs/MATHEMATICAL_CONTRACTS.md`, `docs/M2_4_PREREGISTRATION.md`, `docs/M2_5_PREREGISTRATION.md`,
`docs/PARALLEL_PROGRAMME.md`, the two binding harnesses (`scripts/m2_4/binding_evaluation.py`,
`scripts/m2_5/binding_evaluation.py`), the E-G2 script, or any file under `results/m2.4/`. (Checked by hand before
this commit, also against every script under `scripts/research/` and every test file: neither root occurs.)

## 4. Definitions

- Per record: `m = lines.measure(x, 1, model, noise=ref, weighting=…)`, then `line_gate.evaluate(m, noise=ref)`,
  `…, revision=2)` and `…, revision=3)`.
- A claim is **stated without condition** when its status is `permitted` or `approximate`. `conditional` claims are
  counted separately. `withheld`, `not_assessed`, `not_applicable` state nothing.
- **Amplitude interval** and **phase interval**, and what "covers" means: exactly as E-G2 section 4.

## 5. Acceptance rules (judged; all four must hold for PASS; each is also reported alone)

Nominal miss rate 0.05. Family: the (cell, claim) pairs in which revision 2.1 can state a claim without condition,
that is the hann cells of S (9), M (6), U (8) and H (8), two interval claims each: 62 tests, per-test level
α_c = 0.05/62.

- **G1 (claims stated without condition cover; revision 2.1).** For every cell of S, M, U, R and H and each of the
  two interval claims, with n the number of records in which revision 2.1 states the claim without condition for the
  target line and k the number of those that miss: if n ≥ 1, the one-sided Clopper–Pearson lower bound of k/n at
  confidence 1 − α_c must be ≤ 0.05. A cell with n = 0 states nothing and is listed as such. The binomial tolerance
  k_max(n) is computed from the binomial law before any random number is drawn. Z is not judged by G1 (as in E-G2);
  E and X are never judged.
- **G2 (non-detection reporting; revision 2.1; must be zero).** Rule G2 of E-G2, word for word, applied to the
  revision-2.1 record over every record of all 74 cells and every line of the model. The literals are typed in the
  script.
- **G3 (never less restrictive; must be zero).** Over the same records and lines: the number of claims whose
  revision-2.1 status is less restrictive than (a) the revision-1 status (rule G3 of E-G2, with revision 2.1 in the
  place of revision 2) or (b) the revision-2 status of the same claim (all four claims; `not_applicable` must
  coincide). Order: permitted < approximate < conditional < withheld = not_assessed.
- **G4 (the rule does what it says; must be zero).** (a) In rectangular cells: the number of claims of any line
  whose revision-2.1 status is `permitted` or `approximate`. (b) In hann cells: the number of claims whose
  revision-2.1 status differs from the revision-2 status.

No rule concerns revision 1 or 2, a withhold rate, a conditional claim, or populations Z, E and X. Nothing is
predicted to fail.

## 6. Reported, not judged

For every cell and each revision: records in which each claim is stated without condition, conditional and
withheld; misses among stated and among conditional claims; detection rate; residual-check flags; the deterministic
worst-phase bias of the target (sd) and the phase-averaged miss rate that bias predicts for an interval stated on
every record. **Conditional claims of revision 2.1** (rectangular cells; N = 256): miss rate per cell and pooled with
and without an unmodelled neighbour. Population X: miss rate of the claims revision 2.1 states. Pooled figures are
descriptive.

## 7. Discipline and limits stated in advance

One run on a clean committed tree; the result is committed as it comes out, including a failure. Later analysis is
labelled post hoc. Nothing in sections 1 to 6 changes after the script exists.

Limits: those of E-G2 section 7 (white noise with a long reference only; one target frequency; T = 500 resolves about
0.08 against 0.05). In addition: G1 cannot fail in a rectangular cell, because nothing is stated there; the evidence
for R-1 is the conditional miss rates (reported) together with G4. The entry-point rule R-2 is not exercised (it is
deterministic and covered by tests). N > 4096 is not sampled. The power of the residual check is still not
calibrated.

## 8. Result (single run; `results/research/m2_3/gate_revision_2_1_validation.json` and `…_run1.log`, produced at `a57ae1a`, tree clean, 100 s)

**Verdicts, as registered: G1 PASS, G2 PASS, G3 PASS, G4 PASS. Overall: PASS.** One run; nothing re-run; no rule
changed. **T = 300, not 500:** the pilot (20 records per cell, throwaway root) extrapolated to 196.8 s, above the
registered 150 s, so the run-time clause reduced T to 300 before the evidence root was touched (the machine was
shared; the run itself took 100 s). The tolerances follow from the same formula (k_max = 28 at n = 300). No
measurement was refused. One slip in the pre-registration header, left as written: the code of the correction is
commit `adbb8df`; `2de8d85` is its tests.

- **G1.** 32 (cell, claim) pairs had at least one claim stated without condition and were judged; **all 32 are
  within the binomial tolerance.** The closest is S10 phase (hann, N = 1024, ρ = 6): 19 of 230 (0.083) against a
  tolerance of 23. 88 pairs stated nothing (every rectangular cell; N = 256; cells where everything was withheld).
- **G2.** 0 violations in 2612 non-detected line records. As in E-G2, `not_assessed` did not occur.
- **G3.** 0 claims less restrictive than revision 1; 0 less restrictive than revision 2.
- **G4.** (a) 0 claims stated without condition with rectangular weights; (b) 0 hann claims differing from
  revision 2.

**What G1 does and does not show** (as registered in section 2). Revision 2.1 equals revision 2 with hann, and
states nothing with rectangular weights. The PASS therefore says: *the claims that remain unconditional were within
tolerance in every cell sampled.* It is not an independent confirmation that hann is safe: in the two new cells
meant to probe it (H62, H63: 2.5 bins at 6 and 12 dB) the residual check flagged all 600 records, so no claim was
stated and nothing was judged there.

**Pooled figures (descriptive; pooling was not registered).** k/n = misses / claims.

| Claims of revision 2.1 | Amplitude | Phase |
|---|---|---|
| **Stated without condition** (hann; S, M, U, H) | 201/4119 (0.049) | 210/3616 (0.058) |
| of which with an unmodelled neighbour at or beyond 2.5 bins (U, H; N = 1024) | 66/1389 (0.048) | 67/1377 (0.049) |
| **Conditional, rectangular, no unmodelled neighbour** (S, M) | 133/3238 (0.041) | — |
| **Conditional, rectangular, unmodelled neighbour** (U, R; N = 1024) | **265/1960 (0.135)** | — |
| Conditional, N = 256, no neighbour (S) | 76/1569 (0.048) | |
| Conditional, N = 256, unmodelled neighbour (U) | 377/1177 (0.320) | |
| *Out of scope:* stated, hann, neighbour inside the main lobe (X) | **189/599 (0.316)** | 164/553 (0.297) |

The 1960 conditional rectangular claims with a neighbour are exactly the claims revision 2 states without condition
on the same records (265 misses, 0.135). Revision 1 stated 4167 and missed 1653 (0.397).

**The new cells** (N = 1024, ρ = 8; "pred." = phase-averaged miss rate that the deterministic bias predicts for an
interval stated on every record; "all" = misses of the plain interval on all 300 records; "flagged" = residual check):

| Cell | w | d, L | bias (sd) | pred. | all | flagged | revision 2 stated | **revision 2.1** |
|---|---|---|---|---|---|---|---|---|
| R54 | rect | 3/2, 0 dB | 1.70 | 0.225 | 65 | 25 | 58/274 (0.212) | conditional 58/274 |
| R55 | rect | 3/2, 20 dB | 17.0 | 0.926 | 270 | 300 | – | withheld |
| R56 | rect | 3, 0 dB | 0.01 | 0.050 | 17 | 27 | 17/273 | conditional 17/273 |
| R57 | rect | 3, 20 dB | 0.08 | 0.050 | 13 | 300 | – | withheld |
| R58 | rect | 33/2, 0 dB | 0.16 | 0.051 | 15 | 29 | 14/270 | conditional 14/270 |
| R59 | rect | 33/2, 20 dB | 1.61 | 0.207 | 64 | 300 | – | withheld |
| R60 | rect | 201/2, 20 dB | 0.32 | 0.056 | 14 | **0** | 14/297 | conditional 14/297 |
| R61 | rect | 201/2, 40 dB | 3.16 | 0.533 | 115 | **0** | **115/300 (0.383)** | conditional 115/300 |
| H62 | hann | 5/2, 6 dB | 0.39 | 0.059 | 13 | 300 | – | withheld |
| H63 | hann | 5/2, 12 dB | 0.77 | 0.085 | 19 | 300 | – | withheld |
| H64 | hann | 3, 0 dB | 0.00 | 0.050 | 16 | 99 | 13/200 | stated 13/200; phase 10/196 |
| H65 | hann | 3, 20 dB | 0.00 | 0.050 | 17 | 300 | – | withheld |
| H66 | hann | 33/2, 0 dB | 0.00 | 0.050 | 13 | 87 | 10/213 | stated 10/213; phase 12/211 |
| H67 | hann | 33/2, 20 dB | 0.01 | 0.050 | 7 | 300 | – | withheld |
| H68 | hann | 201/2, 20 dB | 0.00 | 0.050 | 15 | 0 | 15/300 | stated 15/300; phase 12/298 |
| H69 | hann | 201/2, 40 dB | 0.00 | 0.050 | 10 | 0 | 10/300 | stated 10/300; phase 18/298 |
| X70 | hann | 1, −6 dB | 2.00 | 0.289 | 80 | 6 | 80/294 (0.272) | stated 80/294; phase 77/277 |
| X71 | hann | 1, 0 dB | 4.00 | 0.654 | 193 | 172 | 85/126 (0.675) | stated 85/126; phase 65/102 |
| X72 | hann | 3/2, 0 dB | 1.36 | 0.161 | 46 | 120 | 24/179 (0.134) | stated 24/179; phase 22/174 |
| X73 | hann | 3/2, 6 dB | 2.71 | 0.445 | 133 | 300 | – | withheld |

The E-G2 cells again (same design, new draws): U28 (the cell that failed E-G2) 32/274 (0.117) under revision 2, now
conditional; U31 15/272; U34 (hann) stated 11/190 (0.058); every 20 and 40 dB cell of U at N = 1024 withheld (2400
records). The JSON has every cell.

**What the result means.** Points 1 to 3 follow from the registered rules; the rest is post hoc and labelled so.
1. Every claim revision 2.1 stated without condition, in every judged cell, was within the binomial tolerance.
2. The reporting rules held without exception, and revision 2.1 was never less restrictive than revision 1 or 2.
3. With rectangular weights revision 2.1 stated nothing without condition.
4. *Post hoc.* The condition does real work. Conditional rectangular claims are nominal when the condition holds
   (0.041) and miss 0.135 on the pool when it does not, with 0.212 at 1.5 bins (bias 1.7 sd) and 0.383 for a 40 dB
   component 100.5 bins away, **which the residual check flagged in none of 300 records** (it is outside the local
   band). The same holds at N = 256 (0.048 against 0.320).
5. *Post hoc.* The bias formula of the correction note predicts the all-record miss counts closely: R54 0.225
   (measured 65/300 = 0.217), R59 0.207 (0.213), R61 0.533 (0.383, lower), X70 0.289 (0.267), X71 0.654 (0.643),
   X72 0.161 (0.153).
6. *Post hoc.* **The stated limit is real:** an unmodelled component inside the hann main lobe (population X, out of
   scope, not judged) makes the claims revision 2.1 states miss in 0.13 to 0.68 of records. Had X been judged, G1
   would have failed in all three cells that stated claims. A hann claim is a statement about the resolution cell
   only (correction note section 5 item 1); whether that scope is acceptable is the reviewer's decision.
7. *Post hoc.* Hann between 0 and 6 dB at 2.5 bins is still unsampled as a *stated* claim: at 6 dB every record was
   flagged. The residual check, not the leakage bound, did the work there.

**Limits.** As registered. T = 300. `not_assessed` did not occur. Only N ≤ 4096. One target frequency.

**Seed roots.** **2539821435512410541** spent by E-G3 (streams (24, cell), cells 0 … 73). **9075624579332800218**
spent as a throwaway: once for the timing pilot (20 records per cell; it printed the time only) and once, before
that, for a dry run of the reporting code with 4 records per cell whose output was discarded unread (only the exit
status and the JSON keys were checked). No reserved root used. E-G2's roots were not used.

**Commands.** `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python
scripts/m2_3/gate_revision_2_1_validation.py --pilot`, then the same with `--trials 300`.
**Commits.** `ba9c98e` pre-registration; `a57ae1a` script; `02d5e28` result; then the commit adding this section.
