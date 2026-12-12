"""The experiment layout's GID experiment, functional (#399, part 3). Its pages (expgui/gid.py) share one model whose
every number is an lss_core call: what a page shows must be what a script gets (Experiment.gid and the GIDResult's
cut, fit_cut and cut_distance_errors, lss_core.gidpeaks, Experiment.gid_views, Experiment.dynamics and
Experiment.burn), saved once into the workbook in the output folder (never beside the data) and compared from it.
Data: the synthetic pinhole sets (tests/synthetic/gid_pinhole.py), the synthetic GID burn (tests/synth.py) and NX
school (public), copied into tmp_path before a window opens it. The patch is made once per process where a test
looks at the pages and not the patch (tests/gidkeep.py)."""
import math
import os
import shutil
import threading
import time

import numpy as np
import pytest

import gidkeep
import synth
from expgui import base
from expgui import gid as G
from lss_core import gidpeaks, live, workbook
from lss_core.experiment import Experiment
from synthetic import gid_pinhole as gp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')


@pytest.fixture(autouse=True)
def _kept_patch(monkeypatch):
    gidkeep.keep(monkeypatch)


def _settle(qapp, busy=None, t=180):
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if (busy is None or not busy.running) and not base._LIVE:
            break
    qapp.processEvents()


def _set(tmp_path, name='set'):
    spec, truth = gp.make_set(str(tmp_path / name), levels=2, points=11)
    return spec, truth.scan_numbers()


def _nx_copy(tmp_path, scans):
    """NX school's SPEC file and the Pilatus frames of ``scans`` copied into tmp_path: Experiment.gid_frames reads
    the frames from the pilatus folder beside the SPEC file, and a test never writes beside sample_data (rule 7)."""
    name = os.path.basename(NX)
    keep = tuple('%s_SCAN-%d_' % (name, n) for n in scans)
    shutil.copytree(os.path.join(os.path.dirname(NX), 'pilatus'), str(tmp_path / 'nx' / 'pilatus'),
                    ignore=lambda _d, names: [n for n in names if not n.startswith(keep)])
    spec = str(tmp_path / 'nx' / name)
    shutil.copy(NX, spec)
    return spec


def _model(qapp, spec, out, scans, **settings):
    m = G.GIDModel()
    m.open(spec, out, [(base.series_label(scans), scans, 'gid')])
    m.select(scans)
    m.settings.update(settings)
    assert m.reduce()
    _settle(qapp, m)
    assert m.error is None, m.error
    return m


def _window(qapp, spec, out_dir, hierarchy='experiment'):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, spec, hierarchy, out_dir)
    w.timer.stop()
    w.show()
    _settle(qapp)
    return w


def test_maps_are_series_and_burns_are_kept_apart(qapp, recorder, tmp_path):
    m = G.GIDModel()
    routed = [('S# 1–2', [1, 2], 'gid'), ('S# 4', [4], 'burn-gid'), ('S# 6–9', [6, 7, 8, 9], 'reflectivity')]
    spec, _scans = _set(tmp_path)
    m.open(spec, str(tmp_path / 'out'), routed)
    assert [s['scans'] for s in m.series] == [[1, 2]] and [s['scans'] for s in m.burns] == [[4]]
    assert m.settings['fit_options'] is not None and m.settings['qz_range'] == '' and m.settings['qxy_range'] == ''
    assert recorder.exceptions == []


