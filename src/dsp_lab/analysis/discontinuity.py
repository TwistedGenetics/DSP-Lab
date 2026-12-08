"""Time-domain discontinuities ("clicks"), dropouts and render comparison (measurement only; no verdict).

Purpose: practical product testing (reported clicks on drum samples, sample retriggering, audio regression). The
Heritage DSP Protection Policy lists "no unintended dropouts or accidental discontinuities" among the genuine-defect
criteria that apply under every profile, and requires characterisation before evaluation. This module therefore only
measures: it reports events with their size, context and class. Whether an event is a defect is decided afterwards,
by profile, by the evaluation layer or the engineer.

Statistic: second-difference prediction error e[n] = x[n] - 2 x[n-1] + x[n-2] (how far sample n departs from the
straight line through the two before it), divided by a local scale: the 97th percentile of |e| in blocks of
SCALE_BLOCK samples, taken as the median over the block and its two neighbours, plus an absolute floor. A high
percentile (not the median) is used so that a stepped signal (8-bit or hold-interpolated playback, intentional
quantisation), whose |e| is zero most of the time and large at every step, sets its own steps as the scale: they do
not stand out, an isolated larger jump does. A click of one to three samples is under 1 % of a block, so it does not
raise its own scale. For a steady sine the score stays near 1; for white Gaussian noise the 97th percentile is
2.17 sigma, so the provisional threshold 4 corresponds to 8.7 sigma.

Classes (context, not verdicts): onset_from_silence, stop_into_silence, within_signal. A drum hit starting from
silence is an onset: it is reported, and it is expected. A jump inside a sounding signal (for example a voice cut
when a sample is retriggered) is within_signal. DEFAULT_THRESHOLD and the windows are provisional method constants.
"""
from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np

from dsp_lab import errors
from dsp_lab.errors import MeasurementError

METHOD_ID = "time.discontinuities"
METHOD_REVISION = 1
DEFAULT_THRESHOLD = 4.0           # provisional
SCALE_BLOCK = 512                 # samples per scale block
SCALE_PERCENTILE = 97.0
MERGE_SAMPLES = 32
CONTEXT_MS = 5.0
SILENCE_DBFS = -80.0
FLOOR_DBFS = -120.0
MIN_DROPOUT_MS = 0.5
ONSET, STOP, WITHIN = "onset_from_silence", "stop_into_silence", "within_signal"


def _mono(x: Any, name: str = "signal") -> np.ndarray:
    a = np.asarray(x, dtype=np.float64)
    if a.ndim != 1:
        raise MeasurementError(errors.BAD_ARGUMENT, f"{name} must be one channel (1-D); analyse channels separately")
    if a.size < 8:
        raise MeasurementError(errors.TOO_SHORT, f"{name} has {a.size} samples; at least 8 are needed")
    if not np.all(np.isfinite(a)):
        raise MeasurementError(errors.NON_FINITE, f"{name} contains NaN or infinity")
    return a


def _db(v: float) -> float:
    return 20.0 * math.log10(v) if v > 0 else -math.inf


def prediction_error(x: np.ndarray) -> np.ndarray:
    """e[n] = x[n] - 2 x[n-1] + x[n-2], with e[0] = e[1] = 0."""
    e = np.zeros_like(x)
    e[2:] = x[2:] - 2.0 * x[1:-1] + x[:-2]
    return e


def local_scale(ae: np.ndarray, block: int = SCALE_BLOCK) -> np.ndarray:
    """Per-sample scale: 97th percentile of |e| per block, median over the block and its two neighbours."""
    nb = max(1, int(math.ceil(ae.size / block)))
    q = np.array([np.percentile(ae[i * block:(i + 1) * block], SCALE_PERCENTILE) for i in range(nb)])
    padded = np.concatenate([[q[min(1, nb - 1)]], q, [q[max(0, nb - 2)]]])
    med = np.median(np.stack([padded[:-2], padded[1:-1], padded[2:]]), axis=0)
    return np.repeat(med, block)[:ae.size]


