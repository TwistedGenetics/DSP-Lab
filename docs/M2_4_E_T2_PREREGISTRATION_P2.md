# M2.4 E-T2, package P2: preregistration revision (round 16, reviewer decision C9)

| | |
|---|---|
| Authority | Round 16 checkpoint 1 direction, C9: "Select P2 for E-T2 to support defensible per-family statements. Complete preregistration and freeze the methodology before requesting execution authorisation"; s4 M2.4: hypotheses, multiplicity controls, global and per-family error bounds, power, frozen configuration and source hashes, exact commands, expected consumption, acceptance and rejection criteria; "Do not execute E-T2 until owner permission is granted" |
| Status | **A revision of an exploratory pre-registration. Not run. Run only after the owner's permission (P5).** Never evidence for AC-RS-7, which stays UNEVALUATED with "count ≤ 9 of 2000" unchanged. No criterion, default, configuration or threshold of the laboratory changes |
| Base | `docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md` sections 1-12 (the registration), frozen at `db82350`, SHA-256 after CRLF → LF `d3f4e5802c202c095fc34a151be31a3140f8fe7c37d09f10828f205b58daa158`, **unchanged**. Everything in it stands except what section 2 below changes |
| Not data-dependent | No E-T2 capture has been drawn. The E-T2 roots (registration s4.3) occur in no result file. P2's figures are exact computations with no random number (`results/research/m2_4/e_t2_final_r15.json`, clean tree `a8d4a83`) |
| Frozen part | Sections 1 to 9 of this file. Their SHA-256 after CRLF → LF (from the line `## 1. ` up to, not including, `## 10. `) is recorded by the freeze record (section 10). The script refuses to run if it differs |

## 1. Decision and scope

- **Package P2** (round 15 comparison, `docs/M2_4_E_T2_FINAL_COMPARISON_R15.md`) is the design: the registered rules
  with the stage-1 threshold 24 in place of 23, plus a per-family cap of 18 and a per-family band L3x, both over the
  6000 captures each family has across the two stages.
- **Placement (registration decision 12.1):** an exploratory experiment, as E-T1 and as the registration's status line
  says. Its PASS is not a binding statement and is not evidence for AC-RS-7.
- **The hann arm (decision 12.3):** kept as registered, with the limit stated in round 14 and repeated in section 9.
  The P2 package includes H1-H3 unchanged.
- **Roots, streams, fixtures, stage sizes, α_T, σ, ν, the configuration (8.0.0) and the per-capture computation:**
  as registered (s4), unchanged.

## 2. Changes to the registration (and only these)

| # | Registration | P2 |
|---|---|---|
| C-1 | T2-A: reject at stage 1 iff K₁ ≥ 23 | reject at stage 1 iff **K₁ ≥ 24**; stage 2 unchanged: reject iff K₁ + K₂ ≥ 52 |
| C-2 | — | **Cap**: a family fails if its trusted captures over both stages (of 6000) are **≥ 18** |
| C-3 | — | **L3x**: a family fails if its captures with q < 0.1 over both stages (of 6000) fall outside **[484, 660]** (identity, integer-delay, single-rate-filter) or **[483, 660]** (noise-only, band-limited, transition-tone) |
| C-4 | — | C-2 and C-3 are evaluated **once, at the end of stage 2, after the integrity check**. They are not evaluated when stage 1 stops the run. They add the outcome "FAIL (family: …)", naming every failing family |
| C-5 | Integrity s5.1 | Two checks are added (missing or inconsistent evidence is never a pass): (a) a capture is trusted by the gate if and only if q < α_T (the definition of s3, checked per capture); (b) in the hann arm, every planned-absent bin has a p-value |
| C-6 | Clarifications 4a-4c (round 14) left open | Adopted as written. **4a:** when stage 1 stops on the level, the law and hann rules are still computed and **reported, labelled descriptive, never judged**. **4b:** FAIL (law) or FAIL (hann) at stage 1 gives no level conclusion, because stage 2 is not drawn (≤ 0.0032 under H0). **4c:** ERROR ends E-T2 with no level conclusion; a repeat needs new roots and a new registration |
| C-7 | "one run of a committed script" (s11) | The script is `scripts/m2_4/e_t2_p2.py`. Freeze, run and resume are as in section 7. Exit codes: 0 completed, 2 refused, 4 crashed or interrupted (no result; resume) |

