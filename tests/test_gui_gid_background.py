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

import sweep
from lss_core import display
from lss_core import gid as gidmod

NX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sample_data', 'NX_school',
                  '2026sep', '20260923')
pytestmark = [pytest.mark.gui, pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')]


def _select(w, qapp, tmp_path):
    w.prefs['auto_save'] = False
    w.openSpecFile(fname=NX)
    w.directory = str(tmp_path)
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


def test_the_patch_is_made_in_the_background_and_shown_at_once(window, qapp, recorder, tmp_path, monkeypatch):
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
    # the same map as patched here, bit for bit
    patch, levels, info, joins = real_patch(w.gidFrames(), w.gidEffectiveParams())
    X, Y, D, E = gidmod.map_arrays(patch)
    assert np.array_equal(D, w.pilGIDData, equal_nan=True) and np.array_equal(E, w.pilGIDDataErr, equal_nan=True)
    assert recorder.exceptions == []


def test_pressed_while_patching_it_shows_how_far_and_then_the_map(window, qapp, recorder, tmp_path, monkeypatch):
    w = window
    _select(w, qapp, tmp_path)
    job = w.gidJob
    seen, pages = [], []
    lab = w.ui.pilWaitLabel
    real_set = lab.setText

    def set_text(t):
        if t:
            seen.append(t)
            pages.append(w.ui.pilStack.currentWidget())       # the page shown while it says how far (#465)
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


def _ends(mask, lo, hi):
    """The first and last index in [lo, hi) where ``mask`` holds, or None."""
    lo, hi = max(lo, 0), min(hi, len(mask))
    k = np.nonzero(mask[lo:hi])[0]
    return (lo + k.min(), lo + k.max()) if len(k) else None


def _pixel_edges(V):
    """The same edges read from the pixels of a grab of the page, in the page's pixels: the map image's left,
    right, top and bottom (the columns coloured over the whole height of the map's plot area, the rows coloured
    over its whole width), the Qxy profile's left and right spines (the columns dark over the whole height of its
    axes) and the Qz profile's top and bottom spines (the rows dark over its whole width). Each is looked for
    within SEARCH_PX of where the code placed it, so the other panels' lines are not taken for it."""
    from PyQt5.QtCore import QPoint
    import panelpix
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
    cols = (coloured[m[1] + inset:m[3] - inset].mean(axis=0) > 0.98)
    rows = (coloured[:, m[0] + inset:m[2] - inset].mean(axis=1) > 0.98)
    spines_x = (dark[h[1] + inset:h[3] - inset].mean(axis=0) > 0.98)
    spines_y = (dark[:, v[0] + inset:v[2] - inset].mean(axis=1) > 0.98)
    # the map's image: the coloured run from well inside it outwards (the colour bar beside it is coloured too)
    image = [_run(cols, m[0] + s, -1), _run(rows, m[1] + s, -1), _run(cols, m[2] - s, 1), _run(rows, m[3] - s, 1)]
    # the spines: the outer dark line near each edge (the first of a left or top one, the last of a right or bottom)
    found = [_ends(spines_x, h[0] - s, h[0] + s), _ends(spines_x, h[2] - s, h[2] + s),
             _ends(spines_y, v[1] - s, v[1] + s), _ends(spines_y, v[3] - s, v[3] + s)]
    if any(f is None for f in image + found):
        return None
    # where each edge lies: the image's outer boundary (its last pixel's far side on the right and at the
    # bottom), a spine's centre. At an edge that falls on half a pixel each rasteriser rounds its own way: up to a
    # pixel and a half apart for a true edge in the same place (MEASURED: the image's last column 2962, the
    # spine's 2964, both edges at 2963.5)
    ml, mt, mr, mb = image[0], image[1], image[2] + 1, image[3] + 1
    hl, hr, vt, vb = [(f[0] if k % 2 == 0 else f[1]) + 0.5 for k, f in enumerate(found)]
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
    """The profiles on the map: the Qxy profile's axes across the map's plot area, the Qz profile's axes from
    its top to its bottom, within 2 px, and their limits on the shared axis the map's view range; the cuts on the
    map's Qxy range."""
    for _ in range(6):
        qapp.processEvents()
    m, h, v = _edges(V)
    assert abs(h[0] - m[0]) < 2 and abs(h[2] - m[2]) < 2, (m, h)        # the same width, on the screen too
    assert abs(v[1] - m[1]) < 2 and abs(v[3] - m[3]) < 2, (m, v)        # the same height
    (x0, x1), (y0, y1) = V.panel.view_range(0)
    assert V.qxy.ax.get_xlim() == pytest.approx((x0, x1))              # registered: one Qxy axis
    assert V.cuts.ax.get_xlim() == pytest.approx((x0, x1))
    assert V.qz.ax.get_ylim() == pytest.approx((y0, y1))               # one Qz axis
    px = _pixel_edges(V)                       # and on the pixels drawn
    assert px is not None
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


def test_the_patched_map_fills_the_view_registered_and_clear(window, qapp, recorder, tmp_path):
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


def test_a_live_update_keeps_the_zoom_and_the_limits_follow_the_map(window, qapp, recorder, tmp_path):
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


def test_fit_all_home_and_the_readout_on_the_gid_map(window, qapp, recorder, tmp_path):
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


def test_a_negative_min_with_log_int_draws_the_map(window, qapp, recorder, tmp_path):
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


def test_save_image_writes_the_map_and_its_profiles_in_one_figure(window, qapp, recorder, tmp_path, monkeypatch):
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
