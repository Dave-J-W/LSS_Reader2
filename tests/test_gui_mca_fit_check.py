"""The MCA tab's sub-tabs and the "Fit check" layout (#354; the owner, 2026-12-01: "shaded fit windows, k_beta/K_alpha
ratio plot, a place to put a single fit for close inspection with residuals, and the requisite xfntr result", and
"the legacy fit dialog showed every fit as it came in and i expect to see the same in the sub-tab"). Synthetic
XFNTR spectra only: a line at 6.40 keV (Fe Kα in the table) on a flat background, with a Kβ added at 0.12 of its
area."""
import numpy as np
import pytest

import mcacheck
import sweep
import synth
from lss_core.fitcore import fluorescence as fl

pytestmark = pytest.mark.gui

WINDOW = '5600:7200'


KB_RATIO = 0.12                                       # the Kβ put into the spectra, as a fraction of the line's area
KB_CHANNEL = 7.058 / synth.XF_CALIB[1]                # Fe Kβ, the partner of the 6.40 keV line


def _open(window, qapp, tmp_path):
    spec, truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    window.prefs['auto_save'] = False
    window.ui.PlotWidget.setCurrentWidget(window.ui.mcaTab)
    sweep._select_scans(window, qapp, None)
    sweep._select_images(window, qapp, None)
    window.ui.mcaRanLineEdit.setText(WINDOW)
    return window


@pytest.fixture
def xf(window, qapp, tmp_path):
    """The synthetic XFNTR series as it is: one line, no Kβ."""
    return _open(window, qapp, tmp_path)


@pytest.fixture
def xf_kb(window, qapp, tmp_path, monkeypatch):
    plain = synth.xfntr_spectrum

    def with_kb(qz):                                  # the same spectra with a Kβ of known area beside the line
        raw, line = plain(qz)
        ch = np.arange(1, synth.XF_CHANNELS + 1)
        kb = np.exp(-(ch - KB_CHANNEL) ** 2 / 2.0 / synth.XF_PEAK_SIGMA ** 2)
        kb = np.round(KB_RATIO * line.sum() * kb / kb.sum())
        return raw + kb, line
    monkeypatch.setattr(synth, 'xfntr_spectrum', with_kb)
    return _open(window, qapp, tmp_path)


WIDTHS = np.array([0.02, -0.01, -0.02, 0.01])         # channel k is (1 + WIDTHS[k mod 4]) times as wide (#458)


@pytest.fixture
def xf_widths(window, qapp, tmp_path, monkeypatch):
    """The series as Poisson counts on a smooth background, the channels' widths repeating every 4 channels. Seed
    458: at 512 channels some seeds are refused as scaled (xrf-fitbench #44; test_mca_checks)."""
    plain = synth.xfntr_spectrum

    def patterned(qz):
        raw, line = plain(qz)
        ch = np.arange(1, synth.XF_CHANNELS + 1)
        mean = (raw + 300.0 * np.exp(-ch / 400.0) + 50.0) * (1 + WIDTHS[ch % 4])
        return np.random.default_rng([458, int(round(qz * 1e4))]).poisson(mean).astype(float), line
    monkeypatch.setattr(synth, 'xfntr_spectrum', patterned)
    return _open(window, qapp, tmp_path)


def _check(w):
    return w.mcaCheckPages[0]


def test_sub_tabs_and_the_layouts_list(xf, qapp, recorder):
    w = xf
    tabs = w.mcaSubTabs
    assert [tabs.tabText(i) for i in range(tabs.count())] == ['Spectra'] + [l.name for l in mcacheck.LAYOUTS]
    assert tabs.widget(0) is w.mcaPlotSplitter and tabs.currentIndex() == 0     # today's plots, first
    assert all(tabs.tabToolTip(i) for i in range(tabs.count()))
    e = _check(w)
    for b in (e['pick'], e['play'], e['half']):
        assert b.toolTip()
    tabs.setCurrentIndex(2) if tabs.count() > 2 else None
    w.mcaCheckChanged()
    assert e['dirty'] and e.get('state') is None                                # not drawn while hidden
    tabs.setCurrentIndex(0)
    w.mcaFitLinesPushButton.click()                 # owner, 2026-12-08: Fit lines brings the Fit check forward
    qapp.processEvents()
    assert tabs.currentIndex() == 1
    assert not e['dirty'] and e['state'] and len(e['state']['fits']) == len(synth.XF_QZ)
    assert recorder.exceptions == []


