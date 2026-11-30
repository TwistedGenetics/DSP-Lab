"""Audio file I/O and hashing.

* Reading: WAV PCM (8/16/24/32-bit) and IEEE float (32/64-bit) via
  scipy.io.wavfile. Integer PCM is normalised to [-1, 1): int16 / 2^15,
  int32 container (incl. 24-bit, which SciPy left-justifies) / 2^31,
  uint8 (x - 128) / 2^7. Missing or malformed files are ERRORs.
* Writing: float32 IEEE WAV (contract output format) plus optional JSON
  sidecar with parameters and SHA-256 of both the file and the samples.
"""

from __future__ import annotations

import hashlib
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import scipy.io.wavfile

from dsp_lab import errors
from dsp_lab.errors import MeasurementError


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_samples(x: Any) -> str:
    """SHA-256 of the samples as contiguous little-endian float64 bytes."""
    a = np.ascontiguousarray(np.asarray(x, dtype="<f8"))
    return hashlib.sha256(a.tobytes()).hexdigest()


@dataclass
class AudioFile:
    path: str
    samples: np.ndarray            # float64, shape (frames, channels)
    sample_rate: int
    source_dtype: str
    file_sha256: str
    warnings: list[str] = field(default_factory=list)

    @property
    def frames(self) -> int:
        return int(self.samples.shape[0])

    @property
    def channels(self) -> int:
        return int(self.samples.shape[1])


def read_wav(path: str | Path) -> AudioFile:
    p = Path(path)
    if not p.is_file():
        raise MeasurementError(errors.FILE_NOT_FOUND, f"audio file not found: {p}", path=str(p))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            fs, data = scipy.io.wavfile.read(p, mmap=False)
        except (ValueError, EOFError, OSError) as exc:
            raise MeasurementError(errors.BAD_FILE, f"cannot read WAV {p}: {exc}", path=str(p)) from None
    notes = [str(w.message) for w in caught]
    src = data.dtype
    if src.kind == "f":
        x = data.astype(np.float64)
    elif src == np.int16:
        x = data.astype(np.float64) / 32768.0
    elif src == np.int32:
        x = data.astype(np.float64) / 2147483648.0
    elif src == np.uint8:
        x = (data.astype(np.float64) - 128.0) / 128.0
    else:
        raise MeasurementError(errors.BAD_FILE, f"unsupported WAV sample type {src}", path=str(p))
    if x.ndim == 1:
        x = x[:, None]
    if x.shape[0] == 0:
        raise MeasurementError(errors.EMPTY, f"WAV file has no sample frames: {p}", path=str(p))
    return AudioFile(path=str(p), samples=x, sample_rate=int(fs), source_dtype=str(src),
                     file_sha256=sha256_file(p), warnings=notes)


def write_wav_float32(path: str | Path, samples: Any, sample_rate: float) -> str:
    """Write float32 IEEE WAV; returns SHA-256 of the written file."""
    fs = float(sample_rate)
    if not fs.is_integer() or fs <= 0:
        raise MeasurementError(errors.BAD_SAMPLE_RATE, f"WAV needs a positive integer sample rate, got {sample_rate!r}")
    a = np.asarray(samples, dtype=np.float64)
    if not np.all(np.isfinite(a)):
        raise MeasurementError(errors.NON_FINITE, "refusing to write non-finite samples")
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    scipy.io.wavfile.write(p, int(fs), a.astype(np.float32))
    return sha256_file(p)
