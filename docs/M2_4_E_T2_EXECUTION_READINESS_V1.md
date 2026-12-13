# M2.4 E-T2: execution-readiness record (V1.0 direction s4; for the reviewer's final verification and owner D1)

**E-T2 has not been run. Nothing here authorises it.** Execution needs, in this order: (1) the reviewer's independent
verification of the exact freeze hash below, then (2) the owner's decision D1 naming that hash. AC-RS-7 stays
**UNEVALUATED** ("count <= 9 of 2000" unchanged); E-T2 is exploratory and is never evidence for it.

## 1. What is frozen

| Item | Value |
|---|---|
| Freeze record | `results/m2.4/e_t2_d1/freeze_record_f_r16_8.json` (record commit `532bd88`, code/freeze commit `4d63efd`) |
| **Freeze hash (SHA-256, LF)** | **`b71d6f34b4dd92ee1455790f0e53bbe5385cdb71b4bced2d484e412f2777632d`** |
| Frozen files | 23 (registration s1–12, P2 s1–9, D-1 s1–6 by section hash; the harness, the E-T2 script and every source the run imports or reads, including `src/dsp_lab/__init__.py`, `config.py`, `errors.py`, `analysis/validation.py`, the configuration index and approvals, configuration 8.0.0) |
| Superseded records | D-1 `49b52d08…` and F-R16-8 `c530bc23…`, kept byte-identical in place |
| Roots | the two D-1 replacement roots (`M2_4_E_T2_D1_ROOT_REPLACEMENT.md` s1–6); the two round-13 roots retired and refused in every mode |
| Methodology | registration + P2 (sizes (24, 52), per-family cap 18, band L3x, multiplicity, decision rules) unchanged |

## 2. State at the V1.0 work (re-checked, not repeated research)

| Check | Result | Label |
|---|---|---|
| Frozen files at `58a5647` (V1.0 work, after the M2.3 commit) against the record | 23/23 byte-identical (LF); `git diff 4d63efd HEAD` on the 23 paths is empty | verified |
| Full verifier `scripts/m2_4/e_t2_f8_verify_freeze.py` at `58a5647` | **27/27 PASS** (F1–F8), 3.9 s, CPython 3.13.18 (record `results/m2.4/e_t2_d1_verification/verification_v1_58a5647.json`) | verified |
| Earlier evidence reused (hashes unchanged) | closure audit 8/8 and guarded tests 18/18 with 0 guard events (`532bd88`); verifier 27/27 at `532bd88` and `0998d14` | verified then; reused because every frozen hash is unchanged |
| V1.0 work touches no frozen file | the release work adds modules and files only; the version string (below) is deliberately left unchanged | verified at `58a5647`; re-checked at the RC commit |

Not checked by DSP-Lab (unchanged): the reviewer's own verification; D1; a draw outside the repository's records.

## 3. Interaction with the V1.0 release: finding F-V1-1 (decision for the reviewer)

The package version `__version__ = "0.3.0.dev1"` is in `src/dsp_lab/__init__.py`, one of the 23 frozen files. Setting
the release version (proposed `1.0.0`, candidate `1.0.0rc1`) changes that file, so E-T2 would refuse with
`FREEZE_MISMATCH` and need a new freeze, verification and D1 (LIM-124). The string has no effect on any computation,
but the freeze is by file hash. Options:

| Option | Effect on E-T2 | Effect on V1.0 |
|---|---|---|
| **A (recommended)** Run E-T2 first (after verification and D1), then make the version commit | none | the version commit waits for E-T2 (about 32 CPU-minutes, s4) |
| B Run E-T2 from a dedicated checkout of a verified commit before the version commit; the branch moves on | none, if the reviewer accepts that the execution tree, not the branch tip, must match the freeze | no wait; needs the reviewer to amend LIM-124's wording |
| C Re-freeze with the new version string | a third freeze record, verification and D1 | no wait for the run, but a new review cycle |

Until decided, release-candidate builds carry package version `0.3.0.dev1` and are identified by commit
(`RELEASE_V1_RC.md`).

## 4. Execution procedure (once verified and authorised)

| Step | Command or action |
|---|---|
| Environment | an authorised environment only: this cloud workspace or a GitHub-hosted runner; **never the owner's machines** |
| Owner decision | an `OWNER-NNN` row in `docs/governance/OWNER_DECISIONS.md` naming E-T2 and the hash `b71d6f34…` (D1), committed by the owner's instruction |
| Pre-run check | `python scripts/m2_4/e_t2_f8_verify_freeze.py --out <file>` at the execution commit: 27/27 required |
| The run | `PYTHONPATH=src python scripts/m2_4/e_t2_p2.py --run --authorisation OWNER-NNN` on a clean committed tree |
| Interruption | exit 4, no `result.json`; resume with the same command on the same tree (checkpointed per stage and family; same streams, same result) |
| Output | `results/m2.4/e_t2_d1/` (the only directory written) |
| Expected cost | about 32 CPU-minutes under H0, about 22 under H1, one worker (P2 s8); about 1.2 MB stored |
| Afterwards | the record, the outcome as the registration defines it, AC-RS-7 still UNEVALUATED, LIM-124 lifted |

## 5. What D1 is (for the owner sheet)

D1 = "Authorise one E-T2 run on the freeze `b71d6f34b4dd92ee1455790f0e53bbe5385cdb71b4bced2d484e412f2777632d`, in an
authorised cloud environment, after the reviewer's verification." It authorises nothing else: no change to AC-RS-7, no
production gate, no default. **D1 does not block V1.0** (E-T2 is exploratory); it orders only the version commit
(F-V1-1, option A).