def test_the_map_cut_fits_and_rod_equal_the_core(qapp, recorder, tmp_path):
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    r = m.result
    res = Experiment(spec).gid(scans, params=dict(response='beam', distance='calibrate'), axes='Q')
    for k in ('x', 'y', 'data', 'err'):
        assert np.array_equal(getattr(r.gid, k), getattr(res, k), equal_nan=True)
    band = gidpeaks.band_of(np.asarray(res.products('Q')['y'], float)[:, 0])
    assert r.band == band and r.band_default
    assert np.array_equal(r.cut, res.cut('Q H', band), equal_nan=True)
    fits = res.fit_cut('Q H', band, r.fit_options)
    want = gidpeaks.peak_rows(fits, res.cut_distance_errors('Q H', band, fits))
    assert len(r.peaks) == len(want) >= 1 and r.peaks == want
    rb = gidpeaks.rod_band(fits)
    assert r.rod_band == rb and r.rod_default == 'peak'
    assert np.array_equal(r.rod, res.cut('Q V', rb), equal_nan=True)
    _call, again, _used, _pts = live.remake(r.cut_recipe, scans, Experiment(spec))
    assert np.allclose(again.cut_data, r.cut, rtol=1e-10, equal_nan=True)
    assert [len(g.peaks) for g in again.cut_fits] == [len(g.peaks) for g in fits]
    _call, rod, _used, _pts = live.remake(r.rod_recipe, scans, Experiment(spec))
    assert np.allclose(rod.cut_data, r.rod, rtol=1e-10, equal_nan=True)
    assert recorder.exceptions == []


def test_typed_bands_are_used_and_written_back(qapp, recorder, tmp_path):
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans, qz_range='0:0.3', qxy_range='1.3:1.4')
    r = m.result
    assert r.band == (0.0, 0.3) and not r.band_default and r.rod_band == (1.3, 1.4) and r.rod_default == ''
    assert "gid.cut('Q H', (0.0, 0.3))" in r.cut_recipe and "gid.cut('Q V', (1.3, 1.4))" in r.rod_recipe
    m.change(qz_range='5:6')                                   # outside the map: said, not raised
    _settle(qapp, m)
    assert isinstance(m.error, ValueError) and 'outside the map' in str(m.error)
    assert 'outside the map' in G.status_text(m)
    m.change(qz_range='abc')
    _settle(qapp, m)
    assert isinstance(m.error, ValueError) and 'lo:hi' in G.status_text(m)
    assert recorder.exceptions == []


def test_a_band_between_two_rows_says_so_and_saves_no_zeros(qapp, recorder, tmp_path):
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    y = np.asarray(m.result.products['y'], float)[:, 0]
    k = len(y) // 2
    a, b = sorted((float(y[k]), float(y[k + 1])))
    step = (b - a) / 3
    m.change(qz_range='%r:%r' % (a + step, a + 2 * step))     # inside the map, between two rows
    _settle(qapp, m)
    r = m.result
    assert m.error is None and r.cut_rows == 0 and r.fits == [] and r.peaks == [] and r.rod_rows > 0
    assert any(gidpeaks.EMPTY_BAND in n for n in r.notes)
    assert [kind for kind, _it in m.items()] == ['gid map', 'gid cut']            # the map and the rod, no zeros
    assert 'Q V' in m.items()[1][1]['label']
    assert recorder.exceptions == []


def test_saved_once_per_settings_and_exported(qapp, recorder, tmp_path):
    spec, scans = _set(tmp_path)
    out = str(tmp_path / 'out')
    m = _model(qapp, spec, out, scans)
    wb = workbook.Workbook(m.workbook_path())
    maps, cuts_ = wb.results('gid map'), wb.results('gid cut')
    assert len(maps) == 1 and len(cuts_) == 2
    assert {c['label'] for c in cuts_} == {'GID cut, Q H %s' % gidpeaks.band_text(m.result.band),
                                           'GID cut, Q V %s' % gidpeaks.band_text(m.result.rod_band)}
    assert all('cut = gid.cut(' in c['recipe'] for c in cuts_) and 'gid = exp.gid(' in maps[0]['recipe']
    assert len([f for f in wb.fits() if int(f.get('peak') or 0) >= 1]) == len(m.result.peaks)     # failed: peak 0
    m.change(log=False)                                        # display only: neither reduced nor saved again
    _settle(qapp, m)
    m.reduce()
    _settle(qapp, m)
    wb = workbook.Workbook(m.workbook_path())
    assert len(wb.results('gid map')) == 1 and len(wb.results('gid cut')) == 2
    stem = str(tmp_path / 'exp' / 'gid')
    os.makedirs(os.path.dirname(stem))
    paths = m.export(stem)
    names = {os.path.basename(p) for p in paths}
    assert {'gid_qxy_cut.txt', 'gid_qz_cut.txt', 'gid_peaks.txt'} <= names and len(names) >= 6
    rows = open(stem + '_peaks.txt').read().splitlines()
    assert rows[0] == gidpeaks.HEADER and len(rows) == 1 + len(m.result.peaks)
    assert np.allclose(np.loadtxt(stem + '_qxy_cut.txt'), m.result.cut, rtol=1e-3, equal_nan=True)
    assert recorder.exceptions == []


