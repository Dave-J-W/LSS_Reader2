"""The reader's line fit as the app does it since 2026-11-29 (#260): the '+credible' method ids of
tests/tools/xrf_shootout.py run the plain fit, then refuse the whole series when the line found in the sum cannot
be the element's (lss_core.fluorescence.credible_line). Only the reader's methods run here."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

import numpy as np                 # noqa: E402
import xrf_blanks as xb            # noqa: E402
import xrf_shootout as xs          # noqa: E402
from lss_core import fluorescence as fluo   # noqa: E402

BLANK_CONDITION = 'E10-k|Zn K|1000|0.1'      # the blanks run's condition below the detection limit (the note)
SERIES = 50                                  # as the blanks run: 50 series of 10


def test_the_credible_ids_are_the_line_fits_with_the_check():
    assert xs.CREDIBLE == tuple(m + '+credible' for m in ('p1', 'p1p2', 'p1p3', 'p1p2p3'))
    assert not set(xs.CREDIBLE) & set(xs.METHODS + xs.SINGLE_OPTIONS)     # the plain ids are unchanged
    with pytest.raises(ValueError):
        xs.reader('window+credible', None, [None], [None])


def test_p1p3_credible_refuses_the_series_whose_sum_is_not_credible_and_equals_p1p3_otherwise():
    conds = xb.design(('E10-k',))
    bc = conds[BLANK_CONDITION]
    ci = xb.condition_index(BLANK_CONDITION)
    spec = bc.spectra()
    n = bc.cond.series
    refused = kept = 0
    for rep in range(SERIES):
        rng = np.random.default_rng([xb.SEED, 13, ci, rep])          # the committed draws, as xrf_blanks.run_blank
        counts = [bc.draw(spec, rng) for _ in range(n)]
        plain = xs.reader('p1p3', bc.cond, [spec] * n, counts)
        checked = xs.reader('p1p3+credible', bc.cond, [spec] * n, counts)
        fit = xs.reader_fit('p1p3', bc.cond, [spec] * n, counts)
        why = fluo.credible_line(fit['ref'], fit['j'], bc.cond.line, bc.cond.detector.noise) if fit['each'] else ''
        assert len(checked) == n
        if why:
            refused += 1
            assert checked == [None] * n, rep
        else:
            kept += 1
            assert checked == plain, rep
    assert refused + kept == SERIES
    assert refused > 0 and kept > 0      # below the detection limit the check has work to do here
