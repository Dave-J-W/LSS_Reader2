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
    # #921 (the owner, 2026-12-26: "gid tick on by default"): the layout's maps take the absorbers out with the
    # Monitors tab's gain, so the core is called with the same; the remakes below check that the recipe names them.
    # #937 (the owner, 2026-12-31: "turn on by default"): the page calibrates with both distance options on, which
    # GIDParams leaves off, so the core is called with them and the map's recipe names them
    res = Experiment(spec).gid(scans, params=dict(response='beam', distance='calibrate', normalise='absorbers',
                                                  gain=True, distance_peak_per_monitor=True, distance_per_monc=True),
                               axes='Q')
    for k in ('x', 'y', 'data', 'err'):
        assert np.array_equal(getattr(r.gid, k), getattr(res, k), equal_nan=True)
    assert 'distance_peak_per_monitor=True' in r.map_recipe and 'distance_per_monc=True' in r.map_recipe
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


def test_the_recipes_always_name_the_error_model(tmp_path):
    """#961 batch B: the map's, the cut's and the rod's recipes name the Errors pane's model at the default too, as
    every other recipe does: lss_core.live remakes a 'gid' recipe without errors= under 'legacy' (a recipe written
    before 2026-11-28), which the map was not made with. No number moves today (the pinhole patch reads no frame
    errors: NX 12's map remakes to the bit either way); one would the day a legacy patch or a background reaches it."""
    from lss_core import errors as errmod
    spec, scans = _set(tmp_path)
    r = G.gid_job(Experiment(spec), scans, dict(G.DEFAULTS))
    for rec in (r.map_recipe, r.cut_recipe, r.rod_recipe):
        assert errmod.script_kw(errmod.DEFAULT) in rec, rec
        assert errmod.as_model(live.parse(rec).kwargs['errors']) == errmod.DEFAULT
    legacy = G.gid_job(Experiment(spec), scans, dict(G.DEFAULTS, errors='legacy'))
    assert "errors='legacy'" in legacy.map_recipe and errmod.script_kw(errmod.DEFAULT) not in legacy.map_recipe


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


def test_every_gid_page(qapp, recorder, tmp_path):
    from expgui import window as W
    assert W.EXPERIMENT_MODULES['gid'] == 'expgui.gid'
    spec, scans = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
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

    def held(exp, scans, *a):                  # (the global normalisation passes on, #921)
        if len(scans) == 2:
            gate.wait(30)
        return real(exp, scans, *a)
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
    for got, core in zip(page.image[1], exp.gid_view_image(want[5], absorbers_out=True)):   # #921: the default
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
    assert page.figF.axes[0].get_title().endswith(' · counts / Monc / gain, absorbers out')   # #961: the units
    page.close()
    assert recorder.exceptions == []


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_the_raw_frame_takes_the_gain_and_per_photon(tmp_path):
    """#961 batch B: GID › Raw data's frame takes the whole global normalisation, as every other Raw view: the
    divisor's gain (S_ref/S) and per incident photon (M/N, Monc's dark rate as the Monitors tab says). Until then it was
    per monitor count whatever the norm badge said, with only the absorbers following it. NX scan 12 (gain at the
    reference) per photon, and a copy whose scan 12 records Monc's gain as 2 uA/V."""
    from expgui import divide as D
    from lss_core.experiment import monitor_factor
    from lss_core.monitor import scan_rate
    exp = Experiment(NX)
    s = exp.scans[12]
    views = G.views_job(exp, [12], None)
    plain = G.image_job(exp, views[1], None)[0]
    for value, dark in (({'by': 'photons'}, True), ({'by': 'photons', 'photons_dark': False}, False)):
        f = monitor_factor(s.parameters, True, True, scan_rate(s.columns) if dark else None)[0]
        got = G.image_job(exp, G.views_job(exp, [12], D.stored(value))[1], D.stored(value))[0]
        assert 0 < f < 1e-6 and np.allclose(got, plain * f, rtol=1e-12, atol=0, equal_nan=True), value
    spec = _nx_copy(tmp_path, (12,))
    with open(spec, encoding='utf-8') as fh:
        text = fh.read()
    head = text.index('#S 12 ')
    at = text.index('#M Monc Gain 5 uA/V', head)
    with open(spec, 'w', encoding='utf-8') as fh:
        fh.write(text[:at] + '#M Monc Gain 2 uA/V' + text[at + len('#M Monc Gain 5 uA/V'):])
    copy = Experiment(spec)
    g = monitor_factor(copy.scans[12].parameters, True)[0]
    gviews = G.views_job(copy, [12], None)
    with_gain = G.image_job(copy, gviews[1], None)[0]                             # the default: Monc with its gain
    without = G.image_job(copy, gviews[1], D.stored({'gain': False}))[0]
    assert g == pytest.approx(2.5) and np.array_equal(without, plain, equal_nan=True)
    assert np.allclose(with_gain, plain * g, rtol=1e-12, atol=0, equal_nan=True)


def test_a_frame_read_across_a_series_change_gives_way_to_the_new_series(qapp, recorder, tmp_path, monkeypatch):
    """A frame of the series before, still being read when the new series' frames land, is dropped and the new
    series' frame read then (the card stayed at "Reading the frame…")."""
    gate = threading.Event()
    real = G.image_job
    calls = []

    def held(exp, view, *a):
        calls.append(view.scan)
        if len(calls) == 1:
            gate.wait(30)
        return real(exp, view, *a)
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
    for got, core in zip(page.image[1], Experiment(spec).gid_view_image(page.views[0], absorbers_out=True)):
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
    from expgui import divide as D                                  # #921: the page's normalisation (absorbers out,
    res = Experiment(spec).gid([11, 12], params=dict(response='beam', distance='calibrate',     # the gain applied)
                                                     **D.pre(m.settings.get('divide')).gid_params()), axes='Q')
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


