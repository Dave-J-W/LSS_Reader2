"""#259: the reader's MCA line fit gives no number when the line found in the sum cannot be the element's
(lss_core.fitcore.fluorescence.credible_line). Near the detection limit the sum's fit can lock onto noise, a "line"
far narrower than the detector makes; every spectrum then inherits that shape and reads the area low with
error bars far too small. The data are the committed public real blank E10-k with a synthetic Zn K line of
known photons added (fitstudies/xrf_blanks.py), the reproduction in the issue."""
import os
import sys
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

from fitstudies import xrf_blanks as xb          # noqa: E402
from fitstudies import xrf_shootout as xs        # noqa: E402
from lss_core.fitcore import fluorescence as fluo, peaks   # noqa: E402
from lss_core.fitcore.elements import UNCHECKED   # noqa: E402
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


@pytest.mark.parametrize('rep', [31])
def test_a_degenerate_sum_is_not_used(rep, monkeypatch):
    """#259: the degenerate sum's shape is not used. Without the fallback (``fallback=False``) the number is the
    unchecked fit's, the sum's line as found, said so (#739 step 9b, a deliberate change: before, no number); by
    default (#407) every spectrum is fitted at the detector's width and the asked energy, flagged with the check's
    words, ``refused`` empty, and the limits beside.
    Since the sum's fit starts from a grid (#441, xrf-fitbench's sum-fit rule) it no longer stops on these
    degenerate lines (test_the_grid_finds_no_degenerate_line), so the check is tested on the sum's single start
    of before the grid (``START_WIDTHS`` empty). There the defect reproduced on reps 13 and 14 (lines 0.19 and
    0.17 x the detector's width, median pulls -5.7 and -5.8); rep 15 stopped with the sum's tighter tolerance.
    Since #762 every start, the single one too, takes its heights from the weighted linear fit of its shape, and the
    single start stops on a degenerate line far less often: on reps 0 to 40 in 1 against 6 before (13, 14, 20, 23,
    25, 29), and on none of reps 41 to 90. Rep 31 is the one left (0.09 x the detector's width, median pull -13): a
    deliberate change of this expectation, the check tested where the defect still reproduces."""
    monkeypatch.setattr(peaks, 'START_WIDTHS', ())
    data, o, truth = _series(WEAK, rep)
    old = fluo.fit_line_series(data, o, strip_escapes=False, credible=False)
    assert old['each'] and np.median(_pulls(old, truth)) < -3          # the defect: low, with tiny errors
    p = old['ref'].peaks[old['j']]
    assert p.fwhm < 0.5 * fluo.detector_fwhm(o.centres[0])               # a line narrower than the detector makes
    bare = fluo.fit_line_series(data, o, strip_escapes=False, fallback=False)
    assert bare['refused'] == '' and bare['j'] == 0 and bare['fallback'].startswith(UNCHECKED)   # #739 step 9b
    assert 'not the element' in bare['fit_lines_refused'] and bare['fallback_kind'] == ''
    assert [(r.peaks[0].area, r.peaks[0].area_err) for r in bare['each']] == \
        [(r.peaks[old['j']].area, r.peaks[old['j']].area_err) for r in old['each']]    # the sum's line, unchecked
    assert len(bare['xeray']) == len(data)                              # XeRay is reported either way
    new = fluo.fit_line_series(data, o, strip_escapes=False)
    assert new['refused'] == '' and new['fallback'].startswith(bare['fit_lines_refused'] + '; ')
    assert len(new['each']) == len(data)
    assert 'conditional on that width' in new['fallback'] and 'noise not set: the width is assumed' in new['fallback']
    assert new['fallback_kind'] == 'asked'
    q = new['ref'].peaks[new['j']]
    assert q.centre == o.centres[0] and q.fwhm == pytest.approx(fluo.detector_fwhm(o.centres[0]))
    assert np.isnan(q.centre_err) and all(np.isnan(r.peaks[new['j']].centre_err) for r in new['each'])  # #627: given
    assert new['width_at'] == o.centres[0] and new['ref'].message.startswith('fallback: ')
    assert [r['area'] for r in new['limits']] == [r['area'] for r in bare['limits']]
    assert np.array_equal([f.area for f in new['xeray']], [f.area for f in bare['xeray']], equal_nan=True)


