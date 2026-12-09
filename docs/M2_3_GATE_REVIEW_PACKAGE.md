# M2.3 line-claim gate, revision 2: review package

**For:** the independent reviewer and the integration authority (OWNER-027, "M2.3 measurement gate review and
validation"). **Branch:** `work/gate-r2-validation` from `df9acef`. **Date:** 2026-12-09.

**In one paragraph.** Gate revision 2 is implemented, tested, validated by one pre-registered experiment and
available behind an explicit switch. It is **not** the default. Its reporting rules held without exception. Its
interval claims were within tolerance in 37 of 38 judged cases and **outside in one** (rectangular weights, a weak
unmodelled neighbour), so the experiment **failed as registered**. Against strong unmodelled or mis-modelled
neighbours it removes almost every wrong interval that revision 1 states. My recommendation is to review revision 2
for adoption **with one change first** (section 4, item R-1) and with four lab cases re-specified (section 6).

## 1. Where everything is

| Item | File |
|---|---|
| Design (rules, constants, open questions) | `docs/M2_3_GATE_REVISION_2_DESIGN.md` |
| Gate code | `src/dsp_lab/runner/line_gate.py` (`evaluate(m, noise=…, revision=1 \| 2)`; default 1) |
| Gate tests (boundaries, 8 mutations) | `tests/analytic/test_line_gate_revision_2.py` |
| Validation experiment E-G2 (pre-registration and result) | `docs/M2_3_GATE_REVISION_2_VALIDATION.md`; `scripts/m2_3/gate_revision_2_validation.py`; `results/research/m2_3/gate_revision_2_validation.json` |
| Phase-interval experiments | `docs/M2_6_IMPLEMENTATION_PLAN.md` §5.3–5.4 (E5-P), §6.2 and §6.5 (E6-T), §7.1–7.2 (E6-T2) |
| Coloured-noise experiment | same plan §6.1 and §6.4 (E6-LP) |
| Opt-in wiring | `src/dsp_lab/runner/aliasing_entry.py` (`gate_revision: int = 1`); `tests/analytic/test_aliasing_entry_gate_revision_2.py`; frozen comparison copy `tests/analytic/aliasing_entry_frozen_df9acef.py` |
| Switch-over preview | `scripts/m2_3/gate_revision_2_switch_preview.py`; `results/research/m2_3/gate_revision_2_switch_preview.json` |

## 2. What revision 2 changes

Revision 2 starts from the revision-1 record and only restricts it. E-G2 rule G3 counted 0 claims less restrictive
than revision 1 in 27 000 records.

| Rule | Revision 1 | Revision 2 |
|---|---|---|
| Phase interval (LIM-104) | no phase claim | a fourth claim: stated only at ρ̂ ≥ 5.5 and anisotropy ≤ 10⁻³, at best `approximate` |
| Lines closer than the main lobe (1 bin rectangular, 2 bins hann), or to their own image | withheld only above canonical correlation 0.9 (0.25 to 0.32 bins) | every claim withheld (`OVERLAPPING_COMPONENTS`); unknown weighting: all withheld |
| Unmodelled neighbour | global model check only; it withholds the non-detection and labels the interval | local residual check at each line; an excess withholds every claim of that line (`UNMODELLED_NEIGHBOUR_SUSPECTED`); origin never classified |
| Record too short for that check (N < 512) | — | every claim `conditional` on no unmodelled neighbour |
| Model check with N − 2p < 50 and a reference | not considered | non-detection withheld (`MODEL_CHECK_UNSUPPORTED`) |
| Non-detection | statement "not detected (not absent)"; a limit that cannot be computed is reported as None | statement with limit, α, Pd and dof, or `not_assessed`; the record is checked before it is returned |
| Entry point (opt-in only) | `below_noise_floor` unless the claim is withheld; image lines listed under the mixed/edge wording | `below_noise_floor` only for a permitted non-detection with its limit; image lines in their own aggregate; phase reported where stated |

## 3. Evidence for each rule

Every experiment below was pre-registered before its script and run once on a clean tree. All are exploratory: none
used a reserved root, none is binding evidence.

| Experiment | Outcome as registered | What it supports |
|---|---|---|
| **E5-P** (M2.6 round 5) | P1–P4 PASS, C1–C3 PASS | The delta phase interval under-covers below SNR 5.5 (0.882, 0.911, 0.933, 0.941 at 1.5, 2, 3, 4): the phase threshold. The calibrated arcsin interval is valid at every SNR for a known isotropic covariance |
| **E6-LP** (round 6) | A1–A4 PASS | Under coloured noise a record-internal scale is calibrated only where a *declared* colour passes `local_probe_declared_check` (16 of 24 cells allowed, coverage 0.9435–0.9600; worst withheld cell 0.623). Post hoc: the record's own tests are not a licence. Supports revision 2 continuing to withhold under coloured noise |
| **E6-T** (round 6) | T1–T3 PASS, **T4 FAIL; overall FAIL, recorded as failed** | T4 predicted that another interval under-covers at ν = 16; it covered 0.9498. The interval under test met its three coverage rules. The verdict stands and is not replaced |
| **E6-T2** (round 7; new experiment) | **U1 PASS, U2 PASS** | The estimated-scale calibrated interval covers ≥ 0.95 − 0.0068 in all 48 cells of ν ∈ {4 … 100} × ρ ∈ {0 … 8} (smallest count 9475 of 10 000 against 9432). No rule on comparison intervals |
| **E-G2** (this package) | **G1 FAIL (1 of 38), G2 PASS, G3 PASS; overall FAIL** | See below |

**E-G2 by rule of the gate** (500 records per cell; "stated" = permitted or approximate):

| Gate rule | Measured |
|---|---|
| Amplitude interval, clean line (N ≥ 1024) | revision 2: 265/5132 missed (0.052); identical to revision 1 on these records |
| Phase interval, threshold 5.5 and anisotropy 10⁻³ | 137/2576 (0.053) in clean cells; 66/1067 (0.062) at true ρ = 6; every cell within tolerance |
| Main-lobe separation, modelled neighbour | outside the lobe: 181/3498 (0.052). Inside it revision 2 withheld 1500 claims that revision 1 stated with 58 misses (0.039): **no harm from revision 1 was measured with an exactly modelled neighbour**; the rule rests on the round-4 frequency-error result, and on E below |
| Mis-modelled neighbour (40 dB, 0.01 bin off; comparison only) | revision 1 missed 86/500 at 2 bins; revision 2 withheld all 2000 records (by the residual check, not by the separation rule) |
| Residual check, unmodelled neighbour at N = 1024 | 20 and 40 dB: all 4000 records withheld (revision 1: 2439 misses in 3956 stated). 0 dB: flagged 7–11 % (rectangular), 35–37 % (hann). False flags in clean noise: 2 of 8000 |
| **The failure (cell U28)** | rectangular, neighbour equal to the target at 2.5 bins, bias 1.02 standard deviations: revision 2 stated 465 intervals, **46 missed (0.099; tolerance 40)**. Revision 1: 52/500 |
| N < 512 | claims conditional; nominal where the condition is true (117/2573), up to 0.80 missed where it is false |
| Non-detection reporting (G2) | 0 violations in 4380 non-detected line records; 30 false alarms in 3000 noise-only records (0.010) |

Not measured anywhere: the calibration of the detection limit A₉₀; the residual-noise mode; coloured noise in the
gate itself; `not_assessed` in a random population (it is covered by deterministic tests only).

## 4. Open questions: measurement and recommendation

Recommendations are engineering advice for the reviewer. None is implemented beyond what section 5 lists.

| # | Question | Measured (E-G2 unless stated) | Recommendation |
|---|---|---|---|
| R-1 | **New, from the G1 failure:** may a rectangular-weight interval be `permitted`? | A neighbour of the target's own amplitude 2.5 bins away doubles the miss rate and is flagged in 7 % of records. With hann the same neighbour biases 0.19 instead of 1.02 standard deviations and the cell is nominal (0.051) | **Before switch-over:** with rectangular weights, make presence and both intervals `conditional` ("conditional on no unmodelled component", as for N < 512), or implement the declared worst-case content rule (round-4 R6). Hann is already the configured default. Hann between 0 and 20 dB at 2.5 bins was not sampled; a follow-up cell should be |
| 1 | Hann overlap threshold 2 or 3 bins | Exactly modelled neighbour at 2 and 2.5 bins: 105/1997 missed (0.053). At 3 bins those 1997 claims would be withheld. Mis-modelled neighbour: both thresholds give the same output (all withheld by the residual check). Preview: at 2 bins the sweep case already loses two attributions because cross-probes fall 1.0 bin from a harmonic | **Keep 2 bins.** No measured benefit of 3, a measured cost. Caveat: the protection against a mis-modelled neighbour came from the residual check, which does not run below N = 512 |
| 2 | N < 512: conditional or withheld | Conditional claims are nominal when no neighbour exists (0.045) and miss 0.10 to 0.80 when one does; the record cannot tell the two apart. Withholding removes 4541 amplitude claims in these cells | **Keep `conditional` in the gate, and at switch-over keep conditional amplitude claims out of the aggregates** (listed, never counted). The opt-in wiring does not do this yet: it withholds only conditional non-detections, as tasked. This is a decision for the reviewer, not made here |
| 3 | Anisotropy bound 10⁻³ or 10⁻² | 3257 further phase claims at 10⁻²; clean and modelled cells 117/2357 (0.050); one clean cell 33/362 (0.091), exactly at the tolerance; only anisotropy 1.1 to 1.9 × 10⁻³ was sampled | **Keep 10⁻³.** The data do not show harm at 2 × 10⁻³ and cannot speak for 10⁻². A bound should be computed (deterministic coverage of the delta phase interval for an anisotropic block), not chosen |
| 4 | Phase threshold on ρ̂ rather than ρ; `approximate` or `permitted` | At true ρ = 6 with selection at ρ̂ ≥ 5.5: 0.062. E6-T2 (reported only): delta with t_ν covers 0.944–0.947 at ρ = 5.5 for ν ≥ 50 | **Stay `approximate`.** A `permitted` phase claim should come from the estimated-scale calibrated interval in a later `lines.py` revision (E6-T2 passed; E6-T's failed verdict concerns a different statement) |
| 5 | Round-4 relaxations R3 (20 ≤ N − 2p < 50) and R6 (declared worst-case content) | not measured | R3: do not relax. R6: see R-1 |
| 6 | Report a local residual deficit | not measured | no change |

## 5. The opt-in wiring (made here; default unchanged)

`aliasing_entry.identify(..., gate_revision=2)` and `identify_sweep(..., gate_revision=2)`:
- call `line_gate.evaluate(..., revision=2)`;
- keep `below_noise_floor` only when the non-detection is `permitted` and carries a positive finite limit;
  `conditional` and `not_assessed` become `withheld` with a reason that makes no statement about the line;
- put lines whose contributions are all declared images in `identified_image_power`, `image_lines` and
  `excluded_image_lines`; they never enter alias power or `excluded_lines`;
- report `phase_rad` and `u_phase_rad` only where the phase claim is stated; add `gate_revision_2` (residual check,
  separation, record, rules).

**Default unchanged, shown three ways.** (1) On 8 fixtures and one sweep the default output is the same JSON text,
key order included, as the entry point frozen at `df9acef`. (2) The Stage C, D and E test files and the gate tests
pass unmodified (section 8). (3) `validate-lab` with the defaults: PASS, 176 of 176.

**Tests of the opt-in path:** 36 tests. No claim of absence in any string of any output; image lines never alias;
nothing claimed that revision 1 does not claim. Nine source-level mutations, each exposed: revision-1 mapping with
the revision-2 gate; `not_assessed` accepted; `conditional` accepted; images counted as alias; images left under the
mixed/edge wording; an inconsistent image counted; the sweep not passing the revision on; phase reported though
withheld; the default switched to 2.

## 6. What stays withheld, and why

- Phase intervals below ρ̂ = 5.5 and above anisotropy 10⁻³: the delta interval under-covers (E5-P); the valid
  intervals are references, not in `lines.py`.
- Amplitude intervals below |ĉ|/u = 3: no Rice inversion in `lines.py`.
- Every claim under coloured noise at the line: no per-line covariance in `lines.py`; LP needs a declared colour
  and nobody is yet named to declare it (CQ-30).
- Residual-based claims with N − 2p < 50; intervals and non-detections with ν < 50: not relaxed.
- Lines inside one another's main lobe; lines with a local residual excess.
- Non-detections without a verified noise model, with unmodelled content, without a computable limit, or (entry
  point, opt-in) that are only conditional.
- Not withheld and **not safe**: a neighbour too weak for the residual check (section 4, R-1), and any record
  below N = 512 with an unmodelled neighbour.

## 7. The switch-over change (not made here)

**Code.** In `src/dsp_lab/runner/aliasing_entry.py`, two lines: `gate_revision: int = 1` becomes
`gate_revision: int = 2` in `identify` and in `identify_sweep`. Nothing else in the code needs to change;
`line_gate.evaluate` can keep its own default.

**What must change with it** (measured by the preview, which sets the default in memory only; 24 Stage C, D and E
lab cases, 20 unchanged, **4 verdicts change**):

| Lab case | Why it changes | What is needed |
|---|---|---|
| LAB-ALIAS-003 (sweep) | The automatic cross-probes fall 1.0 bin from a modelled harmonic (6 Hz at 5.86 Hz per bin). Revision 2 withholds probe and harmonic, static content is no longer excluded, and harmonics 13 and 19 are not attributed | Re-specify the fixture (fundamentals further apart or a longer record), or accept fewer attributions. A design consequence of the separation rule, not a defect of the case |
| LAB-ALIAS-004 | The statement literal is now "not detected at the stated detection limit (not absent)" | Update the expected literal |
| LAB-OSC-003 (PM) | The weak sidebands left out of the declared model are unmodelled neighbours: two lines are withheld and the alias power is 4.6 % short | Declare the weak sidebands, or expect the withheld lines |
| LAB-NLA-007 | It checks that image lines are listed under `excluded_lines` (LIM-110) | Check the image aggregate instead |

Also needed, none of it mine to do: the tests that monkeypatch `_gated_status` with two arguments
(`test_aliasing_stage_c.py` M5) need the third; `nonlinear_models.role_summary` becomes redundant with the entry
point's image aggregate (they agree to 10⁻¹⁴ on the fixtures); LIM-107 and LIM-110, C20 and `TEST_INVENTORY.md`
need the integration authority's edits; the decision on R-1 and on item 2 of section 4 comes first.

## 8. Verification record

- `tests/analytic/test_aliasing_entry_gate_revision_2.py` (36), `test_aliasing_stage_c.py`,
  `test_oscillator_models_stage_d.py`, `test_nonlinear_models_stage_e.py`, `test_line_gate_revision_2.py`,
  `test_reference_independence.py`, `test_lab_registry_analytic.py`, `test_reference_estimators_round6.py`,
  `test_reference_distributions.py`: 373 passed in 120 s. The full suite was not run.
- `python -m dsp_lab validate-lab --out-dir …` with the defaults: Overall PASS (176 of 176), exit 0.
- Seed roots: E6-T2 4363811741964249049 and pilot 5095159411090736761; E-G2 8617061222415404649 and pilot
  2977320995366384904; test fixtures 1085546435360236453 (not evidence). All derived from labels and checked against
  the spent and reserved lists. No reserved root used; no binding experiment run.
- Protected files (`MATHEMATICAL_CONTRACTS.md`, `LIMITATIONS_REGISTER.md`, `TEST_INVENTORY.md`, configs,
  `errors.py`, `analysis/`, `signals/`, the `cases_*` files) are unchanged.

## 9. Failed or repeated work

- **E-G2 failed as registered (G1, cell U28).** Recorded; no rule changed; not re-run.
- **E6-T remains failed (T4).** E6-T2 is a separate experiment.
- E-G2's population E did not separate the two hann thresholds: the residual check withheld every record, so
  question 1 rests on the exactly modelled cells only.
- One test-side correction after the first run of the new test file: the list of phrases that deny absence lacked
  "(never absent)", which the revision-1 entry point already prints. No production change.
- Three numbers first written into result text were wrong against the logs (a coverage entry in plan §7.2; a flag
  count and a tolerance in the E-G2 result section) and were corrected before those sections were committed.
