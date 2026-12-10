# PF-007 creative fade commands: one reconciled specification (round 15, TASK.md section 8)

For independent review and the owner. **Nothing is implemented and nothing here is approved.** This replaces DSP-Lab's
`PF_007_ENGINEERING_SPEC_R14.md` and is written to replace sections 8 and 9 of the product's
`docs/engineering/PF_007_FADE_COMMAND_SPEC.md` (checkpoint 6, c4ec656, read only), so that the laboratory and the product
keep one set of requirements. Where the two sources differed, the row says which rule is kept and why. Labels: **verified**
(measured or read in the product's code), **inferred**, **open** (a decision outstanding).

## 1. Commands

| Command | Name | x | Length |
|---|---|---|---|
| **EFx** | FADE OUT (TIME) | 1-F | 1, 2, 3, 4, 5, 8, 12, 20, 30, 50, 75, 100, 150, 250, 400 ms |
| **EF0** | | 0 | **No operation** |
| **E3x** | FADE OUT (TICKS) | 1-F | x ticks (2 500 / BPM ms each), fixed when the fade starts |
| **E30** | FADE OUT (STEP) | 0 | **The rest of the step**, fixed when the fade starts |

- **The table starts at 1 ms.** Both sources now agree (DSP-Lab round 14; product section 9.1). Product section 8.2's
  0.5 ms table is superseded. 0.5 ms stays one of PB-008's automatic-release comparison lengths, which is a different
  feature.
- **EF0** starts no fade and neither cancels nor shortens one that is running. A step with EF0 renders exactly as the
  same step without it. It is stored and shown as written (dimmed), and HELP says "EF0 does nothing" (product 9.2).
- **E30** fades from the step's first tick, or from its EDx delay tick, to where the step would end: (speed - delay
  tick) ticks, plus the repeats an EEx on that step adds, **at the tempo when it starts**. Its length is fixed then
  (TASK.md round 15 s8). Later Fxx, a host tempo change, a pattern break or a jump do not change it.
  - **Reconciled edge case.** Product 9.2 said a step cut short by Bxx/Dxx "ends the fade where playback leaves the
    step". Under a length fixed at activation, the fade carries on in samples (as across a loop jump, round 14 s3). If a
    note arrives on that track, it takes the fade over into a tail (section 3), and nothing is cut.
  - EDx at or beyond the step's last tick: no note, so E30 does nothing (product 9.2).
- **Both FX columns** may hold a fade. If both do, the shorter one wins. A fade arriving while one runs: the shorter
  remaining time wins (product 8.2, 8.8).

## 2. Behaviour

- The fade acts on the sound **already sounding** on the track when the step is reached. A note written on the same step
  starts on time, at full level, with no fade-in; the old sound moves to a release tail and fades under it.
- Raised cosine, one shape, no setting. The length is counted in output samples, so live playback and RENDER WAV are
  identical.
- **Envelope (product 8.7, kept):** the fade multiplies the envelope. A note-off during a fade runs both (the envelope ON),
  and the sound ends when either reaches silence. With the envelope OFF, a note-off during a fade does not cut: the fade
  finishes. A release still running when the fade ends stops at the fade's end, with no step.
- **E9x (product 8.8, kept):** the fade carries on across the retriggers; E9x restarts the sample, not the fade.
- **Reverse:** a voice gain, independent of direction.
- **Heritage models:** the fade gain is applied after the 8/12-bit data conversion and is not quantised to Paula's 64
  volume steps (there is no historical fade command to be faithful to). **Open** (reviewer).

## 3. Tails, saturation and cost

| Item | Rule | Evidence |
|---|---|---|
| Consecutive notes under a long fade | Each new note sends the fade to a tail (2 a track). A third within the fade takes over the older tail with a 1 ms fade, never a cut | Verified: product checkpoint 6 s3 (400 take-overs, none cut); DSP-Lab round 13-15 |
| Saturation | **32** quick take-over slots (round 14; checkpoint 6 still has 24). No sequencer-only case cuts at 32 | Verified round 14; round 15: `round15_candidate.diff` puts 32 on checkpoint 6 |
| What can still cut | Key notes **one sample apart or more**, about 41+ within 1 ms (64 keys 1 sample apart: 568 cuts in 1 s). With checkpoint 6's `skipUnsounded`, keys at the **same** sample leave no tail and never cut | Verified, round 15 product test 09 s3 and s6 |
| HELP / documentation | Must not claim that abrupt termination is eliminated universally | TASK.md round 15 s4 |
| Cost | Bounded: 20 voices + 40 tails + 32 quick = 92 sample-voice renders a sample at most. Indicative, shared 2-CPU: with every tail busy at 192 kHz the average is about 51 % of real time (14 % with the study off); with key floods 80-85 %, and some blocks miss their deadline. **Native measurement decides** (product test 09 s6) | Indicative only |

## 4. Separation from automatic anti-click protection

- Two features, two controls. PB-008's automatic release (a player setting, nothing in the pattern) and PF-007 (written
  in the pattern) share only the tail mechanism. Neither switches the other on.
- On a step with a fade command, the command's length **replaces** the automatic release for that event; they are not
  added.
- The end-of-sample guard is a third rule, at a sample's natural end, not at a step.
- A song with no fade commands sounds exactly as without PF-007, with the automatic release on or off.

## 5. STOP

- **Kept from round 14 and now built (test-only):** on STOP every sounding voice ends over the anti-click release, and
  every running fade or tail, however long, finishes within that release from the gain it has.
