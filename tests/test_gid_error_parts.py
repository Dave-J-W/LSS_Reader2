"""#245 (from Reflection guy's #244): a pinhole GID map's error has two parts,
counting and the level-join factors', and the join part is common to every
cell of a level. So an integral or a cut adds it linearly:
√(Σ counting² + (Σ join)²), not √Σσ². Per bin the parts rebuild the map's σ
exactly; with no join error the integrals are √Σ counting² as before.

#448: a cell of 0-3 counts adds one count's variance to its σ (σ² = counting² + floor² + join², ``gid.cell_floor``;
before, a cell that counted nothing had σ 0). A sum adds one count once, where the sum itself holds under 3.5
counts (``gid.block_floor``), not each faint cell's: so √Σσ² over the map's σ is now larger than a sum's σ
wherever faint cells are summed, and the comparisons below are made with the cells' σ without the one count. On
the Q grid the floor is the rest of the interpolated σ, so a cut one row wide is that row's σ."""
import dataclasses

import numpy as np
import pytest

from lss_core import gid
from lss_core.experiment import Experiment

SPEC = 'sample_data/NX_school/2026sep/20260923'


@pytest.fixture(scope='module')
def nx():
    # the map as before #483 (response fitted, the header's distance): this file's numbers are #245's and #448's,
    # not the defaults'
    return Experiment(SPEC).gid([11, 12], params=dict(gid.BEFORE_483))     # two Qz levels, one join (1.088 ± 0.014)


def test_the_parts_rebuild_each_bins_error(nx):
    c, j, u = gid.error_parts(nx.info['join'], np.shape(nx.data))
    ok = np.isfinite(nx.err)
    fl = gid.cell_floor(c, u)
    assert np.allclose(np.sqrt(c ** 2 + fl ** 2 + j ** 2)[ok], nx.err[ok], rtol=1e-12)
    assert np.nanmax(j) > 0 and np.all(j[np.isfinite(j)] >= 0)
    assert gid.error_parts(nx.info['join'], (3, 3)) is None and gid.error_parts(None) is None
    old = dict(nx.info['join'])
    del old['one_count_err']
    assert len(gid.error_parts(old, np.shape(nx.data))) == 2                # a map made before #448


def test_no_cell_has_sigma_zero_and_a_faint_cell_gets_one_count(nx):
    """#448: NX 11 + 12 had σ 0 in 8540 of its 53262 cells (16.0 %), every one a cell that counted nothing. Now
    none; a cell of 0-3 counts has σ = √(ΣN + 1)/ΣW × the mean monitor (+ the join part), one of 4 or more as
    before."""
    c, j, u = gid.error_parts(nx.info['join'], np.shape(nx.data))
    ok = np.isfinite(nx.data)
    assert int(ok.sum()) == 53262
    assert int((ok & (np.sqrt(c ** 2 + j ** 2) == 0)).sum()) == 8540          # before
    assert not (nx.err[ok] == 0).any() and np.all(nx.err[ok] > 0)
    var = (c / u) ** 2                                  # the cell's counting variance in counts² (its counts)
    for k in range(6):
        cell = ok & (np.round(var) == k)
        want = np.sqrt(var[cell] + (1.0 if k <= 3 else 0.0)) * u[cell]
        assert cell.any() and np.allclose(np.sqrt(nx.err[cell] ** 2 - j[cell] ** 2), want, rtol=1e-9), k


def test_integrals_add_the_join_part_linearly(nx):
    """NX 11+12: integrated over β (h) the error is 4.3 % larger than √Σσ²
    (median; max 6.1 %), over 2θ (v) at most 1.7 % (as measured, 2026-11-29;
    #244 found 4 % and 6 %). √Σσ² of the cells' σ without #448's one count:
    the faintest sum holds 9.95 counts, so none adds its own."""
    p = nx.products('Angles')
    c, j, u = p['err_parts']['counting'], p['err_parts']['join'], p['err_parts']['one_count']
    cell = np.sqrt(c ** 2 + j ** 2)
    hq = np.sqrt(np.sum(cell ** 2, axis=0))
    vq = np.sqrt(np.sum(cell ** 2, axis=1))
    rh, rv = p['h'][:, 2] / hq, p['v'][:, 2] / vq
    rh, rv = rh[np.isfinite(rh)], rv[np.isfinite(rv)]
    assert np.all(rh >= 1 - 1e-12) and np.all(rv >= 1 - 1e-12)
    assert 1.03 < np.median(rh) < 1.06 and rh.max() < 1.08 and rv.max() < 1.03
    assert not np.any(gid.block_floor(c, u, 0) > 0) and not np.any(gid.block_floor(c, u, 1) > 0)
    assert np.allclose(p['h'][:, 2], np.sqrt(np.sum(c ** 2, axis=0) + np.sum(j, axis=0) ** 2), equal_nan=True)
    assert 'one_count' in nx.products('Q')['err_parts']


