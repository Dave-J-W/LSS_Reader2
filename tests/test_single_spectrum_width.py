"""#334 (the owner, 2026-12-01, #308 item 2): Fit lines fixes a single spectrum's line width at the detector's by
default; a series keeps the width from its sum; either can be chosen. On one spectrum the free width can only come
from that spectrum's noise. Measured in the session on the committed public blank E10-k with a synthetic Zn K line
(40 draws, the line's own width from the blank's measured lines, the fit's default noise 0.12 keV): at a line equal
to the background in its box, bias -8.2 % -> -1.7 % and pull SD 1.93 -> 1.08; at 0.3 of it +17.7 % -> +4.8 %,
pull SD 2.55 -> 0.96 (OUTPUT_DECISIONS, 2026-12-01)."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fitstudies import xrf_shootout as xs        # noqa: E402
from lss_core.fitcore import fluorescence as fluo   # noqa: E402
from test_fluorescence_credible import _series, STRONG   # noqa: E402


def test_one_spectrum_takes_the_detectors_width_a_series_its_sum(monkeypatch):
    """Since #446's line test a series' sum's line is used only where it beats the detector's width by 25 in χ²:
    this series' does not, so it is read at the detector's width too, by the test (``delta_chi2`` beside);
    with the line test off it takes the sum's width as before the rule."""
    data, o, _ = _series(STRONG, 0)
    one = fluo.fit_line_series(data[:1], o, strip_escapes=False)
    assert one['width_at'] is not None                                   # the detector's width at the line
    assert one['options'].fwhm == fluo.detector_fwhm(one['width_at'], 0.12)
    series = fluo.fit_line_series(data, o, strip_escapes=False)          # a series: the sum's line, tested
    assert series['delta_chi2'] is not None and not series['delta_chi2'] > fluo.LINE_DELTA_CHI2
    assert 'lowers its chi2' in series['fallback']
    free_one = fluo.fit_line_series(data[:1], o, strip_escapes=False, detector_width=False)  # one spectrum's own
    assert 'lowers its chi2' in free_one['fallback']                     # width, tested the same way
    assert fluo.fit_line_series(data, o, strip_escapes=False, detector_width=True)['width_at'] is not None
    monkeypatch.setattr(fluo, 'LINE_DELTA_CHI2', float('-inf'))
    assert fluo.fit_line_series(data, o, strip_escapes=False)['width_at'] is None          # the sum's width
    assert fluo.fit_line_series(data[:1], o, strip_escapes=False, detector_width=False)['width_at'] is None


def _one_spectrum_reads(dw):
    rel, pulls = [], []
    for rep in range(40):
        data, o, truth = _series(STRONG, rep)
        b = fluo.fit_line_series(data[:1], o, strip_escapes=False, detector_width=dw)
        pk = b['each'][0].peaks[b['j']]
        t = truth * b['step'] / xs.SCALE
        rel.append(pk.area / t - 1)
        pulls.append((pk.area - t) / pk.area_err)
    return np.mean(rel), np.std(rel, ddof=1), np.std(pulls, ddof=1)


@pytest.mark.slow       # 44 s on CI (#439); the default's wiring is the test above, in quick
def test_on_one_spectrum_the_detectors_width_reads_the_truth_better(monkeypatch):
    """The 40 draws measured (seeds 0-39, deterministic) at a line equal to the background in its box: the
    free width scatters more and claims too little; ten draws are too few to compare spreads. The free width is
    measured with #446's line test off (with it on, a free width that does not beat the detector's by 25 in χ²
    is read at the detector's width: below)."""
    default = _one_spectrum_reads(None)
    with monkeypatch.context() as mp:
        mp.setattr(fluo, 'LINE_DELTA_CHI2', float('-inf'))
        free = _one_spectrum_reads(False)
    assert abs(default[0]) < 0.03 < abs(free[0]) and default[1] < free[1]       # -1.7 % / -8.2 %
    assert default[2] < 1.3 < 1.6 < free[2]                                      # 1.08 / 1.93
    ruled = _one_spectrum_reads(False)            # the free width asked, the line test on (the reader's default)
    assert abs(ruled[0]) < 0.03 and ruled[2] < 1.3
