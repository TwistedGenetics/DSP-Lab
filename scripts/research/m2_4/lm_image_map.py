#!/usr/bin/env python3
"""M2.4 research verification: exact image and alias map of an L/M rational converter.

Claim under test (docs/M2_4_IMPLEMENTATION_PLAN.md, section R3, reference REF-LM-MAP): for a polyphase converter
y[n] = sum_k x[k] h(nM - kL) (prototype h at the high rate L fs_in, fs_out = L fs_in / M) and a real input tone
A cos(2 pi f t + phi), the periodic steady-state output contains exactly the L real components

    g_i = f + i fs_in,  i = 0 ... L-1,   complex amplitude s_i = (A / L) e^{j phi} H(e^{j 2 pi g_i / (L fs_in)}),

each observed at the fold of g_i at fs_out (|r|, with s_i conjugated when the signed residual r < 0), coherently
summed where folds coincide. Nothing else is present. Frequencies are exact rationals.

The device is the naive direct sum (``_common.lm_direct``), evaluated on a periodic input, so the output is the exact
periodic steady state. The prediction uses only exact rational arithmetic and direct summation of the taps. The
measurement side reads coherent DFT bins (numpy rfft, contracts C1, C3, C4). Also checked: the two-stage fold (first
at L fs_in, then at fs_out) equals the direct fold at fs_out, and three mutations of the map are exposed.

  OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/lm_image_map.py
"""
from __future__ import annotations

import time
from fractions import Fraction
from typing import Any

import _common as C  # sets thread limits before NumPy is imported
import numpy as np

# Tolerances declared before the first run (rounding-level; float64 FFT of N <= 2^11 and direct sums <= 2561 taps).
TOL_ABS_REL_TO_A = 1e-11          # |measured - predicted| / A on predicted bins; |measured| / A on all other bins
TOL_LINE_REL = 1e-6               # |measured - predicted| / |predicted| for predicted lines with |predicted| >= 1e-6 A
MUTATION_MIN_ERROR_REL_TO_A = 1e-3


def predict(L: int, M: int, fs_in: Fraction, n_in: int, tones: list[tuple[int, float, float]], h: np.ndarray,
            j0: int, *, mutation: str | None = None) -> tuple[dict[int, complex], list[dict[str, Any]]]:
    """Predicted cosine-phase complex line amplitudes per output bin, and the component table."""
    fs_out = fs_in * L / M
    n_out = n_in * L // M
    lines: dict[int, complex] = {}
    table: list[dict[str, Any]] = []
    for (c, amp, phi) in tones:
        f = Fraction(c, n_in) * fs_in
        for i in range(L):
            g = f + i * fs_in
            nu_high = (g / (L * fs_in)) % 1
            H = C.dtft_exact_phase(h, j0, nu_high)
            gain = 1.0 if mutation == "omit_1_over_L" else 1.0 / L
            s = amp * gain * np.exp(1j * phi) * H
            fold_rate = fs_in if mutation == "fold_at_fs_in" else fs_out
            m, r = C.fold_provisional(g, fold_rate)
            # two-stage fold: at the high rate L fs_in, then at the output rate; net conjugation if exactly one of
            # the two signed residuals is negative. Must equal the direct fold at fs_out (M fs_out = L fs_in).
            _, r_direct = C.fold_provisional(g, fs_out)
            mh, rh = C.fold_provisional(g, L * fs_in)
            md, rd = C.fold_provisional(abs(rh), fs_out)
            real_bin = (r_direct == 0 or 2 * abs(r_direct) == fs_out)
            net_conj = (rh < 0) != (rd < 0)
            two_stage_ok = abs(rd) == abs(r_direct) and (real_bin or net_conj == (r_direct < 0))
            k_img = int(round(abs(rh) / fs_in))
            cls = ("intended" if (k_img == 0 and md == 0) else "decimation_alias" if k_img == 0
                   else "image" if md == 0 else "folded_image")
            b_frac = abs(r) / fs_out * n_out
            if b_frac.denominator != 1:
                raise RuntimeError("non-coherent plan: a component is not on a bin")
            b = int(b_frac)
            if mutation == "power_sum":
                contrib = complex(abs(s))      # magnitude only; combined below as a root power sum
            elif r == 0 or abs(r) * 2 == fold_rate:
                contrib = complex(s.real)      # DC or Nyquist: a real coefficient
            else:
                contrib = s if r > 0 else s.conjugate()
            if mutation == "power_sum":
                lines[b] = complex(np.sqrt(abs(lines.get(b, 0.0)) ** 2 + abs(contrib) ** 2))
            else:
                lines[b] = lines.get(b, 0.0) + contrib
            table.append({"tone_bin_in": c, "i": i, "g_hz": g, "high_rate_fold": {"m": mh, "r_hz": rh},
                          "output_fold": {"m": m, "r_hz": r}, "two_stage_fold_consistent": bool(two_stage_ok),
                          "image_order_k": k_img, "decimation_fold_m": md, "class": cls, "output_bin": b,
                          "abs_amplitude": abs(s)})
    return lines, table


