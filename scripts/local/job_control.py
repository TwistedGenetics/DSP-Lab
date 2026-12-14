#!/usr/bin/env python3
"""Enforceable resource ceilings for local DSP-Lab workloads: Windows job objects (M2.5; design
docs/M2_5_CPU_RESOURCE_CEILING_R17.md s3-s5, reviewer finding F-R16-11; V1.0 direction s5). Standard library only.

Windows (the target, the owner's i9): every workload runs inside a job object created and limited BEFORE the workload
can start anything:
  CPU ceiling          CPU rate control ENABLE | HARD_CAP, CpuRate = cap x 100 (system-relative share of all logical
                       processors; binds even when cores are idle). Profiles: BENCH-LP (cap 100, rate control not
                       applied: the job is used for containment only) and SAFE-n (cap n %, 5 <= n <= 100; default
                       SAFE-50)
  worker ceiling       job active-process limit
  memory ceiling       job memory limit (committed memory of all processes together; an allocation beyond it fails)
  low priority         job priority class BELOW_NORMAL (enforced on every process of the job)
  containment          every descendant is in the job; breakaway is not permitted (BREAKAWAY_OK and
                       SILENT_BREAKAWAY_OK are never set)
  kill on close        KILL_ON_JOB_CLOSE: when the last job handle closes (including the launcher dying), every
                       process of the job ends
  race-free start      the workload is started through a trampoline (`python -I -c`) that waits on its standard input
                       before running anything; the launcher assigns the trampoline to the job, checks IsProcessInJob,
                       and only then writes the release line. No grandchild can exist before the job does.
                       F-V1-7 (RC2 review): a venv's python.exe is a redirector that starts the base interpreter as
                       a child at once, possibly before the assignment, so that child (which runs the workload) could
                       stay outside the job. The trampoline therefore runs on the base interpreter, and after the
                       release line it opens the job by its unique name and checks its OWN membership
                       (IsProcessInJob); not in the job, or not verifiable: exit 2, nothing run (fail closed)
  cancellation         CTRL_BREAK to the workload's process group, a grace period, then TerminateJobObject
  accounting           user and kernel CPU time, processes, peak job memory, limit notifications (completion port)

POSIX (macOS, Linux): no job object. A CPU ceiling is NOT ENFORCEABLE: a request for one is refused, never claimed.
Priority, the worker cap and the sampled memory stop of the callers stay as they are.

The launcher (the guard or the scaling package) stays OUTSIDE the job, so its watchdog and cancellation are never
throttled by the cap.
"""
from __future__ import annotations

import ctypes
import io
import json
import os
import platform
import re
import subprocess
import sys
import time
import uuid
from dataclasses import asdict, dataclass
from typing import Any

WINDOWS = os.name == "nt"
CAP_MIN, CAP_MAX = 5, 100
DEFAULT_PROFILE = "SAFE-50"
BENCH = "BENCH-LP"
NOT_ENFORCEABLE = "not enforceable on this platform"
RELEASE_LINE = b"GO\n"
REFUSED_BY_TRAMPOLINE = 2          # the trampoline never ran the command (no release line, or not in its job)
ERROR_ALREADY_EXISTS = 183

# Portable fixed-width types (ctypes.wintypes.DWORD is 8 bytes on LP64 POSIX; these match Windows x64 everywhere, so
# the structure layouts can be checked on any 64-bit platform).
DWORD, WORD, BOOL, HANDLE, SIZE_T, INT64, UINT64 = (ctypes.c_uint32, ctypes.c_uint16, ctypes.c_int32, ctypes.c_void_p,
                                                    ctypes.c_size_t, ctypes.c_int64, ctypes.c_uint64)


class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", INT64), ("PerJobUserTimeLimit", INT64), ("LimitFlags", DWORD),
                ("MinimumWorkingSetSize", SIZE_T), ("MaximumWorkingSetSize", SIZE_T), ("ActiveProcessLimit", DWORD),
                ("Affinity", SIZE_T), ("PriorityClass", DWORD), ("SchedulingClass", DWORD)]


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [(n, UINT64) for n in ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                                      "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION), ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", SIZE_T), ("JobMemoryLimit", SIZE_T), ("PeakProcessMemoryUsed", SIZE_T),
                ("PeakJobMemoryUsed", SIZE_T)]


class JOBOBJECT_CPU_RATE_CONTROL_INFORMATION(ctypes.Structure):
    _fields_ = [("ControlFlags", DWORD), ("CpuRate", DWORD)]           # CpuRate: the first member of the union


