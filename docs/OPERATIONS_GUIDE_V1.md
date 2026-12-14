# DSP-Lab V1.0 operations guide

How to run the laboratory without asking anyone. **Every command in sections 3–12 was run at the release candidate**
(Linux x64; `scripts/release/smoke_install.py` repeats sections 3–7 and 10 at 1.0.0 and on every platform of the
consolidated run).
Commands that exist only on Windows and have not yet run on Windows are marked **(Windows: not yet run)**.

Paths: with a release install, `dsp-lab` is `<prefix>/bin/dsp-lab` (Windows `<prefix>\Scripts\dsp-lab.exe`) and
`python` is the prefix's interpreter; repository scripts (`scripts/…`) come from the bundle's source archive. With a
source checkout, use `.venv/bin/dsp-lab` and `.venv/bin/python` from the checkout.

## 1. Install

`docs/INSTALL_V1.md` (bundle or source checkout; upgrade, rollback, uninstall).

## 2. What each result means

| Result | Meaning | Exit code |
|---|---|---|
| **PASS** | every check of the case was evaluated and met its tolerance | 0 (whole run) |
| **FAIL** | a check was evaluated and missed its tolerance (or a mandatory case was skipped) | 1 |
| **ERROR** | the measurement could not be made validly (bad input, ambiguity, missing data, internal failure); never a pass | 2 |
| **SKIP** | not evaluated (e.g. a platform-only test); incomplete evidence, never a pass | 1 if mandatory |
| **NOT_EVALUATED** | a measurement without an expectation: values reported, nothing judged | 0 |
| **UNSUPPORTED** (product manifests) | the condition is outside the validated domain; counted as not run | — |
| **INCOMPLETE** (product manifests, M2.5 harness exit 4) | some results missing, skipped, not run or unsupported: never PASS | manifest: derived status |
| **ABORTED** (M2.5 harness and scaling package exit 3) | stopped (cancelled, production mode, a resource limit); never evidence | 3 |

An empty selection or an empty result set is ERROR (exit 2): missing data never passes. A passing subset is not a
complete validation: only `validate-lab` without `--select` runs all 198 lab cases.

## 3. Run the complete laboratory (lab self-validation, 198 cases)

```bash
dsp-lab validate-lab --out-dir out/validate-lab          # validate-lab.json + validate-lab.html; exit 0 only if all pass
```

The 198 cases check DSP-Lab's own analyzers against closed-form references and known-defect signals (the
laboratory validates itself before it assesses anything else). At the release candidates: 198/198 PASS in about 2 minutes on two cores (`results/v1.0-rc/`, `results/v1.0-rc2/`).

## 4. Run individual lab tests

```bash
dsp-lab validate-lab --list                                # every case: ID, kind, DSP IDs, title
dsp-lab validate-lab --select 'LAB-LVL-*' --out-dir out/lvl   # glob over case IDs; several globs allowed
```

