"""#570, the MCA meta tabs, task 1: the per-element result keeps each element's (and the sum's free fit's) fitted
centre, FWHM and reduced chi2 (lss_core.mcaelements_store), in the workbook's long form as three more columns (an old
seven-column result reads with them NaN), and lss_core.mcameta.element_checks makes the series the "Element checks"
pages draw. Seven-element data is synthetic (tests/synthetic/mca_elements.py), written under tmp_path.

Task 3: the Alternative fits' job (lss_core.procjob.fit_alternatives_job) and series (mcameta.AlternativesData), with a
test fake of fitbench's fit_candidates_series (its module is not here before gidder's sync)."""
import dataclasses
import functools
import pickle
import sys
import threading
import time
import types
import warnings

import numpy as np
import pytest

from synthetic import mca_elements as me
from lss_core import mcaelements as E
from lss_core import mcaelements_fit as F
from lss_core import mcaelements_store as S
from lss_core import mcameta as M
from lss_core import procjob
from lss_core import progress as pg
from lss_core import workbook as workbookmod
import lss_core.fitcore
from lss_core.fitcore import peaks

SHARE = [1.0, 0.9, 1.1, 1.3, 0.8, 1.0, 0.7]
OPT = peaks.FitOptions(x_range=(4.6, 5.4))


@pytest.fixture(scope='module')
def built(tmp_path_factory):
    """A real fit (fitbench's method) of a three-point series, element 3 missing from point 1, built as the window
    builds mcaElementsData."""
    p = str(tmp_path_factory.mktemp('meta') / 'a_1_mca')
    me.write_mca_elements(p, npts=3, share=SHARE, dt_factors=[1.0, 1.004, 1.012, 1.026, 1.0, 1.001, 1.02],
                          missing=((1, 3),))
    es = E.read(p)
    s = F.series_of(es, None, normalise='Monc')
    fit = F.fit_elements(s['each'], s['total'], dict(options=OPT))
    return fit, S.build(fit, [1, 2, 3], es.q, es.energy)


# ---- the kept numbers -----------------------------------------------------------------------------------------------

def test_build_keeps_each_elements_centre_fwhm_and_chi2_from_its_fit(built):
    fit, d = built
    for e in d.elements:
        g = d.each[e]
        for k in ('centre', 'fwhm', 'chi2_dof'):
            assert g[k].shape == (3,) and g[k].dtype == float, (e, k)
        for p, r in enumerate(g['results']):
            if r is None:
                assert np.isnan(g['centre'][p]) and np.isnan(g['fwhm'][p]) and np.isnan(g['chi2_dof'][p])
                continue
            assert g['centre'][p] == r.peaks[0].centre and g['fwhm'][p] == r.peaks[0].fwhm
            assert g['chi2_dof'][p] == r.chi2_dof
        assert np.array_equal(g['centre'], fit.each[e]['centre'], equal_nan=True)
    assert np.isnan(d.each[3]['centre'][1]) and np.isfinite(d.each[3]['centre'][[0, 2]]).all()   # absent: NaN
    for e in (1, 2, 4, 5, 6, 7):
        assert np.isfinite(d.each[e]['centre']).all() and (d.each[e]['fwhm'] > 0).all()
        assert (d.each[e]['chi2_dof'] > 0).all()
        assert np.all(np.abs(d.each[e]['centre'] - 5.0) < 0.02)


def test_build_keeps_the_sums_free_fit(built):
    fit, d = built
    assert len(fit.total_results) == 3
    for p, r in enumerate(fit.total_results):
        assert d.total_centre[p] == r.peaks[0].centre and d.total_fwhm[p] == r.peaks[0].fwhm
        assert d.total_chi2[p] == r.chi2_dof
    # the element's centre offset is its centre minus this one, as fitbench's interface makes it
    assert np.allclose(d.each[1]['centre_offset'], d.each[1]['centre'] - d.total_centre)


def test_the_sums_three_are_nan_without_a_result():
    from types import SimpleNamespace
    r = SimpleNamespace(peaks=[SimpleNamespace(centre=5.0, fwhm=0.2)], chi2_dof=1.1)
    tc, tf, tx = S._total_kept([r, None, SimpleNamespace(peaks=[], chi2_dof=2.0)], 4)
    assert tc[0] == 5.0 and tf[0] == 0.2 and tx[0] == 1.1
    assert np.isnan(tc[1:]).all() and np.isnan(tf[1:]).all() and np.isnan(tx[1:]).all()
    d = _fake()
    assert d.total_centre.shape == (3,) and np.isnan(d.total_centre).all()       # the NaN default
    assert np.isnan(d.total_fwhm).all() and np.isnan(d.total_chi2).all()


# ---- the long form --------------------------------------------------------------------------------------------------

def test_long_form_keeps_the_three_and_round_trips(built):
    _fit, d = built
    arr, cols = S.long_rows(d)
    assert cols == ['frame', 'Qz', 'energy', 'element', 'I', 'dI', 'flag', 'centre', 'fwhm', 'chi2_dof']
    assert arr.shape == (3 * 8, 10)
    comb = arr[arr[:, 3] == 0]
    assert np.array_equal(comb[:, 7], d.total_centre) and np.array_equal(comb[:, 8], d.total_fwhm)
    assert np.array_equal(comb[:, 9], d.total_chi2)
    e4 = arr[arr[:, 3] == 4]
    assert np.array_equal(e4[:, 7], d.each[4]['centre']) and np.array_equal(e4[:, 9], d.each[4]['chi2_dof'])
    back = S.from_long(arr, d.method)
    for e in d.elements:
        for k in ('centre', 'fwhm', 'chi2_dof', 'I', 'dI'):
            assert np.array_equal(back.each[e][k], d.each[e][k], equal_nan=True), (e, k)
        assert np.allclose(back.each[e]['centre_offset'], d.each[e]['centre_offset'], equal_nan=True, atol=1e-12)
        assert np.isnan(back.each[e]['summing_cost']).all()                    # not kept: NaN
    for k in ('total_centre', 'total_fwhm', 'total_chi2'):
        assert np.array_equal(getattr(back, k), getattr(d, k), equal_nan=True), k
    assert M.element_checks(back)['missing'] is False


