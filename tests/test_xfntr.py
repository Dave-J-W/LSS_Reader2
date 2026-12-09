"""Fluorescence (XFNTR) reduction: MCA spectra -> line intensity vs Qz.

Synthetic data with a known number of counts in the fluorescence line per
frame (synth.make_xfntr_dataset), reduced through the MCA tab: select the
scans, select all spectra, sum over an energy window, export.
"""
import hashlib
import json
import os

import numpy as np
import pytest

import private_data
import sweep
import synth

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLDEN = os.path.join(ROOT, 'tests', 'reference', 'legacy_export')
HASHES = os.path.join(ROOT, 'tests', 'reference', 'private_hashes.json')
BU = private_data.bu('2026sep', '20260902')
UPDATE = bool(os.environ.get('LSS_UPDATE_GOLDEN'))

LIVE = synth.XF_REAL / synth.XF_LIVE          # real / live time
WINDOW = '5600:7200'                            # eV (the MCA tab's unit), +-6.7 sigma about 6.40 keV


@pytest.fixture
def xf(window, qapp, tmp_path, recorder):
    spec, truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    window.errorModeComboBox.setCurrentIndex(0)  # the legacy files and formulae; the default is budget x 1.12 since 2026-11-28
    qapp.processEvents()
    recorder.messages.clear()                    # its 'Error model: legacy' note
    sweep._select_scans(window, qapp, None)
    sweep._select_images(window, qapp, None)
    return window, truth


def _sum(w, qapp, window_text=WINDOW):
    w.ui.mcaRanLineEdit.setText(window_text)
    w.ui.mcaSumAllPushButton.click()
    qapp.processEvents()
    return np.array(w.mcaIntData)


def test_spectra_are_listed_and_normalised(xf, recorder):
    w, truth = xf
    assert recorder.exceptions == []
    assert w.ui.imageListWidget.count() == len(synth.XF_QZ)
    assert sorted(w.nomMcaData) == list(range(len(synth.XF_QZ)))
    energy, y, err = w.nomMcaData[0].T
    raw, _ = synth.xfntr_spectrum(synth.XF_QZ[0])
    assert energy == pytest.approx(20.0 * np.arange(1, synth.XF_CHANNELS + 1))   # eV (the tab's unit since 2026-12-01)
    # counts / monitor * (real / live)
    assert y == pytest.approx(raw / synth.XF_MONITOR * LIVE)
    # sigma^2 = (N + N^2/M) / M^2, times the same live-time factor
    assert err == pytest.approx(
        np.sqrt(raw + raw ** 2 / synth.XF_MONITOR) / synth.XF_MONITOR * LIVE)


def test_window_sum_recovers_known_line_counts(xf, qapp, recorder):
    """Known counts in, same counts (per monitor, live-time corrected) out."""
    w, truth = xf
    data = _sum(w, qapp)
    assert recorder.exceptions == []
    # selecting fluorescence scans is routine and must not produce a message
    assert recorder.messages == []
    frame, qz, energy, inten, err = data.T
    assert frame == pytest.approx(np.arange(1, len(synth.XF_QZ) + 1))
    assert qz == pytest.approx(synth.XF_QZ)
    assert energy == pytest.approx(10.0)
    lo, hi = 280, 360                         # channels inside 5.6..7.2 keV
    for i, n in enumerate(sorted(truth)):
        raw, line = synth.xfntr_spectrum(synth.XF_QZ[i])
        counts = raw[lo - 1:hi].sum()         # line + flat background of 2
        assert counts == line.sum() + 2 * (hi - lo + 1)
        assert inten[i] == pytest.approx(counts / synth.XF_MONITOR * LIVE)
        var = (raw[lo - 1:hi] + raw[lo - 1:hi] ** 2 / synth.XF_MONITOR).sum()
        assert err[i] == pytest.approx(np.sqrt(var) / synth.XF_MONITOR * LIVE)
    # shape of the curve follows the generating yield: peak at Qc
    assert qz[np.argmax(inten)] == synth.XF_QZ[np.argmax(synth.xfntr_yield(synth.XF_QZ))]


