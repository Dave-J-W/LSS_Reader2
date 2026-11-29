"""#245 (from Reflection guy's #244): a pinhole GID map's error has two parts,
counting and the level-join factors', and the join part is common to every
cell of a level. So an integral or a cut adds it linearly:
√(Σ counting² + (Σ join)²), not √Σσ². Per bin the parts rebuild the map's σ
exactly; with no join error the integrals are √Σσ² as before."""
import dataclasses

import numpy as np
import pytest

from lss_core import gid
from lss_core.experiment import Experiment

SPEC = 'sample_data/NX_school/2026sep/20260923'


@pytest.fixture(scope='module')
def nx():
    return Experiment(SPEC).gid([11, 12])                 # two Qz levels, one join (1.088 ± 0.014)


def test_the_parts_rebuild_each_bins_error(nx):
    c, j = gid.error_parts(nx.info['join'], np.shape(nx.data))
    ok = np.isfinite(nx.err)
    assert np.allclose(np.sqrt(c ** 2 + j ** 2)[ok], nx.err[ok], rtol=1e-12)
    assert np.nanmax(j) > 0 and np.all(j[np.isfinite(j)] >= 0)
    assert gid.error_parts(nx.info['join'], (3, 3)) is None and gid.error_parts(None) is None


def test_integrals_add_the_join_part_linearly(nx):
    """NX 11+12: integrated over β (h) the error is 4.3 % larger than √Σσ²
    (median; max 6.1 %), over 2θ (v) at most 1.7 % (as measured, 2026-11-29;
    #244 found 4 % and 6 %)."""
    p = nx.products('Angles')
    hq = np.sqrt(np.sum(nx.err ** 2, axis=0))
    vq = np.sqrt(np.sum(nx.err ** 2, axis=1))
    rh, rv = p['h'][:, 2] / hq, p['v'][:, 2] / vq
    rh, rv = rh[np.isfinite(rh)], rv[np.isfinite(rv)]
    assert np.all(rh >= 1 - 1e-12) and np.all(rv >= 1 - 1e-12)
    assert 1.03 < np.median(rh) < 1.06 and rh.max() < 1.08 and rv.max() < 1.03
    c, j = p['err_parts']['counting'], p['err_parts']['join']
    assert np.allclose(p['h'][:, 2], np.sqrt(np.sum(c ** 2, axis=0) + np.sum(j, axis=0) ** 2), equal_nan=True)
    assert 'err_parts' in nx.products('Q')


def test_cuts_use_it_and_nothing_else_changes(nx):
    q = nx.products('Q')
    cut = nx.cut('Q H', (0.0, 0.3))
    y = q['y'][:, 0]
    ini, fin = np.where(y >= 0.0)[0][0], np.where(y <= 0.3)[0][-1]
    c, j = q['err_parts']['counting'][ini:fin], q['err_parts']['join'][ini:fin]
    assert np.allclose(cut[:, 2], np.sqrt(np.sum(c ** 2, axis=0) + np.sum(j, axis=0) ** 2), equal_nan=True)
    assert np.allclose(cut[:, 1], np.sum(q['data'][ini:fin], axis=0), equal_nan=True)     # the sums do not change
    e = np.ones((3, 4))
    assert np.array_equal(gid.summed_error(e, None, 0), np.sqrt(3.0) * np.ones(4))
    assert np.allclose(gid.summed_error(e, (e, np.zeros_like(e)), 0), np.sqrt(3.0))       # no join error: as before
    assert np.allclose(gid.summed_error(e, (np.zeros_like(e), e), 0), 3.0)                # all join: linear


def test_a_map_without_join_error_and_the_legacy_patch_are_unchanged():
    exp = Experiment(SPEC)
    one = exp.gid([11])                                   # one level: no join
    p = one.products('Angles')
    assert np.allclose(p['h'][:, 2], np.sqrt(np.sum(one.err ** 2, axis=0)), equal_nan=True)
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
    window.gidPatchPushButton.click()
    qapp.processEvents()
    assert window.gidPinholeMap and window.gidErrorParts() is not None
    p = window.gidProducts('Angles')
    assert np.allclose(p['h'][:, 2], nx.products('Angles')['h'][:, 2], rtol=1e-9, equal_nan=True)
    assert recorder.exceptions == []
