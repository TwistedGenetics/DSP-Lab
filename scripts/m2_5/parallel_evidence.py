"""M2.5 unit mode, round 13 (TASK.md section 12; docs/M2_5_PARALLEL_EXECUTION.md section 8): serial-versus-parallel
equivalence, timing, worker-count scaling (1 and 2 workers only), memory, deterministic aggregation and failure
recovery, measured by running the harness's own command line (scripts/m2_5/binding_evaluation.py) in subprocesses
on ONE throwaway root, at a reduced number of captures with the full-size fixtures.

Never evidence for a criterion: a rehearsal root, reduced n, no reserved root, nothing binding. The harness records
are written to a scratch directory OUTSIDE the repository (the harness counts a root as spent once a record of it
lies under results/m2.5/, which would refuse every run after the first); only this script's summary is written
into the repository, once, and it marks the root as used.

What is independent of the harness here: the comparison of the records (canonical JSON, SHA-256); the recomputation
of every family statistic from the per-capture rows of the checkpoint files (math.fsum, own pairing, own counts);
the verification of every checkpoint checksum and of the stream-fingerprint chain; the measurement of time, memory
and machine load from outside the harness (/proc, wait4). The harness itself is not imported by the checks, only
run; `label_root` is recomputed here.

Usage (run once, on a clean committed tree, from the repository root):
    PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python scripts/m2_5/parallel_evidence.py \
        --scratch /path/outside/the/repository
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import multiprocessing
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
HARNESS = REPO / "scripts" / "m2_5" / "binding_evaluation.py"
OUT = REPO / "results" / "m2.5" / "parallel" / "round13_parallel_evidence.json"
LABEL = ("DSP-LAB M2.5 parallel execution evidence: equivalence, timing, memory, recovery (throwaway, never evidence "
         "for a criterion, round 13)")
ROOT = 2180349323665432664
N_A3, N_A4, REPEATS = 4, 4, 3
LIMIT_S = 1800
HZ = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
TIMED = (("S", []), ("F2", ["--jobs", "2"]), ("U1", ["--block-size", "2", "--jobs", "1"]),
         ("U2", ["--block-size", "2", "--jobs", "2"]))


# --------------------------------------------------------------------------------------------- measurement helpers
def loadavg() -> list[float]:
    return [float(x) for x in Path("/proc/loadavg").read_text().split()[:3]]


def busy_jiffies() -> int:
    """Non-idle CPU time of the whole machine (all processes), in clock ticks."""
    f = [int(x) for x in Path("/proc/stat").read_text().splitlines()[0].split()[1:]]
    return sum(f) - f[3] - f[4]                     # minus idle and iowait


def _tree(root_pid: int) -> list[int]:
    children: dict[int, list[int]] = {}
    for d in Path("/proc").iterdir():
        if d.name.isdigit():
            try:
                ppid = int((d / "stat").read_text().rsplit(")", 1)[1].split()[1])
            except (OSError, IndexError, ValueError):
                continue
            children.setdefault(ppid, []).append(int(d.name))
    out, todo = [], [root_pid]
    while todo:
        p = todo.pop()
        out.append(p)
        todo += children.get(p, [])
    return out


def _status_kb(pid: int, key: str, name: str = "status") -> int | None:
    try:
        for line in Path(f"/proc/{pid}/{name}").read_text().splitlines():
            if line.startswith(key + ":"):
                return int(line.split()[1])
    except OSError:
        return None
    return None


class MemorySampler(threading.Thread):
    """Samples the process tree of a run every 0.1 s: the largest sum of VmRSS over the tree (counts pages that
    forked workers share with the parent once per process, so it overstates), the largest sum of Pss (each shared
    page divided among its sharers: the better estimate of the memory the run occupies), the largest number of
    processes, and the last VmHWM (the kernel's exact peak RSS) seen for each process."""

    def __init__(self, pid: int) -> None:
        super().__init__(daemon=True)
        self.pid, self.stop, self.peak_sum_kb, self.max_procs, self.hwm = pid, threading.Event(), 0, 0, {}
        self.peak_pss_kb = 0

    def run(self) -> None:
        while not self.stop.is_set():
            pids = _tree(self.pid)
            total = pss = 0
            for p in pids:
                total += _status_kb(p, "VmRSS") or 0
                pss += _status_kb(p, "Pss", "smaps_rollup") or 0
                h = _status_kb(p, "VmHWM")
                if h is not None:
                    self.hwm[p] = h
            self.peak_sum_kb, self.max_procs = max(self.peak_sum_kb, total), max(self.max_procs, len(pids))
            self.peak_pss_kb = max(self.peak_pss_kb, pss)
            self.stop.wait(0.1)

    def summary(self) -> dict[str, Any]:
        others = sorted((v for p, v in self.hwm.items() if p != self.pid), reverse=True)
        return {"peak_tree_rss_mib_sampled": round(self.peak_sum_kb / 1024, 1),
                "peak_tree_pss_mib_sampled": round(self.peak_pss_kb / 1024, 1), "max_processes": self.max_procs,
                "parent_peak_rss_mib": round(self.hwm.get(self.pid, 0) / 1024, 1),
                "worker_peak_rss_mib": [round(v / 1024, 1) for v in others]}


def env() -> dict[str, str]:
    return dict(os.environ, PYTHONPATH=str(REPO / "src"), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")


def harness_cmd(args: list[str], spawn: bool = False) -> list[str]:
    if spawn:
        return [sys.executable, str(Path(__file__).resolve()), "_spawn-harness", *args]
    return [sys.executable, str(HARNESS), *args]


def run(args: list[str], *, spawn: bool = False, kill: dict[str, Any] | None = None) -> dict[str, Any]:
    """One harness command line, measured from outside. ``kill``: {"after_units": k, "dir": Path, "what":
    "worker" | "group"} sends SIGKILL to one worker process or to the whole process group once k units are stored."""
    la0, j0, t0 = loadavg(), busy_jiffies(), time.monotonic()
    proc = subprocess.Popen(harness_cmd(args, spawn), env=env(), cwd=REPO, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, start_new_session=True)
    sampler = MemorySampler(proc.pid)
    sampler.start()
    out_chunks: dict[str, bytes] = {}

    def drain(name: str, stream: Any) -> None:
        out_chunks[name] = stream.read()
    readers = [threading.Thread(target=drain, args=(k, s), daemon=True) for k, s in (("out", proc.stdout),
                                                                                       ("err", proc.stderr))]
    for r in readers:
        r.start()
    killed, reaped = None, None
    if kill is not None:
        deadline = time.monotonic() + LIMIT_S
        while time.monotonic() < deadline:
            pid, status, ru = os.wait4(proc.pid, os.WNOHANG)     # never Popen.poll: it would reap the child
            if pid:
                reaped = (status, ru)
                break
            stored = len(list(kill["dir"].glob("*.json"))) if kill["dir"].is_dir() else 0
            workers = [p for p in _tree(proc.pid) if p != proc.pid]
            if stored >= kill["after_units"] and (kill["what"] == "group" or workers):
                if kill["what"] == "group":
                    os.killpg(proc.pid, signal.SIGKILL)
                    killed = {"what": "process group", "units_stored_at_kill": stored}
                else:
                    os.kill(workers[0], signal.SIGKILL)
                    killed = {"what": f"one worker process of {len(workers)}", "units_stored_at_kill": stored}
                break
            time.sleep(0.02)
    if reaped is None:
        _, status, ru = os.wait4(proc.pid, 0)
    else:
        status, ru = reaped
    proc.returncode = os.waitstatus_to_exitcode(status)
    wall = time.monotonic() - t0
    sampler.stop.set()
    sampler.join()
    for r in readers:
        r.join(10)
    tree_cpu = ru.ru_utime + ru.ru_stime
    machine_cpu = (busy_jiffies() - j0) / HZ
    return {"args": args, "spawn": spawn, "exit_code": proc.returncode, "wall_seconds": round(wall, 2),
            "loadavg_before": la0, "loadavg_after": loadavg(), "nproc": os.cpu_count(),
            "cpu_seconds_of_this_run": round(tree_cpu, 2),
            "cpu_seconds_of_other_processes": round(max(machine_cpu - tree_cpu, 0.0), 2),
            "largest_process_maxrss_mib_wait4": round(ru.ru_maxrss / 1024, 1), **sampler.summary(),
            "killed": killed, "stderr_tail": out_chunks.get("err", b"").decode(errors="replace")[-600:],
            "stdout_tail": out_chunks.get("out", b"").decode(errors="replace")[-300:]}


# --------------------------------------------------------------------------------------- independent checks
def canonical(record: dict[str, Any], drop: tuple[str, ...] = ("timing", "parallel")) -> str:
    return json.dumps({k: v for k, v in record.items() if k not in drop}, sort_keys=True, separators=(",", ":"))


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def fsum_t(x: list[float]) -> float | None:
    """mean / (sd / sqrt m), m - 1 in the variance, with exactly rounded sums (independent of NumPy's order)."""
    m = len(x)
    if m < 2 or not all(math.isfinite(v) for v in x):
        return None
    mean = math.fsum(x) / m
    sd = math.sqrt(math.fsum((v - mean) ** 2 for v in x) / (m - 1))
    return mean / (sd / math.sqrt(m)) if sd > 0 else None


def close(a: Any, b: Any, rel: float = 1e-12) -> bool:
    if a is None or b is None:
        return a is b
    return abs(a - b) <= rel * max(abs(a), abs(b), 1e-300)


def independent_aggregation(ck: Path, record: dict[str, Any], n: int, block: int) -> dict[str, Any]:
    """Re-derive every family statistic of ``record`` from the per-capture rows stored in the checkpoint files."""
    files = sorted(ck.glob("*.json"))
    units, bad_digest = {}, []
    for p in files:
        d = json.loads(p.read_text(encoding="utf-8"))
        u = d["unit"]
        if hashlib.sha256(json.dumps(u, sort_keys=True, separators=(",", ":")).encode()).hexdigest() != \
                d["unit_sha256"]:
            bad_digest.append(p.name)
        units[(u["family"], u["block"])] = u
    fams = record["families"]
    blocks = math.ceil(n / block)
    chain_ok, coverage_ok, mismatches, order_sensitive = True, True, [], 0
    for fam in fams:
        f = fam["index"]
        seq = [units[(f, b)] for b in range(blocks)]
        chain_ok &= all(seq[b]["stream_end"] == seq[b + 1]["stream_start"] for b in range(blocks - 1))
        coverage_ok &= [u["start"] for u in seq] == [b * block for b in range(blocks)] and \
            sum(u["count"] for u in seq) == n
        rows = [r for u in seq for r in u["rows"]]
        got: dict[str, Any] = {"trials_done": len(rows), "errors": {}}
        for r in rows:
            if "error" in r:
                got["errors"][r["error"]] = got["errors"].get(r["error"], 0) + 1
        if "covered" in fam:
            got["covered"] = sum(1 for r in rows if r.get("covered") is True)
        if "valid" in fam:
            got["valid"] = sum(1 for r in rows if r.get("valid") is True)
        if "claimed" in fam:
            got["claimed"] = sum(1 for r in rows if r.get("claimed") is True)
        if "low_snr_flagged" in fam:
            got["low_snr_flagged"] = sum(1 for r in rows if r.get("low_snr") is True)
        for k, v in got.items():
            if fam.get(k) != v:
                mismatches.append(f"family {f} {k}: record {fam.get(k)} recomputed {v}")
        if fam["part"] == "A3ab":
            kept = [r for r in rows if "se" in r]
            d = [r["p_error"] for r in kept]
            s = [r["se"] for r in kept]
            m = len(kept)
            e = [d[i] / s[i] for i in range(m)]
            ex = [d[i] / s[(i + 1) % m] for i in range(m)]           # R5-2 pairing, written out
            want = {"t_n": m, "t_cross": fsum_t(ex), "t": fsum_t(e),
                    "mean_standardised_error": math.fsum(e) / m,
                    "mean_cross_standardised_error": math.fsum(ex) / m}
            for k, v in want.items():
                ok = fam.get(k) == v if k == "t_n" else close(fam.get(k), v)
                if not ok:
                    mismatches.append(f"family {f} {k}: record {fam.get(k)!r} recomputed {v!r}")
            # descriptive: does a different summation order change the last bits of the mean? (why the
            # harness assembles in plan order and never in completion order)
            naive = sum(ex) / m
            reverse = sum(reversed(ex)) / m
            order_sensitive += naive != reverse
    return {"units": len(units), "files": len(files), "checksums_failed": bad_digest,
            "stream_chain_holds": chain_ok, "blocks_cover_every_capture_once": coverage_ok,
            "mismatches": mismatches, "a3ab_families_whose_mean_changes_with_summation_order": order_sensitive}


SERIAL_FAMILIES = """
import json, sys
sys.path.insert(0, sys.argv[1])
import binding_evaluation as B
out = []
for f in B.families(sys.argv[2]):
    r = B.run_family((sys.argv[2], f["index"], int(sys.argv[3]), int(sys.argv[4]), None))
    r.pop("seconds", None)
    out.append(r)
print(json.dumps(B._jsonable(out), sort_keys=True))
"""


def serial_default_against_bcb76c9(scratch: Path) -> dict[str, Any]:
    """EQ-0: run_family of the harness of bcb76c9 (the last commit without unit mode) and of this commit, each in a
    fresh interpreter, on the same root, n and machine."""
    old_dir = scratch / "harness_bcb76c9" / "scripts" / "m2_5"
    old_dir.mkdir(parents=True, exist_ok=True)
    text = subprocess.run(["git", "-C", str(REPO), "show", "bcb76c9:scripts/m2_5/binding_evaluation.py"],
                          capture_output=True, check=True).stdout
    (old_dir / "binding_evaluation.py").write_bytes(text)
    out: dict[str, Any] = {"old_harness_sha256": hashlib.sha256(text).hexdigest()}
    ok = True
    for crit, n in (("A3", 2), ("A4", 4)):
        texts = []
        for d in (old_dir, HARNESS.parent):
            t0 = time.monotonic()
            r = subprocess.run([sys.executable, "-c", SERIAL_FAMILIES, str(d), crit, str(ROOT), str(n)], env=env(),
                               capture_output=True, text=True, cwd=scratch, check=True)
            texts.append((r.stdout.strip(), round(time.monotonic() - t0, 1)))
        fams = json.loads(texts[1][0])
        populated = len(fams) == {"A3": 24, "A4": 16}[crit] and all(f["complete"] and f["trials_done"] == n
                                                                    for f in fams)
        same = texts[0][0] == texts[1][0]
        out[crit] = {"n": n, "equal_as_text": same, "families_complete": populated,
                     "sha256": [sha(t) for t, _ in texts], "seconds_old_new": [s for _, s in texts]}
        ok &= same and populated
    out["pass"] = bool(ok)
    return out


def skip_ahead_cost(repeats: int = 5) -> dict[str, Any]:
    """Seconds per discarded standard normal when a unit is positioned (draw and discard), N = 2^14 and 2^16."""
    import numpy as np
    out = {}
    for size in (2 ** 14, 2 ** 16):
        per = []
        for _ in range(repeats):
            rng = np.random.default_rng(np.random.SeedSequence(ROOT).spawn(24)[0])
            k = 400 if size == 2 ** 14 else 100
            t0 = time.perf_counter()
            for _ in range(k):
                rng.standard_normal(size)
            per.append((time.perf_counter() - t0) / (k * size))
        out[str(size)] = {"ns_per_variate": [round(v * 1e9, 2) for v in per], "loadavg": loadavg()}
    return out


def row_memory(captures: int = 48000) -> dict[str, Any]:
    """Bytes the parent needs to hold the per-capture rows of a full A3 phase (48 000 captures), measured with
    tracemalloc on rows of the A3 shape (four fields) after a JSON round trip, as resumed units are held."""
    import tracemalloc
    row = {"covered": True, "valid": True, "p_error": 1.2345678901234567e-07, "se": 3.456789012345678e-06}
    text = json.dumps([dict(row, p_error=row["p_error"] * (1 + i * 1e-9)) for i in range(captures)])
    tracemalloc.start()
    rows = json.loads(text)
    size, _ = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    del rows
    return {"captures": captures, "mib": round(size / 2 ** 20, 1)}


# ------------------------------------------------------------------------------------------------------ main
def label_root(label: str) -> int:
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16) % 2 ** 63


def main(argv: list[str]) -> int:
    if argv[:1] == ["_spawn-harness"]:                 # workers started afresh, as on macOS and Windows
        sys.path.insert(0, str(HARNESS.parent))
        import binding_evaluation as B
        multiprocessing.set_start_method("spawn", force=True)
        return B.main(argv[1:])
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", type=Path, required=True, help="a directory outside the repository")
    a = ap.parse_args(argv)
    scratch = a.scratch.resolve()
    if scratch.is_relative_to(REPO):
        raise SystemExit("--scratch must lie outside the repository")
    if OUT.exists():
        raise SystemExit(f"{OUT} exists: written once")
    assert label_root(LABEL) == ROOT, "the root does not re-derive from its label"
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"], capture_output=True,
                                text=True).stdout.strip())
    os.nice(10)                                         # a shared machine: yield to everything else
    scratch.mkdir(parents=True, exist_ok=True)
    rec_name = {c: f"{c}_rehearsal_{ROOT}.json" for c in ("A3", "A4")}
    runs: list[dict[str, Any]] = []
    k = [0]

    def harness(name: str, crit: str, n: int, extra: list[str], **kw: Any) -> dict[str, Any]:
        k[0] += 1
        out_dir = scratch / f"{k[0]:02d}_{name}"
        r = run(["--criterion", crit, "--rehearsal", "--label", LABEL, "--reduced-n", str(n), "--out-dir",
                 str(out_dir), *extra], **kw)
        r.update(name=name, criterion=crit, n=n, sequence=k[0])
        path = out_dir / rec_name[crit]
        if path.is_file():
            rec = json.loads(path.read_text(encoding="utf-8"))
            r["record_sha256_without_timing_and_parallel"] = sha(canonical(rec))
            r["families_sha256"] = sha(json.dumps(rec["families"], sort_keys=True, separators=(",", ":")))
            r["record_root"], r["record_outcome"] = rec["root"], rec["outcome"]
            r["families_complete"] = (len(rec.get("families", [])) == {"A3": 24, "A4": 16}[crit]
                                      and all(f["complete"] and f["trials_done"] == n for f in rec["families"]))
            r["harness_timing"] = {k2: v for k2, v in rec["timing"].items() if k2 not in ("unit_seconds",
                                                                                          "family_seconds")}
            r["population_seconds"] = round(rec["timing"]["total_seconds"] - rec["timing"]["deterministic_gate_seconds"], 2)
            if "parallel" in rec:
                r["unit_log_sha256"] = sha(json.dumps(rec["parallel"]["unit_log"], sort_keys=True))
                r["units"] = rec["parallel"]["units"]
            r["_record"] = rec
        runs.append(r)
        print(f"{k[0]:02d} {name:12s} {crit} exit {r['exit_code']} wall {r['wall_seconds']:7.1f} s "
              f"population {r.get('population_seconds', '-')} s load {r['loadavg_before']} -> {r['loadavg_after']} "
              f"other cpu {r['cpu_seconds_of_other_processes']} s", flush=True)
        return r

    started = time.time()
    eq0 = serial_default_against_bcb76c9(scratch)
    print("EQ-0", eq0["pass"], flush=True)
    # 1. timing, interleaved and rotated, REPEATS times (each run also counts for equivalence)
    for rep in range(REPEATS):
        order = TIMED[rep % len(TIMED):] + TIMED[:rep % len(TIMED)]
        for name, extra in order:
            harness(name, "A3", N_A3, extra)
    # 2. further equivalence configurations
    ck_b1 = scratch / "ck_B1"
    b1 = harness("U2-B1-ck", "A3", N_A3, ["--block-size", "1", "--jobs", "2", "--checkpoint-dir", str(ck_b1)])
    harness("U2-B3", "A3", N_A3, ["--block-size", "3", "--jobs", "2"])
    harness("U2-B2-spawn", "A3", N_A3, ["--block-size", "2", "--jobs", "2"], spawn=True)
    for name, extra in (("S", []), ("U2-B1", ["--block-size", "1", "--jobs", "2"]),
                        ("U2-B3", ["--block-size", "3", "--jobs", "2"])):
        harness(name, "A4", N_A4, extra)
    # 3. failure recovery (A3, block 2, 2 workers, checkpoint directory)
    unit_args = ["--block-size", "2", "--jobs", "2"]
    total = 24 * math.ceil(N_A3 / 2)                    # units of an A3 run at block size 2
    ck1 = scratch / "ck_worker_killed"
    harness("K1-kill-worker", "A3", N_A3, unit_args + ["--checkpoint-dir", str(ck1)],
            kill={"after_units": 6, "dir": ck1, "what": "worker"})
    k1_tmp = sorted(p.name for p in ck1.glob("*.tmp"))
    k1_stored = len(list(ck1.glob("*.json")))
    harness("K1-resume", "A3", N_A3, unit_args + ["--checkpoint-dir", str(ck1)])
    ck2 = scratch / "ck_group_killed"
    harness("K2-kill-group", "A3", N_A3, unit_args + ["--checkpoint-dir", str(ck2)],
            kill={"after_units": 6, "dir": ck2, "what": "group"})
    k2_stored = len(list(ck2.glob("*.json")))
    harness("K2-resume", "A3", N_A3, unit_args + ["--checkpoint-dir", str(ck2)])
    ck3 = scratch / "ck_damaged"
    shutil.copytree(ck1, ck3)
    victim = sorted(ck3.glob("*.json"))[17]
    stored = json.loads(victim.read_text(encoding="utf-8"))
    stored["unit"]["rows"][0]["p_error"] = stored["unit"]["rows"][0].get("p_error", 0.0) * (1 + 2 ** -40)
    victim.write_text(json.dumps(stored), encoding="utf-8")
    harness("K3-damaged", "A3", N_A3, unit_args + ["--checkpoint-dir", str(ck3)])
    victim.unlink()
    harness("K3-resume", "A3", N_A3, unit_args + ["--checkpoint-dir", str(ck3)])
    finished = time.time()

    # ------------------------------------------------------------------------------ checks (stated in §8)
    def runs_of(crit: str, ok_only: bool = True) -> list[dict[str, Any]]:
        return [r for r in runs if r["criterion"] == crit and (not ok_only or "_record" in r)]
    a3, a4 = runs_of("A3"), runs_of("A4")
    by = {r["name"]: r for r in runs if r["criterion"] == "A3"}
    checks: dict[str, dict[str, Any]] = {"EQ-0": {"what": "the serial default path of this commit gives the "
                                                          "families of the harness of bcb76c9, as text", **eq0}}
    h3 = {r["record_sha256_without_timing_and_parallel"] for r in a3}
    checks["EQ-1"] = {"what": "every completed A3 run gives the same record apart from timing and parallel",
                      "runs": len(a3), "distinct_hashes": len(h3),
                      "every_family_complete": all(r["families_complete"] for r in a3),
                      "pass": len(h3) == 1 and len(a3) == 4 * REPEATS + 6 and all(r["families_complete"] for r in a3)}
    h4 = {r["record_sha256_without_timing_and_parallel"] for r in a4}
    checks["EQ-2"] = {"what": "every A4 run gives the same record apart from timing and parallel",
                      "runs": len(a4), "distinct_hashes": len(h4),
                      "every_family_complete": all(r["families_complete"] for r in a4),
                      "pass": len(h4) == 1 and len(a4) == 3 and all(r["families_complete"] for r in a4)}
    logs: dict[tuple[str, int], set[str]] = {}
    for r in a3 + a4:
        if "unit_log_sha256" in r:
            bs = int(r["args"][r["args"].index("--block-size") + 1])
            logs.setdefault((r["criterion"], bs), set()).add(r["unit_log_sha256"])
    checks["EQ-3"] = {"what": "the unit log is the same for every unit-mode run of one criterion and block size",
                      "groups": {f"{c} B={b}": len(v) for (c, b), v in sorted(logs.items())},
                      "pass": all(len(v) == 1 for v in logs.values())}
    agg = independent_aggregation(ck_b1, b1["_record"], N_A3, 1)
    checks["AG-1"] = {"what": "every family count and A3(b) statistic of the B = 1 record recomputed independently "
                              "from its checkpoint rows (counts exactly, floats to 1e-12 relative)", **agg,
                      "pass": not agg["mismatches"] and agg["units"] == 24 * N_A3}
    checks["AG-2"] = {"what": "every checkpoint checksum and the stream-fingerprint chain verified independently",
                      "pass": not agg["checksums_failed"] and agg["stream_chain_holds"]
                      and agg["blocks_cover_every_capture_once"]}
    s_hash = next(iter(h3)) if len(h3) == 1 else None
    k1, k1r = by["K1-kill-worker"], by["K1-resume"]
    checks["RC-1"] = {"what": "a worker killed by SIGKILL: exit 3 within the limit, no record, units kept; the "
                              "restart resumes them and gives the uninterrupted record",
                      "exit_code": k1["exit_code"], "wall_seconds": k1["wall_seconds"], "killed": k1["killed"],
                      "units_stored": k1_stored, "temporary_files_left": k1_tmp,
                      "units_resumed": len(k1r.get("harness_timing", {}).get("units_resumed", [])),
                      "pass": k1["exit_code"] == 3 and "_record" not in k1 and k1["killed"] is not None
                      and "ABORTED" in k1["stderr_tail"] and 0 < k1_stored < total
                      and k1r.get("record_sha256_without_timing_and_parallel") == s_hash
                      and len(k1r["harness_timing"]["units_resumed"]) == k1_stored}
    k2, k2r = by["K2-kill-group"], by["K2-resume"]
    checks["RC-2"] = {"what": "the parent and its workers killed together: the restart resumes and gives the "
                              "uninterrupted record", "exit_code": k2["exit_code"], "killed": k2["killed"],
                      "units_stored": k2_stored,
                      "units_resumed": len(k2r.get("harness_timing", {}).get("units_resumed", [])),
                      "pass": k2["exit_code"] == -signal.SIGKILL and "_record" not in k2 and 0 < k2_stored < total
                      and k2r.get("record_sha256_without_timing_and_parallel") == s_hash
                      and len(k2r["harness_timing"]["units_resumed"]) == k2_stored}
    k3, k3r = by["K3-damaged"], by["K3-resume"]
    checks["RC-3"] = {"what": "a checkpoint altered in one bit of the mantissa of one value is refused by name; "
                              "after removing that file the restart recomputes that unit only and gives the "
                              "uninterrupted record", "exit_code": k3["exit_code"], "damaged_file": victim.name,
                      "pass": k3["exit_code"] == 2 and "damaged" in k3["stderr_tail"] and victim.name in
                      k3["stderr_tail"].replace("\n", "")
                      and k3r.get("record_sha256_without_timing_and_parallel") == s_hash
                      and len(k3r["harness_timing"]["units_resumed"]) == total - 1}
    for r in runs:
        r.pop("_record", None)
    summary = {
        "content": "M2.5 unit mode, round 13: equivalence, timing, memory, aggregation, recovery (scaled down)",
        "evidence": "none for any criterion: throwaway rehearsal root, reduced n; nothing binding",
        "root": ROOT, "root_label": LABEL, "root_used": True, "git_head": head, "tree_dirty": dirty,
        "n_per_family": {"A3": N_A3, "A4": N_A4}, "repeats_of_timed_configurations": REPEATS,
        "machine": {"nproc": os.cpu_count(), "affinity": len(os.sched_getaffinity(0)),
                    "note": "a shared 2-CPU container with other sessions' jobs: every figure is indicative"},
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
        "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(finished)),
        "checks": checks, "overall": "PASS" if all(c["pass"] for c in checks.values()) else "FAIL",
        "skip_ahead_cost": skip_ahead_cost(), "row_memory_full_phase": row_memory(),
        "checkpoint_bytes": {"files": len(list(ck_b1.glob("*.json"))),
                             "bytes": sum(p.stat().st_size for p in ck_b1.glob("*.json")),
                             "captures": 24 * N_A3},
        "runs": runs}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "x", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(summary, indent=1) + "\n")
    print(json.dumps({k2: v["pass"] for k2, v in checks.items()}), summary["overall"], OUT)
    return 0 if summary["overall"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
