"""A multi-element MCA scan with its elements kept apart (#570, task 1). GUI-free: no Qt, no ``views``.

``read`` takes the counts and the numbers the parser keeps from ``lss_core.mcafiles.read_mca`` (so the counts are
exactly those ``fitcore.fluorescence.combine_channels`` sums), and the lines the parser does not keep (``#@DCT``)
from the file's own text, grouped by ``#S`` block. A point's elements are grouped as ``combine_channels`` groups
them: consecutive blocks with ascending ``#@CHANNEL``; a block whose channel number does not exceed the previous
one starts a new point. An element with no block in a point has its slot kept, with ``present`` False.

A file with fewer than two distinct ``#@CHANNEL`` numbers is a single-element file, as for ``combine_channels``
(which returns it unchanged): every block is a point and E = 1.
"""
import os
import re
from dataclasses import dataclass

import numpy as np

from .mcafiles import read_mca


def _spectra(data, par):
    return [(data[j], par[j]) for j in range(data['NumOfScans'])]


def _single(spectra):
    """combine_channels' test for a file it returns unchanged."""
    chans = [p.get('Channel') for _, p in spectra]
    return all(c is None for c in chans) or len(set(c for c in chans if c is not None)) < 2


def _groups(spectra):
    """Indices of the blocks of each point, as combine_channels groups them."""
    if _single(spectra):
        return [[j] for j in range(len(spectra))]
    groups, cur, last = [], [], None
    for j, (_, p) in enumerate(spectra):
        c = p.get('Channel')
        if cur and (c is None or last is None or c <= last):
            groups.append(cur)
            cur = []
        cur.append(j)
        last = c
    if cur:
        groups.append(cur)
    return groups


def _as_pairs(obj):
    """``obj`` as [(Data, Par)] blocks: a path, a ``read_mca`` result (Data, Par), or a list of pairs."""
    if isinstance(obj, (str, os.PathLike)):
        obj = read_mca(os.fspath(obj))
    if isinstance(obj, tuple) and len(obj) == 2 and isinstance(obj[0], dict) and 'NumOfScans' in obj[0]:
        return _spectra(*obj)
    return list(obj)


def is_multi_element(path_or_data):
    """True for a file (path, ``read_mca`` result or list of (Data, Par) blocks) of two or more detector elements."""
    return not _single(_as_pairs(path_or_data))


def _number(word):
    try:
        return float(word)
    except ValueError:
        return None


def _parse_dct(text):
    """(good, all, factor, flag, text) of one ``#@DCT`` line's text after the keyword (#658). Only the seven-element
    Xspress3X's shape, ``a b f flag`` (three numbers and a word), gives a factor. The earlier one-channel set-up's
    ``a b x`` (three numbers, no flag) gives its two event counts; x is a dead-time percentage or fraction there (0
    in some files), never a factor. Any other shape (two numbers, eight numbers) gives no number. The text is kept as
    written."""
    w = text.split()
    nums = [_number(x) for x in w]
    nan = float('nan')
    if len(w) >= 4 and None not in nums[:3] and nums[3] is None:
        return nums[0], nums[1], nums[2], w[3], ' '.join(w)
    if len(w) == 3 and None not in nums:
        return nums[0], nums[1], nan, '', ' '.join(w)
    return nan, nan, nan, '', ' '.join(w)


def _dct_by_block(path, data):
    """``#@DCT`` of each ``#S`` block, in block order: ``_parse_dct``'s (good, all, factor, flag, text), or None.
    Keyed by block, by the file's own ``#S`` lines, which must be the parser's."""
    with open(path) as fh:
        lines = fh.readlines()
    starts = [i for i, ln in enumerate(lines) if ln[:2] == '#S']
    if starts != list(data['StartScanLineNums']):
        raise ValueError('the #S blocks of %s do not match the parser\'s' % os.path.basename(path))
    out = []
    for s in starts:
        found = None
        for ln in lines[s + 1:]:
            if ln[:2] == '@A' or ln[:2] == '#S':
                break
            if ln[:6] == '#@DCT ':
                found = _parse_dct(ln[6:])
        out.append(found)
    return out


_SCAN = re.compile(r'Scan:(\d+)')


