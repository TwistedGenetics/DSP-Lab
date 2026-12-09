# M2.2 baseline revision 2: acceptance package for the owner (round 12, OWNER-030)

**For the owner. Nothing in this document is accepted, promoted or tagged, and Claude accepts nothing.** It answers
the instruction "M2.2: Prepare baseline Revision 2 for formal owner acceptance" (OWNER-030,
`docs/governance/reviews/2026-12-09_20_ROUND_11_CONSOLIDATED_REVIEW_AND_INSTRUCTIONS.txt` §11). It is self-contained:
it restates, and re-verifies at commit `bcb76c9`, what the earlier package
(`docs/governance/baselines/M2_2_OWNER_ACCEPTANCE_PACKAGE.md`, checkpoint 19) and the acceptance record
(`docs/governance/baselines/M2_2_ACCEPTANCE_RECORD.md`, status **PREPARED, NOT ACCEPTED**) say. Those two files are
not changed by this document. Section 9 lists what was re-verified in this round and what could not be.

## 1. What revision 2 is

| Item | Value | Re-verified in round 12 |
|---|---|---|
| Baseline identifier | `DSP-LAB-M2.2-BASELINE`, revision 2 (status in the manifest: `proposed`, `accepted_by: null`) | read from the manifest |
| Subject | M2.2: secondary paths and residual echoes in deconvolved impulse responses (`impulse.secondary-paths`, method revision 3), **with** the production measurement-validity gate | manifest title |
| Baseline commit | `24f0de92deacfdaada02533f63b147bdf906277d` (2026-12-02 10:50:53 UTC), tree `1ec977f55e464f7cc042bbbbddfb4b3de3ab10ac` | I-2 holds |
| Implementation commit | `f34f0605aa891cf0bab96caf3958bbd192c5e969`; its `src/` tree `10b05e75a82d7fca917991e4b97378629d3acfb5` is identical to the baseline commit's | I-2 holds |
| Manifest | `docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed-r2.json`, added at `d3dd401` and unchanged since | I-1 holds |
| Manifest SHA-256 (CRLF replaced by LF) | `0e61ac9231c417dd7a1998f3359c98b416a22c13dd593bc8c10e7dd7b0b85d5d` | recomputed, equal |
| Evidence covered | 1302 evidence files under `ci-evidence`, `results`, `docs/reports`, `docs/governance/reviews`; 22 retained-fixture files; 10 gate-enforcement files. Hash rule: SHA-256 of the content at the baseline commit, CRLF normalised to LF | I-3, I-4 hold at the baseline commit and at HEAD, 0 mismatches |
| Frozen method | frozen at `adfe0c2`; record `results/m2.2/cycle3/FROZEN.json` (SHA-256 after CRLF->LF `d3e2acbef787c6ef9cc49d583830b5586e51a745124210d406b4e9cd3f3a8a80`); 9 frozen sources | recomputed; I-5 holds at both commits |
| Held-out statistical result | `results/m2.2/cycle3/heldout.json` (SHA-256 after CRLF->LF `1aaaf5ae103ea2b7c5caf532f4fe6474fa3476a247a481866819a8a6b54a6b01`), seed root 6811335227627918038, 14 of 14 criteria PASS, **the same file as revision 1, not rerun** | recomputed; I-6 holds |
| Configuration | default **4.0.0** (`1ea98024dc38fa6ed616c56aab37a9bcbfde9d111ce602ee92fd20d6afffdb14`), unchanged. M2.2 runs under candidate **7.0.0** (`c0db2209bba1ad3f3a6518cfc87594f0fdb0b39d503330378bcf1edd9ea26016`): not approved, not the default, not promoted. Configurations 1.0.0 to 7.0.0 are recorded with hashes | I-9 holds; the default loads as 4.0.0 |
| Gate demonstration | `results/m2.2/acceptance/gate_enforcement_demonstration.json` (SHA-256 after CRLF->LF `730979d4d9c5495bb5cc1b2752d234f9fb96236df94f3dc1a463d9f251bda427`), produced at `984a281` on a clean tree, 14 of 14 expected outcomes met | recomputed; I-10 holds |
| Tag | `m2.2-baseline` at `24f0de9`: proposed, **does not exist** locally or on the remote | I-11 holds |

The nine frozen sources (hashes after CRLF->LF, identical in `FROZEN.json`, at the baseline commit and at HEAD):