def test_error_is_larger_than_pure_poisson_of_the_sum_as_coded(xf, qapp):
    """Characterisation. Each channel carries N^2/M as monitor variance and
    the channels are then added in quadrature, as if the monitor error were
    independent per channel. For one frame all channels share one monitor
    reading, so the monitor term of the sum should be (sum N)^2/M. With the
    synthetic numbers the coded error is below the fully correlated one."""
    w, truth = xf
    data = _sum(w, qapp)
    raw, _ = synth.xfntr_spectrum(synth.XF_QZ[0])
    n = raw[279:360]
    coded = np.sqrt((n + n ** 2 / synth.XF_MONITOR).sum()) / synth.XF_MONITOR * LIVE
    correlated = np.sqrt(n.sum() + n.sum() ** 2 / synth.XF_MONITOR) / synth.XF_MONITOR * LIVE
    assert data[0, 4] == pytest.approx(coded)
    assert coded < correlated


def test_export_against_qz_is_byte_identical(xf, qapp, recorder, tmp_path):
    w, truth = xf
    _sum(w, qapp)
    w.ui.mcaXAxisComboBox.setCurrentIndex(1)          # x axis: Qz
    qapp.processEvents()
    recorder.save_name = str(tmp_path / 'out')
    w.ui.mcaExportIntPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    with open(str(tmp_path / 'out_flu.txt'), 'rb') as f:
        produced = f.read()
    golden = os.path.join(GOLDEN, 'xfntr_flu.txt')
    if UPDATE:
        with open(golden, 'wb') as f:
            f.write(produced)
    with open(golden, 'rb') as f:
        assert produced == f.read()
    lines = produced.decode().splitlines()
    # first line records the operation; then Qz, intensity, error
    assert lines[0].startswith('#Flu Sum, scans=[')
    assert lines[0].endswith('], energy range=[5.6:7.2]')
    assert len(lines) == 1 + len(synth.XF_QZ)
    assert all(len(l.split('\t')) == 3 for l in lines[1:])
    got = np.loadtxt(str(tmp_path / 'out_flu.txt'))
    assert got[:, 0] == pytest.approx(synth.XF_QZ)
    assert got[:, 1] == pytest.approx(np.array(w.mcaIntData)[:, 3])


def test_scan_numbers_are_written_as_plain_integers(xf, qapp, recorder,
                                                    tmp_path):
    w, truth = xf
    _sum(w, qapp)
    # the command, written into the export header; the Command line row that
    # also showed it was removed (owner, 2026-11-23, Q14)
    assert w.command == (
        'Flu Sum, scans=[1, 2, 3, 4, 5, 6, 7, 8, 9], energy range=[5.6:7.2]')


def test_merge_of_repeated_points_as_coded(xf, qapp, recorder):
    """Characterisation of "Merge": points closer than the resolution in x
    are combined with weights 1/sigma^2. As coded the combined value is
    sum(y^2/s^2) / sum(y/s^2), not the usual sum(y/s^2) / sum(1/s^2); the
    two agree only when the merged values are equal."""
    w, truth = xf
    data = _sum(w, qapp)
    w.ui.mcaXAxisComboBox.setCurrentIndex(1)
    w.ui.mcaMergePushButton.click()
    qapp.processEvents()
    w.uimcamerge.resLineEdit.setText('0.0031')         # pairs 3 mÅ^-1 apart merge
    w.uimcamerge.okPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    merged = np.array(w.mcaIntData)
    assert len(merged) < len(data)
    y1, s1, y2, s2 = data[0, 3], data[0, 4], data[1, 3], data[1, 4]
    a, b = y1 ** 2 / s1 ** 2 + y2 ** 2 / s2 ** 2, y1 / s1 ** 2 + y2 / s2 ** 2
    assert merged[0, 3] == pytest.approx(a / b)
    # σ: the counting part as coded, ⊕ (since 2026-11-19, owner's XFNTR rule, step 5)
    # the Qz jitter on the Qz axis: I·|d ln I/dQz|·3e-5·√Σw²/Σw, slope from the merged curve
    slope = np.gradient(np.log(merged[:, 3]), merged[:, 1])[0]
    w1, w2 = y1 / s1 ** 2, y2 / s2 ** 2
    sj = abs(merged[0, 3] * slope) * 3e-5 * np.sqrt(w1 ** 2 + w2 ** 2) / (w1 + w2)
    assert merged[0, 4] == pytest.approx(np.sqrt(a / b ** 2 + sj ** 2))
    usual = (y1 / s1 ** 2 + y2 / s2 ** 2) / (1 / s1 ** 2 + 1 / s2 ** 2)
    assert merged[0, 3] != pytest.approx(usual, rel=1e-3)


