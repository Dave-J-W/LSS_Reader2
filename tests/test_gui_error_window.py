"""#213: Help > Error contributions, the Reflectivity tab: on NX school scans 6-9 by default, on the loaded file's
Ref Patch when one is on show; its numbers are lss_core.error_budget's."""
import os
import re

import numpy as np
import pytest

import sweep
import errorwindow
from lss_core import addendum

pytestmark = pytest.mark.gui


@pytest.mark.skipif(not os.path.exists(errorwindow.NX), reason='NX_school data not present')
def test_nx_example(window, qapp, recorder):
    from lss_core import error_budget as eb
    w = window
    w.actionErrorContributions.trigger()
    qapp.processEvents()
    page = w.errorWindow.reflectivity
    assert page.exampleComboBox.currentData() == 'nx'
    b = page.breakdown
    assert b is not None and len(b.qz) > 50
    # the parts add up to the total, as the core promises
    tot = np.sqrt(sum(b.parts[n] ** 2 for n in eb.PARTS))
    assert np.allclose(tot, b.sigma_total, rtol=1e-9)
    (plo, phi), ex, mon = page.numbers(b)
    assert plo < 0.4 and phi > 0.8                       # main man's NX note: 33-88 % above the first join
    # the excess's share of the counting variance: (1.08² - 1) / 1.08² = 0.143 from the scale, the X of #457
    # adds the rest (0.176 on NX with X 0.135 %; 0.203 with 1.12 alone, before 2026-12-08)
    assert ex == pytest.approx(0.176, abs=0.01)
    assert mon == pytest.approx(4e-4, rel=0.3)
    assert 'Patch factors' in page.summaryLabel.text()
    fig = page.partsWidget.canvas.figure
    ax = fig.axes[0]
    labels = [l.get_label() for l in ax.lines]
    assert 'total error bar' in labels and eb.LABELS['patch'] in labels
    styles = {(l.get_linestyle(), l.get_marker()) for l in ax.lines if l.get_label() in eb.LABELS.values()}
    present = [n for n in eb.PARTS if np.any(b.parts[n] > 0)]       # between_scans is zero unless asked for (#218)
    assert len(styles) == len(present) >= 5              # each part its own line style and marker, not colour alone
    legend = [t.get_text() for t in fig.legends[0].get_texts()]
    assert all(eb.LABELS[n] in legend for n in present) and 'total error bar (√diag C)' in legend
    assert [t.get_text() for t in ax.texts if t.get_text().startswith('S')] == ['S6', 'S7', 'S8', 'S9']
    # hover: every part's value at the Qz under the mouse
    from matplotlib.backend_bases import MouseEvent
    canvas = page.partsWidget.canvas
    px, py = ax.transData.transform((0.1, 1e-3))
    page.hover(MouseEvent('motion_notify_event', canvas, px, py))
    from PyQt5.QtWidgets import QToolTip
    assert 'Qz 0.1' in QToolTip.text() and eb.LABELS['monitor'] in QToolTip.text()
    assert all(page.table.item(i, 3).text() for i in range(page.table.rowCount()))
    frame = page.frameWidget.state()['frames'][0]
    assert frame['data'] is not None and len(frame['boxes']) == 3 and 'net' in frame['title']
    assert [s['text'][:4] for s in frame['texts']] == ['S = ', 'L = ', 'R = ']
    tabs = w.errorWindow.tabs
    assert tabs.count() == 6 and tabs.isTabEnabled(1) and tabs.isTabEnabled(2)       # + Joins and misses, Between scans
    assert tabs.isTabEnabled(3) and not tabs.isTabEnabled(4) and not tabs.isTabEnabled(5)
    assert recorder.exceptions == []


