# Shared product validation interface `tg.product-validation/1` (V1.0 direction s6)

**Status: release candidate of the interface, for independent review.** It changes no product repository and adds no
shared code dependency. It supersedes the round 17 candidate `/0` (`SHARED_PRODUCT_VALIDATION_CONTRACT_R17.md`, whose
principles s1 and adoption levels s3 stand) by making it usable: a versioned schema, a working validator with a
command line, and a demonstrated reference integration. The owner decides which products adopt it and when.

## 1. What a product build records (one manifest per validated build)

| V1.0 element | Manifest member | Rule the validator enforces |
|---|---|---|
| Versioned schema | `schema_version` = `tg.product-validation/1` | unknown versions refused (exit 2) |
| Product identification | `product` (name, `TwistedGenetics/<repo>`, platform class, release schedule `independent`) | pattern and enumeration |
| Source commit identification | `build.source_commit`, `build.label`, `build.shared_engines[]` | hex commit |
| Engine identity and version | `engines[]` (engine, **version**, optional source commit) | version required |
| Acceptance-profile selection | `engines[].profile` P1–P4 and `heritage` | a heritage engine only under P2/P3, and P2/P3 always heritage: never judged by transparent thresholds |
| Reference stimuli | `stimuli[]` (closed-form, reference render, capture) | a render or capture is identified by SHA-256 or collection |
| Expected intentional DSP characteristics | `engines[].intentional_characteristics` | measured and characterised, never corrected |
| Measurement configuration | `measurement` (configuration version and SHA-256) | a version this DSP-Lab knows must carry its released hash |
| DSP-Lab identity | `build.dsp_lab` (version, commit) | required |
| Evidence hashes | `evidence[]` (path, SHA-256, verified/inferred/unknown) | every result's evidence listed; with `--evidence-root` every hash recomputed; paths may not leave the root |
| Regression results | `regression.reference_collections[]` (count, passed, failed, not_run; immutable) and `regression.results[]` (test, engine, PASS/FAIL/ERROR/SKIP/NOT_RUN/UNSUPPORTED, evidence) | collections immutable; engines declared |
| Unsupported conditions | `unsupported_conditions[]` | listed, never counted as passed |
| Native performance evidence | `native_performance` (state, label, platforms, rates, buffers, metrics: CPU median/p95/p99/max, missed deadlines, underruns, peak memory; evidence) | measured ⇒ metrics, evidence, verified/inferred label; not measured ⇒ label unknown, no metrics |
| Uncertainty | `uncertainty.status` | `budget` only with a validated-domain reference |
| Acceptance status | `acceptance.status` (engineering status) | **must equal the status derived from the results**: NOT_EVALUATED (nothing), FAIL, ERROR, INCOMPLETE (anything skipped, not run, unsupported or unaccounted), PASS only when complete. **A supplied PASS never stands over failed or missing evidence (F-V1-6, RC2):** a PASS result needs its `evidence`; PASS is derived only with `--evidence-root` and every listed file found with its hash; a result whose evidence is a DSP-Lab JSON report is judged by the more conservative of the report's verdict and the declared one, and a difference is an error (INT-PVI-08) |
| Four decisions | `decisions` (engineering recommendation, verified acceptance, owner authorisation, release approval) | given/refused needs by, date, reference; verified acceptance only on a complete PASS; release approval needs both verified acceptance and owner authorisation |

Machine-readable: `src/dsp_lab/schemas/product-validation-1.schema.json` (also `dsp-lab-product schema`); the
schema holds the structure, the validator (`dsp_lab.integration.manifest`, standard library only) holds both layers.

## 2. Commands (verified at this release candidate; see `docs/OPERATIONS_GUIDE_V1.md`)

```
dsp-lab-product validate MANIFEST.json --evidence-root DIR [--json RESULT.json]   # 0 valid, 1 invalid, 2 unreadable
dsp-lab-product migrate OLD_V0.json --out DRAFT_V1.json                           # lists what to complete
dsp-lab-product schema > product-validation-1.schema.json
python scripts/integration/reference_integration.py --out DIR [--break-engine]    # the reference integration
```

## 3. Demonstration: isolated reference integration (no product repository involved)

`scripts/integration/reference_integration.py` plays a product end to end: an ideal gain 0.5 and 3-sample delay
(`ref-gain-delay` 1.0.0, P1) renders DSP-Lab closed-form stimuli; DSP-Lab measures level and frequency (sine) and
delay (impulse) with its own analyzers through the command line; a bit-identity regression compares the impulse
render with the immutable collection `ref-gain-delay renders` v1 (exactly representable samples, so identical on
every platform); the manifest is written and validated with every hash recomputed. Result: derived status **PASS**.
Negative control `--break-engine` (gain 0.501): level and bit identity FAIL, derived status **FAIL**, and declaring
PASS is rejected. Example output committed in `examples/reference_integration_v1/` (WAV files are not committed; they
are regenerated by the script). Tests INT-PVI-01..07.

The Twisted Tracker example (`examples/twisted_tracker_tb3_example.json`, /0) remains as the product example; its
migrated draft lists what the product session must complete (engine versions, configuration, per-test verdicts).

## 4. Compatibility and migration policy

| Rule | |
|---|---|
| Versioning | `tg.product-validation/N`; a change that makes a valid manifest invalid, or changes a member's meaning, is a new N. Adding an optional member is not |
| Reading | this DSP-Lab reads `/0` (structure only, never a status, with a "superseded" warning) and `/1` |
| Migration | `/0` → `/1` by `dsp-lab-product migrate`: the draft keeps every recorded value, invents nothing, sets NOT_EVALUATED and lists the missing members; it validates only when they are completed |
| Retention | a published manifest is never rewritten; a corrected one is a new manifest that names the old one's SHA-256 in `notes` |
| Deprecation | `/0` is read until the owner retires it; no product has adopted it |
| Schema changes | reviewed independently before release, like a measurement revision |

## 5. Coordination with TG-Development (read only)

The TG Build Manager design (BM-001) is suspended (**BM-OWNER-009**, "development suspended, package 9 withdrawn")
and stays suspended: nothing here depends on it, starts it or changes TG-Development. Where they overlap they agree
(Windows jobs with BELOW_NORMAL, hard CPU cap, job memory limit and kill-on-close; DSP-Lab's implementation is
`scripts/local/job_control.py`). If the owner resumes the Build Manager, its evidence procedure can carry these
manifests unchanged; that would be a separate decision.

## 6. Product integration instructions

See `PRODUCT_INTEGRATION_INSTRUCTIONS_V1.md`. No DSP-Lab code is copied into a product: products export renders,
logs and build metadata; DSP-Lab measures them read-only.
