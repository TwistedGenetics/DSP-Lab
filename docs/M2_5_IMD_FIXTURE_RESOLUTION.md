# M2.5: the 19 + 20 kHz intermodulation fixture against the tone-collision rule (resolution on paper)

**Status: proposal of the M2.5 workstream for independent review (2026-12-08). Authority: OWNER-027 ("resolve the
19 + 20 kHz intermodulation specification conflict before its binding experiment"). Data seen before this
document: none. No criterion of A4 has been evaluated against the 48 kHz layout at any order above 3; the
increment-2 tests ran it at Q = 3 only and recorded the conflict (`docs/M2_5_PRODUCTION_INCREMENT_2.md` 6.3 item 1;
contract round-8 decisions).**

Numbers: `scripts/m2_5/imd_fixture_collisions.py` (commit `25c0e4f`, run once on a clean tree) →
`results/m2.5/imd_fixture_collisions.json`. Rational arithmetic only; no random number; the grouping written in
the script equals `imd.product_plan` wherever the plan is accepted, and the plan is refused exactly where the
script finds a tone in a group.

## 1. The conflict

- Pre-registration §4, F-NL-05: "the colliding pair 19 + 20 kHz at 48 kHz", measured (A4 item 1) for every
  product with |m₁| + |m₂| ≤ Q, "Q = the degree", on the polynomials P-c3, P-q5, P-a5. R2-2(c): "the 48 kHz layout
  has 11 colliding lines"; A4 item 3(a): 100 % of colliding lines `collision_unresolved`, 0 attributions.
- Interface specification §2: `NONLINEAR_PLAN_INFEASIBLE` when "f₁ or f₂ [is] observed in a collision group".
- At 48 kHz and Q ≥ 4 a tone is in a collision group, so the plan the fixture asks for is the plan the
  specification refuses.

## 2. The exact computation

f₁ = 19 000 Hz, f₂ = 20 000 Hz. One representative per conjugate pair, plus (0, 0). "Lines" = distinct observed
frequencies. N is the shortest power-of-two-free record with both tones on integer bins that the increment-2
tests used (3840 at 192 kHz, 960 at 48 kHz; bins 380 and 400 in both).

| fs | Q | products | lines | colliding lines | products in collisions | colliding lines that hold a tone | plan |
|---|---|---|---|---|---|---|---|
| 192 kHz | 2 | 7 | 7 | 0 | 0 | 0 | accepted |
| 192 kHz | 3 | 13 | 13 | 0 | 0 | 0 | accepted |
| 192 kHz | 4 | 21 | 21 | 0 | 0 | 0 | accepted |
| 192 kHz | 5 | 31 | 30 | 1 | 2 | 0 | accepted |
| 192 kHz | 6 | 43 | 38 | 5 | 10 | 0 | accepted (context only) |
| 192 kHz | 7 | 57 | 46 | 11 | 22 | 0 | accepted (context only) |
| 48 kHz | 2 | 7 | 7 | 0 | 0 | 0 | accepted |
| 48 kHz | 3 | 13 | 11 | 2 | 4 | 0 | accepted |
| 48 kHz | 4 | 21 | 15 | 6 | 12 | **2** | **refused** |
| 48 kHz | 5 | 31 | 19 | 11 | 23 | **2** | **refused** |
| 48 kHz | 6 | 43 | 23 | 15 | 35 | 2 | refused (context only) |
| 48 kHz | 7 | 57 | 25 | 21 | 53 | 2 | refused (context only) |

Collision groups (observed frequency: products):

- **192 kHz, Q = 5:** 95 kHz: (3, 2) [97 kHz, folded and conjugated] with (5, 0). No other group. (4, 1) = 96 kHz is
  observed exactly at Nyquist (`not_identifiable`, not a collision). Folded, conjugated and not collided: (2, 3),
  (1, 4), (0, 5). This is R2-2(c), reproduced.
- **48 kHz, Q = 3:** 9 kHz: (1, 1) with (3, 0); 10 kHz: (2, 0) with (2, 1). No tone. Folded, conjugated and not
  collided: (0, 2) [40 kHz → 8 kHz].
- **48 kHz, Q = 4:** the two above and 11 kHz: (1, 2) with (3, −1); 18 kHz: (2, −1) with (2, 2);
  **19 kHz: the tone (1, 0) with (3, 1)** [77 kHz → 19 kHz, conjugated]; **20 kHz: the tone (0, 1) with (4, 0)**
  [76 kHz → 20 kHz, conjugated].
- **48 kHz, Q = 5:** the six above and 0 Hz: (0, 0) with (4, 1) [96 kHz]; 1 kHz: (−1, 1), (3, 2), (5, 0);
  2 kHz: (−2, 2) with (2, 3); 8 kHz: (0, 2) with (4, −1); 17 kHz: (1, 3) with (3, −2). Eleven lines, as R2-2(c)
  says; two of them hold a tone, which R2-2(c) did not say.

The cause is arithmetic, not a choice of N: 4f₁ = 76 kHz = 2 fs − f₂ and 3f₁ + f₂ = 77 kHz = 2 fs − f₁. Any device
term of degree ≥ 4 puts a product exactly on each tone at 48 kHz (and at 96 kHz, where the same two groups
appear at Q = 4).

## 3. Why a tone in a collision cannot be measured

A steady-state capture gives one complex number per observed frequency. At 19 kHz that number is
c(1, 0) + conj c(3, 1). Nothing in the capture separates the two terms. Then c(f₁) is unknown, and with it:

- every relative phase ψ = arg c − m₁ arg c(f₁) − m₂ arg c(f₂) of the capture (C17);
- the tone amplitude that the phase threshold, the detection of the tones (`NO_FUNDAMENTAL`) and every ratio "re
  the tone" refer to;
- the cross-compression term of c(f₁) itself (mutation M-A4b), which is the quantity the tone line is measured for.

A record that reported the 19 kHz line as "the tone" would attribute a sum to one label. That is the error the
collision status exists to prevent (A4 item 3(a): 0 attributions).

## 4. The two candidate resolutions

**(A) Keep the refusal rule; revise the fixture.** Rule, stated before any evaluation: *each two-tone layout is
measured at the largest order limit Q ≤ 5 for which no tone is in a collision group at any order ≤ Q, on a device
polynomial of degree ≤ Q.* Colliding products that are not tones are measured and must be reported
`collision_unresolved` with their contributors and 0 attributions.

- 192 kHz: Q = 5 (unchanged), polynomials unchanged.
- 48 kHz: **Q = 3, device P-a3** (x + 0.1x² − 0.2x³, already in F-NL-01). P-a3 and not P-c3, because the two
  colliding lines hold one second-order and one third-order product each ((1, 1) with (3, 0); (2, 0) with (2, 1));
  P-c3 has no second-order term, so each "collision" would hold a single non-zero product and a power-summation
  or attribution error would be invisible.
- Why "device degree ≤ Q" is part of the rule: with a device of degree 5 measured to Q = 3, the fourth-order
  products still exist and still land on the tones; the plan would be accepted and the tone line would silently
  hold (3, 1). The plan only knows the requested orders (increment 2, question 2). A fixture whose exact truth is
  compared with the record must not contain a product the plan cannot see.
- Consequences. Kept: the refusal; 100 % of colliding lines reported, 0 attributions; a colliding layout at
  48 kHz; conjugated folds on both layouts. Changed: section 6 below. Lost at 48 kHz: the three-way group at
  1 kHz, the collision with DC, and the nine groups that need order 4 or 5. A collision of two fifth-order
  products stays covered at 192 kHz ((3, 2) with (5, 0)).
- New deterministic checks that (A) makes possible: the 48 kHz plan at Q = 4 and at Q = 5 **must be refused**
  with `NONLINEAR_PLAN_INFEASIBLE`, and the refusal must name the tone group. The conflict becomes a tested
  property instead of an untestable expectation.

**(B) Relax the rule on request.** A keyword (for example `allow_tone_collision=True`) accepts the plan; a
collided tone is reported `collision_unresolved`.

- Consequences. The 11 colliding lines can be listed as pre-registered. But for that capture: both tone amplitudes
  are `null`; every relative phase is withheld; the tone-detection test has nothing to test; the per-product
  tolerance ε_abs = 1e-13|c(f₁)| has no measured counterpart; M-A4b cannot be exposed on that layout. What remains
  measurable is 8 single products out of 31, none of them referred to a tone.
- It needs a change of specification §2 and of `imd.py` (a new public keyword and a new record state), with
  review. It adds a mode whose only use is a fixture.

## 5. Recommendation: (A)

(A) tests everything A4(a) was written to test on a colliding layout: collided lines are found, listed with their
contributors, and nothing is attributed (M-A4d: 2 lines at 48 kHz and 1 at 192 kHz; M-A4e: the same lines; M-A4c:
(0, 2) at 48 kHz and three products at 192 kHz). The only thing (A) does not do is report a collided tone, and
section 3 shows that such a report has no measurable content. (B) would add an interface state to keep the count
"11", and the count is not what the criterion is about.

The computation does not show that (A) fails to test what the criterion meant. It shows one coverage loss, stated
in section 4: three-way and DC collisions are no longer exercised by a two-tone capture. They stay exercised for
harmonics by the increment-1 constructed plan (fs/8, N = 64).

## 6. What changes, exactly (and why it is not retrospective)

Nothing has been evaluated against the 48 kHz layout at Q = 4 or 5: the plan has been refused since the first
plan computation of increment 2, before any test ran. No held-out or calibration root has been used. The
revision is made before freeze and before any binding run.

| # | Text | Before | After |
|---|---|---|---|
| 1 | §4 F-NL-05, 48 kHz layout | polynomials P-c3, P-q5, P-a5 at Q = the degree | P-a3 at Q = 3; fs = 48 kHz, N = 960, bins 380 and 400; A₁ = A₂ = 0.4, φ = (0.4, 1.1) rad (R2-2(k), unchanged) |
| 2 | A4 item 1 "Q = the degree" | every layout | unchanged in wording: the 48 kHz device has degree 3. The layout rule of section 4 is added |
| 3 | A4 item 3(a), colliding layout | "100 % of colliding lines … 0 attributions" on 11 lines | the same sentence on 2 lines (4 products) at 48 kHz and 1 line (2 products) at 192 kHz |
| 4 | A4(a), new | — | `product_plan` at 48 kHz with Q = 4 and Q = 5 raises `NONLINEAR_PLAN_INFEASIBLE` naming the tone group |
| 5 | R2-3 A4 mutation coverage | M-A4c "4 at 192 kHz and 11 at 48 kHz"; M-A4d "1 at 192 kHz, 11 at 48 kHz" | M-A4c: 3 at 192 kHz, 1 at 48 kHz (not collided; a collided product has no amplitude to conjugate). M-A4d and M-A4e: 1 line at 192 kHz, 2 at 48 kHz. Margins are re-measured, not quoted |
| 6 | R2-2(c) "the 48 kHz layout has 11 colliding lines" | a statement about Q = 5 | still true and still verified by the plan computation (script); no measurement is made at Q = 5 |
| 7 | Specification §2, `imd.py` | refusal | **unchanged** |
| 8 | A4(b), A4(c) (statistics) | "2 layouts" | not affected by this resolution: P-q5 and P-a5 have degree 5 and therefore cannot use the 48 kHz layout under the rule; the layouts are fixed in Revision 4 |

Not changed: α, n, any acceptance region, any seed root, any other fixture.