@pytest.mark.parametrize('rep', [13, 14, 15])
def test_the_grid_finds_no_degenerate_line(rep):
    """#441's grid on the series #259 was found on: the sum's lowest χ² is a line of about the detector's width
    (0.89, 0.84 and 0.99 x), read without the defect's bias, and the series falls back by the line test (#446:
    it does not beat the detector's width by 25 in χ²), never by the width and centre check."""
    data, o, truth = _series(WEAK, rep)
    old = fluo.fit_line_series(data, o, strip_escapes=False, credible=False)
    p = old['ref'].peaks[old['j']]
    assert 0.5 < p.fwhm / fluo.detector_fwhm(o.centres[0]) < 2.5 and abs(np.median(_pulls(old, truth))) < 2
    new = fluo.fit_line_series(data, o, strip_escapes=False)
    assert 'lowers its chi2' in new['fallback'] and 'not the element' not in new['fallback']


@pytest.mark.parametrize('rep', [1, 9])
def test_a_credible_sum_is_untouched(rep, monkeypatch):
    """The width and centre check leaves a credible sum's line as it is. Since #446's line test these weak series
    fall back by that test, never by the check, so the check alone is compared with the line test off (before
    the rule the defaults were compared)."""
    data, o, truth = _series(WEAK, rep)
    old = fluo.fit_line_series(data, o, strip_escapes=False, credible=False)
    ruled = fluo.fit_line_series(data, o, strip_escapes=False)
    assert 'lowers its chi2' in ruled['fallback'] and 'not the element' not in ruled['fallback']
    monkeypatch.setattr(fluo, 'LINE_DELTA_CHI2', float('-inf'))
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


def test_fit_lines_fills_the_readers_columns_with_the_fallback_and_keeps_xeray():
    """#407: the scripting result's rows hold the fallback (before: NaN, no number), flagged in ``lines``;
    with ``fallback=False`` in fit_line_series they would stay empty (test_a_degenerate_sum_is_not_used).
    Since #441's grid and #446's line test this series falls back by the line test, not the width check (before:
    'not the element'; a deliberate change of this expectation)."""
    data, o, _ = _series(WEAK, 13)
    res = FluorescenceResult(spectra=data, rows=[[k + 1, 0.01 * k, 10.0, 0.0, 0.0] for k in range(len(data))],
                             command='test')
    both = res.fit_lines(o, strip_escapes=False)
    assert both['refused'] == '' and 'lowers its chi2' in both['fallback'] and res.lines['fallback']
    rows = np.asarray(res.rows, float)
    assert np.isfinite(rows[:, 3:5]).all() and (rows[:, 4] > 0).all()
    assert rows[:, 3] == pytest.approx([r.peaks[both['j']].area / both['step'] for r in both['each']])
    assert np.isfinite(rows[:, 5]).sum() == sum(f.ok for f in both['xeray']) > 0
    assert len(both['limits']) == len(data)


# ---- #407: the series fit's window covers the box ------------------------------------------------------------

LINE = 8.05                       # keV: Cu Kα, a common line at 10 keV
E_AXIS = np.arange(7.0, 9.1, 0.01)


def _curved(rng, area, n=10, bg=200.0, curve=1.0, at=LINE, wide=1.0):
    """``n`` spectra (energy, counts, σ) of a Gaussian line of ``area`` counts × keV/0.01 at ``at`` keV, ``wide`` ×
    the detector's width there, on a background curved by ``curve`` over ±0.4 keV about LINE: the known truth of
    the #407 tests."""
    sd = wide * fluo.detector_fwhm(at) / (2 * np.sqrt(2 * np.log(2)))
    lam = bg * (1 + curve * ((E_AXIS - LINE) / 0.4) ** 2) + \
        area * 0.01 * np.exp(-0.5 * ((E_AXIS - at) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))
    out = []
    for _ in range(n):
        y = rng.poisson(lam).astype(float)
        out.append(np.column_stack([E_AXIS, y, np.sqrt(np.maximum(y, 1))]))
    return out


