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
from lss_core import addendum
from lss_core import gioxs as gioxsmod
from lss_core import live, workbook
from lss_core.experiment import Experiment
from views import addendumtip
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


def _pick(w, scans):
    """``scans`` selected in the window's Data dock and sent, as the list does once a selection settles (the dock is
    the one selector since the owner's "Dock only, wider", 2026-12-23)."""
    w.scanList.show_selection(scans)
    w.scans_chosen(w.scanList.selected_scans())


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
    for kw in ('absfac=None', 'monitor_gain=True', 'per_photon=False', 'db_pos=None'):      # every keyword named
        assert kw in r.gioxs_recipe, kw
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
    kinds = [k for k, _it in m.items()]                            # one profile per group (3, 3, 2 frames) + the cut
    assert kinds == ['gioxs'] * 3 + [X.CUT_KIND] and "'Pix H', (20.0, 30.0), axes='Qxy'" in r.cut_recipe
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

def test_the_scans_and_the_background_box_and_an_empty_one_subtracts_nothing(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = X.GIXOSModel()
    m.open(spec, str(tmp_path / 'out'), [])
    page = _raw(qapp, m)
    box = page.background
    assert box.backgroundEdit.placeholderText() == 'none: nothing subtracted'
    entry = addendum.cached().entries['exp.background'].text      # the explanation moved to the Addendum (#647)
    assert 'nothing subtracted' in entry and 'background=None' in entry
    assert box.backgroundEdit.property('addendum') == 'exp.background'
    m.select(list(SAMPLE))                                         # the sample scans on show, as the dock does
    m.reduce()
    _settle(qapp, m)
    assert m.scans == list(SAMPLE)
    assert m.error is None and m.result.background is None and m.settings['background'] is None
    assert 'background=None' in m.result.gioxs_recipe
    assert X.NO_BACKGROUND in page.provenance.text()
    base.set_dock_selection(lambda: list(BACKGROUND))
    try:
        box.backgroundButton.click()                           # Background: the dock's lowered scan, reduced again
    finally:
        base.set_dock_selection(lambda: [])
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


def test_gixos_takes_the_scans_picked_in_the_dock_whatever_series_they_are_in(qapp, recorder, tmp_path):
    """GIXOS has no routed series, so the scans selected in the Data dock while a GIXOS page is on show go to GIXOS,
    even those another experiment's series holds (they would otherwise be routed there); its page has no Input box,
    only the Background box (the owner, 2026-12-23: "Dock only, wider")."""
    from PyQt5.QtWidgets import QWidget
    spec = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        w.goto('gixos', 'raw')
        qapp.processEvents()
        raw = w.pages[('gixos', 'raw')]
        for gone in ('gixosScansLineEdit', 'gixosScanSelector', 'gixosUseSelectedButton'):
            assert raw.findChild(QWidget, gone) is None, gone
        assert raw.background.isVisibleTo(raw)
        w.series_of = lambda scans: dict(exp='reflectivity', stage='reduce', label='a series', scans=list(scans))
        _pick(w, list(SAMPLE))                                     # routed elsewhere, yet GIXOS is on show
        _settle(qapp, w.models['gixos'])
        assert w.cell_shown()[0] == 'gixos' and w.models['gixos'].scans == list(SAMPLE)
    finally:
        w.close()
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

    def held(exp, scans, *a):          # (the global normalisation passes on, #921)
        if len(scans) == 2:
            gate.wait(30)
        return real(exp, scans, *a)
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

    def held(exp, scans, *a):          # (the global normalisation passes on, #921)
        started.set()
        gate.wait(30)
        out = real(exp, scans, *a)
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


def test_every_gixos_page(qapp, recorder, tmp_path):
    from expgui import layout as L
    from expgui import window as W
    assert W.EXPERIMENT_MODULES['gixos'] == 'expgui.gixos'
    spec = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        assert 'GIXOS & diffuse' in W.functional_names(w.modules)
        m = w.models['gixos']
        assert isinstance(m, X.GIXOSModel) and m.series == [] and m.scans == []      # no routing, nothing on show
        assert set(X.PAGES) == set(L.STAGE_IDS)                    # Task 6: Compare was the last mock stage
        for st in L.STAGE_IDS:
            page = w.pages[('gixos', st)]
            assert isinstance(page, X.PAGES[st]) and page.objectName() == 'gixos%sPage' % st.capitalize()
            w.goto('gixos', st)
            qapp.processEvents()
            assert page.isVisible()
        w.goto('gixos', 'raw')
        raw = w.pages[('gixos', 'raw')]
        _pick(w, SAMPLE)
        _settle(qapp, m)
        _settle(qapp, raw)
        assert m.scans == list(SAMPLE) and m.error is None and m.result is not None
        assert raw.frame is not None and len(raw.frame.frames) == POINTS * len(SAMPLE)
        _same_gioxs(m.result.gioxs, Experiment(spec).gioxs(list(SAMPLE)))
        assert gioxsmod.default_band(raw.frame.beam) == m.result.gioxs.band
    finally:
        w.close()
    assert recorder.exceptions == []


# ---------------------------------------------------------------- Reduce & fit

def _reduce_page(qapp, m):
    page = X.ReducePage(m)
    page.resize(1000, 1000)
    page.show()
    _settle(qapp, m)
    qapp.processEvents()
    return page


def _drawn(ax):
    """(label, x, y) of each curve V.points drew on ``ax`` (its ErrorbarContainers), in the order drawn."""
    return [(c.get_label(), np.asarray(c.lines[0].get_xdata(), float), np.asarray(c.lines[0].get_ydata(), float))
            for c in ax.containers]


def _saved(m, kind):
    path = m.workbook_path()
    return workbook.Workbook(path).results(kind) if os.path.exists(path) else []


def test_the_reduce_page_cards_equal_the_core(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), background=tuple(BACKGROUND))
    page = _reduce_page(qapp, m)
    exp = Experiment(spec)
    want = exp.gioxs(list(SAMPLE), background=BG_POINTS)
    ag = page.figG.axes[0]
    drawn = _drawn(ag)
    assert [d[0] for d in drawn] == [lab for lab, _d in want.profiles] + ['background']
    assert drawn[0][0].startswith('F #')                           # labelled as the window's legend
    for (_l, x, y), (_lab, d) in zip(drawn, want.profiles):
        assert np.array_equal(x, d[:, 0]) and np.array_equal(y, d[:, 1], equal_nan=True)
    assert np.array_equal(drawn[-1][2], want.background[:, 1], equal_nan=True)     # the background's profile
    assert ag.get_yscale() == 'log' and 'Qz' in ag.get_xlabel()
    ac = page.figC.axes[0]
    cut = exp.cut(list(SAMPLE), 'Pix V', want.band, axes='beta-alpha', summed=True, background=BG_POINTS)
    (_l, x, y), = _drawn(ac)
    assert np.array_equal(x, cut.cuts[0][:, 0]) and np.array_equal(y, cut.cuts[0][:, 1], equal_nan=True)
    assert ac.get_xlabel().startswith('β − α') and 'columns 43–51' in ac.get_ylabel()
    # the controls: Average frames, Average points, Direction (the axis follows it), Range
    assert page.aveFrameEdit.text() == '' and page.avePointSpin.value() == 1
    assert [page.axisCombo.itemData(k) for k in range(page.axisCombo.count())] == ['beta', 'beta-alpha', 'Qz']
    assert page.axisCombo.currentData() == 'beta-alpha' and not page.rangeEdit.isEnabled()
    page.aveFrameEdit.setText('3')
    page.aveFrameEdit.editingFinished.emit()
    page.avePointSpin.setValue(2)
    _settle(qapp, m)
    assert m.error is None and m.made_settings['aveframe'] == 3 and m.made_settings['avepoint'] == 2
    want = exp.gioxs(list(SAMPLE), background=BG_POINTS, aveframe=3, avepoint=2)
    drawn = _drawn(page.figG.axes[0])
    assert [d[0] for d in drawn] == [lab for lab, _d in want.profiles] + ['background'] and len(want.profiles) == 3
    for (_l, x, y), (_lab, d) in zip(drawn, want.profiles):
        assert np.array_equal(y, d[:, 1], equal_nan=True)
    page.axisCombo.setCurrentIndex(page.axisCombo.findData('Qz'))
    _settle(qapp, m)
    assert m.made_settings['axes'] == 'Qz' and page.figC.axes[0].get_xlabel().startswith('Qz')
    page.directionCombo.setCurrentIndex(page.directionCombo.findData('Pix H'))      # no rows typed: said
    _settle(qapp, m)
    assert m.settings['axes'] == 'Qxy' and page.rangeEdit.isEnabled()
    assert [page.axisCombo.itemData(k) for k in range(page.axisCombo.count())] == ['Qxy']
    assert 'type the rows' in page.status.text() and m.result is not None          # the plots on show stay
    page.rangeEdit.setText('20:30')
    page.rangeEdit.editingFinished.emit()
    _settle(qapp, m)
    assert m.error is None and m.result.cut_args == ('Pix H', (20.0, 30.0), 'Qxy')
    cut = exp.cut(list(SAMPLE), 'Pix H', (20.0, 30.0), axes='Qxy', summed=True, background=BG_POINTS)
    (_l, x, y), = _drawn(page.figC.axes[0])
    assert np.array_equal(x, cut.cuts[0][:, 0]) and np.array_equal(y, cut.cuts[0][:, 1], equal_nan=True)
    page.directionCombo.setCurrentIndex(page.directionCombo.findData('Pix V'))      # back: the default axis
    _settle(qapp, m)
    assert m.settings['axes'] == 'beta-alpha' and not page.rangeEdit.isEnabled()
    page.aveFrameEdit.setText('x')                                 # not a number: said, nothing changes
    page.aveFrameEdit.editingFinished.emit()
    assert m.settings['aveframe'] == 3 and page.aveFrameEdit.text() == '3' and 'Average frames' in page.status.text()
    page.close()
    assert recorder.exceptions == []


