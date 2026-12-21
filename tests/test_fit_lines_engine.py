"""#739 step 9b: Fit lines through the engine (``fluorescence.fit_line_series``' docs, "Through the engine"). The
owner, 2026-12-17: "every option should combine with every other, one engine"; 2026-12-01: a fit never refuses. Main
man's conditions (2026-12-18, Q1): every number Fit lines gave before is unchanged; only the refusals change.

- **Every number unchanged.** On every case of the step-8 gate (``test_line_test.CASES``) under both weights, and on
  the inputs the gate does not cover (no line energy with the detector's width or with the sum's, the target as the
  noise mask, a measured noise handed in, the line not the tallest peak, the check off, a point with no count and
  no sigma (an aborted point: one count at the series' scale, #626), missing input),
  ``fit_line_series`` is Fit lines' chain as it ran before 9b (``tests/fit_lines_chain.py``) in every field of its
  result: each point's peaks (the line now first), their errors, chi2/dof, background, window, words and options;
  the series fit; the options as used, the width's energy, the fallback's words and kind, the escape, the limits, the
  width's error, the family's lines, delta chi2, the noise and XeRay. To the bit (one machine, one BLAS thread); the
  drawn curve too, except where the escape is fitted: the engine's curve adds the escape's term, which Fit lines'
  left out.
- **The result is the engine's own:** 'each' holds the engine's fits of the sum, the objects ``on_fit`` is given.
- **The refusals become numbers** (``docs/OUTPUT_DECISIONS.md``, 2026-12-18): the line outside the box, the
  fallback's own fit without a number, the fallback off; Fit lines' old reason in 'fit_lines_refused', the words in
  'fallback'.

Public synthetic data only."""
import dataclasses
import math

import numpy as np
import pytest

import test_fitcore_run_width as RW
import test_line_test as T
from fit_lines_chain import fit_line_series_before_9b as before
from lss_core.fitcore import elements as E
from lss_core.fitcore import fluorescence as fl
from lss_core.fitcore import peaks

KEYS = ('options', 'width_at', 'refused', 'fallback', 'fallback_kind', 'escape', 'escape_mode', 'limits',
        'escape_scale', 'width_err', 'edge_lines', 'delta_chi2', 'noise', 'step')
FIT_FIELDS = ('peaks', 'background', 'x0', 'xs', 'chi2_dof', 'window', 'points', 'ok', 'message', 'options', 'found')


def _diffs(a, b, path, out):
    """Every difference between a and b (floats to the bit, NaN equal to NaN; arrays, dicts, sequences, dataclasses
    and named tuples field by field)."""
    if a is b:
        return
    if isinstance(a, (float, np.floating)) or isinstance(b, (float, np.floating)):
        fa, fb = float(a), float(b)
        if not (fa == fb or (math.isnan(fa) and math.isnan(fb))):
            out.append('%s: %r vs %r' % (path, fa, fb))
    elif isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        aa, bb = np.asarray(a), np.asarray(b)
        if aa.shape != bb.shape or not np.array_equal(aa, bb, equal_nan=aa.dtype.kind == 'f'):
            out.append('%s: arrays differ' % path)
    elif isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            out.append('%s: keys %s vs %s' % (path, sorted(a), sorted(b)))
        for k in set(a) & set(b):
            _diffs(a[k], b[k], '%s.%s' % (path, k), out)
    elif dataclasses.is_dataclass(a) and dataclasses.is_dataclass(b):
        for f in dataclasses.fields(b):
            _diffs(getattr(a, f.name), getattr(b, f.name), '%s.%s' % (path, f.name), out)
    elif isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            out.append('%s: %d vs %d items' % (path, len(a), len(b)))
        for i, (x, y) in enumerate(zip(a, b)):
            _diffs(x, y, '%s[%d]' % (path, i), out)
    elif a != b:
        out.append('%s: %r vs %r' % (path, a, b))


def _line_first(fit, j):
    return fit if fit is None or not j else dataclasses.replace(
        fit, peaks=[fit.peaks[j]] + [p for i, p in enumerate(fit.peaks) if i != j])


