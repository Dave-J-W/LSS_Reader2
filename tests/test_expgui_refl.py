"""The experiment layout's Reflectivity experiment, functional (#399; owner, 2026-12-02: "turn the new experiment
layout into something functional that I can do immersive testing on", "one experiment, polished"). Its four pages
(expgui/refl.py) share one model that reduces a real SPEC file with ``lss_core.Experiment``: what it shows must be
what a script gets, saved into the workbook in the output folder (never beside the data), exported with its
covariance sidecars, and compared from the workbook."""
import os
import time

import numpy as np
import pytest

from expgui import refl as R


@pytest.fixture(autouse=True)
def light_edge(monkeypatch):
    """The pages' wiring is checked here, the atlas's edge numbers in test_atlas.py (#439 point 3): 5 bootstrap
    replicates for its edge fits instead of 50 (the window's test took 11 s on CI)."""
    from lss_core import atlas
    monkeypatch.setattr(atlas, 'EDGE_BOOTSTRAP', 5)


def _settle(qapp, model, t=60):
    """Run the event loop until no reduction is in flight (the workers report through queued signals)."""
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        R.wait_workers(200)
        qapp.processEvents()
        if not model.running and not R._LIVE:
            break
    qapp.processEvents()


def _window(qapp, spec, out_dir, hierarchy='experiment'):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, spec, hierarchy, out_dir)
    w.timer.stop()
    w.show()
    _settle(qapp, w.refl)
    return w


def test_the_model_reduces_as_a_script_does_saves_and_exports(qapp, recorder, dataset, tmp_path):
    from lss_core import workbook
    from lss_core.experiment import Experiment
    out = str(tmp_path / 'out')
    m = R.ReflModel()
    m.open(dataset, out, [('S# 1–2', [1, 2], 'reflectivity'), ('S# 3', [3], 'gid')])
    assert [s['scans'] for s in m.series] == [[1, 2]]                    # only Reflectivity's series are kept
    assert m.reduce_series([2, 1])                                       # the reduce-on-arrival hook
    _settle(qapp, m)
    assert m.error is None and m.current()
    want = Experiment(dataset).reflectivity([1, 2], **R.reflectivity_kwargs(R.DEFAULTS))
    assert np.allclose(np.asarray(m.result.ref, float), np.asarray(want.ref, float), equal_nan=True)
    # saved by itself, in the output folder and not beside the data (rule 7), with its recipe; never twice
    path = m.workbook_path()
    assert os.path.dirname(path) == out and os.path.exists(path)
    assert not any(n.endswith('.xlsx') for n in os.listdir(os.path.dirname(dataset)))
    rid = m.last_saved
    assert rid and m.save(auto=True) == rid
    rows = workbook.Workbook(path).results(kind='reflectivity')
    assert {r['label'] for r in rows} >= {'R'} and all(r.get('recipe') for r in rows if 'recipe' in r)
    os.makedirs(str(tmp_path / 'exp'))
    paths = m.export(str(tmp_path / 'exp' / 'run'))
    names = sorted(os.path.basename(p) for p in paths)
    assert 'run_ref.txt' in names and any(n.endswith('.cov.json') for n in names)
    # a setting changed: reduced again, and saved as a new version
    m.settings['bg_offset'] = 0.3
    assert not m.current()
    m.reduce()
    _settle(qapp, m)
    assert m.current() and m.last_saved != rid
    # a setting that can't be read is said, not raised
    m.settings['slit'] = 'wide'
    assert not m.reduce() and m.error is not None
    assert recorder.exceptions == []


