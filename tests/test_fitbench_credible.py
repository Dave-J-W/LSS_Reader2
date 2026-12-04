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
SERIES = 50                                  # as the blanks run: 50 series of 10

# Below the detection limit the few fits that survive move with the last digits of the numerical libraries'
# build (docs/notes/2026-11-29-reader-fit-change-below-detection-limit.md, point 3). The counts pinned here hold
# in the reader's environment; another build may give others. The build is recognised by one known number: the
# plain p1 area of the first spectrum of series 1. Where it differs, the count pins are skipped, not failed.
REFERENCE_P1_AREA = 74.02849481566768       # series 1, first spectrum, plain p1, in the reader's environment


def _series():
    """The blanks run's 50 series of the condition, the committed draws (as xrf_blanks.run_blank)."""
    bc = xb.design(('E10-k',))[BLANK_CONDITION]
    ci = xb.condition_index(BLANK_CONDITION)
    spec = bc.spectra()
    n = bc.cond.series
    for rep in range(SERIES):
        rng = np.random.default_rng([xb.SEED, 13, ci, rep])
        yield rep, bc, spec, [bc.draw(spec, rng) for _ in range(n)]


def _skip_unless_reader_build():
    _, bc, spec, counts = next(c for c in _series() if c[0] == 1)
    got = xs.reader('p1', bc.cond, [spec] * len(counts), counts)[0]
    if got is None or got[0] != pytest.approx(REFERENCE_P1_AREA, rel=1e-12):
        pytest.skip("another numerical build than the reader's (reference area %r, here %r): the counts below "
                    'the detection limit may differ' % (REFERENCE_P1_AREA, got and got[0]))


def test_the_credible_ids_are_the_line_fits_with_the_check():
    assert xs.CREDIBLE == tuple(m + '+credible' for m in ('p1', 'p1p2', 'p1p3', 'p1p2p3'))
    assert not set(xs.CREDIBLE) & set(xs.METHODS + xs.SINGLE_OPTIONS)     # the plain ids are unchanged
    with pytest.raises(ValueError):
        xs.reader('window+credible', None, [None], [None])


def test_p1p3_credible_refuses_the_series_whose_sum_is_not_credible_and_equals_p1p3_otherwise():
    not_fitted = refused = kept = 0
    for rep, bc, spec, counts in _series():
        n = len(counts)
        plain = xs.reader('p1p3', bc.cond, [spec] * n, counts)
        checked = xs.reader('p1p3+credible', bc.cond, [spec] * n, counts)
        fit = xs.reader_fit('p1p3', bc.cond, [spec] * n, counts)
        why = fluo.credible_line(fit['ref'], fit['j'], bc.cond.line, bc.cond.detector.noise) if fit['each'] else ''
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
    assert refused > 0 and kept > 0      # below the detection limit the check has work to do here
    _skip_unless_reader_build()
    assert (not_fitted, refused, kept) == (26, 11, 13)      # the note's counts, in the reader's environment


def test_p1_credible_is_the_apps_fit_line_series_without_escape_stripping():
    """fitbench's p1+credible against the app's own function, fluorescence.fit_line_series, at the noise
    fitbench passes (the detector's): the same series refused, the same areas and errors for the series kept."""
    not_fitted = refused = kept = 0
    for rep, bc, spec, counts in _series():
        cond, n = bc.cond, len(counts)
        checked = xs.reader('p1+credible', cond, [spec] * n, counts)
        data = [xs._normalise(c, spec.calib) for c in counts]            # the same normalised spectra as fitbench
        lo, hi = cond.box_range()
        o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(cond.line,),
                             x_range=(lo, hi), window=50.0)
        # fallback=False: fitbench's p1+credible is the refusing rung; the app's fallback (#407) is not part of it
        app = fluo.fit_line_series(data, o, poisson=True, detector_width=False, strip_escapes=False, credible=True,
                                   noise_kev=cond.detector.noise, fallback=False)
        if not app['each']:
            assert checked == [None] * n, rep
            if app['refused'] and not app['refused'].startswith('no line in the sum'):    # #407: no number says why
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
    assert refused > 0 and kept > 0
    _skip_unless_reader_build()
    assert (not_fitted, refused, kept) == (34, 11, 5)       # p1 (no escape stripping), in the reader's environment
