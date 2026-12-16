"""What the window keeps of a per-element MCA fit (#570, task 3), and how it is stored and exported. GUI-free.

``ElementsData`` is ``MainWindow.mcaElementsData``: per point (the window's Fit lines points, in their order) the frame
(the reader's 1-based spectrum number, as ``mcaIntData``'s first column), Qz and energy, the combined I and dI, and per
element a dict with I, dI (NaN where the element is absent or has no line), ``flag`` (0: a value; 1: none) and the
numbers the fit code's interface calls flags: ``centre_offset`` (keV), ``summing_cost`` and the fit code's ``words`` per point
(after a reopen ``summing_cost`` is NaN and the words none: the workbook keeps the columns of ``long_rows``), and the
element's fitted ``centre``, ``fwhm`` (keV) and ``chi2_dof`` (NaN where absent). ``total_centre``, ``total_fwhm`` and
``total_chi2`` are the same three of the fit code's free fit of the sum (``total_results``). ``method`` names the method
(the fit code's, ``lss_core.fitcore.elements``) and ``notes`` holds each element's notes of the fit. ``total_I`` and
``total_dI`` are the fit code's free fit of the sum, its area over the sum's channel width: the ratio's denominator, so
that the elements are divided by a sum fitted the same way (their shares add to about 1). The sum's own result
(Fit lines', ``mcaIntData``) is not here: it is unchanged by the per-element fits.

Workbook form (kind 'fluorescence elements'): ``long_rows`` gives one row per point and element in the columns
frame, Qz, energy, element, I, dI, flag, centre, fwhm, chi2_dof. The Data sheet holds numbers only, so the element
'combined' is the code 0 (its centre, fwhm and chi2_dof are those of the sum's free fit); the elements are their
detector numbers (1 = centre). A result saved before the last three columns (seven columns) reads with them NaN.
"""
import hashlib
from dataclasses import dataclass, field

import numpy as np

COLUMNS = ['frame', 'Qz', 'energy', 'element', 'I', 'dI', 'flag', 'centre', 'fwhm', 'chi2_dof']
OLD_WIDTH = 7                           #: the columns of a result saved before centre, fwhm and chi2_dof were kept
KEPT = ('centre', 'fwhm', 'chi2_dof')   #: per element, (P,): keV, keV, reduced chi2; NaN where absent
COMBINED_CODE = 0


@dataclass
class ElementsData:
    method: str
    elements: tuple
    frame: np.ndarray
    q: np.ndarray
    energy: np.ndarray
    combined_I: np.ndarray
    combined_dI: np.ndarray
    each: dict                  #: element -> {'I', 'dI', 'flag', 'centre_offset', 'summing_cost', 'centre', 'fwhm',
    #:                             'chi2_dof'}, (P,) arrays (centre and fwhm in keV)
    notes: dict = field(default_factory=dict)   #: element -> [str]
    total_results: list = None   #: the fit code's free fit of the sum, FitResult per point; in memory only
    total_I: np.ndarray = None   #: (P,) that fit's area over the sum's channel width: the ratio's denominator
    total_dI: np.ndarray = None  #: (P,) its error
    point_words: list = None     #: the fit code's words of the sum's fit per point; in memory only
    #: what the result was made of (``make_key``): the window draws, exports and saves it only while this matches
    #: what is selected now; kept in the Settings of the saved result, so that a reopened one is checked the same way
    key: dict = None
    total_centre: np.ndarray = None   #: (P,) the sum's free fit's centre (keV); NaN where it has none
    total_fwhm: np.ndarray = None     #: (P,) its FWHM (keV)
    total_chi2: np.ndarray = None     #: (P,) its reduced chi2

    def __post_init__(self):
        P = len(self.frame)
        for name in ('total_centre', 'total_fwhm', 'total_chi2'):
            v = getattr(self, name)
            setattr(self, name, np.full(P, np.nan) if v is None else np.asarray(v, float))


def spectrum_digest(spectrum):
    """A short digest of one spectrum's values (an (N, 3) array: the sum as the window shows it), so that a result can
    tell whether the spectrum on show is still the one it was made from (``mcaFitsCurrent`` compares the sum's spectra
    value for value in the same way)."""
    a = np.ascontiguousarray(np.asarray(spectrum, float))
    return hashlib.sha1(repr(a.shape).encode() + a.tobytes()).hexdigest()[:16]


def make_key(spec, scans, elements, digests):
    """The identity of a per-element result: the SPEC file (compared in memory only, never saved), the scans, the
    detector elements in use and ``digests`` ({frame: ``spectrum_digest`` of that point's sum})."""
    return dict(spec=spec, scans=[int(s) for s in scans], elements=[int(e) for e in elements],
                spectra={int(round(float(f))): str(v) for f, v in digests.items()})