def run_case(name: str, L: int, M: int, fs_in: Fraction, n_in: int, tones: list[tuple[int, float, float]],
             h: np.ndarray, j0: int, expect_collision: bool) -> dict[str, Any]:
    n_out = n_in * L // M
    x = np.zeros(n_in)
    k = np.arange(n_in)
    for (c, amp, phi) in tones:
        # exact phase reduction (c k mod n_in) before the cosine
        x += amp * np.cos(2.0 * np.pi * (np.mod(c * k, n_in) / n_in) + phi)
    y = C.lm_direct(x, h, j0, L, M, n_out, periodic=True)
    meas = C.measured_lines(y)
    pred, table = predict(L, M, fs_in, n_in, tones, h, j0)
    a_max = max(t[1] for t in tones)
    pb = np.array(sorted(pred))
    err_pred = max(abs(meas[b] - pred[b]) for b in pb) / a_max
    other = np.ones(meas.size, dtype=bool)
    other[pb] = False
    err_other = float(np.max(np.abs(meas[other]))) / a_max if np.any(other) else 0.0
    big = [b for b in pb if abs(pred[b]) >= 1e-6 * a_max]
    err_line_rel = max(abs(meas[b] - pred[b]) / abs(pred[b]) for b in big)
    bins = [t["output_bin"] for t in table]
    collisions = sorted({b for b in bins if bins.count(b) > 1})
    out: dict[str, Any] = {
        "case": name, "L": L, "M": M, "fs_in_hz": fs_in, "fs_out_hz": fs_in * L / M, "n_in": n_in, "n_out": n_out,
        "taps": int(h.size), "tap_support": [j0, j0 + h.size - 1],
        "tones": [{"bin_in": c, "f_hz": Fraction(c, n_in) * fs_in, "amplitude": a, "phase_rad": p} for c, a, p in tones],
        "n_components": len(table), "n_output_bins_predicted": int(pb.size),
        "collision_bins": collisions, "collision_expected": expect_collision,
        "classes": {cl: sum(1 for t in table if t["class"] == cl)
                    for cl in ("intended", "decimation_alias", "image", "folded_image")},
        "two_stage_fold_all_consistent": all(t["two_stage_fold_consistent"] for t in table),
        "max_abs_error_predicted_bins_rel_A": err_pred,
        "max_abs_other_bins_rel_A": err_other,
        "max_rel_error_lines_ge_1e-6A": err_line_rel,
        "n_lines_ge_1e-6A": len(big),
        "largest_non_intended_line_db_re_A": 20 * np.log10(max(
            [t["abs_amplitude"] for t in table if t["class"] != "intended"] + [1e-300]) / a_max),
        "component_table_head": table[:12],
    }
    # Collision rule (derived in the plan, R3 REF-LM-PLAN): with u = n_in / M, tone c occupies exactly the output bins
    # congruent to +-c (mod u); tones c1, c2 share a bin iff c1 = +-c2 (mod u); a tone shares a bin with itself iff
    # 2c = 0 (mod u).
    u = n_in // M
    cs = [t[0] for t in tones]
    rule_collide = any((c1 - c2) % u == 0 or (c1 + c2) % u == 0 for a, c1 in enumerate(cs) for c2 in cs[a + 1:]) \
        or any((2 * c) % u == 0 for c in cs)
    edge = any(2 * b % n_out == 0 for b in bins)
    out["collision_rule"] = {"u": u, "tone_classes_mod_u": [c % u for c in cs], "rule_predicts_collision": rule_collide,
                             "component_on_dc_or_nyquist": edge,
                             "agrees_with_direct_count": bool(rule_collide == (bool(collisions) or edge))}
    # Mutations of the map. Two exposure criteria are recorded: absolute (|error| / A >= 1e-3) and per line
    # (relative error >= 1e-3 on any line whose measured or mutated level is >= 1e-6 A).
    muts = {}
    for mut in ("fold_at_fs_in", "omit_1_over_L", "power_sum"):
        if mut == "omit_1_over_L" and L == 1:
            continue
        mp, _ = predict(L, M, fs_in, n_in, tones, h, j0, mutation=mut)
        keys = set(mp) | set(pred)
        if max(keys) >= meas.size:
            muts[mut] = {"exposed_absolute": True, "exposed_per_line": True, "applicable": True,
                         "how": "a mutated prediction lies beyond the output Nyquist frequency"}
            continue

        def mval(b: int) -> complex:
            return complex(abs(meas[b])) if mut == "power_sum" else complex(meas[b])

        e_abs = max(abs(mval(b) - mp.get(b, 0.0)) for b in keys) / a_max
        rel = [abs(mval(b) - mp.get(b, 0.0)) / max(abs(meas[b]), 1e-300) for b in keys
               if max(abs(meas[b]), abs(mp.get(b, 0.0))) >= 1e-6 * a_max]
        e_rel = max(rel) if rel else 0.0
        applicable = not (mut == "power_sum" and not collisions)
        muts[mut] = {"applicable": applicable, "max_error_rel_A": e_abs, "max_per_line_rel_error": e_rel,
                     "exposed_absolute": bool(e_abs >= MUTATION_MIN_ERROR_REL_TO_A),
                     "exposed_per_line": bool(e_rel >= MUTATION_MIN_ERROR_REL_TO_A)}
    out["mutations"] = muts
    return out


