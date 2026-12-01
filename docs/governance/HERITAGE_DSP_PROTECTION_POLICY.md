# Heritage DSP protection policy: DSP-Lab application

**Source.** Owner policy "TWISTED GENETICS — HERITAGE DSP PROTECTION POLICY", received 1 December 2026 as a mandatory engineering requirement.

- **Archived text:** `docs/governance/reviews/2026-12-01_14_OWNER_HERITAGE_DSP_PROTECTION_POLICY.txt` (SHA-256 `4509334b…6ae01a`).
- **Register:** row 14 of `ENGINEERING_APPROVALS.md`.

This page states how DSP-Lab applies the policy. The validation profiles and the reference-measurement plan below are **proposals for independent engineering review**. They are not approved acceptance criteria. Nothing in Paula's Revenge or any other product repository is read or changed under this policy alone.

## 1. Principle

DSP-Lab measures and characterises; it does not clean or optimise.
- Measurable aliasing, quantisation noise, nonlinear distortion, spectral imaging, limited bandwidth and interpolation artifacts are **reported as measurements**. None of them is a defect by itself.
- Whether a measurement is acceptable depends on the validation profile of the device under test.

## 2. Validation profiles (proposed)

| Profile | Measurement objective | Reference behaviour | Acceptance criteria (form) | Permitted characteristics |
|---|---|---|---|---|
| **P1 Reference / High Fidelity** | Deviation from transparent or ideal processing | Analytic or converged band-limited references; the draft transparent targets (`acceptance-draft-0.1`, not owner-approved) | Upper bounds on unwanted components (alias-to-signal, images, THD+N), with confidence | Only what the design documents as intended |
| **P2 Heritage / 8-bit** | Conformance to the documented 8-bit playback model and its approved sonic baseline | The engine's documented model and its **immutable approved reference measurement**; hardware recordings or published data where they exist | Agreement with the approved baseline within stated tolerances; no unintended deviation from the documented model. Aliasing, quantisation noise and imaging are characterised, not limited | Quantisation, aliasing, imaging, reduced bandwidth, the modelled filter response, documented playback inconsistencies |
| **P3 Heritage / Vintage Sampler** | Conformance to the documented Akai-style model and its approved baseline | As P2, for the vintage-sampler model (interpolation, reconstruction filter, bit depth, rate) | As P2 | The model's interpolation and reconstruction artifacts, filter colouration, bit-depth effects |
| **P4 Creative / Character DSP** | Conformance to the designer's documented character specification | The documented intended transfer behaviour (curves, spectra) and its approved baseline | Agreement with the intended character within tolerances; reliability criteria (below) unchanged | Whatever the character specification declares |

**Common to every profile.** The genuine-defect criteria apply under all four profiles:
- no crash or memory corruption;
- no project corruption;
- finite output;
- bounded output level;
- no unintended dropouts or accidental discontinuities;
- correct state restoration;
- no unintended deviation from the documented model.

A heritage engine may show substantial intentional aliasing and still pass its profile.

**Characterisation and evaluation are separate.** Every measurement is reported as an objective characterisation first: values, uncertainty, validity and trust, under any profile. The profile is applied afterwards to produce a verdict. The same capture therefore gives the same measured values whichever profile is selected. Only the verdict and the classification of findings depend on the profile.

### Relation to OWNER-005 (one source of truth)

The configurations from 2.0.0 onwards already carry the OWNER-005 profiles as placeholders without targets: transparent (draft targets only), modern high-quality, character, vintage, embedded DSP and physical hardware. They also carry the rule that intentional distortion, noise, quantisation and aliasing are not penalised by non-transparent profiles (`docs/governance/OWNER_DECISIONS.md`, OWNER-005). This policy is consistent with that rule and refines it. The proposed mapping, for owner decision, is:

