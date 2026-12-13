"""The experiment layout's GIXOS & diffuse experiment, functional (#399, part 4). Its pages (expgui/gixos.py) share one
model whose every number is an lss_core call: what a page shows must be what a script gets (Experiment.gioxs,
Experiment.cut with a background, Experiment.gioxs_frame). Input has no routing: the scans and the background are
chosen in the every-scan list, always shown here (ruling 1). Data: the synthetic GIXOS set of tests/test_gioxs_core.py
(tests/synthetic/gid_pinhole: Det_Th 0.3°, two sample scans and two taken with the sample lowered as the
background), made in tmp_path."""
import os
import threading
import time

import numpy as np
import pytest

from expgui import base
from expgui import gixos as X
from lss_core import gioxs as gioxsmod
from lss_core import live, workbook
from lss_core.experiment import Experiment
from test_gioxs_core import BACKGROUND, POINTS, SAMPLE, gixos_set

BG_POINTS = {3: list(range(POINTS))}       # the background scan's every frame, as the model takes it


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
    spec, _truth = gixos_set(tmp_path / name)
    return spec


def _model(qapp, spec, out, scans=SAMPLE, **settings):
    m = X.GIXOSModel()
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
    qapp.processEvents()                        # the deferred redraws (QTimer, 0 ms)
    return page


def _drag(canvas, ax, xy0, xy1, button=1, dbl=False):
    """Through matplotlib's own event path on ``ax`` (as tests/test_expgui_gid.py's): a press at data point xy0, two
    moves and a release at xy1 (a drag); with xy1 None a press and a release at xy0 (a click; ``dbl``: the press of a
    double-click's second click)."""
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


def _rows(box, scans):
    """Select the selector's rows of ``scans`` (only those), as one action."""
    lst = box.scanList
    lst.blockSignals(True)
    lst.clearSelection()
    for k in range(lst.count()):
        it = lst.item(k)
        it.setSelected(int(it.data(base.Qt.UserRole)) in scans)
    lst.blockSignals(False)


def _same_gioxs(a, b):
    assert a.band == b.band and a.names == b.names and a.aveframe == b.aveframe and a.avepoint == b.avepoint
    assert (a.background is None) == (b.background is None)
    if a.background is not None:
        assert np.array_equal(a.background, b.background)
    assert len(a.profiles) == len(b.profiles)
    for (la, da), (lb, db) in zip(a.profiles, b.profiles):
        assert la == lb and np.array_equal(da, db, equal_nan=True)


# ---------------------------------------------------------------- the model

def test_the_model_reduces_the_scans_and_equals_the_core(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), background=tuple(BACKGROUND))
    r = m.result
    exp = Experiment(spec)
    want = exp.gioxs(list(SAMPLE), background=BG_POINTS)            # the dialog's defaults: one group, 1 point
    _same_gioxs(r.gioxs, want)
    assert r.gioxs.band == (194.0 - 147 - 4, 194.0 - 147 + 4)     # the direct beam's column ± 4
    assert r.background == BG_POINTS and r.scans == list(SAMPLE) and r.cut_error is None
    assert r.cut_args == ('Pix V', r.gioxs.band, 'beta-alpha')    # the cut in the profiles' band, against β − α
    assert X.DEFAULTS['axes'] == 'beta-alpha' and 'against β − α' in X.provenance(m)
    cut = exp.cut(list(SAMPLE), 'Pix V', r.gioxs.band, axes='beta-alpha', summed=True, background=BG_POINTS)
    assert len(r.cut.cuts) == 1 and np.array_equal(r.cut.cuts[0], cut.cuts[0], equal_nan=True)
    assert r.key == X.out_key(m.exp, SAMPLE, m.made_settings) and r.key[0] == base.file_part(m.exp)
    _call, again, used, _pts = live.remake(r.gioxs_recipe, list(SAMPLE), Experiment(spec))
    assert used == list(SAMPLE)
    _same_gioxs(again, want)
    # other settings: a typed band, frames grouped, points averaged, a horizontal cut against Qxy
    m.change(band=(40.0, 50.0), aveframe=3, avepoint=3, direction='Pix H', cut_range='20:30', axes='Qxy')
    _settle(qapp, m)
    assert m.error is None, m.error
    r = m.result
    _same_gioxs(r.gioxs, exp.gioxs(list(SAMPLE), background=BG_POINTS, band=(40.0, 50.0), aveframe=3, avepoint=3))
    cut = exp.cut(list(SAMPLE), 'Pix H', (20.0, 30.0), axes='Qxy', summed=True, background=BG_POINTS)
    assert np.array_equal(r.cut.cuts[0], cut.cuts[0], equal_nan=True)
    assert 'band=(40.0, 50.0), aveframe=3, avepoint=3' in r.gioxs_recipe
    assert m.items() == []                                         # nothing saved yet: Save is Task 4's
    assert recorder.exceptions == []


