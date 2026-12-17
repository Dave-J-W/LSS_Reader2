"""Before/after of the moves into lss_core of #399 part 3: the main window's GID recipe (gidScript,
gidScriptSettings), its GID cut items and recipes (saveCutsToWorkbook), its burn test recipe (burnScript) and its
Dynamics items (saveDynamicsToWorkbook) are what they were before the move. The goldens under
tests/reference/gid_script_window/ were written once by hand, before the move, with LSS_UPDATE_GID_GOLDEN=1; a test
never writes them otherwise. Synthetic data only: a noiseless pinhole set of two levels of 11 frames
(tests/synthetic/gid_pinhole.py) and the burn sets of tests/synth.py. Numbers are stored at full precision (repr).
Keys, lengths, integers and every word of text are compared exactly; numbers, the numbers inside a recipe's text too,
to a relative tolerance: rel 1e-9 (REL) for those made by arithmetic alone (recipe settings, scan numbers, fit
options), rel 1e-6 (FIT_REL) for those that come out of a fit, since CI's runners differ by about 1e-7 in fitted
values (AGENTS.md: OpenBLAS unpinned, AMD and Intel runners). Which numbers are fitted is said per golden, by the keys
under which they lie (``fitted``)."""
import dataclasses
import json
import os
import re

import numpy as np
import pytest

import gidkeep
import sweep
import synth
from synthetic import gid_pinhole as gp

pytestmark = pytest.mark.gui
HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, 'reference', 'gid_script_window')
UPDATE = os.environ.get('LSS_UPDATE_GID_GOLDEN') == '1'


REL = 1e-9                         # numbers made by arithmetic alone (the ruling of the pre-flight scan)
FIT_REL = 1e-6                     # numbers that come out of a fit (CI's runners differ by about 1e-7 in them)
NUM = re.compile(r'[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?')
# The GID cut golden: the map's sums come out of the patch's fits (the light's response, the calibrated S4-detector
# distance), its peaks out of "Fit peaks"; the cut's range is taken from the map's Q axes, which follow the
# calibrated distance, so the label, the settings' range and the recipe that carry it are compared as fitted too.
CUT_FITTED = ('data', 'fits', 'fit_distance', 'map_xyz', 'label', 'settings', 'recipe')
# The Dynamics golden: each item's columns of areas, heights, centres and FWHMs come out of the per-frame peak fits
# (their column sums share the key 'data' with the times and doses, compared as fitted too).
DYN_FITTED = ('data',)


def _same(got, want, where='$', rel=REL, fitted=()):
    """``got`` is ``want``: dict keys, list lengths, integers, None, booleans and the words of a text exactly;
    floats, and the numbers inside a text, to ``rel`` (abs 1e-12 about zero); under a dict key in ``fitted``, to
    FIT_REL."""
    if isinstance(want, dict):
        assert isinstance(got, dict) and sorted(got) == sorted(want), where
        for k in want:
            _same(got[k], want[k], '%s.%s' % (where, k), FIT_REL if k in fitted else rel, fitted)
    elif isinstance(want, list):
        assert isinstance(got, list) and len(got) == len(want), where
        for k, (g, w) in enumerate(zip(got, want)):
            _same(g, w, '%s[%d]' % (where, k), rel, fitted)
    elif isinstance(want, str):
        assert isinstance(got, str) and NUM.split(got) == NUM.split(want), (where, got, want)
        for g, w in zip(NUM.findall(got), NUM.findall(want)):
            assert g == w or float(g) == pytest.approx(float(w), rel=rel, abs=1e-12), (where, g, w)
    elif want is None or isinstance(want, bool) or (isinstance(want, int) and isinstance(got, int)):
        assert got == want, (where, got, want)
    else:
        assert isinstance(got, (int, float)) and not isinstance(got, bool), (where, got)
        assert float(got) == pytest.approx(float(want), rel=rel, abs=1e-12), (where, got, want)


def _golden(name, got, fitted=()):
    got = json.loads(json.dumps(got, sort_keys=True))     # full precision: json writes a float's repr
    path = os.path.join(REF, name + '.json')
    if UPDATE:
        os.makedirs(REF, exist_ok=True)
        with open(path, 'w') as f:
            json.dump(got, f, indent=1, sort_keys=True)
        return
    with open(path) as f:
        want = json.load(f)
    _same(got, want, fitted=fitted)


