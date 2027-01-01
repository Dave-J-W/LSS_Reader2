"""The experiment layout's GISAXS experiment, functional (#399, part 5, Task 3): the model, the Input box with its
Background and the Raw data page (expgui/gisaxs.py). What a page shows must be what a script gets: the model's result
is Experiment.gisaxs and Experiment.gisaxs_cut, and the Raw page's frame is the core's ``gisaxs_frame``. Data: the
synthetic beamtime of tests/synth.py, made in tmp_path (scan 2: seven Pilatus frames through one absorber foil; scan 1:
nine frames, used here as a background, since the set has no scan taken for the purpose)."""
import os
import threading
import time

import numpy as np
import pytest

import synth
from expgui import base
from expgui import gisaxs as X
from lss_core import addendum
from lss_core import gisaxs as gisaxsmod
from lss_core import preferences, workbook
from lss_core.experiment import Experiment
from views import addendumtip

SAMPLE = [2]
BACKGROUND = [1]
POINTS = 7                                  # the frames of scan 2
BG_POINTS = {1: list(range(9))}             # the background scan's every frame, as the model takes it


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
    return synth.make_dataset(tmp_path / name)


def _model(qapp, spec, out, scans=SAMPLE, **settings):
    m = X.GISAXSModel()
    m.open(spec, out, [])
    m.select(list(scans))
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


def _raw(qapp, m):
    page = X.RawPage(m)
    page.resize(900, 900)
    page.show()
    _settle(qapp, m)
    _settle(qapp, page)
    qapp.processEvents()
    return page


def _pick(w, scans):
    """``scans`` put on show on GISAXS by the window's ``choose``, the call the Data dock makes once it has routed a
    selection (the dock is the one selector since the owner's "Dock only, wider", 2026-12-23). The dock itself would
    send scan 2 to Reflectivity: this synthetic file's identification puts scans 1-2 in a reflectivity series."""
    w.scanList.show_selection(scans)
    w.choose(('gisaxs', 'reduce'), list(scans), base.series_label(scans))


def _same_map(a, b):
    assert np.array_equal(a.data, b.data) and np.array_equal(a.error, b.error)
    assert np.array_equal(a.qxy, b.qxy) and np.array_equal(a.qz, b.qz)
    assert a.geometry == b.geometry and a.labels == b.labels and a.recipe == b.recipe


def _bands(m):
    """A Qz band and a Qxy band between grid points of the map ``m``, the middle half of each axis."""
    qz, qxy = m.qz[:, 0], m.qxy[0, :]
    a, b = len(qz) // 4, 3 * len(qz) // 4
    c, d = len(qxy) // 4, 3 * len(qxy) // 4
    return ((float(0.5 * (qz[a] + qz[a + 1])), float(0.5 * (qz[b] + qz[b + 1]))),
            (float(0.5 * (qxy[c] + qxy[c + 1])), float(0.5 * (qxy[d] + qxy[d + 1]))))


# ---------------------------------------------------------------- the model

def test_the_model_reduces_the_scans_and_equals_the_core(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    exp = Experiment(spec)
    plain = exp.gisaxs(list(SAMPLE))
    qy, qz = _bands(plain)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=qy, qz_band=qz, background=tuple(BACKGROUND))
    r = m.result
    want = exp.gisaxs(list(SAMPLE), background=BG_POINTS)
    _same_map(r.map, want)
    assert r.background == BG_POINTS and r.key == ((2,), want.recipe) and r.qy_error is None and r.qz_error is None
    assert 'background={1: [0, 1, 2, 3, 4, 5, 6, 7, 8]}' in r.map.recipe
    for tag, cut, band in (('H', r.qy_cut, qy), ('V', r.qz_cut, qz)):
        ref = exp.gisaxs_cut(list(SAMPLE), tag, band, background=BG_POINTS)
        assert np.array_equal(cut.data, ref.data) and cut.recipe == ref.recipe and cut.range == ref.range
        assert cut.labels == ref.labels and cut.settings == ref.settings and cut.summed_label == ref.summed_label
        assert np.array_equal(cut.covariance, ref.covariance)
    assert [k for k, _it in m.items()] == ['gisaxs map', 'gisaxs cut', 'gisaxs cut']
    text = X.provenance(m)
    assert ('Experiment.gisaxs, counts / Monc / gain, absorbers out, ΣN/Σn of %d frames' % POINTS in text
            and 'background S# 1' in text)                        # 2027-01-01: what the frames are in, from the badges
    assert 'qy cut, Qz' in text and 'qz cut, Qxy' in text and 'SPEC header' in text and 'keV' in text
    assert recorder.exceptions == []


def test_no_band_makes_no_cut_and_a_band_between_two_bins_leaves_the_map(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    r = m.result
    _same_map(r.map, Experiment(spec).gisaxs(list(SAMPLE)))
    assert r.qy_cut is None and r.qz_cut is None and r.qy_error is None
    assert [k for k, _it in m.items()] == ['gisaxs map']
    assert X.DEFAULTS['qy_band'] is None and X.DEFAULTS['qz_band'] is None and X.DEFAULTS['pinhole'] is True
    qz0 = r.map.qz[10, 0]
    m.change(qy_band=(qz0 + 1e-9, qz0 + 2e-9))                     # holds no bin: the core refuses it
    _settle(qapp, m)
    assert m.error is None and m.result.qy_cut is None and isinstance(m.result.qy_error, ValueError)
    assert [k for k, _it in m.items()] == ['gisaxs map']           # the map stands
    assert recorder.exceptions == []


def test_other_settings_reach_the_core_call(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), distance=600.0, db_pos=(60.0, 90.0), pinhole=False)
    want = Experiment(spec).gisaxs(list(SAMPLE), distance=600.0, db_pos=(60.0, 90.0), pinhole=False)
    _same_map(m.result.map, want)
    g = m.result.map.geometry
    assert g.distance == 600.0 and (g.xcenter, g.ycenter) == (60.0, 90.0) and g.h_distance == g.distance
    assert 'distance 600.0 mm (typed)' in X.provenance(m)
    assert 'horizontal angle at the sample–detector distance' in X.provenance(m)           # its reference named
    assert 'distance=600.0, db_pos=(60.0, 90.0), pinhole=False' in m.result.map.recipe
    assert recorder.exceptions == []


def test_raw_counts_are_the_badges_counts_and_the_old_preference_does_not_reach_the_layout(qapp, recorder, tmp_path):
    """2027-01-01 (the owner: "'neither badge affects them' sounds like something that needs to be fixed"): GISAXS has
    no raw-counts mode of its own in the layout. The old GUI's preference gisaxs_raw_counts leaves it as the badges
    say, and the norm badge's counts with the absorbers badge off give the raw counts, bit for bit, with a background
    subtracted from them when one is set (the raw-counts mode refused one)."""
    spec = _set(tmp_path)
    prefs = preferences.load()
    prefs['gisaxs_raw_counts'] = True                              # the old GUI's alone now
    preferences.save(prefs)
    m = X.GISAXSModel()
    assert 'raw_counts' not in m.settings
    m.open(spec, str(tmp_path / 'out'), [])
    m.select(list(SAMPLE))
    assert m.reduce()
    _settle(qapp, m)
    assert m.error is None
    _same_map(m.result.map, Experiment(spec).gisaxs(list(SAMPLE)))             # per Monc: the badges' defaults
    assert 'raw_counts=False' in m.result.map.recipe and 'counts / Monc / gain, absorbers out' in X.provenance(m)
    m.change(divide={'by': 'none', 'absorbers': False})
    _settle(qapp, m)
    assert m.error is None
    raw, got = Experiment(spec).gisaxs(list(SAMPLE), raw_counts=True), m.result.map    # another call: another recipe
    assert np.array_equal(got.data, raw.data) and np.array_equal(got.error, raw.error)  # the raw counts, bit for bit
    assert np.array_equal(got.qxy, raw.qxy) and got.geometry == raw.geometry and got.labels == raw.labels
    assert 'counts, absorbers in' in X.provenance(m)
    m.change(background=tuple(BACKGROUND))                        # subtracted from the counts
    _settle(qapp, m)
    assert m.error is None and m.result.background
    assert recorder.exceptions == []


