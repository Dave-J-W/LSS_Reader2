"""The measured blank a template fit and Sherpa's W statistic are given (fitbench phase 4; the plan's "What a
measured blank is here").

    template_for(cond, bench_context=None) -> (energy, counts) | None
    template_reason(cond, bench_context=None) -> None | str       why there is no template
    template_parts(cond, bench_context=None) -> (energy, raw, scale, noisy) | None
    stated_ratio(cond, bench_context=None) -> float | None        the data's exposure over the blank's, if stated
    replicate(rep)                                                a context: the replicate being fitted

A background spectrum measured apart from the data, never the truth and never the very blank the line was added
to:

- **synthetic bench** (``xrf_shootout``'s conditions and XFNTR series): an independent Poisson draw of the
  condition's excitation scatter alone (its elastic, Compton, continuum and their escapes; no fluorescence line of
  any element), with the same exposure as one spectrum of the data. Its seed: the data's draws of condition
  ``ci``, replicate ``rep`` are ``default_rng([SEED, ci, rep])`` (``xrf_shootout.run_block``; the XFNTR series
  ``[20261126, ci, rep]``, ``run_series``); the template's is ``default_rng([SEED, TEMPLATE_OFFSET + ci, rep])``,
  the condition index shifted by ``TEMPLATE_OFFSET`` (1 000 000, far past any design), so it is never one of the
  data's draws. **One blank per replicate series**: each series of a condition is fitted with its own blank, as
  each measurement has its own, so the bench's bias over replicates averages over the blank's noise too (one blank
  shared by every replicate would put the whole bias on one draw). The tuned functions are told only ``cond``:
  ``xrf_tune`` wraps the shootout's ``run_block`` and ``run_series`` so that each replicate is fitted inside
  ``replicate(rep)``, which is how the blank knows it. A call outside any replicate (a test, the clean twin's
  calibration) gets replicate 0's blank. For an XFNTR series the scatter changes from point to point, so the
  template has one row per point (``counts`` is 2-D, shape (points, channels)), each the scatter of that point;
  elsewhere ``counts`` is 1-D.
- **real-blanks bench** (``xrf_blanks``' conditions; ``cond.factor`` is the blank's id): another clean blank
  measured at the same beam energy, the partner in ``PARTNER`` (E6.1-a for E6.1-b, and so on), **thinned to the
  data's exposure**. The data are the own blank thinned by p (``cond.thinning``, which ``xrf_blanks`` states: the
  data's exposure as a fraction of their blank's); the partner is thinned by q = p x (own live time / partner's
  live time), a binomial draw on the template's own seed stream (``[xrf_blanks.SEED, TEMPLATE_OFFSET, CRC-32 of
  the blank, line and p, rep]``), so the template has the data's exposure, as on the synthetic bench. The blanks
  carry no monitor count, so their live times stand in for it (``live_time_s`` in each file's header). The same
  exposure is not the same scatter: in the line's box the thinned partner holds 0.81-1.18 x the data's background
  at 9.2 and 6.1 keV, but the 10 keV pair differ (E10-f's box 1.87 x E10-k's at the same live time; measured
  2026-11-30), so a fit that trusts the exposure ratio rather than fitting the blank's scale is off there. Each
  replicate gets its own thinning, but the partner is one measurement: thinnings of it share a fraction q of their
  counts, so part of the partner's own noise is common to every replicate of a blank and the replicates' spread
  does not hold it; no reported error adds it by default (the defaults must reproduce recorded values; the
  template fit's ``terr=1`` adds the thinned template's own counting noise). Where the data's thinning is not
  stated (a condition made elsewhere), the partner is taken whole, scaled by the live times, and the exposure
  ratio is not stated (``stated_ratio`` None). Where the partner is not in the folder, another clean blank of the
  same beam energy and readout is used; where the beam energy has only one blank, there is no template: ``None``,
  and ``template_reason`` says why. The blanks with traces of Cu or Zn (E10-d, E10-i, E10-j;
  ``xrf_blanks.CLEAN``) are never a template.
- **the clean twin** (``xrf_shootout.calibrate``: no scatter, a flat 1 count per channel, noise-free) on either
  bench: its blank is that flat count, noise-free as the twin is.

**bench_context**: ``None`` (what a tuned function, which receives only ``cond``, passes) works it out from
``cond``: the real-blanks bench when ``cond.factor`` names a blank in the committed folder, else the synthetic
bench, the condition's index found by matching ``cond`` against ``xrf_shootout.conditions()`` and
``series_conditions()``, the seed ``xrf_shootout.SEED`` (which ``xrf_tune`` sets, in the environment too, for
each stage). Or a dict overriding any of: ``bench`` ('synthetic' or 'blanks'); ``seed`` and ``index`` (synthetic:
the seed and the condition's index, for a condition not in the design); ``rep`` (the replicate, instead of
``replicate``'s); ``folder`` (blanks: the blank files, default ``xrf_blanks.BLANKS``) and ``blanks`` (the ids
allowed as templates, default ``xrf_blanks.CLEAN``); ``exact`` (synthetic: True gives the expected scatter, no
draw; for tests only); ``exposure`` (a whole number n of the data's exposures: on the synthetic bench the sum of
n unit blanks drawn in turn on the replicate's stream, the first of them the default blank; on the real blanks
the partner thinned by n x q, the default thinning plus a further binomial draw of the counts it left, where
1 <= n and n x q <= 1, else no template; either way scaled down by n).

``template_parts`` gives the same template as raw counts and a scale, for a fit that propagates the blank's own
counting noise, and Sherpa's W statistic (which takes the blank's counts and the exposure ratio).

Run from the repository root (the blanks' folder is relative to it).
"""
import contextlib
import os
import sys
import zlib

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xrf_shootout as xs        # noqa: E402
from synthetic import mca_more as mm   # noqa: E402