def test_an_old_seven_column_result_reads_with_the_three_nan(built):
    _fit, d = built
    arr, _cols = S.long_rows(d)
    old = arr[:, :7]
    back = S.from_long(old, d.method)
    assert tuple(back.elements) == tuple(d.elements)
    assert np.allclose(back.combined_I, d.combined_I) and np.allclose(back.each[2]['I'], d.each[2]['I'])
    for e in back.elements:
        for k in ('centre', 'fwhm', 'chi2_dof', 'centre_offset'):
            assert back.each[e][k].shape == (3,) and np.isnan(back.each[e][k]).all(), (e, k)
    assert np.isnan(back.total_centre).all() and np.isnan(back.total_fwhm).all() and np.isnan(back.total_chi2).all()
    assert M.element_checks(back)['missing'] is True
    # a flat seven-column vector (the old reshape) still reads
    flat = S.from_long(old.reshape(-1), d.method)
    assert np.allclose(flat.combined_I, d.combined_I) and np.isnan(flat.total_chi2).all()


def test_the_workbook_holds_ten_values_and_an_older_workbook_grows_to_them(built, tmp_path):
    import openpyxl
    _fit, d = built
    arr, cols = S.long_rows(d)
    path = str(tmp_path / 'x_reader.xlsx')
    wb = workbookmod.Workbook(path)
    old_id = wb.add_result('fluorescence elements', [1], arr[:, :7], columns=cols[:7], label='old')
    wb.save()
    # made an older workbook: its Data sheet had v1 to v8 only
    raw = openpyxl.load_workbook(path)
    head = [c.value for c in raw['Data'][1]]
    raw['Data'].delete_cols(head.index('v9') + 1, 2)
    raw.save(path)
    assert [c.value for c in openpyxl.load_workbook(path)['Data'][1]][-1] == 'v8'
    wb = workbookmod.Workbook(path)
    assert [c.value for c in wb.wb['Data'][1]][-2:] == ['v9', 'v10']
    new_id = wb.add_result('fluorescence elements', [1], arr, columns=cols, label='new')
    wb.save()
    wb = workbookmod.Workbook(path)
    a_old, a_new = wb.data(old_id), wb.data(new_id)
    assert a_old.shape == (24, 7) and np.allclose(a_old, arr[:, :7], equal_nan=True)
    # the xlsx text of a float is not always its every bit: 1e-12 relative
    assert a_new.shape == (24, 10) and np.allclose(a_new, arr, equal_nan=True, rtol=1e-12, atol=0)
    back_old, back_new = S.from_long(a_old, d.method), S.from_long(a_new, d.method)
    assert np.isnan(back_old.each[1]['fwhm']).all()
    assert np.allclose(back_new.each[1]['fwhm'], d.each[1]['fwhm'], rtol=1e-12, atol=0)
    assert np.allclose(back_new.total_chi2, d.total_chi2, rtol=1e-12, atol=0)
    assert [r['columns'] for r in wb.results(kind='fluorescence elements')][-1] == ', '.join(cols)


# ---- element_checks ---------------------------------------------------------------------------------------------------

def _fake(P=3, E_=(1, 2)):
    each = {}
    for i, e in enumerate(E_):
        each[e] = dict(I=np.array([1.0, 2.0, 3.0]) * (i + 1), dI=np.array([0.1, 0.2, 0.3]), flag=np.zeros(P, int),
                       centre_offset=np.array([0.001, -0.002, np.nan]) * (i + 1),
                       summing_cost=np.array([0.5, 0.25, np.nan]),
                       centre=np.array([5.001, 4.998, np.nan]), fwhm=np.array([0.15, 0.16, np.nan]) + 0.01 * i,
                       chi2_dof=np.array([1.1, 0.9, np.nan]),
                       words=[[], ['at its bound: fwhm'], ['absent']] if i == 0 else [['pulled: centre'], [], []])
    return S.ElementsData(method='m', elements=E_, frame=np.arange(1, P + 1.0), q=np.linspace(0.01, 0.02, P),
                          energy=np.full(P, 10.0), combined_I=np.array([3.0, 6.0, 9.0]),
                          combined_dI=np.ones(P), each=each, notes={e: [] for e in E_},
                          total_I=np.array([2.9, 6.2, 9.0]), total_dI=np.array([0.1, 0.4, 0.0]))


