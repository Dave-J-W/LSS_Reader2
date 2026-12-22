"""#739 width law C as a switch (the owner, 2026-12-21: "Just make it optional, and on by default it seems to generally
improve"): Fit setup's Width part shows "Line width follows the count rate", on by default, and turning it off where
the law acts makes Fit lines' command say so; on again, the words go. The fit code's side (the plan, the recipe, the
fits) is tested in tests/test_width_law_switch.py; this file tests the window's control.

Public or synthetic data only: the synthetic SPEC file of the ``loaded`` fixture."""
import pytest
from PyQt5.QtWidgets import QWidget

import sweep
from lss_core import fitlines

pytestmark = pytest.mark.gui

ROW = 'width.rate_law'


def _tab(w):
    """The Fit setup sub-tab, brought forward by "Fit options..."."""
    w.showMcaFitOptions()
    return w.mcaFitSetup


def _fit(w, qapp, dataset):
    sweep.state_mca_frames(w, qapp, dataset)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()


def test_the_switch_sits_in_the_width_part_on_by_default_with_its_entry(window, recorder):
    w = window
    c = _tab(w).control(ROW)
    assert c.objectName() == 'fitSetup_width_rate_law'
    assert c.value() is True and c.isEnabled()                    # on by default, never greyed (live and inert)
    assert c.toolTip().startswith('Line width follows the count rate.')
    assert c.property('addendum') == 'mca.fit-setup.width'        # F1 opens the Width entry, which explains it
    assert w.findChild(QWidget, 'fitSetupPart_width').isAncestorOf(c)
    assert recorder.exceptions == []


def test_off_where_the_law_acts_the_command_says_so_and_on_again_the_words_go(loaded, qapp, dataset, recorder):
    """Width from the detector: the law acts on every fit (a series holds its own width at the law), so off is
    said in the command, and the switch's value is the window's preset's."""
    w = loaded
    w.prefs['auto_save'] = False
    t = _tab(w)
    t.control('sum.width').set_value('detector')
    _fit(w, qapp, dataset)
    assert fitlines.LAW_OFF_WORDS not in w.command
    t.control(ROW).set_value(False)
    assert w.prefs['mca_preset']['width']['rate_law'] is False
    _fit(w, qapp, dataset)
    assert fitlines.LAW_OFF_WORDS in w.command
    t.control(ROW).set_value(True)
    assert w.prefs['mca_preset']['width']['rate_law'] is True
    _fit(w, qapp, dataset)
    assert fitlines.LAW_OFF_WORDS not in w.command
    assert recorder.exceptions == []
