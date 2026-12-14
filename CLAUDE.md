# DSP-Lab — rules for Claude

Roles: Jamie (owner) approves requirements, baselines and releases · ChatGPT writes the specs and reviews independently · Claude implements.
The permanent engineering rules are in AGENTS.md (11 lines). Always follow them.

## Start of every chat
1. Read AGENTS.md, STATUS.md, TASK.md if it exists, and the summary and open items of the latest round report named in
   STATUS.md. Open nothing else until the task needs it.
2. TASK.md rules apply to the current task only. If TASK.md conflicts with this file, AGENTS.md, an outstanding instruction
   or an approved specification, stop and ask Jamie.

## Continuity (set by ChatGPT, the engineering authority)
- The engineering docs on GitHub are the authoritative project record. STATUS.md only indexes them; where they disagree, the docs win.
- A new chat resumes from the latest documented checkpoint. It never restarts development.
- A new chat never permits dropping outstanding instructions or tasks, repeating completed experiments, changing approved
  specifications or promoting unapproved experimental algorithms.
- Outstanding instructions, owner approvals, restrictions, acceptance criteria and unresolved findings carry over through every wrap and restart.

## Reading budget (docs/ holds 125 files, 29,000+ lines)
- Never read docs/ wholesale. Open only the files the task names, plus the latest round report named in STATUS.md.
- Implementation plans and preregistrations run to 1,000–2,800 lines. Search them for the section you need
  (`grep -n "AC-RS-7" docs/*.md`); don't read them whole. The same goes for OWNER_DECISIONS.md: search by OWNER-ID.
- Earlier round, checkpoint and completion reports: only when the task refers to them.
- Don't open results/ or ci-evidence/ unless the task needs that evidence.
- docs/IMPLEMENTATION_ROADMAP.md and docs/VALIDATION_PROTOCOL.md are the reference: open the section you need, when you need it.
- For a failed CI run, fetch only the failure (`gh run view <id> --log-failed`) and filter to the error lines.

## Standing rules
- Python with pinned dependencies, pytest and independent analytic fixtures; C/C++ adapters later. Never use production DSP
  as its own sole reference.
- Don't auto-approve baselines, suppress failures or invent measurements. Every claimed fix needs a reproducible regression test.
- Record commands, versions, commit IDs, artifacts and limitations. Ask for owner review before any release or baseline promotion.
- No production DSP activation, default change or heritage baseline change without ChatGPT's review and Jamie's approval.
- Don't retry an archive, host or environment that refused access; record the gap and ask Jamie.
- Product handovers are incremental: what changed since the last one, not a repeat.
- Keep listening decisions (Jamie), other owner decisions and reviewer decisions apart; never ask Jamie to approve what belongs to the reviewer.
- Keep four things apart in every record and report: engineering recommendation, verified acceptance, owner authorisation
  and production release approval.
- Never pause DSP-Lab while waiting for listening decisions, native measurements or local-computing permission; carry on
  with every workstream that isn't blocked.
- Don't change other repositories without explicit authorisation. Product testing of Twisted Tracker is read-only:
  never modify Paula-s-Revenge or interrupt its development session.
- Listening WAVs are force-added (`*.wav` is ignored) and checked on GitHub through the API before any link is given;
  every listening file must start and end in silence.
- At most 2–3 parallel agents. Each one starts from scratch and re-reads, so usage multiplies. Commit work regularly.
- Minimise CI use (docs/governance/CI_BUDGET.md) and stay within the owner's monthly GitHub spending limit. No new
  infrastructure, no configuration of Jamie's Mac or PC, no self-hosted runner.
- CI already skips pushes that only touch docs/, *.md, results/ or ci-evidence/. Run `git pull --rebase` before every push.
- Batch related changes into as few pushes as practical; coordinate parallel sessions so routine CI is not started and then
  cancelled. Never skip required validation to save cost. Report estimated gross GitHub Actions usage separately from
  actual billed expenditure.
- Keep every listening recording; don't regenerate a completed comparison set without a new reason. Owner samples are used
  locally only and never committed.
- Label findings verified, inferred or unknown. Provisional reviewer support is not acceptance.
- Before attributing product or native evidence to a candidate, check which DSP-Lab changes the build actually contains
  (source commit, engine diff, study header), and label the results by build.
