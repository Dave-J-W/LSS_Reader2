"""#738 Task 7a: the Fit setup sub-tab's preview panels (views/fitpreviews.py; the owner's spec of 2026-12-17,
"Previews"). Each panel refits one point with the tab's settings as Fit lines would fit it there: the reader's sum fit
(``fitpreview.refit_point``) or one element of the per-element fit (``fitpreview.refit_element``, #776's one-point
refit). Only the latest settings are drawn; a spin box refits after 300 ms of quiet, a typed value at once; the panels
pause while Fit lines runs and take its fit after. Synthetic data only: test_scatter.py's edge scan (three elements, a
Zn K line under the scatter peak), widened to 12 points, and the suite's synthetic XFNTR file for the window."""
import copy
import pickle
import warnings

import numpy as np
import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest

from lss_core import fitlines, mcaelements_fit
from lss_core import fitpreview as F
from lss_core import progress as progressmod
from lss_core.fitcore import peaks
from lss_core.fitcore import presets as P
from test_scatter import LINE, edge_scan

pytestmark = pytest.mark.gui
warnings.filterwarnings('ignore', category=RuntimeWarning)

BELOW = (-0.2, -0.15, -0.12, -0.08)              # keV from the edge: 4 points below it, 8 above
ABOVE = (0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.6)
OPTIONS = peaks.FitOptions(x_range=(LINE - 0.4, LINE + 0.4), centres=(LINE,))
FAST = 'gauss'                                   # no scatter held: the per-element series fits in a fraction of a s


@pytest.fixture(scope='module')
def scan():
    spectra, total, beams, _, _ = edge_scan(below=BELOW, above=ABOVE)
    return spectra, total, list(beams)


def make_series(scan, elements=True, off='', edge_index=len(BELOW) - 1):
    spectra, total, beams = scan
    els = {k + 1: list(sp) for k, sp in enumerate(spectra)}
    return F.Series(total, kind='energy-edge', edge_index=edge_index, xs=beams, x_name='E, keV',
                    plan_for=lambda p: F.plan_from_preset(total, p, options=OPTIONS),
                    elements=els if elements else None,
                    elements_options_for=(lambda plan: fitlines.elements_options(plan, None, beams)) if elements
                    else None, elements_off=off)


@pytest.fixture
def synthetic_series(scan):
    return make_series(scan), 'energy-edge'


class Gate:
    """A series' fit held in flight until the test releases it (the review's fix round: a fit really in flight, not a
    race against the clock). Polled by the previews like a procjob task."""

    def __init__(self, fn, args, kwargs):
        self.fn, self.args, self.kwargs = fn, args, kwargs
        self.done = self.cancelled = False
        self.result = self.error = None

    def cancel(self):
        if not self.done:
            self.cancelled, self.done, self.error = True, True, progressmod.Cancelled()

    def release(self):
        assert not self.done
        self.result = self.fn(progressmod.Progress('test', track=False), *self.args, **self.kwargs)
        self.done = True

    def get(self):
        if self.error is not None:
            raise self.error
        return self.result


def _view(series=None, preset_id=None, gated=False, wait=True):
    """The previews on their own; ``v.calls``: the series' fits started (their functions' names); ``gated``: each is a
    ``Gate`` (``v.gates``), held until released."""
    from views.fitpreviews import FitPreviews, start_job
    v = FitPreviews()
    v.calls, v.gates = [], []

    def starter(fn, args, kwargs):
        v.calls.append(fn.__name__)
        if gated:
            v.gates.append(Gate(fn, args, kwargs))
            return v.gates[-1]
        return start_job(fn, args, kwargs)
    v.set_starter(starter)
    if preset_id:
        v.set_settings(P.built_in(preset_id), at_once=True)
    if series is not None:
        v.set_series(*series) if isinstance(series, tuple) else v.set_series(series)
    if wait:
        assert v.wait_idle(60)
    return v


def _until(qapp, cond, timeout=10.0):
    """Handle events until ``cond()`` (a timer's work, not a fit's), at most ``timeout`` s."""
    import time
    t0 = time.monotonic()
    while not cond() and time.monotonic() - t0 < timeout:
        QTest.qWait(5)
    return cond()


def _fit_lines(scan, preset):
    """Fit lines' own fit of the scan's sum under ``preset`` (fluorescence.fit_line_series, as the window runs it)."""
    from lss_core.fitcore import fluorescence as fluo
    plan = F.plan_from_preset(scan[1], preset, options=OPTIONS)
    return fluo.fit_line_series(plan.data, plan.options, **{k: v for k, v in plan.kwargs().items() if k != 'live'})


def _efit(scan, preset, sum_result):
    """Fit lines' per-element fit of the scan under ``preset``, after the sum's ``sum_result``; ``.eopts``: the
    per-element options it was made with."""
    spectra, total, beams = scan
    els = {k + 1: list(sp) for k, sp in enumerate(spectra)}
    plan = F.plan_from_preset(total, preset, options=OPTIONS)
    eopts = fitlines.elements_options(plan, None, beams)
    out = mcaelements_fit.fit_elements(els, total, eopts, sum_result=sum_result)
    out.eopts = eopts
    return out


def _hand_over(v, scan, preset):
    """As Fit lines does after its run: the sum's fit (the previews' own, here) and then the per-element fit made from
    it, handed to the previews with the plan and the spectra they were made from. Returns the per-element fit."""
    plan = F.plan_from_preset(scan[1], preset, options=OPTIONS)
    res = v.sum_fit()[0]
    v.set_fitted(res, plan, v.series())
    efit = _efit(scan, preset, res)
    v.set_fitted_elements(efit, efit.eopts)
    return efit


# ---- the plan's tests (Task 7 Step 1), as built

def test_a_change_during_a_refit_draws_only_the_latest(qapp, recorder, synthetic_series, scan):
    """A series' fit really in flight (held by a Gate) when a sum row changes: it is stopped, the new one started, and
    only the latest settings are drawn, equal to Fit lines' fit under them. The window's thread never waits."""
    v = _view(synthetic_series, gated=True, wait=False)
    assert _until(qapp, lambda: len(v.gates) == 1)
    assert v.in_flight() == 'sum' and v.statusLabel.text() == "refitting the series' sum…"
    drawn = []
    v.refitted.connect(drawn.append)
    p = v.example_settings()
    P.set_path(p, 'sum.noise_kev', 0.15)
    v.set_settings(p)
    assert _until(qapp, lambda: len(v.gates) == 2)
    first, second = v.gates
    assert first.cancelled and not second.done and drawn == []
    second.release()
    assert v.wait_idle(timeout=60)
    assert drawn == [v.generations.current] and v.calls == ['fit_line_series'] * 2
    want = _fit_lines(scan, p)
    assert [w.result['area'] for w in v.panel_widgets()] == [want['each'][k].peaks[want['j']].area for k in v.points()]
    assert recorder.exceptions == []


def test_the_lock_and_cancel_stop_a_series_fit_in_flight(qapp, recorder, synthetic_series):
    v = _view(synthetic_series, gated=True, wait=False)
    assert _until(qapp, lambda: len(v.gates) == 1)
    v.pause(True)                                            # Fit lines starts
    assert v.gates[0].cancelled and v.in_flight() is None and not v.busy()
    v.pause(False)                                           # it ends: the series is fitted again
    assert _until(qapp, lambda: len(v.gates) == 2)
    v.cancel()                                               # the window closes
    assert v.gates[1].cancelled and not v.busy()
    assert recorder.exceptions == []


