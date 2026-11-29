"""#245 item 4: a pinhole GID map's error split for the error-contributions
window (lss_core.error_budget.gid), as Reflection guy specified
(docs/notes/2026-11-29-error-contributions-gid-tab.md §3)."""
import dataclasses

import numpy as np
import pytest

from lss_core import error_budget as eb, gid as gidmod
from lss_core.experiment import Experiment

SPEC = 'sample_data/NX_school/2026sep/20260923'


@pytest.fixture(scope='module')
def nx():
    return Experiment(SPEC).gid([11, 12])


def test_the_parts_add_in_every_bin_and_in_the_integrals(nx):
    b = eb.gid(nx)
    ok = np.isfinite(b.err)
    assert np.allclose(np.sqrt(sum(b.parts[n] ** 2 for n in eb.GID_PARTS))[ok], b.err[ok], rtol=1e-12)
    assert np.allclose(sum(b.shares(n) for n in eb.GID_PARTS)[ok & (b.err > 0)], 1.0)
    p = nx.products('Angles')
    for k in ('h', 'v'):
        i = getattr(b, k)
        assert np.allclose(i['total'], p[k][:, 2], equal_nan=True) and np.allclose(i['sum'], p[k][:, 1], equal_nan=True)
        assert np.allclose(i['total'], np.sqrt(i['counting'] ** 2 + i['level_joins'] ** 2), equal_nan=True)
        assert np.allclose(i['total'], np.sqrt(i['counting'] ** 2 + i['joins'] ** 2), equal_nan=True)
        assert np.allclose(i['joins'], i['level_joins'], equal_nan=True)          # NX: no scan joins


def test_nx_numbers_as_reflection_guy_measured(nx):
    """β-integrated (h), median over 2θ: counting 2.3 % of I, the join part 0.7 %
    added linearly against 0.04 % in quadrature (#244)."""
    h = eb.gid(nx).h
    k = np.isfinite(h['total']) & (h['sum'] > 0)
    med = {n: np.median(h[n][k] / h['sum'][k]) for n in ('counting', 'level_joins', 'level_joins_quadrature')}
    assert med['counting'] == pytest.approx(0.023, abs=0.002)
    assert med['level_joins'] == pytest.approx(0.007, abs=0.001)
    assert med['level_joins_quadrature'] < 0.001


def test_q_grid_and_refusal(nx):
    b = eb.gid(nx, 'Q')
    assert b.axes == 'Q' and 'regridded' in b.notes[0]
    assert not any('scan-join' in n for n in b.notes)          # propagated since 2026-11-29 (#245 item 2): a part
    assert set(b.parts) == set(eb.GID_PARTS) and not np.nanmax(b.parts['scan_joins']) > 0   # NX: one scan a level
    legacy = Experiment(SPEC).gid([11], params=dataclasses.replace(gidmod.GIDParams.for_detector((487, 195)),
                                                                    pinhole=False))
    with pytest.raises(ValueError):
        eb.gid(legacy)
