"""The scatter fits' speed-up keeps every number (#632's rung 4, which took 45 to 56 s of a real scan's
per-element fit): the reworked response against main's code at d98c745 bit for bit, the fits on threads against one
worker, and ``fit_elements``' progress."""
import math
import sys

import numpy as np
import pytest
from scipy.special import erf, erfc, erfcx

from lss_core.fitcore import scatter as S
from lss_core.fitcore.elements import ElementsOptions, fit_elements
from lss_core.progress import ENV_WORKERS, Cancelled, Progress
from test_scatter import EDGE, LINE, drawn, edge_scan, elements_fit, true_shape


# ---- main's code at d98c745, verbatim, the reference
def _ref_fwhm_kev(e_kev, noise):
    return math.sqrt(noise ** 2 + 8 * math.log(2) * S.EPS_SI_KEV * S.FANO_SI * max(float(e_kev), 0.0))


def _ref_sigmas(e, noise):
    return np.array([_ref_fwhm_kev(v, noise) for v in e[:, 0]])[:, None] / (2.0 * math.sqrt(2.0 * math.log(2.0)))


def _ref_gauss_rows(edges, c, s, f):
    c, s, f = c[:, 0], s[:, 0], f[:, 0]
    if not (np.all(np.isfinite(c)) and np.all(np.isfinite(f)) and np.all(np.isfinite(s)) and np.all(s > 0)
            and np.all(np.diff(edges) > 0)):
        return None
    lo, hi = edges[:-1], edges[1:]
    j0 = np.searchsorted(hi, c - S.GAUSS_BAND_SIGMA * s, side='left')
    j1 = np.searchsorted(lo, c + S.GAUSS_BAND_SIGMA * s, side='right')
    out = np.zeros(len(lo))
    w = int(max(np.max(j1 - j0), 0))
    if w == 0:
        return out
    cols = j0[:, None] + np.arange(w)[None, :]
    keep = cols < j1[:, None]
    cols = np.minimum(cols, len(lo) - 1)
    r2s = (math.sqrt(2.0) * s)[:, None]
    g = 0.5 * (erf((hi[cols] - c[:, None]) / r2s) - erf((lo[cols] - c[:, None]) / r2s))
    np.add.at(out, cols[keep], (f[:, None] * g)[keep])
    return out


def _ref_response(edges, e, n, P):
    e = np.atleast_1d(np.asarray(e, float))[:, None]
    n = np.atleast_1d(np.asarray(n, float))[:, None]
    lo, hi = edges[None, :-1], edges[None, 1:]
    mid, width = 0.5 * (lo + hi), hi - lo
    sig = _ref_sigmas(e, P['noise'])
    esc = np.array([P['escape'] * S.reed_escape(v) for v in e[:, 0]])[:, None]
    p_peak = np.clip(1.0 - P['tail'] - P['shelf'] - esc, 0.0, 1.0)
    r2 = math.sqrt(2.0)
    out = {k: np.zeros(len(edges) - 1) for k in ('peak', 'tail', 'shelf', 'escape')}

    def gauss_sum(c, s, f):
        g = _ref_gauss_rows(edges, c, s, f)
        if g is None:
            g = np.sum(f * 0.5 * (erf((hi - c) / (r2 * s)) - erf((lo - c) / (r2 * s))), axis=0)
        return g
    out['peak'] += gauss_sum(e, sig, n * p_peak)
    if P['tail'] > 0:
        b = P['tail_slope']
        z = ((mid - e) / sig + sig / b) / r2
        a = (mid - e) / b + sig ** 2 / (2 * b ** 2)
        with np.errstate(over='ignore', invalid='ignore'):
            pos = z > 0
            ex = np.exp(np.where(pos, a - z ** 2, np.minimum(a, 700)))
            sp = np.empty_like(z)
            sp[pos] = erfcx(z[pos])
            sp[~pos] = erfc(z[~pos])
            t = ex * sp
        out['tail'] += np.sum(n * P['tail'] * t / (2 * b) * width, axis=0)
    if P['shelf'] > 0:
        sh = np.where(mid > 0, erfc((mid - e) / (r2 * sig)) / (2.0 * e), 0.0)
        out['shelf'] += np.sum(n * P['shelf'] * sh * width, axis=0)
    if np.any(esc > 0):
        ee = e - S.SI_KA_KEV
        out['escape'] += gauss_sum(ee, _ref_sigmas(ee, P['noise']), n * esc)
    if P['rtail'] > 0:
        b = P['rtail_slope']
        z = ((e - mid) / sig + sig / b) / r2
        a = (e - mid) / b + sig ** 2 / (2 * b ** 2)
        with np.errstate(over='ignore', invalid='ignore'):
            t = np.where(z > 0, np.exp(a - z ** 2) * erfcx(np.maximum(z, 0)), np.exp(np.minimum(a, 700)) * erfc(z))
        out['rtail'] = np.sum(n * P['rtail'] * t / (2 * b) * width, axis=0)
        out['peak'] = out['peak'] * (1.0 - P['rtail'])
    return out


