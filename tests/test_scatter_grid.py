"""lss_core/fitcore/scatter.py: the Compton grid anchored at the beam (LSS_Reader2 #780, the task that makes the scatter
model continuous in the angle). Before #780 the grid was counted from the Compton energy E_C (np.arange from E_C - 3
keV), so it slid with the angle, while each water shell's Compton photons are cut off at a fixed energy (E0 less its
binding). A grid point crossing a cutoff switched a whole cell of that shell's photons on or off, and the model and
the deviance jumped: by 1.4e3 at one real scan's shape optimum, which stopped on such a step (card s95, the
private trail). Anchored at E0, the points do not move with the angle, and no point crosses a cutoff."""
import numpy as np
import pytest
from scipy.optimize import brentq

from fitstudies import mca_scatter as MS
from lss_core.fitcore import scatter as S
from synthetic import mca
from test_scatter import EDGE, drawn

DE = 0.01
SHELLS = {name: binding for name, _n, _orb, _w, binding in S.WATER_SHELLS}


def _grid_before_780(e0, ec, de):
    """The grid as before #780: every ``de`` from E_C - 3 keV, below min(E_C + 1, E0)."""
    return np.arange(ec - 3.0, min(ec + 1.0, e0), de)


@pytest.mark.parametrize('e0, angle', [(10.0, 98.3), (6.2, 98.3), (20.0, 150.0), (9.6, 45.0), (9.56, 95.0)])
def test_the_grid_counts_down_from_the_beam_in_whole_steps_over_the_old_span(e0, angle):
    ec = S.compton_energy(e0, angle)
    e1 = S.compton_grid(e0, ec, DE)
    k = (e0 - e1) / DE
    assert np.allclose(k, np.round(k), rtol=0, atol=1e-8)           # on the lattice e0 - k de
    assert np.all(np.diff(e1) > 0) and np.allclose(np.diff(e1), DE, rtol=0, atol=1e-9)
    top = min(ec + 1.0, e0)
    assert ec - 3.0 <= e1[0] < ec - 3.0 + DE and top - DE <= e1[-1] < top
    assert abs(len(e1) - len(_grid_before_780(e0, ec, DE))) <= 1      # the span before #780
    # half a degree later, every point but those that left at the far end is where it was, to the bit
    e2 = S.compton_grid(e0, S.compton_energy(e0, angle + 0.5), DE)
    assert len(np.intersect1d(e1, e2)) >= min(len(e1), len(e2)) - 30


def _angle_with_a_point_on(e0, binding, near=95.0):
    """The angle near ``near`` at which the grid before #780 put a point at ``e0`` - ``binding``: a shell's cutoff."""
    ec0 = S.compton_energy(e0, near)
    k = round((e0 - binding - (ec0 - 3.0)) / DE)
    want = e0 - binding + 3.0 - k * DE
    return brentq(lambda a: S.compton_energy(e0, a) - want, near - 5.0, near + 5.0, xtol=1e-12)


def _jump(model, p, ia, at, step=1e-6):
    """The model's largest change across ``at`` +- ``step`` degrees of angle, over its largest value: for a
    continuous model it shrinks with ``step`` (its slope, about 1e-8 relative at 1e-6 degrees here); a step in the
    model stays."""
    lo, hi = np.array(p, float), np.array(p, float)
    lo[ia], hi[ia] = at - step, at + step
    m1, m2 = model.mu(lo), model.mu(hi)
    return float(np.max(np.abs(m2 - m1)) / np.max(np.abs(m1)))


@pytest.mark.parametrize('shell', sorted(SHELLS))
def test_the_model_is_continuous_in_the_angle_where_the_old_grid_crossed_each_shell_s_cutoff(shell, monkeypatch):
    beam = EDGE - 0.1
    x, y, _, _ = drawn(beam, line=False)
    sm = S._Scatter(x, y, beam)
    p, _lo, _hi = sm.start()
    ia = sm.names.index('angle')
    at = _angle_with_a_point_on(beam, SHELLS[shell])
    smooth, finer = _jump(sm, p, ia, at), _jump(sm, p, ia, at, step=1e-7)
    monkeypatch.setattr(S, 'compton_grid', _grid_before_780)
    stepped = _jump(sm, p, ia, at)
    assert stepped > 1e3 * smooth and stepped > 1e-6, (shell, stepped, smooth)   # the old grid steps: the case is met
    assert smooth < 1e-7 and finer < 0.2 * smooth, (shell, smooth, finer)        # anchored: only its slope


def test_the_studies_model_takes_the_same_anchored_grid(monkeypatch):
    """fitstudies/mca_scatter.py's ScatterModel (the real-scatter study's copy of the model) sums on fitcore's grid."""
    e0 = 9.0
    beam = mca.Beam(energy=e0, angle=85.0, compton_model='shells')
    n = mca.spectrum({}, elastic=1e6, beam=beam, detector=mca.Detector(noise=0.11), background=1.0).expected
    sm = MS.ScatterModel(n, mca.CALIB, e0, lines=[])
    p, _lo, _hi = sm.start()
    ia = sm.names.index('angle')
    at = _angle_with_a_point_on(e0, SHELLS['O 2p'], near=85.0)
    smooth, finer = _jump(sm, p, ia, at), _jump(sm, p, ia, at, step=1e-7)
    monkeypatch.setattr(MS, 'compton_grid', _grid_before_780)
    assert _jump(sm, p, ia, at) > 1e3 * smooth and smooth < 1e-7 and finer < 0.2 * smooth
