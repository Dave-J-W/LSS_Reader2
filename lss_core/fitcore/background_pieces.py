"""Each background piece of a fit, over a wide energy range (LSS_Reader2 #738, the MCA tab's Fit setup sub-tab; task
B3a of its plan, for gui man's Background plot, B3b).

The owner, 2026-12-17: "a 'background' plot ... that makes it apparent how the background options can model the
excitation scatter over a larger energy range". A fit's background is fitted in its window only; drawn over a range
from below the line to above the beam, its pieces show what they do outside it: the polynomial runs off, while the
held scatter follows the elastic and Compton peaks.

``pieces(fit, spectrum, point, element=None, lo_kev=None, hi_kev=None, beam_kev=None)`` takes
- the per-element fit's result (``elements.ElementsFit``: the sum at each point with ``element`` None, else that
  element's fit), or Fit lines' result (``fluorescence.fit_line_series``' dict: the sum fit of each spectrum);
- the point's spectrum (energy, value, sigma), as given to the fit, before any escape strip: the pieces are drawn on
  its channels, and the escape is taken from it.

It returns a dict:
- ``x_kev``: the spectrum's channels from ``lo_kev`` to ``hi_kev`` (default ``[min(line - 1, E0 - 2.4), E0 + 0.8]``
  keV, ``default_range``);
- ``window``: (low, high) keV, where the fit was made;
- ``scatter_windows``: {'shape': (E0 - 2.4, E0 + 0.6), 'sizing': (low, high)} where the scatter is held, else None;
- ``items``: one dict per piece, ``{'name', 'y', 'defined': (low, high), 'fitted_inside_window', 'in_fit'}``:
  - 'polynomial': the fitted background, drawn everywhere (outside the window it is the polynomial carried on);
  - 'elastic' and 'compton': the held scatter's parts, each at its fitted size, where the scatter was drawn;
  - 'family:<keV>': a line of the family fitted at the window's edge (Fit lines' sum fit, #365);
  - 'escape': the Si escape the fit stripped before fitting (``in_fit`` False: it is added back here), or, where the
    per-element fit fitted it (#739 step 5), its fitted term at this point (``in_fit`` True);
  each ``y`` is NaN outside ``defined``;
- ``total``: the pieces in the fit's model added (``in_fit``), NaN where none is defined;
- ``words``: what is not drawn, and why (e.g. "the scatter is not held at this point").

Inside the window the pieces in the fit's model add up to the fit's background (``background_at``, the held
scatter and a fitted escape), to rounding. The held scatter is drawn again from its shape, its shift and its sizes, as
``scatter.held_scatter`` drew it, over the range it was drawn on; where it cannot be (the sum's held scatter made of
its elements'), the fit's own, inside the window, is given instead and the words say so.
"""
import numpy as np

from . import scatter as scatter_model
from .fluorescence import escape_mode, escape_template, strip_escape

SHAPE_WINDOW = (2.4, 0.6)      # keV below and above E0: the scatter's shape window (scatter.fit_scatter_shape)
BELOW_LINE, BELOW_BEAM, ABOVE_BEAM = 1.0, 2.4, 0.8    # the default range's margins, keV


def default_range(line_kev, beam_kev):
    """``[min(line - 1, E0 - 2.4), E0 + 0.8]`` keV; without a beam energy, the line +- 1 keV."""
    if beam_kev is None or not np.isfinite(beam_kev):
        return line_kev - BELOW_LINE, line_kev + BELOW_LINE
    return min(line_kev - BELOW_LINE, beam_kev - BELOW_BEAM), beam_kev + ABOVE_BEAM


def _item(name, x, y, defined, inside, in_fit):
    y = np.array(y, float, copy=True)
    lo, hi = defined
    y[(x < lo) | (x > hi)] = np.nan
    return dict(name=name, y=y, defined=(float(lo), float(hi)), fitted_inside_window=bool(inside), in_fit=bool(in_fit))


def _escape(spec, scale):
    """The escape ``strip_escape`` takes off the spectrum (its value less the stripped one), defined where the
    spectrum reaches 1.740 keV above."""
    d = np.asarray(spec, float)
    y = d[:, 1] - strip_escape(d, scale)[:, 1]
    hi = float(np.max(d[:, 0])) - scatter_model.SI_KA_KEV
    return y, (float(np.min(d[:, 0])), hi)