def _drag(canvas, ax, xy0, xy1, button=1, dbl=False):
    """Through matplotlib's own event path on ``ax``: a press at data point xy0, two moves and a release at xy1 (a
    drag); with xy1 None a press and a release at xy0 (a click; ``dbl``: the press of a double-click's second
    click, as the Qt backend sends it). Motion events carry ``buttons``, as Qt's do: the toolbar's zoom cancels a
    drag whose motion events hold no button."""
    from matplotlib.backend_bases import MouseEvent
    canvas.draw()
    x0, y0 = ax.transData.transform(xy0)
    MouseEvent('button_press_event', canvas, x0, y0, button=button, dblclick=dbl)._process()
    if xy1 is None:
        MouseEvent('button_release_event', canvas, x0, y0, button=button)._process()
        return
    x1, y1 = ax.transData.transform(xy1)
    MouseEvent('motion_notify_event', canvas, (x0 + x1) / 2, (y0 + y1) / 2, button=button,
               buttons={button})._process()
    MouseEvent('motion_notify_event', canvas, x1, y1, button=button, buttons={button})._process()
    MouseEvent('button_release_event', canvas, x1, y1, button=button)._process()


def test_a_drag_on_the_map_sets_the_cut_zone_and_keeps_the_map(qapp, recorder, tmp_path, monkeypatch):
    from lss_core import gidpeaks
    spec, scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [(base.series_label(scans), scans, 'gid')])
    page = G.ReducePage(m)
    page.resize(900, 900)
    page.show()
    calls = []
    real = m.exp.gid

    def counted(*a, **k):
        calls.append(1)
        return real(*a, **k)
    monkeypatch.setattr(m.exp, 'gid', counted)
    m.select(scans)
    m.reduce()
    _settle(qapp, m)
    r0 = m.result
    assert r0 is not None and m.error is None and len(calls) == 1
    assert page.dragCombo.currentData() == 'qz' and page.selector is not None
    assert not page.selector.get_visible()                      # the default band: hidden, no edge to grab
    y = np.asarray(r0.products['y'], float)[:, 0]
    x = np.asarray(r0.products['x'], float)[0, :]
    xm = float(np.nanmean(x))
    lo, hi = float(np.nanmin(y)), float(np.nanmax(y))
    tol = 0.02 * (hi - lo)
    a, b = lo + 0.2 * (hi - lo), lo + 0.6 * (hi - lo)
    _drag(page.canMap, page.figMap.axes[0], (xm, a), (xm, b))  # a drag up the map: the cut's Qz band
    _settle(qapp, m)
    band = gidpeaks.parse_band(page.qzEdit.text())
    assert band is not None and abs(band[0] - a) < tol and abs(band[1] - b) < tol
    assert m.result.band == band and not m.result.band_default
    assert len(calls) == 1                                       # the map was kept: only the cut was made again
    assert m.result.gid is r0.gid
    assert page.selector.get_visible()                           # a typed band: shown, its edges resize it
    c, d = band[0] + 0.25 * (band[1] - band[0]), band[0] + 0.75 * (band[1] - band[0])
    _drag(page.canMap, page.figMap.axes[0], (xm, c), (xm, d))  # a drag inside the band: a new band, not a move
    _settle(qapp, m)
    inner = gidpeaks.parse_band(page.qzEdit.text())
    assert abs(inner[0] - c) < tol and abs(inner[1] - d) < tol
    e = inner[1] + 0.2 * (hi - lo)
    _drag(page.canMap, page.figMap.axes[0], (xm, inner[1]), (xm, e))    # its top edge dragged up: a resize
    _settle(qapp, m)
    grown = gidpeaks.parse_band(page.qzEdit.text())
    assert abs(grown[0] - inner[0]) < 2e-4 and abs(grown[1] - e) < tol
    page.dragCombo.setCurrentIndex(page.dragCombo.findData('qxy'))
    xl, xh = float(np.nanmin(x)), float(np.nanmax(x))
    _drag(page.canMap, page.figMap.axes[0], (xl + 0.3 * (xh - xl), float(np.nanmean(y))),
          (xl + 0.5 * (xh - xl), float(np.nanmean(y))))         # a drag across: the rod's Qxy band
    _settle(qapp, m)
    rband = gidpeaks.parse_band(page.qxyEdit.text())
    assert rband is not None and m.result.rod_band == rband and m.result.rod_default == ''
    assert gidpeaks.parse_band(page.qzEdit.text()) == grown     # the other band stays
    assert len(calls) == 1
    page.relax.setChecked(True)                                  # a map setting: the map is made again
    _settle(qapp, m)
    assert len(calls) == 2 and m.result.gid is not r0.gid
    page.close()
    assert recorder.exceptions == []


