"""Burn tests: does the signal change while the same spot stays in the beam?

Reflectivity burn test on synthetic frames whose reflected peak decays with
a known time constant; GID burn test on real NX school scan 14 (21 frames at
fixed detector angle), frozen as a benchmark.
"""
import os

import numpy as np
import pytest

import sweep
import synth

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
REF = os.path.join(ROOT, 'tests', 'reference')


def _open_burn_dialog(w, qapp):
    w.ui.pilBurnPushButton.click()
    qapp.processEvents()
    return w.uipdburn


def _plotted(dialog):
    """(time, value, error) of the plotted points, and the fit line if any."""
    ax = dialog.plotWidget.canvas.ax
    cont = ax.containers[0]
    x, y = cont.lines[0].get_data()
    segs = cont.lines[2][0].get_segments()
    err = np.array([(s[1, 1] - s[0, 1]) / 2 for s in segs])
    fit = [l for l in ax.lines if l.get_linestyle() == '--']
    return np.array(x), np.array(y), err, (fit[0].get_data() if fit else None)


@pytest.fixture
def burn(window, qapp, tmp_path):
    spec = synth.make_burn_dataset(tmp_path / 'burn')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [0])
    sweep._select_images(window, qapp)
    return window


def test_reflectivity_burn_recovers_known_decay(burn, qapp, recorder):
    d = _open_burn_dialog(burn, qapp)
    d.refPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == [] and recorder.messages == []
    t, y, err, fit = _plotted(d)
    assert t == pytest.approx(synth.BURN_CTIME * np.arange(synth.BURN_FRAMES))
    # background-subtracted ROI signal per monitor count follows exp(-t/tau)
    assert y / y[0] == pytest.approx(np.exp(-t / synth.BURN_TAU), rel=2e-3)
    assert np.all(err > 0)
    tf, yf = fit
    tau = -(tf[-1] - tf[0]) / np.log(yf[-1] / yf[0])
    assert tau == pytest.approx(synth.BURN_TAU, rel=5e-3)
    label = d.plotWidget.canvas.ax.get_legend().get_texts()[0].get_text()
    # as coded: tau is truncated to an integer and shown with two digits
    assert label.startswith('$\\tau$ = 4.0e+02 (')
    assert d.Label.text() == 'Burn test for Scan #1'


def test_the_legacy_gid_burn_prints_nothing(window, qapp, recorder, tmp_path, capsys):
    """#473: the legacy GID burn (the dialog's GID box) printed its column range and its values to the console on
    every run."""
    w = window
    w.openSpecFile(fname=synth.make_gid_burn_dataset(tmp_path / 'gb', seed=3))
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp)
    d = _open_burn_dialog(w, qapp)
    lam, dth = w.pilSelected_Wavelength[0], w.pilSelected_Dth[0]     # Å, radians
    q = 4.0 * np.pi * np.sin(dth / 2.0) / lam                         # Qxy at the detector's centre
    d.rangeLineEdit.setText('%.4f:%.4f' % (0.9 * q, 1.1 * q))
    capsys.readouterr()
    i = d.gidComboBox.findText('Intensity')
    d.gidComboBox.setCurrentIndex(i)
    d.gidComboBox.activated.emit(i)
    qapp.processEvents()
    assert recorder.exceptions == []
    t, y, err, fit = _plotted(d)
    assert len(t) == len(w.selectedPilFramesNums) > 1                # the burn ran
    assert capsys.readouterr().out == ''


