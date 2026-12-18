"""#421's per-scan check in the windows (the owner's answer of 2026-12-16: "0.12 + per-scan check"): each busy scan's own
pile-up tau, read by the core (lss_core.pileup.scan_tau_for_fit, gidder's #707), shown under the pile-up rows of the main
window's Fit setup sub-tab (the Fit options panel's "Pile-up correction" row until #738 Task 5b) and in the Experiment layout's Fluorescence page, with the same words
(``ScanTau.text``), drawn as a warning and said once in the Messages pane when it differs from the correction's tau
beyond their errors. A check, not the correction: no number of the fit changes. No statistic is computed in the GUI.

Synthetic data only: the seven-element scan of ``synthetic/elements_scan.py`` drawn busy (about 0.1 to 0.4 Mcps per
element) with a known loss per event, and the quiet one of tests/test_fitlines_window.py."""
import types

import numpy as np
import pytest

import sweep
from lss_core import pileup
from synthetic import elements_scan as me

pytestmark = pytest.mark.gui

RANGE = '4500:5500'          # eV: the synthetic line's window


def _busy(root, tau_s, n=12, seed=3):
    """The busy seven-element scan with a loss ``tau_s`` per event; its SPEC file. The generator draws each
    element's whole spectrum times the survival at that element's own rate, so each element's line carries
    e^(-tau r) at its own rate (checked against the truth: a per-element slope of ln(area) on rate gives tau back).
    12 points, 4 blocks of 3, and a big line (about 0.2 to 0.4 Mcps per element) give the loss a signal within a
    block well above the per-point wobble of a fitted area: with 24 points the wobble hid it (a 0.85 and a 2 us
    scan both read about 0.5 us), with 12 they read 0.9 and 1.7 us. Since the check takes the rates' own counting
    noise (#727, gidder's fix of the bias the shared counts gave), seeds 3 to 6 read 0.85 to 0.98 us and 1.77 to
    2.05 us (sigma about 0.09 and 0.2 us)."""
    path, _truth = me.write(str(root), n=n, seed=seed, area=5e6, dt=[1.02] * 7, tau_s=tau_s)
    return path


def _open(w, qapp, spec, directory, rng=RANGE):
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    w.setPreference('mca_elements', True)
    w.openSpecFile(fname=spec)
    w.directory = str(directory)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(rng)
    qapp.processEvents()
    return w


def _fit(w, qapp):
    w.mcaFitLines()
    qapp.processEvents()
    w.showMcaFitOptions()
    return w.mcaFitSetup


@pytest.mark.parametrize('tau_s, low, high, flagged', [(0.85e-6, 0.6e-6, 1.1e-6, False),
                                                       (2.0e-6, 1.6e-6, 2.4e-6, True)])
def test_fit_lines_on_a_busy_scan_reads_its_loss_and_shows_it(window, qapp, tmp_path, recorder, tau_s, low, high,
                                                              flagged):
    """The whole path on a busy synthetic file whose loss is put in per element at each element's own rate: the
    label reads the core's text, its tau lands near the true one (so the rates and the fits' points line up), and it
    is flagged, red and said once in the Messages pane exactly for the scan whose loss is far from 0.85 us."""
    w = _open(window, qapp, _busy(tmp_path, tau_s), tmp_path)
    d = _fit(w, qapp)
    st = w.mcaScanTauNow()
    assert st is not None and st.tau_s is not None and st.n_blocks >= 3
    assert low < st.tau_s < high, st.text
    assert st.flagged is flagged
    assert not d.scanTauLabel.isHidden() and d.scanTauLabel.text() == st.text
    assert d.scanTauLabel.property('flagged') is flagged and bool(d.scanTauLabel.styleSheet()) is flagged
    assert len([m for m in recorder.messages if st.text in m]) == int(flagged)
    assert len([m for m in recorder.messages if 'own tau' in m]) == int(flagged)      # none for the unflagged scan
    assert d.scanTauLabel.toolTip()                           # short, with the pointer; its why is in the Addendum
    assert recorder.exceptions == []


def test_the_rates_line_up_with_the_fits_points(window, qapp, tmp_path, recorder):
    """The Correction Fit lines applied has one row per spectrum fitted, in the order of the result's frames, and each
    row is that spectrum's own per-element count rate (lss_core.pileup.element_rates of the same MCA file)."""
    w = _open(window, qapp, _busy(tmp_path, 0.85e-6), tmp_path)
    _fit(w, qapp)
    pu, d = w.mcaLinePileup, w.mcaElementsData
    assert pu is not None and d is not None
    assert pu.rates.shape == (len(d.frame), len(pu.elements)) and len(d.frame) == len(w.mcaIntData)
    np.testing.assert_allclose(d.frame, [float(r[0]) for r in w.mcaIntData])
    ents = w.mcaPileupEnts(sorted(w.mcaRateSpectra))
    assert len(ents) == len(d.frame) and all(e is not None for e in ents)
    for i, (es, p) in enumerate(ents):
        own = pileup.element_rates(es)[p]
        for j, e in enumerate(pu.elements):
            assert pu.rates[i, j] == pytest.approx(own[es.elements.index(e)], rel=1e-12)
    assert recorder.exceptions == []


