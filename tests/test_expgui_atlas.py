"""The reflectivity atlas in the experiment layout (#449, expgui/atlas.py): on Reflectivity › Reduce & fit in place
of the R and R/RF cards; a click on a point shows its frame in the ROI close-up beside it; a click on a join opens
it on Reflectivity › Patching (#882, the dialog replaced), whose Apply reduces again with the points unticked left
out (and the scale chosen), and whose Discard changes nothing. NX school scans 6-9 (public); the workbook goes to tmp_path."""
import os
import time
from types import SimpleNamespace

import numpy as np
import pytest

from expgui import refl as R

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


def _settle(qapp, model, t=90):
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        R.wait_workers(200)
        qapp.processEvents()
        if not model.running and not R._LIVE:
            break
    qapp.processEvents()


@pytest.fixture(autouse=True)
def light_edge(monkeypatch):
    """The window's wiring is checked here, the edge's numbers in test_atlas.py (#439 point 3): 5 bootstrap
    replicates for the edge fits instead of 50 (the join dialog's test took 12 s on CI)."""
    from lss_core import atlas
    monkeypatch.setattr(atlas, 'EDGE_BOOTSTRAP', 5)


@pytest.fixture
def page(qapp, tmp_path):
    m = R.ReflModel()
    m.open(NX, str(tmp_path / 'out'), [('S# 6–9', [6, 7, 8, 9], 'reflectivity')])
    p = R.ReducePage(m)
    p.resize(1400, 1000)
    p.show()
    m.reduce_series([6, 7, 8, 9])
    _settle(qapp, m)
    yield p
    R.wait_workers()
    p.close()
    p.deleteLater()
    qapp.processEvents()


@needs_nx
def test_the_atlas_replaces_the_curve_cards(page, recorder):
    m, w = page.model, page.atlasWidget
    assert m.error is None and m.atlas is not None and not isinstance(m.atlas, Exception)
    assert w.atlas is m.atlas and page.figR is w.fig and page.figR.axes
    # the View box opens on Comparison (the owner's m882rf choice, 2026-12-25): every point, no joins drawn
    assert w.presetCombo.currentData() == 'comparison' and not w.picks.joins
    assert sum(len(i) for _, i in w.picks.points.values()) == len(m.result.ref)
    w.presetCombo.setCurrentIndex(w.presetCombo.findData('detail'))       # Detail: the joins too
    assert len(w.picks.joins) == 3 and sum(len(i) for _, i in w.picks.points.values()) == len(m.result.ref)
    assert not hasattr(page, 'figRF')
    w.presetCombo.setCurrentIndex(w.presetCombo.findData('comparison'))   # the clutter off again
    assert not w.style.joins and not w.style.tracks and w.style.errors == 'band1'
    assert not w.layerActions['joins'].isChecked()
    w.layerActions['joins'].setChecked(True)                               # a layer ticked on in either preset
    assert w.style.joins and len(w.picks.joins) == 3
    w.errorsCombo.setCurrentIndex(w.errorsCombo.findData('stack_share'))
    w.rrfCheck.setChecked(True)
    assert w.style.errors == 'stack_share' and w.style.rrf and w.fig.axes[0].get_ylabel() == 'R/R_F'
    assert recorder.exceptions == []


@needs_nx
def test_a_click_on_a_point_shows_its_frame(page, recorder):
    w = page.atlasWidget
    line, (d, idx) = next((ln, v) for ln, v in w.picks.points.items() if 0 in v[1])
    k = list(idx).index(0)
    w.picked(SimpleNamespace(artist=line, ind=np.array([k])))
    assert w.selected == 0 and w.roi.view is not None
    assert w.roi.view['title'].startswith('S# 6 point 0')
    assert w.roi.view['sums'][-2] > 0                                      # the net signal, as Ref Patch sums it
    assert 'S# 6 point 0' in w.pointLabel.text() and 'of the variance' in w.pointLabel.text()
    shared = next(i for i, s in enumerate(w.atlas.scans) if len(s) == 2)
    w.show_point(shared)
    assert 'two scans' in w.pointLabel.text()
    assert recorder.exceptions == []


