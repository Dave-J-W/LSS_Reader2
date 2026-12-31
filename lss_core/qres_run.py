"""The Qz resolution of a run: the median σ_Q over its edges (#864; the owner, 2026-12-22: "Add per-run median").

The run is a SPEC file. Its edges are the first scan of every reflectivity series that crosses the critical edge,
from below ``BELOW`` Qc to above ``ABOVE`` Qc: the studies' selection (docs/studies/qz_resolution: "the first scan of
every reflectivity series ... that crosses the critical edge"). Each edge is reduced alone
(``Experiment.reflectivity([scan], ...)``, the window's Ref Patch arithmetic, with the caller's settings) and
fitted by the Qres and Qoff joint fit (``fresnel.fit_edge_resolution`` over the range and with the decision,
``fresnel.qres_qoff_refusal``, of ``propose_qoff(method='qres_qoff')``, as the window fits the curve on show), without
its bootstrap and outside its memo, which keeps the costly fits: the run's number is a median, whose honest uncertainty is the spread between the
run's edges (about ±15 % within a run in the studies), not one fit's error. An edge whose fit reads no width
(``fresnel.QRES_QOFF_REFUSED_BY``) is counted and left out of the median; so is one whose width reads below
``FLOOR``, the studies' floor (below about 1 × 10⁻⁴ the fit cannot tell a width from 0: the fit's refusals miss half
of truly sharp edges, card s06 of docs/trails/864-qoff-resolution, and one of the owner's runs read a median of
5 × 10⁻⁵ before this, card s07), and one that could not be reduced (its frames absent, say), with the reason.

σ_Q grows with the energy at a fixed spread of angles, σ_Q = (4π/λ) σ_α, so the medians are per energy, with the
angle spread beside them. Each edge is worked out alone, so the medians do not depend on the order, on the cache
kept between calls (a growing SPEC file is fitted only where it gained an edge or a point; the same file opened
again, in another window, is not fitted again), or on how many edges were fitted before a Cancel.
"""
from collections import OrderedDict
from dataclasses import dataclass, field
import hashlib
import math
import threading

import numpy as np

from . import absorbers, fresnel
from . import progress as progressmod

BELOW, ABOVE = 0.875, 1.2       # × Qc: an edge scan starts below 0.875 Qc and reaches above 1.2 Qc
FLOOR = 1.0e-4                  # Å⁻¹: a width read below it is left out of the median (docs/studies/qz_resolution)
ENERGY_BIN_KEV = 0.1            # edges whose energies round to the same 0.1 keV share a median
EDGES_KEPT = 4096               # the edges kept between calls (run_resolution's cache), the oldest dropped first
_EDGES = OrderedDict()          # {_key: EdgeWidth}
_EDGES_LOCK = threading.Lock()


@dataclass(frozen=True)
class EdgeWidth:
    """One edge of the run. ``read``: the joint fit read a width that counts in the median (fitted, not refused,
    not below ``FLOOR``; one below it carries the flag 'below the floor'); ``sigma_q`` and the rest are the fit's
    numbers either way (nan where it was not made); ``error``: why the edge was not reduced or not fitted ('' when
    it was); ``n_points``: the scan's points when it was fitted (a growing scan is fitted again when it gains
    some)."""
    scan: int
    energy_kev: float
    sigma_q: float
    sigma_alpha_urad: float
    qoff: float
    chi2_dof: float
    flags: tuple
    read: bool
    error: str = ''
    n_points: int = 0


@dataclass(frozen=True)
class EnergyMedian:
    """The widths read at one energy: their median, quartiles (numpy's linear percentiles) and FWHM, and the
    median angle spread."""
    energy_kev: float
    n_read: int
    sigma_q: float
    sigma_q_q1: float
    sigma_q_q3: float
    sigma_alpha_urad: float

    @property
    def fwhm(self):
        return fresnel.fwhm_of(self.sigma_q)