def assert_same(new, old):
    """``new`` (``fit_line_series``) is ``old`` (the chain before 9b) in every field, the line first in ``new``."""
    out = []
    j = old['j']
    assert (new['j'], len(new['each'])) == ((0 if old['each'] else None), len(old['each']))
    x = None
    for k, (a, b) in enumerate(zip(new['each'], old['each'])):
        b = _line_first(b, j)
        for name in FIT_FIELDS:
            _diffs(getattr(a, name), getattr(b, name), 'each[%d].%s' % (k, name), out)
        if not (old['escape'] or {}).get('used'):       # with the escape fitted the engine's curve adds its term
            x = np.linspace(a.window[0], a.window[1], 101)
            if not np.array_equal(a.model(x), b.model(x)):
                out.append('each[%d].model' % k)
    a, b = new['ref'], _line_first(old['ref'], j)
    if (a is None) != (b is None):
        out.append('ref: one is None')
    elif a is not None:
        for name in FIT_FIELDS:
            _diffs(getattr(a, name), getattr(b, name), 'ref.%s' % name, out)
    for key in KEYS:
        _diffs(new[key], old[key], key, out)
    _diffs([(f.area, f.area_err, f.centre, f.ok) for f in new['xeray']],
           [(f.area, f.area_err, f.centre, f.ok) for f in old['xeray']], 'xeray', out)
    assert not out, out[:10]
    assert new['fit_lines_refused'] == (old['refused'] if not old['each'] else '')


# the gate's cases without rates: Fit lines alone (the sum, no elements) takes no rates yet (#739, width law C: its
# fallback holds the law at no rate, 0.12 keV by default); the cases with rates hold the per-element engine to the
# chain (tests/test_line_test.py)
GATE = [c for c in T.CASES if 'with rates' not in c]


@pytest.mark.parametrize('poisson', [True, False], ids=['poisson', 'data'])
@pytest.mark.parametrize('case', GATE)
def test_fit_lines_is_its_chain_before_9b_on_every_case_of_the_gate(case, poisson):
    make, kind = T.CASES[case]
    _sp, tot, o, fkw, _ekw = make()
    new = fl.fit_line_series(tot, o, poisson=poisson, **fkw)
    assert new['each'] and new['fallback_kind'] == kind
    assert_same(new, before(tot, o, poisson=poisson, **fkw))


def _two_lines(seed=5):
    """Five spectra on 5.5 to 8 keV: the line asked for at 6.4 keV, a neighbour at 7.0 keV 5 to 7 times taller."""
    rng = np.random.default_rng(seed)
    e = np.arange(5.5, 8.0, 0.01)

    def line(c, a):
        sd = fl.detector_fwhm(c) / (2 * math.sqrt(2 * math.log(2)))
        return a * 0.01 * np.exp(-0.5 * ((e - c) / sd) ** 2) / (sd * math.sqrt(2 * math.pi))
    out = []
    for k in range(5):
        y = rng.poisson(300 + line(6.4, 4000 * (1 + 0.2 * k)) + line(7.0, 30000)).astype(float)
        out.append(np.column_stack([e, y, np.sqrt(np.maximum(y, 1))]))
    return out, peaks.FitOptions(centres=(6.4, 7.0), n_peaks=2, x_range=(5.9, 7.6))


def _cases():
    sp, tot = T.gen()
    box = T.fo()
    run, run_o = RW._series(0.17, 30000), RW._options()
    two, two_o = _two_lines()
    empty = [d.copy() for d in tot]
    empty[-1][:, 1:] = 0.0                                # an aborted point: no count, no sigma
    return {
        "no line energy, the sum's width": (tot, dataclasses.replace(box, centres=()), {}),
        'no line energy, one spectrum': (tot[:1], dataclasses.replace(box, centres=()), {}),
        'the check off': (tot, box, dict(credible=False)),
        'a point with no count': (empty, box, {}),
        'the target as the noise mask': (run, run_o, dict(beam_kev=10.0, target='Cu K')),
        'a measured noise handed in': (run, run_o, dict(beam_kev=10.0, measured_noise=fl.measure_run_noise(
            run[0][:, 0], run, 10.0, run_o, None))),
        'the line not the tallest, checked': (two, two_o, {}),
        'the line not the tallest, unchecked': (two, two_o, dict(credible=False)),
        'missing input: no energy to fall back on': (T.gen(area=0.0)[1], peaks.FitOptions(
            background='linear', n_peaks=1, x_range=(4.5, 5.5)), {}),
    }


@pytest.mark.parametrize('name', list(_cases()))
def test_fit_lines_is_its_chain_before_9b_where_the_gate_does_not_look(name):
    data, o, kw = _cases()[name]
    new = fl.fit_line_series(data, o, **kw)
    old = before(data, o, **kw)
    assert_same(new, old)
    if name.startswith('missing input'):
        assert new['each'] == [] and new['refused'] and new['refused'] == old['refused']
    if name == 'the line not the tallest, unchecked':
        assert old['j'] == 1                              # Fit lines' line was the second peak; the engine's is first


