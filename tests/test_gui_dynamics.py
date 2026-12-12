"""F115 (#206): the Dynamics tab in the window, on the synthetic runs:
tests/synthetic/dynamics.py (the core's) and tests/synthetic/interleaved.py
(GID guy's, in the real file layout, with alignment scans, Det_Th maps and
XFNTR scans around the steps)."""
import os
import warnings

import numpy as np
import pytest

import sweep
from synthetic import dynamics as sd
from synthetic import interleaved as il

pytestmark = pytest.mark.gui


def _open(w, qapp, spec, tmp_path):
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    qapp.processEvents()


def _run(w, qapp, rows=None):
    sweep._select_scans(w, qapp, rows)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        w.dynamicsTab.usePushButton.click()
    qapp.processEvents()
    return w.dynamicsTab


def test_the_tab_shows_the_run(window, qapp, recorder, tmp_path):
    spec, truth = sd.make_run(tmp_path / 'run')
    w = window
    _open(w, qapp, spec, tmp_path)
    tab = _run(w, qapp)
    res = w.dynamicsResult
    assert res is not None and w.ui.PlotWidget.currentWidget() is tab
    assert len(res.frames) == len(truth['gid']) and len(res.spectra) == len(truth['mca'])
    assert '6 GID steps (18 frames), 6 MCA steps (12 spectra); 1 peak; line 6.4' in tab.infoLabel.text()
    # the line cuts: 5 spread by default, all, or a selection
    cuts = tab.cutsWidget.canvas.ax
    assert len(cuts.lines) == 5 and tab.selected_frames() == res.spread(5)
    tab.allCheckBox.setChecked(True)
    qapp.processEvents()
    assert len(tab.cutsWidget.canvas.ax.lines) == 18
    tab.allCheckBox.setChecked(False)
    tab.frameListWidget.clearSelection()
    tab.frameListWidget.item(0).setSelected(True)
    tab.frameListWidget.item(17).setSelected(True)
    qapp.processEvents()
    ax = tab.cutsWidget.canvas.ax
    assert len(ax.lines) == 2 and np.array_equal(ax.lines[1].get_ydata(), res.profiles[17][:, 1])
    # the panels on one time axis: the map, area/height, centre, FWHM, the line
    axes = tab.plotWidget.canvas.figure.axes
    assert len(axes) == 6                                    # five panels, then the height's twin
    area = axes[1].lines[0]
    assert np.allclose(area.get_xdata(), res.t_gid) and np.allclose(area.get_ydata(), res.tracks[0].area)
    assert np.allclose(axes[5].lines[0].get_ydata(), res.tracks[0].height)
    assert np.allclose(axes[2].lines[0].get_ydata(), res.tracks[0].centre)
    assert np.allclose(axes[3].lines[0].get_ydata(), res.tracks[0].fwhm)
    assert np.allclose(axes[4].lines[0].get_xdata(), res.t_mca)
    assert np.allclose(axes[4].lines[0].get_ydata(), res.line[0])
    mesh = axes[0].collections[0]
    assert np.isnan(mesh.get_array().filled(np.nan)).any()   # the gaps between steps stay empty
    # dose
    tab.axisComboBox.setCurrentIndex(tab.axisComboBox.findData('dose'))
    qapp.processEvents()
    axes = tab.plotWidget.canvas.figure.axes
    assert np.allclose(axes[1].lines[0].get_xdata(), res.dose_gid) and 'dose' in axes[4].get_xlabel()
    # export and save
    recorder.save_name = str(tmp_path / 'run_out')
    tab.exportPushButton.click()
    qapp.processEvents()
    assert os.path.exists(str(tmp_path / 'run_out_dynamics.txt'))
    w.prefs['save_asks_note'] = False                       # Save asks for a note; the recorder would cancel it
    w.dynamicsSaveButton.click()
    qapp.processEvents()
    assert os.path.exists(w.workbookPath())
    assert any('dynamics.run' in l for l in w.scriptView.toPlainText().split('\n'))
    assert recorder.exceptions == []


