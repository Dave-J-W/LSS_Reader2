"""#864 (the owner, 2026-12-22: "Add per-run median"): the Qz resolution of a run, the median σ_Q of the Qres and Qoff
joint fit over the first scan of every reflectivity series of a SPEC file that crosses the edge
(``lss_core.qres_run``, ``Experiment.qres_run``).

Known truth on a stand-in run (synthetic edges smeared by chosen widths, sampled as the owner samples, 0.3 % errors):
the median and quartiles come back; an edge whose fit is refused (two points below the edge) and one that cannot
be reduced are counted and left out;
energies get a median each; each edge is fitted once (the cache), again when its scan gains points, and a Cancel
keeps what was fitted. On the public NX school file (real data): its two edges give no width, as the edge studies
found."""
import itertools

import numpy as np
import pytest

from lss_core import absorbers, fresnel as F, progress as progressmod, qres_run as QR
from lss_core.experiment import Experiment
from lss_core.series import Series

NX = 'sample_data/NX_school/2026sep/20260923'
Q = np.round(np.arange(0.013, 0.0605, 0.001), 6)      # the owner's sampling: steps of 0.001 from 0.013
HIGH = np.round(np.arange(0.03, 0.1005, 0.002), 6)    # a later scan of a series: above the edge
# through the edge with 2 points below it (0.0185, 0.021), then the usual steps above it
FEW_BELOW = np.round(np.concatenate([[0.0185, 0.021], np.arange(0.0225, 0.0606, 0.001)]), 6)
_ids = itertools.count()


def _edge(sigma, energy=10.0, qoff=-1.6e-4, rel=0.003, seed=1, q=Q):
    """(q, R, dR) of an edge smeared by a Gaussian of ``sigma`` with water's absorption at ``energy``."""
    rng = np.random.default_rng(seed)
    beta = F.subphase_beta(F.subphase('water'), energy)
    r = F.fresnel_smeared(q + qoff, F.QC_WATER, sigma, beta, energy) * 3e5
    s = rel * r
    return np.column_stack([q, r + rng.normal(0, s), s])


class _Scan:
    def __init__(self, q, energy):
        self.columns = {'L': np.asarray(q, float), 'Monc': np.full(len(q), 1e5)}
        self.parameters = {'Wavelength': absorbers.HC_KEV_ANGSTROM / energy}


class _Ref:
    def __init__(self, n, rows):
        self.per_scan = {n: rows}


class _Run:
    """A SPEC file's run as qres_run reads it: its series (``series_info``), each scan's Qz and wavelength, and
    ``reflectivity([scan])``, here a synthetic edge (or the error it raises). ``calls``: the scans reduced."""

    def __init__(self):
        self.specfile = 'stand-in-%d' % next(_ids)      # each run its own file: nothing shared through the cache
        self.scans, self.rows, self.groups, self.calls = {}, {}, [], []

    def series(self, kind, scans):
        """A series of ``kind`` from [(scan, q, energy, rows or an exception), ...]."""
        for n, q, energy, rows in scans:
            self.scans[n] = _Scan(q, energy)
            self.rows[n] = rows
        self.groups.append(Series('s%d' % len(self.groups), kind, len(scans),
                                  {i + 1: n for i, (n, *_) in enumerate(scans)}))
        return self

    def series_info(self):
        return [], self.groups, {}

    def reflectivity(self, scans, **kw):
        n = scans[0]
        self.calls.append(n)
        if isinstance(self.rows[n], Exception):
            raise self.rows[n]
        return _Ref(n, self.rows[n])


WIDTHS = (3.0e-4, 3.4e-4, 3.8e-4, 4.2e-4, 4.6e-4)


def _known_run():
    run = _Run()
    for i, w in enumerate(WIDTHS):            # five series, each edge first, then a scan above it
        run.series('reflectivity', [(10 * i + 10, Q, 10.0, _edge(w, seed=i + 1)), (10 * i + 11, HIGH, 10.0, None)])
    run.series('reflectivity', [(60, HIGH, 10.0, None), (61, FEW_BELOW, 10.0, _edge(3.8e-4, seed=9, q=FEW_BELOW))])
    run.series('reflectivity', [(70, Q, 10.0, ValueError('no frame found for scan 70'))])    # its frames absent
    run.series('burn', [(80, Q, 10.0, _edge(3.8e-4, seed=8))])         # not a reflectivity: not an edge of the run
    return run


