"""Round 16 s3: analysis of Twisted Tracker Beta 3.1 Test Build 2's native study output (read only).

Input: the product's own study profiles, copied unchanged from Paula-s-Revenge b3.1/checkpoint-7 (7657b14) to
results/product/twisted_tracker/2026-12-10_tb2_native/raw/ (blob SHAs in PROVENANCE_blob_shas.txt).
Output: summary.json beside raw/.

Labels: 'verified' = read directly from the profiles; 'inferred' = computed here under a stated assumption.
The profiles come from GitHub-hosted runners (no audio driver, shared machines): they are native code on native
CPUs, not owner hardware. Nothing here is a listening result.

Run: python scripts/product/twisted_tracker/tb2_native_analysis.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EV = ROOT / "results/product/twisted_tracker/2026-12-10_tb2_native"
RAW = EV / "raw"
MAC = {"activetail": "macos/run48522969000_profile_activetail.txt",
       "endguard": "macos/run48522969000_profile_endguard.txt",
       "audition": "macos/run48522969000_profile_audition.txt",
       "new026_f0ddd83": "macos/run48522969000_profile_aud018_new026.txt",
       "new026_b341dba": "macos/run48530277931_profile_aud018_new026.txt"}
WIN = {"activetail": "windows/run48530277931_profile_activetail.txt",
       "endguard": "windows/run48530277931_profile_endguard.txt",
       "audition": "windows/run48530277931_profile_audition.txt",
       "new026_b341dba": "windows/run48530277931_profile_aud018_new026.txt",
       "lockholds": "windows/run48530277931_profile_lockholds.txt"}

TIMING = re.compile(r"[0-9.]+ us \( *[0-9.]+ %\)|render +[0-9.]+ %")
ROW = re.compile(r"^\s{5}(?P<label>.+?)\s+median\s+(?P<med>[0-9.]+) us \(\s*(?P<medp>[0-9.]+) %\)\s+worst\s+"
                 r"(?P<worst>[0-9.]+) us \(\s*(?P<worstp>[0-9.]+) %\)\s+busy at most\s+(?P<busy>\d+)\s+cut (?P<cut>\d+)")
BLOCK = re.compile(r"^\s{3}block\s+(\d+) \((\d+) us\)")


def text(rel: str) -> list[str]:
    return (RAW / rel).read_bytes().decode("utf-8").replace("\r", "").split("\n")


def deterministic(lines: list[str]) -> list[str]:
    """Drop the run-specific lines (paths, timings, whitespace) so that two platforms can be compared."""
    out = []
    for ln in lines:
        if ln.startswith(("Test command", "Working Directory")):
            continue
        out.append(re.sub(r"\s+", " ", TIMING.sub("", ln)).strip())
    return out


def cost_table(lines: list[str]) -> dict:
    table, block = {}, None
    for ln in lines:
        m = BLOCK.match(ln)
        if m:
            block = int(m.group(1))
            table[block] = {"real_time_us": int(m.group(2)), "rows": []}
            continue
        m = ROW.match(ln)
        if m and block is not None:
            table[block]["rows"].append({"load": m.group("label").strip(), "median_us": float(m.group("med")),
                                         "median_pct": float(m.group("medp")), "worst_us": float(m.group("worst")),
                                         "worst_pct": float(m.group("worstp")), "busy_max": int(m.group("busy")),
                                         "cut": int(m.group("cut"))})
    return table


def new026(lines: list[str]) -> dict:
    nums = lambda s: [float(x) for x in re.findall(r"[0-9]+\.[0-9]+", s)]
    out = {}
    for ln in lines:
        if "CPUs" in ln:
            out["cpus"] = int(re.search(r"(\d+) CPUs", ln).group(1))
        elif "paced audio" in ln:
            asked, achieved_mean, achieved_worst = nums(ln)[0], nums(ln)[1], nums(ln)[2]
            out["paced_period_ms"] = {"asked": asked, "achieved_mean": achieved_mean, "achieved_worst": achieved_worst,
                                      "pacing_valid": achieved_mean <= 1.5 * asked}
        elif "(NEW-026, paced) an empty withLock" in ln:
            out["paced_empty_withlock_ms"] = dict(zip(("mean", "worst"), nums(ln)))
        elif "(NEW-026) an empty withLock" in ln:
            out["unpaced_empty_withlock_ms"] = dict(zip(("mean", "worst"), nums(ln)))
        elif "(NEW-026, paced) replaceSong" in ln:
            v = nums(ln)
            out["paced_replaceSong_ms"] = {"mean": v[0], "worst": v[1], "audio_wait_worst": v[3]}
        elif ln.strip().startswith("replaceSong:"):
            v = nums(ln)
            out["unpaced_replaceSong_ms"] = {"mean": v[0], "audio_wait_worst": v[2]}
        elif "freeing the same undo history" in ln:
            out["undo_free_no_audio_ms"] = dict(zip(("mean", "worst"), nums(ln)))
    return out


def main() -> None:
    mac = {k: text(v) for k, v in MAC.items()}
    win = {k: text(v) for k, v in WIN.items()}
    same = {k: deterministic(mac[k]) == deterministic(win[k]) for k in ("activetail", "endguard", "audition")}
    header = next(ln for ln in mac["activetail"] if "Take-over slots" in ln)
    slots = int(re.search(r"Take-over slots: (\d+)", header).group(1))
    cm, cw = cost_table(mac["activetail"]), cost_table(win["activetail"])

    projection = []   # inferred: cost per sample independent of the rate, so % of real time scales with fs/48k
    for blk in sorted(cm):
        for rm, rw in zip(cm[blk]["rows"], cw[blk]["rows"]):
            assert rm["load"] == rw["load"]
            projection.append({"block": blk, "load": rm["load"],
                               "win_over_mac_median": round(rw["median_us"] / rm["median_us"], 2),
                               "192k_median_pct_mac": round(rm["median_pct"] * 4, 1),
                               "192k_median_pct_win": round(rw["median_pct"] * 4, 1),
                               "192k_worst_pct_mac": round(rm["worst_pct"] * 4, 1),
                               "192k_worst_pct_win": round(rw["worst_pct"] * 4, 1)})
    summary = {
        "provenance": {"product_repo": "TwistedGenetics/Paula-s-Revenge", "evidence_commit": "7657b14 (b3.1/checkpoint-7)",
                       "tb2_source": "b341dba0946f1476425f731d90c24d5ef1fa4767", "tb2_run": 48530277931,
                       "macos_study_run": "48522969000 (source f0ddd83; differs from b341dba only in build.yml and a docs file)",
                       "engine_equals_checkpoint6_c4ec656": "verified: no Source/engine file differs (compare API)"},
        "verified": {"take_over_slots_in_tb2": slots, "header": header.strip(),
                     "platform_identical_outputs": same,
                     "cost_48k_macos": cm, "cost_48k_windows": cw,
                     "new026_macos_tb2": new026(mac["new026_b341dba"]), "new026_macos_f0ddd83": new026(mac["new026_f0ddd83"]),
                     "new026_windows_tb2": new026(win["new026_b341dba"])},
        "inferred": {"assumption": "per-sample cost independent of the sample rate; 192 kHz % = 4 x the 48 kHz %; "
                                   "not a measurement, and the hosted runners' worst blocks include their scheduling",
                     "projection_192k": projection,
                     "32_slot_saturated_upper_factor": round(92 / 84, 3)},
        "not_in_evidence": ["44.1, 96 and 192 kHz", "p99 block cost", "missed-deadline counts and driver dropouts",
                            "tailStats() counters (not in TB2)", "round 14 end-guard table and the 1e-5 tolerance check",
                            "32-slot candidate, setSong tail drop, STOP study, refineSliceOnsets, < 4 G rule, improved browser "
                            "design (all round 15, not in TB2)", "owner hardware or audio drivers"],
    }
    (EV / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(f"slots {slots}; platform-identical {same}")
    for p in projection:
        if p["block"] in (32, 512):
            print(f"{p['block']:4d} {p['load'][:48]:48s} win/mac {p['win_over_mac_median']:4.2f}  192k median "
                  f"mac {p['192k_median_pct_mac']:5.1f}% win {p['192k_median_pct_win']:5.1f}%")
    for k in ("new026_macos_tb2", "new026_windows_tb2"):
        print(k, json.dumps(summary["verified"][k]["paced_period_ms"]))


if __name__ == "__main__":
    main()