@dataclass
class ElementSpectra:
    """P points, E detector elements, C channels. Every slot of the E elements is kept; where an element has no
    block in a point, ``present`` is False, counts are 0 and the other per-element numbers NaN ('' for ``dtc``)."""
    elements: tuple             #: detector element numbers, from ``#@CHANNEL`` (1-based, 1 = centre)
    counts: np.ndarray          #: (P, E, C) the ``@A`` counts as read; float64 (the dtype combine_channels sums), or the
    #                             file's own dtype for a single-element file. Already multiplied by f where dtc is on
    present: np.ndarray         #: (P, E) bool: the element has a block in the point
    calib: np.ndarray           #: (P, E, 3) ``#@CALIB a b c``
    ctime: np.ndarray           #: (P, E) ``#@CTIME`` first value: the preset count time, not a live time
    good_events_cps: np.ndarray  #: (P, E) ``#@DCT`` a: good events, a one-second sample, not the point's rate
    all_events_cps: np.ndarray  #: (P, E) ``#@DCT`` b: all events; NaN where the file wrote 0 (not recorded)
    dt_factor: np.ndarray       #: (P, E) the factor the counts were multiplied by: ``#@DCT`` f where its flag is
    #                             'Enable', else 1.0 (no ``#@DCT``, another flag, or an older shape with no flag, #658)
    dtc: np.ndarray             #: (P, E) str, ``#@DCT`` flag (e.g. 'Enable'; '' when there is no ``#@DCT``)
    dct_raw: np.ndarray         #: (P, E) str, the ``#@DCT`` line's numbers as written ('' when there is none, #658)
    monc: np.ndarray            #: (P,) ``#Monc`` first number (first present element's)
    monp: np.ndarray            #: (P,) ``#Monc`` second number, the parser's 'Monb'
    q: np.ndarray               #: (P,) Qz, the third ``#Q`` number
    energy: np.ndarray          #: (P,) ``#Energy``
    mca_point: np.ndarray       #: (P,) 0-based point number in the (selected) file, file order
    frame: np.ndarray           #: (P,) the reader's 1-based frame: mca_point + 1
    real: np.ndarray = None     #: (P, E) ``#@CTIME`` second value: the real (clock) time; NaN where it is not written
    live: np.ndarray = None     #: (P, E) ``#@CTIME`` third value: the live time; NaN where it is not written. Kept
    #                             beside ``ctime`` (#890): a single-element processor writes real > live as its rate
    #                             rises, and ``fluorescence.normalise_spectrum`` divides by real / live; the
    #                             seven-element Xspress3X writes the preset three times. ``ctime`` stays the preset.

    def indices(self, elements):
        """Slot indices of ``elements`` (None or empty: all); numbers the file does not have drop."""
        return self._idx(elements)

    def _idx(self, elements):
        """Slot indices of ``elements`` (None or empty: all), as combine_channels selects (unknown numbers drop)."""
        if not elements:
            return list(range(len(self.elements)))
        return [i for i, e in enumerate(self.elements) if e in elements]

    def sum(self, elements=None):
        """(P, C): the present chosen elements' counts added, in element order, as ``combine_channels`` adds them
        (``np.sum`` of the stacked float64 spectra): equal to it bit for bit, and of the dtype it gives
        (float64; a single-element file is returned as read). A point with no chosen element present is NaN (the
        window's list drops that point)."""
        idx = self._idx(elements)
        P, _, C = self.counts.shape
        if self.counts.shape[1] == 1:
            return self.counts[:, 0, :].copy()
        out = np.full((P, C), np.nan)
        for p in range(P):
            use = [i for i in idx if self.present[p, i]]
            if use:
                out[p] = np.sum(self.counts[p, use], axis=0)
        return out

    def rate(self):
        """(P, E) S / (f * ctime), S the element's counts over all channels: counts per second of preset time with the
        dead-time factor taken out. NaN where not present."""
        with np.errstate(invalid='ignore', divide='ignore'):
            r = self.counts.sum(axis=2) / (self.dt_factor * self.ctime)
        return np.where(self.present, r, np.nan)

    def counts_raw(self):
        """(P, E, C) counts / f: the counts before the dead-time factor was multiplied in (when dtc is on)."""
        return self.counts / self.dt_factor[:, :, None]

    def sum_variance(self, elements=None):
        """(P, C) the variance of ``sum``: sum over the present chosen elements of f^2 N, N = ``counts_raw`` (Poisson,
        so f^2 N = f times the counts). NaN where no chosen element is present."""
        idx = self._idx(elements)
        raw = self.counts_raw()
        P, _, C = self.counts.shape
        out = np.full((P, C), np.nan)
        for p in range(P):
            use = [i for i in idx if self.present[p, i]]
            if use:
                out[p] = np.sum(self.dt_factor[p, use, None] ** 2 * raw[p, use], axis=0)
        return out

    def calib_differs(self):
        """(E,) bool: an element whose ``#@CALIB`` is not the first element's, in any point where both are present."""
        out = np.zeros(len(self.elements), bool)
        P = self.counts.shape[0]
        for p in range(P):
            pres = np.flatnonzero(self.present[p])
            if len(pres) < 2:
                continue
            ref = self.calib[p, pres[0]]
            for i in pres[1:]:
                if not np.array_equal(self.calib[p, i], ref):
                    out[i] = True
        return out


