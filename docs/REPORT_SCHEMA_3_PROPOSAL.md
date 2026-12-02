# Report schema `dsp-lab.report/3`: proposal

Status: **PROPOSAL (revision 2: candidate and controlled implementation, see the end of this document), not active.** Prepared for checkpoint 17 §3 (LIM-99). The writer, console, HTML renderer and
platform comparator stay at schema `dsp-lab.report/2`. Those files are protected by the r2 baseline (LAB-BL22R2-005),
so turning the proposal on needs owner approval and a new baseline revision (§10).

| Item | Location |
|---|---|
| Proposed schema (generated from schema 2, not edited by hand) | `docs/proposals/dsp-lab-report-3.schema.proposed.json` |
| Tool: `derive`, `migrate`, `sweep` | `scripts/review/report_schema3_proposal.py` (revision 1) |
| Tests | `tests/integration/test_report_schema3_proposal.py`, LAB-RS3-001..008 |
| Migration sweep record | `results/proposals/report_schema3_migration_sweep.json` |

## 1. Problem (LIM-99)

Schema 2 limits `summary.overall` to PASS, FAIL or ERROR. In a measurement-only report every record is
NOT_EVALUATED, for example `transfer` without acceptance checks, or a secondary-path result whose claims were withheld.
Such a report stores `overall: "PASS"` and exits with code 0. Since review document 16 the console and HTML have shown
"NOT_EVALUATED: no check evaluated" (`report.overall_label`). The JSON field has not changed, though, so anything that
reads only `summary.overall` can still mistake a measurement for a passed test. LAB-RS3-002 confirms this is still
how the current writer behaves.

## 2. Changes from schema 2

The proposed schema is produced by `report_schema3_proposal.py derive` from the current schema 2. LAB-RS3-001 checks
that the committed file is exactly that output and that only the following parts differ:

1. `schema_version`: const `"dsp-lab.report/3"`.
2. `summary.overall`: enum `PASS | FAIL | ERROR | NOT_EVALUATED`.
3. `summary.evaluated` (new, required): the number of records whose verdict is PASS, FAIL, SKIP or ERROR.
4. `summary.exit_code`: enum `0 | 1 | 2 | 3`. Code 3 is allowed only with NOT_EVALUATED (decision D3).
5. Conditionals that keep the summary consistent:
   - nothing evaluated and at least one NOT_EVALUATED record ⇒ NOT_EVALUATED;
   - NOT_EVALUATED ⇒ evaluated = 0, at least one NOT_EVALUATED record, and exit code 0 or 3;
   - PASS ⇒ 0; FAIL ⇒ 1; ERROR ⇒ 2;
   - 3 ⇒ NOT_EVALUATED.
6. `migrated_from` (new, optional, top level): `{schema_version: "dsp-lab.report/2", sha256, tool, tool_revision}`.
   It appears only on a document produced by explicit migration, never on a report the writer produced natively.

Every other property (results, records, environment, configuration, gate records) is the same as schema 2.

### 2.1 Rules that JSON Schema cannot express

These are checked by `check_semantics`, and should also be checked by the comparator once it supports schema 3:

- `total` = the sum of the counts = the number of results;
- each count = the number of results with that verdict;
- `evaluated` = PASS + FAIL + SKIP + ERROR.

### 2.2 How `overall` and the exit code are decided

The first matching row applies:

| Results | `overall` | Exit code |
|---|---|---|
| no results | ERROR | 2 (unchanged) |
| any ERROR | ERROR | 2 |
| any FAIL, or a mandatory SKIP | FAIL | 1 |
| none evaluated, at least one NOT_EVALUATED | **NOT_EVALUATED** | 0; 3 with `--require-evaluation` (D3) |
| otherwise | PASS | 0 |

This changes only the fourth row: schema 2 records PASS there. A run that consists only of optional SKIPs stays PASS,
which is the schema-2 behaviour (decision D2).

## 3. JSON writer

When activated, `report.summarize` applies §2.2 and adds `evaluated`. The writer stamps `dsp-lab.report/3`, and the
change is released with a tool-version increment. The writer never writes `migrated_from`. Every report already
stored stays schema 2 and keeps its stored value.