def test_stop_ends_the_map_and_saves_nothing(qapp, recorder, tmp_path, monkeypatch):
    from lss_core import progress as progressmod
    gate = threading.Event()
    real = G.gid_job

    def held(exp, scans, st, progress=None, **kw):       # **kw: Task 6b's keep= passes through
        gate.wait(30)
        return real(exp, scans, st, progress, **kw)
    monkeypatch.setattr(G, 'gid_job', held)
    spec, scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [])
    m.select(scans)
    assert m.reduce() and m.running
    assert m.stop_clicked() and m.stopping()
    gate.set()
    _settle(qapp, m)
    assert isinstance(m.error, progressmod.Cancelled) and m.result is None
    assert G.status_text(m) == G.STOPPED
    assert not os.path.exists(m.workbook_path())
    assert recorder.exceptions == []


def test_a_result_after_its_window_closed_is_dropped_quietly(qapp, recorder, tmp_path, monkeypatch):
    from PyQt5 import sip
    gate = threading.Event()
    real = G.gid_job

    def held(exp, scans, st, progress=None, **kw):       # **kw: Task 6b's keep= passes through
        gate.wait(30)
        return real(exp, scans, st, progress, **kw)
    monkeypatch.setattr(G, 'gid_job', held)
    spec, scans = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    m = w.models['gid']
    m.select(scans)
    assert m.reduce() and m.running
    p = m.job_progress
    w.close()
    assert p is not None and p.cancelled                       # closing stopped the run
    sip.delete(w)
    assert sip.isdeleted(m)
    gate.set()
    base.wait_workers()
    qapp.processEvents()
    assert recorder.exceptions == []
    path = workbook.path_for(spec, str(tmp_path / 'out'))
    assert not os.path.exists(path) or not workbook.Workbook(path).results('gid map')


def test_a_file_without_scans_opens_every_gid_page_empty(qapp, recorder, tmp_path):
    spec = tmp_path / 'run'
    spec.write_text('#F run\n#E 1765000000\n#D Thu Dec 10 00:00:00 2026\n#S')   # no complete #S line (f2eac559)
    w = _window(qapp, str(spec), str(tmp_path / 'out'))
    try:
        m = w.models['gid']
        assert m.exp is not None and m.series == [] and m.burns == [] and m.scans == [] and m.result is None
        assert not m.ensure() and not m.reduce()
        for st in G.PAGES:
            w.goto('gid', st)
            qapp.processEvents()
            assert w.pages[('gid', st)].isVisible()
        assert G.status_text(m).startswith('Choose scans')
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_output_folder_is_never_beside_the_data(qapp, recorder, tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_LAYOUT_OUT', str(tmp_path / 'layout_out'))
    spec, _scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec)
    assert os.path.dirname(os.path.abspath(m.workbook_path())) != os.path.dirname(os.path.abspath(spec))
    assert recorder.exceptions == []