TEMPLATE_OFFSET = 1000000
SERIES_SEED = 20261126           # xrf_shootout.run_series' seed
# the blanks' pairs: each clean blank's template is its partner, at the same beam energy and readout
PARTNER = {'E10-k': 'E10-f', 'E10-f': 'E10-k',
           'E9.2-a': 'E9.2-b', 'E9.2-b': 'E9.2-a', 'E9.2-c': 'E9.2-d', 'E9.2-d': 'E9.2-c',
           'E6.1-a': 'E6.1-b', 'E6.1-b': 'E6.1-a', 'E6.1-c': 'E6.1-d', 'E6.1-d': 'E6.1-c'}

_CACHE = {}
_BLANKS = {}
_DESIGN = []
_REP = [None]                    # the replicate being fitted (``replicate``); None: outside any


@contextlib.contextmanager
def replicate(rep):
    """Inside it, the template is replicate ``rep``'s (``xrf_tune`` wraps each replicate of the benches in it)."""
    prev = _REP[0]
    _REP[0] = None if rep is None else int(rep)
    try:
        yield
    finally:
        _REP[0] = prev


def _xb():
    import xrf_blanks as xb      # imported late: it is the blanks bench's, and loads its tables
    return xb


def _ctx(bench_context):
    return dict(bench_context or {})


def _rep(c):
    """The replicate: the context's ``rep``, else ``replicate``'s, else 0."""
    if 'rep' in c:
        return int(c['rep'])
    return 0 if _REP[0] is None else _REP[0]


def _is_twin(cond):
    return cond == cond.twin()


def _blank(folder, bid):
    key = (folder, bid)
    if key not in _BLANKS:
        path = os.path.join(folder, bid + '.csv')
        _BLANKS[key] = _xb().load_blank(path) if os.path.isfile(path) else None
    return _BLANKS[key]


def bench_of(cond, bench_context=None):
    """'twin', 'blanks' or 'synthetic'."""
    if _is_twin(cond):
        return 'twin'
    c = _ctx(bench_context)
    if 'bench' in c:
        return c['bench']
    folder = c.get('folder', _xb().BLANKS)
    return 'blanks' if isinstance(cond.factor, str) and _blank(folder, cond.factor) is not None else 'synthetic'


def _design():
    """[(kind, name, cond, series_cond)] of the shootout's full design, in its order (the seeds' order)."""
    if not _DESIGN:
        _DESIGN.extend(('cond', n, c, None) for n, c in xs.conditions().items())
        _DESIGN.extend(('series', n, s.cond, s) for n, s in xs.series_conditions().items())
    return _DESIGN


def _find(cond):
    """(kind, index, series_cond) of ``cond`` in the design, or None. XFNTR series that share one condition
    (xfntr_smooth and xfntr_smooth_weak: the same scatter, only the line differs) give the first."""
    ci = {'cond': 0, 'series': 0}
    for kind, name, c, sc in _design():
        if c == cond:
            return kind, ci[kind], sc
        ci[kind] += 1
    return None