## 4. Console (CLI)

- **Schema-3 reports:** the console prints `Overall:` from the stored field. `overall_label` simply returns that value.
- **Schema-2 reports:** the console keeps today's derived label, with a suffix that names the stored value, for
  example "NOT_EVALUATED (schema 2 stores PASS)". The stored value is never rewritten.
- **New option `--require-evaluation`:** turns NOT_EVALUATED into exit code 3 (D3). The validation and acceptance
  commands in CI pass it, so a validation that evaluates nothing cannot exit 0.

## 5. HTML

- **Schema-3 reports:** the headline shows the stored `overall`. NOT_EVALUATED uses the existing style: dark text
  #191919 on light grey #c2c2c2, with the "·" mark. That keeps it readable without relying on colour.
- **Schema-2 reports:** the headline keeps today's derived display and adds the same "schema 2 stores PASS" note as
  the console.
- A migrated document gets a provenance line: "migrated from schema 2, original SHA-256 …".

## 6. Exit codes (decision D3)

| Option | NOT_EVALUATED exits with | Effect |
|---|---|---|
| **(a) recommended** | 0 by default; 3 with `--require-evaluation` | Measurement scripts are unaffected. CI validation must name the flag. No outcome reuses FAIL's code 1, because nothing failed |
| (b) | always 3 | Strictest. Every script that uses `transfer`, `spectrum` and similar commands as measurements breaks |
| (c) | always 0 | No change to exit-code semantics. Only the JSON field and the display become explicit |

Codes 0, 1 and 2 keep their schema-2 meaning in every option.

## 7. Comparing evidence

`scripts/review/compare_platforms.py` is frozen at r2. It accepts only schemas 1 and 2. LAB-RS3-008 shows that a
schema-3 report is INVALID_REPORT ("unknown schema_version") and that a schema-2/schema-3 pair is SCHEMA_MISMATCH.
Nothing can therefore be compared silently today. Once schema 3 is activated, a new comparator revision would:

1. add schema 3 to `SCHEMAS` and run `check_semantics`;
2. keep SCHEMA_MISMATCH: reports with different schema versions are never compared as the same revision;
3. add a MIGRATION_MISMATCH code for a mix of native and migrated documents, or for migrations by different tool
   revisions. A migrated document is compared only with documents migrated from the same CI run;
4. keep schema-2 comparisons and every existing problem code exactly as they are, including UNGATED_RESULT and
   GATE_MISMATCH. Historical comparisons are reproducible with the r2 comparator.

## 8. Migration strategy

- **Never in place.** `migrate` refuses an output path equal to its input and refuses to overwrite an existing file
  (LAB-RS3-007). Historical evidence stays schema 2 permanently. Its bytes are protected by the r1 and r2 baseline
  tests.
- **Explicit and recorded.** A migrated document carries `migrated_from`, which names the original's SHA-256, the
  tool and the tool revision. The original remains the authoritative evidence.
- **Validated on both sides.** The input must be a valid schema-2 report. The output must be valid under schema 3 and
  pass `check_semantics`. A schema-2 summary that is internally inconsistent is refused, for example nothing evaluated
  but overall ERROR.
- **On demand only (D5).** No bulk migrated copy of historical evidence is committed. A consumer that needs schema 3
  migrates the files it uses into its own working area.
- **Sweep.** `report_schema3_proposal.py sweep` migrates every stored schema-2 report into a temporary directory,
  re-hashes the originals and records the outcome per report. Results are in §11.

## 9. Compatibility requirements

