"""The guard on a degenerate point fit in the per-element engine (LSS_Reader2 #810; ``fitcore.elements`` module docs,
7; card s104 in the private trail). A point's fit, the sum's or an element's, whose chi2/dof is above
``GUARD_CHI2_DOF`` picks a model:
- refitted without its held scatter where that scatter is above the data in the window (R1), kept if the refit is
  not degenerate, with its own error;
- otherwise its area kept and its error widened to cover the line absent and the refit (R2, #799 item 10), never
  below its own.
Never a scale by sqrt(chi2/dof).

Since card s124 (#810's live-channel guard; the owner, 2026-12-23: "yes, build the live-channel guard now, study the
floor right after") the guard judges Pearson's chi2/dof over the channels where the model is above the engine's floor
(the result's ``chi2_live``): one count where the model is held at the floor adds 1e9 to the reported sum. A fit lifted
above the level by those channels alone keeps its own error and says so; where the held scatter is the cause, the
reported chi2/dof judges, as before.

The case is #810's real one drawn synthetic: on the edge scan of tests/test_scatter.py, one source's held scatter at
one point blown up 1000 x, as the real scan had its scatter sized from above the beam (2 to 5.9e4 x the data). The
real scan itself is in tests/test_private_fit_guard.py."""
import math

import numpy as np
import pytest

from lss_core.fitcore import elements as E
from test_scatter import edge_scan, elements_fit

BLOW = 1e3          # the factor on the held scatter at the bad point
E_BAD = 1           # the element whose held scatter is blown up (index into the elements)
K_BAD = 3           # the point (above the edge: the scatter is held there and the line is present)
PATHS = {'pulled': {}, 'linear': dict(centre='held', width='sum')}   # _point, and the linear path (#739 step 7)
LEVEL = E.GUARD_CHI2_DOF                                             # the guard's level, before any test moves it


@pytest.fixture(scope='module')
def scan():
    return edge_scan(above=(0.15, 0.3))


def _held(monkeypatch, source, how):
    """Blow up ('blow') or drop ('drop') ``source``'s held scatter (0 the sum, else element source - 1) at ``K_BAD``,
    in the per-point stage only (``_point``, which hands the linear path on): the guard's stage. The series' shapes
    and widths before it keep the scatter as sized."""
    real = E._point

    def wrap(k, d, els_k, opt, s):
        if k == K_BAD:
            s = dict(s)
            if source == 0:
                row = list(s['held_total'])
                s['held_total'] = row
            else:
                rows = [list(r) for r in s['held_elements']]
                s['held_elements'] = rows
                row = rows[source - 1]
            assert row[K_BAD] is not None, 'the case needs a held scatter at the bad point'
            row[K_BAD] = None if how == 'drop' else row[K_BAD] * BLOW
        return real(k, d, els_k, opt, s)
    monkeypatch.setattr(E, '_point', wrap)


def _fit(scan, path, **kw):
    spectra, total, beams, _, shapes = scan
    return elements_fit(spectra, total, beams, shapes, **dict(PATHS[path], **kw))


def _same(a, b):
    """Two point fits the same to the bit: the line's area, its error and chi2/dof."""
    return (a.peaks[0].area == b.peaks[0].area and a.peaks[0].area_err == b.peaks[0].area_err and
            a.chi2_dof == b.chi2_dof)


def _guard_words(r):
    return [w for row in r.flags for ws in row if ws for w in ws if 'the guard (#810)' in w] + \
        [w for ws in r.point_flags for w in ws if 'the guard (#810)' in w]


@pytest.mark.parametrize('path', list(PATHS))
def test_a_scan_with_no_degenerate_fit_is_untouched(monkeypatch, scan, path):
    r = _fit(scan, path)
    assert not _guard_words(r)
    assert max(q.chi2_dof for row in r.each for q in row if q is not None) < E.GUARD_CHI2_DOF
    monkeypatch.setattr(E, 'GUARD_CHI2_DOF', math.inf)          # the guard off
    off = _fit(scan, path)
    assert all(_same(a, b) for ra, rb in zip(r.each, off.each) for a, b in zip(ra, rb))
    assert all(_same(a, b) for a, b in zip(r.total, off.total))
    assert [c['area_err'] for c in r.combined] == [c['area_err'] for c in off.combined]


