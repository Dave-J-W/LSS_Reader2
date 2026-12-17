"""A test double of fitbench's ``lss_core.fitcore.presets.compare`` (#636 §4, the MCA tab's Compare presets), the
unit tests' input. Since gidder's sync (2026-12-14) the real one is there; the double stays so that the tests' numbers
can be checked by hand, and it keeps to the real interface: its rows are the real ``fitcore.compare.Row``, its pairs
the real ``Pair``, its scatter shapes the real ``scatter.ScatterShape``, and ``points``, ``delta``, ``unranked`` and
``scatter_source`` are laid out as the real ``Comparison``'s (tests/test_mcacompare_real.py runs the real one).
Nothing under ``lss_core/fitcore/`` is edited: ``install(monkeypatch)`` sets ``presets.compare`` for one test and
``remove(monkeypatch)`` takes it away (the view then waits).

Its numbers are synthetic and simple, made from the spectra it is given, so that the pages have something to draw and
the tests can check them by hand: preset k's area at point i is the counts in Fit lines' window times the channel width
times (1 + 0.01 k); its chi2/dof 1 + 0.1 k + 0.01 i; its lag-1 correlation 0.05 k and runs z 0.2 k; 5 + k fitted
parameters. Each element's statistics are the sum's (so the elements added are E times them, as compare adds them for
``delta`` and the pairs). A preset with the tail on has its tail at its bound at point 0; preset 1 is pulled at point
1; preset 2 has no area error at point 2. Every class is module-level, so that the result pickles as the real one
must."""
import dataclasses
import functools
import time

import numpy as np

from lss_core import fitlines
from lss_core import progress as progressmod
from lss_core.fitcore import compare as fcompare
from lss_core.fitcore import fluorescence, peaks
from lss_core.fitcore import presets as fp
from lss_core.fitcore import scatter as fscatter

Row = fcompare.Row
Pair = fcompare.Pair
LINE_P = fcompare.LINE_P
STAT_KEYS = ('chi2', 'deviance', 'dof', 'n_params', 'chi2_dof', 'n', 'r1', 'runs_z', 'area', 'area_err', 'centre',
             'centre_err', 'fwhm', 'fwhm_err', 'tail', 'tail_kev', 'step', 'bg_at_centre', 'elastic', 'compton',
             'shift_kev', 'fitdev')
ROW_KEYS = ('areas', 'errors', 'chi2_dof', 'centres', 'centre_errs', 'fwhms', 'fwhm_errs')


@dataclasses.dataclass
class FakeComparison:
    rows: list
    points: dict
    reference: str
    words: list
    stopped: bool
    pairs: list
    recommended: str
    reason: str
    qaic: dict
    unranked: dict
    store: dict            # (name, point) -> the curves' arrays
    sources: dict          # name -> scatter_source's dict, or None

    @property
    def results(self):
        return {r.name: r.fit for r in self.rows}

    @property
    def timing(self):
        return {r.name: r.seconds for r in self.rows}

    def row(self, name):
        for r in self.rows:
            if r.name == name:
                return r
        raise KeyError(name)

    def curves(self, name, point, element=None):
        self.row(name)                      # KeyError for a name that is no preset, as the real one
        c = self.store.get((name, int(point)))
        return None if c is None else {k: np.array(v, copy=True) for k, v in c.items()}

    def curve(self, row_or_name, point, element=None):
        c = self.curves(getattr(row_or_name, 'name', row_or_name), point, element)
        return None if c is None else (c['x'], c['model'], c['background'])

    def _added(self, name):
        st = self.points.get(name)
        if not st:
            return None
        return tuple(np.sum([s[k] for s in st['elements']], axis=0) for k in ('chi2', 'n_params'))

    def delta(self, name):
        """As the real one: the elements' Pearson chi2 and fitted parameters added, less the reference's."""
        a, r = self._added(name), self._added(self.reference)
        if a is None or r is None:
            P = len(self.rows[0].areas) if self.rows else 0
            return np.full(P, np.nan), np.full(P, np.nan)
        return a[0] - r[0], a[1] - r[1]

    def scatter_source(self, name, element=None):
        self.row(name)
        return self.sources.get(name)