def test_settings_that_cannot_be_read_are_said(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    for kw, said in ((dict(qy_band=(0.5, 0.1)), 'qy cut'), (dict(qz_band=(1.0,)), 'qz cut'),
                     (dict(distance=-5.0), 'distance'), (dict(db_pos=(1.0,)), 'direct beam'),
                     (dict(background=(99,)), 'S# 99 is not in this file')):
        m.settings.update(X.DEFAULTS)
        m.change(**kw)
        _settle(qapp, m)
        assert isinstance(m.error, ValueError) and said in X.status_text(m), (kw, m.error)
    for text, ok in (('', None), ('650', 650.0)):
        assert X.parse_distance(text) == ok
    for bad in ('x', '0', '-3', 'inf'):
        with pytest.raises(ValueError):
            X.parse_distance(bad)
    assert X.parse_db_pos('') is None and X.parse_db_pos('97, 100') == (97.0, 100.0)
    for bad in ('97', '1, 2, 3', 'a, b', 'nan, 1'):
        with pytest.raises(ValueError):
            X.parse_db_pos(bad)
    assert recorder.exceptions == []


def test_the_result_is_saved_once_with_its_recipes(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    plain = Experiment(spec).gisaxs(list(SAMPLE))
    qy, qz = _bands(plain)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=qy, qz_band=qz)
    wb = workbook.Workbook(m.workbook_path())
    maps, cuts = wb.results('gisaxs map'), wb.results('gisaxs cut')
    assert len(maps) == 1 and len(cuts) == 2
    assert 'exp.gisaxs(' in maps[0]['recipe'] and all('exp.gisaxs_cut(' in c['recipe'] for c in cuts)
    n = len(wb.results('gisaxs map'))
    m.reduce()                                                     # the same series and settings: not saved again
    _settle(qapp, m)
    assert len(workbook.Workbook(m.workbook_path()).results('gisaxs map')) == n
    assert recorder.exceptions == []


def test_the_auto_save_of_a_reduction_is_small(qapp, recorder, tmp_path):
    """A reduction's auto-save writes the map as its recipe and summary, with no grid (the final review of #399 part 5,
    the GISAXS experiment of the experiment layout, measured 4 to 21 s and 6 MB per series with the grid, in the
    window's thread): the map's row holds no Maps or Data rows, and the workbook stays small. The save of the map and
    both cuts took 0.07 s on the synthetic set (before, 1.6 s for the map alone); the time is printed, not asserted,
    since a runner's speed varies: the size asserts are the check."""
    spec = _set(tmp_path)
    plain = Experiment(spec).gisaxs(list(SAMPLE))
    qy, qz = _bands(plain)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=qy, qz_band=qz)
    path = m.workbook_path()
    os.remove(path)                                                # the auto-save once more, timed
    m.saved_keys.clear()
    t = time.perf_counter()
    m.save(auto=True)
    took = time.perf_counter() - t
    wb = workbook.Workbook(path)
    (row,) = wb.results('gisaxs map')
    assert len(wb.results('gisaxs cut')) == 2
    assert len(row['settings']) < 4000 and row['settings'].count('map_summary') == 1
    assert not [r for r in wb.wb['Maps'].iter_rows(min_row=2, values_only=True) if r[0] == row['id']]
    assert os.path.getsize(path) < 100_000, os.path.getsize(path)  # the grid alone made it 570 kB
    print('the auto-save took %.2f s' % took)                      # said, not asserted: a runner's speed varies
    assert recorder.exceptions == []


# ---------------------------------------------------------------- the Background box