def test_loaded_ref_patch_and_none(loaded, qapp, recorder):
    """No patch yet: the loaded choice says so. After Ref Patch: the window opens on the loaded file's result."""
    w = loaded
    w.directory = w.directory
    w.actionErrorContributions.trigger()
    qapp.processEvents()
    page = w.errorWindow.reflectivity
    page.exampleComboBox.setCurrentIndex(1)
    qapp.processEvents()
    assert page.breakdown is None and 'no Ref Patch on show' in page.summaryLabel.text()
    w.pilMovieTimer.timeout.disconnect(w.pilMovieTick)
    sweep._select_scans(w, qapp, [0, 1])
    sweep._select_images(w, qapp)
    w.flushPendingSelection()
    qapp.processEvents()
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    assert w.loadedReflectivityForErrors() is not None
    page.exampleComboBox.setCurrentIndex(0)
    w.actionErrorContributions.trigger()
    qapp.processEvents()
    assert page.exampleComboBox.currentData() == 'loaded' and page.breakdown is not None
    assert 'Ref Patch on show' in page.partsWidget.canvas.figure.axes[0].get_title()
    assert recorder.exceptions == []


@pytest.mark.skipif(not os.path.exists(errorwindow.REAL_A), reason='the released run\'s table is not here')
def test_real_released_run_example(window, qapp, recorder):
    """Reflection guy's series A (released, before 2019): the breakdown from its CSV; no frame is shown."""
    w = window
    w.actionErrorContributions.trigger()
    qapp.processEvents()
    page = w.errorWindow.reflectivity
    page.exampleComboBox.setCurrentIndex(page.exampleComboBox.findData('real_a'))
    qapp.processEvents()
    b = page.breakdown
    assert b is not None and 'series A' in page.partsWidget.canvas.figure.axes[0].get_title()
    from lss_core import error_budget as eb
    assert np.allclose(np.sqrt(sum(b.parts[n] ** 2 for n in eb.PARTS)), b.sigma_total, rtol=1e-6)
    assert 'never a frame' in page.frameWidget.state()['message']
    rows = {page.table.item(i, 0).text(): page.table.item(i, 3).text() for i in range(page.table.rowCount())}
    assert rows['Between scans (step error, 17c)'] == 'off in the example (0)'
    assert recorder.exceptions == []


@pytest.mark.skipif(not os.path.exists(errorwindow.NX) or not os.path.exists(errorwindow.REAL_A),
                    reason='NX_school data or the released run\'s table not here')
def test_no_frame_example_leaves_no_old_title(window, qapp, recorder):
    """A good example, then the released run (no frame): the old frame's title does not stand over the message."""
    w = window
    w.actionErrorContributions.trigger()
    qapp.processEvents()
    page = w.errorWindow.reflectivity
    assert 'net' in page.frameWidget.state()['frames'][0]['title']
    page.exampleComboBox.setCurrentIndex(page.exampleComboBox.findData('real_a'))
    qapp.processEvents()
    s = page.frameWidget.state()
    assert s['frames'][0]['title'] == '' and 'never a frame' in s['message']
    assert recorder.exceptions == []


def test_frame_with_one_positive_pixel_is_drawn(window, qapp, recorder, monkeypatch):
    """Its 5th percentile of positives equals its maximum: the scale is made drawable, not refused."""
    w = window
    w.actionErrorContributions.trigger()
    qapp.processEvents()
    page = w.errorWindow.reflectivity
    img = np.zeros((20, 30))
    img[10, 15] = 3.0
    boxes = [('S', (8, 12, 10, 20)), ('L', (4, 8, 10, 20)), ('R', (12, 16, 10, 20))]
    monkeypatch.setattr(errorwindow, 'example_frame', lambda exp, scans: (img, boxes, (3, 0, 0), 1.0, 6, 1))
    page.draw_frame(None, [6])
    f = page.frameWidget.state()
    assert f['frames'][0]['data'] is not None and f['scale']['vmin'] < f['scale']['vmax']
    assert f['message'] == ''
    assert f['frames'][0]['boxes'][0]['rect'] == (9.5, 7.5, 10.0, 4.0)       # the signal box (r0, r1, c0, c1)
    assert recorder.exceptions == []


@pytest.mark.skipif(not os.path.exists(errorwindow.NX), reason='NX_school data not present')
@pytest.mark.parametrize('distance', [pytest.param('header', id='header'),
                                      pytest.param('calibrate', id='calibrated', marks=pytest.mark.slow)])
