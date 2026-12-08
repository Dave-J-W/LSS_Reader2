"""#498: "Fit peaks" on a GID cut along Qxy of a pinhole map made at a calibrated S4-detector distance adds the
distance's error to each fitted centre's σ, in quadrature, and says so; the export gives both parts. A typed or the
header's distance has no known error: nothing is added.

#503: the workbook's Fits sheet keeps both parts too (``centre_err_distance``, ``centre_err_total``), as the window
saves a fitted GID cut and as its remake from the recipe writes it (the whole chain on a patch the window makes:
tests/test_workbook_gid_fit_distance.py, slow)."""
import dataclasses

import numpy as np
import pytest

import gidkeep
from lss_core import gid as gm
from lss_core.experiment import Experiment
from synthetic import gid_pinhole as gp

pytestmark = pytest.mark.gui

QZ = (0.0, 0.3)


@pytest.fixture(scope='module', params=[pytest.param(15, id='15pts'),
                                        pytest.param(41, id='41pts', marks=pytest.mark.slow)])
def calibrated_set(tmp_path_factory, request):
    """The #483 generator's two levels under NX's beam, the header 5 mm short: the distance is calibrated.
    (SPEC path, scans, the map). #439: in quick 15 frames a level (calibrated reliably, 270.9 ± 0.5 mm for the
    true 271), so that the calibration takes 5 s here, not the 15 s (and 32 s on CI) of NX's 41 frames a level;
    nightly (slow) the 41."""
    root = str(tmp_path_factory.mktemp('gid498'))
    spec, truth = gp.make_set(root, levels=2, points=request.param, seed=3, level_scales=[1.0, 0.8],
                              header_dp=266.0, beam=gp.NX_BEAM)
    scans = truth.scan_numbers()
    return spec, scans, Experiment(spec).gid(scans, params=gm.GIDParams.for_detector((487, 195)))


@pytest.fixture(scope='module')
def calibrated(calibrated_set):
    return calibrated_set[2]


@pytest.fixture(autouse=True)
def _kept_regridding(monkeypatch):
    """#439: the map's regridding to Q (lss_core.gid.products, 2.5 s a call) made once in the process
    (tests/gidkeep.py), not again for each cut taken here and in the remakes."""
    gidkeep.keep(monkeypatch, patch=False)


def _fit(window, r, join):
    window.cutData = r.cut('Q H', QZ)
    window.gidCutKind = ('H',) + QZ                      # as updatePilGIDCutData sets it for an H cut
    window.gidPinholeMap = True
    window.gidJoinInfo = join
    window.wavelength, window.truealpha = [r.wavelength], [r.alpha]
    window.fitCuts()
    (label, groups), = window.cutFitResults
    assert label == 'GID cut'
    return [(p, d) for g, row in zip(groups, window.cutFitDistances()[0]) for p, d in zip(g.peaks, row)]


def _export(window, recorder, tmp_path):
    recorder.save_name = str(tmp_path / 'fits.txt')
    window.saveCutFits()
    rows = [line.split('\t') for line in open(tmp_path / 'fits.txt').read().splitlines()]
    assert rows[0][-2:] == ['centre_err_distance', 'centre_err_total']
    return rows[1:]


def test_a_gid_cuts_centres_carry_the_distances_error(window, qapp, recorder, calibrated, tmp_path):
    r = calibrated
    assert r.info['join']['distance']['source'] == 'calibrated'
    got = _fit(window, r, r.info['join'])
    assert recorder.exceptions == []
    assert len(got) >= 2 and all(d is not None and d > 0 for _, d in got)
    for p, d in got:
        assert d == pytest.approx(r.distance_error(p.centre, QZ), rel=1e-12)
    text = window.cutFitSummary()
    assert text.count('S4 distance') == len(got)
    assert any("S4-detector distance's error" in m for m in recorder.messages)
    rows = _export(window, recorder, tmp_path)
    assert len(rows) == len(got)
    for row, (p, d) in zip(rows, got):
        assert float(row[3]) == pytest.approx(p.centre_err, rel=1e-6)          # centre_err: the fit's, as before
        assert float(row[-2]) == pytest.approx(d, rel=1e-6)
        assert float(row[-1]) == pytest.approx(np.hypot(p.centre_err, d), rel=1e-6)