def test_a_measured_noise_handed_in_is_not_measured_again(monkeypatch):
    run, o = RW._series(0.17, 30000), RW._options()
    m = fl.measure_run_noise(run[0][:, 0], run, 10.0, o, None)
    calls = []
    real = E.measure_run_noise
    monkeypatch.setattr(E, 'measure_run_noise', lambda *a, **k: calls.append(1) or real(*a, **k))
    r = fl.fit_line_series(run, o, beam_kev=10.0, measured_noise=m)
    assert calls == [] and r['noise']['measured'] is m and r['noise']['source'] == 'run'


def test_each_is_the_engines_own_and_on_fit_gets_those_objects():
    _sp, tot = T.gen()
    seen = []
    r = fl.fit_line_series(tot, T.fo(), on_fit=lambda k, f: seen.append((k, f)))
    assert [k for k, _ in seen] == list(range(len(tot))) and all(f is g for (_, f), g in zip(seen, r['each']))
    fe = E.fit_elements([], tot, E.fit_lines_options(T.fo(), n_spectra=len(tot)))
    assert [(q.peaks[0].area, q.peaks[0].area_err) for q in r['each']] == \
        [(q.peaks[0].area, q.peaks[0].area_err) for q in fe.total]


@pytest.mark.parametrize('case', ['outside the box', 'too few channels', 'the fallback off, a line found',
                                  'the fallback off, no line'])
def test_where_fit_lines_refused_it_gives_a_number_with_its_reason(case):
    sp, tot = T.gen(area=0.0)
    o, kw = T.fo(), {}
    if case == 'outside the box':
        o = T.fo(centre=5.8)
    elif case == 'too few channels':
        o = T.fo(box=(4.995, 5.015))
    elif case == 'the fallback off, a line found':
        sp, tot = T.TF.series(n=6)[:2]
        o, kw = T.TF.OPT, dict(fallback=False)
    else:
        sp, tot = T.flat()
        kw = dict(fallback=False)
    old = before(tot, o, **kw)
    new = fl.fit_line_series(tot, o, **kw)
    assert not old['each'] and old['refused']                     # Fit lines before 9b: no number
    assert new['each'] and new['refused'] == '' and new['fit_lines_refused'] == old['refused']
    assert new['fallback'] and len(new['each']) == len(tot)
    if 'fallback off' in case:
        assert new['fallback'].startswith(E.UNCHECKED) and new['fallback_kind'] == ''
    for r in new['each']:
        assert np.isfinite(r.peaks[0].area) and np.isfinite(r.peaks[0].area_err) and r.peaks[0].area_err > 0


C0_KEYS = tuple(k for k in KEYS if k not in ('options', 'width_at'))


@pytest.mark.parametrize('name', ['a line asked for', 'no line energy', 'the noise measured from the run'])
def test_fit_lines_detector_width_on_a_series_with_no_rates_is_its_width_from_the_sum(name):
    """#739, width law C (the owner's answer to mockup m08a, 2026-12-20): the detector's width on a series holds the
    series' own width moved by the rate; with no rates (C0) that is the width from the sum, to the bit in every fit
    and every record but the options and the energy the width was asked at (main man, 2026-12-21: a check, not
    only a sentence). One spectrum keeps the detector's width (#334; test_one_spectrum_width.py)."""
    sp, tot = T.gen()
    run, run_o = RW._series(0.17, 30000), RW._options()
    data, o, kw = {'a line asked for': (tot, T.fo(), {}),
                   'no line energy': (tot, dataclasses.replace(T.fo(), centres=()), {}),
                   'the noise measured from the run': (run, run_o, dict(beam_kev=10.0))}[name]
    c = fl.fit_line_series(data, o, detector_width=True, **kw)
    s = fl.fit_line_series(data, o, detector_width=False, **kw)
    assert c['each'] and len(c['each']) == len(s['each'])
    out = []
    for k, (a, b) in enumerate(zip(c['each'], s['each'])):
        for name_ in FIT_FIELDS:
            if name_ != 'options':
                _diffs(getattr(a, name_), getattr(b, name_), 'each[%d].%s' % (k, name_), out)
    for key in C0_KEYS:
        _diffs(c[key], s[key], key, out)
    assert not out, out[:10]
