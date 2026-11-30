# Repository settings: branch protection and dependency monitoring (OWNER-008, OWNER-010)

## What the implementer could and could not configure (2026-11-30)

The implementer works through a GitHub API proxy. The token has admin permission on the repository, but the proxy refuses the administrative endpoints. Responses observed:

| Setting | Endpoint | Result |
|---|---|---|
| Read branch protection of `main` | `GET /repos/TwistedGenetics/DSP-Lab/branches/main/protection` | 404 "Branch not protected": the feature exists, nothing is configured |
| Write branch protection | `PUT …/branches/main/protection` | **403** "Write access to this GitHub API path is not permitted through this proxy" |
| Create a ruleset | `POST …/rulesets` | **403**, same message |
| Dependabot alerts / vulnerability monitoring | `GET`/`PUT …/vulnerability-alerts`, `…/automated-security-fixes` | **403** "Access to this GitHub API path is not permitted through this proxy" |
| Repository merge options | `GET /repos/…` | merge commits allowed; auto-merge **off** (correct, leave off) |

So branch protection and Dependabot alerts **require the owner's action** in the GitHub web interface (or with `gh` on the owner's own machine). The implementer added the configuration that lives in files: `.github/dependabot.yml`, which takes effect once merged to `main`.

## Owner action 1: protect `main` (OWNER-008)

**Web interface.** Repository → **Settings** → **Branches** → **Add branch protection rule** (classic rule). Then:

1. **Branch name pattern:** `main`
2. Tick **Require a pull request before merging**.
   - Leave **Require approvals** *unticked*. With one owner, a required approval could never be given to your own pull request (OWNER-008 forbids that blocking setup).
   - Tick **Dismiss stale pull request approvals when new commits are pushed**.
3. Tick **Require status checks to pass before merging**, and **Require branches to be up to date before merging**. In the search box add the four checks produced by the `m1-core` workflow: `macos-arm64`, `windows-x64`, `linux-x64` and `cross-platform comparison`. They appear in the list once they have run in the last week.
4. Tick **Require conversation resolution before merging**.
5. Tick **Do not allow bypassing the above settings**, so that administrators cannot bypass the rule either.
6. Leave **Allow force pushes** and **Allow deletions** *unticked*.
7. **Create**.

**Command line, from your own machine** (the payload is committed as `docs/governance/branch-protection-main.json`):

```bash
gh api -X PUT repos/TwistedGenetics/DSP-Lab/branches/main/protection \
  --input docs/governance/branch-protection-main.json
gh api repos/TwistedGenetics/DSP-Lab/branches/main/protection --jq '{checks: .required_status_checks.contexts, admins: .enforce_admins.enabled, reviews: .required_pull_request_reviews.required_approving_review_count, conversations: .required_conversation_resolution.enabled, force: .allow_force_pushes.enabled, delete: .allow_deletions.enabled}'
```

Expected output of the second command:

```json
{"checks":["macos-arm64","windows-x64","linux-x64","cross-platform comparison"],"admins":true,"reviews":0,"conversations":true,"force":false,"delete":false}
```

If GitHub responds that branch protection needs a paid plan for private repositories, the alternative is a repository ruleset (**Settings → Rules → Rulesets → New branch ruleset**) with the same rules: target `main`, require a pull request (0 approvals), require the four status checks, block force pushes, restrict deletions, require conversation resolution, and no bypass list. If neither is available on the current plan, record that here. The workflow then stays procedural: every change to `main` goes through a pull request with green checks, as the M1 merge did.

## Owner action 2: dependency vulnerability monitoring (OWNER-010)

Repository → **Settings** → **Code security** (the section may be called "Code security and analysis" or "Advanced Security", depending on the plan):

1. **Dependency graph:** enable it (required for alerts on private repositories).
2. **Dependabot alerts:** enable them.
3. **Dependabot security updates:** optional. If enabled, a security pull request for a pip pin will fail the `Lock consistency` CI step by design, because the hashed locks must be regenerated through `docs/DEPENDENCY_MANAGEMENT.md`. Treat such a pull request as a notification and reproduce the change through the procedure.
4. **Dependabot version updates** are configured by `.github/dependabot.yml`: weekly pull requests for GitHub Actions SHA pins; none for pip pins.
5. Do **not** enable auto-merge for any dependency pull request (OWNER-010).