| ID | Requirement | Evidence now |
|---|---|---|
| CR-1 | Schema-2 reports remain valid schema-2 documents and are never modified | LAB-RS3-002/003/004; sweep re-hash; r1/r2 baseline tests |
| CR-2 | No reader treats a schema-2 report as schema 3, or the reverse; every reader branches on `schema_version` | LAB-RS3-006 |
| CR-3 | Schema 3 is only produced by explicit migration (with provenance) or by the activated writer | LAB-RS3-003, 007 |
| CR-4 | A report with evaluated checks migrates with its overall and exit code unchanged | LAB-RS3-004; sweep |
| CR-5 | A measurement-only report becomes NOT_EVALUATED; an empty result set stays ERROR | LAB-RS3-003, 007 |
| CR-6 | `overall`, `exit_code` and `evaluated` are mutually consistent | LAB-RS3-005 |
| CR-7 | Codes 0, 1 and 2 keep their meaning; 3 is reserved for NOT_EVALUATED | schema conditionals; §6 |
| CR-8 | Comparing different schema versions is refused | LAB-RS3-008 (current comparator) |
| CR-9 | The display of historical reports keeps today's mitigation and adds no new interpretation | §4, §5 (at activation) |
| CR-10 | Activation is a recorded change: tool version, new baseline revision, owner approval | §10 |

## 10. How activation would proceed (only after approval)

1. The owner approves the proposal and decisions D1–D5.
2. New revisions of `report.py`, `cli.py` and `html.py` (§3–§5), and of `compare_platforms.py` (§7). These files are
   r2-protected. Changing them requires explicit authorisation and a new baseline revision that supersedes r2 without
   altering it.
3. LAB-ACC-006 is r2-protected and asserts `overall == "PASS"` for schema 2. It is not edited. A new acceptance test
   asserts the schema-3 behaviour, and the schema-2 assertion stays valid for schema-2 output.
4. CI passes `--require-evaluation` to validation and acceptance commands (if D3 option (a) is chosen).
5. The binding CI on all three platforms produces schema-3 evidence. Baselines record the schema version of their
   evidence.

## 11. Results to date

- **Tests:** LAB-RS3-001..008 pass (13 tests, about 17 s). The suite covers only the r2-baseline CI run's reports, to
  keep billable CI time down. The full sweep is a recorded command.
- **Sweep:** see `results/proposals/report_schema3_migration_sweep.json`. It gives the number of reports, how many
  migrated, any change of overall, and confirms that no original changed. It runs on the committed head with a clean
  tree.
- **Stored evidence:** no stored report is measurement-only, so the migration leaves every stored overall unchanged.
  A measurement-only report is generated in the tests by the unchanged CLI.

## 12. Decisions for the owner

- **D1.** Adopt `dsp-lab.report/3` with an explicit NOT_EVALUATED overall status. *Recommended.*
- **D2.** Count SKIP as evaluated. An all-optional-SKIP run stays PASS, as in schema 2. *Recommended*, because it
  keeps the change scoped to LIM-99. The alternative, "PASS requires at least one PASS", would be a separate change.
- **D3.** Exit-code option (a), (b) or (c) from §6. *(a) recommended.*
- **D4.** Activation vehicle: a tool-version increment plus a new baseline revision.
- **D5.** Migrate historical evidence on demand only; commit no bulk migrated copies. *Recommended.*

## 13. Limitations

- This is a proposal: LIM-99 stays open until it is activated.
- `check_semantics` is not yet part of the comparator (§7).
- The schema cannot express the arithmetic rules in §2.1.
- The sweep covers the reports stored at its commit. Reports committed later by CI are covered by re-running it.

## Revision 2 (checkpoint 18 §3): recommended decisions and controlled implementation (INACTIVE)

Checkpoint 18 recommends the decisions below. **The owner retains approval, and nothing is active.**

| Decision | Recommendation (checkpoint 18) | Implemented as |
|---|---|---|
| D1 | adopt schema 3 | candidate schema `schemas/candidates/dsp-lab-report-3.schema.json`, revision 2 |
| D2 | **reconsidered.** Acceptance must not be granted when no applicable test has passed | `overall` PASS needs at least one PASS record. A report in which nothing passed and nothing failed (only NOT_EVALUATED and optional SKIP) is NOT_EVALUATED. `evaluated` now counts PASS + FAIL + ERROR; a SKIP is not an evaluation. This revises §2.2 row 4 and decision D2 of revision 1 |
| D3 | option A | exit 0 for measurement-only operations; exit 3 when evaluation is required (`summary.evaluation_required = true`) and nothing was evaluated |
| D4 | versioned activation with a new baseline revision | §10 below; `dsp_lab.reporting.schema3.ACTIVE = False` |
| D5 | on-demand migration only | `report_schema3_proposal.py migrate` (tool revision 2); no bulk migrated copies |