def test_a_jog_never_starts_a_series_fit_itself(qapp, recorder, scan):
    """A per-element fit in hand that fit_point refuses (stale): the jog draws nothing new and starts no fit; the next
    pass starts the one fit, in the background."""
    v = _view(make_series(scan), FAST)
    _hand_over(v, scan, P.built_in(FAST))
    v.set_choice(2)
    assert v.wait_idle(60)
    stale = _efit(scan, P.built_in('tail'), v.sum_fit()[0])     # another line shape: refused by fit_point
    key = next(iter(v._el_cache))
    v._el_cache[key] = stale
    c0 = len(v.calls)
    v.jog(+1)
    assert v.calls[c0:] == []                                # nothing started from the jog
    assert v.wait_idle(60)
    assert v.calls[c0:] == ['fit_elements_job']              # once, by the pass
    assert recorder.exceptions == []


def test_typed_field_refits_once(qapp, recorder, synthetic_series):
    v = _view(synthetic_series)
    n0, c0 = v.refit_count, len(v.calls)
    for ch in '0.25':
        v.typing('sum.noise_kev', ch)
    assert v.refit_count == n0 and not v.busy()          # nothing while typing
    v.editing_finished('sum.noise_kev')
    assert v.wait_idle(timeout=60)
    assert v.refit_count - n0 == v.panels() == 4
    assert v.calls[c0:] == ['fit_line_series']           # a sum row: the series' sum fitted again, once
    assert recorder.exceptions == []


def test_jog_all_moves_every_panel(qapp, recorder, synthetic_series):
    v = _view(synthetic_series)
    v.set_panels(4)
    before = v.points()
    v.jog(+1)
    assert v.points() == [min(p + 1, v.n_points - 1) for p in before]
    tenth = max(1, round(v.n_points / 10.0))
    v.jogButtons['Back10'].click()
    assert v.points() == [max(min(p + 1, v.n_points - 1) - tenth, 0) for p in before]
    v.jog(-1, which=0)                                   # one panel's ◀
    assert v.points()[0] == max(max(min(before[0] + 1, v.n_points - 1) - tenth, 0) - 1, 0)
    assert all(p.result is not None and p.result['point'] == k for p, k in zip(v.panel_widgets(), v.points()))
    assert recorder.exceptions == []


def test_ghost_toggles(qapp, recorder, synthetic_series):
    v = _view(synthetic_series)
    v.set_settings(v.example_settings(step=True), at_once=True)       # a second fit: the first is the ghost
    assert v.wait_idle(60)
    assert all(len(p.ghost_line.get_xdata()) for p in v.panel_widgets())
    assert all(p.ghost_line.get_visible() for p in v.panel_widgets())
    v.ghost(False)
    assert not any(p.ghost_line.get_visible() for p in v.panel_widgets())
    assert recorder.exceptions == []


# ---- the panels

def test_the_default_points_their_titles_and_1_2_4_panels(qapp, recorder, synthetic_series):
    v = _view(synthetic_series)
    s = synthetic_series[0]
    assert v.points() == [k for _r, k in F.default_points('energy-edge', s.levels, s.edge_index, panels=4)]
    assert v.roles()[:2] == ['weakest', 'above edge'] and v.points()[1] == len(BELOW)
    p = v.panel_widgets()[1]
    assert p.title.text().startswith('above edge · point %d · E ' % (len(BELOW) + 1))
    assert len(p.menu.actions()) == v.n_points
    p.menu.actions()[7].trigger()                       # the title picks another point
    assert v.points()[1] == 7 and p.result['point'] == 7
    v.set_panels(2)
    assert v.roles() == ['weakest', 'hottest'] and len(v.panel_widgets()) == 2
    assert [w.isVisibleTo(v) for w in v._panels] == [True, True, False, False]
    v.set_panels(1)
    assert v.roles() == ['hottest']
    assert recorder.exceptions == []


def test_a_panel_shows_the_data_the_model_and_components_that_add_up(qapp, recorder, synthetic_series):
    v = _view(synthetic_series)
    p = v.panel_widgets()[-1]
    x, model = p.result['model']
    parts = p.result['components']
    assert np.allclose(sum(parts.values()), model, rtol=0, atol=1e-9 * np.max(np.abs(model)))
    assert len(p.component_lines) == len(parts) and not p.stack
    v.ticks['stacked'].setChecked(True)
    assert len(p.stack) == len(parts) and not p.component_lines
    v.ticks['components'].setChecked(False)
    assert not p.stack and not p.component_lines
    assert p.ax.get_yscale() == 'log'
    v.ticks['log'].setChecked(False)
    assert p.ax.get_yscale() == 'linear'
    assert 'χ²/dof' in p.state.text() and 'area' in p.state.text()
    assert recorder.exceptions == []


def test_no_scan_says_select_a_scan(qapp, recorder, synthetic_series):
    v = _view(synthetic_series)
    v.set_series(None)
    assert v.wait_idle(60)
    assert v.statusLabel.text() == 'select a scan'
    assert all(p.state.text() == 'select a scan' and not len(p.model_line.get_xdata()) for p in v._panels)
    assert recorder.exceptions == []


def test_the_sum_preview_equals_fit_lines_at_each_point(qapp, recorder, synthetic_series, scan):
    """The spec's invariant, through the panels: each panel's area is Fit lines' at that point, to the bit."""
    v = _view(synthetic_series)
    result, _held = v.sum_fit()
    for p in v.panel_widgets():
        fit = result['each'][p.point]
        assert p.result['area'] == fit.peaks[result['j']].area
        assert np.array_equal(p.result['model'][1], fit.model(p.result['model'][0]))
    assert recorder.exceptions == []


def test_a_row_the_sum_does_not_depend_on_refits_only_the_points(qapp, recorder, synthetic_series):
    v = _view(synthetic_series)
    c0, n0 = len(v.calls), v.refit_count
    v.set_settings(v.example_settings(step=True), at_once=True)       # an elements-only row
    assert v.wait_idle(60)
    assert v.calls[c0:] == [] and v.refit_count == n0 + 4
    p = v.example_settings(step=True)
    P.set_path(p, 'sum.noise_kev', 0.15)
    v.set_settings(p, at_once=True)
    assert v.wait_idle(60)
    assert v.calls[c0:] == ['fit_line_series']
    v.set_settings(v.example_settings(step=True), at_once=True)       # back: the series' fit is cached
    assert v.wait_idle(60)
    assert v.calls[c0:] == ['fit_line_series']
    assert recorder.exceptions == []


# ---- the sum / element selector

