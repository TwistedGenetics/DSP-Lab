# M2.2 bounded engineering acceptance record

**Status: ACCEPTED (bounded engineering baseline), 2026-12-10.** The owner accepted revision 2 within its documented
measurement restrictions (OWNER-031, P4; §6), after the reviewer's recommendation (checkpoint 18 §1, C13) and the final
manifest integrity verification (§3). The immutable baseline record is
[`M2_2_BASELINE.md`](M2_2_BASELINE.md). Still true after acceptance:
- the manifest stays byte-identical (`"status": "proposed"`, `"accepted_by": null`, as it was hashed); acceptance is
  recorded here and in `M2_2_BASELINE.md`, against its SHA-256;
- no tag exists: `m2.2-baseline` at `24f0de9` is **proposed** for the owner to create (`M2_2_BASELINE.md` §4).

The manifest itself is never edited. Acceptance is recorded here, against its SHA-256.

## 1. What is accepted

| Item | Value |
|---|---|
| Baseline | `DSP-LAB-M2.2-BASELINE`, revision 2 |
| Baseline commit | `24f0de92deacfdaada02533f63b147bdf906277d` (tree `1ec977f5…`) |
| Manifest | `docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed-r2.json`, SHA-256 `0e61ac9231c417dd7a1998f3359c98b416a22c13dd593bc8c10e7dd7b0b85d5d` |
| Implementation | `f34f0605…`; `src/` tree `10b05e75…`, identical to the baseline commit's |
| Validation evidence | CI run 46786927017 (`3a62e0b`): Linux x64, macOS ARM64 and Windows x64 each 1645 passed and 1 strict xfail; validate-lab 146/146 PASS, 1291 checks; comparator compatible. Independently confirmed at checkpoints 17 and 18. CI run 46881590286 (`f820fa8`) confirms the same at the current head |
| Statistical evidence | held-out `results/m2.2/cycle3/heldout.json`, 14/14 criteria PASS, root 6811335227627918038, freeze `adfe0c2`; **not rerun** |
| Method | `impulse.secondary-paths` revision 3, frozen at `adfe0c2`, with the 9 frozen source hashes |
| Configuration | default **4.0.0** unchanged; **7.0.0** remains a candidate, **not promoted** |
| Gate enforcement | production measurement-validity gate across the Python API, CLI, reporting and evidence comparison; demonstration 14/14 (`results/m2.2/acceptance/gate_enforcement_demonstration.json`) |

## 2. Bounds of the acceptance

This is a **bounded engineering acceptance** of a laboratory development baseline. It is not:
- a product measurement baseline (OWNER-011);
- a release;
- a certification;
- an approval of configuration 7.0.0.

The bounds are:
- **F-M2.2-C1 (LIM-95)** stays **open and scope-restricted**: narrow-band self-masking below a 2.5 kHz upper valid
  frequency. The strict expected failure is retained.
- **Minimum validated upper frequency: 2.5 kHz** for deconvolved measurements. Below it the gate reports
  `OUTSIDE_VALIDATED_BANDWIDTH` and withholds every secondary-path claim (`MIN_VALIDATED_UPPER_HZ = 2500.0`).
- **Inherited limitations stay in force:** LIM-73…100, which include:
  - LIM-99: the overall display of measurement-only reports; schema 3 is proposed;
  - LIM-100: enforcement is architectural.
- **Preserved, not superseded in substance:** revision 1 (`92e0fff`, manifest SHA-256 `8f4e8751…`) and all historical
  evidence.

## 3. Final manifest integrity verification (checkpoint 18 condition)

Record: `results/m2.2/acceptance/manifest_integrity_r2.json`, produced on a clean tree at `cc05994` by
`scripts/review/m2_2_acceptance_integrity.py`. The script verifies from git objects only; nothing was regenerated,
rerun or modified.

