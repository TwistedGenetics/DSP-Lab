# M2.2 final owner acceptance package (checkpoint 19 §2)

**For the owner. Nothing here is accepted until you act.** ChatGPT's independent recommendation (checkpoints 18 and
19) is to accept. That recommendation is not treated as your acceptance.

## What you are accepting

| Item | Value |
|---|---|
| Baseline | `DSP-LAB-M2.2-BASELINE`, revision 2 |
| Commit | `24f0de92deacfdaada02533f63b147bdf906277d` |
| Manifest SHA-256 | `0e61ac9231c417dd7a1998f3359c98b416a22c13dd593bc8c10e7dd7b0b85d5d` |
| Integrity verification | 11 of 11 checks hold (`results/m2.2/acceptance/manifest_integrity_r2.json`); re-run at checkpoint 19, see below |
| Independent reviews | checkpoint 18 (recommended, subject to verification); checkpoint 19 (verification satisfies the conditions) |

It is a **bounded engineering acceptance** of a laboratory baseline. It is not a product measurement baseline, a
release or a certification.

## Restrictions that stay in force after acceptance

- F-M2.2-C1 stays open and scope-restricted; its strict expected failure stays.
- The 2.5 kHz minimum validated upper frequency for deconvolved measurements stays.
- Both baseline revisions and all historical evidence are preserved.
- The frozen algorithms are not modified.
- Configuration 7.0.0 is not promoted; 4.0.0 stays the default.

## Your action (one of two ways)

**Option 1: tell Claude your decision in the chat**, for example "I accept M2.2 baseline revision 2" (or decline, or
accept with conditions). Claude then records your decision, with its date, in §6 of
`docs/governance/baselines/M2_2_ACCEPTANCE_RECORD.md` and in `ENGINEERING_APPROVALS.md`, in a new commit. Nothing else
changes.

**Option 2: edit §6 of the acceptance record yourself** on GitHub and commit it.

**The tag is optional and is yours to create.** Claude never creates or pushes tags. If you want it, after accepting:

```bash
git fetch origin
git tag -a m2.2-baseline 24f0de92deacfdaada02533f63b147bdf906277d \
    -m "DSP-LAB-M2.2-BASELINE revision 2: bounded engineering acceptance (manifest 0e61ac92...)"
git push origin m2.2-baseline
```

## What acceptance does not block

Stage D, gate revision 2, schema 3 preparation, M2.4–M2.10 and the guard all continue whether or not you have decided.

## Re-verification at checkpoint 19

`scripts/review/m2_2_acceptance_integrity.py` was run again on the checkpoint-19 head; the result is recorded in
`results/m2.2/acceptance/manifest_integrity_r2_checkpoint19.json`.
