"""#398: the fits made faster give the same numbers (invariant I47: results do not depend on the number of workers,
and the speed-ups are exact: same floats as the plain loops they replace)."""
import numpy as np
import pytest

from lss_core import trends


def _curves():
    rng = np.random.default_rng(11)
    out = []
    for n, span in ((12, 100.0), (21, 600.0), (40, 3600.0)):
        t = np.linspace(0, span, n)
        for y in (100 * np.exp(-t / (span / 8)) + 80 * np.exp(-t / (span / 1.5)),
                  100 * np.exp(-t / (span / 3)), 100 + 0 * t, 100 + 30 * (t / span), 100 * np.exp(t / (span * 2))):
            sg = 1.5 + 0 * t
            out.append((t, y + rng.normal(0, sg), sg))
    return out


@pytest.mark.parametrize('use_kmax', [False, True])
def test_the_grid_of_rate_pairs_screened_at_once_chooses_as_the_loop_did(use_kmax):
    for t, y, s in _curves():
        T = max(t.max() - t.min(), 1e-12)
        kmax = 1.0 / trends._min_spacing_tau(t) if use_kmax else np.inf
        ks = trends._rates(T, 41, kmax)
        w = 1 / s
        assert trends._grid_double(t, y, w, ks) == trends._grid_double_loop(t, y, w, ks)


def test_the_screen_holds_where_near_twin_rates_win():
    """Flat and straight curves measured precisely, where pairs of near-twin rates (or 0 and a slow rate) fit well
    and their design matrices are nearly singular (condition numbers up to the loop's cut, 1e10). Every usable pair's
    χ² from one batched SVD is the loop's (``_wls``, lstsq) to far better than ``GRID_TIE``, so the screen always
    holds the loop's choice (measured 2026-12-03: at most 4.6e-11 of it on 150 curves; asserted here to 1e-8); and
    the choice is the loop's."""
    rng = np.random.default_rng(5)
    worst_cond = 0.0
    for k in range(16):
        n = (9, 30, 120, 60)[k % 4]
        t = np.linspace(0, (1.0, 600.0, 3e4, 50.0)[k % 4], n)
        y_true = 1e3 * (1 + (0.0, 0.3)[k % 2] * t / t.max())
        s = np.full(n, 1e3 / 10.0 ** (2 + k % 4))                     # signal to noise 1e2 to 1e5
        y, w = y_true + rng.normal(0, s), 1 / s
        ks = trends._rates(t.max(), 41)
        best = trends._grid_double_loop(t, y, w, ks)
        assert trends._grid_double(t, y, w, ks) == best
        I, J = np.triu_indices(len(ks), 1)
        Aw = np.stack([np.exp(ks[I][:, None] * t), np.exp(ks[J][:, None] * t)], axis=2) * w[None, :, None]
        U, sv, Vh = np.linalg.svd(Aw, full_matrices=False)
        p = np.einsum('pji,pj->pi', Vh, np.einsum('pni,n->pi', U, y * w) / sv)
        chi_b = np.sum((y * w - np.einsum('pni,pi->pn', Aw, p)) ** 2, axis=1)
        for q in range(len(I)):
            A = np.column_stack([np.exp(ks[I[q]] * t), np.exp(ks[J[q]] * t)])
            cond = np.linalg.cond(A * w[:, None])
            if cond <= 1e10:
                _, _, chi_l = trends._wls(A, y, w)
                assert abs(chi_b[q] - chi_l) <= 1e-8 * chi_l, (k, q)
                worst_cond = max(worst_cond, cond)
    assert worst_cond > 1e9                   # the nearly singular pairs were among those checked


@pytest.mark.filterwarnings("ignore:overflow")
def test_the_grid_falls_back_to_the_loop_where_the_exponentials_overflow():
    t = np.linspace(0, 1000.0, 20)
    ks = np.array([-1.0, 0.0, 1.0, 2.0])          # exp(2000) is inf
    y, w = 100 + 0 * t, np.ones(20)
    got, ref = trends._grid_double(t, y, w, ks), trends._grid_double_loop(t, y, w, ks)
    assert (got is None) == (ref is None)
    if ref is not None:
        assert got == ref


def test_the_lean_exponential_models_give_the_floats_of_model_value():
    t = np.linspace(0, 500.0, 37)
    for p in ((120.0, -0.01), (3.0, 0.02), (1.0, 5.0), (1.0, -5.0)):
        assert np.array_equal(trends._f('exponential')(t, *p), trends.model_value('exponential', p, t))
    for p in ((120.0, -0.01, 40.0, 0.003), (3.0, 0.5, -2.0, -2.0), (1.0, 5.0, 1.0, -5.0)):
        assert np.array_equal(trends._f('double exponential')(t, *p), trends.model_value('double exponential', p, t))
    P = np.array([[120.0, -0.01], [3.0, 2.0]])
    ref = np.stack([p0 * np.exp(np.clip(k * t, -700, 700)) for p0, k in P])
    assert np.array_equal(trends.model_value('exponential', [P[:, :1], P[:, 1:]], t[None, :]), ref)


