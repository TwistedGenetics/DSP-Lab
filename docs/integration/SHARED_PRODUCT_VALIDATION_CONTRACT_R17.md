# Shared DSP-Lab product validation contract, initial specification (round 17 direction s14, R4-INT)

| Item | Value |
|---|---|
| Status | **Initial engineering specification for review.** It approves nothing, changes no product repository and adds no shared code dependency. Builds on `governance/PRODUCT_INTEGRATION_RECORD_STANDARD_R16.md` (the per-integration record) by adding the per-build validation contract |
| Machine-readable form | candidate schema `schemas/candidates/product-validation-manifest-0.schema.json` (`tg.product-validation/0`); example `docs/integration/examples/twisted_tracker_tb3_example.json`; test INT-PVM-R17-01 (the example validates; four planted defects are rejected) |
| Coordination with TG-Development | read only, at `development/phase-c-prep` `da600ae` (2026-12-08). TG-Development holds the TG Build Manager design (BM-001). Its development is **suspended** (BM-OWNER-009: "development suspended, package 9 withdrawn"). Nothing here depends on it. Where it overlaps it agrees: its resource design (07 s5) runs each Windows job in a job object with BELOW_NORMAL priority, a CPU-rate hard cap, a job memory limit and kill-on-close, the same mechanism as DSP-Lab's `M2_5_CPU_RESOURCE_CEILING_R17.md`. If the Build Manager resumes, its evidence procedure is the natural carrier for the manifests below |
| Repositories (all read-only from DSP-Lab) | Paula-s-Revenge (Twisted Tracker), SONIC-VAULT, Mutator, Mutator-X, Crafty-Synth (CRAFTY), Twisted-Helix (HELIX), Choppage (CHOPPAGE); future shared DSP engines |

## 1. Principles (from the direction)

1. **One laboratory.** Measurement code lives in DSP-Lab only; products export renders, logs and build metadata, and
   DSP-Lab analyses them through read-only adapters (driver builds against a read-only checkout, as for Twisted
   Tracker). No product carries a copy of a DSP-Lab analyzer.
2. **Independent release schedules.** A product's validation runs against its own build commit; no product waits
   for another or for a DSP-Lab release.
3. **No identical DSP.** Each engine declares its acceptance profile (P1–P4) and its intentional characteristics;
   characterisation under a heritage or character profile is never judged by transparent-reference thresholds
   (heritage policy; R4-HER).
4. **Four decisions kept apart** in every manifest: engineering recommendation, verified acceptance, owner
   authorisation, release approval (separate fields, each with its own state).
5. **Immutable references.** Reference collections are versioned; an original is never overwritten or regenerated;
   new coverage is a new collection (as the 152 and SUP-GRIT-R1).
6. **Read-only.** DSP-Lab never changes a product repository without that product's explicit authorisation.

## 2. The contract: what every validated product build records

| Field (direction s14) | Manifest member | Rule |
|---|---|---|
| Product identity | `product` (name, repository, platform class, release schedule = independent) | platform class decides which parts apply (firmware has no plug-in host; native performance differs) |
| Source and shared-engine versions | `build` (source commit, label, shared engines with versions and commits, DSP-Lab commit) | evidence is labelled by build; nothing is attributed to a build that does not contain it |
| Engine-specific acceptance profiles | `engines[]` (engine, P1–P4, heritage flag, options) | no engine is P1 unless declared and independently approved |
| Reference stimuli | `stimuli[]` (closed-form, reference render or capture; hash; collection) | closed forms preferred; renders identified by hash |
| Expected intentional DSP characteristics | `engines[].intentional_characteristics` | measured and characterised, never corrected |
| Regression requirements | `regression` (immutable reference collections with count and passes; named tests) | bit-identical where the profile requires it; cross-platform floats only under LIM-21 where the contract permits |
| Measurement uncertainty | `uncertainty.status` (`not_estimated` / `statistical_only` / `budget`, the M2.10 record) | no `budget` outside a validated domain |
| Native performance requirements | `native_performance` (state, platforms, rates, buffers, label) | never claimed when the output is not accessible (`not_measured`, label `unknown`) |
| Evidence manifests | `evidence[]` (path, SHA-256, verified/inferred/unknown) | every claim points to hashed evidence |
| Independent engineering acceptance | `decisions.verified_acceptance` | given only by the independent reviewer |
| Release traceability | `decisions.release_approval` with reference, plus `build.source_commit` | a release names the manifest's hash |

## 3. Adoption levels (each product moves at its own pace)

| Level | What exists | Twisted Tracker today |
|---|---|---|
| 0 | identity and build manifest | yes (this example) |
| 1 | immutable reference collection and bit-identity regression | yes (152; SUP-GRIT-R1 designed) |
| 2 | characterisation under declared profiles with DSP-Lab analyzers | partly (STOP, tails, GRIT probe) |
| 3 | native performance under the measurement specification | specified; output not yet accessible (LIM-122) |
| 4 | release traceability: release approval names the manifest hash | not yet |

The other products start at level 0 when their own sessions choose to; DSP-Lab does not create manifests in their
repositories.

## 4. Product notes (to be confirmed by each product session; nothing here was read from those repositories)

| Product | Likely first use of the contract | Open point |
|---|---|---|
| Twisted Tracker | the reference case (levels 0–3) | native output access |
| SONIC-VAULT | sample-level analysis (levels, stereo) through M2.7/M2.10 | which processing it applies to audio |
| MUTATOR, MUTATOR X, HELIX | synth engines and effects: M2.8/M2.9 characterisation under character profiles | engine list and profiles |
| CRAFTY | firmware: offline render of the engine where available; native performance not comparable with desktop | how renders are obtained |
| CHOPPAGE | slicing and transients: deterministic regression of slice points (saved points never moved) | reference set |
| Future shared engines | the `shared_engines` member: one engine version validated once, then referenced by every product that uses it | where shared engines live (not decided; no shared-core dependency without approval) |

## 5. For the reviewer

Whether `tg.product-validation/0` (candidate) is the right basis; whether the four decision fields and the
immutable-collection rule are sufficient; and the adoption levels. Nothing is adopted until reviewed; the owner
decides which products adopt it and when.
