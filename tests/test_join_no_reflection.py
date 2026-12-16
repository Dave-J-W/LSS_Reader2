"""#674: a reflectivity series whose frames hold no reflection is refused with the reason, not with a NaN error
from inside the legacy factor fit.

Seen on a real private series: every point's net count at the spot was zero, the joint patch had no usable point
at the join and fell back to the legacy factor, and ``curve_fit`` raised "array must not contain infs or NaNs"
from ``stitching._fit_factor``. Public synthetic data only."""
import glob
import os

import numpy as np
import pytest
from scipy.optimize import curve_fit

import synth
from lss_core import stitching
from lss_core.experiment import Experiment


def _curves():
    x1 = np.array([0.01, 0.02, 0.03, 0.04, 0.05])
    x2 = np.array([0.04, 0.05, 0.06, 0.07])
    y1 = np.array([1.0, 0.8, 0.5, 0.3, 0.2])
    y2 = np.array([0.6, 0.41, 0.3, 0.2])
    return x1, y1, 0.05 * y1, x2, y2, 0.05 * y2


def test_a_join_with_only_zeros_in_its_overlap_is_refused_with_the_reason():
    x1, y1, e1, x2, y2, e2 = _curves()
    y1 = y1.copy()
    y1[3:] = 0.0
    with np.errstate(all='ignore'), pytest.raises(ValueError, match='no reflection found'):
        stitching._fit_factor(x1, y1, 0.05 * y1, x2, y2, e2, np.where(x1 >= x2[0]))


def test_a_join_of_finite_points_is_fitted_as_before():
    x1, y1, e1, x2, y2, e2 = _curves()
    overlap1 = np.where(x1 >= x2[0])
    f, ferr = stitching.spline(x2, y2), stitching.spline(x2, e2)
    x = x1[overlap1]
    y = y1[overlap1] / f(x)
    yerr = y * np.sqrt((e1[overlap1] / y1[overlap1]) ** 2 + (ferr(x) / f(x)) ** 2)
    p, c = curve_fit(stitching.polynomial, x, y, p0=[1], sigma=yerr)
    assert stitching._fit_factor(x1, y1, e1, x2, y2, e2, overlap1) == (p[0], c[0][0] ** 0.5)


def test_a_zero_point_in_the_overlap_is_left_out_of_the_fit():
    x1, y1, e1, x2, y2, e2 = _curves()
    x1 = np.append(x1, 0.06)
    y1 = np.append(y1, 0.0)                          # a frame with no reflection at the join's end
    e1 = np.append(e1, 0.0)
    with np.errstate(all='ignore'):
        fac, err = stitching._fit_factor(x1, y1, e1, x2, y2, e2, np.where(x1 >= x2[0]))
    keep = slice(0, 5)
    assert (fac, err) == stitching._fit_factor(x1[keep], y1[keep], e1[keep], x2, y2, e2,
                                               np.where(x1[keep] >= x2[0]))
    assert np.isfinite(fac) and np.isfinite(err)


@pytest.mark.parametrize('method', ['joint', 'legacy'])
def test_reflectivity_on_frames_with_no_reflection_says_so(tmp_path, method):
    spec = synth.make_absorber_patch_dataset(tmp_path / 'none', amplitude=0.0)
    for f in glob.glob(os.path.join(str(tmp_path / 'none'), 'pilatus', '*.tif')):
        synth.write_pilatus_tif(f, np.zeros((synth.PIL_W, synth.PIL_H)))
    with np.errstate(all='ignore'), pytest.raises(ValueError, match=r'the join at Qz .*no reflection found'):
        Experiment(spec).reflectivity([1, 2], method=method)