def test_the_escape_fractions_kept_per_energy_axis_are_the_scalar_loops():
    from lss_core.fitcore import fluorescence as fl
    e = np.linspace(2.0, 11.0, 300)
    up = e + fl.SI_KA_KEV
    ref = np.array([fl.si_escape_fraction(v) for v in up])
    assert np.array_equal(fl._escape_fractions(up), ref) and np.array_equal(fl._escape_fractions(up.copy()), ref)
    d = np.column_stack([e, 100 + 0 * e, 10 + 0 * e])
    out = fl.strip_escape(d, 0.8)
    assert np.array_equal(out[:, 1], d[:, 1] - 0.8 * ref * np.interp(up, e, d[:, 1], right=0.0))
    assert not fl._escape_fractions(up).flags.writeable


# ---- results do not depend on the number of workers; the progress hooks (#398) --------------------------------

import dataclasses       # noqa: E402
import math              # noqa: E402
import os                # noqa: E402

from lss_core import progress

from lss_core.fitcore import fluorescence as fl, peaks     # noqa: E402

NX = os.path.join('sample_data', 'NX_school', '2026sep', '20260923')


def _series(n=30, seed=0, escape=False):
    """n synthetic MCA spectra (energy, normalised counts, sigma): a Zn-like line and a weak neighbour on a sloping
    background, Poisson noise."""
    e = np.linspace(4.5, 8.5, 800)
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        amp = 150.0 * (1 + 0.5 * np.sin(i / 7.0))
        true = (amp * np.exp(-((e - 6.40) / 0.07) ** 2 / 2) + 0.2 * amp * np.exp(-((e - 7.06) / 0.075) ** 2 / 2)
                + 20.0 - 2.0 * (e - 6.4) + (30 * np.exp(-((e - 4.66) / 0.09) ** 2 / 2) if escape else 0.0))
        cnt = rng.poisson(true).astype(float)
        out.append(np.column_stack([e, cnt / 0.5, np.sqrt(np.maximum(cnt, 1)) / 0.5]))
    return out


OPT = peaks.FitOptions(centres=(6.40,), n_peaks=1, x_range=(6.0, 6.8))


def _leaves(obj, out=None, path=''):
    out = {} if out is None else out
    if isinstance(obj, np.ndarray) or isinstance(obj, (int, float, str, bool, np.generic)) or obj is None:
        out[path] = obj
    elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        for f in dataclasses.fields(obj):
            _leaves(getattr(obj, f.name), out, path + '.' + f.name)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _leaves(v, out, path + '[%r]' % (k,))
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            _leaves(v, out, path + '[%d]' % i)
    return out


def _same(a, b):
    la, lb = _leaves(a), _leaves(b)
    assert la.keys() == lb.keys()
    for k in la:
        x, y = la[k], lb[k]
        if isinstance(x, (np.ndarray, float, np.floating)):
            assert np.array_equal(np.asarray(x), np.asarray(y), equal_nan=True), k
        else:
            assert x == y, k


def test_line_fits_do_not_depend_on_the_number_of_workers(monkeypatch):
    data, esc = _series(24), _series(12, escape=True)
    out = {}
    for w in ('1', '4'):
        monkeypatch.setenv('LSS_READER_WORKERS', w)
        a = fl.fit_line_series(data, OPT)
        b = fl.fit_line_series(esc, OPT, strip_escapes='auto')
        c = peaks.fit_series(data[0][:, 0], [d[:, 1] for d in data], [d[:, 2] for d in data], OPT)
        out[w] = (a, b, c)
    _same(out['1'], out['4'])


def test_the_line_fits_keep_their_numbers():
    b = fl.fit_line_series(_series(30), OPT)
    p = b['each'][3].peaks[b['j']]
    # #407: the window covers the box (before: 1844.935305764004, 63.38687619683579 ± 1.0800045515650565; truth
    # 1851.20 and 63.58)
    assert b['ref'].peaks[0].area == pytest.approx(1849.17091493989, rel=1e-9)
    assert p.area == pytest.approx(63.174821972788884, rel=1e-9) and p.area_err == pytest.approx(0.9227421053540675,
                                                                                                    rel=1e-9)
    assert b['xeray'][3].area == pytest.approx(12534.171839775796, rel=1e-9)