def test_a_click_a_band_off_the_map_and_a_double_click(qapp, recorder, tmp_path):
    from lss_core import gidpeaks
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    page = G.ReducePage(m)
    page.show()
    _settle(qapp, m)
    y = np.asarray(m.result.products['y'], float)[:, 0]
    lo, hi = float(np.nanmin(y)), float(np.nanmax(y))
    xm = float(np.nanmean(np.asarray(m.result.products['x'], float)))
    ax = page.figMap.axes[0]
    page.span_selected('qz', lo + 0.1 * (hi - lo), lo + 0.1 * (hi - lo) + 1e-9)    # narrower than a row: a click
    assert page.qzEdit.text() == '' and not page.selector.get_visible()
    _drag(page.canMap, ax, (xm, lo + 0.4 * (hi - lo)), None)                       # a real click: nothing changes
    _settle(qapp, m)
    assert page.qzEdit.text() == '' and m.result.band_default and not page.selector.get_visible()
    page.span_selected('qz', lo - 1.0, lo + 0.5 * (hi - lo))                       # clamped to the map
    _settle(qapp, m)
    band = gidpeaks.parse_band(page.qzEdit.text())
    assert band[0] >= math.floor(lo * 1e4) / 1e4 - 1e-9 and m.result.band == band
    assert page.selector.get_visible()
    _drag(page.canMap, page.figMap.axes[0], (xm, band[0] + 0.5 * (band[1] - band[0])), None)   # a click inside
    _settle(qapp, m)
    assert gidpeaks.parse_band(page.qzEdit.text()) == band and page.selector.get_visible()    # shown again
    assert tuple(round(v, 4) for v in page.selector.extents) == tuple(round(v, 4) for v in band)
    ax = page.figMap.axes[0]
    _drag(page.canMap, ax, (xm, lo + 0.5 * (hi - lo)), None, dbl=True)             # a double-click: the default
    _settle(qapp, m)
    assert page.qzEdit.text() == '' and m.result.band_default and not page.selector.get_visible()
    page.close()
    assert recorder.exceptions == []


def test_the_toolbar_zoom_takes_the_drag(qapp, recorder, tmp_path):
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    page = G.ReducePage(m)
    page.resize(900, 900)
    page.show()
    _settle(qapp, m)
    ax = page.figMap.axes[0]
    bar = page.canMap.toolbar
    bar.zoom()                                                   # the toolbar's zoom on: it holds the widget lock
    y = np.asarray(m.result.products['y'], float)[:, 0]
    x = np.asarray(m.result.products['x'], float)[0, :]
    ylo, yhi = float(np.nanmin(y)), float(np.nanmax(y))
    xlo, xhi = float(np.nanmin(x)), float(np.nanmax(x))
    p0 = (xlo + 0.3 * (xhi - xlo), ylo + 0.2 * (yhi - ylo))
    p1 = (xlo + 0.7 * (xhi - xlo), ylo + 0.6 * (yhi - ylo))
    page.canMap.draw()
    dx, dy = np.abs(ax.transData.transform(p1) - ax.transData.transform(p0))
    assert dx > 20 and dy > 20                                   # diagonal: the zoom's 5 px rule does not drop it
    ylim0 = ax.get_ylim()
    _drag(page.canMap, ax, p0, p1)
    _settle(qapp, m)
    assert ax.get_ylim() != ylim0                                # the drag zoomed
    assert ax.get_ylim()[0] == pytest.approx(p0[1], abs=0.02 * (yhi - ylo))
    assert page.qzEdit.text() == '' and m.result.band_default    # and set no band
    bar.zoom()
    page.close()
    assert recorder.exceptions == []


def test_the_map_keep(recorder, tmp_path):
    spec_a, _s = _set(tmp_path, 'a')
    exp = Experiment(spec_a)
    keep = G.MapKeep()
    k1 = G.map_key(exp, [2, 1], dict(response='beam', distance='calibrate', relax=False, qz_range='0:1'))
    assert k1 == G.map_key(exp, [1, 2], dict(response='beam', distance='calibrate', relax=False, qz_range='0:2'))
    assert k1 != G.map_key(exp, [1, 2], dict(response='fit', distance='calibrate', relax=False))
    a, b, c = object(), object(), object()
    keep.put(k1, a)
    keep.put(('k2',), b)
    assert keep.get(k1) is a                                     # a get makes k1 the newest (LRU)
    keep.put(('k3',), c)                                         # at most two: the least recently used goes
    assert keep.get(('k2',)) is None
    assert keep.get(k1) is a and keep.get(('k3',)) is c
    keep.clear()
    assert keep.get(('k3',)) is None
    assert recorder.exceptions == []


def test_a_kept_map_is_never_handed_to_another_file(recorder, tmp_path, monkeypatch):
    spec_a, scans = _set(tmp_path, 'a')
    spec_b, scans_b = _set(tmp_path, 'b')
    assert scans_b == scans                                      # the same scan numbers in both files
    ea, eb = Experiment(spec_a), Experiment(spec_b)
    st = dict(G.DEFAULTS)
    assert G.map_key(ea, scans, st) != G.map_key(eb, scans, st)
    assert G.map_key(ea, scans, st) != G.map_key(Experiment(spec_a), scans, st)    # another opening of it too
    keep = G.MapKeep()
    late = ea.gid(list(scans), params=dict(response=st['response'], distance=st['distance']), axes='Q')
    keep.put(G.map_key(ea, scans, st), late)                     # a late put by a job of the file before
    calls = []
    real = eb.gid

    def counted(*a, **k):
        calls.append(1)
        return real(*a, **k)
    monkeypatch.setattr(eb, 'gid', counted)
    out = G.gid_job(eb, scans, st, keep=keep)
    assert calls == [1] and out.gid is not late and out.map_key == G.map_key(eb, scans, st)
    assert keep.get(G.map_key(eb, scans, st)) is out.gid
    assert recorder.exceptions == []


