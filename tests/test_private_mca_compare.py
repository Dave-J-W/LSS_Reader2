"""#636 §4 (the compare view of #636, the task that puts the MCA fit options into presets) on the owner's real
seven-element scans (private data, not in the repository; AGENTS.md rule 16): the window's Compare presets with the
real fitcore.presets.compare, the default picks, on the first listed scan (tests/test_private_mca_elements.py's list).
Skipped where the data are absent (CI).

The preset in use, compared, must give Fit lines' own combined areas where the line stands. Fit lines' rows carry the
pile-up correction (#421, the high-rate correction, on by default for the seven-element Xspress3X's files) and
compare's numbers do not (it scales every preset alike), so the preset's fit is converted with the window's correction
(``mcaLinePileup``), as Element checks' preset selector converts it."""
import numpy as np
import pytest

from test_private_mca_elements import NO_LIST, SCANS, _first_in_window
from lss_core import mcacompare as MC
from views import mcacompare as CV


@pytest.mark.gui
@pytest.mark.slow
@pytest.mark.private
@pytest.mark.skipif(not SCANS, reason=NO_LIST)
@pytest.mark.skipif(not MC.available(), reason="before gidder's sync")
def test_compare_presets_on_the_first_listed_scan(window, qapp, recorder, tmp_path):
    from PyQt5.QtWidgets import QComboBox, QPushButton
    w, fit_lines = _first_in_window(window, qapp, tmp_path)
    fit_lines(True)
    d = w.mcaElementsData
    assert d is not None and len(d.elements) == 7
    tabs = w.mcaSubTabs
    names = [tabs.tabText(i) for i in range(tabs.count())]
    tabs.setCurrentIndex(names.index(CV.NAME))
    qapp.processEvents()
    w.findChild(QPushButton, 'mcaComparePushButton').click()
    qapp.processEvents()
    cd = w.mcaCompareData
    assert cd is not None and not cd.stopped and cd.drawn() == list(cd.names), cd.failed_names()
    used = w.mcaCompareUsed
    # the preset in use, compared, gives Fit lines' own combined areas where the line stands
    strong = np.isfinite(d.total_I) & np.isfinite(d.total_dI) & (d.total_I > 20 * d.total_dI)
    ed = MC.elements_data_of(cd, used, cd.x['q'], cd.x['energy'], pileup=getattr(w, 'mcaLinePileup', None))
    assert ed is not None
    np.testing.assert_allclose(ed.combined_I[strong], d.combined_I[strong], rtol=1e-9)
    picker = w.findChild(QComboBox, 'mcaMetaPagePicker1')
    for k in range(len(CV.COMPARE)):
        picker.setCurrentIndex(k)
        qapp.processEvents()
        e = w.mcaCheckShown()
        texts = [t.get_text() for ax in e['canvas'].figure.axes for t in ax.texts]
        assert CV.WAITS_TEXT not in texts and CV.AGAIN not in texts
    assert recorder.exceptions == []