## 3. Hypotheses

Notation as registered (s3): f ranges over the six R5-3 families; m_f = 31, 31, 31, 49, 46, 47 tests; q = m_f × the
smallest p-value of the capture's tests; trusted ⟺ q < α_T = 0.001; π_f = P(a null capture of family f is trusted);
π_f⁰ the exact design rate (0.000999386 to 0.000999405).

- **H0 (pooled level):** π_f ≤ π_f⁰ for every f. Tested by T2-A.
- **H1 (design alternative):** π_f = 2π_f⁰ for every f.
- **H0_f (per family, P2):** for each f separately:
  - π_f ≤ π_f⁰ (tested by the cap, which has power only against a rate several times α_T);
  - P(q < 0.1) equals its design value (tested by L3 at stage 1 and by L3x over 6000).
- **H0_L (law, rectangular) and H0_H (hann planned-absent law):** as registered (s3).

**The per-family statements P2 supports, and their limits:**
- If no family fails, the record supports this: no family's trusted rate is above about 3 to 4 × α_T (cap power 0.587
  at × 3, 0.926 at × 4).
- It also supports this: no family carries a mis-stated reference ν, planned-fit scale or noise scale of the size that
  doubles its rate (L3x power 0.83 to 1.000; section 5).
- **It is not a test of α_T per family.** That needs about 20 000 captures per family (round 14, option D), which is
  not proposed.

## 4. Multiplicity control and error bounds (H0 true; exact unless stated)

| Part | Size |
|---|---|
| T2-A with the cap, exact joint over both stages | 0.008292 (at stage 1 0.001453) |
| L1-L3, union of the registered bands | 0.001846 |
| H1-H3, union of the registered bands | 0.001323 |
| L3x, the six bands summed | 0.000554 |
| **Global: the probability that any rule rejects** (union bound over the four parts) | **≤ 0.012015** (registered design 0.012505) |

**Per family:** the union of registered L3, the cap and L3x naming that family is 3.67 × 10⁻⁴ (the three 31-test
families) and 3.89 × 10⁻⁴ (the other three). Within this:
- cap alone: 5.59 × 10⁻⁵ and 5.58 × 10⁻⁵;
- L3x: 9.69 × 10⁻⁵ and 8.78 × 10⁻⁵;
- L3: 2.14 × 10⁻⁴ and 2.45 × 10⁻⁴.

**How tight the bound is:** the union bound is close to attained. Round 13's simulation of T2-A with L1-L3 gave
0.0113 against a bound of 0.0112. No further correction is applied. Every rule's size is fixed before any capture.

## 5. Power (exact; `e_t2_final_r15.json`, package P2)

| Alternative | Power |
|---|---|
| All six families' rate × 1.5 | 0.6295 |
| All six families' rate × 2 (H1) | **0.9943** |
| All six × 3 | > 0.99999 |
| One family's rate × 2 / × 3 / × 4 / × 5 (any family) | 0.119 / 0.587 / 0.926 / 0.994 |
| One family: noise scale defect doubling its rate | 1.000 (L3x) |
| One family: planned-fit scale defect (3 families) | 0.992 to 1.000 (L3x) |
| One family: reference ν really 121-131 | **0.831 to 0.890** (L3x; registered 0.19 to 0.26) |
| One family: rare anomaly, 0.1 % of captures always trusted | 0.119 (the cap; no band sees it) |
| Hann: one family's hann trusted rate × 2 / × 3 / × 5 | 0.0037 / 0.027 / 0.244 (H3) |

## 6. Acceptance and rejection criteria (outcomes, evaluated by the script; no human decision between stages)

1. **Stage 1** runs to completion: 12 000 rectangular captures, plus the hann arm on the 6000 captures of noise-only,
   band-limited and transition-tone.
2. Any stage-1 integrity count is not zero → **ERROR**; stop. The integrity counts are those of s5.1 and C-5.
3. **K₁ ≥ 24 → FAIL (level)**; stop. L1-L3 and H1-H3 are reported, descriptive (C-6, 4a).
4. Any of L1 [1024, 1259], L2 [82, 161], L3 (per family), H1 [147, 257], H2 [5, 41] (per planned-absent bin) or
   H3 (≤ 16) rejects → **FAIL (law)**, **FAIL (hann)** or **FAIL (hann and law)**, naming every rule; stop.