def test_the_element_choice_is_greyed_and_says_why(qapp, recorder, scan):
    from views import fitpreviews as FP
    off = 'the per-element fits are off (Checks and output)'
    v = _view(make_series(scan, off=off), FAST)
    assert v.element_choices() == [('Sum', 'sum', True), ('Element', None, False)]
    assert v.whichLabel.text() == off
    v.set_series(make_series(scan, elements=False))
    assert v.wait_idle(60)
    assert v.whichLabel.text() == FP.NO_ELEMENT_SPECTRA
    v.set_series(make_series(scan))
    assert v.wait_idle(60)
    assert v.whichLabel.text() == FP.NO_ELEMENT_FIT          # elements, but no per-element fit yet
    _hand_over(v, scan, P.built_in(FAST))
    assert v.wait_idle(60)
    assert v.element_choices() == [('Sum', 'sum', True), ('Element 1', 1, True), ('Element 2', 2, True),
                                   ('Element 3', 3, True)]
    assert v.whichLabel.text() == ''
    assert recorder.exceptions == []


def test_an_element_preview_equals_the_per_element_fit_at_that_point(qapp, recorder, scan):
    v = _view(make_series(scan), FAST)
    efit = _hand_over(v, scan, P.built_in(FAST))
    pickle.loads(pickle.dumps(efit))                       # its held record comes back from the worker process
    assert efit.held is not None and not efit.failed
    for e in (1, 3):
        v.set_choice(e)
        assert v.wait_idle(60)
        for p in v.panel_widgets():
            k = p.point
            assert p.result['area'] == efit.each[e]['area'][k]
            fit = efit.each[e]['results'][k]
            assert np.array_equal(p.result['model'][1], fit.model(p.result['model'][0]))
            x, model = p.result['model']
            assert np.allclose(sum(p.result['components'].values()), model, rtol=0,
                               atol=1e-9 * np.max(np.abs(model)))
    assert v.calls == ['fit_line_series']                    # the element's series came from "Fit lines"
    assert recorder.exceptions == []


def test_an_element_point_level_change_refits_the_points_alone_and_another_the_series(qapp, recorder, scan):
    v = _view(make_series(scan), FAST)
    _hand_over(v, scan, P.built_in(FAST))
    v.set_choice(2)
    assert v.wait_idle(60)
    c0 = len(v.calls)
    p = copy.deepcopy(P.built_in(FAST))
    P.set_path(p, 'line.pull_centre_ev', 25.0)               # a pull: point-level (fit_point, #776)
    v.set_settings(p, at_once=True)
    assert v.wait_idle(60)
    assert v.calls[c0:] == []
    want = _efit(scan, p, v.sum_fit()[0])                   # the series fitted with it gives the same, to the bit
    assert [w.result['area'] for w in v.panel_widgets()] == [want.each[2]['area'][k] for k in v.points()]
    P.set_path(p, 'line.step.on', True)                     # the line's shape: the series is fitted again
    v.set_settings(p, at_once=True)
    assert v.wait_idle(60)
    assert v.calls[c0:] == ['fit_elements_job']
    want = _efit(scan, p, v.sum_fit()[0])
    assert [w.result['area'] for w in v.panel_widgets()] == [want.each[2]['area'][k] for k in v.points()]
    assert recorder.exceptions == []


# ---- the Fit setup tab: debounce, portrait

def test_a_spin_box_refits_after_300_ms_and_a_typed_value_at_once(qapp, recorder, scan):
    from views.fitsetup import FitSetupTab
    tab = FitSetupTab()
    v = tab.previews
    v.set_series(make_series(scan))
    assert v.wait_idle(60)
    spin = tab.control('sum.noise_kev').editors[0]
    n0 = v.refit_count
    spin.stepBy(1)                                          # an arrow step
    assert v.pending_ms() == 300 and v.refit_count == n0
    spin.stepBy(1)                                          # another within the quiet: still one refit
    assert v.wait_idle(60)
    assert v.refit_count == n0 + v.panels()
    n1 = v.refit_count
    spin.selectAll()
    QTest.keyClicks(spin, '0.2')                            # typing: nothing yet
    assert v.refit_count == n1 and v.pending_ms() is None
    QTest.keyClick(spin, Qt.Key_Return)                     # editing finished: at once, no 300 ms wait
    assert v.pending_ms() is None and v.in_flight() == 'sum'      # a sum row: its series' fit started already
    assert v.wait_idle(60) and v.refit_count == n1 + v.panels()
    assert tab.preset()['sum']['noise_kev'] == pytest.approx(0.2)
    assert recorder.exceptions == []


def test_portrait_puts_the_previews_below_the_controls(qapp, recorder, monkeypatch):
    from views.fitsetup import FitSetupTab
    monkeypatch.setenv('LSS_TEST_SCREEN', 'portrait')
    tab = FitSetupTab()
    assert tab.splitter.orientation() == Qt.Vertical and tab.splitter.widget(1) is tab.previewHost
    assert tab.previews.parent() is tab.previewHost
    monkeypatch.setenv('LSS_TEST_SCREEN', 'landscape')
    assert FitSetupTab().splitter.orientation() == Qt.Horizontal
    assert recorder.exceptions == []


def test_the_lock_pauses_the_previews(qapp, recorder, scan):
    from views.fitsetup import FitSetupTab
    tab = FitSetupTab()
    v = tab.previews
    v.set_series(make_series(scan))
    assert v.wait_idle(60)
    shown = [p.result['area'] for p in v.panel_widgets()]
    tab.set_locked()
    assert v.paused
    v.set_settings(v.example_settings(step=True), at_once=True)
    assert not v.busy() and [p.result['area'] for p in v.panel_widgets()] == shown      # the last state stays
    tab.set_locked(None)
    assert not v.paused and v.wait_idle(60)
    assert v.generations.current == max(p.result['generation'] for p in v.panel_widgets())
    assert recorder.exceptions == []


# ---- in the window: a real Fit lines run

def test_previews_pause_while_fit_lines_runs_and_take_its_fit(window, qapp, tmp_path, recorder):
    import test_gui_mca_fit_check as FC
    w = FC._open(window, qapp, tmp_path)
    tab = w.mcaFitSetup
    v = tab.previews
    from views.fitpreviews import start_job
    calls = []
    v.set_starter(lambda fn, a, k: (calls.append(fn.__name__), start_job(fn, a, k))[1])
    w.mcaSubTabs.setCurrentWidget(tab)
    qapp.processEvents()
    assert v.wait_idle(60)
    assert calls == ['fit_line_series']                      # the previews' own fit of the series, before Fit lines
    assert v.n_points == len(w.selectedMcaScanNums) and len(v.points()) == 4
    assert all(p.result is not None and p.result['model'] is not None for p in v.panel_widgets())
    assert v.whichLabel.text() == 'this file has no per-element spectra'
    own = {p.point: p.result['area'] for p in v.panel_widgets()}
    seen = []
    real = w.runInBackground

    def spy(label, fn, *a, **k):
        if label == 'Fit lines':
            seen.append((v.paused, tab.locked() is not None))
        return real(label, fn, *a, **k)
    w.runInBackground = spy
    w.mcaFitLines()
    assert seen and all(p and locked for p, locked in seen)
    assert not v.paused and tab.locked() is None
    w.mcaSubTabs.setCurrentWidget(tab)                       # Fit lines showed the Fit check
    qapp.processEvents()
    assert v.wait_idle(60)
    _ref, each, nums = w.mcaLineFits
    assert calls == ['fit_line_series']                      # Fit lines' fit filed under what it fitted: no new fit
    for p in v.panel_widgets():                              # Fit lines' fit, point by point, to the bit
        assert p.result['area'] == each[p.point].peaks[w.mcaLineJ].area
        assert len(p.ghost_line.get_xdata())                 # the ghost: what it replaced
    # the review's finding 5: the previews' own fit, before Fit lines ran, was Fit lines' at the same points
    assert own == {k: each[k].peaks[w.mcaLineJ].area for k in own}
    import sweep
    w.setPreference('mca_elements', False)                  # the spectra are read again, the selection cleared
    sweep._select_images(w, qapp, None)
    w.mcaSubTabs.setCurrentWidget(tab)
    assert v.wait_idle(60)
    assert v.whichLabel.text() == 'the per-element fits are off (Checks and output)'
    assert recorder.exceptions == []


