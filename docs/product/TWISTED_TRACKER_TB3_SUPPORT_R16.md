# Twisted Tracker Test Build 3: DSP-Lab support (round 16 CP3 direction s7; `CP3_DECISIONS_R16.md` R3-TB3; ROUND_16.md s10, s12)

| Item | Value |
|---|---|
| Product checkpoint reviewed first | `docs/engineering/BETA_3_1_TEST_BUILD_3.md` (11 Dec), `STATUS.md` and the Test Build 3 review task on `b3.1/checkpoint-7` at `1a391ea`, read only. Build `1.01.0-beta.3.1-test.3`, run 48665048347 at `411fc73`; application source = Checkpoint 10's `b93777f`. `git diff 411fc73 1a391ea -- Source` is empty (verified) |
| Not repeated (product already has it) | NEW-030 lock holds and lifetime, table preview, sanitizer runs with planted controls, GUI checks, the native engine suite, ASIO build check, NEW-031 |
| Status | Engineering evidence and specifications for the reviewer. Not verified acceptance of Test Build 3, not owner approval. Experimental DSP stays off by default; nothing here asks for a build |

## 1. Final-acceptance prerequisites (direction s7), where they stand

| Prerequisite | Evidence | Label |
|---|---|---|
| All 152 original reference-render checks at the actual build commit | Product's committed native log excerpt (`evidence/beta3_1_tb3_2026-12-10/native/native_log_excerpts.txt`, lines 15 and 55): `heritage.baseline` **Passed** on the macOS and Windows runners at `411fc73`; Linux 152/152 at `b93777f` (Checkpoint 10), same source | verified from the product's committed evidence; not re-run by DSP-Lab |
| Appropriate diagnostic synchronisation | No study setter (`setTailStudy`, `setStopReleaseStudy`, `setEndGuardStudy`, `setLimiterResetStudy`, `setAuditionReleaseStudy`) is called from application code: only their declarations exist in `Source/` outside the engine (grep at `1a391ea`). The setters are plain, unsynchronised writes, so request P-2 still holds: any later Diagnostics control must call them under the render lock or make the fields atomic | verified (call sites); requirement unchanged |
| Native performance evidence where available | Test Build 3's profile output is in the run's `engine-tests-*` artifacts; **DSP-Lab cannot read them**: the artifact storage host is refused by this workspace's network settings (checked once, not retried). The product's report quotes only NEW-030 holds and section P. Request in handover R16 part 5 (s6) | gap (limitation, not a defect) |
| Documented sample-rate and buffer-size limitations | s5 below; the native 44.1–192 kHz and small-buffer matrix is still not measured at Test Build 3 | open |

## 2. Offline STOP with reverb and delay (ROUND_16.md s10; R3-TB3)

**Question.** Does STOP keep the intentional reverb and delay tails, today and with the experimental STOP release
study, and what does the release change?

