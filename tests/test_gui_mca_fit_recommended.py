"""The preference "Choose the fit method from the conditions" (fitbench phase 6, task 4): with it
on, Fit lines calls lss_core.fitcore.fluorescence.fit_line_series_recommended and the fit list's tooltip says the method,
the conditions and why; with it off (the default), the rows are those of fit_line_series as before."""
import pytest

import sweep
import synth

pytestmark = pytest.mark.gui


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


def _fit(w, qapp):
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    return [list(r) for r in w.mcaIntData], w.ui.mcaDataListWidget.toolTip(), w.command


# #439: Fit lines over the line's own window (5.6-7.2 keV) in quick, 0.1-0.2 s a fit; over the whole spectrum, the
# Range as it ships (0:100000 eV), 5-10 s a fit here and up to 50 s on CI, nightly (slow)
RANGES = [pytest.param('5600:7200', id='line'), pytest.param(None, id='whole', marks=pytest.mark.slow)]


@pytest.mark.parametrize('rng', RANGES)
def test_the_tooltip_shows_the_method(xf, qapp, recorder, rng):
    w = xf
    if rng:
        w.ui.mcaRanLineEdit.setText(rng)
    assert w.prefs.get('mca_fit_recommended') is False     # off by default (#485, #488)
    w.prefs['mca_fit_recommended'] = False
    off_rows, off_tip, off_cmd = _fit(w, qapp)
    assert 'chosen from the conditions' not in off_tip and 'chosen from the conditions' not in off_cmd
    w.prefs['mca_fit_recommended'] = True
    on_rows, on_tip, on_cmd = _fit(w, qapp)
    # the synthetic XFNTR curve: its Qz takes 3 or more levels, so the type is the XFNTR curve's, and the tooltip says why
    assert on_tip.startswith('Experiment type: xfntr (') and 'Qz levels' in on_tip.splitlines()[0]
    assert 'Fit method chosen from the conditions:' in on_tip
    assert 'Recognised:' in on_tip                      # the file states the beam energy: the conditions are told
    assert on_tip.endswith(off_tip)                     # the list's own tooltip follows the choice
    assert 'the method chosen from the conditions' in on_cmd
    assert len(on_rows) == len(off_rows)
    # refilling the list restores its own tooltip: window sums refill it, and no fit was chosen. This was a test of
    # its own; it shares these fits now, since each Fit lines here costs 6 s locally and up to 50 s on CI (#491)
    assert on_tip != off_tip
    w.mcaSumAll()
    qapp.processEvents()
    assert w.ui.mcaDataListWidget.toolTip() == off_tip
    w.prefs['mca_fit_recommended'] = False             # off again: the tooltip and the rows as before
    again_rows, again_tip, _ = _fit(w, qapp)
    assert again_tip == off_tip
    assert repr(again_rows) == repr(off_rows)
    assert recorder.exceptions == []


def test_fit_lines_over_the_range_as_it_ships_one_spectrum(xf, qapp, recorder):
    """#439 review: the quick suite's one Fit lines over the whole spectrum, the Range as it ships, on one spectrum
    (the cases above fit nine there only nightly)."""
    w = xf
    assert w.ui.mcaRanLineEdit.text() == '0:100000'
    sweep._select_images(w, qapp, [4])
    rows, tip, cmd = _fit(w, qapp)
    assert len(rows) == 1 and all(v == v for v in rows[0])          # one row, no NaN
    assert recorder.exceptions == []


def test_the_type_from_the_selection(xf):
    w = xf
    nums = list(w.selectedMcaScanNums)
    assert w.mcaExperimentType(nums[:1])[0] == 'single_spectrum'
    assert w.mcaExperimentType(nums)[0] == 'xfntr'
    for n in nums:                                      # the same Qz for every spectrum: a series in time
        w.mcaPar[n]['Q'] = list(w.mcaPar[n]['Q'][:2]) + [0.02] + list(w.mcaPar[n]['Q'][3:])
    kind, why = w.mcaExperimentType(nums)
    assert kind == 'time_series' and 'one Qz' in why


def _set_qz(w, nums, values):
    for n, q in zip(nums, values):
        w.mcaPar[n]['Q'] = list(w.mcaPar[n]['Q'][:2]) + [q] + list(w.mcaPar[n]['Q'][3:])


def test_the_type_counts_distinct_qz_levels(xf):
    """Second review: repeat scans at one nominal Qz spread by more than the Qz jitter (3e-5 1/A); readbacks within
    5e-4 1/A are one level, and an XFNTR curve has at least 3 levels. A NaN Qz is not known: a series in time."""
    w = xf
    nums = list(w.selectedMcaScanNums)
    assert len(nums) >= 4
    _set_qz(w, nums, [0.020 + (-1) ** k * 1.5e-4 * (k % 3) for k in range(len(nums))])     # repeats, spread 3e-4
    kind, why = w.mcaExperimentType(nums)
    assert kind == 'time_series' and 'one Qz' in why
    _set_qz(w, nums, [0.010 + 0.0012 * k for k in range(len(nums))])                     # a real-looking curve
    kind, why = w.mcaExperimentType(nums)
    assert kind == 'xfntr' and '%d Qz levels' % len(nums) in why
    _set_qz(w, nums, [0.020, 0.0202] + [0.030] * (len(nums) - 2))                        # two levels: not a curve
    assert w.mcaExperimentType(nums)[0] == 'time_series'
    _set_qz(w, nums, [0.010 + 0.0012 * k for k in range(len(nums))])
    w.mcaPar[nums[1]]['Q'][2] = float('nan')
    kind, why = w.mcaExperimentType(nums)
    assert kind == 'time_series' and 'not known (not a number)' in why


