# Independent engineering approvals

ChatGPT performs the independent engineering review: specification, mathematical review and verification. This file is the append-only register of review outcomes, the source commit each one covers, and where the verbatim review document and the implementer's response are kept. Review documents are archived unchanged in [`docs/governance/reviews/`](reviews/), with their SHA-256.

## Register

| # | Date | Review | Source commit reviewed | Outcome | Review document (SHA-256) | Implementer response |
|---|---|---|---|---|---|---|
| 1 | 2026-11-30 | M1 independent engineering review, findings LAB-M1-001 to 008 | `670814c` (code), submitted with the completion report `1283e53` | 8 findings to address; not accepted | `reviews/2026-11-30_1_M1_INDEPENDENT_ENGINEERING_REVIEW.txt` (`cd7642897f96a4a4d2a50773e83c82863f0165dc2372aa7be684db3e5acd7b6c`) | `docs/reports/M1_INDEPENDENT_REVIEW_RESPONSE.md` (code `614ab90`, report `d863c8a`) |
| 2 | 2026-11-30 | M1 independent engineering acceptance response | `614ab90` | **Provisionally accepted at source-review level**, subject to LAB-M1-009 to 012, additional mathematical checks and owner approval | `reviews/2026-11-30_2_M1_ACCEPTANCE_RESPONSE.txt` (`07e7a47d5d9351eb5d9d5faa52311e53e50b8f8202cbb15e17364b54667d785d`) | `docs/reports/M1_FINAL_ACCEPTANCE_REPORT.md` (code `fc6cf25`, report `4efbb36`) |
| 3 | 2026-11-30 | Formal M1 acceptance, product-owner authorisation and M2 specification | **`fc6cf25e823c71c442b27934051f2e9a8fc2b979`** | **M1 formally accepted within its documented engineering scope.** Condition before relying on automated cross-platform comparisons: LAB-M1-013. | `reviews/2026-11-30_3_M1_FORMAL_ACCEPTANCE_OWNER_DECISIONS_M2_SPECIFICATION.txt` (`40b7fe8c1e4812765d3e2ec0be463e12329943f26787445da9bc92e1ce1c9a7e`) | `docs/reports/M1_CLOSURE_REPORT.md` |
| 4 | 2026-11-30 | M2.1 independent engineering review and corrective-action authorisation (findings LAB-M2-001 to 010; owner decisions D1 to D6) | **`eec62d40aea5db2a90006b8b028a0a83b40bcadb`**, completion report `f643874` | **Conditional acceptance**: corrective actions required before M2.2; M2.1 not yet formally accepted | `reviews/2026-11-30_4_M2_1_INDEPENDENT_REVIEW_CORRECTIVE_ACTIONS.txt` (`72ae6d89d7ef78ca06e7a72fd0805dca9283de0e96dab506368d5ed7b450be79`) | `docs/reports/M2_1_CORRECTIVE_ACTION_REPORT.md` |
| 5 | 2026-11-30 | Inspection of the M2.1 corrective actions; independent engineering decisions E1 to E4 (with owner decisions D7, D8) | **`6f4ccf376869435dfa66a718498e7e9728d60a3d`**, completion report `c29dc33`; CI runs 46512999470 and 46515359685 verified on GitHub | **Substantial progress; formal M2.1 acceptance still pending** the independent corrective-action review (E4). Directions: E1 keep LAB-TF-011's documented grid and add a finer-grid characterisation fixture; E2 keep the derived `tf_phase_rad / dw` implementation bound, separate implementation, discretisation and total error, add a fixed accuracy requirement in samples for absolute claims; E3 make IR-ramp wrap sensitivity affect qualification, not an error guarantee, preserve raw results, add fixtures. Do not begin M2.2; do not merge into `main` | `reviews/2026-11-30_5_OWNER_DECISIONS_D7_D8_ENGINEERING_DIRECTION_E1_E4.txt` (`a14d20a2b3997fb411e0f9f356c584275bb83cbceec7f2c6cdfb46e8fe57b301`) | `docs/reports/M2_1_ENGINEERING_DIRECTION_RESPONSE.md` |
| 6 | 2026-12-01 | M2.1 independent acceptance review and final engineering direction (findings LAB-M2-011 to 014) | **`420ac013e2e4daec27f6c6634734af66e41c53d9`**, completion report `18327477295b2d3621ef83705db881a0e2b4e203`, configuration 4.0.0 | **Conditional acceptance.** M2.1 architecture supported; configuration 4.0.0 remains the approved provisional default; do not rewrite M2.1. Implement LAB-M2-011 (phase-difference boundary, high), LAB-M2-012 (zero-mean periodic stationarity, medium), the M2.1 part of LAB-M2-013 (absent impulse-response peaks; the M2.2 part becomes M2.2 acceptance criteria, high for M2.2) and LAB-M2-014 (zero-valued arguments, low); prepare the M2.2 plan as documentation only; stop at the final M2.1 corrective-action checkpoint; do not merge into `main` | `reviews/2026-12-01_7_M2_1_ACCEPTANCE_REVIEW_FINAL_DIRECTION.txt` (`8f76353a76f2f844882b27a22e40c5c4e4ba4f7466b29da485045f4b7d53e7c1`) | `docs/reports/M2_1_FINAL_CORRECTIVE_ACTION_REPORT.md`; `docs/M2_2_IMPLEMENTATION_PLAN.md` |
| 7 | 2026-12-01 | M2.1 formal acceptance and M2.2 development authorisation | **`7349a3cfeae556eaab136eb15af413d25dab8e02`** (implementation), final corrective-action report **`7e2070371702822b2221e01a7bb9db6dc348d028`**, CI run 46544972242 (evidence `cf27cfc`), configuration 4.0.0 | **M2.1 formally accepted for development progression**, within the M2.1 development scope and subject to the documented limitations and future measurement uncertainty requirements. Establish an immutable, identifiable M2.1 baseline and preserve its complete validation evidence. **M2.2 authorised**: the M2.2 implementation plan is approved subject to the additional measurement requirements, mathematical safeguards (combined kernel K = M × W, ambiguity, separation of observation, parameters, interpretation and cause), mandatory fixtures and statistical acceptance rules of the review. Configuration 5.0.0 development authorised as a strict superset of 4.0.0; promotion to default needs owner approval of the final values. Do not begin M2.3; do not merge into `main`; stop at the M2.2 independent engineering review checkpoint | `reviews/2026-12-01_8_M2_1_ACCEPTANCE_M2_2_AUTHORISATION.txt` (`a6c2f25d154e554f1abddcf200833e6c2bc033b90336afcbb9fee5dbb79ad888`) | M2.1 baseline: `docs/governance/baselines/M2_1_BASELINE.md`; M2.2: `docs/reports/M2_2_COMPLETION_REPORT.md` (at the M2.2 independent review checkpoint) |
| 8 | 2026-12-01 | M2.1 final engineering verification and acceptance checkpoint (verification package request) | `7349a3c`, CI run 46544972242, evidence `cf27cfc` — the state **before** review 7 | **Superseded in part by review 7.** It was written from a repository review that predates the formal M2.1 acceptance and M2.2 authorisation of document 8; the owner confirmed document 8 as authoritative (row 9). Retained as a request for a **retrospective** M2.1 verification package against the frozen baseline `7349a3c`, supplementary documentation that does not reopen the M2.1 acceptance. Its prohibitions on implementing M2.2 do not apply; its other prohibitions coincide with review 7 (no merge into `main`, no M3, no product repository changes, no 5.0.0 approval) | `reviews/2026-12-01_9_M2_1_FINAL_VERIFICATION_CHECKPOINT.txt` (`ca3de4806191df03003538226407e70edaea8b388d2b6ef61873baab0add47aa`) | `docs/reports/M2_1_INDEPENDENT_VERIFICATION_PACKAGE.md` (+ `results/m2.1/verification/`) |
| 9 | 2026-12-01 | Product-owner direction on precedence (owner decision, not an engineering review) | branch head `1bd7993` at the time | **Review 7 (document 8) governs.** Preserve all M2.2 development; complete calibration; freeze thresholds, configuration, analyzer revisions, fixtures, seeds and acceptance criteria before the held-out set; run it once without adjustment; report FP and FN rates separately with intervals and all failed cases; if it fails, keep the evidence and use an independent validation set in any later cycle; complete M2.2 to its review checkpoint; then the retrospective M2.1 package (row 8). No M2.3, no merge into `main`, no M3 | `reviews/2026-12-01_10_OWNER_DIRECTION_CHECKPOINT_PRECEDENCE.txt` (`8561263e02a95199e3d8f22b2afadd6619c54c3d9cc72a01d9a61c0e006b8290`) | M2.2 completion report; M2.1 verification package |