def test_the_dock_and_the_background_box_fill_scans_and_background_and_an_empty_one_subtracts_nothing(
        qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = X.GISAXSModel()
    m.open(spec, str(tmp_path / 'out'), [])
    page = _raw(qapp, m)
    box = page.background
    assert box.backgroundEdit.placeholderText() == 'none: nothing subtracted'
    entry = addendum.cached().entries['exp.background'].text      # the explanation moved to the Addendum (#647)
    assert 'nothing subtracted' in entry and 'background=None' in entry
    assert box.backgroundEdit.property('addendum') == 'exp.background'
    assert box.backgroundEdit.toolTip().endswith(addendumtip.SEP + addendum.pointer(
        addendum.cached().entries['exp.background'], addendum.cached()))
    m.select(list(SAMPLE))                                         # the sample scan on show, as the dock does
    m.reduce()
    _settle(qapp, m)
    _settle(qapp, page)
    assert m.scans == list(SAMPLE)
    assert m.error is None and m.result.background is None and m.settings['background'] is None
    assert 'background=None' in m.result.map.recipe and X.NO_BACKGROUND in page.provenance.text()
    _same_map(m.result.map, Experiment(spec).gisaxs(list(SAMPLE)))
    base.set_dock_selection(lambda: list(BACKGROUND))
    try:
        box.backgroundButton.click()                               # Background: the dock's scan 1, reduced again
    finally:
        base.set_dock_selection(lambda: [])
    _settle(qapp, m)
    assert m.scans == list(SAMPLE) and m.settings['background'] == tuple(BACKGROUND)
    assert box.backgroundEdit.text() == '1' and m.result.background == BG_POINTS
    assert 'background S# 1' in page.provenance.text()
    _same_map(m.result.map, Experiment(spec).gisaxs(list(SAMPLE), background=BG_POINTS))
    box.backgroundEdit.setText('')                                 # emptied: no background, nothing subtracted
    box.backgroundEdit.returnPressed.emit()
    _settle(qapp, m)
    assert m.settings['background'] is None and m.result.background is None
    _same_map(m.result.map, Experiment(spec).gisaxs(list(SAMPLE)))
    box.backgroundEdit.setFocus()
    box.backgroundEdit.setText('1, 4')                             # typed (4 has no frames: its list is empty)
    box.backgroundEdit.returnPressed.emit()
    _settle(qapp, m)
    assert m.settings['background'] == (1, 4) and box.backgroundEdit.text() == '1, 4'
    m.open(spec, str(tmp_path / 'out'), [])                        # another opening: no background, no bands
    assert m.settings['background'] is None and box.backgroundEdit.text() == ''
    page.close()
    assert recorder.exceptions == []


def test_a_routed_gisaxs_series_is_offered_and_chosen(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = X.GISAXSModel()
    m.open(spec, str(tmp_path / 'out'), [('S# 2', [2], 'gisaxs'), ('S# 1', [1], 'reflectivity')])
    assert [s['kind'] for s in m.series] == ['gisaxs']             # other kinds are not kept
    s0 = m.series[0]                                               # chosen, as the Data dock does
    m.select(s0['scans'], s0['label'])
    m.reduce()
    _settle(qapp, m)
    assert m.scans == [2] and m.error is None and m.result is not None
    assert recorder.exceptions == []


# ---------------------------------------------------------------- Raw data: the frame

def test_the_raw_page_shows_the_cores_frame_before_regridding(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    page = _raw(qapp, m)
    exp = Experiment(spec)
    want = exp.gisaxs(list(SAMPLE))
    g = want.geometry
    assert page.frame is not None and np.array_equal(page.frame.data.ravel(), want.pixel_data)
    ax = page.figF.axes[0]
    assert np.allclose(ax.images[0].get_extent(), (-0.5, g.ncols - 0.5, g.nrows - 0.5, -0.5))
    assert type(ax.images[0].norm).__name__ == 'LogNorm'           # log colour by default
    assert any(np.allclose(line.get_xdata(), [g.xcenter] * 2) for line in ax.lines)      # the direct beam
    assert any(np.allclose(line.get_ydata(), [g.ycenter] * 2) for line in ax.lines)
    assert 'ΣN/Σn of %d frames' % POINTS in page.geometry.text() and 'SPEC header' in page.geometry.text()
    assert page.frameCombo.count() == POINTS + 1 and page.frameCombo.itemText(1) == 'S# 2 · F# 0'
    am = page.figM.axes[0]
    frames = exp.frames(list(SAMPLE))
    assert np.array_equal(am.lines[0].get_ydata(), [f.monitor for f in frames])
    assert np.array_equal(page.figM.axes[1].lines[0].get_ydata(), [f.absorber for f in frames])
    # one frame: the core's frame of that one, not a slice of the sum
    page.frameCombo.setCurrentIndex(3)
    page.frame_chosen()
    _settle(qapp, page)
    one = exp.gisaxs(list(SAMPLE), points={2: [2]})
    assert np.array_equal(page.frame.data.ravel(), one.pixel_data) and page.frame.labels == ['S# 2_F# 2']
    assert 'Frame S# 2_F# 2' in page.geometry.text()
    assert not np.array_equal(page.frame.data.ravel(), want.pixel_data)
    page.close()
    assert recorder.exceptions == []


def test_the_raw_frame_follows_the_badges_background_and_geometry(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    exp = Experiment(spec)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    page = _raw(qapp, m)
    per_monc = page.frame
    # a background is subtracted before the regridding: the page shows the core's frame with it
    m.change(background=tuple(BACKGROUND))
    _settle(qapp, m)
    _settle(qapp, page)
    assert np.array_equal(page.frame.data.ravel(), exp.gisaxs(list(SAMPLE), background=BG_POINTS).pixel_data)
    assert not np.array_equal(page.frame.data.ravel(), per_monc.data.ravel())
    m.change(background=None)
    _settle(qapp, m)
    _settle(qapp, page)
    # a typed geometry: the direct beam marked where it was typed
    page.dbEdit.setText('60, 90')
    page.db_typed()
    page.distanceEdit.setText('600')
    page.distance_typed()
    page.pinholeCheck.setChecked(False)
    _settle(qapp, m)
    _settle(qapp, page)
    want = exp.gisaxs(list(SAMPLE), distance=600.0, db_pos=(60.0, 90.0), pinhole=False)
    assert page.frame.geometry == want.geometry and 'direct beam column 60.0, row 90.0 (typed)' in page.geometry.text()
    ax = page.figF.axes[0]
    assert any(np.allclose(line.get_xdata(), [60.0] * 2) for line in ax.lines)
    page.dbEdit.setText('97')                                      # unreadable: said, nothing changes
    page.db_typed()
    assert 'column, row' in page.status.text() and m.settings['db_pos'] == (60.0, 90.0)
    # the badges' counts with the absorbers in: the raw frame, what the old GUI's preference gave (2027-01-01)
    assert page.counts.text() == 'counts / Monc / gain, absorbers out'
    m.change(divide={'by': 'none', 'absorbers': False})
    _settle(qapp, m)
    _settle(qapp, page)
    raw = Experiment(spec).gisaxs(list(SAMPLE), distance=600.0, db_pos=(60.0, 90.0), pinhole=False, raw_counts=True)
    assert np.array_equal(page.frame.data.ravel(), raw.pixel_data) and page.counts.text() == 'counts, absorbers in'
    page.close()
    assert recorder.exceptions == []


def test_the_making_status_is_cleared_when_the_result_lands(qapp, recorder, tmp_path):
    """#639 (the bug report that a "Making …" status stayed after its run was over): the page's status reads the
    model, so it says what runs while it runs and nothing once the map is on show."""
    spec = _set(tmp_path)
    m = X.GISAXSModel()
    m.open(spec, str(tmp_path / 'out'), [])
    page = _raw(qapp, m)
    m.select(list(SAMPLE))
    assert m.reduce()
    assert 'Making the GISAXS map' in X.status_text(m)
    _settle(qapp, m)
    _settle(qapp, page)
    assert m.error is None and X.status_text(m) == '' and page.status.text() == ''
    page.close()
    assert recorder.exceptions == []


# ---------------------------------------------------------------- the window

def test_a_result_after_its_window_closed_is_dropped_quietly(qapp, recorder, tmp_path, monkeypatch):
    from PyQt5 import sip
    gate = threading.Event()
    real = X.gisaxs_job

    def held(exp, scans, st, progress=None, **kw):
        gate.wait(30)
        return real(exp, scans, st, progress, **kw)
    monkeypatch.setattr(X, 'gisaxs_job', held)
    spec = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    m = w.models['gisaxs']
    m.select(list(SAMPLE))
    assert m.reduce() and m.running
    p = m.job_progress
    w.close()
    assert p is not None and p.cancelled                           # closing stopped the run
    sip.delete(w)
    assert sip.isdeleted(m)
    gate.set()
    base.wait_workers()
    qapp.processEvents()
    assert recorder.exceptions == []
    path = workbook.path_for(spec, str(tmp_path / 'out'))
    assert not os.path.exists(path) or not workbook.Workbook(path).results('gisaxs map')


def test_a_raw_frame_after_its_window_closed_is_dropped_quietly(qapp, recorder, tmp_path, monkeypatch):
    """The Raw page's own worker (frame_job) landing after its window was closed and deleted: its slot is gone with
    the page, so nothing is drawn on a deleted canvas and nothing is raised."""
    from PyQt5 import sip
    gate, started = threading.Event(), threading.Event()
    real = X.frame_job
    landed = []

    def held(exp, scans, point, st, progress=None):
        started.set()
        gate.wait(30)
        out = real(exp, scans, point, st, progress=progress)
        landed.append(out)
        return out
    monkeypatch.setattr(X, 'frame_job', held)
    spec = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    m = w.models['gisaxs']
    m.auto_save = False
    w.goto('gisaxs', 'raw')
    raw = w.pages[('gisaxs', 'raw')]
    m.select(list(SAMPLE))                                         # the page on show reads the frame: held
    qapp.processEvents()
    assert started.wait(30) and raw.running
    drawn = []
    monkeypatch.setattr(X.RawPage, 'draw_all', lambda self: drawn.append(self))
    w.close()
    sip.delete(w)
    assert sip.isdeleted(raw) and sip.isdeleted(m)
    gate.set()
    base.wait_workers()
    qapp.processEvents()
    assert landed and landed[0] is not None                        # the read finished, after the window went
    assert drawn == []                                             # and was dropped: nothing drawn
    assert recorder.exceptions == []


def test_a_file_without_scans_opens_every_gisaxs_page_empty(qapp, recorder, tmp_path):
    spec = tmp_path / 'run'
    spec.write_text('#F run\n#E 1765000000\n#D Thu Dec 10 00:00:00 2026\n#S')   # no complete #S line
    w = _window(qapp, str(spec), str(tmp_path / 'out'))
    try:
        m = w.models['gisaxs']
        assert m.exp is not None and m.series == [] and m.scans == [] and m.result is None
        assert not m.ensure() and not m.reduce()
        for st in X.PAGES:
            w.goto('gisaxs', st)
            qapp.processEvents()
            assert w.pages[('gisaxs', st)].isVisible()
        assert X.status_text(m).startswith('Choose scans')
        raw = w.pages[('gisaxs', 'raw')]
        assert raw.frameCombo.count() == 1 and raw.frame is None
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_output_folder_is_never_beside_the_data(qapp, recorder, tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_LAYOUT_OUT', str(tmp_path / 'layout_out'))
    spec = _set(tmp_path)
    m = X.GISAXSModel()
    m.open(spec)
    assert os.path.dirname(os.path.abspath(m.workbook_path())) != os.path.dirname(os.path.abspath(spec))
    assert recorder.exceptions == []


def test_the_gisaxs_raw_page(qapp, recorder, tmp_path):
    from expgui import layout as L
    from expgui import window as W
    assert W.EXPERIMENT_MODULES['gisaxs'] == 'expgui.gisaxs'
    spec = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        assert 'GISAXS' in W.functional_names(w.modules)
        m = w.models['gisaxs']
        assert isinstance(m, X.GISAXSModel) and m.scans == []
        assert set(X.PAGES) == set(L.STAGE_IDS)                    # Task 6: Compare was the last mock stage
        raw = w.pages[('gisaxs', 'raw')]
        assert isinstance(raw, X.RawPage) and raw.objectName() == 'gisaxsRawPage'
        for st in L.STAGE_IDS:                                     # no mock page is left, and every one shows
            assert isinstance(w.pages[('gisaxs', st)], X.PAGES[st])
            w.goto('gisaxs', st)
            qapp.processEvents()
            assert w.pages[('gisaxs', st)].isVisible()
        w.goto('gisaxs', 'raw')
        _pick(w, SAMPLE)
        _settle(qapp, m)
        _settle(qapp, raw)
        assert m.scans == list(SAMPLE) and m.error is None and m.result is not None
        assert raw.frame is not None
        _same_map(m.result.map, Experiment(spec).gisaxs(list(SAMPLE)))
    finally:
        w.close()
    assert recorder.exceptions == []


# ---------------------------------------------------------------- Raw data: reads, errors and redraws

def test_the_sum_comes_from_the_result_and_one_frame_is_read_without_the_q_map(qapp, recorder, tmp_path, monkeypatch):
    """No second read for the sum of a series whose map is on show (the map holds the frame it was regridded from);
    one frame is read by Experiment.gisaxs_frame, which makes no q map (Experiment.gisaxs is not called)."""
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    reads, maps = [], []
    real_job, real_gisaxs = X.frame_job, Experiment.gisaxs
    monkeypatch.setattr(X, 'frame_job', lambda *a, **k: reads.append(a[2]) or real_job(*a, **k))
    monkeypatch.setattr(Experiment, 'gisaxs', lambda self, *a, **k: maps.append(1) or real_gisaxs(self, *a, **k))
    page = _raw(qapp, m)
    assert reads == [] and page.frame is not None                  # the sum: the result's frame, no read
    want = Experiment(spec).gisaxs_frame(list(SAMPLE))
    assert np.array_equal(page.frame.data, want.data) and np.array_equal(page.frame.error, want.error)
    page.frameCombo.setCurrentIndex(2)
    page.frame_chosen()
    _settle(qapp, page)
    assert reads == [(2, 1)] and maps == []                        # one frame read, no q map made for it
    assert np.array_equal(page.frame.data, Experiment(spec).gisaxs_frame(list(SAMPLE), points={2: [1]}).data)
    page.close()
    assert recorder.exceptions == []


def test_a_frame_error_is_read_again_once_the_setting_is_corrected(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    page = _raw(qapp, m)
    m.change(background=(999,))                                    # a scan not in the file: the frame cannot be made
    _settle(qapp, m)
    _settle(qapp, page)
    assert page.frame is None and page.frame_error is not None
    m.change(background=None)                                      # corrected: a frame is shown again
    _settle(qapp, m)
    _settle(qapp, page)
    assert page.frame is not None and page.frame_error is None
    assert np.array_equal(page.frame.data, Experiment(spec).gisaxs_frame(list(SAMPLE)).data)
    page.close()
    assert recorder.exceptions == []


def test_the_frame_is_redrawn_only_when_it_depends_on_what_changed(qapp, recorder, tmp_path, monkeypatch):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / "out"))
    page = _raw(qapp, m)
    draws = []
    real = X.RawPage.draw_frame
    monkeypatch.setattr(X.RawPage, 'draw_frame', lambda self: draws.append(1) or real(self))
    m.change(qy_band=(0.01, 0.02))                                 # a band: not what the frame depends on
    _settle(qapp, m)
    qapp.processEvents()
    assert draws == []
    page.log.setChecked(False)                                     # the log box is
    qapp.processEvents()
    assert len(draws) == 1
    page.close()
    assert recorder.exceptions == []




# ---------------------------------------------------------------- Reduce & fit (Task 4)

def _reduce_page(qapp, m):
    page = X.ReducePage(m)
    page.resize(1100, 1000)
    page.show()
    _settle(qapp, m)
    qapp.processEvents()
    return page


def _drag(canvas, ax, xy0, xy1, button=1, dbl=False):
    """Through matplotlib's own event path on ``ax``: a press at data point xy0, two moves and a release at xy1 (a
    drag); with xy1 None a press and a release at xy0 (a click; ``dbl``: the press of a double-click's second click)."""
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
    qapp_events()


def qapp_events():
    from PyQt5.QtWidgets import QApplication
    QApplication.processEvents()                                   # the deferred redraws (QTimer, 0 ms)


def _curve(ax):
    """(x, y) of the one curve V.points drew on ``ax``."""
    c = ax.containers[0]
    return np.asarray(c.lines[0].get_xdata(), float), np.asarray(c.lines[0].get_ydata(), float)


def _saved(m, kind):
    path = m.workbook_path()
    return workbook.Workbook(path).results(kind) if os.path.exists(path) else []


def _rounded(band):
    return (round(band[0], 4), round(band[1], 4))


def test_the_reduce_page_cards_equal_the_core(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    exp = Experiment(spec)
    plain = exp.gisaxs(list(SAMPLE))
    qy, qz = _bands(plain)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=qy, qz_band=qz)
    page = _reduce_page(qapp, m)
    for d, band, fig in (('H', qy, page.figs['H']), ('V', qz, page.figs['V'])):
        want = exp.gisaxs_cut(list(SAMPLE), d, band).data
        x, y = _curve(fig.axes[0])
        assert np.array_equal(x, want[:, 0]) and np.array_equal(y, want[:, 1])
    ax = page.figQ.axes[0]
    drawn = np.ma.getdata(ax.collections[0].get_array()).ravel()
    mask = np.ma.getmaskarray(ax.collections[0].get_array()).ravel()
    assert np.array_equal(drawn[~mask], plain.data.ravel()[plain.data.ravel() != gisaxsmod.FILL])
    assert 'qy cut, Qz' in page.provenance.text() and 'qz cut, Qxy' in page.provenance.text()
    assert page.edits['H'].text() == X.band_field_text(qy) and page.edits['V'].text() == X.band_field_text(qz)
    page.close()
    assert recorder.exceptions == []


def test_the_cut_names_are_reduce_and_fits_not_compares(qapp, recorder, tmp_path):
    """A cut card's title, its tooltip, its curve's label and the Dynamics band tooltip name one cut ('qy cut'), not
    Compare's panel titles ('qy cuts (against Qxy)'), which had shadowed them under the same module-level name."""
    from PyQt5.QtWidgets import QLabel
    assert X.CUT_NAME == {'H': 'qy cut', 'V': 'qz cut'}
    assert X.COMPARE_TITLE == {'H': 'qy cuts (against Qxy)', 'V': 'qz cuts (against Qz)'}
    spec = _set(tmp_path)
    plain = Experiment(spec).gisaxs(list(SAMPLE))
    qy, qz = _bands(plain)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=qy, qz_band=qz)
    page = _reduce_page(qapp, m)
    for d, name in (('H', 'qy cut'), ('V', 'qz cut')):
        card = page.cards[d]
        assert card.findChildren(QLabel)[0].text() == 'The %s' % name
        short = addendumtip.short_part(card.toolTip(), True)
        assert short.startswith('The %s ± its exact error' % name) and 'against' not in short
        assert card.property('addendum') == X.CUT_CARD_ENTRY[d]
        assert 'along %s' % ('Qxy' if d == 'H' else 'Qz') in addendum.cached().entries[X.CUT_CARD_ENTRY[d]].text
        assert page.figs[d].axes[0].containers[0].get_label() == name
    page.close()
    dyn = _dyn_page(qapp, m)
    for d, name in (('H', 'qy cut'), ('V', 'qz cut')):
        dyn.directionCombo.setCurrentIndex(dyn.directionCombo.findData(d))
        dyn.show_band()
        # the varying part (which cut) stays in the short text, the pointer follows (ruling M11)
        assert dyn.bandLabel.toolTip() == addendumtip.text(
            'The model\'s %s band, the one Reduce & fit types or drags.' % name, 'exp.gisaxs.track-band')
        assert dyn.bandLabel.property('addendum') == 'exp.gisaxs.track-band'
    dyn.close()
    assert recorder.exceptions == []


def test_a_dragged_band_and_a_typed_band_give_the_same_cut(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    plain = Experiment(spec).gisaxs(list(SAMPLE))
    qy, qz = (_rounded(b) for b in _bands(plain))
    m = _model(qapp, spec, str(tmp_path / 'out'))
    page = _reduce_page(qapp, m)
    ax = page.figQ.axes[0]
    xmid, zmid = float(np.median(plain.qxy[0, :])), float(np.median(plain.qz[:, 0]))
    assert page.target == 'H'
    _drag(page.canQ, ax, (xmid, qy[0]), (xmid, qy[1]))               # vertically: the qy cut's Qz band
    _settle(qapp, m)
    assert m.settings['qy_band'] == qy and m.settings['qz_band'] is None
    dragged = m.result.qy_cut.data.copy()
    assert page.edits['H'].text() == X.band_field_text(qy)           # the field follows the drag
    page.dragCombo.setCurrentIndex(1)                                # the qz cut: a Qxy band, dragged horizontally
    assert page.target == 'V'
    _drag(page.canQ, page.figQ.axes[0], (qz[0], zmid), (qz[1], zmid))
    _settle(qapp, m)
    assert m.settings['qz_band'] == qz and m.settings['qy_band'] == qy
    dragged_qz = m.result.qz_cut.data.copy()
    # typed: the same text gives the same settings and cuts
    typed = _model(qapp, spec, str(tmp_path / 'out2'))
    tp = _reduce_page(qapp, typed)
    tp.edits['H'].setText(page.edits['H'].text())
    tp.edits['H'].editingFinished.emit()
    _settle(qapp, typed)
    tp.edits['V'].setText(page.edits['V'].text())
    tp.edits['V'].editingFinished.emit()
    _settle(qapp, typed)
    assert typed.settings['qy_band'] == m.settings['qy_band'] and typed.settings['qz_band'] == m.settings['qz_band']
    assert np.array_equal(typed.result.qy_cut.data, dragged) and np.array_equal(typed.result.qz_cut.data, dragged_qz)
    assert np.array_equal(dragged, Experiment(spec).gisaxs_cut(list(SAMPLE), 'H', qy).data)
    _drag(page.canQ, page.figQ.axes[0], (qz[0] + 0.0001, zmid), None)  # a click: nothing changes
    _settle(qapp, m)
    assert m.settings['qz_band'] == qz
    page.close()
    tp.close()
    assert recorder.exceptions == []


def test_a_double_click_clears_a_band_and_its_card_says_how_to_set_one(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    plain = Experiment(spec).gisaxs(list(SAMPLE))
    qy, qz = _bands(plain)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=qy, qz_band=qz)
    page = _reduce_page(qapp, m)
    xmid, zmid = float(np.median(plain.qxy[0, :])), float(np.median(plain.qz[:, 0]))
    where = (xmid, zmid)
    _drag(page.canQ, page.figQ.axes[0], where, None, button=3, dbl=True)     # the right button: kept
    _settle(qapp, m)
    assert m.settings['qy_band'] == qy
    bar = page.canQ.toolbar
    bar.zoom()                                                               # the toolbar's zoom holds the mouse
    _drag(page.canQ, page.figQ.axes[0], where, None, dbl=True)
    _settle(qapp, m)
    bar.zoom()
    assert m.settings['qy_band'] == qy
    _drag(page.canQ, page.figQ.axes[0], where, None, dbl=True)               # a left double-click: the target's band
    _settle(qapp, m)
    assert m.settings['qy_band'] is None and m.settings['qz_band'] == qz and m.result.qy_cut is None
    assert page.edits['H'].text() == ''
    assert not page.figs['H'].axes[0].containers and 'No band' in page.figs['H'].axes[0].texts[0].get_text()
    assert 'drag' in page.figs['H'].axes[0].texts[0].get_text() and page.figs['V'].axes[0].containers
    assert m.error is None and [k for k, _it in m.items()] == ['gisaxs map', 'gisaxs cut']
    page.close()
    assert recorder.exceptions == []


def test_a_band_that_cannot_be_cut_is_said_on_its_card_not_raised(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    plain = Experiment(spec).gisaxs(list(SAMPLE))
    qy, _qz = _bands(plain)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=qy)
    page = _reduce_page(qapp, m)
    ed = page.edits['H']

    def card():
        return page.figs['H'].axes[0].texts[0].get_text()
    ed.setText('0.2, 0.1')                                                   # reversed: said, the setting stays
    ed.editingFinished.emit()
    _settle(qapp, m)
    assert 'empty' in card() and m.settings['qy_band'] == qy and ed.text() == '0.2, 0.1'
    ed.setText('0.2')
    ed.editingFinished.emit()
    assert 'low, high' in card() and m.settings['qy_band'] == qy
    q0 = float(plain.qz[10, 0])
    ed.setText('%.12g, %.12g' % (q0 + 1e-9, q0 + 2e-9))                      # holds no bin: the core's own text
    ed.editingFinished.emit()
    _settle(qapp, m)
    assert m.error is None and m.result.qy_cut is None
    assert 'no Qz bin lies in the band' in card() and str(m.result.qy_error) in card()
    ed.setText('')                                                           # empty: no band, how to set one
    ed.editingFinished.emit()
    _settle(qapp, m)
    assert m.settings['qy_band'] is None and 'No band' in card()
    for d in ('H', 'V'):
        assert '1/Å' in page.edits[d].toolTip() and page.edits[d].property('addendum') == X.BAND_ENTRY[d]
        assert 'sums' in addendum.cached().entries[X.BAND_ENTRY[d]].text
    page.close()
    assert recorder.exceptions == []


def test_the_geometry_group_and_the_waiting_card(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    page = _reduce_page(qapp, m)
    assert page.useSpec.isChecked() and not page.distanceEdit.isEnabled() and not page.dbEdit.isEnabled()
    pin = addendum.cached().entries['pilatus.pinhole'].text         # the words moved to the Addendum (#647)
    assert page.pinholeCheck.isChecked() and page.pinholeCheck.property('addendum') == 'pilatus.pinhole'
    # #682 (the owner's a2 of 2026-12-20, provisional): the pinhole distance above Det_Th 1° only, so a GISAXS map's
    # (Det_Th under 1°) takes the sample-detector distance; the entry says the choice is provisional
    assert 'Det_Th > 1 deg' in pin and 'under 1°' in pin and '(#682), provisionally' in pin
    assert 'every Det_Th' not in page.pinholeCheck.toolTip()
    page.useSpec.setChecked(False)
    assert page.distanceEdit.isEnabled() and page.dbEdit.isEnabled() and m.settings['distance'] is None
    page.distanceEdit.setText('600')
    page.distanceEdit.returnPressed.emit()
    _settle(qapp, m)
    page.dbEdit.setText('60, 90')
    page.dbEdit.returnPressed.emit()
    _settle(qapp, m)
    assert m.settings['distance'] == 600.0 and m.settings['db_pos'] == (60.0, 90.0)
    _same_map(m.result.map, Experiment(spec).gisaxs(list(SAMPLE), distance=600.0, db_pos=(60.0, 90.0)))
    page.pinholeCheck.setChecked(False)
    _settle(qapp, m)
    assert m.settings['pinhole'] is False and m.result.map.recipe.count('pinhole=False') == 1
    page.useSpec.setChecked(True)                                            # the header's values again
    _settle(qapp, m)
    assert m.settings['distance'] is None and m.settings['db_pos'] is None and not page.distanceEdit.isEnabled()
    card, lab = page.waiting, page.waitingLabel
    assert card.objectName() == 'gisaxsReduceWaitingCard' and card.title() == 'Waiting for a method'   # short
    for what in ('the Yoneda-band finder', 'the DWBA refraction correction', 'the beam-stop mask'):
        assert what in lab.text()
    assert len(lab.text()) < 120                                             # short on screen; the why in the tooltip
    why = addendum.cached().entries['exp.gisaxs.waiting'].text
    assert 'F104' in why and 'no method' in why and lab.toolTip() == card.toolTip()
    assert card.property('addendum') == lab.property('addendum') == 'exp.gisaxs.waiting'
    page.close()
    assert recorder.exceptions == []


def test_saved_once_per_settings_and_file(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    plain = Experiment(spec).gisaxs(list(SAMPLE))
    qy, qz = _bands(plain)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=qy, qz_band=qz)
    assert len(_saved(m, 'gisaxs map')) == 1 and len(_saved(m, 'gisaxs cut')) == 2
    m.reduce()                                                               # the same again: not saved again
    _settle(qapp, m)
    m.change(log=False)                                                      # display only: neither reduced nor saved
    _settle(qapp, m)
    assert len(_saved(m, 'gisaxs map')) == 1 and len(_saved(m, 'gisaxs cut')) == 2
    m.change(qz_band=None)                                                   # one cut fewer: the map and qy cut stand
    _settle(qapp, m)
    assert len(_saved(m, 'gisaxs map')) == 1 and len(_saved(m, 'gisaxs cut')) == 2
    m.change(pinhole=False)                                                  # another map and its cuts
    _settle(qapp, m)
    assert len(_saved(m, 'gisaxs map')) == 2 and len(_saved(m, 'gisaxs cut')) == 3
    m.change(pinhole=True, qz_band=qz)                                       # back: already saved
    _settle(qapp, m)
    assert len(_saved(m, 'gisaxs map')) == 2 and len(_saved(m, 'gisaxs cut')) == 3
    other = _set(tmp_path, 'other')                                          # another file: saved in its own workbook
    m.open(other, str(tmp_path / 'out2'), [])
    m.select(list(SAMPLE))
    m.settings.update(qy_band=qy)
    assert m.reduce()
    _settle(qapp, m)
    assert len(_saved(m, 'gisaxs map')) == 1 and len(_saved(m, 'gisaxs cut')) == 1
    page = _reduce_page(qapp, m)                                             # Save: the user's own copy, again
    page.saveButton.click()
    assert len(_saved(m, 'gisaxs map')) == 2 and len(_saved(m, 'gisaxs cut')) == 2
    assert 'saved' in page.provenance.text()
    page.close()
    assert recorder.exceptions == []


def test_exported_into_the_output_folder_never_beside_the_data(qapp, recorder, tmp_path, monkeypatch):
    spec = _set(tmp_path)
    out = str(tmp_path / 'out')
    plain = Experiment(spec).gisaxs(list(SAMPLE))
    qy, qz = _bands(plain)
    m = _model(qapp, spec, out, qy_band=qy, qz_band=qz)
    page = _reduce_page(qapp, m)
    beside = set(os.listdir(os.path.dirname(spec)))
    # the page's Export… went to File › Export… (#795), which calls export_to; the model's stem: the output folder
    stem = m.export_stem()
    assert os.path.dirname(stem) == out and page.has_export()
    paths = page.export_to(stem)
    names = sorted(p for p in os.listdir(out) if p.startswith(os.path.basename(stem)))
    assert sorted(os.path.basename(p) for p in paths) == names      # export_to returns what it wrote
    r = m.result
    want = sorted(os.path.basename(p) for p in
                  [stem + '_gisaxs.txt'] + r.qy_cut.save(stem + '_qy_') + r.qz_cut.save(stem + '_qz_'))
    assert names == want and len(names) == 3 and any('_qy_' in n for n in names) and any('_qz_' in n for n in names)
    assert set(os.listdir(os.path.dirname(spec))) == beside                  # nothing written beside the data
    assert 'Exported 3 files' in page.status.text()
    got = np.loadtxt(stem + '_gisaxs.txt')
    assert got.shape == (r.map.data.size, 4) and np.allclose(got[:, 2], r.map.data.ravel(), rtol=5.1e-5)
    cut = np.loadtxt([p for p in (os.path.join(out, n) for n in names) if '_qy_' in p][0])
    assert np.allclose(cut[:, 1], r.qy_cut.data[:, 1], rtol=5.1e-5)
    monkeypatch.setenv('LSS_READER_LAYOUT_OUT', str(tmp_path / 'layout_out'))
    m.out_dir = None                                                         # no folder set: the layout's own
    assert os.path.dirname(m.export_stem()) == base.default_out_dir(spec)
    empty = X.GISAXSModel()
    with pytest.raises(ValueError, match='open a SPEC file'):
        empty.export_stem()
    ep = X.ReducePage(empty)
    assert not ep.has_export()                                       # File › Export… does not list it
    with pytest.raises(ValueError, match='reduce first'):
        ep.export_to(str(tmp_path / 'none' / 'x'))
    assert ep.status.text().startswith('Not exported: reduce first') and not os.path.exists(str(tmp_path / 'none'))
    page.close()
    ep.close()
    assert recorder.exceptions == []


def test_a_settings_change_while_a_job_runs_reduces_once_more_afterwards(qapp, recorder, tmp_path, monkeypatch):
    gate = threading.Event()
    real = X.gisaxs_job
    calls = []

    def held(exp, scans, st, progress=None, **kw):
        calls.append(dict(st))
        if len(calls) == 1:
            gate.wait(30)
        return real(exp, scans, st, progress, **kw)
    monkeypatch.setattr(X, 'gisaxs_job', held)
    spec = _set(tmp_path)
    plain = Experiment(spec).gisaxs(list(SAMPLE))
    qy, qz = _bands(plain)
    m = X.GISAXSModel()
    m.open(spec, str(tmp_path / 'out'), [])
    page = _reduce_page(qapp, m)
    m.select(list(SAMPLE))
    assert m.reduce() and m.running
    page.edits['H'].setText(X.band_field_text(qy))
    page.edits['H'].editingFinished.emit()                                   # while it runs: queued
    page.edits['V'].setText(X.band_field_text(qz))
    page.edits['V'].editingFinished.emit()                                   # a second change: one more run, not two
    assert m.pending
    gate.set()
    _settle(qapp, m)
    assert len(calls) == 2 and calls[1]['qy_band'] == qy and calls[1]['qz_band'] == qz
    assert m.error is None and m.made_settings['qy_band'] == qy and m.result.qy_cut is not None
    assert np.array_equal(m.result.qz_cut.data, Experiment(spec).gisaxs_cut(list(SAMPLE), 'V', qz).data)
    assert len(_saved(m, 'gisaxs cut')) == 2                                 # only the last result is saved
    page.close()
    assert recorder.exceptions == []


def test_stop_leaves_the_previous_plots(qapp, recorder, tmp_path, monkeypatch):
    from lss_core import progress as progressmod
    spec = _set(tmp_path)
    plain = Experiment(spec).gisaxs(list(SAMPLE))
    qy, qz = _bands(plain)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=qy)
    page = _reduce_page(qapp, m)
    before, shown = _curve(page.figs['H'].axes[0]), m.result
    n = len(_saved(m, 'gisaxs cut'))
    gate = threading.Event()
    real = X.gisaxs_job

    def held(exp, scans, st, progress=None, **kw):
        gate.wait(30)
        return real(exp, scans, st, progress, **kw)
    monkeypatch.setattr(X, 'gisaxs_job', held)
    page.edits['V'].setText(X.band_field_text(qz))
    page.edits['V'].editingFinished.emit()                                   # reduces again: held
    qapp.processEvents()
    assert m.running and page.stopButton.isEnabled()
    page.stopButton.click()
    assert page.status.text() == X.STOPPING and not page.stopButton.isEnabled()
    gate.set()
    _settle(qapp, m)
    assert isinstance(m.error, progressmod.Cancelled) and page.status.text() == X.STOPPED
    assert m.result is shown and m.made_settings['qz_band'] is None          # the result on show stays
    after = _curve(page.figs['H'].axes[0])
    assert np.array_equal(after[0], before[0]) and np.array_equal(after[1], before[1])
    assert len(_saved(m, 'gisaxs cut')) == n                                 # nothing saved
    page.close()
    assert recorder.exceptions == []


def test_a_name_chosen_with_the_ending_is_not_doubled(qapp, recorder, tmp_path):
    assert base.export_stem('run_gisaxs.txt', ('_gisaxs.txt',)) == 'run' and base.export_stem('run.txt') == 'run'
    assert base.export_stem('run', ('_gisaxs.txt',)) == 'run'
    spec = _set(tmp_path)
    plain = Experiment(spec).gisaxs(list(SAMPLE))
    qy, _qz = _bands(plain)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=qy)
    out = tmp_path / 'out'
    for chosen in ('pick_gisaxs.txt', 'pick.txt', 'pick'):
        paths = m.export(str(out / chosen))
        names = sorted(os.path.basename(p) for p in paths)
        assert 'pick_gisaxs.txt' in names and not any('.txt_' in n for n in names), (chosen, names)
    assert recorder.exceptions == []


def test_a_name_chosen_with_the_summed_cut_ending_is_not_doubled(qapp, recorder, tmp_path):
    """The cuts of a series of several frames are written as summed cuts ('_sumcut.txt', GISAXSCut.save), so a name
    chosen from such a file loses that ending too, as on GIXOS: 'pick_sumcut.txt' gives 'pick_gisaxs.txt', never
    'pick_sumcut_gisaxs.txt'."""
    assert '_sumcut.txt' in X.EXPORT_ENDINGS
    assert X.EXPORT_ENDINGS.index('_sumcut.txt') < X.EXPORT_ENDINGS.index('_cut.txt')    # the longer one first
    assert base.export_stem('pick_sumcut.txt', X.EXPORT_ENDINGS) == 'pick'
    spec = _set(tmp_path)
    plain = Experiment(spec).gisaxs(list(SAMPLE))
    qy, qz = _bands(plain)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=qy, qz_band=qz)
    names = sorted(os.path.basename(p) for p in m.export(str(tmp_path / 'out' / 'pick_sumcut.txt')))
    assert 'pick_gisaxs.txt' in names, names
    assert [n for n in names if n.endswith('_sumcut.txt')], names                 # seven frames: summed cuts
    assert not any(n.startswith('pick_sumcut') for n in names), names
    assert recorder.exceptions == []


# ---------------------------------------------------------------- Dynamics (Task 5)
QY_BAND = (0.02, 0.1)               # a Qz band and a Qxy band that hold bins in every frame of scan 2's maps
QZ_BAND = (0.09, 0.16)
TRACK_ARRAYS = ('t', 'y', 'sigma', 'sigma_frame', 'shared', 'position', 'position_sigma')


def _dyn_page(qapp, m):
    page = X.DynamicsPage(m)
    page.resize(1000, 900)
    page.show()
    qapp.processEvents()
    return page


def _run(qapp, page):
    page.run()
    _settle(qapp, page)


def _tracks(m):
    return _saved(m, gisaxsmod.TRACK_KIND)


def _same_track(a, b):
    for name in TRACK_ARRAYS:
        assert np.array_equal(getattr(a, name), getattr(b, name), equal_nan=True), name
    assert a.band == b.band and a.direction == b.direction and a.time == b.time and a.recipe == b.recipe
    assert a.labels == b.labels and a.frames == b.frames


def test_dynamics_draws_the_cores_track_and_saves_it_once(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=QY_BAND, qz_band=QZ_BAND, background=tuple(BACKGROUND))
    marked = []
    m.savedOf.connect(lambda rid, scans: marked.append((rid, list(scans))))
    page = _dyn_page(qapp, m)
    assert page.objectName() == 'gisaxsDynamicsPage' and X.PAGES['dynamics'] is X.DynamicsPage
    assert page.timeCombo.currentData() == 'clock' and page.directionCombo.currentData() == 'H' and page.result is None
    assert 'Qz' in page.bandLabel.text() and '0.0200–0.1000' in page.bandLabel.text()
    _run(qapp, page)
    out = page.result
    assert out is not None and page.error is None and out.scans == list(SAMPLE)
    assert out.kw == dict(direction='H', band=QY_BAND, time='clock', background=tuple(BACKGROUND),
                          distance=None, db_pos=None, pinhole=True, divide=None)   # #921: the global normalisation
    want = Experiment(spec).gisaxs_track(list(SAMPLE), 'H', QY_BAND, background=BG_POINTS)   # the model's: the core's
    _same_track(out.track, want)
    top, bottom = page.fig.axes
    pts = top.containers[0]
    assert np.array_equal(pts.lines[0].get_ydata(), want.y) and np.array_equal(pts.lines[0].get_xdata(), want.t)
    assert np.array_equal(bottom.containers[0].lines[0].get_ydata(), want.position, equal_nan=True)
    assert 'no position for' in page.summary.toolTip()              # this background is taken off too hard to have one
    fitted = [ln.get_label() for ln in top.lines if ln.get_label() in want.compare.fits]
    assert fitted == [k for k, f in want.compare.fits.items() if f.ok] and fitted
    assert page.summary.text() == want.compare.summary('s')
    assert 'by the clock' in bottom.get_xlabel() and 'Qxy centroid' in bottom.get_ylabel()
    note = base.note_text(top)                                     # the state is a note on the graph, not a title
    assert 'background S# 1' in note and 'H 0.02:0.1' in note
    rows = _tracks(m)
    assert len(rows) == 1 and rows[0]['recipe'] == want.recipe and rows[0]['label'] == 'GISAXS track, H 0.02:0.1'
    assert page.status.text() == 'saved %s' % rows[0]['id'] and marked == [(str(rows[0]['id']), list(SAMPLE))]
    from lss_core import live
    call, again, used, _p = live.remake(rows[0]['recipe'], list(SAMPLE), Experiment(spec))   # remade: not stale
    kind, its = live.item_for(call, again, used)
    wb = workbook.Workbook(m.workbook_path())
    assert kind == 'other' and str(wb.find_content(workbook.content_key(kind, **its[0]))) == str(rows[0]['id'])
    assert [t['quantity'] for t in wb.trends(rows[0]['id'])][:1] == ['intensity']
    _run(qapp, page)                                                # the same again: not saved twice
    assert len(_tracks(m)) == 1 and len(marked) == 1
    page.timeCombo.setCurrentIndex(page.timeCombo.findData('exposure'))     # another time axis: the result goes
    assert page.result is None
    _run(qapp, page)
    assert page.result.track.time == 'exposure' and len(_tracks(m)) == 2
    assert 'under the beam' in page.fig.axes[1].get_xlabel()
    page.directionCombo.setCurrentIndex(page.directionCombo.findData('V'))   # the other cut: its band, its axis
    assert page.result is None and '0.0900–0.1600' in page.bandLabel.text() and 'Qxy' in page.bandLabel.text()
    _run(qapp, page)
    tr = page.result.track
    assert tr.direction == 'V' and tr.band == QZ_BAND and len(_tracks(m)) == 3
    assert 'Qz centroid' in page.fig.axes[1].get_ylabel()
    _same_track(tr, Experiment(spec).gisaxs_track(list(SAMPLE), 'V', QZ_BAND, time='exposure', background=BG_POINTS))
    m.change(qz_band=(0.1, 0.15))                                   # a band moved on Reduce & fit: the result goes
    _settle(qapp, m)
    assert page.result is None and '0.1000–0.1500' in page.bandLabel.text()
    _run(qapp, page)
    assert page.result.track.band == (0.1, 0.15) and len(_tracks(m)) == 4
    m.change(log=False)                                             # display only: the result stays
    _settle(qapp, m)
    assert page.result is not None
    other = _set(tmp_path, 'other')                                 # another file: saved into its own workbook
    m.open(other, str(tmp_path / 'out2'), [])
    m.select(list(SAMPLE))
    _settle(qapp, m)
    assert page.result is None
    m.change(qy_band=QY_BAND)
    _settle(qapp, m)
    page.directionCombo.setCurrentIndex(page.directionCombo.findData('H'))
    _run(qapp, page)
    assert page.result is not None and len(_tracks(m)) == 1 and m.workbook_path() != wb.path
    page.close()
    assert recorder.exceptions == []


def test_dynamics_exports_the_track_on_show_with_its_provenance(qapp, recorder, tmp_path):
    """#961 row 8: the track on show is written as a pair (_track.txt, its columns; _track_trends.txt, its trend
    models) and its provenance, which File › Export… writes beside, is the frames each map read and the background's
    part, each background frame once (Experiment.gisaxs_track). Before, the page wrote nothing and the track had no
    provenance."""
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=QY_BAND, qz_band=QZ_BAND, background=tuple(BACKGROUND))
    page = _dyn_page(qapp, m)
    assert not page.has_export()
    _run(qapp, page)
    tr = page.result.track
    assert page.has_export() and page.export_state() == '' and page.export_series() == base.series_label(SAMPLE)
    prov = page.export_provenance()
    assert prov is tr.provenance and prov.reduction == 'Experiment.gisaxs_track'
    own, bg = prov.parts
    assert [(r.scan, r.point) for r in own.rows] == tr.frames and own.reduction == 'Experiment.gisaxs_frame'
    assert [(r.scan, r.point) for r in bg.rows] == [(1, k) for k in BG_POINTS[1]] and bg.background_factor == 1.0
    paths = page.export_to(str(tmp_path / 'exported' / 'run'))
    assert [os.path.basename(p) for p in paths] == ['run_track.txt', 'run_track_trends.txt']
    want = np.column_stack([tr.t, tr.y, tr.sigma, tr.sigma_frame, tr.position, tr.position_sigma])
    np.testing.assert_allclose(np.loadtxt(paths[0]), want, rtol=1e-5)
    with open(paths[1], encoding='utf-8') as f:
        lines = f.read().splitlines()
    assert lines[1].split('\t')[:2] == ['model', 'k'] and len(lines) == 2 + len(tr.compare.table())
    page.timeCombo.setCurrentIndex(page.timeCombo.findData('exposure'))     # another time axis: the track goes
    assert not page.has_export()
    page.close()
    assert recorder.exceptions == []


def test_dynamics_takes_the_pages_error_model(qapp, recorder, tmp_path):
    """#961 batch B: the track takes the page's error model (the Errors pane), as the map does, and its recipe names
    it; a change of it drops the track drawn. Until then the track's keywords carried no model, so it took the
    default whatever the pane said."""
    from expgui.errors import model_of
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=QY_BAND, qz_band=QZ_BAND, errors='legacy')
    page = _dyn_page(qapp, m)
    _run(qapp, page)
    out = page.result
    assert out is not None and out.kw['errors'] == 'legacy'
    _same_track(out.track, Experiment(spec).gisaxs_track(list(SAMPLE), 'H', QY_BAND, errors=model_of(m.settings)))
    assert "errors='legacy'" in out.track.recipe
    m.change(errors=None)                                           # the pane back at its default: the track goes
    _settle(qapp, m)
    assert page.result is None
    page.close()
    assert recorder.exceptions == []