def test_the_type_when_the_qz_is_not_in_the_parameters(xf):
    """The failure branch: no Q in a spectrum's parameters (the list itself always has one, so this is a guard)."""
    w = xf
    nums = list(w.selectedMcaScanNums)
    del w.mcaPar[nums[0]]['Q']
    kind, why = w.mcaExperimentType(nums)
    assert kind == 'time_series' and 'not known' in why
    w.mcaPar[nums[0]]['Q'] = ['x', 'y', 'not a number']
    assert w.mcaExperimentType(nums)[0] == 'time_series'


def _toggle_escape(w, qapp):
    """The Si escape changed in the Fit setup sub-tab (the Fit options panel's box until #738 Task 5b)."""
    w.showMcaFitOptions()
    c = w.mcaFitSetup.control('sum.escape')
    c.set_value('none' if c.value() != 'none' else 'strip')
    qapp.processEvents()
    return w.prefs['mca_line_options']


@pytest.mark.parametrize('kept, want', [
    ({'detector_width': False, 'noise_kev': 0.12, 'strip_escape': True, 'noise_set': False}, False),
    ({'detector_width': False, 'noise_kev': 0.12, 'strip_escape': True, 'noise_set': True}, True),
    ({'detector_width': False, 'noise_kev': 0.105, 'strip_escape': True}, True),        # kept before the key
    ({'detector_width': False, 'noise_kev': 0.12, 'strip_escape': True}, False),
])
def test_noise_set_is_unchanged_by_the_other_options(window, qapp, recorder, kept, want):
    w = window
    w.prefs['mca_line_options'] = dict(kept)
    assert w.mcaNoiseSet() is want
    got = _toggle_escape(w, qapp)
    assert got['noise_set'] is want and got['strip_escape'] is not kept['strip_escape']
    assert recorder.exceptions == []


def _tooltip_method(tip):
    """The bench id the tooltip names as what ran: 'Fit method chosen from the conditions: label
    (id).'"""
    head = [ln for ln in tip.splitlines() if ln.startswith('Fit method chosen from the conditions')][0]
    return head.split('conditions: ', 1)[1].split('.', 1)[0].rsplit('(', 1)[1].rstrip(')')


def test_a_chosen_method_runs_through_the_committed_table(xf, qapp, recorder):
    """One spectrum, the noise set, the committed lss_core/data/fit_rules.json: the method the tooltip names is the
    one that ran (the rows are its fit_line_series, its errors times the table's scale), and they differ from the
    default's as its options differ."""
    import numpy as np
    from lss_core.fitcore import fluorescence as fluo
    w = xf
    sweep._select_images(w, qapp, [0])
    nums = list(w.selectedMcaScanNums)
    assert len(nums) == 1
    w.prefs['mca_fit_recommended'] = False                  # the reader's fit as set (the default until 2026-12-06)
    off_rows, _, _ = _fit(w, qapp)
    w.prefs['mca_line_options'] = dict(w.mcaLineOptions(), noise_set=True)
    w.prefs['mca_fit_recommended'] = True
    on_rows, tip, cmd = _fit(w, qapp)
    assert tip.startswith('Experiment type: single spectrum (one spectrum selected)')
    mid = _tooltip_method(tip)
    fit, why = fluo.reader_method(mid, 1)
    assert fit is not None, why
    assert ('(%s)' % mid) in cmd and "the reader's fit (default)" not in cmd
    data = [w.mcaKeV(n) for n in nums]
    lo = w.mcaLineOptions()
    o = w.mcaLinesFit['options']
    plain = fluo.fit_line_series(data, o, noise_kev=lo['noise_kev'], **fit)
    r, j, step = plain['each'][0], plain['j'], plain['step']
    scale = w.mcaLinesFit['error_scale']
    assert on_rows[0][3] == pytest.approx(r.peaks[j].area / step)
    assert on_rows[0][4] == pytest.approx(r.peaks[j].area_err / step * scale)
    # LSS_Reader2 #484 (a defect fixed at once, #486): one spectrum keeps the detector's width in the recommender;
    # the table's readereach:m=p1p3+fallback runs as its twin readereach:m=p1p2p3+credible with its own errors
    # (before, the spectrum's own width, its errors times the cell's scale: a deliberate change of this expectation)
    assert mid == 'readereach:m=p1p2p3+credible' and fit['detector_width'] and scale == 1.0
    assert 'run at the detector\'s width instead' in tip
    default = dict(poisson=True, detector_width=True, strip_escapes=True, credible=True)   # auto, one spectrum (#344)
    if {k: fit[k] for k in ('detector_width', 'strip_escapes', 'poisson')} != \
            {k: default[k] for k in ('detector_width', 'strip_escapes', 'poisson')}:
        assert on_rows[0][3] != off_rows[0][3]           # another fit: another area
    assert recorder.exceptions == []


