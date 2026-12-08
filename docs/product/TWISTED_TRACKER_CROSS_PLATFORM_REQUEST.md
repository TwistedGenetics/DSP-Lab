# Request to the Twisted Tracker build: native cross-platform render comparison (OWNER-026)

**For the product's development session, at its next scheduled CI build. Not urgent; no separate build is wanted.**
DSP-Lab cannot write to the product repository or reach that session. The owner passes this on when that build is due.

**Why.** DSP-Lab compares product renders with a retained reference using a tolerance of 1 × 10⁻⁵ (−100 dBFS). It is
provisional: its basis is compiler variants on Linux x64 (clang identical; fused multiply-add at most 1.2 × 10⁻⁶).
No macOS or Windows render has been measured (LIM-109). One run on each platform settles it.

**What to run** (inside the existing macOS and Windows CI jobs, after the engine library is built; Python with NumPy
and SciPy is needed, as for `tools/dsplab`):

```sh
# DSP-Lab checked out read-only at $LAB (branch development/m2-advanced); product source at $R (the job's checkout)
cmake -S $LAB/scripts/product/twisted_tracker -B tt -DCMAKE_BUILD_TYPE=Release -DR=$R
cmake --build tt --target drum_render player_render
tt/drum_render out/drums && tt/player_render out/player
python $LAB/scripts/product/twisted_tracker/reference.py compare \
    --ref $LAB/results/product/twisted_tracker/reference_4f3c585 \
    --drums out/drums --player out/player --tolerance 1e-5 --out cross_platform_<platform>.json
```

**What to keep.** The two small JSON files (one per platform), committed with the build's evidence or attached to
the run. No audio needs to move.

**How to read it.** The reference is the original behaviour (commit `4f3c5858`). With the drum correction in the
build, 86 re-hit renders differ by design; the other **224** (all single hits, the noise drums, all-notes-off, and
the sample renders under the five playback models) are unchanged source and carry the platform comparison. For those,
`max_abs_difference` per file is the measured platform effect.

**Notes.**
- The drivers add nothing to the product and change no file in it. They build the engine sources out of tree.
- On Windows the drivers need the same stack size the product's own tests use.
- If either platform exceeds 1 × 10⁻⁵ on an unchanged render, that is a finding to report, not a failure to fix:
  the tolerance is what is being measured.
- Heritage playback (Amiga, Akai, 8-bit) is only measured, never judged, by this comparison.