def _box_options(window=0.0):
    fw = fluo.detector_fwhm(LINE)
    return peaks.FitOptions(background='quadratic', n_peaks=1, centres=(LINE,), x_range=(LINE - 2 * fw, LINE + 2 * fw),
                            window=window)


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


@pytest.mark.slow                     # 38 s on CI (#439); the box window's wiring is test_the_series_window_is_the_box
def test_the_box_window_reads_a_strong_line_on_a_curved_background_honestly():
    """Known truth, 16 series of 10 (fit-statistics-pitfalls 8: not one seed): a line of 3000 counts on a curved
    background. Measured 2026-12-03 (40 series): the window before #407 (±0.8 FWHM here) read pull SD 1.71 and
    68 % coverage 0.43; the box 1.24 and 0.59 (the sum's width is held, not propagated: the pull SD stays a
    little above 1). Bounds: the box's pull SD below 1.45 and |pull mean| below 0.3 (the old window's arm was
    dropped in the #407 review: it tested code that no longer runs)."""
    new = []
    for rep in range(16):
        data = _curved(np.random.default_rng([407, rep]), 3000)
        b = fluo.fit_line_series(data, _box_options(), strip_escapes=False, credible=False)
        new += [_pull(r, b['j'], 3000) for r in b['each']]
    new = np.array(new)
    assert len(new) >= 150
    assert abs(new.mean()) < 0.3 and new.std() < 1.45


def test_a_single_spectrum_keeps_its_window():
    """One spectrum: the width is the detector's and the window was 3 × that width, already wider than Fit lines'
    box of ±2 widths, so the box window changes nothing (#407)."""
    data = _curved(np.random.default_rng([407, 99]), 3000, n=1)
    a = fluo.fit_line_series(data, _box_options(), strip_escapes=False)
    b = fluo.fit_line_series(data, _box_options(3 * fluo.detector_fwhm(LINE)), strip_escapes=False)
    assert a['width_at'] == LINE and a['each'][0].peaks[a['j']].area == b['each'][0].peaks[b['j']].area


# ---- #407: never refuse: the fallback at the detector's width -----------------------------------------------

def _detection_limit(rep):
    data = _curved(np.random.default_rng([4072, 100, rep]), 100)
    b = fluo.fit_line_series(data, _box_options(), strip_escapes=False)
    assert b['refused'] == '' and len(b['each']) == len(data)                   # never refused
    return b


def test_the_fallback_reads_a_line_at_the_detection_limit():
    """Quick (#439): one series of the test below. The check refuses the sum's line and the fallback reads every
    spectrum, with a finite area and a positive error."""
    b = _detection_limit(1)
    assert b['fallback']
    assert all(np.isfinite(r.peaks[b['j']].area) and r.peaks[b['j']].area_err > 0 for r in b['each'])


@pytest.mark.slow                     # 133 s on CI (#439); one series is test_the_fallback_reads_a_line_at_...
def test_the_fallback_is_honest_at_the_detection_limit():
    """Known truth, 24 series of 10 (not one seed): a line of 100 counts (half the background of one channel per
    0.01 keV, about 7 % of the box's counts) on the curved background; the check refuses the sum's line in most
    series and the fallback reads them. Measured 2026-12-03 (40 series): fallback in 31, pull mean −0.17, SD
    0.98, 68 % coverage 0.65 (the mean a little low: the series that fall back are those whose sum looks
    weakest). Bounds: |pull mean| below 0.35, SD 0.8–1.2, at least 150 pulls."""
    pulls = []
    for rep in range(24):
        b = _detection_limit(rep)
        if b['fallback']:
            pulls += [_pull(r, b['j'], 100) for r in b['each']]
    p = np.array(pulls)
    assert len(p) >= 150
    assert abs(p.mean()) < 0.35 and 0.8 < p.std() < 1.2


