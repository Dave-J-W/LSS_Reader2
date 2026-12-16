"""lss_core.fitcore.xrf_conditions: the recogniser of the fit bench's condition axes (phase 6, task 1). Each axis on spectra
built to sit clearly in one level; the recogniser never reads the truth; it is deterministic.

Its axes, levels and thresholds are the bench's (``fitbench.levels`` and ``fitbench.conditions``): that check stays in
xrf-fitbench, which imports this module from the reader (#648). Here the Compton energy is the textbook formula,
written out (``_compton_kev``), not the recogniser's own."""
import ast
import inspect
from pathlib import Path

import numpy as np
import pytest

from lss_core.fitcore import xrf_conditions as X
from lss_core.fitcore.fluorescence import detector_fwhm
from synthetic import mca_more as mm

E = np.arange(1, 2001) * 0.01                  # keV, 10 eV channels
STEP = 0.01
NO_ESCAPE = {'escape': 0.0}                    # the hand-made spectra hold no Si escape peaks


def _peak(centre, photons, width=1.0, tail=0.0, tail_kev=0.1):
    """Expected counts of a line: a Gaussian at the detector's resolution (× ``width``), ``tail`` of its photons in
    an exponential low tail (decay ``tail_kev``) cut at 3 decay lengths."""
    f = detector_fwhm(centre) * width
    s = f / (2 * np.sqrt(2 * np.log(2)))
    g = np.exp(-0.5 * ((E - centre) / s) ** 2) / (s * np.sqrt(2 * np.pi)) * STEP
    t = np.where((E < centre) & (E > centre - 3 * tail_kev), np.exp(-(centre - E) / tail_kev), 0.0)
    t = t / t.sum() if t.sum() else t
    return photons * ((1 - tail) * g + tail * t)


def _family(lines, photons, **kw):
    return sum(_peak(c, photons * r, **kw) for _, c, r in lines)


def _series(expected, n=10, seed=1):
    rng = np.random.default_rng(seed)
    ex = np.atleast_2d(expected)
    if ex.shape[0] == 1:
        ex = np.repeat(ex, n, axis=0)
    return rng.poisson(ex).astype(float)


def _recognise(counts, line, beam=20.0, **kw):
    kw.setdefault('detector', NO_ESCAPE)
    return X.recognise(E, counts, line, detector_fwhm(line), beam, **kw)


ONE = [('Ka', 8.0, 1.0)]


def _compton_kev(beam_kev, angle_deg=90.0):
    """The Compton peak's energy (keV): the photon scattered by a free electron at rest (511 keV)."""
    return beam_kev / (1 + beam_kev / 511.0 * (1 - np.cos(np.radians(angle_deg))))


# ---- the interface ------------------------------------------------------------------------------------------

def test_every_axis_gets_a_level_and_a_reason():
    """The recogniser's half of the interface check; that its axes, levels and thresholds are the bench's is checked in
    xrf-fitbench (#648)."""
    c = _recognise(_series(_peak(8.0, 1000) + 5), 8.0, family=ONE)
    assert set(c.levels()) == set(X.AXES)
    assert set(c.reasons) == set(X.AXES)
    assert X.compton_kev(12.0, 91.2) == pytest.approx(_compton_kev(12.0, 91.2))


# ---- each axis ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize('photons, level', [(30, 'low'), (1000, 'mid'), (20000, 'high')])
def test_signal(photons, level):
    c = _recognise(_series(_peak(8.0, photons) + 2), 8.0, family=ONE)
    assert c.signal == level
    assert c.measures['photons'] == pytest.approx(photons, rel=0.25)


@pytest.mark.parametrize('beam, level', [(16.0, 'far'), (8.55, 'near'), (8.25, 'under')])
def test_scatter_proximity_from_the_beam_and_angle(beam, level):
    c = _recognise(_series(_peak(8.0, 1000) + 2), 8.0, beam=beam, family=ONE)
    d = abs(_compton_kev(beam) - 8.0) / detector_fwhm(8.0)
    assert c.scatter_proximity == level
    assert c.measures['compton_fwhm'] == pytest.approx(d)
    assert _recognise(_series(_peak(8.0, 1000) + 2), 8.0, beam=beam, family=ONE,
                      angle_deg=150.0).measures['compton_kev'] == pytest.approx(_compton_kev(beam, 150.0))


@pytest.mark.parametrize('second, level', [(8.25, 'family_in_window'), (8.8, 'family_beside_window'),
                                           (9.5, 'single')])