| File | SHA-256 |
|---|---|
| `src/dsp_lab/analysis/secondary.py` | `d2b1390b4e1076f9ef89222fcc2643ecf7a9625d585deab80d3e561e740007f0` |
| `src/dsp_lab/analysis/impulse.py` | `22d7ce6d42a59b455ad098a115c27dffaf2b34782fd4e6b8fd151bfe7b96bdb5` |
| `src/dsp_lab/analysis/transfer.py` | `42dae2c970a77aab9ad9a3f7768bb6b7cbbcae017bf2ce47c0a4dfcbc8c64c2f` |
| `src/dsp_lab/signals/generators.py` | `b8debaaa628c749a3273297cac2f6aebcbd98acdc5f75f75892527bfb5858309` |
| `src/dsp_lab/signals/processors.py` | `d6521baec73fab02dc72c0c3d4233abf971e426ba50f23eb89e46cd5d02639cb` |
| `src/dsp_lab/reference/transfer.py` | `86f23ba6429774799cc3cb5fe59ef651973bbf58c8a4627fc10a5591e87955c4` |
| `scripts/m2_2/detection_statistics.py` | `493d720eb0e2ab8e692cc551befb0f740340c0f00b52707952ac921b43e0d511` |
| `scripts/m2_2/detection_statistics_v2.py` | `cfc1f8302ecded438b2ac5169d7d9e45796a31258440ae4f73f61fa731ca2f06` |
| `scripts/m2_2/detection_statistics_v3.py` | `fa62fbd6b42060543680286d3523be1a5fa4229ca3179b4b24312eb2783149ce` |

The ten gate-enforcement files (entry point, gate, CLI command and summary, report display, HTML rendering, evidence
comparator and three test files) are listed with their hashes in the manifest under `m2_2.gate_enforcement.files`;
I-4 confirms all ten at both commits.

## 2. What changed from revision 1, and why

Revision 1 is the proposal at `92e0fffdbe52c64dbeeb52ce9d0f8b8f2064e09c` (manifest
`M2_2_BASELINE_MANIFEST.proposed.json`, SHA-256 `8f4e8751dccdcddf1e5d0e52d38e2f8b23e78145502907bd7c488780bf9f95f1`,
recomputed in this round; CI run 46758461987). It is **preserved byte-identical** (I-7) and its tests still run.

| Aspect | Revision 1 | Revision 2 |
|---|---|---|
| Reason for the revision | | Revision 1 predates the production enforcement of the measurement-validity gate. Checkpoint 17 §1 made acceptance conditional on a regenerated baseline that includes it |
| Baseline / implementation commit | `92e0fff` / `aa6a997` | `24f0de9` / `f34f060` |
| Gate enforcement | finding and 2.5 kHz restriction stated; enforcement not part of the baseline | enforced on the Python API, the CLI, reporting and evidence comparison; 10 enforcement files hashed; demonstration 14/14 |
| Evidence files hashed | 1100 (+22 fixtures) | 1302 (+22 fixtures, +10 enforcement files) |
| CI evidence | run 46758461987: 1001 passed, 4 strict expected failures per platform | run 46786927017: 1645 passed, 1 strict expected failure per platform |
| Strict expected failures | F-M2.1-A1 (two tests), F-M2.1-A2, F-M2.2-C1 | F-M2.2-C1 only. F-M2.1-A1 and A2 (comparator defects, LIM-96, LIM-97) were corrected; their original failing evidence is preserved and hashed |
| New limitations | | LIM-99 (a measurement-only report still carries `overall: "PASS"` in schema 2; mitigated in display) and LIM-100 (the gate is enforced architecturally, not by the language) |
| Unchanged | frozen method and its 9 sources; held-out result (same file, not rerun); default 4.0.0; candidate 7.0.0; F-M2.2-C1 open; 2.5 kHz restriction; validate-lab 146/146 PASS, 1291 checks per platform | the same |

## 3. Evidence

**Statistical (pre-registered, frozen before the run, not rerun).** Held-out run on root 6811335227627918038 at
freeze commit `adfe0c2`: FP-1 to FP-5, PD-1 to PD-3, ASSOC-1, LOC-1, LOC-2, EST-1, RES-1 and MUT-1 all PASS (14 of
14). Mutations: 10 of 10 exposed (`results/m2.2/closure/mutation_closure_matrix.json`). Earlier failed cycles
(`results/m2.2/statistics/`, `results/m2.2/cycle2/`) are kept and are part of the hashed evidence.

**CI runs** (evidence committed under `ci-evidence/`; each on Linux x64, macOS ARM64 and Windows x64; matrix result
`success/success`; validate-lab all PASS on every platform; the one xfail is F-M2.2-C1):