NX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sample_data', 'NX_school', '2026sep',
                  '20260923')


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_the_burn_test_takes_the_pages_error_model(qapp, recorder, tmp_path):
    """#961 batch B: Reflectivity's burn test takes the page's error model (the Errors pane), as its reduction does;
    until then it took the default whatever the pane said (NX scan 7 with a 1 % monitor model: its 5 % change time
    2.40 s, not the default's 1.95 s)."""
    from expgui import divide as D
    from expgui.errors import model_of
    from lss_core.experiment import Experiment
    m = R.ReflModel()
    m.open(NX, str(tmp_path / 'out'), [])
    m.settings['monitor_model'] = {'kind': 'gaussian', 'sigma': 0.01}
    assert m.run_burn(7)
    _settle(qapp, m)
    assert m.burn_error is None and m.burn is not None
    st = m.settings
    kw = dict(slit=R.parse_slit(st['slit']), bg_offset=float(st['bg_offset']), direction=st['direction'],
              monitor_doubt=st.get('monitor_doubt'), **D.pre(st.get('divide')).call_kw('burn'))
    exp = Experiment(NX)
    want, default = exp.burn(7, errors=model_of(st), **kw), exp.burn(7, **kw)
    for k in (0, 1):
        assert np.array_equal(m.burn.values['intensity'][k], want.values['intensity'][k], equal_nan=True)
    assert m.burn.safe_time() == want.safe_time() != default.safe_time()
    assert np.array_equal(m.burn.values['intensity'][0], default.values['intensity'][0])       # the values: the same
    assert not np.array_equal(m.burn.values['intensity'][1], default.values['intensity'][1])   # their errors: not
    assert recorder.exceptions == []


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_the_burn_test_on_show_is_exported_with_its_provenance(qapp, recorder, tmp_path):
    """#961 row 8: Dynamics & burn writes the burn test on show as the old GUI's burn test Export wrote it
    (_burn.txt, the intensity against time with its errors; _burn_trends.txt, the trend models), and its provenance,
    the frames' (Experiment.burn kept it in memory before, unwritten), is what File › Export… writes beside it."""
    m = R.ReflModel()
    m.open(NX, str(tmp_path / 'out'), [])
    page = R.DynamicsPage(m)
    assert not page.has_export()
    assert m.run_burn(7)
    _settle(qapp, m)
    b = m.burn
    assert page.has_export() and page.export_series() == 'S# 7' and page.export_state() == ''
    prov = page.export_provenance()
    assert prov is b.provenance and prov.reduction == 'Experiment.burn' and prov.scans() == [7] and prov.rows
    paths = page.export_to(str(tmp_path / 'exported' / 'b'))
    assert [os.path.basename(p) for p in paths] == ['b_burn.txt', 'b_burn_trends.txt']
    np.testing.assert_allclose(np.loadtxt(paths[0]), b.data()[1], rtol=1e-5)
    assert page.status.text().startswith('Exported 2 files')
    page.close()
    assert recorder.exceptions == []


def test_the_window_opens_a_file_and_every_page_works(qapp, recorder, dataset, tmp_path):
    out = str(tmp_path / 'out')
    w = _window(qapp, dataset, out)
    try:
        m = w.refl
        assert w.real and m.scans == [1, 2] and m.result is not None and m.last_saved   # reduced on open
        assert w.cell_shown() == ('reflectivity', 'reduce')
        assert not w.simulateButton.isEnabled()                          # nothing simulated with a real file
        mock = [s for s in w.session if s['exp'] != 'reflectivity']
        assert all(s['status'] == 'mock' for s in mock)
        red = w.pages[('reflectivity', 'reduce')]
        assert red.figR.axes and red.saveButton.isEnabled() and red.has_export()       # File › Export… lists it
        assert 'S# 1' in red.provenanceLabel.text()
        # a control changed: re-reduced after the debounce, the provenance says so meanwhile
        first = m.last_saved
        red.bgSpin.setValue(red.bgSpin.value() + 0.2)
        assert 'settings changed since' in red.provenanceLabel.text()
        red.timer.timeout.emit()                                          # the debounce, without waiting for it
        _settle(qapp, m)
        assert m.current() and m.last_saved != first
        # Raw: a frame with its ROI boxes and the counts against Qz
        w.goto('reflectivity', 'raw')
        qapp.processEvents()
        raw = w.pages[('reflectivity', 'raw')]
        assert raw.slider.maximum() == len(m.frames()) - 1 > 0
        raw.slider.setValue(1)
        qapp.processEvents()
        st = raw.panel.state()['frames'][0]
        assert st['data'] is not None and st['boxes']                    # the image, its boxes
        assert [b['role'] for b in st['boxes']] == ['signal'] + ['bg'] * (len(st['boxes']) - 1)
        # Compare: both saved versions, from the workbook
        w.goto('reflectivity', 'compare')
        cmp_ = w.pages[('reflectivity', 'compare')]
        cmp_.refresh()
        assert len(cmp_.tab.entries) >= 2
        w.goto('reflectivity', 'reduce')
        assert w.main.currentWidget().currentWidget() is red
    finally:
        R.wait_workers()
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