def _name(p, k):
    if isinstance(p, dict):
        return str((p.get('meta') or {}).get('name') or 'preset %d' % (k + 1))
    b = fp.built_in(p)
    return b['meta']['name'] if b else str(p)


def _preset(p):
    return fp.validate(p if isinstance(p, dict) else (fp.built_in(p) or {}))[0]


def _empty_row(name, pre, failed, P):
    """A failed or stopped row, as the real one: NaN arrays, no elements, no fit."""
    nan = np.full(P, np.nan)
    return Row(name, pre, [], failed, 0.0, *(nan.copy() for _ in ROW_KEYS), elements=[], fit=None)


def fake_compare(presets, spectra, total=None, *, elements=None, line_options=None, beam_kev=None, edge_kev=None,
                 rates=None, dt_factors=None, scatter_lines=None, reference=None, progress=None, escape_scale=1.0,
                 gate=None, fit_factory=None, fail=(), calls=None):
    """The double. ``gate``: dict(reached, go) of threading Events: after the first preset it sets ``reached`` and waits
    for ``go`` (a Stop pressed exactly then; 30 s guard). ``fit_factory(preset, spectra, elements, line_options)``
    makes Row.fit (default None). ``fail``: names whose row fails ('ValueError: a test failure'). ``calls``: a list the
    double appends its arguments to (as a dict)."""
    if calls is not None:
        calls.append(dict(presets=presets, spectra=spectra, total=total, elements=elements, line_options=line_options,
                          beam_kev=beam_kev, edge_kev=edge_kev, rates=rates, dt_factors=dt_factors,
                          scatter_lines=scatter_lines, reference=reference, escape_scale=escape_scale))
    prog = progressmod.ensure(progress)
    names = [_name(q, k) for k, q in enumerate(presets)]
    valid = [_preset(q) for q in presets]
    P = len(spectra)
    E = len(elements) if elements else 1
    x = np.asarray(spectra[0], float)[:, 0]
    xr = getattr(line_options, 'x_range', None)
    lo, hi = (min(xr), max(xr)) if xr else (float(x.min()), float(x.max()))
    inw = (x >= lo) & (x <= hi)
    step = float(np.median(np.diff(x)))
    prog.start(len(presets), 'Comparing presets')
    rows, points, store, sources = [], {}, {}, {}
    stopped = False
    for k, (name, pre) in enumerate(zip(names, valid)):
        if not stopped:
            try:
                prog.check()
            except progressmod.Cancelled:
                stopped = True
        if stopped:
            rows.append(_empty_row(name, pre, 'stopped', P))
            continue
        if name in fail:
            rows.append(_empty_row(name, pre, 'ValueError: a test failure', P))
            continue
        t0 = time.perf_counter()
        tail_on, step_on = pre['line']['tail']['on'], pre['line']['step']['on']
        held = pre['background']['scatter']['on']
        f = 1.0 + 0.01 * k
        st = {key: np.full(P, np.nan) for key in STAT_KEYS}
        words, bound = [], []
        n = int(inw.sum())
        for i, d in enumerate(spectra):
            d = np.asarray(d, float)
            xi, y = d[inw, 0], d[inw, 1]
            bg = float(np.median(np.concatenate([y[:3], y[-3:]])))
            core = np.maximum(y - bg, 0.0) / f
            tail = 0.05 * core if tail_on else np.zeros_like(core)
            stp = np.full_like(core, 0.01 * bg) if step_on else np.zeros_like(core)
            hc = np.full_like(core, 0.02 * bg) if held else np.zeros_like(core)
            back = np.full_like(core, bg) - stp - hc
            model = back + core + tail + stp + hc
            store[(name, i)] = dict(x=xi, data=y, sigma=np.sqrt(np.maximum(y, 1.0)), model=model, background=back,
                                    held=hc, core=core, tail=tail, step=stp,
                                    pearson=(y - model) / np.sqrt(np.maximum(model, 1.0)))
            npar = 5 + k
            c = 1.0 + 0.1 * k + 0.01 * i
            st['n'][i], st['n_params'][i], st['dof'][i] = n, npar, n - npar
            st['chi2_dof'][i], st['chi2'][i] = c, c * (n - npar)
            st['deviance'][i] = c * (n - npar)
            st['r1'][i], st['runs_z'][i] = 0.05 * k, 0.2 * k
            st['area'][i] = float(y.sum() * step * f)
            st['area_err'][i] = np.nan if (k == 2 and i == 2) else float(np.sqrt(y.sum()) * step)
            st['centre'][i], st['centre_err'][i] = float(xi[np.argmax(y)]), 0.001
            st['fwhm'][i], st['fwhm_err'][i] = 0.15 + 0.001 * k, 0.002
            st['bg_at_centre'][i] = bg
            if tail_on:
                st['tail'][i], st['tail_kev'][i] = 0.1 + 0.05 * k, 0.05
            if step_on:
                st['step'][i] = 0.002
            if held:
                st['elastic'][i], st['compton'][i] = 10.0 + i, 20.0 + i
                st['shift_kev'][i], st['fitdev'][i] = 0.001 * i, 1.1
            bound.append(['tail'] if (tail_on and i == 0) else [])
            words.append(['fake words %s %d' % (name, i + 1)] + (['pulled: centre'] if (k == 1 and i == 1) else []))
        st['at_bound'], st['words'] = bound, words         # kept with each fit's statistics, as the real point_stats

        def copied():
            return {kk: (v.copy() if isinstance(v, np.ndarray) else [list(w) for w in v]) for kk, v in st.items()}
        points[name] = dict(total=copied(), elements=[copied() for _ in range(E)])
        el = dict(areas=st['area'] / E, errors=st['area_err'] / np.sqrt(E), chi2_dof=st['chi2_dof'].copy(),
                  dof=st['dof'].copy(), centres=st['centre'].copy(), centre_errs=st['centre_err'].copy(),
                  fwhms=st['fwhm'].copy(), fwhm_errs=st['fwhm_err'].copy())
        fit = fit_factory(pre, spectra, elements, line_options) if fit_factory is not None else None
        rows.append(Row(name, pre, ['fake row words'], '', time.perf_counter() - t0, st['area'].copy(),
                        st['area_err'].copy(), st['chi2_dof'].copy(), st['centre'].copy(), st['centre_err'].copy(),
                        st['fwhm'].copy(), st['fwhm_err'].copy(), elements=[dict(el) for _ in range(E)], fit=fit))
        if held:
            first = next(nm for nm, q in zip(names, valid) if q['background']['scatter']['on'])
            src = 'the sum: the below-edge sum of 2 points (test double)'
            if first != name:
                src += ' (fitted once, by %s)' % first
            shape = fscatter.ScatterShape(e0=hi + 1.0, params={}, errors={}, dev=55.0, dof=50,
                                          words=['fake shape words'])
            sources[name] = dict(source=src, shape=shape, fitted_by=first)
        else:
            sources[name] = None
        try:
            prog.update(done=k + 1, total=len(presets))
        except progressmod.Cancelled:
            pass                          # the next check says so
        if gate is not None and k == 0:
            gate['reached'].set()
            assert gate['go'].wait(30), 'the test never pressed Stop'
    ok = [r.name for r in rows if not r.failed]
    ref = reference if reference in ok else (ok[0] if ok else (names[0] if names else ''))
    said = ['fake comparison'] + (['the reference %r was replaced by %r' % (reference, ref)]
                                  if reference is not None and reference != ref else [])
    pairs = []
    for a, pa in zip(names, valid):
        for b, pb in zip(names, valid):
            if a != b and a in ok and b in ok and fp.nested(pa, pb):
                extra = E * (points[b]['total']['n_params'] - points[a]['total']['n_params'])  # per point, as real
                pairs.append(Pair(a, b, extra, np.full(P, 1.5), np.full(P, 0.3), 0.3))
    return FakeComparison(rows=rows, points=points, reference=ref, words=said, stopped=stopped, pairs=pairs,
                          recommended=ref, reason='the test double recommends the reference',
                          qaic={nm: 100.0 + k for k, nm in enumerate(names) if nm in ok},
                          unranked={}, store=store, sources=sources)


