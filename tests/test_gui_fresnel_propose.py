"""Qc from the subphase, and the box beside Qoff, on the Reflectivity tab (F79;
the core is lss_core.fresnel, tools session). The Subphase menu offers Qc
values and the field changes only when one is picked. Since #864 (owner,
2026-12-21) Qoff is set by itself, and the Propose button went: the box beside
Qoff holds the other ways, and picking one sets Qoff at once
(tests/test_gui_ref_qoff_auto.py has the rest)."""
import numpy as np
import pytest

from lss_core import addendum, fresnel
from views import addendumtip

pytestmark = pytest.mark.gui

QOFF_TRUE = 0.0006


def _curve(qc=fresnel.QC_WATER, qoff=QOFF_TRUE, n=60, seed=3):
    """A Fresnel reflectivity seen with a Qz offset: R(q) = R_F(q + Qoff), 2 % errors, scaled."""
    rng = np.random.default_rng(seed)
    q = np.linspace(0.012, 0.06, n)
    r = fresnel.fresnel(q + qoff, qc) * 3.0e5
    e = 0.02 * r
    return [[a, b + rng.normal(0, c), c] for a, b, c in zip(q, r, e)]


def _show(w, rows):
    w.refData = rows
    w.refpatchindex = 1                  # a patched curve: no per-point scan labels needed
    w.updateRefPlotData()


def test_the_buttons_sit_beside_their_fields(window, recorder):
    w = window
    for field, button in ((w.ui.refQcLineEdit, w.refQcSubphaseToolButton),
                          (w.ui.refQoffLineEdit, w.refQoffModeComboBox)):
        lay = w._layoutHolding(field)
        assert lay is not None and lay.indexOf(button) == lay.indexOf(field) + 1
    # the words moved to the two controls' Addendum entries (#647); each tooltip is short and names its entry
    entries = addendum.cached().entries
    assert w.refQcSubphaseToolButton.property('addendum') == 'ref.subphase'
    assert w.refQoffModeComboBox.property('addendum') == 'ref.qoff-mode'
    assert 'from memory' in entries['ref.subphase'].text
    assert 'Picking a way sets Qoff at once' in entries['ref.qoff-mode'].text
    for b in (w.refQcSubphaseToolButton, w.refQoffModeComboBox):
        assert b.toolTip().count(addendumtip.SEP) == 1
    assert recorder.exceptions == []


def test_the_subphase_menu_sets_qc_from_the_tabulated_density(window, recorder):
    w = window
    acts = [a for a in w.refQcMenu.actions() if not a.isSeparator()]
    assert len(acts) == len(fresnel.SUBPHASES) + 1
    for act, sp in zip(acts, fresnel.SUBPHASES):
        # the source moved to the item's Addendum entry (#647); the tooltip keeps the density and the pointer
        key = act.property('addendum')
        assert act.text().startswith(sp.name) and act.toolTip().startswith('%s: %.4f g/cm3' % (sp.name, sp.mass_density))
        assert act.toolTip().count(addendumtip.SEP) == 1 and key.startswith('ref.subphase-')
        assert sp.source in addendum.cached().entries[key].text
    nacl = next(sp for sp in fresnel.SUBPHASES if sp.name.startswith('NaCl'))
    acts[fresnel.SUBPHASES.index(nacl)].trigger()
    assert w.ui.refQcLineEdit.text() == '%.5f' % nacl.qc
    assert any(nacl.name in m for m in recorder.messages)
    assert recorder.exceptions == []


def test_qc_from_a_typed_electron_density(window, recorder, monkeypatch):
    from PyQt5 import QtWidgets
    w = window
    monkeypatch.setattr(QtWidgets.QInputDialog, 'getText', staticmethod(lambda *a, **k: ('0.40', True)))
    w.refQcFromDensity()
    assert w.ui.refQcLineEdit.text() == '%.5f' % fresnel.qc_from_density(0.40)
    monkeypatch.setattr(QtWidgets.QInputDialog, 'getText', staticmethod(lambda *a, **k: ('heavy', True)))
    w.refQcFromDensity()                                       # refused, said, Qc kept
    assert w.ui.refQcLineEdit.text() == '%.5f' % fresnel.qc_from_density(0.40)
    assert any('not an electron density' in m for m in recorder.messages)
    assert recorder.exceptions == []


def test_picking_a_way_without_a_reflectivity_says_so(window, recorder):
    w = window
    w.refData = []
    box = w.refQoffModeComboBox
    box.activated.emit(box.currentIndex())
    assert recorder.menus == [] and any('make a reflectivity first' in m for m in recorder.messages)
    assert recorder.exceptions == []


def test_a_way_picked_is_applied_at_once_and_redrawn(window, recorder):
    """The sharp edge fit finds the offset put in; picking it in the box sets the field at once (#864, no menu), and
    R/R_F is redrawn with it."""
    w = window
    w.ui.refQcLineEdit.setText('%.5f' % fresnel.QC_WATER)
    w.ui.refQoffLineEdit.setText('0')
    _show(w, _curve())
    box = w.refQoffModeComboBox
    i = box.findData('edge')
    box.setCurrentIndex(i)
    box.activated.emit(i)
    edge = w.refQoffProposal
    assert edge.ok and edge.method == 'edge' and abs(edge.qoff - QOFF_TRUE) < 1e-4, edge
    assert recorder.menus == []
    assert float(w.ui.refQoffLineEdit.text()) == pytest.approx(edge.qoff, abs=6e-6)
    assert w.refQoff == pytest.approx(edge.qoff, abs=6e-6)     # updateRefPlotData ran with it
    assert any('from the sharp edge fit' in m and 'set by itself' in m for m in recorder.messages)
    assert recorder.exceptions == []
