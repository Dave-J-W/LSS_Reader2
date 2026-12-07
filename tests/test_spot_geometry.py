"""The 1M spot's geometry (#464; owner, 2026-12-07: "use the prior information (frames in sequence with
easy-to-find spot) and geometry (conic section) ... This doesn't need a study beyond proving that the geometry is
implemented properly").

The proof, in four parts:
- the specular ray's hit on the detector's plane (``reflectivity.specular_hit``) is D tan 2α on a plane square to
  the beam, lies on the 2α cone, and traces the cone's section, an ellipse of eccentricity sin τ / cos 2α, on a
  plane tilted τ;
- it agrees with the synthetic generator's own ray-plane solve (``pilatus1m.ray_hit``, three linear equations),
  written apart from it on purpose;
- the fit to a scan's spots (``fit_spot_model``) recovers the geometry that made them, and the prediction's spread
  (``spot_spread``) covers its error;
- ``SpotTrack`` puts every ROI on the spot through synthetic scans made by that geometry: a still 1M on a tilted
  plane with the sample rolled, and a followed scan whose stage starts late, with a strong streak and a brighter
  patch 39 px from the beam (#464 items 3, 4)."""
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'synthetic'))
from synthetic import pilatus1m as p1m        # noqa: E402
from lss_core import reflectivity as refl     # noqa: E402

D, LAM = 2000.0, 0.4


def test_a_plane_square_to_the_beam_meets_the_ray_at_D_tan_2alpha():
    two_a = refl.two_alpha(np.array([0.05, 0.3, 1.0]), LAM)
    across, along = refl.specular_hit(two_a, D)
    assert np.allclose(along, D * np.tan(two_a), rtol=1e-12) and np.allclose(across, 0, atol=1e-12)
    phi = math.radians(1.5)                                    # a rolled sample: the same distance, turned
    across, along = refl.specular_hit(two_a, D, roll=phi)
    assert np.allclose(across, D * np.tan(two_a) * math.sin(phi))
    assert np.allclose(along, D * np.tan(two_a) * math.cos(phi))
    assert refl.spot_model(0.05, LAM, D, (0, 0, 0, 0.0, 0))[0] == pytest.approx(refl.spot_shift(0.05, LAM, D))
    assert refl.spot_model(0.3, LAM, D, (0, 0, 0, 1.0, 0))[0] == pytest.approx(0, abs=1e-9)   # a followed stage


def test_on_a_tilted_plane_the_hits_trace_the_cones_section():
    """Every roll at one 2α: each hit, put back in the lab, is 2α from the beam (it lies on the cone), and the hits
    on the plane fit a conic whose eccentricity is sin τ / cos 2α, as a plane tilted τ cuts a cone of half-angle
    2α. On a square plane (τ = 0) the conic is a circle of radius D tan 2α."""
    for two_a_deg, tau_deg in ((3.0, 0.0), (3.0, 8.0), (10.0, 25.0)):
        two_a, tau = math.radians(two_a_deg), math.radians(tau_deg)
        roll = np.linspace(0, 2 * np.pi, 73)[:-1]
        u, v = refl.specular_hit(np.full(roll.shape, two_a), D, roll=roll, tilt=tau)
        lab = np.stack([D - v * math.sin(tau), u, v * math.cos(tau)])         # P0 + u across + v along
        ang = np.arccos(lab[0] / np.linalg.norm(lab, axis=0))
        assert np.allclose(ang, two_a, atol=1e-12)
        a = np.column_stack([u * u, u * v, v * v, u, v, np.ones_like(u)])   # A u² + B uv + C v² + D u + E v + F = 0
        coef = np.linalg.svd(a)[2][-1]
        assert np.max(np.abs(a @ coef)) < 1e-9 * np.max(np.abs(coef)) * D * D
        lam = np.linalg.eigvalsh(np.array([[coef[0], coef[1] / 2], [coef[1] / 2, coef[2]]]))
        lo, hi = sorted(np.abs(lam))
        # e² = 1 - lo/hi, compared squared: near a circle sqrt() turns a 1e-12 rounding of the SVD (which differs
        # between BLAS kernels, #482) into 1e-6 of e
        assert 1 - lo / hi == pytest.approx((math.sin(tau) / math.cos(two_a)) ** 2, abs=1e-9)
        if tau_deg == 0:
            assert np.allclose(np.hypot(u, v), D * math.tan(two_a))


def test_it_agrees_with_the_generators_own_ray_plane_solve():
    rng = np.random.default_rng(0)
    for _ in range(200):
        qz, roll, tilt = rng.uniform(0.01, 1.5), rng.uniform(-5, 5), rng.uniform(-10, 10)
        rows, cols = p1m.ray_hit(qz, LAM, D, roll, tilt)
        across, along = refl.specular_hit(refl.two_alpha(qz, LAM), D, math.radians(roll), math.radians(tilt))
        assert along / p1m.PIXEL_MM == pytest.approx(rows, abs=1e-8)
        assert across / p1m.PIXEL_MM == pytest.approx(cols, abs=1e-8)


