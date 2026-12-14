# Owner decisions after round 16 checkpoint 1: one simplified sheet (TASK.md s9)

For Jamie. This sheet replaces groups 1 and 2 of `DECISION_SHEET_R16.md` as the one current owner sheet. That file
stays as the round 16 checkpoint 1 record.
- **What is here:** only owner decisions.
- **What is not here:** the reviewer's own decisions (C1–C16 and deviation D-1). They are in
  `C1_C16_DECISIONS_R16.md` and the checkpoint 2 report.
- **Nothing here is decided by DSP-Lab.** "Recommendation" is the engineering view, not a decision.
- **Blocked?** says whether DSP-Lab work stops while a decision waits.

## Listening (one session covers L1–L5)

The files are the existing sets of rounds 12–15, with links in the round 15 report s7. No new files: none was
justified this round.

### L1. Anti-click release length (retrigger, note-off and STOP)
- **In plain English:** how long the tiny fade is that stops a click when a sound is cut off: 0.5, 2 or 3 ms.
  Measurements found no difference between 2 and 3 ms except the fade's length, so only your ears can choose. While
  listening, also note whether a loud mix sounds briefly quieter just after a mass retrigger (the safety limiter, C15).
- **Recommendation:** 2 ms. **Alternatives:** 3 ms, or 0.5 ms.
- **If you approve:** the chosen length becomes the candidate for Test Build 3's test options. It is still not a
  production default; that needs the reviewer and you again.
- **If you defer:** all three stay test-only.
- **Blocked?** No. The STOP study and the guard comparisons continue with all three.

### L2. Slice points
- **In plain English:**
  - Is a 2–3 ms "flam" at slice joints audible?
  - Do the refined slice points (B) sound better than today's (A)?
  - Is the early burst part of the hit?
- **New this round:** on DSP-Lab's own test breaks, the refinement often moves points that were already right back
  into the previous hit's tail or a cymbal wash. That happened in 249 of 1143 points, by up to 20 ms, which you may
  hear as a lag at 170 BPM. It fixes very few late points (6). The product found the same on its breaks.
- **Recommendation:** listen to A against B. Unless B is clearly better, keep today's slicing (A). The refinement
  stays test-only either way.
- **Alternatives:** B; or a more cautious B2 (moves at most 5 ms, only when a point sits inside a rise).
- **If you approve B:** it would apply only to new automatic slicing, never to saved or manual points or CHOPPAGE.
  This needs the reviewer first.
- **If you defer:** nothing changes for users.
- **Blocked?** No.

### L3. End-of-sample guard length
- **In plain English:** how long the fade is that stops a click when a one-shot sample ends abruptly: 1 or 2 ms.
- **Recommendation:** no engineering preference. The measurements do not separate them, and 2 ms is only the
  study's default setting.
- **If you approve:** the guard length used in Test Build 3's test option.
- **If you defer:** the guard stays a study.
- **Blocked?** No.

### L4. Browser audition release
- **In plain English:** the fade when you switch quickly between samples in the browser: 3 or 5 ms. Both are equally
  robust now (0 fades cut at 1 ms switching).
- **Recommendation:** DSP-Lab slightly prefers 5 ms (gentler on bass); the product prefers 3 ms. Your ears decide.
- **If you approve:** the value for the test build. Production protection stays off until later approval.
- **If you defer:** test-only.
- **Blocked?** No.

### L5. OctaMED authentic mode
- **In plain English:**
  - Do you want an "authentic OctaMED" playback option at all?
  - If so, which volume handling (A, B, or both selectable), and PAL or NTSC timing?
- **Recommendation:** pursue it as a separate selectable model, PAL first, keeping both volume variants until a
  reference decides (see P6).
- **Alternatives:** drop it; or one variant only.
- **If you approve:** the UADE reference work (P6) becomes worthwhile. Nothing changes in A500, A1200, A4000 or
  8CH GRIT.
- **If you defer or drop:** the UADE plan is shelved.
- **Blocked?** No (planning only).