class JOBOBJECT_BASIC_ACCOUNTING_INFORMATION(ctypes.Structure):
    _fields_ = [("TotalUserTime", INT64), ("TotalKernelTime", INT64), ("ThisPeriodTotalUserTime", INT64),
                ("ThisPeriodTotalKernelTime", INT64), ("TotalPageFaultCount", DWORD), ("TotalProcesses", DWORD),
                ("ActiveProcesses", DWORD), ("TotalTerminatedProcesses", DWORD)]


class JOBOBJECT_ASSOCIATE_COMPLETION_PORT(ctypes.Structure):
    _fields_ = [("CompletionKey", ctypes.c_void_p), ("CompletionPort", HANDLE)]


# Information classes, limit flags, rate-control flags, messages
JobObjectBasicAccountingInformation, JobObjectAssociateCompletionPortInformation = 1, 7
JobObjectExtendedLimitInformation, JobObjectCpuRateControlInformation = 9, 15
LIMIT_ACTIVE_PROCESS, LIMIT_PRIORITY_CLASS, LIMIT_JOB_MEMORY = 0x8, 0x20, 0x200
LIMIT_DIE_ON_UNHANDLED_EXCEPTION, LIMIT_BREAKAWAY_OK, LIMIT_SILENT_BREAKAWAY_OK = 0x400, 0x800, 0x1000
LIMIT_KILL_ON_JOB_CLOSE = 0x2000
CPU_RATE_CONTROL_ENABLE, CPU_RATE_CONTROL_HARD_CAP = 0x1, 0x4
BELOW_NORMAL_PRIORITY_CLASS = 0x4000
CREATE_NEW_PROCESS_GROUP, CREATE_BREAKAWAY_FROM_JOB = 0x200, 0x01000000
MESSAGES = {1: "END_OF_JOB_TIME", 2: "END_OF_PROCESS_TIME", 3: "ACTIVE_PROCESS_LIMIT", 4: "ACTIVE_PROCESS_ZERO",
            6: "NEW_PROCESS", 7: "EXIT_PROCESS", 8: "ABNORMAL_EXIT_PROCESS", 9: "PROCESS_MEMORY_LIMIT",
            10: "JOB_MEMORY_LIMIT", 11: "NOTIFICATION_LIMIT", 12: "JOB_CYCLE_TIME_LIMIT"}
LIMIT_MESSAGES = ("ACTIVE_PROCESS_LIMIT", "PROCESS_MEMORY_LIMIT", "JOB_MEMORY_LIMIT")


class JobError(RuntimeError):
    """A job object could not be created, limited or assigned: the workload is refused, nothing is started."""


# ------------------------------------------------------------------ profiles and limits

def parse_profile(name: str) -> tuple[str, int]:
    """'BENCH-LP' -> cap 100 (rate control not applied); 'SAFE-n' -> cap n, CAP_MIN <= n <= CAP_MAX. ValueError
    otherwise (CRL-T7: the caller refuses with exit 2 before anything starts)."""
    if name == BENCH:
        return BENCH, 100
    m = re.fullmatch(r"SAFE-(\d{1,3})", name or "")
    if not m:
        raise ValueError(f"unknown resource profile {name!r}: use {BENCH} or SAFE-n ({CAP_MIN} <= n <= {CAP_MAX})")
    return f"SAFE-{int(m.group(1))}", validate_cap(int(m.group(1)))


def validate_cap(cap: Any) -> int:
    if isinstance(cap, bool) or not isinstance(cap, int) or not CAP_MIN <= cap <= CAP_MAX:
        raise ValueError(f"CPU cap {cap!r} outside {CAP_MIN}..{CAP_MAX} % (whole percent)")
    return cap


@dataclass
class Limits:
    cpu_cap_percent: int = 100            # 100: no rate control (BENCH-LP); otherwise a hard cap
    max_memory_bytes: int | None = None   # job memory limit
    max_active_processes: int | None = None
    below_normal: bool = True

    def describe(self) -> dict[str, Any]:
        d = asdict(self)
        d["cpu_ceiling"] = ((f"hard cap {self.cpu_cap_percent} % of all logical processors (job CPU rate control)"
                             if self.cpu_cap_percent < 100 else "none (100 %: job used for containment only)")
                            if WINDOWS else NOT_ENFORCEABLE)
        return d