def _injected(w, qapp, tau_s, seed=1):
    """A per-element fit and a Correction of a synthetic scan whose own tau is ``tau_s`` (the core's generator of
    tests/test_pileup_scan_tau.py), put in the window as Fit lines' per-element stage puts its own."""
    from test_pileup_scan_tau import _scan
    a, s, r = _scan(tau_s, seed=seed)
    els = [1, 2, 3, 4, 5, 6, 7]
    efit = types.SimpleNamespace(each={e: {'area': a[:, j], 'area_err': s[:, j]} for j, e in enumerate(els)},
                                 combined={'I': np.zeros(len(a))})
    corr = pileup.correction(r, elements=els)
    edata = types.SimpleNamespace()
    w.mcaElementsData = edata
    w.setPreference('mca_line_options', dict(w.mcaLineOptions(), pileup=True))      # the box ticked: no file needed
    w.showMcaFitOptions()
    w.mcaScanTauRead(edata, efit, corr)
    return w.mcaFitSetup, w.mcaScanTauNow(), corr


def test_a_scan_of_the_correction_s_tau_reads_consistent_and_says_nothing(window, qapp, recorder):
    d, st, corr = _injected(window, qapp, 0.85e-6)
    assert st is not None and not st.flagged and abs(st.tau_s - 0.85e-6) < 3 * st.sigma_tau_s
    assert st.ref_tau_s == corr.tau_s and st.ref_sigma_s == corr.sigma_tau_s
    assert not d.scanTauLabel.isHidden() and d.scanTauLabel.text() == st.text
    assert 'consistent with' in d.scanTauLabel.text() and d.scanTauLabel.styleSheet() == ''
    assert not [m for m in recorder.messages if 'own tau' in m]
    assert recorder.exceptions == []


def test_a_scan_of_another_loss_is_flagged_once_and_drawn_as_a_warning(window, qapp, recorder):
    d, st, _corr = _injected(window, qapp, 1.6e-6)
    assert st is not None and st.flagged and abs(st.tau_s - 1.6e-6) < 3 * st.sigma_tau_s
    assert d.scanTauLabel.text() == st.text and 'differs from' in st.text
    assert d.scanTauLabel.property('flagged') is True and 'color' in d.scanTauLabel.styleSheet()
    said = [m for m in recorder.messages if st.text in m]
    assert len(said) == 1 and 'Fit lines' in said[0]
    window.mcaFitSetupPileupRefresh()                           # showing again says nothing more
    assert len([m for m in recorder.messages if st.text in m]) == 1
    assert recorder.exceptions == []


def test_the_check_reads_the_fit_as_made_not_the_corrected_areas(window, qapp, tmp_path, recorder):
    """The correction multiplies each element's area by e^(tau r) after the fit; the check is of the areas as fitted,
    so the correction's own factors do not move it: it is the core's on the fit's raw areas."""
    w = _open(window, qapp, _busy(tmp_path, 0.85e-6), tmp_path)
    seen = {}
    real = pileup.scan_tau_for_fit

    def spy(fit, rates, elements=None, **kw):
        seen.update(fit=fit, rates=rates, elements=list(elements), kw=kw)
        return real(fit, rates, elements, **kw)
    pileup.scan_tau_for_fit = spy
    try:
        _fit(w, qapp)
    finally:
        pileup.scan_tau_for_fit = real
    pu = w.mcaLinePileup
    assert list(seen['elements']) == list(pu.elements) and seen['rates'] is pu.rates
    kw = dict(seen['kw'])
    noise = kw.pop('rate_noise')                                # the rates' own counting noise (#727)
    assert noise is pu.rate_noise and noise is not None and noise.shape == np.shape(pu.rates)
    times = kw.pop('times_s')                                   # the points' clock times, for the drift term (#728)
    assert times is pu.times_s and times is not None and times.shape == (np.shape(pu.rates)[0],)
    assert np.isfinite(times).all() and np.all(np.diff(times) > 0)
    assert kw == dict(tau_s=pu.tau_s, sigma_tau_s=pu.sigma_tau_s)
    each = seen['fit'].each
    assert set(each) == set(pu.elements)                        # keyed by detector element, not by column
    a = np.column_stack([each[e]['area'] for e in pu.elements])
    s = np.column_stack([each[e]['area_err'] for e in pu.elements])
    direct = pileup.scan_tau(a, s, pu.rates, tau_s=pu.tau_s, sigma_tau_s=pu.sigma_tau_s, rate_noise=pu.rate_noise,
                             times_s=pu.times_s, ring_deg=pileup.ring_of(pu.elements))
    assert direct.drift_fitted and w.mcaScanTauNow().drift_fitted     # the seven elements, with times: #728's term
    assert w.mcaScanTauNow().text == direct.text
    assert recorder.exceptions == []


