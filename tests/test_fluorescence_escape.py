"""#261: the Si escape fitted on the series' sum (``fluorescence.fit_escape``, Fit lines' ``strip_escapes='auto'``)
and the 95 % Feldman–Cousins limit where Fit lines gives no number (``fluorescence.line_limits``). The data are
the committed public real blanks with synthetic lines of known photons (``fitstudies/xrf_blanks.py``), the truth
each estimator's own factor on the clean twin times the photons (``tests/tools/xrf_escape_limits.py``). The study
and its numbers: ``docs/notes/2026-12-02-escape-fit-and-limits.md``."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

from fitstudies import xrf_blanks as xb               # noqa: E402
import xrf_escape_limits as el        # noqa: E402
from fitstudies import xrf_shootout as xs             # noqa: E402
from lss_core.fitcore import fluorescence as fluo, peaks   # noqa: E402

TI = 'E6.1-c|Ti K|3000|0.3'           # Ti Kα one line width above the scatter's escape (6.1 keV blank)
NI = 'E9.2-a|Ni K|3000|0.3'           # Ni Kα on the elastic's escape (9.2 keV): the two cannot be told apart
BARE = 'E10-k|Zn K|1000|0'            # no line at all: Fit lines refuses, the limits stand in


def _series(name, rep):
    bc = xb.design((name.split('|')[0],))[name]
    spec = bc.spectra()
    rng = np.random.default_rng([xb.SEED, 13, xb.condition_index(name), rep])
    data = [xs._normalise(bc.draw(spec, rng), spec.calib) for _ in range(bc.cond.series)]
    truth = xb.mm.family_photons(spec, bc.cond.target) if bc.photons > 0 else 0.0
    return bc, data, el._options(bc), truth


def _pulls(name, mode, reps):
    bc, *_ = _series(name, 0)
    k = el.factors(bc)[mode][0]
    out, used = [], []
    for rep in reps:
        bc, data, o, truth = _series(name, rep)
        b = fluo.fit_line_series(data, o, strip_escapes=el._mode_arg(mode), noise_kev=bc.cond.detector.noise)
        used.append(bool(b['escape'] and b['escape']['used']))
        for r in b['each']:
            p = r.peaks[b['j']]
            out.append((p.area - k * truth) / p.area_err)
    return np.array(out), used


def test_escape_modes():
    assert [fluo.escape_mode(v) for v in (True, False, 'strip', 'none', 'auto', 'fit')] == \
        ['strip', 'none', 'strip', 'none', 'auto', 'fit']
    with pytest.raises(ValueError):
        fluo.escape_mode('maybe')


def test_the_escape_template_is_reeds_strip():
    """At offset 0 the template is what ``strip_escape`` takes off (one code for both)."""
    bc, data, o, _ = _series(TI, 0)
    d = data[0]
    assert np.allclose(d[:, 1] - fluo.escape_template(d), fluo.strip_escape(d)[:, 1], rtol=0, atol=1e-18)


def test_strip_is_unchanged():
    """True ('strip', the default) gives what Fit lines gave before: the spectra stripped, then fit_series."""
    bc, data, o, _ = _series(TI, 1)
    b = fluo.fit_line_series(data, o, noise_kev=bc.cond.detector.noise, credible=False)
    x = data[0][:, 0]
    f = [fluo.strip_escape(d) for d in data]
    ref, each = peaks.fit_series(x, [d[:, 1] for d in f], [d[:, 2] for d in f], o)
    assert b['escape'] is None and b['escape_mode'] == 'strip'
    assert [r.peaks[b['j']].area for r in b['each']] == [r.peaks[b['j']].area for r in each]


def test_fit_series_without_templates_is_unchanged():
    bc, data, o, _ = _series(TI, 2)
    x = data[0][:, 0]
    a = peaks.fit_series(x, [d[:, 1] for d in data], [d[:, 2] for d in data], o)[1]
    zero = [np.zeros_like(x) for _ in data]
    b = peaks.fit_series(x, [d[:, 1] for d in data], [d[:, 2] for d in data], o, templates=zero)[1]
    assert [r.peaks[0].area for r in a] == [r.peaks[0].area for r in b]
    assert all(len(r.background) == 3 for r in b)


def test_the_escape_is_found_on_the_6_1_kev_blank():
    """Ti K at 6.1 keV: the gate passes, the escape stands lower than Reed's place and above his fraction
    (on the four 6.1 keV blanks: 8 to 36 eV, 1.2 to 1.4 ×)."""
    bc, data, o, _ = _series(TI, 3)
    b = fluo.fit_line_series(data, o, strip_escapes='auto', noise_kev=bc.cond.detector.noise)
    e = b['escape']
    assert e['used'] and e['escape_ratio'] >= fluo.ESCAPE_GATE and e['apart'] >= fluo.ESCAPE_APART
    assert 0.0 < e['shift'] <= 0.04 and 1.1 < e['scale'] < 1.6
    assert e['deviance_gain'] > 25


def test_auto_leaves_an_escape_on_the_line_alone():
    """Ni Kα on the elastic's escape at 9.2 keV: 'auto' strips as before; forcing the fit reads Ni high."""
    bc, data, o, _ = _series(NI, 0)
    auto = fluo.fit_line_series(data, o, strip_escapes='auto', noise_kev=bc.cond.detector.noise)
    strip = fluo.fit_line_series(data, o, noise_kev=bc.cond.detector.noise)
    assert not auto['escape']['used'] and 'escape' in auto['escape']['why']
    assert [r.peaks[auto['j']].area for r in auto['each']] == [r.peaks[strip['j']].area for r in strip['each']]