def test_a_double_click_under_the_zoom_and_one_selector_per_map(qapp, recorder, tmp_path):
    """With the toolbar's zoom on, a double-click on the map leaves the band alone (the mouse is the zoom's); a map
    drawn again (another Drag sets, Log scale) leaves one selector listening on the canvas, not one per drawing."""
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans, qz_range='0:0.3')
    page = G.ReducePage(m)
    page.resize(900, 900)
    page.show()
    _settle(qapp, m)
    ax = page.figMap.axes[0]
    xm = float(np.nanmean(np.asarray(m.result.products['x'], float)))
    bar = page.canMap.toolbar
    bar.zoom()
    _drag(page.canMap, ax, (xm, 0.15), None, dbl=True)
    _settle(qapp, m)
    bar.zoom()
    assert page.qzEdit.text() == '0:0.3' and m.result.band == (0.0, 0.3)

    def listening():
        return len(page.canMap.callbacks.callbacks.get('button_press_event', {}))
    n = listening()
    for k in ('qxy', 'qz', 'qxy'):
        page.dragCombo.setCurrentIndex(page.dragCombo.findData(k))
    m.change(log=False)
    assert listening() == n
    page.close()
    assert recorder.exceptions == []


def test_two_clicks_in_a_row_inside_a_band_keep_it_shown(qapp, recorder, tmp_path):
    """matplotlib's SpanSelector hides itself on a click after calling onselect, and calls onselect on the next click
    only if a selection is completed: the band on show is shown again after that reset, so a second click in a row
    neither hides it nor goes unanswered."""
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans, qz_range='0:0.3')
    page = G.ReducePage(m)
    page.resize(900, 900)
    page.show()
    _settle(qapp, m)
    ax = page.figMap.axes[0]
    xm = float(np.nanmean(np.asarray(m.result.products['x'], float)))
    for _k in range(2):
        _drag(page.canMap, ax, (xm, 0.15), None)
        _settle(qapp, m)
    assert page.selector.get_visible()
    assert tuple(round(v, 4) for v in page.selector.extents) == (0.0, 0.3)
    assert page.qzEdit.text() == '0:0.3' and m.result.band == (0.0, 0.3)
    page.close()
    assert recorder.exceptions == []


def test_a_right_double_click_leaves_the_band(qapp, recorder, tmp_path):
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans, qz_range='0:0.3')
    page = G.ReducePage(m)
    page.resize(900, 900)
    page.show()
    _settle(qapp, m)
    ax = page.figMap.axes[0]
    xm = float(np.nanmean(np.asarray(m.result.products['x'], float)))
    _drag(page.canMap, ax, (xm, 0.15), None, button=3, dbl=True)
    _settle(qapp, m)
    assert page.qzEdit.text() == '0:0.3' and m.result.band == (0.0, 0.3)
    page.close()
    assert recorder.exceptions == []


def test_a_late_put_for_the_file_before_is_dropped(recorder, tmp_path):
    spec_a, scans = _set(tmp_path, 'a')
    spec_b, _s = _set(tmp_path, 'b')
    ea, eb = Experiment(spec_a), Experiment(spec_b)
    st = dict(G.DEFAULTS)
    keep = G.MapKeep()
    keep.clear(G.file_part(eb))                                  # file b opened
    keep.put(G.map_key(ea, scans, st), object())                 # a job of file a lands late
    assert len(keep) == 0 and keep.get(G.map_key(ea, scans, st)) is None
    kept = object()
    keep.put(G.map_key(eb, scans, st), kept)                     # file b's own maps are kept
    assert len(keep) == 1 and keep.get(G.map_key(eb, scans, st)) is kept
    m = G.GIDModel()
    m.open(spec_a, str(tmp_path / 'out'), [])
    m.maps.put(G.map_key(ea, scans, st), object())               # an earlier opening's Experiment, not m.exp
    assert len(m.maps) == 0
    m.maps.put(G.map_key(m.exp, scans, st), kept)
    assert m.maps.get(G.map_key(m.exp, scans, st)) is kept
    assert recorder.exceptions == []


# ---------------------------------------------------------------- Dynamics (Task 7)
def _gburn(tmp_path):
    return synth.make_gid_burn_dataset(tmp_path / 'gb')


def _burn_model(spec, out):
    m = G.GIDModel()
    m.open(spec, out, [('S# 1', [1], 'burn-gid')])
    return m


