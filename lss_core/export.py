"""Export as a processing step on the per-SPEC workbook (#286; the owner, 2026-11-30: "do all exporting as a
processing step on the main config/save file").

A file is written from a **saved result** (a Saved row of ``lss_core.workbook``) and the export options, not from
the window's state. So the window's Export, "Export all..." (#287) and a script write the same bytes from the
same record, and a result can be written again in a later session without the window. The window saves what is
on show first, then exports that saved row (the owner: "what's on the screen (save it to the workbook first) or
the latest result"). Each export is itself recorded in the workbook, as a Saved row of kind ``export`` (which
result and version, the formats, the files, the options, the time), so a re-export is visible in the record.

The formats of a **reflectivity** (label R):

========  ==============================================================================================
ref       ``<base>_ref.txt``: Qz, R, dR, three tab-separated columns at %.4e, byte for byte the window's
          Export (``tests/reference/legacy_export`` checks it)
rrf       ``<base>_rrf.txt``: R/R_F, made from the saved R with the Qc and Qoff it was saved with
          (Qz + Qoff, then R and dR divided by the Fresnel reflectivity at Qc), as the window makes it
ort       ``<base>.ort``: the ORSO text file (orsopy), its header from the settings saved with the result
cov       ``<base>_ref.cov.json`` and ``_rrf.cov.json``: the covariance sidecars, from the covariance saved
          with the result (since 2026-12-02, #395: σ_meas, W, Σ and the provenance, ``Workbook.covariance``),
          with no SPEC file needed. A result saved before then has none: its patch is made again from its
          recipe on the SPEC file (``lss_core.live.remake``), and nothing is written unless it gives the saved
          R (hand-off T10), to the workbook's precision (WORKBOOK_RTOL)
========  ==============================================================================================

Every other kind (a line cut, a GID cut or map's grid, fluorescence, a SPEC curve, ...) has one format,
**txt**: ``<base>_<kind>[_<label>].txt``, the saved columns tab-separated at %.6e under a ``#`` line of their
names. The window's own Export buttons for those kinds still write their older formats (#286 lists them).

The workbook keeps about 16 significant digits (openpyxl), so a result read back in a later session may differ
from the reduction's numbers by one unit in the last place. Its %.4e text files are the same bytes unless a value
lies within that of a rounding tie of its fifth digit.

A result saved before 2026-12-01 holds no Qc, Qoff or ORSO header: its R/R_F comes from its recipe's qc= and
qoff=, else from an R/R_F saved beside it, else it is said to be missing; its .ort is missing. One the Experiment
layout saved before 2027-01-01 holds its Qc and Qoff but no ORSO header either (#961 row 7): its .ort is missing
until it is reduced again and saved.
"""
import datetime
import json
import os
import re
from dataclasses import dataclass, field, replace

import numpy as np

EXPORT_KIND = 'export'
REF_FMT = '%.4e\t%.4e\t%.4e'          # the window's _ref.txt / _rrf.txt (lss_core.reflectivity.save)
TXT_FMT = '%.6e'
WORKBOOK_RTOL = 1e-14                 # how closely a value read back from the workbook matches the reduction's
FORMATS = {
    'ref': ('_ref.txt', 'R: Qz, R, dR, three tab-separated columns (%.4e), as XModFit reads them'),
    'rrf': ('_rrf.txt', 'R/R_F: Qz + Qoff, R and dR divided by the Fresnel reflectivity at Qc'),
    'ort': ('.ort', 'the ORSO text file, with the reduction in its header (needs orsopy)'),
    'cov': ('_ref.cov.json', 'the covariance sidecars _ref.cov.json and _rrf.cov.json, for a fitter that can use '
                             'them (from the covariance saved with the result; one saved before 2026-12-02 needs '
                             'the SPEC file, its patch made again from the recipe)'),
    'txt': ('.txt', 'the saved columns, tab separated (%.6e), under a line of their names'),
}
KIND_FORMATS = {'reflectivity': ('ref', 'rrf', 'ort', 'cov')}
DEFAULT_FORMATS = {'reflectivity': ('ref', 'rrf')}
NOT_EXPORTED = ('note', EXPORT_KIND)    # timeline notes, and the export records themselves


