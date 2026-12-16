"""The MCA tab's plots (owner, 2026-12-01, testing the 2026-11-30 build):

- "check that 1D plots are accurately displaying data and fits": every curve
  Fit lines draws lies on the energy axis of its spectrum, peaks at the
  fitted centre, and is drawn times the spectrum's Offset factor;
- "double the line width of the fitted function";
- Plot options, This plot: a change "loses its zoom due to redraw" and "the
  fitted function plot line disappears completely": both kept now;
- "allow me to adjust the split" between the spectra and the integrals;
- the Range field "is not saved between datasets": one value for all files,
  kept between sessions;
- the lower pane after Fit lines or Sum All shows all the new reduced data
  ("autoscale ... rather than try and remember some zoom setting")."""
import os

import numpy as np
import pytest

import mplwidget
import sweep
import synth
from lss_core import preferences

pytestmark = pytest.mark.gui

WINDOW = '5600:7200'           # eV: the MCA tab's unit for every file (owner, 2026-12-01)
EV = 1000.0                    # the tab's eV per the core's keV


@pytest.fixture
def xf(window, qapp, tmp_path):
    spec, truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    window.prefs['auto_save'] = False
    window.ui.PlotWidget.setCurrentWidget(window.ui.mcaTab)
    qapp.processEvents()
    sweep._select_scans(window, qapp, None)
    sweep._select_images(window, qapp, [2, 3, 4])
    window.ui.mcaRanLineEdit.setText(WINDOW)
    return window


def _fits(w, kind=None):
    """Fit lines' curves as the spectra panel draws them (#475): its state's fits with a key (n, kind)."""
    return [f for f in w.mcaSpectra.state()['fits'] if f.get('key') is not None
            and (kind is None or f['key'][1] == kind)]


def _spectrum(w, n):
    """Spectrum ``n`` as drawn (its label starts with n + 1, as the legend's)."""
    return [s for s in w.mcaSpectra.state()['spectra'] if s['label'].startswith('%d ' % (n + 1))][0]


def _int_points(w):
    ax = w.ui.mcaIntPlotMplWidget.canvas.ax
    ys = [np.asarray(l.get_ydata(), float) for l in mplwidget.data_curves(ax) for l in [l[0]]]
    return np.concatenate([y[np.isfinite(y)] for y in ys]) if ys else np.zeros(0)


def test_fit_curves_sit_on_their_spectra_at_the_fitted_centre(xf, qapp, recorder):
    w = xf
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    ref, each, nums = w.mcaLineFits
    xr, _ = w.mcaXeRayFits
    reader, xeray = _fits(w, 'reader'), _fits(w, 'xeray')
    assert len(reader) == len(xeray) == 3
    assert {f['width'] for f in reader} == {1.6} and {f['width'] for f in xeray} == {1.8}   # doubled
    assert [f['legend'] for f in reader] == [True, False, False]                          # one legend entry
    assert w.mcaSpectra.curve_names().count("reader's fit") == 3
    w.ui.mcaLegendCheckBox.setChecked(True)
    labels = [e['label'] for e in w.mcaSpectra.state()['legend']['entries']]
    assert labels.count("reader's fit") == 1 and labels.count('XeRay fit') == 1
    for line, r, n in zip(reader, each, nums):
        x, y = line['x'] / EV, line['y']                                       # drawn in eV, fitted in keV
        assert x.min() == pytest.approx(r.window[0]) and x.max() == pytest.approx(r.window[1])
        assert np.allclose(y, r.model(x))
        line_only = y - r.background_at(x)                                    # the line without its background
        step = x[1] - x[0]
        assert abs(x[np.argmax(line_only)] - r.peaks[0].centre) <= step          # its top at the fitted centre
        assert r.peaks[0].centre == pytest.approx(synth.XF_PEAK_CHANNEL * synth.XF_CALIB[1], abs=0.01)
        d = w.nomMcaData[n]                                                   # the spectrum drawn, in eV
        k = np.argmin(np.abs(d[:, 0] - EV * r.peaks[0].centre))
        assert abs(r.model(d[k, 0] / EV) - d[k, 1]) < 4 * d[k, 2]             # on the data at the line
    for line, f in zip(xeray, [f for f in xr if f.ok]):
        x, y = line['x'] / EV, line['y']
        assert np.allclose(y, f.model(x))
        assert abs(x[np.argmax(y - f.slope * x - f.const)] - f.centre) <= x[1] - x[0]
    assert recorder.exceptions == []