def test_dynamics_equals_the_core_and_saves_once(qapp, recorder, tmp_path):
    from lss_core import burn
    from lss_core import errors as errmod
    from lss_core.fitcore import peaks
    spec = _gburn(tmp_path)
    m = _burn_model(spec, str(tmp_path / 'out'))
    page = G.DynamicsPage(m)
    assert page.combo.currentData() == [1] and page.tab.usePushButton.text() == 'Run'
    page.run()
    _settle(qapp, page)
    out = page.result
    assert out is not None and out.run_error is None and out.burn_error is None
    exp = Experiment(spec)
    want = exp.dynamics([1], fit=peaks.FitOptions(shape=page.tab.shape()), dose='photons')
    assert len(out.run.tracks) == len(want.tracks) >= 1
    for a, b in zip(out.run.tracks, want.tracks):
        assert np.allclose(a.centre, b.centre, rtol=1e-6, equal_nan=True)
        assert np.allclose(a.value('d')[0], b.value('d')[0], rtol=1e-6, equal_nan=True)
    beam = G.burn_beam(exp, 1)                                 # the window's automatic beam size (or None)
    from lss_core import preferences
    assert out.burn_kw == dict(estimator=burn.DEFAULT_ESTIMATOR,                # the rule's default, in full (#621)
                               monitor_doubt=preferences.monitor_doubt({}),
                               absorbers_out=True,    # the badge's default, in both geometries (finding 2, #929)
                               **({} if beam is None else dict(beam_mm=beam)))
    assert out.burn.summary() == exp.burn(1, **out.burn_kw).summary()
    assert page.summary.text() == out.burn.summary()
    wb = workbook.Workbook(m.workbook_path())
    others, burns = wb.results('other'), wb.results('burn test')
    assert len(others) == 2 * len(want.tracks) and len(burns) == 1
    assert all('run = exp.dynamics([1]' in r['recipe'] for r in others)
    rec = burns[0]['recipe']
    assert rec.startswith("burn = exp.burn(1, estimator='separated'")
    assert errmod.script_kw(errmod.DEFAULT) in rec             # the errors the page's burn ran with, said
    call, again, used, _pts = live.remake(rec, [1], Experiment(spec))     # remade from the saved recipe:
    kind, its = live.item_for(call, again, used)
    assert again.summary() == out.burn.summary()
    assert str(wb.find_content(workbook.content_key(kind, **its[0]))) == str(burns[0]['id'])   # not stale
    page.run()                                                 # the same again: not saved twice
    _settle(qapp, page)
    wb = workbook.Workbook(m.workbook_path())
    assert len(wb.results('other')) == len(others) and len(wb.results('burn test')) == 1
    centre = [a for a in page.tab.plotWidget.canvas.figure.axes if a.get_ylabel() == 'centre (Å⁻¹)']
    assert len(centre) == 1 and centre[0].child_axes                       # peaks followed: the d axis beside
    fwhm = [a for a in page.tab.plotWidget.canvas.figure.axes if a.get_ylabel() == 'FWHM (Å⁻¹)']
    assert len(fwhm) == 1 and fwhm[0].child_axes                           # and the coherence axis
    assert page.has_export() and page.tab.exportPushButton is None    # File › Export… writes the run (#795)
    paths = page.export_to(str(tmp_path / 'run'))               # the window's Dynamics file
    assert paths == [str(tmp_path / 'run_dynamics.txt')] and os.path.exists(paths[0])
    assert page.status.text() == 'Exported 1 file: run_dynamics.txt'
    page.close()
    assert recorder.exceptions == []


def test_the_tree_puts_a_gid_burn_on_dynamics(qapp, recorder, tmp_path):
    from PyQt5.QtWidgets import QTreeWidgetItem
    from expgui import window as W
    spec = _gburn(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        assert [b['scans'] for b in w.models['gid'].burns] == [[1]]       # routed 'burn-gid' (Task 3)
        it = QTreeWidgetItem(['S# 1 · burn-gid'])
        it.setData(0, W.CELL_ROLE, ('gid', 'dynamics'))
        it.setData(0, W.CELL_ROLE + 1, [1])
        w.real = True
        w.tree_clicked(it)
        page = w.pages[('gid', 'dynamics')]
        _settle(qapp, page)
        assert page.combo.currentData() == [1] and page.result is not None and page.result.run is not None
        res = page.result
        w.models['gid'].seriesChanged.emit()                   # the model's series again: the burn stays
        assert page.combo.currentData() == [1] and page.result is res
    finally:
        base.wait_workers()
        w.close()
    assert recorder.exceptions == []


def test_refill_keeps_the_burn_and_the_series_added(qapp, recorder, tmp_path):
    spec = _gburn(tmp_path)
    m = _burn_model(spec, str(tmp_path / 'out'))
    page = G.DynamicsPage(m)
    page.run()
    _settle(qapp, page)
    res = page.result
    assert res is not None
    page.extra.append(('S# 9', [9]))                           # as choose_series adds a series (without its run)
    m.seriesChanged.emit()                                     # e.g. another series put on show elsewhere
    labels = [page.combo.itemText(k) for k in range(page.combo.count())]
    assert labels == ['S# 1', 'S# 9', 'The series on show']
    assert page.combo.currentData() == [1] and page.result is res          # what is picked did not change
    other, _scans = _set(tmp_path)
    m.open(other, str(tmp_path / 'out2'), [])                  # another file: its burns only, the result goes
    assert [page.combo.itemText(k) for k in range(page.combo.count())] == ['The series on show']
    assert page.result is None
    page.close()
    assert recorder.exceptions == []


def test_a_burn_of_a_file_closed_meanwhile_is_dropped(qapp, recorder, tmp_path, monkeypatch):
    gate = threading.Event()
    real = G.dynamics_job

    def slow(exp, scans, kw):
        gate.wait(30)
        return real(exp, scans, kw)
    monkeypatch.setattr(G, 'dynamics_job', slow)
    spec = _gburn(tmp_path)
    m = _burn_model(spec, str(tmp_path / 'out'))
    page = G.DynamicsPage(m)
    page.run()
    assert page.running
    other, _scans = _set(tmp_path)
    m.open(other, str(tmp_path / 'out2'), [])                 # another file while it runs
    gate.set()
    _settle(qapp, page)
    assert page.result is None and not page.running
    assert not os.path.exists(workbook.path_for(spec, str(tmp_path / 'out')))
    assert page.notice == '' and page.saved_keys == {} and page.last_saved is None    # dropped: neither saved nor said
    assert not os.path.exists(m.workbook_path())               # nor saved into the file open now
    page.close()
    assert recorder.exceptions == []


def test_a_run_landing_after_another_series_was_picked_is_saved_not_drawn(qapp, recorder, tmp_path, monkeypatch):
    gate = threading.Event()
    real = G.dynamics_job

    def slow(exp, scans, kw):
        gate.wait(30)
        return real(exp, scans, kw)
    monkeypatch.setattr(G, 'dynamics_job', slow)
    spec = _gburn(tmp_path)
    m = _burn_model(spec, str(tmp_path / 'out'))
    page = G.DynamicsPage(m)
    page.run()
    page.combo.setCurrentIndex(page.combo.count() - 1)        # 'The series on show' (none): picked meanwhile
    gate.set()
    _settle(qapp, page)
    assert page.result is None and 'saved' in page.notice and 'not drawn' in page.notice
    assert workbook.Workbook(m.workbook_path()).results('burn test')
    page.close()
    assert recorder.exceptions == []


@pytest.mark.parametrize('which', ['synthetic', 'nx'])
def test_burn_beam_is_the_windows_with_no_size_typed(qapp, recorder, tmp_path, which):
    """G.burn_beam is the beam size MainWindow.burnBeam passes to the burn test when no size is typed in the burn
    dialog, on the same file (None on both sides where the height is not known): the synthetic GID burn (no slit
    or height scan: the defaults) and NX school's GID burn S# 14 (its SPEC file only: the beam fits read columns)."""
    from mainwindow import MainWindow
    if which == 'nx':
        if not os.path.exists(NX):
            pytest.skip('NX_school data not present')
        spec, scan = str(tmp_path / 'nx' / os.path.basename(NX)), 14
        os.makedirs(os.path.dirname(spec))
        shutil.copy(NX, spec)
    else:
        spec, scan = _gburn(tmp_path), 1
    want = G.burn_beam(Experiment(spec), scan)
    w = MainWindow()
    try:
        w.openSpecFile(fname=spec)
        w.directory = str(tmp_path)
        qapp.processEvents()
        w.buildBurnDialog()                                    # the burn dialog as it opens: no beam size typed
        u = w.uipdburn
        assert u.burnBeamWidthLineEdit.text() == '' and u.burnBeamHeightLineEdit.text() == ''
        got = w.burnBeam(scan)
    finally:
        w.close()
    assert got == want
    assert want is None or (len(want) == 2 and all(isinstance(v, float) and v > 0 for v in want))
    assert recorder.exceptions == []


def test_a_run_with_no_peak_shows_its_notes(qapp, recorder, tmp_path):
    """NX's GID burn S# 14 with its SPEC file alone (no frame on disk): Experiment.dynamics gives a run with no frame
    and no peak. The page shows it in the Dynamics tab all the same ('0 peaks', the run's notes in the tooltip, no d
    or coherence axis), the burn test's failure beside it; Export refuses it and says why; nothing raises."""
    if not os.path.exists(NX):
        pytest.skip('NX_school data not present')
    spec = str(tmp_path / 'nx' / os.path.basename(NX))
    os.makedirs(os.path.dirname(spec))
    shutil.copy(NX, spec)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [('S# 14', [14], 'burn-gid')])
    page = G.DynamicsPage(m)
    page.run()
    _settle(qapp, page)
    r = page.result
    assert r is not None and r.run is not None and not r.run.tracks and r.burn_error is not None
    assert page.tab.res is r.run and '0 peaks' in page.tab.infoLabel.text()
    assert 'no frames on disk' in page.tab.infoLabel.toolTip()
    centre = [a for a in page.tab.plotWidget.canvas.figure.axes if a.get_ylabel() == 'centre (Å⁻¹)']
    assert len(centre) == 1 and not centre[0].child_axes
    assert page.summary.text() == ''
    assert not page.has_export()                               # File › Export… does not list it
    with pytest.raises(ValueError, match='the run has no frame'):           # and export_to says why, writing nothing
        page.export_to(str(tmp_path / 'empty'))
    assert not os.path.exists(str(tmp_path / 'empty_dynamics.txt'))
    assert page.status.text().startswith('Not exported: the run has no frame')
    page.close()
    assert recorder.exceptions == []


