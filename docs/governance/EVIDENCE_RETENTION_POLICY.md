# Evidence-retention policy (tiered)

Review document 13 §9. This policy applies to DSP-Lab statistical and validation evidence from M2.2 onward. Evidence already committed stays where it is and is not rewritten.

## Tier 1: permanent, in git (small, text)

| Evidence | Where (M2.2) |
|---|---|
| Source commits, frozen-source hashes | `results/m2.2/cycle3/FROZEN.json`, commit IDs in every results file |
| Configuration hashes | `results/m2.2/*/*.json` (`configuration.sha256`); `src/dsp_lab/configs/index.json` |
| Generator specifications, seeds, ground truth | `scripts/m2_2/detection_statistics_v3.py` (`GENERATOR_REVISION`, seed roots, `SPENT_ROOTS`); `truth` in every trial row |
| Per-capture digests | `results/m2.2/cycle3/archive/{routine,calibration,heldout}-captures.json`, one SHA-256 per capture: sha256(stimulus + y + ref) |
| Criteria and summaries | `calibration.json`, `heldout.json` (`acceptance`), the reports in `docs/reports/` |
| Failed-case metadata | trial rows of `heldout.json`; `docs/reports/M2_2_CYCLE3_STATISTICAL_VALIDATION.md` |
| Reproduction instructions | report sections "Reproduction"; script docstrings |
| CI logs | `results/m2.2/cycle3/ci/*.log` (taken with `gh run view --job … --log`) |

## Tier 2: compact lossless fixtures, in git (binary, small)

`tests/fixtures/m2_2/retained/` holds 21 captures (4.5 MB) bit for bit, each with a manifest entry. An entry gives:
- the source;
- the reason the capture is retained;
- per-array SHA-256;
- the recorded outcome.

The fixtures are built by `scripts/m2_2/retain_fixtures.py`.

| Class | Fixtures |
|---|---|
| Failed held-out cases | `fp-02152`, `fp-03002` (trusted false arrivals) |
| Instability cases (LIM-93) | `fp-02140`, `fp-03935` |
| Boundary cases | `bandwidth-04010` (1.25 kHz miss), `bandwidth-04077` (2.5 kHz miss) |
| Representative calibration cases | `fp-00000` (direct), `fp-02004`, `bandwidth-04120`, `multi-04342` |
| Mutation counterexamples | `mutation-disable` (also underestimate, sidelobes), `mutation-overestimate`, `mutation-ignore_W`, `mutation-suppress_genuine`, `mutation-promote_ambiguous`, `contract-pos`, `contract-neg`, `contract-ignore-M` |
| Closure finding | `finding-F-M2.2-C1` |
| Limitation cases (LIM-88) | `ringing-truncated-inside`, `ringing-truncated-end` |
| Not regenerable bit for bit | all sweep captures above, stored with their stimulus (LIM-94) |

`tests/integration/test_retained_fixtures.py` makes three checks:
- every array against the fixture manifest;
- every archived capture against the committed per-capture digest, so the fixture is the capture that was analysed;
- a re-analysis that reproduces the recorded outcome.

**Admission rule.** A new case enters tier 2 when it belongs to one of the classes above. The capture must be under 1 MB compressed and verified against its tier-1 digest. The tier-2 budget is 25 MB per milestone. Exceeding it needs owner approval.

## Tier 3: large archives (not in git)

A full statistics phase is an archive of 74 files: a manifest, a stimulus file and 72 shards of about 6 MB each. It is about 670 MB in total (LIM-92).

**Current handling.**
- CI uploads the phase archive as an artifact kept for **3 days**: `.github/workflows/m2-statistics.yml`, `retention-days: 3`.
- Statistics outputs and logs are kept for 90 days.
- Only the tier-1 digests are permanent.
- The archive can be regenerated from the seeds. Direct captures regenerate bit-identically. Sweep captures do not: they differ at rounding level across CPUs (LIM-94).

### Storage options investigated (GitHub documentation, 1 December 2026)

| Option | Limits | Cost for one 670 MB phase archive | Remarks |
|---|---|---|---|
| Actions artifact, long retention | Default retention 90 days. Configurable from 1 to 90 days for public repositories and from 1 to 400 days for private ones. | Included artifact storage per account: 500 MB (Free), 1 GB (Pro), 2 GB (Team). Above that, $0.008 per GB per day (about $0.24 per GB-month): roughly $0.16 a month per archive beyond the allowance. | Expires; the cost recurs; shares the allowance with every other artifact. |
| Release assets | Each file must be under 2 GiB; up to 1000 assets per release; no limit on total release size or bandwidth. | No charge. | Permanent until deleted. Needs a release, and a release needs a tag. Tags are owner actions: the session proxy refuses tag pushes, and release tags need owner approval. |
| Git LFS | Free and Pro on the current billing platform: 10 GiB storage and 10 GiB download bandwidth included per month. Team: 250 GiB of each. | Within the allowance for a few archives. Each clone or CI download counts against bandwidth, about 0.67 GB per fetch per platform. | Bandwidth is the binding limit if CI fetches the archive. |
| Owner workstation (Windows, i9, 64 GB) | Local disk | Hardware the owner already has | A cold copy with digests. **No self-hosted runner is installed or configured** without separate owner authorisation (review document 13 §9). |

### Recommendation (owner decision)

1. **Primary archive.** Attach each frozen phase archive (manifest, stimuli, shards) to an owner-created GitHub release, for example `m2.2-heldout-archive-<freeze commit>`. Record the shard and manifest SHA-256 in tier 1 next to the per-capture digests. This keeps the archive permanently at no charge, within the per-file limit (shards about 6 MB).
2. **Secondary copy.** Keep a copy on the owner's workstation, verified with `detection_statistics_v3.py verify`.
3. **CI transport.** Keep the 3-day artifact as the transport between CI jobs only.
4. **Not recommended.** Long-retention artifacts, because they expire and the cost recurs. Git LFS for archives that CI fetches, because of bandwidth.

**What to keep.**
- Calibration and held-out archives of every phase that supports an acceptance claim: currently cycle 3, freeze `0616867`.
- Development archives (`arch_dev*`, routine) are not kept beyond their tier-1 digests.

**Until the owner decides.**
- The cycle-3 calibration and held-out archives exist only in this working session (`/tmp/f6/arch_calib`, `/tmp/f6/arch_heldout`) and in expired CI artifacts.
- The tier-2 fixtures and tier-1 digests are the permanent record.
- The full archives can be regenerated from the seeds: direct captures bit-identically, sweep captures to within rounding (LIM-94).

Sources:
- [About billing for GitHub Actions](https://docs.github.com/en/billing/managing-billing-for-github-actions/about-billing-for-github-actions)
- [Usage limits and artifact retention](https://docs.github.com/en/actions/reference/usage-limits-billing-and-administration)
- [About releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)
- [About billing for Git LFS](https://docs.github.com/en/billing/using-the-new-billing-platform/about-billing-for-git-large-file-storage)
