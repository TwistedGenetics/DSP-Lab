# M2.3 line-claim gate: correction of revision 2 ("revision 2.1")

**Authority.** OWNER-028: "Retain gate revision 1 as the default pending correction and validation of revision 2".
Round-9 decisions in `docs/MATHEMATICAL_CONTRACTS.md` (M2.3: the two **[open]** changes before a switch-over).
Review package `docs/M2_3_GATE_REVIEW_PACKAGE.md` section 4, items R-1 and 2.

**Status of this note.** Sections 1 to 8 are committed **before** any code of the correction. Branch
`work/gate-r2-correction` from `a27cad3`. A proposal for the independent reviewer and the integration authority.
Revision 1 stays the default. Revision 2 stays available and unchanged, so that E-G2 stays reproducible. E-G2 stays
recorded as failed (rule G1, cell U28) and is not re-run. No contract, register, configuration, analysis or lab case
is edited.

**Evidence used.** Only committed evidence (E-G2: `docs/M2_3_GATE_REVISION_2_VALIDATION.md` section 8) and
deterministic properties of the two weighting sequences and of the residual check (section 2; no random number; the
tests recompute them). No new statistical run was made to write this note.

## 1. What failed, in one paragraph

E-G2 cell U28: rectangular weights, N = 1024, an unmodelled sinusoid of the target's own amplitude (8 standard
deviations of the estimate) 2.5 bins away. The neighbour biases the estimate by up to 1.02 standard deviations. The
residual check flagged 35 of 500 records. Revision 2 stated the amplitude interval in the other 465 and missed the
truth in 46 (0.099; tolerance 40). The neighbour was too weak to be flagged and strong enough to bias.

## 2. Window mathematics: why this happens with rectangular weights and not with hann

**Leakage.** An unmodelled sinusoid of amplitude a, Δ bins from the line, shifts the estimate by at most
a·ℓ_w(Δ), where ℓ_w(Δ) is the largest singular value of B_L·C (B the estimator (XᵀWX)⁻¹XᵀW, rows of the line; C the
cosine and sine of the neighbour). Apart from the small image term, ℓ_w(Δ) = |W(Δ)|/W(0):

| Weighting | \|W(Δ)\|/W(0) beyond the main lobe | Envelope | Largest value beyond the main lobe |
|---|---|---|---|
| rectangular | \|sin πΔ\| / (N sin(πΔ/N)) ≈ \|sin πΔ\|/(πΔ) | Δ⁻¹ (6 dB per octave) | 0.218 at 1.43 bins |
| hann | ≈ \|sin πΔ\| / (πΔ·\|1 − Δ²\|) | Δ⁻³ (18 dB per octave) | 0.0267 at 2.36 bins |

**What the residual check lets through.** The check (design note §3.2) compares the residual PSD in ±4 segment bins
(16 segments; ±64 record bins for 512 ≤ N ≤ 16384) with the mean of the rest, F law, α = 0.001/M. Define a₅₀ as the
neighbour amplitude at which the ratio of the *expected* local and mean PSD equals the critical ratio. It is a
deterministic property of the check, close to the amplitude flagged in half of the records. **It is not a calibrated
power.** It agrees with E-G2: at 8 standard deviations the check flagged 7 to 11 % (rectangular, a₅₀ = 10.6) and
35 to 37 % (hann, a₅₀ = 8.6).

**Bias that passes the check** = a₅₀·ℓ_w(Δ), in standard deviations of the estimate (sd), one line at
f = 13713/102400, N = 1024 (the E-G2 design); "miss" is the miss rate of a 95 % interval with that bias, averaged over
the relative phase, (1/π)∫₀^π [Φ(−q − δ cos θ) + Φ(−q + δ cos θ)] dθ, q = 1.96:

| Δ (bins) | rectangular: ℓ | a₅₀ (sd) | bias at a₅₀ (sd) | miss | hann: ℓ | a₅₀ (sd) | bias at a₅₀ (sd) | miss |
|---|---|---|---|---|---|---|---|---|
| 1.5 | 0.213 | 10.9 | 2.32 | — | 0.170 (inside the main lobe) | 8.3 | 1.41 | 0.169 |
| 2.5 | 0.128 | 10.6 | **1.36** | **0.162** | 0.0243 | 8.6 | **0.21** | **0.053** |
| 6.5 | 0.0498 | 10.4 | 0.52 | 0.066 | 0.00119 | 8.5 | 0.010 | 0.050 |
| 16.5 | 0.0201 | 10.7 | 0.22 | 0.053 | 7.1 × 10⁻⁵ | 8.7 | 0.001 | 0.050 |
| 64.5 (band edge) | 0.0057 | 11.3 | 0.065 | 0.050 | 1.2 × 10⁻⁶ | 9.2 | 0.000 | 0.050 |
| 100.5 (outside the band) | 0.0039 | ∞ | **not bounded** | — | 3.2 × 10⁻⁷ | ∞ | not bounded by the check; see below | — |