def _num(v):
    return None if v is None or not np.isfinite(v) else float(v)


def _fit(g):
    """A fitted group as numbers (its summary text rounds the errors to 2 digits): per peak the centre, FWHM and area
    with their errors, then χ²/dof and the message."""
    return dict(peaks=[[_num(getattr(p, k)) for k in ('centre', 'centre_err', 'fwhm', 'fwhm_err', 'area', 'area_err')]
                       for p in (g.peaks or [])],
                chi2_dof=_num(getattr(g, 'chi2_dof', None)), message=str(getattr(g, 'message', '') or ''))


def _items(items):
    """Workbook items as JSON: arrays by shape and column sums, fits by their summaries."""
    out = []
    for it in items:
        d = {}
        for k, v in sorted(it.items()):
            if k == 'data':
                a = np.asarray(v, float)
                d[k] = dict(shape=list(a.shape), sums=[_num(s) for s in np.nansum(a, axis=0)])
            elif k == 'fits':
                d[k] = [[lab, [_fit(g) for g in groups]] for lab, groups in v]
            elif k == 'fit_distance':
                d[k] = {lab: [None if row is None else [_num(x) for x in row] for row in rows]
                        for lab, rows in v.items()}
            elif k == 'map_xyz':
                d[k] = [_num(np.nansum(np.asarray(a, float))) for a in v]
            elif isinstance(v, (str, int, float, list, dict, type(None))):
                d[k] = v
            else:
                d[k] = repr(v)
        out.append(d)
    return out


def _rows(w, scans):
    """The scan list's rows of ``scans``."""
    lw = w.ui.scanListWidget
    out = []
    for k in range(lw.count()):
        words = lw.item(k).text().replace('#S', ' ').split()
        if words and words[0].isdigit() and int(words[0]) in scans:
            out.append(k)
    return out


@pytest.fixture
def gidset(window, qapp, tmp_path, monkeypatch):
    gidkeep.keep(monkeypatch)
    spec, truth = gp.make_set(str(tmp_path / 'set'), levels=2, points=11)
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, _rows(window, truth.scan_numbers()))
    sweep._select_images(window, qapp)
    return window


def _script_and_settings(w):
    gpar, changed = w.gidScriptSettings()
    return dict(script=w.gidScript('result', 'Q'), angles=w.gidScript('result', 'Angles'), params=repr(gpar),
                changed=list(changed))


def test_the_gid_recipe_is_as_before(gidset, qapp, recorder):
    w = gidset
    got = dict(default=_script_and_settings(w))
    base = w.gidParams
    w.gidParams = dataclasses.replace(base, response='physical', distance='header')
    got['response_distance'] = _script_and_settings(w)
    w.gidParams = dataclasses.replace(base, pinhole=False)
    got['legacy'] = _script_and_settings(w)
    w.gidParams = base
    w.pilGIDRelax = 1
    got['relax'] = _script_and_settings(w)
    w.pilGIDRelax = 0
    w.ui.pilSpecCheckBox.setChecked(False)
    got['db_pos'] = _script_and_settings(w)
    w.ui.pilSpecCheckBox.setChecked(True)
    w.ui.pilBPCiteSpinBox.setValue(2)
    w.ui.pilBPCfacSpinBox.setValue(3)
    got['bad_pixels'] = _script_and_settings(w)
    w.ui.pilBPCiteSpinBox.setValue(0)
    sweep._select_images(w, qapp, list(range(0, w.ui.imageListWidget.count(), 2)))
    got['subset'] = _script_and_settings(w)
    _golden('gid_script', got)
    assert recorder.exceptions == []


