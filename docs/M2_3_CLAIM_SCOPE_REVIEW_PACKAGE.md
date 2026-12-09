# M2.3 line-claim gate: review package on claim scope and conditional aggregates (round 13)

| | |
|---|---|
| Authority | TASK.md round 13, section 10: "Complete the outstanding review package covering: resolved-line labels; resolution-cell measurements; conditional spectral aggregates; unknown neighbouring components; white-noise-conditional claims; LAB-NLA-008. Retain Revision 1 as the default. Do not conceal the limitations of claims involving unresolved spectral components." |
| Status | **Review package for the independent reviewer. It decides nothing.** Gate revision 1 stays the production default; revision 2.1 (code revision 3) stays opt-in. No gate rule, threshold, default, configuration, contract, lab case or production module is changed. E-G2 stays recorded as failed (rule G1, cell U28); E6-T stays failed (T4) |
| Completes | The package left unwritten in round 12 (`docs/reports/ROUND_12_REPORT.md` section 4). It builds on `docs/M2_3_GATE_REVIEW_PACKAGE.md` (rounds 9 and 10), `docs/M2_3_GATE_SCOPE_REVIEW.md` (round 11, with E-G4) and the round-12 census |
| New data this round | `results/research/m2_3/claim_scope_census_r13.json` from `scripts/review/m2_3_claim_scope_census_r13.py` (read-only, deterministic: the 12 lab cases that call the gated entry point, run as committed; revision 2.1 and the scope helper evaluated beside each call in memory; 4.6 s at load average 2.0; clean tree `31e290a`). Tests `tests/integration/test_m2_3_claim_scope_census_r13.py` (M23-SC-01 to 05). No random number of its own, no root, no seed |
| Everything else | Committed results, cited by file and section. No number below is new unless it says "census r13" |

