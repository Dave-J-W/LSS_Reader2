"""#170: the MCA tab's "Lines" choice marks an element's lines, their Si
escapes and the elastic and Compton lines on the spectrum. Display only:
hidden by default; the plot's limits, legend and curves are unchanged; a
line's tooltip shows on hover; labels that would overlap are hidden."""
import numpy as np
import pytest

import panelpix
import spectrapix as sx             # PyQt5 first (in spectrapix), then pyqtgraph (skill)
import pyqtgraph as pg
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
    window.resize(1600, 1000)                  # room to place labels and to point at a line (#475)
    qapp.processEvents()
    sweep._select_scans(window, qapp, None)
    sweep._select_images(window, qapp, [3, 4])
    return window


def _markers(w):
    """The markers drawn (the panel's state) and the items in its view that carry a tooltip (lines and labels)."""
    p = w.mcaSpectra
    return p.state()['markers'], [i for i in p.vb.childGroup.childItems() if getattr(i, '_lss_tip', None)]


def test_lines_marked_for_an_element(xf, qapp, recorder):
    w = xf
    p = w.mcaSpectra
    box = w.mcaLinesComboBox
    assert box.currentData() == '' and _markers(w) == ([], [])          # hidden by default
    others = lambda: [i for i in p.vb.childGroup.childItems() if not hasattr(i, '_lss_tip')]
    drawn = others()                                                     # every item in the view but the markers
    before = p.state()
    redraws = []
    real = p._apply
    p._apply = lambda: (redraws.append(1), real())                     # the spectra drawn again (show_plot)
    box.setCurrentIndex(box.findData('Zn K'))
    qapp.processEvents()
    del p._apply
    assert redraws == []                                                 # markers only: nothing else drawn again
    marks, items = _markers(w)
    want = {d['label']: 1000 * d['energy'] for d in xrf_lines.markers('Zn K', 10.0)}   # #Energy 10.0; the tab in eV
    assert sorted(m['label'] for m in marks) == sorted(want)
    for m in marks:
        assert m['energy'] == pytest.approx(want[m['label']])                  # handed in, and drawn there:
        assert m['x'] == pytest.approx(want[m['label']])                       # its line's x (a linear axis in eV)
    assert sorted(i.value() for i in items if isinstance(i, pg.InfiniteLine)) ==         pytest.approx(sorted(want.values()))                                    # the lines in the view
    after = p.state()
    for key in ('spectra', 'fits', 'legend'):                                   # no curve changed, nor the legend
        assert panelpix.same(after[key], before[key]), key
    now = others()
    assert len(now) == len(drawn) and all(a is b for a, b in zip(now, drawn))   # the same items: none made again
    assert after['view'] == before['view']                                      # nor the limits
    names = p.curve_names()                                                     # Plot options' curves:
    assert names == [s['label'] for s in before['spectra']] + [f['name'] for f in before['fits']]
    assert not set(want) & set(names)                                           # no marker among them
    assert not [i for i in sx.view_items(p, pg.PlotCurveItem) if hasattr(i, '_lss_tip')]   # nor drawn as a curve
    # a redraw of the spectra keeps one set of markers
    w.updateMcaPlotData()
    w.updateMCAPlotVline()
    marks, items = _markers(w)
    assert len(marks) == len(want) and len(items) == 2 * len(want)              # a line and a label each, once
    # hover over Zn Kα: its tooltip
    ka = [m for m in marks if m['label'] == 'Zn Kα'][0]
    sx.move(p, 8638.9, np.mean(p.vb.viewRange()[1]))
    assert p.tip_shown == ka['tip'] and '8.639' in ka['tip']
    sx.move(p, 8638.9, np.mean(p.vb.viewRange()[1]), dx=60)
    assert p.tip_shown == ''
    # back to none
    box.setCurrentIndex(0)
    qapp.processEvents()
    assert _markers(w) == ([], [])
    assert recorder.exceptions == []


def test_crowded_labels_are_hidden_and_come_back_on_zoom(xf, qapp, recorder):
    """Zn Kβ (9.572), Compton (9.808) and elastic (10.0) lie within 0.43 keV:
    on the whole spectrum some labels give way; zoomed to 9.4-10.1 keV, all show."""
    w = xf
    p = w.mcaSpectra
    w.mcaLinesComboBox.setCurrentIndex(w.mcaLinesComboBox.findData('Zn K'))
    qapp.processEvents()
    y = p.view_range()[1]
    p.user_zoom(((0.0, 400000.0), y))         # wide: many keV per label width (the axis in eV)
    marks = _markers(w)[0]
    shown = [m['label'] for m in marks if m['shown']]
    assert 'Zn Kα' in shown and len(shown) < len(marks)                 # lines first; some hidden
    p.user_zoom(((9400.0, 10100.0), y))
    marks = _markers(w)[0]
    near = {m['label']: m['shown'] for m in marks if 9400 <= m['energy'] <= 10050}
    assert near == {'Zn Kβ': True, 'Compton': True, 'elastic': True}
    assert all(not m['shown'] for m in marks if not 9400 <= m['energy'] <= 10100)   # out of view
    assert recorder.exceptions == []


def test_scatter_only_and_unknown_energy(xf, qapp, recorder):
    w = xf
    w.mcaLinesComboBox.setCurrentIndex(w.mcaLinesComboBox.findData('scatter'))
    qapp.processEvents()
    assert sorted(m['label'] for m in _markers(w)[0]) == ['Compton', 'Compton esc', 'elastic', 'elastic esc']
    for i in w.selectedMcaScanNums:                                     # no #Energy and no wavelength
        w.mcaPar[i].pop('Energy', None)
    for n in w.specPar:
        w.specPar[n].pop('Wavelength', None)
    assert w.mcaBeamEnergy() == (None, '')
    w.mcaLinesComboBox.setCurrentIndex(w.mcaLinesComboBox.findData('Zn K'))
    qapp.processEvents()
    marks = _markers(w)[0]
    assert sorted(m['label'] for m in marks) == ['Zn Kα', 'Zn Kα esc', 'Zn Kβ', 'Zn Kβ esc']
    assert 'unknown' in marks[0]['tip']
    assert recorder.exceptions == []