@dataclass
class RunResolution:
    """The run's edges (EdgeWidth, in scan order) and the medians per energy (EnergyMedian, most widths first)."""
    qc: float
    edges: list = field(default_factory=list)
    energies: list = field(default_factory=list)

    @property
    def n_edges(self):
        return len(self.edges)

    @property
    def n_read(self):
        return sum(1 for e in self.edges if e.read)

    @property
    def n_not_fitted(self):
        """Not reduced (its frames absent, say), or reduced to no point the fit could use."""
        return sum(1 for e in self.edges if e.error)

    @property
    def n_below_floor(self):
        """Fitted, with a width read below FLOOR, where a width cannot be told from 0."""
        return sum(1 for e in self.edges if 'below the floor' in e.flags)

    @property
    def n_no_width(self):
        """Fitted, but the fit read no width it could tell from the offset."""
        return self.n_edges - self.n_read - self.n_not_fitted - self.n_below_floor

    def at(self, energy_kev):
        """The median at ``energy_kev`` (the same 0.1 keV), or None."""
        if energy_kev is None or not np.isfinite(energy_kev):
            return None
        want = energy_bin(energy_kev)
        return next((m for m in self.energies if energy_bin(m.energy_kev) == want), None)

    def summary(self, energy_kev=None):
        """One line for Messages (ASCII): the median at ``energy_kev`` (else the energy with most widths), its
        quartiles, FWHM and angle spread, and what became of the other edges."""
        m = self.at(energy_kev) if energy_kev is not None else (self.energies[0] if self.energies else None)
        rest = '; %d read no width, %d below the floor (%.0e), %d could not be fitted' % (
            self.n_no_width, self.n_below_floor, FLOOR, self.n_not_fitted)
        if m is None:
            return ('Qz resolution of the run: no edge read a width (%d edge%s of the SPEC file%s)'
                    % (self.n_edges, '' if self.n_edges == 1 else 's', rest))
        return ('Qz resolution of the run: sigma_Q median %.2e 1/A (quartiles %.2e to %.2e; FWHM %.2e; %.0f urad) '
                'over %d of %d edge%s at %.1f keV%s'
                % (m.sigma_q, m.sigma_q_q1, m.sigma_q_q3, m.fwhm, m.sigma_alpha_urad, m.n_read, self.n_edges,
                   '' if self.n_edges == 1 else 's', m.energy_kev, rest))

    def as_dict(self):
        """For a result's saved settings: the counts, and the medians per energy."""
        return dict(qc=float(self.qc), n_edges=self.n_edges, n_read=self.n_read, n_no_width=self.n_no_width,
                    n_below_floor=self.n_below_floor, floor=FLOOR, n_not_fitted=self.n_not_fitted,
                    energies=[dict(energy_kev=float(m.energy_kev), n_read=m.n_read, sigma_q=float(m.sigma_q),
                                   sigma_q_q1=float(m.sigma_q_q1), sigma_q_q3=float(m.sigma_q_q3),
                                   fwhm=float(m.fwhm), sigma_alpha_urad=float(m.sigma_alpha_urad))
                              for m in self.energies],
                    method='median of the Qres and Qoff joint fit over the edges of the SPEC file')


def energy_bin(energy_kev):
    return round(float(energy_kev) / ENERGY_BIN_KEV)


def crosses(qz, qc, below=BELOW, above=ABOVE):
    """The scan's Qz runs from below ``below`` Qc to above ``above`` Qc."""
    q = np.asarray(qz if qz is not None else [], float)
    q = q[np.isfinite(q)]
    return len(q) > 0 and q.min() < below * qc and q.max() > above * qc


def edge_scans(exp, qc, below=BELOW, above=ABOVE):
    """The run's edges: the first scan of every reflectivity series of ``exp`` that crosses the edge, in scan
    order."""
    _, groups, _ = exp.series_info()
    out = set()
    for g in groups:
        if g.kind != 'reflectivity':
            continue
        for n in g.data_scans:
            scan = exp.scans.get(n) if hasattr(exp.scans, 'get') else exp.scans[n]
            if scan is not None and crosses(scan.columns.get('L'), qc, below, above):
                out.add(int(n))
                break
    return sorted(out)


def scan_energy(exp, n):
    """The scan's energy (keV) from its wavelength; 10 keV where the SPEC file does not say."""
    wl = exp.scans[n].parameters.get('Wavelength')
    if isinstance(wl, (int, float)) and wl > 0:
        return float(absorbers.energy_kev(wl))
    return 10.0


def _npoints(exp, n):
    q = exp.scans[n].columns.get('L')
    return 0 if q is None else len(q)


def _scan_digest(exp, n):
    """A digest of scan ``n``'s columns (every value of every column, in order), so that a scan whose data
    changed (a growing scan, another file at the same path) is fitted again."""
    h = hashlib.sha1()
    for name, col in sorted(exp.scans[n].columns.items()):
        h.update(name.encode('utf-8', 'replace'))
        h.update(np.ascontiguousarray(np.asarray(col, float)).tobytes())
    return h.hexdigest()


def _reading(reduce):
    """Whether the edges are read with camserver's flat field applied exactly: the flat field of the reduction's
    ``pre`` where it names one, else ``images.FLAT_FIELD_EXACT`` (the old GUI's preference, which keywords and a
    flat field of None follow, and which may change between calls)."""
    from . import images
    exact = getattr(reduce.get('pre'), 'exact_flat_field', None)
    return bool(images.FLAT_FIELD_EXACT) if exact is None else bool(exact)


def _key(exp, n, qc, subphase, reduce):
    """What an edge's EdgeWidth is made of: the file, the scan and its data, Qc, the subphase, the reduction's
    settings, the PILATUS3 reading they stand for (``_reading``, #937) and the fit's own constants."""
    return (str(getattr(exp, 'specfile', '')), int(n), _scan_digest(exp, n), float(qc), subphase.name,
            repr(sorted(reduce.items())), _reading(reduce), fresnel.QOFF_BOUNDS, fresnel.SIGMA_Q_BOUNDS,
            tuple(fresnel.SIGMA_Q_STARTS), fresnel.EDGE_Q_MIN, fresnel.EDGE_Q_MAX, FLOOR)


