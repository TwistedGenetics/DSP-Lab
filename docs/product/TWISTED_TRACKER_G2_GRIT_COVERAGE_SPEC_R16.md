# Twisted Tracker: 8CH GRIT supplementary reference coverage, specification SUP-GRIT-R1 (round 16 CP3 direction s5, G-2)

| Item | Value |
|---|---|
| Direction | `CP3_DECISIONS_R16.md` R3-G2: preserve the two existing GRIT references; **prepare** supplementary coverage for A500, A1200 and A4000, GRIT on and off, single and paired tracks, the LED filter, several pitches and signal classes, and the actual application defaults; separately versioned and reviewed; the originals never overwritten or regenerated |
| Status | Specification for review. **No reference is created here.** The renders are made by the product's heritage harness in a scheduled product session, never by DSP-Lab into the product repository |
| Product facts used | `PaulaOptions` at `1a391ea` (read only): 8CH GRIT (`crunch8ch`) is in effect only on an Amiga model with 8-BIT on (`crunches()`); defaults A500, STEPPED, 8-BIT and GRIT on, stereo separation 0.2, master 1.0; LED by song start or command E0x. The 152 set: 150 single-track renders with GRIT off, plus 2 A500 GRIT renders (paired, sine and sweep, C-3) (`TWISTED_TRACKER_C16_MAPPING_VERIFICATION_R16.md` s3) |

## 1. Preliminary characterisation (DSP-Lab, offline; answers C16 s3's open point)

Driver `scenario_render` at the Test Build 3 source (`411fc73`), 48 kHz, one 261.63 Hz sine at 0.6 FS, 8-BIT on,
STEPPED default, stereo separation 0, left channel; GRIT on against off. Record
`results/twisted_tracker_r16/g2_grit_probe_r16_cp3.json`.

| Model | LED (E01 off / E00 on) | Single track 1 | Paired 1 + 5 | Neighbours 1 + 2 |
|---|---|---|---|---|
| A500 | off / on | max diff 0.0061 / 0.0042 FS; +0.007 / +0.006 dB | 0.0069 / 0.0060; +0.003 / +0.003 dB | 0.0123 / 0.0083; +0.007 / +0.006 dB |
| A1200 | off / on | 0.0075 / 0.0046; +0.007 / +0.006 dB | 0.0080 / 0.0064; +0.003 / +0.003 dB | 0.0150 / 0.0093; +0.007 / +0.006 dB |
| A4000 | off / on | 0.0064 / 0.0042; +0.007 / +0.006 dB | 0.0070 / 0.0060; +0.003 / +0.003 dB | 0.0128 / 0.0085; +0.007 / +0.006 dB |

- **GRIT changes a single track too** (verified, this material): the 150 GRIT-off renders therefore do not cover the
  app's default sound on a single track. This is characterised, not judged: GRIT is intentional P2 character.
- **GRIT and the LED filter interact** (the GRIT difference changes with LED), so LED must be crossed with GRIT.
- LED itself changes each model's output (E00 against E01: max diff about 0.035 FS).

## 2. The set

Signals and notes as the existing harness (chip32, sine, quiet, sweep, clicks; C-2, C-3, C-4). Every render is made at
the product commit named in the manifest, in the existing reference format.

| Block | Models | GRIT | LED | Tracks | Notes | Signals | Renders |
|---|---|---|---|---|---|---|---|
| A. Core | A500, A1200, A4000 | off, on | off, on | single (1); paired (1 + 5); neighbours (1 + 2) | C-3 | 5 | 180 |
| B. Pitch | A500, A1200, A4000 | on | off | paired (1 + 5) | C-2, C-4 | 5 | 30 |
| C. Identity controls | A500, A1200, A4000 | off, on | off | single | C-3 | sine | 6 (8-BIT **off**: each GRIT pair must be bit-identical, because GRIT is not in effect) |
| D. Application defaults | A500 (STEPPED, 8-BIT, GRIT on, separation 0.2, master 1.0; a new song's LED is off, `ledFilterAtStart = false`, verified) | on | off (default) | single; paired | C-3 | 5 | 10 |
| | | | | | | **Total** | **226** |

Block A's GRIT-off single-track renders overlap the existing A500 / A1200 / A4000 defaults in signal and note; they
are kept as their own renders (made at the new commit) so that the supplementary set is self-contained, and their
hashes are compared with the corresponding originals as a consistency check, never as a replacement.

## 3. Versioning, review and protection

- **Separate identity:** directory and manifest `SUP-GRIT-R1`, its own SHA-256 list, the product commit and the
  harness version. The 152 originals, their manifest and the two GRIT renders are untouched; no tool may write to them.
- **Review:** the independent reviewer checks the manifest and the generation record; the owner approves the new
  reference revision before it gates anything (heritage baseline addition).
- **Use:** once approved, bit-identical regression like the 152 (heritage renders are never compared with a float
  tolerance; LIM-21's convention does not apply). Until approved, informational only.
- **Never corrected:** GRIT, LED and 8-bit behaviour are characterised (HERITAGE_DSP_PROTECTION_POLICY); a future
  change to any of them needs its own approved reference revision with the intentional difference documented (G-3's
  rule applied to GRIT).

## 4. Open for the reviewer

- Whether 226 renders is the right size, or block A should drop the neighbours condition after the first review.
- Whether OctaMED-authentic mixing (PF-023) should get its own later block (separate P2 reference, R3-MAP), never
  inside SUP-GRIT-R1.
