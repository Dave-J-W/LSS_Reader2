"""The edge fit (Qoff and σ_Q with its bootstrap) is made once per set of inputs (#411): the same inputs again give
a copy of the kept fit, the same bit for bit, and any change of an input (or of the module's bounds and starts)
makes it again. Its replicates on the worker processes: ``test_procpool.py`` (I48)."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

from lss_core import fresnel as F           # noqa: E402
import qoff_resolution_study as S           # noqa: E402


@pytest.fixture
def counted(monkeypatch):
    """Every edge fit actually made (not taken from the memo), from an empty memo."""
    F.clear_edge_fits()
    made = []
    real = F._fit_edge_resolution

    def count(*a):
        made.append(a)
        return real(*a)
    monkeypatch.setattr(F, '_fit_edge_resolution', count)
    yield made
    F.clear_edge_fits()


def _fields(f):
    return {k: (np.asarray(v).tobytes() if isinstance(v, np.ndarray) else repr(v)) for k, v in vars(f).items()}


def test_the_same_inputs_make_the_fit_once_and_hand_out_copies(counted):
    q, r, s = S.edge_scan(seed=[5, 0])
    a = F.fit_edge_resolution(q, r, s, qc=S.QC, beta=S.BETA, bootstrap=20, seed=1)
    note, first = a.note, float(a.points[0])
    a.note = 'a caller changed what it got'
    a.points[0] = -1.0
    b = F.fit_edge_resolution(q.copy(), r.copy(), s.copy(), qc=S.QC, beta=S.BETA, bootstrap=20, seed=1)
    assert len(counted) == 1 and b.note == note and b.points[0] == first
    F.clear_edge_fits()
    c = F.fit_edge_resolution(q, r, s, qc=S.QC, beta=S.BETA, bootstrap=20, seed=1)
    assert len(counted) == 2 and _fields(b) == _fields(c)              # kept = made again, bit for bit


@pytest.mark.parametrize('change', ['one ulp in R', 'seed', 'bootstrap', 'no sigma', 'float32 R', 'qc', 'beta',
                                    'energy', 'q range', 'f_scale', 'roughness', 'bounds', 'starts'])
def test_any_changed_input_makes_it_again(counted, monkeypatch, change):
    q, r, s = S.edge_scan(seed=[5, 1])
    kw = dict(qc=S.QC, beta=S.BETA, bootstrap=5, seed=2)
    F.fit_edge_resolution(q, r, s, **kw)
    r2, s2 = r.copy(), s
    if change == 'one ulp in R':
        r2[7] = np.nextafter(r2[7], np.inf)
    elif change == 'seed':
        kw['seed'] = 3
    elif change == 'bootstrap':
        kw['bootstrap'] = 6
    elif change == 'no sigma':
        s2 = None
    elif change == 'float32 R':
        r2 = r.astype(np.float32)
    elif change == 'qc':
        kw['qc'] = np.nextafter(S.QC, 1.0)
    elif change == 'beta':
        kw['beta'] = None
    elif change == 'energy':
        kw['energy_kev'] = 10.000001
    elif change == 'q range':
        kw['q_max'] = 0.029
    elif change == 'f_scale':
        kw['f_scale'] = 2.5
    elif change == 'roughness':
        kw['roughness'] = 3.0
    elif change == 'bounds':
        monkeypatch.setattr(F, 'SIGMA_Q_BOUNDS', (F.SIGMA_Q_BOUNDS[0], F.SIGMA_Q_BOUNDS[1] * 1.5))
    elif change == 'starts':
        monkeypatch.setattr(F, 'SIGMA_Q_STARTS', tuple(F.SIGMA_Q_STARTS)[:1])
    F.fit_edge_resolution(q, r2, s2, **kw)
    assert len(counted) == 2


def test_the_memo_is_bounded_and_keeps_the_latest(counted, monkeypatch):
    monkeypatch.setattr(F, 'EDGE_FITS_KEPT', 3)
    q, r, s = S.edge_scan(seed=[5, 2])
    for seed in range(5):
        F.fit_edge_resolution(q, r, s, qc=S.QC, beta=S.BETA, bootstrap=3, seed=seed)
    assert len(F._EDGE_FITS) == 3 and len(counted) == 5
    F.fit_edge_resolution(q, r, s, qc=S.QC, beta=S.BETA, bootstrap=3, seed=4)          # kept
    F.fit_edge_resolution(q, r, s, qc=S.QC, beta=S.BETA, bootstrap=3, seed=0)          # dropped: made again
    assert len(counted) == 6


def test_an_edge_that_is_not_measured_is_kept_too_and_bad_input_still_raises(counted):
    q = np.linspace(0.025, 0.03, 20)                    # all above the edge
    f = F.fit_edge_resolution(q, np.ones_like(q), None, qc=S.QC, beta=S.BETA, bootstrap=5)
    g = F.fit_edge_resolution(q, np.ones_like(q), None, qc=S.QC, beta=S.BETA, bootstrap=5)
    assert not f.ok and not g.ok and f.note == g.note and len(counted) == 1
    for k in (2, 3):                                    # an error is raised each time, never kept
        with pytest.raises((ValueError, IndexError)):
            F.fit_edge_resolution(q, np.ones(3), None, qc=S.QC, beta=S.BETA, bootstrap=5)
        assert len(counted) == k