def test_the_run_median_reads_the_widths_of_its_edges():
    run = _known_run()
    got = QR.run_resolution(run)
    assert [e.scan for e in got.edges] == [10, 20, 30, 40, 50, 61, 70]     # each series' first scan through the edge
    assert (got.n_edges, got.n_read, got.n_no_width, got.n_not_fitted) == (7, 5, 1, 1)
    few = next(e for e in got.edges if e.scan == 61)             # its series' second scan, 2 points below the edge
    assert not few.read and 'few points below the edge' in few.flags
    absent = next(e for e in got.edges if e.scan == 70)
    assert not absent.read and 'no frame found' in absent.error
    (m,) = got.energies
    assert m.n_read == 5 and m.energy_kev == pytest.approx(10.0)
    assert m.sigma_q == pytest.approx(np.median(WIDTHS), rel=0.06)          # known truth: 3.8e-4
    assert m.sigma_q_q1 == pytest.approx(3.4e-4, rel=0.08) and m.sigma_q_q3 == pytest.approx(4.2e-4, rel=0.08)
    lam = absorbers.HC_KEV_ANGSTROM / 10.0
    assert m.sigma_alpha_urad == pytest.approx(m.sigma_q / (4 * np.pi / lam) * 1e6, rel=0.02)
    line = got.summary(10.0)
    assert 'sigma_Q median %.2e' % m.sigma_q in line and 'over 5 of 7 edges at 10.0 keV' in line
    assert '1 read no width, 0 below the floor (1e-04), 1 could not be fitted' in line
    saved = got.as_dict()
    assert saved['n_edges'] == 7 and saved['energies'][0]['sigma_q'] == m.sigma_q


def test_a_width_read_below_the_floor_is_left_out():
    """Sharp edges (σ_Q 0) that the fit does not refuse read a width below the studies' floor (1e-4), where a width
    cannot be told from 0 (card s06; seeds 0-2 read 1.4-3.7e-5, seed 4 is refused): counted, left out, and the median
    is that of the wide edges alone, bit for bit."""
    wide = _Run()
    for i, w in enumerate(WIDTHS):
        wide.series('reflectivity', [(10 * i + 10, Q, 10.0, _edge(w, seed=i + 1))])
    both = _Run()
    both.scans, both.rows, both.groups = dict(wide.scans), dict(wide.rows), list(wide.groups)
    for k, seed in enumerate((0, 1, 2, 4)):
        both.series('reflectivity', [(100 + k, Q, 10.0, _edge(1e-9, seed=seed))])
    alone, got = QR.run_resolution(wide, cache={}), QR.run_resolution(both, cache={})
    assert (got.n_edges, got.n_read, got.n_below_floor, got.n_no_width, got.n_not_fitted) == (9, 5, 3, 1, 0)
    low = [e for e in got.edges if 'below the floor' in e.flags]
    assert [e.scan for e in low] == [100, 101, 102] and all(0 < e.sigma_q < QR.FLOOR and not e.read for e in low)
    assert repr(got.energies) == repr(alone.energies)
    assert '3 below the floor (1e-04)' in got.summary(10.0) and got.as_dict()['n_below_floor'] == 3


def test_each_energy_has_its_own_median_and_the_same_spread_of_angles():
    """σ_Q = (4π/λ) σ_α: at a fixed spread of angles, 15 keV's widths are 1.5 × 10 keV's."""
    alpha = 37e-6
    run = _Run()
    for i in range(6):
        e = 10.0 if i < 3 else 15.0
        sig = alpha * 4 * np.pi * e / absorbers.HC_KEV_ANGSTROM
        run.series('reflectivity', [(i + 1, Q, e + 0.01 * (i % 2), _edge(sig, energy=e, seed=20 + i))])
    got = QR.run_resolution(run)
    low, high = got.at(10.0), got.at(15.02)
    assert low is not None and high is not None and got.at(12.0) is None
    assert (low.n_read, high.n_read) == (3, 3)
    assert high.sigma_q / low.sigma_q == pytest.approx(1.5, rel=0.04)
    assert low.sigma_alpha_urad == pytest.approx(37, rel=0.05) and high.sigma_alpha_urad == pytest.approx(37, rel=0.05)
    assert 'at 15.0 keV' in got.summary(15.0)


def test_each_edge_is_fitted_once_and_again_when_its_scan_gains_points():
    run = _known_run()
    cache = {}
    first = QR.run_resolution(run, cache=cache)
    assert sorted(run.calls) == [10, 20, 30, 40, 50, 61, 70]
    run.calls.clear()
    assert _same(QR.run_resolution(run, cache=cache), first) and run.calls == []     # nothing fitted again
    run.series('reflectivity', [(90, Q, 10.0, _edge(3.6e-4, seed=30))])               # the file gained a series
    grown = QR.run_resolution(run, cache=cache)
    assert run.calls == [90] and grown.n_edges == 8
    run.calls.clear()
    run.scans[90].columns['L'] = np.append(Q, 0.061)                                  # its scan gained a point
    QR.run_resolution(run, cache=cache)
    assert run.calls == [90]
    run.calls.clear()
    QR.run_resolution(run, cache=cache, reduce=dict(errors='legacy'))                 # other settings: all again
    assert len(run.calls) == 8
    fresh = QR.run_resolution(_copy(run), cache={})                                    # the cache changes nothing
    assert _same(fresh.edges, QR.run_resolution(run, cache=cache, reduce=dict(errors='legacy')).edges)