def test_element_checks_by_hand():
    d = _fake()
    d.total_fwhm = np.array([0.17, 0.18, np.nan])
    d.total_chi2 = np.array([1.2, 1.0, np.nan])
    rows = [[1, 0.01, 10.0, 3.0, 0.2], [2, 0.015, 10.0, 6.0, 0.1], [3, 0.02, 10.0, 9.5, 0.5]]
    with warnings.catch_warnings():
        warnings.simplefilter('error')                                  # no warning escapes
        c = M.element_checks(d, rows)
    assert np.array_equal(c['x']['frame'], [1, 2, 3]) and np.array_equal(c['x']['q'], d.q)
    assert np.array_equal(c['x']['energy'], d.energy)
    assert np.allclose(c['offset_ev'][1], [1.0, -2.0, np.nan], equal_nan=True)
    assert np.allclose(c['offset_ev'][2], [2.0, -4.0, np.nan], equal_nan=True)
    assert np.allclose(c['fwhm_ev'][1], [150.0, 160.0, np.nan], equal_nan=True)
    assert np.allclose(c['fwhm_ev'][2], [160.0, 170.0, np.nan], equal_nan=True)
    assert np.allclose(c['chi2'][1], [1.1, 0.9, np.nan], equal_nan=True)
    assert np.allclose(c['sum_fwhm_ev'], [170.0, 180.0, np.nan], equal_nan=True)
    assert np.allclose(c['sum_chi2'], [1.2, 1.0, np.nan], equal_nan=True)
    # (combined - total) / total dI: (3 - 2.9) / 0.1, (6 - 6.2) / 0.4, 0 / 0
    assert np.allclose(c['loss_elements'], [1.0, -0.5, np.nan], equal_nan=True)
    # (total - Fit lines' I) / Fit lines' dI: (2.9 - 3) / 0.2, (6.2 - 6) / 0.1, (9 - 9.5) / 0.5
    assert np.allclose(c['loss_sum'], [-0.5, 2.0, -1.0])
    assert np.allclose(c['summing_cost'], [0.5, 0.25, np.nan], equal_nan=True)
    assert c['words'][1] == [[], ['at its bound: fwhm'], ['absent']]
    assert c['missing'] is False


def test_marked_from_the_words():
    d = _fake()
    c = M.element_checks(d)
    assert c['marked'][1].dtype == bool and list(c['marked'][1]) == [False, True, False]    # 'absent' is not marked
    assert list(c['marked'][2]) == [True, False, False]
    assert M.is_marked(['at its bound: centre']) and M.is_marked(['x', 'pulled'])
    assert not M.is_marked(['not at its bound']) and not M.is_marked([])


def test_loss_sum_is_nan_without_rows_or_with_other_points():
    d = _fake()
    assert np.isnan(M.element_checks(d)['loss_sum']).all() and M.element_checks(d)['loss_sum'].shape == (3,)
    assert np.isnan(M.element_checks(d, [[1, 0.01, 10.0, 3.0, 0.2]])['loss_sum']).all()
    zero = [[1, 0.01, 10.0, 3.0, 0.0], [2, 0.015, 10.0, 6.0, 0.0], [3, 0.02, 10.0, 9.0, np.nan]]
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        c = M.element_checks(d, zero)
    assert np.isnan(c['loss_sum']).all()                               # a zero or NaN error: NaN, no warning


def test_an_element_without_the_kept_fields_and_words():
    """A result made before the three were kept (no keys at all, as the old store gave): NaN, empty words."""
    d = _fake()
    for g in d.each.values():
        for k in ('centre', 'fwhm', 'chi2_dof', 'words', 'centre_offset'):
            g.pop(k)
    c = M.element_checks(d)
    assert c['missing'] is True and np.isnan(c['fwhm_ev'][1]).all() and np.isnan(c['offset_ev'][2]).all()
    assert c['words'][1] == [[], [], []] and not c['marked'][1].any()
    arr, cols = S.long_rows(d)                                          # the long form copes too
    assert arr.shape == (9, 10) and np.isnan(arr[:, 7:]).all()


def test_element_checks_on_a_real_fit(built):
    _fit, d = built
    rows = np.column_stack([d.frame, d.q, d.energy, d.total_I * 1.01, d.total_dI])
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        c = M.element_checks(d, rows)
    assert c['missing'] is False
    for e in (1, 2, 4, 5, 6, 7):
        assert np.isfinite(c['offset_ev'][e]).all() and np.isfinite(c['fwhm_ev'][e]).all()
        assert np.isfinite(c['chi2'][e]).all() and np.all(np.abs(c['offset_ev'][e]) < 20)
        assert np.all((c['fwhm_ev'][e] > 50) & (c['fwhm_ev'][e] < 1000))
        assert len(c['words'][e]) == 3 and c['marked'][e].shape == (3,)
    assert np.isnan(c['fwhm_ev'][3][1]) and np.isfinite(c['fwhm_ev'][3][[0, 2]]).all()
    assert c['words'][3][1] == ['absent'] and not c['marked'][3][1]
    assert np.isfinite(c['sum_fwhm_ev']).all() and np.isfinite(c['sum_chi2']).all()
    assert np.isfinite(c['loss_elements']).all()
    assert np.allclose(c['loss_sum'], (d.total_I - d.total_I * 1.01) / d.total_dI)
    assert np.array_equal(c['summing_cost'], d.each[1]['summing_cost'], equal_nan=True)


# ---- task 3: the Alternative fits' job and series, on a test fake of fitbench's fit_candidates_series -------------

@dataclasses.dataclass
class FakeShapeFit:
    """A test fake of fitbench's ShapeFit (lss_core.fitcore.shapes, gidder's sync): the fields only, values by hand."""
    model: object = None
    pearson: object = None
    chi2: float = float('nan')
    dof: float = float('nan')
    r1: float = float('nan')
    runs_z: float = float('nan')
    even: float = float('nan')
    odd: float = float('nan')
    pairs: float = float('nan')
    area: float = float('nan')
    area_err: float = float('nan')
    centre: float = float('nan')
    fwhm: float = float('nan')
    params: dict = dataclasses.field(default_factory=dict)
    at_bound: list = dataclasses.field(default_factory=list)
    words: list = dataclasses.field(default_factory=list)
    converged: bool = True          # gidder, 2026-12-10: False for a best try that failed, why in words[0]


