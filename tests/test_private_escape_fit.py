"""#739 step 5 (the Si escape in the per-element fit: stripped, fitted or auto) on the owner's real seven-element
energy scans (rule 16; private data, not in the repository, skipped where absent, as on CI). The scans are those of
``tests/test_private_mca_elements.py``'s list; nothing here names them, and the tests refer to its entries by index.

Built-in tail-scatter (the default: the tail, the step and the scatter held) as the window's per-element fit runs it
on the whole scan (the scan's own escape scale, as #760's test does; the line asked for as its centre, as the window
gives it), with the Si escapes row at its default ('strip') and set to 'auto' and to 'fit':

- the default is today's fit: the escape stripped at the scan's own scale, no escape term in any fit and no word of
  one in the method;
- on these scans 'auto' gives the default's numbers to the bit (every area and error of the sum at each point,
  Combined and each element), with a note saying why: the escape found on the series' sum is far below the gate
  (``fluorescence.ESCAPE_GATE``), so it is stripped as before;
- 'fit' forced: the escape found on the series' sum is negative on both scans (card s100: -8.4 and -6.4 x Reed's
  fraction), no escape, so the guard (#739, the owner's answer of 2026-12-19, "Fall back to stripping";
  ``fluorescence.ESCAPE_SIZE_FACTOR``) strips at the scan's own scale: the default's numbers to the bit, with a note;
- 'fit' forced with the guard opened (the sum's size used as found, as before the guard) runs at every point, with
  the escape's template a free term in the sum's fit and in each element's (none where the template is empty in the
  window), every size finite and every error above 0, and the method saying so.

Card s100 (the private trail) looked at the forced fit on these scans: below the beam at which the scatter peak's
escape enters the window the template is nearly empty there and its size is unconstrained, and the areas stay within
their errors; above it the size wanders with the beam, far from any physical escape, and the areas move by a few per
cent. That is why 'auto' declines here and the default stays 'strip'."""
import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


def _fit(k, mode, guard=True):
    from dataclasses import replace
    from lss_core import fitlines, mcaelements_fit as F
    from lss_core.fitcore import elements as E
    from lss_core.fitcore import presets as P
    got = []
    real = E.fit_elements

    def keep(*a, **kw):
        got.append(real(*a, **kw))
        return got[-1]

    each, total, options, beams, window = tpe._whole(k)
    line = F.edge_crossed(beams, F.centre_of(options['options']), window)[2]
    options['options'] = replace(options['options'], centres=(float(line),))
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], options['options'], True)
    opts = {kk: v for kk, v in options.items() if kk not in ('shape', 'scatter')}
    opts.update(escape_scale=esc['scale'], preset=P.built_in('tail-scatter'), strip_escapes=mode)
    from lss_core.fitcore import fluorescence as FL
    guarded = FL.fit_escape

    def opened(*a, **kw):                             # the guard opened: the sum's size used as found
        r = guarded(*a, **kw)
        return dict(r, used=True, guarded=False, why='fitted on the sum (the guard opened for the test)') \
            if r.get('guarded') else r
    E.fit_elements = keep
    if not guard:
        FL.fit_escape = opened
    try:
        fit = F.fit_elements(each, total, opts)
    finally:
        E.fit_elements = real
        FL.fit_escape = guarded
    return fit, got[-1]


def _numbers(fit):
    out = [np.asarray(fit.total_I, float), np.asarray(fit.total_dI, float), np.asarray(fit.combined['I'], float),
           np.asarray(fit.combined['dI'], float)]
    for e in sorted(fit.each):
        out += [np.asarray(fit.each[e]['I'], float), np.asarray(fit.each[e]['dI'], float)]
    return out


def _words(fit, fc):
    return ' '.join(fit.flags[sorted(fit.flags)[0]]['notes']) + ' ' + str(fc.notes)


@pytest.fixture(scope='module')
def default():
    return {}


@pytest.mark.slow
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_auto_strips_the_escape_on_the_real_energy_scans_as_the_default_does(k, default):
    if k not in default:
        default[k] = _fit(k, True)
    ref, fc0 = default[k]
    assert not ref.failed
    assert fc0.options.strip_escapes is True and fc0.series.get('escape') is None
    assert 'Si escape' not in fc0.method
    assert all(r is None or not getattr(r, 'escape', None) for r in fc0.total)
    fit, fc = _fit(k, 'auto')
    assert not fit.failed and fc.options.strip_escapes == 'auto'
    assert fc.series['escape']['used'] is False
    for a, b in zip(_numbers(fit), _numbers(ref)):
        assert np.array_equal(a, b, equal_nan=True)
    words = _words(fit, fc)
    assert 'the Si escape (auto)' in words and 'stripped at' in words, words


@pytest.mark.slow
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_the_guard_strips_the_forced_fit_on_the_real_energy_scans_as_the_default_does(k, default):
    if k not in default:
        default[k] = _fit(k, True)
    ref, _fc0 = default[k]
    fit, fc = _fit(k, 'fit')
    assert not fit.failed and fc.options.strip_escapes == 'fit'
    esc = fc.series['escape']
    assert esc['guarded'] and esc['used'] is False and esc['scale'] < 0, esc
    for a, b in zip(_numbers(fit), _numbers(ref)):
        assert np.array_equal(a, b, equal_nan=True)
    words = _words(fit, fc)
    assert 'the Si escape (fit)' in words and 'is negative (the guard, #739' in words and 'stripped at' in words, words


@pytest.mark.slow
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_a_forced_escape_fit_with_the_guard_opened_runs_on_the_real_energy_scans_with_its_term_everywhere(k):
    fit, fc = _fit(k, 'fit', guard=False)
    assert not fit.failed and fc.options.strip_escapes == 'fit'
    assert fc.series['escape']['used'] is True
    assert 'the Si escape fitted on the series' in fc.method
    assert 'the Si escape (fit)' in _words(fit, fc)
    results = [r for r in fc.total if r is not None]
    results += [r for rs in fc.each for r in rs if r is not None]
    assert results
    with_term = [r for r in results if getattr(r, 'escape', None)]
    assert len(with_term) >= 0.5 * len(results)       # none only where the template is empty in the window
    for r in with_term:
        assert np.isfinite(r.escape['size']) and np.isfinite(r.escape['error']) and r.escape['error'] > 0
        x = np.asarray(r.escape['x'], float)
        assert np.all(np.isfinite(r.escape_at(x)))
    for a in _numbers(fit):
        good = np.isfinite(a)
        assert good.mean() > 0.9
