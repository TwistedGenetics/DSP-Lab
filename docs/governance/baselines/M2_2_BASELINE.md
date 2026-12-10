# M2.2 accepted development baseline (`DSP-LAB-M2.2-BASELINE`, revision 2)

**Immutable record.** Established on 2026-12-10 by the owner's bounded acceptance (OWNER-031, P4) of the regenerated
revision 2 proposal, after independent review (checkpoint 18 §1; round 16 C13) and the final manifest integrity
verification (`M2_2_ACCEPTANCE_RECORD.md` §3, re-verified at `697f0da`). This is **a validated development baseline of
the laboratory, within its documented measurement restrictions**. It is not a product measurement baseline (OWNER-011),
not a release, not a certification, and not an approval of configuration 7.0.0. `test_m2_2_baseline_record.py` pins
this file: any edit fails the test and needs a new, reviewed baseline revision.

## 1. Identity

| Item | Value |
|---|---|
| Baseline identifier | `DSP-LAB-M2.2-BASELINE`, revision 2 |
| Baseline commit | **`24f0de92deacfdaada02533f63b147bdf906277d`**, tree `1ec977f55e464f7cc042bbbbddfb4b3de3ab10ac`, `src/` tree `10b05e75a82d7fca917991e4b97378629d3acfb5` (checked on the remote, 2026-12-10) |
| Implementation commit | `f34f0605aa891cf0bab96caf3958bbd192c5e969`, identical `src/` tree |
| Evidence commit | `3a62e0b28da0f3678a3e4613fe6ffdaad8d7ab75` (CI run 46786927017) |
| Manifest | [`M2_2_BASELINE_MANIFEST.proposed-r2.json`](M2_2_BASELINE_MANIFEST.proposed-r2.json), SHA-256 (LF) `0e61ac9231c417dd7a1998f3359c98b416a22c13dd593bc8c10e7dd7b0b85d5d`; never edited, so it still reads `"status": "proposed"` and `"accepted_by": null`. This file is the acceptance against that hash |
| Description | [`M2_2_BASELINE.proposed-r2.md`](M2_2_BASELINE.proposed-r2.md) (validation results, method, configuration) |
| Measurement configuration | default 4.0.0 unchanged; candidate 7.0.0 not approved, not promoted |
| Superseded proposal kept | revision 1 (`92e0fff`, manifest `8f4e8751…`), byte-identical |

## 2. Measurement restrictions (part of the acceptance)

1. **Minimum validated upper frequency 2.5 kHz** for deconvolved measurements (`gate.MIN_VALIDATED_UPPER_HZ = 2500.0`).
   Below it the gate reports `OUTSIDE_VALIDATED_BANDWIDTH` and withholds every secondary-path claim.
2. **F-M2.2-C1 (LIM-95)** stays open as a **strict** expected failure (narrow-band self-masking).
3. **Evidence integrity:** the 1302 evidence files, 22 retained fixtures, 10 enforcement files, 9 frozen sources and the
   held-out result at their manifest hashes (I-1 to I-11).
4. **UNGATED results are rejected** as unsupported (LIM-100).
5. Inherited limitations LIM-73 to LIM-100 stay in force.

## 3. What the acceptance does not do

- No merge into `main` and no unrelated development change enters the baseline: it is exactly commit `24f0de9`.
- No production DSP, default, heritage baseline or acceptance criterion changes.
- A later change to the frozen M2.2 sources, the enforcement files or the evidence roots needs a new baseline
  revision; the r1 and r2 baseline tests fail on such a change.

## 4. Proposed tag (owner action; not created)

This session never creates or pushes tags (the proxy refused the M1 tag; OWNER-006). Proposed annotated tag, for the
owner to create from any clone of the repository:

```
git fetch origin 24f0de92deacfdaada02533f63b147bdf906277d
git tag -a m2.2-baseline 24f0de92deacfdaada02533f63b147bdf906277d -m "DSP-LAB-M2.2-BASELINE revision 2: bounded engineering baseline accepted 2026-12-10 (OWNER-031 P4). Manifest SHA-256 0e61ac9231c417dd7a1998f3359c98b416a22c13dd593bc8c10e7dd7b0b85d5d. Restrictions: 2.5 kHz minimum validated upper frequency; F-M2.2-C1 strict XFAIL; UNGATED rejected."
git push origin m2.2-baseline
```

Check after creation: `git ls-remote --tags origin m2.2-baseline` shows a tag object whose `^{}` line is
`24f0de92deacfdaada02533f63b147bdf906277d`. Until then integrity check I-11 (tag absent) holds.