The formula reproduces E-G2 at the biases it sampled: 1.02 sd → 0.112 (measured 0.104 and 0.099); 0.40 → 0.059
(0.064, 0.065); 0.19 → 0.052 (0.050, 0.051).

For other record lengths, at 2.5 bins: bias at a₅₀ = 1.63, 1.21, 1.67 sd (rectangular) and 0.25, 0.19, 0.26 sd (hann)
at N = 512, 16384, 65536.

**Outside the local band** the check does not see the neighbour at all. The amplitude that biases one standard
deviation there (Δ = 100.5) is 253 sd with rectangular weights (30 dB above a line at 8 sd) and 3.1 × 10⁶ sd with hann
(112 dB above it).

**Conclusion from the mathematics.**
1. *Rectangular.* A neighbour that passes the check biases the estimate by more than one standard deviation anywhere
   between the main lobe and about 3 bins, by more than 0.5 out to about 6.5 bins, and without bound outside the local
   band, because the leakage falls only as Δ⁻¹. The exceptions are integer spacings (ℓ ≈ 10⁻³ at Δ = 1, 2, 3 …: the
   zeros of the Dirichlet kernel), which a gate cannot assume. There is no separation from which the record alone
   bounds the bias. U28 is the rule, not an accident.
2. *Hann, beyond the main lobe (Δ ≥ 2).* The largest bias that passes the check is 8.6 × 0.0267 = 0.23 sd (0.26 at
   N = 512 and 65536), a predicted miss rate of 0.053 to 0.054; it falls as Δ⁻³. Outside the band a neighbour must be
   more than 100 dB above the line to matter.
3. *Hann, inside the main lobe (Δ < 2).* Not bounded: ℓ = 0.5 at 1 bin (3.9 sd at a₅₀) and 0.17 at 1.5 bins. See
   section 5.

## 3. The correction

"Revision 2.1" is revision 2 with one more gate rule (R-1) and one more entry-point rule (R-2). It restricts
revision 2 and permits nothing that revision 2 withholds.

### 3.1 R-1: `LEAKAGE_NOT_BOUNDED` (gate)

**Rule.** When the weighting is rectangular, **every claim of every line** (`presence`, `amplitude_interval`,
`phase_interval`, `non_detection`) is at best `conditional`, with the qualifier "conditional on no unmodelled
component (rectangular weighting: leakage bias not bounded by the record)". A claim that is already `withheld`,
`not_assessed` or `not_applicable` stays as it is. Nothing else changes: the residual check still withholds a line
with a local excess.

**Why all four claims and not only the two intervals.** Each is a function of the same biased estimate.
- `amplitude_interval`, `phase_interval`: the bias shifts the centre (section 2; measured in U28).
- `presence`: a bias of several standard deviations at an empty probe is a false detection (round-4 D-3:
  false-alarm rate 0.26 at 16 bins from a 40 dB neighbour with rectangular weights, nominal 0.005).
- `non_detection`: the limit A₉₀ assumes a central law without bias; a neighbour in antiphase lowers the detection
  probability of a line at the limit below 0.9.

**Why hann stays as in revision 2.** Conclusion 2 of section 2: beyond the main lobe the bias that passes the check
is at most about a quarter of a standard deviation and falls as Δ⁻³; E-G2 measured 0.051 at 0.19 sd.

**Why `conditional` and not `withheld`.** In clean noise the rectangular estimate is exact and its intervals were
nominal in E-G2 (S06 to S08, S12 to S14, M19 to M21: 215 misses in 4275). The claim is valid when the condition holds;
the record cannot verify the condition. That is the meaning of `conditional` (C20), and the same treatment as
N < 512.

**Unknown weighting:** unchanged (`WINDOW_NOT_CHARACTERISED`, everything withheld).

**Constant.** One table, no threshold: the set of weightings whose leakage beyond the main lobe is bounded for the
purpose of this rule, `{hann}`. A new weighting must be characterised (envelope faster than Δ⁻¹ and a bias-at-a₅₀
table as above) before it can be added.

### 3.2 R-2: conditional amplitude claims leave the aggregates (opt-in entry point)