def test_settings_that_cannot_be_read_are_said(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    for kw, said in ((dict(direction='Q H'), 'Direction'), (dict(axes='Pixels'), 'Axis'),
                     (dict(axes='Qxy'), 'horizontal cuts'), (dict(direction='Pix H'), 'vertical cuts'),
                     (dict(direction='Pix H', axes='Qxy'), 'type the rows'),
                     (dict(direction='Pix H', axes='Qxy', cut_range='a:b'), 'lo:hi'),
                     (dict(avepoint=0), 'Average points'), (dict(background=(99,)), 'S# 99 is not in this file')):
        m.settings.update(X.DEFAULTS)
        m.change(**kw)
        _settle(qapp, m)
        assert isinstance(m.error, ValueError) and said in X.status_text(m), (kw, m.error)
    assert recorder.exceptions == []


# ---------------------------------------------------------------- Input: the selector and the Background field

def test_the_selector_fills_scans_and_background_and_an_empty_one_subtracts_nothing(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = X.GIXOSModel()
    m.open(spec, str(tmp_path / 'out'), [])
    page = _raw(qapp, m)
    box = page.series
    assert box.combo.isHidden() and box.kinds == ()                # no routing: no Series row
    assert box.backgroundEdit.placeholderText() == 'none: nothing subtracted'
    assert 'nothing subtracted' in box.backgroundEdit.toolTip() and 'background=None' in box.backgroundEdit.toolTip()
    assert [box.scanList.item(k).data(base.Qt.UserRole) for k in range(box.scanList.count())] == [1, 2, 3, 4]
    _rows(box, SAMPLE)
    box.useButton.click()                                          # Scans: the sample scans on show, reduced
    _settle(qapp, m)
    assert m.scans == list(SAMPLE) and box.scansEdit.text() == '1, 2'
    assert m.error is None and m.result.background is None and m.settings['background'] is None
    assert 'background=None' in m.result.gioxs_recipe
    assert X.NO_BACKGROUND in page.provenance.text()
    _rows(box, BACKGROUND)
    box.backgroundButton.click()                                   # Background: the lowered scan, reduced again
    _settle(qapp, m)
    assert m.scans == list(SAMPLE) and m.settings['background'] == tuple(BACKGROUND)
    assert box.backgroundEdit.text() == '3' and m.result.background == BG_POINTS
    assert 'background S# 3' in page.provenance.text()
    _same_gioxs(m.result.gioxs, Experiment(spec).gioxs(list(SAMPLE), background=BG_POINTS))
    box.backgroundEdit.setText('')                                 # emptied: no background, nothing subtracted
    box.backgroundEdit.returnPressed.emit()
    _settle(qapp, m)
    assert m.settings['background'] is None and m.result.background is None
    _same_gioxs(m.result.gioxs, Experiment(spec).gioxs(list(SAMPLE)))
    box.backgroundEdit.setFocus()
    box.backgroundEdit.setText('3-4')                              # typed
    box.backgroundEdit.returnPressed.emit()
    _settle(qapp, m)
    assert m.settings['background'] == (3, 4) and sorted(m.result.background) == [3, 4]
    assert box.backgroundEdit.text() == '3, 4'                     # put back in normal form, as the model holds it
    box.backgroundEdit.setText('4,3,4')
    box.backgroundEdit.returnPressed.emit()
    _settle(qapp, m)
    assert m.settings['background'] == (3, 4) and box.backgroundEdit.text() == '3, 4'
    m.open(spec, str(tmp_path / 'out'), [])                        # another opening: no background, no band
    assert m.settings['background'] is None and box.backgroundEdit.text() == ''
    page.close()
    assert recorder.exceptions == []


def test_the_selector_is_always_shown_for_gixos(qapp, recorder, tmp_path):
    """The every-scan list is shown for GIXOS whatever View > Every scan in Input says (the owner, 2026-12-12); the
    preference still governs the other experiments."""
    from lss_core import preferences
    from expgui.window import ExperimentWindow
    assert not base.scan_selector_shown()                          # off on fresh preferences
    w = ExperimentWindow(None, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.show()
    qapp.processEvents()
    try:
        gx, gd = w.pages[('gixos', 'raw')].series, w.pages[('gid', 'raw')].series
        parts = (gx.scanList, gx.useButton, gx.backgroundButton)
        assert all(p.isVisibleTo(gx) for p in parts) and gx.backgroundEdit.isVisibleTo(gx)
        assert not gd.scanList.isVisibleTo(gd)
        for on in (True, False):
            w.scanSelectorAction.setChecked(on)
            qapp.processEvents()
            assert all(p.isVisibleTo(gx) for p in parts)
            assert gd.scanList.isVisibleTo(gd) == on
        assert preferences.load()[base.SCAN_SELECTOR_PREF] is False
        assert 'GIXOS' in w.scanSelectorAction.toolTip()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_other_experiments_keep_their_input_box(qapp, recorder):
    """The new SeriesBox arguments default off: no Background field, and the selector follows the preference."""
    m = base.ExperimentModel()
    m.KINDS = ('alignment',)
    box = base.SeriesBox(m, ('alignment',), 'align', selector=True)
    assert box.backgroundEdit is None and box.backgroundButton is None and not box.selector_always
    assert box.combo.objectName() == 'alignSeriesComboBox_alignment' and not box.combo.isHidden()
    assert box.scansEdit.objectName() == 'alignScansLineEdit_alignment'
    assert not box.scanList.isVisibleTo(box)                       # the preference: off
    assert recorder.exceptions == []


# ---------------------------------------------------------------- Raw data: the frame and the band

def test_the_raw_page_shows_the_cores_mean_frame(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    page = _raw(qapp, m)
    fv = page.frame
    want = Experiment(spec).gioxs_frame(list(SAMPLE))
    assert fv is not None and np.array_equal(fv.image, want.image) and fv.beam == want.beam
    assert len(fv.frames) == POINTS * len(SAMPLE)
    ax = page.figF.axes[0]
    assert np.allclose(ax.images[0].get_extent(), (-0.5, 194.5, 486.5, -0.5))
    assert type(ax.images[0].norm).__name__ == 'LogNorm'           # log colour by default
    assert any(np.allclose(line.get_xdata(), [fv.beam[0]] * 2) for line in ax.lines)    # the direct beam's column
    assert 'direct beam column 47.0' in page.geometry.text() and 'the direct beam ± 4' in page.geometry.text()
    assert page.selector is not None and not page.selector.get_visible()     # the default band: hidden
    am = page.figM.axes[0]
    assert np.array_equal(am.lines[0].get_ydata(), [f.monitor for f in fv.frames])     # Monc per frame
    page.log.setChecked(False)
    _settle(qapp, m)
    qapp.processEvents()
    assert m.settings['log'] is False and page.figF.axes[0].images[0].norm.__class__.__name__ == 'Normalize'
    page.close()
    assert recorder.exceptions == []


def test_a_band_dragged_on_the_frame_sets_the_band_and_reduces_again(qapp, recorder, tmp_path, monkeypatch):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), background=tuple(BACKGROUND))
    page = _raw(qapp, m)
    calls = []
    real = m.exp.gioxs

    def counted(*a, **k):
        calls.append(k.get('band'))
        return real(*a, **k)
    monkeypatch.setattr(m.exp, 'gioxs', counted)
    ax = page.figF.axes[0]
    _drag(page.canF, ax, (29.7, 200.0), (40.3, 260.0))             # across the frame: columns 30 to 40
    _settle(qapp, m)
    qapp.processEvents()
    assert m.settings['band'] == (30.0, 40.0) and calls == [(30.0, 40.0)]
    assert m.error is None and m.result.gioxs.band == (30.0, 40.0)
    _same_gioxs(m.result.gioxs, Experiment(spec).gioxs(list(SAMPLE), background=BG_POINTS, band=(30.0, 40.0)))
    assert m.result.cut_args[1] == (30.0, 40.0)                    # the cut sums the same columns
    assert page.selector.get_visible() and page.selector.extents == (29.5, 40.5)
    assert 'dragged' in page.geometry.text() and 'columns 30–40' in page.geometry.text()
    _drag(page.canF, page.figF.axes[0], (35.0, 250.0), None)       # a click inside: nothing changes
    _settle(qapp, m)
    qapp.processEvents()
    assert m.settings['band'] == (30.0, 40.0) and len(calls) == 1
    assert page.selector.get_visible() and page.selector.extents == (29.5, 40.5)
    page.span_selected(179.7, 230.0)                               # past the frame's edge: kept on it
    _settle(qapp, m)
    qapp.processEvents()
    assert m.settings['band'] == (180.0, 194.0) and m.result.gioxs.band == (180.0, 194.0)
    for ends, want in (((30.5, 33.5), (31.0, 33.0)),          # ends on column edges: the columns between
                       ((32.0, 34.0), (32.0, 34.0)),
                       ((31.0, 33.0), (31.0, 33.0)),          # ends on odd column centres: those columns are in
                       ((-3.0, 1.0), (0.0, 1.0))):            # past the first column: from column 0
        page.span_selected(*ends)
        _settle(qapp, m)
        qapp.processEvents()
        assert m.settings['band'] == want and m.result.gioxs.band == want, ends
    page.close()
    assert recorder.exceptions == []


def test_a_double_click_clears_the_band(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), band=(30.0, 40.0))
    page = _raw(qapp, m)
    assert page.selector.get_visible()
    _drag(page.canF, page.figF.axes[0], (100.0, 250.0), None, button=3, dbl=True)    # the right button: kept
    _settle(qapp, m)
    qapp.processEvents()
    assert m.settings['band'] == (30.0, 40.0)
    bar = page.canF.toolbar
    bar.zoom()                                                     # the toolbar's zoom holds the mouse: kept
    _drag(page.canF, page.figF.axes[0], (100.0, 250.0), None, dbl=True)
    _settle(qapp, m)
    bar.zoom()
    assert m.settings['band'] == (30.0, 40.0)
    _drag(page.canF, page.figF.axes[0], (100.0, 250.0), None, dbl=True)            # a left double-click
    _settle(qapp, m)
    qapp.processEvents()
    assert m.settings['band'] is None and m.result.gioxs.band == (43.0, 51.0)      # the direct beam ± 4 again
    assert not page.selector.get_visible() and 'the direct beam ± 4' in page.geometry.text()

    def listening():
        return len(page.canF.callbacks.callbacks.get('button_press_event', {}))
    n = listening()
    m.change(log=False)
    m.change(log=True)
    qapp.processEvents()
    assert listening() == n                                        # one selector per drawing, not one more each
    page.close()
    assert recorder.exceptions == []


def test_the_raw_page_follows_the_series(qapp, recorder, tmp_path, monkeypatch):
    gate = threading.Event()
    real = X.frame_job

    def held(exp, scans):
        if len(scans) == 2:
            gate.wait(30)
        return real(exp, scans)
    monkeypatch.setattr(X, 'frame_job', held)
    spec = _set(tmp_path)
    m = X.GIXOSModel()
    m.open(spec, str(tmp_path / 'out'), [])
    m.auto_save = False
    page = X.RawPage(m)
    page.show()
    m.select(list(SAMPLE))                                         # both scans: held
    qapp.processEvents()
    assert page.running
    m.select([SAMPLE[0]])                                          # another series meanwhile: read once the first lands
    gate.set()
    _settle(qapp, page)
    assert page.frame is not None and {f.scan for f in page.frame.frames} == {SAMPLE[0]}
    page.close()
    assert recorder.exceptions == []


# ---------------------------------------------------------------- the window

def test_a_result_after_its_window_closed_is_dropped_quietly(qapp, recorder, tmp_path, monkeypatch):
    from PyQt5 import sip
    gate = threading.Event()
    real = X.gixos_job

    def held(exp, scans, st, progress=None, **kw):
        gate.wait(30)
        return real(exp, scans, st, progress, **kw)
    monkeypatch.setattr(X, 'gixos_job', held)
    spec = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    m = w.models['gixos']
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
    assert not os.path.exists(path) or not workbook.Workbook(path).results('gioxs')


def test_a_raw_frame_after_its_window_closed_is_dropped_quietly(qapp, recorder, tmp_path, monkeypatch):
    """The Raw page's own worker (frame_job) landing after its window was closed and deleted: its slot is gone with
    the page, so nothing is drawn on a deleted canvas and nothing is raised."""
    from PyQt5 import sip
    gate, started = threading.Event(), threading.Event()
    real = X.frame_job
    landed = []

    def held(exp, scans):
        started.set()
        gate.wait(30)
        out = real(exp, scans)
        landed.append(out)
        return out
    monkeypatch.setattr(X, 'frame_job', held)
    spec = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    m = w.models['gixos']
    m.auto_save = False
    w.goto('gixos', 'raw')
    raw = w.pages[('gixos', 'raw')]
    m.select(list(SAMPLE))                                         # the page on show reads the frames: held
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


def test_a_file_without_scans_opens_every_gixos_page_empty(qapp, recorder, tmp_path):
    spec = tmp_path / 'run'
    spec.write_text('#F run\n#E 1765000000\n#D Thu Dec 10 00:00:00 2026\n#S')   # no complete #S line
    w = _window(qapp, str(spec), str(tmp_path / 'out'))
    try:
        m = w.models['gixos']
        assert m.exp is not None and m.series == [] and m.scans == [] and m.result is None
        assert not m.ensure() and not m.reduce()
        for st in X.PAGES:
            w.goto('gixos', st)
            qapp.processEvents()
            assert w.pages[('gixos', st)].isVisible()
        assert X.status_text(m).startswith('Choose scans')
        assert w.pages[('gixos', 'raw')].series.scanList.count() == 0
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_output_folder_is_never_beside_the_data(qapp, recorder, tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_LAYOUT_OUT', str(tmp_path / 'layout_out'))
    spec = _set(tmp_path)
    m = X.GIXOSModel()
    m.open(spec)
    assert os.path.dirname(os.path.abspath(m.workbook_path())) != os.path.dirname(os.path.abspath(spec))
    assert recorder.exceptions == []


@pytest.mark.parametrize('hierarchy', ['experiment', 'stage'])
def test_every_gixos_page_in_both_hierarchies(qapp, recorder, tmp_path, hierarchy):
    from expgui import layout as L
    from expgui import window as W
    assert W.EXPERIMENT_MODULES['gixos'] == 'expgui.gixos'
    spec = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'), hierarchy)
    try:
        assert 'GIXOS & diffuse' in W.functional_names(w.modules)
        m = w.models['gixos']
        assert isinstance(m, X.GIXOSModel) and m.series == [] and m.scans == []      # no routing, nothing on show
        for st in L.STAGE_IDS:                                     # the stages it has; the others mock (Task 6)
            page = w.pages[('gixos', st)]
            if st in X.PAGES:
                assert isinstance(page, X.PAGES[st]) and page.objectName() == 'gixos%sPage' % st.capitalize()
            else:
                assert isinstance(page, W.Page)
            w.goto('gixos', st)
            qapp.processEvents()
            assert page.isVisible()
        w.goto('gixos', 'raw')
        raw = w.pages[('gixos', 'raw')]
        _rows(raw.series, SAMPLE)
        raw.series.useButton.click()
        _settle(qapp, m)
        _settle(qapp, raw)
        assert m.scans == list(SAMPLE) and m.error is None and m.result is not None
        assert raw.frame is not None and len(raw.frame.frames) == POINTS * len(SAMPLE)
        _same_gioxs(m.result.gioxs, Experiment(spec).gioxs(list(SAMPLE)))
        assert gioxsmod.default_band(raw.frame.beam) == m.result.gioxs.band
    finally:
        w.close()
    assert recorder.exceptions == []
