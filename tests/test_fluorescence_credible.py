"""#259: the reader's MCA line fit gives no number when the line found in the sum cannot be the element's
(lss_core.fluorescence.credible_line). Near the detection limit the sum's fit can lock onto noise, a "line"
far narrower than the detector makes; every spectrum then inherits that shape and reads the area low with
error bars far too small. The data are the committed public real blank E10-k with a synthetic Zn K line of
known photons added (tests/tools/xrf_blanks.py), the reproduction in the issue."""
import os
import sys
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

import xrf_blanks as xb          # noqa: E402
import xrf_shootout as xs        # noqa: E402
from lss_core import fluorescence as fluo, peaks   # noqa: E402
from lss_core.experiment import FluorescenceResult  # noqa: E402

WEAK = 'E10-k|Zn K|1000|0.1'     # the line's photons 10 % of the background in its box: the detection limit
STRONG = 'E10-k|Zn K|1000|1'


def _series(name, rep):
    """The rep-th series of condition ``name`` as the shootout draws it, its fit options and the truth."""
    bc = xb.design((name.split('|')[0],))[name]
    spec = bc.spectra()
    rng = np.random.default_rng([xb.SEED, 13, xb.condition_index(name), rep])
    data = [xs._normalise(bc.draw(spec, rng), spec.calib) for _ in range(bc.cond.series)]
    o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(bc.cond.line,),
                         x_range=bc.cond.box_range(), window=50.0)
    return data, o, xb.mm.family_photons(spec, bc.cond.target)


def _pulls(both, truth):
    step, j = both['step'], both['j']
    return np.array([(r.peaks[j].area - truth * step / xs.SCALE) / r.peaks[j].area_err for r in both['each']])


@pytest.mark.parametrize('rep', [13, 14, 15])
def test_a_degenerate_sum_gives_no_number(rep):
    data, o, truth = _series(WEAK, rep)
    old = fluo.fit_line_series(data, o, strip_escapes=False, credible=False)
    assert old['each'] and np.median(_pulls(old, truth)) < -3          # the defect: low, with tiny errors
    p = old['ref'].peaks[old['j']]
    assert p.fwhm < 0.5 * fluo.detector_fwhm(o.centres[0])               # a line narrower than the detector makes
    new = fluo.fit_line_series(data, o, strip_escapes=False)
    assert new['each'] == [] and new['j'] is None and not new['ref'].ok
    assert 'not the element' in new['refused'] and new['ref'].message == new['refused']
    assert len(new['xeray']) == len(data)                               # XeRay is reported either way


@pytest.mark.parametrize('rep', [1, 9])
def test_a_credible_sum_is_untouched(rep):
    data, o, truth = _series(WEAK, rep)
    old = fluo.fit_line_series(data, o, strip_escapes=False, credible=False)
    new = fluo.fit_line_series(data, o, strip_escapes=False)
    assert new['refused'] == '' and len(new['each']) == len(old['each']) == len(data)
    assert [r.peaks[new['j']].area for r in new['each']] == [r.peaks[old['j']].area for r in old['each']]
    assert abs(np.median(_pulls(new, truth))) < 2


def test_a_line_at_the_background_is_never_refused():
    for rep in range(16):
        data, o, _ = _series(STRONG, rep)
        both = fluo.fit_line_series(data, o, strip_escapes=False)
        assert both['refused'] == '' and len(both['each']) == len(data), rep


def test_the_rule():
    fw = fluo.detector_fwhm(8.63)
    ref = lambda centre, fwhm: SimpleNamespace(peaks=[SimpleNamespace(centre=centre, fwhm=fwhm)])
    assert fluo.credible_line(ref(8.63, fw), 0, 8.63) == ''
    assert fluo.credible_line(ref(8.63, 0.51 * fw), 0, 8.63) == ''
    assert fluo.credible_line(ref(8.63, 2.49 * fw), 0, 8.63) == ''
    assert 'wide' in fluo.credible_line(ref(8.63, 0.49 * fw), 0, 8.63)
    assert 'wide' in fluo.credible_line(ref(8.63, 2.51 * fw), 0, 8.63)
    assert fluo.credible_line(ref(8.63 + 0.49 * fw, fw), 0, 8.63) == ''
    assert 'from the' in fluo.credible_line(ref(8.63 + 0.51 * fw, fw), 0, 8.63)
    assert fluo.credible_line(ref(9.5, fluo.detector_fwhm(9.5)), 0, None) == ''   # no line asked: width only
    assert fluo.credible_line(ref(8.63, fw), 0, 8.63, noise_kev=0.5) != ''      # the model's width (0.52 keV here), not a truth


def test_fit_lines_leaves_the_readers_columns_empty_and_keeps_xeray():
    data, o, _ = _series(WEAK, 13)
    res = FluorescenceResult(spectra=data, rows=[[k + 1, 0.01 * k, 10.0, 0.0, 0.0] for k in range(len(data))],
                             command='test')
    both = res.fit_lines(o, strip_escapes=False)
    assert both['refused']
    rows = np.asarray(res.rows, float)
    assert np.isnan(rows[:, 3:5]).all()
    assert np.isfinite(rows[:, 5]).sum() == sum(f.ok for f in both['xeray']) > 0