def test_family_lines(second, level):
    fam = [('a', 8.0, 0.8), ('b', second, 0.2)]
    c = _recognise(_series(_family(fam, 5000) + 2), 8.0, family=fam)
    assert c.family_lines == level


def test_a_stated_family_line_that_is_absent_is_not_counted():
    fam = [('a', 8.0, 0.8), ('b', 8.8, 0.2)]
    c = _recognise(_series(_peak(8.0, 4000) + 2), 8.0, family=fam)       # line b is not in the spectrum
    assert c.family_lines == 'single'


def test_no_stated_family_says_unknown():
    assert _recognise(_series(_peak(8.0, 4000) + 2), 8.0).family_lines == X.UNKNOWN


def _neighbour(at, photons):
    return {'Nb': [('x', at, 0.5), ('far', 11.0, 0.5)]}, _family([('x', at, 0.5), ('far', 11.0, 0.5)], photons)


@pytest.mark.parametrize('at, photons, level', [(8.03, 2000, 'overlapping'), (8.55, 3000, 'nearby_strong'),
                                                (8.55, 300, 'nearby_weak'), (8.55, 0, 'none'),
                                                (12.5, 3000, 'none')])
def test_neighbours(at, photons, level):
    nb, spec = _neighbour(at, photons)
    c = _recognise(_series(_peak(8.0, 1000) + spec + 2), 8.0, family=ONE, neighbours=nb)
    assert c.neighbours == level, c.reasons['neighbours']


def test_an_overlapping_neighbour_is_taken_off_the_signal():
    nb, spec = _neighbour(8.03, 2000)
    c = _recognise(_series(_peak(8.0, 1000) + spec + 2), 8.0, family=ONE, neighbours=nb)
    assert c.measures['photons'] == pytest.approx(1000, rel=0.15)
    plain = _series(_peak(8.0, 1000) + 2)
    # none stated (neighbours=None): nothing is known of other elements, so 'unknown' (the review's fix; it was
    # 'none'); a stated empty list or mapping says there are none
    assert _recognise(plain, 8.0, family=ONE).neighbours == X.UNKNOWN
    assert _recognise(plain, 8.0, family=ONE, neighbours={}).neighbours == 'none'
    assert _recognise(plain, 8.0, family=ONE, neighbours=[]).neighbours == 'none'


@pytest.mark.parametrize('kw, level', [(dict(), 'gaussian'), (dict(tail=0.1), 'tailed'),
                                       (dict(width=2.0), 'wider_than_resolution')])
def test_detector(kw, level):
    c = _recognise(_series(_peak(8.0, 20000, **kw) + 2), 8.0, family=ONE)
    assert c.detector == level, c.reasons['detector']


def test_a_weak_line_cannot_tell_the_detector():
    assert _recognise(_series(_peak(8.0, 30) + 2), 8.0, family=ONE).detector == X.UNKNOWN


def _scatter(beam, shift=0.0):
    """An elastic and a broad Compton peak at the beam (90 degrees), moved by ``shift`` keV as a calibration
    offset moves them."""
    ec = _compton_kev(beam)
    s = 0.15
    compton = 2e5 * np.exp(-0.5 * ((E - ec - shift) / s) ** 2) / (s * np.sqrt(2 * np.pi)) * STEP
    return _peak(beam + shift, 2e5) + compton


@pytest.mark.parametrize('shift, level', [(0.0, 'exact'), (0.05, 'offset_error'), (-0.05, 'offset_error')])
def test_calibration_from_the_elastic_peak(shift, level):
    c = _recognise(_series(_peak(8.0 + shift, 1000) + _scatter(12.0, shift) + 2), 8.0, beam=12.0, family=ONE)
    assert c.calibration == level, c.reasons['calibration']
    assert c.measures['shifts'][0][0] == 'the elastic peak'


@pytest.mark.parametrize('shift, level', [(0.0, 'exact'), (0.06, 'offset_error')])
def test_calibration_from_the_line_without_an_elastic_peak(shift, level):
    c = _recognise(_series(_peak(8.0 + shift, 5000) + 2), 8.0, beam=20.5, family=ONE)
    assert c.calibration == level, c.reasons['calibration']


def test_calibration_unknown_without_a_peak():
    assert _recognise(_series(_peak(8.0, 20) + 2), 8.0, beam=20.5, family=ONE).calibration == X.UNKNOWN


def test_series():
    flat = _peak(8.0, 1000) + 20
    assert _recognise(_series(flat, n=1), 8.0, family=ONE).series == 'single'
    assert _recognise(_series(flat), 8.0, family=ONE).series == 'stable'
    tilt = [_peak(8.0, 1000) + 20 * (1 + k * 0.1 * (E - 10) / 10) for k in range(10)]
    assert _recognise(_series(np.array(tilt)), 8.0, family=ONE).series == 'changing'


