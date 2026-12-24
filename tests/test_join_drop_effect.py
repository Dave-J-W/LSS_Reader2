"""The owner's answer of 2026-12-23 (#449's join dialog in the experiment layout): show what a drop changes. A point
of the new scan inside the overlap is averaged into the curve so far's rows there, so leaving it out moves R there
and removes no point; a row of the curve so far, left out, removes its Qz. ``expgui.atlas.drop_effect`` says which,
from the atlas before and after the reduction; ``row_effect`` says it for a row before Apply. Synthetic curves; the
window's wiring is test_expgui_atlas.py's."""
from types import SimpleNamespace

import numpy as np
import pytest

from expgui import atlas as A


def _atlas(qz, r, factor):
    j = SimpleNamespace(join=0, scan_a=6, scan_b=7, factor=(factor, 0.01 * factor), fitted=None,
                        a=np.array([[0.030, 1.0, 0.1], [0.035, 0.9, 0.1], [0.040, 0.8, 0.1]]),
                        b=np.array([[0.035, 0.45, 0.05], [0.040, 0.40, 0.05], [0.045, 0.35, 0.05]]))
    return SimpleNamespace(qz=np.array(qz, float), r=np.array(r, float), joins=[j])


def test_a_new_scan_point_in_the_overlap_moves_r_there_and_removes_no_point():
    before = _atlas([0.030, 0.035, 0.040, 0.045], [1.0, 0.9, 0.8, 0.7], 2.0)
    after = _atlas([0.030, 0.035, 0.040, 0.045], [1.0, 0.8978, 0.8, 0.70014], 2.0002)
    said = A.drop_effect(before, after, 0, [0])
    assert said.startswith('Join 1: left out S# 7 at Qz 0.0350.')
    assert 'No point left the curve' in said and 'R at Qz 0.0350 moved −0.24 %' in said
    assert "The join's factor moved +0.01 %" in said


def test_a_row_of_the_curve_so_far_left_out_removes_its_qz():
    before = _atlas([0.030, 0.035, 0.040, 0.045], [1.0, 0.9, 0.8, 0.7], 2.0)
    after = _atlas([0.030, 0.040, 0.045], [1.0, 0.8, 0.7], 2.0)
    said = A.drop_effect(before, after, 0, [-2])
    assert said.startswith('Join 1: left out S# 6 (so far) at Qz 0.0350.')
    assert 'The point at Qz 0.0350 left the curve (4 → 3 points).' in said
    assert 'factor' not in said                      # unchanged: not said


def test_the_rows_say_what_leaving_them_out_does():
    j = _atlas([0.030], [1.0], 2.0).joins[0]
    assert A.row_effect(j, 'b', 0) == A.AVERAGED_IN            # 0.035 <= curve a's last Qz (0.040)
    assert A.row_effect(j, 'b', 2) == A.OWN_ROW                # 0.045 beyond it: its own point
    assert A.row_effect(j, 'a', 1) == A.DROPS_QZ_SHARED        # curve a's 0.035, scan b has a point there
    assert A.row_effect(j, 'a', 0) == A.OWN_ROW


@pytest.mark.parametrize('drops', [None, []])
def test_no_drop_says_nothing(drops):
    a = _atlas([0.03], [1.0], 2.0)
    assert A.drop_effect(a, a, 0, drops) == ''
