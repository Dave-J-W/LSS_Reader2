"""lss_core.plotstyle (#465 plan 4, task 5): the pure style of the 1D plots. The core must never import Qt or
``views`` (scripts import the core; main man, 2026-12-09), so this is checked in a fresh interpreter."""
import subprocess
import sys

import pytest

from lss_core import plotstyle as S


@pytest.fixture(autouse=True)
def _weight_restored():
    yield
    S.set_weight(2.0)


def test_importing_the_style_pulls_in_neither_qt_nor_views():
    code = ('import sys; import lss_core.plotstyle; '
            'bad = [m for m in sys.modules if m.split(".")[0] in ("PyQt5", "views")]; '
            'print("BAD", bad) if bad else print("OK")')
    out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, timeout=120)
    assert out.stdout.strip() == 'OK', out.stdout + out.stderr


def test_set_weight_rescales_and_weight_reads_it_back():
    assert S.weight() == 2.0 and S.LINE_LW == pytest.approx(1.2)
    S.set_weight(2.5)
    assert S.weight() == 2.5 and S.LINE_LW == pytest.approx(1.5) and S.FIT_LW == pytest.approx(2.5)


def test_weight_from_prefs_reads_the_saved_string_and_survives_junk():
    assert S.weight_from_prefs({'plot_line_weight': '2.5'}) == 2.5
    assert S.weight_from_prefs({'plot_line_weight': 'heavy'}) == 2.0
    assert S.weight_from_prefs({}) == 2.0


def test_a_non_finite_weight_gives_the_default():
    for bad in (float('nan'), float('inf'), float('-inf')):
        assert S.set_weight(bad) == 2.0 and S.LINE_LW == pytest.approx(1.2)
    assert S.weight_from_prefs({'plot_line_weight': 'nan'}) == 2.0
    assert S.weight_from_prefs({'plot_line_weight': 'inf'}) == 2.0