def _cut_items(w, qapp, monkeypatch, direction, fit):
    axis = w.pilGIDYAxs_Q[:, 0] if direction == 0 else w.pilGIDXAxs_Q[0, :]
    lo, hi = float(axis[len(axis) // 4]), float(axis[3 * len(axis) // 4])
    w.ui.pilCutDirComboBox.setCurrentIndex(direction)
    w.ui.pilIntRangeLineEdit.setText('%r:%r' % (lo, hi))
    w.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    if fit:
        w.fitCuts()
        qapp.processEvents()
    got = []
    monkeypatch.setattr(w, 'saveToWorkbook', lambda kind, items, auto=False: got.append([kind, _items(items)]))
    w.saveCutsToWorkbook()
    return got


def test_the_gid_cut_items_and_recipes_are_as_before(gidset, qapp, recorder, monkeypatch):
    w = gidset
    w.gidPatchPushButton.click()
    qapp.processEvents()
    got = dict(h_fitted=_cut_items(w, qapp, monkeypatch, 0, True))
    w.cutFitResults = []
    got['v'] = _cut_items(w, qapp, monkeypatch, 1, False)
    assert got['h_fitted'] and got['h_fitted'][0][0] == 'gid cut'
    assert 'fits = gid.fit_cut(' in got['h_fitted'][0][1][0]['recipe']
    _golden('gid_cut_items', got, fitted=CUT_FITTED)
    assert recorder.exceptions == []


def test_the_windows_gid_cut_is_the_cores(gidset, qapp, recorder, monkeypatch):
    """#598: the window's H and V cuts of the Q map are lss_core.gid.cut_map's (GIDResult.cut's arithmetic, one
    copy); test_the_gid_cut_items_and_recipes_are_as_before holds their numbers to the golden written from the
    window's own copy. A band outside the map is said, not an IndexError."""
    import mainwindow
    w = gidset
    w.gidPatchPushButton.click()
    qapp.processEvents()
    calls = []
    real = mainwindow.gidmod.cut_map

    def spy(*a):
        calls.append(a[5:])
        return real(*a)
    monkeypatch.setattr(mainwindow.gidmod, 'cut_map', spy)
    for k, direction in ((0, 'H'), (1, 'V')):
        axis = w.pilGIDYAxs_Q[:, 0] if k == 0 else w.pilGIDXAxs_Q[0, :]
        lo, hi = float(axis[len(axis) // 4]), float(axis[3 * len(axis) // 4])
        w.ui.pilCutDirComboBox.setCurrentIndex(k)
        w.ui.pilIntRangeLineEdit.setText('%r:%r' % (lo, hi))
        w.ui.pilLineAreaPushButton.click()
        qapp.processEvents()
        assert calls[-1] == (direction, (lo, hi))
        want = real(w.pilGIDXAxs_Q, w.pilGIDYAxs_Q, w.pilGIDData_Q, w.pilGIDDataErr_Q,
                    getattr(w, 'pilGIDErrParts_Q', None), direction, (lo, hi))
        assert np.array_equal(w.cutData, want, equal_nan=True)
        assert w.gidCutKind == (('H', lo, hi) if k == 0 else None)
    before = w.cutData
    top = float(np.nanmax(w.pilGIDXAxs_Q)) + 1.0
    w.ui.pilIntRangeLineEdit.setText('%r:%r' % (top, top + 0.1))        # beyond the map's Qxy: no column in the band
    w.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    assert w.cutData is before and any('outside the map' in str(m) for m in recorder.messages)
    assert w.ui.pilIntRangeLineEdit.text() != '%r:%r' % (top, top + 0.1)      # the range box reset, as before
    assert recorder.exceptions == []


def _burn_script(window, qapp, spec, tmp_path):
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [0])
    sweep._select_images(window, qapp)
    window.ui.pilBurnPushButton.click()
    qapp.processEvents()
    return window.burnScript


def test_the_burn_recipe_is_as_before(window, qapp, recorder, tmp_path):
    got = dict(reflectivity=_burn_script(window, qapp, synth.make_burn_dataset(tmp_path / 'ref'), tmp_path),
               gid=_burn_script(window, qapp, synth.make_gid_burn_dataset(tmp_path / 'gid'), tmp_path))
    assert all(s.startswith(('burn = exp.burn(1', 'from lss_core')) for s in got.values())
    _golden('burn_script', got)
    assert recorder.exceptions == []


def test_the_dynamics_items_are_as_before(window, qapp, recorder, tmp_path, monkeypatch):
    import warnings
    spec = synth.make_gid_burn_dataset(tmp_path / 'gid')
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [0])
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        window.dynamicsTab.usePushButton.click()
    qapp.processEvents()
    assert window.dynamicsResult is not None
    got = []
    monkeypatch.setattr(window, 'saveToWorkbook', lambda kind, items, auto=False: got.append([kind, _items(items)]))
    window.saveDynamicsToWorkbook()
    assert got and got[0][0] == 'other'
    _golden('dynamics_items', got, fitted=DYN_FITTED)
    assert recorder.exceptions == []


def test_a_window_save_of_dynamics_has_a_recipe_that_remakes_it(window, qapp, recorder, tmp_path, monkeypatch):
    """#600: the window's Dynamics save carries the run's recipe with the error model it ran with (as the Experiment
    layout's Dynamics page does), and live.remake gives the same items from it."""
    import warnings
    from lss_core import dynamics, live
    from lss_core.experiment import Experiment
    spec = synth.make_gid_burn_dataset(tmp_path / 'gid')
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [0])
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        window.dynamicsTab.usePushButton.click()
    qapp.processEvents()
    got = []
    monkeypatch.setattr(window, 'saveToWorkbook', lambda kind, items, auto=False: got.append(items))
    window.saveDynamicsToWorkbook()
    items = got[0]
    assert items and all('errors=' in it['recipe'] for it in items)
    assert len({it['recipe'] for it in items}) == 1
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        call, res, used, _pts = live.remake(items[0]['recipe'], items[0]['scans'], Experiment(spec))
    _kind, again = live.item_for(call, res, used)
    assert len(again) == len(items)
    for a, b in zip(again, items):
        assert a['columns'] == b['columns'] and a['label'] == b['label']
        assert np.allclose(np.asarray(a['data'], float), np.asarray(b['data'], float), equal_nan=True)
    assert recorder.exceptions == []


# ---------------------------------------------------------------- the final fix round of #399 part 3
def test_the_window_takes_the_pinhole_distance_by_the_cores_rule(window, qapp, recorder, tmp_path, monkeypatch):
    """One distance rule: the window's frame list takes each frame's S4 (pinhole) distance from
    lss_core.experiment.pinhole_distance, the core's rule, not from a copy of it."""
    import mainwindow
    from lss_core import experiment
    gidkeep.keep(monkeypatch)
    calls = []

    def spy(params):
        calls.append(params)
        return experiment.pinhole_distance(params)
    monkeypatch.setattr(mainwindow, 'pinhole_distance', spy)
    spec, truth = gp.make_set(str(tmp_path / 'set'), levels=2, points=11)
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, _rows(window, truth.scan_numbers()))
    job = getattr(window, 'gidJob', None)
    if job is not None:
        job.wait(120)
    qapp.processEvents()
    assert window.pil_PDist and len(calls) >= len(window.pil_PDist)
    assert recorder.exceptions == []