@pytest.mark.parametrize('hierarchy', ['experiment', 'stage'])
def test_every_gid_page_in_both_hierarchies(qapp, recorder, tmp_path, hierarchy):
    from expgui import window as W
    assert W.EXPERIMENT_MODULES['gid'] == 'expgui.gid'
    spec, scans = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'), hierarchy)
    try:
        assert 'GID' in W.functional_names(w.modules)
        m = w.models['gid']
        assert isinstance(m, G.GIDModel)
        for st, cls in G.PAGES.items():
            page = w.pages[('gid', st)]
            assert isinstance(page, cls) and page.objectName() == 'gid%sPage' % st.capitalize()
            w.goto('gid', st)                                  # every page drawn (PAGES grows with Tasks 6 to 8)
            qapp.processEvents()
            assert page.isVisible()
        m.select(scans)
        w.goto('gid', 'raw')
        raw = w.pages[('gid', 'raw')]
        _settle(qapp, m)
        _settle(qapp, raw)
        assert raw.views is not None and len(raw.views) == 22 and raw.image is not None
        assert raw.slider.maximum() == 21 and raw.image[0] == 0
        raw.slider.setValue(5)
        _settle(qapp, raw)
        assert raw.image[0] == 5
        assert 'S4–detector' in raw.geometry.text() and 'header' in raw.geometry.text()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_raw_page_follows_the_series(qapp, recorder, tmp_path, monkeypatch):
    gate = threading.Event()
    real = G.views_job

    def held(exp, scans):
        if len(scans) == 2:
            gate.wait(30)
        return real(exp, scans)
    monkeypatch.setattr(G, 'views_job', held)
    spec, scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [])
    page = G.RawPage(m)
    page.show()
    m.select(scans)                                            # both scans: held
    qapp.processEvents()
    assert page.running
    m.select(scans[:1])                                        # another series meanwhile: read once the first lands
    gate.set()
    _settle(qapp, page)
    assert page.views is not None and {v.scan for v in page.views} == {scans[0]}
    page.close()
    assert recorder.exceptions == []


def test_a_run_queued_behind_a_stopped_one_is_said(qapp, recorder, tmp_path, monkeypatch):
    """The Stop layer (expgui/base.py, PROGRESS models): another series put on show while a map runs stops the run in
    flight (to be dropped); its reduce is queued behind it and said (busy), so that the pages read the queued run, not
    "Stopping…" (as Fluorescence's, CI of PR 584)."""
    gate = threading.Event()
    real = G.gid_job

    def held(exp, scans, st, progress=None, **kw):       # **kw: Task 6b's keep= passes through
        gate.wait(30)
        return real(exp, scans, st, progress, **kw)
    monkeypatch.setattr(G, 'gid_job', held)
    spec, scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [])
    said = []
    m.busy.connect(said.append)
    m.select(scans)
    assert m.reduce() and m.running
    m.select(scans[:1])                                        # another series: the run in flight stopped ...
    assert m.stopping() and G.status_text(m) == G.STOPPING
    assert not m.reduce()                                      # ... and this one queued behind it, and said
    assert m.pending and not m.stopping()
    assert said[-1] == m.busy_text(scans[:1], m.settings) and G.status_text(m) == 'Making the map… Stop ends it'
    gate.set()
    _settle(qapp, m)
    assert not m.running and m.error is None and m.result is not None and m.result.scans == scans[:1]
    assert recorder.exceptions == []