def test_fit_curves_are_drawn_finely_whatever_the_range(xf, qapp, recorder):
    """The Range is XeRay's window. At the old default, 1:1000 on a keV axis, its curve was drawn at 300 points
    across it, one every 3.3 keV, its top off the fitted centre (the owner's "plotted lower in energy than the fit
    result"). Here the whole spectrum in eV, the default now."""
    w = xf
    w.ui.mcaRanLineEdit.setText('1:1000000')
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    xr, nums = w.mcaXeRayFits
    step = synth.XF_CALIB[1] * EV                                             # a channel, in eV
    lines = _fits(w, 'xeray')
    assert len(lines) == len([f for f in xr if f.ok]) > 0
    for line, f, n in zip(lines, [f for f in xr if f.ok], nums):
        e = w.nomMcaData[n][:, 0]
        x, y = line['x'], line['y']
        assert e.min() <= x.min() and x.max() <= e.max()                     # on the spectrum's axis only
        assert np.median(np.diff(x)) <= step / 4                              # finer than a channel
        assert abs(x[np.argmax(y - f.slope * x / EV - f.const)] - EV * f.centre) <= step / 4
    for line in _fits(w, 'reader'):
        assert np.median(np.diff(line['x'])) <= step / 4
    assert w.mcaFitAxis([1.0, 2.0], (5.0, 6.0)).size == 0                     # a window off the spectrum: none
    assert recorder.exceptions == []


def test_fit_curves_follow_the_offset_and_the_selection(xf, qapp, recorder):
    w = xf
    w.ui.mcaOffsetCheckBox.setChecked(True)
    w.ui.mcaOffsetLineEdit.setText('10')
    w.updateMcaPlotData()
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    ref, each, nums = w.mcaLineFits
    for line, r, n in zip(_fits(w, 'reader'), each, nums):
        f = w.mcaPlotFactors[n]
        assert f == pytest.approx(10.0 ** (nums.index(n) + 1))
        x = line['x'] / EV
        assert np.allclose(line['y'], f * r.model(x))                        # times its spectrum's factor
        drawn = _spectrum(w, n)
        dx, dy = drawn['x'] / EV, drawn['y']
        k = np.argmin(np.abs(dx - r.peaks[0].centre))
        assert dy[k] == pytest.approx(f * r.model(dx[k]), rel=0.1)           # on its spectrum as drawn
    w.ui.mcaLogYCheckBox.setChecked(True)                                     # a redraw keeps them
    w.updateMcaPlotData()
    assert len(_fits(w, 'reader')) == 3
    w.ui.mcaCalibCheckBox.setChecked(False)                                   # another calibration: fits not drawn
    w.ui.mcaCalibLinLineEdit.setText('0.0201')
    w.updateMcaPlotData()
    assert _fits(w) == []
    w.ui.mcaCalibLinLineEdit.setText(repr(synth.XF_CALIB[1]))
    w.updateMcaPlotData()
    assert len(_fits(w, 'reader')) == 3                                       # the data they were made on again
    sweep._select_images(w, qapp, [5])                                        # another selection: gone
    assert _fits(w) == []
    assert recorder.exceptions == []


def test_plot_options_keep_the_zoom_and_the_fit(xf, qapp, recorder):
    w = xf
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    p = w.mcaSpectra
    p.user_zoom(((6000.0, 6800.0), (0.0, 0.02)), 'box')                       # the user zooms on the line (eV)
    d = w.showPlotOptions()
    plots = d.plots()
    assert plots[0][0] == 'mcaPlotMplWidget:0' and plots[0][2] is p           # the key kept from before #475
    d._fill_axes_menu()                                                       # matplotlib's editor: not the panel
    assert plots[0][1] not in [a.text() for a in d.axesMenu.actions()]
    d.pages.setCurrentIndex(2)
    d.plotCombo.setCurrentIndex(d.plotCombo.findData('mcaPlotMplWidget:0'))   # the spectra (the integrals: the other)
    assert d.labelEdits['y'].placeholderText() == 'Intensity'
    d.curveList.setCurrentRow(0)
    d.curveFields['linewidth'].setValue(3.0)                                  # a curve's width (This plot)
    qapp.processEvents()
    v = p.view_range()
    assert v[0] == pytest.approx((6000.0, 6800.0)) and v[1] == pytest.approx((0.0, 0.02))
    assert len(_fits(w, 'reader')) == 3 and len(_fits(w, 'xeray')) == 3     # the fits are still drawn
    assert p.state()['spectra'][0]['width'] == 3.0
    d.fields['linewidth'].setValue(2.5)                                       # a tab-wide width too
    qapp.processEvents()
    assert p.view_range()[0] == pytest.approx((6000.0, 6800.0)) and len(_fits(w)) == 6
    d.rangeFields['x'][0].setChecked(True)                                    # a fixed range just set: applied
    d.rangeFields['x'][1].setText('5000')
    d.rangeFields['x'][2].setText('8000')
    d.rangeFields['x'][2].editingFinished.emit()
    qapp.processEvents()
    assert p.view_range()[0] == pytest.approx((5000.0, 8000.0))
    assert recorder.exceptions == []


