"""The frequent windows are docks (F95 B10; owner, 2026-11-23, Q-UI-B10:
"Dock the frequent ones (burn, worksheet, fit options as docks or side
panels)"): the GID worksheet and the cut fit's options on the right, tabbed together (the MCA's Fit options were a dock
too, until #738 Task 5b made them the MCA tab's Fit setup sub-tab); each in a
scroll area, so a dock never forces the window wider; Close hides the dock;
a dock can float as a window of its own. The burn test was a dock under the tab area until 2026-11-30; it is a
tab of its own since (the owner, #302: "Let's make it a full-fledged tab instead")."""
import pytest
from PyQt5.QtCore import Qt

import sweep
import synth

pytestmark = pytest.mark.gui


def _burn(w, qapp, tmp_path):
    spec = synth.make_burn_dataset(tmp_path / 'burn')
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp)
    w.ui.pilBurnPushButton.click()
    qapp.processEvents()


def test_the_burn_test_is_a_tab_after_gid(window, qapp, recorder, tmp_path):
    """#302: the burn test's page in the Burn test tab, after Pilatus and GID, in a scroll area; built again by
    each Burn Test, in the same tab; no Close button (another tab is chosen instead); no dock."""
    w = window
    _burn(w, qapp, tmp_path)
    tabs = w.ui.PlotWidget
    k = tabs.indexOf(w.ui.pilatusTab)
    assert [tabs.tabText(k + 1), tabs.tabText(k + 2)] == ['GID', 'Burn test']
    assert tabs.currentWidget() is w.burnTab and w.burnTab.widget() is w.uipdburn
    assert w.uipdburn.isWindow() is False and not w.uipdburn.closePushButton.isVisible()
    assert w.burnTab.minimumSizeHint().width() < 600                     # the scroll area: not 1943 px
    assert 'burn' not in getattr(w, 'docks', {})
    first = w.uipdburn
    tabs.setCurrentWidget(w.ui.pilatusTab)
    w.ui.pilBurnPushButton.click()                                        # again: the same tab, a new page in it
    qapp.processEvents()
    assert tabs.currentWidget() is w.burnTab and w.burnTab.widget() is w.uipdburn and w.uipdburn is not first
    assert recorder.exceptions == []


def test_with_the_panes_on_show_the_burn_test_leaves_them_alone(window, qapp, recorder, tmp_path):
    w = window
    w.messageDock.show()
    qapp.processEvents()
    _burn(w, qapp, tmp_path)
    assert w.messageDock.isVisible() and w.ui.PlotWidget.currentWidget() is w.burnTab
    assert recorder.exceptions == []


def test_the_fit_options_are_a_side_panel_and_the_mcas_a_sub_tab(loaded, qapp, recorder):
    """The cut fit's options dock on the right; the MCA's Fit options were docked beside them (tabbed together) until
    #738 Task 5b, and are the MCA tab's Fit setup sub-tab since, which "Fit options..." brings forward."""
    w = loaded
    w.showCutFitOptions()
    w.showMcaFitOptions()
    qapp.processEvents()
    cut = w.docks['cutfit']
    host = w.paneHost
    assert host.dockWidgetArea(cut) == Qt.RightDockWidgetArea and 'mcafit' not in w.docks
    assert w.ui.PlotWidget.currentWidget() is w.ui.mcaTab and w.mcaSubTabs.currentWidget() is w.mcaFitSetup
    assert w.mcaFitSetup.isVisible() and cut.windowTitle() == 'Peak fit options'
    cut.setFloating(True)                                                 # a window of its own, when wanted
    qapp.processEvents()
    assert cut.isFloating() and w.cutFitDialog.isVisible()
    cut.setFloating(False)
    w.showCutFitOptions()                                                 # shown again: the same dock, raised
    qapp.processEvents()
    assert w.docks['cutfit'] is cut and cut.isVisible()
    assert recorder.exceptions == []


def test_the_sweep_still_finds_the_docked_windows(window, qapp, recorder, tmp_path):
    """The crash sweep presses the buttons of every visible dialog: a docked
    one is still a visible QDialog child of the window."""
    w = window
    _burn(w, qapp, tmp_path)
    assert w.uipdburn in sweep._visible_dialogs(w)
    assert 'click:burnAnalysePushButton' in sweep.controls(w)
    assert recorder.exceptions == []