def test_a_run_on_another_file_with_the_same_scans_is_saved_there(qapp, recorder, tmp_path):
    """The window builds its pages once: a run of S# 1 on file A, then the same scans and settings on file B, is
    saved into B's workbook with B's id (the save-once key names the workbook), and the Data dock is told B's id."""
    spec_a = _gburn(tmp_path)
    shutil.copytree(os.path.dirname(spec_a), str(tmp_path / 'gb_b'))
    spec_b = str(tmp_path / 'gb_b' / os.path.basename(spec_a))
    m = _burn_model(spec_a, str(tmp_path / 'outA'))
    marks = []
    m.savedOf.connect(lambda rid, scans: marks.append((rid, list(scans))))
    page = G.DynamicsPage(m)
    page.run()
    _settle(qapp, page)
    first = page.last_saved
    assert first is not None and len(workbook.Workbook(m.workbook_path()).results('burn test')) == 1
    m.open(spec_b, str(tmp_path / 'outB'), [('S# 1', [1], 'burn-gid')])
    assert m.workbook_path() != workbook.path_for(spec_a, str(tmp_path / 'outA'))
    page.run()
    _settle(qapp, page)
    wb = workbook.Workbook(m.workbook_path())
    burns, others = wb.results('burn test'), wb.results('other')
    assert len(burns) == 1 and others
    ids = {str(row['id']) for row in burns + others}
    assert str(page.last_saved) in ids and page.status.text() == 'saved %s' % page.last_saved
    assert marks[-1] == (str(page.last_saved), [1]) and len(marks) == 2
    page.close()
    assert recorder.exceptions == []


def test_compare_overlays_cuts_and_rods_apart_and_draws_peak_positions(qapp, recorder, tmp_path):
    from PyQt5.QtCore import Qt
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    m.change(qz_range='0:0.3', qxy_range='1.3:1.4')           # another cut and another rod (the map is the same)
    _settle(qapp, m)
    page = G.ComparePage(m)
    page.refresh()
    assert len(page.entries) == 4                              # two Qxy cuts, two rods
    axes = sorted(page.columns.values())
    assert axes == [('Qxy', 'I'), ('Qxy', 'I'), ('Qz', 'I'), ('Qz', 'I')]
    for k in range(page.list.count()):
        page.list.item(k).setCheckState(Qt.Checked)
    page.ratioCheck.setChecked(True)
    ratios = page.ratios()
    assert len(ratios) == 1 and len(page.not_ratioed) == 2     # a rod is never divided by a cut
    pts = [p for p in page.peaks if p['rid'] in {e.rid for e in page.shown()}]
    fitted = [f for f in workbook.Workbook(m.workbook_path()).fits() if int(f.get('peak') or 0) >= 1]
    assert len(pts) == len(fitted) >= 1                        # every fitted peak is a Qxy cut's; failed rows are none
    assert 'peaks of' in page.peakNote.text()
    page.close()
    assert recorder.exceptions == []


