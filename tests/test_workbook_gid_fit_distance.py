"""#503: a peak fitted on a GID H cut of a pinhole map made at a calibrated S4-detector distance keeps, on the
workbook's Fits sheet, the σ its centre takes from the distance's error and the two σ in quadrature
(``centre_err_distance``, ``centre_err_total``, the columns the window's Save fits writes since #498), and a
remake from the saved recipe writes the same. Before, the sheet kept the fit's ``centre_err`` alone, and a fitted
GID cut's recipe (``fits = cut.fit(...)``) could not be parsed, so its remake failed. The columns are empty for
other curves, V cuts and a distance whose error is not known; a workbook from before gains them and still reads."""
import numpy as np
import pytest

from lss_core import live, workbook
from lss_core.fitcore import peaks

QZ = (0.0, 0.3)


def _two_peaks():
    x = np.linspace(-1.0, 1.0, 201)
    y = 1e4 * (np.exp(-0.5 * ((x + 0.4) / 0.05) ** 2) + 0.6 * np.exp(-0.5 * ((x - 0.3) / 0.06) ** 2)) + 50.0
    groups = peaks.fit_all(x, y, np.sqrt(y), peaks.FitOptions(n_peaks=2))
    assert sum(len(g.peaks) for g in groups) == 2
    return groups


def test_the_fits_sheet_keeps_the_distance_term_and_the_total(tmp_path):
    groups = _two_peaks()
    dist = [[0.002 if k == 0 else None for k, _ in enumerate(g.peaks)] for g in groups]
    wb = workbook.Workbook(str(tmp_path / 'w.xlsx'))
    assert workbook.HEADERS['Fits'][-2:] == ['centre_err_distance', 'centre_err_total']    # at the end
    rid = wb.add_result('gid cut', [1, 2], fits=[('GID cut', groups)], fit_distance={'GID cut': dist})
    other = wb.add_result('line cut', [3], fits=[('S# 3 F# 0', groups)])
    wb.save()
    wb = workbook.Workbook(str(tmp_path / 'w.xlsx'))
    rows = wb.fits(rid=rid)
    want = [(p, d) for g, row in zip(groups, dist) for p, d in zip(g.peaks, row)]
    assert len(rows) == len(want) == 2
    for r, (p, d) in zip(rows, want):
        assert r['centre_err'] == pytest.approx(p.centre_err, rel=1e-12)                 # the fit's, as before
        if d is None:
            assert r['centre_err_distance'] is None and r['centre_err_total'] is None
        else:
            assert r['centre_err_distance'] == pytest.approx(d, rel=1e-12)
            assert r['centre_err_total'] == pytest.approx(np.hypot(p.centre_err, d), rel=1e-12)
    assert all(r['centre_err_distance'] is None and r['centre_err_total'] is None for r in wb.fits(rid=other))
    # a result without distance σ keeps the digest it had; with them it differs
    base = workbook.content_key('gid cut', [1, 2], fits=[('GID cut', groups)])
    assert workbook.content_key('gid cut', [1, 2], fits=[('GID cut', groups)], fit_distance=None) == base
    assert workbook.content_key('gid cut', [1, 2], fits=[('GID cut', groups)],
                                fit_distance={'GID cut': [[None] * len(g.peaks) for g in groups]}) == base
    assert workbook.content_key('gid cut', [1, 2], fits=[('GID cut', groups)],
                                fit_distance={'GID cut': dist}) != base


def test_a_workbook_from_before_gains_the_columns_and_still_reads(tmp_path):
    import openpyxl
    path = str(tmp_path / 'old.xlsx')
    old = openpyxl.Workbook()
    old.remove(old.active)
    for name in workbook.SHEETS:
        ws = old.create_sheet(name)
        ws.append(workbook.HEADERS[name][:-2] if name == 'Fits' else workbook.HEADERS[name])
    old['Saved'].append(['R0001', None, 'gid cut', 1, '1', 'GID cut, Q H 0:0.3', 1])
    old['Fits'].append(['R0001', 'gid cut', 1, '1', 'GID cut, Q H 0:0.3', 1, 'GID cut', 1, 0.25, 0.001] + [None] * 11)
    old.save(path)
    wb = workbook.Workbook(path)
    (r,) = wb.fits()
    assert r['centre'] == 0.25 and r['centre_err'] == 0.001
    assert r['centre_err_distance'] is None and r['centre_err_total'] is None
    groups = _two_peaks()
    dist = [[0.003 + 0.001 * k for k, _ in enumerate(g.peaks)] for g in groups]
    rid = wb.add_result('gid cut', [1], fits=[('GID cut', groups)], fit_distance={'GID cut': dist})
    assert rid != 'R0001'
    wb.save()
    rows = workbook.Workbook(path).fits(rid=rid)
    assert [r['centre_err_distance'] for r in rows] == pytest.approx([d for row in dist for d in row], rel=1e-12)


