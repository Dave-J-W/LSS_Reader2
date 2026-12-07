"""#501 and #498: where a pinhole GID map's features are, and how sure a fitted in-plane centre is.

#501: a bin's ΣN/ΣW is the intensity at its pixels' mean 2θ, which sat off the bin's centre (0.08 bin, median on NX) when
the Det_Th steps are commensurate with the column pitch (the synthetic #483 sets step 0.1° = 2.75 bins): every
rod's fitted centre sat 0.0024° low, 3 to 6 times its fit σ. ``join_levels`` now puts each cell's value on its
bin's centre. #498: the map is made at one S4-detector distance; a fitted centre takes that distance's error,
|∂2θ/∂D|·σ_D (``gid.centre_distance_error``), and the window adds it to the centre's σ.
Measured 2026-12-07 on the synthetic sets of tests/synthetic/gid_pinhole.py (noise-free, the true 271 mm): the
rods' fitted centres sit within 0.00012° of the true ones (0.0024° before), and they move with the distance at
−0.00127 to −0.00215°/mm against the analytic −0.00128 to −0.00189 (docs/notes/2026-12-07-gid-bin-centres.md).
"""
import dataclasses
import math
import os
import shutil
import sys
import tempfile

import numpy as np
import pytest

from lss_core import gid as gm, pinhole as ph
from lss_core.experiment import Experiment
from synthetic import gid_pinhole as gp

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'tools'))
import gid_method_survey as survey  # noqa: E402

NR, NC = 487, 195
RODS = tuple(r.centre_deg for r in gp.RodTruth().rods)


def _geom(dth_deg, beta0_deg=0.0, d_p=271.0):
    return ph.FrameGeometry(dth=math.radians(dth_deg), alpha=math.radians(0.09), beta0=math.radians(beta0_deg),
                            c0=47.0, r0=53.0, d_sample=551.0, d_pinhole=d_p, g_l3=556.0, wavelength=1.24)


def _level(dths, beta0_deg, truth, monitor=1e6):
    """Frames of one Qz level with the expected counts M · truth(2θ, β) at every pixel's exact angles."""
    out = []
    for d in dths:
        g = _geom(d, beta0_deg)
        tt, bb = (np.degrees(a) for a in ph.pixel_angles(g, np.arange(NR), np.arange(NC)))
        out.append(ph.PinholeFrame(monitor * truth(tt, bb), monitor, g,
                                   (2.0, 0.1, 0.2, math.radians(0.09), 551.0, 271.0), (3.0, 14.0), 678.0, 1))
    return out


def _peak(r, centre):
    import types
    return survey.peak_of_map(types.SimpleNamespace(x=r.x, y=r.y, data=r.data, err=r.err), centre)


def test_a_column_moves_with_the_distance_as_the_flat_detector_says():
    """∂2θ/∂D_p of every column is −sin δ cos δ / D_p (δ the column's angle from the arm) on the flat detector at
    the direct-beam row, to 1e-5 relative (the central difference's (0.5 mm / D_p)² = 3e-6); zero without a pinhole
    (Det_Th ≤ 1°), where D_p is not used."""
    g = _geom(16.0)
    per = ph.two_theta_per_mm(g, NC)
    d = ph.column_two_theta(NC, g) - g.dth
    assert per == pytest.approx(np.degrees(-np.sin(d) * np.cos(d) / g.d_pinhole), rel=1e-5, abs=1e-12)
    assert per[47] == pytest.approx(0.0, abs=1e-12) and per[100] < 0 < per[10]
    assert ph.two_theta_per_mm(g, NC, angles='per_axis') == pytest.approx(per, rel=1e-6, abs=1e-12)
    assert np.all(ph.two_theta_per_mm(_geom(0.5), NC) == 0)


