"""The Experiment layout's every-scan list in the Input boxes: hidden by default, View > Every scan in Input shows it in
every experiment at once, and the choice is kept (owner, 2026-12-12, #595: "The experimental view scan selector is
cool but needs to be an option not default")."""
import pytest

from expgui import base as B
from lss_core import preferences

pytestmark = pytest.mark.usefixtures('qapp')

# the experiments whose Input box has the selector, and their pages that hold one
WITH_SELECTOR = (('alignment', 'raw'), ('alignment', 'reduce'), ('fluorescence', 'raw'), ('fluorescence', 'reduce'),
                 ('gid', 'raw'), ('gid', 'reduce'))


def _window(qapp, tmp_path):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.show()
    qapp.processEvents()
    return w


def _boxes(w):
    out = []
    for key in WITH_SELECTOR:
        box = w.pages[key].series
        assert box.scanList is not None and box.useButton is not None, key
        out.append(box)
    return out


def _shown(box):
    return box.scanList.isVisibleTo(box) and box.useButton.isVisibleTo(box)


def _hidden(box):
    return not box.scanList.isVisibleTo(box) and not box.useButton.isVisibleTo(box)


def test_hidden_on_fresh_preferences_shown_and_hidden_at_once_and_kept(qapp, recorder, tmp_path):
    assert preferences.load()[B.SCAN_SELECTOR_PREF] is False and not B.scan_selector_shown()
    w = _window(qapp, tmp_path)
    try:
        act = w.scanSelectorAction
        assert act.objectName() == 'expScanSelectorAction' and act.isCheckable() and not act.isChecked()
        from lss_core import addendum   # the words moved to the Addendum entry (tranche 4a)
        assert act.toolTip() and 'Off by default' in addendum.cached().entries['exp.session.scan-selector-action'].text
        assert act.property('addendum') == 'exp.session.scan-selector-action'
        from PyQt5.QtWidgets import QMenu
        assert act in w.findChild(QMenu, 'expViewMenu').actions()
        boxes = _boxes(w)
        assert all(_hidden(b) for b in boxes)
        # the Series box and the typed Scans field stay
        assert all(b.combo.isVisibleTo(b) and b.scansEdit.isVisibleTo(b) for b in boxes)
        act.setChecked(True)                                     # on: every experiment at once, no reopening
        qapp.processEvents()
        assert all(_shown(b) for b in boxes)
        assert preferences.load()[B.SCAN_SELECTOR_PREF] is True  # kept
        act.setChecked(False)
        qapp.processEvents()
        assert all(_hidden(b) for b in boxes) and preferences.load()[B.SCAN_SELECTOR_PREF] is False
        act.setChecked(True)
    finally:
        w.close()
    w2 = _window(qapp, tmp_path)                                 # a new window: the choice kept
    try:
        assert w2.scanSelectorAction.isChecked() and all(_shown(b) for b in _boxes(w2))
    finally:
        w2.close()
    assert recorder.exceptions == []


def test_a_second_window_follows_the_switch(qapp, recorder, tmp_path):
    w1, w2 = _window(qapp, tmp_path), _window(qapp, tmp_path)
    try:
        w1.scanSelectorAction.setChecked(True)
        qapp.processEvents()
        assert w2.scanSelectorAction.isChecked() and all(_shown(b) for b in _boxes(w2))
        B.set_scan_selector(False)                               # the core switch: both windows' menus follow
        qapp.processEvents()
        assert not w1.scanSelectorAction.isChecked() and not w2.scanSelectorAction.isChecked()
        assert all(_hidden(b) for b in _boxes(w1) + _boxes(w2))
    finally:
        w1.close()
        w2.close()
    assert recorder.exceptions == []

