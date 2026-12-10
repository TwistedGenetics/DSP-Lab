"""PB-008 round 15 (TASK.md section 2): late automatic slice points - correct the slicer, or add playback complexity?

Round 14 found that 36 of the product's 159 slice points in four CC0 breaks lie inside the hit they start (median 7 ms
late). Checkpoint 6 proposed `stopAtOnset` (end the release before an onset the outgoing data shows coming) and a
pre-roll (fade the old note out over the R ms BEFORE the cut). This compares them with a slicer correction, on a DSP-Lab
reconstruction that is independent of the product's playback code (round 13's: the old sound carrying on times the
raised-cosine release, Player::fadeGain's formula written out; the product's tail matched it within -0.6..+2.5 dB).
Only the slice points come from the product (prv::detectSlices through `slicer_points`).

The case that matters is a RE-ORDERED chop (9xx, slices on keys, PLAY THRU): slice k is followed by a different slice
j. Then whatever the old voice plays of hit k+1 - the hit that followed it in the recording - is a ghost under hit j:
  - with a late point, slice k's own data already holds the first ms of hit k+1 (it ends inside that hit);
  - the release after the cut carries more of hit k+1.
In-order playback at the loop's own tempo is seamless with any point placement (old data ends where new data begins).

Methods (R = 2 ms primary, 3 ms alternative, 0.5 ms kept):
  hard        today: slice k stops at its point, no release
  release     the release tail after the cut (R ms raised cosine)
  onset       the release, ended before a sharp onset in the outgoing data (checkpoint 6's stopAtOnset rule,
              re-implemented here: a rise above max(4 x the 1 ms peak before the cut, -30 dBFS) within min(R, 5 ms);
              never shorter than 0.5 ms)
  preroll     slice k faded over the R ms before the cut; no tail
Point sets: `product` (detectSlices as it is) and `corrected` (the candidate below), each with every method.

Slicer correction candidate (for the slicer, not the player; only for NEW automatic slicing, saved points untouched):
from each point, look back at most 20 ms (never past the previous point plus 2.5 ms) for the start of the rise: the
last 0.25 ms block whose RMS is more than 20 dB below the hit's peak block in the 10 ms after the point; the point
moves to the end of that block, then to the nearest zero crossing at or before it. A point already at the start of its
rise does not move.

Measures per joint (k -> j = k+2, as round 14's "other" case):
  ghost_peak_db      peak of the old voice's output from hit k+1's onset on, re the peak of hit j's first 10 ms
  ghost_energy_db    the same, energy (10 ms after hit j starts, and everything of hit k+1 before it)
  ghost_lead_ms      how long before hit j's start the ghost begins (the flam's spacing; 0 = none audible before)
  attack_loss_db     energy of hit j before its slice point re hit j's first 20 ms (a late point chops the attack)
  old_change_db      energy the method removes from slice k's own sound before hit k+1, re slice k (pre-roll's cost)
Usage: pb008_r15_slices.py <CC0 dir> <slicer_points> <out json>
"""
from __future__ import annotations
import json, os, subprocess, sys, tempfile
import numpy as np

SR = 48000
LOOPS = ("loop_breakbeat", "loop_compus", "loop_mika", "loop_garzul")
W10, W20 = 480, 960
LENGTHS = (0.5, 2.0, 3.0)


def raised(n):
    """Player::fadeGain raised cosine: sample i of n gets 0.5 - 0.5 cos(pi (n - i) / n)"""
    if n <= 0:
        return np.zeros(0)
    return 0.5 - 0.5 * np.cos(np.pi * (n - np.arange(n)) / n)


def product_slices(x, slicer):
    s16 = np.clip(np.round(x * 32767.0), -32768, 32767).astype("<i2")
    with tempfile.NamedTemporaryFile(suffix=".s16", delete=False) as f:
        f.write(s16.tobytes()); path = f.name
    try:
        out = subprocess.run([slicer, path, str(SR), "0.5", "64"], check=True, capture_output=True, text=True).stdout
    finally:
        os.unlink(path)
    return [int(v) for v in out.split()]


def block_rms_db(x, a, b, blk=12):
    n = (b - a) // blk
    seg = x[a: a + n * blk].reshape(n, blk)
    return 10 * np.log10(np.mean(seg ** 2, axis=1) + 1e-12)


