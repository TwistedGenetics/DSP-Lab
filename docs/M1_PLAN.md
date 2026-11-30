# M1 plan and inventory — `development/m1-core`

Status: implementation plan for milestone M1 only. Written before code, per `CLAUDE.md`.
Owner approval is still required for every acceptance threshold referenced here; nothing in
this plan promotes a baseline or claims certification.

## 1. Document inventory (read in full before coding)

| Document | What M1 takes from it |
|---|---|
| `AGENTS.md` | Rules 1–10. In M1 especially: rule 5 (stable ID, units, stimulus, reference, tolerance, provenance, explicit PASS/FAIL/SKIP/ERROR; missing data never passes), rule 6 (independent reference code, known-defect tests), rule 7 (no invented claims), rule 8 (small commits, no binaries/samples in Git). |
| `CLAUDE.md` | Plan + inventory first; M1 only; Python with pinned dependencies and pytest; independent analytic fixtures; record commands, versions, commit IDs, artifacts, limitations; no other repository touched. |
| `README.md` | Status (spec only), Python/NumPy/SciPy analysis, Mac arm64 + Windows x64 priority, validate the lab before products. |
| `docs/MASTER_SPECIFICATION.md` | Layout `src/dsp_lab/{signals,analysis,reference,runner,reporting,adapters}`, `tests/{analytic,negative,integration}`; metric record fields; JSON with explicit non-finite status; CLI-first with proposed command names (`validate-lab`, `analyse`, `report`, …). |
| `docs/MEASUREMENT_MATHEMATICS.md` | All formulas implemented in M1 (RMS, sample peak, dBFS conventions, FFT scaling, coherent gain, ENBW, PSD normalisation, THD, THD+N, cents, latency). Self-test fixture list and negative-test list. |
| `docs/DSP_TESTING_STANDARDS.md` | Test IDs DSP-005/006/010/012/015 (and FFT groundwork for DSP-001). SKIP-with-reason semantics. Fast smoke subset concept. |
| `docs/ACCEPTANCE_CRITERIA.md` | Draft targets (±0.01 dB gain, ±0.1 cent tuning, zero-sample latency discrepancy, −90 dBc clean oscillator, zero invalid samples). Used **only** as the draft policy in negative discrimination fixtures, labelled `acceptance-draft-0.1 (owner approval required)`. Missing/erroneous measurement ⇒ ERROR. |
| `docs/IMPLEMENTATION_ROADMAP.md` | M1 scope and exit criteria: fresh install + reproducible self-tests on Mac/Windows, JSON report, non-zero failure status. M2+ explicitly out of scope. |
| `docs/VALIDATION_PROTOCOL.md` | Report schema minimum (test ID, lab commit, environment, stimulus, settings, actual/expected, unit, tolerance, reference, verdict, artifact hash, reproduction command, limitations); CI propagates non-zero exit. |
| `docs/PLUGIN_INTEGRATION.md` | Not implemented in M1 (adapters are M3+). Read for the render-output contract (fail on malformed output, no silent truncation), which M1 applies to file inputs. |
| `docs/RESEARCH_LIBRARY.md` | Sources cited per algorithm in the completion report (J.O. Smith SASP; SciPy/NumPy docs). No licensed code or text copied. |
| `docs/CHANGELOG.md` | Gets an "Unreleased — M1 (pending review)" entry. |

## 2. M1 scope → deliverables

| User requirement | Module(s) | Stable lab test IDs |
|---|---|---|
| 1. Mathematical test signal generation | `signals/generators.py`, `signals/defects.py` | exercised by every case |
| 2. Independent FFT and spectral analysis | `analysis/spectrum.py`; reference `reference/analytic.py` (direct DFT, closed-form Dirichlet, cosine-sum window sums) | `LAB-FFT-*` |
| 3. RMS and peak | `analysis/levels.py` | `LAB-LVL-*` |
| 4. Frequency and pitch | `analysis/frequency.py` | `LAB-FRQ-*` |
| 5. THD and THD+N | `analysis/distortion.py` | `LAB-THD-*` |
| 6. Processing latency | `analysis/latency.py` | `LAB-LAT-*` |
| 7. Analytic reference tests | `runner/cases.py` (registry), `tests/analytic/` | all non-`N` IDs |
| 8. Negative tests (defective signals) | `signals/defects.py`, `runner/cases.py`, `tests/negative/` (also deliberately defective *analyzers*) | `LAB-*-Nxx` |
| 9. JSON and HTML reports | `reporting/`, `schemas/dsp-lab-report.schema.json` | schema validated in `tests/integration/` |
| 10. Reproducible install | `pyproject.toml`, `requirements/*.lock.txt`, `scripts/bootstrap.*`, `.github/workflows/m1-ci.yml` | CI matrix macOS-14 (arm64), Windows x64, Linux x64 |

## 3. Independence of references

* `dsp_lab.reference` never imports `dsp_lab.analysis`. A test in `tests/analytic/test_reference_independence.py` enforces this by parsing imports.
* Expected values come from closed forms (finite-length sine mean square via Dirichlet sums, harmonic RSS ratios, cosine-sum window sums, construction-known delays) or from an independent direct DFT summation — never from running the analyzer under test.
* Windows are additionally cross-checked against `scipy.signal.windows` (a separate implementation).
* Each analyzer is also run in deliberately broken form (mutation tests) to prove the reference tests would catch scaling, window, estimator and off-by-one defects.

## 4. Verdict and exit semantics

* Case verdicts: `PASS`, `FAIL`, `SKIP` (with reason; never counted as pass for mandatory cases), `ERROR` (exception, invalid input, non-finite or missing data, invalid threshold).
* For negative fixtures the *lab* check passes only when the analyzer reports the defect: either the expected `ERROR` code, or the correct defect magnitude **and** a `FAIL` from the draft policy.
* CLI exit codes: `0` all mandatory results PASS; `1` at least one FAIL and no ERROR; `2` at least one ERROR (also invalid input / usage). A mandatory SKIP yields `1`.

## 5. Out of scope for M1 (not started)

Transfer/phase/group delay, IMD, aliasing analyzer, stereo, dynamics, decay, true peak, loudness, adapters (direct, compiled, hardware), baselines, dashboards, Paula's Revenge or any other product repository.