@dataclasses.dataclass
class FakeCandidateSeries:
    """A test fake of fitbench's CandidateSeries: ``sum[kind]``, ``points[i][kind]`` (None if stopped before point i),
    ``kinds``, ``names``, ``seconds``. Module-level, so that it pickles as the real one must."""
    kinds: tuple
    names: tuple
    sum: dict
    points: list
    seconds: float = 0.0


FAKE_KINDS = ('gauss', 'tail', 'voigttail', 'mixtail', 'tails2')


def fake_fit_candidates_series(x, ys, *, window, rates_mcps=None, kinds=FAKE_KINDS, progress=None, stop=None,
                               pause=0.0, gate=None):
    """A test fake of fitbench's fit_candidates_series: per point, a ShapeFit per kind whose area is the point's raw
    counts in the window times the channel width. As gidder's: progress(0, n) once the sum is fitted, then stop()
    checked between points and progress(i, n) after each, i the points done. ``pause``: s per point (the fake only).
    ``gate``: dict(reached, go, after) of threading Events and a count: once ``after`` points are done the fake sets
    ``reached`` and waits for ``go`` (a thread only: the test presses Stop meanwhile, so no timing decides it)."""
    x = np.asarray(x, float)
    ys = [np.asarray(y, float) for y in ys]
    n = len(ys)
    lo, hi = window
    inw = (x >= lo) & (x <= hi)
    step = float(np.median(np.diff(x)))

    def one(y):
        return {k: FakeShapeFit(model=y.copy(), chi2=float(inw.sum()), dof=float(inw.sum() - 3),
                                area=float(y[inw].sum() * step), area_err=float(np.sqrt(y[inw].sum()) * step))
                for k in kinds}
    total = one(np.sum(ys, axis=0))
    if progress is not None:
        progress(0, n)
    points = [{k: None for k in kinds} for _ in range(n)]
    for i, y in enumerate(ys):
        if gate is not None and i == gate['after']:
            gate['reached'].set()
            assert gate['go'].wait(30), 'the test never pressed Stop'
        if stop is not None and stop():
            break
        time.sleep(pause)
        points[i] = one(y)
        if progress is not None:
            progress(i + 1, n)
    return FakeCandidateSeries(kinds=tuple(kinds), names=tuple(k.title() for k in kinds), sum=total,
                               points=points, seconds=0.25)


def _install_fake(pause=0.0):
    mod = types.ModuleType('lss_core.fitcore.shapes')
    mod.fit_candidates_series = functools.partial(fake_fit_candidates_series, pause=pause)
    return mod


def _alt_job_with_fake(progress, pause, *args):
    """In a worker process: put the test fake in place of lss_core.fitcore.shapes there (the parent's monkeypatch
    does not cross the spawn), then run the real job."""
    mod = _install_fake(pause)
    sys.modules['lss_core.fitcore.shapes'] = mod
    lss_core.fitcore.shapes = mod
    return procjob.fit_alternatives_job(progress, *args)


@pytest.fixture
def fake_shapes(monkeypatch):
    """Put the test fake in place of lss_core.fitcore.shapes (no file is made under lss_core/fitcore/)."""
    mod = types.ModuleType('lss_core.fitcore.shapes')
    mod.fit_candidates_series = fake_fit_candidates_series
    monkeypatch.setitem(sys.modules, 'lss_core.fitcore.shapes', mod)
    monkeypatch.setattr(lss_core.fitcore, 'shapes', mod, raising=False)
    return mod


def _spectra(P=4, nx=200):
    x = np.linspace(4.0, 6.0, nx)
    ys = [np.round(1000.0 * (k + 1) * np.exp(-0.5 * ((x - 5.0) / 0.06) ** 2) + 5.0) for k in range(P)]
    return x, ys


def test_alternatives_off_without_fitbenchs_function(monkeypatch):
    monkeypatch.setitem(sys.modules, 'lss_core.fitcore.shapes', None)       # the import fails: ImportError
    monkeypatch.delattr(lss_core.fitcore, 'shapes', raising=False)
    assert M.alternatives_available() is False and M.shapes_module() is None
    with pytest.raises(ImportError):
        procjob.fit_alternatives_job(pg.Progress(), *_spectra(), (4.6, 5.4), None)
    bare = types.ModuleType('lss_core.fitcore.shapes')                       # the module, but not the function yet
    monkeypatch.setitem(sys.modules, 'lss_core.fitcore.shapes', bare)
    monkeypatch.setattr(lss_core.fitcore, 'shapes', bare, raising=False)
    assert M.alternatives_available() is False
    with pytest.raises(ImportError):
        procjob.fit_alternatives_job(pg.Progress(), *_spectra(), (4.6, 5.4), None)
    assert M.WAITS == "waits for fitbench's fit_candidates_series (xrf-fitbench, gidder's sync)"


def test_alternatives_on_with_the_fake(fake_shapes):
    assert M.alternatives_available() is True and M.shapes_module() is fake_shapes


