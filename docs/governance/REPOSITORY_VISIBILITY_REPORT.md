# Repository visibility report (checkpoint 19 §14)

Nothing was changed. This report records what the repository's visibility is, the evidence for it, what its history
shows, and what the choice means.

## 1. Current visibility: PRIVATE

| Evidence (read 2026-12-02, about 15:05 UTC) | Value |
|---|---|
| `gh api repos/TwistedGenetics/DSP-Lab` → `visibility` | `private` |
| same → `private` | `true` |
| same → `created_at` | 2026-11-29T21:58:58Z |
| same → `updated_at` (last change of repository metadata or settings) | 2026-11-30T18:03:05Z |
| same → forks, stars, watchers | 0, 0, 0 |
| Repository list of the owner's account (session tool) | DSP-Lab listed as `private`; most other Twisted Genetics repositories are `public` |

## 2. Visibility history (what is accessible)

- **No change record is readable from this session.** GitHub's audit log, the place where a visibility change is
  recorded, belongs to the account settings and is not reachable here. The owner can see it under
  Settings → Security log (filter `repo.access`).
- **Repository events API** (`/repos/.../events`, 41 events back to 2026-11-29T22:06Z): pushes, two pull-request
  events and two create events. There is **no `PublicEvent`**, the event GitHub emits when a repository is made
  public. Within that window the repository was therefore never switched to public. (A switch from public to private
  emits no event, so this alone cannot prove it was always private.)
- **`updated_at` = 2026-11-30T18:03Z** shows a settings or metadata change 15 minutes after commit `422c3e0`
  (2026-11-30 17:48Z). What changed is not readable.

## 3. What the repository's own records say

- **OWNER-014** (`docs/governance/OWNER_DECISIONS.md`, in force since `422c3e0`, 2026-11-30): "DSP-Lab is an internal
  engineering application. Do not publish, commercially distribute or release its source or binaries." Its recorded
  consequence: "**Repository stays private.**"
- **`LICENSE`** (same commit): "All rights reserved. PROPRIETARY AND CONFIDENTIAL".
- **Review document 16** (2026-12-01) twice refers to "the public repository" in its runner-security conditions.
  Checkpoints 18 and 19 describe an earlier owner direction to keep the repository public.

So the recorded owner decision (OWNER-014) and the licence say **private**, and that matches the current setting. The
references to a public repository appear only in the review documents. Which of the two reflects the owner's present
intention is **the owner's decision**; this report does not resolve it.

## 4. Implications

| | Private (now) | Public |
|---|---|---|
| Intellectual property | Source, methods, evidence and the Heritage policy stay confidential, consistent with OWNER-014 and the proprietary licence | Everything in the repository **and its full history** becomes readable and clonable by anyone. Making it private again later does not recall copies. The proprietary licence still forbids use, but confidentiality is lost |
| Product information | Paula's Revenge audit references and product-linked fixtures stay internal | They become public |
| GitHub Actions cost | Billed: standard runners at $0.006 (Linux), $0.010 (Windows), $0.062 (macOS) per minute after the plan's included amount. Estimated gross usage for December to date is in `CI_BUDGET.md` | Standard GitHub-hosted runners are free |
| Security features | Dependency graph and some protections need enabling or a paid plan | Enabled by default or free |
| Self-hosted runners | Risk limited to collaborators | Must never be attached: any fork's pull request could run code on the machine |

**Engineering recommendation:** keep the repository private unless the owner decides to revoke OWNER-014. The CI cost
is bounded by the owner's $60 budget and the tiered CI. Confidentiality, once given up, cannot be restored. If
public visibility is wanted for cost reasons alone, a cheaper route is to keep this repository private and reduce
macOS minutes further.

## 5. Owner decision

☐ Keep private (OWNER-014 stands; the review documents' "public" wording is corrected in later documents)
☐ Make public (revokes OWNER-014; requires a licence and content review first)
