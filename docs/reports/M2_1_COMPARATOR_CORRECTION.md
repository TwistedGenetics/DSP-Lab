# M2.1 comparator correction (review document 16)

This record is separate from `docs/reports/M2_1_MAINTENANCE_ADDENDUM.md`. That addendum is evidence protected by the proposed M2.2 baseline manifest (`docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed.json`, LAB-BL22-003) and stays unchanged. It records findings F-M2.1-A1 and F-M2.1-A2 as they were; this file records their correction.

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