def formats_for(kind):
    """The formats a result of ``kind`` can be exported in."""
    return KIND_FORMATS.get(kind, ('txt',))


def default_formats(kind):
    return DEFAULT_FORMATS.get(kind, ('txt',))


def slug(text):
    """A file-name part: letters, digits, '-' and '.' kept, the rest '_' ('R/RF' → 'R_RF', 'gid map' → 'gid_map')."""
    return re.sub(r'[^A-Za-z0-9.\-]+', '_', str(text or '')).strip('_')


@dataclass
class Record:
    """A result as an export needs it: the Saved row's fields and its data."""
    rid: str
    kind: str
    label: str
    version: int
    scans: list
    data: np.ndarray
    columns: list = field(default_factory=list)
    settings: dict = field(default_factory=dict)
    recipe: str = ''
    sibling_rrf: np.ndarray = None      # an R/R_F saved beside an R (before 2026-12-01 the only source of one)
    covariance: dict = None             # a reflectivity's covariance as saved (Workbook.covariance; #395)

    @classmethod
    def from_workbook(cls, wb, rid):
        rows = wb.results()
        row = next((r for r in rows if r['id'] == rid), None)
        if row is None:
            raise KeyError('no saved result %s in %s' % (rid, getattr(wb, 'path', 'the workbook')))
        try:
            settings = json.loads(row.get('settings') or '{}')
        except ValueError:
            settings = {}
        rec = cls(rid, str(row.get('kind') or ''), str(row.get('label') or ''), int(row.get('version') or 0),
                  [int(s) for s in str(row.get('scans') or '').split(',') if s.strip()], wb.data(rid),
                  [c.strip() for c in str(row.get('columns') or '').split(',') if c.strip()], settings,
                  str(row.get('recipe') or ''))
        if rec.kind == 'reflectivity' and rec.label in ('R', ''):
            sib = [r for r in rows if r.get('kind') == 'reflectivity' and r.get('label') == 'R/RF'
                   and r.get('scans') == row.get('scans') and r.get('saved') == row.get('saved')]
            if sib:
                rec.sibling_rrf = wb.data(sib[-1]['id'])
            if hasattr(wb, 'covariance'):
                rec.covariance = wb.covariance(rid)
        return rec

    @classmethod
    def from_item(cls, kind, item, rid='', version=0):
        """A result not (yet) in a workbook: one ``Workbook.add_result`` item, as the window builds it."""
        return cls(rid, kind, str(item.get('label') or ''), int(version), [int(s) for s in item.get('scans', [])],
                   np.asarray(item.get('data'), float), list(item.get('columns') or []),
                   dict(item.get('settings') or {}), str(item.get('recipe') or ''),
                   covariance=item.get('covariance'))


@dataclass
class Exported:
    """What one export did: the files written (``files``), those of them that replaced a file of the same name
    (``replaced``), and the formats it could not write with the reason (``missing``)."""
    rid: str
    base: str
    formats: tuple
    files: list = field(default_factory=list)
    replaced: list = field(default_factory=list)
    missing: list = field(default_factory=list)
    recorded: str = ''                   # the id of its 'export' row in the workbook, when recorded

    def text(self):
        """One line for the Messages pane."""
        head = '%s: ' % self.rid if self.rid else ''
        if self.files:
            names = [os.path.basename(p) for p in self.files]
            out = head + 'exported %s to %s' % (', '.join(names), os.path.dirname(os.path.abspath(self.files[0])))
            rep = [os.path.basename(p) for p in self.replaced]
            if rep:
                out += '; replaced the earlier %s' % ', '.join(rep)
        else:
            out = head + 'nothing exported'
        if self.missing:
            out += '. ' + '; '.join('No %s: %s' % (FORMATS.get(f, (f,))[0], why) for f, why in self.missing)
        return out + '.'


