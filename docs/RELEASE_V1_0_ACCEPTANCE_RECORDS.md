# DSP-Lab V1.0 (1.0.0): bounded engineering acceptance records

Final source commit **`a6981814a659b0aa2751b4a7638bb1abea0be2a3`** (version 1.0.0). Binding evidence: D6c, run
49339345877 (`RELEASE_V1_0.md` s6C), with its comparison and payload correspondence run by DSP-Lab on the recovered,
digest-verified artifacts (s6D; `ci-evidence/run-49339345877-a6981814a659b0aa2751b4a7638bb1abea0be2a3/`).
**Final engineering acceptance (bounded) recorded 14 Dec 2026:** the reviewer's final direction (ENGINEERING_APPROVALS row 28)
supports bounded acceptance of A1–A8 on the submitted evidence and accepts the outside-CI comparison and evidence-recovery
method with its provenance; DSP-Lab's final bounded acceptance checks against the committed evidence and implementation
pass 17/17 (`results/v1.0/final_acceptance/final_acceptance_checks.json`, FA-01..FA-17). Neither the reviewer nor
DSP-Lab verified source code independently or executed tests for this acceptance: it rests on the D6c binding run's
committed records, the comparison and payload checks of s6D and the final bundle. Owner V2: OWNER-035. Earlier entries: `RELEASE_V1_RC2_ACCEPTANCE_ENTRIES.md` (A1–A8 at RC2).

