"""#401: the footprint fraction seen through the slits (``pinhole.area_fraction(s)``, ``gid.cal_area``) against an
exact clip of the footprint rectangle by the two rays, at both signs of the in-plane angle. The window's
corner bookkeeping held for dth ≥ 0 only: at dth < 0 it raised ("pop index out of range", a real pinhole
series of the GUI manager's smoke run) or was wrong, some 0 for 1 (ASSESSMENT: "calArea is not symmetric")."""
import numpy as np
import pytest

from lss_core import gid, pinhole


def _clipped(s1h, s1v, s4h, s5h, alpha, sam2d, sli2s, dth):
    """The fraction by Sutherland-Hodgman: the footprint (s1v/sin α along the beam, s1h across) cut by the
    half-planes inside the two rays, written from the rays' signed distances (no division by a cosine)."""
    s1y, s1x = s1h, s1v / np.sin(alpha)
    span = np.sqrt((s4h + s5h) ** 2 / 4.0 + (sam2d - sli2s) ** 2)
    phi = np.arcsin((s4h + s5h) / 2.0 / span)
    dist = (s4h / 2.0 * sam2d + s5h / 2.0 * sli2s) / span
    b, g = dth - phi, dth + phi
    sides = (lambda x, y: y * np.cos(b) - x * np.sin(b) + dist, lambda x, y: dist + x * np.sin(g) - y * np.cos(g))
    poly = [(-s1x / 2, -s1y / 2), (s1x / 2, -s1y / 2), (s1x / 2, s1y / 2), (-s1x / 2, s1y / 2)]
    for f in sides:
        out = []
        for k in range(len(poly)):
            p, q = poly[k], poly[(k + 1) % len(poly)]
            fp, fq = f(*p), f(*q)
            if fp >= 0:
                out.append(p)
            if (fp >= 0) != (fq >= 0):
                t = fp / (fp - fq)
                out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
        poly = out
        if not poly:
            return 0.0
    a = sum(poly[k][0] * poly[(k + 1) % len(poly)][1] - poly[k][1] * poly[(k + 1) % len(poly)][0]
            for k in range(len(poly)))
    return abs(a) / 2 / s1x / s1y


def _geometries(n, seed):
    rng = np.random.default_rng(seed)
    out = []
    while len(out) < n:
        g = dict(s1h=rng.uniform(0.2, 12), s1v=rng.uniform(0.005, 0.3), s4h=rng.uniform(0.1, 8),
                 s5h=rng.uniform(0.1, 8), alpha=rng.uniform(0.0005, 0.06), sam2d=rng.uniform(300, 1200),
                 sli2s=rng.uniform(50, 600), dth=rng.uniform(-0.6, 0.6))
        if g['sli2s'] < g['sam2d']:
            out.append(g)
    return out


# found by fuzzing (seed 401): the corner bookkeeping popped a corner twice here before #401
RAISED = dict(s1h=2.2119, s1v=0.2067, s4h=2.5486, s5h=1.9247, alpha=0.0193, sam2d=888.3965, sli2s=99.1696,
              dth=-0.4921)


def test_the_geometry_that_raised_gives_the_clipped_fraction():
    assert pinhole.area_fraction(**RAISED) == pytest.approx(_clipped(**RAISED), abs=1e-9)
    assert 0.0 < pinhole.area_fraction(**RAISED) < 1.0


def test_the_fraction_is_the_exact_clip_at_both_signs():
    """3000 plausible geometries, in-plane angles ±0.6 rad: equal to the exact clip within 1e-9, and the same at
    -dth as at +dth (before #401: 17 % of those at dth < 0 differed, 0.5 % raised)."""
    for g in _geometries(3000, 4011):
        a = pinhole.area_fraction(**g)
        assert a == pytest.approx(_clipped(**g), abs=1e-9), g
        assert a == pinhole.area_fraction(**dict(g, dth=-g['dth'])), g


def test_the_array_version_is_the_scalar_one_at_both_signs():
    """``area_fractions`` stays bit for bit ``area_fraction`` (as tests/test_gid_speed.py keeps it) with negative
    angles in the array."""
    for g in _geometries(40, 4012):
        t = np.linspace(0.0, 0.3, 31)
        dth = np.r_[-t[:0:-1], t]                    # exactly mirrored (a linspace across 0 is not, to the bit)
        args = {k: v for k, v in g.items() if k != 'dth'}
        vec = pinhole.area_fractions(dth=dth, **args)
        ref = np.array([pinhole.area_fraction(dth=t, **args) for t in dth])
        assert np.array_equal(vec, ref)
        assert np.array_equal(vec, vec[::-1])


def test_cal_area_is_symmetric_in_two_theta():
    """The window's calArea (``gid.cal_area``) the same at ±2θ: 2 % apart at 20° before #401."""
    info = [1.0, 0.02, 1.0, 1.0, 0.002, 600.0, 300.0]
    for tth in (5.0, 20.0, 45.0):
        assert gid.cal_area(info, -tth, 100) == gid.cal_area(info, tth, 100)