def file_names(rec, base, fmt):
    """The file(s) format ``fmt`` of ``rec`` writes, from ``base`` (a path without an ending)."""
    if fmt == 'cov':
        return [base + '_ref.cov.json', base + '_rrf.cov.json']
    if fmt == 'txt':
        tail = slug(rec.kind) + ('_' + slug(rec.label) if rec.label else '')
        return [base + '_' + tail + '.txt']
    return [base + FORMATS[fmt][0]]


def rrf_of(ref, qc, qoff=0.0, rf_smear=None):
    """R/R_F of an (N, ≥3) R as the window makes it: Qz + Qoff, then R and dR divided by R_F(Qz + Qoff, Qc)
    (``lss_core.stitching.fresnel``, the window's ``MainWindow.fresnel``), or by R_F smeared by the fitted Qz
    resolution when ``rf_smear`` ({sigma_q, beta, energy_kev}, #864) is given (``fresnel.rf_of``)."""
    from .fresnel import rf_of
    r = np.array(ref, dtype=float, copy=True)
    with np.errstate(divide='ignore', invalid='ignore'):
        r[:, 0] = r[:, 0] + float(qoff)
        f = rf_of(r[:, 0], float(qc), rf_smear)
        r[:, 1] = r[:, 1] / f
        r[:, 2] = r[:, 2] / f
    return r


def edge_of(rec):
    """(Qc, Qoff) an R/R_F of ``rec`` is made with, and where they come from: its settings (saved since
    2026-12-01), else its recipe's qc= and qoff=, else (None, None)."""
    st = rec.settings or {}
    if st.get('qc') is not None:
        return float(st['qc']), float(st.get('qoff') or 0.0), 'saved with the result'
    if rec.recipe:
        try:
            from . import live
            kw = live.parse(rec.recipe).kwargs
            if kw.get('qc') is not None:
                return float(kw['qc']), float(kw.get('qoff') or 0.0), 'from its recipe'
        except Exception:
            pass
    return None, None, ''


def smear_of(rec):
    """The R_F smearing an R/R_F of ``rec`` was made with (#864, 'R_F with resolution'): its settings' or its
    recipe's ``rf_smear``, else None (the sharp R_F)."""
    st = rec.settings or {}
    if st.get('rf_smear'):
        return dict(st['rf_smear'])
    if rec.recipe:
        try:
            from . import live
            kw = live.parse(rec.recipe).kwargs
            if kw.get('rf_smear'):
                return dict(kw['rf_smear'])
        except Exception:
            pass
    return None


def _ref(rec):
    d = np.asarray(rec.data, float)
    if d.ndim != 2 or d.shape[1] < 3 or not len(d):
        raise ValueError('result %s has no Qz, R, dR columns' % rec.rid)
    return d[:, :3]


def export(rec, base, formats=None, options=None, spec_file=None):
    """Write ``rec`` (a ``Record``) as ``formats`` (default ``default_formats``) to ``base`` + each format's
    ending, and return an ``Exported``. ``options``: 'owner_name', 'owner_affiliation' (the ORSO header, from
    the Preferences). ``spec_file``: the SPEC file, needed by 'cov' (and named in the .ort)."""
    formats = tuple(formats or default_formats(rec.kind))
    options = dict(options or {})
    out = Exported(rec.rid, str(base), formats)
    allowed = formats_for(rec.kind)
    folder = os.path.dirname(os.path.abspath(str(base)))
    os.makedirs(folder, exist_ok=True)

    def wrote(path, existed):
        out.files.append(path)
        if existed:
            out.replaced.append(path)
    for fmt in formats:
        if fmt not in allowed:
            out.missing.append((fmt, 'not a format of a %s result' % rec.kind))
            continue
        paths = file_names(rec, str(base), fmt)
        existed = {p for p in paths if os.path.exists(p)}
        try:
            if fmt == 'ref':
                np.savetxt(paths[0], _ref(rec), fmt=REF_FMT)
                wrote(paths[0], paths[0] in existed)
            elif fmt == 'rrf':
                rrf = _rrf(rec)
                np.savetxt(paths[0], rrf, fmt=REF_FMT)
                wrote(paths[0], paths[0] in existed)
            elif fmt == 'ort':
                _write_ort(rec, paths[0], spec_file, options)
                wrote(paths[0], paths[0] in existed)
            elif fmt == 'cov':
                for p in _write_cov(rec, str(base), spec_file):
                    wrote(p, p in existed)
            else:
                _write_txt(rec, paths[0])
                wrote(paths[0], paths[0] in existed)
        except Exception as e:
            out.missing.append((fmt, str(e)))
    return out


