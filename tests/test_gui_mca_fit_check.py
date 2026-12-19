"""The MCA tab's sub-tabs and the "Fit check" layout (#354; the owner, 2026-12-01: "shaded fit windows, k_beta/K_alpha
ratio plot, a place to put a single fit for close inspection with residuals, and the requisite xfntr result", and
"the legacy fit dialog showed every fit as it came in and i expect to see the same in the sub-tab"). Synthetic
XFNTR spectra only: a line at 6.40 keV (Fe Kα in the table) on a flat background, with a Kβ added at 0.12 of its
area."""
import time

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
    # #738 Task 5a: Fit setup after Spectra, then the layouts
    assert [tabs.tabText(i) for i in range(tabs.count())] == ['Spectra', 'Fit setup'] + [l.name for l in mcacheck.LAYOUTS]
    assert tabs.widget(0) is w.mcaPlotSplitter and tabs.currentIndex() == 0     # today's plots, first
    assert all(tabs.tabToolTip(i) for i in range(tabs.count()))
    e = _check(w)
    for b in (e['pick'], e['play'], e['half']):
        assert b.toolTip()
    tabs.setCurrentWidget(w.mcaFitSetup)            # another sub-tab on show (#738: index 2 is the Fit check now)
    w.mcaCheckChanged()
    assert e['dirty'] and e.get('state') is None                                # not drawn while hidden
    tabs.setCurrentIndex(0)
    w.mcaFitLinesPushButton.click()                 # owner, 2026-12-08: Fit lines brings the Fit check forward
    qapp.processEvents()
    assert tabs.currentWidget() is e['page']        # the Fit check, by its page (#738: Fit setup is index 1)
    deadline = time.monotonic() + 10                # #743 step 3: the result's redraw comes a pass or two later, by
    while (e['dirty'] or w.__dict__.get('mcaCheckLaterCalls')) and time.monotonic() < deadline:   # itself: the event
        qapp.processEvents()                        # loop runs until it has (one pass was too few on a slow runner)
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
    w.mcaSubTabs.setCurrentWidget(_check(w)['page'])
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert w.mcaPartnerWait()                  # #743: the partner areas come from a worker; drawn once they are taken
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
    w.mcaSubTabs.setCurrentWidget(_check(w)['page'])
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert w.mcaPartnerWait()                  # #743: the partner areas come from a worker; drawn once they are taken
    st = _check(w)['state']
    r = st['rows']
    assert np.allclose(r['net'], r['y'], rtol=0.03) and np.allclose(r['xeray'], r['y'], rtol=0.03)
    p = st['partner']
    assert np.all(np.abs(p['ratio']) < 0.01)          # the line's tail in the partner window: 0.005 (4 % of 0.13)
    assert recorder.exceptions == []


def test_every_fit_shown_as_it_comes_in(xf, qapp, recorder):
    """As the legacy Fit All: after Fit lines the single-fit panel steps through every fit, from the first."""
    w = xf
    w.mcaSubTabs.setCurrentWidget(_check(w)['page'])
    w.mcaCheckTimer.timeout.disconnect()                                       # stepped by hand (a timer races)
    e = _check(w)
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()                              # #743 step 3: redrawn and played in a later pass; made now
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


SLOW_DRAW_S = 0.3           # #743: a Fit check drawing as slow as on the owner's screen, longer than a step's 250 ms


def test_play_leaves_the_window_time_between_steps_however_slow_a_drawing(xf, qapp, recorder):
    """#743: each step of Play is drawn before the next is armed, and the next comes at least MCA_CHECK_GAP_MS after
    it; a repeating timer fired again as soon as each slow drawing ended, and the window froze while the fits played.
    The drawings are made slower than a step on purpose; a heartbeat timer must fire between every two steps."""
    import time
    from PyQt5.QtCore import QTimer
    w = xf
    w.mcaSubTabs.setCurrentWidget(_check(w)['page'])
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()                              # #743 step 3: redrawn and played in a later pass; made now, so a
    w.mcaCheckTimer.stop()                          # play it starts cannot come in the middle of the measured one
    e = _check(w)
    cv = e['canvas']
    cv.draw()
    spans, steps, beats = [], [], []

    def slow(real):
        def run(*a, **k):
            s = time.perf_counter()
            time.sleep(SLOW_DRAW_S)
            try:
                return real(*a, **k)
            finally:
                spans.append((s, time.perf_counter()))
        return run
    cv.draw = slow(cv.draw)
    cv.draw_part = slow(cv.draw_part)
    real_step = w.mcaCheckStep

    def step():
        s = time.perf_counter()
        try:
            real_step()
        finally:
            steps.append(s)
            spans.append((s, time.perf_counter()))
    w.mcaCheckTimer.timeout.disconnect()
    w.mcaCheckTimer.timeout.connect(step)
    beat = QTimer()
    beat.setInterval(10)
    beat.timeout.connect(lambda: beats.append(time.perf_counter()))
    beat.start()
    e['play'].click()
    end = time.perf_counter() + 2.5
    while time.perf_counter() < end and (w.mcaCheckTimer.isActive() or not steps):
        qapp.processEvents()
        time.sleep(0.002)
    beat.stop()
    w.mcaCheckTimer.stop()
    assert len(steps) >= 3
    for a, b in zip(steps, steps[1:]):
        busy = max(t1 for t0, t1 in spans if t1 <= b)          # the last drawing or step that ended before b
        assert b - busy >= 0.8 * w.MCA_CHECK_GAP_MS / 1000.0, (a, b, busy)
        assert any(busy < t < b for t in beats)                 # the window's own events ran in between
    assert recorder.exceptions == []