def test_compare_draws_no_peak_with_a_nan_centre_and_does_not_raise(qapp, recorder, tmp_path):
    from PyQt5.QtCore import Qt
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    page = G.ComparePage(m)
    page.refresh()
    for k in range(page.list.count()):
        page.list.item(k).setCheckState(Qt.Checked)
    assert page.peaks
    nan = float('nan')
    page.peaks = [dict(p, centre=nan) for p in page.peaks]              # a row with no centre: drawn nowhere
    page.draw()
    assert 'No ticked cut was saved with a peak fit' in ''.join(
        t.get_text() for t in page.figK.axes[0].texts)
    page.peaks = [dict(p, sigma=nan) for p in page.peaks]
    page.peaks[0]['centre'] = 1.0
    page.draw()                                                          # a NaN sigma: drawn without a bar
    assert 'peaks of' in page.peakNote.text()
    ax = page.figK.axes[0]
    assert len(ax.lines) == 1                                            # drawn as a marker ...
    assert sum(len(c.get_segments()) for c in ax.collections) == 0       # ... with no error bar
    page.close()
    assert recorder.exceptions == []


def test_compare_keeps_pixel_cuts_apart_from_q_cuts(qapp, recorder, tmp_path):
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    page = G.ComparePage(m)
    pix = {'settings': '{"direction": "Pix H"}', 'columns': 'Pix x, I, dI'}
    assert page.item_axes(pix) == ('Pix x', 'I') and page.item_axes(dict(pix, settings='{"direction": "Pix V"}')) \
        == ('Pix x', 'I')
    assert page.item_axes({'settings': '{"direction": "Q H"}', 'columns': 'Q x, I, dI'}) == ('Qxy', 'I')
    assert page.item_axes({'settings': '{"direction": "Q V"}', 'columns': 'Q x, I, dI'}) == ('Qz', 'I')
    page.close()
    assert recorder.exceptions == []


def test_compare_peak_card_takes_only_qxy_cuts(qapp, recorder, tmp_path):
    from PyQt5.QtCore import Qt
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    page = G.ComparePage(m)
    for k in range(page.list.count()):
        page.list.item(k).setCheckState(Qt.Checked)
    rod = next(rid for rid, ax in page.columns.items() if ax[0] == 'Qz')
    cuts = [p for p in page.peaks if page.columns[p['rid']][0] == 'Qxy']
    page.peaks = cuts + [dict(cuts[0], rid=rod, centre=0.3, sigma=0.01)]   # a rod saved with a fit row
    page.draw()
    drawn = page.figK.axes[0].lines + page.figK.axes[0].collections
    assert len(page.figK.axes[0].lines) == len(cuts)                      # one marker line per Qxy peak
    assert ('%d peaks of %d ticked cuts' % (len(cuts), len({p['rid'] for p in cuts}))) in page.peakNote.text()
    assert drawn
    page.close()
    assert recorder.exceptions == []


def test_compare_peak_card_falls_back_to_the_first_scan(qapp, recorder, tmp_path):
    from PyQt5.QtCore import Qt
    spec, scans = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    page = G.ComparePage(m)
    page.positions = lambda: {}
    page.refresh()
    for k in range(page.list.count()):
        page.list.item(k).setCheckState(Qt.Checked)
    assert any(p['sx'] is None for p in page.peaks)
    assert 'first scan' in page.peakNote.text() and page.figK.axes[0].get_xlabel() == 'first scan'
    assert [c.get_ylabel() for c in page.figK.axes[0].child_axes] == ['d (Å)']   # the secondary d axis
    page.close()
    assert recorder.exceptions == []


def test_the_private_test_judges_an_error_by_where_it_was_raised(qapp, recorder, tmp_path):
    import test_private_expgui_gid as P
    spec, scans = _set(tmp_path)
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [])
    m.select(scans)
    m.settings['qz_range'] = '5:6'                             # outside the map: raised in lss_core (gid.cut_map,
    assert m.reduce()                                          # GIDResult.cut's arithmetic since #598)
    _settle(qapp, m)
    assert P.origin(m.error) == ('core', 'lss_core/gid.py')
    with pytest.raises(AttributeError) as ei:
        G.facts_text(None)                                     # the page's own code
    assert P.origin(ei.value) == ('page', 'expgui/gid.py')
    assert recorder.exceptions == []


