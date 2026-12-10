# M2.5 binding statistical evaluation: instructions for the integration authority

**Who runs this: the integration authority only, once, after this branch is merged and Revision 4 of
`docs/M2_5_PREREGISTRATION.md` has been independently reviewed.** The workstream agent has not run any binding
experiment and has not used a reserved root. Authority: OWNER-025, OWNER-027.

Scope: criteria **A3 (a, b, c)** and **A4 (b, c)**. A5(b), A6, A7, A8, A9, A10(b, c) are UNEVALUATED (Revision 4,
R4-6). **A8 is the pre-registered gate of the statistical step and is not evaluated**: every outcome below carries
the qualifier "A8 gate unevaluated" and cannot by itself support acceptance of M2.5 (R4-7). Deciding to run A3 and
A4 before A8 exists is part of your decision.

Environment: CPython 3.13, NumPy 2.5.3, SciPy 1.18.1, `PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1`.
Below, `PY` is that interpreter with that environment, run from the repository root.

## 1. Before the freeze (nothing reserved is touched)

```
PY -m pytest tests/analytic/test_m2_5_binding_harness.py tests/analytic/test_m2_5_production_increment_1.py \
   tests/analytic/test_m2_5_production_increment_2.py tests/analytic/test_reference_independence.py -q
PY -m dsp_lab validate-lab --out-dir <scratch>          # A10(a) with the full regression suite of the CI
```

