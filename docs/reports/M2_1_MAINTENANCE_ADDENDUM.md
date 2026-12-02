# M2.1 maintenance acceptance addendum (V-1, V-2)

Review document 13 §5. M2.1 is not reopened. The accepted transfer-function code, comparator and M2.1 baseline manifest are unchanged. This addendum maps each verification item to its test and evidence. It also records two gaps in the comparator, found while verifying duplicate-key rejection, for an owner decision.

- **Commit verified:** `b4ea68b` (branch `development/m2-advanced`).
- **Test log:** `results/m2.1/maintenance/v1_v2_closure_tests.txt`. 133 passed, 3 strict expected failures (the two findings below).
- **Comparator:** `scripts/review/compare_platforms.py`, unchanged since `af2e0a9`.

## V-1: transfer-function diagnostics (method revision 5)

| Item | Verified by | Result |
|---|---|---|
| Stable error codes | `tests/integration/test_m2_1_maintenance_verification.py::test_v1_error_codes_are_stable_literals` | pass |
| Diagnostic precedence | `tests/negative/test_m2_1_maintenance.py::test_primary_reason_follows_the_documented_precedence` (parametrised) | pass |
| Accurate validity-mask counts | `test_v1_reported_counts_equal_the_evaluated_validity_mask` (full measurement path, counts compared with the evaluated mask) | pass |
| Multiple-cause reporting | `test_mixed_gap_and_time_variance_and_genuine_insufficient_excitation` (unexcited gap plus time variance: `NON_STATIONARY` with the `not_excited` count reported) | pass |
| Non-stationarity classification | `test_non_strict_time_variance_is_non_stationary_not_insufficient_excitation`, `tests/negative/test_final_corrections.py::test_opposing_periods_are_non_stationary_not_minus_infinity` | pass |
| Low-coherence and low-SNR classification | `test_low_snr_and_low_coherence_are_named` | pass |
| Preservation of valid estimates | `results/m2.1/maintenance/v1_valid_estimates_equivalence.json`: 16/16 cases bitwise identical to revision 4 (retained); `test_valid_estimates_and_silent_captures_are_unaffected` | pass |

## V-2: evidence comparator

| Item | Verified by | Result |
|---|---|---|
| Method metadata consistency | `tests/integration/test_compare_platforms_method_metadata.py` (24 cases: registry and revision mismatches, unsupported revisions, embedded revisions, manifest commit and registry) | pass |
| Duplicate-key rejection | Duplicate method identifiers: `test_duplicate_identifier_in_environment_is_rejected`, `test_duplicate_embedded_identifier_with_different_revisions_is_rejected`. Any duplicate key in manifest-protected evidence, and a duplicate key whose effective value conflicts in evidence without a manifest: `tests/integration/test_m2_1_closure_addendum.py` (6 cases) | pass, **except F-M2.1-A1** |
| Manifest integrity | `test_environment_edited_after_the_run_manifest_is_rejected`, `test_manifest_commit_mismatch_is_rejected`, `test_manifest_method_registry_mismatch_is_rejected` | pass |
| Configuration consistency | Injected defects `config-hash`, `config-version`, `config-overrides` (codes `CONFIG_HASH_MISMATCH`, `CONFIG_INCOMPATIBLE`); `test_disabling_a_guard_lets_its_defect_through[config-disabled:config-hash]` | pass |
| Legacy evidence compatibility | `test_legacy_evidence_keeps_its_handling_and_is_noted`, `test_legacy_v1_evidence_needs_explicit_legacy_configuration` | pass |
| CRLF normalisation | `test_crlf_checkout_of_committed_evidence_is_consistent`, `test_v2_crlf_with_a_material_edit_is_rejected`, `test_v2_lone_carriage_returns_are_not_normalised`, `test_v2_escaped_line_breaks_inside_strings_are_not_touched` | pass |
| Rejection of substantive changes | All 28 injected evidence defects re-run at `b4ea68b`. Each is rejected with its expected code before any numerical comparison, and the unmodified evidence compares 884 checks with exit 0: `results/m2.1/maintenance/comparator_closure_b4ea68b.json` (the earlier runs are kept) | pass, **except F-M2.1-A2** (a defect class not in the 28) |

**Previously accepted outputs.** `tests/integration/test_m2_1_baseline.py` (6 tests) shows the following:
- the M2.1 baseline manifest is unchanged;
- every baseline evidence file is preserved;
- the baseline configurations are still released unchanged;
- the baseline commit and tree match the git history.

## Findings (decision requested; the comparator is not changed)