def test_the_raw_page_draws_what_the_core_gives(qapp, recorder, tmp_path):
    """Raw data's views, the frame on show and the three cards' data are the core's (Experiment.gid_views and
    gid_view_image), not merely drawn."""
    spec, scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [])
    page = G.RawPage(m)
    page.show()
    m.select(scans)
    _settle(qapp, page)
    exp = Experiment(spec)
    want = exp.gid_views(scans)
    fields = ('scan', 'point', 'path', 'dth_deg', 'qz', 'monitor', 'absorber', 'shape', 'distance_mm', 'columns',
              'usable_two_theta', 'two_theta', 'beta')
    assert len(want) == 22
    assert [[getattr(v, f) for f in fields] for v in page.views] == [[getattr(v, f) for f in fields] for v in want]
    page.slider.setValue(5)
    _settle(qapp, page)
    assert page.image[0] == 5
    for got, core in zip(page.image[1], exp.gid_view_image(want[5])):
        assert np.array_equal(got, core, equal_nan=True)
    n = np.arange(1, len(want) + 1)
    ap = page.figP.axes[0]
    lo = [v.columns[0] if v.columns else np.nan for v in want]
    hi = [v.columns[1] if v.columns else np.nan for v in want]
    segs = ap.collections[0].get_segments()
    assert np.array_equal([s[0] for s in segs], np.column_stack([n, lo]), equal_nan=True)
    assert np.array_equal([s[1] for s in segs], np.column_stack([n, hi]), equal_nan=True)
    assert np.array_equal(ap.lines[0].get_xdata(), n) and np.array_equal(ap.lines[0].get_ydata(),
                                                                         [v.geom.c0 for v in want])
    am, ab = page.figM.axes[:2]
    assert np.array_equal(am.lines[0].get_xdata(), n)
    assert np.array_equal(am.lines[0].get_ydata(), [v.monitor for v in want])
    assert np.array_equal(ab.lines[0].get_ydata(), [v.absorber for v in want])
    assert all(list(a.lines[-1].get_xdata()) == [6, 6] for a in (ap, am))     # the frame on show marked
    assert 'S# %d pt %d' % (want[5].scan, want[5].point) in page.geometry.text()
    page.close()
    assert recorder.exceptions == []


def test_a_frame_read_across_a_series_change_gives_way_to_the_new_series(qapp, recorder, tmp_path, monkeypatch):
    """A frame of the series before, still being read when the new series' frames land, is dropped and the new
    series' frame read then (the card stayed at "Reading the frame…")."""
    gate = threading.Event()
    real = G.image_job
    calls = []

    def held(exp, view):
        calls.append(view.scan)
        if len(calls) == 1:
            gate.wait(30)
        return real(exp, view)
    monkeypatch.setattr(G, 'image_job', held)
    spec, scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [])
    page = G.RawPage(m)
    page.show()
    m.select(scans)
    end = time.time() + 60
    while time.time() < end and not calls:                     # the first frame of both scans: held
        qapp.processEvents()
        base.wait_workers(50)
    assert calls == [scans[0]] and page.image_busy
    m.select(scans[1:])                                        # the second scan alone, its frames read meanwhile
    end = time.time() + 60
    while time.time() < end and not (page.views and page.views[0].scan == scans[1]):
        qapp.processEvents()
        time.sleep(0.02)
    assert page.views[0].scan == scans[1] and page.image is None and page.image_busy
    gate.set()
    _settle(qapp, page)
    assert page.image is not None and page.image[0] == 0 and calls == [scans[0], scans[1]]
    for got, core in zip(page.image[1], Experiment(spec).gid_view_image(page.views[0])):
        assert np.array_equal(got, core, equal_nan=True)
    assert 'S# %d pt' % scans[1] in page.geometry.text() and page.figF.axes[0].collections
    page.close()
    assert recorder.exceptions == []


def test_a_log_scale_changed_elsewhere_redraws_the_frame(qapp, recorder, tmp_path):
    """Log scale is a display-only setting shared by the pages: changed on another page (model.change), Raw data's
    box follows and its frame is drawn again on the new scale, without a reduce."""
    from matplotlib.colors import LogNorm
    spec, scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [])
    page = G.RawPage(m)
    page.show()
    m.select(scans)
    _settle(qapp, page)
    assert page.log.isChecked() and isinstance(page.figF.axes[0].collections[0].norm, LogNorm)
    m.change(log=False)
    assert not page.log.isChecked() and not isinstance(page.figF.axes[0].collections[0].norm, LogNorm)
    assert not m.running
    page.close()
    assert recorder.exceptions == []


