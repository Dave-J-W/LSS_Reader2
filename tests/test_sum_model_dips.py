"""#762's follow-up (main man, 2026-12-24, after card s127 (8): the sum's fitted model goes below zero on 40 of the 728
census lines on main and on 33 with #762; "an unreported negative model isn't honest"). Where the sum's model, its peaks
and background, goes below zero over its window, the fallback's words say so (``fluorescence.sum_dips``,
``dip_words``), a line that passed says so in the line test's notes, Fit lines says so in its header and the Messages
pane, and the Fit check's panel (a) carries a short note (``dip_note``). Words only: no number moves.

The real case is drawn here on synthetic spectra: a box between two strong lines whose flanks come in from outside,
on a low background, where the quadratic background bends below zero between them (card s127 (7)). Public synthetic
data only."""
import numpy as np
import pytest

import synth
from lss_core import fitlines
from lss_core.experiment import Experiment
from lss_core.fitcore import fluorescence as fluo
from lss_core.fitcore import peaks

X = np.arange(1.0, 11.5, 0.01)
FE_KA = 6.404


def _spectrum(lines, seed, background):
    """One spectrum on ``X``: ``lines`` [(keV, area counts)] as Gaussians at the detector's width on a flat
    ``background``, the scatter peak at 10 keV; Poisson counts, sigma sqrt(max(N, 1))."""
    mu = np.full(len(X), float(background))
    for e, area in list(lines) + [(10.0, 2e5)]:
        w = fluo.detector_fwhm(e) / (2 * np.sqrt(2 * np.log(2)))
        mu = mu + area * 0.01 * np.exp(-0.5 * ((X - e) / w) ** 2) / (w * np.sqrt(2 * np.pi))
    n = np.random.default_rng(seed).poisson(mu).astype(float)
    return np.column_stack([X, n, np.sqrt(np.maximum(n, 1.0))])


def _fit(lines, seed=10, background=0.2):
    data = [_spectrum(lines, seed + k, background) for k in range(3)]
    o = peaks.FitOptions(n_peaks=1, centres=(FE_KA,), x_range=(6.0, 6.8), background='quadratic')
    return fluo.fit_line_series(data, o, beam_kev=10.0, family='Fe K')


def _fit_fe(seed=1):
    """Fe alone (its Kα and Kβ at the table's ratio, 4e5 counts) on a background of 30, as
    tests/test_line_test_other_element.py's controls fit them: the line passes."""
    data = [_spectrum([(e, 4e5 * i) for _, e, i in fluo.family_rows('Fe K', 10.0)], seed + k, 30.0) for k in range(3)]
    o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(FE_KA,),
                         x_range=(FE_KA - 0.53, FE_KA + 0.425))
    return fluo.fit_line_series(data, o, strip_escapes=False, family='Fe K', beam_kev=10.0, width_from_run=False)


FLANKS = [(5.9, 3e6), (7.06, 3e6)]      # two strong lines just outside the box, their flanks inside it


def _areas(both):
    return (np.array([f.peaks[both['j']].area for f in both['each']]),
            np.array([f.peaks[both['j']].area_err for f in both['each']]))


def _flat(values, sigma2=None):
    """``values`` as one spectrum's counts on ``X`` (sigma^2 = ``sigma2`` or the counts)."""
    y = np.asarray(values, float)
    s = np.sqrt(np.asarray(sigma2 if sigma2 is not None else np.maximum(y, 1.0), float))
    return np.column_stack([X, y, s])


def _line_fit(slope, window=(6.0, 6.8)):
    """A FitResult with no peak and a straight background 5 - slope * (x - 6) counts."""
    return peaks.FitResult(peaks=[], background=np.array([5.0, -float(slope)]), x0=6.0, xs=1.0, chi2_dof=1.0,
                           window=window, points=81, ok=True)


def test_sum_dips_reads_the_model_below_zero_in_the_sums_counts():
    y = np.full(len(X), 4.0)
    d = fluo.sum_dips(_line_fit(10.0), X, [_flat(y)])             # 5 - 10 (x - 6): below zero above 6.5 keV
    w = (X >= 6.0) & (X <= 6.8)
    assert d['of'] == int(w.sum()) and d['n'] == int(np.sum(5.0 - 10.0 * (X[w] - 6.0) < -1e-6))
    top = float(X[w].max())                                       # the window's last channel
    assert d['min_counts'] == pytest.approx(5.0 - 10.0 * (top - 6.0), rel=1e-9) and d['at_kev'] == top
    # in the sum's own counts: sigma^2 = 4 y is a scale of 4, so the model's counts are a quarter of its units
    d4 = fluo.sum_dips(_line_fit(10.0), X, [_flat(y, 4 * y)])
    assert d4['n'] == d['n'] and d4['min_counts'] == pytest.approx(d['min_counts'] / 4, rel=1e-12)
    assert fluo.sum_dips(_line_fit(1.0), X, [_flat(y)]) is None   # 5 - (x - 6) stays above zero
    assert fluo.sum_dips(None, X, [_flat(y)]) is None


