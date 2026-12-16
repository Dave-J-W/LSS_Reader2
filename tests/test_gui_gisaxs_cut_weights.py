"""The main window's first GISAXS cut builds its regridding weights in a worker (#684): ``GISAXSMap.W`` is made on first
use (``find_simplex`` over every cell), which on a Pilatus 1M paused the window, so the cut hands ``GISAXSMap.prepare``
to ``runInBackground`` ('GISAXS cut weights', a thread) when the map is not yet ``ready``. A second cut of the same map
starts no task; a cancelled build leaves no cut and no message."""
import numpy as np
import pytest

import sweep
import test_gisaxs_core as core
from lss_core import gisaxs as gisaxsmod
from lss_core import progress as progressmod

LABEL = 'GISAXS cut weights'


def _show(w, qapp):
    sweep._select_scans(w, qapp, [1])
    sweep._select_images(w, qapp, [0])
    w.flushPendingSelection()
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()
    i = w.ui.gisaxsComboBox.findText('Show GISAXS')
    w.ui.gisaxsComboBox.setCurrentIndex(i)
    w.ui.gisaxsComboBox.activated.emit(i)
    qapp.processEvents()


def _band(m):
    qz = m.qz[:, 0]
    return float(qz[len(qz) // 3]), float(qz[len(qz) // 2])


def _cut(w, band):
    w.ui.pilCutDirComboBox.setCurrentIndex(0)
    w.ui.pilIntRangeLineEdit.setText('%r:%r' % band)
    w.cutData = None
    w.updatePilGIDCutData()


@pytest.mark.gui
def test_the_first_cut_builds_its_weights_in_the_background(loaded, qapp, recorder, monkeypatch):
    w = loaded
    _show(w, qapp)
    m = w.pilGisaxsMap
    assert w.pilGISAXSshow == 1 and not m.ready
    band = _band(m)
    labels = []
    real = w.runInBackground

    def recording(label, fn, *a, **k):
        labels.append(label)
        return real(label, fn, *a, **k)
    monkeypatch.setattr(w, 'runInBackground', recording)
    _cut(w, band)
    assert labels == [LABEL] and m.ready
    assert np.array_equal(w.cutData, gisaxsmod.cut(m, 'H', band))
    _cut(w, band)
    assert labels == [LABEL]                                   # the weights are made: no second task
    assert np.array_equal(w.cutData, gisaxsmod.cut(m, 'H', band))
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_cancelled_build_leaves_no_cut_and_no_message(loaded, qapp, recorder, monkeypatch):
    w = loaded
    _show(w, qapp)
    m = w.pilGisaxsMap
    band = _band(m)
    seen = []

    def cancelled(label, fn, *a, **k):
        seen.append(label)
        raise progressmod.Cancelled()
    monkeypatch.setattr(w, 'runInBackground', cancelled)
    before = len(recorder.messages)
    _cut(w, band)
    assert seen == [LABEL] and w.cutData is None and not m.ready
    assert len(recorder.messages) == before
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_map_shown_during_the_build_gets_no_cut_of_the_old_one(loaded, qapp, recorder, monkeypatch):
    """The window handles events while the weights are built, so another map can be shown meanwhile; the cut asked of
    the old map is then dropped, not drawn as the new one's (#684 review)."""
    w = loaded
    _show(w, qapp)
    m = w.pilGisaxsMap
    band = _band(m)
    other = gisaxsmod.qmap(np.array(w.sumData), np.array(w.sumErrData), m.geometry)
    real = w.runInBackground

    def swapped(label, fn, *a, **k):
        out = real(label, fn, *a, **k)
        w.pilGisaxsMap = other                                 # as if Show GISAXS ran while the task was waited for
        return out
    monkeypatch.setattr(w, 'runInBackground', swapped)
    _cut(w, band)
    assert m.ready and not other.ready and w.cutData is None
    assert recorder.exceptions == []


def test_a_map_is_ready_once_prepared():
    g = core._geometry(20.0)
    m = gisaxsmod.qmap(*core._frame(np.random.default_rng(7), g), g)
    assert m.ready is False
    assert m.prepare() is m and m.ready is True
    assert m.prepare(None) is m