def test_plot_options_copied_from_another_tab_keep_the_zoom_of_the_spectra(xf, qapp, recorder):
    """#475 review: "Copy to all tabs" from another tab redraws the MCA tab while it is hidden; the spectra panel's
    drawing waits until it is shown (#415), and the zoom the user left there must be the view it shows then."""
    w = xf
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    p = w.mcaSpectra
    zoom = ((6000.0, 6800.0), (0.0, 0.02))
    p.user_zoom(zoom, 'box')                                                  # the user zooms on the line (eV)
    w.ui.PlotWidget.setCurrentWidget(w.ui.specPlotTab)
    qapp.processEvents()
    assert not p.isVisible()
    d = w.showPlotOptions()
    d.fields['grid'].setCurrentIndex(d.fields['grid'].findData('major'))     # tab-wide, then to all tabs
    d.copy_all()
    qapp.processEvents()
    assert preferences.load()['plot_options']['mcaTab']['grid'] == 'major'   # the MCA tab got it
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    qapp.processEvents()
    st = p.state()
    assert np.ravel(st['view']) == pytest.approx(np.ravel(zoom))              # the zoom kept
    assert st['options']['grid'] == 'major' and len(_fits(w)) == 6           # drawn again with the option, fits kept
    assert recorder.exceptions == []


def test_spectra_redrawn_behind_another_tab_then_copied_options_show_the_new_drawing(xf, qapp, recorder):
    """#475's final review: the spectra drawn again while the MCA tab is hidden (here the error model, as the monitor
    badge does) wait for the tab, at their Home; "Copy to all tabs" then reads and gives back that view, not the
    zoom of the drawing before, which would be stale over the new values."""
    w = xf
    p = w.mcaSpectra
    zoom = ((6000.0, 6800.0), (0.0, 0.02))
    p.user_zoom(zoom, 'box')
    w.ui.PlotWidget.setCurrentWidget(w.ui.specPlotTab)
    qapp.processEvents()
    box = w.errorModeComboBox
    box.setCurrentIndex(1 - box.currentIndex())                               # the spectra normalised again
    qapp.processEvents()
    assert p._dirty                                                           # drawn when shown (#415)
    d = w.showPlotOptions()
    d.fields['grid'].setCurrentIndex(d.fields['grid'].findData('major'))
    d.copy_all()
    qapp.processEvents()
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    qapp.processEvents()
    st = p.state()
    assert np.ravel(st['view']) == pytest.approx(np.ravel(st['home']))       # the new drawing's Home
    assert not np.allclose(np.ravel(st['view']), np.ravel(zoom)) and st['options']['grid'] == 'major'
    assert recorder.exceptions == []


def test_the_lower_pane_shows_all_the_new_reduced_data(xf, qapp, recorder):
    w = xf
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(WINDOW)
    ax = w.ui.mcaIntPlotMplWidget.canvas.ax
    w.ui.mcaSumAllPushButton.click()
    qapp.processEvents()
    opts = {'plots': {'mcaIntPlotMplWidget:0': {'labels': {}, 'xlim': [100.0, 200.0], 'ylim': [5.0, 6.0],
                                                'curves': []}}}
    w.setPlotOptions('mcaTab', dict(mplwidget.PLOT_OPTION_DEFAULTS, **opts))   # a range kept by mistake
    w.ui.mcaIntPlotMplWidget.canvas.draw()
    assert ax.get_xlim() == pytest.approx((100.0, 200.0))                    # applied when the options change
    for click in (w.mcaFitLinesPushButton.click, w.ui.mcaSumAllPushButton.click, w.mcaFitLinesPushButton.click):
        click()
        qapp.processEvents()
        w.ui.mcaIntPlotMplWidget.canvas.draw()
        y = _int_points(w)
        x = np.asarray(mplwidget.data_curves(ax)[0][0].get_xdata(), float)
        assert len(y) >= len(w.mcaIntData)
        lo, hi = ax.get_ylim()
        assert lo <= y.min() and y.max() <= hi                                # every point in view
        assert ax.get_xlim()[0] <= x.min() and x.max() <= ax.get_xlim()[1]
    assert recorder.exceptions == []


