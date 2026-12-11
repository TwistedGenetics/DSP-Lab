# M2.7–M2.10 research index (Workstream F2, round 1)

**Authority.** Independent engineering checkpoint 18 §7 (`docs/governance/reviews/2026-12-02_18_CONTINUED_ACCELERATED_PARALLEL_DEVELOPMENT.txt`): "Where capacity permits, begin bounded research and specification work for M2.7–M2.10. Do not divert resources from the critical production and acceptance path. No M3 production work is authorised."

**Status.** Research and specification only, at low priority on a shared 2-CPU machine. Nothing here is adopted, authorised or pre-registered.
- No code under `src/`, no lab case, no configuration, no change to any existing file.
- Every threshold in the plans is derived, cited, or labelled "provisional engineering setting, to be derived in M2.10".
- Branch `research/m2.7-m2.10-round1`, created from `25efbcf`.

## Plans

| Milestone | Plan | Scope in one line | Verification |
|---|---|---|---|
| M2.7 stereo and multichannel | `docs/M2_7_RESEARCH_PLAN.md` | correlation, mono, inter-channel gain/phase/delay, MIMO crosstalk, M/S, width, coherence | V7-1 |
| M2.8 dynamics and envelopes | `docs/M2_8_RESEARCH_PLAN.md` | static curves (T, R, W, makeup), attack/release crossing conventions, gain trace, linking, overshoot, LF modulation | V8-1 |
| M2.9 reverb and delay | `docs/M2_9_RESEARCH_PLAN.md` | Schroeder EDC, EDT/T20/T30, truncation and noise-floor bias, per-band decay, echo density, stability, delay accuracy, modulation | V9-1 |
| M2.10 measurement uncertainty | `docs/M2_10_RESEARCH_PLAN.md` | GUM budget record, component taxonomy, dof of averaged spectra, H1 random error, detection limits, derived-threshold pattern | V10-1 |

## Verification scripts (each run once on the committed scripts at `c27328d`)

Command: `PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 /tmp/venvt/bin/python scripts/research/m2_7_10/<name>.py` (CPython 3.13, NumPy 2.5.3, SciPy 1.18.1). The scripts do not import `dsp_lab.analysis`. Each run took under 3 s.

| ID | Script → result | Verified here | Seed root |
|---|---|---|---|
| V7-1 | `m2_7_interchannel_coherence.py` → `results/research/m2_7_10/m2_7_interchannel_coherence.json` | exact: ρ of known orthogonal mixtures, M/S powers, mono-sum change, circular-delay ρ and lag (≤ 1e-12). Monte Carlo: coherence bias 1/n_d at γ = 0 (z = −0.08) and first-order bias for γ² > 0; delay-misalignment bias ρ_w(D)², agreement within 0.011, approximate (one cell z = 4.87; plan §2.7) | 6578885290113052349 (spent) |
| V8-1 | `m2_8_compressor_static_curve.py` → `…/m2_8_compressor_static_curve.json` | exact rationals: knee continuity, Hermite-quadratic equivalence, threshold = asymptote intersection, deviation at T = (1/R − 1)W/8, parameter recovery. One-pole conventions: 63.2 % at τ, 10–90 % = τ ln 9, settling τ ln(D/δ) (±1 sample) | none |
| V9-1 | `m2_9_schroeder_edc.py` → `…/m2_9_schroeder_edc.json` | EDC closed form against direct sums (≤ 1.2e-14); EDT = T20 = T30 = T60 on exact exponentials (≤ 5.4e-13); truncation-bias and expected-noise-floor bias tables; double-slope EDT/T20/T30; tail-correction identity (≤ 9.3e-15) | none |
| V10-1 | `m2_10_spectral_random_error.py` → `…/m2_10_spectral_random_error.json` | exact χ² coverage of averaged auto-spectra (0.9507, 0.9503; CP-99 contains 0.95); Welch overlap ν_eff (Hann 50 %, ρ_w = 1/6); H1 first-order random-error formula understates the spread by 2–8 %, and its nominal 95 % intervals cover 0.91–0.95 | 7532007681253041688 (spent) |

