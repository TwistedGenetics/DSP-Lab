# M2.2 implementation plan: secondary paths and residual echoes

| | |
|---|---|
| Status | **Implemented; at the M2.2 independent engineering review checkpoint.** Authorised on 2026-12-01 together with the formal acceptance of M2.1 (`docs/governance/reviews/2026-12-01_8_M2_1_ACCEPTANCE_M2_2_AUTHORISATION.txt`), with additional requirements (combined kernel, ambiguity, layered results, 22 mandatory fixtures, statistical acceptance, configuration 5.0.0 as a candidate). Completion report: `docs/reports/M2_2_COMPLETION_REPORT.md`. As built, the class called `secondary_path` below is `secondary_arrival` (an observation-level class; the physical cause is a separate layer), and `delayed_leakage` is reported through declared paths (`consistent_with_declaration`). This plan is kept as written for traceability. |
| Scope source | `docs/M2_IMPLEMENTATION_PLAN.md` §8 (M2.2 row); `docs/M2_BACKLOG.md` M2-REQ-001 items 2, 3, 4 and 6; review finding **LAB-M2-013** (M2.2 part, binding acceptance requirements); LIM-01, LIM-56, LIM-62 |
| Builds on | M2.1 impulse responses (`impulse.response` revision 3): raw and validated reconstructions, invalid-bin contribution and trust floors, masking-kernel sidelobe, noise-IR floors, regularisation bias, absent peaks, modulo-P labelling |
| Configuration | Detection thresholds will need a new configuration version (5.0.0) with written justification and owner approval; 1.0.0–4.0.0 stay unchanged |

## 1. Objective

Detect, locate and quantify secondary arrivals in a measured impulse response (weak echoes, delayed leakage from parallel paths, residual reflections), and tell them apart from noise, filter and resampler ringing, and reconstruction artifacts. Every reported arrival must carry a trust status. Results whose trust cannot be established stay diagnostic-only.

Out of scope: room acoustics (RT60 and the like), nonlinear distortion products (M2.3 onwards), and any product integration (M3).

## 2. Binding acceptance requirements from LAB-M2-013 (M2.2 part)

These are acceptance criteria of M2.2 and cannot be waived inside the stage.

| ID | Requirement (review wording) | How the plan meets it | Acceptance evidence |
|---|---|---|---|
| R13-1 | Incorporate the masking kernel and regularisation bias into secondary-path detection | The detector models the main path *as reconstructed*: main-path estimate ⊛ masking kernel k_M = IDFT(M), scaled by the regularisation weight W = \|X\|²/(\|X\|² + β·max\|X\|²). It searches for arrivals in the residual h_v − model, not in h_v | Fixtures with masked bands and β > 0 where the kernel sidelobes exceed the detection threshold if not modelled; mutation that removes the kernel model must produce false positives |
| R13-2 | Do not interpret reconstruction sidelobes as physical echoes | Candidates that coincide in time with a significant sidelobe of the modelled kernel, and are not above the kernel envelope by the detection margin, are classified `reconstruction_artifact` | Echo-free fixtures with masked bands: zero `secondary_path` detections |
| R13-3 | Distinguish genuine secondary paths, noise, ringing and measurement artifacts | Four exclusive classes plus `ambiguous`: `secondary_path`, `noise`, `ringing` (main-lobe, filter or resampler pre/post-ringing), `reconstruction_artifact` (masking, regularisation, time aliasing, invalid-bin content) | Fixture per class; confusion matrix across the fixture set |
| R13-4 | Evaluate false positives and false negatives independently | Separate fixture families and statistics: false-positive rate on echo-free responses (seeded noise, many seeds), false-negative rate (detection probability) on echoes of known level and delay; neither tuned on the other's data | Reported rates with confidence intervals and seeds; the threshold justified from the false-positive analysis, then the miss rate reported as found |
| R13-5 | Preserve diagnostic-only results where trust cannot be established | A candidate is reported with `trusted: false` and the reason (below a trust floor, inside a masked-content region, folded modulo P, time-varying device, unqualified data) instead of being dropped or promoted | Fixtures where every candidate must be untrusted; the report shows them as diagnostic-only |