def test_the_split_and_the_range_are_kept(xf, qapp, recorder):
    w = xf
    split = w.mcaPlotSplitter
    assert split.widget(0) is w.mcaSpectra and split.widget(1) is w.ui.mcaIntPlotMplWidget
    assert w.ui.mcaSpectraPanel is w.mcaSpectra and not hasattr(w.ui, 'mcaPlotMplWidget')   # #475: no canvas left
    assert not w.ui.line_3.isVisible() and split.handle(1).toolTip()
    split.setSizes([700, 300])
    split.splitterMoved.emit(700, 1)
    w.flushSplitterSizes()                   # #585: written once a drag pauses; at once here
    stored = preferences.load()['mca_split']
    assert len(stored) == 2 and stored == [int(v) for v in split.sizes()]
    w.ui.mcaRanLineEdit.setText('5500:7500')
    w.ui.mcaRanLineEdit.editingFinished.emit()
    assert preferences.load()['mca_range'] == '5500:7500'
    w.ui.mcaRanLineEdit.setText('nonsense')
    w.ui.mcaRanLineEdit.editingFinished.emit()
    assert preferences.load()['mca_range'] == '5500:7500'                       # only a min:max is kept
    w.ui.mcaRanLineEdit.setText('6000:7000')
    w.mcaFitLinesPushButton.click()                                            # what Fit lines used is kept too
    assert preferences.load()['mca_range'] == '6000:7000'
    from lss_core import addendum      # the tooltip is short now (rule 9); its words are the entry's
    assert 'Kept between SPEC files' in addendum.cached().entries['mca.range'].text
    assert w.ui.mcaRanLineEdit.property('addendum') == 'mca.range'
    assert recorder.exceptions == []


def test_a_new_window_starts_with_the_kept_range_and_split(qapp, recorder, tmp_path):
    from mainwindow import MainWindow
    p = preferences.load()
    p['mca_range'] = '5500:7500'
    p['mca_split'] = [600, 400]
    preferences.save(p)
    w = MainWindow()
    w.resize(1200, 1000)
    w.show()
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    qapp.processEvents()
    assert w.ui.mcaRanLineEdit.text() == '5500:7500'
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    w.openSpecFile(fname=spec)                                                 # another file: the same range
    w.directory = str(tmp_path)
    assert w.ui.mcaRanLineEdit.text() == '5500:7500'
    sizes = w.mcaPlotSplitter.sizes()
    assert sizes[0] > sizes[1]
    assert recorder.exceptions == []


def test_the_spectra_are_saved_as_drawn(xf, qapp, recorder, tmp_path):
    """Save image... below the spectra (#475): the file matplotlib draws from the panel; nothing drawn, no dialog."""
    w = xf
    recorder.save_name = str(tmp_path / 'spectra')                           # no extension typed: .png added
    w.mcaSpectra.save_button.click()
    assert os.path.getsize(str(tmp_path / 'spectra.png')) > 1000
    w.mcaSpectra.clear()
    assert not w.mcaSpectra.save_button.isEnabled()                          # greyed with nothing drawn
    recorder.save_name = str(tmp_path / 'none.png')
    w.mcaSaveImage()
    assert not os.path.exists(str(tmp_path / 'none.png'))                    # no dialog: nothing to save
    assert recorder.exceptions == []


def test_a_failed_spectra_save_is_a_message_not_a_raise(xf, qapp, recorder, tmp_path, monkeypatch):
    """As the Pilatus Save image...: any error of the saver goes to the Messages pane (#465)."""
    from views import spectra_save

    def boom(*a, **k):
        raise OSError('disk full')
    monkeypatch.setattr(spectra_save, 'save_spectra', boom)
    recorder.save_name = str(tmp_path / 'spectra.png')
    xf.mcaSaveImage()
    assert any('not saved' in str(m) and 'disk full' in str(m) for m in recorder.messages)
    assert not os.path.exists(str(tmp_path / 'spectra.png'))
    assert recorder.exceptions == []


