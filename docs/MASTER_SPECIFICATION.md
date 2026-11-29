# DSP-Lab master specification — v0.1 (proposed)
## Goal
Reusable independent measurement of instruments, effects, DAWs and embedded DSP, with reproducible reports and regression gates. Not a formal certification authority.
## Architecture
Python orchestration and independent NumPy/SciPy analysis; deterministic signal generator; adapter interface; raw capture; metrics and policy evaluator; versioned baseline store; HTML/JSON/CSV reporting. Production adapters compile actual C/C++ code or load binaries in isolated worker processes. Hardware adapter uses calibrated interface loopback. No GUI dependency for core tests.
## Proposed layout
src/dsp_lab/{signals,analysis,reference,runner,reporting,adapters}; tests/{analytic,negative,integration}; profiles/; schemas/; docs/; baselines/; .github/workflows/. Large artifacts in CI storage, not Git.
## Contracts
Render request: test ID, processor ID, version/commit, sample rate, channel layout, block sequence, sample count, stimulus, MIDI events (integer sample offsets), parameter events, preset/state hash, seed, quality mode, reset/warmup policy. Output: float WAV or explicit little-endian float32 with metadata, actual length, declared latency, status, diagnostics. Fail on malformed outputs. No silent truncation.
Metric record: ID, value, unit, method revision, bandwidth/window, reference level, uncertainty, threshold/profile version, verdict, artifact SHA256, environment and timestamps. Separate measurement from policy. Use JSON schema; reject unknown required values; nonfinite metrics represented by explicit status, not invalid JSON.
## Interfaces
CLI first: validate-lab, render, analyse, compare, report (names proposed). Plugin worker has timeout, crash capture and bounded resources; never claim realtime from offline speed. Hardware captures include interface calibration and clock drift. UI reads same result schema, not a separate measurement engine.
## Scope
Paula's Revenge first; preserve existing EngineTest.cpp, audit snapshot e9348ec2723df1138a1425829bb9d2944d6b3e27 and 121-item product issue register separately. Later VST3/AU/CLAP, MPC, embedded Crafty, Daisy/Mutator. Mac arm64 and Windows x64 priority. Linux for portable core CI. No binaries or implementation included yet.