class _Kept:
    """The process's edges (``_EDGES``), under its lock, as a dict for run_resolution."""

    def __contains__(self, key):
        with _EDGES_LOCK:
            return key in _EDGES

    def __getitem__(self, key):
        with _EDGES_LOCK:
            _EDGES.move_to_end(key)
            return _EDGES[key]

    def __setitem__(self, key, value):
        with _EDGES_LOCK:
            _EDGES[key] = value
            while len(_EDGES) > EDGES_KEPT:
                _EDGES.popitem(last=False)


def clear_cache():
    """Forget the edges kept between calls (for a study that changes what the fit does beyond its key)."""
    with _EDGES_LOCK:
        _EDGES.clear()


def fit_edge(exp, n, qc, subphase, reduce):
    """EdgeWidth of scan ``n``: reduced alone with ``reduce`` and fitted by the Qres and Qoff joint fit at ``qc``
    with ``subphase``'s absorption at the scan's energy. A scan that cannot be reduced or fitted gives the reason
    in ``error`` (Cancel is not caught)."""
    npts = _npoints(exp, n)
    energy = math.nan
    try:
        energy = scan_energy(exp, n)
        try:
            beta = fresnel.subphase_beta(subphase, energy)
        except ValueError:                   # outside the absorption table: the fit takes water's
            beta = None
        d = np.asarray(exp.reflectivity([n], **reduce).per_scan[n], float)
        fit = fresnel.fit_edge_resolution(d[:, 0], d[:, 1], d[:, 2], qc=qc, beta=beta, energy_kev=energy,
                                          q_max=fresnel.EDGE_Q_MAX, bootstrap=0, memo=False)
    except progressmod.Cancelled:
        raise
    except Exception as e:                   # noqa: BLE001 (counted, with its reason, and left out of the median)
        return EdgeWidth(n, energy, math.nan, math.nan, math.nan, math.nan, (), False,
                         '%s: %s' % (type(e).__name__, e), npts)
    if not fit.ok:
        return EdgeWidth(n, energy, math.nan, math.nan, math.nan, math.nan, (), False, 'not fitted: %s' % fit.note,
                         npts)
    width = not fresnel.qres_qoff_refusal(fit)
    low = width and fit.sigma_q < FLOOR
    return EdgeWidth(n, energy, float(fit.sigma_q), float(fit.sigma_alpha_urad), float(fit.qoff),
                     float(fit.chi2_dof), tuple(fit.flags) + (('below the floor',) if low else ()), width and not low,
                     '', npts)


def medians(edges):
    """EnergyMedian per energy of the widths read among ``edges``, most widths first (then the lower energy)."""
    groups = {}
    for e in edges:
        if e.read:
            groups.setdefault(energy_bin(e.energy_kev), []).append(e)
    out = []
    for b, es in groups.items():
        s = np.array([e.sigma_q for e in es], float)
        a = np.array([e.sigma_alpha_urad for e in es], float)
        q1, q3 = np.percentile(s, [25, 75])
        out.append(EnergyMedian(float(np.median([e.energy_kev for e in es])), len(es), float(np.median(s)),
                                float(q1), float(q3), float(np.median(a))))
    return sorted(out, key=lambda m: (-m.n_read, m.energy_kev))


def run_resolution(exp, qc=fresnel.QC_WATER, subphase=None, reduce=None, cache=None, progress=None,
                   below=BELOW, above=ABOVE):
    """RunResolution of the SPEC file read by ``exp`` (an Experiment): every edge (``edge_scans``) fitted by
    ``fit_edge`` and the medians per energy. ``subphase``: a ``fresnel.SUBPHASES`` entry for the absorption (default
    the one whose Qc is ``qc``, else water). ``reduce``: keyword arguments for ``Experiment.reflectivity`` (default
    ``errors='budget'``, the studies' survey). ``cache``: a dict for the edges fitted (default: the process's, kept
    between calls and windows, ``EDGES_KEPT`` of them); an edge found there with the same file, scan and data, Qc,
    subphase and settings is not fitted again. ``progress``: one step per edge fitted; Cancel stops between edges
    (what was fitted stays in the cache)."""
    p = progressmod.ensure(progress)
    reduce = dict(reduce) if reduce else dict(errors='budget')
    reduce.setdefault('output', 'averaged')     # only the scan's own curve is read (per_scan): no stitched output,
    #                                             so no bootstrap of its step errors (#374), which a scan alone lacks
    if subphase is None:
        subphase = next((s for s in fresnel.SUBPHASES if abs(s.qc - qc) < 5e-6), fresnel.subphase('water'))
    cache = _Kept() if cache is None else cache
    scans = edge_scans(exp, qc, below, above)
    keys = {n: _key(exp, n, qc, subphase, reduce) for n in scans}
    todo = [n for n in scans if keys[n] not in cache]
    p.start(len(todo), 'Qz resolution of the run: %d edge%s to fit' % (len(todo), '' if len(todo) == 1 else 's'))
    for n in todo:
        p.check()
        cache[keys[n]] = fit_edge(exp, n, qc, subphase, reduce)
        p.step(text='scan #%d' % n)
    edges = [cache[keys[n]] for n in scans]
    return RunResolution(float(qc), edges, medians(edges))
