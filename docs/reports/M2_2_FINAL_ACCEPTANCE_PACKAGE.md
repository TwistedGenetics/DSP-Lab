# M2.2 final acceptance package (corrective cycle 3) — submitted for independent review

**This package is evidence for the independent reviewer and the product owner. It is not an acceptance, an approval
or a certification.** M2.2 is not finally accepted; configuration 7.0.0 is a candidate (not approved, not the default,
not promoted); nothing has been merged into `main`; no M2.3 production code or M3 work exists; no product repository
was touched.

> **Targeted closure (review document 13).** This package is updated by `docs/reports/M2_2_TARGETED_CLOSURE_REPORT.md`, which is the current source of truth where the two differ.
>
> - **Mutations:** 10 of 10 are now exposed, three of them at contract level.
> - **M2.1:** maintenance addendum delivered.
> - **Limitations:** enforced by the measurement-validity gate.
> - **Runtime budgets:** provisional budgets adopted.
> - **Evidence retention:** policy written.
> - **New finding F-M2.2-C1:** narrow-band self-masking, scope-restricted, decision requested.
> - **Baseline:** proposed M2.2 baseline manifest; the tag is proposed, not created.
>
> Rows of §3 and §7 changed by the closure are marked *(closure)*. The text of cycle 3 is otherwise kept as submitted.

## 1. Identification

| Item | Value |
|---|---|
| Repository / branch | TwistedGenetics/DSP-Lab, `development/m2-advanced` |
| Baseline at receipt of review document 12 | `bb29268` |
| Frozen candidate (freeze commit) | `adfe0c2` — configuration 7.0.0 SHA-256 `c0db2209bba1ad3f3a6518cfc87594f0fdb0b39d503330378bcf1edd9ea26016`; `impulse.secondary-paths` revision 3; `results/m2.2/cycle3/FROZEN.json` (criteria SHA-256 `8da41f76e05860afcf388b7a09d25c762cf4677a759fec46a3bc101a4bca0fdb`) |
| Held-out result commit | `0616867` (`results/m2.2/cycle3/heldout.json`, run at `adfe0c2`, clean tree) |
| Method revisions | `impulse.secondary-paths` 3 (selections absent from 5.0.0 / 6.0.0 reproduce revisions 1 / 2 bitwise); `transfer.h-estimate` 5 (unchanged in this cycle) |
| Environment of the binding runs | Linux x86-64, CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1, 2 worker processes |
| CI | m1-core success on the code pushes of this cycle (runs 46693589320, 46715519008, 46722330717; the last on `0616867`, which contains every code change of the cycle); m2-statistics routine run 46715519135, held-out run 46722330710 |
| Reports | `M2_2_CYCLE3_CORRECTIVE_REPORT.md`, `M2_2_CYCLE3_STATISTICAL_VALIDATION.md`, `M2_2_PERFORMANCE_REPORT.md`, `M2_2_MUTATION_VALIDATION.md`; `docs/M2_3_IMPLEMENTATION_PLAN.md`, `docs/MEASUREMENT_MATHEMATICS.md`, `docs/MEASUREMENT_CONFIGURATION.md`, `docs/LIMITATIONS_REGISTER.md` |

## 2. Mathematics and independent references

- Noise-weighted re-estimation: frequency-domain GLS (Kay 1993; Pintelon and Schoukens 2012); attainability of the full
  Fisher bound shown with an independent SciPy weighted estimator (`results/m2.2/cycle3/crb_verification.json`).
- Symmetric-mirror rule: paired-echo theory (Wheeler 1939); rule and limits in Mathematics, Revision 3.
- Bounded pursuit search: a convergence safeguard (Proposed, documented with its rejected alternative).
- Statistics: Clopper and Pearson 1934 (exact binomial intervals, one-sided FP-5); exact McNemar (MUT-1); Cramér–Rao
  standardisation (cycle-2 `crb_delay`, unchanged).
- Ground truth throughout: device definitions (delays, amplitudes, tap patterns) and analytic bounds; production DSP
  is never its own reference.

## 3. Results against review document 12 §19

