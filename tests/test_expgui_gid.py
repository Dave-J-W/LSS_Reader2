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
