# OctaMED split-channel playback: evidence and an experimental authentic model (round 13, TASK.md section 6)

2026-12-10. Research for review. **Twisted Tracker's 8CH GRIT is unchanged**; nothing here touches the product or its
heritage baselines. The model is DSP-Lab reference code (`scripts/research/octamed_split_model.py`), not a product
algorithm. Integration would need its own review of authenticity and compatibility, and the owner's decision.

## 1. Evidence, by kind

| Point | What is known | Kind |
|---|---|---|
| Pairs sharing a Paula channel | (0-4), (1-5), (2-6), (3-7) | **Primary**: OctaMED V4 manual (RBF Software, manual by Larry McIntire), channel splitting, pp. 25-27; OctaMED V2.0 document (round 12) |
| Which channels are split | 5ch: the 0-4 pair only; 6ch adds 1-5; 7ch adds 2-6; 8ch all four. 4ch: no splitting | **Primary** (V4 table, p. 26; V2.0) |
| Shared volume | "Pairs of split channels must share a volume register"; a 0C volume command on one track of a pair changes both; instrument default volumes are ignored in split mode | **Primary** (V4 p. 27) |
| Halving | Samples are loaded at half volume in split mode; Shift+LOAD loads them unhalved for unsplit channels | **Primary** (V4 p. 26; V2.0) |
| Quality | Split mode "sometimes distorts sounds"; the audio filter may help | **Primary** (V4 p. 26) |
| HQ | "enhanced sound quality in the Split Channel Mode on Amigas with accelerators"; playback slows a little, so the tempo is adjusted | **Primary** (V4 p. 25) |
| Mixing rates | "5 - 8 channel mode uses a frequency of 15768 Hz in non-HQ (High Quality) mode, and 28867 Hz in HQ mode" | **Secondary text of the OctaMED Soundstudio manual** (AmigaGuide). Seen through search indexing of two copies: a scene.org mirror of the manual and Amiga Format's April 1998 cover CD. **Neither page could be read in full** (the mirror refuses automated reading; the CD page redirects in a loop) |
| Why those two numbers | 3 579 545 Hz (NTSC Paula clock) / 227 = 15 769 Hz; / 124 = 28 867 Hz. On a PAL Amiga (3 546 895 Hz) the same periods give 15 625 Hz and 28 604 Hz | **Derived here**, not documented |
| Hard panning | Each Paula channel is hard left or right, so a pair is mixed before any stereo placement | **Hardware architecture** |
| Mixer interpolation, rounding of the halving, exact 8-bit sum | Not documented. Assumed: truncating position, arithmetic shift, exact sum | **Assumption** (marked [A] in the model) |
| Track sides | The V4 table as read gives tracks 0, 3, 4, 7 R and 1, 2, 5, 6 L, the reverse of the usual Amiga L-R-R-L. Possibly a reading error in the extraction; not verified against the page image | **Unverified** |

Still missing:
- the Soundstudio manual's mixing page read in full;
- whether the stated rates are NTSC figures (and PAL users heard 15 625 Hz);
- hardware or reference-emulator measurements. None were available here.

## 2. The experimental model

The model is two paths per Paula channel, both rendered as zero-order holds at their own rates. Each is decimated
cleanly to 48 kHz and put hard left or right. There is no output filter, so the model is compared before any A500 filter.
- **DMA path** (an unsplit channel): one track at its note's own rate, with its own volume.
- **Split path**:
  - both tracks of the pair, rounded to 8 bits and halved to 7 bits;
  - read at the mixing rate with no interpolation, and added into 8 bits;
  - **one shared volume applied by Paula after the sum**;
  - mixing rate 15 768 Hz, or 28 867 Hz in HQ.

