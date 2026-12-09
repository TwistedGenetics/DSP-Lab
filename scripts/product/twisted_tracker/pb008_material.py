"""PB-008 round 12: musical test material and listening sets (all SYNTHETIC substitutes: no licensed real samples
were available to DSP-Lab; every name below says what it stands in for). 16-bit mono at RATE; C-3 plays as recorded.

Every material that is meant to end cleanly is faded to exactly zero at its end; SUBNZ and the break chops are
meant to end / be cut away from zero and say so.
"""
from __future__ import annotations
import numpy as np

RATE = 32000


def _fade_out(x, n):
    x = x.copy(); x[-n:] *= 0.5 + 0.5 * np.cos(np.pi * np.arange(n) / n); x[-1] = 0.0
    return x


def _fade_in(x, n):
    x = x.copy(); x[:n] *= 0.5 - 0.5 * np.cos(np.pi * np.arange(n) / n); x[0] = 0.0
    return x


def _noise(rng, n, hp=0.0):
    v = rng.standard_normal(n)
    return v - hp * np.concatenate(([0.0], v[:-1])) if hp else v


def materials():
    rng = np.random.default_rng(2026120912)
    t = lambda sec: np.arange(int(sec * RATE)) / RATE
    m = {}
    # sustained sub bass, 55 Hz (A), 2.4 s, ends at zero
    tt = t(2.4); m["SUB"] = _fade_out(_fade_in(np.sin(2 * np.pi * 55 * tt), 160), 2400)
    # the same sub ending AWAY from zero: stops at a crest, no fade (a badly trimmed sample)
    n = int(round((40 + 0.25) * RATE / 55)); m["SUBNZ"] = _fade_in(np.sin(2 * np.pi * 55 * np.arange(n) / RATE), 160)
    # bright sustained bass (reese-like: two detuned saws, low-passed by harmonic roll-off)
    tt = t(2.4); h = sum((np.sin(2 * np.pi * 55 * k * tt) + np.sin(2 * np.pi * 55.6 * k * tt + 0.7 * k)) / k ** 1.2 for k in range(1, 20))
    m["REESE"] = _fade_out(_fade_in(h, 160), 2400)
    # 808-style kick: long decay, 0.9 s
    tt = t(0.9); f = 46 + 90 * np.exp(-tt / 0.02); m["K808"] = _fade_out(np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-tt / 0.28), 1600)
    # 909-style kick: 0.3 s, clicky
    tt = t(0.3); f = 52 + 220 * np.exp(-tt / 0.012); x = np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-tt / 0.09)
    k = int(0.003 * RATE); x[:k] += 0.35 * _noise(rng, k, 0.5) * np.linspace(1, 0, k); m["K909"] = _fade_out(x, 800)
    # acoustic-style kick: beater noise and a 70 Hz body, 0.35 s
    tt = t(0.35); x = np.sin(2 * np.pi * (70 * tt + 0.6 * (1 - np.exp(-tt / 0.01)))) * np.exp(-tt / 0.08)
    k = int(0.012 * RATE); x[:k] += 0.5 * _noise(rng, k, 0.3) * np.exp(-np.arange(k) / (0.003 * RATE)); m["KAC"] = _fade_out(x, 800)
    # acoustic-style snare: 185 and 330 Hz body, wires (noise), 0.3 s
    tt = t(0.3); x = (0.5 * np.sin(2 * np.pi * 185 * tt) + 0.3 * np.sin(2 * np.pi * 330 * tt)) * np.exp(-tt / 0.04) + 0.6 * _noise(rng, tt.size, 0.8) * np.exp(-tt / 0.07)
    m["SAC"] = _fade_out(x, 800)
    # sharp percussion (rim / clave): 1.8 kHz ping, 60 ms
    tt = t(0.06); m["RIM"] = _fade_out(np.sin(2 * np.pi * 1800 * tt) * np.exp(-tt / 0.008) + 0.3 * _noise(rng, tt.size, 0.9) * np.exp(-tt / 0.002), 200)
    # closed hat, 50 ms; ride / crash-like cymbal tail, 1.4 s
    tt = t(0.05); m["HAT"] = _fade_out(_noise(rng, tt.size, 0.95) * np.exp(-tt / 0.01), 200)
    tt = t(1.4); cym = sum(np.sin(2 * np.pi * fr * tt + ph) for fr, ph in zip((3100, 4270, 5330, 6710, 8120, 9650), rng.uniform(0, 6, 6)))
    m["CYM"] = _fade_out((0.35 * cym / 6 + 0.65 * _noise(rng, tt.size, 0.9)) * np.exp(-tt / 0.35), 3200)
    # amen-style break at 170 BPM, two bars, with a ride whose tail runs across the slices (synthetic)
    step = 60.0 / 170 / 4; bar = "K.K.S..S.SK.S..S" + "K.K.S..S.SKKS.S."
    br = np.zeros(int((len(bar) * step + 0.6) * RATE))

    def put(x, at, g=1.0):
        i = int(round(at * RATE)); n2 = min(x.size, br.size - i); br[i: i + n2] += g * x[:n2]
    peak = lambda x: x / np.max(np.abs(x))
    for i, c in enumerate(bar):
        if c == "K": put(peak(m["KAC"]), i * step, 1.0)
        if c == "S": put(peak(m["SAC"]), i * step, 0.9 if i % 16 in (4, 12) else 0.45)
        if i % 2 == 0: put(peak(m["CYM"]), i * step, 0.22)
        else: put(peak(m["HAT"]), i * step, 0.2)
    m["BREAK"] = _fade_out(br, 3200)
    # chops of it: each plays from its slice start to the END of the break (so a later chop cuts a sounding one)
    for s in range(8):
        m[f"CHOP{s + 1}"] = _fade_in(br[int(round(s * 2 * step * RATE)):], 8)
        m[f"CHOP{s + 1}"][-3200:] *= 0.5 + 0.5 * np.cos(np.pi * np.arange(3200) / 3200); m[f"CHOP{s + 1}"][-1] = 0
    # one-shots and chops start at exactly zero with a 0.25 ms rise (as a trimmed recording or a slicer's micro-fade
    # gives), so that what is heard at a note start is the OUTGOING sound's ending and not the new sample's own edge;
    # the chops still start inside the ride's tail
    for k2 in ("K808", "K909", "KAC", "SAC", "RIM", "HAT", "CYM", "BREAK"):
        m[k2] = _fade_in(m[k2], 8)
    out = {}
    for k2, x in m.items():
        out[k2] = np.round(0.8 * x / np.max(np.abs(x)) * 32767).astype("<i2")
    return out


