"""The measured blank a template fit and Sherpa's W statistic are given (fitbench phase 4; the plan's "What a
measured blank is here").

    template_for(cond, bench_context=None) -> (energy, counts) | None
    template_reason(cond, bench_context=None) -> None | str       why there is no template
    template_parts(cond, bench_context=None) -> (energy, raw, scale, noisy) | None

A background spectrum measured apart from the data, never the truth and never the very blank the line was added
to:

- **synthetic bench** (``xrf_shootout``'s conditions and XFNTR series): an independent Poisson draw of the
  condition's excitation scatter alone (its elastic, Compton, continuum and their escapes; no fluorescence line of
  any element), with the same exposure as one spectrum of the data. Its seed: the data's draws of condition
  ``ci``, replicate ``rep`` are ``default_rng([SEED, ci, rep])`` (``xrf_shootout.run_block``; the XFNTR series
  ``[20261126, ci, rep]``, ``run_series``); the template's is ``default_rng([SEED, TEMPLATE_OFFSET + ci, 0])``,
  the condition index shifted by ``TEMPLATE_OFFSET`` (1 000 000, far past any design), so it is never one of the
  data's draws. One template per condition: every replicate of a condition is fitted with the same blank, as a
  user measures one blank and uses it for every spectrum. For an XFNTR series the scatter changes from point to
  point, so the template has one row per point (``counts`` is 2-D, shape (points, channels)), each the scatter of
  that point; elsewhere ``counts`` is 1-D.
- **real-blanks bench** (``xrf_blanks``' conditions; ``cond.factor`` is the blank's id): another clean blank
  measured at the same beam energy, the partner in ``PARTNER`` (E6.1-a for E6.1-b, and so on), whole (not
  thinned), scaled by the ratio of the two blanks' exposures. The blanks carry no monitor count, so their live
  times stand in for it (``live_time_s`` in each file's header); the fits refit the scale anyway. Where the
  partner is not in the folder, another clean blank of the same beam energy and readout is used; where the beam
  energy has only one blank, there is no template: ``None``, and ``template_reason`` says why. The blanks with
  traces of Cu or Zn (E10-d, E10-i, E10-j; ``xrf_blanks.CLEAN``) are never a template.
- **the clean twin** (``xrf_shootout.calibrate``: no scatter, a flat 1 count per channel, noise-free) on either
  bench: its blank is that flat count, noise-free as the twin is.

**bench_context**: ``None`` (what a tuned function, which receives only ``cond``, passes) works it out from
``cond``: the real-blanks bench when ``cond.factor`` names a blank in the committed folder, else the synthetic
bench, the condition's index found by matching ``cond`` against ``xrf_shootout.conditions()`` and
``series_conditions()``, the seed ``xrf_shootout.SEED`` (which ``xrf_tune`` sets, in the environment too, for
each stage). Or a dict overriding any of: ``bench`` ('synthetic' or 'blanks'); ``seed`` and ``index`` (synthetic:
the seed and the condition's index, for a condition not in the design); ``folder`` (blanks: the blank files,
default ``xrf_blanks.BLANKS``) and ``blanks`` (the ids allowed as templates, default ``xrf_blanks.CLEAN``);
``exact`` (synthetic: True gives the expected scatter, no draw; for tests only); ``exposure`` (synthetic: the
blank drawn with that many times one spectrum's exposure, same seed stream, then scaled down by it; on the blanks
anything but 1 gives no template, "no longer blank measured", since summing the same blank is not a longer one).

``template_parts`` gives the same template as raw counts and a scale, for a fit that propagates the blank's own
counting noise.

Run from the repository root (the blanks' folder is relative to it).
"""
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


def _xb():
    import xrf_blanks as xb      # imported late: it is the blanks bench's, and loads its tables
    return xb


def _ctx(bench_context):
    return dict(bench_context or {})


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


def template_reason(cond, bench_context=None):
    """None when there is a template, else why there is none (a sentence)."""
    bench = bench_of(cond, bench_context)
    c = _ctx(bench_context)
    if bench == 'blanks':
        why = blank_partner(cond, bench_context)[1]
        if why is None and _exposure(c) != 1.0:
            why = ('no template: no longer blank measured (an exposure of %g x the data\'s was asked for; summing '
                   'the same blank again would not be a longer exposure)' % _exposure(c))
        return why
    if bench == 'synthetic':
        if 'index' not in c and _find(cond) is None:
            return ('no template: the condition is not one of the shootout\'s, so its template seed is unknown '
                    '(give bench_context["index"])')
        if not _exposure(c) > 0:
            return 'no template: the exposure must be positive (%r asked for)' % c.get('exposure')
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


def template_parts(cond, bench_context=None):
    """(energy, raw counts, scale, noisy) or None: the template is ``raw * scale``; ``raw`` are the counts as
    measured (Poisson, variance ``raw``) when ``noisy``, else noise-free (the twin, ``exact``). On the blanks
    ``scale`` is the live-time ratio; on the synthetic bench it is 1 / exposure. Cached; do not modify."""
    if template_reason(cond, bench_context) is not None:
        return None
    c = _ctx(bench_context)
    bench = bench_of(cond, bench_context)
    if bench == 'twin':
        s = _scatter(cond)
        return s.energy, s.expected, 1.0, False
    if bench == 'blanks':
        xb = _xb()
        folder = c.get('folder', xb.BLANKS)
        bid = blank_partner(cond, bench_context)[0]
        own, tb = _blank(folder, cond.factor), _blank(folder, bid)
        scale = float(own['header']['live_time_s']) / float(tb['header']['live_time_s'])
        return tb['energy'], tb['counts'], scale, True
    found = _find(cond)
    kind, ci, sc = found if found else ('cond', None, None)
    if 'index' in c:
        ci = int(c['index'])
    seed = int(c.get('seed', SERIES_SEED if kind == 'series' else xs.SEED))
    exact = bool(c.get('exact', False))
    exp = _exposure(c)
    key = (kind, seed, ci, exact, exp, zlib.crc32(repr(cond).encode()))
    if key not in _CACHE:
        if kind == 'series':
            e, mu = _series_scatter(sc)
        else:
            s = _scatter(cond)
            e, mu = s.energy, s.expected
        if exact:
            _CACHE[key] = (e, mu.copy(), 1.0, False)
        else:
            rng = np.random.default_rng([seed, TEMPLATE_OFFSET + ci, 0])
            _CACHE[key] = (e, rng.poisson(mu * exp).astype(float), 1.0 / exp, True)
    return _CACHE[key]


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
    if bench == 'twin':
        return 'the clean twin: a flat 1 count per channel, noise-free'
    if bench == 'blanks':
        return 'blank %s, scaled by the live times' % blank_partner(cond, bench_context)[0]
    c = _ctx(bench_context)
    found = _find(cond)
    ci = int(c['index']) if 'index' in c else found[1]
    return 'an independent draw of the excitation scatter, seed stream index %d + %d' % (ci, TEMPLATE_OFFSET)

