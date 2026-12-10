# DSP-Lab — Round 16 Engineering Direction

Following the independent engineering status review, proceed with the following work package.

## 1. Independent engineering review preparation

Prepare a consolidated evidence package addressing C1–C14 in `DECISION_SHEET_R15.md`.

For each item, provide:

- Proposed engineering decision and justification.
- Relevant mathematical or technical evidence.
- Source files and pinned commit references.
- Regression results.
- Known limitations and implementation risks.
- Recommended acceptance criteria.
- Whether the decision blocks another development activity.

Do not mark independent engineering decisions as approved on behalf of ChatGPT.

## 2. M2 milestone closure

Prioritise closing the outstanding acceptance requirements for M2.2–M2.6.

- **M2.2:** Prepare revision 2 for final independent acceptance.
- **M2.3:** Resolve outstanding measurement claim-scope requirements.
- **M2.4:** Finalise the E-T2 experimental methodology before requesting execution approval.
- **M2.5:** Prepare multicore scaling and performance validation using the shared local computing infrastructure where authorised.
- **M2.6:** Complete the reference library acceptance evidence and document outstanding statistical limitations.

Continue M2.7–M2.10 research in parallel where there are no unresolved dependencies.

## 3. Twisted Tracker

Test Build 2 has shipped. Do not rebuild or modify this release unnecessarily.

Prepare the following for Test Build 3:

- Investigate C14 and the proposed `dropTailsOf` behaviour.
- Verify that replacing instruments cannot produce incorrect audio tails, clicks, invalid reads or unexpected discontinuities.
- Compare 2 ms and 3 ms anti-click release behaviour.
- Validate STOP, retrigger and note-off behaviour.
- Investigate short-sample protection and slice-onset refinement.
- Measure CPU overhead, memory consumption and worst-case processing headroom.
- Preserve authentic tracker playback characteristics.
- Continue OctaMED authenticity research without prematurely approving experimental implementations.

Keep experimental changes isolated until independently reviewed and authorised for product integration.

## 4. Paula's Revenge compatibility

DSP-Lab must distinguish intentional vintage hardware behaviour from genuine DSP defects.

The following must not be automatically corrected:

- Intentional 8-bit quantisation characteristics.
- Akai engine inconsistencies that reproduce original hardware.
- Authentic aliasing, saturation and interpolation behaviour.
- Deliberate historical playback limitations.

Develop engine-specific acceptance profiles rather than applying modern transparent DSP thresholds universally.

## 5. Computing and GitHub Actions

Coordinate with TG-Development's shared infrastructure programme.

- Avoid duplicate CI execution.
- Prefer incremental and targeted regression testing.
- Reuse valid evidence where source and configuration hashes match.
- Preserve mandatory cross-platform acceptance checks.
- Use authorised local runners where available.
- Respect Music Production Mode and manual local-computing authorisation.
- Do not initiate expensive experiments requiring outstanding owner approval.
- Do not weaken validation to reduce costs.

## 6. Owner decision management

Separate outstanding decisions into:

- Owner listening decisions.
- Owner commercial or product decisions.
- Independent engineering decisions.
- Software implementation decisions.

Consolidate related questions to minimise unnecessary owner intervention.

## 7. Next checkpoint

Publish a consolidated Round 16 engineering checkpoint containing:

- Current development commit.
- Milestone completion status.
- Regression test totals.
- Laboratory validation results.
- Cross-platform consistency results.
- Native hardware validation evidence.
- CI run links.
- Outstanding defects and risks.
- C1–C14 independent review evidence.
- Remaining owner approvals.
- Computing resource consumption.
- Proposed next development priorities.

Ensure all evidence links are accessible and pinned to the correct commits.

Continue non-blocked parallel development. Do not merge unapproved experimental implementations into protected branches or modify other product repositories without authorisation.

Proceed with the authorised work and present the next checkpoint for independent engineering review.