def refuse_on_posix(limits: Limits) -> str | None:
    """POSIX: the reason a CPU ceiling request is refused (CRL-T8), or None when no ceiling is requested."""
    if not WINDOWS and limits.cpu_cap_percent < 100:
        return f"CPU ceiling of {limits.cpu_cap_percent} % requested: {NOT_ENFORCEABLE} ({sys.platform})"
    return None


# ------------------------------------------------------------------ trampoline (race-free attachment)

TRAMPOLINE = (
    "import json, signal, subprocess, sys\n"
    "for _n in ('SIGINT', 'SIGBREAK'):\n"
    "    if hasattr(signal, _n):\n"
    "        signal.signal(getattr(signal, _n), signal.SIG_IGN)\n"
    "if sys.stdin.readline() != 'GO\\n':\n"
    "    sys.exit(2)\n"
    "if len(sys.argv) > 2:\n"
    "    if sys.platform != 'win32':\n"
    "        sys.stderr.write('REFUSED: job membership cannot be verified on this platform\\n'); sys.exit(2)\n"
    "    import ctypes\n"
    "    k = ctypes.WinDLL('kernel32', use_last_error=True)\n"
    "    k.OpenJobObjectW.restype, k.OpenJobObjectW.argtypes = ctypes.c_void_p, [ctypes.c_uint32, ctypes.c_int32, "
    "ctypes.c_wchar_p]\n"
    "    k.IsProcessInJob.restype = ctypes.c_int32\n"
    "    k.IsProcessInJob.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int32)]\n"
    "    k.CloseHandle.argtypes = [ctypes.c_void_p]\n"
    "    h, r = k.OpenJobObjectW(0x0004, 0, sys.argv[2]), ctypes.c_int32(0)\n"
    "    ok = bool(h) and bool(k.IsProcessInJob(ctypes.c_void_p(-1), h, ctypes.byref(r))) and bool(r.value)\n"
    "    if h:\n"
    "        k.CloseHandle(h)\n"
    "    if not ok:\n"
    "        sys.stderr.write('REFUSED: the trampoline is not in its job\\n'); sys.exit(2)\n"
    "rc = subprocess.call(json.loads(sys.argv[1]), stdin=subprocess.DEVNULL)\n"
    "sys.exit(rc if rc >= 0 else 128 - rc)\n")


def trampoline_python() -> str:
    """The interpreter for the trampoline. In a Windows venv, ``sys.executable`` is a redirector that starts the base
    interpreter as a child immediately (F-V1-7), so the base interpreter is used, as multiprocessing does; it runs only
    the standard library with -I. Elsewhere, ``sys.executable``."""
    base = getattr(sys, "_base_executable", None)
    if WINDOWS and base and os.path.isfile(base) and os.path.normcase(base) != os.path.normcase(sys.executable):
        return base
    return sys.executable


def trampoline_argv(cmd: list[str], python: str | None = None, job_name: str | None = None) -> list[str]:
    """The trampoline: an isolated interpreter that ignores Ctrl+C / Ctrl+Break itself (so it can report the
    workload's exit code), waits for exactly the release line on its standard input, then runs ``cmd`` (standard
    input closed) and exits with its code. End of input without the release line (the launcher refused or died):
    exit 2, nothing run. With ``job_name`` it first verifies that it is itself in that job (Windows; elsewhere a job
    name is refused): exit 2, nothing run, when it is not or cannot tell."""
    return [python or trampoline_python(), "-I", "-c", TRAMPOLINE, json.dumps(list(cmd)),
            *([job_name] if job_name else [])]


# ------------------------------------------------------------------ Windows job object

def _k32():
    k = ctypes.WinDLL("kernel32", use_last_error=True)                  # type: ignore[attr-defined]
    proto = {
        "CreateJobObjectW": (HANDLE, [ctypes.c_void_p, ctypes.c_wchar_p]),
        "SetInformationJobObject": (BOOL, [HANDLE, ctypes.c_int, ctypes.c_void_p, DWORD]),
        "QueryInformationJobObject": (BOOL, [HANDLE, ctypes.c_int, ctypes.c_void_p, DWORD, ctypes.POINTER(DWORD)]),
        "AssignProcessToJobObject": (BOOL, [HANDLE, HANDLE]),
        "IsProcessInJob": (BOOL, [HANDLE, HANDLE, ctypes.POINTER(BOOL)]),
        "TerminateJobObject": (BOOL, [HANDLE, ctypes.c_uint]),
        "CloseHandle": (BOOL, [HANDLE]),
        "CreateIoCompletionPort": (HANDLE, [HANDLE, HANDLE, ctypes.c_size_t, DWORD]),
        "GetQueuedCompletionStatus": (BOOL, [HANDLE, ctypes.POINTER(DWORD), ctypes.POINTER(ctypes.c_size_t),
                                             ctypes.POINTER(ctypes.c_void_p), DWORD]),
        "GetLogicalProcessorInformationEx": (BOOL, [ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(DWORD)]),
        "GetActiveProcessorCount": (DWORD, [WORD]),
    }
    for name, (res, args) in proto.items():
        f = getattr(k, name)
        f.restype, f.argtypes = res, args
    return k