def test_dynamics_follows_the_series(qapp, recorder, tmp_path, monkeypatch):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=QY_BAND)
    page = _dyn_page(qapp, m)
    _run(qapp, page)
    assert page.result is not None and page.result.scans == list(SAMPLE)
    assert np.all(np.isfinite(page.result.track.position)) and 'no position for' not in page.summary.toolTip()
    tip = page.summary.toolTip()
    # the live notes stay in the tooltip, under the short sentence and its pointer (ruling M11)
    assert tip.startswith(addendumtip.text(X.SUMMARY_TIP, X.SUMMARY_KEY) + '\n\n')
    assert all(n in tip for n in page.result.track.notes)           # the run's notes
    m.select([1])                                                   # another series on show: the result drawn goes
    assert page.result is None and page.scans() == [1]
    assert page.summary.text() == '' and page.summary.toolTip() == addendumtip.text(X.SUMMARY_TIP, X.SUMMARY_KEY)  # and its notes too
    assert page.summary.property('addendum') == 'exp.gisaxs.track-summary'
    gate = threading.Event()
    real = X.track_job

    def slow(exp, scans, kw):
        gate.wait(30)
        return real(exp, scans, kw)
    monkeypatch.setattr(X, 'track_job', slow)
    page.run()                                                      # S# 1 runs, and the series changes meanwhile
    assert page.running
    m.select(list(SAMPLE))
    gate.set()
    _settle(qapp, page)
    assert page.result is None and 'S# 1 landed after another series or settings were put on show: saved' in \
        page.notice and page.status.text() == page.notice
    assert [r['scans'] for r in _tracks(m)] == ['2', '1']            # saved, with its own recipe, not drawn
    page.run()                                                      # run asked for while one runs: once after it
    page.run()
    assert page.pending
    _settle(qapp, page)
    assert page.result is not None and page.result.scans == list(SAMPLE) and not page.pending
    assert len(_tracks(m)) == 2                                     # S# 1-2 was saved already
    page.close()
    assert recorder.exceptions == []


