# M24-ET2-06 cross-platform tolerance: verification of the actual diff (round 16 CP2 direction s11)

| Item | Value |
|---|---|
| Direction | s11 (`reviews/2026-12-10_22_…`, SHA-256 `d10de40b…`; R-TOL): verify the diff before the change is relied on |
| Change verified | commit `e87a95d` (finding F-R16-1), read through the GitHub API on 2026-12-10 |
| Method | the full commit file list and patch; the committed record `results/research/m2_4/e_t1_free_law_check.json`; pytest 9.1.1's `approx` semantics; the M2.5 comparator's constant |

## Result: all five conditions hold (verified)

| Condition | Evidence | Holds |
|---|---|---|
| The float comparison uses the documented 10⁻⁸ relative tolerance | One line changed: `pytest.approx(…two_sided_p, rel=1e-12)` → `rel=1e-8`. With `rel` given and `abs` not, pytest uses max(rel × \|expected\|, 10⁻¹²). The compared p-values are 0.7341 (m3) and 0.9784 (configured), so the bound in force is the relative one, 7.3 × 10⁻⁹ and 9.8 × 10⁻⁹; the absolute floor never binds. 10⁻⁸ relative is the bound already used for cross-machine records (`scripts/m2_5/compare_platform_records.py`, `REL = 1e-8`, citing LIM-21's observed 10⁻¹⁵ to 10⁻⁸) | yes |
| Counts stay exact | `again[kind]["pooled"]["count"] == …` unchanged (`==`) | yes |
| Verdicts stay exact | `again[kind]["all_consistent"] == …` and `all(d["result"]["record_checks"].values())` unchanged | yes |
| No measurement or acceptance threshold changed | The commit touches one file, `tests/analytic/test_m2_4_trusted_gate_tail_calibration.py` (+4 −1: the `rel` value and a three-line comment). No file in `src/`, no configuration, no script, no record | yes |
| The original failed CI evidence is retained | Run 48641754344 (head `337b904`) is still listed on GitHub as `failure`; its evidence is committed at `ci-evidence/run-48641754344-337b904b8fab2a4d33ea5aacfe197960a767e8fb/` (manifest, comparison, the three platform results) | yes |

## Notes

- The observed macOS ARM64 difference was 2.7 × 10⁻¹² relative: about 3700 times inside the new bound, and above the
  old 10⁻¹² bound only because that bound was tighter than any cross-machine evidence supports (LIM-98).
- **Wording (inferred, no change made):** LIM-21 records *observed* differences (10⁻¹⁵ to 10⁻⁸ between machines; one
  measured-value difference of 1.6 × 10⁻⁸ in an older example). The 10⁻⁸ relative bound is the project's established
  comparison convention for recomputed records (M2.5 comparator, the CLAUDE.md standing rule), not a configured
  tolerance: configuration 4.0.0 and 8.0.0 `platform_numerical` require identical verdicts and a spread of at most
  0.1 of each measurement's own tolerance. The two do not conflict. If the reviewer wants the convention written into
  LIM-21 itself, that is a one-line register edit.
- No general tolerance relaxation was introduced: no other comparison changed in `e87a95d` or since.