def onset_of(x, p, prev):
    """start of the rise of the hit at point p: the end of the last 0.25 ms block, looking back up to 20 ms (not past
    prev + 2.5 ms), more than 20 dB below the hit's loudest block in the 10 ms after p"""
    blk = 12
    lo = max(p - W20, prev + 120, 0)
    if p - lo < blk or p + W10 > x.size:
        return p
    pk = block_rms_db(x, p, p + W10).max()
    env = block_rms_db(x, lo, p)
    quiet = np.flatnonzero(env < pk - 20.0)
    if quiet.size == 0:
        return p                      # (no quiet block within 20 ms: the point is left where it is)
    return lo + (quiet[-1] + 1) * blk


def corrected(x, pts):
    out = [pts[0]]
    for p in pts[1:]:
        q = onset_of(x, p, out[-1])
        if q < p:
            for i in range(q, max(q - 120, out[-1] + 1), -1):      # nearest zero crossing at or before it
                if (x[i - 1] <= 0) != (x[i] <= 0):
                    q = i; break
        out.append(int(min(q, p)))
    return out


def onset_limited(x, b, n):
    """checkpoint 6's stopAtOnset, re-implemented (forward, pitch 1): samples until a sharp onset in x[b:], or n"""
    pre = np.max(np.abs(x[max(b - 48, 0): b])) if b > 0 else 0.0
    thr = max(4.0 * pre, 983.0 / 32768.0)
    scan = min(n, 5 * 48)
    hit = np.flatnonzero(np.abs(x[b: b + scan]) > thr)
    return n if hit.size == 0 else min(n, max(24, int(hit[0])))


def old_output(x, a, b, method, R):
    """the old voice (slice a..b) as heard from a to b + 20 ms"""
    o = np.zeros(b - a + W20)
    o[: b - a] = x[a: b]
    n = int(round(R * 48))
    if method in ("release", "onset") and n > 0:
        if method == "onset":
            n = onset_limited(x, b, n)
        g = raised(n)
        o[b - a: b - a + n] = x[b: b + n] * g
    elif method == "preroll" and n > 0:
        m = min(n, b - a)
        o[b - a - m: b - a] *= raised(m)
    return o


def joints(x, pts, true_on):
    rows = []
    for k in range(len(pts) - 2):
        a, b, c = pts[k], pts[k + 1], pts[k + 2]
        if b - a < W20 or c + W20 > x.size:
            continue
        onk1 = true_on[k + 1]                              # hit k+1's real onset (corrected point)
        new = x[c: c + W20]
        pk_new = np.max(np.abs(new[:W10]))
        e_new = float(np.sum(new[:W10] ** 2))
        onj = true_on[k + 2]
        attack_loss = float(np.sum(x[onj: c] ** 2)) if onj < c else 0.0
        row = {"a": int(a), "b": int(b), "c": int(c), "late_ms_b": float((b - onk1) / 48.0),
               "attack_loss_db": 10 * np.log10(max(attack_loss, 1e-30) / max(float(np.sum(x[onj: onj + W20] ** 2)), 1e-30)) if attack_loss > 0 else None}
        for method, Rs in (("hard", (0.0,)), ("release", LENGTHS), ("onset", LENGTHS), ("preroll", LENGTHS)):
            for R in Rs:
                o = old_output(x, a, b, method, R)
                g0 = max(onk1 - a, 0)                         # from hit k+1's onset, in the old voice's time
                ghost = o[g0:]
                lead = (b - a) - g0                           # samples of ghost before hit j starts (at b)
                nz = np.flatnonzero(np.abs(ghost) > 1e-4)
                key = method if method == "hard" else f"{method}_{R}"
                base = x[a: min(onk1, b)]
                ob = o[: base.size]
                row[key] = {"ghost_peak_db": float(20 * np.log10(max(np.max(np.abs(ghost)) if ghost.size else 0.0, 1e-9) / pk_new)),
                            "ghost_energy_db": float(10 * np.log10(max(float(np.sum(ghost ** 2)), 1e-30) / e_new)),
                            "ghost_lead_ms": float(max(lead, 0) / 48.0) if nz.size and nz[0] < lead else 0.0,
                            "old_change_db": float(10 * np.log10(max(float(np.sum((ob - base) ** 2)), 1e-30) / max(float(np.sum(base ** 2)), 1e-30)))}
        rows.append(row)
    return rows