Command-line equivalent (owner's machine):

```bash
gh api -X PUT repos/TwistedGenetics/DSP-Lab/vulnerability-alerts
gh api repos/TwistedGenetics/DSP-Lab/vulnerability-alerts -i | head -1   # expect "HTTP/2.0 204" when enabled
```

Feature availability on the current plan was not visible through the proxy. If the dependency graph does not recognise the lock files (`requirements/*.lock.txt`), alerts still cover the GitHub Actions in the workflows. In that case the pip pins are monitored only manually, through PyPI advisories and the procedure. Record the observed result here after enabling.

## Status log

| Date | Item | State | By |
|---|---|---|---|
| 2026-11-30 | Branch protection on `main` | Not configured; owner action 1 pending | Implementer (blocked by proxy) |
| 2026-11-30 | Dependabot alerts / dependency graph | Not enabled; owner action 2 pending | Implementer (blocked by proxy) |
| 2026-11-30 | `.github/dependabot.yml` | Committed; active once on `main` | Implementer |
| 2026-11-30 | Auto-merge | Disabled (repository setting); leave off | Verified via API |
| 2026-11-30 | Annotated tag `v0.2.0-m1` | Created locally on `e21e937`; **push refused by the proxy (HTTP 403)**, not retried; owner action 3 pending | Implementer (blocked by proxy) |
| 2026-11-30 | Pull request #1 `development/m1-core` → `main` | Opened through the REST API; checks `macos-arm64`, `windows-x64`, `linux-x64`, `cross-platform comparison` green in run 46478886786 (evidence job skipped by design on pull requests) | Implementer |
| 2026-11-30 | Controlled merge of #1 | **Merged with a merge commit** `0195b443905586cc323fb379f30aa9e3769931aa` (parents `beaf816` and `e21e937`, tree identical to `e21e937`). No protection existed to bypass; the protected-branch procedure was followed manually | Implementer (OWNER-006) |
| 2026-11-30 | Annotated tag `v0.2.0-m1` (owner action 3) | **Done by the product owner.** Remote tag object `fd5469fb5d09463542bececcfecb7e174bfa3963` → commit `e21e9371058c98e7eb890de8a19975cc04f925c0`. Verified independently by ChatGPT and by the implementer (`git ls-remote`, read-only). The implementer's unpublished local tag object (`2433ac4`, same target) is superseded and is never pushed. The remote tag must not be recreated, deleted or moved | Product owner; verified by ChatGPT and the implementer |

## Owner action 3: push the M1 checkpoint tag (completed 2026-11-30)

**Completed by the product owner on 2026-11-30** (tag object `fd5469f`, target `e21e937`; see the status log). The instructions below are kept for the record. The implementer's proxy refused tag pushes (`git push origin refs/tags/v0.2.0-m1` → `RPC failed; HTTP 403`). The tag should mark commit `e21e9371058c98e7eb890de8a19975cc04f925c0` (the closure-report commit, the second parent of the merge commit on `main`). From your own clone:

```bash
git fetch origin
git tag -a v0.2.0-m1 e21e9371058c98e7eb890de8a19975cc04f925c0 \
  -m "DSP-Lab M1 checkpoint (version 0.2.0): accepted at fc6cf25, closed at e21e937 (LAB-M1-013, owner decisions OWNER-001..014). Internal use only (OWNER-014)."
git push origin v0.2.0-m1
git ls-remote origin refs/tags/v0.2.0-m1    # expect one line ending in refs/tags/v0.2.0-m1
```

Alternatively: **Releases → Draft a new release → Choose a tag → type `v0.2.0-m1` → Target: the commit `e21e937`**. Save it as a draft or pre-release only. Do not publish binaries or source archives outside the organisation (OWNER-014).
