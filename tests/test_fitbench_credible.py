"""The reader's line fit as the app does it since 2026-11-29 (#260): the '+credible' method ids of
tests/tools/xrf_shootout.py run the plain fit, then refuse the whole series when the line found in the sum cannot
be the element's (lss_core.fitcore.fluorescence.credible_line). Only the reader's methods run here."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

import numpy as np                 # noqa: E402
import xrf_blanks as xb            # noqa: E402
import xrf_shootout as xs          # noqa: E402
from lss_core.fitcore import fluorescence as fluo   # noqa: E402
from lss_core.fitcore import peaks   # noqa: E402

BLANK_CONDITION = 'E10-k|Zn K|1000|0.1'      # the blanks run's condition below the detection limit (the note)
# The same blank with the line as strong as the background: since the sum's line test (2026-12-04, LSS_Reader2
# #441, #446) a series is read with the sum's own shape only where that shape beats the detector's width by a
# chi2 of 25; at 0.1 of the background none of the 50 series does, so the series kept are this condition's.
STRONG_CONDITION = 'E10-k|Zn K|1000|1'
SERIES = 50                                  # as the blanks run: 50 series of 10

# Below the detection limit the few fits that survive move with the last digits of the numerical libraries'
# build (docs/notes/2026-11-29-reader-fit-change-below-detection-limit.md, point 3). The counts pinned here hold
# in the reader's environment; another build may give others. The build is recognised by one known number: the
# plain p1 area of the first spectrum of series 1. Where it differs, the count pins are skipped, not failed.
REFERENCE_P1_AREA = 74.02887208811913       # series 1, first spectrum, plain p1, in the reader's environment
# (74.02849481566768 before the sum's grid of starts of 2026-12-04). Recognised within REFERENCE_REL: the bench's
# own venv reads 74.02887196110026 (1.7e-9 off) and gives the same counts (2026-12-05, LSS_Reader2 #441 review).
REFERENCE_REL = 1e-7
# (not fitted, refused, kept) per condition, in the reader's environment (the reader's venv, pip's OpenBLAS)
P1P3_COUNTS = {BLANK_CONDITION: (0, 50, 0), STRONG_CONDITION: (0, 44, 6)}
P1_COUNTS = {BLANK_CONDITION: (0, 50, 0), STRONG_CONDITION: (0, 30, 20)}


def _series(condition=BLANK_CONDITION):
    """The blanks run's 50 series of the condition, the committed draws (as xrf_blanks.run_blank)."""
    bc = xb.design(('E10-k',))[condition]
    ci = xb.condition_index(condition)
    spec = bc.spectra()
    n = bc.cond.series
    for rep in range(SERIES):
        rng = np.random.default_rng([xb.SEED, 13, ci, rep])
        yield rep, bc, spec, [bc.draw(spec, rng) for _ in range(n)]


def _skip_unless_reader_build():
    _, bc, spec, counts = next(c for c in _series() if c[0] == 1)
    got = xs.reader('p1', bc.cond, [spec] * len(counts), counts)[0]
    if got is None or got[0] != pytest.approx(REFERENCE_P1_AREA, rel=REFERENCE_REL):
        pytest.skip("another numerical build than the reader's (reference area %r, here %r): the counts below "
                    'the detection limit may differ' % (REFERENCE_P1_AREA, got and got[0]))


def test_the_credible_ids_are_the_line_fits_with_the_check():
    assert xs.CREDIBLE == tuple(m + '+credible' for m in ('p1', 'p1p2', 'p1p3', 'p1p2p3'))
    assert not set(xs.CREDIBLE) & set(xs.METHODS + xs.SINGLE_OPTIONS)     # the plain ids are unchanged
    with pytest.raises(ValueError):
        xs.reader('window+credible', None, [None], [None])


def test_p1p3_credible_refuses_the_series_whose_sum_is_not_credible_and_equals_p1p3_otherwise():
    """Refused: the sum's line not credible (credible_line), or, since 2026-12-04, lowering the sum's χ² by no
    more than LINE_DELTA_CHI2 (line_delta_chi2). Kept: the same numbers as p1p3."""
    got = {}
    for condition in (BLANK_CONDITION, STRONG_CONDITION):
        not_fitted = refused = kept = 0
        for rep, bc, spec, counts in _series(condition):
            n = len(counts)
            plain = xs.reader('p1p3', bc.cond, [spec] * n, counts)
            checked = xs.reader('p1p3+credible', bc.cond, [spec] * n, counts)
            fit = xs.reader_fit('p1p3', bc.cond, [spec] * n, counts)
            why = fluo.credible_line(fit['ref'], fit['j'], bc.cond.line, bc.cond.detector.noise) if fit['each'] else ''
            if fit['each'] and not why and not xs.line_shown(fit, bc.cond):
                why = 'below the line test (#441, #446)'
            assert len(checked) == n
            if not fit['each']:
                not_fitted += 1
                assert checked == plain == [None] * n, rep
            elif why:
                refused += 1
                assert checked == [None] * n, rep
            else:
                kept += 1
                assert checked == plain, rep
        assert not_fitted + refused + kept == SERIES
        got[condition] = (not_fitted, refused, kept)
    assert sum(v[1] for v in got.values()) > 0 and sum(v[2] for v in got.values()) > 0   # the check has work here
    _skip_unless_reader_build()
    # in the reader's environment; before the line test of 2026-12-04, the note's (26, 11, 13) on BLANK_CONDITION
    # (the reader's venv measured the pins below on this tree, 2026-12-04)
    assert got == P1P3_COUNTS