def exhaustive_collision_rule() -> dict[str, Any]:
    """Direct check of the collision rule over small parameters: L, M <= 7 (coprime), u <= 12, every tone pair."""
    checked = disagreements = 0
    for L in range(1, 8):
        for M in range(1, 8):
            if np.gcd(L, M) != 1:
                continue
            for u in range(2, 13):
                n_in, n_out = M * u, L * u
                fam = {}
                for c in range(1, n_in // 2 + (n_in % 2)):
                    bins = [(c + i * n_in) % n_out for i in range(L)]
                    fam[c] = [min(b, n_out - b) for b in bins]
                for c1 in fam:
                    # a self-collision: two components share a one-sided bin, or a component sits on DC or Nyquist
                    # (its own conjugate partner)
                    self_direct = len(set(fam[c1])) < len(fam[c1]) or any(2 * b % n_out == 0 for b in fam[c1])
                    checked += 1
                    disagreements += int(self_direct != ((2 * c1) % u == 0))
                    for c2 in fam:
                        if c2 <= c1:
                            continue
                        direct = bool(set(fam[c1]) & set(fam[c2]))
                        rule = (c1 - c2) % u == 0 or (c1 + c2) % u == 0
                        checked += 1
                        disagreements += int(direct != rule)
    return {"checked": checked, "disagreements": disagreements,
            "scope": "L, M in 1..7 coprime; u = n_in/M in 2..12; every tone c and tone pair (c1, c2), 1 <= c < n_in/2"}


def main() -> None:
    t0 = time.perf_counter()
    k48, k441 = Fraction(48000), Fraction(44100)
    cases = []
    # 1. 2/1 interpolation, Kaiser windowed sinc (high-rate cutoff 0.45 / 2)
    h, j0 = C.windowed_sinc(2.0, 0.45 / 2, 2 * 24 + 1, 9.0)
    cases.append(run_case("2/1 interpolation, Kaiser sinc 49 taps", 2, 1, k48, 256, [(37, 1.0, 0.3)], h, j0, False))
    # 2. 3/2 rational up-conversion
    h, j0 = C.windowed_sinc(3.0, 0.45 / 3, 3 * 16 + 1, 8.0)
    cases.append(run_case("3/2 rational, Kaiser sinc 49 taps", 3, 2, k48, 256, [(37, 1.0, -1.1), (101, 0.5, 0.4)],
                          h, j0, False))
    # 3. 2/3 rational down-conversion; tone above the output Nyquist (decimation alias), filter too short on purpose
    h, j0 = C.windowed_sinc(2.0, 0.45 / 3, 2 * 6 + 1, 5.0)
    cases.append(run_case("2/3 rational down, short sinc 13 taps, tone above fs_out/2", 2, 3, k48, 384,
                          [(151, 1.0, 0.9), (40, 0.8, 0.0)], h, j0, False))
    # 4. 160/147: 44.1 kHz -> 48 kHz
    h, j0 = C.windowed_sinc(160.0, 0.45 / 160, 160 * 16 + 1, 8.6)
    cases.append(run_case("160/147 (44.1 -> 48 kHz), Kaiser sinc 2561 taps", 160, 147, k441, 147 * 8,
                          [(401, 1.0, 0.25)], h, j0, False))
    # 5. 147/160: 48 kHz -> 44.1 kHz; second tone above 22.05 kHz
    h, j0 = C.windowed_sinc(147.0, 0.45 / 160, 160 * 16 + 1, 8.6)
    cases.append(run_case("147/160 (48 -> 44.1 kHz), Kaiser sinc 2561 taps, tone above fs_out/2", 147, 160, k48,
                          160 * 8, [(401, 1.0, 0.25), (601, 0.5, -0.6)], h, j0, False))
    # 6. 3/2 with a deliberate coherent collision (f = fs_in/4): intended line and a conjugated image share a bin.
    #    Linear-interpolation prototype (triangle, gain 3) so that the image is large.
    tri = np.array([1 / 3, 2 / 3, 1.0, 2 / 3, 1 / 3])
    cases.append(run_case("3/2 collision at f = fs_in/4, triangle prototype", 3, 2, k48, 256, [(64, 1.0, 0.7)],
                          tri, -2, True))

    exhaustive = exhaustive_collision_rule()
    claims = [
        C.claim("LM-1", "Every predicted line (exact rational fold, coherent sum with conjugation) matches the DFT of "
                "the direct-sum converter output", "max |measured - predicted| / A over all cases",
                max(c["max_abs_error_predicted_bins_rel_A"] for c in cases), TOL_ABS_REL_TO_A),
        C.claim("LM-2", "No content outside the predicted bins", "max |measured| / A on other bins",
                max(c["max_abs_other_bins_rel_A"] for c in cases), TOL_ABS_REL_TO_A),
        C.claim("LM-3", "Predicted lines down to 1e-6 A are right in relative terms", "max relative line error",
                max(c["max_rel_error_lines_ge_1e-6A"] for c in cases), TOL_LINE_REL),
        C.claim("LM-4", "Two-stage fold (L fs_in, then fs_out) equals the direct fold at fs_out",
                "number of inconsistent components", float(sum(not c["two_stage_fold_all_consistent"] for c in cases)),
                0.0),
        C.claim("LM-5", "Collision rule: with u = N_in/M, tones c1, c2 share an output bin iff c1 = +-c2 (mod u); a "
                "tone meets itself (or DC/Nyquist) iff 2c = 0 (mod u). Checked on the six cases and exhaustively for "
                "small parameters", "number of disagreements",
                float(sum(not c["collision_rule"]["agrees_with_direct_count"] for c in cases)
                      + exhaustive["disagreements"]), 0.0, exhaustive_checked=exhaustive["checked"]),
        C.claim("LM-6", "Mutations fold-at-fs_in, omit-1/L and power-sum are exposed by a per-line relative "
                "comparison wherever applicable (power-sum needs a collision)",
                "number of unexposed applicable mutations (per-line criterion)",
                float(sum(1 for c in cases for v in c["mutations"].values()
                          if v["applicable"] and not v["exposed_per_line"])), 0.0),
    ]
    finding = [f"{c['case']}: {k} max error {v['max_error_rel_A']:.2e} A" for c in cases
               for k, v in c["mutations"].items() if v["applicable"] and not v["exposed_absolute"]]
    payload = {"purpose": __doc__.splitlines()[0], "tolerances_declared_before_run": {
        "abs_rel_A": TOL_ABS_REL_TO_A, "line_rel": TOL_LINE_REL, "mutation_min_error_rel_A": MUTATION_MIN_ERROR_REL_TO_A},
        "claims": claims,
        "findings": {
            "F-LM-1 unplanned multitone collision": (
                "case 5 (147/160, tones 401 and 601 of 1280): u = 8 and 401 = 601 = 1 (mod 8), so every component of "
                "the second tone shares a bin with one of the first (147 shared bins). The coherent prediction is "
                "still exact (LM-1); the stimulus is simply not separable. A multitone plan must give each tone its "
                "own class pair {c, -c} mod u (plan R5.1)."),
            "F-LM-2 mutations invisible at an absolute tolerance": finding,
        },
        "exhaustive_collision_rule": exhaustive, "cases": cases}
    payload["provenance"] = C.provenance("lm_image_map.py", t0)
    path = C.write_result("lm_image_map", payload)
    C.summarise("lm_image_map", claims)
    c6 = cases[-1]
    print(f"  collision case: power-sum mutation error {c6['mutations']['power_sum']['max_error_rel_A']:.3e} A")
    for f in payload["findings"]["F-LM-2 mutations invisible at an absolute tolerance"]:
        print(f"  absolute criterion misses: {f}")
    print(f"  wrote {path.relative_to(C.ROOT)} ({payload['provenance']['runtime_s']} s)")


if __name__ == "__main__":
    main()