fake_compare.LINE_P = LINE_P


def install(monkeypatch, **kw):
    """Put the double (with ``kw``: gate, fit_factory, fail, calls) in place of ``presets.compare``; returns it."""
    fn = functools.partial(fake_compare, **kw) if kw else fake_compare
    if kw:
        fn.LINE_P = LINE_P
    monkeypatch.setattr(fp, 'compare', fn, raising=False)
    return fn


def remove(monkeypatch):
    """No ``presets.compare`` (as before gidder's sync, whatever is there now)."""
    monkeypatch.delattr(fp, 'compare', raising=False)


def real_fit(preset, spectra, elements, line_options):
    """A fit_factory that makes Row.fit a real fitcore ElementsFit (rung 1, no scatter), for Element checks' preset
    selector: the elements' series as compare is given them, the sum ``spectra``."""
    from lss_core.fitcore import elements as fe
    eo = fe.ElementsOptions(line_options=line_options, shape='gauss', scatter='none')
    return fe.fit_elements(list(elements), list(spectra), eo)


def synthetic_plan(P=4):
    """(a fitlines.Plan of P synthetic spectra, a line at 5 keV over a flat 25, the window 4.6-5.4 keV, the detector
    noise the window's default; {element: [its half of each spectrum]} for elements 1 and 2)."""
    x = np.linspace(4.0, 6.0, 200)
    data = []
    for i in range(P):
        y = np.round(1000.0 * (i + 1) * np.exp(-0.5 * ((x - 5.0) / 0.06) ** 2) + 25.0)
        data.append(np.column_stack([x, y, np.sqrt(np.maximum(y, 1.0))]))
    plan = fitlines.Plan(data=data, options=peaks.FitOptions(x_range=(4.6, 5.4)), fit={},
                         line_opts={'noise_kev': fluorescence.NOISE_KEV_DEFAULT}, noise_set=False, beam_kev=None,
                         beam_from='', recommended=False)
    halves = {e: [np.column_stack([d[:, 0], d[:, 1] / 2.0, d[:, 2] / np.sqrt(2.0)]) for d in data] for e in (1, 2)}
    return plan, halves