def _held_parts(r, info, shape, opt, x_full, k):
    """(elastic, compton) on ``x_full``, each at its fitted size in the spectrum's units, as held_scatter drew them;
    None where the record lacks what it needs."""
    if not info or info.get('drawn') in (None, ()) or 'elastic' not in info or shape is None:
        return None
    e0 = float(info['beam_kev'])
    lo, hi = e0 - info['drawn'][0], info['drawn'][1] - e0
    s0 = shape.shift
    fe, fc = scatter_model.scatter_parts(x_full, e0, shape, s0, lo, hi)
    if info.get('blurred') and info.get('added_mcps') is not None and opt.rate_law is not None:
        step = float(np.median(np.abs(np.diff(x_full))))
        kern = opt.rate_law.kernel(float(info['added_mcps']), step=step)
        fe, fc = np.convolve(fe, kern, 'same'), np.convolve(fc, kern, 'same')
    d = float(info['shift_kev']) - s0
    if d:
        fe, fc = scatter_model._regrid(fe, x_full, x_full, d), scatter_model._regrid(fc, x_full, x_full, d)
    return fe * float(info['elastic']) * k, fc * float(info['compton']) * k


def _elements(fit, spec, point, element, lo_kev, hi_kev):
    words = []
    r = fit.total[point] if element is None else fit.each[element][point]
    src = 0 if element is None else element + 1
    opt = fit.options
    x_full = np.asarray(spec, float)[:, 0]
    info = getattr(r, 'scatter', None) or {}
    beams = None if opt.beam_kev is None else np.broadcast_to(np.asarray(opt.beam_kev, float), (len(fit.total),))
    e0 = float(beams[point]) if beams is not None else None
    line = float(r.peaks[0].centre) if r is not None and r.peaks else float(np.mean(fit.window))
    lo, hi = default_range(line, e0)
    lo, hi = (lo if lo_kev is None else float(lo_kev)), (hi if hi_kev is None else float(hi_kev))
    sel = (x_full >= lo) & (x_full <= hi)
    x = x_full[sel]
    out = dict(x_kev=x, window=tuple(float(v) for v in fit.window), scatter_windows=None, items=[], words=words)
    if r is None:
        words.append('no fit at this point' + ('' if element is None else ' for element %d' % (element + 1)))
        out['total'] = np.full(len(x), np.nan)
        return out
    out['items'].append(_item('polynomial', x, r.background_at(x), (x[0], x[-1]) if len(x) else (lo, hi), True, True))
    held = getattr(r, 'held', ())
    if held:
        scale = fit.scale.get('total' if element is None else 'each')
        k = float(scale[point] if element is None else scale[element][point]) if scale else 1.0
        shapes = (fit.scatter or {}).get('shapes') or []
        shape = shapes[src] if src < len(shapes) else None
        parts = _held_parts(r, info, shape, opt, x_full, k)
        held_names = tuple(info.get('parts') or ('elastic', 'compton'))
        if parts is not None:
            drawn = info['drawn']
            for name, y in zip(('elastic', 'compton'), parts):
                if name in held_names:
                    out['items'].append(_item(name, x, y[sel], drawn, True, True))
                else:
                    words.append('the scatter: %s sized, not held' % name)
            out['scatter_windows'] = dict(shape=(e0 - SHAPE_WINDOW[0], e0 + SHAPE_WINDOW[1]),
                                          sizing=tuple(info.get('window') or ()))
            if info.get('blurred') and info.get('added_mcps') is None:
                words.append('the scatter: blurred by the count rate, drawn without the blur')
        else:
            hx, hy = held
            y = np.interp(x, hx, hy, left=np.nan, right=np.nan)
            out['items'].append(_item('scatter (held)', x, y, (float(hx[0]), float(hx[-1])), True, True))
            words.append("the scatter: drawn inside the window only (%s)" % (
                "the sum's held scatter is its elements', added" if element is None and 'drawn' not in info
                else 'its record lacks the shape or the range it was drawn on'))
    else:
        why = [w for w in info.get('words', ()) if w.startswith('scatter')]
        words.append('the scatter is not held at this point' + (' (%s)' % why[0] if why else ''))
    esc = getattr(r, 'escape', None) or {}
    if esc:                                              # #739 step 5: the escape fitted, a term of the fit's model
        d = np.asarray(spec, float)
        y = float(esc['size']) * escape_template(d, float(esc['shift']))
        defined = (float(np.min(d[:, 0])), float(np.max(d[:, 0])) - scatter_model.SI_KA_KEV)
        out['items'].append(_item('escape', x, y[sel], defined, True, True))
    elif escape_mode(opt.strip_escapes) != 'none':
        y, defined = _escape(spec, opt.escape_scale)
        out['items'].append(_item('escape', x, y[sel], defined, False, False))
    out['total'] = _total(out['items'], len(x))
    return out


