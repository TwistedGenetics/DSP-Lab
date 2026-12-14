# E-T2 dedicated checkout (F-V1-1 option B)

Direction: V1.0 RC1 final engineering direction (ChatGPT, 14 December 2026) s2, which selected option B of F-V1-1
(`docs/RELEASE_V1_RC.md` s2). **E-T2 has not been run.** This record isolates it; it does not authorise it. The
reviewer's verification of `b71d6f34…` and the owner's D1 naming that exact hash are still required before any run.

## 1. What changes and what does not

- **Unchanged (the execution contract):** `scripts/m2_4/e_t2_p2.py --run` still needs a clean tree (untracked files
  included), the three frozen texts and the 23 frozen files matching `results/m2.4/e_t2_d1/freeze_record_f_r16_8.json`
  (SHA-256 LF `b71d6f34b4dd92ee1455790f0e53bbe5385cdb71b4bced2d484e412f2777632d`), and an owner decision in
  `docs/governance/OWNER_DECISIONS.md` *of the checkout it runs in* naming E-T2 and that hash. No frozen file, root,
  label, size, band, rule, freeze record or the script was touched. No random stream was drawn.
- **Changed (where it may run):** only in a checkout of the pinned commit below, plus at most an authorisation commit
  and the run's own output files. The development checkout carries the V1.0 version line in `src/dsp_lab/__init__.py`
  and therefore can no longer pass the script's freeze check (`FREEZE_MISMATCH`, s4).

## 2. The pinned checkout

| Item | Value |
|---|---|
| Pinned commit | `569b620b699ad06f1207515b87f22fc0820c5d33` (the head reviewed by the V1.0 RC1 final direction; RC1 source `ab49721` plus records only) |
| Tree | `d95e5c782d7997614d902ba42c6a51060e41d0ab` |
| Branch | `experiment/e-t2-b71d6f34` on GitHub, pointing at the pin (no workflow triggers on `experiment/**`) |
| Frozen files | the 23 in the record, each byte-identical (LF) to the freeze commit `4d63efd` |
| Freeze record | `b71d6f34…` (commit `532bd88`); superseded records `49b52d08…` (D-1) and `c530bc23…` (F-R16-8) intact |
| Roots | stage 1 `909210084152639390`, stage 2 `6826032830462266669`; retired `583969405450107196`, `1733417345344713010` |
| Locked environment | `requirements/runtime.lock.txt` and `dev.lock.txt` of the pin, hash-enforced; CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1 as recorded at the freeze |

Why this commit: it is the reviewed state; it contains the frozen source, the freeze record and every verification
record (round 17 and RC1), and the verification tooling, so the checkout verifies itself. Non-frozen files differ
from `4d63efd`, but the closure audit shows the run touches no repository file outside the frozen set, the frozen
texts, the authorisation input and the freeze records.

Immutability rests on content addresses, not on the branch: the tool `scripts/m2_4/e_t2_isolation.py` (development
branch) refuses any checkout whose history does not contain the pin with its tree, or which changed anything since
the pin except the two permitted kinds of change.

## 3. Verification of the dedicated checkout (Linux x64, this workspace, 14 December 2026)

Fresh clone of the branch outside the development checkout; virtual environment outside the clone from the pin's
hashed locks. Records: `results/m2.4/e_t2_d1_verification/isolated_checkout_569b620/`.

| Check | Result | Record |
|---|---|---|
| Freeze verifier `e_t2_f8_verify_freeze.py` (F1–F8, clean tree first) | **27/27 PASS** | `verification_f8.json` |
| Closure audit `e_t2_closure_audit.py` | **8/8 PASS**; nothing unfrozen touched; 0 guard events; canary logged | `closure_audit.json` |
| The 18 E-T2 tests under the outer stream guard | **18 passed**, 0 guard events; canary 3 of 3 refused and logged | `guarded_tests.json` |
| Isolation check `e_t2_isolation.py --checkout` (P1–P4, X1–X9) | **13/13 PASS** (pin, tree, record, superseded records, 23 files, permitted changes, clean tree, frozen texts, locks, interpreter and packages) | `isolation_check.json` |
| Tree after all of the above | `git status --porcelain` empty (untracked included) | — |

Each requirement of the direction, with its evidence: 23 frozen files (F2, X6, P4); both replacement roots (F3);
methodology (F2 section hashes, F7); exact freeze hash (F1, X4, P2); D-1 and every superseded record (F8, X5, P3);
locked environment (X8, X9); accidental execution from the development checkout prevented (s4); existing
freeze-verification requirements (F1–F8 and the audit); execution procedure (s5).

## 4. The development checkout cannot run E-T2

After the V1.0 version commit, `src/dsp_lab/__init__.py` differs from its frozen hash, so the script's own check
(`{k: record[k] for k in frozen_hashes()} != frozen_hashes()`) refuses with `FREEZE_MISMATCH` even if an owner
decision naming the hash is later recorded on the development branch. Tests, in every routine CI run:

