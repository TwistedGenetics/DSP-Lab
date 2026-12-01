# Owner instructions: repository protection and security (review document 11, Q-4 and §15)

These are **owner actions**. The implementer cannot perform them:
- the session token has no administration rights;
- the API proxy answers 403 for the security and Actions-permission endpoints;
- tag pushes are refused, and the standing instruction is not to push tags.

Nothing below has been changed by the implementer.

## State observed through the API (2026-12-01, `scripts/review/repo_governance.py`, `results/m2.1/verification/repo_governance.json`)

| Item | Observed |
|---|---|
| `main` branch protection | none (`protected: false`) |
| Rulesets | `[]` |
| Vulnerability and Dependabot alerts | not verifiable (HTTP 403 through the proxy) |
| Actions permissions | not verifiable (HTTP 403) |
| Actions pinned by SHA | yes (`.github/workflows/*.yml`) |
| Installs | `--require-hashes --only-binary=:all:` (bootstrap) |

## Re-check for review document 12 §17 (2026-12-01, M2.2 cycle 3; `results/m2.2/cycle3/repo_governance.json`)

Nothing below has been configured by the implementer, and nothing is claimed as configured that the API did not show.

| Outstanding owner action | Verified state now | Instruction |
|---|---|---|
| M2.1 baseline tag `m2.1-baseline` | **absent** (`git ls-remote --tags`: only `v0.2.0-m1`) | §4 below |
| `main` ruleset | **none** (`rulesets: []`; `branches/main/protection`: 404 "Branch not protected") | §1 |
| Required CI checks | **none enforced** (no ruleset or protection) | §1 (m1-core contexts) |
| Force-push prevention | **not configured** | §1 (`non_fast_forward`) |
| Branch deletion prevention | **not configured** | §1 (`deletion`) |
| Dependency graph | **not verifiable** (HTTP 403 through the proxy) | §2 |
| Dependabot alerts | **not verifiable** (HTTP 403) | §2 |

Required status checks to add for M2.2 work, in addition to the m1-core contexts of §1: none are mandatory for
`main` yet (the m2-statistics workflow runs only on demand); if the owner wants them on development branches, the
contexts are `generate captures once (linux-x64)`, `statistics macos-arm64`, `statistics windows-x64`,
`statistics linux-x64` and `compare`.

## Concise checklist (review document 13 §19; state re-checked at the M2.2 targeted closure, `results/m2.2/closure/repo_governance.json`)

The state is unchanged since cycle 3:
- `main` is unprotected;
- there are no rulesets and no required checks;
- force-push and deletion prevention are not configured;
- the `m2.1-baseline` tag is absent (only `v0.2.0-m1` exists);
- the dependency graph and Dependabot cannot be verified with the session token (HTTP 403).

The implementer changes no settings. Each item takes a few minutes in the web UI; sections 1–4 below give the steps.

1. **Settings → Rules → Rulesets → New branch ruleset** for `main`:
   - restrict deletions;
   - block force pushes;
   - require a pull request;
   - require the status checks `m1-core` (all three platform jobs and `cross-platform comparison`).
   
   Section 1.
2. **Settings → Code security:** enable the dependency graph, Dependabot alerts and Dependabot security updates. Section 2.
3. **Tag the accepted M2.1 baseline** from a local clone. `7e2070371702822b2221e01a7bb9db6dc348d028` is the baseline commit recorded in `docs/governance/baselines/M2_1_BASELINE_MANIFEST.json`. Section 4.

   ```
   git tag -a m2.1-baseline 7e2070371702822b2221e01a7bb9db6dc348d028 -m "DSP-LAB-M2.1-BASELINE"
   git push origin m2.1-baseline
   ```
4. **Later, only if M2.2 is accepted:** create the proposed M2.2 tag. The name and commit are in `docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed.json`. Do not create it before acceptance.

None of these changes visibility, and none is a precondition for continuing authorised engineering work.

## 1. Protect `main` with a ruleset (web UI)

Settings → Rules → Rulesets → New branch ruleset:

- **Name:** `protect-main`. **Enforcement:** Active.
- **Target:** default branch (`main`).
- **Bypass list:** empty. With no bypass, even administrators go through pull requests.
- **Rules:**
  - Restrict deletions;
  - Block force pushes;
  - Require linear history (optional);
  - Require a pull request before merging: 1 approval, dismiss stale approvals, require conversation resolution;
  - Require status checks to pass, with the branch up to date. Required checks (m1-core):
    - `macos-arm64`
    - `windows-x64`
    - `linux-x64`
    - `cross-platform comparison`

Equivalent API call, run from the owner's own authenticated `gh`:

```
gh api -X POST repos/TwistedGenetics/DSP-Lab/rulesets --input - <<'JSON'
{"name": "protect-main", "target": "branch", "enforcement": "active",
 "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
 "bypass_actors": [],
 "rules": [
  {"type": "deletion"}, {"type": "non_fast_forward"},
  {"type": "pull_request", "parameters": {"required_approving_review_count": 1,
    "dismiss_stale_reviews_on_push": true, "require_code_owner_review": false,
    "require_last_push_approval": false, "required_review_thread_resolution": true}},
  {"type": "required_status_checks", "parameters": {"strict_required_status_checks_policy": true,
    "required_status_checks": [{"context": "macos-arm64"}, {"context": "windows-x64"},
                               {"context": "linux-x64"}, {"context": "cross-platform comparison"}]}}
 ]}
JSON
gh api repos/TwistedGenetics/DSP-Lab/rulesets          # verify: the ruleset is listed, enforcement "active"
```

Optionally, protect the development branches against deletion and force pushes with a second ruleset targeting `refs/heads/development/**`. The CI evidence job pushes ordinary commits, so do not require pull requests there.

## 2. Security features

Settings → Code security, or via the API:

```
gh api -X PUT repos/TwistedGenetics/DSP-Lab/vulnerability-alerts            # Dependabot alerts (needs the dependency graph)
gh api -X PUT repos/TwistedGenetics/DSP-Lab/automated-security-fixes        # Dependabot security updates
gh api repos/TwistedGenetics/DSP-Lab/vulnerability-alerts -i | head -1      # verify: 204 = enabled
```

- The dependency graph is on by default for public repositories. For a private repository, enable it in Settings → Code security.
- Secret scanning and push protection are recommended if available on the plan.
- Optionally, enable Dependabot version updates for GitHub Actions and pip. Updates arrive as pull requests and must be reviewed. They do not bypass the hashed lock files (`docs/DEPENDENCY_MANAGEMENT.md`).

## 3. Actions permissions

Settings → Actions → General:
- allow only actions pinned to a full commit SHA, or select "Allow actions created by GitHub" (the workflows use only `actions/*`, pinned by SHA);
- workflow permissions: **Read repository contents** by default. The `commit evidence to branch` job requests `contents: write` explicitly.

## 4. The M2.1 baseline tag (D-M2.2-4)

The commands are in `docs/reports/M2_1_MAINTENANCE_REPORT.md` §6. They create the annotated tag `m2.1-baseline` on `7e2070371702822b2221e01a7bb9db6dc348d028` only if it does not exist. They never move a tag. `v0.2.0-m1` is not touched.

## 5. After these actions

Re-run `scripts/review/repo_governance.py` (or the `gh api` verification commands above) and record the result in `docs/governance/ENGINEERING_APPROVALS.md`.