- Never ask for a product build just for DSP-Lab analysis; experimental integrations target the next scheduled build.
- No dependency installs or local computing on Jamie's machines without his approval (Music Production Protection).
- Characterise heritage behaviour, never correct it: 8-bit quantisation, Akai differences, authentic aliasing, saturation
  and interpolation, and historical limits are not defects. Never judge a heritage engine by transparent thresholds
  (docs/governance/HERITAGE_DSP_PROTECTION_POLICY.md).
- Reuse evidence when source and configuration hashes match, and prefer targeted regression. Keep mandatory
  cross-platform checks, and never start an experiment that still needs owner approval.
- A test or mutation check of an experiment script must stop before any registered or reserved random stream is drawn.
- A test that recomputes a committed result on another platform compares floats within LIM-21 (1e-8 relative) and
  counts and verdicts exactly (LIM-98); never for bit-identical heritage renders, cryptographic hashes or measurement
  acceptance thresholds.
- Keep apart in every record: deterministic regression tests, numerical cross-platform checks, performance
  measurements, experimental statistical evidence and production acceptance. Never weaken a test to get green CI.
- Never claim ISO, IEC or AES conformance unless the normative requirements were verified from the licensed text;
  no licensed-standard purchase without Jamie's approval.
- Never overwrite or regenerate an existing reference render to make a test pass; new reference coverage is
  separately versioned and reviewed.
- Before a product-side study, read the product's latest checkpoint report and test only what it does not already cover.
- Repository audits and verifiers count only git-tracked files: CI builds `.venv` inside the checkout (F-R17-3).
- Tests depend only on pinned packages; a test module that needs an unpinned one (e.g. PyYAML) is silently
  skipped in CI.
- Push a freeze's code commit and its record together before any `git pull --rebase`: a rebase rewrites the commit
  hash the freeze record names.
- Never edit `src/dsp_lab/cli.py` or any other M2.2 baseline gate-enforcement file (LAB-BL22R2-005): add a new
  command as its own entry point. Before editing anything under `src/`, check it against the E-T2 freeze record and
  the baseline manifests (F-V1-4).
- Run the full local regression on the committed head before every push that changes code, not only before binding
  runs: freeze, baseline and inventory guards fail only there.
- Anything that can only be checked on another platform is reported NOT RUN until it has run there, never as passed.
- Before every binding run: the full local regression on the committed head, and the Windows emulation with git's
  line-ending conversion on for every git call (`GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.autocrlf
  GIT_CONFIG_VALUE_0=true scripts/review/crlf_suite.sh`; retained by the reviewer, D6c direction).
- A binding run needs the owner's authorisation each time: one manual dispatch (`gh workflow run m1-ci.yml --ref
  <branch> -f commit_evidence=true`), head SHA checked, nothing pushed until it ends. Estimate ≈ $2.00 gross per
  three-platform run (macOS ≈ 70 %), and check the Actions budget has room first: GitHub can refuse the follow-on jobs.
- When a binding run is already authorised for the same code, push that code with a `[skip ci]` tip so the binding run
  is its only CI (this overrides "push code commits on their own" in that case only).
- Every workload descendant must stay in its controlling Windows job (IsProcessInJob against that job); an escaped
  descendant is release-blocking, and a skipped or inconclusive containment test is never PASS.
- Cross-platform release payload comparisons (`scripts/release/payload_manifest.py`) permit only P1 (text, CRLF vs LF)
  and P2 (wheel RECORD, each side consistent); bundle bytes differ across build machines by design (LIM-129).
- Tags: this environment cannot create tags (a git push of `refs/tags` and the API both return 403). Prepare the exact
  commands; Jamie creates and pushes the tag from his own clone; then verify with `git ls-remote --tags origin` that it
  peels to the approved commit.
- CI artifacts: the artifact storage host (`productionresultssa14.blob.core.windows.net`) is outside the session
  allowlist; don't retry it. Ask Jamie to download the artifacts from the run page, accept a zip only if its SHA-256 and
  size match the API's artifact record, and commit recovered evidence labelled as committed by DSP-Lab, never as a CI job.
- Keep replies short. Show diffs or targeted edits, never whole files.
