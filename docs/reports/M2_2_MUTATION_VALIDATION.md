# M2.2 mutation validation (corrective cycle 3)

Review document 12 §8. Stage A (development). Status: **evidence for independent review; not an acceptance claim.**

| Item | Value |
|---|---|
| Analyser | `impulse.secondary-paths` revision 3, configuration **7.0.0** (SHA-256 `c0db2209bba1ad3f3a6518cfc87594f0fdb0b39d503330378bcf1edd9ea26016`) |
| Commit of the run | `2ef878b` (results record the commit) |
| Fixture script | `scripts/m2_2/mutation_fixtures.py` |
| Raw evidence | `results/m2.2/cycle3/mutation_fixtures.json` (every candidate fixture, both analysers, detection counts of c₀…c₃) |
| Deterministic tests | `tests/negative/test_kernel_model_mutation_fixtures.py` (one counterexample per exposed mutation) |
| Reproduce | `PYTHONPATH=src python scripts/m2_2/mutation_fixtures.py --out results/m2.2/cycle3/mutation_fixtures.json`; `pytest tests/negative/test_kernel_model_mutation_fixtures.py` |

## 1. Method

For each of the ten mutations of the model-accuracy term (eight `_mismatch_variant`s of revision 2 plus the two
model-kernel mutations `ignore_W` and `ignore_M`), the script states the mathematical condition under which the defect
is observable (`CONDITIONS`), builds deterministic fixtures in which the condition holds, and checks a pre-registered
expectation with the correct analyser and with the mutant. Ground truth is the device definition (echo delays,
amplitudes, dispersive tap patterns), never an analyser output. Every candidate fixture of the defined set is run and
recorded, not only the exposing one, so that the choice of counterexample is visible. A mutation is **exposed** by a
fixture only when the correct analyser meets the expectation and the mutant violates it.

Expectations: `one_secondary` (exactly one reported secondary arrival, within 1.5 samples of the truth, trusted);
`detected` / `detected_last` (a trusted secondary arrival within the tolerance of the (last) true delay);
`no_trusted_false` (no trusted secondary arrival farther than the tolerance from every true delay).

## 2. Results (configuration 7.0.0, commit 2ef878b)

| Mutation | Condition (summary) | Fixtures | Correct meets | Exposing | Deterministic counterexample (test) | How the mutant fails |
|---|---|---:|---:|---:|---|---|
| disable | measured, significant mismatch | 28 | 10 | 8 | dispersive 3 taps #0, 5 kHz, σ 1e-4 | the dispersive echo becomes ambiguous (untrusted) |
| underestimate | mismatch large enough that 1/10 no longer covers the fragments | 28 | 10 | 7 | same fixture | same |
| overestimate | genuine weak echo next to an arrival with non-zero mismatch | 40 | 19 | 17 | dispersive #0 + echo 0.005, 60 later, 5 kHz | ten times the term masks the weak echo |
| ignore_amplitude | detected c₀ (composite arrival) | 12 | 11 | **0** | — | — |
| ignore_delay | detected c₁ (asymmetric composite) | 12 | 11 | **0** | — | — |
| ignore_W | strong regularisation (β = 0.1) | 4 | 4 | 4 | β 0.1, echo at 250 | the echo is no longer detected |
| ignore_M | masked bins (deep notch) | 4 | 3 | **0** | — | — |
| sidelobes_as_arrivals | mismatch leakage beyond the main lobe above the noise threshold | 28 | 10 | 7 | dispersive 3 taps #0, 5 kHz | the dispersive echo becomes ambiguous (untrusted) |
| suppress_genuine | genuine echo inside the envelope of a stronger arrival | 3 | 3 | 3 | 2.5 kHz weak echo at 60 | the echo is suppressed |
| promote_ambiguous | ambiguous observation (FIR end taps) | 3 | 3 | 3 | FIR 61 taps, seed 60 | end taps promoted to trusted secondary arrivals |