## 5. Deterministic regression tests (source checkout or bundle installed `--with-tests`)

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest -q -p no:cacheprovider          # full suite
.venv/bin/python -m pytest -q tests/integration/test_m2_3_acceptance_v1.py                           # one module
.venv/bin/python -m pytest -q -k "crl or lab_mpm"                                                     # by name
```

The full suite takes about 13–15 minutes on two cores (3200+ tests). Single-threaded numerical libraries keep
results identical across machines. Some tests are skipped by design and say why (driver builds of a product,
Windows-only job objects, shallow history); a skip is never a pass.

## 6. Validate an audio engine (any product, read-only)

```bash
dsp-lab generate sine --out s.wav --frequency 1000 --amplitude 0.5 --duration 1.0      # float32 WAV + JSON sidecar
dsp-lab generate impulse --out i.wav --index 100 --amplitude 0.5 --samples 4800
#   ... let the engine render s.wav and i.wav (the product's own offline render entry point) ...
dsp-lab analyse render.wav --expect-frequency 1000 --tolerance-cents 0.5 --max-thd-db -100 --json a.json --html a.html
dsp-lab latency --stimulus i.wav --response render_i.wav --declared-latency 3 --tolerance-samples 0.01 --json l.json
```

`analyse` without expectations measures only (NOT_EVALUATED). A periodic stimulus (a sine) cannot measure delay
(`LATENCY_AMBIGUOUS`, ERROR): use an impulse or noise. `dsp-lab transfer` measures transfer functions (M2.1;
`dsp-lab transfer -h`). The worked, end-to-end example with a manifest is
`python scripts/integration/reference_integration.py --out DIR` (section 10).

## 7. Generate and re-render reports

Every command takes `--json FILE` and, where it has one, `--html FILE` (`validate-lab --out-dir DIR` writes both).
Reports follow `schemas/dsp-lab-report.schema.json` (`dsp-lab.report/2`) and record the command that reproduces the
run, the configuration version and hash, the environment and stimulus hashes.

```bash
dsp-lab report a.json --html a2.html         # HTML again from a JSON report
dsp-lab env                                  # environment and provenance as JSON
dsp-lab config list                          # released measurement configurations (* = default, 4.0.0)
```

## 8. Validate intentional heritage DSP (P2 Heritage/8-bit, P3 Vintage Sampler)

Heritage character (8-bit quantisation, authentic aliasing, saturation, interpolation, reconstruction filtering,
historical timing, 8CH GRIT mixing) is **characterised, never corrected** and never judged by transparent thresholds
(`governance/HERITAGE_DSP_PROTECTION_POLICY.md`). In practice:

```bash
python scripts/product/audio_check.py golden record renders/*.wav --manifest golden.json   # once, at the reviewed build
python scripts/product/audio_check.py golden verify renders/*.wav --manifest golden.json   # 0 identical, 1 different
python scripts/product/audio_check.py compare reference.wav new.wav --json cmp.json         # where and how much
```

A reference collection (for Twisted Tracker the original 152 renders) is immutable: it is never regenerated to make
a test pass; new coverage is a new, separately reviewed collection. In a product manifest the engine is declared P2 or
P3 with `heritage: true` and its intentional characteristics listed; the validator refuses a heritage engine under P1.

## 9. Control computing resources (guard; local machines only with the owner's permission)

The Music Production Mode guard wraps every local workload (`scripts/local/production_guard.py`, standard library
only; state in `~/.config/twisted-genetics/dsp-lab/`):

```bash
python scripts/local/production_guard.py status              # 0 clear and permitted, 75 production mode, 77 not permitted
python scripts/local/production_guard.py permit --note "why"  # owner's permission, valid until restart, stop or mode change
python scripts/local/production_guard.py run -- python -m pytest -q tests/analytic/test_test_inventory_generator.py
python scripts/local/production_guard.py enter --reason session   # persistent Music Production Mode (revokes permission)
python scripts/local/production_guard.py leave                # flag removed; computing stays off until `permit`
python scripts/local/production_guard.py queue                # refused or interrupted requests; `requeue ID`, `drop ID`
```

| Control | macOS / Linux | Windows |
|---|---|---|
| Priority | niceness 10 (+ macOS utility QoS) | job priority BELOW_NORMAL **(Windows: not yet run)** |
| CPU ceiling | not enforceable: `run --profile SAFE-50` is refused (exit 78), never claimed | `run --profile SAFE-n` = hard cap n % of all processors; default BENCH-LP (no cap) **(Windows: not yet run)** |
| Memory | the scaling package's sampled limit | the memory budget as a job memory limit **(Windows: not yet run)** |
| Process tree | process group | job object: no breakaway, kill-on-close **(Windows: not yet run)** |
| Permission | bound to this boot: a restart revokes it (exit 77); unverifiable → refused | same (kernel boot time); Fast Startup "Shut down" is not a restart |

Guard exit codes: the workload's own; 73 protected audio location named; 75 production mode; 77 no permission;
78 a requested ceiling cannot be applied; 130 cancelled by the owner. The M2.5 scaling package
(`scripts/m2_5/scaling_package.py --profile BENCH-LP|SAFE-n`, default SAFE-50 on Windows) runs on the i9 only after
owner D5; `--preflight-only` prints its checks and starts nothing (exit 0 if every check passes, 2 otherwise).

## 10. Export validation evidence and integrate a product

```bash
python scripts/integration/reference_integration.py --out ri          # worked example: renders, measures, manifest
dsp-lab-product validate ri/manifest.json --evidence-root ri --json ri/validation.json   # 0 valid, 1 invalid, 2 unreadable
dsp-lab-product migrate old_v0_manifest.json --out draft.json          # a /0 manifest to a /1 draft + what is missing
dsp-lab-product schema > product-validation-1.schema.json
```

Evidence = the JSON reports and any files a result names, each with its SHA-256 in the manifest; `--evidence-root`
recomputes every hash. The manifest's `acceptance.status` must equal the status derived from its results. Since
1.0.0rc2 (F-V1-6) a PASS needs evidence for every PASS result and `--evidence-root` (without it, or with a missing
or altered file, the derived status is at best INCOMPLETE), and a DSP-Lab report used as evidence must agree with
the result's verdict. Product
steps: `docs/integration/PRODUCT_INTEGRATION_INSTRUCTIONS_V1.md`; contract: `PRODUCT_VALIDATION_INTERFACE_V1.md`.

## 11. Stop a workload safely

| How | What happens |
|---|---|
| Ctrl+C (or SIGTERM/SIGHUP; Windows CTRL_BREAK) to the guard | the workload's whole tree is asked to stop, then forced after 10 s (Windows: `TerminateJobObject`); guard exits 130; the request is kept in the queue as interrupted; the permission is revoked |
| `production_guard.py enter` in another terminal (or opening a music application) | the guard's watchdog sees it within its poll interval (5 s) and stops the workload the same way (exit 75) |
| Closing or killing the launcher on Windows | kill-on-close ends every process of the job **(Windows: not yet run)** |
| After any stop | nothing from the stopped run is kept as evidence; resume only with `permit` and `requeue ID` |

## 12. Update the laboratory

Install the new candidate under a new prefix and keep the old one for rollback (`INSTALL_V1.md` s4). For a source
checkout: `git checkout <commit> && scripts/bootstrap.sh`. A new measurement configuration or default is never
picked up silently: reports name the configuration version and hash.
