# Round 17 checkpoint 1: round 16 closure report and round 17 initial engineering package (answers the round 17 direction) — 2026-12-11

Branch `development/m2-advanced`, from `7ce338b` (the reviewed checkpoint 4). Direction: "Round 16 Closure and Round 17
Engineering Direction" (register row 23; table `governance/CP4_DECISIONS_R16.md`, R4-*). Product repositories read
only; TG-Development read only. **Nothing was promoted, defaulted, integrated, tagged or run on the owner's
machines; E-T2 was not run.**

Four things kept apart throughout: engineering recommendation · verified acceptance · owner authorisation ·
production release approval. Findings are labelled verified, inferred or unknown.

## 1. Commits

| Commit | Content |
|---|---|
| `1204c17` | TASK.md (the direction, verbatim) |
| `4d63efd` | E-T2 F-R16-8 option B: manifest covers the transitive closure; closure audit script; M24-ET2D1-06 updated, -08 added |
| `532bd88` | new E-T2 freeze record (`b71d6f34…`) |
| `90aef41` | option B verification (27/27), closure audit (8/8), guarded tests; D-1 s7.5; F-R17-1; LIM-124; review archived |
| `c9458ba` | round 16 closure report; CI 48771203772 evidence; owner sheet consolidated |
| `5841018` | M2.3 final acceptance package; CS-8 comparator and test |
| `c573d8a` | M2.5 CPU resource ceiling design |
| `a7d5cbc` | M2.7–M2.10 roadmap; deterministic prototypes for the 16 questions; MX-Q-01/02 |
| `c5fc086` | Twisted Tracker handover R17 part 1; shared product validation contract and candidate schema |
| `0d84d16` | diagnostic workflow proposal (not active) and validator; UADE route check |

## 2. Completed engineering decisions (recorded, not reopened)

R4-* recorded in `CP4_DECISIONS_R16.md`. Applied this checkpoint: F-R16-8 option B (s3); the overflow change to
refuse-or-defer (s6; owner D3 re-worded); the M2.2/M2.6 preservation (no reopening; no tag).

## 3. E-T2: corrected freeze record and final verification results (R4-ET2; not run)

