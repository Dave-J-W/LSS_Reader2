"""The MCA elements fitted one by one (#570): ``Experiment.fluorescence(..., elements=True)`` and
``FluorescenceResult.fit_elements`` (lss_core.fitcore.elements, xrf-fitbench#50; the owner, 2026-12-10: "fit the sum
as best as we can ... then use that as a seed to fit the elements, but also don't hold the elements fixed").

Known truth: a synthetic 7-element scan on disk (``synthetic/elements_scan.py``), each element's line a Gaussian a
few eV off the others', Poisson counts. The real-data test is ``test_real_fit_elements.py`` (private).
"""
import math
import os

import numpy as np
import pytest

from lss_core.experiment import Experiment
from synthetic import elements_scan as me


@pytest.fixture(scope='module')
def scan(tmp_path_factory):
    return me.write(str(tmp_path_factory.mktemp('seven')), n=16, seed=4)


def test_the_sum_is_the_same_with_the_elements(scan):
    """``elements=True`` adds the elements and changes nothing of the sum; the elements' values add up to the sum's
    at every point (one monitor, absorber and gain per point)."""
    path, _ = scan
    exp = Experiment(path)
    a = exp.fluorescence([1], window=me.WINDOW)
    b = exp.fluorescence([1], window=me.WINDOW, elements=True)
    assert a.rows == b.rows and a.command == b.command and a.checks == b.checks
    assert all(np.array_equal(x, y) for x, y in zip(a.spectra, b.spectra))
    assert a.elements is None and b.window == me.WINDOW
    assert b.elements['numbers'] == [1, 2, 3, 4, 5, 6, 7] and b.elements['calib_mismatch'] is False
    assert all(len(sp) == len(b.spectra) for sp in b.elements['spectra'])
    for k in range(len(b.spectra)):
        added = sum(np.asarray(sp[k], float)[:, 1] for sp in b.elements['spectra'])
        assert np.allclose(added, np.asarray(b.spectra[k], float)[:, 1], rtol=1e-12, atol=0)


def test_one_element_has_nothing_to_fit_per_element(scan):
    path, _ = scan
    one = Experiment(path).fluorescence([1], window=me.WINDOW, channels=[4], elements=True)
    assert one.elements is None
    with pytest.raises(ValueError, match=r'fluorescence\(\.\.\., elements=True\) from a multi-element file'):
        one.fit_elements()


def test_the_elements_read_the_truth(scan):
    """The rows' areas (the elements added, over the channel step) against the truth: pulls of mean about 0 and
    spread about 1; each element's line is found where it was drawn."""
    path, truth = scan
    flu = Experiment(path).fluorescence([1], window=me.WINDOW, elements=True)
    fit = flu.fit_elements()
    I = np.array([r[3] for r in flu.rows])
    dI = np.array([r[4] for r in flu.rows])
    want = truth['area'].sum(axis=0) / truth['monitor']
    pull = (I - want) / dI
    assert all(len(r) == 5 for r in flu.rows) and np.all(np.isfinite(I)) and np.all(dI > 0)
    assert abs(pull.mean()) < 3 / math.sqrt(len(pull)) + 0.2
    assert 0.5 < pull.std() < 1.6
    # the centres are rung 1's (a Gaussian): the default tail rung's centre is its core's, which a tail fitted on
    # the sum of elements drawn a few eV apart moves (fitcore.elements' docs: compare its areas, not its centres)
    fit = flu.fit_elements(shape='gauss', scatter='none')
    for e in range(7):
        c = np.array([fit.each[e][k].peaks[0].centre for k in range(len(I))])
        ce = np.array([fit.each[e][k].peaks[0].centre_err for k in range(len(I))])
        assert abs(np.median((c - truth['centre'][e]) / ce)) < 2.5, e
    assert fit.window == pytest.approx(me.WINDOW, abs=0.006)


