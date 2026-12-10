# Decisions after round 16 checkpoint 2 (reviewer directions and owner decisions P1–P8)

Source: "DSP-Lab — Round 16 Checkpoint 2: Engineering and Owner Direction", 2026-12-10, independent engineering
authority ChatGPT, pasted by the owner. Archived verbatim as
`reviews/2026-12-10_22_ROUND_16_CP2_ENGINEERING_AND_OWNER_DIRECTION.txt`
(SHA-256 `d10de40bed6b763d547656482f41d089a15924f094c82759b090884d2bd764b0`). It reviewed commit
`99e5ebdb06283803fba189e590ce8b69c4e00712` (report `ROUND_16_CHECKPOINT_2.md`) and grants **conditional approval to
continue development**.

Three kinds of decision are kept apart below:
- **Owner decisions** (P1–P8): recorded as OWNER-031 in `OWNER_DECISIONS.md`. The document states them as the owner's
  and the owner supplied it. Each carries its own conditions.
- **Reviewer directions** (R-#): independent engineering decisions. They are not verified acceptance and not owner
  approval.
- **Still open:** L1–L5 (listening, owner). No listening preference is inferred and no production default is introduced.

Nothing here releases, promotes, merges, tags or integrates anything. No production release is approved.

## Owner decisions (OWNER-031)

| Ref | Decision | Condition still to meet | Who verifies |
|---|---|---|---|
| P1 | Test Build 3 experimental contents approved | the outstanding pre-build engineering checks (direction s8) | reviewer |
| P2 | v40 format with one-time v39 backup; SAVE MOD keeps imported legacy E3/EF and reports excluded fade commands; staged original-sample ownership development | engineering validation of the proposed 512 MB retirement cap (s7) | reviewer |
| P3 | Owner samples and Simpler renders may be supplied when convenient | local use only; no upload or publication of private material | — |
| P4 | M2.2 revision 2 accepted within its documented measurement restrictions; M2.6 R-1 accepted as a bounded reference-only library; noise-colour declarations and their production gates withheld | none for the acceptance itself; restrictions s3 | — |
| P5a | E-T2 execution approved | **only after** D-1 remediation and the revised preregistration are independently verified | reviewer |
| P5b | Preparation of the Windows i9 scaling tests approved | **execution** needs a separate explicit local-computing authorisation, machine idle | owner |
| P5c | 11.6 h binding evaluation deferred | — | — |
| P6 | Isolated UADE cloud-workspace build and reference research approved | dependency provenance and licensing checks | DSP-Lab, then reviewer |
| P7 | Future measurement requirements and licensed-standard purchases deferred | — | — |
| P8 | Heritage engine classification policy approved | final mapping verification (s10) | reviewer |

## Reviewer directions

| # | Direction | Status for DSP-Lab |
|---|---|---|
| R-D1 | Retire the exposed E-T2 registered streams; independent replacement roots by a documented non-selective procedure; freeze a revised preregistration; statistical design unchanged; mutation tests cannot draw registered or reserved streams; deterministic regression; superseded and replacement hashes; revised freeze to the reviewer **before** execution | to implement (s2) |
| R-S7 | Ambiguous multi-condition claims never enter unconditional aggregates; individual records kept; exclusion explicit | implementer choice approved as a principle |
| R-S8 | An empty aggregate is reported as "no qualifying measurements", never a pass or a zero failure rate | approved as a principle |
| R-S9 | M2.1 vocabulary and compatibility preserved; revised claim terms only within their declared contract and version | approved as a principle |
| R-M23 | Revision 1 stays the default; all 198 laboratory verdicts unchanged | standing |
| R-EC | INCOMPLETE → exit code 4, ABORTED → exit code 3; other meanings unchanged; incomplete runs never produce acceptance records; interrupted evaluations never read as success; every consumer recognises the contract; completed records stay readable | approved; verification to report |
| R-M22 | Record the owner's bounded acceptance; keep the 2.5 kHz restriction, strict XFAIL F-M2.2-C1, evidence integrity and rejection of UNGATED results; **prepare** the immutable baseline record and a proposed tag; no unrelated changes merged into the baseline | to implement (s3) |
| R-M26 | Record R-1 acceptance; keep every limitation, unsupported population and failed experiment; ν ≥ 50 and coverage tolerances never production gates; no device-class noise colours without evidence; review CQ-25..34 and submit unresolved statistical questions one by one | to implement (s3) |
| R-I9 | Prepare the i9 scaling package for 1, 2, 4, 8 workers with Windows environment checks, cancellation, memory limits, process cleanup, Music Production Mode safeguards and exact manual instructions. No installs, runners or computing on the owner's machines | to implement (s5) |
| R-SL | `refineSliceOnsets` **rejected for production promotion**; production slicing, saved and manual points and CHOPPAGE unchanged; the experiment kept as history; B2 only as a bounded test-only alternative; no refinement control in the normal UI; no repeated slicing research without a new hypothesis | standing restriction |
| R-PA | PR-AUD-001: end-of-block quiescence with deferred retirement preferred, subject to proving its concurrency guarantees; compare against per-slot hazard pointers before selection; requirement list s7; evaluate the 512 MB cap; staged implementation and regression requirements via the approved product handover; product repository read only | to implement (s7) |
| R-TB3 | Complete the outstanding TB3 requirements (s8 list); Test Build 2 not rebuilt; intentional reverb and delay tails never truncated; no experimental DSP into production defaults; no universal real-time claim before native 192 kHz and small-buffer measurements | product-side work; DSP-Lab supports |
| R-OM | Isolated UADE build with pinned revisions, licences recorded, actual OctaMED playback path verified, Standard and HQ distinguished, reproducible renders, comparison with source-derived models, halving rounding and split-track slides, PAL and NTSC kept, both volume models kept; no integration or hardware-equivalence claim before validation; a future model separately selectable, Amiga and 8CH GRIT untouched | to implement (s9) |
| R-C16 | Mapping approved in principle: A500, A1200, A4000, 8CH GRIT → P2; Akai S950, S1000 → P3; CLEAN → P4; future OctaMED → separate P2 baseline. Verify against the actual engine settings; 152 renders immutable; vintage behaviour never corrected | verification to report (s10) |
| R-TOL | M24-ET2-06 conditionally supported; verify from the diff: 10⁻⁸ relative for floats, exact counts and verdicts, no threshold changed, failed CI evidence kept; no general tolerance relaxation | verification to report (s11) |
| R-RULES | The three standing rules added to `CLAUDE.md` at checkpoint 2 (stream protection, LIM-21 cross-platform tolerance, read the product checkpoint first) are retained; they supplement the existing governance | recorded; `CLAUDE.md` unchanged |
| R-CI | Cost-control policy continues (batching, targeted regression, mandatory cross-platform validation, no duplicate workflows, hash-matched reuse, gross estimate separate from billed); owner's monthly limit respected; Music Production Mode; no unauthorised local computing | standing |

Priorities (s14): M2.2/M2.6 closure; E-T2 remediation; TB3 support; PR-AUD-001; OctaMED reference generation; M2.5
scaling readiness; M2.7–M2.10 research and integration specifications. Next deliverable: round 16 checkpoint 3 (s15).
