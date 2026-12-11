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

### 7.1 Sequence (git history)

1. `10ba87d`: procedure and labels committed, roots not yet computed.
2. `917cd0e`: roots computed once by `scripts/m2_4/e_t2_d1_roots.py` against `10ba87d` (no collision) and recorded;
   script, protection layers and tests M24-ET2D1-01 to 07.
3. `67b8591`: clean tree; `PYTHONPATH=src python scripts/m2_4/e_t2_p2.py --freeze` wrote
   `results/m2.4/e_t2_d1/freeze_record.json`, committed next.

### 7.2 Superseded and replacement hashes

| Item | Superseded (round 16 CP1 freeze, `edd7688`) | Replacement (D-1 freeze, `67b8591`) |
|---|---|---|
| Freeze record | `results/m2.4/e_t2/freeze_record.json`, SHA-256 `49b52d08d827dc98ff214cd85eee472352433c41aa421795a1d6be63f4f367d6` (kept byte-identical) | `results/m2.4/e_t2_d1/freeze_record.json`, SHA-256 (LF) `c530bc23fd46976e6ce3abfa7e2ec5902a13551de61876d730506cde10cc5de5` |
| Stage 1 root | 583969405450107196 (retired; exposed by D-1) | 909210084152639390 |
| Stage 2 root | 1733417345344713010 (retired; never drawn) | 6826032830462266669 |
| Registration s1-12 | `d3f4e5802c202c09…` | **same** |
| P2 revision s1-9 | `afe65c2a5f291160db8049cb3a3cd340c9417fd9b3366d15e7f7fb290133a9ff` | **same** |
| D-1 revision s1-6 | — | `3a5c858e8981a8344274430e74c8400f1e64c10092a7972e8200933297c16989` |
| Sources | 14 files (13 harness sources incl. configuration 8.0.0, plus the script) | the same 14 files; only `scripts/m2_4/e_t2_p2.py` changed (roots, protection, authorisation) |

The run's authorisation must name `c530bc23fd46976e6ce3abfa7e2ec5902a13551de61876d730506cde10cc5de5` and E-T2, and is
given only after the reviewer has verified this record (OWNER-031 P5a).

### 7.3 Verification (Linux, CPython 3.13.18, NumPy 2.5.3)

- `tests/analytic/test_m2_4_e_t2_d1.py` (M24-ET2D1-01 to 07) and `tests/analytic/test_m2_4_e_t2_p2.py`
  (M24-ET2P2-01 to 10, test 07 extended for the freeze-bound authorisation): **17 passed**.
- **Eight hand mutations, run with an extra out-of-repository guard on `SeedSequence` that never fired** (no protected
  root was built in any run):

| Mutant | Caught by (besides M24-ET2D1-06, which catches every edit of a frozen source) |
|---|---|
| M1 freeze record not compared (the D-1 mutant) | M24-ET2P2-07 |
| M2 drawing-guard call removed | M24-ET2D1-03 (the suite guard stops the draw) |
| M3 protected-root branch removed | M24-ET2D1-03 |
| M4 freeze hash not required by the authorisation | M24-ET2D1-05, M24-ET2P2-07 |
| M5 retired check removed from the drawing guard | M24-ET2D1-02 |
| M6 stage roots reverted to the retired ones | M24-ET2D1-01, 03, 04; M24-ET2P2-01 |
| M7 rehearsal retired-label refusal removed | equivalent: the root check and the drawing guard still refuse with RETIRED_ROOT |
| M8 suite guard not installed (`tests/conftest.py`) | M24-ET2D1-03, 04, 07 (they check the guard before touching a protected root) |

- **E-T2 has not been run.** No replacement or retired root has drawn a number.

### 7.4 Implementer-side independent verification for the reviewer (round 16 CP3 direction s2, R3-ET2)