def test_the_header_and_the_files_say_the_method(scan, tmp_path):
    path, _ = scan
    flu = Experiment(path).fluorescence([1], window=me.WINDOW, elements=True)
    fit = flu.fit_elements(background='held')
    assert flu.header().endswith(', elements: ' + fit.method) and 'background: held' in fit.method
    out = str(tmp_path / 'e')
    flu.save(out)
    files = os.listdir(str(tmp_path))
    assert files and all('xeray' not in f for f in files)          # 5 columns: no XeRay file beside
    text = open(os.path.join(str(tmp_path), files[0]), encoding='utf-8').read()
    assert 'elements: ' + fit.method in text
    flu.fit_lines()                                                  # Fit lines after: its rows, its header
    assert flu.elements_fit is None and len(flu.rows[0]) == 7 and 'elements:' not in flu.header()


def test_dead_time_factors_are_elements_by_points(scan):
    """``dt_factors`` elements x points: ones change nothing; points x elements is refused with the words that say
    to transpose; a factor f on every count widens the errors by sqrt(f) and leaves the areas."""
    path, _ = scan
    flu = Experiment(path).fluorescence([1], window=me.WINDOW, elements=True)
    flu.fit_elements()
    base = [list(r) for r in flu.rows]
    n = len(base)
    flu.fit_elements(dt_factors=np.ones((7, n)))
    assert np.allclose([r[3:] for r in flu.rows], [r[3:] for r in base], rtol=1e-9)
    with pytest.raises(ValueError, match=r'elements x points.*\.T'):
        flu.fit_elements(dt_factors=np.ones((n, 7)))
    flu.fit_elements(dt_factors=np.full((7, n), 1.02))
    ratio = np.array([r[4] for r in flu.rows]) / np.array([r[4] for r in base])
    assert np.allclose(ratio, math.sqrt(1.02), rtol=0.02)
    assert np.allclose([r[3] for r in flu.rows], [r[3] for r in base], rtol=0.002)


def test_the_tool_runs_on_its_synthetic_scan(tmp_path):
    import importlib.util
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    spec = importlib.util.spec_from_file_location('fit_elements_scan',
                                                  os.path.join(root, 'tests', 'tools', 'fit_elements_scan.py'))
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    cwd = os.getcwd()
    try:
        rows = tool.main(['--out', str(tmp_path / 'run')])
    finally:
        os.chdir(cwd)
    assert len(rows) == 16 and os.path.isfile(str(tmp_path / 'run' / 'elements.png'))
    pull = np.array([(r['elements'] - r['truth']) / r['elements_err'] for r in rows])
    assert abs(np.median(pull)) < 1.0


def test_the_files_dead_time_factors_weight_the_elements(tmp_path):
    """``#@DCT`` factors in the file (the counts already x f, their variance f times their mean) are read through
    lss_core.mcaelements and used by default: the errors are sqrt(f) wider than with f taken as 1, and the pulls'
    spread is about 1 with them."""
    f = np.array([1.6, 1.7, 1.8, 1.9, 2.0, 1.8, 1.7])
    path, truth = me.write(str(tmp_path / 'dt'), n=24, seed=7, dt=f)
    flu = Experiment(path).fluorescence([1], window=me.WINDOW, elements=True)
    assert np.allclose(flu.elements['dt_factors'], np.repeat(f[:, None], 24, axis=1))
    assert flu.elements['dt_source'].startswith('#@DCT')
    flu.fit_elements(dt_factors=None)
    plain = np.array([r[4] for r in flu.rows])
    flu.fit_elements()
    I = np.array([r[3] for r in flu.rows])
    dI = np.array([r[4] for r in flu.rows])
    assert np.allclose(dI / plain, math.sqrt(np.sum(f * me.SHARES) / np.sum(me.SHARES)), rtol=0.04)
    pull = (I - truth['area'].sum(axis=0) / truth['monitor']) / dI
    assert 0.5 < pull.std() < 1.6 and abs(pull.mean()) < 3 / math.sqrt(len(pull)) + 0.2


def test_select_keeps_the_points_and_their_factors(scan):
    path, _ = scan
    flu = Experiment(path).fluorescence([1], window=me.WINDOW, elements=True)
    rows = [list(r) for r in flu.rows]
    flu.select([0, 2, 5])
    assert [r[0] for r in flu.rows] == [rows[0][0], rows[2][0], rows[5][0]] and len(flu.spectra) == 3
    assert all(len(sp) == 3 for sp in flu.elements['spectra']) and np.shape(flu.elements['dt_factors']) == (7, 3)
    assert len(flu.fit_elements().combined) == 3