def test_without_a_calibrated_distance_nothing_is_added(window, qapp, recorder, calibrated, tmp_path):
    r = calibrated
    header = dict(r.info['join'], distance=dict(source='header', header_mm=266.0, distance_mm=266.0, tried=[]))
    got = _fit(window, r, header)
    assert recorder.exceptions == []
    assert got and all(d is None for _, d in got)
    assert 'S4 distance' not in window.cutFitSummary()
    for row, (p, d) in zip(_export(window, recorder, tmp_path), got):
        assert row[-2] == '' and float(row[-1]) == pytest.approx(p.centre_err, rel=1e-6)
    window.gidCutKind = ('V',) + QZ                       # nor along Qz
    assert window.gidCutDistanceErrors(window.cutFitResults[0][1]) is None


def test_the_windows_gid_patch_calibrates_the_distance_as_it_ships(window, qapp, recorder, calibrated_set, tmp_path):
    """#439 review: the quick suite's GID Patch in the window with the distance as it ships ('calibrate'), on the
    module's set (calibrated already in this process: lss_core.gid's distance cache), to the same distance."""
    import sweep
    spec, scans, r = calibrated_set
    w = window
    w.prefs['auto_save'] = False
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    assert w.gidParams.distance == gm.GIDParams().distance == 'calibrate'
    qapp.processEvents()
    sweep._select_scans(w, qapp, [w.scanRow(s) for s in scans])
    w.flushPendingSelection()
    qapp.processEvents()
    assert w.gidJob is not None and w.gidJob.wait(120) and w.gidJob.error is None
    w.gidPatchPushButton.click()
    for _ in range(4):
        qapp.processEvents()
    assert w.gidPinholeMap
    got, want = w.gidJoinInfo['distance'], r.info['join']['distance']
    assert got['source'] == 'calibrated'
    assert got['distance_mm'] == pytest.approx(want['distance_mm'], rel=1e-9)
    assert recorder.exceptions == []


class _Made:
    """An Experiment whose gid() gives the module's map (a copy), so that a remake runs without patching again."""

    def __init__(self, r):
        self.r = r

    def gid(self, scans, *args, **kwargs):
        return dataclasses.replace(self.r)


def test_the_workbook_keeps_the_distance_term_and_a_remake_writes_the_same(window, qapp, recorder,
                                                                           calibrated_set, tmp_path):
    """#503: Save on the fitted GID cut writes each peak's distance σ and the total on the Fits sheet, as the fit
    shows them; the recipe's ``fits = gid.fit_cut(...)`` remakes the same rows."""
    from lss_core import live, workbook
    spec, scans, r = calibrated_set
    w = window
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    w.ui.pilCutDirComboBox.setCurrentIndex(0)
    w.ui.pilIntRangeLineEdit.setText('%r:%r' % QZ)
    got = _fit(w, r, r.info['join'])
    w.saveCutsToWorkbook()
    assert recorder.exceptions == []
    wb = workbook.Workbook(w.workbookPath())
    row = wb.results(kind='gid cut')[-1]
    saved = wb.fits(rid=row['id'])
    assert len(saved) == len(got)
    for f, (p, d) in zip(saved, got):
        assert f['centre_err'] == pytest.approx(p.centre_err, rel=1e-12)
        assert f['centre_err_distance'] == pytest.approx(d, rel=1e-12)
        assert f['centre_err_total'] == pytest.approx(np.hypot(p.centre_err, d), rel=1e-12)
    recipe = ("from lss_core.fitcore import peaks\ngid = exp.gid(%r, axes='Q')\ncut = gid.cut('Q H', %r)\n"
              "fits = gid.fit_cut('Q H', %r, peaks.%r)" % (scans, QZ, QZ, w.cutFitOptionsUsed))
    call, res, used, pts = live.remake(recipe, scans, _Made(r))
    kind, items = live.item_for(call, res, used)
    assert kind == 'gid cut' and items[0]['label'] == 'GID cut'
    nid = wb.add_result(kind, **dict(items[0], label=row['label']))
    remade = wb.fits(rid=nid)
    assert len(remade) == len(saved)
    for a, b in zip(remade, saved):
        for k in ('centre', 'centre_err', 'centre_err_distance', 'centre_err_total'):
            assert a[k] == pytest.approx(b[k], rel=1e-9), k
    legacy = live.remake(recipe.replace("gid.fit_cut('Q H', %r, " % (QZ,), 'cut.fit('), scans, _Made(r))[1]
    assert [[p.centre for p in g.peaks] for g in legacy.cut_fits] == [[p.centre for p in g.peaks] for g in res.cut_fits]
    xs = np.asarray(r.products('Q')['x'], float)[0]
    vr = (float(xs[len(xs) // 3]), float(xs[2 * len(xs) // 3]))
    vertical = live.remake(recipe.replace("'Q H', %r" % (QZ,), "'Q V', %r" % (vr,)), scans, _Made(r))[1]
    assert vertical.cut_fits is not None and vertical.cut_fit_distance is None     # along Qz: no distance term