def test_the_waiting_notice_names_what_waits_for_a_method(qapp, recorder, tmp_path):
    m = X.GIXOSModel()
    page = X.ReducePage(m)
    card, lab = page.waiting, page.waitingLabel
    assert card.objectName() == 'gixosReduceWaitingCard' and card.title() == 'Waiting for a method'   # short
    for what in ('diffuse against Qz at a fixed offset', 'the Yoneda wings', 'the beam-stop mask'):
        assert what in lab.text()
    assert len(lab.text()) < 120                                   # short on screen; the why in the tooltip
    why = addendum.cached().entries['exp.gixos.waiting'].text
    assert 'F104' in why and 'no method' in why and lab.toolTip() == card.toolTip()
    assert card.property('addendum') == lab.property('addendum') == 'exp.gixos.waiting'
    page.close()
    assert recorder.exceptions == []


def test_saved_once_per_settings_and_file_and_live_remakes_each_item(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), background=tuple(BACKGROUND))
    r = m.result
    gio, cuts_ = _saved(m, 'gioxs'), _saved(m, X.CUT_KIND)
    assert len(gio) == 1 and len(cuts_) == 1
    assert gio[0]['label'] == 'GIOXS %s' % r.gioxs.profiles[0][0] and gio[0]['scans'] == '1,2'
    assert cuts_[0]['label'] == 'summed cuts, Pix V 43:51' and "'Pix V', (43.0, 51.0)" in cuts_[0]['recipe']
    # each recipe remade by live equals the page's arrays, and gives the item saved
    call, again, used, _ = live.remake(gio[0]['recipe'], list(SAMPLE), Experiment(spec))
    _same_gioxs(again, r.gioxs)
    kind, items = live.item_for(call, again, used)
    assert kind == 'gioxs' and np.array_equal(items[0]['data'], r.gioxs.profiles[0][1][:, :3], equal_nan=True)
    assert 'background={3: [0, 1, 2, 3]}' in gio[0]['recipe']
    call, again, used, _ = live.remake(cuts_[0]['recipe'], list(SAMPLE), Experiment(spec))
    assert np.array_equal(again.cuts[0], r.cut.cuts[0], equal_nan=True)
    kind, items = live.item_for(call, again, used)
    assert kind == X.CUT_KIND and np.array_equal(items[0]['data'], r.cut.cuts[0][:, :3], equal_nan=True)
    assert "axes='beta-alpha'" in cuts_[0]['recipe'] and 'background={3: [0, 1, 2, 3]}' in cuts_[0]['recipe']
    m.reduce()                                                     # the same again: not saved again
    _settle(qapp, m)
    m.change(log=False)                                            # display only: neither reduced nor saved
    _settle(qapp, m)
    assert len(_saved(m, 'gioxs')) == 1 and len(_saved(m, X.CUT_KIND)) == 1
    m.change(avepoint=3)                                           # other profiles: saved; the cut is the same one
    _settle(qapp, m)
    assert len(_saved(m, 'gioxs')) == 2 and len(_saved(m, X.CUT_KIND)) == 1
    m.change(axes='Qz')                                            # another cut axis: the cut saved; the profiles stand
    _settle(qapp, m)
    assert len(_saved(m, 'gioxs')) == 2 and len(_saved(m, X.CUT_KIND)) == 2
    m.change(avepoint=1, axes='beta-alpha')                        # back: already saved
    _settle(qapp, m)
    assert len(_saved(m, 'gioxs')) == 2 and len(_saved(m, X.CUT_KIND)) == 2
    m.open(spec, str(tmp_path / 'out'), [])                        # the file opened again: the same items stand
    m.select(list(SAMPLE))
    m.change(background=tuple(BACKGROUND))
    _settle(qapp, m)
    assert m.error is None and len(_saved(m, 'gioxs')) == 2 and len(_saved(m, X.CUT_KIND)) == 2
    other = _set(tmp_path, 'other')                                # another file: saved in its own workbook
    m.open(other, str(tmp_path / 'out2'), [])
    m.select(list(SAMPLE))
    assert m.reduce()
    _settle(qapp, m)
    assert len(_saved(m, 'gioxs')) == 1 and len(_saved(m, X.CUT_KIND)) == 1
    page = _reduce_page(qapp, m)                                   # Save: the user's own copy, again
    page.saveButton.click()
    assert len(_saved(m, 'gioxs')) == 2 and len(_saved(m, X.CUT_KIND)) == 2
    assert 'saved' in page.provenance.text()
    page.close()
    assert recorder.exceptions == []