## 3. Method (to be confirmed during implementation)

1. **Input.** An M2.1 `ImpulseResponse` and its `TransferEstimate`. Detection uses the validated reconstruction h_v. The raw reconstruction and the invalid-bin contribution are used only to set trust floors.
2. **Main-path model.** The main arrival is located from h_v. A model of how a single arrival looks *after* the measurement chain is built: the masking kernel, the regularisation weight and the stimulus band, for the M2.1 estimator in use. For periodic data the model is circular and every time is modulo P.
3. **Residual.** r = h_v − main-path model. Optionally the model is iterated over detected arrivals (CLEAN-style) up to a stated maximum count.
4. **Threshold.** The detection threshold at time t is the largest of:
   - the noise floor of the IR, from the noise-IR (noise capture through the same reconstruction) or from a noise-free tail region, times a margin set by the false-positive target;
   - the modelled kernel and sidelobe envelope of every accepted arrival, times a margin;
   - the M2.1 trust floors: invalid-bin contribution, and validated noise floor + `min_snr_db`.

   No fixed ratio is used (M2-REQ-001 item 2).
5. **Classification** of each candidate into the classes of R13-3, with trust status and reasons.
6. **Ringing characterisation** (M2-REQ-001 item 4): pre- and post-ringing energy of the main lobe relative to a declared filter type (linear- or minimum-phase resampler, anti-alias filter), so that ringing is not reported as an echo and vice versa.
7. **Leakage** (M2-REQ-001 item 3): a parallel-path arrival with a declared expected delay is reported as `delayed_leakage` with its misalignment.
8. **Modulo-P results.** From periodic data, an arrival is reported modulo P (`absolute: false`). An arrival folded by whole periods is not detectable, as LAB-TF-038 shows; an aperiodic capture is required for absolute claims.

## 4. Fixtures (independent references; identifiers continue the M2 series)

| Family | Fixtures | Expected |
|---|---|---|
| Detection (false negatives) | Single echo g = 0.02 at 37 samples (the M1 −34 dB case, M2-REQ-001 item 6); echoes at −20 … −60 dB; delays from inside the main lobe to near N/2; two and three echoes; leakage at −40 dB with a declared expected delay | Detected with stated probability; delay and level within stated tolerances |
| Echo-free (false positives) | Pure delay; identity; masked-band responses with β > 0 (kernel sidelobes); high-Q filters and long all-pass (ringing); linear- and minimum-phase resampler ringing; noisy captures over many seeds | No `secondary_path` detections beyond the stated false-positive rate; ringing and artifacts classified as such |
| Trust | Interference burst confined to masked bins (LAB-TF-N10 type); time-varying device; periodic folding at P + d; silent capture (absent peak) | Candidates untrusted or diagnostic-only with reasons; no arrival invented for a silent capture |
| Negative and mutation | Kernel model removed; threshold disabled; trust floors ignored; noise model replaced by a fixed ratio | Each mutation detected by at least one fixture |

## 5. Configuration and governance

- New settings: detection margins, false-positive target, maximum candidate count and kernel-model parameters. They go in configuration 5.0.0 as a strict superset of 4.0.0, with derivations and justification, and need owner approval as the default. No existing value changes.
- Report schema 2 is retained unless a documented need arises (D5).
- Method IDs: `impulse.secondary-paths` revision 1, and `impulse.ringing` revision 1 if it is separated.

## 6. Deliverables and stopping point

- Code, fixtures, pytest regression and mutation tests, documentation (mathematics, limitations, test inventory) and cross-platform CI evidence.
- A completion report with false-positive and false-negative statistics and seeds.
- Development stops at the M2.2 independent review checkpoint. M2.3 is not started.

## 7. Risks

- The kernel model depends on the M2.1 estimator details (masks, β). An error in it shows up as false positives near strong arrivals, which R13-1 tests directly.
- False-positive rates depend on the noise model; non-Gaussian noise (quantisation, hum) needs its own fixtures.
- Echoes inside the main lobe, or inside ringing, may be undetectable in principle. They will be reported as a resolution limit, not hidden.