- The transport stops at once, no further note starts (a pending EDx/Mxx note never sounds), mixer effect tails are not
  touched, and nothing continues for a creative fade's remaining length (400 ms before; at most the release now).
- Verified on checkpoint 6 + the round 15 candidate: product test 09 s4 (cases C1-C8).

## 6. Compatibility: the format gate (product 9.3, preferred by TASK.md round 15 s8)

Removal at import or load (product 8.4, DSP-Lab round 14 s5) is **withdrawn**. Legacy data is kept.

| Situation | Stored as | Plays as |
|---|---|---|
| ProTracker MOD imported; a song from a v39-or-earlier file | E3x / EFx unchanged, in the song's existing format | Nothing, exactly as today (the gate is shut) |
| Such a song saved with no fade typed | Its existing format (v37-v39), cells unchanged | Older builds open and play it as before |
| A v40 song, or a song in which the user types a fade | v40 | E3x / EFx are fades (the gate is open) |
| The first fade typed into a song that holds legacy E3 / EF | The legacy cells are re-coded to the inert *PT legacy* command (code 42, shown `~E3x` / `~EFx`) **in the same undoable edit**, then the gate opens. The user is told once, with the count | Nothing |
| MED / OctaMED import | The importer never produces E3 / EF | n/a |

**Investigated in round 15 (code reading of checkpoint 6; inferred unless marked):**
1. **Legacy MOD import keeps its sound:** the player has never played E3 / EF (product 8.3, verified there). Under the gate
   a song that is never given a fade is unchanged in memory, on disk and in sound. Required test: a MOD with E3x/EFx
   renders bit-identically before and after PF-007.
2. **Round trip:** import → edit → save TT (v37-v39) → reload keeps E3 / EF byte for byte; import → SAVE MOD writes them
   back as imported (if the owner agrees, 9.3's question). Required tests for both.
3. **The inert code conflicts with today's loaders (verified in `SongFile.cpp`):** `kNumCommands` is 42, so valid codes
   are 0-41 and code 42 is the first one outside the range. All three cell loaders (lines 803, 1344, 1409) silently set
   an out-of-range command to 0, and two of them **keep its parameter**. A re-coded `~EFx` read by a loader that has not
   been raised would therefore become command 0 with parameter Fx: **an audible arpeggio**, the opposite of inert.
   Requirements:
   - raise the range for v40 files in every loader path at once, with a test that writes and reads code 42 in each path;
   - every table indexed by command code (names, HELP, colours, the command picker) must cover 42 before it can be
     displayed;
   - a v39-or-earlier file can never hold 42 (the gate re-codes only on the way to v40). Even so, a crafted v39 file
     holding 42 must load with the command **and** its parameter cleared in all three paths. Today two of the paths keep
     the parameter, which would then play as an arpeggio.
4. **Paste and undo:** E3 / EF pasted from a gated song into an open one are re-coded on paste (product 9.3). Undoing the
   first fade undoes the re-code and closes the gate again, so the song returns exactly to its pre-fade state.
5. **MOD export warnings: two counts, two meanings.** SAVE MOD (a) leaves out every **fade** (EFx, E3x, EF0, E30 typed
   in an open song) and counts them: "N fade commands were left out: ProTracker would play them as glissando / invert
   loop"; (b) writes **legacy** E3 / EF (raw or `~`) back as E3x / EFx and counts them: "N ProTracker E3 / EF commands
   from the imported module were written back". If the owner says no to (b), they are left out and counted under their
   own line. The exporter must tell the two apart by code (42 or a gated song's raw E3/EF against an open song's
   E3/EF), never by value. Today `isProTrackerCommand(42)` is false, so an exporter that is not updated would report
   them among the G-Z commands left out: a wrong message (inferred).
6. **Song format v40 (open, owner):** a song is written as v40 only if it holds a fade or a code 42; every other song
   keeps its lowest compatible version. The reviewer provisionally supports v40; the owner has not approved it.
7. **Older-version backup (product 9.4, kept):** warn **before** the first v40 save; if the file being overwritten is v39
   or earlier, copy it once beside itself as `<name> (v39 backup).prv` and never write that copy again. Imported files are
   never written to.

## 7. Tests (in addition to product 8.10)

1. EF0 on a step with and without a note, and with a fade running: output identical to the step without EF0.
2. E30 at SPD 6, 3 and 1; with EDx; with EEx; with Fxx and Bxx later in the step: the length is fixed at activation.
3. Saturation: 16 tracks, EFF on every step, Mxx within 1 ms of the next line: with 32 quick slots, `tailsCut` 0.
4. STOP during an EFF fade: everything silent within the release, no step above the sound's own (round 15 C8 is the
   reference: largest step 0.0045 after STOP, against 0.0049 in the sound and 0.0999 today).
5. Reverse with EFx: identical to forward up to direction.
6. The 152 heritage renders, a MOD with E3x/EFx, and a v39 song with E3x/EFx: bit-identical before and after.
7. The format gate: each row of section 6's table; the paste and undo cases; code 42 in every loader path and the
   crafted-v39 case; SAVE MOD's two counts.

## 8. Open

| Question | For |
|---|---|
| Heritage fade gain unquantised (proposed) or Paula's 64 steps | Reviewer |
| The format gate as the replacement for removal (section 6) and the code-42 requirements | Reviewer |
| SAVE MOD writes legacy E3 / EF back, or leaves them out with a count | Owner |
| v40 for songs with fades (and the backup copy) | Owner |
| Long fades under listening; native cost at the next scheduled build | Owner (listening); native measurement |