def test_a_spectra_save_without_an_extension_takes_the_chosen_filters(xf, qapp, recorder, tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QFileDialog
    monkeypatch.setattr(QFileDialog, 'getSaveFileName',
                        staticmethod(lambda *a, **k: (str(tmp_path / 'plot'), 'SVG (*.svg)')))
    xf.mcaSaveImage()
    assert os.path.getsize(str(tmp_path / 'plot.svg')) > 200
    assert recorder.exceptions == []


def test_nothing_drawn_says_so_and_opens_no_dialog(xf, qapp, recorder, tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QFileDialog
    calls = []
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', staticmethod(lambda *a, **k: calls.append(1) or ('', '')))
    xf.mcaSpectra.clear()
    xf.mcaSaveImage()
    assert calls == []
    assert recorder.exceptions == []


def test_the_legend_places_are_matplotlibs(xf, qapp, recorder):
    """The legend combo's places, in order, are matplotlib's codes 1..10: the third said 'lower right' and drew
    'lower left' (code 3) before #475."""
    from matplotlib.legend import Legend
    w = xf
    box = w.ui.mcaLegendLocComboBox
    names = {code: name for name, code in Legend.codes.items()}
    assert [box.itemText(i) for i in range(box.count())] == [names[i + 1] for i in range(box.count())]
    assert box.count() == 10
    w.ui.mcaLegendCheckBox.setChecked(True)
    box.setCurrentIndex(2)
    assert box.currentText() == 'lower left' and w.mcaSpectra.state()['legend']['loc'] == 3
    assert recorder.exceptions == []


def test_an_ev_calibration_is_read_in_kev():
    """Some readouts write #@CALIB in eV (a few eV per channel; #353). The core's
    axis is in keV either way: Fit lines' widths, the check of the sum's line and XeRay's ±0.2 keV count in keV."""
    from lss_core.fitcore import fluorescence as fl
    assert fl.kev_calibration((-500.0, 5.0, 0.0)) == pytest.approx((-0.5, 0.005, 0.0))
    assert fl.kev_calibration(synth.XF_CALIB) == synth.XF_CALIB                 # keV: untouched
    assert fl.kev_calibration((0, 1, 0)) == (0.0, 1.0, 0.0)                     # channel numbers: untouched
    par = {'Time': [10.0, 10.0, 9.0]}
    counts = np.arange(1.0, 101.0)
    kev = fl.normalise_spectrum(counts, par, 1e5, (0.0, 0.02, 0.0))
    ev = fl.normalise_spectrum(counts, par, 1e5, (0.0, 20.0, 0.0))
    assert np.array_equal(kev[:, 1:], ev[:, 1:]) and np.allclose(kev[:, 0], ev[:, 0])


def test_fit_lines_on_an_ev_calibrated_series(window, qapp, recorder, tmp_path, monkeypatch):
    import glob
    spec, truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    for p in glob.glob(str(tmp_path / 'xf' / 'vortex' / '*')):                 # the same spectra, CALIB in eV
        with open(p) as f:
            text = f.read()
        old = '#@CALIB %g %g %g' % synth.XF_CALIB
        assert old in text
        with open(p, 'w') as f:
            f.write(text.replace(old, '#@CALIB %g %g %g' % tuple(1000 * v for v in synth.XF_CALIB)))
    w = window
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, [2, 3, 4])
    n = w.selectedMcaScanNums[0]
    assert w.mcaKeV(n)[:, 0].max() == pytest.approx(synth.XF_CHANNELS * synth.XF_CALIB[1])   # keV in the core
    assert w.nomMcaData[n][:, 0].max() == pytest.approx(EV * synth.XF_CHANNELS * synth.XF_CALIB[1])   # eV on show
    x = w.mcaSpectra.state()['spectra'][0]['x']
    assert np.allclose(x, w.nomMcaData[n][:, 0])                                # drawn on that eV axis
    w.ui.mcaRanLineEdit.setText(WINDOW)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    ref, each, nums = w.mcaLineFits                                             # not refused: the reader's fit
    assert each and ref.peaks[0].centre == pytest.approx(synth.XF_PEAK_CHANNEL * synth.XF_CALIB[1], abs=0.01)
    assert np.all(np.isfinite(np.asarray(w.mcaIntData, float)[:, 3]))
    from lss_core.fitcore import fluorescence as fl

    def fails(*a, **k):
        raise np.linalg.LinAlgError('SVD did not converge in Linear Least Squares')
    monkeypatch.setattr(fl, 'fit_line_series', fails)                          # a range with no line in it
    w.mcaFitLinesPushButton.click()
    assert any('Fit lines: no fit in the range' in m for m in recorder.messages)
    assert recorder.exceptions == []