**Run record.**
- Development runs were made before the scripts were committed. Their outputs were deleted, and one defect was corrected: cancellation in the V9-1 closed form.
- The committed results come from one run each.
- Three JSON files record `git_worktree_dirty: true`. The only untracked files at that moment were the JSON outputs of the scripts run earlier in the same batch.

## Contract questions raised (for the integration authority; no contract changed)

| # | Question | Plan |
|---|---|---|
| Q7-1, Q7-2 | New entry "channels": index order, ICTD sign, Δφ form, MIMO H[i_out, j_in], M/S scaling (1/2 against 1/√2), crosstalk reference | M2.7 §9 |
| Q7-3 | Reuse `NO_CORRELATION` for zero variance only if its meaning is identical; `MIMO_EXCITATION_SINGULAR` | M2.7 §9 |
| Q7-4 | Suffixes `_db_re_left`, `_db_re_direct`; secondary `correlation_coefficient_uncentred` | M2.7 §9 |
| Q8-1 | New entry "dynamics": stimulus-level coordinates, threshold = asymptote intersection, mandatory time-convention metadata | M2.8 §8 |
| Q8-2 | Prefixed `DYN_*` codes | M2.8 §8 |
| Q9-1 | New entry "decay": EDC normalisation, first-crossing range limits, time-origin rule, field names | M2.9 §8 |
| Q9-2 | Prefixed `DECAY_*` codes | M2.9 §8 |
| Q10-1 | C8 extension or new entry "uncertainty budget": record structure, rule for `budget`, `coverage_validation` | M2.10 §2.3 |
| Q10-2 | C6: ν_eff mandatory for overlapped Welch estimates | M2.10 §2.4 |
| Q10-3 | C9: shared `decision_threshold` and `detection_limit` vocabulary | M2.10 §2.6 |
| Q10-4 | Owner: target accuracies and coverage criteria per profile | M2.10 §3 |

## Cross-milestone findings

- **Uncompensated inter-channel delay reads as decorrelation** (V7-1 B2). This affects M2.7 coherence, M2.9 stereo decay, and any M2.1 Welch coherence with a delay between stimulus and capture channels relative to the segment length.
- **"Threshold" and "attack time" are convention-dependent** (V8-1). Reports need explicit definitions.
- **Decay-time bias from truncation and noise floor is derivable in closed form** (V9-1). The capture-length and PNR rules become derivations, not choices, once the owner supplies a tolerable bias.
- **First-order random-error formulas under-cover at small n_d, and overlapped Welch estimates need ν_eff** (V10-1). This bears on C6, C8 and on deriving the M2.1 coherence and SNR thresholds (LIM-40).

## Sources not confirmed in this round

*Round 16 CP3 update:* the remaining records are confirmed at catalogue level, with what stays unconfirmed, in `M2_7_M2_10_CONTRACTS_R16.md` s2; round 15's seven in `M2_7_M2_10_PROGRESS_R15.md` s2.

Each is marked **Unconfirmed** in its plan:
- ISO 3382-1:2009 clause 6 and Annex A (EDT, regression, noise requirement, onset rule);
- ISO 3382-2;
- IEC 61260-1;
- AES17-2020 (crosstalk);
- the Lundeby et al. (1995) and Chu (1978) procedures (records only);
- Xiang (1995) volume and pages;
- Jot and Chaigne (1991) text;
- McNally (1984) volume and pages;
- Zölzer, *DAFX*, 2nd ed.;
- the Giannoulis–Massberg–Reiss paper text (formula from a secondary source) and its DOI;
- Bendat and Piersol chapter and equation numbers;
- Currie (1968) volume and pages;
- Satterthwaite (1946).

## Effort ranges (elapsed programme time; analogy with M2.1 ≈ 7.3 h and M2.2 ≈ 32 h from git history)

M2.7 8–30 h · M2.8 10–35 h · M2.9 15–45 h · M2.10 30–90 h (staged). These are planning ranges, not commitments or speed claims.