def _same(a, b):
    return np.array_equal(np.asarray(a), np.asarray(b), equal_nan=True)


# ---- the pieces, bit for bit
def test_the_widths_are_main_s_bit_for_bit():
    e = np.r_[-1.0, 0.0, -0.0, 1e-9, np.random.default_rng(0).uniform(0.0, 30.0, 500)][:, None]
    for noise in (0.03, 0.12, np.float64(0.1371), 3.0):
        assert _same(S._sigmas(e, noise), _ref_sigmas(e, noise))
        assert all(S.fwhm_kev(v, noise) == _ref_fwhm_kev(v, noise) for v in e[:, 0])


def test_the_band_limited_gaussians_are_main_s_bit_for_bit():
    rng = np.random.default_rng(1)
    edges = np.arange(6.0, 11.0, 0.01) + 0.005
    for trial in range(30):
        m = int(rng.integers(1, 400))
        c = rng.uniform(5.0, 12.0, m)[:, None]                 # some rows off the bins, some on an end
        s = rng.uniform(0.005, 0.5, m)[:, None]                # rows narrower than a bin, and 50 bins wide
        f = rng.uniform(0.0, 1e4, m)[:, None]
        assert _same(S._gauss_rows(edges, c, s, f), _ref_gauss_rows(edges, c, s, f)), trial
    assert S._gauss_rows(edges, c, -s, f) is None and _ref_gauss_rows(edges, c, -s, f) is None


@pytest.mark.parametrize('P', [
    dict(noise=0.12, escape=1.0, tail=0.01, tail_slope=0.15, shelf=2e-3, rtail=0.0, rtail_slope=0.1),
    dict(noise=0.137, escape=3.0, tail=0.05, tail_slope=0.02, shelf=0.01, rtail=0.03, rtail_slope=0.01),
    dict(noise=0.3, escape=0.0, tail=0.0, tail_slope=0.3, shelf=0.0, rtail=0.3, rtail_slope=1.0),
    dict(noise=0.03, escape=20.0, tail=0.3, tail_slope=0.05, shelf=0.3, rtail=0.01, rtail_slope=0.05),
])
def test_the_response_is_main_s_bit_for_bit(P):
    rng = np.random.default_rng(2)
    for x in (np.arange(7.0, 10.7, 0.01), np.arange(-0.05, 3.0, 0.01)):   # the second has bins at and below 0
        edges = S._edges_of(x)
        for e, n in (([10.0], [1e6]),                                    # the elastic
                     (np.arange(5.5, 9.5, 0.01), rng.uniform(0, 1e3, 400)),     # a Compton band
                     ([8.04, 8.9], [3e4, 4.5e3]),                        # a line's pair
                     (np.arange(0.5, 2.5, 0.01), rng.uniform(0, 10, 200))):     # rows across Si K, escapes across 0
            got, ref = S._response(edges, e, n, P), _ref_response(edges, e, n, P)
            assert sorted(got) == sorted(ref)
            for k in ref:
                assert _same(got[k], ref[k]), k


# ---- threads
def _shape_numbers(sh):
    return [sh.params[k] for k in sorted(sh.params)] + [sh.errors[k] for k in sorted(sh.errors)] + [sh.dev]


def test_the_shape_fit_s_three_starts_on_threads_give_one_worker_s_numbers(monkeypatch):
    """Twice on three threads that switch every microsecond (Python's default is every 5 ms), so that a buffer or a
    cache shared between the starts would show as a different number."""
    x, y, _, _ = drawn(EDGE - 0.1, line=False, seed=3)
    fit = lambda: S.fit_scatter_shape(x, y, EDGE - 0.1, lo=0.9, hi=0.4, offset=0.0, escape=1.0)
    monkeypatch.setenv(ENV_WORKERS, '1')
    one = fit()
    monkeypatch.setenv(ENV_WORKERS, '3')
    old = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        threaded = [fit(), fit()]
    finally:
        sys.setswitchinterval(old)
    for got in threaded:
        assert _same(_shape_numbers(one), _shape_numbers(got))
        assert one.words == got.words


