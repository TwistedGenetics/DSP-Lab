# Installing DSP-Lab V1.0 (1.0.0)

Every command below was run at the release candidates (records in `results/v1.0-rc/`, `results/v1.0-rc2/`) and at 1.0.0
(`results/v1.0/`); Linux x64 here, macOS arm64 and Windows x64 at the consolidated validation run (owner D6).
1.0.0 is approved for **internal** release by the owner (V2, OWNER-035) at commit `a6981814a659b0aa2751b4a7638bb1abea0be2a3`
(tag `v1.0.0`); it is never published (OWNER-014). **Do not install anything on the owner's MacBook or
i9 without the owner's own decision**: these instructions are for authorised machines.

## 1. Supported

| | |
|---|---|
| Python | **CPython 3.13 only** (reference patch in `.python-version`: 3.13.17; another 3.13 patch works and is reported; 3.12 and 3.14 are refused) |
| Platforms | macOS arm64 (Apple silicon), Windows x64, Linux x64 |
| Dependencies | NumPy 2.5.3, SciPy 1.18.1 at runtime; pytest 9.1.1 and jsonschema 4.26.0 for the regression suite; all from SHA-256 hashed locks, binary wheels only |
| Licence | private and proprietary (`LICENSE`); `Private :: Do Not Upload` |

## 2. Two ways to install

| | Release bundle (isolated) | Source checkout (development) |
|---|---|---|
| For | running the laboratory: measurements, lab validation, product manifests | the full regression suite, the guard and scaling package, development |
| Gets | a wheel installed into a new virtual environment of your choice | `.venv` inside the checkout, editable install |
| Command | `install.sh` / `install.ps1` from the bundle | `scripts/bootstrap.sh` / `scripts\bootstrap.ps1` |

### 2.1 Release bundle

A bundle is built from one commit (`scripts/release/build_release.py`) and contains the wheel, the whole repository
as `dsp-lab-<version>-source.tar.gz` (the label must equal the package version, REL-05), the two hashed locks, the installers, `RELEASE_MANIFEST.json` and
`SHA256SUMS.txt`. Building twice from the same commit gives identical files (REL-01).

```bash
# build (from a clean checkout, with the bootstrap environment)
.venv/bin/python scripts/release/build_release.py --label 1.0.0 --out dist/1.0.0

# verify and install (macOS / Linux), from the bundle directory
cd dist/1.0.0
sha256sum -c SHA256SUMS.txt            # macOS: shasum -a 256 -c SHA256SUMS.txt (the installer checks it too)
./install.sh --prefix ~/dsp-lab/1.0.0 --python python3.13              # add --with-tests for pytest/jsonschema
~/dsp-lab/1.0.0/bin/dsp-lab --version
```

```powershell
# Windows x64 (PowerShell), from the bundle directory
.\install.ps1 -Prefix C:\Tools\dsp-lab\1.0.0                           # -Python C:\Path\python.exe, -WithTests
C:\Tools\dsp-lab\1.0.0\Scripts\dsp-lab.exe --version
```

The installer refuses, before installing anything: a file that does not match `SHA256SUMS.txt` (REL-03), a prefix
that already exists (exit 73), an interpreter that is not CPython 3.13. It then installs the locked dependencies
(`--require-hashes --only-binary=:all:`), the wheel (`--no-deps --no-index`), runs `pip check`, `dsp-lab --version`,
`dsp-lab config verify` and `dsp-lab validate-lab --select 'LAB-FFT-*'`, and writes nothing outside the prefix.

### 2.2 Source checkout

```bash
git clone https://github.com/TwistedGenetics/dsp-lab && cd dsp-lab && git checkout <commit>
scripts/bootstrap.sh                   # Windows: .\scripts\bootstrap.ps1
.venv/bin/dsp-lab env
```

## 3. Configuration setup

Nothing to configure for measurement: the eight released measurement configurations ship inside the package; the
default is **4.0.0** (`dsp-lab config list`; `*` marks it). Select another with the global option before the command:
`dsp-lab --config 3.0.0 analyse …`, or a configuration file path. Every report records the version, its SHA-256 and
any overrides. `dsp-lab config verify` checks every released configuration against its recorded hash.

Local computing on the owner's machines is governed separately (`docs/governance/LOCAL_COMPUTE_ENVIRONMENT.md`; the
Music Production Mode guard; `OPERATIONS_GUIDE_V1.md` s9).

## 4. Upgrade, rollback, uninstall

| | Release bundle | Source checkout |
|---|---|---|
| Upgrade | install the new bundle under a **new** prefix (`~/dsp-lab/v1.0`); check it (`dsp-lab config verify`); then use the new path | `git fetch && git checkout <new commit> && scripts/bootstrap.sh` (recreates `.venv` from the locks) |
| Rollback | keep using the previous prefix: it is untouched by the upgrade | `git checkout <previous commit> && scripts/bootstrap.sh` |
| Uninstall | delete the prefix directory; nothing else was written | delete the checkout |
| Your data | reports and evidence live wherever you write them (`--out-dir`, `--json`), never inside the prefix unless you choose so | same |

Reports name the DSP-Lab version, commit (from the source checkout) and configuration hash, so results from two
installed versions are never confused.

## 5. Checksums of the 1.0.0 release

The approved bundle is built from `a698181` with the command in s2.1 (byte-identical on rebuild, REL-01). Before
installing, check the checksum file itself, then every file against it (the installers repeat the second check):

| | SHA-256 |
|---|---|
| `SHA256SUMS.txt` (approved, OWNER-035) | `c3d2d073731a6d23c582cc30a0e37970edc341193f63170100d2ec359fd57381` |
| payload manifest (`payload_manifest.py`; approved) | `c6015b71849bdebaa8b96d63c226907fd3b31c65e93021227afbbe9361764d29` |

```bash
# macOS                                   # Linux
shasum -a 256 SHA256SUMS.txt              # sha256sum SHA256SUMS.txt
shasum -a 256 -c SHA256SUMS.txt           # sha256sum -c SHA256SUMS.txt
```

```powershell
# Windows x64 (PowerShell)
(Get-FileHash .\SHA256SUMS.txt -Algorithm SHA256).Hash.ToLower()
Get-Content .\SHA256SUMS.txt | ForEach-Object { $h, $f = $_ -split '  ', 2
  if ((Get-FileHash $f -Algorithm SHA256).Hash.ToLower() -ne $h) { "MISMATCH $f" } }
```

The file list and every line are in `RELEASE_V1_0.md` s4. Where this exact bundle was installed: Linux x64 (this
workspace, clean install and 23/23 commands). macOS ARM64 and Windows x64 installed their own build of the same commit
at D6c (23/23 each): macOS with a payload identical to this bundle, Windows with CRLF text (P1) and its own RECORD (P2)
(LIM-129). Installing this exact bundle on macOS or Windows has **not** been run.

Earlier candidates: `RELEASE_V1_RC.md`, `RELEASE_V1_RC2.md`.