- **ET2-ISO-01:** the pin, read from git objects, holds the 23 frozen files, the record and the superseded records.
- **ET2-ISO-02:** known-defect controls for the isolation rules and the version normalisation.
- **ET2-ISO-03:** in the development tree the 22 other frozen files are unchanged, `__init__.py` equals its frozen
  content once its version line is set back to `0.3.0.dev1`, and the script's own predicate reports a mismatch on
  exactly that one source. Any other edit of a frozen file still fails here (and in M24-ET2D1-06).

M24-ET2D1-06 keeps every assertion except one: "the development tree's frozen hashes equal the record" becomes
"equal except `src/dsp_lab/__init__.py`, which differs only in its version line", because under option B the
development tree is no longer the execution tree. The byte-exact check moved to the pin (ET2-ISO-01) and to the
execution checkout (X6, and the script itself). This is a scope change made for F-V1-1, for the reviewer to confirm.

## 5. Authorised execution procedure (only after the reviewer's verification and owner D1 naming `b71d6f34…`)

Not on the owner's machines (no local computing): a cloud workspace such as this one. No workflow runs E-T2.

```sh
# 1. Fresh checkout of the pin
git clone --depth 120 --branch experiment/e-t2-b71d6f34 https://github.com/TwistedGenetics/dsp-lab e-t2-exec
test "$(git -C e-t2-exec rev-parse HEAD)" = 569b620b699ad06f1207515b87f22fc0820c5d33
# 2. Locked environment, outside the checkout
python3.13 -m venv e-t2-venv
e-t2-venv/bin/pip install --require-hashes --no-deps -r e-t2-exec/requirements/runtime.lock.txt \
    -r e-t2-exec/requirements/dev.lock.txt
# 3. Isolation check, run from a development checkout (DEV) against the execution checkout
python DEV/scripts/m2_4/e_t2_isolation.py --checkout e-t2-exec --python e-t2-venv/bin/python   # 13/13
# 4. Pre-authorisation verification inside the execution checkout (writes outside it)
cd e-t2-exec
PYTHONPATH=src ../e-t2-venv/bin/python scripts/m2_4/e_t2_f8_verify_freeze.py --out ../verification.json   # 27/27
PYTHONPATH=src ../e-t2-venv/bin/python scripts/m2_4/e_t2_closure_audit.py --out ../closure_audit.json      # 8/8
git status --porcelain            # must print nothing
# 5. Authorisation: add only the owner's OWNER-NNN row (the same text as on the development branch) to
#    docs/governance/OWNER_DECISIONS.md, commit it on experiment/e-t2-b71d6f34, push; repeat step 3 (X2 permits it)
# 6. The run (exit 0 completed, 2 refused, 4 interrupted: see F-V1-5 before doing anything else)
PYTHONPATH=src ../e-t2-venv/bin/python scripts/m2_4/e_t2_p2.py --run --authorisation OWNER-NNN
# 7. Commit the new files under results/m2.4/e_t2_d1/ on the experiment branch, push; repeat step 3 (X2 permits new
#    outputs only). Copy the records to the development branch in a records-only commit naming the experiment commit.
```

## 6. Finding F-V1-5 (verified predicate; pre-existing; not introduced by the isolation)

The script's docstring says an interrupted run "is resumed by the same command on the same tree". The registered
run writes `started.json` and checkpoints into `results/m2.4/e_t2_d1/` inside the checkout, which is not ignored,
and `git_state` counts untracked files (`git status --porcelain`). Verified in a scratch clone: one untracked
`started.json` makes the tree not clean, so a resume would refuse `DIRTY_TREE`; committing the partial outputs would
change `HEAD`, which the header records, so it would refuse `RESUME_MISMATCH`. Not verified end to end, because that
would draw a protected stream. An uninterrupted run is not affected (the clean check happens once, before the first
number). The same holds on the development branch. Nothing was changed. Options for the reviewer, before any run:
**(a)** keep the contract; an interrupted run is reported as a deviation for a decision; **(b)** in the execution
checkout only, before step 6, add `results/m2.4/e_t2_d1/` to the local, untracked `.git/info/exclude`, so the
run's own outputs are not counted and the documented resume works; no tracked file changes, but the clean-tree check
then ignores that directory. Engineering recommendation: (b), with the step and its effect recorded in the run
record; it needs the reviewer's agreement because it narrows the clean-tree check.

## 7. Limitations

- The branch is a pointer that anyone with push access can move; no branch protection was configured (a repository
  setting, not authorised). The pin and tree hashes are what the procedure checks.
- The verifier needs history back to `edd7688` (depth 120 from the pin reaches it).
- Verified on Linux x64 only. The run's platform is recorded in its header, not constrained (unchanged design).
- E-T2 not run; no stream drawn; D1 not given; the reviewer's verification of `b71d6f34…` still outstanding.