def _same(a, b):
    """Bit for bit, a nan equal to a nan (repr: the shortest float that reads back the same)."""
    return repr(a) == repr(b)


def _copy(run):
    other = _Run()
    other.scans, other.rows, other.groups = run.scans, run.rows, run.groups
    return other


class _StopAfter(progressmod.Progress):
    def __init__(self, k):
        super().__init__()
        self.k = k

    def step(self, n=1, text=None):
        super().step(n, text)
        if self.done >= self.k:
            self.cancel()


def test_a_cancel_keeps_the_edges_fitted_and_the_next_call_fits_the_rest():
    run = _known_run()
    cache = {}
    with pytest.raises(progressmod.Cancelled):
        QR.run_resolution(run, cache=cache, progress=_StopAfter(2))
    assert len(cache) == 2 and run.calls == [10, 20]
    run.calls.clear()
    got = QR.run_resolution(run, cache=cache)
    assert run.calls == [30, 40, 50, 61, 70]
    assert _same(got, QR.run_resolution(_copy(run), cache={}))     # as if never stopped, bit for bit


def test_the_process_cache_is_shared_and_cleared():
    QR.clear_cache()
    run = _known_run()
    one = QR.run_resolution(run)
    run.calls.clear()
    assert _same(QR.run_resolution(run), one) and run.calls == []   # kept between calls (and windows)
    QR.clear_cache()
    QR.run_resolution(run)
    assert len(run.calls) == 7


def test_the_run_leaves_the_costly_edge_fits_kept():
    """The run's quick fits do not push the window's fits (a fit and its bootstrap, ~1 s) out of the edge memo; a
    fit outside the memo is the fit inside it, bit for bit."""
    F.clear_edge_fits()
    q, r, s = _edge(3.8e-4).T
    kept = F.fit_edge_resolution(q, r, s, bootstrap=5)
    QR.run_resolution(_known_run())
    assert len(F._EDGE_FITS) == 1
    again = F.fit_edge_resolution(q, r, s, bootstrap=5, memo=False)
    assert (again.qoff, again.sigma_q, again.qoff_err, again.sigma_q_err, again.chi2_dof) == \
        (kept.qoff, kept.sigma_q, kept.qoff_err, kept.sigma_q_err, kept.chi2_dof)


def test_the_window_and_the_run_decide_alike():
    """qres_qoff_refusal is the joint fit's decision in propose_qoff and in the run alike."""
    q, r, s = _edge(3.8e-4).T
    fit = F.fit_edge_resolution(q, r, s, bootstrap=0)
    assert F.qres_qoff_refusal(fit) == [] and F.propose_qoff(q, r, s, method='qres_qoff', bootstrap=0).method == 'qres_qoff'
    q, r, s = _edge(3.8e-4, q=FEW_BELOW).T
    fit = F.fit_edge_resolution(q, r, s, bootstrap=0)
    assert F.qres_qoff_refusal(fit) == ['few points below the edge']
    assert F.propose_qoff(q, r, s, method='qres_qoff', bootstrap=0).method == 'edge'
    assert F.qres_qoff_refusal(None) == ['not made']


def test_nx_school_reads_no_width_on_its_edges():
    """Real data: the public file's reflectivity series 6-9 starts through the edge, where the joint fit reads no
    width (σ_Q at its bound, ill-conditioned; card s01 of docs/trails/864-qoff-resolution); scan 3, a quick survey
    in steps of 0.048 1/A, spans the edge but gives no point the fit can use."""
    exp = Experiment(NX)
    assert QR.edge_scans(exp, F.QC_WATER) == [3, 6]
    got = exp.qres_run(cache={})
    six = next(e for e in got.edges if e.scan == 6)
    assert not six.read and 'sigma_q at its bound' in six.flags and six.energy_kev == pytest.approx(10.0, abs=0.05)
    three = next(e for e in got.edges if e.scan == 3)
    assert not three.read and three.error.startswith('not fitted')
    assert got.energies == [] and got.at(10.0) is None
    assert got.summary(10.0).startswith('Qz resolution of the run: no edge read a width (2 edges')
    d = np.asarray(exp.reflectivity([6], errors='budget').per_scan[6], float)        # the window's way decides alike
    beta = F.subphase_beta(F.subphase('water'), six.energy_kev)
    assert F.propose_qoff(d[:, 0], d[:, 1], d[:, 2], method='qres_qoff', bootstrap=0, beta=beta,
                          energy_kev=six.energy_kev).method == 'edge'