def test_dynamics_says_how_to_set_a_band_and_what_cannot_be_run(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))                   # no band set: none is chosen
    page = _dyn_page(qapp, m)
    assert page.bandLabel.text().startswith('none set: set a Qz band on Reduce & fit')
    page.run()
    assert not page.running and page.status.text() == X.NO_TRACK_BAND['H'] and 'typed, or dragged' in page.status.text()
    assert _tracks(m) == []
    page.directionCombo.setCurrentIndex(page.directionCombo.findData('V'))
    page.run()
    assert page.status.text() == X.NO_TRACK_BAND['V'] and 'Qxy band' in page.status.text()
    m.change(qy_band=(10.0, 11.0))                                  # a band holding no bin: the job's error, said
    _settle(qapp, m)
    page.directionCombo.setCurrentIndex(page.directionCombo.findData('H'))
    _run(qapp, page)
    assert page.result is None and 'no Qz bin lies in the band' in page.status.text()
    empty = X.GISAXSModel()                                         # no file: said, not run
    p2 = X.DynamicsPage(empty)
    p2.run()
    assert not p2.running and p2.status.text() == X.DynamicsPage.CHOOSE
    p2.close()
    page.close()
    assert recorder.exceptions == []




def test_dynamics_tooltips_say_what_the_numbers_are(qapp, recorder, tmp_path):
    """Rule 9: the labels stay short, the why is in the tooltips: the card says what the position is and that it has no
    threshold, the band control says where the band comes from."""
    from PyQt5.QtWidgets import QFrame, QGroupBox
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    page = _dyn_page(qapp, m)
    book = addendum.cached().entries                               # the words moved to the Addendum (#647)
    card = book['exp.gisaxs.track-card'].text
    box = book['exp.gisaxs.track'].text
    assert page.findChild(QFrame, 'gisaxsDynamicsCard').property('addendum') == 'exp.gisaxs.track-card'
    assert next(g for g in page.findChildren(QGroupBox) if g.title() == 'Track').property('addendum') == \
        'exp.gisaxs.track'
    sums = 'lies in the band, both ends included'
    assert sums in card and sums in box and 'centroid' in card and 'no threshold' in card
    assert page.directionCombo.property('addendum') == 'exp.gisaxs.track-direction'
    assert 'Reduce & fit' in book['exp.gisaxs.track-direction'].text and \
        'none is chosen for you' in book['exp.gisaxs.track-direction'].text
    assert page.timeCombo.property('addendum') == 'burn.time'
    page.close()
    assert recorder.exceptions == []