| Run | Commit | pytest (each platform) | validate-lab | Role |
|---|---|---|---|---|
| 46758461987 | `aa6a997` | 1001 passed, 4 xfailed | 146/146 | revision 1 (superseded, preserved) |
| **46786927017** | `f34f060` | 1645 passed, 1 xfailed | 146/146, 1291 checks | **validation evidence of revision 2** (evidence commit `3a62e0b`) |
| 46881590286 | `f820fa8` | 2077 passed, 1 xfailed | 152/152 | checkpoint 17 head; manifest still intact |
| 46900908593 | `8f69fc2` | 2242 passed, 1 xfailed | 159/159 | checkpoint 18 head |
| 48123790097 | `12e5cd5` | 2308 passed, 1 xfailed | 167/167 | checkpoint 19 head |
| 48382978814 | `1fb5659` | 3036 passed, 1 skipped, 1 xfailed | 198/198 | round 11 head (latest run) |

No file under `src/`, `tests/` or `scripts/` differs between `1fb5659` and `bcb76c9` (`git diff --name-only`).

**Integrity (11 checks, `scripts/review/m2_2_acceptance_integrity.py`).** Recorded results:
`results/m2.2/acceptance/manifest_integrity_r2.json` (at `cc05994`) and `manifest_integrity_r2_checkpoint19.json`.
Re-run in this round at `bcb76c9` on a clean tree, written to a temporary file outside the repository (no evidence
file was created or changed): **I-1 to I-11 all hold.**

**Tests run in this round** (CPython 3.13, NumPy 2.5.3, Linux x64):
- `tests/negative/test_narrowband_finding.py`, `tests/integration/test_m2_2_acceptance_record.py`,
  `tests/integration/test_m2_2_proposed_baseline_r2.py`: 16 passed, 1 xfailed (the strict F-M2.2-C1 test), 4.6 s.
- `tests/integration/test_secondary_acceptance.py`, `test_measurement_gate.py`, `test_m2_2_proposed_baseline.py`
  (revision 1): 29 passed, 15.2 s.

**Independent review.** Checkpoint 18 recommends formal bounded engineering acceptance subject to final manifest
integrity verification and owner approval; checkpoint 19 states "The independent engineering recommendation is to
accept baseline revision 2" (`docs/governance/reviews/2026-12-02_18_…`, `…_19_…`). A recommendation is not the
owner's acceptance.

## 4. The open finding F-M2.2-C1 and the scope restriction

**Finding (LIM-95, open).** In a narrow-band capture, a strong echo can be missed and the main path mis-estimated
while the frozen analyser reports the analysis as trusted. Evidence `results/m2.2/closure/narrowband_finding.json`
(SHA-256 after CRLF->LF `e18a75b992a454fd6766a31ebc5ff3b0f1ee5b42fb72843bf16f849a86856e93`), 288 cases under 7.0.0;
figures recomputed from its rows in this round:

| Upper stimulus frequency | Cases | Echo missed | Main path wrong |
|---|---|---|---|
| 1.0 to 2.2 kHz (10 values) | 160 | 55 | 46 |
| 2.5 to 20 kHz (8 values) | 128 | 0 | 0 |

- Every missed echo occurs at 1.0 to 1.5 kHz; none at 1.6 kHz or above. All 55 were reported as trusted.
- Echo gains 0.1 and 0.3; echo delays 60 to 400 samples; noise 10⁻⁵ and 10⁻³.
- Largest main-path error below 2.5 kHz: 6.4 % in amplitude, 1.10 samples in delay.
- Mechanism (recorded, not a fix): the unmodelled echo biases the main-path fit; the main arrival's mismatch term
  falls back to a leakage bound that exceeds the echo, so the echo never becomes a candidate.
- The held-out 1.25 kHz family tested weak echoes only, so the held-out PASS does not cover this case.

**Test.** `test_f_m2_2_c1_strong_echo_in_narrow_band` is a **strict** expected failure on a retained capture
(1.2 kHz, gain 0.3, 250 samples). If the behaviour ever changes, the suite fails loudly. Confirmed XFAIL in this round.

**Scope restriction that goes with acceptance.** The minimum validated upper frequency for deconvolved
secondary-path measurements is **2.5 kHz** (`MIN_VALIDATED_UPPER_HZ = 2500.0`). Below it the gate returns
`OUTSIDE_VALIDATED_BANDWIDTH` and withholds every secondary-path claim; a withheld claim is never evidence that no
echo is present. The demonstration shows that on the retained capture the raw analysis reads as "no echo", the gated
result withholds everything, and an absence check gives ERROR, not PASS.

**What stays unresolved.** The analyser itself is not corrected (it is frozen; a correction needs owner
authorisation and a new baseline revision). LIM-100 applies: a script that imports the analysis directly bypasses the
gate; such a result is marked UNGATED and rejected by the comparator.

## 5. What acceptance authorises, and what it does not

