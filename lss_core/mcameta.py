"""The series the MCA tab's "Element checks" pages draw (#570, the owner's meta tabs), from a per-element result
(``mcaelements_store.ElementsData``). GUI-free; no fit is made here: every number is one the fits already gave.

``element_checks(d, rows)`` returns, per point (the result's points, in order):

- ``x``: the three x axes, ``frame``, ``q`` (Qz) and ``energy``;
- ``offset_ev``: per element, its fitted centre minus the sum's free centre (the fit code's ``centre_offset``), in eV;
- ``fwhm_ev``, ``chi2``: per element, its fitted FWHM (eV) and reduced chi2;
- ``sum_fwhm_ev``, ``sum_chi2``: the same two of the fit code's free fit of the sum;
- ``marked``: per element, True where the fit code's words for the point say a parameter sat at its bound or was pulled
  (words that begin 'at its bound' or 'pulled', e.g. 'at its bound: fwhm');
- ``words``: per element, the fit code's words per point (empty lists after a reopen: the workbook does not keep them);
- ``loss_elements``: (combined I - the sum's free I) / the sum's free dI: what fitting the elements one by one changes,
  in the sum's errors;
- ``loss_sum``: (the sum's free I - Fit lines' I) / Fit lines' dI, with Fit lines' I and dI the columns 3 and 4 of
  ``rows`` (the window's ``mcaIntData``); NaN when ``rows`` is None or not of the result's points;
- ``summing_cost``: the fit code's summing cost (one array, the same for every element);
- ``missing``: True when the kept centre, FWHM and chi2 are NaN everywhere (a result saved before they were kept):
  the pages then ask for Fit lines again.

A division by zero or by NaN gives NaN, silently.

The Compare presets pages, which replaced the Alternative fits (#636 §4), read lss_core/mcacompare.py.
"""
import numpy as np

from .mcaelements_store import _arr

MARK_WORDS = ('at its bound', 'pulled')   #: the beginnings of the fit code's words that mark a point


def _get(g, key, P):
    """``g[key]`` as a (P,) array (``mcaelements_store._arr``): NaN when absent or of another length."""
    return _arr(g.get(key) if g is not None else None, P)


def _total(d, name, P):
    """``d.<name>`` as a (P,) array, as ``_get``."""
    return _arr(getattr(d, name, None), P)


def _words(g, P):
    w = (g or {}).get('words') or []
    out = [list(x) if x is not None else [] for x in list(w)[:P]]
    return out + [[] for _ in range(P - len(out))]


def is_marked(words):
    """True when any of one point's ``words`` begins with a word of ``MARK_WORDS``."""
    return any(str(w).startswith(MARK_WORDS) for w in words or ())


def element_checks(d, rows=None):
    """The Element checks series of ``d`` (module docs); ``rows``: Fit lines' rows (``mcaIntData``) or None."""
    P = len(d.frame)
    out = dict(x=dict(frame=np.asarray(d.frame, float), q=np.asarray(d.q, float),
                      energy=np.asarray(d.energy, float)),
               offset_ev={}, fwhm_ev={}, chi2={}, marked={}, words={})
    with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
        cost = np.full(P, np.nan)
        kept_any = False
        for e in d.elements:
            g = d.each.get(e) or {}
            out['offset_ev'][e] = _get(g, 'centre_offset', P) * 1000.0
            out['fwhm_ev'][e] = _get(g, 'fwhm', P) * 1000.0
            out['chi2'][e] = _get(g, 'chi2_dof', P)
            words = _words(g, P)
            out['words'][e] = words
            out['marked'][e] = np.array([is_marked(w) for w in words], bool)
            kept_any = kept_any or any(np.isfinite(_get(g, k, P)).any() for k in ('centre', 'fwhm', 'chi2_dof'))
            c = _get(g, 'summing_cost', P)
            if not np.isfinite(cost).any() and np.isfinite(c).any():
                cost = c
        out['summing_cost'] = cost
        tc, tf, tx = (_total(d, n, P) for n in ('total_centre', 'total_fwhm', 'total_chi2'))
        kept_any = kept_any or any(np.isfinite(a).any() for a in (tc, tf, tx))
        out['sum_fwhm_ev'] = tf * 1000.0
        out['sum_chi2'] = tx
        tI, tdI = _total(d, 'total_I', P), _total(d, 'total_dI', P)
        out['loss_elements'] = (np.asarray(d.combined_I, float) - tI) / tdI
        loss_sum = np.full(P, np.nan)
        if rows is not None:
            r = np.asarray(rows, float)
            if r.ndim == 2 and len(r) == P and r.shape[1] > 4:
                loss_sum = (tI - r[:, 3]) / r[:, 4]
        out['loss_sum'] = loss_sum
    for k in ('loss_elements', 'loss_sum'):
        a = out[k]
        a[~np.isfinite(a)] = np.nan             # +-inf of a zero error: NaN, as the module says
    out['missing'] = not kept_any
    return out
