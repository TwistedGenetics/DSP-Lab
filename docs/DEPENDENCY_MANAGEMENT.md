# Dependency management (LAB-M1-009, LAB-M1-010)

## Python policy (LAB-M1-009)

- **Supported series: CPython 3.13 only.** `pyproject.toml` declares `requires-python = ">=3.13,<3.14"`.
- **Reference patch release: 3.13.17**, recorded in `.python-version`. CI installs exactly this version on every platform (`actions/setup-python` with `python-version-file: .python-version`) and fails if another version is found. 3.13.18 was not yet published for macOS and Windows runners (actions/python-versions) when 3.13.17 was chosen.
- `scripts/check_python.py`, which both bootstrap scripts call, refuses anything other than CPython 3.13. Another 3.13 patch release is accepted with a warning. Every report records `python.version`, `python.reference_version` and `python.is_reference_version`, so a result from a non-reference interpreter is always identifiable.
- **3.12 is not claimed.** It is not tested, and its dependency closure differs: `referencing` needs `typing-extensions` below 3.13, and the lock does not contain it. `tests/integration/test_dependency_locks.py` demonstrates this.

## What pins what

| File | Role |
|---|---|
| `requirements/runtime.in` | Exact runtime pins (`numpy==2.5.3`, `scipy==1.18.1`) |
| `requirements/dev.in` | Exact pins of the test toolchain and every transitive dependency for CPython 3.13 on the three targets (including `colorama` with its `win32` marker and `setuptools` for the editable install) |
| `requirements/runtime.lock.txt`, `requirements/dev.lock.txt` | **Generated.** Every published distribution file of each pinned version, with its SHA-256 from the PyPI JSON API (the same set `pip-compile --generate-hashes` emits) |
| `requirements/lock-metadata.json` | **Generated.** Source URL, files and hashes, wheel coverage per target, declared licence fields and `requires_dist` for each pin |
| `pyproject.toml` | The same exact runtime pins and dev extras (only these versions are validated). A test enforces equality with the `.in` files. |
| `.python-version` | Reference interpreter patch release |

The locks cover macOS arm64, Windows x64 and Linux x86-64 (glibc) for CPython 3.13. The generator fails if a pinned version lacks an installable wheel for any target, or if a file is yanked.

## Reproducible environment creation

```bash
scripts/bootstrap.sh          # macOS / Linux
.\scripts\bootstrap.ps1       # Windows (PowerShell)
```

Each script:

1. checks the interpreter (`scripts/check_python.py`);
2. creates `.venv`;
3. runs `pip install --require-hashes --only-binary=:all: --no-input -r requirements/dev.lock.txt`. pip refuses any file whose hash is not listed, any dependency that is not pinned in the lock, and any source build;
4. installs the lab itself with `--no-deps --no-build-isolation -e .` (setuptools comes from the lock);
5. runs `pip check` and `dsp-lab env`.

pip itself is the version bundled with the reference Python (recorded in every report as `packages.pip`). It is not installed from the network.

`scripts/deps/check_locks.py` is an offline check, run in CI, in `run_m1_checks` and in pytest. It verifies:

- every lock entry is an exact pin with SHA-256 hashes;
- the locks equal the `.in` pins and the `pyproject` pins;
- the pin set is transitively closed for each target, with markers evaluated and specifiers satisfied;
- every pin has a wheel for every target and a licence record.

The authoritative proof is still the fresh hashed install in CI on all three platforms.

## Updating a dependency (including security patches)

The build sandbox used to develop DSP-Lab has no access to pypi.org, so lock files are generated in CI. The `hashed-locks` workflow (`.github/workflows/locks.yml`) runs `scripts/deps/generate_hashed_locks.py` on every push to `development/**` that changes `requirements/*.in`, the generator or the workflow. It commits the regenerated locks back to the same branch as `github-actions[bot]` with `[skip ci]`.

1. **Identify the change.** For a security advisory, record its identifier (GHSA or CVE), the affected versions and the fixed version.
2. **Edit the exact pin** in `requirements/runtime.in` or `dev.in`. Also edit `pyproject.toml` for runtime pins and dev extras. If the new version changes its dependencies, add or update those pins too, since `check_locks.py` reports anything missing.
3. **Push to the development branch.** The `hashed-locks` job regenerates and commits `*.lock.txt` and `lock-metadata.json`. Pull that commit.
4. **Review the generated diff.** Check versions, the number of files and hashes, wheel coverage, licence changes in `lock-metadata.json` (update `docs/THIRD_PARTY_LICENSES.md` if a licence changed), and that nothing is yanked.
5. **Push again, or run `m1-core` manually.** This verifies the fresh install with `--require-hashes` on all three platforms and the full lab suite. If any analytic result moves, investigate before accepting. A dependency update must never be absorbed by loosening a tolerance.
6. **Record the update** in `docs/CHANGELOG.md`: package, old and new version, reason (advisory ID), and the CI run that verified it.

Python patch releases follow the same steps with `.python-version`. Prefer a version for which `actions/python-versions` publishes builds on all three runner platforms.

Security monitoring is not automated in M1 (no Dependabot configuration was added, because it would open pull requests against `main`). Recommended owner action: enable GitHub's Dependabot security alerts for the private repository. Alerts change no files; updates still follow the procedure above.

## GitHub Actions pinning

Every `uses:` line is pinned to a full commit SHA with the release tag in a comment. `tests/integration/test_dependency_locks.py` enforces this for all workflow files.

| Action | Tag | Commit |
|---|---|---|
| actions/checkout | v7.0.1 | 3d3c42e5aac5ba805825da76410c181273ba90b1 |
| actions/setup-python | v7.1.0 | 6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 |
| actions/upload-artifact | v7.0.2 | cf430e030ddbb5b0abf93d22962f4752f3646cd9 |
| actions/download-artifact | v8.0.2 | 9000827ccba6bdab643e8b6fd33ac0654aef8333 |

The SHAs were resolved with `git ls-remote --tags https://github.com/actions/<name>`, and the tag commit was confirmed by shallow-cloning each tag and checking `git rev-parse HEAD` and the `action.yml` inputs used. The GitHub REST API for these repositories was not reachable from the build sandbox. To update an action, resolve and verify the new tag the same way, then replace the SHA and the comment.

## CI write permissions and repository growth

- Workflow default permission: `contents: read`. Only two jobs can write: `m1-core / evidence` and `hashed-locks / lock`.
- Both checkouts use `persist-credentials: false`. The token is passed only to the push command, through an environment variable that is masked in logs.
- Each writer refuses to commit outside its scope. The evidence job only commits under `ci-evidence/`. The lock job only commits the three lock outputs.
- The evidence job is serialised per branch (`concurrency`). It runs only on `development/**` branches, and only when the head commit message contains `[evidence]` or a manual run sets `commit_evidence`. Routine pushes no longer grow the repository; their evidence remains a 90-day workflow artifact.
- Measured size: one evidence run for three platforms is about 1.1 MB uncompressed and about 115 KB compressed (`tar czf` of `ci-evidence/run-46449477049-d060000.../`). Runs from the acceptance round, which add the bootstrap log, licence inventory and configuration-equivalence record, are about 1.4 MB uncompressed and 156 KB compressed (`run-46461359176-fc6cf25...`). The whole `ci-evidence/` directory is 7.7 MB uncompressed after six runs. The HTML is already excluded because it is reproducible from the JSON. `MANIFEST.json` records the byte size and SHA-256 of every file.
- Not done (owner decisions): branch protection on `main`, so that no bot can push there, and pruning old evidence directories. Pruning would not shrink git history; rewriting history would.