def _fail(what: str) -> JobError:
    return JobError(f"{what} failed (Windows error {ctypes.get_last_error()})")     # type: ignore[attr-defined]


class Job:
    """One job object with every limit applied at construction. Windows only."""

    def __init__(self, limits: Limits):
        if not WINDOWS:
            raise JobError(f"job objects: {NOT_ENFORCEABLE}")
        self.limits, self.k = limits, _k32()
        # Unique session-local name, so the trampoline can verify its own membership (F-V1-7); not inheritable, so no
        # child keeps the job open. A name that already exists is refused (never join a job somebody else made).
        self.name = f"Local\\dsplab-job-{os.getpid()}-{uuid.uuid4().hex}"
        ctypes.set_last_error(0)                                          # type: ignore[attr-defined]
        self.handle = self.k.CreateJobObjectW(None, self.name)
        if not self.handle:
            raise _fail("CreateJobObjectW")
        if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:              # type: ignore[attr-defined]
            self.k.CloseHandle(self.handle)
            raise JobError(f"CreateJobObjectW: {self.name} already exists")
        self.port, self.msg_counts, self.active, self.peak_active = None, {}, 0, 0
        try:
            self._limit(limits)
            self._associate_port()
        except BaseException:
            self.close()
            raise

    def _limit(self, lim: Limits) -> None:
        x = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        flags = LIMIT_KILL_ON_JOB_CLOSE | LIMIT_DIE_ON_UNHANDLED_EXCEPTION       # breakaway flags never set
        if lim.below_normal:
            flags |= LIMIT_PRIORITY_CLASS
            x.BasicLimitInformation.PriorityClass = BELOW_NORMAL_PRIORITY_CLASS
        if lim.max_active_processes is not None:
            flags |= LIMIT_ACTIVE_PROCESS
            x.BasicLimitInformation.ActiveProcessLimit = int(lim.max_active_processes)
        if lim.max_memory_bytes is not None:
            flags |= LIMIT_JOB_MEMORY
            x.JobMemoryLimit = int(lim.max_memory_bytes)
        x.BasicLimitInformation.LimitFlags = flags
        if not self.k.SetInformationJobObject(self.handle, JobObjectExtendedLimitInformation, ctypes.byref(x),
                                              ctypes.sizeof(x)):
            raise _fail("SetInformationJobObject(extended limits)")
        if lim.cpu_cap_percent < 100:
            c = JOBOBJECT_CPU_RATE_CONTROL_INFORMATION(CPU_RATE_CONTROL_ENABLE | CPU_RATE_CONTROL_HARD_CAP,
                                                       validate_cap(lim.cpu_cap_percent) * 100)
            if not self.k.SetInformationJobObject(self.handle, JobObjectCpuRateControlInformation, ctypes.byref(c),
                                                  ctypes.sizeof(c)):
                raise _fail("SetInformationJobObject(CPU rate control, hard cap)")

    def _associate_port(self) -> None:
        port = self.k.CreateIoCompletionPort(HANDLE(-1), None, 0, 1)
        if not port:
            raise _fail("CreateIoCompletionPort")
        self.port = port
        a = JOBOBJECT_ASSOCIATE_COMPLETION_PORT(None, port)
        if not self.k.SetInformationJobObject(self.handle, JobObjectAssociateCompletionPortInformation,
                                              ctypes.byref(a), ctypes.sizeof(a)):
            raise _fail("SetInformationJobObject(completion port)")

    # -- processes
    def assign(self, proc: subprocess.Popen) -> None:
        h = HANDLE(int(proc._handle))                                       # noqa: SLF001 - Popen's process handle
        if not self.k.AssignProcessToJobObject(self.handle, h):
            raise _fail("AssignProcessToJobObject")
        if not self.contains(proc):
            raise JobError("IsProcessInJob: the process is not in the job after assignment")

    def contains(self, proc_or_handle: Any) -> bool:
        h = proc_or_handle._handle if hasattr(proc_or_handle, "_handle") else proc_or_handle  # noqa: SLF001
        r = BOOL(0)
        if not self.k.IsProcessInJob(HANDLE(int(h)), self.handle, ctypes.byref(r)):
            raise _fail("IsProcessInJob")
        return bool(r.value)

    def terminate(self, exit_code: int = 1) -> bool:
        return bool(self.handle) and bool(self.k.TerminateJobObject(self.handle, exit_code))

    # -- accounting and notifications
    def poll_messages(self) -> list[tuple[str, int]]:
        """Drain the completion port (never blocks). Returns (message, process id) pairs and keeps counts."""
        out: list[tuple[str, int]] = []
        if not self.port:
            return out
        n, key, ov = DWORD(0), ctypes.c_size_t(0), ctypes.c_void_p(None)
        while self.k.GetQueuedCompletionStatus(self.port, ctypes.byref(n), ctypes.byref(key), ctypes.byref(ov), 0):
            name = MESSAGES.get(n.value, f"MESSAGE_{n.value}")
            out.append((name, int(ov.value or 0)))
            self.msg_counts[name] = self.msg_counts.get(name, 0) + 1
            if name == "NEW_PROCESS":
                self.active += 1
                self.peak_active = max(self.peak_active, self.active)
            elif name in ("EXIT_PROCESS", "ABNORMAL_EXIT_PROCESS"):
                self.active = max(0, self.active - 1)
        return out

    def limit_violations(self) -> list[str]:
        self.poll_messages()
        return [m for m in LIMIT_MESSAGES if self.msg_counts.get(m)]

    def accounting(self) -> dict[str, Any]:
        self.poll_messages()
        b, x, got = JOBOBJECT_BASIC_ACCOUNTING_INFORMATION(), JOBOBJECT_EXTENDED_LIMIT_INFORMATION(), DWORD(0)
        if not self.k.QueryInformationJobObject(self.handle, JobObjectBasicAccountingInformation, ctypes.byref(b),
                                                ctypes.sizeof(b), ctypes.byref(got)):
            raise _fail("QueryInformationJobObject(accounting)")
        if not self.k.QueryInformationJobObject(self.handle, JobObjectExtendedLimitInformation, ctypes.byref(x),
                                                ctypes.sizeof(x), ctypes.byref(got)):
            raise _fail("QueryInformationJobObject(extended limits)")
        return {"user_s": b.TotalUserTime / 1e7, "kernel_s": b.TotalKernelTime / 1e7,
                "total_processes": b.TotalProcesses, "active_processes": b.ActiveProcesses,
                "terminated_processes": b.TotalTerminatedProcesses, "peak_active_processes": self.peak_active,
                "peak_job_memory_bytes": int(x.PeakJobMemoryUsed),
                "peak_process_memory_bytes": int(x.PeakProcessMemoryUsed), "messages": dict(self.msg_counts)}

    def close(self) -> None:
        """Close the job (KILL_ON_JOB_CLOSE ends every process still in it) and the completion port."""
        for attr in ("handle", "port"):
            h = getattr(self, attr, None)
            if h:
                self.k.CloseHandle(h)
                setattr(self, attr, None)

    def __enter__(self) -> "Job":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()


