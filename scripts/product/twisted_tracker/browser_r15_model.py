"""PB-008 round 15 (TASK.md section 5): browser audition release, 3 ms against 5 ms, each with the SAME implementation.

An independent DSP-Lab reference model of the audition release (no product code is run): sample-accurate at 48 kHz,
raised-cosine fades (Player::fadeGain's formula), driven by event streams. Two implementations, each at 3 and 5 ms:
  cp6       Twisted Tracker checkpoint 6's study (PaulaProcessor::releasePreviewNow): 2 release slots; when both are
            busy the fade nearest its end is CUT (a hard step of its remaining gain) and the slot reused
  improved  round 14's design (BROWSER_RELEASE_DESIGN_R14.md): 2 release slots; when both are busy the fade nearest
            its end moves to a 1 ms take-over slot and finishes from the gain it has (raised cosine x that gain); only if
            every take-over slot is busy too is one cut. Q take-over slots: 1 or 2. Plus checkpoint 6's skipUnsounded,
            proposed here for the audition too: an audition replaced at the sample it started leaves no fade
Event streams (the outgoing sound always sounding at full level when an event comes):
  switch every T ms for T = 0.5, 1, 2, 3, 5, 10 and 30 (rapid sample switching; keyboard repeat is 20-50 ms); 2 000 events
  a burst of N simultaneous preview events at one sample (N = 2..8: MIDI-to-browser notes on the audio thread)
  random: 5 000 events, exponential gaps with a 4 ms mean (stop, pause, restart, seek and switch all start one fade)
Measures:
  cuts                fades that ended on a hard step (cp6: a slot taken over; improved: take-over slots full)
  worst_cut_step_db   the largest such step, re the outgoing sound's level (0 dB = today's hard stop)
  max_renders         most fades sounding at once (cost: one interpolated read each a sample)
  max_overlap_gain    most summed fade gain at once (1.0 = one sound at full level; the new audition adds 1.0 on top)
  retire_entries      most buffers held for running fades plus the one playing: the retire list's size
  freed_while_read    a buffer freed while a fade still reads it (the model frees a buffer at the first message-thread
                      tick - each event, or a 30 ms UI timer - after no slot holds it; must be 0)
The new audition always starts at its event's sample at full level: no added latency, by construction in both.
Usage: browser_r15_model.py <out json>
"""
from __future__ import annotations
import json, sys
import numpy as np

SR = 48000


def rc(x):
    """remaining fraction x in (0, 1] -> raised-cosine gain"""
    return 0.5 - 0.5 * np.cos(np.pi * x)


class Fade:
    __slots__ = ("left", "length", "scale", "buf")

    def __init__(self, length, scale, buf):
        self.left, self.length, self.scale, self.buf = length, length, scale, buf

    def gain(self):
        return self.scale * rc(self.left / self.length) if self.left > 0 else 0.0