| Asked to investigate (TASK.md s6) | In the model |
|---|---|
| No software channel splitting in 4-channel mode | Yes: mode 4 has no split path (test LAB-OMED-R13-04) |
| Correct pairing in 5-8 channel modes | Yes (LAB-OMED-R13-02) |
| Sample halving and quantisation | 8-bit rounding, then halving ([A] floor) |
| Shared volume registers; volume after pair mixing | Yes: one register per pair; the last volume set wins (LAB-OMED-R13-03) |
| Quantisation before stereo separation | Yes: mixing happens per hard-panned Paula channel |
| Original mixing rates | 15 768 / 28 867 Hz (secondary source; [D] NTSC) |
| Standard and HQ | Both |
| Low-volume distortion | Measured (E1) |
| 8-BIT with GRIT | The model is always 8-bit (the Amiga's format); 16-bit samples would be an extension, not authentic |

## 3. Measurements (`scripts/research/octamed_r13_study.py`; results `results/research/octamed_r13/`)

Material: a 55 Hz sub; the same sub at -30 dB in the sample; real CC0 808 kick, snare and breakbeat (local, not committed).
All at 16 kHz, on track 1 (Paula channel 0, split), with track 5 silent or playing the break.

**E1: quantisation error against volume.** Signal-to-error ratio (SER, dB). Model: 8-bit path against the same path in
floating point. Product: A500 with 8-BIT and 8CH GRIT against A500 16-bit without GRIT (same output filter in both).

| Material (alone) | Volume | Model, standard | Model, HQ | Product 8-BIT + GRIT | Product 8-BIT, no GRIT |
|---|---|---|---|---|---|
| sub | 64 | 40.9 | 40.9 | 40.7 | 51.5 |
| sub | 32 | 40.9 | 40.9 | 34.3 | 51.5 |
| sub | 16 | 40.9 | 40.9 | 27.2 | 51.5 |
| sub | 8 | 40.9 | 40.9 | **18.7** | 51.5 |
| sub at -30 dB in the sample | 64 | 10.1 | 10.1 | 7.6 | 20.5 |
| sub at -30 dB in the sample | 16 | 10.1 | 10.1 | **0.0** | 20.5 |
| 808 kick | 64 | 27.5 | 27.5 | 24.8 | 35.5 |
| 808 kick | 8 | 27.5 | 27.5 | **12.7** | 35.5 |
| breakbeat | 64 | 36.1 | 36.1 | 35.5 | 46.9 |
| breakbeat | 8 | 36.1 | 36.1 | **15.4** | 46.9 |

- **Low-volume distortion is the clearest difference.** In the product, GRIT loses about 4 to 8.5 dB of SER per halving (6 to 7 dB for the break, 4 dB for the 808 kick) of
  volume, because the volume is applied before the 8-bit rounding. A quiet sub at volume 16 or less is entirely lost
  (SER 0 dB). In the authentic model the SER does not depend on volume, because Paula scales after the mix.
- At full volume the two are within about 4.5 dB:
  - one sound alone: the model is up to 2.7 dB better on four of five materials;
  - with the partner playing: the product is 1.7 to 4.4 dB better. It rounds the pair's sum once, where the model floors
    each track's halving ([A]).
- With a partner playing, the model's SER is set by the 7-bit halving of both: 31-37 dB. The product's falls with volume
  in the same way.

**E2: the mixing rate** (model, floating point, one sound alone; error against an ideal band-limited resampling to
48 kHz, re signal, dB):

| Material | Source rate | Split, standard | Split, HQ | DMA (unsplit) |
|---|---|---|---|---|
| sub | 16 kHz | -42.0 | -44.1 | -44.7 |
| sub | 32 kHz (an octave up) | -38.2 | -41.4 | -46.9 |
| snare | 16 kHz | -12.4 | -14.1 | -15.0 |
| snare | 32 kHz | -8.4 | -10.4 | -14.6 |
| breakbeat | 16 kHz | -30.2 | -32.1 | -32.8 |
| breakbeat | 32 kHz | -26.5 | -28.8 | -33.4 |

- Most of every figure is the zero-order hold's images, which Paula always has and the A500 filter partly removes.
- **The split path's own cost is the difference from DMA.** It is 1-3 dB at the sample's own rate. It is **6 to 9 dB an
  octave up** (6 to 7 dB on the snare and break, 9 dB on the sub and kick): the 15.7 kHz mixer reads every other frame or so, with no filter. HQ recovers 2 to 3 dB of that.
- Twisted Tracker's GRIT has no mixing rate at all: it rounds at the host rate. The difference is real and
  largest on material played high; whether it is heard is for listening.

**E3: a four-track song.**

| Material | Volume | Product 8-BIT + GRIT | Product 8-BIT, no GRIT | Model, 4-channel mode |
|---|---|---|---|---|
| sub | 64 | 40.7 | 51.5 | 49.4 |
| sub | 16 | 27.2 | 51.5 | 49.4 |
| breakbeat | 64 | 35.5 | 46.9 | 44.7 |
| breakbeat | 16 | 21.5 | 46.9 | 44.7 |

Today the product applies GRIT to a four-track song. OctaMED mixes nothing in 4-channel mode. The authentic figure is the
8-bit one, 11-25 dB better.

## 4. What an authentic option would be (for review; not proposed for integration)

A separate playback option. 8CH GRIT stays exactly as it is, so no existing project changes sound. The option would
have:
- split only the pairs the track count implies (none at 4 tracks or fewer);
- 8-bit samples halved;
- a mix at 15 768 Hz (or 28 867 Hz HQ) with no interpolation;
- one volume per pair, applied after the mix;
- hard-panned before any stereo narrowing;
- then the A500 output filter.

Compatibility questions before any such work:
- **Shared volume changes the music.** A song that sets different volumes on tracks 1 and 5 would play them at one
  volume. Authentic, but different from every existing song. The option could keep per-track volume as a documented
  departure.
- PAL or NTSC mixing rates.
- The mixer's interpolation and rounding, which only hardware or an emulator can settle.

## 5. Limitations

- **Mixing rates.** The rates come from secondary text: two copies of the Soundstudio manual, seen only through search
  indexing. The NTSC reading is derived, and the sides in the V4 table are unverified.
- **Assumptions.** The model's [A] points are assumptions. There are no hardware or emulator references.
- **Material.** Material is short and single-track, apart from one partner case. The product's A500 filter is in its
  figures and not in the model's, so the comparison is of error re each path's own reference, not of output sound.
- **Listening.** Nothing is heard.