def test_an_empty_background_draws_none_and_the_recipes_record_none(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    page = _reduce_page(qapp, m)
    labels = [d[0] for d in _drawn(page.figG.axes[0])]
    assert 'background' not in labels and labels == [lab for lab, _d in m.result.gioxs.profiles]
    assert X.NO_BACKGROUND in base.note_text(page.figG.axes[0]) and X.NO_BACKGROUND in page.provenance.text()
    gio, cuts_ = _saved(m, 'gioxs'), _saved(m, X.CUT_KIND)
    assert 'background=None' in gio[0]['recipe'] and 'background=None' in cuts_[0]['recipe']
    _call, again, _u, _p = live.remake(cuts_[0]['recipe'], list(SAMPLE), Experiment(spec))
    plain = Experiment(spec).cut(list(SAMPLE), 'Pix V', m.result.gioxs.band, axes='beta-alpha', summed=True)
    assert np.array_equal(again.cuts[0], plain.cuts[0], equal_nan=True)
    page.close()
    assert recorder.exceptions == []


def test_exported_into_the_output_folder_never_beside_the_data(qapp, recorder, tmp_path, monkeypatch):
    spec = _set(tmp_path)
    out = str(tmp_path / 'out')
    m = _model(qapp, spec, out, background=tuple(BACKGROUND), aveframe=4)
    page = _reduce_page(qapp, m)
    beside = set(os.listdir(os.path.dirname(spec)))
    # the page's Export… went to File › Export… (#795), which calls export_to; the model's stem: the output folder
    stem = m.export_stem()
    assert os.path.dirname(stem) == out and page.has_export()
    paths = page.export_to(stem)
    names = sorted(os.path.basename(p) for p in os.listdir(out) if p.startswith(os.path.basename(stem)))
    r = m.result
    want = sorted([os.path.basename(stem) + n for n in r.gioxs.names] + [os.path.basename(stem) + '_bg_gio.txt',
                                                                          os.path.basename(stem) + '_S# 1_sumcut.txt'])
    assert names == want and len(r.gioxs.names) == 2                # two groups of 4 frames
    assert sorted(os.path.basename(p) for p in paths) == want       # export_to returns what it wrote
    assert set(os.listdir(os.path.dirname(spec))) == beside        # nothing written beside the data
    assert 'Exported 4 files' in page.status.text()
    def written(path, data):                       # '%.4f	%.4e	%.4e' (gioxs.save, cuts.save)
        got, data = np.loadtxt(path), np.asarray(data, float)[:, :3]
        return (got.shape == data.shape and np.allclose(got[:, 0], data[:, 0], rtol=0, atol=5.1e-5)
                and np.allclose(got[:, 1:], data[:, 1:], rtol=5.1e-5, atol=0, equal_nan=True))
    for (_lab, data), name in zip(r.gioxs.profiles, r.gioxs.names):
        assert written(stem + name, data)
    assert written(stem + '_bg_gio.txt', r.gioxs.background)
    assert written(stem + '_S# 1_sumcut.txt', r.cut.cuts[0])
    assert recorder.exceptions == []


def test_stop_leaves_the_previous_plots(qapp, recorder, tmp_path, monkeypatch):
    from lss_core import progress as progressmod
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), background=tuple(BACKGROUND))
    page = _reduce_page(qapp, m)
    before, cut_before, shown = _drawn(page.figG.axes[0]), _drawn(page.figC.axes[0]), m.result
    n = len(_saved(m, 'gioxs'))
    gate = threading.Event()
    real = X.gixos_job

    def held(exp, scans, st, progress=None, **kw):
        gate.wait(30)
        return real(exp, scans, st, progress, **kw)
    monkeypatch.setattr(X, 'gixos_job', held)
    page.avePointSpin.setValue(3)                                  # reduces again: held
    qapp.processEvents()
    assert m.running and page.stopButton.isEnabled()
    page.stopButton.click()
    assert page.status.text() == X.STOPPING and not page.stopButton.isEnabled()
    gate.set()
    _settle(qapp, m)
    assert isinstance(m.error, progressmod.Cancelled) and page.status.text() == X.STOPPED
    assert m.result is shown and m.made_settings['avepoint'] == 1  # the result on show stays
    after, cut_after = _drawn(page.figG.axes[0]), _drawn(page.figC.axes[0])
    assert [a[0] for a in after] == [b[0] for b in before]
    assert all(np.array_equal(a[2], b[2], equal_nan=True) for a, b in zip(after, before))
    assert all(np.array_equal(a[2], b[2], equal_nan=True) for a, b in zip(cut_after, cut_before))
    assert len(_saved(m, 'gioxs')) == n                            # nothing saved
    page.close()
    assert recorder.exceptions == []


def test_a_stop_during_the_cut_ends_it_and_leaves_the_previous_plots(qapp, recorder, tmp_path, monkeypatch):
    """Stop reaches the diffuse cut (the final review's M2): the job hands its progress to Experiment.cut, which
    checks it before each frame it reads (and before each background frame), so a Stop pressed while the cut runs
    ends the run there, raised as a Stop and not kept as the cut's error, and the result on show stays."""
    from lss_core import progress as progressmod
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), background=tuple(BACKGROUND))
    page = _reduce_page(qapp, m)
    before, cut_before, shown = _drawn(page.figG.axes[0]), _drawn(page.figC.axes[0]), m.result
    n = len(_saved(m, 'gioxs'))
    started, gate, seen = threading.Event(), threading.Event(), {}
    real = m.exp.cut

    def held(*a, **k):
        seen['progress'] = k.get('progress')
        started.set()
        gate.wait(30)
        try:
            return real(*a, **k)
        except progressmod.Cancelled:
            seen['cancelled'] = True
            raise
    monkeypatch.setattr(m.exp, 'cut', held)
    page.avePointSpin.setValue(3)                                  # reduces again: held inside the cut
    end = time.time() + 60
    while not started.is_set() and time.time() < end:
        qapp.processEvents()
        time.sleep(0.01)
    assert started.is_set() and m.running and seen['progress'] is not None
    page.stopButton.click()
    assert page.status.text() == X.STOPPING
    gate.set()
    _settle(qapp, m)
    assert seen.get('cancelled') is True                           # the cut itself stopped, at its first frame
    assert isinstance(m.error, progressmod.Cancelled) and page.status.text() == X.STOPPED
    assert m.result is shown and m.made_settings['avepoint'] == 1  # the result on show stays
    after, cut_after = _drawn(page.figG.axes[0]), _drawn(page.figC.axes[0])
    assert [a[0] for a in after] == [b[0] for b in before]
    assert all(np.array_equal(a[2], b[2], equal_nan=True) for a, b in zip(after, before))
    assert all(np.array_equal(a[2], b[2], equal_nan=True) for a, b in zip(cut_after, cut_before))
    assert len(_saved(m, 'gioxs')) == n                            # nothing saved
    assert 'cut' in addendum.cached().entries['exp.gixos.stop'].text    # the entry says the cut stops too
    assert 'cut' in page.stopButton.toolTip()                      # and so does the short tooltip
    page.close()
    assert recorder.exceptions == []


