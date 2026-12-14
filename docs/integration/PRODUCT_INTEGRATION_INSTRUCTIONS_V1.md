# Product integration instructions (V1.0 direction s6)

Applies to DSP-Lab **1.0.0** (internal release, tag `v1.0.0` at `a698181`; owner V2, OWNER-035). Install the laboratory
from the release bundle (`docs/INSTALL_V1.md`); product repositories stay read-only for DSP-Lab (s3).

For each product session that chooses to adopt `tg.product-validation/1` (`PRODUCT_VALIDATION_INTERFACE_V1.md`).
**DSP-Lab does not change any product repository**; every step marked *product* is done by that product's own session
with the owner's authorisation. Product descriptions below come from the owner's descriptions, not from reading those
repositories: each product session confirms them (label: inferred).

## 1. The common route (every product)

1. *product*: provide a deterministic **offline render entry point** (a command-line tool or a test target, no GUI)
   that reads stimulus WAVs and writes the engine's output WAVs at fixed, recorded settings (sample rate, buffer
   size, options).
2. *product*: declare each engine: name, **version**, profile **P1–P4**, heritage flag, intentional characteristics
   (heritage engines are P2 or P3 only; their character is characterised, never corrected —
   `governance/HERITAGE_DSP_PROTECTION_POLICY.md`).
3. *DSP-Lab, installed by the release method* (`docs/INSTALL_V1.md`, its own environment, never a copy of DSP-Lab
   code inside the product): generate stimuli (`dsp-lab generate`), let the product render them, measure the renders
   (`dsp-lab analyse`, `latency`, `transfer`), compare against the product's immutable reference collection by
   SHA-256 where its profile requires bit identity.
4. *product*: the first reviewed renders become reference collection **v1** (count and hashes). It is never
   regenerated; new coverage is v2, reviewed separately.
5. Write the manifest (the reference integration `scripts/integration/reference_integration.py` is the worked
   example) and run `dsp-lab-product validate MANIFEST --evidence-root DIR`. The `acceptance.status` must be the
   derived one; a partial suite is INCOMPLETE, never PASS. Every PASS result cites its evidence file, and PASS is
   derived only when the evidence root is given and every listed file matches its hash; a DSP-Lab report used
   as evidence must agree with the result's verdict (F-V1-6).
6. Native performance: `not_measured` / `unknown` until the product's own instrumentation measures it (CPU
   median/p95/p99/max, missed deadlines, underruns, memory); never claimed from inaccessible output.
7. Decisions: the product session may set `engineering_recommendation`; only the independent reviewer sets
   `verified_acceptance`; only the owner sets `owner_authorisation` and `release_approval`.
8. *product*: keep manifests and evidence in the product repository's own evidence folder; a release names the
   manifest's SHA-256 (adoption level 4).

Running DSP-Lab inside a product's own CI would make DSP-Lab a dependency of that product: that is a separate owner
decision. Until then a DSP-Lab session (or the owner) runs step 3 against exported renders, read-only.

## 2. Per product

| Product | Platform class (inferred) | Likely engines and profiles | Render route | Starting point |
|---|---|---|---|---|
| **Twisted Tracker** (JUCE desktop app, repo `Paula-s-Revenge`) | desktop-app | A500/A1200/A4000 and 8CH GRIT (P2), S950 and Akai models (P3), CLEAN (P4); future OctaMED models separately (PF-023) | the existing driver builds and `scenario_render` from a read-only checkout (round 16-17) | the /0 example: run `dsp-lab-product migrate`, complete engine versions, configuration 4.0.0, per-test verdicts; 152 renders = collection "original heritage renders" v1, immutable |
| **Paula's Revenge** (native A1200 version) | standalone-device | Paula playback (P2) | emulator or hardware captures; the UADE route stays blocked (owner D4) | captures as `capture` stimuli with hashes; no hardware-equivalence claim (C7) |
| **SONIC-VAULT** (macOS sample manager) | desktop-app | whatever processing it applies to audio (conversion, normalisation): P1 unless declared character | an offline export of processed samples | level and frequency checks on its exports; uncertainty `not_estimated` |
| **MUTATOR** (planned hardware Eurorack module) | standalone-device | its DSP blocks, P4 character unless declared reference | a desktop build of its DSP code, or line-level captures | start at adoption level 0 once the design is fixed |
| **MUTATOR X** (AU/VST + MPC hybrid synth, repo `Mutator-X`) | plugin | oscillators and effects, P4 (character) or P1 per block | an offline host or test target rendering fixed patches | shares engines with Helix and MUTATOR: record them in `shared_engines` |
| **CRAFTY** (Crafty Synth firmware for the M-VAVE FM-1, repo `Crafty-Synth`) | firmware | the synth voice, P4 | a desktop build of the firmware's DSP core, if it exists; otherwise captures | native performance is the device's and not comparable with desktop |
| **Other shared engines** (Helix, logue units, DREADNOUGHT, MC-Firmware, Twisted Breaks, …) | per engine | per engine | per engine | an engine validated once is referenced by version in each product's `shared_engines`; no shared-core dependency without the owner's approval |

## 3. What DSP-Lab will not do

Modify a product repository, interrupt a product session, rebuild a product package without a genuine technical
justification, repeat a completed study, or create manifests inside a product repository.