5. Otherwise **stage 2** runs to completion: 24 000 rectangular captures. Then:
   - any stage-2 integrity count is not zero → **ERROR**;
   - otherwise these fail rules are collected:
     - **level** if K₁ + K₂ ≥ 52;
     - **family: <names>** for every family with trusted ≥ 18 or q < 0.1 outside its L3x band (6000 captures);
   - outcome **FAIL (level)**, **FAIL (family: …)** or **FAIL (level; family: …)**; **PASS** iff none fails.
6. Nothing stops, extends or repeats a stage.
   - An interrupted stage resumes from its per-family checkpoints, on the same commit, by the same command. The
     streams are fixed, so the result equals an uninterrupted run.
   - A stage is never abandoned because of counts seen. Any abandonment is reported.
7. **Reported, never judged:**
   - per-family stage-1 counts against "≤ 9" (a wording rehearsal of AC-RS-7, never evidence);
   - the lower tail of K₁;
   - the stage-2 counts at q < 0.1 and 0.01;
   - the count of p-values within 10⁻¹² relative of a decision threshold;
   - every per-capture statistic (rectangular q; the hann planned-absent p-values).

## 7. Execution (exact commands)

All on a clean committed tree, with one worker per process, `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1`, and the
pins of `requirements/runtime.lock.txt`: CPython 3.13, NumPy 2.5.3, SciPy 1.18.1. Streams are identical only for
the same NumPy version (LIM-20).

1. **Freeze** (integration authority, once):
   `PYTHONPATH=src python scripts/m2_4/e_t2_p2.py --freeze`. This writes `results/m2.4/e_t2/freeze_record.json`
   with the hashes of:
   - the registration's sections 1-12;
   - this file's sections 1-9;
   - every source the run executes (`binding_evaluation.SOURCES` and the script);
   - the configuration.

   Commit that record. After this, any change to a frozen text or source makes `--run` refuse.
2. **Owner permission (P5):** a row `OWNER-NNN` in `docs/governance/OWNER_DECISIONS.md` that names E-T2. The script
   refuses without it.
3. **Run** (once):
   `nice -n 10 env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/m2_4/e_t2_p2.py --run --authorisation OWNER-NNN`.
   - The script writes `started.json` before the first random number. Then, per stage and family, it writes
     `checkpoints/stage{s}_{f}_{family}.json`, the `_q.npy` and `_manifest.txt`, and `_hann_p.npy` for the hann arm.
     Finally it writes `result.json`.
   - **Resume** after an interruption (exit 4) with the same command on the same commit.
   - A finished run is refused.
4. **After the run:** the integration authority adds the two stage roots to the harness's SPENT_ROOTS (registration
   s11), commits the result directory, and reports the outcome as written in section 6.
- **Rehearsal (tests only; never evidence):** `--rehearsal --label "<throwaway>" --n1 N --n2 N --out-dir <tmp>`. It
  never uses a registered label or directory, and it judges nothing.

## 8. Expected computational consumption

| | Captures (fits) | CPU minutes, one worker, load 1-2 | Load ≈ 4 |
|---|---|---|---|
| Stage 1 (12 000 rectangular + 6000 hann) | 18 000 | 14.1 | about 22 |
| Stage 2 (24 000 rectangular) | 24 000 | 17.5 | about 28 |
| **Under H0** (expected 35 965 rectangular captures) | | **about 32** | **about 50** |
| Under H1 (expected 23 375) | | about 22 | about 34 |

- P2 adds no capture. The cap and L3x use per-capture statistics that are already stored.
- Storage:
  - q, 36 000 × 8 bytes;
  - hann p-values, 6000 × 19 × 8 bytes, about 1.2 MB with the q arrays;
  - the capture manifests (two SHA-256 per capture), about 5.4 MB.
- No GitHub Actions minute is used. The machine is the owner's choice (P5). Local computation on the owner's machines
  needs that approval and Music Production Protection.

## 9. What E-T2 (P2) does not show