**Method.** `scripts/product/twisted_tracker/pb008_r16_stop_effects.py` drives the production `Player` (mixer, the
product's ready-made returns A = reverb and B = delay, master chain) through `scenario_render`, built against the
read-only product at the Test Build 3 source (`cmake -S scripts/product/twisted_tracker -DR=<product> -DTAIL_STUDY=ON`;
binary SHA-256 `fad8e1d5…098e`, gcc 13.3.0). New driver option `TT_SENDS` sets post-fader sends; nothing else in the
mixer changes. CLEAN model, 48 kHz, 2 tracks: a looped 220/660 Hz tone held through STOP, and a 30 ms-decay noise hit
on every line. STOP at sample 70 357 (between ticks). Send sets: dry (0), reverb (0.6), delay (0.6), both. Studies:
off (today), `TT_STOPREL` 2 ms and 3 ms (heritage off). Record `results/twisted_tracker_r16/stop_effects_r16_cp3.json`.
Analysis tests PB008-SFX-01..03.

| Sends | Study | Energy after STOP, 0–5 / 5–50 / 50–500 / 500–2000 / 2000–4000 ms | vs today (dB, same windows) | Decay to −60 dB |
|---|---|---|---|---|
| dry | off | 0 / 0 / 0 / 0 / 0 | — | immediate (hard cut) |
| dry | 2 ms | 0.95 / 9e-12 / 9e-11 / 3e-10 / 4e-10 | — | 10 ms |
| dry | 3 ms | 1.53 / 0 / 0 / 0 / 0 | — | 10 ms |
| reverb | off | 4.57 / 40.3 / 240 / 2.22 / 3.1e-5 | — | 1780 ms |
| reverb | 2 / 3 ms | 6.14–6.21 / 40.3 / 241–242 / 2.22–2.23 / 3.1e-5 | +1.3 / 0.00 / ≤ 0.03 / ≤ 0.01 / ≤ 0.02 | 1780 ms |
| delay | off | 2.27 / 17.7 / 100 / 1.32 / 1.8e-6 | — | 1440 ms |
| delay | 2 / 3 ms | 4.23–4.74 / 17.7 / 101 / 1.33 / 1.8e-6 | +2.7 to +3.2 / 0.00 / ≤ 0.03 / ≤ 0.03 / ≤ 0.03 | 1440 ms |
| both | off / 2 / 3 ms | 5.34–7.27 / 46.9 / 310–311 / 2.89–2.90 / 3.5e-5 | +1.3 / 0.00 / ≤ 0.02 / ≤ 0.01 / ≤ 0.02 | 1680–1770 ms |

**Findings (verified offline, this build, this material; no listening claim):**
- **Intentional tails are kept.** With any send, the returns go on sounding for seconds after STOP while the dry
  render is silent; reverb and delay decay to −60 dB (relative to the 50 ms before STOP) in 1.4–1.8 s. `Player::stop`
  closes the throws and leaves the returns ringing (its code comment and `mixerEngine.endThrows`), as the renders show.
- **The release changes only the first 5 ms.** Against today, the 2 and 3 ms releases add 1.3–3.2 dB of energy in the
  first 5 ms (the dry note fading instead of stopping, and what it feeds the returns); every later window is within
  0.03 dB. The "both" decay figure moves by one 10 ms step (1680 → 1770 ms at 3 ms) where the energy windows differ
  by ≤ 0.02 dB: a threshold crossing, not a different tail.
- **Today's dry STOP is a hard cut** (exact zeros from the STOP sample).
- **A residue after the 2 ms release (observation; cause unknown).** With the 2 ms release the dry output does not
  return to exact zero: about −144 dBFS RMS from 5 ms to at least 4 s. With 3 ms it is exactly zero. Far below
  audibility and below 16-bit resolution; recorded for the product's next STOP study, not a defect claim.
- **Host block size makes no difference.** Chunks of 1–512 samples from a fixed sequence (`TT_BLOCKRND`) give
  bit-identical output for today and the 3 ms release with both effects.
- **Heritage protection holds with effects.** A1200 and S950 renders with both sends are bit-identical with the
  study off, 2 ms and 3 ms (heritage flag off).

**Limitations.** Offline, one Linux machine, 48 kHz only, CLEAN default returns at their factory settings, two
synthetic sounds, post-fader sends only; native timing is not measured here (s5). Release length is not decided
(0.5 / 2 / 3 ms; owner listening, L-items).

## 3. PF-007 code 42: load and save paths (ROUND_16.md s12; R3-TB3)

PF-007 is not implemented in the product (Test Build 3 report s6). This is the path validation the implementation
must satisfy, re-verified by reading the product at `1a391ea`:

| Path | Today | Required (spec R15 s6–s7, C6, OWNER-031 P2) | Label |
|---|---|---|---|
| Song parser `readSongLimited` (all song loads go through it: file open `SongFile.cpp:1460`, instrument file `:654`, autosave restore `AutosaveFile.h:94`, plug-in state `PluginProcessor.cpp:939`) | one parser | the v40 range raised in one place reaches every entry point | verified |
| Cell loader, tracks 1–8 (`SongFile.cpp:811–812`) | code ≥ 42 → 0, **parameter kept** | v40: 42 kept; v≤39: 42 cannot occur, a crafted one is set inert (cmd 0, param 0), never played as `0xy` arpeggio | verified |
| Cell loader, tracks 9–16 (`SongFile.cpp:1352–1353`) | code ≥ 42 → 0, **parameter kept** | as above | verified |
| Table rows (`SongFile.cpp:1417–1418`) | code ≥ 42 → 0 and parameter 0 | as above (tables cannot hold a re-coded cell today, but a crafted file can) | verified |
| Phrases | reference blocks; no cells of their own (`SongFile.cpp:1212–1228`) | none | verified |
| Writer `writeSong` (save, autosave, plug-in state, instrument file) | writes cells as stored | v40 only when a fade or code 42 is present; one-time `(v39 backup).prv` before the first v40 overwrite | verified (single writer); v40 and the backup approved by the owner (OWNER-031 P2), not implemented |
| SAVE MOD `saveMOD` (`ModuleIO.cpp:524, 570`) | every command > 15 dropped, **one** generic warning | code 42 written back as the legacy `E3x` / `EFx` with its parameter; fades left out and counted separately (two counts, two meanings) | verified (today); required by P2 |
| MOD and MED import (`loadMOD`, `loadMED`) | map module effects to the product's commands; unknown ones are flagged, not stored as 42 | unchanged; imported E3x / EFx stay E3x / EFx until the gate opens | inferred (part of the MED mapping read; MOD by the spec) |
| Copy, paste, undo | in-memory `Cell` copies; no system-clipboard path for cells (clipboard used only by notes and help text) | 42 survives unchanged | verified |

Regression set for the product (spec s7 item 7, restated per path): write and read code 42 in each of the three
cell loaders through each of the four entry points; a crafted v39 file with 42 in each loader; SAVE MOD of a song with
`~E3x` / `~EFx` and with typed fades (two counts); the 152 heritage renders, a MOD with E3x / EFx and a v39 song with
E3x / EFx bit-identical before and after.

## 4. Browser retirement and reclamation requirements (R3-TB3; product request P-4)

Read in `PluginProcessor.cpp:355–500` (audition study, off unless `auditionReleaseMs > 0`): a fading audition reads a
`PreviewAudio` buffer that the 5-entry retire list keeps; kept buffers are freed only when the next preview action
runs (`reclaimPreviewBuffers()` exists but nothing calls it, verified); frees happen on the message thread after the
lock (verified).

| # | Requirement | Test |
|---|---|---|
| BR-1 | Reclamation without a user action: the editor's existing timer calls `reclaimPreviewBuffers()` | a fade ends, no further preview action: the kept buffer is freed within two timer ticks |
| BR-2 | Bounded: at most `kPreviewRetire` (5) entries; their bytes reported (float buffers: a 60 s stereo 44.1 kHz preview is 21 MB) | Diagnostics shows kept count, peak and bytes |
| BR-3 | Never freed under the render lock | lock profile: 0 frees inside the lock on every preview path |
| BR-4 | Never allocated or freed on the audio thread | allocation hook over an audition soak: 0 |
| BR-5 | List full: the fallback (fades cut) is counted (`auditionRetireFallbacks`) and visible in Diagnostics | forced full list: count matches |
| BR-6 | Shutdown and song replacement free every kept buffer | LeakSanitizer over load / close cycles with auditions sounding |
| BR-7 | Study off: behaviour and memory exactly as today | heritage 152 and the GUI suite unchanged |
| BR-8 | At PR-AUD-001 stage D the four preview fade slots join the end-of-block snapshot (O-4), so preview buffers follow O-5 like sample data | the stage D gate covers previews |

## 5. Native performance measurement specification (R3-TB3; CP1 direction s2)

Performance measurements are kept apart from acceptance: no pass threshold is set here, and no universal real-time
claim is made.

| Item | Specification |
|---|---|
| Platforms | macOS ARM64 and Windows x64. GitHub-hosted runners give **CI-runner evidence** (shared, virtualised); the owner's machines only with explicit authorisation (Music Production Protection), never by default |
| Build | Release, the shipped flags; sanitizer builds never timed (AGENTS rule 7) |
| Sample rates × buffers | 44.1, 48, 96, 192 kHz × 32, 64, 128, 256, 512 samples (1024 where the device allows) |
| Scenarios | S1 idle song; S2 32 slots, dense retrigger (mass retrigger), every study off (production); S3 the Test Build 3 test-only candidate on (tail study with `skipUnsounded`); S4 S2 with reverb, delay and the limiter; S5 STOP and restart storm; S6 instrument replacement every 100 ms while playing (PR-AUD-001 stage gates) |
| Per cell | ≥ 60 s or ≥ 30 runs after a 5 s warm-up; per-block render time as a fraction of the block's duration: median, p95, p99, max; missed deadlines (render > block); host-reported underruns where the device API gives them; voices and tails peak; tails cut, stolen, shortened; resident memory and peak |
| Environment record | CPU model, core count, OS build, compiler, JUCE version, timer resolution, commit, build run; the record's SHA-256 |
| Output | one CSV row per cell plus a JSON record; committed by the product as evidence (as Test Build 2's profile files were) so DSP-Lab can read it |
| Analysis (DSP-Lab) | headroom = 1 − p99; worst-case cells listed; comparison with DSP-Lab's offline costs labelled by build |

**Limitations to document with every result:** buffer sizes below 32 and rates above 192 kHz untested; CI runners
are not the owner's hardware; device-driver behaviour (ASIO, Core Audio) is outside an offline harness; the native
192 kHz and small-buffer cells remain **unmeasured** at Test Build 3.

## 6. Guard comparisons

None run. No new question needs new evidence: the guard choice (quarter cap or none under 4 G; 1 or 2 ms) waits on
owner listening (L3), and round 14's table and round 13's 1e-5 check are definitional questions already answered.

## 7. What changed since handover R16 part 4 (for part 5)

The offline STOP-with-effects result (s2) and its residue observation; the PF-007 path table (s3); BR-1…BR-8 (s4);
the native measurement specification (s5); the request to commit Test Build 3's profile output (s1).