@pytest.mark.slow
@pytest.mark.private
@pytest.mark.skipif(not os.path.exists(BU), reason='private bu data not present')
def test_real_xfntr_export_matches_stored_hash(window, qapp, recorder, tmp_path):
    """Six getandsave_mca scans of a private run, as in test_api.py. The data
    are private, so only a SHA-256 of the exported file is kept in the
    repository, hashed with LF newlines so that it is the same on Windows
    (#541). The Range is typed
    in eV (since 2026-12-01): 1 to 1000 keV, the script's window=(1, 1000) in
    test_api.py, which must give the same file (#403)."""
    window.openSpecFile(fname=BU)
    window.directory = str(tmp_path)
    qapp.processEvents()
    lw = window.ui.scanListWidget
    rows = [i for i in range(lw.count())
            if lw.item(i).text().split()[1] in ('74', '75', '76', '77', '78', '79')]
    assert len(rows) == 6
    sweep._select_scans(window, qapp, rows)
    sweep._select_images(window, qapp, None)
    data = _sum(window, qapp, '1000:1000000')
    assert recorder.exceptions == [] and len(data) == 6
    window.ui.mcaXAxisComboBox.setCurrentIndex(1)
    recorder.save_name = str(tmp_path / 'out')
    window.ui.mcaExportIntPushButton.click()
    qapp.processEvents()
    with open(str(tmp_path / 'out_flu.txt'), 'rb') as f:
        digest = hashlib.sha256(f.read().replace(b'\r\n', b'\n')).hexdigest()
    stored = {}
    if os.path.exists(HASHES):
        with open(HASHES) as f:
            stored = json.load(f)
    key = 'bu run, six getandsave_mca scans, _flu.txt (sum 1:1000, x = Qz)'   # test_api.py's label (86fb83d)
    if UPDATE:
        stored[key] = digest
        with open(HASHES, 'w') as f:
            json.dump(stored, f, indent=1, sort_keys=True)
            f.write('\n')
    assert stored.get(key) == digest


# ---- peak fitting of the fluorescence line (MCA "Fit") ---------------------

def _fit_one(w, qapp, row, guess=(6.3, 1e-2, 0.1)):
    sweep._select_images(w, qapp, [row])
    w.ui.mcaFitPushButton.click()
    qapp.processEvents()
    d = w.uipeakfit
    d.rangeLineEdit.setText(WINDOW)
    for j, v in enumerate(guess):
        d.peakTW.item(0, j).setText(str(v))
    qapp.processEvents()
    d.fitPushButton.click()
    qapp.processEvents()
    return d


def test_peak_fit_recovers_the_known_line(xf, qapp, recorder):
    """One Gaussian plus constant background fitted to one frame."""
    w, truth = xf
    recorder.messages.clear()
    d = _fit_one(w, qapp, 4)
    assert recorder.exceptions == [] and recorder.messages == []
    location, height, width = w.fitpeakpara[0]
    raw, line = synth.xfntr_spectrum(synth.XF_QZ[4])
    assert location == pytest.approx(20.0 * synth.XF_PEAK_CHANNEL, abs=0.1)     # eV, the tab's unit since 2026-12-01
    assert width == pytest.approx(20.0 * synth.XF_PEAK_SIGMA, rel=1e-3)
    assert height == pytest.approx(line.max() / synth.XF_MONITOR * LIVE, rel=1e-3)
    # flat background of 2 counts per channel
    assert w.fitbgpara[0] == pytest.approx(2 / synth.XF_MONITOR * LIVE, rel=0.05)
    assert float(d.chiLineEdit.text()) < 1.0      # noise-free synthetic data