def test_the_reduce_page_draws_the_map_cut_rod_and_peaks(qapp, recorder, tmp_path):
    spec, scans = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['gid']
        m.select(scans)
        w.goto('gid', 'reduce')                               # shown: reduced (ensure)
        page = w.pages[('gid', 'reduce')]
        _settle(qapp, m)
        r = m.result
        assert r is not None and m.error is None
        assert page.table.rowCount() == len(r.peaks) >= 1
        assert [page.table.item(0, c).text() for c in range(page.table.columnCount())] == gidpeaks.cells(r.peaks[0])
        assert 'S4–detector' in page.facts.text() and 'Qz band: the whole map' in page.facts.text()
        assert 'Experiment.gid' in page.provenance.text()
        assert page.qzEdit.placeholderText() and page.qzEdit.text() == ''
        page.qzEdit.setText('0:0.3')
        page.qzEdit.editingFinished.emit()
        _settle(qapp, m)
        assert m.result.band == (0.0, 0.3) and page.table.rowCount() == len(m.result.peaks)
        page.responseCombo.setCurrentIndex(page.responseCombo.findData('fit'))
        _settle(qapp, m)
        assert m.made_settings['response'] == 'fit' and 'response fit' in page.provenance.text()
        stem = str(tmp_path / 'exp' / 'mine')
        os.makedirs(os.path.dirname(stem))
        paths = page.export_to(stem)
        assert os.path.exists(stem + '_peaks.txt') and stem + '_qxy_cut.txt' in paths
        n = len(workbook.Workbook(m.workbook_path()).results('gid cut'))
        page.saveButton.click()                               # Save: the user's own copy, saved again
        assert len(workbook.Workbook(m.workbook_path()).results('gid cut')) == n + 2
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_stop_button_stops_the_map(qapp, recorder, tmp_path, monkeypatch):
    from lss_core import progress as progressmod
    gate = threading.Event()
    real = G.gid_job

    def held(exp, scans, st, progress=None, **kw):       # **kw: Task 6b's keep= passes through
        gate.wait(30)
        return real(exp, scans, st, progress, **kw)
    monkeypatch.setattr(G, 'gid_job', held)
    spec, scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [])
    page = G.ReducePage(m)
    m.select(scans)
    page.reduceButton.click()
    assert m.running and page.stopButton.isEnabled()
    page.stopButton.click()
    assert page.status.text() == G.STOPPING
    gate.set()
    _settle(qapp, m)
    assert isinstance(m.error, progressmod.Cancelled) and page.status.text() == G.STOPPED
    assert not page.stopButton.isEnabled()
    page.close()
    assert recorder.exceptions == []


@pytest.mark.slow
@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school sample data not present')
def test_nx_s_map_on_the_page_equals_the_core(qapp, recorder, tmp_path):
    spec = _nx_copy(tmp_path, (11, 12))                            # the SPEC file and its frames (rule 7)
    m = _model(qapp, spec, str(tmp_path / 'out'), [11, 12])
    r = m.result
    res = Experiment(spec).gid([11, 12], params=dict(response='beam', distance='calibrate'), axes='Q')
    assert np.array_equal(r.gid.data, res.data, equal_nan=True)
    assert np.array_equal(r.cut, res.cut('Q H', r.band), equal_nan=True)
    assert r.band[0] <= -0.04 and r.band[1] >= 1.2                 # the whole map (ruling 2), past the window's 0:1
    assert all(np.isfinite(p.d) for p in r.peaks)
    assert recorder.exceptions == []


def _between(axis, k):
    """A band 'lo:hi' strictly between the map's rows (columns) ``k`` and ``k + 1``: it holds none of them."""
    a, b = sorted((float(axis[k]), float(axis[k + 1])))
    step = (b - a) / 3
    return '%r:%r' % (a + step, a + 2 * step)


