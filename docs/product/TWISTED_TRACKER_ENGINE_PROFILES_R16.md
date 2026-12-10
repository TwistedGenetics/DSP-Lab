# Twisted Tracker (Paula's Revenge): engine-specific acceptance profiles (round 16, TASK.md s4)

| | |
|---|---|
| Status | **Proposal for the independent reviewer (C16), then the owner's mapping decision (P8).** Nothing here is approved, and no product behaviour changes |
| Builds on | `docs/governance/HERITAGE_DSP_PROTECTION_POLICY.md` (`332cec9`): profiles P1-P4 and the defect criteria common to all of them; OWNER-005; OWNER-030 (heritage protection off by default) |
| Engine facts | Read from `Source/engine/Player.h` at `f80ab40` (`PaulaOptions`; verified). Round 16's measurements are from product test 10 |

## 1. Rule

Every Twisted Tracker playback setting is assessed under its own profile. No modern transparent threshold applies to a
heritage engine. Aliasing, imaging, quantisation noise, staircase steps, bandwidth limits, filter colouration and
saturation are **measured and reported for every engine**, and judged only where that engine's profile says so.

DSP-Lab never "corrects" any of these:
- intentional 8-bit quantisation;
- the Akai models' differences from each other and from the Amiga models;
- authentic aliasing, saturation and interpolation behaviour;
- deliberate historical playback limitations.

Where a protection (anti-click release, end guard, STOP release) would alter a heritage engine, it stays off unless
`heritageToo` is set by an approved decision. Today it is off (verified bit-identical in s3 and in rounds 14-15).

## 2. The engines and their profiles

| Setting (as the product defines it) | Proposed profile | Intentional: characterised, never corrected | Engine-specific acceptance (beyond the common criteria) | DSP-Lab protections |
|---|---|---|---|---|
| **A500, A1200, A4000** (Amiga Paula; model = analogue output filter) | **P2 Heritage / 8-bit** | 8-bit sample data (`eightBit`); Paula's staircase (`zeroOrderHold`, band-limited steps); the 55.4 kHz volume grid below volume 64 (`snapsVolume`); the model's output filter and LED filter; Amiga L-R-R-L panning (`stereoSep`); hard cuts at retrigger, note-off and STOP; one-shot ends | Bit-identical to the approved heritage reference set (the product's 152 heritage renders) unless a change is approved; with every DSP-Lab study off, bit-identical (verified) | Off (heritage) |
| **8CH GRIT** (Amiga + 8-bit: tracks 1+5, 2+6, … mixed the OctaMED 8-channel way at full level) | **P2**, with OctaMED's mixing as the documented model | The paired tracks' 8-bit mixing, its wrapping and quantisation | As P2. **Additive processing before the pair mix changes its quantisation** (verified round 16: up to 0.0122 on one track, 0.0625 over 16), so no tail may be added before GRIT unless approved. PF-023 (an OctaMED-authentic model) is a separate experiment, not a change to GRIT | Off |
| **S950** (12-bit, always stepped, Akai filter stages) | **P3 Heritage / Vintage Sampler** | 12-bit depth; stepped playback; its filter stages; its differences from the S1000 | As P2, for its own reference renders | Off |
| **S1000** (16-bit, interpolated, Akai filter stages) | **P3** | Its interpolation and filter; its differences from the S950 | As P2, for its own reference renders | Off |
| **CLEAN** (Paula without the analogue filter; `eightBit` and `zeroOrderHold` still apply as set) | **P4 Creative / Character**: the product's documented clean character | Stepped or linear playback as selected; 8-bit data if selected | Accidental discontinuities made by the engine's own events (a retrigger's, note-off's or STOP's hard cut; a sample end at a crest) are **defects in scope for protection**. Acceptance for a protection is product test 10 s3's preservation set: the incoming note is unchanged; nothing changes outside the window; live = offline; no allocation or lock. Release length by listening | Eligible: anti-click release, end guard, STOP release (all test-only today) |
| **Output stage safety limiter** (every model; above a peak of 0.9) | **P4** (product character) | Its gain reduction | Characterised. Its interaction with tails is documented (C15), and no change is proposed | — |

**Not P1.** No Twisted Tracker playback setting is assessed against P1's transparent thresholds (alias-to-signal,
images, THD+N) by default. If the owner wants a reference-quality path (for example CLEAN with 8-bit and STEPPED off),
it must be declared as P1 first; it is then measured against analytic references.

## 3. Common to every profile (from the policy, applied to Twisted Tracker)

1. No crash, no memory error: ASan/UBSan clean on DSP-Lab's replacement and preservation matrices. Verified for the
   driver in round 16 (576 renders).
2. No project corruption. No legacy data lost: the PF-007 format gate; MOD E3/EF kept.
3. Finite, bounded output.
4. No unintended dropouts or accidental discontinuities. A heritage hard cut is authentic, not accidental: under P2
   and P3 it is characterised, not counted as a defect.
5. Correct state restoration: a song load leaves no stale tail (round 16 s4, verified).
6. Live and offline renders are identical (verified, s3).
7. Audio thread: no unplanned allocation, lock or I/O (verified in the driver).
8. No unintended deviation from the documented model: bit identity to the approved heritage set.

## 4. How a finding is classified

| Finding | P2 / P3 (heritage) | P4 (CLEAN) |
|---|---|---|
| Aliasing, imaging, quantisation noise | Characterised | Characterised |
| A retrigger, note-off or STOP hard cut | Characterised (authentic) | Defect in scope for the anti-click release |
| A click at a sample end at a crest | Characterised; A500's 8-bit residue is the data's own staircase | Defect in scope for the end guard |
| Any change to a heritage render | Defect unless approved | — |
| A tail summed before 8CH GRIT | Change to the documented model: not permitted without approval | — |

## 5. Open (for C16 and P8)

1. Approval of the mapping (the reviewer first, then the owner).
2. The reference sets: today, the product's 152 heritage renders are the de facto P2/P3 baseline. Their formal
   approval as immutable references is the owner's (policy s2).
3. Whether an OctaMED-authentic mode (PF-023) would be P2 with its own baseline. It is not a change to 8CH GRIT.