def key_settings(key):
    """``key`` as the result's workbook Settings keep it (JSON: no SPEC file name, the frames as text); None for none."""
    if not key:
        return None
    return dict(scans=list(key['scans']), elements=list(key['elements']),
                spectra={str(f): v for f, v in key['spectra'].items()})


def key_from_settings(saved, spec):
    """The key that ``key_settings`` saved, for the SPEC file ``spec`` whose workbook holds it; None when it was not
    saved or cannot be read (such a result is never drawn, exported or saved again: Fit lines makes it anew)."""
    try:
        return make_key(spec, saved['scans'], saved['elements'], {int(f): v for f, v in saved['spectra'].items()})
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def build(fit, frame, q, energy):
    """``ElementsData`` of an ``mcaelements_fit.ElementsFit`` whose points are the given frames, Qz and energies;
    an element's I and dI are its fitted line's area and error over its own channel width, as Fit lines reports
    the sum's."""
    elements = tuple(sorted(fit.each))
    P = len(frame)
    each = {}
    for e in elements:
        I = np.asarray(fit.each[e]['I'], float)           # the element's own area / its own channel width
        dI = np.asarray(fit.each[e]['dI'], float)
        each[e] = dict(I=I, dI=dI, flag=(~np.isfinite(I)).astype(int), results=fit.each[e].get('results'),
                       centre_offset=np.asarray(fit.flags[e]['centre_offset'], float),
                       summing_cost=np.asarray(fit.flags[e]['summing_cost'], float),
                       words=[list(w) for w in fit.flags[e].get('words') or [[] for _ in range(P)]],
                       **{k: _arr(fit.each[e].get(k), P) for k in KEPT})
    tc, tf, tx = _total_kept(getattr(fit, 'total_results', None), P)
    tI, tdI = getattr(fit, 'total_I', None), getattr(fit, 'total_dI', None)
    return ElementsData(method=fit.method, elements=elements, frame=np.asarray(frame, float), q=np.asarray(q, float),
                        energy=np.asarray(energy, float), combined_I=np.asarray(fit.combined['I'], float),
                        combined_dI=np.asarray(fit.combined['dI'], float), each=each,
                        notes={e: list(fit.flags[e].get('notes', [])) for e in elements},
                        total_results=getattr(fit, 'total_results', None),
                        total_I=np.full(P, np.nan) if tI is None else np.asarray(tI, float),
                        total_dI=np.full(P, np.nan) if tdI is None else np.asarray(tdI, float),
                        point_words=getattr(fit, 'point_words', None),
                        total_centre=tc, total_fwhm=tf, total_chi2=tx)


def _arr(v, P):
    """``v`` as a (P,) float array; NaN when it is None or of another length."""
    if v is None:
        return np.full(P, np.nan)
    a = np.asarray(v, float).reshape(-1)
    return a.copy() if len(a) == P else np.full(P, np.nan)


def _total_kept(results, P):
    """(centre, fwhm, chi2_dof), each (P,), of the fit code's free fits of the sum (``peaks[0]``, as
    ``mcaelements_fit.from_fitcore`` takes the sum's centre); NaN where a point has no result or no peak."""
    out = np.full((3, P), np.nan)
    for k, r in enumerate(list(results or [])[:P]):
        if r is None or not getattr(r, 'peaks', None):
            continue
        out[:, k] = r.peaks[0].centre, r.peaks[0].fwhm, r.chi2_dof
    return out[0].copy(), out[1].copy(), out[2].copy()


def long_rows(d):
    """((P * (1 + E), len(COLUMNS)) array, COLUMNS): per point the combined result (element 0, carrying the sum's
    free fit's centre, fwhm and chi2_dof) then each element (its own three)."""
    P = len(d.frame)
    tot = [_arr(getattr(d, n, None), P) for n in ('total_centre', 'total_fwhm', 'total_chi2')]
    kept = {e: [_arr(d.each[e].get(k), P) for k in KEPT] for e in d.elements}
    out = []
    for k in range(P):
        head = [d.frame[k], d.q[k], d.energy[k]]
        out.append(head + [COMBINED_CODE, d.combined_I[k], d.combined_dI[k],
                           0 if np.isfinite(d.combined_I[k]) else 1] + [a[k] for a in tot])
        for e in d.elements:
            g = d.each[e]
            out.append(head + [e, g['I'][k], g['dI'][k], int(g['flag'][k])] + [a[k] for a in kept[e]])
    return np.array(out, float).reshape(-1, len(COLUMNS)), list(COLUMNS)