def blank_partner(cond, bench_context=None):
    """(the template blank's id, None) or (None, why)."""
    xb = _xb()
    c = _ctx(bench_context)
    folder = c.get('folder', xb.BLANKS)
    allowed = tuple(c.get('blanks', xb.CLEAN))
    own = _blank(folder, cond.factor)
    if own is None:
        return None, 'blank %s is not in the blanks folder' % cond.factor
    want = PARTNER.get(cond.factor)
    if want in allowed and want != cond.factor and _blank(folder, want) is not None:
        return want, None
    for bid in allowed:
        if bid == cond.factor:
            continue
        b = _blank(folder, bid)
        if b is not None and b['beam'] == own['beam'] and b['readout'] == own['readout']:
            return bid, None
    return None, ('no template: blank %s is the only clean blank at %g keV (readout %s), so there is no other '
                  'blank measured apart from the data' % (cond.factor, own['beam'], own['readout']))


def _exposure(c):
    return float(c.get('exposure', 1.0))


def _live_ratio(cond, bench_context):
    """The own blank's live time over the partner's, and the partner's id."""
    c = _ctx(bench_context)
    folder = c.get('folder', _xb().BLANKS)
    bid = blank_partner(cond, bench_context)[0]
    own, tb = _blank(folder, cond.factor), _blank(folder, bid)
    return float(own['header']['live_time_s']) / float(tb['header']['live_time_s']), bid


def _thinning(cond):
    """The data's stated thinning p (the real-blanks bench), or None."""
    return None if cond.thinning is None else float(cond.thinning)


def template_reason(cond, bench_context=None):
    """None when there is a template, else why there is none (a sentence)."""
    bench = bench_of(cond, bench_context)
    c = _ctx(bench_context)
    exp = _exposure(c)
    if bench == 'blanks':
        why = blank_partner(cond, bench_context)[1]
        if why is not None:
            return why
        p = _thinning(cond)
        if p is None:
            if exp != 1.0:
                return ('no template: the data\'s exposure is not stated, so no blank of %g x that exposure can '
                        'be made' % exp)
            return None
        if not exp >= 1.0:
            return ('no template: the exposure must be at least 1 of the data\'s (%r asked for: the longer blank '
                    'is the partner thinned less, and a thinning cannot give back counts it left out)'
                    % c.get('exposure'))
        lt, bid = _live_ratio(cond, bench_context)
        q = exp * p * lt
        if q > 1.0:
            return ('no template: blank %s holds too few counts for a blank of %g x the data\'s exposure (it would '
                    'need thinning by %.3f, more than 1)' % (bid, exp, q))
        return None
    if bench == 'synthetic':
        if 'index' not in c and _find(cond) is None:
            return ('no template: the condition is not one of the shootout\'s, so its template seed is unknown '
                    '(give bench_context["index"])')
        if not (exp >= 1.0 and exp == int(exp)):
            return ('no template: the exposure must be a whole number of spectra, at least 1 (%r asked for: the '
                    'longer blank is that many unit blanks summed)' % c.get('exposure'))
    return None


def _scatter(cond, elastic=None):
    """The expected excitation scatter alone of ``cond`` (no fluorescence line), on its channels."""
    return mm.spectrum({}, cond.elastic if elastic is None else elastic, cond.beam, cond.detector, cond.background,
                       cond.slope, calib=cond.calib, channels=cond.channels, offset=cond.offset, gain=cond.gain,
                       compton=cond.compton)


def _series_scatter(sc):
    """The expected scatter of each point of an XFNTR series (``xrf_shootout.SeriesCond.spectra`` without its
    lines): (energy, 2-D expected counts)."""
    qz = np.asarray(sc.qz)
    bulk = xs.xfntr.yield_curve(qz, xs.xfntr.Sample(0.0, 1.0, sc.sample.escape))
    n_el = sc.elastic * bulk / bulk.max() + sc.floor
    c = sc.cond
    rows = [mm.spectrum({}, b, c.beam, c.detector, c.background, c.slope, offset=c.offset, gain=c.gain,
                        compton=c.compton) for b in n_el]
    return rows[0].energy, np.array([r.expected for r in rows])