## Product, commercial and authorisation decisions (no listening)

### P1. What goes into Twisted Tracker Test Build 3
- **In plain English:**
  - Ship the round 15 "release" package in the next test build, test-only. It is already in the product branch.
  - That covers 32 release slots, the STOP fade option and song-load tail clearing.
  - The reviewer now conditionally accepts it (C1).
- **Recommendation:** yes, test-only, with Diagnostics showing the counters. Before Diagnostics exposes the study
  switches, the product should apply DSP-Lab's requests P-1 to P-5 (`TWISTED_TRACKER_TB3_READINESS_R16.md` s3).
- **Alternatives:** leave it out of Test Build 3.
- **If you approve:** the native measurements (CPU at 44.1–192 kHz, missed deadlines, 32 slots) finally happen on your
  machines, as part of the build you were going to test anyway.
- **If you defer:** native 32-slot and 192 kHz figures stay unknown.
- **Blocked?** The native evidence is. DSP-Lab's other work is not.

### P2. Fades and instrument replacement: file format and behaviour
- **In plain English, three linked choices:**
  - **File format (PF-007):** songs with the new fade commands save as a new format version, v40, with a one-time v39
    backup.
  - **SAVE MOD:** write imported legacy E3/EF commands back, or leave them out and say how many. Fades are left
    out either way.
  - **New (C14):** when you replace an instrument's sample while notes are still sounding, those notes would keep
    playing the OLD sample until they end. Today they switch to the new sample mid-note. Also: how much memory may be
    held for such old samples (proposed cap 512 MB).
- **Recommendation:**
  - **File format:** as the reconciled spec has it (`PF_007_RECONCILED_SPEC_R15.md`, conditionally accepted by the
    reviewer, C6). A song becomes v40 only if it holds a fade, with the one-time v39 backup.
  - **SAVE MOD:** writes imported legacy E3/EF back and counts them, and leaves fades out with their own count.
  - **Replacement behaviour:** old-sample ownership as designed in `PR_AUD_001_SAMPLE_OWNERSHIP_R16.md`, cap 512 MB.
- **Alternatives:** no new version; write back; keep today's mid-note switch.
- **If you approve:** the product can be asked to implement the ownership design in stages, after the reviewer, with
  heritage renders unchanged at every stage.
- **If you defer:** fades stay specified but unshipped, and the mid-note switch stays.
- **Blocked?** PF-007 integration and PR-AUD-001 product work are. DSP-Lab work is not.

### P3. Material
- **In plain English:** let DSP-Lab use some of your own samples and Ableton Simpler renders as comparison material,
  locally only and never committed.
- **Recommendation:** yes, when convenient.
- **If you defer:** synthetic and CC0 material only (as now).
- **Blocked?** No.

### P4. Accept two finished M2 milestones
- **In plain English:**
  - **M2.2 revision 2** (the impulse and echo measurement baseline) is finished, re-checked today (all 11 integrity
    checks hold) and recommended by the reviewer (C13). It keeps its 2.5 kHz limit and one known failure.
  - **M2.6 R-1** (the statistics reference library) is re-checked today (A1–A5 pass, 283 tests) and recommended
    (C11). It is reference-only, with no production use.
  - Also: who declares the noise colour per device class (CQ-30). The recommendation is to leave it undeclared for
    now.
- **Recommendation:** accept both, using the statements in `docs/governance/baselines/M2_2_ACCEPTANCE_RECORD.md` §6 and
  `docs/M2_6_ACCEPTANCE_PACKAGE.md` §9. A sentence in chat is enough.
- **If you approve:** they are recorded as accepted, and the tag `m2.2-baseline` is created if you want it.
- **If you defer:** they stay "prepared, not accepted"; nothing else waits on them yet.
- **Blocked?** Only M2.9 and M2.10 later.