def test_a_fractional_direct_beam_shows_the_columns_it_sums(qapp, recorder, tmp_path):
    """A direct beam at a fractional column (DBPos 0.3 off a pixel) gives a default band of fractional ends; the
    profiles sum the columns int(low) to int(high) (lss_core.gioxs.band_columns), and Raw data draws and names the
    same columns, as do the provenance line and the track's label (the final review's M5)."""
    spec = _set(tmp_path)
    m = X.GIXOSModel()
    m.open(spec, str(tmp_path / 'out'), [])
    from synthetic import gid_pinhole as gp
    for s in m.exp.scans:                                          # the beam at column 194 - 146.7 = 47.3
        m.exp.scans[s].parameters['DBPos'] = (gp.DB_ROW, gp.DB_COL - 0.3)
    m.select(list(SAMPLE))
    assert m.reduce()
    _settle(qapp, m)
    assert m.error is None, m.error
    page = _raw(qapp, m)
    fv = page.frame
    assert np.isclose(fv.beam[0], 47.3) and np.allclose(fv.band, (43.3, 51.3))
    assert gioxsmod.band_columns(fv.band) == (43, 51)
    rows = np.sum(fv.image[:, 43:52], axis=1)                      # columns 43 to 51 are what the profile sums
    assert np.array_equal(m.result.gioxs.profiles[0][1][:, 1], rows)
    ax = page.figF.axes[0]
    dotted = sorted(float(line.get_xdata()[0]) for line in ax.lines if line.get_linestyle() == ':')
    assert dotted == [42.5, 51.5]                                  # the edges of columns 43 and 51
    assert np.allclose(page.selector.extents, (42.5, 51.5))
    assert 'band columns 43–51' in page.geometry.text() and 'columns 43–51' in X.provenance(m)
    track = gioxsmod.Track(scans=[1], t=np.zeros(1), y=np.zeros(1), sigma=np.zeros(1), sigma_frame=np.zeros(1),
                           shared=0.0, labels=[''], frames=[(1, 0)], band=fv.band, direction='Pix V', time='clock',
                           background=None, background_factor=1.0, compare=None)
    assert gioxsmod.track_label(track) == 'diffuse track, columns 43:51'
    page.close()
    assert recorder.exceptions == []


def test_a_settings_change_while_a_job_runs_reduces_once_more_afterwards(qapp, recorder, tmp_path, monkeypatch):
    gate = threading.Event()
    real = X.gixos_job
    calls = []

    def held(exp, scans, st, progress=None, **kw):
        calls.append(dict(st))
        if len(calls) == 1:
            gate.wait(30)
        return real(exp, scans, st, progress, **kw)
    monkeypatch.setattr(X, 'gixos_job', held)
    spec = _set(tmp_path)
    m = X.GIXOSModel()
    m.open(spec, str(tmp_path / 'out'), [])
    page = _reduce_page(qapp, m)
    m.select(list(SAMPLE))
    assert m.reduce() and m.running
    page.avePointSpin.setValue(2)                                  # while it runs: queued
    page.aveFrameEdit.setText('4')
    page.aveFrameEdit.editingFinished.emit()                       # a second change: still one more run, not two
    assert m.pending
    gate.set()
    _settle(qapp, m)
    assert len(calls) == 2 and calls[1]['avepoint'] == 2 and calls[1]['aveframe'] == 4
    assert m.error is None and m.made_settings['avepoint'] == 2 and m.result.gioxs.aveframe == 4
    _same_gioxs(m.result.gioxs, Experiment(spec).gioxs(list(SAMPLE), aveframe=4, avepoint=2))
    gio = _saved(m, 'gioxs')                                       # only the last result is saved (two groups)
    assert len(gio) == 2 and all('aveframe=4, avepoint=2' in g['recipe'] for g in gio)
    assert len(_saved(m, X.CUT_KIND)) == 1
    labels = [d[0] for d in _drawn(page.figG.axes[0])]
    assert labels == [lab for lab, _d in m.result.gioxs.profiles]
    page.close()
    assert recorder.exceptions == []


def test_a_cut_that_fails_keeps_the_profiles_and_saves_only_them(qapp, recorder, tmp_path, monkeypatch):
    spec = _set(tmp_path)
    m = X.GIXOSModel()
    m.open(spec, str(tmp_path / 'out'), [])

    def broken(*a, **k):
        raise ValueError('no rows there')
    monkeypatch.setattr(m.exp, 'cut', broken)
    page = _reduce_page(qapp, m)
    m.select(list(SAMPLE))
    _settle(qapp, m)
    r = m.result
    assert m.error is None and r.cut is None and r.cut_recipe == '' and str(r.cut_error) == 'no rows there'
    assert [k for k, _it in m.items()] == ['gioxs']
    assert len(_saved(m, 'gioxs')) == 1 and _saved(m, X.CUT_KIND) == []
    ac = page.figC.axes[0]
    assert ac.containers == [] and any('no rows there' in t.get_text() for t in ac.texts)
    assert len(_drawn(page.figG.axes[0])) == len(r.gioxs.profiles)
    page.close()
    assert recorder.exceptions == []


def test_the_range_text_keeps_every_digit_the_recipe_has(qapp, recorder):
    """The saved cut's label names its range with every digit the recipe has (repr), not to six figures (fix round 1);
    a whole number without its '.0', as the window writes it."""
    from lss_core import cuts
    rng = (20.123456789, 30.000000125)
    text = X.range_text(rng)
    assert text == '20.123456789:30.000000125' and tuple(float(v) for v in text.split(':')) == rng
    assert '(%s)' % text.replace(':', ', ') in cuts.script('s', [1], 'Pix H', rng, axes='Qxy')
    assert X.range_text((43.0, 51.0)) == '43:51'
    assert recorder.exceptions == []