def _rrf(rec):
    qc, qoff, _src = edge_of(rec)
    if qc is not None:
        return rrf_of(_ref(rec), qc, qoff, smear_of(rec))
    if rec.sibling_rrf is not None and len(rec.sibling_rrf):
        return np.asarray(rec.sibling_rrf, float)[:, :3]
    raise ValueError('no Qc was saved with %s (saved before 2026-12-01, and its recipe names none): reduce it '
                     'again and Save, or tick R/RF before saving' % (rec.rid or 'this result'))


def _write_txt(rec, path):
    d = np.asarray(rec.data, float)
    if d.ndim != 2 or not d.size:
        why = ('a GISAXS map is saved as its recipe only: remake it and use Export on the GISAXS page'
               if rec.kind == 'gisaxs map' else 'a map is kept on the Maps sheet')
        raise ValueError('result %s holds no data columns (%s)' % (rec.rid, why))
    names = list(rec.columns)[:d.shape[1]] + ['v%d' % (k + 1) for k in range(len(rec.columns), d.shape[1])]
    head = '%s %s v%d, scans %s: %s' % (rec.rid or '-', rec.kind, rec.version, ','.join(str(s) for s in rec.scans),
                                        '\t'.join(names))
    np.savetxt(path, d, fmt=TXT_FMT, delimiter='\t', header=head, comments='# ')


def _write_ort(rec, path, spec_file, options):
    import lss_core
    from . import orso
    if not orso.available():
        raise RuntimeError('orsopy is not installed')
    st = rec.settings or {}
    o = st.get('orso')
    if not o:                                      # #961 row 7: the layout's saves kept none before 2027-01-01
        raise ValueError('%s was saved without the ORSO header (the old window kept none before 2026-12-01, the '
                         'Experiment layout none before 2027-01-01): reduce it again and Save, in either window'
                         % (rec.rid or 'this result'))
    wl = o.get('wavelength')
    if not isinstance(wl, (int, float)) or wl <= 0:
        raise ValueError('the wavelength of scan %s is not known (no #W line)' % (min(rec.scans) if rec.scans else '?'))
    start = None
    if o.get('start') is not None:
        start = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=float(o['start']))
    qc = o.get('qc', st.get('qc'))                 # the Qc field, as the window's .ort used it
    orso.write_ort(path, np.asarray(rec.data, float), spec_file or o.get('spec_file', ''), rec.scans, float(wl),
                   start_date=start, sqz='edge', qc=qc, beta=o.get('beta'),
                   owner_name=options.get('owner_name', ''), owner_affiliation=options.get('owner_affiliation', ''),
                   sample_name=o.get('sample', ''), corrections=list(o.get('corrections') or []),
                   call=rec.recipe, version=lss_core.__version__, row_band=st.get('row_band'))


