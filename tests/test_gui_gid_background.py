"""#303 (the owner, 2026-11-30): "When a patchable GID scan set is selected begin computing the patch in the
background, and when the button is pressed display the results so far and if possible live update the result as
the patching is computed. In the patched GID result check all the axes labels for covering the images; use all the
screen realestate to show the patched image; try and keep all the plots registered and scaled to each other."

NX school scans 11 + 12 (public; two Qz levels, the pinhole patch)."""
import os

import numpy as np
import pytest

import sweep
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
    assert w.ui.pilStack.currentWidget() is w.ui.pilMplWidget         # the map's page is the one shown (#465)
    assert 'patch' not in calls and 'Q' not in calls                  # nothing patched nor regridded again
    assert w.pilGIDshow and w.gidPinholeMap and hasattr(w, 'gidax')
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
    real_draw = w.ui.pilMplWidget.canvas.draw

    def draw(*a):
        t = getattr(w, 'gidWaitText', None)
        if t is not None and t.figure is not None and t.get_text():
            seen.append(t.get_text())
            pages.append(w.ui.pilStack.currentWidget())       # the page shown while it says how far (#465)
        return real_draw(*a)
    monkeypatch.setattr(w.ui.pilMplWidget.canvas, 'draw', draw)
    assert not job.done                                                # pressed before the job ends
    w.gidPatchPushButton.click()
    qapp.processEvents()
    assert job.done and seen and all('in the background' in t for t in seen)
    assert all(page is w.ui.pilMplWidget for page in pages)            # what the user sees: the map's page
    assert w.pilGIDshow and w.gidPinholeMap and hasattr(w, 'gidax')   # then the map, as GID Patch returns
    assert recorder.exceptions == []


def test_the_patched_map_fills_the_canvas_registered_and_clear(window, qapp, recorder, tmp_path):
    w = window
    w.resize(1700, 1050)                   # a window as on a screen: the canvas of a hidden one is 356 px tall
    w.show()
    qapp.processEvents()
    _select(w, qapp, tmp_path)
    w.gidJob.wait(120)
    w.gidPatchPushButton.click()
    qapp.processEvents()
    assert w.ui.pilStack.currentWidget() is w.ui.pilMplWidget         # the map's page, sized by the stack (#465)
    fig = w.ui.pilMplWidget.canvas.fig
    w.ui.pilMplWidget.canvas.draw()
    W = fig.get_figwidth() * fig.dpi
    m = w.gidax.get_window_extent()
    assert m.width > 0.5 * W                                            # a third of the width before (#303)
    assert w.gidax_h.get_shared_x_axes().joined(w.gidax, w.gidax_h)   # registered: one Qxy axis
    assert w.gidax_v.get_shared_y_axes().joined(w.gidax, w.gidax_v)   # one Qz axis
    h = w.gidax_h.get_window_extent()
    assert abs(h.x0 - m.x0) < 2 and abs(h.x1 - m.x1) < 2                # the same width, on the page too
    assert w.gidax_vc.get_xlim() == pytest.approx(w.gidax.get_xlim())
    r = fig.canvas.get_renderer()
    boxes = [a.get_tightbbox(r) for a in (w.gidax, w.gidax_h, w.gidax_v, w.gidax_vc, w.gidCax)]
    for i, a in enumerate(boxes):                                       # no panel's labels over another panel
        for b in boxes[i + 1:]:
            ov = min(a.x1, b.x1) - max(a.x0, b.x0), min(a.y1, b.y1) - max(a.y0, b.y0)
            assert ov[0] <= 2 or ov[1] <= 2
    assert all(not a.get_title() for a in (w.gidax, w.gidax_h, w.gidax_v, w.gidax_vc))   # titles inside
    assert '/' not in fig._suptitle.get_text()                          # the file's name, not its path
    assert recorder.exceptions == []
