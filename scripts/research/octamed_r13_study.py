"""Round 13 (TASK.md section 6): an OctaMED-authentic split-channel model (octamed_split_model.py, EXPERIMENTAL)
against Twisted Tracker's 8CH GRIT and A500 model (product read only; DSP-Lab driver scenario_render).

E1  quantisation error against level. Signal-to-error ratio (SER, dB) of one sound on track 1 (Paula channel 0,
    split in 5-8 channel modes), its partner track 5 silent or playing, at volumes 64, 32, 16 and 8:
      model    error = the model with 8-bit samples, halving and the 8-bit pair sum, minus the same path in floating
               point (so only quantisation is counted; the mixing-rate staircase is in both)
      product  error = A500 with 8-BIT and 8CH GRIT, minus A500 16-bit without GRIT (the same output filter in both);
               also A500 8-BIT without GRIT
E2  the mixing rate (model only): the split path at 15 768 Hz (standard) and 28 867 Hz (HQ), and the DMA path, in
    floating point, against an ideal band-limited resampling of the sample to 48 kHz: error re signal (dB), and the
    error above 8 kHz re signal
E3  a four-track song: the product applies GRIT whatever the track count; OctaMED's 4-channel mode mixes nothing.

Material (16 kHz, 8-bit as an Amiga would hold it): a 55 Hz sub, the real CC0 808 kick, snare and a 1 s stretch of
the breakbeat (Sonic Pi's bundled samples; local only, never committed), and the sub at -30 dB in the sample itself.

Usage: octamed_r13_study.py <scenario_render> <real sample dir> <work dir> <out json>
"""
from __future__ import annotations
import json, os, subprocess, sys
import numpy as np
from scipy.signal import resample_poly

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import octamed_split_model as M  # noqa: E402

RATE = 16000
SECS = 1.0


def materials(real_dir):
    t = np.arange(int(RATE * SECS)) / RATE
    m = {"sub55": 0.9 * np.sin(2 * np.pi * 55 * t), "sub55_minus30dB": 0.9 * 10 ** (-30 / 20) * np.sin(2 * np.pi * 55 * t)}
    for n in ("bd_808", "drum_snare_hard", "loop_breakbeat"):
        x = np.fromfile(os.path.join(real_dir, n + ".f32"), dtype="<f4").astype(np.float64)
        x = resample_poly(x, 1, 3)[: int(RATE * SECS)]               # 48 kHz -> 16 kHz
        m[n] = 0.9 * x / np.max(np.abs(x))
    return m


def ser(sig, err):
    return float(10 * np.log10(np.sum(sig ** 2) / max(np.sum(err ** 2), 1e-30)))


def product(binary, work, mats, name, partner, vol, eight, grit, tracks):
    d = f"{work}/{name}_{partner}_{vol}_{eight}{grit}_{tracks}"
    os.makedirs(d, exist_ok=True)
    lines = []
    for k, (mn, s8) in enumerate(((name, mats[name]), (partner, mats.get(partner)))):
        if s8 is None:
            continue
        np.clip(np.round(s8 * 32767), -32768, 32767).astype("<i2").tofile(f"{d}/{k}.s16")   # 16-bit; 8-BIT rounds it
        lines.append(f"inst {k + 1} {d}/{k}.s16 {RATE}")
    ev = f"p:0:0:1:{vol}" + (f" p:0:4:2:{vol}" if partner in mats and tracks > 4 else "")
    lines.append(f"render R A500 {eight} {grit} 0 125 6 {tracks} {SECS} {ev}")
    open(d + "/s.txt", "w").write("\n".join(lines) + "\n")
    env = {**os.environ, "TT_RAW": "1"}
    for k in ("TT_TAIL", "TT_ZOH", "TT_SEP"):
        env.pop(k, None)
    subprocess.run([binary, d + "/s.txt", d, "48000"], check=True, env=env)
    return np.fromfile(f"{d}/R.f32", dtype="<f4").astype(np.float64)


