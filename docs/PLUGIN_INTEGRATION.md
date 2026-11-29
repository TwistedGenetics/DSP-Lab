# Product integration guide
Three adapters: direct production source (preferred for unit DSP), compiled plugin (customer-facing), physical hardware (end-to-end).
## Direct
Expose a headless prepare/reset/render/state/event/latency interface with no GUI. Link actual production code, pin product commit and dependency hashes. Capture both channels, exact sample offsets and irregular blocks. Do not duplicate DSP just to make tests pass.
## Compiled
Use an isolated host worker, e.g. Pedalboard where supported for VST3/AU, native host/validator for unsupported formats including CLAP. Explicit bus negotiation, MIDI, tempo, transport and state roundtrip. Pluginval/format validators complement DSP measurements. Worker timeout/crash must fail, not skip. Test plugin scanning, bypass, latency changes, automation, sample rates, block sizes, mono/stereo/sidechain as applicable.
## Hardware
Calibrate loopback gain, noise, latency and clock drift; record device/firmware/interface/driver, sample rate, levels and routing. Start at safe levels; no CV test without documented ranges and calibration. MPC/embedded may require manual capture or dedicated harness. Separate algorithm quality from converter/interface limits.
## Paula's Revenge
Reference https://github.com/TwistedGenetics/Paula-s-Revenge/tree/e9348ec2723df1138a1425829bb9d2944d6b3e27 . Extend prv_engine_test without discarding existing checks; inspect PRV_ONLY alias/render modes. Fix false-pass and export error handling under separate authorized product work. Use product manifest with audit IDs and test mappings. No cross-repository modifications authorized here.
## Manifest
Product ID, version, commit, adapter, formats, rates, block sizes, channels, presets, state hash, quality modes, applicable test IDs, limits with units, intentional artifacts, exclusions, licensing. Pin lab revision in each product CI. Private repository access via least-privilege credentials; never commit secrets.