def test_the_raw_movie_shows_counts_per_monc_reads_each_frame_once_and_keeps_the_zoom(qapp, recorder, dataset,
                                                                                    tmp_path):
    w = _window(qapp, dataset, str(tmp_path / 'out'))
    try:
        m = w.refl
        w.goto('reflectivity', 'raw')
        qapp.processEvents()
        raw = w.pages[('reflectivity', 'raw')]
        frames = m.frames()
        n = len(frames)
        assert n > 1 and raw.det is not None
        calls = []
        real = raw.det.openFile

        def spy(path, *a, **k):                                          # an instance attribute: no global touched
            calls.append(path)
            return real(path, *a, **k)
        raw.det.openFile = spy
        raw._frames.clear()                     # the frame shown at opening was read already: start with none kept
        paths = [f.path for f in frames]
        assert len(set(paths)) == n
        for _ in range(2):                                               # back and forth over the same frames
            for k in list(range(1, n)) + list(range(n - 1, -1, -1)):
                raw.slider.setValue(k)
        qapp.processEvents()
        assert sorted(calls) == sorted(paths)                            # each file opened exactly once
        # what is drawn is image / Monc (the raw frame read again, here without the spy)
        from TwoDDetector import TwoDDetector
        det = TwoDDetector('Pilatus')
        for k in (0, n - 1):
            raw.slider.setValue(k)
            det.openFile(frames[k].path)
            want = np.array(det.imageData, float) / frames[k].monitor
            got = raw.panel.state()['frames'][0]
            assert np.allclose(got['data'], want, equal_nan=True)
            # #961: what the frame is, whatever the badges say (it said 'counts / Monc', silent on the absorbers)
            assert raw.panel.state()['scale']['unit'] == 'counts / Monc, absorbers in'
        # zoom: centre +- span at the start (row 0 at the bottom), then the user's zoom kept while it plays
        from expgui.refl import parse_slit
        raw.zoomCheck.setChecked(False)
        raw.zoomCheck.setChecked(True)
        raw.slider.setValue(0)
        (x0, x1), (y0, y1) = raw.panel.view_range()
        span = max(60, int(3 * max(parse_slit(m.settings['slit']))))
        assert x1 - x0 == pytest.approx(2 * span) and y1 - y0 == pytest.approx(1.2 * span)
        mine = ((x0 + 5, x0 + 25), (y0 + 3, y0 + 15))
        raw.panel.user_zoom(mine, 'box')
        raw.slider.setValue(1)
        got = raw.panel.view_range()
        assert np.allclose(np.ravel(got), np.ravel(mine), atol=1e-6)
    finally:
        R.wait_workers()
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