def test_burn_dialog_refuses_a_scan_that_varies(loaded, qapp, dataset, recorder):
    """A reflectivity scan (Qz changes from frame to frame) is not a burn
    test. Since 2026-11-23 (owner, Q-UI-A10) Burn Test is greyed out for a
    reflectivity series, its tooltip saying why; where the series kind is not
    known, a click still refuses with a message and no dialog opens."""
    sweep.state_pilatus_two_scans_all_frames(loaded, qapp, dataset)
    button = loaded.ui.pilBurnPushButton
    assert loaded.selectionKind() == 'reflectivity'
    assert not button.isEnabled()
    assert 'reflectivity series; this needs a burn scan' in button.toolTip()
    loaded.seriesWhere = {}                       # the kind unknown: nothing is greyed out
    loaded.updateToolAvailability()
    assert button.isEnabled()
    recorder.messages.clear()
    button.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    # since 2026-11-25 (F98) several burn scans are allowed, so the message names the scans that move
    assert recorder.messages == [
        'Warning: not a burn test: the selected frames of scans 1, 2 move in Qz or Qx.']


@pytest.mark.slow
@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
@pytest.mark.parametrize('mode', ['Intensity', 'Location', 'Width'])
def test_gid_burn_on_real_scan_matches_reference(mode, window, qapp, recorder,
                                                 tmp_path, monkeypatch):
    """NX school scan 14: 21 frames, 10 s each, detector fixed at the DPPC
    chain peak. Self-reference: the program's own numbers today."""
    window.openSpecFile(fname=NX)
    window.directory = str(tmp_path)
    qapp.processEvents()
    window.errorModeComboBox.setCurrentIndex(0)    # the reference's legacy errors; the default is budget x 1.12 since 2026-11-28
    from lss_core import images
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', images.FLAT_FIELD_EXACT)   # put back after the test
    window.setPreference('pilatus_ff_legacy', True)   # the reference's frames as stored; exact flat field since 2026-12-03 (#390)
    window.prefs['burn'] = dict(window.prefs.get('burn') or {}, estimator='stretched')   # the reference's reading
    window.prefs['burn_estimator_2026_11_28'] = True
    sweep._select_scans(window, qapp, [13])
    sweep._select_images(window, qapp)
    recorder.messages.clear()
    d = _open_burn_dialog(window, qapp)
    # the wrong button for this geometry only produces a message
    d.refPushButton.click()
    qapp.processEvents()
    assert recorder.messages == [
        'Warning: It it not a REF burn test. Please use GID burn test button!']
    recorder.messages.clear()
    d.rangeLineEdit.setText('1.40:1.52')
    i = d.gidComboBox.findText(mode)
    d.gidComboBox.setCurrentIndex(i)
    d.gidComboBox.activated.emit(i)
    qapp.processEvents()
    assert recorder.exceptions == [] and recorder.messages == []
    t, y, err, fit = _plotted(d)
    got = np.column_stack([t, y, err])
    path = os.path.join(REF, 'nx_school_gid_burn_scan_14_%s.txt' % mode.lower())
    if os.environ.get('LSS_UPDATE_GOLDEN'):
        np.savetxt(path, got)
    ref = np.loadtxt(path)
    assert got == pytest.approx(ref, rel=1e-6, abs=1e-12)
    assert t == pytest.approx(10.0 * np.arange(21))
    assert (fit is not None) == (mode == 'Intensity')


def test_a_burn_with_no_fitted_trend_reports_no_limit_not_no_change():
    """A reflectivity burn whose frames are all empty (beam off: 0 +- 0 on every frame; a real 3-frame burn, #450
    check D) leaves no point to fit. Its summary must not read "no 5 % change within the horizon": nothing was
    measured, so there is no limit."""
    from lss_core import burn as burnmod
    t = np.array([0.5, 1.5, 2.5])
    res = burnmod.BurnResult(scan=1, kind='reflectivity', t=t, time='clock', points=[0, 1, 2])
    res.values = {'intensity': (np.zeros(3), np.zeros(3))}
    res.seconds = np.full(3, 1.0)
    res.trends = burnmod.analyse(res.x, res.values)
    assert not res.limit_judged() and res.safe_time()[1] == ''
    text = burnmod.summary_text(res)
    assert 'within the horizon' not in text and 'No limit' in text and 'no trend fitted' in text