| §19 condition | Evidence | State |
|---|---|---|
| LOC-1 passed under a defensible statistical model, or a reviewed bounded limitation | Criterion unchanged; held-out p95 \|z\| 1.61–2.08 ≤ 3 (calibration 1.56–2.26); CRB verified with nuisance parameters; weighted estimator attains the bound | **Passed** on fresh held-out data |
| Intended false-positive claims supported | FP-5 pre-registered (one-sided, n = 4000, power 0.978 at 0.5 %): held-out 2/4000, upper bound 0.157 % < 1 %; FP-1…3 kept as consistency tests | **Supported** for the generator population (LIM-74) |
| Filter ringing and genuine arrivals distinguished | Ringing fixtures (11 families, 528 analyses): trusted false arrivals 4 → 2; genuine echoes detected 162 → 167 of 396; cycle-2 FIR end-tap false positives removed | **Improved, with bounded limitations** LIM-86, LIM-88 |
| Required mutation defects exposed or individually justified | 7 of 10 exposed by deterministic counterexample tests; 3 not exposed, with evidence and a decision request; MUT-1 passes. *(closure)* The remaining 3 are exposed at contract level (`ignore_M` also end to end): 10 of 10 (`results/m2.2/closure/mutation_closure_matrix.json`) | **Exposed** *(closure)* |
| Worst-case performance investigated and improved | Profiled (convergence cycling); 77 s → 21.3 s worst case; identical-output optimisations verified bitwise; budget proposal. *(closure)* Provisional budgets adopted and met; orchestration-layer guard (`docs/governance/RUNTIME_POLICY.md`) | **Improved**; provisional budgets adopted *(closure)* |
| Identical-input cross-platform comparisons established | Archive + hash verification + generate-once workflow; routine: 0 outcome differences on 3 platforms; full held-out: 0 outcome differences in 7174 captures on 3 platforms, identical verdicts (all PASS) | **Established**; generation across machine types is not bit-identical for sweeps (LIM-94) |
| Fresh held-out evidence preserved | Root from the freeze commit, run once, archive digests committed, result committed | **Preserved** |
| Existing accepted measurements unchanged | 5.0.0 / 6.0.0 outputs bitwise identical before and after cycle 3 (14/14); M2.1 valid estimates bitwise identical to revision 4 (16/16); 28/28 injected evidence defects rejected; M1–M2.1 test suites pass | **Unchanged** |
| M2.1 maintenance evidence complete | V-1 and V-2 items of §13 each tested or evidenced; original 28 injected defects retained | **Complete** (for review) |
| Configuration changes traceable | 7.0.0 = 6.0.0 + three documented selections; hashes in index and tests; frozen record | **Traceable** |
| Remaining limitations documented | LIM-85…92 added; earlier rows updated in the register | **Documented** |

## 4. Cross-platform held-out on identical inputs

Run 46722330710 (`[statistics-heldout]` on `0616867`): one Linux x64 job regenerated the held-out captures from the
frozen root and compared them with the committed digests; macOS ARM64, Windows x64 and Linux x64 then analysed that
archive. Outcome (`results/m2.2/cycle3/ci/run-46722330710-*.log`):

- the three platforms analysed one identical archive: **0 outcome differences in 7174 captures, all 14 criteria PASS
  on every platform**, trusted false arrivals 2/4000 on each; estimates agree typically within 2 × 10⁻⁵, except two
  untrusted ill-conditioned arrival pairs (largest difference 0.054; LIM-93);
- generation was **not** bit-identical to the development container for the sweep captures (3134 of 7174 differ at
  rounding level; all direct captures identical): the binding local held-out and the CI held-out analysed slightly
  different sweep inputs, with the same verdicts and the same trusted false-positive count (LIM-94).

## 5. Failed cases and statistical limits

- Held-out trusted false arrivals (2) and calibration (6) are listed with device, noise kind and delay in the
  statistical report; none in the direct mode.
- PD-1 at a/σ = 6 and 7 lies at the lower edge of the theoretical interval (166 in [165, 193]; 193 in [192, 200]).
- Untrusted / ambiguous reporting (FP-U) 9.0 % of echo-free held-out responses; minimum-phase FIRs 26 %.
- Development-fixture failures of the correct analyser (dispersive high-SNR echoes, weak echoes next to dispersive
  echoes, deep notch) are recorded in the mutation report and the limitations register.

## 6. Reproduction

See the statistical validation report §5 and each report's reproduction section. Unit and integration tests:
`PYTHONPATH=src python -m pytest tests` (development container: analytic + negative 678 passed and integration 176
passed at `0a5407f`; the secondary-path, mutation-counterexample and M2.1 verification modules re-run at `2ef878b`;
m1-core CI on macOS ARM64, Windows x64 and Linux x64 passed on `0616867`).

## 7. Open decisions (for the reviewer and the owner)

1. Accept or reject 7.0.0 / revision 3 as the M2.2 candidate for final acceptance; approval and any promotion of the
   default remain owner decisions.
2. Specification decision for `ignore_amplitude`, `ignore_delay`, `ignore_M`. *(closure: resolved by the contract-level tests.)*
3. Runtime budget. *(closure: provisional budgets adopted by review document 13.)*
4. Whether LIM-86 (sensitivity next to dispersive main paths) and LIM-88 (truncated FIR with a mirror-side echo) are
   acceptable bounded limitations for M2.2, or require further corrective work. *(closure: accepted as bounded by
   review document 13; now enforced by the measurement gate. New: F-M2.2-C1 / LIM-95, decision requested.)*
5. Artifact storage policy for full-size archives (LIM-92), and whether generation must be made bit-reproducible
   across CPU types (LIM-94: e.g. a stored stimulus instead of regenerating it).
6. Owner repository actions of §17 (`docs/governance/OWNER_REPOSITORY_PROTECTION.md`): `m2.1-baseline` tag, `main`
   ruleset with required checks, force-push and deletion prevention, dependency graph and Dependabot.