def test_a_kept_frame_brings_its_pixel_tiers_back_and_a_new_reading_reads_again(qapp, recorder, dataset, tmp_path,
                                                                                 monkeypatch):
    """#465 plan 2 (Task 6's review): a frame shown from memory puts its own pixel tiers back on the detector (the
    boxes, frame_row, read them there), not the tiers of the frame read last; and the PILATUS3 reading preference
    ("as camserver stored", images.FLAT_FIELD_EXACT) changes the values read, so a change of it reads the frames
    again."""
    from lss_core import images, pilatus3
    w = _window(qapp, dataset, str(tmp_path / 'out'))
    try:
        w.goto('reflectivity', 'raw')
        qapp.processEvents()
        raw = w.pages[('reflectivity', 'raw')]
        frames = w.refl.frames()
        assert len(frames) > 1
        calls, tiers = [], {}
        real = raw.det.openFile

        def spy(path, *a, **k):                    # each frame read gets tiers of its own (an instance attribute);
            calls.append(path)                     # every pixel summed (TIER_NONE), so the boxes are as before
            out = real(path, *a, **k)
            raw.det.pixelTiers = tiers[path] = np.full(np.shape(raw.det.imageData), pilatus3.TIER_NONE)
            return out
        raw.det.openFile = spy
        raw._frames.clear()
        raw.slider.setValue(1)
        raw.slider.setValue(0)                     # read: frame 0's tiers are the detector's
        assert raw.det.pixelTiers is tiers[frames[0].path]
        raw.slider.setValue(1)                     # from memory: frame 1's own tiers come back
        assert raw.det.pixelTiers is tiers[frames[1].path]
        raw.slider.setValue(0)
        assert raw.det.pixelTiers is tiers[frames[0].path]
        assert sorted(calls) == sorted([frames[0].path, frames[1].path])     # neither read twice
        monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', not images.FLAT_FIELD_EXACT)
        raw.slider.setValue(1)                     # another reading: read again, nothing kept from before
        assert calls[-1] == frames[1].path and len(calls) == 3
        assert list(raw._frames) == [frames[1].path]
        monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', not images.FLAT_FIELD_EXACT)
        raw.reading_changed()                      # the preference changed back: the frame shown is read at once
        assert calls[-1] == frames[1].path and len(calls) == 4 and raw.slider.value() == 1
        assert list(raw._frames) == [frames[1].path]
    finally:
        R.wait_workers()
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


def test_a_result_arriving_after_its_window_closed_is_dropped_quietly(qapp, recorder, dataset, tmp_path):
    """The window owns its model (expgui/window.py): closed while a reduction runs, the model goes with it, and the
    worker's result must then find nobody, not a deleted model (CI of 0bd00b81: "wrapped C/C++ object of type
    ReflModel has been deleted", raised in the next test, once the atlas made the reduction longer)."""
    from PyQt5 import sip
    from PyQt5.QtCore import QObject
    owner = QObject()
    m = R.ReflModel(owner)
    m.open(dataset, str(tmp_path / 'out'), [('S# 1–2', [1, 2], 'reflectivity')])
    assert m.reduce_series([1, 2]) and R._LIVE                # in flight
    sip.delete(owner)                                         # the window goes, and its model with it
    assert sip.isdeleted(m)
    R.wait_workers()
    qapp.processEvents()
    assert recorder.exceptions == []


def test_a_file_without_scans_opens_empty_and_says_so(qapp, recorder, tmp_path):
    bad = tmp_path / 'not_spec'
    bad.write_bytes(b'\x00\x01 not a SPEC file')
    w = _window(qapp, str(bad), str(tmp_path / 'out'))
    try:
        assert w.refl.series == [] and w.refl.result is None
        assert 'Choose a series' in w.pages[('reflectivity', 'reduce')].status.text()
    finally:
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


def test_the_default_output_folder_is_never_beside_the_data(tmp_path, monkeypatch):
    spec = str(tmp_path / 'data' / 'run1')
    monkeypatch.delenv('LSS_READER_LAYOUT_OUT', raising=False)          # the user's default, not the suite's
    d = R.default_out_dir(spec)
    assert not d.startswith(str(tmp_path)) and d.endswith(os.path.join('.lss_reader', 'experiment_layout', 'run1'))
    monkeypatch.setenv('LSS_READER_LAYOUT_OUT', str(tmp_path / 'layout'))  # the suite's: one folder per process (#454)
    assert R.default_out_dir(spec) == os.path.join(str(tmp_path / 'layout'), 'run1')