def read(path, scan=None):
    """The ``ElementSpectra`` of an MCA file.

    ``scan=None``: every ``#S`` block of the file, in file order (what ``read_mca`` returns and the window feeds to
    ``combine_channels``). ``scan=n``: only the points whose blocks' ``#S`` line says ``Scan:n`` (a file that holds
    several scans); ``ValueError`` if none does. Points are numbered (``mca_point``, ``frame``) within the selection.
    The ``#@DCT`` lines are matched to the parser's blocks by the order of the ``#S`` blocks, which must be the same
    blocks (``ValueError`` if not, or if the file is not a SPEC file)."""
    path = os.fspath(path)
    data, par = read_mca(path)
    if not data.get('NumOfScans'):
        raise ValueError('%s: no MCA blocks read (%s)' % (os.path.basename(path), data.get('Message', 'empty')))
    spectra = _spectra(data, par)
    dct = _dct_by_block(path, data)
    if len(dct) != len(spectra):
        raise ValueError('%s: %d #S blocks in the text, %d read' % (os.path.basename(path), len(dct), len(spectra)))
    groups = _groups(spectra)
    if scan is not None:
        def scan_of(j):
            m = _SCAN.search(data['ScanLines'][j])
            return int(m.group(1)) if m else None
        groups = [g for g in groups if scan_of(g[0]) == scan]
        if not groups:
            raise ValueError('%s: no points of scan %s' % (os.path.basename(path), scan))
    single = _single(spectra)
    if single:
        elements = (spectra[groups[0][0]][1].get('Channel') or 1,)
    else:
        elements = tuple(sorted({spectra[j][1]['Channel'] for g in groups for j in g}))
    P, E = len(groups), len(elements)
    vort = {j: np.asarray(spectra[j][0]['Vortex']) for g in groups for j in g}
    C = len(next(iter(vort.values())))
    dtype = np.float64 if not single else np.result_type(*[v.dtype for v in vort.values()])
    counts = np.zeros((P, E, C), dtype)
    present = np.zeros((P, E), bool)
    calib = np.full((P, E, 3), np.nan)
    ctime = np.full((P, E), np.nan)
    real = np.full((P, E), np.nan)
    live = np.full((P, E), np.nan)
    good = np.full((P, E), np.nan)
    allev = np.full((P, E), np.nan)
    fac = np.full((P, E), np.nan)
    dtc = np.full((P, E), '', dtype='<U16')
    raw = np.full((P, E), '', dtype=object)
    monc, monp, q, energy = (np.full(P, np.nan) for _ in range(4))
    for p, g in enumerate(groups):
        first = True
        for j in g:
            d, pr = spectra[j]
            e = 0 if single else elements.index(pr['Channel'])
            counts[p, e] = vort[j]
            present[p, e] = True
            cal = pr.get('Calib')
            if cal is not None and len(cal) >= 3:
                calib[p, e] = cal[:3]
            if pr.get('Time'):
                ctime[p, e] = pr['Time'][0]
                if len(pr['Time']) > 1:
                    real[p, e] = pr['Time'][1]
                if len(pr['Time']) > 2:
                    live[p, e] = pr['Time'][2]
            fac[p, e] = 1.0
            rec = dct[j]
            if rec is not None:
                good[p, e] = rec[0]
                allev[p, e] = rec[1] if rec[1] != 0 else np.nan
                if rec[3] == 'Enable' and rec[2] > 0:       # the counts were multiplied by f only then (#658)
                    fac[p, e] = rec[2]
                dtc[p, e] = rec[3]
                raw[p, e] = rec[4]
            if first:
                first = False
                monc[p] = d.get('Monc', np.nan)
                monp[p] = d.get('Monb', np.nan)
                qq = pr.get('Q')
                q[p] = qq[2] if qq is not None and len(qq) > 2 else np.nan
                energy[p] = pr.get('Energy', np.nan)
    return ElementSpectra(elements=elements, counts=counts, present=present, calib=calib, ctime=ctime,
                          good_events_cps=good, all_events_cps=allev, dt_factor=_fill_factor(fac, present),
                          dtc=dtc, dct_raw=raw.astype(str), monc=monc, monp=monp, q=q, energy=energy,
                          mca_point=np.arange(P), frame=np.arange(P) + 1, real=real, live=live)


def _fill_factor(fac, present):
    """dt_factor: the value read, 1.0 for a present block without ``#@DCT``; NaN for an absent element."""
    return np.where(present, fac, np.nan)