def test_gid_tab_reproduces_reflection_guys_numbers(window, qapp, recorder, monkeypatch, distance):
    """NX school 11 + 12, the default pinhole patch (docs/notes/2026-11-29-error-contributions-gid-tab.md,
    section 5): the join 1.0878 ± 0.0136, per bin median σ/I 0.577, integrated over β the counting 2.3 % of I and
    the level term 0.04 % in quadrature against 0.7 % added linearly. Changed on purpose since: the join by #390,
    and the per bin median by #448's one-count floor (2026-12-06, OUTPUT_DECISIONS): the median bin holds 3 counts,
    1/√3 = 0.577 → about √4/3, 0.662; the integrals over β, the note's figure, are unchanged.

    #439: the numbers are those of the default patch, at the set's calibrated S4-detector distance (#483), whose
    calibration took 15-28 s here and 35 s on CI: nightly (slow). In quick the tab on NX patched at the header's
    distance, every check but the numbers that depend on the distance: the tab reduced when first shown, the join
    and the medians it states, the parts adding up per bin, the figures and the table.

    The numbers are held to the reference within their 4th digit, as numbers: the summary's text too, read back
    as a number, since its 4th digit rounds. #762's peak start (#907, 2026-12-25, OUTPUT_DECISIONS) moved the join
    by 5.0e-5, 0.0034 of its error, and the summary's text from 1.1569 to 1.1570."""
    from lss_core.experiment import Experiment
    if distance == 'header':
        real_gid = Experiment.gid

        def at_the_header(self, scans, params=None, *a, **k):
            return real_gid(self, scans, dict(params or {}, distance='header') if not hasattr(params, 'pinhole')
                            else params, *a, **k)
        monkeypatch.setattr(Experiment, 'gid', at_the_header)
    w = window
    w.actionErrorContributions.trigger()
    qapp.processEvents()
    win = w.errorWindow
    assert not win.gidShown
    win.tabs.setCurrentWidget(win.gid)                       # reduced when first shown
    qapp.processEvents()
    page = win.gid
    b = page.breakdown
    assert b is not None and win.gidShown
    j = [x for x in page.result.joins if x.get('applied', True)][0]
    assert page.result.info['join']['distance']['source'] == {'header': 'header', 'calibrate': 'calibrated'}[distance]
    per_bin, cnt, lin, quad = page.numbers(b)
    assert all(np.isfinite(v) and v > 0 for v in (j['factor'], j['error'], per_bin, cnt, lin, quad))
    assert '%.4f' % j['factor'] in page.summaryLabel.text() and '%.3g' % per_bin in page.summaryLabel.text()
    if distance == 'calibrate':                              # the numbers, at the distance as it ships
        # the join 1.0878 before the flat field was applied exactly (#390, 2026-12-03): 1.0864 ± 0.0136; at #483's
        # defaults (the response 'beam', the set's calibrated distance, 2026-12-06, OUTPUT_DECISIONS): 1.1623 ± 0.0146
        # (1.1612 with the single frames calibrated without the beam's light divided out: 265.8 mm against 265.9).
        # #489 (2026-12-07, OUTPUT_DECISIONS): 1.2038 ± 0.0151, the second level's light matched to the first's over
        # the stretch of the beam axis both light; the map and its σ are unchanged (to 1e-15), only the factor moves.
        # #500 (2026-12-07, OUTPUT_DECISIONS): 1.1569 ± 0.0146, one light fitted on both levels at once (scan 12
        # stopped after 4 frames, too few to tell its own light from its scattering)
        # #762 (#907, 2026-12-25, OUTPUT_DECISIONS): 1.156952 ± 0.0146 (1.156902 before), the single frames' peak
        # fits' new start moving the calibrated distance by 1.7e-4 mm
        assert j['factor'] == pytest.approx(1.1569, abs=1e-4) and j['error'] == pytest.approx(0.0146, abs=1e-4)
        per_bin, cnt, lin, quad = page.numbers(b)
        # 0.577 before #448's one-count floor (2026-12-06): a cell of 0-3 counts adds one count's variance
        assert per_bin == pytest.approx(0.662, rel=0.01)
        assert cnt == pytest.approx(0.023, abs=0.001)
        assert quad == pytest.approx(0.0004, abs=0.0005) and lin == pytest.approx(0.007, abs=0.0005)
        shown = re.search(r'(\d+\.\d{4}) ± (\d+\.\d{4})', page.summaryLabel.text())    # the join as printed
        assert shown, page.summaryLabel.text()
        assert float(shown.group(1)) == pytest.approx(1.1569, abs=1.5e-4) and \
            float(shown.group(2)) == pytest.approx(0.0146, abs=1.5e-4)   # the 4th digit, and the print's rounding
    assert np.allclose(np.sqrt(b.parts['counting'] ** 2 + b.parts['level_joins'] ** 2)[np.isfinite(b.err)],
                       b.err[np.isfinite(b.err)], rtol=1e-9)      # the parts add up per bin
    axes = page.partsWidget.canvas.figure.axes
    assert any('Qxy' in a.get_xlabel() for a in axes for a in [a] + list(getattr(a, 'child_axes', [])))
    assert all(page.table.item(i, 3).text() for i in range(page.table.rowCount()))
    assert len(page.mapWidget.canvas.figure.axes) >= 2
    assert recorder.exceptions == []