def test_export_never_falls_back_to_the_working_directory(qapp, recorder, tmp_path, monkeypatch):
    """With no output folder set, the model's stem is in the layout's own folder for the file (base.default_out_dir),
    never the working directory nor the data's folder; with no file open it says why, and the page writes nothing."""
    monkeypatch.setenv('LSS_READER_LAYOUT_OUT', str(tmp_path / 'layout_out'))
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    m.out_dir = None
    stem = m.export_stem()
    assert os.path.dirname(stem) == base.default_out_dir(spec)
    assert os.path.dirname(stem) not in (os.path.dirname(spec), os.getcwd(), '')
    empty = X.GIXOSModel()
    with pytest.raises(ValueError, match='open a SPEC file'):
        empty.export_stem()
    page = X.ReducePage(empty)
    assert not page.has_export()                                     # File › Export… does not list it
    with pytest.raises(ValueError, match='reduce first'):
        page.export_to(str(tmp_path / 'none' / 'x'))
    assert page.status.text().startswith('Not exported: reduce first') and not os.path.exists(str(tmp_path / 'none'))
    page.close()
    assert recorder.exceptions == []


def test_the_recipes_name_the_pages_error_model_and_remake_its_errors(tmp_path):
    """#961 batch B: the profiles' and the cut's recipes name the page's error model (the Errors pane), so that a remake
    (Live, or a script copied from the Script pane) gives the error column made; they named the default whatever the
    pane said (NX scan 6 under Legacy: a remake's errors off by up to 12.7 %). At the default they read as before."""
    from lss_core import errors as errmod
    spec = _set(tmp_path)
    exp = Experiment(spec)
    plain = X.gixos_job(exp, list(SAMPLE), dict(X.DEFAULTS))
    assert plain.cut is not None and errmod.script_kw(errmod.DEFAULT) in plain.gioxs_recipe
    assert errmod.script_kw(errmod.DEFAULT) in plain.cut_recipe
    for em, said in (({'errors': 'legacy'}, "errors='legacy'"),
                     ({'monitor_model': {'kind': 'gaussian', 'sigma': 0.01}}, "'sigma': 0.01")):
        out = X.gixos_job(exp, list(SAMPLE), dict(X.DEFAULTS, **em))
        assert said in out.gioxs_recipe and said in out.cut_recipe, em
        _c, again, _s, _p = live.remake(out.gioxs_recipe, list(SAMPLE), exp)
        assert [n for n, _q in again.profiles] == [n for n, _q in out.gioxs.profiles]
        for (_n, a), (_m, b) in zip(again.profiles, out.gioxs.profiles):
            assert np.array_equal(a, b, equal_nan=True), em
        _c, cut, _s, _p = live.remake(out.cut_recipe, list(SAMPLE), exp)
        assert np.array_equal(cut.cuts[0], out.cut.cuts[0], equal_nan=True), em
        assert not np.array_equal(out.cut.cuts[0][:, 2], plain.cut.cuts[0][:, 2]), em    # the model moves the errors


# ---------------------------------------------------------------- Dynamics (Task 5)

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
    return _saved(m, gioxsmod.TRACK_KIND)


def _same_track(a, b):
    for name in ('t', 'y', 'sigma', 'sigma_frame'):
        assert np.array_equal(getattr(a, name), getattr(b, name)), name
    assert a.band == b.band and a.direction == b.direction and a.time == b.time and a.recipe == b.recipe


def test_dynamics_draws_the_cores_track_and_saves_it_once(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), background=tuple(BACKGROUND))
    marked = []
    m.savedOf.connect(lambda rid, scans: marked.append((rid, list(scans))))
    page = _dyn_page(qapp, m)
    assert page.objectName() == 'gixosDynamicsPage' and X.PAGES['dynamics'] is X.DynamicsPage
    assert page.timeCombo.currentData() == 'clock' and page.result is None
    _run(qapp, page)
    out = page.result
    assert out is not None and page.error is None and out.scans == list(SAMPLE)
    assert out.kw == dict(band=None, direction='Pix V', background=tuple(BACKGROUND), time='clock',
                          divide=None)                                           # #921: the global normalisation
    want = Experiment(spec).diffuse_track(list(SAMPLE), background=BG_POINTS)     # the model's settings: the core's
    _same_track(out.track, want)
    assert out.track.band == m.result.gioxs.band                    # the band of Reduce & fit (the direct beam ± 4)
    ax = page.fig.axes[0]
    pts = ax.containers[0]
    assert np.array_equal(pts.lines[0].get_ydata(), want.y) and np.array_equal(pts.lines[0].get_xdata(), want.t)
    fitted = [ln.get_label() for ln in ax.lines if ln.get_label() in want.compare.fits]
    assert fitted == [k for k, f in want.compare.fits.items() if f.ok] and fitted
    assert page.summary.text() == want.compare.summary('s')
    assert 'by the clock' in ax.get_xlabel() and 'background S# 3' in base.note_text(ax)
    rows = _tracks(m)
    assert len(rows) == 1 and rows[0]['recipe'] == want.recipe and rows[0]['label'] == 'diffuse track, columns 43:51'
    assert page.status.text() == 'saved %s' % rows[0]['id'] and marked == [(str(rows[0]['id']), list(SAMPLE))]
    call, again, used, _p = live.remake(rows[0]['recipe'], list(SAMPLE), Experiment(spec))   # remade: not stale
    kind, its = live.item_for(call, again, used)
    wb = workbook.Workbook(m.workbook_path())
    assert str(wb.find_content(workbook.content_key(kind, **its[0]))) == str(rows[0]['id'])
    assert [t['quantity'] for t in wb.trends(rows[0]['id'])][:1] == ['intensity']
    _run(qapp, page)                                                # the same again: not saved twice
    assert len(_tracks(m)) == 1 and len(marked) == 1
    page.timeCombo.setCurrentIndex(page.timeCombo.findData('exposure'))     # another time axis: the result goes
    assert page.result is None
    _run(qapp, page)
    assert page.result.track.time == 'exposure' and len(_tracks(m)) == 2
    assert 'under the beam' in page.fig.axes[0].get_xlabel()
    m.change(band=(40.0, 50.0))                                     # a band dragged on Raw data: the result goes
    _settle(qapp, m)
    assert page.result is None
    _run(qapp, page)
    assert page.result.track.band == (40.0, 50.0) and len(_tracks(m)) == 3
    _same_track(page.result.track, Experiment(spec).diffuse_track(list(SAMPLE), (40.0, 50.0), background=BG_POINTS,
                                                                  time='exposure'))
    m.change(log=False)                                             # display only: the result stays
    _settle(qapp, m)
    assert page.result is not None
    other = _set(tmp_path, 'other')                                 # another file: saved into its own workbook
    m.open(other, str(tmp_path / 'out2'), [])
    m.select(list(SAMPLE))
    _settle(qapp, m)
    assert page.result is None
    _run(qapp, page)
    assert page.result is not None and len(_tracks(m)) == 1 and m.workbook_path() != wb.path
    page.close()
    assert recorder.exceptions == []