@needs_nx
def test_the_close_ups_sums_tooltip_keeps_the_live_values_and_the_pointer(page, recorder):
    """Tranche 4a review I1: the sums label's hover shows this frame's slit and BG offset (and where its centre was),
    with the pointer to the entry; the constant words are in the entry."""
    from lss_core import addendum
    from views import addendumtip
    w = page.atlasWidget
    line, (d, idx) = next((ln, v) for ln, v in w.picks.points.items() if 0 in v[1])
    w.picked(SimpleNamespace(artist=line, ind=np.array([list(idx).index(0)])))
    st = page.model.settings
    tip = w.roiNumbers.toolTip()
    assert 'slit' in tip and 'BG offset %g°' % float(st['bg_offset']) in tip and 'centre' in tip
    assert w.roiNumbers.property('addendum') == 'exp.ref.roi-sums' and tip.endswith(
        addendumtip.SEP + addendum.pointer(addendum.cached().entries['exp.ref.roi-sums'], addendum.cached()))
    view = dict(w.roi.view, tip='This frame: centre 12, 34 (+1, +2 px from the beam pixel); slit [21, 11], BG offset 0.7°.')
    w.roi.show(view)
    shown = addendumtip.short_part(w.roiNumbers.toolTip(), True)
    assert shown == view['tip'] and 'slit [21, 11]' in shown and 'BG offset 0.7°' in shown
    assert recorder.exceptions == []


@pytest.fixture
def patching(page):
    """Patching beside Reduce & fit on the same model: the join dialog's work is done there since #882."""
    p = R.PatchingPage(page.model)
    p.resize(1400, 1000)
    p.show()
    yield p
    p.close()
    p.deleteLater()


@needs_nx
def test_a_click_on_a_join_opens_it_on_patching(page, patching, qapp, recorder):
    """The owner, 2026-12-23 (#882): "Replace" the join dialog: a click on a join's band asks Patching to open it."""
    m, w = page.model, page.atlasWidget
    asked = []
    m.joinRequested.connect(asked.append)
    w.presetCombo.setCurrentIndex(w.presetCombo.findData('detail'))       # the joins' bands are Detail's (m882rf)
    span = next(s for s, (d, j) in w.picks.joins.items() if j == 1)
    w.picked(SimpleNamespace(artist=span))
    qapp.processEvents()
    assert asked == [1] and patching.index == 1
    assert '\n'.join(t.get_text() for t in patching.figC.axes[0].texts).startswith('join 2 of 3: S# 7 → S# 8')
    assert not hasattr(w, '_dialog') or w._dialog is None
    assert recorder.exceptions == []


def _untick(patching, side, k):
    top = patching.joinTree.topLevelItem(patching.index)
    from PyQt5.QtCore import Qt
    for r in range(top.childCount()):
        if top.child(r).data(1, R.CELL_JOIN) == (side, k):
            top.child(r).setCheckState(0, Qt.Unchecked)
            return
    raise AssertionError('no row %s %d' % (side, k))


@needs_nx
def test_a_point_left_out_on_patching_reduces_again_and_restore_brings_it_back(page, patching, qapp, recorder):
    m = page.model
    assert patching.index == 0
    assert '2 either side' in '\n'.join(t.get_text() for t in patching.figC.axes[0].texts)   # shown, not edited
    _untick(patching, 'b', 0)
    assert patching.dropped() == [0]
    before = m.last_saved
    patching.applyButton.click()
    _settle(qapp, m)
    assert m.settings['drops'] == {0: [[0]]}
    assert m.error is None and m.current() and m.last_saved != before
    every = {f for fr in m.atlas.frames for f in fr}
    assert (7, 0) not in every and (7, 1) in every                        # the point is out of the curve
    assert 'drops' in R.script_line(m.scans, m.settings)                   # and in the recipe
    assert patching.restoreButton.isEnabled()
    patching.restoreButton.click()                                         # Restore brings it back
    _settle(qapp, m)
    assert not m.settings['drops'] and (7, 0) in {f for fr in m.atlas.frames for f in fr}
    assert recorder.exceptions == []


