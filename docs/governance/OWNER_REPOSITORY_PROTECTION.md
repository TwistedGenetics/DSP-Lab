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