def test_a_fitted_gid_cuts_recipe_is_parsed():
    head = "from lss_core.fitcore import peaks\ngid = exp.gid([1, 2], axes='Q')\ncut = gid.cut('Q H', (0.0, 0.3))\n"
    call = live.parse(head + "fits = gid.fit_cut('Q H', (0.0, 0.3), peaks.FitOptions(n_peaks=2))")
    assert call.gid_cut == (['Q H', (0.0, 0.3)], {}) and call.fitted and call.fit == peaks.FitOptions(n_peaks=2)
    legacy = live.parse(head + "fits = cut.fit(peaks.FitOptions(n_peaks=2))")      # as the window wrote it before
    assert legacy.fitted and legacy.fit == peaks.FitOptions(n_peaks=2)
    assert not live.parse(head.rstrip()).fitted
    with pytest.raises(live.RecipeError, match='another cut'):
        live.parse(head + "fits = gid.fit_cut('Q H', (0.0, 0.2), peaks.FitOptions())")
    with pytest.raises(live.RecipeError):                                           # a fit needs its cut first
        live.parse("gid = exp.gid([1], axes='Q')\nfits = gid.fit_cut('Q H', (0.0, 0.3), peaks.FitOptions())")


@pytest.mark.gui
@pytest.mark.slow
def test_the_windows_fitted_gid_cut_and_its_remake_carry_the_distance(window, qapp, recorder, tmp_path):
    """The window patches the #483 generator's two levels (the header 5 mm short: the distance is calibrated),
    cuts the map along Qxy, fits it and saves the cut: its Fits rows carry the distance's σ the fit shows, and the
    remake from the recipe the window saved writes the same rows. A V cut's fit carries none. Slow (42 s here:
    the map is made twice, by the window and by the remake); the quick check of the same on a map made once is
    tests/test_gui_gid_cut_distance.py."""
    import sweep
    from lss_core.experiment import Experiment
    from synthetic import gid_pinhole as gp
    spec, truth = gp.make_set(str(tmp_path / 'set'), levels=2, points=41, seed=3, level_scales=[1.0, 0.8],
                              header_dp=266.0, beam=gp.NX_BEAM)
    w = window
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    qapp.processEvents()
    sweep._select_scans(w, qapp, [w.scanRow(n) for n in truth.scan_numbers()])
    sweep._select_images(w, qapp)
    w.gidPatchPushButton.click()
    qapp.processEvents()
    assert w.gidJoinInfo['distance']['source'] == 'calibrated'
    w.ui.pilCutDirComboBox.setCurrentIndex(0)
    w.ui.pilIntRangeLineEdit.setText('%r:%r' % QZ)
    w.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    w.fitCuts()
    (label, groups), = w.cutFitResults
    shown = [d for row in w.cutFitDistances()[0] for d in row]
    assert label == 'GID cut' and shown and all(d is not None and d > 0 for d in shown)
    w.saveButtons['cut'].click()
    qapp.processEvents()
    wb = workbook.Workbook(w.workbookPath())
    row = wb.results(kind='gid cut')[-1]
    saved = wb.fits(rid=row['id'])
    assert [r['centre_err_distance'] for r in saved] == pytest.approx(shown, rel=1e-12)
    for r, p in zip(saved, [p for g in groups for p in g.peaks]):
        assert r['centre_err_total'] == pytest.approx(np.hypot(p.centre_err, r['centre_err_distance']), rel=1e-12)
    assert 'fits = gid.fit_cut(' in row['recipe']
    call, res, used, pts = live.remake(row['recipe'], truth.scan_numbers(), Experiment(spec))
    kind, items = live.item_for(call, res, used)
    assert kind == 'gid cut' and items[0]['fits'] and 'fit_distance' in items[0]
    nid = wb.add_result(kind, **dict(items[0], label=row['label']))
    remade = wb.fits(rid=nid)
    assert len(remade) == len(saved)
    for a, b in zip(remade, saved):
        for k in ('centre', 'centre_err', 'centre_err_distance', 'centre_err_total'):
            assert a[k] == pytest.approx(b[k], rel=1e-9), k
    w.ui.pilCutDirComboBox.setCurrentIndex(1)                     # along Qz: no distance term
    w.ui.pilIntRangeLineEdit.setText('%r:%r' % (float(w.pilGIDXAxs_Q[0, 40]), float(w.pilGIDXAxs_Q[0, 80])))
    w.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    w.fitCuts()
    w.saveButtons['cut'].click()
    qapp.processEvents()
    wb = workbook.Workbook(w.workbookPath())
    vrow = wb.results(kind='gid cut')[-1]
    assert vrow['id'] != row['id']
    assert all(r['centre_err_distance'] is None and r['centre_err_total'] is None for r in wb.fits(rid=vrow['id']))
    assert recorder.exceptions == []
