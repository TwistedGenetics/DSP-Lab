"""M2.3 Stage B against the independent M2.6 estimator reference (pre-registration SB-3 and the second part of SB-4;
canonical correlation of amendment 1): LAB-LINE-R01..R03.

The production measurement (`dsp_lab.analysis.lines`, revision 1, frozen at 32dbceb) is compared with
`dsp_lab.reference.estimators` (M2.6 round 3, merged at 0ddbf39), which computes the Gram matrices in closed form
without forming the design matrix and never imports production code. The reference weights come from the reference
module, not from production. One capture per pre-registered study family (A-E, scripts/m2_3/stage_b_statistics.py)
with a test seed that is not the study's (the study root is spent)."""
from __future__ import annotations

import hashlib
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.analysis import lines as L
from dsp_lab.reference import estimators as E

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("stage_b_statistics_r", ROOT / "scripts" / "m2_3" / "stage_b_statistics.py")
S = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = S
_spec.loader.exec_module(S)
# Fixture root from a label (the M2.6 round-2 rule); the agreement tested is algebraic, so this is not statistical
# evidence. Not a study root and not a spent root.
SEED_LABEL = ("DSP-LAB M2.3 Stage B SB-3 reference integration test fixture "
              "(deterministic agreement, not statistical evidence)")
TEST_SEED = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % 2**63  # 3476959494557341653
SB3_TOL = 1e-9        # pre-registered: relative Frobenius
SB4_TOL = 1e-9


@pytest.fixture(scope="module")
def measurements():
    out = {}
    with config.use(config.load("8.0.0")):
        for i, (fam, spec) in enumerate(sorted(S.FAMILIES.items())):
            rng = np.random.default_rng([TEST_SEED, 30, i])
            x = S.RF.sampled(spec["lines"], S.FS, S.N) + S.SIGMA * rng.standard_normal(S.N)
            noise = S.SIGMA * rng.standard_normal(S.N) if spec["noise"] == "reference" else None
            freqs = [f for f, _ in spec["lines"]]
            out[fam] = (spec, freqs, L.measure(x, S.FS, freqs, weighting=spec["weighting"], noise=noise))
    return out


@pytest.mark.parametrize("fam", sorted(S.FAMILIES))
def test_sb3_covariance_equals_independent_reference(measurements, fam):
    """LAB-LINE-R01 (SB-3): the production covariance equals sigma^2 M^-1 S M^-1 from the reference, with the same
    sigma^2, within 1e-9 relative (Frobenius), for every study family; the coefficient layouts are identical."""
    spec, freqs, m = measurements[fam]
    assert [tuple(c) for c in m.columns] == list(E.coefficient_layout(S.FS, freqs))
    ref = E.wls_covariance(S.N, S.FS, freqs, E.weights(spec["weighting"], S.N), m.noise["sigma2"])
    rel = np.linalg.norm(m.covariance - ref) / np.linalg.norm(ref)
    assert rel <= SB3_TOL, (fam, rel)


@pytest.mark.parametrize("fam", sorted(S.FAMILIES))
def test_sb4_denominator_and_dof_equal_reference(measurements, fam):
    """LAB-LINE-R02 (SB-4, second part): the residual-variance denominator d and the Satterthwaite dof nu of the
    unweighted residual equal the reference's within 1e-9 relative."""
    spec, freqs, m = measurements[fam]
    w = E.weights(spec["weighting"], S.N)
    d_ref = E.residual_variance_denominator(S.N, S.FS, freqs, w)
    nu_ref = E.effective_dof(S.N, S.FS, freqs, w)
    assert abs(m.noise["residual_denominator"] - d_ref) <= SB4_TOL * d_ref, fam
    assert abs(m.noise["residual_dof_satterthwaite"] - nu_ref) <= SB4_TOL * nu_ref, fam


@pytest.mark.parametrize("fam", sorted(S.FAMILIES))
def test_canonical_correlation_equals_reference(measurements, fam):
    """LAB-LINE-R03 (amendment 1): the production canonical correlations equal the reference's ``line_correlation``
    (measure "canonical") within 1e-9 absolute."""
    spec, freqs, m = measurements[fam]
    g = m.covariance / m.noise["sigma2"]
    rho = L.canonical_correlations(g, [tuple(c) for c in m.columns], len(freqs))
    ref = E.line_correlation(S.N, S.FS, freqs, E.weights(spec["weighting"], S.N), measure="canonical")
    off = ~np.eye(len(freqs), dtype=bool)
    assert np.max(np.abs(rho[off] - ref[off])) <= 1e-9, fam