# ---- the keys: what the fit receives, not the preset's rows alone (the review's finding 2)

def test_a_window_setting_outside_the_rows_refits_on_showing(qapp, recorder, scan):
    """The plan reads the window (here a typed range, as the Spectra tab's Range field with the window from file):
    showing the previews again makes the plan again, and its key moves, so the series is fitted in the new window."""
    spectra, total, beams = scan
    state = dict(options=OPTIONS)
    s = F.Series(total, kind='energy-edge', edge_index=len(BELOW) - 1, xs=beams, x_name='E, keV',
                 plan_for=lambda p: F.plan_from_preset(total, p, options=state['options']))
    v = _view(wait=False)
    v.set_lazy(True)
    v.set_series(s)
    v.show()
    assert v.wait_idle(60) and v.calls == ['fit_line_series']
    v.hide()
    state['options'] = peaks.FitOptions(x_range=(LINE - 0.25, LINE + 0.25), centres=(LINE,))
    v.show()
    assert v.wait_idle(60)
    assert v.calls == ['fit_line_series'] * 2
    x = np.concatenate([w.result['model'][0] for w in v.panel_widgets()])
    assert x.min() >= LINE - 0.25 - 1e-9 and x.max() <= LINE + 0.25 + 1e-9
    v.hide()
    v.show()                                              # nothing moved: no fit, nothing redrawn
    n = v.refit_count
    assert v.wait_idle(60) and v.calls == ['fit_line_series'] * 2 and v.refit_count == n
    assert recorder.exceptions == []


def test_settings_shown_from_elsewhere_refit_the_previews(qapp, recorder, scan):
    """A preset set from outside the tab (a script, the window: FitSetupTab.show, quietly) still refits."""
    from views.fitsetup import FitSetupTab
    tab = FitSetupTab()
    v = tab.previews
    v.set_series(make_series(scan))
    assert v.wait_idle(60)
    before = [w.result['area'] for w in v.panel_widgets()]
    p = tab.preset()
    P.set_path(p, 'sum.terms', ['constant', 'slope'])          # the sum's background: its fit moves
    tab.show(p, tab.base())
    assert v.wait_idle(60)
    want = _fit_lines(scan, p)
    assert [w.result['area'] for w in v.panel_widgets()] != before
    assert [w.result['area'] for w in v.panel_widgets()] == [want['each'][k].peaks[want['j']].area for k in v.points()]
    assert recorder.exceptions == []


# ---- Fit lines' results filed under what it fitted (the review's finding 1)

def test_fit_lines_result_is_never_taken_for_another_selections(qapp, recorder, scan):
    """Fit lines on scans A hands over its fit; the user selects B before the previews show again: they fit B
    itself, never A's fit on B's spectra."""
    a = make_series(scan)
    _s, total, beams, _t, _sh = edge_scan(seed=11, below=BELOW, above=ABOVE, background=4.0)
    b = F.Series(total, kind='energy-edge', edge_index=len(BELOW) - 1, xs=list(beams), x_name='E, keV',
                 plan_for=lambda p: F.plan_from_preset(total, p, options=OPTIONS))
    v = _view(wait=False)
    v.set_lazy(True)
    preset = v._preset_now()
    res_a = _fit_lines(scan, preset)
    v.set_fitted(res_a, F.plan_from_preset(scan[1], preset, options=OPTIONS), a)    # hidden: on the Fit check
    v.set_series(b)                                          # another selection, still hidden
    v.show()
    assert v.wait_idle(60)
    assert v.calls == ['fit_line_series'] and v.sum_fit()[0] is not res_a
    want = _fit_lines((None, total, None), preset)
    assert [w.result['area'] for w in v.panel_widgets()] == [want['each'][k].peaks[want['j']].area for k in v.points()]
    v.set_series(a)                                          # back to A: Fit lines' own fit, no fit made
    assert v.wait_idle(60) and v.calls == ['fit_line_series'] and v.sum_fit()[0] is res_a
    assert recorder.exceptions == []


def test_fit_lines_on_scans_a_then_scans_b_shows_bs_own_fit(window, qapp, tmp_path, recorder):
    """The review's finding 1, in the window: Fit lines on scans A (it shows the Fit check), then scans B selected
    there, then back to Fit setup: the panels show B's own fit, as Fit lines would make it on B."""
    import sweep
    import test_gui_mca_fit_check as FC
    from lss_core.fitcore import fluorescence as fluo
    from views.fitpreviews import start_job
    w = FC._open(window, qapp, tmp_path)
    v = w.mcaFitSetup.previews
    calls = []
    v.set_starter(lambda fn, a, k: (calls.append(fn.__name__), start_job(fn, a, k))[1])
    w.mcaFitLines()                                          # on scans A: every spectrum; the Fit check on show
    assert w.mcaLineFits is not None and calls == []
    sweep._select_images(w, qapp, list(range(5)))            # scans B, chosen on the Fit check
    w.mcaSubTabs.setCurrentWidget(w.mcaFitSetup)
    assert v.wait_idle(60)
    assert calls == ['fit_line_series'] and v.n_points == 5
    nums = list(w.selectedMcaScanNums)
    plan = w.mcaLinesPlan(nums, [w.mcaKeV(n) for n in nums])
    want = fluo.fit_line_series(plan.data, plan.options, **{k: x for k, x in plan.kwargs().items() if k != 'live'})
    assert [p.result['area'] for p in v.panel_widgets()] == [want['each'][k].peaks[want['j']].area for k in v.points()]
    assert recorder.exceptions == []


# ---- a replot keeps the user's points (the review's finding 6)

def test_a_replot_keeps_the_chosen_points_and_a_new_selection_resets_them(qapp, recorder, scan):
    v = _view(wait=False)
    v.set_series(make_series(scan), selection=('f', (1, 2, 3)))
    assert v.wait_idle(60)
    default = v.points()
    v.panel_widgets()[1].menu.actions()[7].trigger()
    v.jog(+1, which=0)
    chosen = v.points()
    assert chosen != default
    v.set_series(make_series(scan), selection=('f', (1, 2, 3)))     # the same scans read again
    assert v.wait_idle(60) and v.points() == chosen
    assert [w.result['point'] for w in v.panel_widgets()] == chosen
    v.set_series(make_series(scan), selection=('f', (1, 2)))         # another selection
    assert v.wait_idle(60) and v.points() == default
    assert recorder.exceptions == []


