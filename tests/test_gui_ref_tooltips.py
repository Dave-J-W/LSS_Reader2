"""#839 item 3: every control of the Reflectivity tab says what it does when hovered. The tab's fingerprint (#838,
tests/reference/ref_tab.json) found about 30 with no tooltip after the ref* methods moved to reftab.py (#525)."""
import pytest
from PyQt5.QtWidgets import (QAbstractButton, QAbstractSpinBox, QComboBox, QLineEdit, QListWidget, QTabBar,
                             QTableWidget)

pytestmark = pytest.mark.gui


def _controls(w):
    for c in w.ui.refTab.findChildren((QAbstractButton, QComboBox, QLineEdit, QAbstractSpinBox, QListWidget,
                                       QTableWidget)):
        if not c.objectName() or c.objectName().startswith('qt_'):
            continue                    # Qt's own parts (a tab bar's scroll buttons, a spin box's field)
        if isinstance(c, QLineEdit) and isinstance(c.parent(), (QComboBox, QAbstractSpinBox)):
            continue
        if isinstance(c.parent(), QTabBar):
            continue                    # a tab bar's own scroll arrows: CI's Qt names them ScrollLeftButton and
            #                             ScrollRightButton (this PC's leaves them unnamed); Qt's, not the tab's
        yield c


def test_every_control_of_the_reflectivity_tab_has_a_tooltip(window, qapp, recorder):
    w = window
    w.ui.PlotWidget.setCurrentWidget(w.ui.refTab)
    w.show()
    qapp.processEvents()
    names = [c.objectName() for c in _controls(w)]
    assert len(names) > 40                          # the walk sees the tab
    assert [c.objectName() for c in _controls(w) if not c.toolTip().strip()] == []
    assert recorder.exceptions == []


def test_qc_and_qoff_point_to_their_addendum_entries(window):
    assert window.ui.refQcLineEdit.property('addendum') == 'ref.subphase'
    assert window.ui.refQoffLineEdit.property('addendum') == 'ref.qoff-mode'