def test_cuts_use_it_and_nothing_else_changes(nx):
    q = nx.products('Q')
    cut = nx.cut('Q H', (0.0, 0.3))
    y = q['y'][:, 0]
    ini, fin = np.where(y >= 0.0)[0][0], np.where(y <= 0.3)[0][-1]
    c, j = q['err_parts']['counting'][ini:fin], q['err_parts']['join'][ini:fin]
    assert np.allclose(cut[:, 2], np.sqrt(np.sum(c ** 2, axis=0) + np.sum(j, axis=0) ** 2), equal_nan=True)
    assert np.allclose(cut[:, 1], np.sum(q['data'][ini:fin], axis=0), equal_nan=True)     # the sums do not change
    # #448, the code review of c95eba25: a cut one row wide is that row's σ on the Q grid too. The parts are
    # interpolated one by one, and their quadrature sum is not the interpolated σ (it is at most that), so the
    # Q grid's floor is the rest of σ; with the Angles floor interpolated, the ratio fell to 0.71
    e, ep = np.asarray(q['err'], float), q['err_parts']
    assert np.all(ep['floor'][np.isfinite(ep['floor'])] >= 0)
    for i in range(0, e.shape[0], 7):
        s = gid.summed_error(e[i:i + 1], gid.cut_parts(ep, np.s_[i:i + 1, :]), 0)
        ok = np.isfinite(e[i]) & (e[i] > 1e-9)
        assert np.allclose(s[ok], e[i][ok], rtol=1e-9), i
    for k in range(0, e.shape[1], 11):                                  # one column, along Qxy (a V cut)
        s = gid.summed_error(e[:, k:k + 1], gid.cut_parts(ep, np.s_[:, k:k + 1]), 1)
        ok = np.isfinite(e[:, k]) & (e[:, k] > 1e-9)
        assert np.allclose(s[ok], e[:, k][ok], rtol=1e-9), k
    # a range that holds no row: zeros, as before #448 (the second review: it raised ValueError)
    assert np.all(nx.cut('Q H', (y[403], y[403]))[:, 2] == 0)
    e = np.ones((3, 4))
    assert np.array_equal(gid.summed_error(e, None, 0), np.sqrt(3.0) * np.ones(4))
    assert np.allclose(gid.summed_error(e, (e, np.zeros_like(e)), 0), np.sqrt(3.0))       # no join error: as before
    assert np.allclose(gid.summed_error(e, (np.zeros_like(e), e), 0), 3.0)                # all join: linear