- **AC-RS-7.** It shows nothing about AC-RS-7.
- **Per-family level at α_T.** It does not test it (section 3).
- **Other conditions.** It does not cover:
  - coloured noise;
  - a dependent noise reference;
  - frames other than 64 and 96 samples;
  - large m;
  - real converters;
  - the far tail beyond q = 0.001.
- **The hann capture rate at α_T.** It does not check it: H3 has little power. A hann PASS must not be read as
  "hann meets α_T".
- **A pass under any other configuration, NumPy version or source tree.** It shows nothing for these.

## 10. Freeze record and verification (not part of the frozen text)

- Script `scripts/m2_4/e_t2_p2.py` and tests `tests/analytic/test_m2_4_e_t2_p2.py` (M24-ET2P2-01 to 10). Their status
  and the freeze record are entered below when they exist.

### 10.1 Freeze (round 16)

- The sections 1-9 above were committed at `edd7688` together with the script and its tests. On that clean tree
  `python scripts/m2_4/e_t2_p2.py --freeze` wrote `results/m2.4/e_t2/freeze_record.json`
  (file SHA-256 `49b52d08d827dc98ff214cd85eee472352433c41aa421795a1d6be63f4f367d6`).
- The record holds:
  - freeze commit `edd76888e4283b2500c2a3117bd09e6cee737a01`;
  - the registration's sections 1-12 hash `d3f4e580…` (unchanged);
  - this revision's sections 1-9 hash `afe65c2a5f291160…` (full value in the record);
  - the LF-normalised SHA-256 of 14 sources (the 13 of `binding_evaluation.SOURCES`, among them configuration
    8.0.0, plus the script);
  - the configuration 8.0.0 and the environment at the freeze.
- **E-T2 has not been run.** It needs the owner's permission (P5 of `docs/governance/DECISION_SHEET_R16_OWNER.md`),
  recorded as an `OWNER-NNN` row naming E-T2.

### 10.2 Verification (Linux, CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1)

- `tests/analytic/test_m2_4_e_t2_p2.py`: **10 passed**. The tests cover:
  - the thresholds against `e_t2_final_r15.json` and the registration;
  - every outcome path of stages 1 and 2 on synthetic counts;
  - an end-to-end rehearsal on the registration's throwaway test root, n = 2 per family and stage;
  - resumption to an identical result;
  - the refusals;
  - the freeze comparison;
  - the frozen part of this file;
  - checkpoint integrity;
  - the q rule.
- **Seven hand mutations**, each caught: cap 19; the registered threshold 23; a widened L3x band; the q-rule check
  removed; the checkpoint header ignored; 4a's descriptive report dropped; the freeze record not compared.

### 10.3 Deviation D-1 (round 16; for the reviewer)

**What happened.** During the mutation check, the mutant "freeze record not compared" made test M24-ET2P2-07, which
had patched the owner check out, start a **registered-size run in a pytest temporary directory**. It drew from the
**registered stage-1 streams** (root 583969405450107196). It was stopped by hand after about 10 minutes, with five
of the six stage-1 families complete.

**What was done with the output.** The temporary directory was **deleted unread**: no count, statistic or outcome
was printed, opened or kept. Nothing was committed. Stage 2 was not reached.

**What changed in the test.** Test 07 now stops any run at the drawing step, so a bypassed check fails the test
before a registered number is drawn. The same mutant now fails in 3 s.

**What it means (inferred).** The registered streams were used for something other than E-T2, against
registration s4.3 ("may be used for nothing else"). No information from them reached anyone, so the run would not
be data-dependent. **The reviewer decides** whether the registered roots stay, or a new pair of roots is registered
before the run (a one-line revision with a new freeze).

### 10.4 Reviewer decision on D-1 and its remediation (round 16 checkpoint 2)

- The reviewer (direction R-D1) retired the accidentally initiated registered streams and asked for independent
  replacement roots, a revised freeze and stream protection, with the statistical design unchanged. This section 10.3
  is the preserved deviation record.
- Done in `docs/M2_4_E_T2_D1_ROOT_REPLACEMENT.md`: both round-13 stage roots retired; replacement roots
  909210084152639390 and 6826032830462266669 by a non-selective procedure; three protection layers; the revised freeze
  record is `results/m2.4/e_t2_d1/freeze_record.json`. The freeze record of 10.1 is kept byte-identical in place.
  Sections 1-9 above are unchanged (their hash is in both freeze records).
