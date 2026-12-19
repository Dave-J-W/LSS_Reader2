"""#739 step 9a: every option combines with every other (the owner, 2026-12-17: "every option should combine with every
other, one engine"; main man's plan note 1: a grid of combinations that must all run and give finite errors).

The options are 18 axes (``AXES``); their full product is about 6e7 fits, so the quick suite runs **all pairs**: a set
of combinations in which every value of every axis meets every value of every other axis at least once (``pairs``,
a greedy cover with a fixed seed, about 40 rows). Under ``-m slow`` the product of the five axes whose code branches
meet most (core, line shape, width, centre, line test: 288 fits) runs too.

Each combination fits ``test_scatter.edge_scan``, a synthetic scan of three elements across an absorption edge, with
each point's beam energy (so the scatter can be held), the elements' input count rates (so the rate blur can run)
and the scatter's shapes, through the one entry (``fitcore.model``'s two halves). It asserts a number and a finite,
non-zero error at every point: for the Sum, for each element present and for Combined; and that the main result is
named. A combination that cannot act as asked fits what it can, and says so in the words or the notes.
"""
import copy
import functools
import itertools
import random
from dataclasses import replace

import numpy as np
import pytest

import test_scatter as TS
from lss_core.fitcore import elements as E
from lss_core.fitcore import model as M
from lss_core.fitcore import peaks
from lss_core.fitcore import presets as P

AXES = {
    'data': ('3 elements', '1 element', '1 spectrum'),
    'model': ('two-models', 'per-element', 'fit-lines'),
    'core': ('gaussian', 'lorentzian', 'pseudo-voigt'),
    'line': ('gauss', 'tail held', 'tail free', 'step held', 'tail+step held', 'tail+step free'),
    'shape_pull': ('off', 'on'),
    'width': ('auto', 'sum', 'detector', 'fixed'),
    'centre': ('pulled', 'held'),
    'peaks': (1, 2),
    'family': ('none', 'edge/table', 'window/table', 'window/free', 'window/group'),
    'escape': ('none', 'strip', 'auto', 'fit'),
    'weights': ('poisson', 'data'),
    'bg source': ('own', 'scale', 'held'),
    'bg terms': (('constant',), ('constant', 'slope'), ('constant', 'slope', 'curvature')),
    'scatter': ('none', 'model', 'model_rate'),
    'line_test': ('off', 'on'),
    'fallback': (True, False),
    'limits': (True, False),
    'main': ('sum', 'combined'),
}
PULLS = {'tail_kev': 0.01, 'tail': 0.05, 'step': 0.05, 'eta': 0.1}     # the pull's widths, by parameter
LINES = {'gauss': (False, True, False, True), 'tail held': (True, True, False, True),
         'tail free': (True, False, False, True), 'step held': (False, True, True, True),
         'tail+step held': (True, True, True, True), 'tail+step free': (True, False, True, False)}


def pairs(axes=AXES, seed=1, tries=60):
    """A greedy all-pairs cover of ``axes``: rows (dicts) in which every pair of values of two axes appears."""
    names = list(axes)
    todo = {(a, va, b, vb) for a, b in itertools.combinations(range(len(names)), 2)
            for va in range(len(axes[names[a]])) for vb in range(len(axes[names[b]]))}
    rng = random.Random(seed)
    rows = []
    while todo:
        best, gain = None, -1
        for t in range(tries):
            a, va, b, vb = min(todo) if t == 0 else rng.choice(sorted(todo))
            row = [None] * len(names)
            row[a], row[b] = va, vb
            order = [i for i in range(len(names)) if row[i] is None]
            rng.shuffle(order)
            for i in order:
                def score(v):
                    return sum((min(i, j), v if i < j else row[j], max(i, j), row[j] if i < j else v) in todo
                               for j in range(len(names)) if row[j] is not None)
                row[i] = max(range(len(axes[names[i]])), key=lambda v: (score(v), rng.random()))
            g = sum((x, row[x], y, row[y]) in todo for x, y in itertools.combinations(range(len(names)), 2))
            if g > gain:
                best, gain = row, g
        rows.append(best)
        todo -= {(x, best[x], y, best[y]) for x, y in itertools.combinations(range(len(names)), 2)}
    return [{n: axes[n][v] for n, v in zip(names, r)} for r in rows]


@functools.lru_cache(maxsize=1)
def _scan():
    return TS.edge_scan()