@pytest.mark.parametrize('text, want', [('1-3, 5', [1, 2, 3, 5]), ('6–9', [6, 7, 8, 9]), ('4', [4])])
def test_scans_are_typed_as_ranges(text, want):
    assert R.parse_scans(text) == want


def test_a_save_while_a_change_waits_writes_the_result_on_show_with_its_own_settings(qapp, recorder, dataset,
                                                                                      tmp_path):
    """The base's made_settings (I1 of the Alignment review): Save is off while a change waits, and a save made
    meanwhile writes the recipe the data on show were made with; the new settings are saved once they land."""
    from expgui import base
    from lss_core import live, workbook
    from lss_core.experiment import Experiment
    m = R.ReflModel()
    m.open(dataset, str(tmp_path / 'out'), [('S# 1–2', [1, 2], 'reflectivity')])
    m.reduce_series([1, 2])
    _settle(qapp, m)
    page = R.ReducePage(m)
    assert page.saveButton.isEnabled()
    page.bgSpin.setValue(0.3)                                         # a change: reduced after the debounce
    page.timer.stop()
    assert not m.current() and not page.saveButton.isEnabled()
    from views import addendumtip       # the stale words keep the pointer to the Save entry (tranche 4a)
    assert page.saveButton.toolTip().startswith(base.SAVE_STALE_TIP + addendumtip.SEP)
    assert page.saveButton.property('addendum') == 'ref.save'
    assert m.reduce()
    rid = m.save(auto=False)                                          # before the reduction lands
    wb = workbook.Workbook(m.workbook_path())
    row = next(r for r in wb.results(kind='reflectivity') if r['id'] == rid)
    assert 'bg_offset=0.5' in row['recipe']
    # the recipe is the made settings' call, and live remakes the data saved from it (task 4b: it names every
    # keyword that changes the result, so live's fills for older recipes never apply)
    from lss_core import preferences
    assert row['recipe'] == R.script_line([1, 2], dict(R.DEFAULTS, monitor_doubt=preferences.monitor_doubt({})))
    assert "monitor_doubt={'level': 1, 'tests': [" in row['recipe']       # the rule's default, in full (#621)
    _c, again, used, _p = live.remake(row['recipe'], [1, 2], Experiment(dataset))
    saved = np.asarray(wb.data(rid), float)
    ref = np.asarray(again.ref, float)[:, :saved.shape[1]]
    assert used == [1, 2] and saved.shape == ref.shape
    assert np.allclose(saved, ref, rtol=1e-12, atol=0, equal_nan=True)
    _settle(qapp, m)
    assert m.current() and m.last_saved != rid and page.saveButton.isEnabled()
    rows = workbook.Workbook(m.workbook_path()).results(kind='reflectivity')
    assert 'bg_offset=0.3' in next(r for r in rows if r['id'] == m.last_saved)['recipe']
    assert recorder.exceptions == []


