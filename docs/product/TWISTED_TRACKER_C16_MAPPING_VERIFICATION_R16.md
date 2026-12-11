# Twisted Tracker: C16 engine-profile mapping verified against the engine settings (round 16 CP2 direction s10)

| Item | Value |
|---|---|
| Direction | s10 (R-C16): mapping approved in principle; "verify the complete mapping against the actual engine settings"; 152 renders immutable; vintage behaviour never corrected. Owner P8 approved subject to this verification |
| Mapping verified | `TWISTED_TRACKER_ENGINE_PROFILES_R16.md` (submitted at checkpoint 2, read from `Player.h` at `f80ab40`) |
| Product read | Paula-s-Revenge `b3.1/checkpoint-7` at **`2bc3a66`** (product checkpoint 10, code `b93777f`), shallow clone, **read only**; its checkpoint 10 report read first (it does not cover profiles) |
| Files read | `Source/engine/Player.h` (`PaulaOptions`), `Source/engine/Player.cpp` (filter set-up, `outputStage`, `endGuardGain`), `Tests/HeritageTest.cpp`, `Tests/data/heritage_reference/MANIFEST.txt` |
| Nothing run | no build, no render, no product change |

## 1. The engine's settings (verified by reading)

- **Six models** (`PaulaOptions::Model`, saved by number): A500, A1200, Clean, S950, S1000, A4000. No OctaMED model.
- **Four options:** STEPPED (`zeroOrderHold`), 8-BIT (`eightBit`), 8CH GRIT (`crunch8ch`), and the LED filter
  (song start `ledFilterAtStart`, command E0x). Plus stereo separation and master gain. **Defaults:** A500, STEPPED,
  8-BIT and 8CH GRIT all on.
- What each model does with them:

| Model | Output filter | STEPPED | 8-BIT | 8CH GRIT | LED | End-guard study, when switched on |
|---|---|---|---|---|---|---|
| A500 | RC low-pass 4.42 kHz + 5.2 Hz high-pass | as set (band-limited steps; volume on the 55.4 kHz grid) | as set | **in effect only with 8-BIT on** (`crunches()`) | applies | not applied (heritage) unless `heritageToo` |
| A1200 | measured shelf (10 976 / 18 139 Hz) + 5.2 Hz | as set | as set | with 8-BIT on | applies | not applied unless `heritageToo` |
| A4000 | measured (4703 / 42 332 Hz) + 5.2 Hz | as set | as set | with 8-BIT on | applies | not applied unless `heritageToo` |
| Clean | **none** (no fixed filter, no high-pass) | as set (band-limited steps; no volume grid) | as set | **never** (not an Amiga model) | **applies** | **applied** (the only model) |
| S950 | 6th-order Butterworth voice filter + 12 Hz | **always stepped** (option ignored) | **always 12-bit** (option ignored) | never | **ignored** | not applied unless `heritageToo` |
| S1000 | 8th-order reconstruction filter + 4 Hz | **always interpolated** | **always 16-bit** | never | ignored | not applied unless `heritageToo` |

- The end guard is a study, off by default for every model (`endGuardMs = 0`); the column shows where it acts once a
  study switches it on.
- The output-stage safety limiter (peak above 0.9) follows every model.

## 2. The mapping, row by row

| Mapping row | Engine | Verdict |
|---|---|---|
| A500, A1200, A4000 → P2 | the three Amiga models (`isAmiga()`); distinct output filters | **verified**, with gap G-1 |
| 8CH GRIT → P2 (OctaMED mixing as its model) | an **option**, not a model: in effect only on an Amiga model with 8-BIT on; on by default | **verified as an option of the Amiga P2 engines**, with gap G-2 |
| S950 → P3 | fixed 12-bit, stepped, its own filter; STEPPED, 8-BIT, GRIT and LED do nothing | **verified** |
| S1000 → P3 | fixed 16-bit, interpolated, its own filter; the same options do nothing | **verified** |
| CLEAN → P4 | no fixed filter or high-pass; STEPPED and 8-BIT as set; GRIT never; LED applies; the only model the end-guard study acts on by default | **verified**, with gaps G-3 and G-4 |
| Safety limiter → P4 | every model | **verified** |
| Future OctaMED → separate P2 baseline | no such model exists; it would be a new enum value at the end | **verified** (nothing to map yet) |
| None P1 unless declared | no model is assessed against P1 | **verified** |

