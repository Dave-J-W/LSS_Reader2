"""The Timeline on the Experiment layout's Session page (the owner, 2026-12-23: "Embed the Timeline"): opened from the
main window, the page's first panel is that window's Timeline, live (TimelineTab.add_follower). Public data only: the
NX school file."""
import os
import time

import pytest

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


def _settle(qapp, until, seconds=20):
    end = time.time() + seconds
    while not until() and time.time() < end:
        qapp.processEvents()
        time.sleep(0.01)
    return until()


@pytest.fixture
def layout(window, qapp, tmp_path):
    """The main window on the NX file (another tab than the Timeline on show), and its Experiment layout on the
    Session page."""
    window.resize(1600, 1000)
    window.show()
    window.openSpecFile(fname=NX)
    window.directory = str(tmp_path)
    qapp.processEvents()
    exp = window.showExperimentLayouts()
    exp.resize(1400, 900)
    exp.goto('session', '')
    qapp.processEvents()
    yield window, exp
    exp.close()


@needs_nx
def test_the_session_page_shows_the_main_windows_timeline_live(layout, qapp, recorder):
    w, exp = layout
    tab = exp.sessionTimeline
    assert tab is not None and tab in w.timelineTab.followers and tab.objectName() == 'expSessionTimeline'
    assert w.ui.PlotWidget.currentWidget() is not w.timelineTab          # read for the page alone
    assert 'live' in exp.pages[('session', '')].today['Timeline: scans, results, notes, resets'].text()
    assert _settle(qapp, lambda: tab.view.timeline is not None)
    assert w.timelineOnShow()
    assert sorted(tab.view.items['scans']) == sorted(w.timelineTab.view.items['scans']) == list(range(1, 16))
    assert tab.infoLabel.text() == w.timelineTab.infoLabel.text() and tab.infoLabel.text().startswith('20260923')
    assert [tab.envComboBox.itemText(i) for i in range(tab.envComboBox.count())] == \
        [w.timelineTab.envComboBox.itemText(i) for i in range(w.timelineTab.envComboBox.count())]
    assert recorder.exceptions == []


@needs_nx
def test_its_clicks_and_answers_act_in_the_main_window(layout, qapp, recorder):
    w, exp = layout
    tab = exp.sessionTimeline
    assert _settle(qapp, lambda: tab.view.timeline is not None)
    tab.view.scanClicked.emit(10)
    qapp.processEvents()
    assert list(w.selectedScanNums) == [10]
    (event, _line, _label), = tab.view.items['set_zero']
    tab.view.answerGiven.emit(event.t, event.after_scan, 'same sample')     # saved, and drawn on both
    assert _settle(qapp, lambda: tab.view.items['set_zero'][0][2].text() == 'same sample')
    assert w.timelineTab.view.items['set_zero'][0][2].text() == 'same sample'
    assert recorder.exceptions == []


@needs_nx
def test_dose_and_environment_are_the_main_windows(layout, qapp, recorder):
    w, exp = layout
    tab, lead = exp.sessionTimeline, w.timelineTab
    assert _settle(qapp, lambda: tab.view.timeline is not None)
    tab.envComboBox.setCurrentIndex(0)
    tab.envComboBox.activated.emit(0)                                    # "none" chosen on the page
    assert _settle(qapp, lambda: lead.envComboBox.currentIndex() == 0 and tab.view.env is None)
    assert lead.view.env is None
    lead.doseCheckBox.setChecked(not lead.doseCheckBox.isChecked())      # the main window's Dose: the page's too
    assert tab.doseCheckBox.isChecked() == lead.doseCheckBox.isChecked()
    tab.doseCheckBox.setChecked(not tab.doseCheckBox.isChecked())        # and the page's: the main window's
    assert tab.doseCheckBox.isChecked() == lead.doseCheckBox.isChecked()
    _settle(qapp, lambda: False, seconds=0.5)
    assert recorder.exceptions == []


@needs_nx
def test_its_zoom_is_its_own(layout, qapp, recorder):
    w, exp = layout
    tab, lead = exp.sessionTimeline, w.timelineTab
    assert _settle(qapp, lambda: tab.view.timeline is not None)
    lead.view.fit_all()
    before = lead.view.visible_span()
    tab.view.scale(4.0, 1.0)
    qapp.processEvents()
    assert abs(lead.view.visible_span() - before) < 1e-6 * before
    assert recorder.exceptions == []


def test_opened_alone_the_page_keeps_its_illustration(qapp, tmp_path, recorder):
    from expgui import window as W
    exp = W.ExperimentWindow(None, None, 'experiment', str(tmp_path))
    assert exp.sessionTimeline is None and exp.pages[('session', '')].live == {}
    exp.close()
    assert recorder.exceptions == []