def saved_covdata(rec):
    """(ref, rrf) ``CovData`` of ``rec`` from the covariance saved with it (#395): x, y and the error column are
    the saved R's (and the R/R_F ``_rrf`` writes, σ_meas divided by the same Fresnel reflectivity; None without a
    Qc), σ_meas, W, Σ, the labels and the provenance as saved. Raises ValueError when it has none or it does not
    fit the saved R."""
    from . import covariance_export as ce
    from .stitching import fresnel
    cv = rec.covariance
    if not cv:
        raise ValueError('no covariance was saved with %s' % (rec.rid or 'it'))
    d = _ref(rec)
    prov = {k: v for k, v in dict(cv.get('provenance') or {}).items() if k != 'kind'}
    ref = ce.CovData(d[:, 0], d[:, 1], cv['sigma_meas'], cv['W'], cv['Sigma'], cv['labels'], d[:, 2],
                     dict(prov, kind='ref'))
    problems = ce.check(ref)
    if problems:
        raise ValueError('the saved covariance of %s is not usable: %s' % (rec.rid or 'it', '; '.join(problems)))
    qc, qoff, _src = edge_of(rec)
    rrf = None
    if qc is not None:
        smear = smear_of(rec)
        r = rrf_of(d, qc, qoff, smear)
        with np.errstate(divide='ignore', invalid='ignore'):
            if smear:                              # #864: the R_F the R/R_F was made with
                from .fresnel import rf_of
                sm = np.asarray(cv['sigma_meas'], float) / rf_of(r[:, 0], qc, smear)
            else:
                sm = np.asarray(cv['sigma_meas'], float) / fresnel(r[:, 0], qc)
        rrf = ce.CovData(r[:, 0], r[:, 1], sm, cv['W'], cv['Sigma'], cv['labels'], r[:, 2],
                         dict(prov, kind='rrf', rf_smear=smear) if smear else dict(prov, kind='rrf'))
    if cv.get('parameters'):                   # the fitter's priors as saved (#378)
        ref, rrf = ce.with_parameters(ref, rrf, cv['parameters'])
    if cv.get('optional_terms'):               # the between-scan term as saved (#375)
        terms = [dict(t, cov=np.asarray(t['cov'], float)) for t in cv['optional_terms']]
        ref = replace(ref, optional_terms=terms)
        rrf = None if rrf is None else replace(rrf, optional_terms=[dict(t) for t in terms])
    return ref, rrf


def _write_cov(rec, base, spec_file):
    """The sidecars of a Ref Patch: from the covariance saved with it (#395), else replayed from its recipe on
    ``spec_file`` and written only when the replay gives the saved R exactly."""
    from . import covariance_export as ce
    from . import live
    from .experiment import Experiment
    if rec.covariance:
        ref, rrf = saved_covdata(rec)
        out = [ce.write_sidecar(base + '_ref.cov.json', ref, base + '_ref.txt')]
        if rrf is not None:
            out.append(ce.write_sidecar(base + '_rrf.cov.json', rrf, base + '_rrf.txt'))
        return out
    if not rec.recipe:
        raise ValueError('no recipe was saved with %s, so the patch cannot be made again' % (rec.rid or 'it'))
    if not spec_file or not os.path.exists(str(spec_file)):
        raise ValueError('the SPEC file is needed to make the patch again (%s)' % (spec_file or 'not given'))
    call, res, _used, _pts = live.remake(rec.recipe, rec.scans, Experiment(str(spec_file)))
    if call.method != 'reflectivity' or getattr(res, 'ref', None) is None:
        raise ValueError('its recipe does not make a reflectivity')
    saved = _ref(rec)
    made = np.asarray(res.ref, float)[:, :3]
    # equal to the workbook's precision: openpyxl keeps about 16 significant digits, so a value read back from
    # the file may differ from the reduction's by one unit in the last place (3.6e-16 relative, measured on the
    # synthetic patch, 2026-12-01); anything more is a different patch
    if made.shape != saved.shape or not np.allclose(made, saved, rtol=WORKBOOK_RTOL, atol=0.0, equal_nan=True):
        raise ValueError('the patch made again from its recipe differs from the saved R (frames or settings changed '
                         'since), so no covariance is written')
    ref, rrf = res.covariance()
    out = [ce.write_sidecar(base + '_ref.cov.json', ref, base + '_ref.txt')]
    if rrf is not None:
        out.append(ce.write_sidecar(base + '_rrf.cov.json', rrf, base + '_rrf.txt'))
    return out