Each record keeps four things apart: the **evidence** submitted by DSP-Lab, the reviewer's **engineering
recommendation** (approvals register rows 24–26: conditional support, not acceptance), **verified acceptance** (the
reviewer's final bounded acceptance, row 28, with the DSP-Lab check that confirms its evidence) and **owner authorisation / release approval**
(OWNER-032..034; V2 withheld). Scope is bounded as stated; nothing outside it is claimed.

| Record | Bounded scope | Evidence at the final commit | Reviewer recommendation | Verified acceptance |
|---|---|---|---|---|
| A1 M2.3 | the opt-in claim-scope path only; revision 1 stays the default (index default 4.0.0); M23-L1..L6 and MG-1..MG-9 kept; M23-UC-1..4 reported, never claimed; no default switch | M23-V1-01..06 pass on all three platforms; 198/198 on all three; Linux verdicts and all 1160 measurements identical to RC2 (`d6c_preflight_dcbd114/`) | supports bounded acceptance (row 24 A1) | **accepted (bounded)**, row 28; FA-05, FA-06 PASS |
| A2 M2.4 | production increments 1–2 within their deterministic scope; E-T2 not run (isolated, `experiment/e-t2-b71d6f34`); AC-RS-7 UNEVALUATED; unsupported populations and unvalidated thresholds excluded; F-V1-5 (E-T2 resume) deferred to V1.1 | increment 1 and 2 tests pass on all three platforms; ET2-ISO-01..03 and M24-ET2D1-01..09 pass on all three (F-V1-10, F-V1-12) | supports (row 24 A2; row 25 F-V1-12) | **accepted (bounded)**, row 28; FA-07 PASS |
| A3 M2.5 | Windows job-object resource protection (CPU hard cap BENCH-LP/SAFE-n, memory, worker limit, containment including the venv redirector's nested job, kill on close, race-free trampoline, cancellation, cleanup); POSIX: priority and the guard, no CPU ceiling (refused, CRL-T8); RP-L2 Fast Startup, RP-L3 nested jobs, O-1 POSIX SIGKILL kept; no universal process-cleanup claim; the 11.6-hour evaluation excluded; no local computing | **Windows:** CRL-T1, T2, T3, T3b, T4, T5, T6, T9 pass (no containment test skipped); SCL-01..06, SCL-08, LAB-MPM-015/015b pass. **Linux and macOS:** LAB-MPM, SCL-01..08, CRL-S1..S5, T7, T8 pass. F-V1-7, F-V1-8, F-V1-11, F-V1-14 fixed | supports in principle; Windows acceptance needs CRL-T1..T6 and T9 on Windows (row 24 A3), now shown; F-V1-11/14 closure supported (row 26) | **accepted (bounded)**, row 28; FA-08, FA-09 PASS |
| A4 interface | `tg.product-validation/1` within its documented scope; `dsp-lab-product` separate from `dsp-lab`; F-V1-6 and INT-PVI-08 kept: missing, failed, unsupported or unverifiable evidence never gives an accepted PASS; product-declared counts never described as verified (LIM-126); no product repository changed | INT-PVI-01..08 pass on all three; reference integration PASS and negative control FAIL in the smoke on all three | supports within scope (row 24 A4) | **accepted (bounded)**, row 28; FA-10, FA-13 PASS |
| A5 version and isolation | one version, 1.0.0, everywhere (REL-05, REL-06); the development checkout differs from the E-T2 freeze only in the version line (ET2-ISO-03); M24-ET2D1-06 scoped to the dedicated checkout | REL-05/06, ET2-ISO-01..03 pass on all three; manifests of every leg name 1.0.0 and `a698181` | supports (row 24 A5) | **accepted (bounded)**, row 28; FA-07, FA-11, FA-13 PASS |
| A6 cross-platform | Linux x64, macOS ARM64, Windows x64 | D6c: all three legs pass every check; comparison of the D6c evidence (s6D, run by DSP-Lab outside CI because the CI job never started): compatible, agreement within platform tolerance, exit 0; 1901 checks, 1320 bitwise identical, 581 within tolerance, largest spread 0.0111 of tolerance (limit 0.1), 0 verdict mismatches, case verdicts equal (every count as at D6b); per-leg M2.1 baseline regression identical | awaited D6 (row 24 A6) | **accepted (bounded)**, row 28; FA-03, FA-14 PASS |
| A7 installation and distribution | isolated install from the SHA-256-checked bundle; reproducible build; LIM-129: bytes differ across build machines, content corresponds (P1 CRLF text, P2 RECORD only) | 23/23 clean install and commands on all three (each leg's bundle of `a698181`); this workspace's bundle reproducible and tied to the commit by content; D6b payload correspondence PASS for every pair; D6c payload correspondence PASS for all six pairs (s6D): Linux = macOS = this workspace (3643/99/6 identical; payload manifest `c6015b71…` byte-identical), Windows P1 and one P2 only; final bundle `SHA256SUMS.txt` `c3d2d073…` (REL-01 rebuild identical) | supports the architecture; final acceptance needs clean install and 23 smoke tests on every platform (row 24 A7), now shown; LIM-129 supported (rows 25–26) | **accepted (bounded)**, row 28; FA-13, FA-15, FA-16 PASS |
| A8 release workflow | binding-only release smoke (W-1, W-2); independent checks after an unrelated failure (W-3); one manual run per authorisation | WF-01 passes on all three; W-3 behaviour shown at D6b (Windows equivalence ran after the failed checks step, job still failed); D6c dispatched once, head SHA checked | supports W-1, W-2 (row 24), W-3 (rows 25–26) | **accepted (bounded)**, row 28; FA-12, FA-17 PASS |

## Findings in V1.0

| ID | Finding | Label | State at `a698181`; closure |
|---|---|---|---|
| F-V1-1 | E-T2 freeze vs version identity | verified | option B (dedicated checkout); **closed (row 28)** |
| F-V1-2..4, 6..8 | RC1/RC2 findings | verified | fixed with reproducing tests (RC1, RC2); **closed (row 28)** |
| F-V1-5 | interrupted E-T2 run cannot resume as documented | verified (predicate) | deferred to V1.1 by the reviewer; outside V1.0; **remains deferred to V1.1 (row 28)** |
| F-V1-9 | manifest status called a final bundle a release candidate | verified | fixed, REL-06; **closed (row 28)** |
| F-V1-10 | ET2-ISO-02 control vacuous on CRLF | verified, reproduced | fixed; LF and CRLF; **closed (row 28)** |
| F-V1-11 | Linux memory preflight used free pages | verified, reproduced | fixed, SCL-08; passes on all three; **closed (row 28)** |
| F-V1-12 | E-T2 closure audit wrote Windows paths | verified | fixed, M24-ET2D1-09; passes on Windows; **closed (row 28)** |
| F-V1-13 | REL-05 assumed LF metadata | verified | fixed; passes on Windows; **closed (row 28)** |
| F-V1-14 | CRL-T3 confounded by the venv redirector's nested job | cause inferred, resolved by evidence | CRL-T3 (our job alone: refused) and CRL-T3b (redirector path: every descendant in our specific job, none survives) pass on Windows; **closed (row 28)** |
| F-V1-15 | REL-07 assumed LF inside a Windows-built archive | verified, reproduced | fixed; passes on Windows; **closed (row 28)** |

Failed evidence kept: D6 (`ci-evidence/run-49271596935-495c7c9…`, `results/v1.0/d6_495c7c9/`), D6b
(`ci-evidence/run-49306526011-6427cb1…`, `results/v1.0/d6b_6427cb1/`), the CRLF failure at `bb1e832`
(`results/v1.0/prevalidation/`).
