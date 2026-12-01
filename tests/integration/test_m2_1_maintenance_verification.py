"""M2.1 maintenance: remaining targeted verification of V-1 and V-2 (review document 12, section 13).

The original tests stay unchanged (tests/negative/test_m2_1_maintenance.py, tests/integration/
test_compare_platforms_method_metadata.py, the 28 injected evidence defects). These add the evidence section 13
asks for that the original tests did not state explicitly:
  V-1  error codes stable (literal values); diagnostic counts equal the validity mask that was evaluated, on the
       full measurement path; valid estimates bitwise unchanged against revision 4 (cross-version evidence:
       results/m2.1/maintenance/v1_valid_estimates_equivalence.json, scripts/m2_2/m2_1_v1_equivalence.py);
  V-2  newline normalisation cannot conceal a material change: CRLF plus any edited value is rejected, a lone CR is
       not normalised, and escaped line breaks inside JSON strings are not touched by the byte normalisation.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import errors
from dsp_lab.analysis import transfer as T
from dsp_lab.errors import MeasurementError
from dsp_lab.signals import generators as gen
from test_compare_platforms import PLATFORMS, REPO, _module, assert_rejected

FS = 48000.0
PER = 2048
CURRENT = REPO / "ci-evidence" / "run-46629162522-8eab3f48b1815d2bde4e6ac6079f3934eac06e5b"   # as the V-2 tests


# ------------------------------------------------------------------ V-1

def test_v1_error_codes_are_stable_literals():
    """The codes raised by revision 5 are stable public strings (evidence and reports compare them verbatim)."""
    assert (errors.INSUFFICIENT_EXCITATION, errors.NON_STATIONARY, errors.LOW_SNR, errors.LOW_COHERENCE) == (
        "INSUFFICIENT_EXCITATION", "NON_STATIONARY", "LOW_SNR", "LOW_COHERENCE")
    text = T.DIAGNOSTIC_PRECEDENCE                              # the documented precedence, in its stated order
    pos = [text.index(c) for c in ("NON_FINITE", "INSUFFICIENT_EXCITATION", "NON_STATIONARY", "LOW_COHERENCE",
                                   "LOW_SNR")]
    assert pos == sorted(pos)


def test_v1_reported_counts_equal_the_evaluated_validity_mask(monkeypatch):
    """Full measurement path: the counts in the error equal the per-bin reason mask the estimator evaluated."""
    seen: list[np.ndarray] = []
    real = T._require_valid_bins

    def spy(reasons, minimum):
        seen.append(np.array(reasons, copy=True))
        return real(reasons, minimum)

    monkeypatch.setattr(T, "_require_valid_bins", spy)
    amp, ph = gen.multisine_components(PER, 1, PER // 2, rms=0.25, include_dc=True)
    amp = np.array(amp)
    amp[300:600] = 0.0
    xg = gen.multisine(PER, PER, tuple(amp), ph)
    with pytest.raises(MeasurementError) as e:
        T.estimate_periodic(xg, np.tile(xg, 5) * np.repeat([1, 1, -1, 1, -1], PER), FS, strict=False)
    reasons = seen[-1]
    names = {T.VALID: "valid", T.NOT_EXCITED: "not_excited", T.LOW_SNR: "low_snr", T.LOW_COHERENCE: "low_coherence",
             T.NON_STATIONARY: "non_stationary", T.RESPONSE_NULL: "response_null"}
    expected = {names[c]: int(np.count_nonzero(reasons == c)) for c in names if np.any(reasons == c)}
    rc = {k: v for k, v in e.value.details["reason_counts"].items() if v}
    assert rc == expected
    assert e.value.details["excited_bins"] == int(np.count_nonzero(reasons != T.NOT_EXCITED))


# ------------------------------------------------------------------ V-2

def _copy(tmp_path: Path) -> list[Path]:
    import shutil
    dst = tmp_path / CURRENT.name
    for p in PLATFORMS:
        shutil.copytree(CURRENT / p, dst / p)
    shutil.copy2(CURRENT / "MANIFEST.json", dst / "MANIFEST.json")
    return [dst / p for p in PLATFORMS]


def _crlf(b: bytes) -> bytes:
    return b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")


@pytest.fixture()
def cp():
    return _module()


def test_v2_crlf_with_a_material_edit_is_rejected(cp, tmp_path):
    """CRLF normalisation must not conceal a change of content: one edited value plus CRLF line endings."""
    dirs = _copy(tmp_path)
    p = dirs[0] / "environment.json"
    env = json.loads(p.read_text(encoding="utf-8"))
    env["note"] = "edited after the run"
    p.write_bytes(_crlf((json.dumps(env, indent=2) + "\n").encode("utf-8")))
    assert_rejected(cp, dirs, "METHOD_METADATA_INCONSISTENT")


def test_v2_lone_carriage_returns_are_not_normalised(cp, tmp_path):
    """Only CRLF -> LF is normalised; CR-only line endings change the content hash and are rejected."""
    dirs = _copy(tmp_path)
    p = dirs[0] / "environment.json"
    p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r"))
    assert_rejected(cp, dirs, "METHOD_METADATA_INCONSISTENT")


def test_v2_escaped_line_breaks_inside_strings_are_not_touched():
    """JSON escapes line breaks inside strings (backslash r, backslash n as text): the byte normalisation replaces
    only raw CR LF pairs, which valid JSON can hold only as insignificant whitespace, so a normalised file parses to
    the same values as the original."""
    raw = (json.dumps({"message": "line one\r\nline two", "values": [1, 2]}, indent=2) + "\n").encode("utf-8")
    assert b"\\r\\n" in raw and b"\r\n" not in raw
    crlf = _crlf(raw)
    assert json.loads(crlf.replace(b"\r\n", b"\n")) == json.loads(raw) == json.loads(crlf)
    assert crlf.replace(b"\r\n", b"\n") == raw