def test_between_scans_tab(window, qapp, recorder):
    """#375: the Between scans tab draws its three figures from committed files when first shown: the misses
    in the step table's three classes, the coverage curves with the table's values marked, and the covariance
    example (a stayed join, a moved one whose slope changed, a moved one) whose two
    parts add to the sidecar's Σ (stitch in one ink, between_scan in another, with a legend)."""
    w = window
    w.actionErrorContributions.trigger()
    qapp.processEvents()
    win = w.errorWindow
    page = win.betweenScans
    assert not page.drawn
    win.tabs.setCurrentWidget(page)
    qapp.processEvents()
    assert page.drawn
    assert win.tabs.tabText(win.tabs.indexOf(page)) == 'Between scans'
    texts = {}
    for name, fw in page.figures.items():
        fig = fw.canvas.figure
        texts[name] = [t.get_text() for ax in fig.axes for t in ax.texts]
        assert not any(t.startswith('Not available') for t in [t.get_text() for t in fig.texts]), name
        assert page.captions[name].text() and fw.canvas.toolTip()
    assert {'42 %', '18 %', '2 %', '25 %', '35 %'} <= set(texts['errBsMissesPlotWidget'])
    # every class's X on the curves is the step table's value (patching.BETWEEN_SCANS_SPLIT): one set of numbers
    from lss_core import patching
    t = patching.between_scan_term
    cov = set(texts['errBsCoveragePlotWidget'])
    for q, moved, slope in ((0.30, True, True), (0.30, True, False), (0.10, True, True), (0.10, True, False)):
        assert 'X = %s %%' % errorwindow._pct(100 * t(q, 2.0, moved=moved, slope=slope)) in cov, (q, moved, slope)
    assert 'X = 0.48 %' in cov                             # stayed: what it would need (it gets none)
    m = texts['errBsMatrixPlotWidget']
    assert '+11' in m and '+42' in m                       # (3.3 %)², and (3.3 %)² + (5.6 %)², in %²
    labels = [t.get_text() for t in page.figures['errBsMatrixPlotWidget'].canvas.figure.axes[0].get_yticklabels()]
    assert any('slope' in s and 'X 3.3 %' in s for s in labels) and any('X 5.6 %' in s for s in labels)
    bars = page.figures['errBsMissesPlotWidget'].canvas.figure.axes[0]
    from matplotlib.colors import to_rgb
    assert to_rgb(errorwindow.SLOPE_COLOUR) in {tuple(p.get_facecolor()[:3]) for p in bars.patches}
    inks = {t.get_color() for ax in page.figures['errBsMatrixPlotWidget'].canvas.figure.axes for t in ax.texts}
    assert {errorwindow.STITCH_INK, errorwindow.STEP_INK} <= inks
    ax = page.figures['errBsMatrixPlotWidget'].canvas.figure.axes[0]
    assert [t.get_text() for t in ax.get_legend().get_texts()] == ['stitch: the overlap fits',
                                                                  'between_scan: the step']
    head = page.findChild(type(page.captions['errBsMissesPlotWidget']), 'errBsHeadLabel')   # its words moved to the Addendum (#647)
    entry = addendum.cached().entries['errors.bs-terms']
    assert head.property('addendum') == 'errors.bs-terms'
    assert all(term in entry.text for term, _ in errorwindow.TERMS)
    # the owner, 2026-12-03: which situation needs which error, as a table, with what "steady" means
    tab = page.expectTable
    assert tab.objectName() == 'errBsExpectTable'
    assert (tab.rowCount(), tab.columnCount()) == (len(errorwindow.EXPECTED), 6)
    situations = [tab.item(i, 0).text() for i in range(tab.rowCount())]
    assert any('moved' in s for s in situations) and any('slope' in s for s in situations)
    assert any('slit' in s.lower() for s in situations) and any('absorber' in s.lower() for s in situations)
    does = [(tab.item(i, 0).text(), tab.item(i, 4).text()) for i in range(tab.rowCount())]
    # what the table says the reader adds is what the reader adds (patching.BETWEEN_SCANS_SPLIT)
    rows = dict(does)
    assert rows['  … and the slope changed (|z| ≥ 3)'].startswith('Between-scan error: 3.3 %')
    assert rows['  … moved, slope unchanged'].startswith('Between-scan error: %s %%' % errorwindow._pct(
        100 * t(0.10, 2.0, moved=True, slope=False)))
    assert rows['  … and the slope changed'].startswith('Between-scan error: %s %%' % errorwindow._pct(
        100 * t(0.30, 2.0, moved=True, slope=True)))
    assert rows['  … moved, slope unchanged or not judged'].startswith('Between-scan error: %s %%' % errorwindow._pct(
        100 * t(0.30, 2.0, moved=True, slope=None)))
    for i in range(tab.rowCount()):                           # every row points at a study that exists
        path = tab.item(i, 5).data(errorwindow.EVIDENCE_ROLE)
        assert path and os.path.exists(path), path
    label = page.findChild(type(page.captions['errBsMissesPlotWidget']), 'errBsExpectLabel')
    entries = addendum.cached().entries                       # the words moved to the Addendum entries (#647)
    assert label.property('addendum') == 'errors.bs-steady' and tab.property('addendum') == 'errors.bs-table'
    assert 'absorber change is allowed' in entries['errors.bs-steady'].text
    assert 'Monc/Monp' in entries['errors.bs-steady'].text
    assert errorwindow.STEADY in entries['errors.bs-steady'].text and errorwindow.STEADY in entries['errors.bs-table'].text
    assert recorder.exceptions == []