def test_file_export_writes_the_track_on_show_with_its_provenance(qapp, recorder, tmp_path):
    """#961 row 8: File › Export… offers GIXOS & diffuse › Dynamics once a track is on show and writes it
    (_track.txt, its columns; _track_trends.txt, its trend models) with its .provenance.json beside: the frames the
    track cut and the background's part, scan 3's frames at factor 1. Before, only GID's Dynamics page wrote its run,
    and a track had no provenance."""
    import json
    from lss_core import prereduce
    spec = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['gixos']
        w.goto('gixos', 'dynamics')
        _pick(w, list(SAMPLE))
        m.change(background=tuple(BACKGROUND))
        _settle(qapp, m)
        page = w.pages[('gixos', 'dynamics')]
        offers = lambda: [o['text'] for o in w.export_offers() if o['key'] == ('gixos', 'dynamics')]  # noqa: E731
        assert offers() == []                                          # nothing on show yet
        _run(qapp, page)
        tr = page.result.track
        assert offers() == ['on show: %s (%s)' % (X.DynamicsPage.EXPORT_WHAT, base.series_label(SAMPLE))]
        folder = str(tmp_path / 'exported')
        paths = w.export_run(dict(on_show=[('gixos', 'dynamics')], folder=folder))
        side = [p for p in paths if p.endswith(prereduce.PROVENANCE_ENDING)]
        assert len(side) == 1 and sorted(os.listdir(folder)) == sorted(os.path.basename(p) for p in paths)
        stem = side[0][:-len(prereduce.PROVENANCE_ENDING)]
        ends = ('_track.txt', '_track_trends.txt', prereduce.PROVENANCE_ENDING)
        assert sorted(paths) == sorted(stem + e for e in ends)
        assert page.status.text().startswith('Exported 2 files')
        np.testing.assert_allclose(np.loadtxt(stem + '_track.txt'),
                                   np.column_stack([tr.t, tr.y, tr.sigma, tr.sigma_frame]), rtol=1e-5)
        with open(side[0], encoding='utf-8') as f:
            saved = json.load(f)
        assert saved['reduction'] == 'Experiment.diffuse_track' and saved['describe'] == tr.provenance.describe()
        assert saved['files'] == [os.path.basename(stem) + e for e in ('_track.txt', '_track_trends.txt')]
        own, bg = saved['parts']
        assert [(r['scan'], r['point']) for r in own['rows']] == [tuple(f) for f in tr.frames]
        assert (bg['reduction'], bg['background_factor']) == ('background', 1.0)
        assert [(r['scan'], r['point']) for r in bg['rows']] == [(3, k) for k in BG_POINTS[3]]
    finally:
        w.close()
    assert recorder.exceptions == []


def test_saved_results_keep_the_provenance_the_export_writes_beside_them(qapp, recorder, tmp_path):
    """#961 row 6: the profiles and the cut Reduce & fit saves keep the provenance its File › Export… writes beside
    the result on show (the model's ``result_provenance`` is the page's ``export_provenance``), and the Dynamics track
    keeps its own; the saved-results export writes each beside its text file, named as that file, the same as on
    show but for the files it names."""
    import json
    from lss_core import export, prereduce
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), background=tuple(BACKGROUND))
    page, dyn = _reduce_page(qapp, m), _dyn_page(qapp, m)
    _run(qapp, dyn)
    shown = {}
    from expgui import madewith
    for name, pg in (('reduce', page), ('track', dyn)):
        prov = pg.export_provenance()
        assert prov is not None
        prov = madewith.complete(pg, prov, (), spec)    # as File › Export… writes it (#967): how it was made
        with open(prov.save(str(tmp_path / name), files=['x']), encoding='utf-8') as f:
            shown[name] = {k: v for k, v in json.load(f).items() if k != 'files'}
    assert page.export_provenance() is m.result_provenance()
    wb = workbook.Workbook(m.workbook_path())
    rows = {r['id']: r['kind'] for r in wb.results() if r['kind'] in ('gioxs', 'line cut', gioxsmod.TRACK_KIND)}
    assert sorted(set(rows.values())) == sorted({'gioxs', 'line cut', gioxsmod.TRACK_KIND})
    _f, _made, dones = export.export_all(wb, list(rows), ('txt',), str(tmp_path / 'saved'), spec, record=False,
                                         provenance=True)
    for d in dones:
        txt, side = d.files
        assert side == txt[:-len('.txt')] + prereduce.PROVENANCE_ENDING and not d.missing, d.text()
        with open(side, encoding='utf-8') as f:
            got = json.load(f)
        assert got.pop('files') == [os.path.basename(txt)]
        assert got == shown['track' if rows[d.rid] == gioxsmod.TRACK_KIND else 'reduce'], rows[d.rid]
    page.close()
    dyn.close()
    assert recorder.exceptions == []


def test_dynamics_takes_the_pages_error_model(qapp, recorder, tmp_path):
    """#961 batch B: the track takes the page's error model (the Errors pane: here the shared monitor's), as the
    profiles do, and its recipe names it; a change of it drops the track drawn. Until then the track took the default
    whatever the pane said (on NX 11 a 1 % monitor moves its errors by 7 to 18 %)."""
    from expgui.errors import model_of
    spec = _set(tmp_path)
    mon = {'kind': 'gaussian', 'sigma': 0.01}
    m = _model(qapp, spec, str(tmp_path / 'out'), monitor_model=mon)
    page = _dyn_page(qapp, m)
    _run(qapp, page)
    out = page.result
    assert out is not None and out.kw['monitor_model'] == mon
    exp = Experiment(spec)
    _same_track(out.track, exp.diffuse_track(list(SAMPLE), errors=model_of(m.settings)))
    assert not np.array_equal(out.track.sigma, exp.diffuse_track(list(SAMPLE)).sigma)    # the default's differ
    assert "'sigma': 0.01" in out.track.recipe
    m.change(monitor_model=None)                                    # the pane back at its default: the track goes
    _settle(qapp, m)
    assert page.result is None
    page.close()
    assert recorder.exceptions == []


