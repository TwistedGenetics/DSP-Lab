# OctaMED-authentic playback: the player's own source, volume approaches A and B, listening set (round 14, TASK.md s8)

2026-12-10. Research for review; not proposed as a default or for integration. **Twisted Tracker's 8CH GRIT is
unchanged.** The product was read only and built out of tree. The round 13 document
(`OCTAMED_SPLIT_CHANNEL_RESEARCH_R13.md`) and its model are kept as they were.

## 1. New primary evidence: the 5-8 channel player's source

**The main step this round is the 5-8 channel player's own source.** RBF Software gave it to programmers:
- **`pro8player.a` 6.0** (08.03.1995, Teijo Kinnunen / RBF Software). It is listed in RBF's own Aminet package
  `dev/src/OcSS_src` (1996, "Programer player routines for the new OctaMED Soundstudio"). The copy read here is
  [KONEY/dsr_amiga_vhs `med/pro8player.a`](https://github.com/KONEY/dsr_amiga_vhs/blob/master/med/pro8player.a)
  (commit `1230f18`, sha256 `658b47fa…`).
- **The 1992 OctaMED 8-channel routine**, as modified for Bryan Ford's MultiPlayer:
  [AmigaTextFiles/mus `med8play.asm`](https://github.com/AmigaTextFiles/mus/blob/main/play/MultiPlyr132sr/med8play.asm)
  (commit `db850bf`). It is used to cross-check.
- **A third copy:** an OctaMED 3-era player in the ACC Sources (`OctaMEDPlayer3.h.s`, in GINNOV/littlethings, commit
  `e2f126c`).
- The three copies agree on the core: period 227, the standard buffer table, the `add.b` mix, and tracks n and n+4
  pointing at one volume register. **The HQ table and HQ code exist only in the 6.0 copy.** That copy comes from a
  demo project and may carry local edits; for example, its `_hq` flag is assembled as 1.
- **The programmer docs from the same package** (`proplayer.doc`, `library.doc`):
  [GINNOV/littlethings, OcSS_src](https://github.com/GINNOV/littlethings/tree/master/Amiga/aMiLa/Dataset/corpus2/dev/src/OcSS_src/Programmers)
  (commit `e2f126c`).

The sources are **read, not executed**. They are copyright Teijo Kinnunen / RBF Software and are not committed;
only facts and short phrases are used here.

Third-party replayers:
- [libxmp `mmd_common.c`](https://github.com/libxmp/libxmp/blob/master/src/loaders/mmd_common.c) (commit `5c63c2f`);
- [OpenMPT `Load_med.cpp`](https://github.com/OpenMPT/openmpt/blob/master/soundlib/Load_med.cpp) (commit `0738013`).

Clock constants: the Amiga Hardware Reference Manual's audio period page,
[mirror](https://scratch.grimore.org/HARDWARE_MANUAL_GUIDE/node00de.html).

## 2. Evidence table

VERIFIED means a primary source, cited. INFERRED means it follows from verified facts by arithmetic or reasoning.
UNKNOWN means not settled.

| Point | Finding | Status |
|---|---|---|
| Channel pairing | **Tracks n and n+4 share Paula channel n.** In 1992 both tracks point at the same hardware volume register (`$dff0a9`...). In 6.0 they share one volume byte per channel. | VERIFIED (both routines; V4 manual, round 13) |
| Which channels split | **The song sets which channels split.** The player reads a 4-byte per-channel mask from the module (0 = split); OpenMPT and libxmp call it `channelSplit`. The V4 manual's table gives the editor's settings by track count. | VERIFIED (source; manual) |
| Halving | **The editor halves samples when it loads them in 5-8 channel mode.** The player halves nothing: it adds the stored bytes. | VERIFIED (manual; source) |
| Halving rounding | **Not known.** The halving is done by the editor's loader, whose source is not available. The model uses floor, with nearest and truncation selectable. | UNKNOWN |
| Pair sum | **An 8-bit `add.b`, which wraps and does not saturate** (both routines). Unhalved full-scale samples wrap: 1.86 % of the mixed bytes for E1's break and bass (R7). Halved samples never wrap (test 05). | VERIFIED; R7 INFERRED |
| Shared volume register | **One register per Paula channel**, written to AUDxVOL at every buffer. Within a row: (1) every track's new instrument number first sets it to 64 (instruments' default volumes are ignored); (2) then the row's commands run in track order, and 0C overwrites. So a 0C beats an instrument reset, and the higher track's 0C wins. | VERIFIED (source reading) |
| Volume slides on split tracks | **How a slide starts is not settled.** Both routines start a slide from a per-track stored volume and write the result to the shared register. 0C does not update that stored value. The 1992 routine stores the slide's result; 6.0, as read, does not. Execution is needed. | UNKNOWN (not modelled) |
| Volume after the mix | **Paula scales the mixed 8-bit buffer.** The model assumes that scaling is linear from 0 to 64; the HRM page was not re-read. | VERIFIED; the linear law is an assumption |
| Quantisation before stereo | **Each Paula channel's mix is one 8-bit buffer**, and each channel is hard left or right. Any narrowing comes after. | VERIFIED |
| Standard and HQ | **The same mixing code; only the period differs: 227 standard, 124 HQ.** Each has its own buffer table. HQ ticks stay within ±0.31 % of standard; **SLOWHQ** (the V2-4 compatibility flag) is 9.25 % slower (R2). HQ is off by default in the player library, and "no check is made" whether the CPU is fast enough. | VERIFIED; timings INFERRED |
| Period 124 | **124 is the HRM's minimum DMA period on NTSC**, so HQ mixes at Paula's highest normal rate. | VERIFIED (HRM) |
| PAL and NTSC | **The player writes 227 or 124 without checking the video standard**; none of the source read tests for it. So the mixing rate follows the machine's clock (R1): **PAL** 15 625.09 Hz standard and 28 603.99 Hz HQ; **NTSC** 15 768.92 Hz and 28 867.30 Hz. A PAL tick is 0.92 % longer. | Period VERIFIED; Hz INFERRED from it and the HRM clocks |
| The manual's 15 768 / 28 867 Hz | **These are the NTSC figures.** The manual text was still seen only through search indexing, so it remains secondary. | INFERRED |
| Replayers' 8-channel tempo table | **libxmp and OpenMPT play these songs at NTSC timing.** Their table (179...99 BPM) equals round(2.5 × NTSC mixing rate ÷ buffer bytes) at all 10 tempos, and at none on PAL (R2, test 03). libxmp's own note says older versions' speeds "differed slightly between NTSC and PAL". | INFERRED |
| Tick timing | **One tick is one mixing buffer.** Tempo 1-10 sets the buffer length: standard 220-400 bytes, HQ 404-732, SLOWHQ 440-800. libxmp quotes the V4 docs: tempo works "by changing the size of the mix buffer". | VERIFIED |
| Interpolation | **None.** Each track is read at a truncated 16.16 position; the step is 4 × floor(P × 16384 / period), and the fraction is dropped at every buffer end. So split tracks run flat against DMA: **-0.2 to -17.6 cents** at tempo 6 standard, -2.2 cents at C-3 (R3). | VERIFIED (source); cents INFERRED |
| One-shot ends and loops | **A buffer that would reach the sample's last byte is silent, and the note stops.** Up to one buffer (about 20 ms at tempo 6) of the sample is never played (R4). A loop restarts only at a buffer boundary, so part of the loop can be skipped. | VERIFIED (source reading) |
| Soundstudio's "mix mode" | **A different engine:** 1-64 channels, 1000-65 535 Hz (default 15 000), optional 14-bit output. It is not the 5-8 channel mode that 8CH GRIT imitates. | VERIFIED (library.doc, proplayer.doc) |
| Track sides in the V4 table | Round 13's reading (0, 3, 4, 7 R) was not re-checked. The hardware's L-R-R-L is used. | UNKNOWN (unchanged) |
| Hardware or emulator measurements | **None found publicly** for split-channel playback. UADE plays these songs with the original "pro8player 7.0" replay inside an emulated Amiga, which is the natural reference. Its source host refused this machine, so it was not run. | UNKNOWN |
| Soundstudio manual, mixing-rate section | **Not obtained in full.** Tried: the discmaster copies (refused to automated readers), the Aminet archive `mus/edit/OctamedSS1.03c` (blocked by this machine's network policy), a Google Docs copy (fetch failed) and an exotica mirror page (no text). The player source now gives the periods directly. | UNKNOWN |

## 3. The round 14 model (`scripts/research/octamed_r14_model.py`)

It implements what the source shows. Changes from round 13:
- **Ticks:** buffer-sized ticks: tempo 1-10 and the standard, HQ and SLOWHQ tables. PAL by default; NTSC selectable.
- **Reading:** the 16.16 step with its two low bits zero, no interpolation, the fraction dropped per buffer. Checked
  against an independent simulation of the 68000 registers (test 04).
- **Sample ends:** the end-of-sample and loop rules.
- **Sum:** the 8-bit wrapping add.
- **Volume:** row order for volumes; approaches A and B (below).
- **Output stage:** optional; the documented A500 stage (RC 4.42 kHz, 5.2 Hz DC block), implemented independently.
  The product's code is not used.

Not modelled:
- the player's fixed latency (the state of tick k sounds one or two buffers later; split channels lag DMA by about a
  buffer);
- the volume PWM;
- volume slides;
- synth, hybrid and MIDI instruments;
- finetune.

## 4. Volume approach A (historical) against B (modern departure)

- **A:** one register per Paula channel, written by either track, under the verified row order.
- **B:** each track keeps its own volume (0C, instrument resets). To stay 8-bit, B scales each track's halved byte by
  its volume before the pair sum (rounded to nearest). Paula stays at 64. This is a design choice, labelled as such.

**R5, the E3 song.** The pad (track 5) asks for 24, then fades by 0C steps; the Reese (track 1) asks for 64.

| Lines | Track 1 (Reese) under A, re asked | Track 5 (pad) under A, re asked |
|---|---|---|
| 0-23 | -8.5 dB (it gets the pad's 24) | 0 dB |
| 24-31 | 0 dB (its instrument number resets the register to 64) | **+8.5 dB** |
| 32-39 | -9.3 to -14.5 dB (it follows the pad's fade) | 0 dB |
| 40-47 | -16.1 dB to silence | 0 dB |

- The paired tracks ask for different volumes on 323 of 323 ticks.
- Under B every track gets exactly what it asks for.

**R6, quantisation against volume.** A pair (sub and pad) at equal volume: signal-to-error ratio (dB) of the 8-bit
path against the same path unrounded, model output before the A500 stage.

| Volume (both) | 64 | 32 | 16 | 8 | 4 |
|---|---|---|---|---|---|
| A | 36.7 | 36.7 | 36.7 | 36.7 | 36.7 |
| B | 36.7 | 31.5 | 27.8 | 22.7 | 16.0 |

With different volumes (sub 64, pad 8), B gives 38.5 dB. A cannot play that case: one register gives both tracks
the same volume.

Musical consequences and compatibility:
- **Different volumes on a pair:**
  - A plays both at whichever volume was written last. This is authentic, and it changes the balance of any song
    written with per-track volumes.
  - B keeps the balance.
- **A slide or 0C fade on one track:**
  - under A it fades its partner too (the E3 Reese is silenced);
  - under B only that track fades.
  - The exact slide arithmetic under A is UNKNOWN (section 2).
- **A new instrument number on one track:** under A it resets its partner to 64, which can make the partner jump
  mid-note (+8.5 dB in E3). Under B nothing happens to the partner.
- **Whole-song fades and quiet pairs:**
  - A keeps the error ratio constant, because Paula scales after the mix.
  - B loses 3.7-6.7 dB per halving of volume (R6), the same mechanism as GRIT's low-volume loss in round 13.
- **Compatibility:**
  - OctaMED 5-8 channel songs sound as on the Amiga only under A.
  - Existing Twisted Tracker songs keep their mix only under B.
  - Either way, 8CH GRIT stays as it is.
- **A possible aid, for review (not built):** under A, show the ticks on which paired tracks ask for different
  volumes (E3: all of them).

## 5. Other measurements (`scripts/research/octamed_r14_study.py`; `results/research/octamed_r14/octamed_r14_study.json`)

These are computed from the verified constants and the model; they are not measurements of hardware.

**R1, mixing rate (Hz):**
- PAL: 15 625.09 standard, 28 603.99 HQ.
- NTSC: 15 768.92 standard, 28 867.30 HQ.

**R2, timing:**
- At tempo 6: 320 bytes standard (20.48 ms on PAL), 584 HQ (20.42 ms), 640 SLOWHQ (22.37 ms).
- HQ runs at -0.31 to +0.31 % of standard; SLOWHQ +9.25 %.

**R3, split track against DMA, tempo 6, the 36 periods:**
- Standard: -0.2 to -17.6 cents (mean -5.0).
- HQ: -0.6 to -13.2 cents (mean -4.1).
- The low notes are flattest (C-1: -17.6 cents).

**R4, one-shot ends, tempo 6:**
- The part never played is 1.3-20.5 ms of each listening instrument (standard and HQ).
- Where it is still loud, the sound stops at a buffer boundary (levels re the halved sample's full scale). The break
  stops 18.5 ms early at about -10 dBFS; the bass, at +3 semitones, stops 11.5 ms early at -3.9 dBFS.

**R7, halving:**
- Halved: no wraps.
- Not halved: 1.86 % of mixed bytes wrap.

## 6. Listening set

`results/research/octamed_r14/listening/` holds 10 files (12.7 MB): **E1** (break and bass) and **E2** (sustained
Reese, pads, quiet sub), each in four versions:
- A500;
- 8CH GRIT (both rendered by the product engine);
- the model, standard;
- the model, HQ.

**E3** is the model's A against B. The gains, method and what to compare are in `LISTENING_GUIDE.md`:
- **E1 and E2:** loudness-matched (ungated K-weighted), target -13.66, peaks at or below -1 dBFS.
- **E3:** deliberately one common gain (+4.59 dB).

Nothing has been heard.

## 7. Limitations

- **The source was read, not run.** Version 6.0 (1995) and two older routines were read. The Soundstudio-era
  "pro8player 7.0" was not; it may differ. The HQ details rest on one copy, taken from a demo project.
- **Assumptions:** the halving's rounding, Paula's linear volume law, the latency and slide behaviour.
- **No hardware or emulator reference.** UADE with the original replay is the obvious next step.
- **Listening set:**
  - one tempo (6), PAL only, 16 kHz material at C-3;
  - small timing drifts against the product (up to 3.5 ms standard and 22 ms HQ over 6 s);
  - stereo separation 0.2 throughout.
- **The Soundstudio manual's mixing-rate text is still secondary.**

## 8. Reproduce

```
cmake -S scripts/product/twisted_tracker -B /tmp/oct_build -DR=<product at ea44c8c> -DTAIL_STUDY=ON -DCMAKE_BUILD_TYPE=Release
make -C /tmp/oct_build -j1 scenario_render
python scripts/research/octamed_r14_study.py <CC0 dir> results/research/octamed_r14/octamed_r14_study.json
python scripts/research/octamed_r14_listening.py /tmp/oct_build/scenario_render <CC0 dir> /tmp/oct_work results/research/octamed_r14/listening
python -m pytest tests/analytic/test_research_octamed_r14.py -q      # LAB-OMED-R14-01..10
```

- The CC0 files are Sonic Pi `etc/samples` @ `33a17f5`, decoded to mono f32le at 48 kHz.
- Software: CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1, GCC 13.
- A second run of the listening script gave byte-identical files (same sha256).