## 3. The 152 reference renders, by engine (verified from the manifest and `HeritageTest.cpp`)

10 configurations × 5 signals (chip32, sine, quiet, sweep, clicks) × 3 notes (C-2, C-3, C-4) = 150, plus 2 GRIT
renders = 152.

| Engine | Configurations in the set | Renders |
|---|---|---|
| A500 | default (STEPPED + 8-BIT), LED, 16-bit (STEPPED), interpolated 16-bit | 60 |
| A500 + 8CH GRIT | default, two tracks paired; sine and sweep at C-3 only | 2 |
| A1200 | default | 15 |
| A4000 | default | 15 |
| S950 | its fixed behaviour | 15 |
| S1000 | its fixed behaviour | 15 |
| CLEAN | default (STEPPED + 8-BIT), interpolated 16-bit | 30 |

The 150 non-GRIT renders are made with 8CH GRIT **off** (`crunch8ch = false`), although the app's default has it on.
They are single-track renders, so the pairing has nothing to pair; whether GRIT changes a single track's level is
not checked here (unknown).

## 4. Gaps the mapping does not settle (for the reviewer; none is decided here)

- **G-1. Amiga models with STEPPED or 8-BIT off.** The mapping lists 8-bit data and the staircase as intentional
  character, but both are options. Linear interpolation or 16-bit data on an Amiga model is not authentic Paula
  behaviour, yet A500 16-bit and interpolated renders are already in the immutable set. Proposed reading: the profile
  follows the **model**, so every option combination of an Amiga model is P2 and is characterised, never corrected.
  Reference coverage of those combinations exists for A500 only.
- **G-2. 8CH GRIT coverage.** Two renders, on A500 only, one note. A1200 and A4000 with GRIT, and GRIT with the LED
  filter, have no reference. The heritage protection still applies to them by policy.
- **G-3. CLEAN renders inside the immutable set.** CLEAN is P4, where an engine's own hard cuts are defects in scope
  for protection, and the end-guard study acts on it when switched on. Yet its 30 renders are part of the 152 that "remain immutable".
  Today they pass unchanged (product checkpoint 10: 152/152). An approved CLEAN protection that changes them would
  need either a new reviewed reference revision for CLEAN or an exception. Which one applies is the reviewer's call.
- **G-4. The LED filter on CLEAN.** It applies to CLEAN (not to the Akai models). The mapping describes CLEAN as Paula
  without the analogue filter and does not mention LED. Proposed: LED on CLEAN is part of CLEAN's P4 character.

**No engine was left unmapped:** all six models, all four options, the limiter and the planned OctaMED model are
covered by a row above, under P2, P3 or P4.

## 5. Reviewer decision (round 16 CP3 direction s5; `CP3_DECISIONS_R16.md` R3-C16, R3-G1..G4, R3-MAP)

The mapping is **closed** as an engineering classification within these rules. Production implementation and any
expanded baseline acceptance stay separately governed; nothing here changes the product or a reference.

| Gap | Decision | What DSP-Lab does |
|---|---|---|
| G-1 | The acceptance profile follows the selected engine. A500, A1200 and A4000 stay P2 with STEPPED or 8-BIT off. Neither configuration is auto-corrected | Documentation separates authentic hardware configurations (8-BIT and STEPPED on) from creative variations (either off) under the same P2 profile |
| G-2 | The two existing GRIT renders are preserved | Supplementary coverage prepared as a separately versioned, separately reviewed specification (`TWISTED_TRACKER_G2_GRIT_COVERAGE_SPEC_R16.md`); the originals are never overwritten or regenerated |
| G-3 | The 30 CLEAN renders stay immutable in the 152; CLEAN stays P4 | Any future approved CLEAN change needs a separately versioned reference revision with a documented intentional difference; references are never overwritten to make tests pass |
| G-4 | LED filtering is an intentional option within the selected engine profile; on CLEAN it is P4 character; the Akai models keep the LED option inapplicable | none beyond recording |

General mapping: Amiga models P2; 8CH GRIT a P2 processing option; S950 and S1000 P3; CLEAN P4; the safety limiter a
P4 processing stage; a future OctaMED model a separate P2 reference; no engine is P1 unless explicitly declared and
independently approved.