# ---------------------------------------------------------------- Compare

def _compare_page(qapp, m):
    page = X.ComparePage(m)
    page.resize(1000, 900)
    page.show()
    qapp.processEvents()
    return page


def _two_qy_cuts_and_a_qz_cut(qapp, tmp_path):
    """Three saved cuts: two qy cuts (bands of the same width a little apart) and one qz cut."""
    spec = _set(tmp_path)
    plain = Experiment(spec).gisaxs(list(SAMPLE))
    qy, qz = _bands(plain)
    m = _model(qapp, spec, str(tmp_path / 'out'), qy_band=qy, qz_band=qz)
    wide = (qy[0], qy[1] + 0.5 * (qy[1] - qy[0]))
    m.change(qy_band=wide)                                                   # another qy cut, the qz cut stands
    _settle(qapp, m)
    return m


def test_compare_lists_the_saved_cuts_on_axes_by_direction(qapp, recorder, tmp_path):
    m = _two_qy_cuts_and_a_qz_cut(qapp, tmp_path)
    page = _compare_page(qapp, m)
    assert page.kind == 'gisaxs cut' and page.objectName() == 'gisaxsComparePage' and X.PAGES['compare'] is X.ComparePage
    assert len(page.entries) == 3 and len(page.ticked_ids()) == 3            # a qy and a qz cut both come ticked
    assert sorted(d for d in page.directions.values()) == ['H', 'H', 'V']
    assert all('qy cuts' in page.list.item(k).toolTip() or 'qz cuts' in page.list.item(k).toolTip()
               for k in range(page.list.count()))
    axes = page.figO.axes
    assert len(axes) == 4                                                    # two directions, each overlay + ratio
    qy_ax, qz_ax = axes[0], axes[2]
    assert len(qy_ax.containers) == 2 and len(qz_ax.containers) == 1
    assert axes[1].get_xlabel() == 'Qxy (1/Å)' and axes[3].get_xlabel() == 'Qz (1/Å)'
    assert qy_ax.get_ylabel() == 'I' and 'qy cuts' in qy_ax.get_title() and 'qz cuts' in qz_ax.get_title()
    page.close()
    assert recorder.exceptions == []


