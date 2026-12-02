# M2.3 Stage B: evidence for review (checkpoint 17 §4)

**Status:** implemented, **candidate**. Configuration 8.0.0 is not promoted, and the default stays 4.0.0. This report
presents measurements and the pre-registered criteria as evaluated. It is not an acceptance decision: that belongs to
independent review and the owner.

## 1. Provenance

| Step | Commit | Note |
|---|---|---|
| Pre-registration | `57e74c7` | contract C19; configuration 8.0.0 values; criteria SB-1…SB-11; study ST-1…ST-6; eleven mutations; seed rule |
| Amendment 1 | `80b8cb2` | before any evaluation. The resolution measure becomes the largest canonical correlation. Seeds, thresholds and the study are unchanged |
| Implementation freeze | `32dbceb` | clean tree. `analysis/lines.py` (`spectrum.lines` revision 1); `measurement-config-8.0.0.json` (SHA-256 `de1e0b06…`); LAB-LINE-001…005, N01; `tests/analytic/test_lines.py` |
| Study (run once) | results `d1f104d` | `scripts/m2_3/stage_b_statistics.py` on the clean freeze; seed root 1716288729057577909, derived from `57e74c7`; 122.9 s |
| SB-3 / SB-4 reference test | `b21918a`, `25475f1` | after the M2.6 round-3 merge `0ddbf39` |
| Full regression | `75954cb` | 2077 passed, 1 xfailed; validate-lab 152/152 PASS (`results/checkpoint17/full_regression_75954cb.txt`) |
| Binding CI | run **46881590286** on `f820fa8` (evidence `5070d4a`) | all three platforms pass; see §3, SB-7. Earlier attempts 46874452029 and 46878161358 failed on two non-Stage-B tests (§3, SB-7) |

`lines.py` and the 8.0.0 configuration have not changed since the freeze. Each later commit adds tests or documents
only.

## 2. What Stage B measures

- **Input:** lines at **known** observed frequencies, given as exact rationals and folded by Stage A.
- **Estimator:** weighted least squares with cosine-phase regressors, exact phase reduction, rectangular or hann
  weights.
- **Covariance:** sandwich form.
- **Noise:** from a noise reference, or from the residual with the exact denominator d and the Satterthwaite ν.
- **Detection:** unknown-phase F(k, ν) statistic with a union bound. This is evidence, not a verdict.
- **Resolution:** pairs whose canonical correlation exceeds 0.9 are reported and their detection withheld.
- **Model check:** against a noise reference.
- **Output:** measurements only. Verdicts exist only in the LAB-LINE cases.

## 3. Criteria as evaluated

| ID | Criterion (pre-registered) | Outcome | Evidence |
|---|---|---|---|
| SB-1 | coherent lines recovered within 10⁻¹²·\|c\| + 10⁻¹⁴·max\|c\| | **met** | `test_lines.py`; LAB-LINE-001: worst deviation 1.4 × 10⁻⁵ of the per-check tolerance |
| SB-2 | non-coherent lines (spacing ≥ 2 bins) within 10⁻¹¹·κ·max\|c\| | **met** | `test_lines.py`; LAB-LINE-002: worst 2.6 × 10⁻⁷ of tolerance; LAB-LINE-003 (60 folded harmonics against the DFT): worst 2.4 × 10⁻⁵ |
| SB-3 | Σ equals the M2.6 reference within 10⁻⁹ relative (Frobenius), every study family | **met** | LAB-LINE-R01: 4.4 × 10⁻¹⁶ (A), 2.2 × 10⁻¹⁵ (B–E); identical coefficient layout |
| SB-4 | d and ν equal brute force N × N within 10⁻⁹, and the M2.6 `effective_dof` | **met** | `test_lines.py` (brute force); LAB-LINE-R02: relative difference 0 for families A–E |
| SB-5 | (a) flagging exactly the pairs with design ρ > 0.9 over the spacing grid; (b) every error code with its precedence | **met** | `test_lines.py` grid and origin invariance; LAB-LINE-004, N01. LAB-LINE-R03: canonical ρ equals the reference's within 10⁻¹⁶ |
| SB-6 | each of the 11 mutations detected by a named test | **met, 11/11** | `test_mutation_1…11` in `test_lines.py`, all deterministic counterexamples |
| SB-7 | binding CI passes on the three platforms, including every LAB-LINE case; comparator compatible | **met** | Run 46881590286 on `f820fa8`. On Linux x64, macOS ARM64 and Windows x64 (CPython 3.13.17): 2077 passed, 1 xfailed; validate-lab 152/152 PASS. Comparator compatible: 1402 checks, case verdicts identical, largest spread 0.0111 of a check's tolerance; no LAB-LINE check is among the 25 largest. The first two attempts failed on two tests outside Stage B: the r2 baseline hash under CRLF on Windows, and the guard's niceness on macOS. Both are fixed with regression tests (`fb72618`, `745f0de`). Every LAB-LINE case passed on every platform in all three runs. Their evidence is kept (`ci-evidence/run-46874452029-…`, `run-46878161358-…`) |
| SB-8 | no regression: the 146 existing cases unchanged; 1.0.0–7.0.0 byte-identical; default 4.0.0; frozen M2.2 sources unchanged; r2 baseline tests pass | **met** | Full regression on `75954cb` and binding run 46881590286. The CI steps for configuration equivalence (1.0.0, 5.0.0) and for the accepted M2.1 baseline regression pass on all platforms. `config verify` is OK everywhere, with default 4.0.0. LAB-BL22R2-001…005 and LAB-BL22-* pass |
| SB-9 | no verdict in `lines.py`; no import of `runner` or `reference` | **met** | AST and recursive-key tests in `test_lines.py`; `test_reference_independence.py` |
| SB-10 | N = 65 536, 64 lines, hann, single thread: median of 5 ≤ 5 s | **met**: 1.75 s | `statistics.json` (1.73, 1.65, 1.75, 1.77, 2.15 s) |
| SB-11 | every statistical criterion of §4 | **met** | below |