def test_a_replot_in_the_window_keeps_the_chosen_points(window, qapp, tmp_path, recorder):
    import test_gui_mca_fit_check as FC
    w = FC._open(window, qapp, tmp_path)
    v = w.mcaFitSetup.previews
    w.mcaSubTabs.setCurrentWidget(w.mcaFitSetup)
    assert v.wait_idle(60)
    v.panel_widgets()[0].menu.actions()[2].trigger()
    chosen = v.points()
    w.updateMcaPlotData()                                    # a live update replots the same spectra
    assert v.wait_idle(60) and v.points() == chosen
    assert recorder.exceptions == []


def test_a_jog_reuses_the_plan_and_the_per_element_options(qapp, recorder, scan):
    """The review's finding 8: a jog or a point picked refits the points with the plan and the per-element options
    the pass made; neither is made again until something changes."""
    s = make_series(scan)
    made = []
    plan_for = s.plan_for
    s.plan_for = lambda p: (made.append(1), plan_for(p))[1]
    v = _view(s, FAST)
    _hand_over(v, scan, P.built_in(FAST))
    v.set_choice(1)
    assert v.wait_idle(60)
    n = len(made)
    for step in (+1, +1, -1):
        v.jog(step)
    v.panel_widgets()[0].menu.actions()[3].trigger()
    assert len(made) == n and v.calls == ['fit_line_series']
    assert recorder.exceptions == []


def test_per_element_points_are_refitted_off_the_window_thread(qapp, recorder, scan):
    """35 to 45 ms a point with seven elements (the Addendum's budget): a jog hands the per-element refits to a
    thread (procpool.ordered_map inside) and returns; they are drawn when they come, equal to the series' fit."""
    v = _view(make_series(scan), FAST)
    efit = _hand_over(v, scan, P.built_in(FAST))
    v.set_choice(3)
    assert v.wait_idle(60)
    v.jog(+1)
    assert v.refitting_points() and v.statusLabel.text() == ''
    assert v.wait_idle(60) and not v.refitting_points()
    assert [w.result['area'] for w in v.panel_widgets()] == [efit.each[3]['area'][k] for k in v.points()]
    assert recorder.exceptions == []


def test_the_ghost_follows_its_spectrum_when_points_are_left_out(qapp, recorder, scan):
    """The review's finding 9: Fit lines' monitor rule may leave spectra out; the ghost of a spectrum still on show is
    the fit it had, though its place in the series moved."""
    spectra, total, beams = scan
    ids = [('f', n) for n in range(len(total))]

    def series(keep):
        data = [total[k] for k in keep]
        return F.Series(data, kind='energy', xs=[beams[k] for k in keep], x_name='E, keV', ids=[ids[k] for k in keep],
                        plan_for=lambda p: F.plan_from_preset(data, p, options=OPTIONS))
    v = _view(series(range(len(total))))
    v.set_panels(1)                                          # the hottest: the last spectrum
    assert v.wait_idle(60)
    hot = v.points()[0]
    drawn = v.panel_widgets()[0].result['model']
    v.set_series(series(range(1, len(total))))               # the first left out: every place moves by one
    assert v.wait_idle(60)
    assert v.points()[0] == hot - 1
    gx, gy = v.panel_widgets()[0].ghost_line.get_data()
    assert np.array_equal(gx, drawn[0]) and np.array_equal(gy, drawn[1])
    assert recorder.exceptions == []


def test_the_per_element_reason_follows_the_setting_now(qapp, recorder, scan):
    """The review's finding 9: "the per-element fits are off" stayed on show after they were ticked (the reason was
    fixed when the series was made); now it is asked at each pass."""
    from views import fitpreviews as FP
    state = dict(on=False)
    s = make_series(scan)
    s.elements_off = lambda: '' if state['on'] else 'the per-element fits are off (Checks and output)'
    v = _view(s, FAST)
    assert v.whichLabel.text() == 'the per-element fits are off (Checks and output)'
    state['on'] = True                                       # ticked in Checks and output: a settings change
    v.set_settings(P.built_in(FAST), at_once=True)
    assert v.wait_idle(60)
    assert v.whichLabel.text() == FP.NO_ELEMENT_FIT
    assert recorder.exceptions == []


def test_ticking_the_per_element_fits_in_the_window_updates_the_reason(window, qapp, tmp_path, recorder):
    import test_gui_mca_fit_check as FC
    w = FC._open(window, qapp, tmp_path)
    w.setPreference('mca_elements', False)
    import sweep
    sweep._select_images(w, qapp, None)
    tab = w.mcaFitSetup
    w.mcaSubTabs.setCurrentWidget(tab)
    assert tab.previews.wait_idle(60)
    assert tab.previews.whichLabel.text() == 'the per-element fits are off (Checks and output)'
    tab.control('checks.elements').set_value(True)           # ticked in the tab
    assert tab.previews.wait_idle(60)
    assert tab.previews.whichLabel.text() == 'this file has no per-element spectra'
    assert recorder.exceptions == []


# ---- the Background plot (#738 Task 9): the hottest point's fit over a wide range, below the panels

HELD = 'gauss-scatter'                           # the per-element fit holds the scatter: elastic and Compton pieces


@pytest.fixture(scope='module')
def held_scan():
    """test_scatter.py's edge scan as it is (6 points, 2 below the edge): the per-element fit with the scatter held
    takes about 5 s on it."""
    spectra, total, beams, _, _ = edge_scan()
    return spectra, total, list(beams)


def _held_view(held_scan, choice=1):
    v = _view(make_series(held_scan, edge_index=1), HELD)
    efit = _hand_over(v, held_scan, P.built_in(HELD))
    v.set_choice(choice)
    assert v.wait_idle(60)
    return v, efit


def _shown(v, qapp, w=900, h=760):
    v.resize(w, h)
    v.show()
    QTest.qWait(30)
    assert v.wait_idle(60)


def test_background_plot_toggles_and_draws_each_piece(qapp, recorder, synthetic_series):
    """The plan's test (Task 9 Step 1), on the real hooks: the data, the polynomial and the total, y clipped to the
    data, and the canvas hidden again."""
    v = _view(synthetic_series)
    _shown(v, qapp)
    assert not v.background_canvas.isVisible() and not v.backgroundButton.isChecked()
    v.show_background(True)
    assert v.background_canvas.isVisible() and v.backgroundButton.isChecked()
    names = v.background_line_names()
    assert {'data', 'polynomial', 'total'} <= set(names)
    lo, hi = v.background_ylim()
    d = v.background_data_range()
    assert lo >= d[0] * 0.5 and hi <= d[1] * 2.0           # y clipped to the data
    v.show_background(False)
    assert not v.background_canvas.isVisible()
    v.backgroundButton.click()                              # the button is the toggle
    assert v.background_canvas.isVisible()
    assert recorder.exceptions == []


def test_the_sum_s_plot_is_the_hottest_points_fit_over_the_wide_range(qapp, recorder, synthetic_series, scan):
    """Sum: Fit lines' fit at the hottest point (a panel shows it: its refit), from min(line - 1, E0 - 2.4) to
    E0 + 0.8 keV; the sum fit holds no scatter, which the words say, and every piece pieces() gives is drawn (the
    review's finding 2: only the polynomial was), so the pieces in the fit's model add up to the total drawn."""
    v = _view(synthetic_series)
    v.show_background(True)
    hot = F.hottest_of('energy-edge', v.series().levels, len(BELOW) - 1)
    src = v.background_source()
    assert src['choice'] == 'sum' and src['point'] == hot and src['source'] == 'refit' and hot in v.points()
    e0 = scan[2][hot]
    x = v.background_drawn()['polynomial']['x']
    assert x[0] <= min(LINE - 1.0, e0 - 2.4) + 0.011 and x[-1] >= e0 + 0.8 - 0.011
    assert 'not held' in v.background_words()
    _every_piece_drawn_and_adding_up(v)
    assert recorder.exceptions == []