def test_joins_and_misses_tab(window, qapp, recorder):
    """The owner, 2026-12-03: a figure that defines a join that misses, from three replicates: one hit, a miss
    where the sample moved, a miss where the slope changed. The reader's own fit and slope check make the
    verdicts; with the reader's X (patching.between_scan_term) the misses are no longer misses."""
    from lss_core import patching
    w = window
    w.actionErrorContributions.trigger()
    qapp.processEvents()
    win = w.errorWindow
    page = win.joinMiss
    assert win.tabs.tabText(win.tabs.indexOf(page)) == 'Joins and misses'
    assert win.tabs.indexOf(page) < win.tabs.indexOf(win.betweenScans)
    assert not page.drawn
    win.tabs.setCurrentWidget(page)
    qapp.processEvents()
    assert page.drawn and len(page.replicates) == 3
    a, b, c = page.replicates
    assert (a['verdict'], b['verdict'], c['verdict']) == ('hit', 'miss', 'miss')
    assert a['off'] < 1 and b['off'] > 3 and c['off'] > 3
    assert not a['slope_flagged'] and not b['slope_flagged'] and c['slope_flagged']    # the slope check tells C
    assert b['X'] == patching.between_scan_term(b['q_lo'], None, moved=True, slope=False) == 0.056
    assert c['X'] == patching.between_scan_term(c['q_lo'], None, moved=True, slope=True) == 0.12
    assert b['off_with_x'] < 3 and c['off_with_x'] < 3
    texts = [t.get_text() for ax in page.figure.canvas.figure.axes for t in ax.texts]
    assert any(t.startswith('hit:') for t in texts) and sum(t.startswith('miss:') for t in texts) == 2
    assert any('with X = 5.6 %' in t for t in texts) and any('with X = 12 %' in t for t in texts)
    cap = page.findChild(type(page.caption), 'errJoinMissCaptionLabel').text()
    for term in ('Join', 'overlap', 'scale factor f', 'Error bar', 'True factor', 'Hit', 'Miss', 'Step d',
                 'Sample moved', 'Slope changed', 'Extra error X'):
        assert term in cap, term
    assert page.figure.canvas.toolTip()
    assert recorder.exceptions == []