def test_the_between_scan_box_shows_the_default_and_unticked_reduces_without_the_term(qapp, recorder, dataset,
                                                                                    tmp_path):
    """Task 4c: the box starts at the joint patch's default (on since #520, read from lss_core), always passes its
    value, and unticked the reduction is between_scans=False, which its recipe names and remakes."""
    from lss_core import live, patching, workbook
    from lss_core.experiment import Experiment
    m = R.ReflModel()
    m.open(dataset, str(tmp_path / 'out'), [('S# 1–2', [1, 2], 'reflectivity')])
    m.reduce_series([1, 2])
    _settle(qapp, m)
    page = R.PatchingPage(m)                # the patch's settings are Patching's (#882)
    box = page.betweenCheck
    assert box.isChecked() is bool(patching.DEFAULT_BETWEEN_SCANS) and box.isChecked()
    from lss_core import addendum       # the words moved to the Addendum entry (tranche 4a)
    words = addendum.cached().entries['prefs.patch-between-scans'].text
    assert 'on by default' in words and '#520' in words and box.property('addendum') == 'prefs.patch-between-scans'
    assert R.reflectivity_kwargs(m.settings)['between_scans'] is True and 'step_terms' in m.result.settings
    box.setChecked(False)
    page.timer.stop()
    assert m.settings['between_scans'] is False and R.reflectivity_kwargs(m.settings)['between_scans'] is False
    assert m.reduce()
    _settle(qapp, m)
    assert m.current() and m.made_settings['between_scans'] is False
    assert 'step_terms' not in m.result.settings                       # reduced without the term
    exp = Experiment(dataset)
    off = exp.reflectivity([1, 2], **dict(R.reflectivity_kwargs(R.DEFAULTS), between_scans=False))
    assert np.array_equal(np.asarray(m.result.ref, float), np.asarray(off.ref, float), equal_nan=True)
    row = next(r for r in workbook.Workbook(m.workbook_path()).results(kind='reflectivity') if r['id'] == m.last_saved)
    assert live.parse(row['recipe']).kwargs['between_scans'] is False
    _c, again, _u, _p = live.remake(row['recipe'], [1, 2], exp)
    assert 'step_terms' not in again.settings
    saved = np.asarray(workbook.Workbook(m.workbook_path()).data(m.last_saved), float)
    assert np.allclose(saved, np.asarray(again.ref, float)[:, :saved.shape[1]], rtol=1e-12, atol=0, equal_nan=True)
    # the legacy patch never takes the term, so its call does not name it
    assert 'between_scans' not in R.reflectivity_kwargs(dict(R.DEFAULTS, method='legacy'))
    assert recorder.exceptions == []


def test_the_errors_combo_names_the_current_default_model(qapp):
    """Task 4c: the default's text and tooltip come from lss_core.errors.DEFAULT, not a literal."""
    from lss_core import errors
    d = errors.DEFAULT
    text = R.default_errors_text()
    assert ('× %g' % d.counting_scale) in text and ('X %g %%' % (100 * d.excess_fraction)) in text
    m = R.ReflModel()
    page = R.ReducePage(m)
    combo = page.errCombo
    assert combo.itemData(0) == 'default' and combo.itemText(0) == text + ' (default)'
    from lss_core import addendum       # the words moved to the Addendum entry (tranche 4a)
    words = addendum.cached().entries['main.error-model'].text
    assert 'lss_core.errors.DEFAULT' in words and ('× %g' % d.counting_scale) in words
    assert combo.property('addendum') == 'main.error-model'
    assert text in R.provenance(m, dict(R.DEFAULTS, errors='default'))


@pytest.mark.parametrize('change', [dict(), dict(errors='budget'), dict(errors='legacy'), dict(between_scans=False),
                                    dict(method='legacy'), dict(factors={0: (1.0, 0.01)})])
def test_a_recipe_remakes_exactly_the_reduction_it_names(dataset, change):
    """Task 4b: the recipe names every keyword that changes the result at the value Experiment.reflectivity
    resolves it to, so live.remake (which reads a keyword left out as an older recipe meant it) gives the same R,
    error and Qz as the page's own reduction, to 1e-12 relative."""
    from lss_core import live
    from lss_core.experiment import Experiment
    st = dict(R.DEFAULTS, **change)
    exp = Experiment(dataset)
    made = exp.reflectivity([1, 2], **R.reflectivity_kwargs(st))
    recipe = R.script_line([1, 2], st)
    call = live.parse(recipe)
    for k in ('errors', 'saturated'):
        assert k in call.kwargs
    if st['method'] != 'legacy':
        assert 'between_scans' in call.kwargs and 'foil_prior' in call.kwargs
    if made.settings['output'] != 'averaged':
        assert call.kwargs['step_error'] == made.settings['step_error'] and 'output' in call.kwargs
    _c, again, used, _p = live.remake(recipe, [1, 2], exp)
    assert used == [1, 2] and again.settings['output'] == made.settings['output']
    a, b = np.asarray(made.ref, float), np.asarray(again.ref, float)
    assert a.shape == b.shape and np.allclose(a, b, rtol=1e-12, atol=0, equal_nan=True)
