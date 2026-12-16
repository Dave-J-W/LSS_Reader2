"""The GISAXS view's "use SPEC values" box and its direct-beam column (#676, the task about the window's SPEC-values
column line that always failed, silently). The map has always used the column (NCOLS - 1) - DBPos, as the frames view
(``pilGeometry``) and the core (``Experiment.gisaxs``) do; the line meant to set NCOLS - DBPos raised a TypeError that
a bare except swallowed, and the DBPos box was given that column, one off the one used. Now the box shows the column
the map uses, so unticking the box with the values it shows leaves the map where it was."""
import numpy as np
import pytest

from test_gui_gisaxs_cut_weights import _show


def _show_again(w, qapp):
    i = w.ui.gisaxsComboBox.findText('Show GISAXS')
    w.ui.gisaxsComboBox.setCurrentIndex(i)
    w.ui.gisaxsComboBox.activated.emit(i)
    qapp.processEvents()


@pytest.mark.gui
def test_the_box_shows_the_column_the_map_uses(loaded, qapp, recorder):
    w = loaded
    w.ui.pilSpecCheckBox.setChecked(True)
    _show(w, qapp)
    assert w.pilGISAXSshow == 1
    dbpos = w.pilSelectedX[0]
    column = float(w.pilatus.NCOLS) - 1 - dbpos
    assert w.xcenter[0] == column                              # the map's column, (NCOLS - 1) - DBPos
    assert w.pilGisaxsMap.geometry.xcenter == column
    shown = w.ui.pilDBPosLineEdit.text().split(',')
    assert float(shown[0]) == column and float(shown[1]) == w.pilSelectedY[0]
    assert recorder.exceptions == []


@pytest.mark.gui
def test_unticking_the_box_with_the_values_shown_keeps_the_map(loaded, qapp, recorder):
    w = loaded
    w.ui.pilSpecCheckBox.setChecked(True)
    _show(w, qapp)
    before = w.pilGisaxsMap
    w.ui.pilSpecCheckBox.setChecked(False)                     # the typed fields now hold what the box showed
    qapp.processEvents()
    _show_again(w, qapp)
    after = w.pilGisaxsMap
    assert after is not before
    assert after.geometry.xcenter == before.geometry.xcenter
    assert after.geometry.ycenter == before.geometry.ycenter
    assert np.array_equal(after.data, before.data) and np.array_equal(after.error, before.error)
    assert recorder.exceptions == []