def record_step(wb, rec, done, options=None, origin='user'):
    """Write the export ``done`` (``Exported``) of ``rec`` into ``wb`` as a Saved row of kind 'export' (no data;
    its settings say which result and version, the formats, the files and the options). Returns its id; the
    caller saves the workbook."""
    settings = dict(result=rec.rid, result_kind=rec.kind, result_version=rec.version, formats=list(done.formats),
                    files=[os.path.basename(p) for p in done.files],
                    folder=os.path.dirname(os.path.abspath(done.files[0])) if done.files else '',
                    replaced=[os.path.basename(p) for p in done.replaced],
                    missing=[[f, why] for f, why in done.missing],
                    options={k: v for k, v in (options or {}).items() if k not in ('owner_name', 'owner_affiliation')})
    note = '%s %s v%d: %s' % (rec.rid, rec.kind, rec.version,
                              ', '.join(settings['files']) if settings['files'] else 'nothing written')
    done.recorded = wb.add_result(EXPORT_KIND, rec.scans, label=rec.label, note=note, settings=settings,
                                  origin=origin)
    return done.recorded


def export_result(wb, rid, base, formats=None, options=None, spec_file=None, record=True, save=True):
    """Export the saved result ``rid`` of the workbook ``wb`` (``lss_core.workbook.Workbook``) and, with
    ``record``, record the export in it (and ``save`` the workbook). Returns the ``Exported``.

    >>> from lss_core import export, workbook
    >>> wb = workbook.Workbook('out/20260923_reader.xlsx')
    >>> done = export.export_result(wb, 'R0003', 'out/extracted_data/20260923_S6-9', ('ref', 'rrf'))
    """
    rec = Record.from_workbook(wb, rid)
    done = export(rec, base, formats, options, spec_file)
    if record:
        record_step(wb, rec, done, options)
        if save:
            wb.save()
    return done


def exportable(wb):
    """The workbook's results that can be exported, the latest version of each (kind, scans, label): every kind
    but notes and export records; a reflectivity's R/R_F rows are left out (its R's 'rrf' format writes it).
    Newest first."""
    latest = {}
    for r in wb.results():
        kind = str(r.get('kind') or '')
        if kind in NOT_EXPORTED or not kind:
            continue
        if kind == 'reflectivity' and str(r.get('label') or '') == 'R/RF':
            continue
        if str(r.get('stale') or '').startswith('superseded'):
            continue
        key = (kind, str(r.get('scans') or ''), str(r.get('label') or ''))
        if key not in latest or int(r.get('version') or 0) > int(latest[key].get('version') or 0):
            latest[key] = r
    return sorted(latest.values(), key=lambda r: str(r.get('id') or ''), reverse=True)


def exports_of(wb, rid=None):
    """The export records of the workbook (of result ``rid``), oldest first: (row, settings) pairs."""
    out = []
    for r in wb.results(EXPORT_KIND):
        try:
            st = json.loads(r.get('settings') or '{}')
        except ValueError:
            st = {}
        if rid is None or st.get('result') == rid:
            out.append((r, st))
    return out


# ---- #287 (the owner, 2026-11-30): "an 'export all' function that has selectable output formats, and allows
# selecting [...] manually"; the saved results, into the 'extracted_data' folder beside the SPEC file ----

EXTRACTED = 'extracted_data'          # the owner, 2026-11-30: "the folder is called 'extracted_data'"


def extracted_folder(spec_file):
    """The ``extracted_data`` folder beside the SPEC file (where the NX school sample keeps its reductions)."""
    return os.path.join(os.path.dirname(os.path.abspath(str(spec_file))), EXTRACTED)


def base_for(spec_file, rec):
    """F105's name for ``rec``'s files, without a folder or an ending: <SPEC file>_<sample>_S<scans>."""
    from . import naming
    return naming.export_base(spec_file, rec.scans, ((rec.settings or {}).get('orso') or {}).get('sample', ''))


# ---- #961 row 6 (the black-box audit): a saved result's provenance, kept in the workbook since 2027-01-01, written
# beside its files as the result on show's is (lss_core.prereduce.Provenance.save)

NO_PROVENANCE = ('saved before results kept their provenance (2027-01-01, #961), so no .provenance.json is written '
                 'beside it; press Save with it on show to keep one')


