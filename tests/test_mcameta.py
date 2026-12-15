"""#570, the MCA meta tabs, task 1: the per-element result keeps each element's (and the sum's free fit's) fitted
centre, FWHM and reduced chi2 (lss_core.mcaelements_store), in the workbook's long form as three more columns (an old
seven-column result reads with them NaN), and lss_core.mcameta.element_checks makes the series the "Element checks"
pages draw. Seven-element data is synthetic (tests/synthetic/mca_elements.py), written under tmp_path.

The Alternative fits' tests were replaced by tests/test_mcacompare.py and tests/test_gui_mca_compare.py (#636 §4)."""
import types
import warnings

import numpy as np
import pytest

from synthetic import mca_elements as me
from lss_core import mcaelements as E
from lss_core import mcaelements_fit as F
from lss_core import mcaelements_store as S
from lss_core import mcameta as M
from lss_core import workbook as workbookmod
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


def test_the_store_rejects_an_array_narrower_than_seven_columns(built):
    """T1 (#570 review): a 2-D array of fewer than seven columns is not a 'fluorescence elements' result."""
    _fit, d = built
    arr, _cols = S.long_rows(d)
    with pytest.raises(ValueError, match='7 to 10 columns.*has 6'):
        S.from_long(arr[:, :6], d.method)
    assert S.from_long(arr[:, :7], d.method).elements == d.elements      # seven still read (the old width)


def _eq(a, b):
    return np.allclose(np.asarray(a, float), np.asarray(b, float), equal_nan=True, rtol=1e-12, atol=1e-12)


def test_the_series_helpers_are_the_stores_one():
    """T1: mcameta's per-point arrays are made by mcaelements_store._arr, one helper for both."""
    assert M._arr is S._arr
    assert _eq(M._get({'a': [1.0, 2.0]}, 'a', 2), [1.0, 2.0]) and np.isnan(M._get({'a': [1.0]}, 'a', 2)).all()
    assert np.isnan(M._get(None, 'a', 2)).all()
    assert _eq(M._total(types.SimpleNamespace(t=np.array([3.0])), 't', 1), [3.0])
    assert np.isnan(M._total(types.SimpleNamespace(), 't', 3)).all()