def texture(x: Any) -> dict[str, Any]:
    """Descriptors of a stepped (held or quantised) signal. Characterisation only: a stepped texture is an intended
    characteristic of 8-bit and vintage-sampler playback, never a finding."""
    a = _mono(x)
    d = np.diff(a)
    active = np.abs(a[1:]) > 10 ** (SILENCE_DBFS / 20)
    held = float(np.mean(d[active] == 0.0)) if np.any(active) else 0.0
    levels = int(np.unique(a).size)
    return {"held_sample_fraction": held, "distinct_levels": levels,
            "note": "descriptive; stepped or coarsely quantised audio is characterised, not judged"}


def scan(x: Any, fs: float, *, threshold: float = DEFAULT_THRESHOLD, scale_block: int = SCALE_BLOCK,
         merge_samples: int = MERGE_SAMPLES) -> dict[str, Any]:
    """Discontinuity events of one channel. Returns events (sample index, time, step, score, context, class) and
    dropouts; no verdict."""
    a = _mono(x)
    if not (fs > 0 and math.isfinite(fs)):
        raise MeasurementError(errors.BAD_ARGUMENT, f"sample rate must be positive, got {fs}")
    if threshold <= 0 or scale_block < 64:
        raise MeasurementError(errors.BAD_ARGUMENT, "threshold must be positive and scale_block >= 64")
    e = prediction_error(a)
    ae = np.abs(e)
    scale = local_scale(ae, scale_block)
    floor = 10 ** (FLOOR_DBFS / 20)
    score = ae / (scale + floor)
    ctx = max(8, int(round(CONTEXT_MS * 1e-3 * fs)))
    silence = 10 ** (SILENCE_DBFS / 20)
    idx = np.flatnonzero(score > threshold)
    events = []
    if idx.size:
        breaks = np.flatnonzero(np.diff(idx) > merge_samples)
        starts = np.concatenate([[0], breaks + 1])
        ends = np.concatenate([breaks, [idx.size - 1]])
        for s, t in zip(starts, ends):
            grp = idx[s:t + 1]
            n = int(grp[np.flatnonzero(ae[grp] >= 0.5 * ae[grp].max())[0]])   # a step shows at n and, negated, at n + 1
            lo, hi = int(grp[0]), int(grp[-1])
            before = a[max(0, lo - 2 - ctx):max(0, lo - 2)]
            after = a[hi + 1:hi + 1 + ctx]
            rb = float(np.sqrt(np.mean(before ** 2))) if before.size else 0.0
            ra = float(np.sqrt(np.mean(after ** 2))) if after.size else 0.0
            cls = ONSET if rb < silence else (STOP if ra < silence else WITHIN)
            events.append({"sample": n, "time_s": n / fs, "first_sample": lo, "last_sample": hi,
                           "step": float(e[n]), "step_dbfs": _db(abs(float(e[n]))),
                           "first_difference": float(a[n] - a[n - 1]), "score": float(score[n]),
                           "local_scale": float(scale[n]), "rms_before_dbfs": _db(rb), "rms_after_dbfs": _db(ra),
                           "step_over_rms_before": (abs(float(e[n])) / rb) if rb > 0 else None, "class": cls})
    return {"method": {"id": METHOD_ID, "revision": METHOD_REVISION}, "fs_hz": float(fs), "n": int(a.size),
            "threshold": float(threshold), "scale_block": int(scale_block), "events": events,
            "counts": {c: sum(1 for ev in events if ev["class"] == c) for c in (ONSET, STOP, WITHIN)},
            "dropouts": dropouts(a, fs), "texture": texture(a), "max_score": float(score.max()),
            "content": "measurement only: events are discontinuities with their context, not defects; an onset from "
                       "silence is expected for a triggered sample; no verdict"}


def dropouts(x: Any, fs: float, *, min_ms: float = MIN_DROPOUT_MS) -> list[dict[str, Any]]:
    """Runs of digital silence (|x| below the floor) of at least min_ms with signal on both sides."""
    a = _mono(x)
    quiet = np.abs(a) <= 10 ** (FLOOR_DBFS / 20)
    ctx = max(8, int(round(CONTEXT_MS * 1e-3 * fs)))
    silence = 10 ** (SILENCE_DBFS / 20)
    out = []
    d = np.diff(np.concatenate([[0], quiet.astype(np.int8), [0]]))
    for s, t in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
        if (t - s) < min_ms * 1e-3 * fs or s == 0 or t == a.size:
            continue
        rb = float(np.sqrt(np.mean(a[max(0, s - ctx):s] ** 2)))
        ra = float(np.sqrt(np.mean(a[t:t + ctx] ** 2)))
        if rb > silence and ra > silence:
            out.append({"first_sample": int(s), "last_sample": int(t - 1), "time_s": s / fs,
                        "duration_ms": (t - s) / fs * 1e3, "rms_before_dbfs": _db(rb), "rms_after_dbfs": _db(ra)})
    return out