| Policy profile | OWNER-005 profile |
|---|---|
| P1 Reference / High Fidelity | `transparent` and `modern` |
| P2 Heritage / 8-bit | `vintage`, split as `vintage.heritage_8bit` |
| P3 Heritage / Vintage Sampler | `vintage`, split as `vintage.heritage_vintage_sampler` |
| P4 Creative / Character DSP | `character` |
| not covered by this policy | `embedded` and `hardware` (unchanged) |

No existing configuration is changed. The split and its targets would enter a new configuration version only after approval.

## 3. Finding classification

Every relevant DSP finding carries exactly one of these classes. The class is reported next to the measurement and never replaces it.

| Class | Meaning | Enters the defect backlog |
|---|---|---|
| Confirmed engineering defect | Reproducible deviation from the documented model or the genuine-defect criteria, with evidence | yes |
| Potential engineering defect | Deviation observed, cause or reproducibility not yet established | triage only |
| Intentional DSP characteristic | Behaviour the documented design declares | **no** |
| Historically documented hardware characteristic | Behaviour supported by hardware recordings, published measurements or service documentation | **no** |
| Unverified emulation characteristic | Modelled vintage behaviour whose historical accuracy is not established. The engine is then described as a **character model**, not a verified reproduction | no; a verification task |
| Optional improvement | A possible change to an intended characteristic | no; needs justification and owner approval |
| Measurement limitation | The measurement cannot support a conclusion. Examples: the M2.2 gate's withheld claims, LIM rows | no; a lab task |

Inferior conventional fidelity alone never moves a finding into either defect class.

## 4. Protected implementations and protected changes

**Protected implementations.**
- Paula's Revenge 8-bit playback engine.
- Paula's Revenge Akai-style playback engine.
- The intentional vintage playback characteristics of both.
- Future vintage hardware emulations and creative character processors, once they are declared as such.

**Changes that need explicit engineering justification and product-owner approval** for a protected implementation:
- band-limited oscillators;
- replacing vintage interpolation;
- increased effective bit depth;
- dithering;
- oversampling;
- removing quantisation artifacts, intentional aliasing or spectral imaging;
- flattening characteristic responses;
- modernising reconstruction filters;
- correcting modelled historical inconsistencies.

The held Paula DSP items `PRV_DSP_BLEP_OSC` (band-limited oscillator), `PRV_DSP_DRIVE_OS4` (4× oversampled drive) and `PRV_DSP_CRAFTY_SRC` (sample-rate conversion) stay held. The owner determines whether each touches a protected engine. If one does, applying it is a protected change under this policy. DSP-Lab measurements can inform the decision but never make it.

## 5. Reference evidence (plan, for independent review; not executed)

1. **Document the intended behaviour of each protected engine:**
   - bit depth and quantiser;
   - playback-rate model;
   - interpolation;
   - reconstruction and anti-imaging filter;
   - level and clipping behaviour;
   - deliberately modelled inconsistencies.
2. **Establish immutable reference measurements** with DSP-Lab once product integration is authorised (M3; C/C++ adapters per `CLAUDE.md`):
   - fixed stimuli (sines across the band, sweeps, impulse, silence, full-scale and low-level material);
   - fixed settings;
   - archived captures with digests (tier 1 and 2 of `EVIDENCE_RETENTION_POLICY.md`).

   The measurements are characterised under P2 or P3, and approved by the owner as the sonic regression baseline.
3. **Compare against independent historical evidence where it exists:** original hardware recordings, published measurements, service documentation and independently verified implementations. Each characteristic is labelled with its evidence class from §3.
4. **Regression.** A later change to a protected engine is compared with the approved baseline. Any change to an intended characteristic is reported as such and needs owner approval.

## 6. Consequences for DSP-Lab

The M2.3 plan revision 3 (`docs/M2_3_IMPLEMENTATION_PLAN.md`, §R13) applies this policy:
- the aliasing analyser reports characterisation independently of any verdict;
- acceptance criteria are profile-specific;
- the finding class is a report field;
- the four profiles are configuration data proposed for owner approval, not hard-coded thresholds.

M1–M2.2 measurements are unchanged by this policy. Their draft transparent targets (LIM-30) are P1 only.
