"""#543 (found on real data by `pytest -m private`): a scan with no values in the chosen X or Y column (no data rows,
or #L naming more columns than its rows hold) made updateSpecPlotData read an unbound `x`, so the window said "The
scan(s) are not regular Spec scan" and logged the exception. Now the plot gets its title, the user is told which
columns are empty, and the next good scan plots as before."""
import numpy as np
import pytest

import sweep
import synth

pytestmark = pytest.mark.gui

X = np.linspace(-1, 1, 21)
COLS = ['sh', 'Seconds', 'Monc', 'Apex2']


def _spec(tmp_path, bad):
    good = np.column_stack([X, X * 0 + 1, X * 0 + 1e5, 400 + 100 * np.exp(-X ** 2 / 0.1)])
    if bad == 'no rows':
        rows = np.empty((0, len(COLS)))
    else:                                   # 'short rows': #L names one column more than the rows hold
        rows = good[:, :-1]
    text = [synth.spec_scan(1, 'n', COLS, rows, command='ascan sh -1 1 20 1', image=False),
            synth.spec_scan(2, 'n', COLS, good, command='ascan sh -1 1 20 1', image=False)]
    return synth.write_spec(str(tmp_path / 'n'), text)


@pytest.mark.parametrize('bad', ['no rows', 'short rows'])
def test_a_scan_without_the_chosen_column_says_so_and_does_not_raise(window, qapp, recorder, tmp_path, bad):
    w = window
    w.openSpecFile(fname=_spec(tmp_path, bad))
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, [w.scanRow(1)])
    qapp.processEvents()
    said = ' '.join(recorder.messages)
    assert 'not regular Spec scan' not in said
    assert 'no values in column' in said
    assert w.ui.specPlotMplWidget.canvas.ax.get_title().startswith('File: ')
    assert w.specFit is None
    sweep._select_scans(w, qapp, [w.scanRow(2)])         # the next good scan plots as before
    qapp.processEvents()
    drawn = w.ui.specPlotMplWidget.canvas.ax.containers[0].lines[0].get_xdata()
    assert np.allclose(drawn, X)
    assert recorder.exceptions == []