def _every_piece_drawn_and_adding_up(v):
    """Every piece of background_of at the plot's point is drawn, and those in the fit's model add up to the total."""
    src = v.background_source()
    s = v.series()
    if src['choice'] == 'sum':
        want = F.background_of(v.sum_fit()[0], src['point'], s.data[src['point']], beam_kev=s.xs[src['point']])
    else:
        want = None
    drawn = v.background_drawn()
    names = [n for n in v.background_line_names() if n not in ('data', 'total')]
    if want is not None:
        assert names == [it['name'] for it in want['items']] and len(names) >= 2, names
    in_fit = [drawn[n]['y'] for n in names if n in drawn and n != 'total' and v.background.in_fit[n]]
    total = drawn['total']['y']
    got = np.nansum(in_fit, axis=0)
    ok = np.isfinite(total)
    assert np.allclose(got[ok], total[ok], rtol=1e-12, atol=0)


def test_each_piece_is_solid_inside_the_window_and_dashed_outside(qapp, recorder, held_scan):
    """An element of the per-element fit with the scatter held: the polynomial, the held elastic and Compton each over
    their own range, solid inside the fit window and dashed outside, "not fitted here" once in the legend; the window
    shaded, and the scatter's shape and sizing windows marked."""
    v, _efit = _held_view(held_scan)
    v.show_background(True)
    drawn = v.background_drawn()
    assert {'polynomial', 'elastic', 'compton', 'total'} <= set(drawn)
    lo, hi = v.background_window()
    for name in ('polynomial', 'elastic', 'compton', 'total'):
        solid, dashed = drawn[name]['solid'], drawn[name]['dashed']
        xs = solid[0][np.isfinite(solid[1])]
        xd = dashed[0][np.isfinite(dashed[1])]
        assert len(xd) and np.all((xd <= lo + 0.011) | (xd >= hi - 0.011)), name
        if len(xs):
            assert np.all((xs >= lo - 0.011) & (xs <= hi + 0.011)), name
    assert len(drawn['polynomial']['solid'][0][np.isfinite(drawn['polynomial']['solid'][1])])
    legend = v.background_legend()
    assert legend.count('not fitted here') == 1 and 'fit window' in legend
    assert set(v.background_marks()) == {'shape', 'sizing'}
    assert 'not held' not in v.background_words()
    assert recorder.exceptions == []


def test_the_plot_follows_the_element_selector(qapp, recorder, scan):
    """Element 2 chosen: the plot is element 2's fit at the hottest point (its polynomial is that fit's background);
    back to Sum, the sum's."""
    v = _view(make_series(scan), FAST)
    efit = _hand_over(v, scan, P.built_in(FAST))
    v.show_background(True)
    assert v.background_source()['choice'] == 'sum'
    v.set_choice(2)
    assert v.wait_idle(60)
    src = v.background_source()
    assert src['choice'] == 2 and src['source'] == 'refit'
    poly = v.background_drawn()['polynomial']
    x = poly['x']
    want = efit.each[2]['results'][src['point']].background_at(x)
    assert np.allclose(poly['y'], want, rtol=1e-12, atol=0)
    v.set_choice('sum')
    assert v.wait_idle(60)
    assert v.background_source()['choice'] == 'sum'
    assert recorder.exceptions == []


def test_where_the_scatter_is_not_held_it_says_so_and_draws_every_other_piece(qapp, recorder, scan):
    """An element fitted without the held scatter: the words say so, no scatter piece or window is drawn, and every
    other piece is (the review's finding 2: the escape was dropped)."""
    v = _view(make_series(scan), FAST)                       # the Gaussian rung: no scatter held
    _hand_over(v, scan, P.built_in(FAST))
    v.set_choice(1)
    assert v.wait_idle(60)
    v.show_background(True)
    assert 'the scatter is not held' in v.background_words()
    names = [n for n in v.background_line_names() if n not in ('data', 'total')]
    assert names[0] == 'polynomial' and 'escape' in names and not {'elastic', 'compton'} & set(names), names
    assert v.background_marks() == {}
    _every_piece_drawn_and_adding_up(v)
    assert recorder.exceptions == []


def test_showing_the_plot_makes_no_fit(qapp, recorder, no_fits, scan):
    """Shared, not a fifth fit: showing, hiding and redrawing the plot calls neither refit nor a series' fit, for the
    sum and an element, nor where no panel shows the hottest point (the series' fit there is drawn)."""
    v = _view(make_series(scan), FAST)
    _hand_over(v, scan, P.built_in(FAST))
    for choice in ('sum', 1):
        v.set_choice(choice)
        assert v.wait_idle(60)
        v.set_panels(1)
        assert v.wait_idle(60)
        v.jog(-1)                                            # the one panel off the hottest point
        assert v.wait_idle(60)
        n0, c0, f0 = v.refit_count, len(v.calls), len(no_fits)
        v.show_background(True)
        assert v.background_source()['source'] == 'series' and v.background_line_names()
        v.ticks['log'].setChecked(False)
        v.show_background(False)
        v.show_background(True)
        v.ticks['log'].setChecked(True)
        assert not v.busy()
        assert (v.refit_count, len(v.calls), len(no_fits)) == (n0, c0, f0), choice
        v.show_background(False)
    assert recorder.exceptions == []


@pytest.fixture
def no_fits(monkeypatch):
    """Every fit the plot could make, spied on (the review's finding 5: the engines too, not only the refits): the
    sum's refit (``fitpreview.refit_point``), the per-element one (``fitcore.elements.fit_point``), and the fit
    engines a direct call would reach: Fit lines' (``fitcore.fluorescence.fit_line_series``), its linear step
    (``fitcore.peaks.fit_series``) and the per-element fits (``mcaelements_fit.fit_elements``,
    ``fitcore.elements.fit_elements``). The series' fits started are the view's ``calls``."""
    from lss_core.fitcore import elements, fluorescence, peaks as fpeaks
    calls = []

    def spy(owner, name):
        real = getattr(owner, name)

        def wrapped(*a, **k):
            calls.append(name)
            return real(*a, **k)
        monkeypatch.setattr(owner, name, wrapped)
    for owner, name in ((F, 'refit_point'), (elements, 'fit_point'), (fluorescence, 'fit_line_series'),
                        (fpeaks, 'fit_series'), (mcaelements_fit, 'fit_elements'), (elements, 'fit_elements')):
        spy(owner, name)
    return calls