def test_trend_comparisons_do_not_depend_on_the_number_of_workers(monkeypatch):
    out = {}
    for w in ('1', '4'):
        monkeypatch.setenv('LSS_READER_WORKERS', w)
        out[w] = [trends.compare(t, y, s, errors=e, t0=0.0) for t, y, s in _curves()[:6] for e in ('given', 'scatter')]
    _same(out['1'], out['4'])


def test_the_nx_burn_does_not_depend_on_the_number_of_workers_and_keeps_its_numbers(monkeypatch):
    from lss_core.experiment import Experiment
    out = {}
    for w in ('1', '4'):
        monkeypatch.setenv('LSS_READER_WORKERS', w)
        out[w] = Experiment(NX).burn(15)
    _same(out['1'].trends, out['4'].trends)
    _same(out['1'].values, out['4'].values)
    c = out['1'].trends['intensity']
    assert c.best == 'linear' and out['1'].safe_time()[1] == 'fwhm'
    # the flat field applied exactly (#390, 2026-12-03); before: 39.09154419437348, 14.820314178697831,
    # 0.00029537196682025857, 61.861101374484655. The pixel errors of camserver's arithmetic (#388, 2026-12-03);
    # before: 40.187248132291614, 14.848407080537779, 0.00029504378202069423, 60.91605270833415
    assert out['1'].safe_time()[0] == pytest.approx(40.18137892764903, rel=1e-9)
    assert c.fits['double exponential'].chi2 == pytest.approx(14.860754818714634, rel=1e-9)
    assert c.fits['exponential'].params[0] == pytest.approx(0.0002950462688748552, rel=1e-9)
    assert c.change.confident == pytest.approx(60.92286076418524, rel=1e-9)


class _Spy(progress.Progress):
    """A Progress that records every step and the fraction after it."""
    def __init__(self, cancel_after=None):
        super().__init__('spy')
        self.log, self.cancel_after = [], cancel_after

    def step(self, n=1, text=None):
        super().step(n, text) if not (self.cancel_after is not None and len(self.log) >= self.cancel_after) \
            else self.cancel()
        self.log.append((n, self.fraction))
        self.check()


def test_fit_series_steps_once_per_spectrum():
    data = _series(15)
    spy = progress.Progress()
    ref, each = peaks.fit_series(data[0][:, 0], [d[:, 1] for d in data], [d[:, 2] for d in data], OPT, progress=spy)
    assert len(each) == 15 and spy.total == 16 and spy.done == 16 and spy.fraction == 1.0   # the sum, then each


def test_fit_line_series_progress_reaches_one_and_never_goes_back(monkeypatch):
    data = _series(20)
    p = progress.Progress()
    seen = []
    real = fl.xeray_fit

    def watch(*a, **k):
        seen.append(p.fraction)
        return real(*a, **k)
    monkeypatch.setattr(fl, 'xeray_fit', watch)
    both = fl.fit_line_series(data, OPT, progress=p)
    assert len(seen) == 20 and seen == sorted(seen) and seen[0] == 0.0 and 0.4 < seen[-1] < 0.55   # one step each
    assert p.fraction == 1.0 and p.finished and len(both['each']) == 20
    monkeypatch.undo()
    _same(fl.fit_line_series(data, OPT), both)       # watching it changes nothing


def test_the_limits_step_per_spectrum_too():
    data = _series(9)
    spy = progress.Progress()
    both = fl.fit_line_series(data, peaks.FitOptions(centres=(5.0,), n_peaks=1, x_range=(4.7, 5.3)), progress=spy)
    assert len(both['limits']) == 9 and spy.fraction == 1.0


def test_cancelling_stops_a_series_between_spectra(monkeypatch):
    data = _series(40)
    x = data[0][:, 0]
    spy = _Spy(cancel_after=6)
    with pytest.raises(progress.Cancelled):
        peaks.fit_series(x, [d[:, 1] for d in data], [d[:, 2] for d in data], OPT, progress=spy)
    assert len(spy.log) < 40
    p = progress.Progress()
    p.cancel()
    with pytest.raises(progress.Cancelled):
        fl.fit_line_series(data, OPT, progress=p)
    with pytest.raises(progress.Cancelled):          # the recommender never swallows it
        fl.fit_line_series_recommended(data, OPT, progress=p)
    p, calls = progress.Progress(), []
    real = fl.xeray_fit

    def cancel_at_ten(*a, **k):
        calls.append(1)
        if len(calls) == 10:
            p.cancel()
        return real(*a, **k)
    monkeypatch.setattr(fl, 'xeray_fit', cancel_at_ten)
    with pytest.raises(progress.Cancelled):          # mid-way, in the XeRay part: stops before the next spectrum
        fl.fit_line_series(data, OPT, progress=p)
    assert len(calls) == 10
