"""lss_core.fitcore.peaks.fit_box: the box's sign follows the fitted curve (xrf-fitbench#33). The fit sorts its two edges;
where it ended with the rising edge above the falling one, its plateau between the sorted edges is -h, and the
reported height, area and model must say so (before, +h, and the model was drawn 2h away from the data)."""
import numpy as np
import pytest

from lss_core.fitcore import peaks

# a 21-point dip on a flat top (the issue's scan), sigma = sqrt(y)
DIP = np.array([123, 108, 105, 125, 109, 123, 67, 11, 10, 12, 2, 7, 3, 8, 58, 106, 105, 101, 110, 111, 110], float)


def _box_curve(x, a, b, w, h, base):
    """A plateau of h on ``base`` between edges at a and b: logistic edges of width w, close to fit_box's erf
    edges."""
    step = lambda c: 1.0 / (1.0 + np.exp(-(x - c) / w))
    return base + h * (step(a) - step(b))


def test_a_dip_is_a_box_of_negative_height_and_its_model_follows_the_data():
    x = np.linspace(-1, 1, len(DIP))
    s = np.sqrt(np.maximum(DIP, 1))
    r = peaks.fit_box(x, DIP, s)
    assert r.ok and r.kind == 'box'
    pk = r.peaks[0]
    assert pk.height < 0 and pk.area < 0
    assert pk.area == pytest.approx(pk.height * pk.fwhm)
    # the model follows the data: within a few sigma everywhere (before, 218 at the bottom where y is 2)
    assert np.max(np.abs(r.model(x) - DIP) / s) < 4
    assert r.model(0.0) == pytest.approx(5.0, abs=10.0)
    a, b = r.edges
    assert a[0] < b[0]                          # the edges stay sorted
    # fit_scan picks the box and reports the same
    sc = peaks.fit_scan(x, DIP, s)
    assert sc.kind == 'box' and sc.peaks[0].height == pk.height


@pytest.mark.parametrize('h', [80.0, -80.0])
def test_a_box_and_a_dip_report_the_sign_of_their_plateau(h):
    # a sanity check on drawn boxes and dips (these fits end with their edges in order, so they passed before
    # #33 too: the dip above is the case that ended swapped)
    x = np.linspace(-1, 1, 41)
    y = _box_curve(x, -0.35, 0.3, 0.03, h, 120.0)
    rng = np.random.default_rng(33)
    y = rng.poisson(y).astype(float)
    s = np.sqrt(np.maximum(y, 1))
    r = peaks.fit_box(x, y, s)
    assert r.ok
    pk = r.peaks[0]
    assert np.sign(pk.height) == np.sign(h) and pk.height == pytest.approx(h, rel=0.2)
    assert pk.centre == pytest.approx(-0.025, abs=0.05) and pk.fwhm == pytest.approx(0.65, abs=0.08)
    assert np.max(np.abs(r.model(x) - y) / s) < 4.5