### P5. Computing authorisations (all optional; none runs without you)
- **In plain English, three separate permissions:**
  - **(a) Run E-T2.** The statistics experiment the reviewer chose design P2 for (C9). It is fully preregistered and
    frozen today. It takes about 32–50 CPU minutes on one core.
  - **(b) Run the scaling package on your Windows i9.** It checks 1, 2, 4 and 8 workers give identical results and
    measures speed and memory. It takes a few minutes per worker count, under the Music Production guard.
  - **(c) The 11.6-hour M2.5 binding run.**
- **Recommendation:**
  - (a) yes, on this cloud workspace. First the reviewer decides D-1 (the registered streams were briefly used by a
    test mutant; output deleted unread).
  - (b) yes, when the PC is idle.
  - (c) not yet. Do it after (b) and the reviewer's M2.5 review.
- **Alternatives:** any subset; a CI runner instead of your PC for (b) or (c) (costs Actions minutes).
- **If you approve (a):** you give it an ID in `OWNER_DECISIONS.md` ("OWNER-0NN: E-T2 run authorised"). The script
  refuses without it.
- **If you defer:** E-T2 and AC-RS-7 stay unevaluated. Scaling above 2 workers stays unmeasured.
- **Blocked?** M2.4 and M2.5 closure are.

### P6. OctaMED reference (UADE)
- **In plain English:** let DSP-Lab build the UADE Amiga music emulator from source in its cloud workspace (never on
  your machines), to make reference renders. Or you supply UADE renders made elsewhere. Or neither.
- **Recommendation:** allow, if L5 says pursue. If this workspace cannot reach UADE's source host, attach the two
  source archives. The plan is `docs/OCTAMED_UADE_BUILD_PLAN_R16.md`.
- **If you defer:** OctaMED stays source-level only, with no hardware-equivalence claim.
- **Blocked?** The OctaMED authentic models are. Nothing else is.

### P7. M2.7–M2.10 inputs
- **In plain English, four details for later milestones:**
  - target accuracies;
  - one attack-time convention per profile;
  - whether "perceptual width" is in scope (default: no);
  - whether to buy the ISO 3382-1 / IEC 61260-1 standards for conformance claims.
- **Recommendation:** answer when those milestones start. Defaults stand meanwhile.
- **Blocked?** No new milestones now.

### P8. Engine acceptance profiles
- **In plain English:** approve how each Twisted Tracker engine is judged:
  - Amiga and 8CH GRIT as "heritage 8-bit" (P2);
  - Akai as "heritage sampler" (P3);
  - CLEAN as "creative / clean" (P4);
  - none as "reference / hi-fi" unless declared.

  The product's 152 heritage renders are the fixed references. Characterise, never "correct", authentic character.
- **Recommendation:** approve, after the reviewer has approved the complete mapping (C16 asks for it).
- **If you defer:** the profiles stay proposed. Heritage protection applies anyway, under the policy.
- **Blocked?** No.

---

## After checkpoint 3 (11 December 2026): what is still yours (ROUND_16.md s21; CP3 direction)

P1–P8 above were answered by OWNER-031 (10 December). Test Build 2 has shipped; future experimental work goes into the
next authorised build. Nothing below is urgent, and none of it blocks the rest of DSP-Lab.

### A. Listening (unchanged; one session)

L1 release length (retrigger, note-off, STOP), L2 slice points (flams and refined positions), L3 end-of-sample guard,
L4 browser audition release, L5 OctaMED character and volume behaviour. All existing listening files and links stay
as they are; new files only for new comparisons.

### B. Your approvals