def _sum_fit(fit, spec, point, lo_kev, hi_kev, beam_kev):
    words = []
    r = fit['each'][point] if point < len(fit['each']) else None
    x_full = np.asarray(spec, float)[:, 0]
    j = fit.get('j')
    o = fit.get('options')
    window = tuple(float(v) for v in (o.x_range if o is not None and o.x_range else (x_full[0], x_full[-1])))
    line = float(r.peaks[j].centre) if r is not None and j is not None and r.ok and j < len(r.peaks) else \
        float(np.mean(window))
    e0 = None
    if beam_kev is not None:
        b = np.asarray(beam_kev, float).ravel()
        e0 = float(b[point] if len(b) > 1 else b[0])
    lo, hi = default_range(line, e0)
    lo, hi = (lo if lo_kev is None else float(lo_kev)), (hi if hi_kev is None else float(hi_kev))
    sel = (x_full >= lo) & (x_full <= hi)
    x = x_full[sel]
    out = dict(x_kev=x, window=window, scatter_windows=None, items=[], words=words)
    if r is None or not r.ok:
        words.append('no fit at this point')
        out['total'] = np.full(len(x), np.nan)
        return out
    out['items'].append(_item('polynomial', x, r.background_at(x), (x[0], x[-1]) if len(x) else (lo, hi), True, True))
    edges = [float(e) for e in (fit.get('edge_lines') or ())]
    for q, p in enumerate(r.peaks):
        if q == j:
            continue
        near = [e for e in edges if abs(e - p.centre) < 0.1]
        name = 'family:%.4g' % (near[0] if near else p.centre)
        y = p.height * _peak(x, p)
        out['items'].append(_item(name, x, y, (x[0], x[-1]) if len(x) else (lo, hi), True, True))
    words.append('the scatter is not held in the sum fit (its polynomial carries it)')
    mode = fit.get('escape_mode')
    used = bool((fit.get('escape') or {}).get('used'))
    if mode in ('strip', 'auto') and not (mode == 'auto' and used):
        y, defined = _escape(spec, fit.get('escape_scale', 1.0))
        out['items'].append(_item('escape', x, y[sel], defined, False, False))
    elif mode in ('fit', 'auto'):
        words.append('the escape: fitted in the window, not drawn here')
    out['total'] = _total(out['items'], len(x))
    return out


def _peak(x, p):
    from .peaks import _profile
    return _profile(x, p.centre, p.fwhm, p.eta, p.shape)


def _total(items, n):
    ys = [it['y'] for it in items if it['in_fit']]
    if not ys:
        return np.full(n, np.nan)
    a = np.array(ys)
    tot = np.nansum(a, axis=0)
    tot[np.all(np.isnan(a), axis=0)] = np.nan
    return tot


def pieces(fit, spectrum, point, element=None, lo_kev=None, hi_kev=None, beam_kev=None):
    """Each background piece of ``fit`` at ``point`` over a wide range (module docs). ``spectrum``: that point's
    spectrum (energy, value, sigma) as given to the fit, before any escape strip: the sum's for ``element`` None, else
    that element's. ``beam_kev``: the point's beam energy, for Fit lines' result (the per-element fit has its own)."""
    if isinstance(fit, dict):
        if element is not None:
            raise ValueError("Fit lines' result has no element fits: element must be None")
        return _sum_fit(fit, spectrum, point, lo_kev, hi_kev, beam_kev)
    return _elements(fit, spectrum, point, element, lo_kev, hi_kev)