**Seven of ten mutations are exposed** by deterministic counterexamples; each is a test that fails if the
correct analyser stops meeting its expectation or the mutant stops violating it. The failure mode observed for
`disable`, `underestimate` and `sidelobes_as_arrivals` is the loss of the trusted classification of a dispersive echo
(it becomes ambiguous), not the fragmentation into several secondary arrivals that the stated condition anticipated;
it is recorded as observed.

## 3. Mutations not exposed — specification decision requested

Review document 12 §8: "Where a mutation is functionally redundant or cannot produce a materially distinct outcome,
provide evidence and request a specification decision rather than claiming it was successfully exposed."

**ignore_amplitude, ignore_delay.** In all 12 composite fixtures (gaps 1–2 samples, ratios 0.3/0.5/0.8, 5 and 10 kHz)
the amplitude and delay coefficients c₀ and c₁ of the local mismatch basis are **detected** (above z·se) in every
fixture, so the mutated code path is exercised; yet the mutant's outcome equals the correct analyser's in 11 of 11
fixtures where the correct analyser meets the expectation (the 12th fails for both). The higher-order terms c₂, c₃
and the measured residual bound carry the same envelope: dropping c₀ or c₁ does not change a classification.
Evidence: `results/m2.2/cycle3/mutation_fixtures.json` (rows `ignore_amplitude`, `ignore_delay`; fields
`arrivals_with_detected_c0/c1`). Decision requested: (a) accept the two mutations as functionally redundant at the
classification level (they remain observable in the reported mismatch coefficients), or (b) specify an additional
observable (for example the reported per-arrival mismatch bound) against which they must be exposed.

**ignore_M.** The notch fixtures (3 kHz, Q 2) mask 1–12 of about 12 770 in-band bins, so the model kernel with and
without M differs on fewer than 0.1 % of bins; on them the mutant behaves like the correct analyser (3 of 3 where the
correct analyser meets the expectation; one notch fixture, echo at 700, fails for both). A development probe
(not part of the recorded set) with 4th- and 8th-order Butterworth low-pass main paths at 2–5 kHz masked 21 000–25 000
of 32 769 bins, but the dispersed echoes were not detected by either analyser and neither reported a trusted false
arrival — no materially distinct outcome. With an earlier revision-3 design (classification on the weighted fit's
residual, commit cdda51a) the 3 kHz notch fixture with an echo at 550 exposed `ignore_M`; under the final design it
does not. Decision requested: whether the M-masking of the arrival model must be exposed at the classification level
(then a fixture class with an extensive mask and a detectable arrival needs to be specified) or only at the level of
the reported kernel.

## 4. Statistical panel

No new statistical mutation panel was run in this cycle. The pre-registered statistical mutation criterion MUT-1
(noise reference biased low, paired one-sided exact McNemar, p ≤ 0.01) is kept unchanged in the cycle-3 criteria and
is evaluated in the calibration and held-out phases (see `M2_2_CYCLE3_STATISTICAL_VALIDATION.md`). Prospective
power for further statistical mutation panels: deterministic counterexamples were preferred (review document 12 §8);
a panel would need a pre-registered metric, paired design and multiple-comparison handling, and is not proposed
for the mutations already exposed deterministically.

## 5. Findings recorded as limitations (correct analyser)

- High-SNR dispersive echoes (σ = 1e-6): the correct analyser does not give one trusted secondary arrival for 14 of
  14 dispersive fixtures (the echo is reported as ambiguous); at σ = 1e-4, 4 of 14 fail (the 6- and 8-tap patterns).
- Weak echo after a dispersive echo: not detected by the correct analyser in 21 of 40 overestimate fixtures (10 of 10
  with gain 0.005 at 30 samples, 9 of 10 with gain 0.002 at 60 samples, 2 of 10 with gain 0.002 at 120 samples) —
  the measured-mismatch bound of the dispersive arrival masks it; this is the sensitivity price of the conservative
  term.
- Deep notch (3 kHz, Q 2) with an echo at 700 samples: trusted false arrivals next to the echo (correct analyser).

These are listed in `docs/LIMITATIONS_REGISTER.md` (M2.2 cycle 3).
