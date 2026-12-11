# Product integration record: the standard every DSP-Lab-validated algorithm carries into a product (ROUND_16.md s20)

| Item | Value |
|---|---|
| Authority | ROUND_16.md s20; standing rules (DSP-Lab independent; product repositories read only; no unapproved shared-core dependency; experimental separate from production) |
| Applies to | any algorithm, candidate diff, measurement or test DSP-Lab hands to a Twisted Genetics product (Paula's Revenge / Twisted Tracker today; later products) |
| Status | Engineering standard for review. It approves nothing and introduces no shared dependency |

## 1. Principles

1. **DSP-Lab stays an independent validation environment.** It never writes to a product repository; products take
   DSP-Lab's material through handovers, by their own commits.
2. **Shared, testable components where they fit; never duplicated product logic.** A DSP-Lab reference (closed forms,
   `reference/`, analytic fixtures) is reused across products as a reference. Production code is not shared from
   DSP-Lab, and no product takes a dependency on a shared core until the owner approves that core (the Shared Development
   Architecture programme decides it; DSP-Lab only supplies validation procedures).
3. **Experimental and production stay apart.** A candidate is a diff or study switch, off by default, until the
   reviewer's review and the owner's approval; its record says which it is at every step.
4. **Heritage first.** A change that can reach a heritage engine names the heritage renders that guard it and shows
   them bit-identical, or carries its own approved reference revision.

## 2. The record (one per integration; a section of the handover that carries it)

| Field | Content | Example (round 16) |
|---|---|---|
| Algorithm and version | name, version or diff id, and the study switch that enables it | PR-AUD-001 quiescence snapshot, rules O-1…O-7 + O-4a (`PR_AUD_001_STAGED_HANDOVER_R16.md`) |
| Source provenance | DSP-Lab commit, files, SHA-256 of each diff; third-party sources with licence and pinned hash | `c14_droptailsof_candidate.diff` at its DSP-Lab commit |
| Approved requirements | the requirement IDs and who approved them (reviewer direction, owner decision), kept apart | R-PA-1…17; R3-PA (reviewer); OWNER-031 P2 (owner, with its condition) |
| Validation results | DSP-Lab evidence (records, tests, CI runs) and the product's own, labelled by build | TB3 support s2 (offline, `411fc73` source) |
| Known limitations | LIM-IDs and findings, labelled verified / inferred / unknown | F-R16-10; the 2 ms STOP residue observation |
| Regression coverage | the tests that must pass in the product, and the DSP-Lab tests that guard the reference | R-PA-* tests; heritage 152; PB008-SFX-01…03 |
| Product compatibility restrictions | formats, saved data, defaults and modes the integration must not change; which skins or platforms it is limited to | v39 files unchanged; saved slice points never moved; no default change |
| State | one of: specification · candidate (study switch off) · test-only in a named build · reviewer-supported · owner-approved · production | — |

## 3. Reusable validation procedures for future products

Each procedure is written product-neutral, with a product-specific annex:

| Procedure | Generic part (DSP-Lab) | Product annex |
|---|---|---|
| Offline engine study | driver against a read-only checkout, events at exact samples, varying blocks, stats files | Twisted Tracker: `scenario_render` and its environment switches |
| Heritage protection | bit-identical reference sets, separately versioned supplements, never regenerated originals | the 152 and SUP-GRIT-R1 |
| Real-time safety | allocation, lock and free counts inside render, plus lock-hold measurement and sanitizers with planted controls (counts never stand in for holds) | Test Build lock profiles |
| Native performance | the measurement specification (TB3 support s5) | per build and platform |
| Format compatibility | path table per loader and writer, crafted-file cases | PF-007 code 42 (TB3 support s3) |
| Reclamation and ownership | snapshot or hazard design, model checker, ASan / TSan stress, cap scenarios | PR-AUD-001, browser BR-1…8 |