# ---------------------------------------------------------------- the final fix round
def test_a_rod_band_off_the_map_falls_back_to_the_whole_map(qapp, recorder, tmp_path, monkeypatch):
    """The strongest peak's centre ± FWHM/2 wholly off the map (a peak fitted outside it): the rod is the whole
    map's, said in the result's notes, and the map, the cut and its peaks are kept; a band partly off the map is
    clamped to it (gidpeaks.clamp_band)."""
    spec, scans = _set(tmp_path)
    monkeypatch.setattr(gidpeaks, 'rod_band', lambda fits: (10.0, 11.0))
    m = _model(qapp, spec, str(tmp_path / 'out'), scans)
    r = m.result
    whole = gidpeaks.band_of(np.asarray(r.products['x'], float)[0, :])
    assert r.rod_band == whole and r.rod_default == 'map' and r.rod_rows
    assert np.array_equal(r.rod, r.gid.cut('Q V', whole), equal_nan=True)
    assert any('off the map' in n for n in r.notes)
    assert r.cut_rows and r.peaks
    hi = whole[0] + 0.05
    monkeypatch.setattr(gidpeaks, 'rod_band', lambda fits: (whole[0] - 1.0, hi))
    m2 = _model(qapp, spec, str(tmp_path / 'out2'), scans)
    assert m2.result.rod_band == (whole[0], hi) and m2.result.rod_default == 'peak'
    assert not any('off the map' in n for n in m2.result.notes)
    assert recorder.exceptions == []


def test_burn_beam_fails_as_the_windows_and_the_page_says_it_as_the_burns_error(qapp, recorder, tmp_path,
                                                                               monkeypatch):
    """burn_beam as MainWindow.burnBeam: only a height that is not known gives None (the dose in photons); a beam
    size that cannot be found, or one that is not positive, raises. The page then says it as the burn test's error
    and keeps the run."""
    from types import SimpleNamespace
    spec = _gburn(tmp_path)
    exp = Experiment(spec)
    monkeypatch.setattr(Experiment, 'beam_height', lambda self, near=None, **k: SimpleNamespace(height_mm=None))
    monkeypatch.setattr(Experiment, 'beam_width', lambda self, *a, **k: SimpleNamespace(width_mm=0.0))
    assert G.burn_beam(exp, 1) is None                         # the height not known: None, as the window
    monkeypatch.setattr(Experiment, 'beam_height', lambda self, near=None, **k: SimpleNamespace(height_mm=0.02))
    with pytest.raises(ValueError, match='positive'):
        G.burn_beam(exp, 1)                                    # a width that is not positive raises, as the window

    def broken(self, *a, **k):
        raise ValueError('no slit scan could be read')
    monkeypatch.setattr(Experiment, 'beam_width', broken)
    with pytest.raises(ValueError, match='slit'):
        G.burn_beam(exp, 1)
    m = _burn_model(spec, str(tmp_path / 'out'))
    page = G.DynamicsPage(m)
    page.run()
    _settle(qapp, page)
    out = page.result
    assert out is not None and out.run is not None and out.run_error is None
    assert out.burn is None and isinstance(out.burn_error, ValueError) and 'slit' in str(out.burn_error)
    page.close()
    assert recorder.exceptions == []


def test_the_runs_recipe_names_its_error_model_and_remakes_its_items(qapp, recorder, tmp_path):
    """The page's run is made with errors.DEFAULT, said in its saved recipe (lss_core.dynamics.recipe); live.remake
    of a saved item's recipe makes the page's items again, and they are found in the workbook (not stale)."""
    from lss_core import errors as errmod
    spec = _gburn(tmp_path)
    m = _burn_model(spec, str(tmp_path / 'out'))
    page = G.DynamicsPage(m)
    assert page.kwargs()['errors'] is errmod.DEFAULT
    page.run()
    _settle(qapp, page)
    out = page.result
    assert out is not None and out.run is not None
    wb = workbook.Workbook(m.workbook_path())
    others = wb.results('other')
    assert others and all(errmod.script_kw(errmod.DEFAULT) in r['recipe'] for r in others)
    rec = others[0]['recipe']
    call, again, used, _pts = live.remake(rec, [1], Experiment(spec))
    kind, its = live.item_for(call, again, used)
    _kind, mine = live.item_for(live.parse(rec), out.run, out.scans)
    assert its and [it['label'] for it in its] == [it['label'] for it in mine]
    for a, b in zip(its, mine):
        assert a['columns'] == b['columns'] and a['settings'] == b['settings']
        assert np.allclose(a['data'], b['data'], rtol=1e-10, equal_nan=True)
    assert all(wb.find_content(workbook.content_key(kind, **it)) is not None for it in its)
    page.close()
    assert recorder.exceptions == []


def test_the_map_keep_is_handed_to_the_job_from_the_gui_thread(qapp, recorder, tmp_path, monkeypatch):
    """The job reads only its arguments (base.ExperimentModel.job): the map keep is taken when Reduce is pressed, in
    the GUI thread, and handed to the job (base's job_kwargs), not read from the model in the worker."""
    from PyQt5.QtCore import QThread
    spec, scans = _set(tmp_path)
    seen, held = [], []
    real = G.gid_job

    def spy(exp, scans_, st, progress=None, keep=None):
        seen.append(keep)
        return real(exp, scans_, st, progress, keep=keep)
    monkeypatch.setattr(G, 'gid_job', spy)
    monkeypatch.setattr(base.Worker, 'start', lambda w: held.append(w))
    m = G.GIDModel()
    m.open(spec, str(tmp_path / 'out'), [(base.series_label(scans), scans, 'gid')])
    m.select(scans)
    first = m.maps
    assert m.reduce() and len(held) == 1
    m.maps = G.MapKeep()                                       # replaced after Reduce, before the worker runs
    QThread.start(held[0])
    _settle(qapp, m)
    assert m.error is None, m.error
    assert seen == [first]
    assert recorder.exceptions == []


def test_the_save_loop_is_the_bases():
    """GID, Fluorescence and Alignment & beam save through base.ExperimentModel.save (one loop, with hooks for what
    differs); Dynamics' save once writes through the same base.write_items."""
    from expgui import align, fluo
    for cls in (G.GIDModel, fluo.FluoModel, align.AlignModel):
        assert 'save' not in vars(cls), cls
    assert callable(base.write_items)