**In one paragraph.** Under revision 2.1 the lab cases are almost entirely "resolved relative to the model": of 394
amplitude claims in the 36 gated calls, 252 are `resolved`, 5 `cell`, 6 `conditional`, 131 state nothing. That is a
statement about the *declared models*, not about the devices: a stated hann claim is a confidence statement about
the hann-weighted content of a ±2-bin resolution cell, and nothing in a record can exclude an unmodelled component
inside that cell (E-G3 population X and E-G4: 13 % to 68 % of such claims miss the line's own amplitude). The
aggregates of the lab cases are made of resolved lines except in two places: LAB-ALIAS-003, where 1.4 % to 1.8 % of
the intended power comes from lines whose cell overlaps another modelled line's, and LAB-NLA-008, whose
reference-less call has aggregates made **entirely** of white-noise-conditional claims. For LAB-NLA-008 the numbers
are identical to those of its referenced twin call (same capture), the case never reads them, and so the proposed
"labelled conditional aggregate" presentation would change no verdict. **Requested decisions** are in section 7;
the main one is unchanged since round 10: whether a hann claim limited to its resolution cell may be `permitted`.

## 1. Resolved-line labels

**Definition** (`src/dsp_lab/runner/line_scope.py`; normative text `docs/M2_3_GATE_SCOPE_REVIEW.md` section 6).
Per line and claim of a revision-2.1 record: `conditional` (status conditional), `cell` (stated, and a modelled line
or the line's own image closer than 2h = 4 bins for hann), `resolved` (stated, no modelled component that close),
`not_stated`. Descriptive only: no gate or entry-point function calls the helper.

**What `resolved` means, and does not.** `resolved` = the line's cell is disjoint from the cell of every *modelled*
component. Every stated claim carries `unresolved_content_excluded: false`. An unmodelled component inside the cell
is invisible to the label.

**Evidence that the word misleads** (E-G4, scope review section 9): claims labelled `resolved` with an unmodelled
component at 1 and 1.5 bins missed **115 of 179** and **37 of 237** (nominal 0.05); the same records with the
component modelled were withheld. Beyond the cell (2 to 100 bins) stated claims were nominal (unmodelled 50 of 1106,
modelled 137 of 3199). `cell` and `resolved` with a modelled neighbour did not differ in coverage (102 of 2399
against 35 of 800).

**Census r13: what the labels say about the lab cases** (36 gated calls of 12 cases; amplitude claim):

| Label | lines | counted in alias / intended / image aggregate |
|---|---|---|
| resolved | 252 | 55 / 173 / 10 |
| cell | 5 | 0 / 5 / 0 (LAB-ALIAS-003 only) |
| conditional | 6 | 1 / 5 / 0 (LAB-NLA-008 only) |
| not_stated | 131 | none (withheld, not assessed, not applicable) |

Every case passes as committed (revision 1). The labels are computed beside the case, under revision 2.1.

**Limit, stated plainly.** 252 `resolved` claims are 252 statements that the *declared model* puts no other
component within 4 bins. They are not 252 statements that the device has one component per cell. Fixtures are
synthetic with known content, so for the lab cases the declared model is complete by construction except where a
case omits weak content from its declared model (LAB-OSC-003, section 4).

**Recommendation.** Rename `resolved` to `model_resolved` before any report shows it (E-G4 shows the shorter word
invites the wrong reading). Keep the 4-bin threshold (derived: disjoint cells; correlation below 0.01 from 4 bins;
scope review section 2.3).

## 2. Resolution-cell measurements

**The estimand.** A hann line estimate is unbiased for the cell quantity θ_cell = θ_L + Σ_k a_k K(Δ_k), the
kernel-weighted sum of all deterministic content within ±2 bins (scope review equation 3), with
K(Δ) = |sin πΔ| / (πΔ |1 − Δ²|): 0.96 at 0.25 bin, 0.85 at 0.5, 0.50 at 1, 0.17 at 1.5, 0.062 at 1.75, 0 at 2;
side-lobe peaks 0.0267 (2.36 bins), 0.0084, 0.0038. Recomputed by `tests/analytic/test_line_gate_scope.py`:
**59 passed** this round (3.7 s).

**Read as a claim about the line alone, a cell claim fails exactly as the bias predicts** (E-G3 population X,
declared out of scope and never judged; scope review section 3): stated amplitude claims missed 80/294 (0.272) at
1 bin, −6 dB; 85/126 (0.675) at 1 bin, 0 dB; 24/179 (0.134) at 1.5 bins, 0 dB; predicted 0.289, 0.654, 0.161 from
κ·K(Δ). **These are not failures of the interval as an interval for θ_cell; they are the interval for θ_cell read
as an interval for θ_L, which is how a user reads "line at f".**

**Modelled neighbours 2 to 4 bins away** (`cell`): unbiased, estimates correlated by up to 1/6; E-G3 population M:
15/300, 14/299, 14/300, 14/300 missed at 2, 2.5, 3, 4 bins (nominal).

**Census r13: cell quantities inside lab-case aggregates.** Only LAB-ALIAS-003 (the sweep; hann, N = 8192):

| call | counted `cell` lines (nearest modelled line, bins) | share of the call's intended power |
|---|---|---|
| 1 | 2 (2.048, 3.072) | 1.44 % |
| 2 | 2 (2.048, 3.072) | 1.44 % |
| 3 | 1 (2.048) | 1.83 % |

No alias or image aggregate of any lab case contains a `cell` line. These lines are unbiased (their neighbour is
modelled); what the label adds is that their cells overlap and their errors are correlated.

**Recommendation.** State the scope per claim ("confidence interval for the hann-weighted content of the resolution
cell, ±2 bins") and per aggregate ("sum of cell quantities"; with the count of `cell` lines). Do not call a cell
quantity a line amplitude in any report.

## 3. Conditional spectral aggregates

**Today (revision 2.1, opt-in entry point).** Rule R-2: a line whose amplitude claim is conditional on no unmodelled
component (rectangular weights, or N < 512) is listed and never counted. A line conditional on white noise
(`NOISE_MODEL_UNVERIFIED`) **is counted**, as in revisions 1 and 2. Revision 1 (default) counts every line whose
claim is not withheld.

**Evidence per condition** (amplitude claims, revision 2.1; E-G3; scope review section 5):

| Condition | miss rate when the condition holds | when it fails | committed evidence |
|---|---|---|---|
| no unmodelled component (rectangular) | 133/3238 (0.041) | 265/1960 (0.135) | E-G3 |
| no unmodelled neighbour (N < 512) | 76/1569 (0.048) | 377/1177 (0.320) | E-G3 |
| white noise (no reference) | **none** | **none** | no gate experiment sampled it (section 5) |

**Census r13.** In the lab cases R-2 never fires (0 lines; every case uses hann with N ≥ 512). A conditional line
enters an aggregate in **one call of 36** (LAB-NLA-008, section 6), where it is the whole aggregate. The census
recomputes each printed aggregate as the sum of its counted lines by label and checks the sum to 10⁻¹² (it held in
all 36 calls).

**Proposal under review (scope review section 5; not implemented).** (1) counts by claim class; (2) the
unconditional aggregate from claims stated without condition only, labelled "cell quantities" where a `cell` line
contributes; (3) one labelled aggregate per condition, never added to the unconditional one; (4) every line in
exactly one counted class or listed with its reason. **What the census adds:** for the current lab cases the
proposal would relabel exactly two aggregates of one call (alias and intended power of LAB-NLA-008's reference-less
call) and change no verdict (section 6). Its cost is therefore not in the lab cases; it falls on every real
measurement made without a noise reference, all of whose aggregates would become conditional.

## 4. Unknown neighbouring components

**What the record can see.** Only through the residual check, and only outside the cell:
- beyond the cell, an unmodelled component of κ standard deviations biases a hann claim by at most κ·0.0267 sd;
  E-G3 flagged every record with κ ≥ 16 in the local band (2400 of 2400) and about a third at κ = 8; at the
  check's a₅₀ = 8.6 sd the largest bias that passes is 0.23 sd (predicted miss 0.053). **This rests on the
  uncalibrated power of the residual check, not on a proof** (open since round 10);
- inside the cell there is no usable bound: to bias by less than 0.25 sd a component must be below 0.29 sd at
  0.5 bin, 0.5 sd at 1 bin, 1.5 sd at 1.5 bins, which is below detectability. **Any unmodelled component inside the
  cell large enough to be detected is large enough to bias the claim, and no statistic of the same record can
  separate it.**

**Census r13 (residual check per line, revision 2.1):** passed 371, excess 4, not feasible 19.
- Excess: LAB-OSC-003 (2 lines) and LAB-ALIAS-005 first call (2 lines); their claims are withheld
  (`UNMODELLED_NEIGHBOUR_SUSPECTED`). LAB-OSC-003 declares only the PM sidebands with |c| > 10⁻² (its source
  comment: "weaker sidebands are below the detection limit"); the residual check nevertheless finds omitted content
  next to two declared lines. It is the one lab case with unmodelled content by construction; where that content
  sits relative to each cell was not analysed here.
- Not feasible: LAB-ALIAS-005 third call (rectangular, N = 96, no reference): every claim withheld for other
  reasons as well.
- **A pass is not evidence of absence**: the 371 passes bound nothing inside any cell.

**Not sampled anywhere:** an unmodelled hann neighbour between 1.5 and 2.5 bins at low level; 2.5 bins between 0 and
6 dB as a stated claim; neighbours stronger than the line (E-G4 at 3 dB: 96 to 99 % flagged, so almost nothing
stated); coloured noise together with a neighbour.

## 5. White-noise-conditional claims

**When they arise** (`runner/line_gate.py`, the `NOISE_MODEL_UNVERIFIED` branches): the noise level is estimated
from the residual (no reference), or a reference exists but is too short for the colour test, or the gate was not
given it. Presence and amplitude intervals become `conditional on white noise`; non-detections are withheld. With
hann and a residual scale, `DOF_APPROXIMATE` (Satterthwaite ν) is added.

**What the condition protects.** Mis-stated noise leaves the estimate unbiased and damages its uncertainty and the
detection threshold; through "detected" it also decides which lines enter an aggregate. Aggregates carry no
uncertainty today, so the damage is invisible rather than absent.

**Evidence.** None for the gate: E-G2, E-G3 and E-G4 used white noise with a 2048-sample reference in every cell.
The related evidence is M2.6 E6-LP: a record-internal scale is calibrated only where a *declared* colour passes a
check (16 of 24 cells; worst withheld cell 0.623). **The coverage of white-noise-conditional claims under coloured
noise is not measured, and nothing in this package should be read as showing it.**

**Extent in the lab cases.** Round-12 census: 1 of 198 cases, one call of 36, 8 lines, 6 counted. Census r13
agrees (8 lines; 6 conditional amplitude claims, all counted).

## 6. LAB-NLA-008

**What the case is** (`src/dsp_lab/runner/cases_m2_3_stage_e.py`, lines 558 to 610): an unmodelled tone next to a
converter's images must be a `black_box_anomaly`, never image or alias power; and, in a second part, an 8×
oversampled polynomial waveshaper measured **deliberately without a noise reference** (call `r0`) and again with
one (`r1`), on the same capture (both use fixture stream (8, 1)). It checks that `r0` carries
`NOISE_MODEL_UNVERIFIED`, that the undetected residual alias lines are withheld, carry no amplitude and no detection
limit, are listed as excluded, and that with the reference the same lines are below the noise floor with a limit.

**Census r13: the reference-less call under revision 2.1** (hann, N = 8192, 8 lines; every line carries
`NOISE_MODEL_UNVERIFIED` and `DOF_APPROXIMATE`):

| line (Hz) | role | origin | status | amplitude claim | counted in |
|---|---|---|---|---|---|
| 0 | intended | mean | model_consistent | conditional | intended power |
| 5001 | intended | harmonic 1 | model_consistent | conditional | intended power |
| 10002 | intended | harmonic 2 | model_consistent | conditional | intended power |
| 15003 | intended | harmonic 3 | model_consistent | conditional | intended power |
| 20004 | intended | harmonic 4 | model_consistent | conditional | intended power |
| 22995 | alias | harmonic 5 | model_consistent | conditional | alias power |
| 17994 | alias | harmonic 6 | withheld (ungated: below floor) | withheld | listed, not counted |
| 12993 | alias | harmonic 7 | withheld (ungated: below floor) | withheld | listed, not counted |

| Aggregate (revision 2.1) | `r0`, no reference | `r1`, with reference | share of `r0` that is conditional |
|---|---|---|---|
| identified alias power | 8.900462 × 10⁻⁷ | 8.900462 × 10⁻⁷ | 100 % |
| intended power | 0.3026831 | 0.3026831 | 100 % |

**Reading.**
1. The two calls measure the same capture, so the estimates and the aggregates are identical; only the claim class
   differs. In `r0` the white-noise condition happens to be true (the fixture noise is white Gaussian), which the
   record cannot know.
2. Under the proposal of section 3, `r0`'s unconditional aggregates would be empty (0 lines) and its
   white-noise-conditional aggregates would hold exactly these numbers. Under R-2 extended to white noise ("listed,
   not counted") `r0` would report no aggregate at all.
3. **No verdict changes either way.** The case's checks on `r0` read the gate conditions, the statuses, amplitudes
   and limits of the undetected lines, the excluded-lines list and the absence of "defect"/"absent" in the text;
   none reads `r0`'s aggregate values (lines 590 to 607). The case runs under revision 1 in any event. This is
   established by reading the code; the proposed entry-point change does not exist and was not executed.
4. LAB-NLA-008 is a natural regression fixture for the proposal: `r0`'s unconditional aggregates empty, its
   white-noise-conditional aggregates equal to `r1`'s unconditional ones.

## 7. Decisions requested

For the independent reviewer (none is taken here; carried forward items are marked):
1. *(carried, round 10)* May a hann claim whose scope is its resolution cell be `permitted`, given 13 % to 68 %
   misses when read as a claim about the line (sections 2 and 4)? Or must it be conditional, or need a plan-declared
   "no other component within 2 bins" assumption?
2. *(carried, round 11)* Do white-noise-conditional claims leave the unconditional aggregates, and by labelled
   conditional aggregates (recommended) or by extending R-2? Census: in the lab cases only LAB-NLA-008's
   reference-less call is affected, with no verdict change.
3. *(carried)* Should R-2 itself become a labelled conditional aggregate instead of "listed, not counted"?
4. Rename `resolved` to `model_resolved` (recommended, section 1); keep the 4-bin threshold.
5. *(carried)* Calibrate the residual check's power (bound (R-u) rests on a₅₀ = 8.6 sd), and sample the missing
   cells of section 4.
6. *(carried)* A coloured-noise population for the gate itself (section 5): the only way to give white-noise-
   conditional claims any evidence.
7. *(carried)* Window choice, coherent rectangular designs, N > 4096, one target frequency.

For the owner: none in this package. Switching the default stays out of scope until items 1 and 2 are decided and the
four lab cases of the round-9 package section 7 are re-specified.

## 8. What this package does not show

- Nothing about any device: every number is from synthetic fixtures with known content.
- No coverage of any claim under coloured noise; no calibrated power of the residual check.
- The census reads the 12 lab cases that call the gated entry point; the other 186 do not produce line claims.
- The verdict statements of section 6 rest on reading the case code, not on executing a changed entry point.

## 9. Verification record

- `PYTHONPATH=src python scripts/review/m2_3_claim_scope_census_r13.py` on the clean tree `31e290a` (code as
  `0264e04`): 12 cases, all PASS as committed, 36 gated calls, 0 errors, 4.6 s.
- Tests run this round: `tests/integration/test_m2_3_claim_scope_census_r13.py` (5 passed, M23-SC-01 to 05),
  `tests/integration/test_m2_3_conditional_claim_census.py` (6 passed), `tests/analytic/test_line_gate_scope.py`
  (59 passed). The full suite was not run.
- No random number of the census's own; the tests reuse the fixture of the round-12 census test. No root spent,
  no reserved root used, no binding experiment.
- Not changed: `runner/line_gate.py`, `runner/aliasing_entry.py`, `runner/line_scope.py`, every lab case,
  configuration, contract and register.