def sum_free(d):
    """{'I': [...], 'dI': [...]}: ``total_I`` and ``total_dI`` for the workbook's Settings (None for NaN)."""
    def out(a):
        return [float(v) if np.isfinite(v) else None for v in np.asarray(a, float)]
    P = len(d.frame)
    return dict(I=out(d.total_I if d.total_I is not None else np.full(P, np.nan)),
                dI=out(d.total_dI if d.total_dI is not None else np.full(P, np.nan)))


def from_long(arr, method, notes=None, sum_free=None):
    """The ``ElementsData`` that ``long_rows`` made ``arr`` from, with ``total_I`` and ``total_dI`` from ``sum_free``
    (what ``sum_free`` gave; NaN where not given). ``summing_cost`` is NaN and the words are not kept; an element's
    ``centre_offset`` is its centre minus the sum's free centre, as ``mcaelements_fit.from_fitcore`` makes it. An
    array of the seven columns saved before centre, fwhm and chi2_dof were kept (or one whose last columns the
    workbook dropped as empty) reads with them NaN; one of fewer than seven columns raises ValueError (it is not a
    'fluorescence elements' result)."""
    arr = np.asarray(arr, float)
    if arr.ndim != 2:
        arr = arr.reshape(-1, OLD_WIDTH)
    if arr.shape[1] < OLD_WIDTH:
        raise ValueError("a 'fluorescence elements' result has %d to %d columns (%s); this one has %d"
                         % (OLD_WIDTH, len(COLUMNS), ', '.join(COLUMNS), arr.shape[1]))
    if arr.shape[1] < len(COLUMNS):
        arr = np.hstack([arr, np.full((len(arr), len(COLUMNS) - arr.shape[1]), np.nan)])
    codes = arr[:, 3]
    elements = tuple(int(c) for c in sorted(set(codes[codes != COMBINED_CODE])))
    comb = arr[codes == COMBINED_CODE]
    P = len(comb)
    nan = np.full(P, np.nan)
    each = {}
    for e in elements:
        r = arr[codes == e]
        each[e] = dict(I=r[:, 4].copy(), dI=r[:, 5].copy(), flag=np.nan_to_num(r[:, 6], nan=1).astype(int),
                       centre_offset=r[:, 7] - comb[:, 7], summing_cost=nan.copy(),
                       centre=r[:, 7].copy(), fwhm=r[:, 8].copy(), chi2_dof=r[:, 9].copy())
    def kept(key):
        v = (sum_free or {}).get(key)
        if v is None or len(v) != P:
            return nan.copy()
        return np.array([np.nan if x is None else float(x) for x in v], float)
    return ElementsData(method=method, elements=elements, frame=comb[:, 0].copy(), q=comb[:, 1].copy(),
                        energy=comb[:, 2].copy(), combined_I=comb[:, 4].copy(), combined_dI=comb[:, 5].copy(),
                        each=each, notes={e: list((notes or {}).get(str(e), (notes or {}).get(e, [])))
                                          for e in elements},
                        total_I=kept('I'), total_dI=kept('dI'),
                        total_centre=comb[:, 7].copy(), total_fwhm=comb[:, 8].copy(), total_chi2=comb[:, 9].copy())


def elements_words(d):
    return 'elements ' + ','.join(str(e) for e in d.elements)


def _x(d, x):
    return {'frame': d.frame, 'qz': d.q, 'energy': d.energy}[x]


def combined_text(d, x, command):
    """_flu_combined.txt: a header naming the elements and the method, then x, I, dI of each point with a value."""
    xs = _x(d, x)
    lines = ['#%s -- combined result of the elements, %s; method: %s (x, I, dI)'
             % (command, elements_words(d), d.method)]
    for k in range(len(xs)):
        if np.isfinite(d.combined_I[k]):
            lines.append('\t'.join(str(v) for v in (xs[k], d.combined_I[k], d.combined_dI[k])))
    return '\n'.join(lines) + '\n'


def elements_text(d, x, command):
    """_flu_elements.txt: x, then I and dI of each element (NaN where it has no value)."""
    xs = _x(d, x)
    cols = ''.join('\tI%d\tdI%d' % (e, e) for e in d.elements)
    lines = ['#%s -- the elements\' own results, %s; method: %s (x%s)' % (command, elements_words(d), d.method, cols)]
    for k in range(len(xs)):
        row = [str(xs[k])]
        for e in d.elements:
            row += [str(d.each[e]['I'][k]), str(d.each[e]['dI'][k])]
        lines.append('\t'.join(row))
    return '\n'.join(lines) + '\n'
