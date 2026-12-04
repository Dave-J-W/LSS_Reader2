"""#334 (the owner, 2026-12-01, #308 item 2): Fit lines fixes a single spectrum's line width at the detector's by
default; a series keeps the width from its sum; either can be chosen. On one spectrum the free width can only come
from that spectrum's noise. Measured in the session on the committed public blank E10-k with a synthetic Zn K line
(40 draws, the line's own width from the blank's measured lines, the fit's default noise 0.12 keV): at a line equal
to the background in its box, bias -8.2 % -> -1.7 % and pull SD 1.93 -> 1.08; at 0.3 of it +17.7 % -> +4.8 %,
pull SD 2.55 -> 0.96 (OUTPUT_DECISIONS, 2026-12-01)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import xrf_shootout as xs        # noqa: E402
from lss_core.fitcore import fluorescence as fluo   # noqa: E402
from test_fluorescence_credible import _series, STRONG   # noqa: E402


def test_one_spectrum_takes_the_detectors_width_a_series_its_sum():
    data, o, _ = _series(STRONG, 0)
    one = fluo.fit_line_series(data[:1], o, strip_escapes=False)
    assert one['width_at'] is not None                                   # the detector's width at the line
    assert one['options'].fwhm == fluo.detector_fwhm(one['width_at'], 0.12)
    assert fluo.fit_line_series(data, o, strip_escapes=False)['width_at'] is None          # a series: the sum
    assert fluo.fit_line_series(data[:1], o, strip_escapes=False, detector_width=False)['width_at'] is None
    assert fluo.fit_line_series(data, o, strip_escapes=False, detector_width=True)['width_at'] is not None


def test_on_one_spectrum_the_detectors_width_reads_the_truth_better():
    """The 40 draws measured (seeds 0-39, deterministic) at a line equal to the background in its box: the
    free width scatters more and claims too little; ten draws are too few to compare spreads."""
    res = {}
    for dw in (False, None):
        rel, pulls = [], []
        for rep in range(40):
            data, o, truth = _series(STRONG, rep)
            b = fluo.fit_line_series(data[:1], o, strip_escapes=False, detector_width=dw)
            pk = b['each'][0].peaks[b['j']]
            t = truth * b['step'] / xs.SCALE
            rel.append(pk.area / t - 1)
            pulls.append((pk.area - t) / pk.area_err)
        res[dw] = (np.mean(rel), np.std(rel, ddof=1), np.std(pulls, ddof=1))
    assert abs(res[None][0]) < 0.03 < abs(res[False][0]) and res[None][1] < res[False][1]       # -1.7 % / -8.2 %
    assert res[None][2] < 1.3 < 1.6 < res[False][2]                                            # 1.08 / 1.93