def test_the_job_steps_its_progress_and_its_result_pickles(fake_shapes):
    x, ys = _spectra()
    p = pg.Progress('alt')
    cs = procjob.fit_alternatives_job(p, x, ys, (4.6, 5.4), np.array([0.1, 0.2, 0.3, 0.4]))
    assert p.total == 4 and p.done == 4 and not p.cancelled
    assert all(cs.points[i][k] is not None for i in range(4) for k in FAKE_KINDS)
    back = pickle.loads(pickle.dumps(cs))
    assert back.points[2]['tail'].area == cs.points[2]['tail'].area and back.kinds == FAKE_KINDS


class _CancelAfter(pg.Progress):
    """A Progress whose user presses Cancel once ``after`` points are done."""

    def __init__(self, after):
        super().__init__('alt')
        self.after = after

    def update(self, done=None, total=None, text=None):
        super().update(done=done, total=total, text=text)
        if done is not None and done >= self.after:
            self.cancel()


def test_stopping_after_two_points_keeps_the_two(fake_shapes):
    x, ys = _spectra()
    p = _CancelAfter(2)
    cs = procjob.fit_alternatives_job(p, x, ys, (4.6, 5.4), None)          # no Cancelled raised: the partial result
    assert p.cancelled and p.done == 2
    assert [all(cs.points[i][k] is not None for k in FAKE_KINDS) for i in range(4)] == [True, True, False, False]
    pickle.dumps(cs)
    step = float(np.median(np.diff(x)))
    a = M.build_alternatives(cs, [1, 2, 3, 4], dict(frame=np.arange(1.0, 5.0)), [1.0] * 4, None, 1.0, step,
                             stopped=True)
    assert a.partial is True and a.stopped and a.unfitted == 2
    assert np.isfinite(a.area('gauss')[:2]).all() and np.isnan(a.area('gauss')[2:]).all()


def _hand():
    """Four points, two shapes, point 3 not fitted (stopped), by hand."""
    def g(area, chi2, dof, r1, err, bound, top):
        return FakeShapeFit(model=np.array([0.0, top, 1.0]), chi2=chi2, dof=dof, r1=r1, area=area, area_err=err,
                            at_bound=bound)
    gauss = [g(0.5, 10, 10, 0.1, 0.05, ['fwhm'], 40), g(1.1, 20, 10, -0.2, np.nan, [], 30),
             g(0.5, 30, 20, 0.0, 0.01, [], 20)]
    tail = [FakeShapeFit(model=np.array([50.0, 1.0]), area=1.0, area_err=np.nan, at_bound=[],
                         params=dict(tail_share=0.1, tail_length=0.05)),
            FakeShapeFit(model=np.array([5.0]), area=1.0, area_err=0.1, at_bound=['a'],
                         params=dict(tail_share=0.2, tail_length=0.06)),
            FakeShapeFit(model=np.array([5.0]), area=np.nan, area_err=np.nan, at_bound=['x'],
                         params=dict(tail_share=0.3))]
    points = [dict(gauss=gauss[i], tail=tail[i]) for i in range(3)] + [dict(gauss=None, tail=None)]
    cs = FakeCandidateSeries(kinds=('gauss', 'tail'), names=('Gaussian', 'Gaussian + tail'),
                             sum=dict(gauss=gauss[0], tail=tail[0]), points=points, seconds=1.5)
    x = dict(frame=np.arange(1.0, 5.0), q=np.zeros(4), energy=np.full(4, 10.0))
    return M.build_alternatives(cs, [1, 2, 3, 4], x, [100.0, 200.0, 50.0, 80.0], [0.1, 0.2, 0.3, 0.4],
                                [2.0, 2.0, 1.0, 1.0], 0.01, stopped=True)


def _eq(a, b):
    return np.allclose(np.asarray(a, float), np.asarray(b, float), equal_nan=True, rtol=1e-12, atol=1e-12)


def test_build_alternatives_keeps_the_result():
    a = _hand()
    assert a.kinds == ('gauss', 'tail') and a.names == ('Gaussian', 'Gaussian + tail')
    assert a.P == 4 and a.partial is True and a.seconds == 1.5 and a.key is None and a.step == 0.01
    assert _eq(a.norm, [2, 2, 1, 1]) and _eq(a.rates, [0.1, 0.2, 0.3, 0.4]) and _eq(a.fitlines_I, [100, 200, 50, 80])
    assert a.fit(3, 'gauss') is None and a.fit(0, 'tail').area == 1.0 and set(a.sum) == {'gauss', 'tail'}
    assert _eq(a.x['frame'], [1, 2, 3, 4])
    pickle.loads(pickle.dumps(a))
    short = FakeCandidateSeries(kinds=('gauss',), names=('G',), sum={}, points=[dict(gauss=FakeShapeFit(area=1.0))])
    b = M.build_alternatives(short, [1, 2], {}, [1.0, 1.0], None, None, 0.5, stopped=True)
    assert b.points[1] is None and b.partial and b.rates is None and _eq(b.norm, [1, 1])
    full = M.build_alternatives(short, [1], {}, [1.0], None, None, 0.5, stopped=True)
    assert full.partial is False and full.stopped and full.unfitted == 0   # Stop came as it finished: whole


