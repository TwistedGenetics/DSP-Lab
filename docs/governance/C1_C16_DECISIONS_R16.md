# Reviewer decisions C1–C16 (round 16 checkpoint 1)

Source: the independent engineering direction of 2026-12-10 (ChatGPT), archived verbatim as
`reviews/2026-12-10_21_ROUND_16_CP1_INDEPENDENT_ENGINEERING_DIRECTION.txt`
(SHA-256 `bfdd4d43c5b24d7d702dd6bf8a0c98044a94d344bb40fd5aaff17ff7cc4909cb`). The direction reviewed head `b4f7a9d`
with evidence at `f2d5fea`. The evidence it answers is `C1_C15_REVIEW_EVIDENCE_R16.md`.

**Status of every row: a conditional independent engineering decision.** It is an engineering recommendation and is
not verified acceptance. None of these rows is owner approval, and none releases, promotes, defaults or integrates
anything. Where a row names an owner decision (P#), that decision is still open. The reviewer's direction does not
make it for the owner.

| # | Reviewer direction (conditional) | Owner decision still needed | Remaining conditions (DSP-Lab reading) | DSP-Lab work it opens |
|---|---|---|---|---|
| C1 | Round 15 candidate conditionally accepted for Test Build 3, experimental and test-only | P1 (TB3 contents) | the TASK.md s2 validation list; no production default | TB3 readiness studies (ROUND_16.md s6, s7, s9, s11) |
| C2 | `skipUnsounded` accepted within the candidate; `stopAtOnset` study-only; **pre-roll research closed** unless new evidence | — | stays inside the experimental candidate | s8 closed by this decision (no further pre-roll work) |
| C3 | Quarter-cap protection is the study default; alternatives experimental; thresholds provisional | L3 (guard length) | no binding threshold | s9 short-percussion comparison |
| C4 | Browser ownership and retirement requirements adopted; validate against the actual product code | L4 (3 / 5 ms) | validation against product source, read only | s11 |
| C5 | Alternative processing deferred until native measurements justify it | — | native figures at TB3 | none now |
| C6 | Reconciled PF-007 engineering spec conditionally accepted | P2 (file format) | file-format changes need the owner | s12 load/save paths (spec-level) |
| C7 | OctaMED source-level findings accepted within their scope; **no hardware-equivalence claim** | P6 (UADE), L5 | reference generation before any integration | UADE plan (s13) |
| C8 | CS-1–CS-8 on the opt-in measurement revision; revision 1 stays the default | — | 198/198 verdicts unchanged under revision 1 | M2.3 CS-1–CS-8 |
| C9 | **P2 selected** for E-T2; preregistration complete and frozen before execution is requested | P5 (E-T2 run) | do not execute | M2.4 preregistration package |
| C10 | Exit code 4 for incomplete or crashed evaluations, including regression and compatibility tests | — | every consumer audited | M2.5 exit code 4 |
| C11 | M2.6 R-1 recommended as a bounded reference-only library; statistical limitations explicit | P4 (M2.6 acceptance) | no provisional threshold becomes a gate | M2.6 acceptance entry |
| C12 | Conventions kept for future implementation; production contracts unchanged | P7 (inputs) | no contract change now | none now |
| C13 | M2.2 revision 2 recommended as a bounded engineering baseline | P4 (M2.2 acceptance) | final integrity verification (I-1–I-10) | M2.2 reverification and owner entry |
| C14 | Original sample-buffer ownership preferred for long fades; today's short anti-click behaviour acceptable for experimental TB3 with documented limitations | P2 (with C6) | product implementation needs authorisation after the design | PR-AUD-001 design (TASK.md s3) |
| C15 | Safety limiter preserved; interaction documented; investigate only if listening or native testing finds a material problem | L1 (note while listening) | none unless a problem is heard or measured | none now |
| C16 | Engine-specific acceptance profiles continue; complete mapping and heritage preservation evidence go to the reviewer for approval | P8 (profiles) | reviewer approval of the complete mapping | profile mapping and heritage preservation evidence |

## What did not change

- Nothing is accepted by the owner. Nothing is promoted, defaulted, integrated, merged or tagged.
- The heritage reference renders (152) stay immutable. No production DSP, heritage baseline or acceptance criterion
  changes.
- Round 13–16 restrictions and earlier owner decisions (`OWNER_DECISIONS.md`) stand.
