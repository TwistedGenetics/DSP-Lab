"""M2.6 research verification: exact phase-accumulator arithmetic (frequency resolution, periodicity, drift).

Claims checked (docs/M2_6_IMPLEMENTATION_PLAN.md, R3 rows marked "Verified here"):

V-ACC-1  An N-bit integer phase accumulator with increment I realises exactly the rational frequency
         f_q = I fs / 2^N: sequential accumulation returns to its initial state after exactly
         P = 2^N / gcd(I, 2^N) samples with I / gcd(I, 2^N) wraps, and the phase after n samples is exactly
         (phi_0 + n I) mod 2^N (no drift). Checked by sequential simulation over full periods (N = 8, 12, 16) and
         over 2^20 samples at N = 32.
V-ACC-2  With round-to-nearest increments the tuning error is |f_q - f| <= fs / 2^(N+1); its size in cents over
         MIDI notes 0..127 (12-TET, A4 = 440 Hz) is tabulated exactly (50-digit decimal arithmetic) for N = 16, 24,
         32, 48 at fs = 44.1 and 48 kHz.
V-ACC-3  A wrapped floating-point accumulator (phi <- phi + inc; if phi >= 1: phi -= 1) has a deterministic,
         pitch-dependent mean frequency error. It is measured EXACTLY (rational tracking of the realised cycles) for
         float32 and float64 over 2^20 samples, separated into (a) increment quantisation and (b) accumulation
         rounding. An unwrapped float32 phase (no wrap) is measured as well: its phase error grows with time.

No estimation is involved: every number is exact arithmetic on the emulated register contents. The float emulation
relies on IEEE-754 binary32/binary64 round-to-nearest-even addition as performed by NumPy on this platform; the
wrap subtraction phi - 1 for phi in [1, 2) is exact (Sterbenz lemma).

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/phase_accumulator.py
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"  # forced: three agents share a 2-CPU machine

import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from decimal import Decimal, getcontext  # noqa: E402
from fractions import Fraction  # noqa: E402

import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import write_json  # noqa: E402

getcontext().prec = 60
LN2 = Decimal(2).ln()


def midi_hz(m: int, a4: int = 440) -> Decimal:
    return Decimal(a4) * (Decimal(2) ** (Decimal(m - 69) / Decimal(12)))


def cents_dec(num: Decimal, den: Decimal) -> Decimal:
    return Decimal(1200) * (num / den).ln() / LN2


def dec_of_frac(fr: Fraction) -> Decimal:
    return Decimal(fr.numerator) / Decimal(fr.denominator)


def frac_of_dec(d: Decimal) -> Fraction:
    return Fraction(d)  # exact conversion of the decimal value


def round_half_even(d: Decimal) -> int:
    return int(d.to_integral_value())  # context rounding is ROUND_HALF_EVEN


# ---------------------------------------------------------------- V-ACC-1: exact periodicity of integer accumulators
def integer_periodicity() -> dict:
    rows = []
    ok_all = True
    for nbits in (8, 12, 16):
        mod = 1 << nbits
        for inc in (1, 3, 6, 40, mod // 4, mod // 2 - 1, 1000 % mod, 12345 % mod):
            if inc == 0:
                continue
            g = math.gcd(inc, mod)
            period = mod // g
            acc = 17 % mod
            start = acc
            wraps = 0
            first_return = None
            for n in range(1, period + 1):
                acc += inc
                if acc >= mod:
                    acc -= mod
                    wraps += 1
                if acc == start and first_return is None:
                    first_return = n
            f_real = Fraction(wraps, period)  # cycles per sample
            ok = (first_return == period and wraps == inc // g and f_real == Fraction(inc, mod) and acc == start)
            ok_all &= ok
            rows.append({"bits": nbits, "increment": inc, "gcd": g, "period_samples": period,
                         "first_return_sample": first_return, "wraps": wraps,
                         "realised_cycles_per_sample": f_real, "equals_I_over_2^N": f_real == Fraction(inc, mod),
                         "ok": ok})
    # N = 32: sequential accumulation equals the closed form (phi0 + n I) mod 2^32 at every sample for 2^20 samples
    mod = 1 << 32
    inc = 39370534  # ~ 440 Hz at 48 kHz: round(440 * 2^32 / 48000)
    acc = 123456789
    phi0 = acc
    mism = 0
    wraps = 0
    for n in range(1, (1 << 20) + 1):
        acc += inc
        if acc >= mod:
            acc -= mod
            wraps += 1
        if (n & 0xFFF) == 0 and acc != (phi0 + n * inc) % mod:
            mism += 1
    final_ok = acc == (phi0 + (1 << 20) * inc) % mod and wraps == (phi0 + (1 << 20) * inc) // mod
    ok_all &= (mism == 0 and final_ok)
    return {"cases": rows, "n32_sequential_vs_closed_form": {"increment": inc, "samples": 1 << 20,
                                                                "checkpoint_mismatches": mism, "final_state_ok": final_ok,
                                                                "wraps": wraps},
            "all_ok": ok_all}


# ------------------------------------------------------------- V-ACC-2: tuning resolution of rounded increments
def tuning_tables() -> dict:
    out = []
    for fs in (48000, 44100):
        for nbits in (16, 24, 32, 48):
            mod = 1 << nbits
            worst = (Decimal(0), None)
            worst_piano = (Decimal(0), None)
            bound_viol = 0
            per_note = []
            for m in range(0, 128):
                f = midi_hz(m)
                inc = round_half_even(f * mod / fs)
                fq = Decimal(inc * fs) / Decimal(mod)
                c = cents_dec(fq, f)
                if abs(fq - f) > Decimal(fs) / Decimal(2 * mod):
                    bound_viol += 1
                if abs(c) > worst[0]:
                    worst = (abs(c), m)
                if 21 <= m <= 108 and abs(c) > worst_piano[0]:
                    worst_piano = (abs(c), m)
                if m in (0, 21, 33, 45, 57, 69, 81, 93, 105, 117, 127):
                    per_note.append({"midi": m, "f_hz": float(f), "increment": inc,
                                     "realised_hz": Fraction(inc * fs, mod), "error_cents": float(c)})
            df = Fraction(fs, mod)
            # cents bound at the lowest note from |f_q - f| <= fs/2^(N+1): 1200/ln2 * ln(1 + d/f) <= 1200/ln2 * d/f
            out.append({"fs_hz": fs, "bits": nbits, "resolution_hz": df,
                        "max_abs_error_cents_midi_0_127": float(worst[0]), "at_midi": worst[1],
                        "max_abs_error_cents_midi_21_108": float(worst_piano[0]), "at_midi_piano": worst_piano[1],
                        "half_step_bound_cents_at_midi_0": float(Decimal(1200) / LN2 * dec_of_frac(df / 2) / midi_hz(0)),
                        "bound_violations": bound_viol, "selected_notes": per_note})
            print(f"  fs={fs} N={nbits}: df={float(df):.3e} Hz, max |err| {float(worst[0]):.3e} cents (MIDI {worst[1]}),"
                  f" piano range {float(worst_piano[0]):.3e} cents; bound violations {bound_viol}")
    return {"rule": "increment = round_half_even(f * 2^N / fs); f = 440 * 2^((m - 69)/12), 60-digit decimal",
            "tables": out}


# --------------------------------------------------------------- V-ACC-3: floating-point accumulators, exact tracking
def float_accumulators() -> dict:
    fs = 48000
    # MIDI 21, 45, 69, 93 and 117 are A notes, and MIDI 0 and 60 are C notes, in each group exact powers of two apart:
    # their increments differ by exact binary scalings, so their unwrapped float32 errors coincide (binary scale
    # invariance). MIDI 76 and 127 are octave-related to no other note in the set.
    notes = (0, 21, 45, 60, 69, 76, 93, 117, 127)
    labels = [f"MIDI {m}" for m in notes] + ["LFO 1 Hz", "LFO 0.1 Hz", "LFO 0.01 Hz"]
    f_true = [midi_hz(m) for m in notes] + [Decimal(1), Decimal("0.1"), Decimal("0.01")]
    inc_true = [f / fs for f in f_true]  # Decimal, 60 digits
    # declared implementation model: inc = float32(float64(f) / float64(fs)) and inc = float64(f) / float64(fs)
    inc64 = np.array([float(f) / float(fs) for f in f_true], dtype=np.float64)
    inc32 = inc64.astype(np.float32)
    F = len(f_true)
    n_steps = 1 << 20
    checkpoints = {1 << k for k in range(10, 21, 2)} | {n_steps}
    p32 = np.zeros(F, dtype=np.float32)
    p64 = np.zeros(F, dtype=np.float64)
    u32 = np.zeros(F, dtype=np.float32)  # unwrapped float32 phase
    c32 = np.zeros(F, dtype=np.int64)
    c64 = np.zeros(F, dtype=np.int64)
    w32 = np.zeros(F, dtype=bool)
    w64 = np.zeros(F, dtype=bool)
    one32 = np.float32(1.0)
    rec: dict[str, list] = {lab: [] for lab in labels}
    inc32_fr = [Fraction(float(v)) for v in inc32]
    inc64_fr = [Fraction(float(v)) for v in inc64]
    inc_true_fr = [frac_of_dec(v) for v in inc_true]
    for n in range(1, n_steps + 1):
        np.add(p32, inc32, out=p32)
        np.greater_equal(p32, one32, out=w32)
        np.subtract(p32, w32, out=p32, casting="unsafe")  # exact: phi - 1 for phi in [1, 2), phi - 0 otherwise
        c32 += w32
        np.add(p64, inc64, out=p64)
        np.greater_equal(p64, 1.0, out=w64)
        np.subtract(p64, w64, out=p64, casting="unsafe")
        c64 += w64
        np.add(u32, inc32, out=u32)
        if n in checkpoints:
            for i, lab in enumerate(labels):
                cyc32 = int(c32[i]) + Fraction(float(p32[i]))
                cyc64 = int(c64[i]) + Fraction(float(p64[i]))
                cycu = Fraction(float(u32[i]))
                rec[lab].append({
                    "n": n,
                    "float32_wrapped_phase_error_cycles_vs_exact_float32_increment": float(cyc32 - n * inc32_fr[i]),
                    "float32_wrapped_phase_error_cycles_vs_true": float(cyc32 - n * inc_true_fr[i]),
                    "float64_wrapped_phase_error_cycles_vs_exact_float64_increment": float(cyc64 - n * inc64_fr[i]),
                    "float64_wrapped_phase_error_cycles_vs_true": float(cyc64 - n * inc_true_fr[i]),
                    "float32_unwrapped_phase_error_cycles_vs_exact_float32_increment": float(cycu - n * inc32_fr[i]),
                })
    rows = []
    for i, lab in enumerate(labels):
        n = n_steps
        cyc32 = int(c32[i]) + Fraction(float(p32[i]))
        cyc64 = int(c64[i]) + Fraction(float(p64[i]))
        cycu = Fraction(float(u32[i]))
        ft = dec_of_frac(inc_true_fr[i])

        def cents_of(cyc: Fraction, ref: Decimal) -> float | None:
            if cyc <= 0:
                return None
            return float(cents_dec(dec_of_frac(cyc / n), ref))

        row = {
            "label": lab, "f_true_hz": float(f_true[i]), "samples": n,
            "inc_float32": float(inc32[i]), "inc_float64": float(inc64[i]),
            "float32_increment_quantisation_cents": float(cents_dec(dec_of_frac(inc32_fr[i]), ft)),
            "float32_wrapped_realised_vs_true_cents": cents_of(cyc32, ft),
            "float32_wrapped_accumulation_only_cents": cents_of(cyc32, dec_of_frac(inc32_fr[i])),
            "float64_increment_quantisation_cents": float(cents_dec(dec_of_frac(inc64_fr[i]), ft)),
            "float64_wrapped_realised_vs_true_cents": cents_of(cyc64, ft),
            "float64_wrapped_accumulation_only_cents": cents_of(cyc64, dec_of_frac(inc64_fr[i])),
            "float32_unwrapped_mean_freq_vs_exact_increment_cents": cents_of(cycu, dec_of_frac(inc32_fr[i])),
            "checkpoints": rec[lab],
        }
        rows.append(row)

        def fmt(v: float | None) -> str:
            return "n/a" if v is None else f"{v:+.3e}"
        print(f"  {lab:12s} f32 wrapped {fmt(row['float32_wrapped_realised_vs_true_cents'])} c "
              f"(increment {fmt(row['float32_increment_quantisation_cents'])}, accumulation "
              f"{fmt(row['float32_wrapped_accumulation_only_cents'])}); f64 wrapped "
              f"{fmt(row['float64_wrapped_realised_vs_true_cents'])} c; f32 unwrapped accumulation "
              f"{fmt(row['float32_unwrapped_mean_freq_vs_exact_increment_cents'])} c")
    return {"fs_hz": fs, "samples": n_steps, "duration_s": n_steps / fs,
            "model": "inc64 = float64(f)/float64(fs); inc32 = float32(inc64); wrapped: phi += inc; phi -= (phi >= 1); "
                     "unwrapped: phi += inc (float32, never reduced)",
            "rows": rows}


def main() -> None:
    started = time.perf_counter()
    print("M2.6 research: phase accumulator arithmetic")
    print("V-ACC-1 integer periodicity")
    per = integer_periodicity()
    print(f"  all ok: {per['all_ok']} ({len(per['cases'])} full-period cases; N=32 2^20-sample check "
          f"mismatches {per['n32_sequential_vs_closed_form']['checkpoint_mismatches']})")
    print("V-ACC-2 tuning tables")
    tun = tuning_tables()
    print("V-ACC-3 floating-point accumulators (2^20 samples, exact tracking)")
    flt = float_accumulators()
    path = write_json("phase_accumulator", {
        "claims": ["V-ACC-1", "V-ACC-2", "V-ACC-3"],
        "integer_periodicity": per, "tuning_resolution": tun, "float_accumulators": flt,
    }, __file__, started)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