def at_triggers(result: dict[str, Any], trigger_times_s: Sequence[float], *, window_ms: float = 3.0
                ) -> list[dict[str, Any]]:
    """For each trigger time, the strongest event within +/- window_ms (or none): what happened at each (re)trigger."""
    fs = result["fs_hz"]
    out = []
    for t in trigger_times_s:
        near = [ev for ev in result["events"] if abs(ev["time_s"] - t) <= window_ms * 1e-3]
        best = max(near, key=lambda ev: ev["score"]) if near else None
        out.append({"trigger_time_s": float(t), "trigger_sample": int(round(t * fs)), "event": best,
                    "class": best["class"] if best else None})
    return out


def compare(reference: Any, candidate: Any, fs: float, *, max_lag: int = 0) -> dict[str, Any]:
    """Sample-domain comparison of two renders of one channel (audio regression): measurement only.

    With max_lag > 0 the integer lag in [-max_lag, max_lag] that minimises the difference energy is applied first
    (positive lag: the candidate is late). Reports bit-exactness, the largest difference, the difference level
    relative to the reference, and where the renders first differ."""
    r, c = _mono(reference, "reference"), _mono(candidate, "candidate")
    if max_lag < 0:
        raise MeasurementError(errors.BAD_ARGUMENT, "max_lag must be >= 0")
    best = (math.inf, 0)
    for lag in range(-int(max_lag), int(max_lag) + 1):
        rr, cc = (r[:r.size - lag] if lag else r, c[lag:]) if lag >= 0 else (r[-lag:], c)
        m = min(rr.size, cc.size)
        if m < 8:
            continue
        en = float(np.sum((rr[:m] - cc[:m]) ** 2)) / m
        if en < best[0]:
            best = (en, lag)
    lag = best[1]
    rr, cc = (r, c[lag:]) if lag >= 0 else (r[-lag:], c)
    m = min(rr.size, cc.size)
    d = cc[:m] - rr[:m]
    nz = np.flatnonzero(d != 0.0)
    ref_rms = float(np.sqrt(np.mean(rr[:m] ** 2)))
    diff_rms = float(np.sqrt(np.mean(d ** 2)))
    return {"method": {"id": "time.render-comparison", "revision": 1}, "fs_hz": float(fs),
            "samples_compared": int(m), "length_reference": int(r.size), "length_candidate": int(c.size),
            "length_equal": r.size == c.size, "lag_samples": int(lag),
            "bit_exact": bool(nz.size == 0 and r.size == c.size and lag == 0),
            "identical_over_compared_span": bool(nz.size == 0),
            "max_abs_difference": float(np.max(np.abs(d))) if m else 0.0,
            "max_abs_difference_dbfs": _db(float(np.max(np.abs(d)))) if m else -math.inf,
            "difference_rms_dbfs": _db(diff_rms),
            "difference_re_reference_db": _db(diff_rms / ref_rms) if ref_rms > 0 and diff_rms > 0 else
            (-math.inf if diff_rms == 0 else None),
            "first_difference_sample": int(nz[0]) if nz.size else None,
            "first_difference_time_s": float(nz[0] / fs) if nz.size else None,
            "differing_samples": int(nz.size),
            "difference_events": scan(d, fs)["events"] if m >= 8 and nz.size else [],
            "content": "measurement only: a difference is not a defect until a regression criterion says so"}