def test_the_recommended_fit_is_drawn_live_then_redrawn_once_with_the_chosen_method(xf, qapp, recorder,
                                                                                    monkeypatch):
    """#743 (d), the owner's m743d (2026-12-20): with the recommended fit on, the fit tried fills in live, the Fit
    check's header saying the method tried and that the method is chosen at the end; the landed result then redraws
    once. Through the recommender's hooks (#875: on_method, on_fit)."""
    import threading

    from views import mcalive
    w = xf
    w.ui.mcaRanLineEdit.setText('5600:7200')
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    w.prefs['mca_fit_recommended'] = True
    monkeypatch.setattr(w, 'PARTIAL_EVERY_S', 0.0)
    drew = threading.Event()
    from lss_core.fitcore import fluorescence as fl
    real = fl.fit_line_series

    def slowed(*a, on_fit=None, **k):          # each fit waits for the window to draw one: the run cannot end first
        def call(i, f):
            on_fit(i, f)
            drew.wait(10.0)
        return real(*a, on_fit=None if on_fit is None else call, **k)
    monkeypatch.setattr(fl, 'fit_line_series', slowed)
    shown = []
    draw = w.mcaLiveFits

    def watch(items):
        draw(items)
        e = w.mcaCheckPages[0]
        shown.append(([i[0] for i in items], w.mcaCheckLiveLabel.text(), e['axes']['b'].get_title(),
                      w.mcaLiveShow.tries if w.mcaLiveShow is not None else None))
        if any(i[0] == 'fit' for i in items):
            drew.set()
    monkeypatch.setattr(w, 'mcaLiveFits', watch)
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()
    qapp.processEvents()
    kinds = {k for s in shown for k in s[0]}
    assert {'method', 'fit', 'point'} <= kinds and 'xeray' not in kinds
    first = next(s for s in shown if 'method' in s[0])
    assert first[3] == 1 and first[1].startswith('Trying ') and first[1].endswith('; the method is chosen at the end.')
    assert any('fitting...' in s[2] for s in shown if 'fit' in s[0])
    e = w.mcaCheckPages[0]                     # landed: the chosen method's result, drawn once, no live words
    assert w.mcaLive is None and not e['state'].get('live')
    assert w.mcaCheckLiveLabel.text() == ''
    assert 'Fit method chosen from the conditions:' in w.ui.mcaDataListWidget.toolTip()
    assert len(e['state']['fits']) == len(synth.XF_QZ)
    assert recorder.exceptions == []


def test_a_new_method_tried_starts_the_live_drawing_again(xf, qapp, recorder):
    """#743 (d): the recommender's next try drops what the last one drew; the result pane on show is drawn whole
    from the new try's points, its title saying the method tried."""
    import numpy as np

    from lss_core import fitlines
    from views import mcalive
    w = xf
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)
    nums = list(w.selectedMcaScanNums)
    n = len(nums)
    w.mcaLiveStart(nums, recommended=True)
    try:
        def point(k, i=100.0):
            return ('point', k, fitlines.LivePoint(k, 'sum', sum=(i, 1.0, float('nan'), float('nan'))))
        w.mcaLiveFits([('method', 1, 'method A'), point(0), point(1)])
        qapp.processEvents()
        ax = w.ui.mcaIntPlotMplWidget.canvas.ax

        def drawn():
            c = next(c for c in ax.containers if c.get_label() == "#0 reader's fit")
            return int(np.isfinite(np.asarray(c.lines[0].get_ydata(), float)).sum())
        assert drawn() == 2 and ax.get_title() == mcalive.RUNNING_SUM % (2, n) + mcalive.TRYING_SHORT % 'method A'
        assert w.mcaCheckLiveLabel.text() == mcalive.TRYING % 'method A'
        w.mcaLiveFits([('method', 2, 'method B')])            # held until method B has a point: no blank frame
        qapp.processEvents()
        assert drawn() == 2 and w.mcaCheckLiveLabel.text() == mcalive.TRYING % 'method A'
        w.mcaLiveFits([point(2, 50.0)])
        qapp.processEvents()
        assert drawn() == 1 and ax.get_title() == mcalive.RUNNING_SUM % (1, n) + mcalive.TRYING_SHORT % 'method B'
        assert w.mcaCheckLiveLabel.text() == mcalive.TRYING % 'method B'
        assert all(p['dirty'] for p in w.mcaCheckPages if w.mcaLiveKind(p) == 'check')
    finally:
        w.mcaLiveEnd(redraw=True)
    assert w.mcaCheckLiveLabel.text() == ''
    assert recorder.exceptions == []