Evidence for the reviewer's verification; **not** the reviewer's verification, not an authorisation, and E-T2 was
not run. `scripts/m2_4/e_t2_d1_verify_freeze.py` re-implements the hashing, section slicing and root rule from their
documented definitions and reads git directly; it imports neither the harness nor the E-T2 script (except V2c, in a
guarded child process). Record: `results/m2.4/e_t2_d1_verification/verification_r16_cp3.json` (Linux, CPython
3.13.18, NumPy 2.5.3; history fetched to depth 200, which reaches `edd7688`).

| Direction item | Checks | Result |
|---|---|---|
| Raw freeze-record hash, LF normalisation | V1a–e: LF SHA-256 = `c530bc23…cde5` (the file has no CR, so raw = LF); committed once, never modified; names `67b8591`, an ancestor of HEAD | verified |
| Every frozen source hash against the execution tree | V2a: all 14 identical at `67b8591`, HEAD and the working tree; V2b: the list is exactly the harness's `SOURCES` plus the script; V2d: registration s1–12, P2 s1–9, D-1 s1–6 match | verified at HEAD; to re-run at the execution commit |
| Coverage of what the run executes | **V2c fails (finding F-R16-8, below)**; V2f: every loaded but unfrozen file is byte-identical at `edd7688`, `67b8591` and HEAD | gap, mitigated only procedurally |
| Deterministic derivation of both roots | V3a–e: SHA-256(label)[:16 hex] mod 2⁶³ reproduces 909210084152639390 and 6826032830462266669 from the s4 labels; the script's labels equal the document's; the retired roots derive from the round-13 labels; neither root occurs in `10ba87d`'s tree or among the harness's roots; no collision suffix | verified |
| Labels committed before computation | V4a–c: `10ba87d` (labels, no root anywhere in its tree) → `917cd0e` (roots) → `67b8591` (freeze), each an ancestor of the next | verified (git ancestry) |
| No replacement root drawn | V5a–c: only the freeze record has ever been committed under `results/m2.4/e_t2_d1/`; no workflow invokes the script; no owner decision names the hash. Runtime: the 17 E-T2 tests ran with an **outer guard** (`scripts/m2_4/outer_stream_guard.py`, own root list, layered beneath the suite guard; canary control logged 3 of 3 attempts): 17 passed, 0 guard events | verified for repository records and this run; a draw outside the repository's records cannot be excluded by inspection |
| Three stream-protection layers | V6a–c (static) and the guarded run above | verified |
| No statistical change | V7a–b: registration and P2 hashes identical in both records; only the script's source hash differs. V7c–d (AST, `edd7688` vs `67b8591`): every changed top-level name is a D-1 item (roots, labels, retired set, protection, authorisation, output path, `import os`); sizes, α, bands, caps, `NEAR`, capture statistics and all decision functions unchanged | verified |

**F-R16-8 (verified; pre-existing, not introduced by D-1).** Importing the E-T2 script loads three repository modules
that are not in the frozen source set: `src/dsp_lab/analysis/validation.py`, `src/dsp_lab/config.py`,
`src/dsp_lab/errors.py` (plus four package `__init__.py` files). The frozen sources contain no deferred import of
repository code, so this is the complete set. An edit to any of them before the run would not be refused by the
freeze check. All seven are unchanged since before the CP1 freeze (V2f). Nothing frozen was changed in response.
Options for the reviewer: **(a)** keep this freeze and require V2f to pass at the execution commit (a manual step);
**(b)** add the seven files to `EXTRA_SOURCES` and re-freeze: a new freeze hash and a new verification, with roots,
labels and design unchanged, after which the script itself refuses any edit. Engineering recommendation: (b), because
it makes the protection mechanical; it needs the reviewer's agreement first because it changes frozen material.

### 7.5 Option B re-freeze after F-R16-8 (round 17 direction s2, R4-ET2; E-T2 not run)

The reviewer selected option (b). The roots, labels, registration s1–12, P2 s1–9, these sections 1–6, sizes,
multiplicity, bands, caps and decision rules are unchanged; only the manifest and the record's file name changed.

