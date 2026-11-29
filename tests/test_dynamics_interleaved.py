"""lss_core.dynamics on GID guy's synthetic interleaved run in the real file
layout (tests/synthetic/interleaved.py, #215): the steps are told apart from
the Det_Th maps and XFNTR scans (#216), and the fluorescence line follows its
truth or says it found none (#217)."""
import warnings

import numpy as np
import pytest

from synthetic import interleaved as il
from lss_core import dynamics, peaks
from lss_core.experiment import Experiment

ZN, BR = 8.639, 11.924          # Kα1, xraylib (lss_core.xrf_lines)


@pytest.fixture(scope='module')
def ordering(tmp_path_factory):
    spec, truth = il.make_run(tmp_path_factory.mktemp('il'), preset='ordering', seed=1)
    return Experiment(spec), truth


def _r(a, b):
    ok = np.isfinite(a) & np.isfinite(b)
    return float(np.corrcoef(a[ok], b[ok])[0, 1])


def test_only_the_steps_are_classified(ordering):
    exp, truth = ordering
    kinds = dict(truth.scans)
    gid, mca, skipped = dynamics.classify(exp, list(exp.scans))
    assert gid == [n for n, k in truth.scans if k == 'gid']
    assert mca == [n for n, k in truth.scans if k == 'mca']
    why = dict(skipped)
    assert all('moves' in why[n] for n, k in truth.scans if k in ('map', 'xfntr'))
    assert {k for n, k in truth.scans if n in why} == {'align', 'map', 'xfntr'}
    xfntr = [n for n, k in truth.scans if k == 'xfntr'][0]
    assert dynamics.moving(exp.scans[xfntr]) == ['L']


def test_zn_follows_its_truth(ordering):
    exp, truth = ordering
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        res = dynamics.run(exp, list(exp.scans), mca_options=dynamics.line_options(ZN))
    zn = np.array([row['Zn'] for row in truth.mca])
    assert len(res.spectra) == len(zn)
    v, e = res.line
    assert np.all(np.isfinite(v)) and _r(v, zn) > 0.99
    k = np.sum(v * zn / e ** 2) / np.sum(zn ** 2 / e ** 2)          # one scale: the Kα share, per Monc, live time
    pull = (v - k * zn) / e
    assert np.max(np.abs(pull)) < 4 and 0.4 < np.std(pull) < 2.0    # Poisson scatter about the truth, ~1100 counts
    assert _r(res.line_xeray[0], zn) > 0.99


def test_a_window_too_narrow_says_no_line(ordering):
    exp, truth = ordering
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        res = dynamics.run(exp, list(exp.scans), mca_options=peaks.FitOptions(background='quadratic', n_peaks=1,
                                                                              x_range=(8.4, 8.9)))
    assert np.all(np.isnan(res.line[0])) and np.all(np.isnan(res.line[1]))
    assert any('no line found' in n and 'Widen the window' in n for n in res.notes)
    assert np.all(np.isfinite(res.line_xeray[0]))           # XeRay fits each spectrum by itself, and still does


def test_no_options_fit_the_strongest_line(ordering):
    exp, truth = ordering
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        res = dynamics.run(exp, list(exp.scans))
    assert any('the strongest line, 11.9' in n for n in res.notes)
    assert res.line_options.centres[0] == pytest.approx(BR, abs=0.05)
    assert _r(res.line[0], np.array([row['Br'] for row in truth.mca])) > 0.99
    assert len(res.tracks) == 1                              # the 'ordering' preset's one peak
