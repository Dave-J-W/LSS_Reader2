"""#498: "Fit peaks" on a GID cut along Qxy of a pinhole map made at a calibrated S4-detector distance adds the
distance's error to each fitted centre's σ, in quadrature, and says so; the export gives both parts. A typed or the
header's distance has no known error: nothing is added."""
import numpy as np
import pytest

from lss_core import gid as gm
from lss_core.experiment import Experiment
from synthetic import gid_pinhole as gp

pytestmark = pytest.mark.gui

QZ = (0.0, 0.3)


@pytest.fixture(scope='module')
def calibrated(tmp_path_factory):
    """The #483 generator's two levels under NX's beam, the header 5 mm short: the distance is calibrated."""
    root = str(tmp_path_factory.mktemp('gid498'))
    spec, truth = gp.make_set(root, levels=2, points=41, seed=3, level_scales=[1.0, 0.8], header_dp=266.0,
                              beam=gp.NX_BEAM)
    return Experiment(spec).gid(truth.scan_numbers(), params=gm.GIDParams.for_detector((487, 195)))


def _fit(window, r, join):
    window.cutData = r.cut('Q H', QZ)
    window.gidCutKind = ('H',) + QZ                      # as updatePilGIDCutData sets it for an H cut
    window.gidPinholeMap = True
    window.gidJoinInfo = join
    window.wavelength, window.truealpha = [r.wavelength], [r.alpha]
    window.fitCuts()
    (label, groups), = window.cutFitResults
    assert label == 'GID cut'
    return [(p, d) for g, row in zip(groups, window.cutFitDistances()[0]) for p, d in zip(g.peaks, row)]


def _export(window, recorder, tmp_path):
    recorder.save_name = str(tmp_path / 'fits.txt')
    window.saveCutFits()
    rows = [line.split('\t') for line in open(tmp_path / 'fits.txt').read().splitlines()]
    assert rows[0][-2:] == ['centre_err_distance', 'centre_err_total']
    return rows[1:]


def test_a_gid_cuts_centres_carry_the_distances_error(window, qapp, recorder, calibrated, tmp_path):
    r = calibrated
    assert r.info['join']['distance']['source'] == 'calibrated'
    got = _fit(window, r, r.info['join'])
    assert recorder.exceptions == []
    assert len(got) >= 2 and all(d is not None and d > 0 for _, d in got)
    for p, d in got:
        assert d == pytest.approx(r.distance_error(p.centre, QZ), rel=1e-12)
    text = window.cutFitSummary()
    assert text.count('S4 distance') == len(got)
    assert any("S4-detector distance's error" in m for m in recorder.messages)
    rows = _export(window, recorder, tmp_path)
    assert len(rows) == len(got)
    for row, (p, d) in zip(rows, got):
        assert float(row[3]) == pytest.approx(p.centre_err, rel=1e-6)          # centre_err: the fit's, as before
        assert float(row[-2]) == pytest.approx(d, rel=1e-6)
        assert float(row[-1]) == pytest.approx(np.hypot(p.centre_err, d), rel=1e-6)


def test_without_a_calibrated_distance_nothing_is_added(window, qapp, recorder, calibrated, tmp_path):
    r = calibrated
    header = dict(r.info['join'], distance=dict(source='header', header_mm=266.0, distance_mm=266.0, tried=[]))
    got = _fit(window, r, header)
    assert recorder.exceptions == []
    assert got and all(d is None for _, d in got)
    assert 'S4 distance' not in window.cutFitSummary()
    for row, (p, d) in zip(_export(window, recorder, tmp_path), got):
        assert row[-2] == '' and float(row[-1]) == pytest.approx(p.centre_err, rel=1e-6)
    window.gidCutKind = ('V',) + QZ                       # nor along Qz
    assert window.gidCutDistanceErrors(window.cutFitResults[0][1]) is None