def test_fit_lines_reports_the_header(xf, qapp, recorder):
    """#408: Fit lines says, once, when #@CHANN disagrees with the spectra, and fits as before. The synthetic
    files have no #@CHANN: nothing is said."""
    w = xf
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert not any('#@CHANN' in m for m in recorder.messages)
    before = [list(r) for r in w.mcaIntData]
    for n in w.selectedMcaScanNums:
        w.mcaPar[n]['Chann'] = [500, 0, 499, 1]
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    said = [m for m in recorder.messages if '#@CHANN' in m]
    assert len(said) == 1 and said[0].startswith('Fit lines: #@CHANN 500 0 499 1 disagrees'), said
    assert 'holds 512' in said[0] and 'spectra)' not in said[0]
    assert np.allclose(np.array(w.mcaIntData, float), np.array(before, float), equal_nan=True)
    assert recorder.exceptions == []


def test_fit_lines_reports_the_channel_widths(xf_widths, qapp, recorder):
    """#458: Fit lines tests the raw counts' sum for a periodic pattern in the channel widths and says, once, what
    it finds: the period and each class's excess, the classes numbered by channel number mod 4 from the file's
    first channel (1 here: no #@CHANN). The fit is the same with or without the test."""
    w = xf_widths
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    said = [m for m in recorder.messages if 'channel widths' in m]
    assert len(said) == 1 and said[0].startswith('Fit lines: The channel widths repeat every 4 channels'), said
    r = w.mcaWidthResult
    assert r['found'] and r['period'] == 4 and not r['refused']
    assert np.abs(r['amplitude'] - WIDTHS).max() < 0.004
    before = np.array(w.mcaIntData, float)
    w.mcaWidthCheck = lambda nums: ''                                          # the same fit, the test left out
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert np.allclose(np.array(w.mcaIntData, float), before, equal_nan=True)
    assert recorder.exceptions == []


def test_fit_lines_width_test_quiet_or_refused(xf, qapp, recorder):
    """#458: nothing is said when the test finds nothing (the plain synthetic spectra: too few counts outside the
    lines to test); raw counts that are not whole numbers are refused, and that is said as information (a check not
    made, owner 2026-12-08), with the fit unchanged."""
    w = xf
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert not any('channel-width' in m or 'channel widths' in m for m in recorder.messages)
    assert not w.mcaWidthResult['found'] and not w.mcaWidthResult['refused']
    before = np.array(w.mcaIntData, float)
    for n in w.selectedMcaScanNums:                                            # only the test reads the raw counts
        w.mcaData[n]['Vortex'] = list(np.asarray(w.mcaData[n]['Vortex'], float) * 1.5 + 0.25)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    said = [m for m in recorder.messages if 'channel-width' in m]
    assert len(said) == 1 and said[0] == 'Fit lines: ' + w.MCA_WIDTH_SKIPPED, said
    assert w.mcaWidthResult['refused']
    assert np.allclose(np.array(w.mcaIntData, float), before, equal_nan=True)
    assert recorder.exceptions == []


def test_the_four_panels(xf_kb, qapp, recorder):
    w = xf_kb
    w.mcaSubTabs.setCurrentIndex(1)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    e = _check(w)
    st, ax = e['state'], e['axes']
    n = len(synth.XF_QZ)
    # (a) the sum, log y, the fit window and the partner's shaded, markers
    assert ax['a'].get_yscale() == 'log' and len(ax['a'].patches) == 2
    labels = {t.get_text() for t in ax['a'].texts}
    assert {'line', 'Kβ', 'elastic', 'line esc', 'elastic esc'} <= labels
    assert st['partner']['element'] == 'Fe K'                                  # 6.40 keV: Fe Kα in the table
    # (b) the picked fit with its pulls; the curve is the fit's model on the tab's eV axis
    f = st['fits'][st['picked']]
    fit = [l for l in ax['b'].lines if str(l.get_label()).startswith('fit, χ²/dof')]
    assert len(fit) == 1
    x = np.asarray(fit[0].get_xdata()) / 1000.0
    assert np.allclose(fit[0].get_ydata(), f.model(x))
    assert any('background' == l.get_label() for l in ax['b'].lines)
    pulls = [l for l in ax['pulls'].lines if len(l.get_xdata()) > 1]
    assert pulls and np.isfinite(pulls[-1].get_ydata()).all()
    # (c) the result: the reader's fit with XeRay and the side-band sum beside it
    r = st['rows']
    assert len(r['x']) == n and r['xname'] == 'energy'                         # the X-axis default (2026-12-08)
    assert np.all(np.isfinite(r['net'])) and np.all(np.isfinite(r['xeray']))
    assert sum(1 for l in ax['c'].lines if l.get_marker() == 'x') and sum(1 for l in ax['c'].lines if l.get_marker() == '+')
    # (d) Kβ/Kα: the Kβ put in at 0.12 of the line's area is read back (rounded counts, its own fit window)
    p = st['partner']
    assert len(p['ratio']) == n and np.all(np.isfinite(p['ratio_err'])) and np.all(p['ratio_err'] > 0)
    assert np.all(np.abs(p['ratio'] - KB_RATIO) < 4 * p['ratio_err'] + 0.1 * KB_RATIO)   # the width scaled by the model: +4 %
    assert len(ax['d'].lines) >= 1
    assert p['table'] is None or p['table'] == pytest.approx(fl.table_ratio('Fe K'))
    assert recorder.exceptions == []


