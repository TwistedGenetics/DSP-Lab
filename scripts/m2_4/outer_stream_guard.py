"""Out-of-suite stream guard for verification runs (round 16 CP3 direction s2, R3-ET2).

Loaded as a pytest plugin (``-p outer_stream_guard``) or imported first in a child process, *before* the suite's own
guard in ``tests/conftest.py``. It is independent of that guard and of the E-T2 script: its root list is written out
here, not imported. Any attempt to build a random stream from a protected root is refused and recorded in the file
named by ``DSP_LAB_OUTER_GUARD_LOG`` (one line per attempt), so a verification run can show that no protected stream
was drawn even if an inner layer were bypassed.

Covers ``numpy.random.SeedSequence``, ``default_rng``, the four bit generators and ``RandomState`` when given an
integer or a sequence of integers. Limitation: entropy reaching NumPy's C layer by another route is not intercepted.
"""
from __future__ import annotations

import os

import numpy as np

PROTECTED = frozenset({
    909210084152639390, 6826032830462266669,                         # E-T2 P2 stage roots (D-1 replacement)
    583969405450107196, 1733417345344713010,                         # E-T2 round-13 roots, retired after D-1
    5275324496601373807, 4867512506078119994,                        # M2.4 binding calibration
    837007940343446286, 4394108686856909906, 8456843351981038264,    # M2.4 negative controls, latency, ripple
    1237220207295204858, 1371141928125753100, 3639307289535041094, 3908729496994581303, 705931587789708071,
    491674386282860425, 6946862995386537270, 3292170249665418337, 752266532224825752, 2183645625617922479,
    7232007805453073452, 6276149275515170723,                        # the twelve M2.5 roots
})
LOG_ENV = "DSP_LAB_OUTER_GUARD_LOG"
# Positive control only: extra non-experiment roots to treat as protected, so a verification can show the guard is live.
CANARY_ENV = "DSP_LAB_OUTER_GUARD_CANARY"
PROTECTED = PROTECTED | frozenset(int(x) for x in os.environ.get(CANARY_ENV, "").split(",") if x.strip())


class OuterGuardRefusal(RuntimeError):
    pass


def _ints(seed) -> set[int]:
    if seed is None or isinstance(seed, (np.random.SeedSequence, np.random.BitGenerator, np.random.Generator)):
        return set()
    if isinstance(seed, (int, np.integer)):
        return {int(seed)}
    try:
        return {int(v) for v in np.asarray(seed).ravel().tolist()}
    except (TypeError, ValueError):
        return set()


def _check(seed, where: str) -> None:
    hit = PROTECTED.intersection(_ints(seed))
    if hit:
        path = os.environ.get(LOG_ENV)
        if path:
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(f"{where} {sorted(hit)}\n")
        raise OuterGuardRefusal(f"outer guard: protected root {sorted(hit)} via {where}")


_Real = {n: getattr(np.random, n) for n in ("SeedSequence", "PCG64", "PCG64DXSM", "Philox", "SFC64", "MT19937",
                                            "RandomState")}
_real_default_rng = np.random.default_rng


def _wrap(name: str, base):
    class Guarded(base):  # type: ignore[misc, valid-type]
        def __init__(self, seed=None, *a, **k):
            _check(seed, name)
            super().__init__(seed, *a, **k)
    Guarded.__name__ = Guarded.__qualname__ = f"OuterGuarded{name}"
    return Guarded


def _guarded_default_rng(seed=None):
    _check(seed, "default_rng")
    return _real_default_rng(seed)


def install() -> None:
    for name, base in _Real.items():
        setattr(np.random, name, _wrap(name, base))
    np.random.default_rng = _guarded_default_rng


install()