def main(binary, real_dir, work, out_json):
    mats = materials(real_dir)
    out = {"E1": [], "E2": [], "E3": []}
    names = ["sub55", "sub55_minus30dB", "bd_808", "drum_snare_hard", "loop_breakbeat"]
    for name in names:
        for partner in (None, "loop_breakbeat" if name != "loop_breakbeat" else "sub55"):
            for vol in (64, 32, 16, 8):
                tr = {0: (mats[name], RATE, vol)}
                if partner:
                    tr[4] = (mats[partner], RATE, vol)
                row = {"material": name, "partner": partner, "volume": vol}
                for q in ("standard", "hq"):
                    Lq, Rq = M.render(tr, 8, q, seconds=SECS)
                    Lf, Rf = M.render(tr, 8, q, seconds=SECS, quantise=False)
                    row[f"model_{q}_ser_db"] = ser(Lf + Rf, (Lq + Rq) - (Lf + Rf))
                ref = product(binary, work, mats, name, partner, vol, 0, 0, 8)
                for eight, grit, key in ((1, 1, "product_8bit_grit"), (1, 0, "product_8bit_nogrit")):
                    x = product(binary, work, mats, name, partner, vol, eight, grit, 8)
                    row[f"{key}_ser_db"] = ser(ref, x - ref)
                out["E1"].append({k: (round(v, 2) if isinstance(v, float) else v) for k, v in row.items()})
        # E2: the mixing rate, floating point, one sound alone at C-3 (16 kHz) and an octave up (32 kHz)
        for up in (1, 2):
            s8 = mats[name]
            ideal = resample_poly(s8 * 127.0 / 128.0 / 2.0, 3, up)[: int(48000 * SECS / up)]   # played at RATE * up
            n = ideal.size
            row = {"material": name, "source_rate_hz": RATE * up}
            for path, mode, q in (("split_standard", 8, "standard"), ("split_hq", 8, "hq"), ("dma", 5, "standard")):
                tr = {0 if path != "dma" else 1: (s8, RATE * up, 64)}
                L, R = M.render(tr, mode, q, seconds=n / 48000, quantise=False)
                y = L + R
                k = min(y.size, n)
                # align: the model's zero-order hold delays by half a hold period; take the lag that fits best (+-40)
                lags = range(-40, 41)
                errs = [np.sum((np.roll(y[:k], -l) - ideal[:k])[100:-100] ** 2) for l in lags]
                l0 = list(lags)[int(np.argmin(errs))]
                e = (np.roll(y[:k], -l0) - ideal[:k])[100:-100]
                E = np.abs(np.fft.rfft(e)) ** 2; S = np.abs(np.fft.rfft(ideal[100:k - 100])) ** 2
                f = np.fft.rfftfreq(e.size, 1 / 48000)
                row[f"{path}_error_re_signal_db"] = round(float(10 * np.log10(E.sum() / S.sum())), 2)
                row[f"{path}_error_above_8k_re_signal_db"] = round(float(10 * np.log10(E[f > 8000].sum() / S.sum() + 1e-30)), 2)
            out["E2"].append(row)
    # E3: four tracks
    for name in ("sub55", "loop_breakbeat"):
        for vol in (64, 16):
            ref = product(binary, work, mats, name, None, vol, 0, 0, 4)
            row = {"material": name, "volume": vol, "tracks": 4}
            for eight, grit, key in ((1, 1, "product_8bit_grit"), (1, 0, "product_8bit_nogrit")):
                x = product(binary, work, mats, name, None, vol, eight, grit, 4)
                row[f"{key}_ser_db"] = round(ser(ref, x - ref), 2)
            tr = {0: (mats[name], RATE, vol)}
            Lq, Rq = M.render(tr, 4, seconds=SECS); Lf, Rf = M.render(tr, 4, seconds=SECS, quantise=False)
            row["model_4ch_ser_db"] = round(ser(Lf + Rf, (Lq + Rq) - (Lf + Rf)), 2)
            out["E3"].append(row)
    json.dump(out, open(out_json, "w"), indent=1)
    for k in ("E1", "E2", "E3"):
        print(k)
        for r in out[k]:
            print(" ", r)


if __name__ == "__main__":
    main(*sys.argv[1:5])
