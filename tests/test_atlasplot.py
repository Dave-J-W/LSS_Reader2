"""The reflectivity atlas drawn (#449, atlasplot): every preset and error display draws, a click on a point or a join
band maps back to it, a curve without scans draws its tracks as "no data", the parts' colours are the error budget's.

NX school scans 6-9 (public); headless figures."""
import os
from types import SimpleNamespace

import numpy as np
import pytest
from matplotlib.figure import Figure

import atlasplot as P
from lss_core import atlas as A
from lss_core.experiment import Experiment

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


@pytest.fixture(scope='module')
def nx():
    exp = Experiment(NX)
    return A.atlas(exp, exp.reflectivity([6, 7, 8, 9]), label='S# 6-9')


def _texts(fig):
    return [t.get_text() for ax in fig.axes for t in ax.texts]


@needs_nx
@pytest.mark.parametrize('errors', [k for k, _ in P.ERRORS])
@pytest.mark.parametrize('rrf', [False, True])
def test_every_error_display_draws(nx, errors, rrf):
    fig = Figure(figsize=(8, 8))
    picks = P.draw(fig, nx, P.DETAIL.but(errors=errors, rrf=rrf))
    assert len(fig.axes) >= 1 + len(P.TRACKS)
    assert fig.axes[0].get_ylabel() == ('R/R_F' if rrf else 'R')
    assert sum(len(idx) for _, idx in picks.points.values()) == len(nx.qz)     # every point pickable once
    fig.canvas.draw()


@needs_nx
def test_the_detail_preset(nx):
    fig = Figure(figsize=(8, 9))
    picks = P.draw(fig, nx, P.DETAIL)
    assert len(picks.joins) == 3
    assert {'J1', 'J2', 'J3'} <= set(_texts(fig))
    assert any(t.startswith('Qoff edge') for ax in fig.axes for c in ax.child_axes for t in
               [x.get_text() for x in c.texts] for t in t.split('\n'))
    # each lane's name inside it, its own tag chained after it as a second text ("· tag"), no y label outside (the
    # owner's m882rf choice, 2026-12-25; two texts so that each stays a short label)
    assert [ax.get_ylabel() for ax in fig.axes[1:] if ax.get_ylabel()] == []
    lanes = [[t for t in ax.texts if t.get_gid() == P.LANE_LABEL] for ax in fig.axes[1:]]
    lanes = [ts for ts in lanes if ts]                                  # not the spot track's tilt axis
    assert [ts[0].get_text() for ts in lanes] == [lab for _, lab in P.TRACKS]
    tags = {ts[0].get_text(): ts[1].get_text() for ts in lanes if len(ts) > 1}
    assert tags['Slits'] == '· gap (mm) S1 —  S2 --  ▼ moved' and tags['Dose'] == '· dose, photons (running sum)'
    assert tags['Spot'] == '· Sample_X —  Tilt ⋯ (right)'
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    r = canvas.get_renderer()
    for ts in lanes:                                                    # a tag never overlaps its name
        for a, b in zip(ts, ts[1:]):
            assert b.get_window_extent(r).x0 >= a.get_window_extent(r).x1, (a.get_text(), b.get_text())
    shared = [line for line, (d, idx) in picks.points.items() if line.get_fillstyle() == 'left']
    assert sum(len(picks.points[line][1]) for line in shared) == 9      # the points two scans share: half and half


@needs_nx
def test_a_click_maps_to_its_point_and_join(nx):
    fig = Figure()
    picks = P.draw(fig, nx, P.DETAIL.but(tracks=()))
    line, (d, idx) = next(iter(picks.points.items()))
    hit = picks.at(SimpleNamespace(artist=line, ind=np.array([2])))
    assert hit == ('point', 0, int(idx[2]))
    span, (d, j) = next(iter(picks.joins.items()))
    assert picks.at(SimpleNamespace(artist=span)) == ('join', 0, j)
    assert picks.at(SimpleNamespace(artist=fig.axes[0])) is None


def test_a_curve_alone_draws_no_data_tracks():
    q = np.linspace(0.02, 0.3, 40)
    a = A.from_curve(q, np.exp(-30 * q), 0.02 * np.exp(-30 * q), label='saved')
    fig = Figure(figsize=(8, 8))
    P.draw(fig, a, P.DETAIL)
    texts = _texts(fig)
    assert any(t.startswith('no ') for t in texts)
    assert 'Errors' in texts and '· σ/R %, total' in texts           # no parts known: the total alone
    fig.canvas.draw()


@needs_nx
def test_the_comparison_view(nx):
    q = nx.qz
    other = A.from_curve(q, nx.r * 1.02, nx.sigma, label='×1.02')
    fig = Figure(figsize=(8, 6))
    P.draw(fig, [nx, other], P.COMPARE)
    assert len(fig.axes) == 2 and fig.axes[1].get_ylabel().startswith('÷')
    ratio = [line for line in fig.axes[1].lines if len(line.get_xdata()) > 2][0].get_ydata()
    assert np.allclose(ratio, 1.02, rtol=1e-9)
    assert not P.COMPARE.joins and not P.COMPARE.tracks and not P.COMPARE.inset


def test_the_parts_colours_are_the_error_budgets():
    import errorwindow
    from lss_core import error_budget
    assert tuple(P.PART_ORDER) == tuple(error_budget.PARTS)
    assert all(P.PART_COLOURS[n] == errorwindow.COLOURS[n] for n in P.PART_ORDER)


def test_a_join_band_takes_its_worst_flag():
    def j(damage=False, **check):
        c = SimpleNamespace(p29=None, z=None, moved={}, slits={})
        c.__dict__.update(check)
        return SimpleNamespace(damage=damage, check=c)
    assert P.join_kind(j(damage=True, slits={'S1T': 0.1})) == 'damage'
    assert P.join_kind(j(z=4.0, slits={'S1T': 0.1})) == 'step'
    assert P.join_kind(j(moved={'Sample_X': 1.0}, slits={'S1T': 0.1})) == 'moved'
    assert P.join_kind(j(slits={'S1T': 0.1})) == 'slit'
    assert P.join_kind(j()) == 'ok'
