"""Exact collision structure of the pre-registered 19 + 20 kHz two-tone fixture (F-NL-05), per sample rate and
order limit Q (docs/M2_5_IMD_FIXTURE_RESOLUTION.md).

Deterministic; rational arithmetic only; no random number; no acceptance rule (a computation, not an experiment).
Products: every (m1, m2) with |m1| + |m2| <= Q, one representative per conjugate pair (frequency > 0, or at 0 Hz
m1 > 0, or m1 = 0 and m2 > 0), plus (0, 0). Observed frequency: r = f mod fs, min(r, fs - r); the fold conjugates
when r > fs / 2. The grouping is done here in Fractions and compared with dsp_lab.analysis.imd.product_plan (which
uses dsp_lab.analysis.folding): the two must agree, and the plan must be refused exactly when a tone is in a group.

Run: PYTHONPATH=src python scripts/m2_5/imd_fixture_collisions.py   (writes results/m2.5/imd_fixture_collisions.json)
"""
from __future__ import annotations

import json
import sys
from fractions import Fraction as F
from pathlib import Path

from dsp_lab import config
from dsp_lab.analysis import imd
from dsp_lab.errors import MeasurementError

F1, F2 = F(19000), F(20000)
RATES = {192000: 3840, 48000: 960}            # sample rate -> record length with both tones on integer bins
ORDERS = range(2, 8)                          # 2..5 are within the pre-registered degree; 6 and 7 for context
TONES = ((1, 0), (0, 1))
OUT = Path(__file__).resolve().parents[2] / "results" / "m2.5" / "imd_fixture_collisions.json"


def products(q: int) -> list[tuple[int, int, F]]:
    out = []
    for m1 in range(-q, q + 1):
        for m2 in range(-(q - abs(m1)), q - abs(m1) + 1):
            f = m1 * F1 + m2 * F2
            if (m1, m2) == (0, 0) or f > 0 or (f == 0 and (m1 > 0 or (m1 == 0 and m2 > 0))):
                out.append((m1, m2, f))
    return out


def fold(f: F, fs: F) -> tuple[F, bool]:
    r = f % fs
    return (fs - r, True) if 2 * r > fs else (r, False)


def table(fs: int, n: int, q: int) -> dict:
    fsq = F(fs)
    groups: dict[F, list[tuple[int, int]]] = {}
    conj = {}
    for m1, m2, f in products(q):
        obs, c = fold(f, fsq)
        groups.setdefault(obs, []).append((m1, m2))
        conj[(m1, m2)] = c and 0 < obs < fsq / 2
    coll = {k: sorted(v) for k, v in groups.items() if len(v) > 1}
    tone_groups = [v for v in coll.values() if any(t in v for t in TONES)]
    collided = {p for v in coll.values() for p in v}
    nyq = sorted(groups.get(fsq / 2, []))
    try:
        plan = imd.product_plan(F1, F2, fsq, n, q)
        refused = None
        if sorted(sorted(g) for g in plan.collisions) != sorted(coll.values()):
            raise SystemExit(f"grouping differs from imd.product_plan at fs = {fs}, Q = {q}")
    except MeasurementError as exc:
        refused = exc.code
    if (refused is not None) != bool(tone_groups):
        raise SystemExit(f"refusal differs from the tone-collision computation at fs = {fs}, Q = {q}")
    return {"fs_hz": fs, "n": n, "max_order": q, "products": len(products(q)), "observed_lines": len(groups),
            "colliding_lines": len(coll), "products_in_collisions": len(collided),
            "collisions": [{"observed_hz": str(k), "products": [list(p) for p in v],
                            "holds_a_tone": any(t in v for t in TONES)} for k, v in sorted(coll.items())],
            "colliding_lines_with_a_tone": len(tone_groups),
            "products_observed_at_nyquist": [list(p) for p in nyq],
            "conjugated_and_not_collided": sorted(list(p) for p, c in conj.items() if c and p not in collided
                                                  and tuple(p) not in nyq),
            "product_plan": "accepted" if refused is None else f"refused ({refused})"}


def main() -> int:
    if OUT.exists():
        print(f"{OUT} exists; not overwritten", file=sys.stderr)
        return 2
    rows = []
    with config.use(config.load("8.0.0")):
        for fs, n in RATES.items():
            for q in ORDERS:
                rows.append(table(fs, n, q))
    largest = {str(fs): max(r["max_order"] for r in rows if r["fs_hz"] == fs and r["max_order"] <= 5
                            and all(x["colliding_lines_with_a_tone"] == 0 for x in rows
                                    if x["fs_hz"] == fs and x["max_order"] <= r["max_order"]))
               for fs in RATES}
    rec = {"content": "exact collision structure of 19 + 20 kHz two-tone products; a computation, no verdict",
           "f1_hz": str(F1), "f2_hz": str(F2), "rule": "largest Q <= 5 with no tone in a collision group",
           "largest_order_without_tone_collision": largest, "rows": rows, "random_numbers": "none"}
    OUT.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8", newline="\n")
    for r in rows:
        print(r["fs_hz"], r["max_order"], r["products"], r["observed_lines"], r["colliding_lines"],
              r["colliding_lines_with_a_tone"], r["product_plan"])
    print("largest Q:", largest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
