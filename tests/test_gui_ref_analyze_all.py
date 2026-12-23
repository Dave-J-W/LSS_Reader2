"""#839 (main man, 2026-12-23): Analyze All analyses and accepts every Qz of the list once each, in the list's
order, whichever Qz is selected when it is pressed. Before, it analysed the selected Qz and then the list from its
second row on, so with any Qz but the first selected, the first was never analysed and the selected one was
accepted twice."""
import pytest

import sweep

pytestmark = pytest.mark.gui


def _qz_list(w):
    from reftab import itemQz
    lst = w.ui.refQzListWidget
    return [itemQz(lst.item(i)) for i in range(lst.count())]


@pytest.mark.parametrize('row', [0, 2], ids=['first selected', 'third selected'])
def test_analyze_all_runs_each_qz_once_in_order(loaded, qapp, recorder, tmp_path, row):
    w = loaded
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    sweep._select_scans(w, qapp, [0, 1])
    sweep._select_images(w, qapp)
    w.ui.PlotWidget.setCurrentWidget(w.ui.refTab)
    qapp.processEvents()
    lst = w.ui.refQzListWidget
    assert lst.count() > 2
    lst.item(row).setSelected(True)
    qapp.processEvents()
    w.ui.refAnalyzeAllPushButton.click()
    qapp.processEvents()
    want = _qz_list(w)
    assert [r[0] for r in w.refData] == want
    assert w.ui.refDataListWidget.count() == len(want)
    assert recorder.exceptions == []