def test_a_linear_intensity_lands_on_the_bins_centres():
    """#501: an intensity linear in 2θ, frames stepped by 0.1° (2.75 bins: the pixels fall at four phases in the
    bins). Each bin's ΣN/ΣW is the intensity at its pixels' mean 2θ, off the centre by up to 0.1 bin; the joined
    map holds the intensity at the bins' centres (on the join's own scale), to 2e-6, for one level and two."""
    truth = lambda t, b: 1e-4 * (1 + 0.1 * (t - 16.0)) + 0 * b          # positive over the whole map
    a = _level(np.arange(14.0, 17.01, 0.1), 0.09, truth)
    b = _level(np.arange(15.0, 18.51, 0.1), 3.0, truth)
    edges = ph.shared_edges(a + b)
    infos = [ph.level_map(x, 15, 486, response='none', area=False, pol=False, edges=edges)[4] for x in (a, b)]
    for lv in infos:
        k = lv['keep']
        off = np.where(lv['all_weights'][k] > 0, lv['all_offset_weights'][k] / lv['all_weights'][k], np.nan)
        assert np.nanmax(np.abs(off)) > 0.03 * (edges[1] - edges[0])        # the pixels are off the centres
    for levels in (infos[:1], infos):
        tt, beta, I, S, info = ph.join_levels(levels)
        m = np.mean([lv['mean_monitor'] for lv in levels])
        raw = info['sum_counts'] / info['sum_weights'] * m                   # ΣN/ΣW, as before #501
        at = tt[:, None] + info['two_theta_offset']                          # where it is: the pixels' mean
        moved = truth(at, 0.0) / truth(tt, 0.0)[:, None] - 1
        assert np.nanmax(np.abs(moved)) > 1e-4                               # what the offset did
        # on the centres, on the join's own scale (its fitted factor is 1 within its error, not exactly); the
        # first and the last bin keep their values
        inner = slice(1, -1)
        assert I[inner] == pytest.approx((raw / (1 + moved))[inner], rel=2e-6, nan_ok=True)   # measured 7e-7
        assert np.array_equal(I[[0, -1]], raw[[0, -1]], equal_nan=True)
        assert info['two_theta_offset'].shape == I.shape
        per = info['two_theta_per_mm']['per_mm']
        assert per.shape == tt.shape and np.all(np.abs(per) < 0.03)


def test_the_counts_and_the_counting_part_are_as_before():
    """#501 moves the values only: the counts summed, the weights and the counting part are the cells' own (I21,
    #448); the join parts are relative errors of the value and follow it; σ is still rebuilt from its parts. The
    first and the last bin keep their values."""
    truth = lambda t, b: 2e-4 * (1 + 2 * np.exp(-((t - 16.5) / 0.3) ** 2)) * (1 + 0.1 * b)
    a = _level(np.arange(14.0, 17.01, 0.1), 0.09, truth)
    b = _level(np.arange(15.0, 18.51, 0.1), 3.0, truth)
    edges = ph.shared_edges(a + b)
    infos = [ph.level_map(x, 15, 486, response='none', area=False, pol=False, edges=edges)[4] for x in (a, b)]
    tt, beta, I, S, info = ph.join_levels(infos, 'union')
    assert info['sum_counts'].sum() == pytest.approx(sum(lv['all_counts'][lv['keep']].sum() for lv in infos))
    off = [lv.pop('all_offset_weights') for lv in infos]                      # a level made before #501
    t0, b0, I0, S0, i0 = ph.join_levels(infos, 'union')
    for lv, o in zip(infos, off):
        lv['all_offset_weights'] = o
    assert i0['two_theta_offset'] is None and i0['two_theta_per_mm'] is None
    assert np.array_equal(tt, t0) and np.array_equal(info['counting_err'], i0['counting_err'], equal_nan=True)
    assert np.array_equal(I[[0, -1]], I0[[0, -1]], equal_nan=True)
    moved = np.isfinite(I) & np.isfinite(I0) & (I0 != 0)
    ratio = I[moved] / I0[moved]
    assert 0 < np.max(np.abs(ratio - 1)) < 0.05                            # a few % on the flanks at most
    assert info['join_err'][moved] == pytest.approx(i0['join_err'][moved] * ratio, rel=1e-12)
    c, j, u = gm.error_parts(info, S.T.shape)
    ok = np.isfinite(S.T)
    assert np.allclose(np.sqrt(c ** 2 + gm.cell_floor(c, u) ** 2 + j ** 2)[ok], S.T[ok], rtol=1e-12)


@pytest.fixture(scope='module')
def noise_free():
    """The #483 generator's two-level set, expected counts, header right (271 mm), NX's beam."""
    root = tempfile.mkdtemp(prefix='gid501_')
    try:
        spec, truth = gp.make_set(root, levels=2, points=41, seed=None, level_scales=[1.0, 0.8], header_dp=271.0,
                                  beam=gp.NX_BEAM)
        e = Experiment(spec)
        base = gm.GIDParams.for_detector((487, 195), distance='header')
        out = {dd: e.gid(truth.scan_numbers(), params=dataclasses.replace(base, pinhole_distance_mm=dd))
               for dd in (270.5, 271.0, 271.5)}
        yield truth, out
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_the_rods_are_fitted_where_they_are(noise_free):
    """#501: on the true distance the rods' fitted centres sit within 0.0003° of the true ones (measured: 0.00011°
    and 0.00010°; 0.0024° low before #501, 3 to 6 times a rod's σ on Poisson counts). The truth binned as the
    reader bins it, on the bins' centres, is fitted within 1e-5° of them."""
    truth, maps = noise_free
    r = maps[271.0]
    ref = truth.binned_map(r.x, r.y)
    for c in RODS:
        assert _peak(r, c)[0] == pytest.approx(c, abs=3e-4)
        assert _peak(dataclasses.replace(r, data=ref), c)[0] == pytest.approx(c, abs=1e-5)
    ok = np.isfinite(r.data) & np.isfinite(ref) & (ref > 0)
    rel = r.data[ok] / ref[ok]
    assert np.percentile(rel, 99) - np.percentile(rel, 1) < 0.1


