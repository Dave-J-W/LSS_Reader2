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


# ---- #407: the series fit's window covers the box ------------------------------------------------------------

LINE = 8.05                       # keV: Cu Kα, as the owner's 10 keV run
E_AXIS = np.arange(7.0, 9.1, 0.01)


def _curved(rng, area, n=10, bg=200.0, curve=1.0):
    """``n`` spectra (energy, counts, σ) of a Gaussian line of ``area`` counts × keV/0.01 at the detector's width
    on a background curved by ``curve`` over ±0.4 keV: the known truth of the #407 tests."""
    sd = fluo.detector_fwhm(LINE) / (2 * np.sqrt(2 * np.log(2)))
    lam = bg * (1 + curve * ((E_AXIS - LINE) / 0.4) ** 2) + \
        area * 0.01 * np.exp(-0.5 * ((E_AXIS - LINE) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))
    out = []
    for _ in range(n):
        y = rng.poisson(lam).astype(float)
        out.append(np.column_stack([E_AXIS, y, np.sqrt(np.maximum(y, 1))]))
    return out


def _box_options(window=0.0):
    fw = fluo.detector_fwhm(LINE)
    return peaks.FitOptions(background='quadratic', n_peaks=1, centres=(LINE,), x_range=(LINE - 2 * fw, LINE + 2 * fw),
                            window=window)


def _old_window(data, o):
    """The window ``peaks.fit_all`` took before #407: 3 × the peak search's first width estimate on the sum."""
    tot = np.sum([d[:, 1] for d in data], axis=0)
    st = np.sqrt(np.sum([d[:, 2] ** 2 for d in data], axis=0))
    x = data[0][:, 0]
    sel = (x >= o.x_range[0]) & (x <= o.x_range[1])
    found = peaks.find_peaks(x[sel], tot[sel], st[sel], max_peaks=1, min_prominence=o.min_prominence)
    near = [d for d in found if abs(d['centre'] - LINE) < 3 * d['fwhm']]
    step = float(np.median(np.diff(x)))
    return max(3 * (near[0]['fwhm'] if near else 5 * step), 6 * step)


def _pull(r, j, truth):
    p = r.peaks[j]
    return (p.area / 0.01 - truth) / (p.area_err / 0.01)


def test_the_series_window_is_the_box():
    """With a box and no window (Fit lines' own), the series fit is the fit over the whole box: the same numbers
    as a window that covers it, to the last digit; and the window it used reaches both of the box's edges."""
    data = _curved(np.random.default_rng([407, 0]), 3000)
    a = fluo.fit_line_series(data, _box_options(), strip_escapes=False)
    b = fluo.fit_line_series(data, _box_options(50.0), strip_escapes=False)
    assert a['each'] and [r.peaks[a['j']].area for r in a['each']] == [r.peaks[b['j']].area for r in b['each']]
    lo, hi = _box_options().x_range
    assert a['ref'].window[0] <= lo + 0.011 and a['ref'].window[1] >= hi - 0.011


def test_the_box_window_reads_a_strong_line_on_a_curved_background_honestly():
    """Known truth, 16 series of 10 (fit-statistics-pitfalls 8: not one seed): a line of 3000 counts on a curved
    background. Measured 2026-12-03 (40 series): the window before #407 (±0.8 FWHM here) read pull SD 1.71 and
    68 % coverage 0.43; the box 1.24 and 0.59 (the sum's width is held, not propagated: the pull SD stays a
    little above 1). Bounds: the box's pull SD below 1.45 and |pull mean| below 0.3; the old window's SD above
    1.45."""
    new, old = [], []
    for rep in range(16):
        data = _curved(np.random.default_rng([407, rep]), 3000)
        for pulls, o in ((new, _box_options()), (old, _box_options(_old_window(data, _box_options())))):
            b = fluo.fit_line_series(data, o, strip_escapes=False, credible=False)
            pulls += [_pull(r, b['j'], 3000) for r in b['each']]
    new, old = np.array(new), np.array(old)
    assert len(new) >= 150
    assert abs(new.mean()) < 0.3 and new.std() < 1.45
    assert old.std() > 1.45


def test_a_single_spectrum_keeps_its_window():
    """One spectrum: the width is the detector's and the window was 3 × that width, already wider than Fit lines'
    box of ±2 widths, so the box window changes nothing (#407)."""
    data = _curved(np.random.default_rng([407, 99]), 3000, n=1)
    a = fluo.fit_line_series(data, _box_options(), strip_escapes=False)
    b = fluo.fit_line_series(data, _box_options(3 * fluo.detector_fwhm(LINE)), strip_escapes=False)
    assert a['width_at'] == LINE and a['each'][0].peaks[a['j']].area == b['each'][0].peaks[b['j']].area