def test_the_reduce_page_cards_draw_the_result_and_its_bands(qapp, recorder, tmp_path):
    """The cut and rod cards draw r.cut and r.rod; Log scale changed on another page redraws the map; a band wholly
    outside the map on show is said and the map stays; an empty band says EMPTY_BAND on its card and exports neither
    the cut nor the peak table."""
    from matplotlib.colors import LogNorm
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    page = G.ReducePage(m)
    page.show()
    _settle(qapp, m)
    r = m.result
    for fig, data in ((page.figCut, r.cut), (page.figRod, r.rod)):
        line = fig.axes[0].lines[0]
        assert np.array_equal(line.get_xdata(), data[:, 0], equal_nan=True)
        assert np.array_equal(line.get_ydata(), data[:, 1], equal_nan=True)
    assert isinstance(page.figMap.axes[0].collections[0].norm, LogNorm)
    m.change(log=False)                                        # as Raw data's Log scale does
    assert not page.log.isChecked() and not isinstance(page.figMap.axes[0].collections[0].norm, LogNorm)
    m.change(log=True)
    assert page.log.isChecked() and isinstance(page.figMap.axes[0].collections[0].norm, LogNorm)
    assert not m.running
    y = np.asarray(r.products['y'], float)[:, 0]
    x = np.asarray(r.products['x'], float)[0, :]
    for edit, other, top in ((page.qzEdit, page.qxyEdit, float(np.nanmax(y))),
                             (page.qxyEdit, page.qzEdit, float(np.nanmax(x)))):
        edit.setText('%r:%r' % (top + 1.0, top + 2.0))           # wholly outside the map on show
        other.setText('')
        edit.editingFinished.emit()
        assert not m.running                                   # refused before any thread
        _settle(qapp, m)
        assert m.result is r and 'outside the map' in page.status.text()
        assert page.table.rowCount() == len(r.peaks) and page.figMap.axes[0].collections
    page.qxyEdit.setText('')
    page.qzEdit.setText(_between(y, len(y) // 2))              # between two rows: an empty cut
    page.qzEdit.editingFinished.emit()
    _settle(qapp, m)
    assert m.error is None and m.result.cut_rows == 0 and m.result.rod_rows > 0
    assert any(gidpeaks.EMPTY_BAND in t.get_text() for t in page.figCut.axes[0].texts)
    stem = str(tmp_path / 'exp' / 'empty')
    os.makedirs(os.path.dirname(stem))
    paths = page.export_to(stem)
    assert paths and stem + '_qz_cut.txt' in paths
    assert not os.path.exists(stem + '_peaks.txt') and not os.path.exists(stem + '_qxy_cut.txt')
    page.qxyEdit.setText(_between(x, len(x) // 2))             # between two columns: an empty rod
    page.qxyEdit.editingFinished.emit()
    _settle(qapp, m)
    assert m.result.rod_rows == 0
    assert any(gidpeaks.EMPTY_BAND in t.get_text() for t in page.figRod.axes[0].texts)
    page.close()
    assert recorder.exceptions == []


def test_a_band_outside_the_map_with_other_map_settings_goes_to_the_job(qapp, recorder, tmp_path):
    """The map on show is kept only for a band typed for that very map: with another map setting the job makes the
    new map and its cut says the band is outside it (the result goes, as for any failed reduction)."""
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    r = m.result
    top = float(np.nanmax(np.asarray(r.products['y'], float)[:, 0]))
    band = '%r:%r' % (top + 1.0, top + 2.0)
    m.change(qz_range=band)
    assert not m.running and m.result is r and 'the map on show stays' in str(m.error)
    m.change(qz_range=band, relax=True)
    assert m.running                                           # another map: the job decides
    _settle(qapp, m)
    assert m.result is None and isinstance(m.error, ValueError) and 'outside the map' in str(m.error)
    assert 'the map on show stays' not in str(m.error)
    assert recorder.exceptions == []


def test_a_cut_without_peaks_is_titled_plainly(qapp, recorder):
    from types import SimpleNamespace
    from matplotlib.figure import Figure
    ax = Figure().add_subplot(111)
    r = SimpleNamespace(cut_rows=3, cut=np.array([[0.0, 1.0, 0.1], [1.0, 2.0, 0.1]]), peaks=[], fits=[],
                        band=(0.0, 1.0))
    G.ReducePage.draw_cut(ax, r)
    assert ax.get_title() == 'No peak fitted'
    assert recorder.exceptions == []