| Item | Value |
|---|---|
| Code commit (freeze commit) | `4d63efd`: `EXTRA_SOURCES` = the script + the seven files named by the direction + `src/dsp_lab/configs/index.json` and `approvals.json`; `FREEZE_FILE` = `freeze_record_f_r16_8.json`; `freeze()` lists both superseded records |
| New freeze record | `results/m2.4/e_t2_d1/freeze_record_f_r16_8.json` (commit `532bd88`), 23 files, **SHA-256 (LF) `b71d6f34b4dd92ee1455790f0e53bbe5385cdb71b4bced2d484e412f2777632d`** (no CR in the file, so raw = LF) |
| Superseded, kept byte-identical in place | `results/m2.4/e_t2/freeze_record.json` `49b52d08…` (D-1) and `results/m2.4/e_t2_d1/freeze_record.json` `c530bc23…` (F-R16-8); the output directory stays `results/m2.4/e_t2_d1/` as s6 requires |
| Closure audit | `scripts/m2_4/e_t2_closure_audit.py`: static AST import closure (imports at any depth, literal `importlib` loads, parent packages) and a runtime pass in a child process under the outer guard with an audit hook on every open, listing and subprocess (frozen hashes; freeze into a temporary directory; the registered run to its `NOT_AUTHORISED` refusal; a two-stage rehearsal on the throwaway test label, n = 2). Record `results/m2.4/e_t2_d1_verification/closure_audit_r17_f8.json`: 8/8 checks pass; every repository file touched is frozen whole, frozen by section (the three texts), the authorisation input (`OWNER_DECISIONS.md`) or a freeze record; no unresolved dynamic import; 0 guard events; canary control logged |
| Verification | `scripts/m2_4/e_t2_f8_verify_freeze.py` (reuses the D-1 verifier's independent helpers; imports the script only in guarded child processes). Record `verification_r17_f8.json`: **27 of 27 checks pass** (F1 hash, single commit, freeze commit; F2 every frozen file at the freeze commit, HEAD and the working tree, manifest = harness `SOURCES` + `EXTRA_SOURCES`, import closure with no exception list, closure audit, section hashes; F3 roots re-derived; F4 labels → roots → D-1 freeze → option B freeze; F5 nothing but the two records ever committed under the output directory, no workflow, no owner decision naming either hash; F6 three protection layers; F7 section hashes identical in all records, only the script's hash differs among shared files, the nine added files byte-identical at `edd7688`, `67b8591` and `4d63efd`, every changed script name an option B item, every statistical, root, protection and run name unchanged (AST); F8 both superseded records intact). Negative control: one appended line in `errors.py` fails F2a and F2f |
| Runtime protection | the 18 E-T2 tests under the outer guard: 18 passed, 0 guard events; canary 3 of 3 refused and logged (`guarded_tests_r17_f8.json`) |
| Tests | M24-ET2D1-06 (both superseded records, all section hashes, manifest delta = the nine files), M24-ET2D1-08 (closure audit passes; known-defect control: the D-1 manifest leaves exactly the nine files unfrozen) |

**F-R17-1 (verified).** The CP4 statement that the seven files were "the complete set" covered imported modules
only. `config.load("8.0.0")` also reads `src/dsp_lab/configs/index.json` (which file is loaded and its released
hash) and `approvals.json` (status, and a refusal if an approval names other content). Both were outside the D-1
manifest, both are unchanged since before the CP1 freeze (F7c), and both are now frozen.

**Consequence (LIM-124).** Until E-T2 has run, a change to any of the 23 frozen files (among them `config.py`,
`errors.py`, `analysis/validation.py`, the four package `__init__` files and the configuration index and approvals)
makes the run refuse with `FREEZE_MISMATCH`, and would need a new freeze, verification and owner decision. Round 17
work that needs a new error code, configuration version or package export does it without touching these files, or
waits for E-T2. Python, NumPy and SciPy are recorded, not hashed (unchanged design).

Still required before execution: the reviewer's own verification of `b71d6f34…`, then owner decision D1 naming that
exact hash. No owner decision names it.
