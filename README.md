# Twisted Genetics DSP-Lab

Independent, reusable audio DSP measurement and regression laboratory for desktop plugins, DAWs and embedded hardware. Status: specification only; no measurements or certification yet.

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
- [Claude instructions](CLAUDE.md) / [Agent rules](AGENTS.md)

First integration: Paula's Revenge (separate repository, audit snapshot e9348ec2723df1138a1425829bb9d2944d6b3e27). Preserve its vintage modes and existing tests. Subsequent targets include Helix, Crafty, Choppage, MPC and Mutator. Python/NumPy/SciPy independent analysis; C/C++ production adapters; optional compiled-plugin and physical loopback adapters. Validate the laboratory itself before assessing products. Product owner approves releases; Claude implements; independent review checks evidence. No product repository changes are authorized by this specification.
