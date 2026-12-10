# OctaMED Standard and HQ: evidence status and PF-023 validation plan (round 15, TASK.md section 7)

Continues `OCTAMED_AUTHENTIC_EXPERIMENT_R14.md` (round 14). **Nothing is integrated and nothing is a default.** A500,
A1200, A4000 and 8CH GRIT stay exactly as they are. The round 14 listening recordings and their verified links are kept
and were not regenerated.

## 1. Registration

- The proposed **OctaMED Standard** and **OctaMED HQ** models are Twisted Tracker **PF-023** (product STATUS, 10 Dec:
  "blocked on DSP-Lab validation"). Following validation and approval they are to appear in the existing AUDIO dropdown,
  beside A500, A1200, A4000 and 8CH GRIT, as two separate entries. Neither replaces 8CH GRIT.
- **Clock:** PAL is the provisional default for both experimental models (15 625.09 Hz standard, 28 603.99 Hz HQ); NTSC
  (15 768.92 / 28 867.30 Hz) is kept as a comparison setting.
- **Volume:** both experiments are kept. **A**, authentic shared hardware volume (one register per Paula channel);
  **B**, independent track volume, a documented modern departure. Neither is selected as the production default.
- Checkpoint 6's own review (`OCTAMED_AUTHENTIC_PLAYBACK_REVIEW.md`, read only) agrees with DSP-Lab's description of what
  8CH GRIT does and keeps any authentic mode separate from it. Verified agreement, not acceptance.

## 2. The listed points: where each stands

Primary evidence is the inspected `pro8player.a` 6.0 source (round 14). It is evidence of **that player's**
implementation, read and not run. No hardware or emulator equivalence is claimed.

| Point | Status | Basis |
|---|---|---|
| Period 227, standard mixing | VERIFIED for 6.0 and both older routines | Source (round 14) |
| Period 124, HQ mixing | VERIFIED for 6.0 only (one copy, from a demo project) | Source |
| PAL and NTSC | Period VERIFIED, no video-standard check in the code read; Hz INFERRED. PAL provisional default | Source + HRM clocks |
| Non-interpolated playback | VERIFIED | Source |
| Fractional-position truncation | VERIFIED (dropped at every buffer end; -0.2 to -17.6 cents at tempo 6, INFERRED) | Source; model R3 |
| Eight-bit wrapping addition | VERIFIED (`add.b`, all three routines) | Source |
| Sample halving | VERIFIED that the editor halves on load and the player adds stored bytes | V4 manual; source |
| Halving rounding | **UNKNOWN**: done by the editor's loader, whose source is not available. Model: floor (nearest and truncation selectable) | — |
| Shared hardware volume | VERIFIED: one register per Paula channel; row order verified | Source |
| Volume slides on split tracks | **UNKNOWN**: the 1992 routine stores the slide's result, 6.0 as read does not; only execution settles it | Source (conflicting) |
| One-shot termination at buffer boundaries | VERIFIED: a buffer that would reach the last byte is silent; up to one buffer (about 20 ms at tempo 6) is lost | Source; model R4 |
| Differences between player versions | Partly known (section 3) | Source |

## 3. Player versions

| | 1992 8-channel routine (MultiPlayer) | OctaMED 3-era (ACC) | `pro8player.a` 6.0 (1995) | "pro8player 7.0" (Soundstudio era) |
|---|---|---|---|---|
| Period 227, buffer table, `add.b` mix, n / n+4 pairing | Yes | Yes | Yes | Not read |
| HQ (period 124) | No | No | Yes (`_hq` assembled as 1 in this copy) | Not read |
| Volume register | Hardware register written by both tracks | as 1992 | One volume byte per channel | Not read |
| Slide result stored per track | Yes | not checked | No (as read) | Not read |

The 7.0 player is what UADE uses (round 14). It is the version most likely to settle the slide question and to show
whether anything changed in the mix.

## 4. Emulator or hardware reference: what was tried this round

- **Found:** the UADE source is mirrored on GitHub (for example `dv1/uade`, a 2018 snapshot), and its `players/`
  directory includes `MED` and `Octa-MED` Eagleplayers. Round 14 could not reach UADE's own host. The mirror was read
  through git.
- **Not run.** Building UADE needs a third-party library, `bencode-tools`, built first. This session's permission
  policy refused that build, and it was not attempted any other way.
- **What a run would settle:** the slide arithmetic on split tracks; whether 7.0 changes the mix or the halving; the tick
  timing on PAL; the pitch offsets of R3, measured instead of computed. The test module (8 tracks with split channels)
  would have to be written by DSP-Lab: no suitable public test song is known.
- **The decision is the owner's:** authorise building UADE (and `bencode-tools`) from source in a DSP-Lab session, or
  provide renders from UADE run elsewhere. Hardware recordings remain the stronger evidence if available. No archive or
  host that refused before was retried.
- The Soundstudio manual's mixing-rate section is still not obtained. It was not retried: TASK.md says not to keep
  attempting inaccessible archives, and the period now comes from the source.

## 5. Validation plan for PF-023 (before any product implementation is approved)

Each item compares the product's experimental model with DSP-Lab's independent model (`scripts/research/octamed_r14_model.py`)
and, where one exists, with an emulator render.

| ID (proposed) | Check | Tolerance (provisional) |
|---|---|---|
| PF023-V1 | Mixing rate: PAL and NTSC, standard and HQ | exact to the period arithmetic |
| PF023-V2 | Tick length at tempo 1-10, standard, HQ, SLOWHQ | to the sample |
| PF023-V3 | Split-track pitch at the 36 periods (R3) | to 0.1 cent |
| PF023-V4 | 8-bit wrap: unhalved full-scale pair wraps; halved never | exact count |
| PF023-V5 | One-shot loss at the buffer boundary (R4) | to the sample |
| PF023-V6 | Volume A: E3's row-order table (R5); volume B: each track as asked | exact |
| PF023-V7 | Selecting A500, A1200, A4000 or 8CH GRIT renders bit-identically to today (152 heritage renders) | bit-identical |
| PF023-V8 | Slides on split tracks | **cannot be validated until section 4 is settled** |

## 6. Remaining gaps

1. Halving rounding (editor loader, no source).
2. Volume slides on split tracks (conflicting routines, no execution).
3. The 7.0 player (not read; UADE's copy is the natural route).
4. No emulator or hardware reference: blocked here on the build permission (section 4).
5. The Soundstudio manual's mixing-rate section.
6. Round 14's listening limitations stand (one tempo, PAL only, nothing heard).