def launch_in_job(cmd: list[str], limits: Limits, **popen_kw: Any) -> tuple[subprocess.Popen, Job]:
    """Windows: create and limit the job, start the trampoline (new process group, BELOW_NORMAL), assign it to the job,
    verify IsProcessInJob, then release it. On any failure the trampoline is terminated before it ran anything and
    JobError is raised (callers refuse with exit 2). The caller owns the job and must close it."""
    if not WINDOWS:
        raise JobError(f"job objects: {NOT_ENFORCEABLE}")
    job = Job(limits)
    flags = popen_kw.pop("creationflags", 0) | CREATE_NEW_PROCESS_GROUP | BELOW_NORMAL_PRIORITY_CLASS
    try:
        p = subprocess.Popen(trampoline_argv(cmd, job_name=job.name), stdin=subprocess.PIPE, creationflags=flags,
                             **popen_kw)
    except BaseException:
        job.close()
        raise
    try:
        job.assign(p)
        p.stdin.write(RELEASE_LINE.decode() if isinstance(p.stdin, io.TextIOBase) else RELEASE_LINE)  # type: ignore
        p.stdin.flush()                                                 # type: ignore[union-attr]
        p.stdin.close()                                                 # type: ignore[union-attr]
    except BaseException:
        p.kill()
        p.wait()
        job.close()
        raise
    return p, job