def test_the_columns_are_matched_by_element_whatever_their_order():
    """efit.each is a dict by element; the correction's columns are its ``elements`` in the order of the spectra
    listed. A reversed order of either gives the same tau (the check's column-order finding)."""
    rng = np.random.default_rng(0)
    n, els = 30, [1, 2, 3, 4, 5, 6, 7]
    share = np.linspace(0.7, 1.3, 7)
    rates = np.linspace(0.1e6, 6e5, n)[:, None] * share[None, :]
    area = 2e5 * share * np.exp(-0.85e-6 * rates)
    err = np.sqrt(area)
    area = rng.poisson(area).astype(float)
    each = {e: {'area': area[:, j], 'area_err': err[:, j]} for j, e in enumerate(els)}
    fit = types.SimpleNamespace(each=each, combined={'I': np.zeros(n)})
    ordered = pileup.scan_tau_for_fit(fit, rates, els)
    back = pileup.scan_tau_for_fit(types.SimpleNamespace(each=dict(reversed(list(each.items()))),
                                                        combined={'I': np.zeros(n)}), rates, els)
    flipped = pileup.scan_tau_for_fit(fit, rates[:, ::-1], els[::-1])
    assert ordered.tau_s == back.tau_s == pytest.approx(flipped.tau_s, rel=1e-12)
    wrong = pileup.scan_tau_for_fit(fit, rates[:, ::-1], els)      # columns named wrongly: another tau, so it matters
    assert wrong.tau_s != pytest.approx(ordered.tau_s, rel=1e-3)


def test_a_quiet_scan_says_it_is_not_read_and_the_correction_off_hides_the_label(window, qapp, tmp_path, recorder):
    from test_fitlines_window import EL_RANGE, _elements_spec
    w = _open(window, qapp, _elements_spec(tmp_path), tmp_path, rng=EL_RANGE)
    d = _fit(w, qapp)
    st = w.mcaScanTauNow()
    assert st is not None and st.tau_s is None and not st.flagged
    assert 'not read' in d.scanTauLabel.text() and d.scanTauLabel.text() == st.text
    assert not [m for m in recorder.messages if 'own tau' in m]
    d.control('corrections.pileup').set_value('off')            # the correction off: nothing beside its rows
    assert d.scanTauLabel.isHidden() and d.scanTauLabel.text() == ''
    d.control('corrections.pileup').set_value('auto')           # and on again: the result kept is shown again
    assert not d.scanTauLabel.isHidden() and 'not read' in d.scanTauLabel.text()
    assert recorder.exceptions == []


def test_no_result_no_label_and_a_new_selection_drops_it(window, qapp, tmp_path, recorder):
    w = _open(window, qapp, _busy(tmp_path, 0.85e-6), tmp_path)
    w.showMcaFitOptions()
    d = w.mcaFitSetup
    assert w.mcaScanTauNow() is None and d.scanTauLabel.isHidden()
    d = _fit(w, qapp)
    assert w.mcaScanTauNow() is not None and not d.scanTauLabel.isHidden()
    w.forgetMcaElements()                                       # a new sum or a merge: the elements go, so does the check
    assert w.mcaScanTauNow() is None and d.scanTauLabel.isHidden()
    assert recorder.exceptions == []


def test_the_layout_shows_the_same_words(qapp, recorder, tmp_path):
    """The Experiment layout's Fluorescence page: the label under 'Per element', from the same ScanTau.text."""
    from test_expgui_fluo import _reduce_page, _window
    spec = _busy(tmp_path / 'src', 0.85e-6)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = _reduce_page(qapp, w, m, sorted(m.exp.scans), RANGE)
        r = m.result
        assert r is not None and r.scan_tau is not None and r.scan_tau.tau_s is not None
        st = r.scan_tau
        assert not page.scanTauLabel.isHidden() and page.scanTauLabel.text() == st.text
        assert page.scanTauLabel.property('flagged') is st.flagged and page.scanTauLabel.toolTip()
        flagged = [t for t, lv in r.notices if t == 'Fit lines, pile-up: ' + st.text and lv == 'warning']
        assert len(flagged) == int(st.flagged)
        assert st.text.startswith("This scan's own tau: ") and "the correction's 0.85 +- 0.12 us" in st.text
        assert 0.6e-6 < st.tau_s < 1.1e-6, st.text         # the loss put in is 0.85 us: the layout's job lines up too
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_layout_s_label_is_empty_for_a_quiet_scan_and_without_a_result(qapp, recorder, tmp_path):
    from test_expgui_fluo import _reduce_page, _window
    from test_fitlines_window import EL_RANGE, _elements_spec
    spec = _elements_spec(tmp_path / 'q')
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        page = w.pages[('fluorescence', 'reduce')]
        assert page.scanTauLabel.isHidden()
        page = _reduce_page(qapp, w, m, sorted(m.exp.scans), EL_RANGE)
        assert m.result.scan_tau is not None and 'not read' in page.scanTauLabel.text()
        assert not page.scanTauLabel.isHidden()
    finally:
        w.close()
    assert recorder.exceptions == []