def compare_data(monkeypatch, ids=('gauss', 'tail', 'tail-scatter'), presets=None, P=4, rates=True, reference=None,
                 **kw):
    """A CompareData made by the double on ``synthetic_plan(P)``: built-ins ``ids`` by their labels, or ``presets``
    ([(name, dict)]); the summed rate 0.05-0.2 Mcps (``rates``) or None."""
    from lss_core import mcacompare, mcapresets
    install(monkeypatch, **kw)
    plan, spectra = synthetic_plan(P)
    if presets is None:
        presets = [(mcapresets.label(mcapresets.built_in(i), False), mcapresets.built_in(i)) for i in ids]
    named = [mcacompare.named(p, n) for n, p in presets]
    inp = mcacompare.inputs(named, plan, spectra, {e: [1.0] * P for e in spectra}, None,
                            reference or named[0]['meta']['name'])
    cmp = mcacompare.compare_job(progressmod.Progress('test'), inp)
    frame = np.arange(1.0, P + 1)
    x = dict(frame=frame, q=0.01 + 0.005 * np.arange(P), energy=np.full(P, 10.0))
    return mcacompare.build(cmp, inp, frame, x, rates=np.linspace(0.05, 0.2, P) if rates else None, seconds=1.5,
                            line_p=LINE_P)
