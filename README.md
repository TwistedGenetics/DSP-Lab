# Twisted Genetics DSP-Lab

Independent, reusable audio DSP measurement and regression laboratory for Twisted Genetics desktop apps, plugins
and hardware. **Status: V1.0, version 1.0.0** on `development/m2-advanced` (scope approved by the owner, OWNER-032; not a
release until the consolidated validation run, independent engineering acceptance and the owner's release approval
V2; see the [checklist](docs/RELEASE_V1_ACCEPTANCE_CHECKLIST.md)). Internal engineering application, private and proprietary: see
[LICENSE](LICENSE) (OWNER-001, OWNER-014).

## Quick start

| | |
|---|---|
| Install | [docs/INSTALL_V1.md](docs/INSTALL_V1.md): CPython 3.13 only; macOS arm64, Windows x64, Linux x64; dependencies only from SHA-256 hashed locks; release bundle (isolated prefix) or source checkout (`scripts/bootstrap.sh`, `scripts\bootstrap.ps1`) |
| Use | [docs/OPERATIONS_GUIDE_V1.md](docs/OPERATIONS_GUIDE_V1.md): every command verified at the release candidates and 1.0.0 |
| Products | [docs/integration/PRODUCT_VALIDATION_INTERFACE_V1.md](docs/integration/PRODUCT_VALIDATION_INTERFACE_V1.md) (`dsp-lab-product`) and [product instructions](docs/integration/PRODUCT_INTEGRATION_INSTRUCTIONS_V1.md) |
| Release | [checklist](docs/RELEASE_V1_ACCEPTANCE_CHECKLIST.md) · [roadmap and V1.1](docs/RELEASE_V1_ROADMAP.md) · [owner decisions](docs/governance/DECISION_SHEET_R16_OWNER.md) |

```bash
scripts/bootstrap.sh                                   # source checkout: .venv from the hashed locks
.venv/bin/dsp-lab validate-lab --out-dir out/validate-lab      # the 198 lab self-validation cases
.venv/bin/dsp-lab generate sine --out s.wav --frequency 1000 --amplitude 0.5 --duration 1.0
.venv/bin/dsp-lab analyse s.wav --expect-frequency 1000 --tolerance-cents 0.5 --json a.json
.venv/bin/dsp-lab-product validate manifest.json --evidence-root evidence/
```

Commands: `dsp-lab validate-lab | generate | analyse | latency | transfer | report | config | env` and
`dsp-lab-product validate | migrate | schema`. Global option `--config VERSION_OR_PATH` selects the measurement
configuration (default 4.0.0); every report records its version and SHA-256. Exit codes: `0` all mandatory results
pass, `1` any FAIL (or mandatory SKIP), `2` any ERROR, missing file, invalid input or usage error. Missing or
non-finite data is always ERROR, never PASS. Report schema `dsp-lab.report/2`
([`schemas/dsp-lab-report.schema.json`](schemas/dsp-lab-report.schema.json)).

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