def test_a_sum_adds_one_count_once_where_it_is_faint():
    """#448: with (counting, join, one_count), a block whose counting variance is under 3.5 counts² gets one
    count's variance once, at the block's largest one-count σ, not one per faint cell (tests/tools/gid_low_counts.py,
    slide 2: one count per faint cell reads sums of many faint cells several times too large)."""
    u = np.full((16, 3), 0.5)                          # one count is 0.5 in map units in every cell
    c = np.zeros((16, 3))
    c[0, 1] = 0.5                                      # column 1: one count in all
    c[:, 2] = 0.5                                      # column 2: one count in every cell, 16 in all
    j = np.zeros_like(c)
    s = gid.summed_error(None, (c, j, u), 0)
    assert s[0] == pytest.approx(0.5)                  # nothing counted: one count (before #448: 0)
    assert s[1] == pytest.approx(0.5 * np.sqrt(2))     # one count: √(1 + 1)
    assert s[2] == pytest.approx(0.5 * 4)              # 16 counts: √16, nothing added
    per_cell = np.sqrt(np.sum(c ** 2 + gid.cell_floor(c, u) ** 2, axis=0))
    assert per_cell[0] == pytest.approx(0.5 * 4)       # per cell, the empty block would read 16 counts' σ
    # unequal weights: one count at the block's largest one-count σ, so that while a sum stays under 3.5 counts a
    # cell added to it never shrinks its error (the code review of c95eba25: with the mean weight, an empty cell of
    # u = 1 read σ 1.0 alone and 0.002 beside an empty, well exposed one of u = 0.001). Past 3.5 counts the count
    # goes, as a single cell's does (the second review: 3 counts at u = 1 and an empty cell of u = 1 read 2.00, and
    # 1.80 with a cell of 1 count at u = 0.5 added; C123 measures that such sums still cover)
    z = np.zeros((1, 1))
    assert gid.summed_error(None, (z, z, np.ones((1, 1))), 0)[0] == pytest.approx(1.0)
    u2, c2 = np.array([[1.0], [0.001]]), np.zeros((2, 1))
    assert gid.summed_error(None, (c2, np.zeros_like(c2), u2), 0)[0] == pytest.approx(1.0)
    assert gid.block_floor(c2, np.full((2, 1), np.nan), 0)[0] == 0                       # no weight known: none
    c3, u3 = np.array([[np.sqrt(3.0), 0.0, 0.5]]).T, np.array([[1.0, 1.0, 0.5]]).T        # 3 counts, 0, 1
    assert gid.summed_error(None, (c3[:2], np.zeros((2, 1)), u3[:2]), 0)[0] == pytest.approx(2.0)   # √(3 + 1)
    three = gid.summed_error(None, (c3, np.zeros((3, 1)), u3), 0)[0]                    # 4 counts: no count added
    assert three == pytest.approx(np.sqrt(3.0 + 0.25)) and three < 2.0                   # as coded: 1.80
    # a block of no cells (a cut whose range holds no row; the second review: it raised ValueError) adds nothing
    assert np.array_equal(gid.block_floor(np.zeros((0, 3)), np.zeros((0, 3)), 0), np.zeros(3))
    assert np.array_equal(gid.summed_error(None, (np.zeros((0, 3)),) * 3, 0), np.zeros(3))
    # a block of one cell is that cell: its own floor where given (on the Q grid, what σ holds beyond counting
    # and join)
    assert gid.block_floor(z, np.ones((1, 1)), 0, floor=np.full((1, 1), 0.3))[0] == pytest.approx(0.3)
    assert len(gid.cut_parts(dict(counting=c, join=j, one_count=u, floor=u), np.s_[0:4, :])) == 4
    assert len(gid.cut_parts(dict(counting=c, join=j, one_count=u), np.s_[0:4, :])) == 3
    assert len(gid.cut_parts(dict(counting=c, join=j), np.s_[0:4, :])) == 2 and gid.cut_parts(None, 0) is None


def test_a_map_without_join_error_and_the_legacy_patch_are_unchanged():
    exp = Experiment(SPEC)
    one = exp.gid([11])                                   # one level: no join
    p = one.products('Angles')
    c, j, u = p['err_parts']['counting'], p['err_parts']['join'], p['err_parts']['one_count']
    assert not np.nanmax(j) > 0
    # √Σ counting², as before #448 (√Σσ² then: σ was the counting part alone); its sums hold 3.5 counts or more
    assert not np.any(gid.block_floor(c, u, 0) > 0)
    assert np.allclose(p['h'][:, 2], np.sqrt(np.sum(c ** 2, axis=0)), equal_nan=True)
    legacy = exp.gid([11], params=dataclasses.replace(gid.GIDParams.for_detector((487, 195)), pinhole=False))
    q = legacy.products('Angles')
    assert 'err_parts' not in q
    assert np.allclose(q['h'][:, 2], np.sqrt(np.sum(legacy.err ** 2, axis=0)), equal_nan=True)


@pytest.mark.gui
def test_the_window_uses_the_parts(window, qapp, recorder, tmp_path, nx):
    import sweep
    window.openSpecFile(fname=SPEC)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [10, 11])
    sweep._select_images(window, qapp)
    window.gidParams = dataclasses.replace(window.gidParams, **gid.BEFORE_483)    # as the fixture's map
    window.gidPatchPushButton.click()
    qapp.processEvents()
    assert window.gidPinholeMap and window.gidErrorParts() is not None
    p = window.gidProducts('Angles')
    assert np.allclose(p['h'][:, 2], nx.products('Angles')['h'][:, 2], rtol=1e-9, equal_nan=True)
    assert recorder.exceptions == []