## Approval 3 in detail: formal M1 engineering acceptance

The review covered selected source-code inspection, assessment of the mathematical methods, configuration review, and an independent comparison of the raw cross-platform JSON measurement reports.

Evidence accepted, from CI run 46461359176 at `fc6cf25`:

| Item | Value |
|---|---|
| Automated tests | 451 passing |
| Laboratory validation cases | 65 passing |
| Individual measurement checks | 296 |
| Analyzer mutation tests | 26 |
| Platforms | macOS ARM64, Windows x64, Linux x64; identical source commit on all three |
| Measurement configuration | 1.0.0, identical hash `f4b840f3…d32b5` on all platforms |
| Missing checks / verdict disagreements | 0 / 0 |
| Bit-identical recorded measurement values | 228 |
| Maximum numerical variation | about 1.11 % of the applicable test tolerance |

Scope, as stated by the reviewer: the acceptance **does not** constitute universal DSP certification or approval of any individual Twisted Genetics audio product.

### Condition LAB-M1-013

The reviewer found that incompatible measurement configurations could trigger a fallback to default platform tolerances in `scripts/review/compare_platforms.py`. Explicit rejection of incompatible evidence was required before automated cross-platform comparisons could be relied on.

Implemented and validated at M1 closure. See `docs/reports/M1_CLOSURE_REPORT.md` §2 and `tests/integration/test_compare_platforms.py`.

## Rules for future entries

- One row per review outcome. Never edit an earlier row's outcome; add a new row.
- Archive the review document verbatim under `reviews/` with its SHA-256 before recording it.
- Record the exact commit reviewed and the commit that answers it.
- An engineering acceptance never replaces a product-owner decision (`OWNER_DECISIONS.md`), and neither approves a product measurement baseline (OWNER-011).