def test_the_words_and_the_note():
    d = dict(n=12, of=95, min_counts=-650.4, at_kev=6.3124)
    w = fluo.dip_words(d)
    assert "is below zero in 12 of its 95 channels, down to -650 counts at 6.312 keV" in w and w.endswith('(#762)')
    assert 'the escape term apart' in fluo.dip_words(d, escape=True) and 'escape' not in w
    note = fluo.dip_note(d)
    assert note == 'model < 0: 12 ch, −650 counts' and len(note) <= 30
    assert fluo.dip_note(dict(d, n=1, min_counts=-0.067)) == 'model < 0: 1 ch, −0.067 counts'


def test_a_box_between_two_strong_flanks_says_its_model_goes_below_zero(monkeypatch):
    both = _fit(FLANKS)
    d = both['sum_dips']
    assert both['fallback'] and d is not None and d['n'] >= 1 and d['min_counts'] < 0
    assert 6.0 <= d['at_kev'] <= 6.8
    assert both['fallback'].endswith('; ' + fluo.dip_words(d))   # the fallback's words say it, once
    assert not any(n.startswith("line test: the sum's model") for n in both['notes'])
    a, e = _areas(both)
    monkeypatch.setattr(fluo, 'sum_dips', lambda *_a, **_k: None)
    quiet = _fit(FLANKS)
    assert quiet['sum_dips'] is None and fluo.dip_words(d) not in quiet['fallback']
    a0, e0 = _areas(quiet)
    np.testing.assert_array_equal(a, a0)                          # words only: no number moves
    np.testing.assert_array_equal(e, e0)


def test_a_line_that_passed_says_it_in_its_notes(monkeypatch):
    plain = _fit_fe()
    assert not plain['fallback'] and plain['sum_dips'] is None    # a clear Fe line on a flat background
    d = dict(n=2, of=81, min_counts=-4.1, at_kev=6.2)
    monkeypatch.setattr(fluo, 'sum_dips', lambda ref, *_a, **_k: d if ref is not None else None)
    both = _fit_fe()
    assert both['sum_dips'] == d and not both['fallback']
    assert "line test: " + fluo.dip_words(d) in both['notes']
    for got, want in zip(_areas(both), _areas(plain)):
        np.testing.assert_array_equal(got, want)


def _xf(tmp_path):
    spec, _truth = synth.make_xfntr_dataset(tmp_path)
    exp = Experiment(spec)
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans)
    pars = [p for _s, _n, _d, p in exp.spectra(scans)]
    return scans, flu, pars


def _outcome(tmp_path):
    scans, flu, pars = _xf(tmp_path)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                      line_opts=fitlines.line_options({}))
    both = fitlines.run(p)
    return p, both, fitlines.outcome(p, both, list(range(len(pars))), pars, scans), scans, pars


def test_fit_lines_says_it_in_its_header_and_the_messages_pane(tmp_path, monkeypatch):
    _p, _both, plain, _s, _pars = _outcome(tmp_path / 'plain')
    assert plain.sum_dips is None and "the sum's model" not in plain.command
    assert not any("the sum's model" in text for text, _level in plain.notices)
    d = dict(n=3, of=160, min_counts=-12.3, at_kev=6.9)
    monkeypatch.setattr(fluo, 'sum_dips', lambda ref, *_a, **_k: d if ref is not None else None)
    _p, both, out, _s, _pars = _outcome(tmp_path / 'dip')
    words = fluo.dip_words(d)
    assert out.sum_dips == d and out.command.count(words) == 1
    assert ('Fit lines: T%s.' % words[1:], 'warning') in out.notices
    np.testing.assert_array_equal(np.asarray(out.rows, float), np.asarray(plain.rows, float))


def test_the_fit_check_draws_its_note_only_with_a_dip(tmp_path):
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib.figure import Figure
    import mcacheck
    p, _both, out, scans, pars = _outcome(tmp_path / 'xf')
    d = dict(n=3, of=160, min_counts=-12.3, at_kev=6.9)

    def notes(sum_dips):
        st = fitlines.check_base(p.data, list(range(len(pars))), [q[1] for q in out.rows], scans, beam_kev=10.0)
        st = fitlines.check_fits(st, out.each, out.j, out.rows, 1, sum_dips=sum_dips)
        axes = mcacheck.build_fit_check(Figure())
        mcacheck.draw_fit_check(axes, st)
        return st, [t.get_text() for t in axes['a'].texts if t.get_text().startswith('model < 0')]
    st, drawn = notes(d)
    assert st['sum_note'] == fluo.dip_note(d) and drawn == [fluo.dip_note(d)]
    st, drawn = notes(None)
    assert 'sum_note' not in st and drawn == []