def _no_line(rep):
    data = _curved(np.random.default_rng([4072, 0, rep]), 0)
    b = fluo.fit_line_series(data, _box_options(), strip_escapes=False)
    assert b['fallback'] and b['refused'] == '' and len(b['limits']) == len(data)
    return b


def test_the_fallback_reads_no_line():
    """Quick (#439): one series of the test below. No line: every spectrum falls back, with its limit, and the
    areas are not clipped at 0."""
    b = _no_line(0)
    areas = [r.peaks[b['j']].area for r in b['each']]
    assert min(areas) < 0 < max(areas)


@pytest.mark.slow                     # 78 s on CI (#439); one series is test_the_fallback_reads_no_line
def test_the_fallback_reads_no_line_as_zero_with_its_sign():
    """No line at all (16 series of 10): the sum shows none or none credible, every spectrum falls back, the
    areas scatter about 0 with both signs (never clipped) and pull SD near 1 (measured: mean +0.01, SD 0.94 over
    40 series)."""
    pulls, negative = [], 0
    for rep in range(16):
        b = _no_line(rep)
        pulls += [_pull(r, b['j'], 0) for r in b['each']]
        negative += sum(r.peaks[b['j']].area < 0 for r in b['each'])
    p = np.array(pulls)
    assert abs(p.mean()) < 0.25 and 0.8 < p.std() < 1.2
    assert 0.3 < negative / len(p) < 0.7


@pytest.mark.parametrize('what', ['no energy', 'no box', 'fallback=False'])
def test_the_fallback_needs_an_energy_and_a_box(what):
    """Without an asked energy or a box there is no fallback: as before #407, no number and the reason in
    ``refused``. With ``fallback=False`` the number is the unchecked fit's, said so (#739 step 9b, a deliberate
    change: before, no number there either). The data: no line, and a sum whose line the check refuses."""
    data = _curved(np.random.default_rng([4072, 0, 0]), 0)
    o = _box_options()
    kw = {}
    if what == 'no energy':
        o = peaks.FitOptions(background='quadratic', n_peaks=1, x_range=o.x_range)
    elif what == 'no box':
        o = peaks.FitOptions(background='quadratic', n_peaks=1, centres=(LINE,))
    else:
        kw = dict(fallback=False)
    b = fluo.fit_line_series(data, o, strip_escapes=False, **kw)
    assert b['fallback_kind'] == ''
    if what == 'fallback=False':
        assert b['each'] and b['refused'] == '' and b['j'] == 0 and b['fallback'].startswith(UNCHECKED)
        assert b['fit_lines_refused'] and all(np.isfinite(r.peaks[0].area) and r.peaks[0].area_err > 0
                                              for r in b['each'])
    else:
        assert b['each'] == [] and b['refused'] and b['j'] is None and b['fallback'] == ''


def test_the_fallback_passes_progress_and_does_not_depend_on_it(monkeypatch):
    """The fallback's fits step a 'Fallback fits' stage once per spectrum (#398), and the result does not depend
    on the progress."""
    from lss_core.progress import Progress
    stages, steps = [], []
    real_stage, real_step = Progress.stage, Progress.step

    def stage(self, weight=1, total=None, text=''):
        child = real_stage(self, weight, total, text)
        stages.append((text, child))
        return child

    def step(self, n=1, text=None):
        node = self
        while node is not None:
            steps.append(id(node))
            node = node._parent
        return real_step(self, n, text)
    monkeypatch.setattr(Progress, 'stage', stage)
    monkeypatch.setattr(Progress, 'step', step)
    data = _curved(np.random.default_rng([4072, 0, 1]), 0)
    prog = Progress()
    a = fluo.fit_line_series(data, _box_options(), strip_escapes=False, progress=prog)
    monkeypatch.undo()
    b = fluo.fit_line_series(data, _box_options(), strip_escapes=False)
    assert a['fallback'] and prog.finished and prog.fraction == pytest.approx(1.0)
    fb = [c for t, c in stages if t == 'Fallback fits']
    assert fb and sum(steps.count(id(c)) for c in fb) >= len(data)        # stepped once per spectrum at least
    assert [r.peaks[0].area for r in a['each']] == [r.peaks[0].area for r in b['each']]