def simulate(design, R_ms, events, Q=2, timer_ms=30.0, skip_unsounded=False):
    """events: sorted sample times at which the playing audition is released (a new one starts at once)"""
    L = int(round(R_ms * SR / 1000))
    Lq = int(round(SR / 1000))
    rel, quick = [None, None], [None] * (Q if design == "improved" else 0)
    cuts, steps = 0, []
    max_r = max_g = 0.0
    playing = 0                          # buffer id of the audition playing
    started = -1                         # the sample it started at
    held_free = set()                    # buffers no longer playing, not yet freed (the retire list)
    freed = set()
    freed_read = 0
    max_retire = 1
    next_timer = int(timer_ms * SR / 1000)
    ev = list(events)
    t_end = (ev[-1] if ev else 0) + 4 * L + Lq + 10
    i = 0
    t = 0

    def readers():
        return {f.buf for f in rel + quick if f is not None and f.left > 0}

    def tick():                          # the message thread frees what no fade reads
        nonlocal held_free
        r = readers()
        for b in list(held_free):
            if b not in r:
                held_free.discard(b); freed.add(b)

    while t <= t_end:
        while i < len(ev) and ev[i] == t:
            # release the playing audition into a fade; the new one starts now. (skipUnsounded: an audition replaced
            # at the sample it started has not been heard: it leaves no fade)
            if skip_unsounded and started == t:
                held_free.add(playing); playing += 1; tick(); i += 1
                continue
            slot = next((k for k in range(2) if rel[k] is None or rel[k].left <= 0), None)
            if slot is None:
                k = min(range(2), key=lambda k: rel[k].left)
                old = rel[k]
                if design == "cp6":
                    cuts += 1; steps.append(old.gain())
                else:
                    q = next((j for j in range(len(quick)) if quick[j] is None or quick[j].left <= 0), None)
                    if q is None:
                        q = min(range(len(quick)), key=lambda j: quick[j].left)
                        cuts += 1; steps.append(quick[q].gain())
                    quick[q] = Fade(Lq, old.gain(), old.buf)
                slot = k
            rel[slot] = Fade(L, 1.0, playing)
            held_free.add(playing)
            playing += 1
            started = t
            tick()                          # (startPreview runs on the message thread)
            i += 1
        if t >= next_timer:
            tick(); next_timer += int(timer_ms * SR / 1000)
        live = [f for f in rel + quick if f is not None and f.left > 0]
        if not live:                     # nothing sounding: jump to the next event or timer tick
            nxt = min(ev[i] if i < len(ev) else t_end + 1, next_timer)
            if nxt > t + 1:
                t = nxt
                continue
        for f in live:
            if f.buf in freed:
                freed_read += 1
        max_r = max(max_r, len(live))
        max_g = max(max_g, sum(f.gain() for f in live))
        max_retire = max(max_retire, len(held_free) + 1)
        for f in live:
            f.left -= 1
        t += 1
    n = max(len(ev), 1)
    return {"events": len(ev), "cuts": cuts, "cuts_per_100": 100.0 * cuts / n,
            "worst_cut_step_db": float(20 * np.log10(max(steps))) if steps else None,
            "median_cut_step_db": float(20 * np.log10(np.median(steps))) if steps else None,
            "max_renders": int(max_r), "max_overlap_gain": float(max_g), "retire_entries": int(max_retire),
            "freed_while_read": freed_read}


def main(out_json):
    res = {"model": "DSP-Lab reference (independent of the product's code), 48 kHz", "rows": {}}
    designs = [("cp6", 2, False), ("improved", 1, True), ("improved", 2, True)]
    name = lambda d, Q, sk: d if d == "cp6" else f"{d}_q{Q}"
    for T in (0.5, 1, 2, 3, 5, 10, 30):
        evs = [int(round(k * T * SR / 1000)) + 100 for k in range(2000 if T <= 5 else 300)]
        for d, Q, sk in designs:
            for R in (3, 5):
                res["rows"][f"switch_{T}ms/{name(d, Q, sk)}/{R}ms"] = simulate(d, R, evs, Q, skip_unsounded=sk)
    for N in (2, 3, 4, 6, 8):
        evs = [100] * N
        for d, Q, sk in designs + [("improved", 2, False)]:
            for R in (3, 5):
                res["rows"][f"burst_{N}/{name(d, Q, sk)}{'' if sk or d == 'cp6' else '_noskip'}/{R}ms"] = simulate(d, R, sorted(evs), Q, skip_unsounded=sk)
    rng = np.random.default_rng(1515)
    gaps = np.maximum(1, np.round(rng.exponential(4.0, 5000) * SR / 1000)).astype(int)
    evs = list(np.cumsum(gaps) + 100)
    for d, Q, sk in designs:
        for R in (3, 5):
            res["rows"][f"random_4ms/{name(d, Q, sk)}/{R}ms"] = simulate(d, R, evs, Q, skip_unsounded=sk)
    with open(out_json, "w") as f:
        json.dump(res, f, indent=1)
    for k, v in res["rows"].items():
        print(f"{k:32s} cuts {v['cuts']:5d} ({v['cuts_per_100']:5.1f}%) worst step {v['worst_cut_step_db']} renders {v['max_renders']}"
              f" overlap {v['max_overlap_gain']:.2f} retire {v['retire_entries']} freed-while-read {v['freed_while_read']}")


if __name__ == "__main__":
    main(sys.argv[1])
