# OctaMED / PF-023: UADE reference-generation plan (round 16, TASK.md s6; ROUND_16.md s13)

**A plan only.** Nothing was installed, built or downloaded for it, and no host was contacted except a web search for
the facts below. UADE is not built until the owner authorises P6. C7 (reviewer, conditional) accepts the source-level
OctaMED findings within their scope and allows **no claim of hardware equivalence**. The Amiga (A500, A1200, A4000),
Akai and 8CH GRIT implementations are untouched by this plan.

## 1. Source and provenance

- **UADE.**
  - The upstream site (`zakalwe.fi/uade`) lists 3.05 (2024-10-06) as the latest release, after 3.04 (2024-09-28) and
    3.03 (2023-09-08). It describes UADE as licensed under the GNU GPL.
  - Development is on GitLab (`gitlab.com/uade-music-player/uade`).
  - **Pin:** release 3.05, at its upstream tag or the published tarball. The SHA-256 of the exact archive is recorded
    before the build and compared with any hash upstream publishes.
  - A 2018 GitHub snapshot (`dv1/uade`, read in round 15) is **not** used. It predates 3.x and its provenance is a
    mirror.
- **bencode-tools (`bencodetools`).** UADE 3.x needs it. Distribution packages also list it as a UADE dependency,
  beside `libao` and `fuse2`.
  - **Pin:** the commit or release that the UADE 3.05 build instructions name, recorded with its SHA-256.
  - `libao` (audio-device output) and `fuse2` (`uadefs`) are **not needed**: rendering goes to a file only (section 4).
- **Reachability.** Round 14 could not reach UADE's own host from this environment. Following the standing rule
  ("don't retry an archive, host or environment that refused access"), that host is not retried. The route, in order:
  1. GitLab, if this session's allowlist admits it (checked once, when authorised);
  2. otherwise **the owner attaches the two source archives**, and DSP-Lab checks them against the upstream hashes.

  Mirrors of unknown provenance are not used.

## 2. Licences

| Part | Licence (as published) | Consequence |
|---|---|---|
| UADE core and frontends | GNU GPL (v2 or later in distribution metadata) | used as a local tool; no UADE code enters DSP-Lab or Twisted Tracker; no binary is committed or distributed |
| Eagleplayers under `players/` (among them `MED` and `Octa-MED`) | third-party; distributions list UADE as "GPLv2+ and Distributable", and RPM Fusion carries it in its non-free repository | each player file's own terms are read and recorded before use. Nothing from `players/` is copied into either repository |
| Test material (section 4) | DSP-Lab's own songs, written for this purpose | committed with their renders; no third-party song or sample is used or committed |
| Reference renders | DSP-Lab's output from its own songs | committed as evidence with hashes (force-added WAV, checked through the API, silence at both ends, as the listening-file rule requires) |

## 3. Build (isolated, reproducible)

- **Where:** this cloud session workspace only. **Never the owner's Mac or PC.** No configuration of the owner's
  machines and no self-hosted runner. Music Production Protection is unaffected, because nothing runs locally.
- **How:**
  - out-of-tree builds into a scratch prefix (`--prefix=/tmp/uade-ref`), never a system install;
  - the compiler and flags recorded (`gcc --version`, `uname -a`);
  - the build log and the SHA-256 of `uadecore`, `uade123` and each player used kept as evidence.
- **Size and time (estimate, to be measured):** sources about 5 MB, a build tree under 100 MB, a few CPU minutes.
  Renders of the test songs take seconds each.

## 4. Does UADE really execute OctaMED Standard and HQ playback? (determine, never assume)

Emulator support for the format does not show that the right replay code runs. Before any render is used as a
reference:
1. **Which player.** Record the player UADE selects for each file (`uade123` reports it) and that player's version
   string. Expect the `Octa-MED` / `MED` Eagleplayer. Round 14 and round 15 noted that the 7.0 player is what UADE
   uses (`OCTAMED_PF023_R15.md` s1).
2. **Which mode.** Standard (4 Amiga channels) and HQ / 5–8-channel software mixing are different code paths in
   OctaMED. For each, DSP-Lab writes **discriminating songs**, whose expected output differs measurably between:
   - the 4-channel path and the mixed 8-channel path;
   - volume handling A and volume handling B;
   - the halving-rounding variants;
   - PAL and NTSC timing;
   - split-track slides.

   The predictions come from DSP-Lab's PF-023 models, written before rendering.
3. **Pass condition (preregistered with the songs).** A mode counts as exercised only if UADE's output changes as that
   mode's flag in the song header predicts. If two flags give identical output where the models predict a difference,
   UADE does **not** exercise that path. This is recorded as a negative finding, never as agreement.
4. **Hardware.** Hardware recordings, if the owner has them, remain the stronger reference. Without them, C7's
   restriction stands: no hardware-equivalence claim.

## 5. Reproducible reference rendering

- `uade123` writes to a file (its file-output option, confirmed from `--help` at build time).
- Emulated filter off, no headphone effect, and a fixed output frequency (48 kHz; the highest the build supports is
  also recorded).
- Every command line is recorded, and each render is done twice. The two must be byte-identical. If they are not, the
  non-determinism is investigated and recorded.

## 6. Comparison methodology (preregistered before any render is examined)

- Time alignment by cross-correlation of the first note.
- Level matching by one gain from a held-out calibration segment.
- Per song and per model (volume A, volume B, PAL, NTSC):
  - the residual's peak and RMS;
  - spectral differences per band;
  - the event timing (onset sample of each note);
  - the step at every slide.
- **Heritage profile P2 (`TWISTED_TRACKER_ENGINE_PROFILES_R16.md`, C16):**
  - Characterisation, not correction. A difference is reported as a difference.
  - No transparent threshold is applied to an Amiga model.
  - A model is called "consistent with UADE's player" only within the stated tolerance, which is set from UADE's own
    run-to-run and alignment uncertainty.

## 7. What is needed to start

- **P6 (owner):** authorise this build here, or attach UADE 3.05 and bencode-tools sources, or neither.
- **L5 (owner listening):** pursue an authentic option at all. If dropped, this plan is shelved.
- **No integration until validated and approved.** A validated model would later become selectable in Twisted
  Tracker's AUDIO dropdown, beside, not instead of, the existing models.