Re-check the roots of R4-8 against any root registered since (in particular the M2.4 held-out roots, which are
derived from that workstream's freeze commit and were not known to this branch). A collision means a new label and
a new reviewed revision, not a run.

## 2. Freeze (once; clean committed tree)

```
PY scripts/m2_5/binding_evaluation.py --freeze
git add results/m2.5/binding/freeze_record.json && git commit      # the record must be committed: binding needs a clean tree
```

The record holds the SHA-256 (after CRLF → LF) of the pre-registration, the fixture resolution, the harness, the
analysis, fixture and reference modules, the lab cases and configuration 8.0.0. Any later change to one of those
files makes every binding command refuse. A second `--freeze` is refused.

## 3. Binding runs (each once, in this order)

```
PY scripts/m2_5/binding_evaluation.py --criterion A3 --phase calibration --binding [--jobs 2]
PY scripts/m2_5/binding_evaluation.py --criterion A3 --phase held-out    --binding [--jobs 2]
PY scripts/m2_5/binding_evaluation.py --criterion A4 --phase calibration --binding [--jobs 2]
PY scripts/m2_5/binding_evaluation.py --criterion A4 --phase held-out    --binding [--jobs 2]
```

Commit each result file before the next command (the tree must be clean). `--jobs` changes the run time only:
each family draws from its own child of `SeedSequence(root)`, so the result is the same for any number of workers.

Each command first re-runs the deterministic criteria (LAB-NL-001…006, about 30 s). If one does not pass, no
population is generated, the record says `STOPPED`, and the reserved root is not used.

The harness refuses (exit code 2, nothing drawn, nothing written): a dirty tree; a missing or mismatching freeze
record; `--reduced-n`, `--time-budget-s`, `--label`, `--root`, `--out-dir`; a root recorded as spent; an existing
result file; a held-out run without its calibration result; a criterion that is not runnable.

## 4. Expected run time (measured in the rehearsals, one worker, a machine shared by four sessions)

| Run | Captures | Measured | Estimate for one binding run |
|---|---|---|---|
| A4, one phase | 32 000 (N ≤ 4096) | **1140 s at full size** (rehearsal 1) | about 20 min |
| A3, one phase | 48 000 (half of them N = 2¹⁶, K up to 41) | 476 s at n = 100 per family (rehearsal 2), of which 26 s is the deterministic gate | about 9000 s = **2.5 h** (about 1.3 h with `--jobs 2` on two free cores) |

Total for the four runs: about 5.7 h with one worker. The A3 figure is an extrapolation (×20 from n = 100), not a
measurement at full size: the full-size A3 rehearsal was not run, because its predicted time was far above the
20-minute limit set for this round. If a binding run is interrupted before it writes its record, no outcome
exists; the population is a deterministic function of the root, so a restart reproduces it exactly. Record the
interruption in the round report.

**Round 11 (OWNER-029), before any binding run.** (1) Revision 5 of the pre-registration changes the A3(b)
statistic (R5-2: `t_cross`, the cross-capture standardised t; the `t` of R4-5 and `sd_standardised_error` are
reported and not judged). It must be independently reviewed before `--freeze`; the design note, the exploratory
validation (E-A3R5: VALIDATED, never evidence) and the open questions are in `docs/M2_5_A3_REVISION_5.md`.
(2) Measured cost of one A3 phase unit on the shared machine (load average about 3 on 2 CPUs): 10.4 s, i.e.
**5.8 h per A3 phase with one worker** (11.6 h for both phases); the 2.5 h of the table below is the less loaded
rehearsal figure. Run A3 on an otherwise idle machine with `--jobs 2`.

## 5. Outputs

`results/m2.5/binding/freeze_record.json`, `A3_calibration.json`, `A3_held-out.json`, `A4_calibration.json`,
`A4_held-out.json`. Each result holds: mode and evidence class, the root and its label, the commit, the freeze
record hash, the deterministic gate, per family the counts (covered, valid, claimed, low-SNR flags, errors by
code), the acceptance region applied, t for A3(b), the verdict per part, the overall `outcome`, the qualifier, and
timings. Exit code 0 = PASS, 1 = FAIL or STOPPED, 2 = refused, 3 = aborted (a worker died or a unit raised), 4 = crashed or INCOMPLETE (reviewer C10, round 16; until then 1). Only 0 and 1 are complete evaluations; see `docs/M2_5_EXIT_CODE_4_R16.md`.

## 6. What each outcome means

- **Calibration PASS or FAIL.** A feasibility result, archived. It tunes nothing: every threshold is fixed and the
  frozen hashes prevent a change. A calibration FAIL does not forbid the held-out run; it predicts its result. If
  you stop there, the held-out root stays reserved and unused.
- **Held-out PASS** (every family of every part): the criterion is met on new data, **qualified** by the
  unevaluated A8 gate.
- **Held-out FAIL**: the criterion failed. It stays failed. No re-run on the held-out root, no change of rule
  after the fact; a corrected method or criterion is a new reviewed pre-registration with new roots.
- **A3 parts.** (a) coverage of the reported `p_harmonic_interval` in each of 18 families: 1870–1928 of 2000.
  (b) |t| ≤ 3.2 of the standardised error in each of the 18. (c) at most 124 `valid` claims of 2000 in each of 6
  null families.
- **A4 parts.** (b) coverage of the `amplitude_interval` of the product 2f₁ − f₂ in each of 12 families:
  1871–1927 of 2000. (c) claims by the adopted threshold at four injected levels: 356–445, 944–1056, 1555–1644,
  1875–1924 of 2000.
- A failure here is a statement about the **measurement** (an interval, a validity decision, a threshold). It
  never says that a device distorts too much: distortion is a measured property.

## 7. Rehearsals (not evidence)

| Rehearsal | Root (label) | Size | Outcome | File |
|---|---|---|---|---|
| 1 | 5349649809043244092 ("… rehearsal 1 full size …") | A4, n = 2000 per family | PASS: coverage 1885–1912 of 2000 (region 1871–1927); claims 403, 1013, 1621, 1896 | `results/m2.5/rehearsal/A4_rehearsal_5349649809043244092.json` |
| 2 | 5808521719385462726 ("… rehearsal 2 reduced …") | A3, n = 100 per family (reduced) | PASS at n = 100: coverage 93–99 of 100 (region 87–100); \|t\| ≤ 2.77; null `valid` 4–11 of 100 (limit 11) | `results/m2.5/rehearsal/A3_rehearsal_5808521719385462726.json` |

Observations, stated and not acted on: (i) rehearsal 2 has little power (n = 100); it shows that the A3 path
runs, not that A3 will pass. (ii) Its largest |t| values are in the tanh families at SNR 0.1 (−2.17 and −2.77
at n = 100). If that is a real bias of the same standardised size, A3(b) fails at n = 2000; if it is chance, it
does not. Nothing was tuned in response. (iii) One null family reached the limit (11 of 100). (iv) Both roots
are now spent; a further rehearsal needs a new label (`--label`).