**It would authorise:**
- recording revision 2 as the accepted M2.2 **bounded engineering baseline of the laboratory** (in §6 of
  `M2_2_ACCEPTANCE_RECORD.md` and in `ENGINEERING_APPROVALS.md`, in a new commit);
- optionally, the owner creating the annotated tag `m2.2-baseline` at `24f0de9` (Claude never creates or pushes tags);
- treating M2.2 as a fixed reference: any later change to the 9 frozen sources, the 10 enforcement files or the
  hashed evidence needs a new baseline revision (the baseline tests fail on such a change).

**It would not authorise:**
- any secondary-path claim below a 2.5 kHz upper valid frequency, or closing F-M2.2-C1;
- promoting configuration 7.0.0 or changing the default from 4.0.0;
- a product measurement baseline (OWNER-011), a release, a certification, or any product change;
- a merge into `main`, a change of repository visibility, or M3;
- anything about M2.3 to M2.10, whose own limits stay as recorded (LIM-108 to LIM-113);
- removing or superseding in substance revision 1 or any historical or failed evidence.

Inherited limitations LIM-73 to LIM-100 stay in force.

## 6. Agreement with the contracts and the limitations register

- `docs/LIMITATIONS_REGISTER.md` LIM-95, LIM-99, LIM-100: this document quotes them without change. LIM-95's
  "55 of 160 … none of 128", "6.4 %" and "1.1 samples" agree with the result file.
- `docs/MATHEMATICAL_CONTRACTS.md` round-9 to round-11 decisions concern M2.3 to M2.6 and product testing; none
  alters the M2.2 frozen method, its gate or its configuration. No inconsistency found.
- LIM-108 to LIM-113 do not bear on M2.2.

## 7. Recommendation (the implementer's; the decision is the owner's)

Accept as a bounded engineering baseline with the restrictions of §4 and §5. Reasons: every integrity check still holds
seven days and four later passing CI runs (§3) after the manifest was written; the one open defect is enforced out of scope rather
than hidden; nothing later in M2 depends on a different M2.2. The case against: if strong echoes in captures
band-limited below 2.5 kHz must be measured within M2.2, the finding needs a corrective revision first.

## 8. Acceptance statement (for the owner to complete)

> I have read this package. My decision on `DSP-LAB-M2.2-BASELINE` revision 2 (commit
> `24f0de92deacfdaada02533f63b147bdf906277d`, manifest SHA-256
> `0e61ac9231c417dd7a1998f3359c98b416a22c13dd593bc8c10e7dd7b0b85d5d`) as a bounded engineering baseline of the
> laboratory, with F-M2.2-C1 remaining open, the 2.5 kHz minimum validated upper frequency in force, configuration
> 7.0.0 not promoted, 4.0.0 remaining the default, and revision 1 and all historical evidence preserved, is:
>
> **Decision:** ______________________ (accept / do not accept / accept with conditions)
>
> **Conditions or notes:** ______________________
>
> **Tag `m2.2-baseline` at `24f0de9`:** ______ (I will create it / not wanted)
>
> **Owner:** ______________________ **Date (UTC):** ______________

A decision given in the chat has the same effect. Either way it is then transcribed, with its date, into §6 of
`docs/governance/baselines/M2_2_ACCEPTANCE_RECORD.md` and `ENGINEERING_APPROVALS.md` by the integration authority.
Until that is done the record stays "PREPARED, NOT ACCEPTED".

## 9. Verification in this round, and what could not be verified

Verified at `bcb76c9` (clean tree): the manifest hash and the five other hashes quoted in §1 and §4 (recomputed
after CRLF->LF); the integrity checks I-1 to I-11; the test counts in §3 "Tests run in this round"; the F-M2.2-C1
table and magnitudes (recomputed from the result rows); the pytest and validate-lab totals of the six CI runs (read
from the committed `pytest.log` and `validate-lab.json` of each platform, and `MANIFEST.json`).

**Not verified:**
1. The CI runs on GitHub themselves. Only the evidence committed under `ci-evidence/` was read; no run page was
   opened (no network use in this round).
2. macOS and Windows results cannot be reproduced here; they rest on the committed CI evidence.
3. The held-out experiment and the 288-case finding sweep were **not rerun** (by rule; the stored results were read).
4. The full test suite was not run at `bcb76c9` in this workstream; the latest full results are CI run 48382978814
   and the round-11 regression record for `3bed849` (3036 passed, 1 skipped, 1 xfailed).
5. The statement that the independent reviewer "independently confirmed" the CI runs is taken from
   `ENGINEERING_APPROVALS.md`; only the two quoted review sentences were checked against the review files.
6. The performance figures in the manifest (worst case about 21 s) were not re-measured and are not quoted as evidence.