def test_on_the_interleaved_run_with_maps_and_xfntr(window, qapp, recorder, tmp_path):
    """Every scan selected: only the steps enter the run (#216), and the line is found by itself (#217)."""
    spec, truth = il.make_run(tmp_path / 'il', preset='two_phase', seed=2)
    w = window
    _open(w, qapp, spec, tmp_path)
    tab = _run(w, qapp)
    res = w.dynamicsResult
    assert res.gid_scans == [n for n, k in truth.scans if k == 'gid']
    assert res.mca_scans == [n for n, k in truth.scans if k == 'mca']
    assert len(res.tracks) == 2                               # 'two_phase': two peaks
    assert 'scans left out' in tab.infoLabel.text() and 'moves' in tab.infoLabel.toolTip()
    assert np.isfinite(res.line[0]).all()
    tab.shapeComboBox.setCurrentIndex(tab.shapeComboBox.findData('lorentzian'))   # reduces the run again
    qapp.processEvents()
    assert w.dynamicsResult is not res and w.dynamicsResult.reference.peaks[0].shape == 'lorentzian'
    assert recorder.exceptions == []


def test_nothing_selected_says_so(window, qapp, recorder, tmp_path):
    spec, _ = sd.make_run(tmp_path / 'run', steps=2)
    w = window
    _open(w, qapp, spec, tmp_path)
    sweep._select_scans(w, qapp, [])
    w.dynamicsTab.usePushButton.click()
    assert any('Select the scans of a run' in m for m in recorder.messages)
    w.dynamicsTab.exportPushButton.click()
    assert w.dynamicsResult is None and recorder.exceptions == []


def test_the_dynamics_tab_follows_a_weight_change(window, qapp, recorder, tmp_path):
    from views import plot as V
    spec, _truth = sd.make_run(tmp_path / 'run')
    w = window
    _open(w, qapp, spec, tmp_path)
    tab = _run(w, qapp)
    try:
        before = tab.cutsWidget.canvas.ax.lines[0].get_linewidth()
        V.set_weight(3.0)
        w.redrawDataPlots()
        assert tab.cutsWidget.canvas.ax.lines[0].get_linewidth() == pytest.approx(before * 3.0 / 2.0)
    finally:
        V.set_weight(2.0)
    assert recorder.exceptions == []


NX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sample_data', 'NX_school', '2026sep',
                  '20260923')


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_the_d_and_coherence_axes_draw_with_the_panels_below_zero(window, qapp, recorder, tmp_path):
    """#599 (found by the private GID run, and by panning): a centre or FWHM panel whose range reaches 0 or below
    made its secondary d or coherence axis raise "Axis limits cannot be NaN or Inf" on drawing. Now they draw."""
    spec, _truth = sd.make_run(tmp_path / 'run')
    w = window
    _open(w, qapp, spec, tmp_path)
    tab = _run(w, qapp)
    assert w.dynamicsResult is not None and w.dynamicsResult.tracks
    panels = {a.get_ylabel(): a for a in tab.plotWidget.canvas.figure.axes}
    for name in ('centre (Å⁻¹)', 'FWHM (Å⁻¹)'):
        assert panels[name].child_axes
        lo, hi = panels[name].get_ylim()
        panels[name].set_ylim(-abs(hi), hi)
    tab.plotWidget.canvas.draw()
    panels['centre (Å⁻¹)'].set_ylim(-1.0, 0.0)                 # wholly at or below 0
    tab.plotWidget.canvas.draw()
    assert recorder.exceptions == []


def test_a_run_with_no_peak_is_shown_without_d_or_coherence_axes(qapp, recorder, tmp_path):
    """A run with no peak followed (NX's GID burn S# 14 with its SPEC file alone: no frame on disk) is shown, its
    notes in the tooltip; the d and coherence axes, which read a positive centre or FWHM, are not added (they made
    the drawing raise "Axis limits cannot be NaN or Inf", in the window's Dynamics tab too)."""
    import shutil

    import dynamicstab
    from lss_core.experiment import Experiment
    from lss_core.fitcore import peaks
    spec = str(tmp_path / os.path.basename(NX))
    shutil.copy(NX, spec)
    res = Experiment(spec).dynamics([14], fit=peaks.FitOptions(shape='gaussian'), dose='photons')
    assert not res.tracks and not res.frames
    tab = dynamicstab.DynamicsTab()
    tab.show_result(res)
    assert '0 peaks' in tab.infoLabel.text()
    assert 'scan 14 left out: no frames on disk' in tab.infoLabel.toolTip()
    panels = {a.get_ylabel(): a for a in tab.plotWidget.canvas.figure.axes}
    assert not panels['centre (Å⁻¹)'].child_axes and not panels['FWHM (Å⁻¹)'].child_axes
    tab.close()
    assert recorder.exceptions == []
