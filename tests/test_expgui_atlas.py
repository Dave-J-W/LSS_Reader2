"""The reflectivity atlas in the experiment layout (#449, expgui/atlas.py): on Reflectivity › Reduce & fit in place
of the R and R/RF cards; a click on a point shows its frame in the ROI close-up beside it; a click on a join opens
its dialog, whose Apply reduces again with the points unticked left out (and the factor chosen), and whose Cancel
changes nothing. NX school scans 6-9 (public); the workbook goes to tmp_path."""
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
    assert len(w.picks.joins) == 3 and sum(len(i) for _, i in w.picks.points.values()) == len(m.result.ref)
    assert not hasattr(page, 'figRF')
    w.presetCombo.setCurrentIndex(w.presetCombo.findData('comparison'))   # the clutter off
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


@needs_nx
def test_the_join_dialog_drops_a_point_and_reduces_again(page, qapp, recorder):
    m, w = page.model, page.atlasWidget
    span = next(s for s, (d, j) in w.picks.joins.items() if j == 0)
    w.picked(SimpleNamespace(artist=span))
    dlg = w._dialog
    assert dlg.j.join == 0 and dlg.table.rowCount() > 0
    from PyQt5.QtWidgets import QLabel
    either = dlg.findChild(QLabel, 'reflJoinEitherSideLabel')
    assert '<b>2</b>' in either.text() and 'not edited' in either.text()   # shown, not edited (owner)
    rows = dlg.rows
    first_b = next(r for r, (side, k) in enumerate(rows) if side == 'b' and k == 0)
    dlg.checks[first_b].setChecked(False)
    assert dlg.dropped() == [0]
    before = m.last_saved
    dlg.applyButton.click()
    _settle(qapp, m)
    assert m.settings['drops'] == {0: [[0]]}
    assert m.error is None and m.current() and m.last_saved != before
    every = {f for fr in m.atlas.frames for f in fr}
    assert (7, 0) not in every and (7, 1) in every                        # the point is out of the curve
    assert 'drops' in R.script_line(m.scans, m.settings)                   # and in the recipe
    # Restore brings it back
    w.open_join(0).restoreButton.click()
    _settle(qapp, m)
    assert not m.settings['drops'] and (7, 0) in {f for fr in m.atlas.frames for f in fr}
    assert recorder.exceptions == []


@needs_nx
def test_the_dialog_and_the_page_say_what_a_drop_changes(page, qapp, recorder):
    """The owner, 2026-12-23: show what a drop changes. The new scan's first point at join 1 sits inside the overlap:
    its box's tooltip says it is averaged in, and after Apply the page says no point left the curve and how R moved
    there. NX scans 6-9, join 1 (S# 6 so far, S# 7 new)."""
    from expgui import atlas as A
    m, w = page.model, page.atlasWidget
    dlg = w.open_join(0)
    rows = dlg.rows
    first_b = next(r for r, (side, k) in enumerate(rows) if side == 'b' and k == 0)
    assert dlg.checks[first_b].toolTip() == A.AVERAGED_IN
    beyond = [r for r, (side, k) in enumerate(rows) if side == 'b' and dlg.j.b[k, 0] > dlg.j.a[-1, 0]]
    assert beyond and all(dlg.checks[r].toolTip() == A.OWN_ROW for r in beyond)
    n = len(m.atlas.qz)
    dlg.checks[first_b].setChecked(False)
    dlg.applyButton.click()
    _settle(qapp, m)
    said = page.dropEffect.text()
    assert said.startswith('Join 1: left out S# 7 at Qz 0.0350.'), said
    assert 'No point left the curve; R at Qz 0.0350 moved' in said and len(m.atlas.qz) == n
    w.open_join(0).restoreButton.click()                 # Restore: not a drop, the line goes
    _settle(qapp, m)
    assert page.dropEffect.text() == ''
    assert recorder.exceptions == []


@needs_nx
def test_cancel_changes_nothing_and_the_foils_ratio_can_be_chosen(page, qapp, recorder):
    m, w = page.model, page.atlasWidget
    dlg = w.open_join(1)
    dlg.checks[0].setChecked(False)
    dlg.reject()
    qapp.processEvents()
    assert not m.settings.get('drops') and not m.running
    dlg = w.open_join(0)                       # S# 6 -> 7: different absorbers, calibrated foils at 10 keV
    if not dlg.choices['known'].isEnabled():
        pytest.skip('no calibrated foils for this join')
    dlg.choices['known'].setChecked(True)
    want = dlg.known
    dlg.applyButton.click()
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