def _off_energy_pulls(reps):
    pulls = []
    for rep in reps:
        data = _curved(np.random.default_rng([4073, rep]), 30000, at=8.15)
        b = fluo.fit_line_series(data, _box_options(), strip_escapes=False)
        assert b['refused'] == '' and b['fallback_kind'] == 'centre' and 'from the 8.050 keV asked' in b['fallback']
        assert 'at the sum\'s line, 8.15' in b['fallback'] and b['width_at'] == pytest.approx(8.15, abs=0.01)
        pulls += [_pull(r, b['j'], 30000) for r in b['each']]
    return np.array(pulls)


def test_a_strong_line_off_the_asked_energy_is_read_at_the_sums_line():
    """#407 review: Cu Kα of 30000 counts at 8.15 keV asked at 8.05 (a calibration offset of 0.55 FWHM): the
    check refuses the sum's line (its centre), and the fixed-shape fit at the asked energy does not describe the
    sum (it read 14342 ± 256, pull −61, with the sum's χ²/dof 3128 unread). Now the fallback reads the sum's fit,
    runs at the sum's line and says so. Quick (#439): one series of 10, every pull within ±4; the six series are
    the slow test below."""
    assert np.abs(_off_energy_pulls([0])).max() < 4


@pytest.mark.slow                     # 20 s on CI (#439)
def test_a_strong_line_off_the_asked_energy_reads_honestly_over_six_series():
    """The test above over 6 series of 10: every pull within ±4, the mean within ±1."""
    p = _off_energy_pulls(range(6))
    assert np.abs(p).max() < 4 and abs(p.mean()) < 1


def test_a_line_far_wider_than_the_detector_gets_its_errors_scaled():
    """A very strong line 3 × the detector's width (300000 counts): its width is not credible, and the fixed shape
    describes the sum neither at the asked energy nor at the sum's line (χ²/dof above ``FALLBACK_MISFIT_CHI2``):
    the fallback stays at the asked energy and each spectrum's error is times √(its χ²/dof) where above 1, and
    says so."""
    data = _curved(np.random.default_rng([4074, 0]), 300000, wide=3.0)
    b = fluo.fit_line_series(data, _box_options(), strip_escapes=False)
    assert b['refused'] == '' and b['fallback_kind'] == 'scaled' and 'times the square root' in b['fallback']
    assert b['ref'].chi2_dof > fluo.FALLBACK_MISFIT_CHI2 and b['width_at'] == LINE
    o = _box_options()
    tot = fluo._fallback_fits(data[0][:, 0], data, None, o, LINE, 0.12, True, 'x')
    assert tot[-1] == 'scaled'
    for r in b['each']:                             # the scaled error: its own sqrt(chi2/dof), never below 1 x
        assert r.peaks[0].area_err > 0


def test_a_blank_like_misfit_below_the_gate_is_left_alone():
    """No line, a background the box's quadratic follows: the sum's χ²/dof stays far below the gate and the
    fallback is the plain one at the asked energy (kind 'asked')."""
    b = fluo.fit_line_series(_curved(np.random.default_rng([4072, 0, 6]), 0), _box_options(), strip_escapes=False)
    assert b['fallback_kind'] == 'asked' and b['ref'].chi2_dof < 2