def test_a_stale_generation_is_never_drawn(qapp, recorder, synthetic_series):
    """A sum row changed while the plot is on show: until the new series' fit lands the plot shows no fit (it says
    the sum is refitted), never the older settings' one; then it draws the new generation's."""
    v = _view(synthetic_series, gated=True, wait=False)
    assert _until(qapp, lambda: len(v.gates) == 1)
    v.show_background(True)
    assert v.background_generation() is None and v.background_line_names() == []
    v.gates[0].release()
    assert v.wait_idle(60)
    first = v.background_generation()
    assert first == v.generations.current
    p = v.example_settings()
    P.set_path(p, 'sum.noise_kev', 0.15)
    v.set_settings(p, at_once=True)
    assert _until(qapp, lambda: len(v.gates) == 2)
    assert v.background_generation() is None and v.background_line_names() == []
    assert v.background_words() == "refitting the series' sum…"
    v.gates[1].release()
    assert v.wait_idle(60)
    assert v.background_generation() == v.generations.current > first
    hot = v.background_source()['point']
    want = F.background_of(v.sum_fit()[0], hot, v.series().data[hot], beam_kev=v.series().xs[hot])
    assert np.array_equal(v.background_drawn()['total']['y'], want['total'], equal_nan=True)
    assert recorder.exceptions == []


@pytest.mark.parametrize('screen', ['portrait', 'landscape'])
def test_the_plot_sits_below_the_panels_on_either_screen(qapp, recorder, monkeypatch, screen, synthetic_series):
    from views.fitsetup import FitSetupTab
    monkeypatch.setenv('LSS_TEST_SCREEN', screen)
    tab = FitSetupTab()
    tab.resize(*((760, 1300) if screen == 'portrait' else (1400, 800)))
    tab.setVisible(True)                                    # FitSetupTab.show(preset, base) shows a preset
    v = tab.previews
    v.set_series(*synthetic_series)
    assert v.wait_idle(60)
    QTest.qWait(30)
    hint = tab.minimumSizeHint()
    v.show_background(True)
    QTest.qWait(30)
    bottom = max(p.mapTo(v, p.rect().bottomLeft()).y() for p in v.panel_widgets())
    assert v.background.mapTo(v, v.background.rect().topLeft()).y() >= bottom
    assert tab.minimumSizeHint() == hint                    # the window's minimum size is not raised
    assert recorder.exceptions == []


def test_the_panels_canvases_keep_their_size_while_the_plot_is_hidden(qapp, recorder, synthetic_series):
    """Hidden, the plot takes no room: the panels' canvases are as without it; shown, they shrink to make room;
    hidden again, they are as before."""
    v = _view(synthetic_series)
    _shown(v, qapp)
    before = [p.canvas.size() for p in v.panel_widgets()]
    v.show_background(True)
    QTest.qWait(30)
    shown = [p.canvas.size() for p in v.panel_widgets()]
    assert all(s.height() < b.height() for s, b in zip(shown, before))
    v.show_background(False)
    QTest.qWait(30)
    assert [p.canvas.size() for p in v.panel_widgets()] == before
    assert recorder.exceptions == []


def test_the_plot_follows_the_log_tick(qapp, recorder, synthetic_series):
    v = _view(synthetic_series)
    v.show_background(True)
    assert v.background.ax.get_yscale() == 'log'
    v.ticks['log'].setChecked(False)
    assert v.background.ax.get_yscale() == 'linear'
    lo, hi = v.background_ylim()
    d = v.background_data_range()
    span = d[1] - d[0]
    assert lo >= d[0] - 0.1 * span and hi <= d[1] + 0.1 * span
    assert recorder.exceptions == []


WEAK_KEV, WEAK_PHOTONS = 7.75, 90.0     # a peak no model covers, added to the hottest point: 3.4 σ above its bands


def _with_a_weak_peak(scan):
    """The sum's series with a noiseless Gaussian peak of ``WEAK_PHOTONS`` photons (σ 0.06 keV) added at
    ``WEAK_KEV`` to the hottest point's spectrum: inside the Background plot's range, outside the fit window and the
    scatter, standing between 3 and 4 σ above its side bands."""
    from test_scatter import MON
    spectra, total, beams = scan
    hot = F.hottest_of('energy-edge', F.levels_of(total), len(BELOW) - 1)
    total = [np.array(t, float) for t in total]
    e = total[hot][:, 0]
    sd = 0.06
    peak = WEAK_PHOTONS * 0.01 * np.exp(-0.5 * ((e - WEAK_KEV) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))
    total[hot][:, 1] += peak / MON
    z = F._Profile(total[hot], F.LINE_FWHM_KEV).z
    i = int(np.argmin(abs(e - WEAK_KEV)))
    assert 3.0 <= float(z[i - 3:i + 4].max()) < 4.0
    return make_series((spectra, total, beams), elements=False), 'energy-edge'


def test_auto_detected_peak_labeling_beside_the_plot_relabels_without_a_refit(qapp, recorder, no_fits, scan):
    """The owner's m03b answer (through main man, 2026-12-20, on #738): "Auto-detected peak labeling" beside the
    Background plot, off / 3σ / 4σ / 5σ, 4σ by default. Off takes every label away; 3σ labels the weak peak 4σ leaves
    out; back to 4σ, as before. Each change relabels the fit on show: no refit, no series' fit, no fit engine."""
    v = _view(_with_a_weak_peak(scan))
    _shown(v, qapp)
    v.show_background(True)
    combo, label = v.peakLabelsCombo, v.peakLabelsLabel
    assert combo.objectName() == 'fitPreviewPeakLabelsComboBox' and combo.isVisible()
    assert label.text() == 'Auto-detected peak labeling' and label.buddy() is combo and label.isVisible()
    assert combo.accessibleName() == 'Auto-detected peak labeling'
    assert [combo.itemText(i) for i in range(combo.count())] == ['off', '3σ', '4σ', '5σ']
    assert combo.currentText() == '4σ' and combo.currentData() == F.LINE_Z == 4.0
    assert combo.toolTip().startswith('How strong an unmodelled peak must be to get a label; 4σ labels noise on '
                                      'about 1 spectrum in 150.')
    at4 = v.background_label_energies()
    assert at4 and not any(abs(e - WEAK_KEV) < 0.03 for e in at4), at4     # the default leaves the weak peak out
    n0, c0, f0, g0 = v.refit_count, len(v.calls), len(no_fits), v.background_generation()
    combo.setCurrentIndex(combo.findText('off'))
    assert v.background_labels() == [] and v.background_label_energies() == []
    assert {'data', 'polynomial', 'total'} <= set(v.background_line_names())         # the pieces stay drawn
    combo.setCurrentIndex(combo.findText('3σ'))
    at3 = v.background_label_energies()
    assert sum(abs(e - WEAK_KEV) < 0.03 for e in at3) == 1, at3
    combo.setCurrentIndex(combo.findText('4σ'))
    assert v.background_label_energies() == at4
    assert not v.busy() and v.background_generation() == g0
    assert (v.refit_count, len(v.calls), len(no_fits)) == (n0, c0, f0)
    v.show_background(False)
    assert not combo.isVisible()                             # it goes with the plot
    assert recorder.exceptions == []