def test_a_point_with_no_fit_without_a_stop_is_not_partial():
    """Minor 3 of the final review: a shape fitbench could not fit at a point, on a run not stopped, is 'no fit at k
    points', not 'stopped'."""
    from views import mcameta as MV
    short = FakeCandidateSeries(kinds=('gauss', 'tail'), names=('G', 'T'), sum={},
                                points=[dict(gauss=FakeShapeFit(area=1.0), tail=FakeShapeFit(area=1.0)),
                                        dict(gauss=FakeShapeFit(area=1.0), tail=None),
                                        dict(gauss=FakeShapeFit(area=1.0), tail=FakeShapeFit(area=1.0))])
    a = M.build_alternatives(short, [1, 2, 3], {}, [1.0] * 3, None, None, 0.5)
    assert a.partial is False and a.stopped is False and a.unfitted == 1
    assert MV.alt_gaps(a) == 'no fit at 1 of 3 points'
    s = M.build_alternatives(short, [1, 2, 3, 4], {}, [1.0] * 4, None, None, 0.5, stopped=True)
    assert s.partial and s.unfitted == 2 and MV.alt_gaps(s) == 'stopped after 3 of 4 points'
    whole = dataclasses.replace(short, points=short.points[::2])
    assert MV.alt_gaps(M.build_alternatives(whole, [1, 2], {}, [1.0] * 2, None, None, 0.5)) == ''


def test_a_fit_that_did_not_converge_is_kept_and_counted_not_missing():
    """gidder, 2026-12-10: a shape that fails at a point comes back as its best try, ``converged`` False and why in
    ``words[0]``; None means only "not reached". Its values are kept (drawn pale), it is no gap in the points fitted,
    and the title counts it apart."""
    from views import mcameta as MV
    bad = FakeShapeFit(area=2.0, chi2=30.0, dof=10.0, converged=False, words=['no converged fit: test reason'])
    cs = FakeCandidateSeries(kinds=('gauss', 'tail'), names=('G', 'T'), sum={},
                             points=[dict(gauss=FakeShapeFit(area=1.0), tail=FakeShapeFit(area=1.0)),
                                     dict(gauss=FakeShapeFit(area=1.0), tail=bad),
                                     dict(gauss=FakeShapeFit(area=1.0), tail=FakeShapeFit(area=1.0))])
    a = M.build_alternatives(cs, [1, 2, 3], {}, [1.0] * 3, None, None, 0.5)
    assert a.unfitted == 0 and a.unconverged == 1 and not a.partial
    assert a.converged(1, 'tail') is False and a.converged(1, 'gauss') is True and a.converged(9, 'tail') is None
    assert a.why_unconverged(1, 'tail') == 'no converged fit: test reason' and a.why_unconverged(0, 'tail') == ''
    assert list(a.unconverged_mask('tail')) == [False, True, False]
    assert a.area('tail')[1] == 2.0 and _eq(a.chi2_dof('tail'), [np.nan, 3.0, np.nan])      # kept, not NaN'd
    assert MV.alt_gaps(a) == 'no converged fit at 1 of 3 points'
    assert MV.fitted_points(a) == 3 and MV.last_fitted(a) == 2
    s = M.build_alternatives(dataclasses.replace(cs, points=cs.points[:2]), [1, 2, 3], {}, [1.0] * 3, None, None,
                             0.5, stopped=True)
    assert MV.alt_gaps(s) == 'stopped after 2 of 3 points; no converged fit at 1 of 3 points'
    nofield = types.SimpleNamespace(area=1.0)                  # a fit without the field counts as converged
    assert M.build_alternatives(dataclasses.replace(cs, points=[dict(gauss=nofield, tail=nofield)]), [1], {}, [1.0],
                                None, None, 0.5).unconverged == 0


def test_the_series_by_hand():
    a = _hand()
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        assert _eq(a.area_pct('gauss'), [0.0, 10.0, 0.0, np.nan])        # 0.5/0.01*2 = 100 of 100; 1.1/0.01*2 = 220
        assert _eq(a.area_pct('tail'), [100.0, 0.0, np.nan, np.nan])      # 1/0.01*2 = 200 of 100
        assert _eq(a.area_median_pct('gauss'), [0.0, 120.0, 0.0, np.nan])
        assert _eq(a.chi2_dof('gauss'), [1.0, 2.0, 1.5, np.nan])
        assert _eq(a.r1('gauss'), [0.1, -0.2, 0.0, np.nan])
        assert _eq(a.tail_share('tail'), [0.1, 0.2, 0.3, np.nan]) and _eq(a.tail_share('gauss'), [np.nan] * 4)
        assert _eq(a.tail_length_kev('tail'), [0.05, 0.06, np.nan, np.nan])
        assert a.top_counts(0) == 50.0 and a.top_counts(0, 'gauss') == 40.0 and np.isnan(a.top_counts(3))
        assert _eq(a.tops('gauss'), [40, 30, 20, np.nan])
        assert _eq(a.err_pct('gauss'), [10.0, np.nan, 2.0, np.nan])
        assert a.missing_err('gauss') == 1 and a.missing_err('tail') == 1   # tail's point 2 has no area: not counted
        assert a.at_bound_share('gauss') == pytest.approx(1 / 3)
        assert a.at_bound_share('tail') == pytest.approx(1 / 2)           # point 2 (no area) is not counted


def test_a_series_with_no_fits_is_nan():
    cs = FakeCandidateSeries(kinds=('gauss',), names=('G',), sum={}, points=[])
    a = M.build_alternatives(cs, [1, 2, 3], {}, [1.0, 2.0, 3.0], None, None, 0.01)
    for f in (a.area_pct, a.area_median_pct, a.chi2_dof, a.r1, a.err_pct, a.tail_share, a.tail_length_kev):
        assert np.isnan(f('gauss')).all()
    assert a.missing_err('gauss') == 0 and np.isnan(a.at_bound_share('gauss'))
    assert not a.partial and a.unfitted == 3                    # not stopped: no fit at 3 points, not 'stopped'