def provenance_stem(rec, base):
    """Where ``rec``'s ``.provenance.json`` goes, without its ending: ``base`` for a reflectivity (its files are
    ``base`` and an ending), else its text file's name without '.txt' (``<base>_<kind>[_<label>]``), so that two
    results of the same scans never write one sidecar."""
    if rec.kind == 'reflectivity':
        return str(base)
    return file_names(rec, str(base), 'txt')[0][:-len('.txt')]


def write_provenance(d, stem, files=()):
    """Write a saved result's provenance ``d`` (``Workbook.provenance``: ``Provenance.to_dict()`` and its derivation,
    kept at save) as ``<stem>.provenance.json``, as ``Provenance.save`` writes the result on show's: its format and
    version first, the reader that writes it and the names of the data ``files``, then the rest. Returns the path."""
    from . import buildinfo
    from .prereduce import PROVENANCE_ENDING
    d = dict(d)
    out = {k: d.pop(k) for k in ('format', 'version') if k in d}
    out['producer'] = {'name': 'LSS_Reader', 'version': buildinfo.describe() or 'unknown'}
    if files:
        out['files'] = [os.path.basename(str(p)) for p in files]
    out.update(d)
    path = str(stem) + PROVENANCE_ENDING
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, indent=1, ensure_ascii=False, allow_nan=False)
        f.write('\n')
    return path


def _provenance_beside(wb, rec, done):
    """The saved result ``rec``'s provenance beside the files ``done`` wrote (``write_provenance``), added to its
    files; where the workbook holds none, ``done.missing`` says so (``NO_PROVENANCE``). Nothing where no file was
    written."""
    if not done.files:
        return
    d = wb.provenance(rec.rid) if hasattr(wb, 'provenance') else None
    if not d:
        done.missing.append(('provenance', NO_PROVENANCE))
        return
    stem = provenance_stem(rec, done.base)
    from .prereduce import PROVENANCE_ENDING
    existed = os.path.exists(stem + PROVENANCE_ENDING)
    path = write_provenance(d, stem, done.files)
    done.files.append(path)
    if existed:
        done.replaced.append(path)


def export_all(wb, rids, formats=None, folder=None, spec_file=None, options=None, record=True, save=True,
               provenance=False):
    """Export each saved result ``rids`` of ``wb`` into ``folder`` (default: ``extracted_folder(spec_file)``,
    made when missing), named by ``base_for``. ``formats``: the formats to write where a result's kind has them
    (default: each kind's ``default_formats``); a result none of whose formats is asked for is said so in its
    ``missing``. Each export is recorded (``record``) and the workbook saved once (``save``). ``provenance`` (#961
    row 6; the Experiment layout's File › Export… asks for it): each result's ``.provenance.json`` beside its files,
    from the workbook (``provenance_stem``, ``write_provenance``); a result saved before results kept theirs has none,
    and its ``missing`` says so. Returns (folder, whether it was made, [Exported] in the order of ``rids``)."""
    if folder is None:
        if not spec_file:
            raise ValueError('give the folder, or the SPEC file whose extracted_data folder it is')
        folder = extracted_folder(spec_file)
    made = not os.path.isdir(folder)
    os.makedirs(folder, exist_ok=True)
    out = []
    for rid in rids:
        rec = Record.from_workbook(wb, rid)
        if formats is None:
            fm = default_formats(rec.kind)
        else:
            fm = tuple(f for f in formats if f in formats_for(rec.kind))
        base = os.path.join(folder, base_for(spec_file or '', rec))
        if fm:
            done = export(rec, base, fm, options, spec_file)
        else:
            done = Exported(rec.rid, base, ())
            done.missing.append(('-', 'none of the formats ticked applies to a %s result (it has %s)'
                                 % (rec.kind, ', '.join(formats_for(rec.kind)))))
        if provenance:
            _provenance_beside(wb, rec, done)
        if record and done.files:
            record_step(wb, rec, done, options)
        out.append(done)
    if record and save and any(d.recorded for d in out):
        wb.save()
    return folder, made, out