| # | Decision | When | Engineering recommendation |
|---|---|---|---|
| D1 | **E-T2 run:** name the exact freeze hash in a new owner decision | only after ChatGPT finishes verifying the freeze (DSP-Lab's evidence is ready; one gap, F-R16-8, is ChatGPT's call first) | — (yours, after the reviewer) |
| D2 | **Instrument-replacement memory cap:** confirm "512 MB, or one-eighth of the computer's memory if that is less" | before the product builds anything that depends on it | confirm (reviewer's recommendation) |
| D3 | **What happens when that cap is full:** old notes fade out quickly over the click-free release (you'd see a message), or the edit waits until they finish | with D2 | fade out with a message |
| D4 | **UADE (OctaMED reference): three files to download, not two** (`OCTAMED_UADE_DEPENDENCY_MANIFEST_R16.md` s3 has the links), or allow `zakalwe.fi` and `gitlab.com` for this workspace in claude.ai's capability settings | when convenient | either works; attaching is quickest |
| D5 | **i9 scaling run** (P5b): permission when the PC is idle | when convenient | unchanged |
| D6 | **One full three-platform CI run** to close round 16 (new tests this round; about 35 minutes per platform; estimate at checkpoint 3's rates about $0.5 gross) | at closure | approve one consolidated run |
| D7 | `m2.2-baseline` tag | optional | unchanged |
| D8 | **New GRIT reference set** (SUP-GRIT-R1, 226 renders, made by the product) | after ChatGPT reviews the specification | — |

### C. Not yours (ChatGPT decides; listed so nobody asks you)

F-R16-8 (re-freeze E-T2 or check by hand), F-R16-10 and rule O-4a, the TB3 support findings, the M2.7–M2.10 contracts,
the SUP-GRIT-R1 size, whether the i9 package's CPU limit (low priority + worker cap) is enough, the CI diagnostic
option.

## After checkpoint 4 (11 December 2026): the one current list (round 17 direction s16)

This replaces the two lists above for anything still open. Nothing here is urgent, and none of it stops the rest of
DSP-Lab. Decisions you have already made (OWNER-001 to OWNER-031) are not asked again.

### A. Listening (unchanged; one session)

L1 release length (retrigger, note-off, STOP) · L2 slice points (flams and refined positions) · L3 end-of-sample
guard · L4 browser audition release · L5 OctaMED character and volume behaviour.

### B. Your approvals

| # | Decision | When | Engineering recommendation |
|---|---|---|---|
| D1 | **E-T2 run:** a new owner decision naming the exact freeze hash `b71d6f34b4dd92ee1455790f0e53bbe5385cdb71b4bced2d484e412f2777632d` (the corrected freeze; the old `c530bc23…` is superseded and must not be named) | only after ChatGPT has verified that hash | — (yours, after the reviewer) |
| D2 | **Instrument-replacement memory ceiling:** "512 MB, or one-eighth of the computer's memory if that is less" — a maximum, never memory set aside | before the product builds anything that depends on it | confirm |
| D3 | **What happens when that ceiling is full:** the edit is **refused** with a clear message, or **waits** (deferred, with a message) until old sounds have finished and memory is free. Notes are never cut short and sample data still in use is never freed | with D2 | **changed after the review:** refuse or defer (the earlier "fade the old notes out" option is no longer recommended) |
| D4 | **UADE (OctaMED reference):** attach the three archives (UADE 3.05, bencode-tools v1.0.1, libzakalwe v1.0.0; links and file names in `OCTAMED_UADE_DEPENDENCY_MANIFEST_R16.md`), or allow `zakalwe.fi` and `gitlab.com` for this workspace | when convenient | either works; attaching is quickest |
| D5 | **i9 scaling run:** permission when the PC is idle | after ChatGPT reviews the new CPU-limit design (round 17) | wait for that design |
| D6 | **One full three-platform CI run** on the final round 16 source (about $0.5 gross) | now that round 16 is closing | approve one consolidated run |
| D7 | `m2.2-baseline` tag | optional | unchanged |
| D8 | **New GRIT reference set** (SUP-GRIT-R1, 226 renders, made by the Twisted Tracker session; the 152 existing renders untouched) | ChatGPT has approved the test design, so this is now yours | approve when convenient |

### C. Not yours (ChatGPT decides; listed so nobody asks you)

Verification of the corrected E-T2 freeze; the PR-AUD-001 implementation checks at each product stage; the CPU-limit
design; the diagnostic workflow change; the M2.3 acceptance package; the M2.7–M2.10 roadmap and prototypes; the
shared product validation contract.

## After the V1.0 release candidate (14 December 2026): the one current list (V1.0 direction s17)

This replaces the list above. Decisions already made (OWNER-001 to OWNER-031) are not asked again, and nothing here is
inferred from the V1.0 direction: it grants no expenditure, experiment, local-computing or release permission.

### A. Listening (unchanged; one session) — does not block V1.0

L1 release length (retrigger, note-off, STOP) · L2 slice points (flams and refined positions) · L3 end-of-sample
guard · L4 browser audition release · L5 OctaMED character and volume behaviour. These affect Twisted Tracker only.

### B. Your approvals

| # | Decision | Blocks V1.0? | Engineering recommendation |
|---|---|---|---|
| **V1** | **The V1.0 release boundary** (`RELEASE_V1_ROADMAP.md` s1: M1, M2.1, M2.2 bounded, M2.3 opt-in, M2.4 production increments without E-T2/AC-RS-7, M2.5 without the 11.6-hour evaluation, M2.6 R-1, the product validation interface, installation and documentation; the rest to V1.1) | **yes** (it defines V1.0) | approve as proposed |
| **D6** | **One consolidated three-platform validation run** at the release-candidate commit: full regression, 198 lab cases, clean-install and command smoke, interface checks, configuration and dependency verification, cross-platform comparison. About $0.6–1.0 gross (estimate, not billing) | **yes** (final validation) | approve one run, after the reviewer has checked the RC |
| D1 | E-T2 run on the freeze `b71d6f34b4dd92ee1455790f0e53bbe5385cdb71b4bced2d484e412f2777632d`, after the reviewer's verification | only if the reviewer picks option A for the version string (F-V1-1); otherwise no | yours, after the reviewer |
| D2 | Instrument-replacement memory ceiling: 512 MB, or ⅛ of the computer's memory if less | no (Twisted Tracker) | confirm |
| D3 | When that ceiling is full: refuse or defer, with a message; notes never cut short | no (Twisted Tracker) | refuse or defer |
| D4 | UADE archives (or allow two hosts) | no (OctaMED research, V1.1) | attach when convenient |
| D5 | i9 run (idle PC) | no (V1.1; the Windows safeguards are validated on GitHub runners first) | after the reviewer accepts the CPU-ceiling implementation and D6 shows it on Windows |
| D7 | `m2.2-baseline` tag | no | optional |
| D8 | SUP-GRIT-R1 new GRIT reference set (226 renders; the 152 untouched) | no (Twisted Tracker) | approve when convenient |
| **V2** | **Final release approval and tag** of V1.0 (version, commit, bundle SHA-256) | yes, last step | only after every checklist row passes |

### C. Not yours (the reviewer decides; listed so nobody asks you)

M2.3 acceptance entry; M2.4 and M2.5 production acceptance within scope; the resource-protection implementation and
G-1; the version-string option F-V1-1 (A/B/C); the E-T2 freeze verification; the product validation interface `/1`;
the diagnostic workflow diff (with F-V1-3); the binding-only release-smoke step in m1-core; the M2.7–M2.10 roadmap;
the PR-AUD-001 stage checks.

## After release candidate 2 (14 December 2026): the release-critical approvals (V1.0 RC1 final direction s15)

Nothing below is inferred from the engineering direction. Three approvals decide V1.0; nothing else blocks it.

| # | Your decision | Exactly what it allows |
|---|---|---|
| **V1** | Approve the fixed V1.0 boundary (`RELEASE_V1_RC2.md` s1) | the release scope; deferred items (E-T2, AC-RS-7, the 11.6-hour evaluation, M2.7–M2.10, OctaMED research, POSIX CPU ceilings, the M2.3 default switch, product experiments) stay outside and are never described as done |
| **D6** | Approve one consolidated three-platform run of `m1-core` at the RC2 code (`RELEASE_V1_RC2.md` s5) | one manual binding run on GitHub-hosted runners (Linux x64, macOS ARM64, Windows x64), estimated gross ≈ $0.60–$1.00 (CI_BUDGET rates, not billing); nothing on your machines |
| **V2** | After every checklist row passes: approve the final release, its version `1.0.0`, its commit and bundle SHA-256, and the tag | the release; until then nothing is published, tagged or promoted |

No longer needed for V1.0: **D1** (the reviewer chose F-V1-1 option B; E-T2 stays isolated and unrun). D2–D5, D7,
D8 and L1–L5 still do not block V1.0.

**Owner answer (14 December 2026, OWNER-032):** **V1 approved.** **D6 approved** — one run, at the final `1.0.0`
source commit (not the RC2 code), once the pre-validation engineering conditions are met. **V2 withheld** until the
complete binding evidence and independent engineering acceptance are presented. Still to ask: V2 only.

## After D6 (14 December 2026): one more binding run (D6b)

D6 (run 49271596935, `495c7c9`) failed on Linux and Windows (`RELEASE_V1_0.md` s6); macOS passed. The four findings
are corrected (one, F-V1-14, waits for the reviewer's confirmation). The corrections change the source, so the 1.0.0
distribution has to be validated again at the corrected commit. OWNER-032 authorised one run.

| # | Your decision | Exactly what it allows |
|---|---|---|
| **D6b** | Authorise one more consolidated binding run on GitHub-hosted runners (Linux x64, macOS ARM64, Windows x64) at the corrected final source commit, after the reviewer confirms F-V1-14 | one manual run, same checks as D6; estimated gross **≈ $2.00** (D6 itself: ≈ $1.97, above the $0.60–$1.00 estimate it was approved with, because macOS minutes were understated); within your monthly limit; nothing on your machines |

Still withheld: V2 (after D6b and the reviewer's final acceptance). Technical choices (F-V1-11..14, LIM-129, W-3) are
the reviewer's, not yours.

## After D6b (14 December 2026): one more binding run (D6c)

D6b (run 49306526011, `6427cb1`) passed on Linux and macOS, and on Windows passed everything except one test: REL-07,
added for the reviewer's payload check, assumed Linux line endings inside a Windows-built archive (F-V1-15, a test
defect; the Windows package itself checked out). Every Windows Job Object containment test passed. The fix changes one
test file, so the exact final source has not yet had a clean three-platform run, as OWNER-033 requires.

| # | Your decision | Exactly what it allows |
|---|---|---|
| **D6c** | Authorise one more consolidated binding run at the F-V1-15 commit | one manual run on GitHub-hosted runners (Linux x64, macOS ARM64, Windows x64), same checks as D6b; estimated gross ≈ $2.00 (D6 ≈ $1.97, D6b ≈ $1.98; December ≈ $46.49 so far, estimates, not billing); nothing on your machines |

Still withheld: V2 (after D6c and the reviewer's final acceptance).

## After D6c (14 December 2026): Actions budget

D6c (run 49339345877, final commit `a698181`) passed on all three platforms (every test, 198/198, 23/23, all Windows
Job Object tests). The two short follow-on jobs, the cross-platform comparison and the evidence commit, were not
started by GitHub: "an Actions budget is preventing further use". The platform evidence is kept as run artifacts until
2027-03-14, but this session cannot download from the artifact host.

| # | Your decision | Exactly what it allows |
|---|---|---|
| **B1** (recommended) | Raise the GitHub Actions budget enough for about 2 Linux minutes, then let DSP-Lab re-run only the two jobs that never started | `gh run rerun 49339345877 --failed`: the comparison and the evidence commit, exactly as designed; ≈ $0.02 estimated gross; no platform tests repeated |
| **B2** | Instead, allow the artifact host (`productionresultssa*.blob.core.windows.net`) in this session's network settings | the same comparison script run in the cloud workspace on the downloaded evidence, and the evidence committed by DSP-Lab rather than by the workflow; no Actions cost; not the CI job |

Then: the reviewer's final acceptance, then V2. December so far ≈ $48.27 estimated gross (not billing).