def test_a_centre_moves_with_the_distance_as_the_patch_says(noise_free):
    """#498: the rods' centres fitted at 271 ± 0.5 mm move by the patch's ∂2θ/∂D (``gid.distance_per_mm``) within
    20 % (measured: 1 % and 6 %), smoothly now that the bins' values sit on their centres (#501)."""
    truth, maps = noise_free
    for c in RODS:
        slope = (_peak(maps[271.5], c)[0] - _peak(maps[270.5], c)[0]) / 1.0
        per = gm.distance_per_mm(maps[271.0].info['join'], c)
        assert per < 0 and slope == pytest.approx(per, rel=0.2)


def test_a_centres_distance_error_in_angles_and_in_q(noise_free):
    """The σ a centre takes from the distance: |∂2θ/∂D|·σ_D in 2θ; in Qxy the same through dQxy/d2θ (checked
    against a central difference of the Q mapping); None where the distance's error is not known (the header's
    or a typed distance) unless one is given."""
    truth, maps = noise_free
    r = maps[271.0]
    ji = dict(r.info['join'], distance=dict(source='calibrated', distance_mm=271.0, error_mm=0.3))
    c = RODS[0]
    sd = gm.centre_distance_error(ji, c)
    assert sd == pytest.approx(abs(gm.distance_per_mm(ji, c)) * 0.3, rel=1e-12) and sd > 0
    assert gm.centre_distance_error(r.info['join'], c) is None                      # the header's distance
    assert gm.centre_distance_error(r.info['join'], c, error_mm=0.3) == pytest.approx(sd, rel=1e-12)
    assert gm.centre_distance_error(None, c) is None and gm.centre_distance_error({}, c, error_mm=0.3) is None
    alpha, lam, beta = r.alpha, r.wavelength, 0.4

    def qxy(tt):
        k0 = 2 * np.pi / lam
        ca, cb = np.cos(alpha), np.cos(np.radians(beta))
        return k0 * np.sqrt(ca ** 2 + cb ** 2 - 2 * ca * cb * np.cos(np.radians(tt)))
    q = qxy(c)
    sq = gm.centre_distance_error(ji, q, 'Q', alpha, lam, beta)
    dq = (qxy(c + 1e-5) - qxy(c - 1e-5)) / 2e-5
    assert sq == pytest.approx(abs(dq) * sd, rel=1e-5)
    k0 = 2 * np.pi / lam
    qz = k0 * (np.sin(alpha) + np.sin(np.radians(beta)))
    assert gm.cut_beta((qz - 0.01, qz + 0.01), alpha, lam) == pytest.approx(beta, abs=1e-9)
    res = dataclasses.replace(r, info=dict(r.info, join=ji))
    assert res.distance_error(c, axes='Angles') == pytest.approx(sd, rel=1e-12)
    assert res.distance_error(q, (qz - 0.01, qz + 0.01)) == pytest.approx(sq, rel=1e-9)


@pytest.mark.slow
def test_calibrated_rods_lie_within_two_sigma_of_the_truth_with_the_distance_in_it():
    """#498 with #501, on Poisson counts: 12 synthetic sets under NX's beam with the header 5 mm short, patched at
    the calibrated distance (the default). Both rods' centres lie within 2σ of the true ones in at least 80 % of
    the 24 cases once the distance's error is in σ (#498 probe on 180 sets: see docs/studies/gid_defaults_483)."""
    from PyQt5.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    inside, n = 0, 0
    for seed in range(101, 113):
        root = tempfile.mkdtemp(prefix='gid498_')
        try:
            spec, truth = gp.make_set(root, levels=2, points=41, seed=seed, level_scales=[1.0, 0.8],
                                      header_dp=266.0, beam=gp.NX_BEAM)
            r = Experiment(spec).gid(truth.scan_numbers(), params=gm.GIDParams.for_detector((487, 195)))
            assert r.info['join']['distance']['source'] == 'calibrated'
            for c in RODS:
                p = _peak(r, c)
                sd = gm.centre_distance_error(r.info['join'], p[0])
                assert sd is not None and sd > 0
                n += 1
                inside += abs(p[0] - c) < 2 * math.hypot(p[1], sd)
        finally:
            shutil.rmtree(root, ignore_errors=True)
    assert n == 24 and inside >= 0.8 * n