| Item | Result |
|---|---|
| New freeze record | `results/m2.4/e_t2_d1/freeze_record_f_r16_8.json`, freeze commit `4d63efd`, **SHA-256 (LF) `b71d6f34b4dd92ee1455790f0e53bbe5385cdb71b4bced2d484e412f2777632d`**; 23 files |
| What changed | the seven files named by the direction **plus** `src/dsp_lab/configs/index.json` and `approvals.json`, read by `config.load` (finding **F-R17-1**, verified: CP4's "complete set" covered imported modules only) |
| Unchanged | roots 909210084152639390 / 6826032830462266669; labels; registration s1–12, P2 s1–9, D-1 s1–6 hashes; hypotheses, multiplicity, sizes, bands, caps, decision rules (AST) |
| Preserved | D-1; `results/m2.4/e_t2/freeze_record.json` (`49b52d08…`) and `results/m2.4/e_t2_d1/freeze_record.json` (`c530bc23…`) byte-identical in place |
| Closure audit | static import closure at any depth + audited runtime pass (frozen hashes, freeze to a temporary directory, run to its authorisation refusal, two-stage throwaway rehearsal), under the outer guard: **8/8**; every repository file touched is frozen whole, section-frozen, the authorisation input or a freeze record |
| Verification | `scripts/m2_4/e_t2_f8_verify_freeze.py`: **27/27** (F1–F8; D-1 doc s7.5); negative control: one appended line in `errors.py` fails F2a and F2f |
| Protected streams | the 18 E-T2 tests under the outer guard: 18 passed, **0 guard events**; canary 3 of 3 refused and logged; no file but the two freeze records ever committed under the output directory |
| Consequence | LIM-124: until E-T2 runs, any edit to the 23 frozen files needs a new freeze, verification and owner decision |

**For the reviewer:** independent verification of `b71d6f34…`. **Then the owner:** D1 naming exactly that hash.

## 4. Round 16 closure and deliverable register (R4-CLO)

`docs/reports/ROUND_16_CLOSURE_REPORT.md`: every round 16 item in one of the seven categories; the 20 deliverables of
ROUND_16.md s23 with final states; blockers carried with their identifiers. CI 48771203772 at `dbc5004` checked:
**success** (Linux: 3212 passed, 33 skipped, 1 xfailed; validate-lab 198/198; configuration, lock, licence and
inventory steps pass); log and summary retained under `results/round16_closure/`. Administrative closure only: no
acceptance of unfinished experiments, unverified performance or production functionality.

## 5. Outstanding acceptance conditions

| Condition | Owner of the next step |
|---|---|
| E-T2 freeze `b71d6f34…` independently verified | reviewer, then owner D1 |
| M2.3 opt-in claim scope accepted for its scope (`M2_3_ACCEPTANCE_PACKAGE_R17.md`; CS-8 re-verified 198/198 identical, `ebcc0ff` vs `c9458ba`; limitations M23-L1..6; migration MG-1..9 before any default switch) | reviewer |
| PR-AUD-001 implementation verification at each stage (R-PA-1..24) | product session, then reviewer |
| CPU ceiling design (`M2_5_CPU_RESOURCE_CEILING_R17.md`) and guard gap G-1 | reviewer, then implementation, then a Windows runner |
| Diagnostic workflow diff | reviewer, then one activation commit |
| Shared validation contract and candidate schema | reviewer; owner on adoption |
| M2.7–M2.10 roadmap; one preregistered coverage study (U7-1, U7-2, U9-1, overlapped U10-1) | reviewer |
| C1–C16, CP2, CP3 residual conditions | as in their tables |

## 6. M2.7–M2.10 (R4-M27)

`docs/M2_7_M2_10_ROADMAP_R17.md`. Priority: M2.10 core → M2.9 → M2.8 → M2.7 (reuse across products first). The
twelve fields per milestone. **The 16 questions:** 10 resolved (U7-3 symbolically; U8-1..4; U9-3; U9-5; U10-1 for
independent bins; U10-2; U10-3), 2 resolved as conventions (U7-4, U9-4), 3 with the method fixed and one combined
preregistered study needed (U7-1, U7-2, U9-1), 1 open (U9-2: the papers are not available here). Deterministic
prototypes 51/51 (`scripts/research/m2_7_m2_10_questions_r17.py`; no random number). Results worth the reviewer's
attention:
- **U10-3 (verified):** under Gaussian input and output noise with independent segments, the H1 error variance is
  exactly (1 − γ²)/(γ²(n − 1)), so κ = √(n/(n − 1)), matching round 1's Monte Carlo ratios at high coherence; exact
  confidence circles follow in closed form (known and estimated coherence).
- **U8-3 (verified, new):** a two-parameter carrier fit of a gain trace has a phase-dependent bias up to
  1/(4π f τ) that shorter frames do not remove; a four-parameter fit removes it.
- **U10-2 (verified):** periodic-Hann periodogram bins are exactly uncorrelated from lag 3, so coverage counting on
  every third bin is binomial.

No production gate, contract file or configuration was changed; new code is isolated (research scripts and tests).

## 7. Products (R4-PA, R4-CAP, R4-TB3, R4-PF7, R4-GRIT, R4-INT)

- **Handover R17 part 1** (`product/TWISTED_TRACKER_HANDOVER_R17.md`, incremental): command queue before stage D
  (R-PA-18..23: SPSC, bounded and preallocated, full-queue refuse/defer, per-block bound, stopped engine, undo/redo,
  replacement, shutdown); overflow **refuse or defer** replacing early ending (R-PA-17 revised; scenario table);
  separate accounting of five memory figures (R-PA-24). Test Build 3: offline STOP findings accepted within scope; the
  −144 dBFS residue only if reproducible and meaningful; native output still requested. PF-007: validation matrix
  PV-1..10; namespace vs discriminator: keep code 42 inside the version gate, hardened by one shared decoder and inert
  decoding of unknown codes (engineering recommendation). SUP-GRIT-R1: design supported, generation waits on D8.
- **Shared product validation contract** (`integration/SHARED_PRODUCT_VALIDATION_CONTRACT_R17.md`): the eleven fields;
  candidate schema `tg.product-validation/0` with a Twisted Tracker example and test INT-PVM-R17-01; adoption levels
  0–4. Coordinated read-only with TG-Development (`da600ae`): its Build Manager is suspended (BM-OWNER-009) and its
  Windows resource model uses the same job-object mechanism as the CPU design.

## 8. CPU enforcement, diagnostic workflow, UADE

- **CPU (R4-CPU, F-R16-11):** job object with CPU-rate hard cap (`CpuRate` = % × 100), tree containment without
  breakaway, kill-on-close, job memory and process limits, BELOW_NORMAL; race-free launch through a trampoline; the
  package stays outside the job; profiles BENCH-LP (cap never binds; `cap_bound` must be false) and SAFE-n; the three
  quantities (system-relative, worker-relative, priority) recorded apart; validation CRL-T1..T8 on a Windows runner
  only; POSIX refuses a ceiling it cannot enforce; guard gap G-1 (permission survives a reboot; bind it to the boot
  identifier; inferred from reading, not tested).
- **Diagnostic workflow (R4-CI):** separate manual-only workflow, proposed and **not active**
  (`ci/M1_DIAGNOSTIC_WORKFLOW_PROPOSAL_R17.md`, activation patch); inputs validated, passed only through the
  environment and read by Python (13 hostile values refused in CI-DIAG-R17-01); m1-core unchanged.
- **UADE (R4-UADE):** manifest complete (links, archive names, SHA-256 with provenance, licences, build dependencies,
  owner instructions); one web search found no official route inside the allowlist (upstream points to GitLab; a
  third-party GitHub fork is not used). D4 stands.

## 9. Regression and laboratory evidence

| Evidence | Result |
|---|---|
| Full local regression at `0d84d16` | **3218 passed**, 34 skipped (product-driver builds and platform-only cases), 1 xfailed (the strict XFAIL F-M2.2-C1, kept), 0 failed, in 794 s (`results/round17_cp1/full_regression_0d84d16.txt`). Afterwards CI-DIAG-R17-02 was rewritten without PyYAML (not a pinned dependency, so the module would have been skipped in CI): 2 passed; a planted `${{ inputs.tests }}` in a `run:` line fails it |
| validate-lab (local, Linux) at `c9458ba` | 198/198 PASS; identical to `ebcc0ff` case by case (CS-8) |
| New tests | M24-ET2D1-08; M23-CS8-R17-01; MX-Q-01, 02; INT-PVM-R17-01; CI-DIAG-R17-01, 02 (inventory regenerated; check passes) |
| E-T2 | verification 27/27, closure audit 8/8, guarded tests 18/18 with 0 events |
| CI `m1-core` 48793301214 (push of `3bfd089`, Linux) | **failure: 2 failed**, 3217 passed, 33 skipped, 1 xfailed; validate-lab 198/198. Both investigated (s9.1), fixed with reproductions, re-tested |
| CI `m1-core` **48797628795** (push of `8436f18`, the fixes; Linux) | **success**: 3220 passed, 33 skipped, 1 xfailed (strict XFAIL F-M2.2-C1); validate-lab 198/198; pytest, validate-lab, configuration verify, lock and licence checks exit 0; inventory up to date. A slow runner: 35 min |
| Binding three-platform run | not run: D6 |

### 9.1 The two CI failures (investigated, not re-run blindly)

- **F-R17-3 (verified; introduced this checkpoint, tooling only).** M24-ET2D1-08 failed on CI because CI builds its
  virtual environment inside the checkout (`.venv/`), so the closure audit counted NumPy and SciPy files as
  repository files. Reproduced here by building the same `.venv` with `scripts/bootstrap.sh`: the old audit fails,
  the fixed one passes. Fix: only git-tracked files are repository files; third-party files of a virtual environment
  inside the checkout are environment; **any other untracked file touched is reported and fails the audit** (a
  shadowing risk the freeze cannot see). The verifier's F2c got the same rule. Regression: M24-ET2D1-08 now also
  checks the split. Audit under the in-checkout `.venv`: 8/8 (`closure_audit_r17_f8_in_repo_venv.json`, 634
  environment files classified, none untracked). The freeze, its hash and the E-T2 script are unaffected (the audit
  and the verifier are not in the manifest).
- **F-R17-2 (verified; pre-existing race in the test's stand-in, not in the package).** SCL-01 expects three recorded
  processes after a memory-limit stop, but the stand-in's workers wrote their PIDs only **after** allocating, so a
  stop on a slow runner could end a worker before its PID existed (CI saw 1 of 3). The package stopped the whole tree
  correctly. Fix: the stand-in harness records each worker's PID when it starts it. Regression test **SCL-01b**: with
  the workers' own PID write delayed 10 s, the fixed order records 3 of 3 (all dead) and the old order records fewer
  than 3, so the race is real and the fix is what removes it. No assertion of SCL-01 was relaxed.

## 10. Computing expenditure (estimated gross, CI_BUDGET list rates; not verified billing)

Round 16 total about $3.25 (closure report s5). Round 17 so far: Linux runs 48793301214 (20 min, ≈ $0.12) and
48797628795 (35 min, ≈ $0.21): about $0.33. Pushes in between carried `[skip ci]` at their tip so the code was built once. No local computing on the
owner's machines; the regression ran in the cloud workspace.

## 11. Consolidated owner decisions (one sheet: `governance/DECISION_SHEET_R16_OWNER.md`, "After checkpoint 4")

D1 E-T2 hash `b71d6f34…` (after the reviewer) · D2 ceiling min(512 MB, ⅛ RAM) · D3 refuse or defer (changed after
the review) · D4 UADE archives or two hosts · D5 i9 (after the CPU design review) · D6 one binding run · D7 tag
(optional) · D8 SUP-GRIT-R1 · L1–L5 listening. Nothing new is asked beyond these.

## 12. What the reviewer is asked to decide

1. The independent verification of E-T2 freeze `b71d6f34…` (and F-R17-1).
2. Acceptance of the M2.3 opt-in claim scope within its scope.
3. The CPU ceiling design, its profiles and G-1.
4. The diagnostic workflow diff for activation.
5. The M2.7–M2.10 roadmap, the resolutions of s6 and the one combined coverage study.
6. R-PA-18..24 and the refuse-or-defer table; the PF-007 recommendation (code 42 hardened).
7. The shared validation contract and `tg.product-validation/0` as its basis.
8. Whether this checkpoint closes round 16.