**F-M2.1-A1: duplicate keys outside the method registry, in evidence without a manifest.**
- *What happens.* The comparator records every key given more than once (`_Obj.duplicate_keys`) but rejects duplicates only in `analyzer_methods`. A duplicate key whose first occurrence carries a conflicting value is accepted, with exit 0, when the evidence directory has no `MANIFEST.json`. The parser keeps the last value, which is the original.
- *Why it matters.* JSON with duplicate names is ambiguous: RFC 8259 §4 leaves the behaviour to the parser. A reviewer's tool may read the other value.
- *Exposure.*
  - All evidence produced since the manifest was introduced is hash-protected, and any duplicate key in it is rejected.
  - A duplicate whose effective (last) value conflicts is rejected with or without a manifest.
  - Only manifest-less evidence (legacy or hand-assembled) is exposed.
- *Proposed fix.* Reject any non-empty `duplicate_keys` in every loaded object with `INVALID_REPORT`, the code already used for malformed reports. Add a regression test that turns the strict expected failure `test_f_m2_1_a1_*` into a pass.

**F-M2.1-A2: a wrong-typed field ends in an uncaught exception.**
- *What happens.* `lab_revision` in `environment.json` replaced by a string makes `guard_evidence_consistency` raise `AttributeError`. The command-line comparator then exits with status 1, which its documentation reserves for "compatible; DISAGREEMENT", and reports no stable code.
- *Why it is limited.* It fails closed: nothing is accepted, and the manifest would also reject the edit.
- *Why it still matters.* It breaks the coded-rejection contract (status 2 with a code).
- *Proposed fix.* Validate the types of the fields the guards read during loading and report `INVALID_REPORT`. Add a regression test (`test_f_m2_1_a2_*`).

**Owner decision requested.**
1. Accept V-1 and V-2 as verified, with F-M2.1-A1 and F-M2.1-A2 recorded as known gaps.
2. Separately, authorise or decline the two comparator fixes as M2.1 maintenance changes.

Both fixes would change the behaviour of an accepted tool, so they are not made without authorisation.

## Correction under review document 16 (2026-12-02)

Review document 16 (§19 step 4) authorised targeted corrections of F-M2.1-A1 and F-M2.1-A2. The M2.1 numerical baseline is unchanged; only the evidence comparator (`scripts/review/compare_platforms.py`) changed.

- **F-M2.1-A1 corrected.**
  - Every JSON object of every evidence file is scanned for duplicate keys, nested objects included, with or without a manifest: `validate-lab.json`, `environment.json`, `ci-run.json` and `MANIFEST.json`.
  - A duplicate is the new stable code `DUPLICATE_KEY`. Its problem record names the file and the field as a JSONPath.
  - Duplicates inside a method registry also keep the accepted code `METHOD_REGISTRY_INVALID`.
- **F-M2.1-A2 corrected.**
  - The fields of `environment.json`, `ci-run.json` and `MANIFEST.json` are validated at load against the shape CI writes: types, nulls, array and object structure, and the required commit SHAs. A violation is `MALFORMED_EVIDENCE` naming the field.
  - A file whose whole content is `null` is malformed; it is not treated as an absent file.
  - A report that fails its schema stops the comparison before any guard reads its fields.
  - Any unexpected exception is `INTERNAL_ERROR` with exit 2, from `run()` and from the command line. Exit 1 now means only a compatible comparison that disagrees.
- **Demonstration.** With the fix in place and the strict expected-failure markers still present, the three former expected failures passed (strict XPASS; `results/m2.1/maintenance/a1_a2_fix_demonstration_xpass.txt`). The markers were then removed, and the tests are regression tests that also check the code and the field named.
- **New tests.** `tests/integration/test_comparator_malformed_evidence.py`: 41 cases covering:
  - nested duplicates in each file;
  - identical-value duplicates;
  - manifest duplicates;
  - 22 malformed-field cases;
  - 6 malformed-report cases;
  - an internal-error case;
  - acceptance of every stored three-platform CI evidence run;
  - two mutations showing each check is what produces its code.
- **Exploratory sweep** (`scripts/review/comparator_field_sweep.py`). Every field path of the four evidence files was replaced with each wrong type.
  - Two passes found further cases, all fixed with tests (LAB-CMP-MAL-007 and 008): report fields the schema leaves untyped, mixed manifest file entries, null file content, and untyped CI variables.
  - Final pass at `0cdc61c`: **1055 comparisons, every one rejected with exit 2, none accepted, none `INTERNAL_ERROR`**, in 861 s (`results/m2.1/maintenance/comparator_field_sweep_final.json`; the earlier pass is `comparator_field_sweep.json`).
- **Secondary-path guards added at the same time** (review document 16 §19 step 2): `UNGATED_RESULT` and `GATE_MISMATCH`. Validate-lab evidence carries no secondary-path results, so stored evidence is unaffected (LAB-CMP-MAL-004).