@pytest.mark.parametrize('path', list(PATHS))
def test_without_the_guard_the_blown_point_is_degenerate_and_its_error_does_not_cover_the_miss(monkeypatch, scan,
                                                                                               path):
    """The bug the guard is for (#810 (b)): the fit cancels the held scatter and its error says nothing of it. What
    holds on every BLAS kernel: chi2/dof above the guard's level, and a stated error short of the miss (the area's
    distance from the same point with its scatter as sized). On the linear path (#739 step 7: one linear solve) the
    fit is the same on every kernel and its error is tiny, the miss over 100 of it. On the pulled path the blown fit
    does not converge (its words say so, the centre often at its bound), so where it stops, and its error there,
    depend on the kernel: the miss is 360 to 380 of the error under OpenBLAS's Haswell, Nehalem and Katmai kernels
    and 1.8 under Sandybridge and on CI's quick runners since 2026-12-20 (an error of 0.15 to 0.16, where this test
    asked for 100); what holds there is a miss over 10 times the line's own area."""
    monkeypatch.setattr(E, 'GUARD_CHI2_DOF', math.inf)
    honest = _fit(scan, path).each[E_BAD][K_BAD].peaks[0].area     # the same point with its scatter as sized
    _held(monkeypatch, E_BAD + 1, 'blow')
    q = _fit(scan, path).each[E_BAD][K_BAD]
    got = (q.peaks[0].area, q.peaks[0].area_err, honest)
    miss = abs(q.peaks[0].area - honest)
    assert q.chi2_dof > LEVEL
    assert miss > q.peaks[0].area_err, got
    if path == 'linear':
        assert miss > 100 * q.peaks[0].area_err, got
    else:
        assert miss > 10 * abs(honest), got


@pytest.mark.parametrize('path', list(PATHS))
def test_a_held_scatter_far_above_the_data_is_dropped_at_that_point(monkeypatch, scan, path):
    with monkeypatch.context() as m:
        _held(m, E_BAD + 1, 'drop')
        dropped = _fit(scan, path)
    base = _fit(scan, path)
    _held(monkeypatch, E_BAD + 1, 'blow')
    r = _fit(scan, path)
    q = r.each[E_BAD][K_BAD]
    # R1: the very fit that holds no scatter there, with its own error, and words that say so
    assert _same(q, dropped.each[E_BAD][K_BAD])
    assert q.chi2_dof <= E.GUARD_CHI2_DOF
    assert any('refitted without it' in w for w in r.flags[E_BAD][K_BAD])
    assert 'the guard (#810)' in q.message and 'refitted without it' in q.message
    assert not getattr(q, 'held', ())                                # the refit holds no scatter
    # nothing else moves: every other element-point and the sum as with no blow-up
    for e, row in enumerate(r.each):
        for k, a in enumerate(row):
            if (e, k) != (E_BAD, K_BAD) and a is not None:
                assert _same(a, base.each[e][k]), (e, k)
    assert all(_same(a, b) for a, b in zip(r.total, base.total))
    assert len(_guard_words(r)) == 1


@pytest.mark.parametrize('path', list(PATHS))
def test_the_sums_held_scatter_far_above_the_data_is_dropped_at_that_point(monkeypatch, scan, path):
    with monkeypatch.context() as m:
        _held(m, 0, 'drop')
        dropped = _fit(scan, path)
    _held(monkeypatch, 0, 'blow')
    r = _fit(scan, path)
    assert _same(r.total[K_BAD], dropped.total[K_BAD])
    assert any('refitted without it' in w for w in r.point_flags[K_BAD])
    # the elements there start from the refitted sum, as where the sum held nothing
    for e, row in enumerate(r.each):
        assert _same(row[K_BAD], dropped.each[e][K_BAD]), e