def test_dynamics_follows_the_series(qapp, recorder, tmp_path, monkeypatch):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    page = _dyn_page(qapp, m)
    _run(qapp, page)
    assert page.result is not None and page.result.scans == list(SAMPLE)
    tip = page.summary.toolTip()
    # the live notes stay in the tooltip, under the short sentence and its pointer (ruling M11)
    assert tip.startswith(addendumtip.text(X.SUMMARY_TIP, X.SUMMARY_KEY) + '\n\n')
    assert all(n in tip for n in page.result.track.notes)           # the run's notes
    m.select([1])                                                   # another series on show: the result drawn goes
    assert page.result is None and page.scans() == [1]
    assert page.summary.text() == '' and page.summary.toolTip() == addendumtip.text(X.SUMMARY_TIP, X.SUMMARY_KEY)
    assert page.summary.property('addendum') == 'exp.gixos.track-summary'                      # and its notes too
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
    assert [r['scans'] for r in _tracks(m)] == ['1,2', '1']          # saved, with its own recipe, not drawn
    page.run()                                                      # run asked for while one runs: once after it
    page.run()
    assert page.pending
    _settle(qapp, page)
    assert page.result is not None and page.result.scans == list(SAMPLE) and not page.pending
    assert len(_tracks(m)) == 2                                     # S# 1-2 was saved already
    page.close()
    assert recorder.exceptions == []


def test_dynamics_takes_a_horizontal_band_and_says_what_cannot_be_run(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    page = _dyn_page(qapp, m)
    m.settings.update(direction='Pix H', axes='Qxy')                # nothing typed for a horizontal band: said
    page.run()
    assert not page.running and page.status.text() == 'Range: type the rows of a horizontal cut (lo:hi)'
    m.change(cut_range='100:140')
    _settle(qapp, m)
    _run(qapp, page)
    tr = page.result.track
    assert tr.direction == 'Pix H' and tr.band == (100.0, 140.0) and tr.background is None
    _same_track(tr, Experiment(spec).diffuse_track(list(SAMPLE), (100.0, 140.0), direction='Pix H'))
    note = base.note_text(page.fig.axes[0])
    assert X.NO_BACKGROUND in note and 'rows 100:140' in note
    empty = X.GIXOSModel()                                          # no file: said, not run
    p2 = X.DynamicsPage(empty)
    p2.run()
    assert not p2.running and p2.status.text() == X.DynamicsPage.CHOOSE
    p2.close()
    page.close()
    assert recorder.exceptions == []


def test_every_tooltip_naming_a_cuts_band_says_what_it_sums(qapp, recorder, tmp_path):
    """Every GIXOS control that names a cut's columns or rows says in its tooltip that both ends are summed, as the
    GIOXS profiles sum them (rule 9: the labels stay short). Since the fix of #605, the bug report that the cuts summed
    one more, that is what the cut does (tests/test_cut_band.py)."""
    from PyQt5.QtWidgets import QFrame, QGroupBox
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'))
    sums = 'both ends included: columns a–b sum a to b'
    assert 'a to b' in sums and 'b + 1' not in sums
    raw, red, dyn = X.RawPage(m), X.ReducePage(m), X.DynamicsPage(m)

    def group(page, title):
        return next(g for g in page.findChildren(QGroupBox) if g.title() == title)
    # the words moved to the entries of these controls (#647): each control names its entry, and the entry says it
    widgets = [raw.provenance, red.provenance, red.rangeEdit, red.saveButton,
               red.findChild(QFrame, 'gixosReduceCutCard'), group(red, 'Cut'),
               dyn.findChild(QFrame, 'gixosDynamicsCard'), group(dyn, 'Track')]
    assert all(sums in addendum.cached().entries[w.property('addendum')].text for w in widgets)
    assert 'cut columns 43–51' in X.provenance(m)                   # the label as it was: short, the why in the tip
    for page in (raw, red, dyn):
        page.close()
    assert recorder.exceptions == []


# ---------------------------------------------------------------- Compare

def _compare(qapp, m):
    page = X.ComparePage(m)
    page.resize(1000, 900)
    page.show()
    qapp.processEvents()
    return page


def _tick_all(page, on=True):
    from PyQt5.QtCore import Qt
    for k in range(page.list.count()):
        page.list.item(k).setCheckState(Qt.Checked if on else Qt.Unchecked)


def _two_profiles_and_cuts(qapp, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), background=tuple(BACKGROUND))
    m.change(avepoint=3)                                           # other profiles, the same cut
    _settle(qapp, m)
    m.change(axes='Qz')                                            # another cut against another axis
    _settle(qapp, m)
    return m


def test_compare_overlays_saved_profiles_and_divides_by_the_first(qapp, recorder, tmp_path):
    m = _two_profiles_and_cuts(qapp, tmp_path)
    page = _compare(qapp, m)
    assert page.kind == 'gioxs' and page.objectName() == 'gixosComparePage'
    assert len(page.entries) == 2 and page.ticked_ids() == [e.rid for e in page.entries]
    shown = page.shown()
    assert len(shown) == 2 and [e.label for e in shown] == ['GIOXS %s' % m.result.gioxs.profiles[0][0]] * 2
    ratios = page.ratios()
    assert len(ratios) == 1 and page.not_ratioed == []
    from lss_core import compare
    ref, other = np.asarray(shown[0].data, float), np.asarray(shown[1].data, float)
    e, x, r, s = ratios[0]
    x2, r2, s2 = compare.linear_ratio(ref, other)
    assert e.rid == shown[1].rid and len(x) and np.array_equal(x, x2) and np.array_equal(r, r2, equal_nan=True)
    assert np.array_equal(s, s2, equal_nan=True)
    ax = page.figO.axes[0]
    assert len(ax.containers) == 2 and len(page.figO.axes) == 2           # the overlay and the ratio
    assert np.array_equal(np.asarray(ax.containers[1].lines[0].get_ydata(), float), other[:, 1], equal_nan=True)
    assert page.figO.axes[1].get_xlabel() == 'Qz (1/Å)'        # #639: with its unit (was the column's 'Qz')
    assert ax.get_ylabel() == 'Intensity'
    page.close()
    assert recorder.exceptions == []


def test_compare_switches_to_the_diffuse_cuts_and_keeps_each_kinds_ticks(qapp, recorder, tmp_path):
    m = _two_profiles_and_cuts(qapp, tmp_path)
    page = _compare(qapp, m)
    gio_ids = [e.rid for e in page.entries]
    page.list.item(1).setCheckState(0)                             # untick the second profile
    box = page.kindCombo
    box.setCurrentIndex(box.findData(X.CUT_KIND))
    qapp.processEvents()
    assert page.kind == X.CUT_KIND and len(page.entries) == 2
    assert {e.rid for e in page.entries}.isdisjoint(gio_ids)
    axes = sorted(page.columns.values())
    assert axes == sorted([('β − α (deg)', 'I'), ('Qz (Å⁻¹)', 'I')])    # told apart by the axis they were saved with
    assert len(page.ticked_ids()) == 1                             # new ones come ticked only with the reference's axis
    _tick_all(page)
    assert len(page.shown()) == 2
    ratios = page.ratios()
    assert ratios == [] and len(page.not_ratioed) == 1                  # never divided across axes
    assert 'Not in the ratio' in page.note.text()
    assert page.figO.axes[0].get_ylabel() == 'I'
    box.setCurrentIndex(box.findData('gioxs'))
    qapp.processEvents()
    assert page.ticked_ids() == gio_ids[:1]                        # the first kind's ticks are back
    page.close()
    assert recorder.exceptions == []


