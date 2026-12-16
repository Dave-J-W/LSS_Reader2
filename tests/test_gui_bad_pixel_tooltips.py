"""The Pilatus tab's whole-frame bad-pixel pass explains itself (main man,
issue #55, 2026-11-26; rule 9): tooltips with the arithmetic and C62's
warning, the label "factor", and a factor that can reach 10 (it stopped at
4, below the factor C62 found safe on sparse frames). Off by default."""
import pytest

pytestmark = pytest.mark.gui


def test_the_whole_frame_pass_has_tooltips_and_a_reachable_safe_factor(window, recorder):
    ui = window.ui
    assert ui.pilBPCiteSpinBox.value() == 0                                  # off by default
    from lss_core import addendum                    # the arithmetic and the warning moved to the Addendum (#647)
    for w, key in ((ui.pilBPCiteSpinBox, 'pilatus.bad-pixel-iterations'), (ui.label_20, 'pilatus.bad-pixel-iterations'),
                   (ui.pilBPCfacSpinBox, 'pilatus.bad-pixel-factor'), (ui.label_35, 'pilatus.bad-pixel-factor')):
        assert w.toolTip() and w.property('addendum') == key
        text = addendum.cached().entries[key].text
        assert 'every frame as it is read' in text and 'C62' in text and 'factor 10' in text
    assert ui.label_35.text() == 'factor'
    assert ui.pilBPCfacSpinBox.maximum() >= 10
    assert recorder.exceptions == []