def test_the_docstrings_say_no_stand_in_numbers_are_made():
    for doc in (M.__doc__, M.AlternativesData.__doc__, M.build_alternatives.__doc__,
                procjob.fit_alternatives_job.__doc__):
        assert 'no stand-in' in ' '.join(doc.lower().split())
    assert '100 * (area / step * norm) / fitlines_I - 100' in M.AlternativesData.area_pct.__doc__
    assert 'counts × keV, as fitbench reports' in ' '.join(M.AlternativesData.area_pct.__doc__.split())


class _Recording(pg.Progress):
    """A Progress that keeps every ``done`` it is set to."""

    def __init__(self):
        super().__init__('alt')
        self.dones = []

    def update(self, done=None, total=None, text=None):
        self.dones.append(done)
        super().update(done=done, total=total, text=text)


def test_the_job_steps_once_per_point_and_not_for_the_sum(fake_shapes):
    x, ys = _spectra()
    p = _Recording()
    procjob.fit_alternatives_job(p, x, ys, (4.6, 5.4), None)
    assert p.dones == [1.0, 2.0, 3.0, 4.0]                  # fitbench's progress(0, n) after the sum: no step


def test_a_thread_task_cancelled_returns_the_partial_result(fake_shapes):
    """The window's path with worker processes off (the suite): procjob.start gives a thread, and Cancel keeps the
    points finished (error None, the progress cancelled). Deterministic: the fake waits after two points until Stop
    was pressed, so no stall of a loaded runner can let it finish them all."""
    gate = dict(reached=threading.Event(), go=threading.Event(), after=2)
    fake_shapes.fit_candidates_series = functools.partial(fake_fit_candidates_series, gate=gate)
    x, ys = _spectra(P=20)
    t = procjob.start(procjob.fit_alternatives_job, (x, ys, (4.6, 5.4), None), label='alt',
                      soft_stop_s=procjob.SOFT_STOP_S)
    assert isinstance(t, pg.BackgroundTask)
    try:
        assert gate['reached'].wait(30)
        t.cancel()
    finally:
        gate['go'].set()                        # never leave the worker waiting
    cs = t.get(30)
    assert t.error is None and t.progress.cancelled
    k = sum(all(p[kk] is not None for kk in FAKE_KINDS) for p in cs.points)
    assert k == 2 and all(all(p[kk] is None for kk in FAKE_KINDS) for p in cs.points[k:])


@pytest.fixture
def no_spare():
    procjob.stop()
    yield
    procjob.stop()


def test_stop_in_a_worker_process_keeps_the_points_finished(no_spare):
    x, ys = _spectra(P=20)
    t = procjob.ProcessTask(_alt_job_with_fake, (0.2, x, ys, (4.6, 5.4), None), label='alt', track=False,
                            soft_stop_s=5)
    for _ in range(600):
        if (t.progress.fraction or 0) >= 0.1 or t.done:
            break
        time.sleep(0.05)
    t.cancel()
    cs = t.get(20)
    assert t.error is None and t.stopped
    filled = [all(p[kk] is not None for kk in FAKE_KINDS) for p in cs.points]
    k = sum(filled)
    assert 1 <= k < 20 and filled == [True] * k + [False] * (20 - k)
    a = M.build_alternatives(cs, np.arange(1.0, 21.0), {}, np.ones(20), None, None, 0.01, stopped=t.stopped)
    assert a.partial is True


def test_more_points_than_frames_or_names_not_one_per_kind_raise():
    long = FakeCandidateSeries(kinds=('gauss',), names=('G',), sum={},
                               points=[dict(gauss=FakeShapeFit(area=1.0))] * 3)
    with pytest.raises(ValueError, match='3 fitted points for 2 frames'):
        M.build_alternatives(long, [1, 2], {}, [1.0, 1.0], None, None, 0.5)
    odd = FakeCandidateSeries(kinds=('gauss', 'tail'), names=('G',), sum={}, points=[])
    with pytest.raises(ValueError, match='1 names for 2 shapes'):
        M.build_alternatives(odd, [1], {}, [1.0], None, None, 0.5)


def test_bad_values_are_nan_not_errors():
    pts = [dict(gauss=FakeShapeFit(area=None, at_bound=np.array(['fwhm']), params=dict(tail_share='n/a'))),
           dict(gauss=FakeShapeFit(area=-2.0, area_err=0.5, at_bound=np.array([]), params=dict(tail_share=0.2))),
           dict(gauss=FakeShapeFit(area=1.0, area_err=0.1, at_bound=np.array(['tail_share']),
                                   params=dict(tail_share=0.4)))]
    cs = FakeCandidateSeries(kinds=('gauss',), names=('G',), sum={}, points=pts)
    a = M.build_alternatives(cs, [1, 2, 3], {}, [1.0, 1.0, 1.0], None, None, 1.0)
    assert np.isnan(a.area('gauss')[0])
    assert a.at_bound_share('gauss') == pytest.approx(1 / 2)      # point 0 (no area) not counted; arrays are fine
    assert _eq(a.tail_share('gauss'), [np.nan, 0.2, 0.4])          # 'n/a' is not a number: NaN
    assert _eq(a.err_pct('gauss'), [np.nan, 25.0, 10.0])           # of |area|: positive for a negative area


