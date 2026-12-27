"""Reflectivity › Patching, split off Reduce & fit (the owner, 2026-12-23, #882: "Proposed, patching first"; m882a-c):
the joins on Patching, the ROI and the corrections on Reduce & fit, Input and the result box on both, kept in step;
then the join dialog replaced by the joins worked through in Patching, in one list ("Replace, fix labels, but figure
out how to have only one selector list")."""
import os
import time

import numpy as np
import pytest

from expgui import base
from expgui import layout as L
from expgui import refl as R

pytestmark = pytest.mark.usefixtures('qapp')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
TABS = ['Raw data', 'Patching', 'Reduce & fit', 'Dynamics & burn', 'Compare']


@pytest.fixture(autouse=True)
def light_edge(monkeypatch):
    """5 bootstrap replicates for the atlas's edge fits instead of 50, as test_expgui_atlas.py: the wiring is
    checked here, the numbers in test_atlas.py."""
    from lss_core import atlas
    monkeypatch.setattr(atlas, 'EDGE_BOOTSTRAP', 5)


def _settle(qapp, model, t=90):
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if not model.running and not base._LIVE:
            break
    qapp.processEvents()


def test_patching_is_reflectivitys_second_tab(qapp, recorder, tmp_path):
    from expgui import window as W
    w = W.ExperimentWindow(None, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.show()
    try:
        from PyQt5.QtWidgets import QTabWidget
        sub = w.findChild(QTabWidget, 'expSubTabs_reflectivity')
        assert [sub.tabText(i).replace('&&', '&') for i in range(sub.count())] == TABS
        assert isinstance(w.pages[('reflectivity', 'patching')], R.PatchingPage)
        gid = w.findChild(QTabWidget, 'expSubTabs_gid')                   # GID has its own fifth (#884), no Patching
        assert gid.count() == len(L.STAGE_IDS) + 1 and ('gid', 'patching') not in w.pages
        assert [s[0] for s in L.stages_of('gid')] == ['raw', 'reduce', 'classic', 'dynamics', 'compare']
        for exp in ('fluorescence', 'gixos', 'gisaxs', 'alignment'):     # the others keep their four
            assert w.findChild(QTabWidget, 'expSubTabs_%s' % exp).count() == len(L.STAGE_IDS)
        w.goto('reflectivity', 'patching')
        assert w.cell_shown() == ('reflectivity', 'patching') and sub.currentIndex() == 1
        w.goto('gid', 'reduce')
        assert w.cell_shown() == ('gid', 'reduce')
        assert w.cell_shown() == ('gid', 'reduce')
    finally:
        w.close()
    assert recorder.exceptions == []


@pytest.fixture
def pages(qapp, tmp_path):
    m = R.ReflModel()
    m.open(NX, str(tmp_path / 'out'), [('S# 6–9', [6, 7, 8, 9], 'reflectivity')])
    patching, reduce = R.PatchingPage(m), R.ReducePage(m)
    for p in (patching, reduce):
        p.resize(1400, 1000)
        p.show()
    m.reduce_series([6, 7, 8, 9])
    _settle(qapp, m)
    yield m, patching, reduce
    R.wait_workers()
    for p in (patching, reduce):
        p.close()
        p.deleteLater()
    qapp.processEvents()


@needs_nx
def test_each_part_sits_where_the_owner_puts_it(pages, recorder):
    """m882a, then the owner's layouts of 2026-12-23: the two figures side by side; then "numeric details on every
    single point are in a subtab in a nice table ... larger figures with more annotations and put the text table on
    the other tab": sub-tabs Figures and Numbers, the heading above them, the scale and the buttons below them."""
    m, patching, reduce = pages
    from PyQt5.QtWidgets import QWidget
    for name in ('reflJoinTree', 'reflMethodComboBox', 'reflBetweenScansCheckBox', 'reflJoinNextPushButton',
                 'reflJoinFactor_known'):
        assert patching.findChild(QWidget, name) is not None and reduce.findChild(QWidget, name) is None, name
    for name in ('reflSlitLineEdit', 'reflQcSpinBox', 'reflQoffSpinBox', 'reflErrorsComboBox', 'reflAtlasWidget'):
        assert reduce.findChild(QWidget, name) is not None and patching.findChild(QWidget, name) is None, name
    assert reduce.findChild(QWidget, 'reflExportPushButton') is None      # File › Export… writes it (#795)
    for gone in ('reflJoinTableWidget', 'reflJoinPointsTable', 'reflJoinProcessCheckBox'):
        assert patching.findChild(QWidget, gone) is None, gone                # one list, no tick
    t = patching.joinTree
    assert t.topLevelItemCount() == 3 == len(m.atlas.joins)                    # NX scans 6-9: three joins
    assert patching.figP.axes and len(patching.figC.axes) == 2                 # the curve; the close-up, residuals
    tabs = patching.tabs
    assert [tabs.tabText(i) for i in range(tabs.count())] == ['Figures', 'Numbers'] and tabs.currentIndex() == 0
    assert tabs.widget(1) is t                                                 # the table on its own tab
    c1, c2 = patching.canP.parentWidget(), patching.canC.parentWidget()
    assert tabs.widget(0).isAncestorOf(c1) and tabs.widget(0).isAncestorOf(c2)
    assert abs(c1.mapTo(patching, c1.rect().topLeft()).y() - c2.mapTo(patching, c2.rect().topLeft()).y()) < 5
    assert patching.canP.height() >= 380                                       # the figures given the room

    def y(w):
        return w.mapTo(patching, w.rect().topLeft()).y()
    assert y(patching.strip) < y(tabs) < y(patching.scaleBox) < y(patching.applyButton)  # outside both tabs
    for i in range(tabs.count()):
        assert all(tabs.widget(i).isAncestorOf(w) is False for w in (patching.strip, patching.scaleBox,
                                                                       patching.applyButton))
    # m882v a1 (the owner, 2026-12-23): the settings in a slim strip above the figures, no left column
    from PyQt5.QtWidgets import QScrollArea
    assert patching.findChild(QScrollArea) is None
    for w in (patching.methodCombo, patching.betweenCheck, patching.autoCheck, patching.reduceButton,
              patching.saveButton, patching.status):
        assert patching.strip.isAncestorOf(w), w.objectName()
    assert patching.strip.height() < 120                                        # slim: one row and the summary
    assert tabs.cornerWidget() is patching.steps                                # the step marker beside the tabs
    assert recorder.exceptions == []


@needs_nx
def test_the_joins_are_worked_into_the_patched_curve_and_a_click_on_a_band_goes_there(pages, qapp, recorder):
    """The owner, 2026-12-23: "I like the highlighting scheme for which join it is on the overall plot let's just amp
    it up, and make it more graphically integrated". The join on show is banded strong blue, edged and labelled on the
    curve (its scans, the scale on scan b, its own factor); an accepted join is green with a ✓ chip; each scan's
    stretch is drawn in its colour and named; a click on a band, or its chip over the plot, goes to that join. The
    close-up carries a box of the join's numbers."""
    from types import SimpleNamespace
    from matplotlib.colors import to_hex
    from expgui import atlas as A
    m, patching, reduce = pages

    def texts():
        return [t.get_text() for t in patching.figP.axes[0].texts]

    def bands():
        ax = patching.figP.axes[0]
        return [(to_hex(p.get_facecolor()), round(p.get_alpha(), 2)) for p in ax.patches]

    assert bands()[0] == (A.BAND_ON_SHOW, 0.32) and bands()[1][0] == A.BAND_OTHER
    label = next(t for t in texts() if t.startswith('join 1: S# 6 → S# 7'))
    assert 'scale on S# 7: ' in label and 'factor (this join) ' in label
    assert {'S# 6', 'S# 7', 'S# 8', 'S# 9'} <= set(texts())                   # each scan named on the curve
    assert ['1', '2', '3'] == [t for t in texts() if t in ('1', '2', '3')]   # a chip over each band
    patching.nextButton.click()                                                # join 1 accepted
    qapp.processEvents()
    assert bands()[0] == (A.BAND_ACCEPTED, 0.2) and bands()[1] == (A.BAND_ON_SHOW, 0.32)
    assert '✓ 1' in texts() and any(t.startswith('join 2: S# 7 → S# 8') for t in texts())
    box = '\n'.join(t.get_text() for t in patching.figC.axes[0].texts)
    # #921 round 2: with the absorbers out (the layout's default) the rows are relative efficiencies, so a join's
    # factor is the foils' residual: 0.9832 (0.0645 with them in, = 0.9832 x T(31)/T(24)); scale 0.978 (0.00148)
    assert 'factor (this join) 0.9832' in box and 'scale on S# 8: 0.978' in box and 'overlap Qz 0.0900' in box
    ax = patching.figP.axes[0]
    J = m.atlas.joins[2]
    x, yy = ax.transData.transform(((J.q_lo + J.q_hi) / 2, 1e-5))
    patching.curve_clicked(SimpleNamespace(inaxes=ax, x=x, y=yy, button=1))   # a click on join 3's band
    qapp.processEvents()
    assert patching.index == 2
    patching.canP.draw()
    ax = patching.figP.axes[0]                                                 # redrawn: its axes anew
    top = ax.transAxes.transform((0, 1))[1] + 8                                # the chip over join 1, above the axes
    x1 = ax.transData.transform(((m.atlas.joins[0].q_lo + m.atlas.joins[0].q_hi) / 2, 1.0))[0]
    patching.curve_clicked(SimpleNamespace(inaxes=None, x=x1, y=top, button=1))
    assert patching.index == 0
    patching.canP.draw()
    ax = patching.figP.axes[0]
    patching.curve_clicked(SimpleNamespace(inaxes=ax, x=ax.transData.transform((0.4, 1e-6))[0], y=yy, button=1))
    assert patching.index == 0                                                 # off every band: nothing
    assert A.band_of(m.atlas.joins, 0.4) is None
    assert recorder.exceptions == []


@needs_nx
def test_no_heading_names_the_join_the_graphs_annotations_carry_it(pages, recorder):
    """The owner, 2026-12-23: "remove redundant titling of which join it is, you can let the annotation on graph
    carry the purpose". No heading line and no close-up title; what only the heading said (the scale's source, the
    joint fit, the flags, the foils' step) is in the close-up's box. NX join 2: the slit moved, the foils -1.7 %."""
    from PyQt5.QtWidgets import QWidget
    m, patching, reduce = pages
    patching.go(1)
    assert patching.findChild(QWidget, 'reflJoinProcessTitle') is None and not hasattr(patching, 'title')
    assert patching.figC.axes[0].get_title() == ''
    # "No long sentence titles anywhere on a figure": short labels; the how-to is in the tooltips.
    caps = [c.parentWidget().caption.text() for c in (patching.canP, patching.canC)]
    assert caps == ['Patched curve', 'Join close-up'], caps
    assert 'band' in patching.canP.toolTip() and 'point' in patching.canC.toolTip()
    box = _box(patching)
    assert box.startswith('join 2 of 3: S# 7 → S# 8, overlap Qz 0.0900–0.1000')
    for words in ('factor (this join) 0.9832', 'scale on S# 8: 0.978058 ± 0.63 % (fit)',      # #921: absorbers out
                  'joint fit order 4, 2 either side, χ² p', 'slit moved (S1)', 'step -1.7 % (z -1.5)'):
        assert words in box, (words, box)
    assert any(t.get_text().startswith('join 2: S# 7 → S# 8') for t in patching.figP.axes[0].texts)   # on the curve
    assert '<b>2</b>' in patching.steps.text() and patching.steps.text().count('·') == 2
    assert recorder.exceptions == []


@needs_nx
def test_the_labels_tell_this_joins_factor_from_the_scale_on_scan_b(pages, recorder):
    """The owner, 2026-12-23: "fix labels": the join's own factor (0.9832 at join 2 with the absorbers out, the
    layout's default since #921's second round; 0.0645 with them in) and the scale on scan b, the product of all joins
    up to it (0.978; 0.00148), no longer both say "factor"."""
    m, patching, reduce = pages
    patching.go(1)
    row = patching.joinTree.topLevelItem(1).text(0)
    assert 'factor (this join) 0.9832' in row, row
    assert patching.scaleBox.title() == 'Scale on S# 8'
    assert patching.choices['default'].text().startswith('As reduced: 0.978')
    assert recorder.exceptions == []


@needs_nx
def test_the_result_boxes_are_kept_in_step(pages, qapp, recorder):
    m, patching, reduce = pages
    assert patching.status.text() == reduce.status.text() and '3 joins' in reduce.status.text()
    patching.autoCheck.setChecked(False)                                   # one tick on both boxes
    assert not reduce.autoCheck.isChecked() and not m.auto_reduce
    k = patching.methodCombo.findData('legacy')
    patching.methodCombo.setCurrentIndex(k)                                # a Patching setting, not reduced yet
    assert m.settings['method'] == 'legacy' and not m.current()
    assert 'settings changed since' in reduce.provenanceLabel.text()       # Reduce & fit says so too
    assert not reduce.saveButton.isEnabled() and not patching.saveButton.isEnabled()
    patching.reduceButton.click()
    _settle(qapp, m)
    assert m.current() and m.made_settings['method'] == 'legacy'
    before = m.last_saved
    patching.saveButton.click()                                            # Save on either saves the one result
    assert m.last_saved and m.last_saved != before
    assert ('saved %s' % m.last_saved) in reduce.status.text()
    reduce.autoCheck.setChecked(True)
    assert patching.autoCheck.isChecked() and m.auto_reduce
    assert recorder.exceptions == []


def _untick(patching, side, k):
    from PyQt5.QtCore import Qt
    top = patching.joinTree.topLevelItem(patching.index)
    for r in range(top.childCount()):
        if top.child(r).data(1, R.CELL_JOIN) == (side, k):
            top.child(r).setCheckState(0, Qt.Unchecked)
            return
    raise AssertionError('no row %s %d' % (side, k))


def _box(patching):
    """The text of the close-up's numbers box (and any other text drawn on its axes)."""
    return '\n'.join(t.get_text() for t in patching.figC.axes[0].texts)


def _colour(item):
    return item.background(0).color().name() if item.background(0).style() else None


@needs_nx
def test_the_joins_are_worked_through_one_at_a_time_in_one_list(pages, qapp, recorder):
    """The owner, 2026-12-23: "Each join gets highlighted in the list, and then after it is accepted its color
    changes". Next accepts a join (its change applied first) and opens the next from the new reduction; Back; a click
    on a join's row goes to it."""
    m, patching, reduce = pages
    t = patching.joinTree
    assert patching.index == 0 and all(t.topLevelItem(i).isExpanded() for i in range(3))   # every point of every join
    assert _colour(t.topLevelItem(0)) == R.JOIN_ON_SHOW and _colour(t.topLevelItem(1)) is None
    assert _box(patching).startswith('join 1 of 3: S# 6 → S# 7')
    assert not patching.backButton.isEnabled() and patching.nextButton.isEnabled()
    patching.nextButton.click()                                # nothing changed: accepted, on at once
    assert patching.index == 1 and m.settings['drops'] is None
    assert _colour(t.topLevelItem(0)) == R.JOIN_ACCEPTED and '✓ accepted' in t.topLevelItem(0).text(0)
    assert _colour(t.topLevelItem(1)) == R.JOIN_ON_SHOW and '1 ✓' in patching.steps.text()
    _untick(patching, 'b', 1)
    assert patching.changed()
    patching.nextButton.click()                                # a change: applied first, join 3 once reduced
    _settle(qapp, m)
    assert m.settings['drops'] == {1: [[1]]} and m.current()
    assert patching.index == 2 and _box(patching).startswith('join 3 of 3')
    assert _colour(t.topLevelItem(1)) == R.JOIN_ACCEPTED and _colour(t.topLevelItem(2)) == R.JOIN_ON_SHOW
    assert reduce.dropEffect.text().startswith('Join 2: left out S# 8')
    patching.backButton.click()
    assert patching.index == 1 and patching.restoreButton.isEnabled()
    patching.restoreButton.click()
    _settle(qapp, m)
    assert not m.settings['drops'] and patching.index == 1
    assert _colour(t.topLevelItem(1)) == R.JOIN_ON_SHOW                     # restored: to be accepted again
    patching.item_clicked(t.topLevelItem(2), 0)                # a click on another join's row goes there
    assert patching.index == 2 and t.topLevelItem(2).isExpanded()
    m.select([6, 7, 8, 9])                                     # another series (here the same again): fresh
    assert not patching.accepted
    assert recorder.exceptions == []


def test_a_join_clicked_in_the_atlas_shows_patching(qapp, recorder, tmp_path):
    """The window shows Patching when Reduce & fit's atlas asks for a join (the dialog replaced, #882)."""
    from expgui import window as W
    w = W.ExperimentWindow(None, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.show()
    try:
        w.goto('reflectivity', 'reduce')
        w.refl.joinRequested.emit(0)
        qapp.processEvents()
        assert w.cell_shown() == ('reflectivity', 'patching')
    finally:
        w.close()
    assert recorder.exceptions == []


@needs_nx
def test_a_click_on_the_join_plot_drops_a_point_as_a_ghost_and_a_second_click_brings_it_back(pages, qapp, recorder):
    """The owner, 2026-12-23: "Make the point keep/drop a mouse driven interface on the join plot, with ghost points
    for those excluded". A click near a point of either scan toggles it; the list's tick follows; the dropped point
    is drawn in its place, faded and hollow; "in the fit" says it waits for Apply (main man, on m882q); Apply leaves
    it out, and it stays listed (✗) and drawn as a ghost. Scan b's R and σ are listed × its scale, as drawn."""
    from types import SimpleNamespace
    from PyQt5.QtCore import Qt
    from expgui import atlas as A
    m, patching, reduce = pages
    J = m.atlas.joins[0]
    f = A.join_scale(J)

    def click(side, k, off=(2.0, -2.0)):
        q, r = next((q, r) for s_, k_, q, r, *_x in patching.rows if (s_, k_) == (side, k))
        ax = patching.figC.axes[0]
        x, y = ax.transData.transform((q, r * (f if side == 'b' else 1.0)))
        patching.closeup_clicked(SimpleNamespace(inaxes=ax, x=x + off[0], y=y + off[1], button=1))
        qapp.processEvents()

    def ghosts():
        return [ln for ln in patching.figC.axes[0].get_lines()
                if ln.get_marker() == 'o' and ln.get_alpha() == A.GHOST_ALPHA]

    assert not ghosts()
    b0 = patching.point_item(('b', 0))
    r0, s0 = next((r, s) for s_, k_, q, r, s, *_x in patching.rows if (s_, k_) == ('b', 0))
    assert b0.text(3) == '%.4g' % (r0 * f) and b0.text(4) == '%.2g' % (s0 * f)        # on scan a's scale, as drawn
    assert 'as measured: %.4g' % r0 in b0.toolTip(3)
    assert b0.text(6) == '✓'
    click('b', 0)
    assert patching.point_item(('b', 0)).checkState(0) == Qt.Unchecked and patching.dropped() == [0]
    assert patching.point_item(('b', 0)).text(6) == R.PENDING_OUT                       # not yet applied
    g = ghosts()
    assert len(g) == 1 and g[0].get_markerfacecolor() == 'none' and g[0].get_label() == A.GHOST_LABEL
    assert np.isclose(g[0].get_xdata()[0], J.b[0, 0])                       # drawn where the point is
    click('b', 0)                                                           # a second click: back in
    assert patching.point_item(('b', 0)).checkState(0) == Qt.Checked and not patching.dropped() and not ghosts()
    assert patching.point_item(('b', 0)).text(6) == '✓'
    b_qz = [q for s_, _k, q, *_x in patching.rows if s_ == 'b']             # scan a's points too: one no b point covers
    a_alone = [k_ for s_, k_, q, *_x in patching.rows if s_ == 'a' and min(abs(q - bq) for bq in b_qz) > 1e-4]
    assert a_alone
    click('a', a_alone[0], off=(0.0, 0.0))
    assert patching.point_item(('a', a_alone[0])).checkState(0) == Qt.Unchecked
    assert patching.dropped() == [a_alone[0] - len(J.a)]
    click('a', a_alone[0], off=(0.0, 0.0))
    patching.closeup_clicked(SimpleNamespace(inaxes=patching.figC.axes[0], x=1.0, y=1.0, button=1))  # far: nothing
    assert not patching.dropped()
    click('b', 0)                                                           # the list's way and the plot's: one
    patching.applyButton.click()
    _settle(qapp, m)
    assert m.settings['drops'] == {0: [[0]]}
    assert patching.index == 0
    top = patching.joinTree.topLevelItem(0)
    gone = [top.child(r) for r in range(top.childCount()) if top.child(r).data(1, R.CELL_JOIN)[0] == 'gone']
    assert len(gone) == 1 and gone[0].data(1, R.CELL_JOIN) == ('gone', 7, gone[0].data(1, R.CELL_JOIN)[2])
    assert gone[0].text(6) == R.APPLIED_OUT and gone[0].checkState(0) == Qt.Unchecked
    assert not gone[0].flags() & Qt.ItemIsUserCheckable and gone[0].text(2) == '0.03500'
    assert not patching.out() and not patching.dropped()                     # applied: nothing waits
    g = [ln for ln in ghosts() if ln.get_label() == A.GONE_LABEL]
    assert len(g) == 1 and np.isclose(g[0].get_xdata()[0], 0.035)            # still drawn, as a ghost
    patching.restoreButton.click()                                           # Restore: listed in the fit again
    _settle(qapp, m)
    top = patching.joinTree.topLevelItem(0)
    assert not any(top.child(r).data(1, R.CELL_JOIN)[0] == 'gone' for r in range(top.childCount()))
    assert recorder.exceptions == []