def _blanks_parts(cond, bench_context, c):
    """The real-blanks bench's (energy, raw, scale, noisy): the partner thinned to ``exposure`` x the data's (see
    the module's docstring), or whole and scaled by the live times where the data's thinning is not stated."""
    xb = _xb()
    folder = c.get('folder', xb.BLANKS)
    lt, bid = _live_ratio(cond, bench_context)
    tb = _blank(folder, bid)
    p = _thinning(cond)
    if p is None:
        return tb['energy'], tb['counts'], lt, True
    exp = _exposure(c)
    rep = _rep(c)
    tag = zlib.crc32(('%s|%s|%s|%r' % (cond.factor, bid, cond.target, p)).encode())
    key = ('blanks', folder, bid, tag, xb.SEED, rep, exp)
    if key not in _CACHE:
        q1 = p * lt
        n = tb['counts'].astype(np.int64)
        rng = np.random.default_rng([xb.SEED, TEMPLATE_OFFSET, tag, rep])
        y = rng.binomial(n, q1)
        if exp != 1.0:                   # nested: the default thinning, then a share of the counts it left
            y = y + rng.binomial(n - y, (exp * q1 - q1) / (1.0 - q1))
        _CACHE[key] = (tb['energy'], y.astype(float), 1.0 / exp, True)
    return _CACHE[key]


def template_parts(cond, bench_context=None):
    """(energy, raw counts, scale, noisy) or None: the template is ``raw * scale``; ``raw`` are the counts as
    measured (Poisson, variance ``raw``) when ``noisy``, else noise-free (the twin, ``exact``). ``scale`` is 1 /
    exposure (on the blanks without a stated thinning, the live-time ratio). Cached; do not modify."""
    if template_reason(cond, bench_context) is not None:
        return None
    c = _ctx(bench_context)
    bench = bench_of(cond, bench_context)
    if bench == 'twin':
        s = _scatter(cond)
        return s.energy, s.expected, 1.0, False
    if bench == 'blanks':
        return _blanks_parts(cond, bench_context, c)
    found = _find(cond)
    kind, ci, sc = found if found else ('cond', None, None)
    if 'index' in c:
        ci = int(c['index'])
    seed = int(c.get('seed', SERIES_SEED if kind == 'series' else xs.SEED))
    exact = bool(c.get('exact', False))
    exp = _exposure(c)
    rep = _rep(c)
    key = (kind, seed, ci, rep, exact, exp, zlib.crc32(repr(cond).encode()))
    if key not in _CACHE:
        if kind == 'series':
            e, mu = _series_scatter(sc)
        else:
            s = _scatter(cond)
            e, mu = s.energy, s.expected
        if exact:
            _CACHE[key] = (e, mu.copy(), 1.0, False)
        else:
            rng = np.random.default_rng([seed, TEMPLATE_OFFSET + ci, rep])
            raw = rng.poisson(mu)                # the default blank, then the other unit blanks of a longer one
            for _ in range(int(exp) - 1):
                raw = raw + rng.poisson(mu)
            _CACHE[key] = (e, raw.astype(float), 1.0 / exp, True)
    return _CACHE[key]


def stated_ratio(cond, bench_context=None):
    """The data's exposure over the template's raw counts' exposure, where the design states it: 1 / exposure on
    the synthetic bench, the twin and the real blanks with a stated thinning; None on the blanks without one (a
    fit must then find the ratio itself), or where there is no template."""
    got = template_parts(cond, bench_context)
    if got is None:
        return None
    if bench_of(cond, bench_context) == 'blanks' and _thinning(cond) is None:
        return None
    return float(got[2])


def template_for(cond, bench_context=None):
    """The template: (energy keV per channel, counts per channel) or None (``template_reason`` says why).
    ``counts`` is 1-D, or 2-D (one row per point) for an XFNTR series. Cached per condition; do not modify."""
    got = template_parts(cond, bench_context)
    if got is None:
        return None
    e, raw, scale, noisy = got
    if scale == 1.0:
        return e, raw
    key = ('scaled', id(raw), scale)
    if key not in _CACHE or _CACHE[key][2] is not raw:
        _CACHE[key] = (e, raw * scale, raw)
    return _CACHE[key][:2]


def described(cond, bench_context=None):
    """One line: what the template of ``cond`` is."""
    why = template_reason(cond, bench_context)
    if why:
        return why
    bench = bench_of(cond, bench_context)
    c = _ctx(bench_context)
    if bench == 'twin':
        return 'the clean twin: a flat 1 count per channel, noise-free'
    if bench == 'blanks':
        lt, bid = _live_ratio(cond, bench_context)
        p = _thinning(cond)
        if p is None:
            return 'blank %s whole, scaled by the live times (the data\'s exposure is not stated)' % bid
        return ('blank %s thinned by %.4f to %g x the data\'s exposure, replicate %d'
                % (bid, _exposure(c) * p * lt, _exposure(c), _rep(c)))
    found = _find(cond)
    ci = int(c['index']) if 'index' in c else found[1]
    return ('an independent draw of the excitation scatter, seed stream index %d + %d, replicate %d'
            % (ci, TEMPLATE_OFFSET, _rep(c)))