def test_param_and_param_at_bound():
    pts = [dict(mix=FakeShapeFit(area=1.0, params=dict(broad_share=0.3, broad_width_ratio=2.5, voigt_gamma=0.01),
                                 at_bound=['broad_width_ratio'])),
           dict(mix=FakeShapeFit(area=1.0, params=dict(broad_share=0.35, broad_width_ratio=2.0), at_bound=[])),
           None]
    cs = FakeCandidateSeries(kinds=('mix',), names=('Mixture',), sum={}, points=pts)
    a = M.build_alternatives(cs, [1, 2, 3], {}, [1.0, 1.0, 1.0], None, None, 1.0)
    assert _eq(a.param('mix', 'broad_share'), [0.3, 0.35, np.nan])
    assert _eq(a.param('mix', 'step_height'), [np.nan] * 3)       # a part the shape does not have: NaN
    assert _eq(a.param('mix', 'voigt_gamma'), [0.01, np.nan, np.nan])
    assert a.param_at_bound('mix', 'broad_width_ratio').tolist() == [True, False, False]
    assert a.param_at_bound('mix', 'broad_share').dtype == bool and not a.param_at_bound('mix', 'broad_share').any()
    assert _eq(a.tail_share('mix'), a.param('mix', 'tail_share'))
    assert M.RATE_PARAMS == ('tail_share', 'tail_length', 'step_over_peak', 'broad_share')
    assert 'voigt_gamma' not in M.RATE_PARAMS


def test_the_rate_curve_is_carried_when_given_and_empty_otherwise():
    """fitbench's CandidateSeries.rate_curve[kind][key] = (rates, values), absent or {} with fewer than 5 points free
    (gidder, 2026-12-10)."""
    pts = [dict(tail=FakeShapeFit(area=1.0))]
    cs = FakeCandidateSeries(kinds=('tail',), names=('Tail',), sum={}, points=pts)
    a = M.build_alternatives(cs, [1], {}, [1.0], None, None, 1.0)          # absent: the fake has no such field
    assert a.rate_curve == {} and a.curve('tail', 'tail_share') is None
    cs.rate_curve = {}
    assert M.build_alternatives(cs, [1], {}, [1.0], None, None, 1.0).rate_curve == {}
    cs.rate_curve = None
    assert M.build_alternatives(cs, [1], {}, [1.0], None, None, 1.0).rate_curve == {}
    cs.rate_curve = dict(tail=dict(tail_share=(np.array([0.3, 0.1, np.nan, 0.2]), np.array([3.0, 1.0, 9.0, 2.0])),
                                   tail_length=([0.1], [0.05]), broad_share=([0.1, 0.2], [1.0])))
    a = M.build_alternatives(cs, [1], {}, [1.0], None, None, 1.0)
    r, v = a.curve('tail', 'tail_share')
    assert _eq(r, [0.1, 0.2, 0.3]) and _eq(v, [1.0, 2.0, 3.0])            # finite pairs, in rate order
    assert a.curve('tail', 'tail_length') is None                          # one pair: no curve
    assert a.curve('tail', 'broad_share') is None                          # lengths differ: none
    assert a.curve('gauss', 'tail_share') is None and a.curve('tail', 'step_over_peak') is None
    pickle.loads(pickle.dumps(a))


def test_a_shapes_module_that_fails_otherwise_is_off_and_says_why(monkeypatch):
    def broken(name, *a, **k):
        if name == M.SHAPES_MODULE:
            raise RuntimeError('a broken sync')
        return real(name, *a, **k)
    real = M.importlib.import_module
    monkeypatch.setattr(M, 'import_error', None)
    monkeypatch.setattr(M.importlib, 'import_module', broken)
    assert M.alternatives_available() is False and 'a broken sync' in M.import_error


def test_import_error_says_what_the_last_attempt_gave(monkeypatch):
    """B3 (#570 review): a broken import, then a plain ImportError (not synced): the old error is not kept."""
    state = {'raise': RuntimeError('a broken sync')}

    def importer(name, *a, **k):
        if name == M.SHAPES_MODULE:
            if state['raise'] is not None:
                raise state['raise']
            return types.SimpleNamespace(fit_candidates_series=lambda *a, **k: None)
        return real(name, *a, **k)
    real = M.importlib.import_module
    monkeypatch.setattr(M, 'import_error', None)
    monkeypatch.setattr(M.importlib, 'import_module', importer)
    assert M.shapes_module() is None and 'a broken sync' in M.import_error
    state['raise'] = ImportError('no module named shapes')
    assert M.shapes_module() is None and M.import_error is None
    state['raise'] = RuntimeError('broken again')
    assert M.shapes_module() is None and 'broken again' in M.import_error
    state['raise'] = None
    assert M.shapes_module() is not None and M.import_error is None


def test_the_store_rejects_an_array_narrower_than_seven_columns(built):
    """T1 (#570 review): a 2-D array of fewer than seven columns is not a 'fluorescence elements' result."""
    _fit, d = built
    arr, _cols = S.long_rows(d)
    with pytest.raises(ValueError, match='7 to 10 columns.*has 6'):
        S.from_long(arr[:, :6], d.method)
    assert S.from_long(arr[:, :7], d.method).elements == d.elements      # seven still read (the old width)


def test_the_series_helpers_are_the_stores_one():
    """T1: mcameta's per-point arrays are made by mcaelements_store._arr, one helper for both."""
    assert M._arr is S._arr
    assert _eq(M._get({'a': [1.0, 2.0]}, 'a', 2), [1.0, 2.0]) and np.isnan(M._get({'a': [1.0]}, 'a', 2)).all()
    assert np.isnan(M._get(None, 'a', 2)).all()
    assert _eq(M._total(types.SimpleNamespace(t=np.array([3.0])), 't', 1), [3.0])
    assert np.isnan(M._total(types.SimpleNamespace(), 't', 3)).all()