def test_the_windows_line_cut_items_are_cut_items(loaded, qapp, dataset, recorder, monkeypatch, tmp_path):
    """saveCutsToWorkbook's line cuts go through lss_core.gid.cut_item as its GID cut does, and their items are what
    the window wrote before: label '<label>, <direction> <range>', columns, settings, fits, no fit_distance."""
    import mainwindow
    w = loaded
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    sweep.state_pilatus_one_frame(w, qapp, dataset)
    w.ui.pilCutDirComboBox.setCurrentIndex(2)
    w.ui.pilIntRangeLineEdit.setText('90:110')
    w.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    w.cutFitPushButton.click()
    labels = []
    real = mainwindow.gidmod.cut_item

    def spy(*a, **k):
        labels.append(k.get('label'))
        return real(*a, **k)
    monkeypatch.setattr(mainwindow.gidmod, 'cut_item', spy)
    got = []
    monkeypatch.setattr(w, 'saveToWorkbook', lambda kind, items, auto=False: got.append((kind, items)))
    w.saveCutsToWorkbook()
    (kind, items), = got
    curves = w.cutCurves()
    assert kind == 'line cut' and curves and labels == [c[0] for c in curves]
    direction, rng = str(w.ui.pilCutDirComboBox.currentText()), str(w.ui.pilIntRangeLineEdit.text())
    fits = dict(w.cutFitResults)
    assert fits
    for it, (label, x, y, sg, _scale) in zip(items, curves):
        assert it['label'] == '%s, %s %s' % (label, direction, rng)
        assert it['columns'] == [direction.split()[0] + ' x', 'I', 'dI'] and it['scans'] == [1]
        assert it['settings'] == dict(direction=direction, range=rng, axes=str(w.ui.pilAxesComboBox.currentText()))
        assert it['fits'] == ([(label, fits[label])] if label in fits else [])
        assert np.array_equal(it['data'], np.column_stack([x, y, sg]), equal_nan=True)
        assert 'fit_distance' not in it and 'recipe' in it
    assert recorder.exceptions == []
