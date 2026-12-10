# M2.4 E-T2 (package P2): root replacement after deviation D-1 (round 16, reviewer direction R-D1)

| Item | Value |
|---|---|
| Authority | Round 16 CP2 direction s2 (`docs/governance/reviews/2026-12-10_22_…`, SHA-256 `d10de40b…`; `CP2_DECISIONS_R16.md` R-D1) |
| Amends | `docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md` s4.3 (stage roots only) and the execution output path of `docs/M2_4_E_T2_PREREGISTRATION_P2.md` s7 |
| Deviation record | `docs/M2_4_E_T2_PREREGISTRATION_P2.md` s10.3, preserved unchanged |
| Frozen part | sections 1 to 6 of this file (from the line "## 1. " up to, not including, the line "## 7. ") |
| Execution | needs the reviewer's verification of the revised freeze record, then an owner decision naming E-T2 **and** that freeze record's SHA-256 (OWNER-031 P5a) |

## 1. Scope (the only change)

- The two registered E-T2 stage roots are **retired** and replaced by two independent roots (s2 to s4).
- **Unchanged:** registration sections 1-12 except the two stage roots of s4.3 (frozen SHA-256 after CRLF → LF
  `d3f4e5802c202c095fc34a151be31a3140f8fe7c37d09f10828f205b58daa158`); the P2 revision's sections 1-9 (frozen SHA-256
  `afe65c2a5f291160…`, full value in both freeze records). That keeps, exactly as selected under C9: the P2
  methodology, hypotheses, multiplicity controls and error bounds, power, acceptance and rejection criteria, sizes
  (2000 and 4000 per family), bands, the per-family cap 18, the stream construction (R2-4), the configuration 8.0.0
  and the harness sources.
- The statistical design is **not** altered in response to the accidental run. Nothing from that run was seen.
- The output directory becomes `results/m2.4/e_t2_d1/`, so the superseded freeze record at
  `results/m2.4/e_t2/freeze_record.json` stays byte-identical in place.

## 2. Retired roots

| Root | Registered as | Why retired |
|---|---|---|
| 583969405450107196 | stage 1 (label "DSP-LAB M2.4 round 13 E-T2 tail calibration stage 1 (exploratory; never evidence for AC-RS-7)") | **exposed:** five of its six family streams were drawn by the D-1 mutant run; output deleted unread |
| 1733417345344713010 | stage 2 (label "… stage 2 …") | registered as the pair of the exposed root; never drawn. Retired with it so the formal experiment uses no root of the exposed registration |

Retired roots are never drawn again, for any purpose. The script refuses them in every mode. The throwaway test root
1511315349492644234 is unchanged: it was never registered for evidence.

## 3. Replacement procedure (documented, non-selective)

1. The replacement labels (s4) are fixed in this text and committed **before** their roots are computed.
2. Each root is computed once with the harness's own rule: root = int(SHA-256(label)[:16 hex], 16) mod 2⁶³.
3. **Collision rule (deterministic, outcome-free):** if a computed root is a spent, reserved, retired or test root
   of the harness, or occurs as a number anywhere in the repository's tracked text, the suffix " (collision k)" is
   appended to its label for k = 1, 2, … in that order, and the root recomputed; the first root that collides with
   nothing is used. The suffixes used, if any, are recorded in s4.
4. No random number is drawn from any candidate or replacement root before the authorised run. No root is
   discarded for any reason other than rule 3.

## 4. Replacement labels and roots

- Stage 1: "DSP-LAB M2.4 round 16 E-T2 P2 tail calibration stage 1, D-1 replacement (exploratory; never evidence for
  AC-RS-7)" → **909210084152639390**;
- Stage 2: "DSP-LAB M2.4 round 16 E-T2 P2 tail calibration stage 2, D-1 replacement (exploratory; never evidence for
  AC-RS-7)" → **6826032830462266669**.
- Computed once by `scripts/m2_4/e_t2_d1_roots.py` against the tree of the label commit `10ba87d`: no collision, so
  no suffix was used. Neither root occurs in that tree, nor among the harness's spent, reserved, retired or test roots.

From the commit that records them, the two replacement roots are reserved for E-T2 and may be used for nothing else;
after the run they are spent.

## 5. Stream protection

- **Script layer** (`scripts/m2_4/e_t2_p2.py`): retired roots are refused in every mode. A registered, retired or
  reserved root is never drawn while pytest is loaded or while `DSP_LAB_PROTECT_EXPERIMENT_STREAMS` is set, whatever
  other check a mutant removes; the refusal comes before `SeedSequence` is built.
- **Test-suite layer** (`tests/conftest.py`, independent of the scripts): for the whole test session,
  `numpy.random.SeedSequence` and `numpy.random.default_rng` refuse every protected root, and the environment
  variable above is set for child processes.
- **Authorisation layer:** the run's owner decision must name E-T2 and the SHA-256 (CRLF → LF) of the freeze record
  it authorises. A decision that names E-T2 without that hash, such as OWNER-031, is refused.

## 6. Execution

`nice -n 10 env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/m2_4/e_t2_p2.py --run
--authorisation OWNER-NNN` on a clean tree at or after the freeze commit, where OWNER-NNN is the owner's decision
naming E-T2 and the verified freeze record's SHA-256. The freeze record and the output are in
`results/m2.4/e_t2_d1/` instead of `results/m2.4/e_t2/`. Everything else is as in the P2 revision s7.

## 7. Freeze record and verification (not part of the frozen text)

*Entered when they exist.*
