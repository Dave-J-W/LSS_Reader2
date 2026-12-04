"""#170: the MCA tab's "Lines" choice marks an element's lines, their Si
escapes and the elastic and Compton lines on the spectrum. Display only:
hidden by default; the plot's limits, legend and curves are unchanged; a
line's tooltip shows on hover; labels that would overlap are hidden."""
import numpy as np
import pytest
from matplotlib.backend_bases import MouseEvent

import sweep
import synth
from lss_core.fitcore import xrf_lines

pytestmark = pytest.mark.gui


@pytest.fixture
def xf(window, qapp, tmp_path):
    spec, truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    window.prefs['auto_save'] = False
    qapp.processEvents()
    sweep._select_scans(window, qapp, None)
    sweep._select_images(window, qapp, [3, 4])
    return window


def _markers(ax):
    lines = [a for a in ax.lines if getattr(a, '_lss_tip', None)]      # matplotlib lists every Line2D there
    texts = [t for t in ax.texts if getattr(t, '_lss_marker', None) is not None]
    return lines, texts


def test_lines_marked_for_an_element(xf, qapp, recorder):
    w = xf
    canvas = w.ui.mcaPlotMplWidget.canvas
    ax = canvas.ax
    box = w.mcaLinesComboBox
    assert box.currentData() == '' and _markers(ax) == ([], [])          # hidden by default
    curves = list(ax.lines)
    lims = ax.get_xlim(), ax.get_ylim()
    legend = [t.get_text() for t in ax.get_legend().get_texts()] if ax.get_legend() else []
    box.setCurrentIndex(box.findData('Zn K'))
    qapp.processEvents()
    lines, texts = _markers(ax)
    want = {d['label']: 1000 * d['energy'] for d in xrf_lines.markers('Zn K', 10.0)}   # #Energy 10.0; the tab in eV
    assert sorted(t.get_text() for t in texts) == sorted(want)
    for line, t in zip(lines, texts):
        assert line.get_xdata()[0] == pytest.approx(want[t.get_text()])
    assert [l for l in ax.lines if l not in lines] == curves                     # no curve changed
    assert (ax.get_xlim(), ax.get_ylim()) == lims                                # nor the limits
    from mplwidget import data_curves
    assert not any(l in lines for l, _ in data_curves(ax))                       # nor Plot options' curves
    assert ([t.get_text() for t in ax.get_legend().get_texts()] if ax.get_legend() else []) == legend
    # a redraw of the spectra keeps one set of markers
    w.updateMcaPlotData()
    w.updateMCAPlotVline()
    assert len(_markers(ax)[0]) == len(want)
    # hover over Zn Kα: its tooltip
    canvas.draw()
    ka = [l for l, t in zip(*_markers(ax)) if t.get_text() == 'Zn Kα'][0]
    px, py = ax.transData.transform((8638.9, np.mean(ax.get_ylim())))
    canvas.show_marker_tip(MouseEvent('motion_notify_event', canvas, px, py))
    assert canvas._lss_shown_tip == ka._lss_tip and '8.639' in ka._lss_tip
    canvas.show_marker_tip(MouseEvent('motion_notify_event', canvas, px + 60, py))
    assert canvas._lss_shown_tip == ''
    # back to none
    box.setCurrentIndex(0)
    qapp.processEvents()
    assert _markers(ax) == ([], [])
    assert recorder.exceptions == []


def test_crowded_labels_are_hidden_and_come_back_on_zoom(xf, qapp, recorder):
    """Zn Kβ (9.572), Compton (9.808) and elastic (10.0) lie within 0.43 keV:
    on the whole spectrum some labels give way; zoomed to 9.4-10.1 keV, all show."""
    w = xf
    canvas = w.ui.mcaPlotMplWidget.canvas
    ax = canvas.ax
    w.mcaLinesComboBox.setCurrentIndex(w.mcaLinesComboBox.findData('Zn K'))
    qapp.processEvents()
    ax.set_xlim(0, 400000)                    # wide: many keV per label width (the axis in eV)
    canvas.draw()
    texts = _markers(ax)[1]
    shown = [t.get_text() for t in texts if t.get_visible()]
    assert 'Zn Kα' in shown and len(shown) < len(texts)                 # lines first; some hidden
    ax.set_xlim(9400, 10100)
    canvas.draw()
    near = {t.get_text(): t.get_visible() for t in texts if 9400 <= t.xy[0] <= 10050}
    assert near == {'Zn Kβ': True, 'Compton': True, 'elastic': True}
    assert all(not t.get_visible() for t in texts if not 9400 <= t.xy[0] <= 10100)   # out of view
    assert recorder.exceptions == []


def test_scatter_only_and_unknown_energy(xf, qapp, recorder):
    w = xf
    ax = w.ui.mcaPlotMplWidget.canvas.ax
    w.mcaLinesComboBox.setCurrentIndex(w.mcaLinesComboBox.findData('scatter'))
    qapp.processEvents()
    assert sorted(t.get_text() for t in _markers(ax)[1]) == ['Compton', 'Compton esc', 'elastic', 'elastic esc']
    for i in w.selectedMcaScanNums:                                     # no #Energy and no wavelength
        w.mcaPar[i].pop('Energy', None)
    for n in w.specPar:
        w.specPar[n].pop('Wavelength', None)
    assert w.mcaBeamEnergy() == (None, '')
    w.mcaLinesComboBox.setCurrentIndex(w.mcaLinesComboBox.findData('Zn K'))
    qapp.processEvents()
    texts = _markers(ax)[1]
    assert sorted(t.get_text() for t in texts) == ['Zn Kα', 'Zn Kα esc', 'Zn Kβ', 'Zn Kβ esc']
    assert 'unknown' in texts[0]._lss_tip
    assert recorder.exceptions == []