def test_compare_divides_cuts_of_one_direction_by_the_first_and_never_across(qapp, recorder, tmp_path):
    from lss_core import compare
    m = _two_qy_cuts_and_a_qz_cut(qapp, tmp_path)
    page = _compare_page(qapp, m)
    shown = page.shown()
    qy = [e for e in shown if page.directions[e.rid] == 'H']
    qz = [e for e in shown if page.directions[e.rid] == 'V']
    ratios = page.ratios()
    assert len(ratios) == 1 and page.not_ratioed == []                       # the lone qz cut has nothing to divide
    e, x, r, s = ratios[0]
    x2, r2, s2 = compare.linear_ratio(np.asarray(qy[0].data, float), np.asarray(qy[1].data, float))
    assert e.rid == qy[1].rid and len(x) and np.array_equal(x, x2) and np.array_equal(r, r2, equal_nan=True)
    assert np.array_equal(s, s2, equal_nan=True)
    assert e.rid not in {q.rid for q in qz}
    rax = page.figO.axes[1]
    assert len(rax.containers) == 1 and rax.get_ylabel() == 'ratio to %s' % qy[0].rid
    assert page.figO.axes[3].containers == []                                # no ratio for the lone qz cut
    page.ratioCheck.setChecked(False)
    qapp.processEvents()
    assert len(page.figO.axes) == 2 and page.figO.axes[0].get_xlabel() == 'Qxy (1/Å)'
    page.close()
    assert recorder.exceptions == []