| Check | Result |
|---|---|
| I-1 manifest SHA-256 equals the published value; unchanged since it was added (`d3dd401`) | holds |
| I-2 baseline commit, tree and `src/` tree; implementation `src/` tree identical | holds |
| I-3 all 1302 evidence files, at the baseline commit **and** at HEAD (LF-normalised SHA-256) | holds, 0 mismatches |
| I-4 22 retained fixtures and 10 gate-enforcement files, at both commits | holds |
| I-5 the 9 frozen M2.2 sources match `FROZEN.json` at both commits | holds |
| I-6 held-out result: same file as revision 1, at both commits, 14/14 PASS | holds |
| I-7 revision 1 manifest byte-identical | holds |
| I-8 CI evidence commit holds the run; each platform 146/146 PASS with the recorded verdicts | holds |
| I-9 configurations 1.0.0–7.0.0 at their recorded hashes; default 4.0.0 | holds |
| I-10 gate demonstration 14/14 on a clean tree; 2.5 kHz restriction in the gate; strict xfail retained; LIM-95 open | holds |
| I-11 tag `m2.2-baseline` absent locally and on the remote | holds |

**All 11 checks hold.**

**Re-verified at round 16 (reviewer C13: "subject to final integrity verification and owner acceptance").** The same
script was run on a clean tree at `697f0da` (2026-12-10). The record is
`results/m2.2/acceptance/manifest_integrity_r2_round16.json`. **I-1 to I-11 all hold.** Also run (Linux, CPython
3.13.18, NumPy 2.5.3):
- `test_narrowband_finding.py`, `test_m2_2_acceptance_record.py`, `test_m2_2_proposed_baseline_r2.py`,
  `test_secondary_acceptance.py`, `test_measurement_gate.py` and `test_m2_2_proposed_baseline.py`: 45 passed and
  1 xfailed.
- The xfail is F-M2.2-C1, still `strict=True`.

Preserved as the direction requires:
- the 2.5 kHz minimum validated upper frequency (`gate.MIN_VALIDATED_UPPER_HZ`, I-10);
- the strict expected failure;
- the existing evidence hashes (I-3 to I-7: 1302 files, 0 mismatches);
- rejection of ungated results (UNGATED marking and rejection, LIM-100; `test_measurement_gate.py`).

## 4. What acceptance would and would not change

- **On approval:**
  - this record is completed (§6) in a new commit;
  - the owner may create the tag `m2.2-baseline` at `24f0de9`. Tag creation is an owner action, and this session
    never pushes tags.
- **Unchanged by acceptance:**
  - the manifest files (r1, r2);
  - the evidence;
  - the default configuration 4.0.0;
  - the candidate status of 7.0.0;
  - F-M2.2-C1 and its restriction;
  - `main`, which receives no merge.
- **Later changes:** any later change to the frozen M2.2 sources, the enforcement files or the evidence roots would
  need a new baseline revision. The r1 and r2 baseline tests fail on such a change.

## 5. Reviews

| Step | By | Reference |
|---|---|---|
| Regenerated baseline submitted | Claude (implementation) | checkpoint 17 report (`713eded`) |
| Independent review; acceptance recommended subject to integrity verification and owner approval | ChatGPT (independent engineering authority) | checkpoint 18 (`docs/governance/reviews/2026-12-02_18_…`, SHA-256 615ecde5…) |
| Final manifest integrity verification | Claude | §3 (`fd2cc08`) |
| Independent recommendation repeated: "M2.2 revision 2 as a bounded engineering baseline, subject to final integrity verification and owner acceptance" (C13, conditional) | ChatGPT | round 16 checkpoint 1 direction (`docs/governance/reviews/2026-12-10_21_…`, SHA-256 bfdd4d43…) |
| Final integrity re-verification after C13 | Claude | §3, round 16 (`697f0da`) |
| **Owner acceptance, bounded** (2026-12-10) | **owner** (P4; OWNER-031) | §6 |
| Immutable baseline record and proposed tag prepared | Claude | `M2_2_BASELINE.md` |

## 6. Owner decision (to be completed by the owner)

| Field | Entry |
|---|---|
| Decision | ☒ Accept as bounded engineering baseline, within its documented measurement restrictions |
| Conditions or notes | Restrictions retained (reviewer R-M22): minimum validated upper frequency 2.5 kHz; strict expected failure F-M2.2-C1; existing evidence integrity requirements (I-1 to I-11); rejection of unsupported UNGATED results. No unrelated development change is merged into the baseline |
| Owner | Twisted Genetics (OWNER-031, P4; round 16 CP2 direction `reviews/2026-12-10_22_…`, SHA-256 `d10de40b…`; transcribed by Claude) |
| Date (UTC) | 2026-12-10 |
| Tag `m2.2-baseline` at `24f0de9` | prepared, **not created**: proposed for the owner (`M2_2_BASELINE.md` §4) |
