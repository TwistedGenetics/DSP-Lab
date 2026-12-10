# Product test 10: Twisted Tracker PB-008, round 16 (TASK.md s4 onward)

The product source was read only at `b3.1/checkpoint-7` (`7657b14`), whose engine equals checkpoint 6 and Test Build
2. The candidate is `round15_candidate.diff` applied to a scratch copy. No product build was requested. Nothing here is
approved, nothing is a default, and heritage behaviour is unchanged.

## 1. Song replacement with active release tails (s4)

**How a tail refers to its sample (verified, code reading).**
- A tail is a `Voice` copied into the tail pool. `Voice` has no pointer, reference or container field. It holds the
  instrument's index and a position.
- Every sample read goes through `song->instruments[index].data`, limited by that data's current size
  (`Player::renderVoice`).
- `std::array<Instrument, kMaxInstruments>` is fixed, so no index can leave it.

**Consequence (verified, code reading).** Checkpoint 6's defect plays the **new** song's data, inside that data's
bounds. It is wrong audio, not a read of freed memory.
- Both whole-song paths, `replaceSong` and `exchangeSong` (the latter used by whole-song undo), call `setSong` inside
  the SpinLock.
- The old song is freed by the caller after the lock is released.
- The candidate's `dropTails()` runs inside `setSong`, on the message thread under the lock. It clears two bit masks
  and resets fixed-size `Blep` arrays: no allocation and no destruction on any thread.

**Measurements (verified, product engine; `pb008_r16_song_replacement.py` →
`results/product/twisted_tracker/2026-12-10_pb008_round16/song_replacement.json`).**

In every case, a 55 Hz sample is retriggered on line 1, which makes a tail, and the project is loaded 1 ms later.
Figures are the peak output after the load, with the studies off, 400 ms tails, 2 ms tails with `skipUnsounded`, and
400 ms tails with the 3 ms STOP release (candidate only).

| New project at the load | Studies off (both builds) | Checkpoint 6, 400 ms / 2 ms | Candidate, every study |
|---|---|---|---|
| The other sample in every used instrument | 0 | 0.251 / 0.108 | **0.0** |
| An empty project | 0 | 0.208 / 0.109 | **0.0** |
| The used instruments missing | 0 | 0.208 / 0.109 | **0.0** |
| Every sample 64 frames, shorter than the tail's position | 0 | 0.206 / 0.108 | **0.0** |
| 16 instruments with data | 0 | 0.251 / 0.108 | **0.0** |
| Three loads within 64 samples | 0 | 0.207 / 0.108 | **0.0** |
| STOP 1 ms before the load | 0 | 0.251 / 0.108 | **0.0** (the STOP release is dropped at the load) |

**No stale state (verified).** In a second test, the new song is played 10 ms after the load. The candidate's output
from the load on is **bit-identical** whether or not a tail was sounding at the load. This holds for the other sample,
an empty project, shorter samples and more instruments, under all three studies. Checkpoint 6 differs by up to 0.251.

**Production unaffected (verified).** With every study off, the candidate is bit-identical to checkpoint 6 in all 16
renders. With 400 ms tails, it is bit-identical before the load.

**Regression tests:** LAB-PB008-R16-01 to 05 (`tests/analytic/test_product_pb008_r16_song_replacement.py`, 12
cases). With both driver builds, all 12 pass; without them, all 12 are skipped. R16-01 and R16-03 also require
checkpoint 6 to show the defect, so the tests are shown to catch it.

**Open item (verified behaviour; decision for the reviewer).** One instrument's data replaced in place, without
`setSong`, as these paths do:
- undo of an instrument step;
- the SynthPage, editor and MIDI-out instrument replacements;
- Akai receive;
- STRETCH restore and bake.

A tail of that instrument reads the new data, exactly as the production voice it continues does today (studies off:
0.251; 400 ms tail: 0.501; both builds identical). It is not a memory hazard, for the same reason as above. A 400 ms
creative fade lengthens the exposure to 400 ms. A `dropTailsOf(instrument)` at those call sites would follow
`setSong`'s rule and cost no allocation. It is **not implemented**, and it is listed for the reviewer (decision sheet
C14).

**PR-AUD-001.** `dropTails` needs no reclamation, because tails own nothing. If PR-AUD-001 later gives sample buffers
shared, deferred-reclaimed ownership, a tail could keep the old buffer and finish its fade instead of being dropped.
That would turn the load-time cut into a release. It is recorded as a possibility, not a proposal. Today the cut at a
load is no worse than production's hard cut.

**Product regression tests (to add to the product's own suite, test-only; specification in handover R16 s5).** These
cover the same five properties: silent after the load, rapid loads and STOP then load, history independence,
studies-off identity, and identity before the load.

**Limitations.**
- One driver: `scenario_render` reproduces `replaceSong`'s locked sequence. It does not reproduce the mixer or effects
  reset or the plug-in synth swap.
- No threads were run here. The lock argument is from code reading.
- The audio-thread "no allocation" claim is by code reading, not by an allocation hook.