def test_accepted_fit_intensity_is_height_times_width_as_coded(xf, qapp,
                                                              recorder):
    """Characterisation (PHYSICS_ISSUES P20). "Accept" stores
    height * sigma, i.e. the Gaussian area divided by sqrt(2 pi), with an
    error built from the two parameter errors without their covariance."""
    w, truth = xf
    _fit_one(w, qapp, 4)
    w.mcaIntData = []
    w.ui.mcaAcceptPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    frame, qz, energy, inten, err = w.mcaIntData[0]
    raw, line = synth.xfntr_spectrum(synth.XF_QZ[4])
    area = line.sum() / synth.XF_MONITOR * LIVE * 0.02      # keV * normalised
    assert inten == pytest.approx(area / np.sqrt(2 * np.pi), rel=2e-3)
    location, height, width = w.fitpeakpara[0]
    assert err == pytest.approx(np.sqrt(height ** 2 * w.fiterror[2] ** 2      # the width in keV, as before the tab
                                        + width ** 2 * w.fiterror[1] ** 2) / 1000)   # went to eV (2026-12-01)
    # as coded: the frame number and Qz stored are those of the first
    # selected spectrum
    assert (frame, qz) == (5, pytest.approx(synth.XF_QZ[4]))


def test_fit_all_gives_the_same_curve_shape_as_the_window_sum(xf, qapp,
                                                              recorder):
    """"Fit All" fits every selected frame with the parameters of the last
    fit as the start, and accepts each. Its intensity-vs-Qz curve must have
    the shape of the window-sum curve once the flat background is removed."""
    w, truth = xf
    _fit_one(w, qapp, 4)                       # leaves good starting values
    w.uipeakfit.close()
    sweep._select_images(w, qapp, None)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)  # as the user sees it step through the frames
    qapp.processEvents()
    steps = []
    p = w.mcaSpectra                              # #475: each step drawn on the spectra panel, as on the canvas
    real = p.repaint_now
    p.repaint_now = lambda: (steps.append(p.state()), real())
    w.ui.mcaFitAllPushButton.click()
    qapp.processEvents()
    w.uipeakfit.fitPushButton.click()
    qapp.processEvents()
    del p.repaint_now
    assert recorder.exceptions == []
    assert len(steps) == len(synth.XF_QZ)        # one picture per frame
    for st in steps:                              # its spectrum and its fit (red), zoomed on the fit
        (s,), (f,) = st['spectra'], st['fits']
        assert len(s['x']) == len(s['y']) == len(s['e']) > 0 and st['markers'] == [] and st['residuals'] is None
        assert (f['colour'], f['style'], f['width'], f['legend']) == ('#ff0000', '-', 1.5, False)   # 'r' as drawn
        assert f['x'].min() >= s['x'].min() - 1e-9 and f['x'].max() <= s['x'].max() + 1e-9   # on its spectrum
        xr, yr = abs(f['x'][-1] - f['x'][0]), f['y'].max() - f['y'].min()
        assert np.ravel(st['view']) == pytest.approx([f['x'][0] - 0.25 * xr, f['x'][-1] + 0.25 * xr,
                                                      f['y'].min() - 0.2 * yr, f['y'].max() + 0.2 * yr])
        assert st['legend']['shown'] and st['legend']['loc'] == 2                     # upper left, as before
        assert [e['label'] for e in st['legend']['entries']] == [s['label']]          # the spectrum only
        assert (st['title'], st['xlabel'], st['ylabel']) == ('Fluorescence Spectrum', 'Energy', 'Intensity')
    assert len({st['spectra'][0]['label'] for st in steps}) == len(steps)            # a frame each
    fitted = np.array(w.mcaIntData)
    assert len(fitted) == len(synth.XF_QZ)
    assert fitted[:, 1] == pytest.approx(synth.XF_QZ)
    lines = np.array([synth.xfntr_spectrum(q)[1].sum() for q in synth.XF_QZ])
    assert fitted[:, 3] / fitted[:, 3].max() == pytest.approx(
        lines / lines.max(), rel=5e-3)