def test_compare_divides_cuts_of_one_axis_by_the_first(qapp, recorder, tmp_path):
    m = _two_profiles_and_cuts(qapp, tmp_path)
    m.change(avepoint=1, axes='beta-alpha', background=None)       # the same band and axis without the background
    _settle(qapp, m)
    page = _compare(qapp, m)
    page.kindCombo.setCurrentIndex(page.kindCombo.findData(X.CUT_KIND))
    qapp.processEvents()
    same = [e for e in page.entries if page.columns[e.rid] == ('β − α (deg)', 'I')]
    assert len(same) == 2
    _tick_all(page, False)
    for k in range(page.list.count()):
        if page.list.item(k).data(0x100) in {e.rid for e in same}:
            page.list.item(k).setCheckState(2)
    ratios = page.ratios()
    assert len(ratios) == 1 and page.not_ratioed == []
    from lss_core import compare
    _e, x, r, _s = ratios[0]
    x2, r2, _s2 = compare.linear_ratio(np.asarray(same[0].data, float), np.asarray(same[1].data, float))
    assert len(x) and np.array_equal(x, x2) and np.array_equal(r, r2, equal_nan=True)
    page.ratioCheck.setChecked(False)
    assert len(page.figO.axes) == 1
    page.close()
    assert recorder.exceptions == []


def test_compare_with_an_empty_workbook_says_so(qapp, recorder, tmp_path):
    m = X.GIXOSModel()
    page = _compare(qapp, m)
    assert page.entries == [] and 'Open a SPEC file' in page.status.text()
    spec = _set(tmp_path)
    m.open(spec, str(tmp_path / 'out'), [])
    page.refresh()
    assert page.entries == [] and 'Nothing saved yet' in page.status.text()
    page.kindCombo.setCurrentIndex(page.kindCombo.findData(X.CUT_KIND))
    qapp.processEvents()
    assert page.entries == [] and page.list.count() == 0
    page.close()
    assert recorder.exceptions == []


def test_compare_follows_a_save(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['gixos']
        page = w.pages[('gixos', 'compare')]
        assert isinstance(page, X.ComparePage) and page.entries == []
        w.goto('gixos', 'raw')
        raw = w.pages[('gixos', 'raw')]
        _pick(w, SAMPLE)
        _settle(qapp, m)
        w.goto('gixos', 'compare')
        qapp.processEvents()
        assert page.isVisible() and len(page.entries) == 1 and len(page.ticked_ids()) == 1
    finally:
        w.close()
    assert recorder.exceptions == []


def test_compare_lists_a_cut_with_odd_settings_under_its_fallback_columns(qapp, recorder, tmp_path):
    """A 'line cut' row as another window may save it (no settings, a string, a list, an empty direction): listed
    and drawn under the columns it names (or the axis it names), never divided by a cut of another axis."""
    m = _two_profiles_and_cuts(qapp, tmp_path)
    wb = workbook.Workbook(m.workbook_path())
    data = np.column_stack([np.linspace(0, 1, 9), np.linspace(1, 2, 9), np.full(9, 0.1)])
    odd = {'none': None, 'empty': {}, 'string': 'garbage', 'list': [1, 2], 'no direction': {'axes': 'beta-alpha'}}
    for name, st in odd.items():
        wb.add_result(X.CUT_KIND, [1], data, ['Pix x', 'I', 'dI'], 'odd %s' % name, settings=st)
    wb.save()
    page = _compare(qapp, m)
    page.kindCombo.setCurrentIndex(page.kindCombo.findData(X.CUT_KIND))
    qapp.processEvents()
    assert len(page.entries) == 2 + len(odd)
    by_label = {e.label: page.columns[e.rid] for e in page.entries}
    for name in ('none', 'empty', 'string', 'list'):
        assert by_label['odd %s' % name] == ('Pix x', 'I')              # the columns the row names
    _tick_all(page)
    assert len(page.shown()) == len(page.entries)
    ratios = page.ratios()                                              # draws without an exception
    first = page.columns[page.shown()[0].rid]
    assert all(page.columns[e.rid] == first for e, *_ in ratios)        # only the first's axis is divided
    assert {e.rid for e, *_ in ratios}.isdisjoint(e.rid for e in page.not_ratioed)
    assert page.not_ratioed                                             # the other axes are named, not divided
    page.draw()
    page.close()
    assert recorder.exceptions == []


def test_compare_names_the_quantity_and_unit_of_each_kind(qapp, recorder, tmp_path):
    """#639: the profiles' y axis reads Intensity and the x axis Qz (1/Å), as Reduce & fit; a cut keeps the axis it was
    saved with, with its y."""
    m = _two_profiles_and_cuts(qapp, tmp_path)
    page = _compare(qapp, m)
    ax = page.figO.axes[0]
    assert ax.get_ylabel() == 'Intensity' and page.figO.axes[1].get_xlabel() == 'Qz (1/Å)'
    page.ratioCheck.setChecked(False)
    qapp.processEvents()
    assert page.figO.axes[0].get_xlabel() == 'Qz (1/Å)'
    box = page.kindCombo
    box.setCurrentIndex(box.findData(X.CUT_KIND))
    qapp.processEvents()
    page.ratioCheck.setChecked(False)
    qapp.processEvents()
    ax = page.figO.axes[0]
    assert ax.get_ylabel() == 'I' and ax.get_xlabel() in ('β − α (deg)', 'Qz (Å⁻¹)')
    page.close()
    assert recorder.exceptions == []


def test_the_status_bar_clears_the_making_message_when_the_job_ends(qapp, recorder, tmp_path):
    """#639: "Making the GIOXS profiles …" stays in the status bar after the job has ended on every page."""
    spec = _set(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['gixos']
        m.select(list(SAMPLE))
        assert m.reduce()
        assert w.statusBar().currentMessage().startswith('Making the GIOXS profiles')
        _settle(qapp, m)
        assert m.error is None and m.result is not None
        assert 'Making the' not in w.statusBar().currentMessage()
        assert w.statusBar().currentMessage() == ''
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_name_chosen_with_the_ending_is_not_doubled(qapp, recorder, tmp_path):
    spec = _set(tmp_path)
    m = _model(qapp, spec, str(tmp_path / 'out'), background=tuple(BACKGROUND), aveframe=4)
    out = tmp_path / 'out'
    for chosen in ('pick_bg_gio.txt', 'pick_gio.txt', 'pick.txt', 'pick'):
        names = sorted(os.path.basename(p) for p in m.export(str(out / chosen)))
        assert 'pick_bg_gio.txt' in names and not any('.txt_' in n or '_bg_bg' in n for n in names), (chosen, names)
    assert recorder.exceptions == []