**Rule.** In `aliasing_entry.identify(..., gate_revision=3)`, a line whose claims carry `LEAKAGE_NOT_BOUNDED` or
`NEIGHBOUR_CHECK_NOT_ASSESSED` (N < 512) is **listed and never counted**: it does not enter
`identified_alias_power`, the `below_hz` power, `intended_power`, `identified_image_power` or
`worst_identified_alias`. It appears in `excluded_lines` (or `excluded_image_lines`) with the reason "amplitude claim
conditional on no unmodelled component: listed, not counted (no statement that the line is missing)". Its amplitude
and interval are still reported on the line record, with the claim status `conditional`.

**Why.** E-G2, N = 256: conditional claims missed 0.045 without a neighbour and 0.10 to 0.80 with one; the record
cannot tell the two apart. An aggregate is an unconditional number; a claim whose condition cannot be checked must
not enter it.

**Everything else in the opt-in path is as with `gate_revision=2`**: `below_noise_floor` only for a permitted
non-detection with its limit (so with rectangular weights or N < 512 no line is reported as below the noise floor);
image lines in their own aggregate; phase reported where the claim is not withheld.

## 4. Name and interface

- The correction is called **revision 2.1** in documents. In code it is the integer **`revision=3`**
  (`line_gate.evaluate(m, noise=…, revision=3)`; `gate_revision=3` in the entry point). Reason: the revision is an
  integer everywhere it is stored and checked (`gate.revision` in every record, `_check_revision`, the report
  consumers); a float 2.1 would need a type change in those places and invites equality tests on floats. The record
  carries `gate: {"id": "line-claims", "revision": 3, "label": "2.1", "base_revision": 2}`.
- Construction: the revision-3 record is the revision-2 record of the same measurement with the statuses restricted.
  "Never less restrictive than revision 2" (and therefore than revision 1) holds by construction and is tested.
- Defaults: `evaluate(..., revision=1)` and `gate_revision=1` stay the defaults. Revision 1 and revision 2 outputs
  are unchanged byte for byte.

## 5. What the correction does NOT fix

1. **An unmodelled component inside the hann main lobe (closer than 2 bins) that is too weak for the residual
   check.** Bias at a₅₀: 3.9 sd at 1 bin, 1.4 sd at 1.5 bins (predicted miss 0.64 and 0.17). No record-internal test
   separates two components inside one resolution cell. A hann claim stated by revision 2.1 is therefore a statement
   about **the content of the line's resolution cell (±2 bins)**, and the record says so (`scope`). This is a limit of
   the measurement, stated, not removed. E-G3 samples it as a declared out-of-scope population.
2. **The power of the residual check is still not calibrated.** a₅₀ is a deterministic descriptor, not a power.
3. **Hann beyond the main lobe is bounded, not exact:** a predicted miss rate up to about 0.054 against 0.050 for
   the worst neighbour that passes the check.
4. **A very strong far component under hann** (more than about 100 dB above the line, outside the local band) is
   left to the global model check, which labels the interval "model incomplete" and does not withhold it.
5. **N < 512:** unchanged in the gate (`conditional`); R-2 only keeps those claims out of the aggregates.
6. **Rectangular weights are not made usable for unconditional claims.** The alternative (a declared worst-case
   content (d, q) with a bias budget, round-4 R6) is not implemented. Integer-spaced (coherent) designs, where
   rectangular leakage vanishes, get no exemption.
7. **Claims that are `conditional` for another reason** (no noise reference: "conditional on white noise") stay in
   the aggregates as in revisions 1 and 2. Whether they should leave too is a question for the reviewer (section 7).
8. Phase threshold, anisotropy bound, coloured noise, the calibration of A₉₀, the residual-noise mode: as in
   revision 2 (review package section 6).
9. The four lab cases and the Stage C test that a switch-over changes are not re-specified here.

## 6. Tests required (after the code)

`tests/analytic/test_line_gate_revision_2_1.py`: the leakage table and a₅₀ recomputed; R-1 on both sides (hann and
rectangular; each claim; withheld and not-applicable claims untouched; unknown weighting); R-2 on both sides
(N = 511 and 512; hann and rectangular; each aggregate); revision 3 never less restrictive than revision 2 or 1;
revision 1 and 2 records unchanged; default entry-point output unchanged against the frozen copy; no claim of
absence; at least 6 mutations.

## 7. Questions for the reviewer

1. Is "a statement about the line's resolution cell" (section 5 item 1) an acceptable scope for a hann claim, or must
   a hann claim also be conditional? The second choice leaves no unconditional claim at all.
2. Should claims conditional on white noise (no reference) also leave the aggregates (section 5 item 7)?
3. Should coherent (integer-spaced) rectangular designs be exempt from R-1 once a declared-content rule exists?

## 8. Validation

A new pre-registered experiment, **E-G3**, registered in `docs/M2_3_GATE_REVISION_2_1_VALIDATION.md` before its
script. E-G2 is not re-run and its verdict stands.