@pytest.mark.parametrize('path', list(PATHS))
def test_the_fallback_widens_the_error_to_cover_the_alternatives_never_below_its_own(monkeypatch, scan, path):
    # every fit flagged (the guard's level at 0), so the refit is degenerate too and R2 holds everywhere
    _held(monkeypatch, E_BAD + 1, 'blow')
    with monkeypatch.context() as m:
        m.setattr(E, 'GUARD_CHI2_DOF', math.inf)
        off = _fit(scan, path)
    monkeypatch.setattr(E, 'GUARD_CHI2_DOF', 0.0)
    r = _fit(scan, path)
    for e, row in enumerate(r.each):
        for k, q in enumerate(row):
            if q is None:
                continue
            own = off.each[e][k]
            a, a0, e0 = q.peaks[0].area, own.peaks[0].area, own.peaks[0].area_err
            assert a == a0                                           # the area kept
            assert q.peaks[0].area_err >= e0                         # never below the fit's own
            assert q.peaks[0].area_err >= abs(a0) * (1 - 1e-12)      # it covers the line absent
            if (e, k) != (E_BAD, K_BAD):                             # no held scatter to blame: the line absent alone
                assert q.peaks[0].area_err == pytest.approx(math.hypot(e0, abs(a0)), rel=1e-12)
            assert any('#799 item 10' in w for w in r.flags[e][k])
    # the bad point: the refit's area is an alternative too
    q, own = r.each[E_BAD][K_BAD], off.each[E_BAD][K_BAD]
    assert 'the refit without the held scatter is degenerate too' in q.message
    assert q.peaks[0].area_err > math.hypot(own.peaks[0].area_err, abs(own.peaks[0].area)) * (1 - 1e-12)
    # Combined carries the widened errors (it adds the elements)
    assert all(c['area_err'] >= c0['area_err'] for c, c0 in zip(r.combined, off.combined))


def test_the_fallbacks_error_never_falls_below_the_fits_own():
    # the helper itself, on a fit whose own error is larger than any alternative's distance
    from lss_core.fitcore import peaks
    p = peaks.Peak(5.0, 0.0, 0.15, 0.0, 10.0, 4.0, 2.0, 1.5, 'gaussian', 0.0)
    res = peaks.FitResult([p], [0.0, 0.0], 5.0, 1.0, 2e4, (4.5, 5.5), 50, True, '', None)
    out, stat, word = E._misfit_error(res, 0.7, None)
    assert out.peaks[0].area_err == pytest.approx(math.hypot(1.5, 2.0))
    assert out.peaks[0].area_err >= 1.5 and stat >= 0.7
    assert out.peaks[0].area == 2.0 and '#799 item 10' in word and 'sqrt' not in word


def test_the_held_scatter_is_the_cause_only_above_the_data_by_more_than_the_noise():
    n = np.full(50, 100.0)                                  # 5000 counts, noise sqrt(5000) = 70.7
    assert not E._held_is_the_cause(None, n)
    assert not E._held_is_the_cause(np.full(50, 106.0), n)   # 300 above: 4.2 of the noise
    assert E._held_is_the_cause(np.full(50, 108.0), n)       # 400 above: 5.7 of the noise
    # a window of few counts: each channel at least one count's variance
    z = np.zeros(50)
    assert not E._held_is_the_cause(np.full(50, 0.6), z)     # 30 above sqrt(50) = 7.1: 4.2
    assert E._held_is_the_cause(np.full(50, 0.8), z)         # 40 above: 5.7


