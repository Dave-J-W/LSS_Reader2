"""#420 (owner, 2026-12-04: "Keep the error terms separate as this is more controlled"): after Fit lines, where
the line's width was fitted on the series' sum, each row of the list shows dI_width, the area's error from the
uncertainty of that width, as its own column beside dI (never folded into it), with a tooltip saying it is common to
the series; Export writes it to <name>_flu_width.txt as scripting's save does. A Merge or a deleted row drops it (it
belongs to the rows Fit lines made)."""
import numpy as np
import pytest

import sweep
import synth

pytestmark = pytest.mark.gui

# #439: Fit lines over the line's own window (5.6-7.2 keV) in quick, 0.1-0.2 s a fit; over the whole spectrum, the
# Range as it ships (0:100000 eV), 5-10 s a fit here and up to 20 s on CI, nightly (slow)
RANGES = [pytest.param('5600:7200', id='line'), pytest.param(None, id='whole', marks=pytest.mark.slow)]


@pytest.fixture
def xf(window, qapp, tmp_path):
    spec, truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    window.prefs['auto_save'] = False
    qapp.processEvents()
    sweep._select_scans(window, qapp, None)
    sweep._select_images(window, qapp, None)
    return window


@pytest.mark.parametrize('rng', RANGES)
def test_the_width_error_is_its_own_column_and_file(xf, qapp, recorder, tmp_path, rng):
    w = xf
    if rng:
        w.ui.mcaRanLineEdit.setText(rng)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    we, step = w.mcaLineWidthErr
    rows = w.mcaIntData
    assert len(we) == len(rows) and all(v >= 0 for v in we)
    lw = w.ui.mcaDataListWidget
    for i in range(lw.count()):
        cells = lw.item(i).text().split('\t')
        assert cells[2] == '%.4e' % rows[i][4]                          # dI as before, the width not folded in
        assert cells[3] == 'dI_width %.4e' % (we[i] / step)             # beside it
        assert 'common to every spectrum of the series' in lw.item(i).toolTip()
    recorder.save_name = str(tmp_path / 'run')
    w.mcaSaveIntData()
    wid = np.loadtxt(str(tmp_path / 'run_flu_width.txt'))
    flu = np.loadtxt(str(tmp_path / 'run_flu.txt'))
    assert wid[:, :3] == pytest.approx(flu)                             # x, I, dI as _flu.txt
    assert wid[:, 3] == pytest.approx(np.array(we) / step)
    w.mcaIntData = list(w.mcaIntData)[:-1]                              # the rows changed (as a delete does)
    w.updateMcaInt()
    assert w.mcaWidthErrOf(0) is None and 'dI_width' not in lw.item(0).text()
    assert recorder.exceptions == []


@pytest.mark.parametrize('rng', RANGES)
def test_no_width_column_where_the_width_is_not_fitted_on_the_sum(xf, qapp, recorder, rng):
    w = xf
    if rng:
        w.ui.mcaRanLineEdit.setText(rng)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    w.mcaLineWidthErr = None                                            # the fallback, the detector's width
    w.updateMcaInt()
    assert all('dI_width' not in w.ui.mcaDataListWidget.item(i).text() for i in range(w.ui.mcaDataListWidget.count()))
    assert recorder.exceptions == []