def test_auto_fits_the_escape_under_ti_k():
    """Quick (#439): on one series of the test below, 'auto' fits the escape under Ti K at 6.1 keV."""
    bc, data, o, _ = _series(TI, 0)
    b = fluo.fit_line_series(data, o, strip_escapes='auto', noise_kev=bc.cond.detector.noise)
    assert b['escape'] and b['escape']['used'] and len(b['each']) == len(data)


@pytest.mark.slow       # 31 s on CI (#439); the quick wiring is the test above
def test_auto_removes_the_ti_k_bias():
    """The defect: stripped at Reed's place and size, Ti K at 6.1 keV reads about 3σ low per spectrum (the
    escape's residual under the line). With the escape fitted the mean pull is within ±1 and the SD near 1."""
    reps = range(6)
    old, _ = _pulls(TI, 'strip', reps)
    new, used = _pulls(TI, 'auto', reps)
    assert all(used)
    assert old.mean() < -2.0
    assert abs(new.mean()) < 1.0 and 0.7 < new.std() < 1.4


def test_limits_where_no_line_is():
    """A bare blank: the sum's line is not used (#259); each spectrum gets a 95 % interval that reaches zero (an
    upper limit, flagged) and holds the truth, 0: 95 % of them, so at least 53 of 60 (binomial, about 1 % below).
    Since #407 the fallback's number stands beside the interval (before: no number)."""
    holds = 0
    for rep in range(6):
        bc, data, o, _ = _series(BARE, rep)
        b = fluo.fit_line_series(data, o, noise_kev=bc.cond.detector.noise)
        assert b['fallback'] and b['refused'] == '' and len(b['each']) == len(b['limits']) == len(data)
        assert all(r['upper'] > 0 for r in b['limits'])
        assert all(r['limit'] == (r['lower'] <= 0) for r in b['limits'])
        holds += sum(r['lower'] <= 0 for r in b['limits'])
    assert holds >= 53


@pytest.mark.parametrize('name, mode', [(BARE, True), ('E6.1-c|Ti K|3000|0', 'auto')])
def test_the_fallback_is_the_limits_centre(name, mode):
    """#407: with the box's quadratic background the fallback is the same fit as the limit's (#261): each
    spectrum's area and error equal the interval's ``area`` and ``error``, with the escape stripped or fitted."""
    bc, data, o, _ = _series(name, 0)
    b = fluo.fit_line_series(data, o, strip_escapes=mode, noise_kev=bc.cond.detector.noise)
    assert b['fallback'] and len(b['each']) == len(b['limits']) == len(data)
    for r, lim in zip(b['each'], b['limits']):
        p = r.peaks[b['j']]
        assert abs(p.area - lim['area']) < 1e-6 * lim['error'] and p.area_err == pytest.approx(lim['error'], rel=1e-9)


def test_the_fallback_reads_a_weak_line_honestly_on_the_10_kev_blank():
    """#407 on a public real blank: Zn K at 10 % of the background (E10-k), 8 series of 10, against the truth times
    the fallback's own factor on the clean twin (``xrf_escape_limits.factors``). Measured 2026-12-03 over all ten
    blanks' Zn K at this level (660 spectra that fell back): pull mean −0.26, SD 1.05. Bounds: |pull mean| below
    0.6, SD 0.75–1.3, at least 40 spectra fell back."""
    name = 'E10-k|Zn K|1000|0.1'
    bc, *_ = _series(name, 0)
    k = el.factors(bc)['strip'][2]
    pulls = []
    for rep in range(8):
        bc, data, o, truth = _series(name, rep)
        b = fluo.fit_line_series(data, o, noise_kev=bc.cond.detector.noise)
        assert b['refused'] == '' and len(b['each']) == len(data)
        if b['fallback']:
            pulls += [(r.peaks[b['j']].area - k * truth) / r.peaks[b['j']].area_err for r in b['each']]
    p = np.array(pulls)
    assert len(p) >= 40
    assert abs(p.mean()) < 0.6 and 0.75 < p.std() < 1.3


def test_no_limits_when_a_line_is_fitted_or_not_asked(monkeypatch):
    bc, data, o, _ = _series(TI, 4)
    # since #446's line test this series' line is read at the detector's width (its sum's line does not beat
    # that width by 25 in chi2), and a fallback carries its limits; with the line test off it is fitted from the
    # sum, the case this test is about (before the rule it was fitted with the test on)
    ruled = fluo.fit_line_series(data, o, strip_escapes='auto', noise_kev=bc.cond.detector.noise)
    assert 'lowers its chi2' in ruled['fallback'] and len(ruled['limits']) == len(data)
    with monkeypatch.context() as mp:
        mp.setattr(fluo, 'LINE_DELTA_CHI2', float('-inf'))
        assert fluo.fit_line_series(data, o, strip_escapes='auto', noise_kev=bc.cond.detector.noise)['limits'] == []
    bc, data, o, _ = _series(BARE, 1)
    assert fluo.fit_line_series(data, o, noise_kev=bc.cond.detector.noise, limits_when_refused=False)['limits'] == []