@pytest.mark.parametrize('name', [p['meta']['id'] for p in __import__('lss_core.fitcore.presets', fromlist=['x']).BUILT_IN])
def test_every_built_in_preset_is_untouched_by_the_guard(monkeypatch, scan, name):
    # main man's check for #810's guard PR: the built-ins' fits by the reader's per-element path (as the MCA window
    # runs it, the preset behind the reader's gate) on the public synthetic edge scan, the same with the guard off
    from lss_core import mcaelements_fit as F
    from lss_core.fitcore import peaks
    from lss_core.fitcore import presets as P
    from test_scatter import LINE
    spectra, total, beams, _, _ = scan
    each = {e + 1: list(sp) for e, sp in enumerate(spectra)}
    fo = peaks.FitOptions(x_range=(LINE - 0.53, LINE + 0.425), centres=(LINE,))
    opts = dict(options=fo, noise_kev=0.12, noise_set=False, poisson=True, detector_width=None, strip_escapes=True,
                beams=[float(b) for b in beams], preset=P.built_in(name))
    on = F.fit_elements(each, total, opts)
    assert not on.failed
    words = [w for e in on.flags for ws in on.flags[e]['words'] for w in ws] + [w for ws in on.point_words for w in ws]
    assert not [w for w in words if 'the guard (#810)' in w]
    monkeypatch.setattr(E, 'GUARD_CHI2_DOF', math.inf)
    off = F.fit_elements(each, total, opts)
    for e in on.each:
        assert np.array_equal(on.each[e]['I'], off.each[e]['I'], equal_nan=True), (name, e)
        assert np.array_equal(on.each[e]['dI'], off.each[e]['dI'], equal_nan=True), (name, e)
    assert np.array_equal(on.combined['I'], off.combined['I'], equal_nan=True)
    assert np.array_equal(on.combined['dI'], off.combined['dI'], equal_nan=True)
    assert np.array_equal(on.total_dI, off.total_dI, equal_nan=True)


def _plain_result(chi2, live):
    from lss_core.fitcore import peaks
    p = peaks.Peak(4.5, 0.0, 0.15, 0.0, 10.0, 1.0, 2.0, 0.2, 'gaussian', 0.0)
    return peaks.FitResult([p], [0.0, 0.0], 4.5, 1.0, chi2, (4.0, 5.0), 61, True, '', None, chi2_live=live)


def test_the_live_chi2_leaves_out_the_channels_on_the_floor_alone():
    """The statistic itself (card s113): the background held steeply down, so the model is at the engine's floor over
    the window's upper part. With no count there the two chi2/dof agree to the floor's own size; one count there adds
    1/floor to the reported sum and nothing to the live one, which is Pearson's over the live channels on the same
    dof."""
    x = np.linspace(4.0, 5.0, 61)
    u = (x - 4.5) / 0.5
    m = E._Model(x, u, 'own', shape='gauss', powers=(0, 1), core='gaussian')
    truth = np.array([40.0, 4.3, 0.15, 5.0, -30.0])            # height, centre, FWHM, background 5 - 30 u
    lo = np.array([0.0, 4.2, 0.1, 4.99, -30.01])
    hi = np.array([200.0, 4.4, 0.2, 5.01, -29.99])
    n = np.round(np.clip(np.asarray(m.mu(truth), float), 0.0, None))
    got = {}
    for planted in (0, 1):
        nn = n.copy()
        nn[-1] = planted
        th, cov, chi2, dof, at, ok, share, live = E._poisson_map(m, nn, truth, lo, hi, None)
        raw = np.asarray(m.mu(th), float)
        on = raw > E._FLOOR
        mu = np.maximum(raw, E._FLOOR)
        assert (~on).sum() >= 20 and nn[~on].sum() == planted          # the case: the floor, with that count alone
        assert chi2 == pytest.approx(float(np.sum((nn - mu) ** 2 / mu)) / dof, rel=1e-12)
        assert live == pytest.approx(float(np.sum((nn[on] - mu[on]) ** 2 / mu[on])) / dof, rel=1e-12)
        got[planted] = (chi2, live, dof)
    (c0, l0, d0), (c1, l1, d1) = got[0], got[1]
    assert abs(c0 - l0) * d0 < 1e-6                                     # no count on the floor: the same
    assert c1 * d1 > 0.99 / E._FLOOR and c1 > 1e3 * E.GUARD_CHI2_DOF     # one count: far above the guard's level
    assert l1 == pytest.approx(l0, rel=1e-6) and l1 < 1.0                # and nothing where the model lives