def retrigger(x: Any, fs: float, trigger_samples: Sequence[int], template: Any) -> dict[str, Any]:
    """What happens to the sounding voices when a sample is retriggered (measurement only).

    ``template``: one isolated hit of the same sample from its trigger sample on (a render of a single note, or the
    first hit of the render if nothing overlaps it). The *ideal overlap* is the sum of the template at every
    trigger: every hit rings out in full. The residual, render minus ideal overlap, is what the device did to the
    earlier voices. For each retrigger k >= 1:
      old_voice_expected : the value the earlier voices would have at the trigger sample if left alone
      cut_step           : the residual's prediction error at the trigger (the jump imposed on the earlier voices)
      cut_fraction       : -cut_step / old_voice_expected. About 1: the earlier voice was cut to zero in one sample
                           (a step of the old voice's size: a click in proportion to it). About 0: it continues or
                           is faded smoothly.
      old_voice_remaining_1ms / _5ms : level of what is left of the earlier voices in the first millisecond and at
                           5 ms after the trigger, relative to the ideal (1 continues, 0 gone, between: fading).
    Valid only when every hit is rendered identically (no random start phase, modulation or velocity change);
    otherwise use scan() and at_triggers()."""
    a = _mono(x)
    t = _mono(template, "template")
    trig = [int(v) for v in trigger_samples]
    if any(v < 0 or v >= a.size for v in trig) or sorted(trig) != trig or len(set(trig)) != len(trig):
        raise MeasurementError(errors.BAD_ARGUMENT, "trigger samples must be increasing and inside the signal")
    w1, w5 = max(2, int(round(1e-3 * fs))), max(2, int(round(5e-3 * fs)))
    ideal = np.zeros_like(a)
    rows = []
    for k, v in enumerate(trig):
        if k >= 1 and v >= 3:
            res = a - ideal                       # deviation of the earlier voices from ringing out, up to here
            # the new hit is not yet in ``ideal``: remove it from the render over the windows used below
            m = min(t.size, a.size - v)
            res_after = res[v:v + m] - t[:m]
            seg = np.concatenate([res[v - 2:v], res_after[:1]])
            cut = float(seg[2] - 2.0 * seg[1] + seg[0])
            old = float(ideal[v])

            def remaining(lo: int, hi: int) -> float | None:
                io = ideal[v + lo:v + hi]
                if io.size < 2 or res_after.size < hi:
                    return None
                den = float(np.sqrt(np.mean(io ** 2)))
                return float(np.sqrt(np.mean((io + res_after[lo:hi]) ** 2))) / den if den > 0 else None
            rows.append({"retrigger": k, "sample": v, "time_s": v / fs, "old_voice_expected": old,
                         "old_voice_expected_dbfs": _db(abs(old)), "cut_step": cut, "cut_step_dbfs": _db(abs(cut)),
                         "cut_fraction": (-cut / old) if abs(old) > 10 ** (SILENCE_DBFS / 20) else None,
                         "old_voice_remaining_1ms": remaining(0, w1), "old_voice_remaining_5ms": remaining(w5 - w1, w5)})
        m = min(t.size, a.size - v)
        ideal[v:v + m] += t[:m]
    res = a - ideal
    return {"method": {"id": "time.retrigger", "revision": 1}, "fs_hz": float(fs), "triggers": trig,
            "template_samples": int(t.size), "retriggers": rows, "residual_events": scan(res, fs)["events"],
            "residual_peak_dbfs": _db(float(np.max(np.abs(res)))),
            "content": "measurement only: behaviour of the earlier voices at each retrigger. A cut_fraction near 1 "
                       "is a one-sample cut of a sounding voice; whether cutting, fading or overlapping is intended "
                       "is the product's voice policy (vintage samplers and trackers cut by design) and is not "
                       "decided here"}