@needs_nx
def test_both_pages_say_what_a_drop_changes(page, patching, qapp, recorder):
    """The owner, 2026-12-23: show what a drop changes. The new scan's first point at join 1 sits inside the overlap:
    its tick's tooltip says it is averaged in, and after Apply both pages say no point left the curve and how R moved
    there. NX scans 6-9, join 1 (S# 6 so far, S# 7 new)."""
    from expgui import atlas as A
    m = page.model
    top = patching.joinTree.topLevelItem(0)
    tips = {top.child(r).data(1, R.CELL_JOIN): top.child(r).toolTip(0) for r in range(top.childCount())}
    assert tips[('b', 0)] == A.AVERAGED_IN
    J = m.atlas.joins[0]
    beyond = [key for key in tips if key[0] == 'b' and J.b[key[1], 0] > J.a[-1, 0]]
    assert beyond and all(tips[key] == A.OWN_ROW for key in beyond)
    n = len(m.atlas.qz)
    _untick(patching, 'b', 0)
    patching.applyButton.click()
    _settle(qapp, m)
    said = page.dropEffect.text()
    assert said.startswith('Join 1: left out S# 7 at Qz 0.0350.'), said
    assert 'No point left the curve; R at Qz 0.0350 moved' in said and len(m.atlas.qz) == n
    assert patching.dropEffect.text() == said
    patching.restoreButton.click()                       # Restore: not a drop, the line goes
    _settle(qapp, m)
    assert page.dropEffect.text() == '' == patching.dropEffect.text()
    assert recorder.exceptions == []


@needs_nx
def test_discard_changes_nothing_and_the_foils_ratio_can_be_chosen(page, patching, qapp, recorder):
    from PyQt5.QtCore import Qt
    m = page.model
    patching.go(1)
    top = patching.joinTree.topLevelItem(1)
    top.child(0).setCheckState(0, Qt.Unchecked)
    assert patching.changed()
    patching.discardButton.click()
    assert not patching.changed() and not m.settings.get('drops') and not m.running
    patching.go(0)                             # S# 6 -> 7: different absorbers, calibrated foils at 10 keV
    if not patching.choices['known'].isEnabled():
        pytest.skip('no calibrated foils for this join')
    assert patching.scaleBox.title() == 'Scale on S# 7'
    patching.choices['known'].setChecked(True)
    want = patching.known
    patching.applyButton.click()
    _settle(qapp, m)
    assert m.settings['factors'] == {0: tuple(want)}
    assert m.atlas.joins[0].source == 'known'
    assert m.atlas.joins[0].factor[0] == pytest.approx(want[0])
    assert recorder.exceptions == []


@needs_nx
def test_the_compare_page_draws_the_comparison_view(page, qapp, recorder):
    m = page.model
    m.settings['bg_offset'] = 0.4                    # a second version, saved by itself
    m.reduce()
    _settle(qapp, m)
    cmp_ = R.ComparePage(m)
    cmp_.refresh()
    tab = cmp_.tab
    for i in range(tab.listWidget.count()):
        tab.listWidget.item(i).setCheckState(R.Qt.Checked)
    qapp.processEvents()
    fig = tab.plotWidget.canvas.fig
    assert cmp_.atlasCheck.isChecked() and len(tab.shown()) >= 2
    assert len(fig.axes) == 2 and fig.axes[1].get_ylabel().startswith('÷')       # the atlas's ratio panel
    assert any(len(c.get_paths()) for c in fig.axes[0].collections)              # the 1σ bands
    tab.ratioCheckBox.setChecked(False)
    assert len(fig.axes) == 1
    cmp_.atlasCheck.setChecked(False)                                            # the plain overlay
    from matplotlib.collections import PolyCollection
    assert fig.axes[0].get_ylabel() == 'R'
    assert not any(isinstance(c, PolyCollection) for c in fig.axes[0].collections)   # error bars, no bands
    cmp_.deleteLater()
    assert recorder.exceptions == []