def test_the_guard_judges_the_live_channels():
    floor_made = _plain_result(1.2e7, 26.0)
    assert not E._degenerate(floor_made) and E._floor_made(floor_made)
    word = E._floor_word(floor_made)
    assert "the engine's floor" in word and '1.2e+07' in word and '26' in word and 'sqrt' not in word
    misfit = _plain_result(1.2e7, 1.5e4)                    # a misfit where the model lives too
    assert E._degenerate(misfit) and not E._floor_made(misfit)
    assert E._degenerate(_plain_result(1.2e7, None))         # no live chi2/dof (the linear path): the reported judges
    fine = _plain_result(50.0, 50.0)
    assert not E._degenerate(fine) and not E._floor_made(fine)
    # the held scatter the cause: the reported chi2/dof judges, as before (its cancellation floors channels itself)
    n = np.full(50, 100.0)                                   # 5000 counts, noise sqrt(5000) = 70.7
    held = E._judged(floor_made, np.full(50, 108.0), n)      # 400 above: 5.7 of the noise
    assert held.chi2_live is None and E._degenerate(held) and not E._floor_made(held)
    assert E._judged(floor_made, None, n) is floor_made
    assert E._judged(floor_made, np.full(50, 106.0), n) is floor_made     # 300 above: 4.2, not the cause
    assert E._judged(fine, np.full(50, 108.0), n).chi2_live is None and not E._degenerate(
        E._judged(fine, np.full(50, 108.0), n))              # a good fit stays good whatever judges it


def _lifted(monkeypatch, live_too):
    """Every fit at ``K_BAD`` (the sum's and each element's) with its reported chi2/dof lifted by one count on the
    floor (1/floor over its dof); its live one as fitted, or lifted too (``live_too``)."""
    real_point, real_map = E._point, E._poisson_map
    at = {'k': None}

    def point(k, d, els_k, opt, s):
        at['k'] = k
        return real_point(k, d, els_k, opt, s)

    def pmap(*a, **kw):
        out = real_map(*a, **kw)
        if at['k'] != K_BAD:
            return out
        th, cov, chi2, dof, bound, ok, share, live = out
        up = 1.0 / E._FLOOR / dof
        return th, cov, chi2 + up, dof, bound, ok, share, live + up if live_too else live
    monkeypatch.setattr(E, '_point', point)
    monkeypatch.setattr(E, '_poisson_map', pmap)


def test_a_fit_lifted_by_the_floor_alone_keeps_its_own_error_and_says_so(monkeypatch, scan):
    """The wiring through ``_point`` (the pulled path; the linear one has no such floor), the sum and every element.
    Before card s124 each of these fits was widened to cover the line absent."""
    base = _fit(scan, 'pulled')
    with monkeypatch.context() as m:
        _lifted(m, live_too=False)
        r = _fit(scan, 'pulled')
    fits = [(r.total[K_BAD], base.total[K_BAD], r.point_flags[K_BAD])] + [
        (r.each[e][K_BAD], base.each[e][K_BAD], r.flags[e][K_BAD]) for e in range(len(r.each))
        if r.each[e][K_BAD] is not None]
    assert len(fits) > 2
    for q, b, words in fits:
        assert q.chi2_dof > 1e3 * E.GUARD_CHI2_DOF and q.chi2_live == b.chi2_live     # the case
        assert (q.peaks[0].area, q.peaks[0].area_err) == (b.peaks[0].area, b.peaks[0].area_err)   # its own error
        assert any("the engine's floor" in w for w in words) and "the engine's floor" in q.message
        assert not [w for w in words if 'the guard (#810)' in w]
    for e, row in enumerate(r.each):                          # every other point as it was
        for k, q in enumerate(row):
            if k != K_BAD and q is not None:
                assert _same(q, base.each[e][k]), (e, k)
    assert [c['area_err'] for c in r.combined] == [c['area_err'] for c in base.combined]
    # lifted where the model lives too: a misfit, widened to cover the line absent (R2; no held scatter to blame)
    _lifted(monkeypatch, live_too=True)
    w = _fit(scan, 'pulled')
    for q, words in [(w.total[K_BAD], w.point_flags[K_BAD])] + [(w.each[e][K_BAD], w.flags[e][K_BAD])
                                                               for e in range(len(w.each))
                                                               if w.each[e][K_BAD] is not None]:
        assert any('#799 item 10' in x for x in words), words
        assert q.peaks[0].area_err >= abs(q.peaks[0].area) * (1 - 1e-12)