def test_fit_curve_can_be_saved(xf, qapp, recorder, tmp_path):
    """Defect 6 (fixed): "Export Fit" writes <name>_fit.txt with the fitted
    curve; it used to write to a file called "(_fit.txt"."""
    w, truth = xf
    d = _fit_one(w, qapp, 4)
    recorder.save_name = str(tmp_path / 'line')
    d.exportFitPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    saved = np.loadtxt(str(tmp_path / 'line_fit.txt'))
    assert saved.shape[1] == 2
    # the curve is the fitted Gaussian plus background on the fit range
    assert 5600 <= saved[0, 0] and saved[-1, 0] <= 7200                          # eV
    peak = saved[np.argmax(saved[:, 1])]
    assert peak[0] == pytest.approx(6400, abs=20)
    assert peak[1] == pytest.approx(w.fitpeakpara[0][1] + w.fitbgpara[0], rel=1e-2)


def test_saving_before_fitting_or_cancelling_writes_nothing(xf, qapp, recorder,
                                                           tmp_path):
    w, truth = xf
    sweep._select_images(w, qapp, [4])
    w.ui.mcaFitPushButton.click()
    qapp.processEvents()
    d = w.uipeakfit
    recorder.messages.clear()
    recorder.save_name = str(tmp_path / 'early')
    d.exportFitPushButton.click()          # nothing fitted yet
    d.exportParaPushButton.click()         # MCA fits have no parameter report
    qapp.processEvents()
    assert recorder.exceptions == []
    assert len(recorder.messages) == 2
    d = _fit_one(w, qapp, 4)
    recorder.save_name = ''                # user cancels the file chooser
    d.exportFitPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert [n for n in os.listdir(str(tmp_path)) if n.endswith('_fit.txt')
            or n.endswith('_par.txt')] == []


def test_export_after_a_refused_selection_writes_nothing_and_says_why(xf, qapp, recorder, tmp_path):
    """With a monitor the MCA data lacks, a new selection is refused but kept, so the spectra read are those of the
    selection before; Export looked for the others (KeyError in saveMcaData, found by the sweep's random walk on
    2026-12-03)."""
    w, truth = xf
    sweep._select_images(w, qapp, [0])
    assert sorted(w.nomMcaData) == [0]
    w.ui.mcaNormComboBox.setCurrentIndex(w.ui.mcaNormComboBox.findText('Monb'))     # the files have Monc only
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    assert len(w.selectedMcaScanNums) == len(synth.XF_QZ) and sorted(w.nomMcaData) == [0]
    recorder.messages.clear()
    recorder.save_name = str(tmp_path / 'frames')
    w.ui.mcaExportPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert [n for n in os.listdir(str(tmp_path)) if n.startswith('frames')] == []
    assert any('Not exported' in m for m in recorder.messages)


def test_cancelled_exports_write_nothing(xf, qapp, recorder, tmp_path):
    """With data present and the file chooser cancelled, neither MCA export
    writes a file (they used to write "_flu.txt" and per-frame files into
    the working directory)."""
    w, truth = xf
    _sum(w, qapp)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    before = (set(os.listdir(root)), set(os.listdir(str(tmp_path))))
    recorder.save_name = ''
    w.ui.mcaExportIntPushButton.click()
    w.ui.mcaExportPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert (set(os.listdir(root)), set(os.listdir(str(tmp_path)))) == before
    # and with a name, the per-frame export writes one file per selected frame
    recorder.save_name = str(tmp_path / 'frames')
    w.ui.mcaExportPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    written = [n for n in os.listdir(str(tmp_path)) if n.startswith('frames')]
    assert len(written) == len(synth.XF_QZ)