def test_one_line_alone_the_three_agree_and_no_ratio(xf, qapp, recorder):
    """Without a Kβ the reader's fit, XeRay and the side-band sum agree, and the Kβ/Kα ratio is about 0: 0.005, the
    line's own tail in the partner window (this synthetic line is 1.65 × the detector's width).
    (With the Kβ 0.66 keV above, as in xf_kb, it lies in the right side band and the side-band sum reads 12 % low:
    the check shows a partner line next to the window.)"""
    w = xf
    w.mcaSubTabs.setCurrentIndex(1)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    st = _check(w)['state']
    r = st['rows']
    assert np.allclose(r['net'], r['y'], rtol=0.03) and np.allclose(r['xeray'], r['y'], rtol=0.03)
    p = st['partner']
    assert np.all(np.abs(p['ratio']) < 0.01)          # the line's tail in the partner window: 0.005 (4 % of 0.13)
    assert recorder.exceptions == []


def test_every_fit_shown_as_it_comes_in(xf, qapp, recorder):
    """As the legacy Fit All: after Fit lines the single-fit panel steps through every fit, from the first."""
    w = xf
    w.mcaSubTabs.setCurrentIndex(1)
    w.mcaCheckTimer.timeout.disconnect()                                       # stepped by hand (a timer races)
    e = _check(w)
    w.mcaFitLinesPushButton.click()
    assert w.mcaCheckTimer.isActive() and w.mcaCheckPicked == 0
    seen = [e['pick'].value()]
    for _ in range(len(synth.XF_QZ) + 2):
        w.mcaCheckStep()
        seen.append(e['pick'].value())
    assert seen[:len(synth.XF_QZ)] == list(range(1, len(synth.XF_QZ) + 1))
    assert not w.mcaCheckTimer.isActive() and w.mcaCheckPicked == len(synth.XF_QZ) - 1
    assert '(b) spectrum %d of %d' % (len(synth.XF_QZ), len(synth.XF_QZ)) in e['axes']['b'].get_title()
    e['play'].click()                                                          # Play: again from the first
    assert w.mcaCheckPicked == 0 and w.mcaCheckTimer.isActive()
    e['pick'].setValue(4)                                                      # the spin box picks, and stops it
    assert w.mcaCheckPicked == 3 and not w.mcaCheckTimer.isActive()
    assert '(b) spectrum 4 of' in e['axes']['b'].get_title()
    assert recorder.exceptions == []


def test_a_click_in_the_result_picks_the_spectrum(xf, qapp, recorder):
    w = xf
    w.resize(1400, 1000)
    w.mcaSubTabs.setCurrentIndex(1)
    w.mcaFitLinesPushButton.click()
    w.mcaCheckTimer.stop()
    e = _check(w)
    e['canvas'].draw()
    ax = e['axes']['c']
    r = e['state']['rows']
    px, py = ax.transData.transform((r['x'][6], r['y'][6]))

    class Ev:
        inaxes, x, y, xdata = ax, px, py, r['x'][6]
    w.mcaCheckClicked(e, Ev)
    assert w.mcaCheckPicked == 6 and e['pick'].value() == 7
    assert recorder.exceptions == []


def test_core_checks():
    e = np.arange(0.0, 10.0, 0.01)
    y = 2.0 + 0.1 * e + np.where(np.abs(e - 5.0) < 0.2, 10.0, 0.0)
    d = np.column_stack([e, y, np.full_like(e, 0.1)])
    net, err, bg = fl.window_net(d, 4.7, 5.3)
    assert net == pytest.approx(10.0 * 39)                                     # the line's 39 channels, background off
    assert err > np.sqrt(np.sum(d[(e >= 4.7) & (e <= 5.3), 2] ** 2))           # the bands' error added
    assert np.isnan(fl.window_net(d, 0.0, 0.5)[0])                             # no left band
    assert fl.partner_line(8.64)['partner_kev'] == pytest.approx(9.572)        # Zn Kα -> Kβ
    assert fl.partner_line(4.65)['partner'] == 'Lβ1'                           # La Lα -> Lβ1
    assert fl.partner_line(3.0) is None
    t = fl.table_ratio('Zn K')
    assert t is None or 0.12 < t < 0.15                                        # PyMca's Kβ/Kα for Zn, 0.137
    assert fl.table_ratio('Pb L') is None