def test_compare_each_direction_has_its_own_first(qapp, recorder, tmp_path):
    """Unticking the first qy cut moves the qy reference to the next one; the qz cut is unaffected."""
    m = _two_qy_cuts_and_a_qz_cut(qapp, tmp_path)
    page = _compare_page(qapp, m)
    first_qy = next(e for e in page.shown() if page.directions[e.rid] == 'H')
    for k in range(page.list.count()):
        if page.list.item(k).data(base.Qt.UserRole) == first_qy.rid:
            page.list.item(k).setCheckState(base.Qt.Unchecked)
    qapp.processEvents()
    assert len(page.shown()) == 2 and page.ratios() == []
    assert len(page.figO.axes[0].containers) == 1
    page.close()
    assert recorder.exceptions == []


def test_compare_reads_the_direction_from_odd_rows(qapp, recorder, tmp_path):
    """Direction from the settings, else the recipe, else the x column; a row that names none is listed under its own
    columns, drawn in a group of its own and never divided by a qy or qz cut."""
    m = _two_qy_cuts_and_a_qz_cut(qapp, tmp_path)
    wb = workbook.Workbook(m.workbook_path())
    data = np.column_stack([np.linspace(0, 1, 9), np.linspace(1, 2, 9), np.full(9, 0.1)])
    wb.add_result('gisaxs cut', [2], data, ['x', 'I', 'dI'], 'by recipe', settings=None,
                  recipe="gisaxs_cut = exp.gisaxs_cut([2], 'V', (0.1, 0.2))")
    wb.add_result('gisaxs cut', [2], data, ['Qxy', 'I', 'dI'], 'by column', settings='garbage')
    wb.add_result('gisaxs cut', [2], data, ['Pix', 'I', 'dI'], 'none', settings=[1, 2])
    wb.save()
    page = _compare_page(qapp, m)
    by = {e.label: page.directions[e.rid] for e in page.entries}
    assert by['by recipe'] == 'V' and by['by column'] == 'H' and by['none'] is None
    none = next(e for e in page.entries if e.label == 'none')
    assert page.columns[none.rid] == ('Pix', 'I') and none.rid not in page.ticked_ids()   # not the reference's columns
    for k in range(page.list.count()):
        page.list.item(k).setCheckState(base.Qt.Checked)
    assert len(page.shown()) == len(page.entries)
    page.draw()
    assert len(page.figO.axes) == 6                                          # H, V and the unnamed group
    assert none.rid not in {e.rid for e, *_ in page.ratios()}
    wb = workbook.Workbook(m.workbook_path())                                # a second unnamed cut with the same columns
    wb.add_result('gisaxs cut', [2], data * 2, ['Pix', 'I', 'dI'], 'none too', settings=[1, 2])
    wb.save()
    page.refresh()
    for k in range(page.list.count()):
        page.list.item(k).setCheckState(base.Qt.Checked)
    unnamed = {e.rid for e in page.entries if page.directions[e.rid] is None}
    assert len(unnamed) == 2 and page.columns[min(unnamed)] == page.columns[max(unnamed)]
    assert unnamed.isdisjoint({e.rid for e, *_ in page.ratios()})            # never divided, even by each other
    assert unnamed == {e.rid for e in page.not_ratioed} and 'no direction named' in page.note.text()
    page.close()
    assert recorder.exceptions == []


def test_compare_with_nothing_saved_says_so_and_follows_a_save(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = X.GISAXSModel()
    page = _compare_page(qapp, m)
    assert page.entries == [] and 'Open a SPEC file' in page.status.text()
    page.close()
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        wm = w.models['gisaxs']
        cp = w.pages[('gisaxs', 'compare')]
        assert isinstance(cp, X.ComparePage) and cp.entries == []
        plain = Experiment(spec).gisaxs(list(SAMPLE))
        qy, qz = _bands(plain)
        w.goto('gisaxs', 'raw')
        wm.settings.update(qy_band=qy, qz_band=qz)
        _pick(w, SAMPLE)
        _settle(qapp, wm)
        w.goto('gisaxs', 'compare')
        qapp.processEvents()
        assert cp.isVisible() and len(cp.entries) == 2 and len(cp.ticked_ids()) == 2
    finally:
        w.close()
    assert recorder.exceptions == []