def test_the_peak_labeling_choice_survives_a_full_redraw(qapp, recorder, scan):
    """The m03r review's finding 1: a choice other than the default holds when the plot is made anew, not only
    relabelled: after the points are refitted (a new generation), after the scans are selected again (the series'
    fit, kept from before, drawn in a new generation) and after the plot is hidden and shown. 3σ keeps the weak peak
    labelled; off keeps every label away."""
    series = _with_a_weak_peak(scan)
    v = _view(series)
    _shown(v, qapp)
    v.show_background(True)
    combo = v.peakLabelsCombo
    step = [False]

    def redraws():
        """Each way the plot is made anew, yielding after each; the generation it shows moves every time."""
        g = v.background_generation()
        step[0] = not step[0]
        v.set_settings(v.example_settings(step=step[0]), at_once=True)     # the points refitted
        assert v.wait_idle(60) and v.background_generation() != g
        yield 'refit'
        g = v.background_generation()
        v.set_series(*series, selection=('again', step[0]))                 # selected anew: its fit drawn anew
        assert v.wait_idle(60) and v.background_generation() != g
        yield 'selected again'
        v.show_background(False)
        v.show_background(True)
        yield 'hidden and shown'

    def weak():
        return sum(abs(e - WEAK_KEV) < 0.03 for e in v.background_label_energies())
    combo.setCurrentIndex(combo.findText('3σ'))
    assert weak() == 1
    for how in redraws():
        assert combo.currentText() == '3σ' and weak() == 1, (how, v.background_label_energies())
    combo.setCurrentIndex(combo.findText('off'))
    assert v.background_labels() == []
    for how in redraws():
        assert combo.currentText() == 'off' and v.background_labels() == [], (how, v.background_labels())
        assert {'data', 'polynomial', 'total'} <= set(v.background_line_names()), how
    assert recorder.exceptions == []


def test_an_element_absent_at_the_hottest_point_says_so(qapp, recorder, scan):
    """The review's finding 8: element 2 with no spectrum at the hottest point read "point N, the hottest: the
    series' fit there; no fit yet"."""
    spectra, total, beams = scan
    hot = F.hottest_of('energy-edge', F.levels_of(total), len(BELOW) - 1)
    gone = [list(sp) for sp in spectra]
    gone[1][hot] = None
    lacking = (gone, total, beams)
    v = _view(make_series(lacking), FAST)
    _hand_over(v, lacking, P.built_in(FAST))
    v.set_choice(2)
    assert v.wait_idle(60)
    v.show_background(True)
    assert v.background_words() == F.ABSENT and v.background_line_names() == []
    assert recorder.exceptions == []


def test_the_plot_takes_a_panels_refit_only_of_the_choice_on_show(qapp, recorder, scan):
    """The review's finding 6: the panel on the hottest point was matched by its generation alone, so an element's
    refit could be handed to the Sum's pieces where the choice moved within one generation."""
    from views.fitpreviews import SUM
    v = _view(make_series(scan), FAST)
    _hand_over(v, scan, P.built_in(FAST))
    v.set_choice(2)
    assert v.wait_idle(60)
    hot = F.hottest_of('energy-edge', v.series().levels, len(BELOW) - 1)
    gen = v.generations.current
    assert v._panel_at(hot, gen) is not None
    v._choice = SUM                                          # moved without a new generation (_pass's reset)
    assert v._panel_at(hot, gen) is None
    assert recorder.exceptions == []


def test_while_fit_lines_runs_the_plot_keeps_its_last_drawing(qapp, recorder, synthetic_series):
    """The review's finding 7: paused (Fit lines runs), a log tick or showing the plot again drew under the new
    generation; now it keeps its last drawing, as the panels do (the log tick restyles it), until the pause ends."""
    v = _view(synthetic_series)
    v.show_background(True)
    gen = v.background_generation()
    total = v.background_drawn()['total']['y']
    v.pause(True)
    assert v.generations.current != gen
    v.ticks['log'].setChecked(False)
    assert v.background_generation() == gen and v.background.ax.get_yscale() == 'linear'
    v.show_background(False)
    v.show_background(True)
    assert v.background_generation() == gen
    assert np.array_equal(v.background_drawn()['total']['y'], total, equal_nan=True)
    v.pause(False)
    v.refresh()                                              # the next pass draws anew
    assert v.wait_idle(60)
    assert v.background_generation() == v.generations.current
    assert recorder.exceptions == []


def test_the_plot_is_made_again_only_when_the_hottest_points_fit_or_the_choice_changes(qapp, recorder, monkeypatch,
                                                                                     synthetic_series):
    """The review's finding 3: the pieces were made again after every panel's draw (14.7 ms an element with the
    scatter held). A jog of another panel or a log tick now makes nothing again; a new generation does."""
    calls = []
    real = F.background_of

    def spy(*a, **k):
        calls.append(1)
        return real(*a, **k)
    monkeypatch.setattr(F, 'background_of', spy)
    v = _view(synthetic_series)
    v.show_background(True)
    n = len(calls)
    assert n >= 1
    hot = v.background_source()['point']
    other = next(i for i, k in enumerate(v.points()) if k != hot and k > 0)
    v.jog(-1, which=other)                                  # another panel moves: the hottest point's fit does not
    v.ticks['log'].setChecked(False)                        # restyled, not made again
    assert len(calls) == n and v.background.ax.get_yscale() == 'linear'
    v.set_settings(v.example_settings(step=True), at_once=True)     # a new generation
    assert v.wait_idle(60)
    assert len(calls) == n + 1 and v.background_generation() == v.generations.current
    assert recorder.exceptions == []


def test_the_legend_stands_outside_the_plot_clear_of_its_data_and_labels(qapp, recorder, held_scan):
    """The review's finding 4: the legend (about ten rows with the scatter held) sat in the upper left, on the labels
    and on the low-energy end, where the polynomial runs off. It now stands right of the axes."""
    v, _efit = _held_view(held_scan)
    _shown(v, qapp)
    v.show_background(True)
    fig = v.background.figure
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    leg = v.background.ax.get_legend().get_window_extent(r)
    ax = v.background.ax.get_window_extent(r)
    assert leg.x0 >= ax.x1, (leg, ax)
    assert recorder.exceptions == []


def test_a_jog_while_the_element_points_refit_supersedes_only_the_jogged_panel(qapp, recorder, scan):
    """Task 7a's bug, noticed in Task 9's review: a jog of one panel while the four panels' per-element refits were
    in flight cancelled them all, leaving the other three on "refitting…". Now only the jogged panel's request is
    superseded: the first refits, really in flight (held by a Gate), still land for the other panels, and the jogged
    panel shows its new point's refit, whichever lands first."""
    from views.fitpreviews import REFITTING
    v = _view(make_series(scan), FAST)
    _hand_over(v, scan, P.built_in(FAST))
    gates = []

    def starter(fn, args, kwargs):
        gates.append(Gate(fn, args, kwargs))
        return gates[-1]
    v._point_starter = starter
    v.set_choice(2)
    assert _until(qapp, lambda: len(gates) == 1)
    assert v.refitting_points()
    other = 1
    v.jog(+1, which=other)
    assert len(gates) == 2 and not gates[0].cancelled
    gates[1].release()                                       # the jogged panel's lands first
    assert _until(qapp, lambda: v.panel_widgets()[other].result is not None
                  and v.panel_widgets()[other].result['point'] == v.points()[other])
    assert v.refitting_points()                              # the others' still in flight
    gates[0].release()
    assert v.wait_idle(60)
    gen = v.generations.current
    for i, p in enumerate(v.panel_widgets()):
        assert p.text_of('state') != REFITTING, i
        assert p.result['generation'] == gen and p.result['point'] == v.points()[i] == p.point, i
    assert recorder.exceptions == []