def test_a_line_outside_the_box_gets_the_area_at_the_asked_energy():
    """#407 review: the line asked for outside the box (widened by one detector width either side) has nothing of
    itself in the box. Before #739 step 9b Fit lines gave no number there (its fallback read 0 ± 0), no limits, and
    ``refused`` said why. Since 9b (a deliberate change; the owner: a fit never refuses) the area at the asked
    energy, from what the box holds of the line: finite, with a non-zero error, flagged with the old reason."""
    data = _curved(np.random.default_rng([4072, 0, 2]), 0)
    o = peaks.FitOptions(background='quadratic', n_peaks=1, centres=(9.0,), x_range=_box_options().x_range)
    b = fluo.fit_line_series(data, o, strip_escapes=False)
    assert b['refused'] == '' and b['fit_lines_refused'].startswith('the line asked for (9 keV) is outside the box')
    assert b['fit_lines_refused'] in b['fallback'] and b['fallback_kind'] == 'asked' and len(b['each']) == len(data)
    assert all(np.isfinite(r.peaks[0].area) and r.peaks[0].area_err > 0 and r.peaks[0].centre == 9.0
               for r in b['each'])


def test_a_zero_fallback_error_gets_a_floored_number(monkeypatch):
    """Before #739 step 9b any zero (or not finite) fallback error gave no number, the reason in ``refused``. Since
    9b (a deliberate change) each point is the line at the detector's width at the asked energy, any error that comes
    out zero floored at the line's own information, with the reason."""
    import dataclasses
    real = peaks.fit_series

    def zero(*a, **k):
        ref, each = real(*a, **k)
        if k.get('reference') is not None:
            each = [dataclasses.replace(r, peaks=[dataclasses.replace(p, area_err=0.0) for p in r.peaks]) for r in each]
        return ref, each
    monkeypatch.setattr(peaks, 'fit_series', zero)
    b = fluo.fit_line_series(_curved(np.random.default_rng([4072, 0, 3]), 0), _box_options(), strip_escapes=False)
    assert b['each'] and b['refused'] == '' and 'zero or not finite' in b['fit_lines_refused']
    assert 'floored' in b['fallback'] and all(np.isfinite(r.peaks[0].area_err) and r.peaks[0].area_err > 0
                                              for r in b['each'])


def test_a_box_too_small_for_the_fallback_still_gets_a_number():
    """A box of three channels: neither the sum's fit nor the fallback's can run. Before #739 step 9b: no number,
    ``refused`` said why. Since 9b (a deliberate change) the line at the detector's width at the asked energy, with a
    non-zero error, the reason kept."""
    data = _curved(np.random.default_rng([4072, 0, 4]), 0)
    o = peaks.FitOptions(background='quadratic', n_peaks=1, centres=(LINE,), x_range=(LINE - 0.011, LINE + 0.011))
    b = fluo.fit_line_series(data, o, strip_escapes=False)
    assert b['each'] and b['refused'] == '' and 'too few channels' in b['fit_lines_refused']
    assert all(np.isfinite(r.peaks[0].area) and r.peaks[0].area_err > 0 for r in b['each'])


def test_the_fallback_says_when_it_sets_aside_the_options_and_when_the_noise_is_set():
    data = _curved(np.random.default_rng([4072, 0, 5]), 0)
    import dataclasses
    o = dataclasses.replace(_box_options(0.05), shape='lorentzian')
    b = fluo.fit_line_series(data, o, strip_escapes=False, noise_set=True)
    # the core is kept since the owner's answer of 2026-12-19 (#739: "the fallback keeps the user's core"); the window
    # is still set aside
    assert b['fallback'] and "sets aside the Fit options' window (+-0.05 keV): a lorentzian" in b['fallback']
    assert "the line a lorentzian, the Fit options' core" in b['fallback'] and 'shape (lorentzian)' not in b['fallback']
    assert all(r.peaks[0].shape == 'lorentzian' for r in b['each'])
    assert 'noise not set' not in b['fallback']
    c = fluo.fit_line_series(data, _box_options(), strip_escapes=False, noise_kev=0.13)
    assert c['fallback'] and 'noise not set' not in c['fallback'] and 'sets aside' not in c['fallback']