### Statistical study (§4; run once, n as pre-registered)

| ID | Criterion | Result |
|---|---|---|
| ST-1 | variance of z for each of 40 coefficients within the χ² interval (α = 0.001/40) | all 40 within [0.872, 1.139]; observed ratios 0.931–1.057 |
| ST-2 | coverage of the 95 % amplitude interval, 21 lines (σ̂ estimated), CP interval at α = 0.001/21 contains 0.95 | all 21; observed 0.9400–0.9595 |
| ST-3 | family-wise false alarm, amplitudes 0, n = 4000; CP upper bound ≤ 0.02 | A 0.0060 (bound 0.0108); B 0.0090 (0.0146); C 0.0095 (0.0152); E (residual noise) 0.0095 (0.0152) |
| ST-4 | detection probability at theoretical Pd 0.5 and 0.9 | 0.484 (CP [0.445, 0.523]); 0.9035 ([0.879, 0.925]) |
| ST-5 | model-check false flag, n = 4000; CP upper ≤ 0.005 | B 0.0005 (0.0028); C 0.00075 (0.0033) |
| ST-6 | model-check power against one unmodelled line at σ; CP lower ≥ 0.95 | 2000/2000 (lower bound 0.9966) |

## 4. Measurements separate from verdicts

- `LineMeasurement.summary()` states "measurement only: no acceptance verdict (contract C19)". The SB-9 test searches
  every key and value for a verdict.
- `detected` is `None` for unresolved lines, so a detection is never stated for a pair that cannot be separated.

## 5. Limitations and open items

1. **ν is a two-moment approximation.** M2.6 round 3 quantified it: quantile errors ≤ 5.5 × 10⁻³ at N = 64 and
   ≤ 10⁻⁷ at N = 16 384. For hann weighting the estimate and the residual are dependent, so the t and F(k, ν)
   statistics are approximate in the residual-noise mode. An exact construction exists (projection on [X, WX]) and is
   open for a later revision.
2. **White noise only.** Under coloured noise the covariance is wrong in proportion to PSD(line)/mean PSD (M2.6 round
   3). A per-frequency reference spectrum is future work.
3. **Residual-based σ̂.** Adopted for the evaluation layer only for a complete model, white noise, a well-conditioned
   design and N − 2p ≥ 50. `lines.py` revision 1 records the noise source, d and ν, and leaves this rule to the lab
   cases and the gate.
4. **Window.** The hann default is provisional. The M2.6 window comparison is evidence for the open item; nothing is
   decided.
5. **Low SNR.** Lines with |c|/u < 3 are flagged `low_snr`; the delta-method interval is not corrected. The exact Rice
   inversion exists in the reference only.
6. **Where the study ran.** The study ran once, in the development container (CPython 3.13.18, a non-reference patch;
   NumPy 2.5.3, SciPy 1.18.1). CI runs the tests and lab cases on the three platforms, not the study.
7. **SB-3 reference.** The SB-3 reference (`reference/estimators.py`, M2.6 round 3) is new. The integrating session
   checked it: its tests pass and its scripts reproduce. It has not yet been reviewed independently.
8. **Fixture seeds.** LAB-LINE-004 and LAB-LINE-005 draw their fixtures with `[20261202, 4]` and `[20261202, 3]`.
   20261202 is a spent M2.4 round-2 root; here it serves as a fixed fixture generator, not as statistical evidence. The study used its own pre-registered root.
9. **Integration.** No CLI command uses `lines.py`. Wiring it into commands belongs to later stages and needs
   configuration promotion.

## 6. Not done (by instruction)

- 8.0.0 is not promoted.
- No main merge, tag or product integration.
- Stage C (R15 steps 3–12) has not started.