def test_normalised_counts_with_their_errors_give_the_same_levels():
    raw = _series(_peak(8.0, 1000) + 5)
    k = 1e-6
    norm = _recognise(raw * k, 8.0, family=ONE, sigma=np.sqrt(np.maximum(raw, 1)) * k)
    assert norm.levels() == _recognise(raw, 8.0, family=ONE).levels()


def test_the_tables_lines_are_taken_as_given():
    fam = mm.family_lines('Fe K', 10.0)            # Kb at 3.8 FWHM from Ka: beside the box
    line = mm.main_line('Fe K', 10.0)[0]
    spec = sum(_peak(c, 1e4 * r) for _, c, r in fam) + 2
    c = _recognise(_series(spec), line, beam=10.0, family=fam)
    assert c.family_lines == 'family_beside_window'
    assert c.measures['photons'] == pytest.approx(1e4, rel=0.1)


# ---- never the truth; deterministic -------------------------------------------------------------------------

def _module_functions():
    tree = ast.parse(Path(inspect.getsourcefile(X)).read_text(encoding='utf-8'))
    return [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]


# What a synthetic condition knows and a fit is never told (as xrf-fitbench's tests/test_fitbench_adapters.py has
# them, where its engines are held to the same; #648): the truth of the line (its photons, lines and parts, the
# expected counts, the true energy, the noise-free spectrum, a twin, the ratio, the area) ...
TRUTH_ATTRIBUTES = {'photons', 'line_photons', 'lines', 'parts', 'expected', 'part', 'energy_true', 'spectrum',
                    'twin', 'truth', 'true', 'ratio', 'area', 'family_photons'}
# ... and the excitation scatter's own settings on the condition or an XFNTR curve: the elastic counts, the
# continuum's level and slope, the Compton model, the calibration's true drift (offset, gain), a curve's sample and
# elastic floor. Flagged where read straight off a name (``cond.compton``), not through another attribute.
SCATTER_ATTRIBUTES = {'elastic', 'background', 'slope', 'compton', 'offset', 'gain', 'sample', 'floor'}


def test_the_recogniser_reads_no_truth():
    for fn in _module_functions():
        for node in ast.walk(fn):
            if isinstance(node, ast.Attribute):
                assert node.attr not in TRUTH_ATTRIBUTES, (fn.name, node.attr, node.lineno)
                assert not (node.attr in SCATTER_ATTRIBUTES and isinstance(node.value, ast.Name)), \
                    (fn.name, node.attr, node.lineno)
            if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
                assert node.slice.value not in TRUTH_ATTRIBUTES, (fn.name, node.slice.value, node.lineno)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id != 'getattr', (fn.name, node.lineno)
            if isinstance(node, ast.Name):
                assert node.id != 'family_photons', (fn.name, node.lineno)
    # the stated detector: only its Fano factor and its escape multiple, never its tail or shelf
    src = inspect.getsource(X)
    keys = {n.args[1].value for fn in _module_functions() for n in ast.walk(fn)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == '_stated'}
    assert keys == {'fano', 'escape'}
    assert "'tail'" not in src and "'shelf'" not in src
    params = set(inspect.signature(X.recognise).parameters)
    assert params == {'energy', 'counts_or_series', 'line_kev', 'fwhm_kev', 'beam_kev', 'detector', 'family',
                      'neighbours', 'angle_deg', 'box', 'sigma'}


def test_a_detectors_tail_and_shelf_are_not_read():
    from synthetic import mca
    spec = _series(_peak(8.0, 1000) + 5)
    a = X.recognise(E, spec, 8.0, detector_fwhm(8.0), 20.0, detector=mca.Detector(tail=0.0, shelf=0.0, escape=0.0))
    b = X.recognise(E, spec, 8.0, detector_fwhm(8.0), 20.0, detector=mca.Detector(tail=0.3, shelf=0.1, escape=0.0))
    assert a.levels() == b.levels() and a.measures == b.measures


def test_deterministic():
    nb, spec = _neighbour(8.55, 3000)
    counts = _series(_peak(8.0, 1000) + spec + _scatter(12.0) + 2)
    a = _recognise(counts, 8.0, beam=12.0, family=ONE, neighbours=nb)
    b = _recognise(counts.copy(), 8.0, beam=12.0, family=ONE, neighbours=nb)
    assert a == b
    assert _recognise(list(counts), 8.0, beam=12.0, family=ONE, neighbours=nb) == a