def summarise(rows):
    out = {"joints": len(rows)}
    keys = [k for k in rows[0] if isinstance(rows[0][k], dict)] if rows else []
    for k in keys:
        gp = np.array([r[k]["ghost_peak_db"] for r in rows])
        ld = np.array([r[k]["ghost_lead_ms"] for r in rows])
        oc = np.array([r[k]["old_change_db"] for r in rows])
        out[k] = {"ghost_peak_db_median": float(np.median(gp)), "ghost_peak_db_p90": float(np.percentile(gp, 90)),
                  "ghost_peak_db_worst": float(gp.max()), "ghost_above_minus20db": int(np.sum(gp > -20.0)),
                  "ghost_above_minus10db": int(np.sum(gp > -10.0)), "ghost_leads_1ms_or_more": int(np.sum(ld >= 1.0)),
                  "old_change_db_worst": float(np.max(oc)) if np.any(oc > -300) else None}
    late = [r["late_ms_b"] for r in rows]
    al = [r["attack_loss_db"] for r in rows if r["attack_loss_db"] is not None]
    out["late_points_over_1ms"] = int(np.sum(np.array(late) > 1.0))
    out["late_ms_median_of_late"] = float(np.median([v for v in late if v > 1.0])) if any(v > 1.0 for v in late) else 0.0
    out["attack_loss_db_median"] = float(np.median(al)) if al else None
    out["attack_loss_count"] = len(al)
    return out


def main(argv):
    cc0, slicer, out_json = argv[1:4]
    res = {"meta": {"material": "Sonic Pi etc/samples @ 33a17f5 (CC0 1.0), decoded ffmpeg -ac 1 -ar 48000, scaled to 0.5 peak; local only",
                    "slicer": "product prv::detectSlices (b3.1/checkpoint-6, unchanged since checkpoint 5), sensitivity 0.5, 64 max"},
           "per_loop": {}}
    allrows = {"product": [], "corrected": []}
    moves = []
    for n in LOOPS:
        x = np.fromfile(os.path.join(cc0, n + ".f32"), dtype="<f4").astype(np.float64)
        x = 0.5 * x / np.max(np.abs(x))
        pts = product_slices(x, slicer)
        cor = corrected(x, pts)
        moves += [(p - q) / 48.0 for p, q in zip(pts, cor) if p != q]
        for label, ps in (("product", pts), ("corrected", cor)):
            rows = joints(x, ps, cor)
            allrows[label] += rows
            res["per_loop"][f"{n}/{label}"] = {"points": len(ps), "joints": len(rows)}
    res["correction"] = {"points_moved": len(moves), "points_total": sum(v["points"] for k, v in res["per_loop"].items() if k.endswith("product")),
                         "moved_ms_median": float(np.median(moves)) if moves else 0.0, "moved_ms_max": float(np.max(moves)) if moves else 0.0}
    res["summary"] = {k: summarise(v) for k, v in allrows.items()}
    res["rows"] = allrows
    with open(out_json, "w") as f:
        json.dump(res, f, indent=1)
    s = res["summary"]
    print(json.dumps(res["correction"]))
    for lab in s:
        print(lab, "joints", s[lab]["joints"], "late>1ms", s[lab]["late_points_over_1ms"], "attack loss", s[lab]["attack_loss_count"], s[lab]["attack_loss_db_median"])
        for k in ("hard", "release_0.5", "release_2.0", "release_3.0", "onset_2.0", "onset_3.0", "preroll_2.0", "preroll_3.0"):
            v = s[lab][k]
            print(f"  {k:12s} ghost peak med {v['ghost_peak_db_median']:6.1f} p90 {v['ghost_peak_db_p90']:6.1f} worst {v['ghost_peak_db_worst']:6.1f}"
                  f"  >-20dB {v['ghost_above_minus20db']:3d} >-10dB {v['ghost_above_minus10db']:3d} lead>=1ms {v['ghost_leads_1ms_or_more']:3d}"
                  f"  old change worst {v['old_change_db_worst']}")


if __name__ == "__main__":
    main(sys.argv)