def _voigt_like(h, eta, n=6, bg=200.0, curve=1.0, at=LINE):
    """``n`` spectra without noise (the expected counts, sigma their square root) of a line of height ``h`` counts
    per channel at ``at`` keV, the detector's width there, a pseudo-Voigt of Lorentzian share ``eta`` (1: a
    Lorentzian) as ``peaks`` draws one, on the background of ``_curved``. Returns (spectra, the area / 0.01)."""
    fw = fluo.detector_fwhm(at)
    u = (E_AXIS - at) / fw
    lam = bg * (1 + curve * ((E_AXIS - LINE) / 0.4) ** 2) + \
        h * (eta / (1 + 4 * u ** 2) + (1 - eta) * np.exp(-4 * np.log(2) * u ** 2))
    area = h * fw * (eta * np.pi / 2 + (1 - eta) * np.sqrt(np.pi / (4 * np.log(2))))
    return [np.column_stack([E_AXIS, lam, np.sqrt(lam)]) for _ in range(n)], area / 0.01


@pytest.mark.parametrize('eta', [1.0, 0.4])
def test_the_fallback_keeps_the_users_core_and_so_reads_a_line_of_that_core_unbiased(monkeypatch, eta):
    """Known truth for the owner's answer of 2026-12-19 (#739 comment 7879611576: "the fallback keeps the user's
    core"): spectra without noise of a Lorentzian line (eta 1) or a pseudo-Voigt (eta 0.4) at the detector's width,
    the sum's line refused so that the fallback fires. With that core in the Fit options the fallback reads the area
    drawn to 0.1 % (a pseudo-Voigt's share fitted on the sum, to 0.01); a Gaussian at the same width, the fallback's
    line whatever the core before, reads it more than 10 % low."""
    import dataclasses
    monkeypatch.setattr(fluo, 'credible_line', lambda *a, **k: 'refused for the test')
    data, truth = _voigt_like(40.0, eta)
    core = 'lorentzian' if eta == 1.0 else 'pseudo-voigt'
    kept = fluo.fit_line_series(data, dataclasses.replace(_box_options(), shape=core), strip_escapes=False,
                                noise_set=True)
    gauss = fluo.fit_line_series(data, _box_options(), strip_escapes=False, noise_set=True)
    assert kept['fallback'] and gauss['fallback'] and "the line a %s, the Fit options' core" % core in kept['fallback']
    got = np.array([r.peaks[0].area / 0.01 for r in kept['each']])
    old = np.array([r.peaks[0].area / 0.01 for r in gauss['each']])
    assert np.all(np.abs(got / truth - 1) < 1e-3), got / truth
    assert np.all(old / truth - 1 < -0.10), old / truth
    if core == 'pseudo-voigt':
        assert all(abs(r.peaks[0].eta - eta) < 0.01 for r in kept['each'])


def test_fit_series_with_a_given_shape_keeps_negative_heights():
    """``peaks.fit_series(reference=)``: the shape given, the sum and each spectrum linear, heights of either
    sign (the sum's own fit bounds its height at 0, so it cannot carry an absent line)."""
    x = np.linspace(7.0, 9.0, 201)
    rng = np.random.default_rng(5)
    ys = [rng.poisson(100.0, x.size).astype(float) for _ in range(30)]
    o = peaks.FitOptions(background='linear', fix_centres=True, fwhm=0.18, centres=(8.0,))
    shape = peaks.FitResult([peaks.Peak(8.0, 0, 0.18, 0, 0, 0, 0, 0)], np.zeros(0), 8.0, 1.0, float('nan'),
                            (7.0, 9.0), 201, True, 'given', o)
    ref, each = peaks.fit_series(x, ys, [np.sqrt(y) for y in ys], o, reference=shape)
    h = np.array([r.peaks[0].height for r in each])
    assert len(each) == 30 and (h < 0).any() and (h > 0).any()
    assert ref.message == 'given' and ref.peaks[0].centre == 8.0 and ref.window == (7.0, 9.0)
    assert ref.peaks[0].height == pytest.approx(h.sum(), rel=0.05, abs=3 * np.std(h) * np.sqrt(30))