def _preset(c):
    p = copy.deepcopy(P.built_in('gauss'))
    tail_on, tail_held, step_on, step_held = LINES[c['line']]
    fam_mode, _, ratios = c['family'].partition('/')
    for path, value in (('fit.model', c['model']), ('fit.main', c['main']), ('sum.shape', c['core']),
                        ('line.tail.on', tail_on), ('line.tail.held', tail_held), ('line.step.on', step_on),
                        ('line.step.held', step_held),
                        ('sum.width', 'auto' if c['width'] == 'fixed' else c['width']),
                        ('sum.fixed_fwhm_kev', 0.165 if c['width'] == 'fixed' else 0.0),
                        ('sum.n_peaks', c['peaks']), ('family.mode', fam_mode), ('family.ratios', ratios or 'table'),
                        ('sum.escape', c['escape']), ('statistics.weights', c['weights']),
                        ('background.source', c['bg source']), ('background.terms', list(c['bg terms'])),
                        ('background.scatter.on', c['scatter'] != 'none'),
                        ('background.scatter.elastic', c['scatter'] != 'none'),
                        ('background.scatter.compton', c['scatter'] != 'none'),
                        ('background.scatter.rate_blur', c['scatter'] == 'model_rate'),
                        ('statistics.fallback', c['fallback']), ('statistics.limits', c['limits'])):
        P.set_path(p, path, value)
    return p


def fit_one(c):
    """The combination ``c`` (a dict of ``AXES``' values) through the one entry's two halves."""
    sp, tot, beams, _truth, shapes = _scan()
    k = int(np.argmax(beams > TS.EDGE)) + 1                 # a point above the edge, for one spectrum
    if c['data'] == '3 elements':
        data, els, b, sh = tot, sp, beams, shapes
    elif c['data'] == '1 element':
        data, els, b, sh = sp[0], [sp[0]], beams, shapes[:2]
    else:
        data, els, b, sh = [tot[k]], None, beams[k:k + 1], shapes[:1]
    n_el = 0 if els is None else len(els)
    rates = np.full((max(n_el, 1), len(data)), 1.5e5)
    fo = peaks.FitOptions(n_peaks=1, x_range=(TS.LINE - 0.4, TS.LINE + 0.4), centres=(TS.LINE,))
    p = _preset(c)
    po = M.options_of(p, fo, beam_kev=b, edge_kev=TS.EDGE, rates=rates, scatter_shapes=sh)
    pull = {n: PULLS[n] for n in E._pars_of(po.elements.shape, po.elements.core)} if c['shape_pull'] == 'on' else {}
    eo = replace(po.elements, centre=c['centre'], line_test=c['line_test'], fallback=c['fallback'],
                 limits=c['limits'], shape_pull=pull or None)     # on: a pull on each parameter the line has
    both = M.fit_sum(data, po, elements=els, elements_options=eo, beam_kev=b)
    return M.fit_rest(both, po, els, data, elements_options=eo), n_el


def _finite(pk):
    return np.isfinite(pk.area) and np.isfinite(pk.area_err) and pk.area_err > 0


def check(c):
    r, n_el = fit_one(c)
    assert r['main'] in ('sum', 'combined') and (r['main'] == 'sum' or n_el >= 2)
    bad = [k for k, q in enumerate(r['each']) if q is None or not _finite(q.peaks[r['j']])]
    assert not bad, 'the Sum: no finite number or error at points %s (%s)' % (bad, c)
    fe = r['elements']
    if fe is not None:
        for e, rs in enumerate(fe.each):
            bad = [k for k, q in enumerate(rs) if q is not None and not _finite(q.peaks[0])]
            assert not bad, 'element %d: no finite number or error at points %s (%s)' % (e, bad, c)
        if n_el:
            bad = [k for k, cm in enumerate(fe.combined)
                   if not (np.isfinite(cm['area']) and np.isfinite(cm['area_err']) and cm['area_err'] > 0)]
            assert not bad, 'Combined: no finite number or error at points %s (%s)' % (bad, c)


ROWS = pairs()


def test_the_rows_cover_every_pair_of_values():
    names = list(AXES)
    for a, b in itertools.combinations(names, 2):
        seen = {(r[a], r[b]) for r in ROWS}
        assert seen == set(itertools.product(AXES[a], AXES[b])), (a, b)
    assert len(ROWS) < 60


@pytest.mark.parametrize('i', range(len(ROWS)))
def test_every_pair_of_options_fits_with_a_finite_error_everywhere(i):
    check(ROWS[i])


BASE = dict(data='3 elements', model='per-element', shape_pull='off', peaks=1, family='none', escape='strip',
            weights='poisson', main='sum', **{'bg source': 'own', 'bg terms': ('constant', 'slope'),
                                              'scatter': 'model', 'fallback': True, 'limits': True})
PRODUCT = list(itertools.product(AXES['core'], AXES['line'], AXES['width'], AXES['centre'], AXES['line_test']))


@pytest.mark.slow
@pytest.mark.parametrize('core,line,width,centre,line_test', PRODUCT)
def test_the_product_of_shape_width_centre_and_line_test_fits_everywhere(core, line, width, centre, line_test):
    check(dict(BASE, core=core, line=line, width=width, centre=centre, line_test=line_test))
