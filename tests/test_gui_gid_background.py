"""#303 (the owner, 2026-11-30): "When a patchable GID scan set is selected begin computing the patch in the
background, and when the button is pressed display the results so far and if possible live update the result as
the patching is computed. In the patched GID result check all the axes labels for covering the images; use all the
screen realestate to show the patched image; try and keep all the plots registered and scaled to each other."

#465 plan 2 (the owner, 2026-12-07: layout A): the map on its own image panel, the three profiles on matplotlib
canvases around it, registered to the map in pixels and in limits (views.gid_result).

NX school scans 11 + 12 (public; two Qz levels, the pinhole patch)."""
import os

import numpy as np
import pytest

import gidkeep
import sweep
from lss_core import display
from lss_core import gid as gidmod

NX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sample_data', 'NX_school',
                  '2026sep', '20260923')
pytestmark = [pytest.mark.gui, pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')]

# #439: the S4-detector distance every map here is patched at. Quick: the header's ('header', a setting the
# worksheet ships), so that no test calibrates it: the set's calibration (#483, lss_core.gid.set_distance) took
# 12-20 s here and 35-40 s on CI, once in each process, and these tests check the window, not the distance
# (tests/test_gid_defaults_483.py and the rest of gidder's check that). Nightly (slow): every test again at the
# distance as it ships, calibrated from the set.
_DISTANCE = ['header']


@pytest.fixture(autouse=True, params=[pytest.param('header', id='header'),
                                      pytest.param('calibrate', id='calibrated', marks=pytest.mark.slow)])
def gid_distance(request):
    _DISTANCE[0] = request.param
    yield request.param
    _DISTANCE[0] = 'header'


@pytest.fixture
def kept_patches(monkeypatch, gid_distance):
    """#439: in quick, the NX patch and its regridding made once in each process (tests/gidkeep.py: handed out as
    deep copies, made by the first test to ask), True. Nightly (slow, the calibrated distance) every test patches
    and regrids for itself, as before: False."""
    if gid_distance != 'header':
        return False
    gidkeep.keep(monkeypatch)
    return True


def _select(w, qapp, tmp_path):
    import dataclasses
    w.prefs['auto_save'] = False
    w.openSpecFile(fname=NX)
    w.directory = str(tmp_path)
    w.gidParams = dataclasses.replace(w.gidParams, distance=_DISTANCE[0])     # before the selection starts the job
    qapp.processEvents()
    sweep._select_scans(w, qapp, [w.scanRow(11), w.scanRow(12)])      # Select All: every frame
    w.flushPendingSelection()
    qapp.processEvents()


def _patched(w, qapp, tmp_path, size=None):
    if size:
        w.resize(*size)                    # a window as on a screen: the canvas of a hidden one is 356 px tall
        w.show()
        qapp.processEvents()
    _select(w, qapp, tmp_path)
    w.gidJob.wait(120)
    w.gidPatchPushButton.click()
    for _ in range(4):
        qapp.processEvents()
    return w.pilGid


def test_the_patch_is_made_in_the_background_and_shown_at_once(window, qapp, recorder, tmp_path, monkeypatch,
                                                              gid_distance, kept_patches):
    w = window
    _select(w, qapp, tmp_path)
    job = w.gidJob
    assert job is not None and job.key == w.gidPatchKey(w.selectedPilFramesNums, w.gidEffectiveParams())
    assert job.wait(120) and job.error is None and job.levels_done == (2, 2)
    calls = []
    real_patch, real_products = gidmod.pinhole_patch, gidmod.products
    monkeypatch.setattr(gidmod, 'pinhole_patch', lambda *a, **k: (calls.append('patch'), real_patch(*a, **k))[1])
    monkeypatch.setattr(gidmod, 'products', lambda *a, **k: (calls.append(a[4]), real_products(*a, **k))[1])
    w.gidPatchPushButton.click()
    qapp.processEvents()
    assert w.ui.pilStack.currentWidget() is w.ui.pilGidPage           # the map's page is the one shown (#465)
    assert 'patch' not in calls and 'Q' not in calls                  # nothing patched nor regridded again
    shown = w.pilGid.panel.state()['frames'][0]['data']
    assert w.pilGIDshow and w.gidPinholeMap and shown is not None and np.array_equal(shown, w.Zdata, equal_nan=True)
    X, Y, D, E = gidmod.map_arrays(job.result['patch'])               # the job's map, taken as it is
    assert np.array_equal(D, w.pilGIDData, equal_nan=True) and np.array_equal(E, w.pilGIDDataErr, equal_nan=True)
    # the same map as patched here, bit for bit (#439: in quick the kept patch, a copy made once in the process;
    # nightly a second NX patch, at the calibrated distance)
    patch, levels, info, joins = real_patch(w.gidFrames(), w.gidEffectiveParams())
    X, Y, D, E = gidmod.map_arrays(patch)
    assert np.array_equal(D, w.pilGIDData, equal_nan=True) and np.array_equal(E, w.pilGIDDataErr, equal_nan=True)
    assert w.gidJoinInfo['distance']['source'] == {'header': 'header', 'calibrate': 'calibrated'}[gid_distance]
    assert recorder.exceptions == []


def test_pressed_while_patching_it_shows_how_far_and_then_the_map(window, qapp, recorder, tmp_path, monkeypatch,
                                                                  kept_patches):
    """#439: in quick the job's patch is the kept one, held until the wait label says how far (so the job still
    runs when GID Patch is pressed); nightly (slow) the patch as it ships, running for as long as it takes."""
    import threading
    w = window
    shown_wait = threading.Event()
    if kept_patches:
        kept = gidmod.pinhole_patch

        def held(*a, **k):
            if threading.current_thread() is not threading.main_thread():
                shown_wait.wait(120)                  # the background job: running until the wait label says how far
            return kept(*a, **k)
        monkeypatch.setattr(gidmod, 'pinhole_patch', held)
    _select(w, qapp, tmp_path)
    job = w.gidJob
    seen, pages = [], []
    lab = w.ui.pilWaitLabel
    real_set = lab.setText

    def set_text(t):
        if t:
            seen.append(t)
            pages.append(w.ui.pilStack.currentWidget())       # the page shown while it says how far (#465)
            shown_wait.set()
        return real_set(t)
    monkeypatch.setattr(lab, 'setText', set_text)
    assert not job.done                                                # pressed before the job ends
    w.gidPatchPushButton.click()
    qapp.processEvents()
    assert job.done and seen and all('in the background' in t for t in seen)
    assert all(page is lab for page in pages)                          # what the user sees: the wait label's page
    assert w.ui.pilStack.currentWidget() is w.ui.pilGidPage            # and then the map's page
    shown = w.pilGid.panel.state()['frames'][0]['data']
    assert w.pilGIDshow and w.gidPinholeMap and shown is not None     # then the map, as GID Patch returns
    assert recorder.exceptions == []


def _edges(V):
    """(the map's plot area, the Qxy profile's axes, the Qz profile's axes), each (left, top, right, bottom) in
    screen pixels: the map's ViewBox through its scene and view, each profile's axes from its matplotlib extent
    and its canvas's place on screen."""
    from PyQt5.QtCore import QPoint
    view = V.panel.glw
    r = view.viewportTransform().mapRect(V.panel.viewbox(0).sceneBoundingRect())
    o = view.viewport().mapToGlobal(QPoint(0, 0))
    out = [(o.x() + r.left(), o.y() + r.top(), o.x() + r.right(), o.y() + r.bottom())]
    for c in (V.qxy, V.qz):
        e = c.ax.get_window_extent()
        H = c.figure.bbox.height
        d = c.devicePixelRatioF()
        g = c.mapToGlobal(QPoint(0, 0))
        out.append((g.x() + e.x0 / d, g.y() + (H - e.y1) / d, g.x() + e.x1 / d, g.y() + (H - e.y0) / d))
    return out


SEARCH_PX = 15          # how far from where the code put an edge its pixels are looked for


def _nearest(mask, at, s):
    """The index within ``s`` of ``at`` where ``mask`` holds that is nearest to ``at`` (of two as near, the lower),
    or None. The nearest, not the outermost:
    on a short panel with large fonts the strokes of a tick label beside a spine are dark over the whole height
    looked at too (MEASURED 2026-12-08, 16 pt at 760 x 430: a '1' 20 px left of the Qxy profile's left spine)."""
    lo, hi = max(at - s, 0), min(at + s, len(mask))
    k = lo + np.nonzero(mask[lo:hi])[0]
    if not len(k):
        return None
    return int(k[np.argmin(np.abs(k - at))])


def _settled(V, qapp, seconds=10.0):
    """Events handled until the view has settled: none of its timers running (the registration, the limits, the
    settling of a move, the draw after a registration) and no profile's draw asked for and not yet done, twice in
    a row 20 ms apart. A fixed number of turns of the event loop was not enough where the axes carry drawn text
    (CI's Linux, 2026-12-08): each change of a tick label's width takes a layout pass, a registration and a draw.
    AssertionError naming what still waits after ``seconds`` (a registration that never converges)."""
    import time
    from PyQt5.QtTest import QTest

    def waiting():
        out = [n for n in ('_timer', '_limits', '_settle', '_paint') if getattr(V, n).isActive()]
        return out + [c.objectName() + ' draw' for c in V.canvases()
                      if getattr(c, '_draw_pending', False) or getattr(c, '_lss_draw_waiting', False)]
    end = time.monotonic() + seconds
    quiet = 0
    while quiet < 2:
        qapp.processEvents()
        left = waiting()
        quiet = quiet + 1 if not left else 0
        if left and time.monotonic() > end:
            raise AssertionError('the GID view did not settle in %g s: still waiting: %s' % (seconds, left))
        QTest.qWait(20 if not left else 5)
    qapp.processEvents()


def _pixel_edges(V):
    """The same edges read from the pixels of a grab of the page, in the page's pixels: the map image's left,
    right, top and bottom (the columns coloured over the whole height of the map's plot area, the rows coloured
    over its whole width), the Qxy profile's left and right spines (the columns dark over the whole height of its
    axes) and the Qz profile's top and bottom spines (the rows dark over its whole width). Each is looked for
    within SEARCH_PX of where the code placed it, so the other panels' lines (and the tick labels and titles, which
    cover only part of a row or column) are not taken for it.

    AssertionError when an edge is not found, saying which, where it was looked for and the best coverage there
    (so a renderer that draws otherwise says how), with the sizes and the state of the canvases."""
    from PyQt5.QtCore import QPoint
    import matplotlib
    import panelpix
    spines = {k: matplotlib.rcParams[k] for k in matplotlib.rcParams if k.startswith('axes.spines.')}
    assert spines == {k: matplotlib.rcParamsDefault[k] for k in spines}, \
        'matplotlib settings leaked into this test (the spines are not matplotlib\'s defaults): %s' % spines
    q = V.grab().toImage()
    a = panelpix._rgb(q).astype(int)
    d = q.devicePixelRatio()
    m, h, v = _edges(V)
    o = V.mapToGlobal(QPoint(0, 0))
    px = lambda e: [int(round((e[0] - o.x()) * d)), int(round((e[1] - o.y()) * d)),
                    int(round((e[2] - o.x()) * d)), int(round((e[3] - o.y()) * d))]
    m, h, v = px(m), px(h), px(v)
    s, inset = int(SEARCH_PX * d), int(6 * d)
    coloured = (a.max(axis=2) - a.min(axis=2)) > 30
    dark = a.max(axis=2) < 90

    def cover(mask, lo, hi, axis):
        """The fraction of each column (axis 0) or row (axis 1) of ``mask`` that holds over [lo, hi)."""
        lo, hi = max(lo, 0), min(hi, mask.shape[axis])
        if hi - lo < 1:
            return np.zeros(mask.shape[1 - axis])
        return (mask[lo:hi] if axis == 0 else mask[:, lo:hi]).mean(axis=axis)
    cols_c = cover(coloured, m[1] + inset, m[3] - inset, 0)
    rows_c = cover(coloured, m[0] + inset, m[2] - inset, 1)
    spx_c = cover(dark, h[1] + inset, h[3] - inset, 0)
    spy_c = cover(dark, v[0] + inset, v[2] - inset, 1)
    cols, rows, spines_x, spines_y = cols_c > 0.98, rows_c > 0.98, spx_c > 0.98, spy_c > 0.98
    # the map's image: the coloured run from well inside it outwards (the colour bar beside it is coloured too)
    starts = [(cols, cols_c, m[0] + s, -1), (rows, rows_c, m[1] + s, -1), (cols, cols_c, m[2] - s, 1),
              (rows, rows_c, m[3] - s, 1)]
    image = [_run(k, i, step) for k, _, i, step in starts]
    # the spines: the dark line nearest to where each edge was placed
    near = [(spines_x, spx_c, h[0]), (spines_x, spx_c, h[2]), (spines_y, spy_c, v[1]), (spines_y, spy_c, v[3])]
    found = [_nearest(k, e, s) for k, _, e in near]
    problems = []
    names = ('left', 'top', 'right', 'bottom')
    for k, (got, (_, c, i, _step)) in enumerate(zip(image, starts)):
        if got is None:
            what = 'column' if k % 2 == 0 else 'row'
            problems.append('the map image\'s %s edge: the %s %d px inside it (at %d) is coloured over %.3f of the '
                            'map\'s %s, not 0.98' % (names[k], what, s, i, c[i] if 0 <= i < len(c) else float('nan'),
                                                     'height' if k % 2 == 0 else 'width'))
    for k, (got, (_, c, e)) in enumerate(zip(found, near)):
        if got is None:
            lo, hi = max(e - s, 0), min(e + s, len(c))
            best = (lo + int(np.argmax(c[lo:hi])), float(np.max(c[lo:hi]))) if hi > lo else (e, float('nan'))
            what = ('the Qxy profile\'s left spine', 'the Qxy profile\'s right spine', 'the Qz profile\'s top spine',
                    'the Qz profile\'s bottom spine')[k]
            problems.append('%s: no %s within %d px of %d is dark (max < 90) over 0.98 of the axes (the darkest: '
                            '%.3f at %d)' % (what, 'column' if k < 2 else 'row', s, e, best[1], best[0]))
    if problems:
        state = ['page %dx%d px, grab %dx%d at DPR %g' % (V.width(), V.height(), q.width(), q.height(), d),
                 'the map\'s plot area (l, t, r, b) %s, the Qxy profile\'s axes %s, the Qz profile\'s %s' % (m, h, v)]
        state += ['%s: visible %s, draw waiting %s, draw pending %s' % (
            c.objectName(), c.isVisible(), getattr(c, '_lss_draw_waiting', None), getattr(c, '_draw_pending', None))
            for c in V.canvases()]
        raise AssertionError('registration not seen in the pixels drawn:\n  ' + '\n  '.join(problems + state))
    # where each edge lies: the image's outer boundary (its last pixel's far side on the right and at the
    # bottom), a spine's centre. At an edge that falls on half a pixel each rasteriser rounds its own way: up to a
    # pixel and a half apart for a true edge in the same place (MEASURED: the image's last column 2962, the
    # spine's 2964, both edges at 2963.5)
    ml, mt, mr, mb = image[0], image[1], image[2] + 1, image[3] + 1
    hl, hr, vt, vb = [f + 0.5 for f in found]
    return dict(map=(ml / d, mt / d, mr / d, mb / d), qxy=(hl / d, hr / d), qz=(vt / d, vb / d))


def _run(mask, start, step):
    """The last index of the run of ``mask`` that holds from ``start`` on, going by ``step``; None if it does not
    hold at ``start``."""
    if not 0 <= start < len(mask) or not mask[start]:
        return None
    i = start
    while 0 <= i + step < len(mask) and mask[i + step]:
        i += step
    return i


def _registered(V, qapp):
    """The profiles on the map, once the view has settled (``_settled``): the Qxy profile's axes across the map's
    plot area, the Qz profile's axes from its top to its bottom, within 2 px, and their limits on the shared axis
    the map's view range; the cuts on the map's Qxy range; the same edges in the pixels drawn."""
    _settled(V, qapp)
    m, h, v = _edges(V)
    assert abs(h[0] - m[0]) < 2 and abs(h[2] - m[2]) < 2, (m, h)        # the same width, on the screen too
    assert abs(v[1] - m[1]) < 2 and abs(v[3] - m[3]) < 2, (m, v)        # the same height
    (x0, x1), (y0, y1) = V.panel.view_range(0)
    assert V.qxy.ax.get_xlim() == pytest.approx((x0, x1))              # registered: one Qxy axis
    assert V.cuts.ax.get_xlim() == pytest.approx((x0, x1))
    assert V.qz.ax.get_ylim() == pytest.approx((y0, y1))               # one Qz axis
    from views import gid_result
    for c in V.canvases():                     # no profile collapsed on a side its labels decide (CI red, 2026-12-08)
        e = c.ax.get_window_extent()
        d = c.devicePixelRatioF()
        assert e.width / d >= gid_result.MIN_AXES_PX - 1 and e.height / d >= gid_result.MIN_AXES_PX - 1, \
            (c.objectName(), e.bounds, c.width(), c.height())
    px = _pixel_edges(V)                       # and on the pixels drawn (AssertionError saying which edge is missing)
    (ml, mt, mr, mb), (hl, hr), (vt, vb) = px['map'], px['qxy'], px['qz']
    assert abs(hl - ml) <= 2 and abs(hr - mr) <= 2, px
    assert abs(vt - mt) <= 2 and abs(vb - mb) <= 2, px


def _clear(V):
    """No profile's labels cut off by its canvas (so none over another panel), none over another's, and the
    titles inside the panels."""
    boxes = []
    for c in V.canvases():
        c.draw()
        r = c.get_renderer()
        b = c.ax.get_tightbbox(r)
        W, H = c.figure.bbox.width, c.figure.bbox.height
        assert b.x0 >= -1 and b.y0 >= -1 and b.x1 <= W + 1 and b.y1 <= H + 1, (c.objectName(), b, W, H)
        g = c.mapTo(V, c.rect().topLeft())
        d = c.devicePixelRatioF()
        boxes.append((g.x() + b.x0 / d, g.y() + (H - b.y1) / d, g.x() + b.x1 / d, g.y() + (H - b.y0) / d))
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            ov = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
            assert ov[0] <= 2 or ov[1] <= 2
    assert all(not c.ax.get_title() for c in V.canvases())             # titles inside
    assert all(any(t.get_text().startswith(('Integrated', '$Q_z$', r'$\beta$')) for t in c.ax.texts)
               for c in V.canvases())


def test_the_patched_map_fills_the_view_registered_and_clear(window, qapp, recorder, tmp_path, kept_patches):
    w = window
    V = _patched(w, qapp, tmp_path, size=(1700, 1050))
    assert w.ui.pilStack.currentWidget() is V                          # the map's page, sized by the stack (#465)
    m, _, _ = _edges(V)
    assert m[2] - m[0] > 0.5 * V.width()                               # a third of the width before (#303)
    _registered(V, qapp)
    _clear(V)
    t = V.panel.state()['title']
    assert t.startswith(os.path.basename(NX)) and '/' not in t and '\\' not in t   # the file's name, not its path
    w.resize(1400, 900)                                                # after a resize
    _registered(V, qapp)
    _clear(V)
    x0, x1, y0, y1 = V.panel.state()['frames'][0]['extent']             # after a zoom (a box drawn)
    V.panel.user_zoom(((x0 + 0.2 * (x1 - x0), x0 + 0.55 * (x1 - x0)), (y0 + 0.3 * (y1 - y0), y0 + 0.7 * (y1 - y0))))
    _registered(V, qapp)
    assert V.qxy.ax.get_xlim()[1] < x1 - 0.4 * (x1 - x0)               # the profiles took the zoom
    _clear(V)
    assert recorder.exceptions == []


def test_a_live_update_keeps_the_zoom_and_the_limits_follow_the_map(window, qapp, recorder, tmp_path, kept_patches):
    w = window
    V = _patched(w, qapp, tmp_path, size=(1600, 1000))
    P = V.panel
    x0, x1, y0, y1 = P.state()['frames'][0]['extent']
    box = ((x0 + 0.25 * (x1 - x0), x0 + 0.5 * (x1 - x0)), (y0 + 0.2 * (y1 - y0), y0 + 0.6 * (y1 - y0)))
    P.user_zoom(box)
    zoomed = P.view_range(0)
    w.pilGIDData = w.pilGIDData * 2.0                                  # a live update: the same map, twice as bright
    w.gidShowMap()
    qapp.processEvents()
    assert np.ravel(P.view_range(0)) == pytest.approx(np.ravel(zoomed))                    # the zoom kept
    assert w.ui.pilStack.currentWidget() is V
    assert float(w.ui.pilMaxLineEdit.text()) == pytest.approx(np.nanmax(w.pilGIDData))   # the limits follow it
    log = w.ui.pilLogIntCheckBox.checkState() != 0
    vmin, vmax = display.safe_limits(float(w.ui.pilMinLineEdit.text()), float(w.ui.pilMaxLineEdit.text()), log)
    assert (P.scale()['vmin'], P.scale()['vmax']) == pytest.approx((vmin, vmax))
    assert np.array_equal(P.state()['frames'][0]['data'], w.Zdata, equal_nan=True)
    _registered(V, qapp)
    w.ui.pilAxesComboBox.setCurrentIndex(w.ui.pilAxesComboBox.findText('Angles'))   # another extent: the whole map
    qapp.processEvents()
    a0, a1, b0, b1 = P.state()['frames'][0]['extent']
    assert (a0, a1, b0, b1) != pytest.approx((x0, x1, y0, y1))
    assert np.ravel(P.view_range(0)) == pytest.approx([min(a0, a1), max(a0, a1), min(b0, b1), max(b0, b1)])
    _registered(V, qapp)
    assert recorder.exceptions == []


def test_fit_all_home_and_the_readout_on_the_gid_map(window, qapp, recorder, tmp_path, kept_patches):
    w = window
    V = _patched(w, qapp, tmp_path, size=(1600, 1000))
    P = V.panel
    x0, x1, y0, y1 = P.state()['frames'][0]['extent']
    for button in (w.ui.pilFitAllPushButton, w.ui.pilHomePushButton):
        P.user_zoom(((x0 + 0.3 * (x1 - x0), x0 + 0.6 * (x1 - x0)), (y0 + 0.3 * (y1 - y0), y0 + 0.6 * (y1 - y0))))
        button.click()
        assert np.ravel(P.view_range(0)) == pytest.approx([x0, x1, y0, y1])
        _registered(V, qapp)
    assert w.pilDisplay.get('zoom') is None                            # the frames' zoom is not the map's
    x, y = x0 + 0.5 * (x1 - x0), y0 + 0.5 * (y1 - y0)
    value = P.value_at(0, x, y)
    assert value is not None
    P.cursor.emit(0, x, y, value)
    assert w.ui.pilCursorLabel.text() == w.xyzformat % (x, y, value)
    P.cursor.emit(-1, float('nan'), float('nan'), None)
    assert w.ui.pilCursorLabel.text() == ''
    assert recorder.exceptions == []


def test_a_negative_min_with_log_int_draws_the_map(window, qapp, recorder, tmp_path, kept_patches):
    """A typed Min the scale cannot take (here negative, with Log Int) is made drawable (display.safe_limits), as
    on the frames: before, the map was blank."""
    w = window
    V = _patched(w, qapp, tmp_path)
    w.ui.pilLogIntCheckBox.setChecked(True)
    qapp.processEvents()
    w.ui.pilMinLineEdit.setText('-5')
    w.ui.pilMinLineEdit.returnPressed.emit()
    qapp.processEvents()
    sc = V.panel.scale()
    assert sc['log'] and 0 < sc['vmin'] < sc['vmax']
    assert (sc['vmin'], sc['vmax']) == pytest.approx(display.safe_limits(-5.0, float(w.ui.pilMaxLineEdit.text()), True))
    colours = V.panel.colours(0).reshape(-1, 3)
    assert len(np.unique(colours, axis=0)) > 10                        # a map, not one colour
    assert recorder.exceptions == []


def test_save_image_writes_the_map_and_its_profiles_in_one_figure(window, qapp, recorder, tmp_path, monkeypatch,
                                                                  kept_patches):
    from views import gid_result
    w = window
    V = _patched(w, qapp, tmp_path, size=(1600, 1000))
    P = V.panel
    x0, x1, y0, y1 = P.state()['frames'][0]['extent']
    P.user_zoom(((x0 + 0.2 * (x1 - x0), x0 + 0.7 * (x1 - x0)), (y0 + 0.1 * (y1 - y0), y0 + 0.8 * (y1 - y0))))
    made = []
    real = gid_result.figure_for
    monkeypatch.setattr(gid_result, 'figure_for', lambda st, *a, **k: (made.append(real(st, *a, **k)), made[-1])[1])
    recorder.save_name = str(tmp_path / 'gid.png')
    w.ui.pilSaveImagePushButton.click()
    assert (tmp_path / 'gid.png').stat().st_size > 1000
    assert len(made) == 1
    fig = made[0]
    ax = [a for a in fig.axes if a.images][0]                          # the map, then its bar and three profiles
    assert len(fig.axes) == 5
    drawn = np.ma.filled(np.ma.masked_invalid(ax.images[0].get_array()).astype(float), np.nan)
    assert np.array_equal(drawn, np.where(np.isfinite(P.state()['frames'][0]['data']), P.state()['frames'][0]['data'],
                                          np.nan), equal_nan=True)
    (vx0, vx1), (vy0, vy1) = P.view_range(0)
    assert ax.get_xlim() == pytest.approx((vx0, vx1)) and ax.get_ylim() == pytest.approx((vy0, vy1))
    profiles = [a for a in fig.axes if a.lines]
    assert len(profiles) == 3
    shares_x = [a for a in profiles if a.get_shared_x_axes().joined(ax, a)]
    shares_y = [a for a in profiles if a.get_shared_y_axes().joined(ax, a)]
    assert len(shares_x) == 1 and len(shares_y) == 1                    # registered: one Qxy axis, one Qz axis
    cuts = [a for a in profiles if a not in shares_x + shares_y][0]
    assert cuts.get_xlim() == pytest.approx((vx0, vx1))
    assert not ax.get_xlabel() and ax.get_ylabel() == V.state()['labels']['y']
    assert fig._suptitle.get_text() == P.state()['title']
    assert recorder.exceptions == []


def _export(w, path):
    """Export GID's files for the stem ``path``: {suffix: their text}."""
    import glob
    w.saveGIDData()
    return {os.path.basename(f)[len(os.path.basename(path)):]: open(f).read() for f in sorted(glob.glob(path + '_*'))}


def _refuse(monkeypatch, seen=None):
    """lss_core.gid.products refusing every map (as for a map whose rows share no Qxy range), and the map arrays
    of a patch kept in ``seen``."""
    def refuse(*a, **k):
        raise gidmod.GIDError('no Qxy range is shared by every row')
    monkeypatch.setattr(gidmod, 'products', refuse)
    if seen is not None:
        real = gidmod.map_arrays
        monkeypatch.setattr(gidmod, 'map_arrays', lambda *a, **k: (seen.append(real(*a, **k)), seen[-1])[1])


def test_a_refused_re_patch_leaves_the_last_good_map_shown_saved_and_exported(window, qapp, recorder, tmp_path,
                                                                             monkeypatch, kept_patches):
    """Review I1 (#465 plan 2): a GID map is shown, GID Patch is pressed again with other settings and the new map
    is refused (gid.products, in Q). The window held the refused map's arrays and limits while the old map stayed
    on screen. Now the last good map is put back whole: the screen, the Min/Max boxes, the colour scale, Save
    image and Export GID all show and write it, and the message says the new patch was refused and the previous
    map stays shown."""
    import dataclasses
    from views import gid_result
    w = window
    V = _patched(w, qapp, tmp_path, size=(1600, 1000))
    P = V.panel
    assert w.ui.pilStack.currentWidget() is V and w.pilGIDshow
    good = w.pilGIDData.copy()
    zdata = np.array(w.Zdata)
    texts = (w.ui.pilMinLineEdit.text(), w.ui.pilMaxLineEdit.text())
    scale = P.scale()
    recorder.save_name = str(tmp_path / 'before')
    exported = _export(w, str(tmp_path / 'before'))
    assert exported and all(exported.values())
    seen = []
    _refuse(monkeypatch, seen)
    w.gidParams = dataclasses.replace(w.gidParams, row_min=40)          # another map: patched here, not the job's
    n = len(recorder.messages)
    w.gidPatchPushButton.click()
    for _ in range(4):
        qapp.processEvents()
    assert seen and not np.array_equal(seen[-1][2], good, equal_nan=True)  # the refused map was another one
    said = recorder.messages[n:]
    assert any('the new patch was refused' in m and 'no Qxy range common to its rows' in m
               and 'The previous map stays shown.' in m for m in said), said
    # the map held is the map shown
    assert w.pilGIDshow == 1 and w.ui.pilStack.currentWidget() is V
    assert np.array_equal(w.pilGIDData, good, equal_nan=True)
    assert np.array_equal(w.Zdata, zdata, equal_nan=True)
    assert np.array_equal(P.state()['frames'][0]['data'], zdata, equal_nan=True)
    assert (w.ui.pilMinLineEdit.text(), w.ui.pilMaxLineEdit.text()) == texts
    assert (P.scale()['vmin'], P.scale()['vmax']) == pytest.approx((scale['vmin'], scale['vmax']))
    log = w.ui.pilLogIntCheckBox.checkState() != 0
    assert (P.scale()['vmin'], P.scale()['vmax']) == pytest.approx(display.safe_limits(float(texts[0]),
                                                                                       float(texts[1]), log))
    # Save image writes it
    made = []
    real = gid_result.figure_for
    monkeypatch.setattr(gid_result, 'figure_for', lambda st, *a, **k: (made.append(real(st, *a, **k)), made[-1])[1])
    recorder.save_name = str(tmp_path / 'gid.png')
    w.ui.pilSaveImagePushButton.click()
    assert len(made) == 1 and (tmp_path / 'gid.png').stat().st_size > 1000
    ax = [a for a in made[0].axes if a.images][0]
    drawn = np.ma.filled(np.ma.masked_invalid(ax.images[0].get_array()).astype(float), np.nan)
    assert np.array_equal(drawn, np.where(np.isfinite(zdata), zdata, np.nan), equal_nan=True)
    # and Export GID the same files as before the refused patch (gid.products still refuses: the kept regridding)
    recorder.save_name = str(tmp_path / 'after')
    assert _export(w, str(tmp_path / 'after')) == exported
    _registered(V, qapp)
    assert recorder.exceptions == []


def test_a_refused_first_patch_clears_the_gid_view_and_leaves_no_map(window, qapp, recorder, tmp_path, monkeypatch,
                                                                     kept_patches):
    """Review I1, with no map before: the GID view is cleared with the reason, the frames stay shown with their
    Min/Max, and Save image and Export GID have no GID map to write."""
    from views import gid_result
    w = window
    w.prefs['gid_background_patch'] = False             # patched in the window
    _select(w, qapp, tmp_path)
    texts = (w.ui.pilMinLineEdit.text(), w.ui.pilMaxLineEdit.text())
    _refuse(monkeypatch)
    n = len(recorder.messages)
    w.gidPatchPushButton.click()
    for _ in range(4):
        qapp.processEvents()
    said = recorder.messages[n:]
    assert any('the new patch was refused' in m and 'no Qxy range common to its rows' in m for m in said), said
    assert not any('previous map' in m for m in said)
    assert w.pilGIDshow == 0 and w.ui.pilStack.currentWidget() is w.ui.pilFramesPanel
    assert getattr(w, 'pilGIDData', None) is None
    V = w.pilGid
    st = V.panel.state()
    assert st['frames'][0]['data'] is None and 'no Qxy range common to its rows' in st['message']
    assert V.state()['v'] is None and not any(c.ax.lines for c in V.canvases())
    assert (w.ui.pilMinLineEdit.text(), w.ui.pilMaxLineEdit.text()) == texts
    made = []
    monkeypatch.setattr(gid_result, 'figure_for', lambda *a, **k: made.append(a))
    recorder.save_name = str(tmp_path / 'frames.png')
    w.ui.pilSaveImagePushButton.click()                 # the frames shown: they are saved, not a GID figure
    assert made == [] and (tmp_path / 'frames.png').exists()
    n = len(recorder.messages)
    recorder.save_name = str(tmp_path / 'export')
    w.saveGIDData()
    assert any('Make a GID map first' in m for m in recorder.messages[n:])
    assert not [f for f in os.listdir(tmp_path) if f.startswith('export')]
    assert recorder.exceptions == []


@pytest.mark.parametrize('before', [pytest.param('frames', id='frames'),
                                    pytest.param('gisaxs', id='gisaxs', marks=pytest.mark.slow)])
def test_a_refusal_after_the_wait_turns_back_from_the_wait_label(window, qapp, recorder, tmp_path, monkeypatch,
                                                                 kept_patches, before):
    """Review M2: GID Patch pressed while its background job runs shows the wait label; when the patch is then
    refused, the page shown before comes back, not the "patching in the background" text. #439: the frames' page in
    quick; GISAXS nightly (slow), since the summed GISAXS of NX 11 + 12 is regridded to Q in the window's thread
    (scipy's griddata), 12 s here and more on CI."""
    import threading
    w = window
    waiting = threading.Event()

    def slow_refusal(*a, **k):
        if threading.current_thread() is not threading.main_thread():
            waiting.wait(120)                           # the background job: running until the wait label is shown
        raise gidmod.GIDError('no Qxy range is shared by every row')
    monkeypatch.setattr(gidmod, 'products', slow_refusal)
    _select(w, qapp, tmp_path)
    job = w.gidJob
    assert job is not None and not job.done
    page, shown = w.ui.pilFramesPanel, (0, 0)
    if before == 'gisaxs':
        w.ui.gixSumCheckBox.setChecked(True)
        w.showPilGISAXS()
        qapp.processEvents()
        page, shown = w.ui.pilGisaxsPanel, (0, 1)
    assert not job.done
    assert (w.pilGIDshow, w.pilGISAXSshow) == shown and w.ui.pilStack.currentWidget() is page
    pages = []
    real_show = w.pilShowPage
    monkeypatch.setattr(w, 'pilShowPage', lambda p: (pages.append(p), real_show(p),
                                                     p is w.ui.pilWaitLabel and waiting.set())[1])
    w.gidPatchPushButton.click()
    qapp.processEvents()
    assert w.ui.pilWaitLabel in pages                   # it waited
    assert (w.pilGIDshow, w.pilGISAXSshow) == shown
    assert w.ui.pilStack.currentWidget() is page
    assert any('the new patch was refused' in m for m in recorder.messages)
    assert recorder.exceptions == []


def test_pixels_or_mm_with_the_gid_map_shown_keep_its_page_and_profiles(window, qapp, recorder, tmp_path, kept_patches):
    """Review M1: the Axes box set to Pixels (or mm) while the GID map is shown did nothing (the Q map stayed,
    labelled in Q). As before #465 plan 2: the GID page stays, its profiles as they were beside an empty map that
    says why; back in Q the whole map is shown again, registered."""
    w = window
    V = _patched(w, qapp, tmp_path, size=(1600, 1000))
    lines = [len(c.ax.lines) for c in V.canvases()]
    w.ui.pilAxesComboBox.setCurrentIndex(w.ui.pilAxesComboBox.findText('Pixels'))
    qapp.processEvents()
    assert w.pilGIDshow == 1 and w.ui.pilStack.currentWidget() is V
    st = V.panel.state()
    assert st['frames'][0]['data'] is None and 'Angles or Q' in st['message']
    assert [len(c.ax.lines) for c in V.canvases()] == lines and all(lines)
    w.ui.pilAxesComboBox.setCurrentIndex(w.ui.pilAxesComboBox.findText('Q'))
    qapp.processEvents()
    st = V.panel.state()
    assert not st['message'] and np.array_equal(st['frames'][0]['data'], w.Zdata, equal_nan=True)
    x0, x1, y0, y1 = st['frames'][0]['extent']
    assert np.ravel(V.panel.view_range(0)) == pytest.approx([x0, x1, y0, y1])
    _registered(V, qapp)
    assert recorder.exceptions == []


def test_a_change_of_the_map_alone_leaves_the_profiles_drawn(window, qapp, recorder, tmp_path, monkeypatch,
                                                             kept_patches):
    """Review M3: the colour map, Min/Max or the interpolation change only the map: the profiles are not cleared
    and drawn again. A live update draws each profile once (not again for the panel's layout pass), and a change
    of plot options still draws them afresh, so that "as drawn" undoes a style."""
    import mplwidget
    from views import gid_result
    w = window
    V = _patched(w, qapp, tmp_path, size=(1600, 1000))
    for _ in range(4):
        qapp.processEvents()
    made, draws = [], {c.objectName(): 0 for c in V.canvases()}
    for name in ('draw_qz_profile', 'draw_qxy_profile', 'draw_cuts'):
        real = getattr(gid_result, name)
        monkeypatch.setattr(gid_result, name,
                            (lambda r, n: lambda *a, **k: (made.append(n), r(*a, **k))[1])(real, name))
    for c in V.canvases():
        real = c.draw
        monkeypatch.setattr(c, 'draw', (lambda r, n: lambda: (draws.__setitem__(n, draws[n] + 1), r())[1])(
            real, c.objectName()))
    cm = w.ui.pilCMapComboBox
    was = cm.currentIndex()
    cm.setCurrentIndex((was + 1) % cm.count())                             # the colour map
    qapp.processEvents()
    cm.setCurrentIndex(was)                                                 # (and back: the pixel checks need colour)
    w.ui.pilMaxLineEdit.setText('%g' % (0.5 * float(w.ui.pilMaxLineEdit.text())))
    w.ui.pilMaxLineEdit.returnPressed.emit()                                # a typed Max
    w.pilGid.set_interpolation('bicubic', None)                             # the smoothing
    for _ in range(6):
        qapp.processEvents()
    assert made == [] and set(draws.values()) == {0}, (made, draws)
    w.pilGIDData = w.pilGIDData * 2.0                                       # a live update: new profiles
    w.gidShowMap()
    for _ in range(6):
        qapp.processEvents()
    assert sorted(made) == ['draw_cuts', 'draw_qxy_profile', 'draw_qz_profile']
    assert set(draws.values()) == {1}, draws                               # once each
    _registered(V, qapp)
    # plot options: a line width set, then taken back ("as drawn"): the profiles drawn afresh each time
    del made[:]
    wide = dict(mplwidget.PLOT_OPTION_DEFAULTS, linewidth=4.0)
    w.setPlotOptions('pilatusTab', wide)
    qapp.processEvents()
    assert len(made) == 3
    V.qz.draw()
    assert V.qz.ax.lines[0].get_linewidth() == pytest.approx(4.0)
    w.setPlotOptions('pilatusTab', dict(mplwidget.PLOT_OPTION_DEFAULTS))
    qapp.processEvents()
    assert len(made) == 6
    V.qz.draw()
    from views import plot as toolkit              # as drawn: the toolkit's data-line width (it was matplotlib's 1.5)
    assert V.qz.ax.lines[0].get_linewidth() == pytest.approx(toolkit.LINE_LW)
    assert recorder.exceptions == []


def _menu(w, qapp, text):
    i = w.ui.gidComboBox.findText(text)
    w.ui.gidComboBox.setCurrentIndex(i)
    w.ui.gidComboBox.activated.emit(i)
    for _ in range(4):
        qapp.processEvents()


def _refuse_the_patch(monkeypatch, w):
    """Every new patch refused: made here (pinhole or legacy) or taken from the background job (its map then)."""
    def refuse(*a, **k):
        raise gidmod.GIDError('this patch is refused')

    def no_map():
        raise IndexError('no Qxy range common to the rows')
    monkeypatch.setattr(gidmod, 'pinhole_patch', refuse)
    monkeypatch.setattr(gidmod, 'legacy_patch', refuse)
    monkeypatch.setattr(w, 'gidFinishMap', no_map)


def test_a_refused_patch_restores_the_relax_of_the_map_shown(window, qapp, recorder, tmp_path, monkeypatch,
                                                             kept_patches):
    """Review N1 (#465 plan 2): the Relax a map was made with is recorded wherever the map is made (a live update or
    a remake too, through gidShowMap), so a refused patch puts back the Relax of the map shown, and the map drawn
    again is that map. With no map before, a refused GID Patch Relax leaves Relax as it was before the press."""
    w = window
    V = _patched(w, qapp, tmp_path)
    assert w.pilGIDshow and w.gidMapRelax == 0
    w.pilGIDRelax = 1                          # a map made by another path with Relax on (as a remake made it)
    w.gidShowMap()
    assert w.gidMapRelax == 1
    zdata = np.array(w.Zdata)
    _refuse_the_patch(monkeypatch, w)
    n = len(recorder.messages)
    w.gidPatchPushButton.click()               # GID Patch (Relax off) refused
    for _ in range(4):
        qapp.processEvents()
    assert any('the new patch was refused' in m for m in recorder.messages[n:])
    assert w.pilGIDRelax == 1 and w.gidMapRelax == 1                  # the Relax of the map shown
    assert np.array_equal(w.Zdata, zdata, equal_nan=True)
    assert np.array_equal(V.panel.state()['frames'][0]['data'], zdata, equal_nan=True)
    assert recorder.exceptions == []


def test_a_refused_relax_patch_with_no_map_before_leaves_relax_off(window, qapp, recorder, tmp_path, monkeypatch):
    """Review N1, with no map before: Relax was off before the press, and stays off after the refusal."""
    w = window
    w.prefs['gid_background_patch'] = False
    _select(w, qapp, tmp_path)
    assert not getattr(w, 'pilGIDRelax', 0)
    _refuse_the_patch(monkeypatch, w)
    _menu(w, qapp, 'GID Patch Relax')
    assert any('the new patch was refused' in m for m in recorder.messages)
    assert w.pilGIDshow == 0 and not w.pilGIDRelax
    assert recorder.exceptions == []


def test_a_patch_refused_for_its_frames_says_so_once_and_draws_nothing_again(window, qapp, recorder, tmp_path,
                                                                             monkeypatch, kept_patches):
    """Review N2: frames without GID levels (gidFrames' ValueError) are refused before anything is overwritten: the
    map shown stays as it is drawn (not drawn again), and the user is told once, by GID Patch's own message."""
    w = window
    V = _patched(w, qapp, tmp_path)
    zdata = np.array(w.Zdata)
    levels, log = list(w.gidLevels), list(w.gidJoinLog)
    drawn = []
    real_plot = w.pilGIDPlot
    monkeypatch.setattr(w, 'pilGIDPlot', lambda: (drawn.append(1), real_plot())[1])

    def no_levels():
        raise ValueError('no GID levels in these frames')
    monkeypatch.setattr(w, 'gidFrames', no_levels)
    n = len(recorder.messages)
    w.gidPatchPushButton.click()
    for _ in range(4):
        qapp.processEvents()
    said = recorder.messages[n:]
    assert len(said) == 1 and 'hold no GID levels' in said[0], said
    assert drawn == []
    assert w.pilGIDshow == 1 and w.ui.pilStack.currentWidget() is V
    assert np.array_equal(V.panel.state()['frames'][0]['data'], zdata, equal_nan=True)
    assert (w.gidLevels, w.gidJoinLog) == (levels, log)                # what the press emptied, put back
    assert recorder.exceptions == []


def test_a_refused_legacy_patch_puts_the_absorber_factor_back(loaded, qapp, dataset, recorder, monkeypatch):
    """Review N3: the legacy patch sets the window's absorber factor from the Absorber field before it patches; a
    refusal puts the factor back as it was, with the rest of the map's state."""
    import dataclasses
    w = loaded
    sweep.state_pilatus_one_frame(w, qapp, dataset)
    w.seriesWhere = {}
    w.updateToolAvailability()
    w.gidParams = dataclasses.replace(w.gidParams, pinhole=False)
    w.ui.pilAxesComboBox.setCurrentIndex(w.ui.pilAxesComboBox.findText('Angles'))
    qapp.processEvents()
    w.ui.AbsFacLineEdit.blockSignals(True)
    w.ui.AbsFacLineEdit.setText('2.5')          # the field typed, not yet taken (no Enter)
    w.ui.AbsFacLineEdit.blockSignals(False)
    w.absfac = 1.2345                          # not what the Absorber field gives
    assert w.absorberModel() == 2.5
    _refuse_the_patch(monkeypatch, w)
    n = len(recorder.messages)
    w.gidPatchPushButton.click()
    qapp.processEvents()
    assert any('the new patch was refused' in m for m in recorder.messages[n:])
    assert w.absfac == 1.2345 and w.pilGIDshow == 0
    assert recorder.exceptions == []


def test_the_gid_command_records_the_whole_patch(window, qapp, recorder, tmp_path, kept_patches):
    """pilGIDPlot's command (the text the workbook keeps as the last command): a '#' inside its line once made the
    rest a comment, so it was only "GID Patch, scans=[". It now names the scans, the slit and the axes."""
    from mainwindow import listText
    w = window
    _patched(w, qapp, tmp_path)
    axes = w.ui.pilAxesComboBox.currentText()
    assert w.command == 'GID Patch, scans=[%s], sli=[%s], /%s' % (listText(np.sort(w.selectedScanNums)),
                                                                 w.ui.pilHSlitLineEdit.text(), axes)
    assert '11' in w.command and axes in ('Angles', 'Q')
    assert recorder.exceptions == []