def repeat_hit_steps(x: Any, hit_samples: Sequence[int], *, before: int = 6, after: int = 10) -> dict[str, Any]:
    """Largest sample-to-sample step at each hit of a repeated sound, and its ratio to the step at the first hit.

    A sound that is triggered again while it is still sounding should start as it does from silence. If the engine
    instead jumps (an envelope or gain reset on a running oscillator, a voice cut), the step at the repeated hit is
    much larger than the sound's own onset step. The window is [hit - before, hit + after) samples; `hit_samples`
    are output positions (add any known latency before calling). The first hit is the reference: it must start from
    rest for the ratio to mean anything, and that is reported (`first_hit_from_silence`). Measurement only: a hard
    cut can be intentional (Paula retriggers cut hard), so no verdict is given.
    """
    a = _mono(x)
    hits = [int(h) for h in hit_samples]
    if len(hits) < 2 or before < 1 or after < 1:
        raise MeasurementError(errors.BAD_ARGUMENT, "at least two hits and positive window lengths are required")
    if any(h - before < 1 or h + after > a.size for h in hits) or any(b <= c for b, c in zip(hits[1:], hits)):
        raise MeasurementError(errors.BAD_ARGUMENT, "hits must be increasing and their windows inside the signal")
    d = np.abs(np.diff(a))
    steps = [float(d[h - before - 1:h + after - 1].max()) for h in hits]
    lead = a[max(0, hits[0] - before - 64):hits[0] - before]
    quiet = bool(lead.size == 0 or float(np.sqrt(np.mean(lead ** 2))) < 10 ** (SILENCE_DBFS / 20))
    onset = steps[0]
    ratios = [(s / onset) if onset > 0 else None for s in steps[1:]]
    finite = [r for r in ratios if r is not None]
    return {"method": {"id": "time.repeat-hit-steps", "revision": 1}, "window_samples": [-before, after],
            "first_hit_onset_step": onset, "first_hit_from_silence": quiet, "repeat_steps": steps[1:],
            "repeat_step_over_onset": ratios, "worst_step_over_onset": max(finite) if finite else None,
            "content": "measurement only: a large ratio means the repeated hit starts with a jump the first hit does "
                       "not have; a hard cut can be an intentional characteristic; no verdict"}


RECURRING_MAX_PERIOD_S = 0.025     # 40 Hz: slower repetitions are rhythm (retriggers, rolls), never grouped
RECURRING_MIN_RUN = 4
RECURRING_TOLERANCE = 2            # samples


def recurring(result: dict[str, Any], *, max_period_s: float = RECURRING_MAX_PERIOD_S, min_run: int = RECURRING_MIN_RUN,
              tolerance: int = RECURRING_TOLERANCE) -> dict[str, Any]:
    """Split the within-signal events of a `scan` result into those that recur at an audio-rate period and the rest.

    A waveform with a steep flank every cycle (a saw or pulse, band-limited or not; hard sync) gives one event per
    cycle: that is the waveform's shape, not a click (characterisation round 1: 110 events per second on a 110 Hz saw).
    Events are `recurring` when at least `min_run` consecutive within-signal events are spaced by the same interval
    (within `tolerance` samples) and that interval is at most `max_period_s`. Slower repetitions are never grouped,
    so retrigger clicks on a rhythm (16ths, 32nds, rolls slower than 40 per second) stay isolated. Nothing is
    dropped: every event is returned, labelled. Measurement only.
    """
    if min_run < 3 or tolerance < 0 or not (max_period_s > 0):
        raise MeasurementError(errors.BAD_ARGUMENT, "min_run >= 3, tolerance >= 0 and a positive period are required")
    fs = float(result["fs_hz"])
    ev = [e for e in result["events"] if e["class"] == WITHIN]
    pos = np.array([e["sample"] for e in ev], dtype=np.int64)
    flag = np.zeros(pos.size, dtype=bool)
    period = np.zeros(pos.size)
    gaps = np.diff(pos)
    i = 0
    while i < gaps.size:
        j = i
        while j + 1 < gaps.size and abs(int(gaps[j + 1]) - int(gaps[i])) <= tolerance:
            j += 1
        run = j - i + 2                                   # events in this equally spaced run
        if run >= min_run and gaps[i] / fs <= max_period_s:
            flag[i:j + 2] = True
            period[i:j + 2] = float(np.mean(gaps[i:j + 1])) / fs
        i = j + 1
    out_rec = [dict(e, recurring=True, period_s=float(p)) for e, f, p in zip(ev, flag, period) if f]
    out_iso = [dict(e, recurring=False) for e, f in zip(ev, flag) if not f]
    periods = sorted({round(e["period_s"], 6) for e in out_rec})
    return {"method": {"id": "time.discontinuities.recurring", "revision": 1},
            "isolated_within_signal": out_iso, "recurring_within_signal": out_rec,
            "counts": {"isolated": len(out_iso), "recurring": len(out_rec)}, "recurring_periods_s": periods,
            "content": "measurement only: recurring events are a per-cycle waveform feature (reported, not removed); "
                       "isolated events are single jumps; neither is a verdict"}