# ------------------------------------------------------------------ measurement helpers

def cpu_shares(cpu_seconds: float, wall_seconds: float, workers: int, logical: int,
               cap_percent: int | None) -> dict[str, Any]:
    """The three quantities kept apart (design s2): system-relative CPU (share of all logical processors),
    worker-relative CPU (share of W fully busy workers; approximate on hybrid processors) and whether the cap bound
    (system-relative >= cap - 2 points). Scheduling priority is recorded elsewhere and is never a limit."""
    if wall_seconds <= 0 or logical <= 0 or workers <= 0:
        return {"system_relative_cpu_percent": None, "worker_relative_cpu_percent": None, "cap_bound": None}
    sysrel = 100.0 * cpu_seconds / (wall_seconds * logical)
    return {"system_relative_cpu_percent": round(sysrel, 2),
            "worker_relative_cpu_percent": round(100.0 * cpu_seconds / (wall_seconds * workers), 2),
            "cap_bound": cap_percent is not None and sysrel >= cap_percent - 2.0}


def cpu_topology() -> dict[str, Any]:
    """CPU model, logical processors and (Windows) cores per efficiency class, so worker-relative figures on a hybrid
    processor are labelled approximate."""
    t: dict[str, Any] = {"model": platform.processor() or platform.machine(), "logical": os.cpu_count()}
    if WINDOWS:
        try:
            k = _k32()
            t["logical_all_groups"] = int(k.GetActiveProcessorCount(0xFFFF))
            n = DWORD(0)
            k.GetLogicalProcessorInformationEx(0, None, ctypes.byref(n))        # RelationProcessorCore = 0
            buf = ctypes.create_string_buffer(n.value)
            if not k.GetLogicalProcessorInformationEx(0, buf, ctypes.byref(n)):
                raise _fail("GetLogicalProcessorInformationEx")
            raw, off, classes = buf.raw[:n.value], 0, {}
            while off + 32 <= len(raw):
                size = int.from_bytes(raw[off + 4:off + 8], "little")
                eff, groups = raw[off + 9], int.from_bytes(raw[off + 30:off + 32], "little")
                logical = sum(bin(int.from_bytes(raw[off + 32 + 16 * g:off + 40 + 16 * g], "little")).count("1")
                              for g in range(groups))
                c = classes.setdefault(f"efficiency_class_{eff}", {"cores": 0, "logical": 0})
                c["cores"] += 1
                c["logical"] += logical
                off += size or len(raw)
            t["cores_by_efficiency_class"] = classes
            t["hybrid"] = len(classes) > 1
        except Exception as e:                                          # noqa: BLE001 - recorded, never fatal
            t["topology_error"] = f"{type(e).__name__}: {e}"
    elif sys.platform == "darwin":
        for lvl in (0, 1):
            try:
                v = subprocess.run(["sysctl", "-n", f"hw.perflevel{lvl}.physicalcpu"], capture_output=True,
                                   text=True, timeout=10, check=True).stdout.strip()
                t[f"perflevel{lvl}_physical"] = int(v)
            except Exception:                                           # noqa: BLE001 - absent on some machines
                pass
        t["hybrid"] = "perflevel1_physical" in t
    return t


def probe(limits: Limits) -> tuple[bool, str]:
    """Preflight: can a job with these limits be created here? Nothing is started. POSIX: a CPU ceiling is refused."""
    why = refuse_on_posix(limits)
    if why:
        return False, why
    if not WINDOWS:
        return True, f"no job object on {sys.platform}; CPU ceiling {NOT_ENFORCEABLE}; none requested"
    try:
        with Job(limits):
            return True, "job object created with every limit: " + json.dumps(limits.describe())
    except JobError as e:
        return False, str(e)


def wait_gone(job: Job, timeout_s: float = 2.0) -> int:
    """Seconds-bounded wait until the job has no active process; returns the number still active."""
    t_end = time.monotonic() + timeout_s
    while True:
        left = job.accounting()["active_processes"]
        if left == 0 or time.monotonic() >= t_end:
            return left
        time.sleep(0.05)