def test_the_partner_arriving_during_play_still_leaves_the_window_its_time(xf_kb, qapp, recorder):
    """#743 step 2: the partner areas come from a worker, so they can arrive while Play runs. Their full drawing must
    not run into the step armed before it: the next step is armed again MCA_CHECK_GAP_MS after that drawing. Before
    this, the armed step fired as soon as the arrival's (slow) drawing ended, with no time for the window between
    them (seen on CI as 6 ms)."""
    import time
    from PyQt5.QtCore import QTimer
    w = xf_kb
    w.mcaSubTabs.setCurrentWidget(_check(w)['page'])
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert w.mcaPartnerWait()
    w.mcaCheckTimer.stop()
    e = _check(w)
    cv = e['canvas']
    cv.draw()
    spans, steps, arrivals = [], [], []

    def slow(real):
        def run(*a, **k):
            s = time.perf_counter()
            time.sleep(SLOW_DRAW_S)
            try:
                return real(*a, **k)
            finally:
                spans.append((s, time.perf_counter()))
        return run
    cv.draw = slow(cv.draw)
    cv.draw_part = slow(cv.draw_part)
    real_step = w.mcaCheckStep

    def step():
        s = time.perf_counter()
        try:
            real_step()
        finally:
            steps.append(s)
            spans.append((s, time.perf_counter()))
    w.mcaCheckTimer.timeout.disconnect()
    w.mcaCheckTimer.timeout.connect(step)

    def arrive():                       # the areas arriving while a step is armed: the redraw the poll makes
        if w.mcaCheckTimer.isActive():
            s = time.perf_counter()
            e['dirty'] = True           # as a real arrival marks the page that showed the partner as still to come
            w.mcaPartnerRedraw()
            arrivals.append((s, time.perf_counter()))
            spans.append(arrivals[-1])
    e['play'].click()
    QTimer.singleShot(700, arrive)
    end = time.perf_counter() + 4.0
    while time.perf_counter() < end and (w.mcaCheckTimer.isActive() or not steps):
        qapp.processEvents()
        time.sleep(0.002)
    w.mcaCheckTimer.stop()
    assert arrivals, 'the arrival came while no step was armed: lengthen the play or move the arrival'
    assert len(steps) >= 3
    for a, b in zip(steps, steps[1:]):
        busy = max(t1 for t0, t1 in spans if t1 <= b)
        assert b - busy >= 0.8 * w.MCA_CHECK_GAP_MS / 1000.0, (a, b, busy, arrivals)
    assert recorder.exceptions == []

def _region(buf, ax, canvas):
    """The pixels of ``ax`` with its labels, title and legend, from an RGBA buffer of ``canvas``'s picture."""
    bb = ax.get_tightbbox(canvas.get_renderer())
    h = buf.shape[0]
    return buf[max(int(h - bb.y1) - 1, 0):int(h - bb.y0) + 1, max(int(bb.x0) - 1, 0):int(bb.x1) + 1]


def test_a_play_step_redraws_only_the_single_fit_panel_and_draws_it_as_a_full_drawing_would(xf, qapp, recorder):
    """#743: a step of Play draws only (b) and its pulls over the last full picture. The other panels' pixels stay
    as they were; (b) shows the picked spectrum, as a full drawing of the same state shows it; a pick by hand stops
    the play and the whole page is drawn again."""
    w = xf
    w.mcaSubTabs.setCurrentWidget(_check(w)['page'])
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()                              # #743 step 3: redrawn and played in a later pass; made now
    w.mcaCheckTimer.stop()
    w.mcaCheckTimer.timeout.disconnect()                                       # stepped by hand (a timer races)
    e = _check(w)
    cv, axes = e['canvas'], e['axes']
    e['play'].click()                                    # spectrum 1, drawn whole
    cv.draw()
    before = np.asarray(cv.buffer_rgba()).copy()
    full = []
    real = cv.draw
    cv.draw = lambda: (full.append(1), real())[1]
    for _ in range(3):
        w.mcaCheckStep()
    assert full == [] and w.mcaCheckPicked == 3          # three steps, none drawn whole
    assert '(b) spectrum 4 of' in axes['b'].get_title()
    after = np.asarray(cv.buffer_rgba()).copy()
    for name in ('a', 'c', 'd'):                         # untouched, to the pixel
        assert np.array_equal(_region(after, axes[name], cv), _region(before, axes[name], cv)), name
    assert not np.array_equal(_region(after, axes['b'], cv), _region(before, axes['b'], cv))
    del cv.draw
    engine = cv.figure.get_layout_engine()
    cv.figure.set_layout_engine('none')                  # the same state drawn whole where the panels are now (a
    cv.draw()                                            # step keeps the last full drawing's layout)
    whole = np.asarray(cv.buffer_rgba()).copy()
    cv.figure.set_layout_engine(engine)
    for name in ('b', 'pulls'):
        assert np.array_equal(_region(after, axes[name], cv), _region(whole, axes[name], cv)), name
    e['pick'].setValue(2)                                # a pick by hand: the play stops, the page is drawn whole
    assert not w.mcaCheckTimer.isActive() and cv._draw_pending
    cv.draw()
    assert '(b) spectrum 2 of' in axes['b'].get_title()
    assert recorder.exceptions == []


def test_a_click_in_the_result_picks_the_spectrum(xf, qapp, recorder):
    w = xf
    w.resize(1400, 1000)
    w.mcaSubTabs.setCurrentWidget(_check(w)['page'])
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()                              # #743 step 3: redrawn and played in a later pass; made now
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
