"""lss_core.dynamics on GID guy's synthetic interleaved run in the real file
layout (tests/synthetic/interleaved.py, #215): the steps are told apart from
the Det_Th maps and XFNTR scans (#216), and the fluorescence line follows its
truth or says it found none (#217)."""
import warnings

import numpy as np
import pytest

from synthetic import interleaved as il
from lss_core import dynamics
from lss_core.fitcore import peaks
from lss_core.experiment import Experiment

ZN, BR = 8.639, 11.924          # Kα1, xraylib (lss_core.fitcore.xrf_lines)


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


def test_a_narrow_window_is_fitted_whole(ordering):
    """#217 found that a window only about 2.5 line widths wide, (8.4, 8.9) keV, let the search find a spike of a
    few channels (Zn Kα fitted 0.028 keV wide): no line. That spike came from the fit's own window, 3 × the
    search's first width estimate, inside the box; since #407 the series fit uses the whole box, finds the line,
    and follows its truth (measured 2026-12-03: r 0.988, pull SD 1.06, its scale 6.6 % above the ± 0.8 keV fit's
    of test_zn_follows_its_truth: the narrow box's quadratic takes part of the wings)."""
    exp, truth = ordering
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        res = dynamics.run(exp, list(exp.scans), mca_options=peaks.FitOptions(background='quadratic', n_peaks=1,
                                                                              x_range=(8.4, 8.9)))
    zn = np.array([row['Zn'] for row in truth.mca])
    v, e = res.line
    assert np.all(np.isfinite(v)) and _r(v, zn) > 0.98
    k = np.sum(v * zn / e ** 2) / np.sum(zn ** 2 / e ** 2)
    assert 0.4 < np.std((v - k * zn) / e) < 2.0
    assert not any('no line found' in n for n in res.notes)
    assert np.all(np.isfinite(res.line_xeray[0]))           # XeRay fits each spectrum by itself, and still does


def test_the_no_line_guard_still_catches_a_spike():
    """The #217 guard itself (``dynamics.line_not_found``): a sum's peak narrower than half the detector's FWHM."""
    from types import SimpleNamespace
    spike = SimpleNamespace(ok=True, message='', peaks=[SimpleNamespace(centre=ZN, fwhm=0.028)])
    why = dynamics.line_not_found(dict(ref=spike, j=0, refused='', fallback='', each=[1]))
    assert 'no line found' in why and 'Widen the window' in why


@pytest.mark.parametrize('kind', ['', 'asked'])
def test_the_fallback_note_says_which_case(ordering, monkeypatch, kind):
    """#739 step 9b: with the fallback off (``fallback_kind`` '') the note gives Fit lines' own words, which say the
    number is the unchecked fit, and never claims the line was fitted at the detector's width; when the fallback ran,
    the note says it was (#407)."""
    from lss_core.experiment import FluorescenceResult
    real = FluorescenceResult.fit_lines
    words = ('line test failed; fallback off; this number is the unchecked fit: test' if kind == '' else
             'the line at the detector\'s width at the asked energy: test')

    def fake(self, *a, **k):
        both = real(self, *a, **k)
        both.update(fallback=words, fallback_kind=kind)
        return both

    monkeypatch.setattr(FluorescenceResult, 'fit_lines', fake)
    exp, _ = ordering
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        res = dynamics.run(exp, list(exp.scans), mca_options=peaks.FitOptions(background='quadratic', n_peaks=1,
                                                                              x_range=(8.4, 8.9)))
    notes = [n for n in res.notes if words in n]
    assert len(notes) == 1
    assert ("detector's width (" in notes[0]) == (kind != '')


def test_no_options_fit_the_strongest_line(ordering):
    exp, truth = ordering
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        res = dynamics.run(exp, list(exp.scans))
    assert any('the strongest line, 11.9' in n for n in res.notes)
    assert res.line_options.centres[0] == pytest.approx(BR, abs=0.05)
    assert _r(res.line[0], np.array([row['Br'] for row in truth.mca])) > 0.99
    assert len(res.tracks) == 1                              # the 'ordering' preset's one peak
