"""A reflectivity set that ends in a short scan, and one whose frames are not found (#461, gidder's find on 3 of
one private beamtime's 22 sets; only their shapes are used here).

1. A last scan of 2 or 3 points that overlaps the scan before by one point: the joint fit is impossible there, and
   its fallback, the legacy fit (``stitching.fitted_factor``), called ``interp1d(kind='cubic')``, which needs 4
   points, so scipy raised and the whole set was lost. Now a scan of 2 or 3 points is interpolated linearly
   (``stitching.spline``, as ``patching.interp_factor`` already did), and the note says so. A scan of 4 points
   or more is interpolated exactly as before.
2. A set with no frame found: ``patch`` got an empty order and raised IndexError. Now a ValueError says which
   scans have no frame and where they were looked for; a set where only some scans lack frames keeps the others
   and says so in a note."""
import glob
import os

import numpy as np
import pytest
from scipy.interpolate import interp1d

import synth
from lss_core import stitching
from lss_core.experiment import Experiment

QZ1 = np.linspace(0.01, 0.05, 9)


def _dataset(root, last, name='short'):
    """Scan 1 on QZ1, scan 2 on ``last`` (its first point on scan 1's last: an overlap of one point) through one
    foil, as synth.make_dataset draws them, without noise."""
    root = str(root)
    os.makedirs(os.path.join(root, 'pilatus'))
    scans = [synth.spec_scan(1, name, synth.REF_COLUMNS, synth.ref_rows(QZ1)),
             synth.spec_scan(2, name, synth.REF_COLUMNS, synth.ref_rows(np.asarray(last, float)), absorber=1)]
    spec = synth.write_spec(os.path.join(root, name), scans)
    peak = (synth.PIL_H - synth.DB_X - 1, synth.DB_Y)
    for num, qzs, att in ((1, QZ1, 1.0), (2, last, synth.ABSFAC)):
        for j, q in enumerate(qzs):
            synth.write_pilatus_tif(os.path.join(root, 'pilatus', '%s_SCAN-%d_%04d.tif' % (name, num, j)),
                                    synth.pilatus_image(peak=peak, amplitude=synth.PEAK_AMPLITUDE
                                                        * synth.reflectivity(q) / att))
    return spec


@pytest.mark.parametrize('n', [4, 5, 9])
def test_four_points_or_more_are_interpolated_as_before(n):
    x = np.linspace(0.05, 0.12, n)
    y = np.exp(-40 * x) * (1 + 0.1 * np.sin(90 * x))
    at = np.linspace(0.05, 0.12, 17)
    assert np.array_equal(stitching.spline(x, y)(at), interp1d(x, y, kind='cubic')(at))


@pytest.mark.parametrize('n', [2, 3])
def test_two_or_three_points_are_interpolated_linearly(n):
    x = np.linspace(0.05, 0.07, n)
    y = np.array([4.0, 2.0, 1.0][:n])
    at = np.linspace(x[0], x[-1], 5)
    assert np.allclose(stitching.spline(x, y)(at), np.interp(at, x, y), rtol=0, atol=1e-15)
    with pytest.raises(ValueError):                    # beyond the scan, as the cubic: no extrapolation
        stitching.spline(x, y)(np.array([x[-1] + 0.01]))


def test_one_point_has_its_own_value_at_its_own_qz_only():
    f = stitching.spline([0.05], [3.0])
    assert np.array_equal(f(np.array([0.05])), [3.0])
    with pytest.raises(ValueError, match='one-point scan'):
        f(np.array([0.05, 0.06]))


@pytest.mark.parametrize('last', [[0.05, 0.06, 0.07], [0.05, 0.06]], ids=['3 points', '2 points'])
def test_a_short_last_scan_overlapping_by_one_point_joins(last):
    a = np.column_stack([QZ1, synth.reflectivity(QZ1), 0.01 * synth.reflectivity(QZ1)])
    q = np.asarray(last)
    b = np.column_stack([q, 0.5 * synth.reflectivity(q), 0.005 * synth.reflectivity(q)])
    f, e = stitching.fitted_factor(a, b)
    assert f == pytest.approx(2.0, rel=1e-12) and np.isfinite(e) and e > 0
    merged = stitching.join(a.copy(), b.copy(), mtype='merge')
    assert np.all(np.isfinite(merged)) and len(merged) == len(QZ1) + len(q) - 1
    assert merged[:, 1] == pytest.approx(synth.reflectivity(merged[:, 0]), rel=1e-12)


@pytest.mark.parametrize('output', ['stitched', 'points', 'averaged'])
@pytest.mark.parametrize('method', ['joint', 'legacy'])
@pytest.mark.parametrize('last', [[0.05, 0.06, 0.07], [0.05, 0.06]], ids=['3 points', '2 points'])
def test_a_set_ending_in_a_short_scan_is_reduced(tmp_path, last, method, output):
    exp = Experiment(_dataset(tmp_path / 'd', last))
    r = exp.reflectivity([1, 2], errors='budget', method=method, output=output)
    assert list(r.order) == [1, 2]
    assert r.ref[-1, 0] == pytest.approx(last[-1], rel=1e-9)
    assert np.all(np.isfinite(r.ref[:, 1:3])) and np.all(r.ref[:, 2] > 0)
    if method == 'joint':
        assert any('interpolated linearly' in n for _, n in r.notes)
    ratio = r.ref[:, 1] / synth.reflectivity(r.ref[:, 0])        # one curve: scan 2's foil found and taken out
    assert ratio.max() / ratio.min() - 1 < 2e-3                  # the reduction's own spread: 2e-4 to 1e-3


def test_a_set_with_no_frame_found_says_where_it_looked(tmp_path):
    spec = _dataset(tmp_path / 'd', [0.05, 0.06, 0.07, 0.08])
    for path in glob.glob(os.path.join(os.path.dirname(spec), 'pilatus', '*')):
        os.remove(path)
    exp = Experiment(spec)
    with pytest.raises(ValueError) as e:
        exp.reflectivity([1, 2])
    msg = str(e.value)
    assert 'no frame found for scans 1, 2' in msg and 'short_SCAN-<scan>_*' in msg and 'pilatus' in msg
    assert not isinstance(e.value, IndexError)


def test_a_scan_with_no_frame_is_left_out_with_a_note(tmp_path):
    spec = _dataset(tmp_path / 'd', [0.05, 0.06, 0.07, 0.08])
    for path in glob.glob(os.path.join(os.path.dirname(spec), 'pilatus', 'short_SCAN-2_*')):
        os.remove(path)
    r = Experiment(spec).reflectivity([1, 2])
    assert list(r.order) == [1] and len(r.ref) == len(QZ1)
    assert any(j is None and 'no frame found for scan 2 ' in n and n.endswith('left out') for j, n in r.notes)
