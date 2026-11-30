# Twisted Genetics DSP-Lab

Independent, reusable audio DSP measurement and regression laboratory for desktop plugins, DAWs and embedded hardware. Status: **M1 on branch `development/m1-core`, provisionally accepted; acceptance conditions LAB-M1-009..012 addressed, pending final M1 review and product-owner approval** (see [M1 final acceptance report](docs/reports/M1_FINAL_ACCEPTANCE_REPORT.md), [completion report](docs/reports/M1_COMPLETION_REPORT.md) and [review response](docs/reports/M1_INDEPENDENT_REVIEW_RESPONSE.md)). M1 validates the laboratory's own analyzers only; no product measurements, baselines or certification. Private and proprietary: see [LICENSE](LICENSE).

## M1 quick start

Requires CPython 3.13 (reference patch release in [`.python-version`](.python-version): 3.13.17). Supported: macOS Apple Silicon, Windows x64; Linux x64 for portable CI. Dependencies install only from SHA-256 hashed lock files ([dependency management](docs/DEPENDENCY_MANAGEMENT.md)).

```bash
# macOS / Linux
scripts/bootstrap.sh                 # venv + hashed locked dependencies (--require-hashes, wheels only) + editable install
.venv/bin/dsp-lab validate-lab --out-dir out/validate-lab
scripts/run_m1_checks.sh             # full evidence set -> results/m1/<platform>/
```

```powershell
# Windows x64 (PowerShell)
.\scripts\bootstrap.ps1
.\.venv\Scripts\dsp-lab.exe validate-lab --out-dir out\validate-lab
.\scripts\run_m1_checks.ps1
```

Commands (`dsp-lab` or `python -m dsp_lab`):

| Command | Purpose |
|---|---|
| `validate-lab [--select GLOB] [--out-dir DIR]` | Run the 65 analytic and negative lab self-tests; JSON + HTML report |
| `generate sine\|harmonics\|impulse\|noise\|silence --out F.wav ...` | Deterministic float32 WAV stimulus + JSON sidecar with SHA-256 |
| `analyse F.wav [--expect-frequency HZ --tolerance-cents C] [--fundamental HZ] [--max-thd-db DB] ...` | Integrity, RMS/peak/DC, spectrum, dominant frequency and inferred fundamental, THD (order-limited, flagged), THD+N |
| `latency --stimulus A.wav --response B.wav [--declared-latency N --tolerance-samples T]` | Processing latency (integer + fractional) with pure-delay and ambiguity checks |
| `transfer STIM.wav CAPTURE.wav [--mode aperiodic\|periodic\|cross-spectral\|impulse] [--period P] [--noise N.wav] [--repeat R.wav] [--level-stimulus S2.wav --level-capture C2.wav] [--out-dir DIR]` | M2.1: transfer function, magnitude, phase, group delay and impulse response with validity masks, `.npy` artifacts (SHA-256) and an LTI / level-dependent / time-varying label |
| `report R.json --html R.html` | Re-render HTML from a JSON report |
| `config list\|show\|verify` | Versioned measurement configurations: list released versions, show settings, verify hashes |
| `env` | Environment and lab commit provenance |

Global option `--config VERSION_OR_PATH` (before the command) selects the [measurement configuration](docs/MEASUREMENT_CONFIGURATION.md); default 1.0.0. Every report records the configuration version, hash, overrides and settings.

Exit codes: `0` all mandatory results pass, `1` any FAIL (or mandatory SKIP), `2` any ERROR, missing file, invalid input or usage error.
Missing or non-finite data is always ERROR, never PASS. Report schema: [`schemas/dsp-lab-report.schema.json`](schemas/dsp-lab-report.schema.json) (`dsp-lab.report/2`; version 1 archived in `schemas/archive/`).

## Start here
- [Master specification](docs/MASTER_SPECIFICATION.md)
- [Testing standards](docs/DSP_TESTING_STANDARDS.md)
- [Measurement mathematics](docs/MEASUREMENT_MATHEMATICS.md)
- [Integration guide](docs/PLUGIN_INTEGRATION.md)
- [Research library](docs/RESEARCH_LIBRARY.md)
- [Acceptance criteria](docs/ACCEPTANCE_CRITERIA.md)
- [Roadmap](docs/IMPLEMENTATION_ROADMAP.md)
- [Validation protocol](docs/VALIDATION_PROTOCOL.md)
- [Changelog](docs/CHANGELOG.md)
- [M1 plan and inventory](docs/M1_PLAN.md) / [M1 completion report](docs/reports/M1_COMPLETION_REPORT.md) / [M1 final acceptance report](docs/reports/M1_FINAL_ACCEPTANCE_REPORT.md)
- [Measurement configuration](docs/MEASUREMENT_CONFIGURATION.md) / [Dependency management](docs/DEPENDENCY_MANAGEMENT.md) / [Third-party licences](docs/THIRD_PARTY_LICENSES.md)
- [Limitations register](docs/LIMITATIONS_REGISTER.md) / [M2 backlog](docs/M2_BACKLOG.md)
- [Claude instructions](CLAUDE.md) / [Agent rules](AGENTS.md)

First integration: Paula's Revenge (separate repository, audit snapshot e9348ec2723df1138a1425829bb9d2944d6b3e27). Preserve its vintage modes and existing tests. Subsequent targets include Helix, Crafty, Choppage, MPC and Mutator. Python/NumPy/SciPy independent analysis; C/C++ production adapters; optional compiled-plugin and physical loopback adapters. Validate the laboratory itself before assessing products. Product owner approves releases; Claude implements; independent review checks evidence. No product repository changes are authorized by this specification.