def test_the_elements_shapes_on_threads_come_back_in_source_order(monkeypatch):
    """The elements' shape fits run side by side: each starts from the sum's shape, a failure is that source's words
    alone, and the shapes, notes and numbers come back as one worker gives them. The fit itself is faked (fast and
    deterministic, each source's own); the real fit on threads is the test above."""
    spectra, total, beams, _, _ = edge_scan()
    sum_shape, from_sum = {}, []

    def fake(x, counts, e0, lo=2.4, hi=0.6, offset=None, angle0=None, lines=None, start=None, escape=None):
        tag = float(np.sum(counts))
        if start is None:                               # the sum's: started from nothing
            sh = S.ScatterShape(e0, dict(true_shape().params), dict(true_shape().errors), 0.0, 1)
            sh.params['noise'] = 0.12 + 1e-12 * tag
            sum_shape.update(it=sh, tag=tag)
            return sh
        from_sum.append(start is sum_shape['it'])       # (an assert here would be caught as the fit's failure)
        if tag > 0.35 * sum_shape['tag']:               # element 1 (shares 0.4, 0.3, 0.3 of the sum) fails
            raise ValueError('a made-up failure')
        sh = S.ScatterShape(e0, dict(start.params), dict(start.errors), 0.0, 1, words=['made up %.6g' % tag])
        sh.params['noise'] = 0.12 + 1e-12 * tag
        return sh
    monkeypatch.setattr(S, 'fit_scatter_shape', fake)
    got = {}
    for nw in ('1', '4'):
        monkeypatch.setenv(ENV_WORKERS, nw)
        got[nw] = elements_fit(spectra, total, beams, None, shape='gauss')
    a, b = got['1'], got['4']
    assert len(from_sum) == 6 and all(from_sum)         # 3 elements, twice
    assert [s and s.params['noise'] for s in a.scatter['shapes']] == [s and s.params['noise'] for s in
                                                                      b.scatter['shapes']]
    assert [s is None for s in a.scatter['shapes']] == [False, True, False, False]      # the sum, elements 1 to 3
    assert 'scatter, element 1: the shape could not be fitted (ValueError: a made-up failure)' in a.notes
    assert a.scatter['sources'][1].endswith('; not fitted')
    assert a.notes == b.notes and a.flags == b.flags and a.point_flags == b.point_flags
    assert a.scatter['held'] == b.scatter['held'] and a.scatter['sources'] == b.scatter['sources']
    assert _same([c['area'] for c in a.combined], [c['area'] for c in b.combined])
    assert _same([c['area_err'] for c in a.combined], [c['area_err'] for c in b.combined])


# ---- progress
def test_fit_elements_steps_its_progress_to_the_end_and_cancels():
    spectra, total, beams, _, shapes = edge_scan()
    for kw in (dict(scatter='none', shape='gauss'), dict(shape='tail')):
        p = Progress()
        plain = elements_fit(spectra, total, beams, shapes, **kw)
        r = fit_elements(spectra, total, _options(beams, shapes, **kw), progress=p)
        assert p.finished and p.fraction == 1.0, kw
        assert _same([c['area'] for c in r.combined], [c['area'] for c in plain.combined])
        q = Progress()
        q.cancel()
        with pytest.raises(Cancelled):
            fit_elements(spectra, total, _options(beams, shapes, **kw), progress=q)
    with pytest.raises(TypeError):
        fit_elements(spectra, total, _options(beams, shapes), progress=object())


def test_fit_elements_progress_rises_through_its_stages_and_a_cancel_stops_it_between_them(monkeypatch):
    """The fraction never falls, the scatter's stages come in order, and where the points start the fraction has
    reached the parts before them (90 of 100). A cancel while the scatter is sized, or between two points, stops the
    fit there with Cancelled, and the progress is finished all the same."""
    spectra, total, beams, _, shapes = edge_scan()
    monkeypatch.setenv(ENV_WORKERS, '1')                # every step on this thread, in order
    orig = Progress.step
    run = {}

    def step(self, n=1, text=None):
        if run['cancel_at'].get(self.text) == self.done:     # (the stage's text, its steps so far)
            self.cancel()
        orig(self, n, text)
        run['seen'].append((self.text, run['root'].fraction))
    monkeypatch.setattr(Progress, 'step', step)

    def go(cancel_at):
        run.update(root=Progress(), seen=[], cancel_at=cancel_at)
        fit_elements(spectra, total, _options(beams, shapes, shape='tail'), progress=run['root'])
        return run['seen']

    seen = go({})
    order = [t for t, _ in seen]
    fr = [f for _, f in seen]
    assert all(b >= a for a, b in zip(fr, fr[1:])) and run['root'].fraction == 1.0
    starts = [order.index(t) for t in ("scatter: the sum's shape", "scatter: the elements' shapes",
                                       'scatter: sizing at each point', 'each point')]
    assert starts == sorted(starts)
    assert 0.9 <= fr[order.index('each point')] < 1.0           # 5 (the sum) + 80 (scatter) + 5 (line shape)
    assert len({round(f, 6) for f in fr if 0 < f < 1}) >= 6
    n_points = order.count('each point')
    assert n_points == len(total) - 1

    with pytest.raises(Cancelled):
        go({'scatter: sizing at each point': 1})
    assert 'each point' not in [t for t, _ in run['seen']] and run['root'].finished

    with pytest.raises(Cancelled):
        go({'each point': 2})
    assert [t for t, _ in run['seen']].count('each point') == 2 and run['root'].finished


def _options(beams, shapes, **kw):
    from lss_core.fitcore import peaks
    opt = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                           x_range=(LINE - 0.4, LINE + 0.4), centres=(LINE,))
    kw = dict(dict(scatter='model', beam_kev=beams, edge_kev=EDGE, scatter_shapes=shapes), **kw)
    return ElementsOptions(line_options=opt, strip_escapes=False, **kw)
