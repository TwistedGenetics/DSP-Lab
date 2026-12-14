"""Command-line interface.

Exit codes: 0 = all mandatory results PASS (or measured without error);
1 = at least one FAIL (or mandatory SKIP) and no ERROR; 2 = any ERROR,
invalid input, missing file or usage error.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

from dsp_lab import __version__
from dsp_lab.errors import MeasurementError

EXIT_PASS, EXIT_FAIL, EXIT_ERROR = 0, 1, 2


def _positive_float(s: str) -> float:
    v = float(s)
    if not (math.isfinite(v) and v > 0):
        raise argparse.ArgumentTypeError(f"must be a finite number > 0, got {s}")
    return v


def _nonneg_float(s: str) -> float:
    v = float(s)
    if not (math.isfinite(v) and v >= 0):
        raise argparse.ArgumentTypeError(f"must be a finite number >= 0, got {s}")
    return v


def _finite_float(s: str) -> float:
    v = float(s)
    if not math.isfinite(v):
        raise argparse.ArgumentTypeError(f"must be finite, got {s}")
    return v


def _write_outputs(report: dict[str, Any], json_path: str | None, html_path: str | None) -> None:
    from dsp_lab.reporting import html as html_mod
    from dsp_lab.reporting.report import write_json
    if json_path:
        write_json(report, json_path)
        print(f"JSON report: {json_path}")
    if html_path:
        Path(html_path).parent.mkdir(parents=True, exist_ok=True)
        Path(html_path).write_text(html_mod.render(report), encoding="utf-8")
        print(f"HTML report: {html_path}")


def _print_summary(report: dict[str, Any]) -> None:
    for r in report["results"]:
        line = f"{r['verdict']:<13} {r['test_id']:<16} {r['title']}"
        if r.get("error"):
            line += f"  [{r['error'].get('code', r['error'].get('type'))}: {r['error'].get('message')}]"
        print(line)
        for c in r.get("checks", []):
            if c["verdict"] != "PASS":
                print(f"    {c['verdict']}: {c['metric']} - {c['reason']}")
    s = report["summary"]
    counts = ", ".join(f"{k}={v}" for k, v in s["counts"].items() if v)
    from dsp_lab.reporting.report import overall_label
    label = overall_label(s)
    shown = label if label == s["overall"] else f"{label}: no check evaluated (measurement only)"
    print(f"\nOverall: {shown} ({counts}; total={s['total']}) exit={s['exit_code']}")


# ---------------------------------------------------------------- commands

def cmd_validate_lab(args: argparse.Namespace, argv: list[str]) -> int:
    from dsp_lab.reporting.report import build_report, utc_now
    from dsp_lab.runner import selftest
    if args.list:
        for c in selftest.catalogue():
            print(f"{c['test_id']:<13} {c['kind']:<9} {','.join(c['dsp_ids']) or '-':<17} {c['title']}")
        return EXIT_PASS
    started = utc_now()
    results = selftest.run(args.select)
    if not results:
        print(f"No cases match {args.select!r}", file=sys.stderr)
    report = build_report("validate-lab", results, argv=argv, started_utc=started,
                          inputs={"selection": args.select or ["*"]})
    _print_summary(report)
    out = Path(args.out_dir) if args.out_dir else None
    json_path = args.json or (str(out / "validate-lab.json") if out else None)
    html_path = args.html or (str(out / "validate-lab.html") if out else None)
    _write_outputs(report, json_path, html_path)
    return report["summary"]["exit_code"]


def cmd_generate(args: argparse.Namespace, argv: list[str]) -> int:
    from dsp_lab.io import sha256_samples, read_wav, write_wav_float32
    from dsp_lab.reporting.report import environment, utc_now
    from dsp_lab.signals import generators as gen
    fs = args.sample_rate
    if args.samples is None and args.duration is None:
        raise MeasurementError("BAD_ARGUMENT", "give --samples or --duration")
    n = args.samples if args.samples is not None else int(round(args.duration * fs))
    if n < 1:
        raise MeasurementError("BAD_ARGUMENT", "signal length must be >= 1 sample")
    amp = 10 ** (args.amplitude_dbfs / 20.0) if args.amplitude_dbfs is not None else args.amplitude
    params: dict[str, Any] = {"kind": args.kind, "sample_rate": fs, "samples": n}
    if args.kind == "sine":
        x = gen.sine(fs, n, args.frequency, amp, args.phase, args.dc)
        params.update(frequency_hz=args.frequency, amplitude=amp, phase_rad=args.phase, dc=args.dc)
    elif args.kind == "harmonics":
        amps = [float(v) for v in args.harmonics.split(",")]
        x = gen.harmonic_series(fs, n, args.frequency, amps, dc=args.dc)
        params.update(f0_hz=args.frequency, amplitudes=amps, dc=args.dc)
    elif args.kind == "impulse":
        x = gen.impulse(n, args.index, amp)
        params.update(index=args.index, amplitude=amp)
    elif args.kind == "noise":
        x = gen.white_noise(n, args.rms, args.seed)
        params.update(rms=args.rms, seed=args.seed, generator="numpy default_rng (PCG64) standard_normal")
    elif args.kind == "silence":
        x = gen.silence(n)
    else:  # pragma: no cover - argparse restricts choices
        raise MeasurementError("BAD_ARGUMENT", f"unknown kind {args.kind}")
    file_hash = write_wav_float32(args.out, x, fs)
    written = read_wav(args.out)
    sidecar = {
        "schema_version": "dsp-lab.stimulus/1",
        "created_utc": utc_now(),
        "file": Path(args.out).name,
        "file_sha256": file_hash,
        "format": "WAV IEEE float32, mono",
        "float32_samples_sha256_float64_le": sha256_samples(written.samples[:, 0]),
        "parameters": params,
        "environment": environment(),
        "reproduction_command": "python -m dsp_lab " + " ".join(argv),
    }
    side = Path(str(args.out) + ".json")
    side.write_text(json.dumps(sidecar, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Wrote {args.out} ({n} samples, {fs:g} Hz) sha256={file_hash}\nSidecar {side}")
    return EXIT_PASS


def _expectations(args: argparse.Namespace):
    from dsp_lab.runner.analyse import Expectations
    pairs = [("expect_frequency", "tolerance_cents"), ("expect_rms_dbfs", "tolerance_db"),
             ("declared_latency", "tolerance_samples")]
    for a, b in pairs:
        if (getattr(args, a, None) is None) != (getattr(args, b, None) is None):
            raise MeasurementError("BAD_THRESHOLD", f"--{a.replace('_', '-')} and --{b.replace('_', '-')} must be given together")
    return Expectations(
        frequency_hz=getattr(args, "expect_frequency", None), tolerance_cents=getattr(args, "tolerance_cents", None),
        rms_dbfs=getattr(args, "expect_rms_dbfs", None), tolerance_db=getattr(args, "tolerance_db", None),
        max_thd_db=getattr(args, "max_thd_db", None), max_thdn_db=getattr(args, "max_thdn_db", None),
        declared_latency=getattr(args, "declared_latency", None), tolerance_samples=getattr(args, "tolerance_samples", None),
    )


def _file_input(af) -> dict[str, Any]:
    return {"path": af.path, "file_sha256": af.file_sha256, "sample_rate": af.sample_rate, "channels": af.channels,
            "frames": af.frames, "source_dtype": af.source_dtype, "reader_warnings": af.warnings}


def cmd_analyse(args: argparse.Namespace, argv: list[str]) -> int:
    from dsp_lab.io import read_wav
    from dsp_lab.reporting.report import build_report, utc_now
    from dsp_lab.runner.analyse import GROUPS, analyse_audio
    started = utc_now()
    exp = _expectations(args)
    groups = tuple(g.strip() for g in args.metrics.split(",")) if args.metrics else GROUPS
    bad = [g for g in groups if g not in GROUPS]
    if bad:
        raise MeasurementError("BAD_ARGUMENT", f"unknown metric group(s) {bad}; choose from {GROUPS}")
    af = read_wav(args.input)
    channels = None if args.channel == "all" else [int(args.channel)]
    contract = {k: v for k, v in (("length", args.expect_length), ("channels", args.expect_channels),
                                  ("rate", args.expect_rate)) if v is not None}
    # --max-harmonic and --weighting are applied as recorded overrides of the
    # active measurement configuration (see _apply_config), not passed here.
    results = analyse_audio(af, groups=groups, channels=channels, window=args.window,
                            band=tuple(args.band) if args.band else None, f0_hint=args.fundamental,
                            a4_hz=args.a4, exp=exp, contract=contract or None)
    report = build_report("analyse", results, argv=argv, started_utc=started, inputs={"file": _file_input(af)})
    _print_summary(report)
    _write_outputs(report, args.json, args.html)
    return report["summary"]["exit_code"]


def cmd_latency(args: argparse.Namespace, argv: list[str]) -> int:
    from dsp_lab.io import read_wav
    from dsp_lab.reporting.report import build_report, utc_now
    from dsp_lab.runner.analyse import analyse_latency
    started = utc_now()
    exp = _expectations(args)
    stim, resp = read_wav(args.stimulus), read_wav(args.response)
    # Threshold options are recorded overrides of the active configuration.
    results = analyse_latency(stim, resp, channel=args.channel, refine=not args.no_refine, exp=exp)
    report = build_report("latency", results, argv=argv, started_utc=started,
                          inputs={"stimulus": _file_input(stim), "response": _file_input(resp)})
    _print_summary(report)
    _write_outputs(report, args.json, args.html)
    return report["summary"]["exit_code"]


def _declared_path(text: str) -> dict[str, Any]:
    """NAME=DELAY[:TOLERANCE] (samples, relative to the main arrival; negative = earlier)."""
    try:
        name, rest = text.split("=", 1)
        delay, _, tol = rest.partition(":")
        out: dict[str, Any] = {"name": name.strip(), "relative_delay_samples": float(delay)}
        if tol:
            out["tolerance_samples"] = float(tol)
        if not name.strip():
            raise ValueError
        return out
    except ValueError:
        raise MeasurementError("BAD_ARGUMENT", f"--declared-path {text!r}: expected NAME=DELAY[:TOLERANCE]") from None


def cmd_transfer(args: argparse.Namespace, argv: list[str]) -> int:
    from dsp_lab.io import read_wav
    from dsp_lab.reporting.report import build_report, utc_now
    from dsp_lab.runner.transfer_cmd import analyse_transfer
    started = utc_now()
    stim, cap = read_wav(args.stimulus), read_wav(args.capture)
    opt = {name: (read_wav(getattr(args, name)) if getattr(args, name) else None)
           for name in ("noise", "repeat", "level_stimulus", "level_capture")}
    if (opt["level_stimulus"] is None) != (opt["level_capture"] is None):
        raise MeasurementError("BAD_ARGUMENT", "--level-stimulus and --level-capture must be given together")
    out = Path(args.out_dir) if args.out_dir else (Path(args.json).parent if args.json else None)
    stem = Path(args.json).stem if args.json else "transfer"
    declared = [_declared_path(v) for v in (args.declared_path or [])]
    results = analyse_transfer(stim, cap, mode=args.mode, channel=args.channel, period=args.period,
                               beta=args.beta, group_delay_method=args.group_delay_method,
                               sweep_harmonics=args.sweep_harmonics, secondary_paths=args.secondary_paths,
                               declared_paths=declared or None, out_dir=out, stem=stem, **opt)
    inputs = {"stimulus": _file_input(stim), "capture": _file_input(cap)}
    inputs.update({k: _file_input(v) for k, v in opt.items() if v is not None})
    report = build_report("analyse", results, argv=argv, started_utc=started, inputs=inputs)
    _print_summary(report)
    json_path = args.json or (str(out / "transfer.json") if out else None)
    html_path = args.html or (str(out / "transfer.html") if out else None)
    _write_outputs(report, json_path, html_path)
    return report["summary"]["exit_code"]


def cmd_report(args: argparse.Namespace, argv: list[str]) -> int:
    from dsp_lab.reporting import html as html_mod
    from dsp_lab.reporting.report import load_report
    report = load_report(args.input)
    Path(args.html).parent.mkdir(parents=True, exist_ok=True)
    Path(args.html).write_text(html_mod.render(report), encoding="utf-8")
    print(f"HTML report: {args.html}")
    return int(report["summary"].get("exit_code", EXIT_ERROR))


def cmd_config(args: argparse.Namespace, argv: list[str]) -> int:
    from dsp_lab import config
    from dsp_lab.reporting.report import sanitize
    if args.action == "show":
        print(json.dumps(sanitize(config.active().to_report()), indent=2, allow_nan=False))
        return EXIT_PASS
    if args.action == "list":
        idx = config.read_index()
        for e in idx["versions"]:
            mark = "*" if e["version"] == idx["default"] else " "
            status = config.load(e["version"]).status  # includes recorded approvals (approvals.json)
            print(f"{mark} {e['version']:<8} {e['sha256']}  {e['file']}  [{status}]")
        return EXIT_PASS
    # verify: every released version loads and matches its recorded hash
    rc = EXIT_PASS
    for v in config.builtin_versions():
        try:
            c = config.load(v)
            print(f"OK     {v}  {c.sha256}")
        except MeasurementError as exc:
            print(f"ERROR  {v}  {exc.code}: {exc.message}")
            rc = EXIT_ERROR
    return rc


def cmd_env(args: argparse.Namespace, argv: list[str]) -> int:
    from dsp_lab.reporting.report import environment, sanitize
    print(json.dumps(sanitize(environment()), indent=2, allow_nan=False))
    return EXIT_PASS


def cmd_product(args: argparse.Namespace, argv: list[str]) -> int:
    """Shared product validation interface (tg.product-validation/1; V1.0 direction s6). validate: 0 valid, 1 invalid,
    2 unreadable; migrate: writes a /1 draft of a /0 manifest and lists what to complete (0); schema: prints the
    JSON Schema (0)."""
    from dsp_lab.integration import manifest as M
    if args.action == "schema":
        print(M.schema_path().read_text(encoding="utf-8"), end="")
        return EXIT_PASS
    try:
        data = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"ERROR manifest not readable: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_ERROR
    if args.action == "migrate":
        if data.get("schema_version") != M.SCHEMA_V0:
            print(f"ERROR only {M.SCHEMA_V0} manifests are migrated", file=sys.stderr)
            return EXIT_ERROR
        draft, todo = M.migrate_v0(data)
        Path(args.out).write_text(json.dumps(draft, indent=1) + "\n", encoding="utf-8")
        print(f"draft {M.SCHEMA_V1} written to {args.out}; complete before it validates:")
        for t in todo:
            print(f"  - {t}")
        return EXIT_PASS
    res = M.validate(data, evidence_root=args.evidence_root)
    if args.json:
        Path(args.json).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(f"{'VALID' if res['valid'] else 'INVALID'}  {res['schema_version']}  derived status: "
          f"{res['derived_status'] or 'n/a'}")
    for e in res["errors"]:
        print(f"  error: {e}")
    for w in res["warnings"]:
        print(f"  warning: {w}")
    if res["schema_version"] not in M.READABLE:
        return EXIT_ERROR
    return EXIT_PASS if res["valid"] else EXIT_FAIL


# ---------------------------------------------------------------- parser

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="dsp-lab", description="Twisted Genetics DSP-Lab (M1 core).")
    p.add_argument("--version", action="version", version=f"dsp-lab {__version__}")
    p.add_argument("--config", metavar="VERSION_OR_PATH",
                   help="measurement configuration: a released version (e.g. 1.0.0; default: the index default) "
                        "or a path to a configuration JSON file. Recorded in every report.")
    sub = p.add_subparsers(dest="command", required=True)

    v = sub.add_parser("validate-lab", help="run the lab self-validation suite (analytic + negative fixtures)")
    v.add_argument("--out-dir", help="write validate-lab.json and validate-lab.html here")
    v.add_argument("--json", help="JSON report path (overrides --out-dir)")
    v.add_argument("--html", help="HTML report path (overrides --out-dir)")
    v.add_argument("--select", nargs="+", metavar="GLOB", help="run only matching test IDs, e.g. 'LAB-FRQ-*'")
    v.add_argument("--list", action="store_true", help="list the registered cases and exit")
    v.set_defaults(func=cmd_validate_lab)

    g = sub.add_parser("generate", help="write a deterministic analytic stimulus as float32 WAV + JSON sidecar")
    g.add_argument("kind", choices=["sine", "harmonics", "impulse", "noise", "silence"])
    g.add_argument("--out", required=True)
    g.add_argument("--sample-rate", type=_positive_float, default=48000.0)
    g.add_argument("--samples", type=int)
    g.add_argument("--duration", type=_positive_float, help="seconds")
    g.add_argument("--frequency", type=_positive_float, default=1000.0)
    amp = g.add_mutually_exclusive_group()
    amp.add_argument("--amplitude", type=_nonneg_float, default=0.5, help="peak amplitude (FS)")
    amp.add_argument("--amplitude-dbfs", type=_finite_float, help="peak amplitude in dBFS")
    g.add_argument("--phase", type=_finite_float, default=0.0, help="radians")
    g.add_argument("--dc", type=_finite_float, default=0.0)
    g.add_argument("--harmonics", default="1.0,0.01,0.005", help="comma-separated peak amplitudes A1,A2,...")
    g.add_argument("--index", type=int, default=0, help="impulse sample index")
    g.add_argument("--rms", type=_nonneg_float, default=0.1, help="noise RMS")
    g.add_argument("--seed", type=int, default=0)
    g.set_defaults(func=cmd_generate)

    a = sub.add_parser("analyse", aliases=["analyze"], help="measure a WAV file")
    a.add_argument("input")
    a.add_argument("--channel", default="all", help="channel index or 'all'")
    a.add_argument("--metrics", help="comma list of: integrity,levels,spectrum,frequency,distortion (default all)")
    a.add_argument("--window", default="hann", choices=["rectangular", "hann", "blackman-harris-4", "flattop"])
    a.add_argument("--weighting", choices=["hann", "none"],
                   help="LS fit weights (default: configuration method_defaults.harmonic_fit.weighting)")
    a.add_argument("--band", nargs=2, type=_nonneg_float, metavar=("LO_HZ", "HI_HZ"), help="THD/THD+N band (default 20 20000)")
    a.add_argument("--fundamental", type=_positive_float,
                   help="fundamental frequency hint (Hz): resolves an ambiguous or octave-uncertain fundamental")
    a.add_argument("--max-harmonic", type=int,
                   help="THD order cap (default: configuration method_defaults.distortion.max_harmonic)")
    a.add_argument("--a4", type=_positive_float, default=440.0, help="tuning reference for note names")
    a.add_argument("--expect-frequency", type=_positive_float)
    a.add_argument("--tolerance-cents", type=_nonneg_float)
    a.add_argument("--expect-rms-dbfs", type=_finite_float)
    a.add_argument("--tolerance-db", type=_nonneg_float)
    a.add_argument("--max-thd-db", type=_finite_float)
    a.add_argument("--max-thdn-db", type=_finite_float)
    a.add_argument("--expect-length", type=int)
    a.add_argument("--expect-channels", type=int)
    a.add_argument("--expect-rate", type=_positive_float)
    a.add_argument("--json")
    a.add_argument("--html")
    a.set_defaults(func=cmd_analyse)

    lt = sub.add_parser("latency", help="measure processing latency between a stimulus and a response WAV")
    lt.add_argument("--stimulus", required=True)
    lt.add_argument("--response", required=True)
    lt.add_argument("--channel", type=int, default=0)
    lt.add_argument("--no-refine", action="store_true", help="integer lag only (pure-delay checks still apply)")
    lt.add_argument("--max-phase-residual", type=_positive_float,
                    help="pure-delay model limit: weighted RMS phase residual in radians "
                         "(default: configuration, 0.05 in 1.0.0)")
    lt.add_argument("--max-secondary-ratio", type=_positive_float,
                    help="ambiguity limit: secondary/main correlation peak ratio (default: configuration, 0.5 in 1.0.0)")
    lt.add_argument("--declared-latency", type=_finite_float, help="declared latency in samples")
    lt.add_argument("--tolerance-samples", type=_nonneg_float)
    lt.add_argument("--json")
    lt.add_argument("--html")
    lt.set_defaults(func=cmd_latency)

    tr = sub.add_parser("transfer", help="transfer function, phase, group delay and impulse response from a "
                                         "stimulus WAV and a capture WAV (M2.1)")
    tr.add_argument("stimulus")
    tr.add_argument("capture")
    tr.add_argument("--mode", choices=["aperiodic", "periodic", "cross-spectral", "impulse"], default="aperiodic",
                    help="aperiodic: deterministic stimulus with silent tail (default); periodic: periodic stimulus, "
                         "capture = warm-up + whole periods (needs --period); cross-spectral: Welch H1/H2 for noisy "
                         "or random-stimulus captures; impulse: single-impulse stimulus, direct IR")
    tr.add_argument("--period", type=int, help="period in samples (periodic mode)")
    tr.add_argument("--channel", type=int, default=0)
    tr.add_argument("--noise", help="noise-only capture (same length): SNR mask and noise-referenced truncation check")
    tr.add_argument("--repeat", help="second capture of the same stimulus (time-variance test)")
    tr.add_argument("--level-stimulus", help="the stimulus at a second level (level test; with --level-capture)")
    tr.add_argument("--level-capture", help="the capture at the second level")
    tr.add_argument("--sweep-harmonics", action="store_true",
                    help="use negative-time energy of the sweep deconvolution as nonlinearity evidence "
                         "(exponential sweep, high-SNR capture only)")
    tr.add_argument("--beta", type=_nonneg_float,
                    help="deconvolution regularisation (default: configuration method_defaults.transfer)")
    tr.add_argument("--group-delay-method", choices=["phase-difference", "ir-ramp"])
    tr.add_argument("--secondary-paths", action="store_true",
                    help="M2.2: detect and classify secondary arrivals (echoes, parallel paths) in the impulse "
                         "response; needs --config 5.0.0 (candidate) or later")
    tr.add_argument("--declared-path", action="append", metavar="NAME=DELAY[:TOL]",
                    help="expected parallel path, delay in samples relative to the main arrival (repeatable)")
    tr.add_argument("--out-dir", help="write transfer.json, transfer.html and the .npy arrays here")
    tr.add_argument("--json")
    tr.add_argument("--html")
    tr.set_defaults(func=cmd_transfer)

    r = sub.add_parser("report", help="re-render HTML from a JSON report")
    r.add_argument("input")
    r.add_argument("--html", required=True)
    r.set_defaults(func=cmd_report)

    c = sub.add_parser("config", help="show, list or verify measurement configurations")
    c.add_argument("action", choices=["show", "list", "verify"],
                   help="show: active configuration (after --config); list: released versions; "
                        "verify: check every released version against its recorded hash")
    c.set_defaults(func=cmd_config)

    e = sub.add_parser("env", help="print environment / provenance JSON")
    e.set_defaults(func=cmd_env)

    pv = sub.add_parser("product", help="shared product validation manifests (tg.product-validation/1)")
    pv_sub = pv.add_subparsers(dest="action", required=True)
    pvv = pv_sub.add_parser("validate", help="check a manifest: exit 0 valid, 1 invalid, 2 unreadable")
    pvv.add_argument("manifest")
    pvv.add_argument("--evidence-root", help="directory the manifest's evidence paths are relative to; every listed "
                                             "SHA-256 is recomputed (without it the hashes are not checked)")
    pvv.add_argument("--json", help="write the validation result as JSON")
    pvm = pv_sub.add_parser("migrate", help="write a tg.product-validation/1 draft of a /0 manifest")
    pvm.add_argument("manifest")
    pvm.add_argument("--out", required=True)
    pv_sub.add_parser("schema", help="print the tg.product-validation/1 JSON Schema")
    pv.set_defaults(func=cmd_product, manifest=None)
    return p


# Command-line options that override a configuration setting (recorded in the
# report's measurement_config.overrides).
CONFIG_OVERRIDE_OPTIONS = {
    "max_phase_residual": "measurement_validity.latency.max_phase_residual_rad",
    "max_secondary_ratio": "measurement_validity.latency.max_secondary_ratio",
    "max_harmonic": "method_defaults.distortion.max_harmonic",
    "weighting": "method_defaults.harmonic_fit.weighting",
}


def _resolve_config(args: argparse.Namespace):
    """Measurement configuration for this invocation: --config (or the index
    default) plus any threshold options as recorded overrides."""
    from dsp_lab import config, errors
    cfg = config.load(getattr(args, "config", None))
    overrides = {path: getattr(args, opt) for opt, path in CONFIG_OVERRIDE_OPTIONS.items()
                 if getattr(args, opt, None) is not None}
    if overrides:
        try:
            cfg = cfg.with_overrides(overrides)
        except MeasurementError as exc:
            raise MeasurementError(errors.BAD_THRESHOLD, exc.message) from None
    return cfg


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # never crash on a narrow console encoding (e.g. cp1252)
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(errors="backslashreplace")
            except (ValueError, OSError):
                pass
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(argv)  # usage errors exit 2 via argparse
    try:
        from dsp_lab import config
        with config.use(_resolve_config(args)):  # restored afterwards (in-process callers, tests)
            return int(args.func(args, argv))
    except MeasurementError as exc:
        print(f"ERROR {exc.code}: {exc.message}", file=sys.stderr)
        return EXIT_ERROR
    except Exception:  # an internal failure is an ERROR (exit 2), never a FAIL or PASS
        import traceback
        traceback.print_exc()
        return EXIT_ERROR