NAMES = ["SUB", "SUBNZ", "REESE", "K808", "K909", "KAC", "SAC", "RIM", "HAT", "CYM", "BREAK"] + [f"CHOP{i}" for i in range(1, 9)]
STANDS_FOR = {"SUB": "sustained sub bass (55 Hz sine)", "SUBNZ": "the sub trimmed so that it ends away from zero", "REESE": "bright sustained bass (detuned saws)",
              "K808": "808-style long-decay kick", "K909": "909-style kick", "KAC": "acoustic-style kick", "SAC": "acoustic-style snare",
              "RIM": "sharp percussion", "HAT": "closed hat", "CYM": "cymbal with a 1.4 s tail", "BREAK": "amen-style break at 170 BPM with ride tails",
              "CHOP1..8": "eighth-note chops of the break, each playing through to the end of the break"}


def sets():
    """name -> (tempo, speed, seconds, events, description). Events: ('p', line, track, instrument, note) pattern
    note; ('x', line, track) note off; ('j', seconds, note, instrument) key down; ('o', seconds, note) key up."""
    s = {}
    # A: isolated terminations, at least 1 s of silence after each
    s["A_termination"] = (125, 6, 14.0, [("p", 2, 0, "SUB", 37), ("p", 32, 0, "K808", 37), ("p", 48, 0, "CYM", 37), ("p", 68, 0, "SUBNZ", 37),
                                         ("p", 86, 0, "SUB", 37), ("x", 92, 0), ("p", 102, 0, "REESE", 37), ("x", 108, 0)],
                          "one track: sub (ends at zero) at 0.2 s; 808 kick 3.8 s; cymbal 5.8 s; sub that ENDS AWAY FROM ZERO 8.2 s (its own end is at about 8.9 s); "
                          "sub stopped by a note-off 10.3 s (off at 11.0 s); bright bass stopped by a note-off 12.2 s (off at 13.0 s)")
    # B: bass retriggering on one track: pitches, phases, slow spacing, overlapping legato
    ev = []; notes = [37, 37, 40, 37, 44, 42, 37, 32, 37, 39, 37, 37, 34, 37, 37, 30]
    lines = [2, 10, 18, 25, 33, 40, 48, 55, 60, 64, 67, 71, 78, 86, 93, 100]
    for ln, nt in zip(lines, notes): ev.append(("p", ln, 0, "SUB", nt))
    s["B_bass_retrigger"] = (125, 6, 16.0, ev, "one track: a sustained sub played 16 times, each note cutting the one before (different pitches, different points "
                             "in the wave; closer together from 7 s to 8.6 s). Every note start after the first is a place to listen")
    # C: drums on one track: long 808 cut by itself, 909, acoustic kit, rim, repeats and rolls
    ev = [("p", 2, 0, "K808", 37), ("p", 8, 0, "K808", 37), ("p", 12, 0, "K808", 37), ("p", 15, 0, "K808", 35), ("p", 17, 0, "K808", 37),
          ("p", 26, 0, "K909", 37), ("p", 30, 0, "K909", 37), ("p", 32, 0, "K909", 37), ("p", 33, 0, "K909", 37), ("p", 34, 0, "K909", 37), ("p", 35, 0, "K909", 37),
          ("p", 44, 0, "KAC", 37), ("p", 48, 0, "SAC", 37), ("p", 50, 0, "KAC", 37), ("p", 52, 0, "KAC", 37), ("p", 56, 0, "SAC", 37), ("p", 58, 0, "RIM", 37),
          ("p", 59, 0, "RIM", 37), ("p", 60, 0, "SAC", 37), ("p", 61, 0, "SAC", 37), ("p", 62, 0, "SAC", 37), ("p", 63, 0, "SAC", 37), ("p", 64, 0, "CYM", 37),
          ("p", 72, 0, "K808", 37), ("p", 74, 0, "CYM", 37), ("p", 78, 0, "K808", 37), ("p", 80, 0, "SAC", 37)]
    s["C_drums"] = (125, 6, 12.0, ev, "one track: 808 kicks cutting their own long tails (0.2 to 2.4 s); 909 kicks and a roll (3.1 to 4.4 s); acoustic kick, snare, rim and "
                    "a snare roll (5.3 to 7.7 s); cymbal cut by a kick, kick cut by a cymbal (7.7 to 10 s)")
    # D: jungle at 170 BPM, speed 3 (a line is a 32nd): chops on track 1, sub on track 2
    ev = []; pat = [1, 0, 0, 0, 2, 0, 0, 0, 3, 0, 0, 0, 2, 0, 3, 0, 5, 0, 0, 0, 6, 0, 2, 0, 3, 0, 3, 3, 7, 0, 8, 0,
                    1, 0, 0, 0, 2, 0, 0, 0, 3, 0, 3, 0, 2, 0, 0, 0, 5, 0, 6, 0, 3, 0, 0, 0, 3, 3, 3, 3, 7, 0, 2, 0]
    for rep in range(2):          # (the block repeats after 256 lines = 11.3 s at this tempo: everything must end before it)
        for i, c in enumerate(pat):
            if c: ev.append(("p", 4 + rep * 64 + i, 0, f"CHOP{c}", 37))
        for ln, nt in ((0, 37), (24, 37), (32, 40), (44, 37), (56, 35)):
            ev.append(("p", 4 + rep * 64 + ln, 1, "SUB", nt))
    s["D_jungle_170"] = (170, 3, 9.6, ev, "two tracks at 170 BPM: chopped amen-style break on one (every chop cuts the one before, some retriggered as rolls), "
                         "sub bass line on the other (each bass note cuts the one before)")
    # E1: keyboard audition (envelope off): slow notes and releases, then rapid retriggering
    ev = []
    for k, (t0, nt, hold) in enumerate([(0.3, 37, 0.7), (1.8, 40, 0.5), (3.1, 37, 0.25), (4.2, 32, 0.9)]):
        ev += [("j", t0, nt, "SUB"), ("o", t0 + hold, nt)]
    for k in range(10):
        ev += [("j", 6.0 + 0.11 * k, 37 + (k % 3), "REESE"), ("o", 6.0 + 0.11 * k + 0.09, 37 + (k % 3))]
    ev += [("j", 8.0, 37, "K808"), ("o", 8.25, 37), ("j", 9.0, 37, "CYM"), ("o", 9.3, 37)]
    for k in range(6):          # six held keys: four key voices, so the fifth and sixth take over sounding voices
        ev.append(("j", 10.2 + 0.3 * k, 37 + 2 * k, "SUB", 24))   # velocity 24: four together stay below the safety limiter
    ev += [("o", 12.4, 37 + 2 * k) for k in range(6)]
    s["E1_keyboard_audition"] = (125, 6, 13.2, ev, "keys, nothing playing, envelope off: four sub notes released at 1.0, 2.3, 3.35 and 5.1 s; ten quick bright-bass "
                                 "notes 6.0 to 7.1 s; an 808 kick released early at 8.25 s; a cymbal released early at 9.3 s; six held sub keys from 10.2 s (the fifth, at 11.4 s, "
                                 "and the sixth, at 11.7 s, take over a sounding key voice), all released at 12.4 s. Listen at each release and at 11.4 and 11.7 s")
    # F (measurement only, not for listening): a release much longer than any candidate (30 ms) on a roll every line at
    # 255 BPM, speed 1 (9.8 ms a line), so that a third note arrives while two tails still sound: tail take-over
    s["F_forced_interruption"] = (255, 1, 1.0, [("p", 4 + k, 0, "SUB", 37) for k in range(24)],
                                  "measurement only: 24 notes 9.8 ms apart on one track")
    return s