def test_the_fit_recovers_the_geometry_and_its_spread_covers_the_prediction():
    truth = (2.0, -3.0, math.radians(1.5), 0.3, math.radians(3.0))
    qz = np.linspace(0.05, 0.5, 10)
    z = []
    for seed in range(20):
        rng = np.random.default_rng(seed)
        dc, dr = refl.spot_model(qz, LAM, D, truth)
        pts = list(zip(qz[:-1], dc[:-1] + rng.normal(0, 0.3, 9), dr[:-1] + rng.normal(0, 0.3, 9)))
        x, d, cov = refl.fit_spot_model(pts, LAM, D)
        assert x[3] == pytest.approx(0.3, abs=0.02) and np.max(d) < 1.5
        pc, pr = refl.spot_model(qz[-1], LAM, D, x)
        miss = math.hypot(pc - dc[-1], pr - dr[-1])
        assert miss < 1.0                                   # the next frame, 400 px out, within a pixel
        z.append(miss / refl.spot_spread(qz[-1], LAM, D, x, cov))
    assert np.max(z) < 3.0


def _ref_through(kind, seed=3):
    """Experiment.reflectivity over one synthetic scan of ``kind``: each frame's ROI centre against the truth."""
    from lss_core.experiment import Experiment
    import tempfile
    root = tempfile.mkdtemp()
    path, truth = p1m.make_run(root, kinds=(kind,), seed=seed)
    r = Experiment(path).reflectivity([1], errors='legacy', rrf=False, low_qz_slit=False)
    miss = [math.hypot(r.spots[(1, t.point)][0] - t.reader_col, r.spots[(1, t.point)][1] - t.reader_row) for t in truth]
    found = [r.spots[(1, t.point)][2] for t in truth]
    return np.array(miss), found, truth


@pytest.mark.parametrize('kind', ['tilted', 'lagging'])
def test_the_track_keeps_the_roi_on_the_spot(kind, tmp_path, monkeypatch):
    """A still 1M on a plane tilted 4° with the sample rolled 1.5° and the header's beam pixel 3.6 px off; a followed
    scan whose stage starts on the fourth frame (the first three 150-230 px out), with 70 % of the spot in a streak
    along the row and a brighter patch 39 px from the beam, and a spot of 150 counts by Qz 1.2. Every ROI within
    ``GEOM_TOL`` (3 px) of the spot, inside the signal box's 5 px either way along the row. Before #464 the followed
    scan's ROI sat 6.5-8.6 px out on four to seven frames in each of four runs of it (the box walked along the
    streak)."""
    monkeypatch.setattr('tempfile.tempdir', str(tmp_path))
    miss, found, truth = _ref_through(kind)
    assert np.max(miss) <= refl.GEOM_TOL
    if kind == 'tilted':
        assert all(found)
    else:
        assert all(found[:16])                          # the last frames' spot is too faint to be found: the ROI
        #                                                 is at the prediction, on the spot


def _blob(shape, centre, amp, bg=2.0, seed=0):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[:shape[0], :shape[1]]
    lam = bg + amp * np.exp(-((xx - centre[0]) ** 2 + (yy - centre[1]) ** 2) / (2 * 1.2 ** 2))
    return rng.poisson(lam).astype(float)


def test_a_settled_track_takes_nothing_off_its_geometry_and_follows_a_late_stage():
    """Four spots on a still 1M settle the model. A frame with a bright blob 8 px off the prediction and nothing at
    it is not found: the ROI goes to the prediction and the model is kept (the ratchet, #464 item 4). A frame whose
    spot sits where a followed stage holds it (a stage that starts late) is found there and the model begins again
    from it."""
    from TwoDDetector import TwoDDetector
    det = TwoDDetector('Pilatus')
    shape, beam = (60, 600), [500, 30]
    beam_xy = (shape[1] - beam[0] - 1, beam[1])
    t = refl.SpotTrack(LAM, D)
    for q in (0.02, 0.03, 0.04, 0.05):
        dc = refl.spot_shift(q, LAM, D)
        img = _blob(shape, (beam[0] + dc, beam[1]), 400.0, seed=int(q * 100))
        assert t.follow(det, img, np.sqrt(img), 1.0, beam_xy, q) is not None
    assert t.settled and t.params[3] == pytest.approx(0.0, abs=0.02)
    pc, _ = t.predict(0.06)
    img = _blob(shape, (beam[0] + pc + 8, beam[1]), 400.0, seed=7)
    row, info = refl.frame_row(det, img, np.sqrt(img), 1.0, beam_xy, 0.06, (21, 11), 0.5, 'H', D, False,
                               axis='columns', track=t)
    assert not info['found'] and info['centre'] == (int(round(beam[0] + pc)), beam[1]) and len(t.history) == 4
    img = _blob(shape, (beam[0] - 3, beam[1]), 400.0, seed=8)                  # the stage has caught up
    row, info = refl.frame_row(det, img, np.sqrt(img), 1.0, beam_xy, 0.07, (21, 11), 0.5, 'H', D, False,
                               axis='columns', track=t)
    assert info['found'] and abs(info['centre'][0] - (beam[0] - 3)) <= 1 and t.start == 4 and not t.settled