**Overall and exit code (revision 2).** The first matching row applies:

| Results | `overall` | Exit code |
|---|---|---|
| empty | ERROR | 2 |
| any ERROR | ERROR | 2 |
| any FAIL, or a mandatory SKIP | FAIL | 1 |
| no PASS record | NOT_EVALUATED | 0; 3 when evaluation is required |
| otherwise | PASS | 0 |

**Explicit evaluation.** Product acceptance and certification-related workflows must run with evaluation required;
nothing else may serve in their place (`REQUIRE_EVALUATION_WORKFLOWS` in `schema3.py`). At activation:
- the CI binding run passes `--require-evaluation` to validate-lab;
- every acceptance or certification command does the same.

### Controlled implementation (inactive, protected files untouched)

| Part | Where | State |
|---|---|---|
| Schema-3 semantics: summary, native upgrade, display dispatch | `src/dsp_lab/reporting/schema3.py` | implemented, `ACTIVE = False` |
| Candidate schema, revision 2 | `schemas/candidates/dsp-lab-report-3.schema.json` | generated by `report_schema3_proposal.py derive`. Revision 1 is kept in `docs/proposals/` |
| Migration and sweep | `scripts/review/report_schema3_proposal.py` (tool revision 2) | implemented |
| Comparator revision prototype | `scripts/review/compare_platforms_s3.py`: SCHEMAS plus schema 3; `schema3_semantics` and `migration` (MIGRATION_MISMATCH) guards | prototype wrapper around the unchanged comparator |
| Writer, console, HTML, comparator | `report.py`, `cli.py`, `html.py`, `compare_platforms.py` | **unchanged** (r2-protected). Activation edits them under D4 |

### Compatibility tests

**LAB-RS3I-001…006:**
- **Inactive:** the writer emits schema 2, and the CLI has no `--require-evaluation` yet.
- **Rules:** the overall and exit rules hold in 9 cases, including all-optional-SKIP (D2) and evaluation required (D3).
- **Native reports:** written by the unchanged writer, they upgrade to valid schema-3 documents. A lab run is PASS; a
  measurement-only report is NOT_EVALUATED with exit 0, or 3 when evaluation is required.
- **Native against migrated:** for every report of binding run 46881590286 the native upgrade equals the explicit
  migration.
- **Comparator prototype:**
  - it accepts three migrated platform reports, with the same check count as schema 2;
  - it refuses a native/migrated mix (MIGRATION_MISMATCH) and an inconsistent summary (INVALID_REPORT);
  - the unchanged comparator still refuses schema 3;
  - schema-2 comparisons are unchanged through the prototype.
- **Display:** dispatches on `schema_version`.

**LAB-RS3-001…008:** kept. LAB-RS3-001 now checks both revision 1 (preserved) and the revision-2 candidate.

### Activation procedure (only after owner approval of D1–D5)

1. Release a tool version that changes:
   - `report.build_report`, to call `schema3.upgrade` (with `require_evaluation` from the CLI);
   - `cli.py`, to add `--require-evaluation` and print `schema3.display_overall`;
   - `html.py`, to show the headline from `display_overall`;
   - the comparator, to merge `compare_platforms_s3`'s guards into a new revision.
2. Record a new M2.2 baseline revision, r3. It supersedes r2 without altering it, because those four files are
   protected by LAB-BL22R2-005.
3. Change CI: binding runs pass `--require-evaluation`.
4. Write a new acceptance test for the schema-3 behaviour. LAB-ACC-006 (schema 2) stays as it is.

### Results

- **Tests:** LAB-RS3I-001…006 and LAB-RS3-001…008 pass.
- **Sweep (revision 2):** see `results/proposals/report_schema3_migration_sweep_r2.json`, recorded on a clean tree.