def test_limit_coverage_on_a_weak_line():
    """Coverage over many spectra, not one (fit-statistics-pitfalls 8): Zn K at 10 % of the background on the
    10 keV blank, 8 series of 10. At 95 %, at least 70 of 80 intervals hold the truth (binomial: below 70 has
    probability about 0.2 % for a true 95 %)."""
    name = 'E10-k|Zn K|1000|0.1'
    bc, *_ = _series(name, 0)
    k = el.factors(bc)['strip'][1]
    fw = fluo.detector_fwhm(bc.cond.line, bc.cond.detector.noise)
    hold = 0
    for rep in range(8):
        bc, data, o, truth = _series(name, rep)
        for r in fluo.line_limits(data, bc.cond.line, fw, o.x_range):
            hold += r['lower'] <= k * truth <= r['upper']
    assert hold >= 70


def test_scripts_save_the_limits(tmp_path):
    """The scripting result (``FluorescenceResult.fit_lines``) keeps the limits and saves them as
    _flu_limits.txt beside _flu.txt, whose rows hold the fallback's numbers (#407; before: NaN, no number)."""
    from lss_core.experiment import FluorescenceResult
    bc, data, o, _ = _series(BARE, 0)
    res = FluorescenceResult(spectra=data, rows=[[k, 0.01 * k, 0.0, 0.0, 0.0] for k in range(len(data))],
                             command='test')
    both = res.fit_lines(o, noise_kev=bc.cond.detector.noise)
    assert both['limits'] and both['fallback'] and all(np.isfinite(r[3]) and r[4] > 0 for r in res.rows)
    name = str(tmp_path / 'x')
    res.save(name)
    lines = open(name + '_flu_limits.txt').read().splitlines()
    assert lines[0].startswith('#test') and len(lines) == 1 + len(data)
    cols = lines[1].split('\t')
    assert len(cols) == 6 and cols[5] in ('limit', 'interval')
    assert float(cols[1]) == pytest.approx(both['limits'][0]['upper'] / both['step'])
    assert open(name + '_flu.txt').readline().strip() == '#test, fallback: ' + both['fallback']    # #407 review
    assert lines[0].startswith('#test, fallback: ') and res.command == 'test'


def _la_l_options():
    from dataclasses import replace
    bc = xb.design(('E6.1-d',))['E6.1-d|La L|3000|3']
    assert el.edge_lines(bc) == pytest.approx([5.042], abs=2e-3)
    two = el._options(bc)
    assert two.n_peaks == 2 and two.x_range[0] == bc.cond.box_range()[0] and two.x_range[1] > 5.042 + 0.15
    return bc, replace(two, n_peaks=1, centres=two.centres[:1], x_range=bc.cond.box_range()), two


def test_la_l_fits_lb1_apart():
    """Quick (#439): the La L box reaches past Lβ1, which gets a peak of its own; the capture factors are the slow
    test below."""
    _la_l_options()


@pytest.mark.slow       # 25 s on CI (#439)
def test_la_l_reads_right_with_lb1_fitted_apart():
    """#365: La L on the broadest 6.1 keV blank (E6.1-d) read +22 to +44 % high at strong lines. The box
    (±2 line widths) ends 0.03 keV below Lβ1 (5.04 keV, 0.58 of Lα), so 40 % of Lβ1 falls inside it; one
    free-width peak takes part of it, more on the blank's steep background than on the flat twin that
    calibrates the truth. Noise-free (the thinned blank's expectation plus the line's, the blank alone
    subtracted), the capture factor on the blank over the twin's: about 1.18 with one peak in the box, within
    a few % with Lβ1 fitted as a peak of its own (``xrf_escape_limits.edge_lines``; measured 2026-12-02)."""
    bc, one, two = _la_l_options()
    spec = bc.spectra()
    truth = xb.mm.family_photons(spec, bc.cond.target)
    blank = bc.blank['counts'].astype(float) * bc.p
    twin = bc.cond.twin().spectrum().expected
    noise = bc.cond.detector.noise

    def k(counts, o, photons):
        data = [xs._normalise(counts.copy(), spec.calib) for _ in range(3)]
        b = fluo.fit_line_series(data, o, noise_kev=noise, credible=False, limits_when_refused=False)
        return b['each'][0].peaks[b['j']].area / photons if b['each'] else 0.0

    def ratio(o):
        return (k(blank + spec.expected, o, truth) - k(blank, o, truth)) / k(twin, o, xs.TWIN_PHOTONS)
    assert ratio(one) > 1.12
    assert ratio(two) == pytest.approx(1.0, abs=0.07)
