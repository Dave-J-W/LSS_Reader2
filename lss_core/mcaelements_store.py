"""What the window keeps of a per-element MCA fit (#570, task 3), and how it is stored and exported. GUI-free.

``ElementsData`` is ``MainWindow.mcaElementsData``: per point (the window's Fit lines points, in their order) the frame
(the reader's 1-based spectrum number, as ``mcaIntData``'s first column), Qz and energy, the combined I and dI, and per
element a dict with I, dI (NaN where the element is absent or has no line), ``flag`` (0: a value; 1: none) and the
numbers fitbench's interface calls flags: ``centre_offset`` (keV) and ``summing_cost`` (NaN after a reopen: the
workbook keeps the seven columns of ``long_rows``). ``method`` names the method ('stand-in: line areas summed' until
fitbench's replaces it) and ``notes`` holds each element's notes of the fit.

Workbook form (kind 'fluorescence elements'): ``long_rows`` gives one row per point and element in the columns
frame, Qz, energy, element, I, dI, flag. The Data sheet holds numbers only, so the element 'combined' is the code 0;
the elements are their detector numbers (1 = centre).
"""
from dataclasses import dataclass, field

import numpy as np

COLUMNS = ['frame', 'Qz', 'energy', 'element', 'I', 'dI', 'flag']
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
    each: dict                  #: element -> {'I', 'dI', 'flag', 'centre_offset', 'summing_cost'}, (P,) arrays
    notes: dict = field(default_factory=dict)   #: element -> [str]
    total_results: list = None   #: the sum's FitResult per point; in memory only (the workbook keeps numbers)


def build(fit, frame, q, energy):
    """``ElementsData`` of an ``mcaelements_fit.ElementsFit`` whose points are the given frames, Qz and energies;
    an element's I and dI are its fitted line's area and error over its own channel width, as Fit lines reports
    the sum's."""
    elements = tuple(sorted(fit.each))
    each = {}
    for e in elements:
        I = np.asarray(fit.each[e]['I'], float)           # the element's own area / its own channel width
        dI = np.asarray(fit.each[e]['dI'], float)
        each[e] = dict(I=I, dI=dI, flag=(~np.isfinite(I)).astype(int), results=fit.each[e].get('results'),
                       centre_offset=np.asarray(fit.flags[e]['centre_offset'], float),
                       summing_cost=np.asarray(fit.flags[e]['summing_cost'], float))
    return ElementsData(method=fit.method, elements=elements, frame=np.asarray(frame, float), q=np.asarray(q, float),
                        energy=np.asarray(energy, float), combined_I=np.asarray(fit.combined['I'], float),
                        combined_dI=np.asarray(fit.combined['dI'], float), each=each,
                        notes={e: list(fit.flags[e].get('notes', [])) for e in elements},
                        total_results=getattr(fit, 'total_results', None))


def long_rows(d):
    """((P * (1 + E), 7) array, COLUMNS): per point the combined result (element 0) then each element."""
    out = []
    for k in range(len(d.frame)):
        head = [d.frame[k], d.q[k], d.energy[k]]
        out.append(head + [COMBINED_CODE, d.combined_I[k], d.combined_dI[k],
                           0 if np.isfinite(d.combined_I[k]) else 1])
        for e in d.elements:
            g = d.each[e]
            out.append(head + [e, g['I'][k], g['dI'][k], int(g['flag'][k])])
    return np.array(out, float).reshape(-1, 7), list(COLUMNS)


def from_long(arr, method, notes=None):
    """The ``ElementsData`` that ``long_rows`` made ``arr`` from (centre_offset and summing_cost are NaN)."""
    arr = np.asarray(arr, float).reshape(-1, 7)
    codes = arr[:, 3]
    elements = tuple(int(c) for c in sorted(set(codes[codes != COMBINED_CODE])))
    comb = arr[codes == COMBINED_CODE]
    P = len(comb)
    nan = np.full(P, np.nan)
    each = {}
    for e in elements:
        r = arr[codes == e]
        each[e] = dict(I=r[:, 4].copy(), dI=r[:, 5].copy(), flag=np.nan_to_num(r[:, 6], nan=1).astype(int),
                       centre_offset=nan.copy(), summing_cost=nan.copy())
    return ElementsData(method=method, elements=elements, frame=comb[:, 0].copy(), q=comb[:, 1].copy(),
                        energy=comb[:, 2].copy(), combined_I=comb[:, 4].copy(), combined_dI=comb[:, 5].copy(),
                        each=each, notes={e: list((notes or {}).get(str(e), (notes or {}).get(e, [])))
                                          for e in elements})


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