def test_p1_credible_is_the_apps_fit_line_series_without_escape_stripping():
    """fitbench's p1+credible against the app's own function, fluorescence.fit_line_series, at the noise
    fitbench passes (the detector's): the same series refused, the same areas and errors for the series kept.
    Since the reader's #407 (fitcore, #14) the app never refuses: where its check fails it gives its fallback at
    the detector's width, flagged ``fallback``. fitbench's +credible is the app's fit without that fallback, so
    a series the app answers by its fallback is one fitbench refuses (#15)."""
    got = {}
    for condition in (BLANK_CONDITION, STRONG_CONDITION):
        not_fitted = refused = kept = 0
        for rep, bc, spec, counts in _series(condition):
            cond, n = bc.cond, len(counts)
            checked = xs.reader('p1+credible', cond, [spec] * n, counts)
            data = [xs._normalise(c, spec.calib) for c in counts]        # the same normalised spectra as fitbench
            lo, hi = cond.box_range()
            o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(cond.line,),
                                 x_range=(lo, hi), window=50.0)
            app = fluo.fit_line_series(data, o, poisson=True, detector_width=False, strip_escapes=False,
                                       credible=True, noise_kev=cond.detector.noise, limits_when_refused=False)
            if not app['each'] or app.get('fallback'):
                assert checked == [None] * n, rep
                if app.get('refused') or app.get('fallback'):
                    refused += 1
                else:
                    not_fitted += 1
                continue
            kept += 1
            j, step = app['j'], app['step']
            want = [(r.peaks[j].area / step * xs.SCALE, r.peaks[j].area_err / step * xs.SCALE) for r in app['each']]
            assert None not in checked, rep
            assert np.ravel(checked).tolist() == pytest.approx(np.ravel(want).tolist(), rel=1e-12, abs=0.0), rep
        assert not_fitted + refused + kept == SERIES
        got[condition] = (not_fitted, refused, kept)
    assert sum(v[1] for v in got.values()) > 0 and sum(v[2] for v in got.values()) > 0
    _skip_unless_reader_build()
    # p1 (no escape stripping), in the reader's environment, on BLANK_CONDITION: before #407 (34, 11, 5), 34 not
    # fitted and 11 refused; from #407 the app answered all 45 by its fallback, which fitbench's +credible refuses
    # (#15), (0, 45, 5); since the sum's grid and line test (2026-12-04) the line test sends every series there to
    # the fallback (the sum's shape is not shown to differ from the detector's)
    assert got == P1_COUNTS


def test_fit_data_credible_is_the_apps_fit_line_series_with_data_weights():
    """fitbench's fit_data+credible (not one of ``CREDIBLE``, but run by ``xs.reader`` and by the reader's
    recommender, ``fluo.reader_method``) against the app's function with data weights: the same series refused (the
    check, and the line test of 2026-12-04, LSS_Reader2 #441/#446), the same areas and errors kept. The strong
    condition's first 20 series."""
    refused = kept = 0
    for rep, bc, spec, counts in _series(STRONG_CONDITION):
        if rep >= 20:
            break
        cond, n = bc.cond, len(counts)
        checked = xs.reader('fit_data+credible', cond, [spec] * n, counts)
        data = [xs._normalise(c, spec.calib) for c in counts]
        lo, hi = cond.box_range()
        o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(cond.line,),
                             x_range=(lo, hi), window=50.0)
        app = fluo.fit_line_series(data, o, poisson=False, detector_width=False, strip_escapes=False,
                                   credible=True, noise_kev=cond.detector.noise, limits_when_refused=False)
        if not app['each'] or app.get('fallback'):
            assert checked == [None] * n, rep
            refused += 1
            continue
        kept += 1
        j, step = app['j'], app['step']
        want = [(r.peaks[j].area / step * xs.SCALE, r.peaks[j].area_err / step * xs.SCALE) for r in app['each']]
        assert None not in checked, rep
        assert np.ravel(checked).tolist() == pytest.approx(np.ravel(want).tolist(), rel=1e-12, abs=0.0), rep
    assert refused > 0 and kept > 0
