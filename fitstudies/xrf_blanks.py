"""XRF shootout on real blanks: synthetic fluorescence lines of known
photons injected into the real, scatter-only MCA spectra committed in
``tests/reference/mca_scatter/`` (2026-11-25; the shootout's question Q13
in ``docs/studies/xrf_shootout/QUESTIONS.md``).

    python -m fitstudies.xrf_blanks --out docs/studies/xrf_shootout/run_blanks
        [--replicates 50] [--jobs 30] [--methods all|a,b] [--blanks E10-k,...]

Run from the repository root, in the shootout's environment
(``docs/studies/xrf_shootout/README.md``).

**Why.** The shootout's spectra are synthetic from end to end: the scatter
under the line is the generator's, however well its settings were fitted to
the owner's blanks. Here the scatter, the background, the escape peaks and
whatever else a real detector adds are **measured**: they are the blanks
themselves, count for count. Only the line is synthetic, and its photons are
known.

**How each spectrum is made.**

1. A blank (``energy_keV,counts``, its beam energy and readout in the
   header) is **thinned**: every count kept with probability p (a binomial
   draw), so that its counts in the line's box are ``--background`` (1000 or
   3000). A thinned Poisson spectrum is a Poisson spectrum with p times the
   mean, so each thinning is a fresh real-shaped spectrum. Two thinnings of
   one blank share a fraction p of their counts, so a point's thinnings are
   not independent draws of the scatter: the blank's own Poisson noise is in
   every one of them, and the 500 spectra's standard error understates the
   uncertainty of a bias as p grows. p is written to ``conditions.csv``: on
   the committed blanks it is at most 0.24 (E9.2-d's Ni K box at 3000
   background counts); a blank set's can be far larger (0.49 on the
   new-energy blanks' E20.25-a, whose page inflates its standard errors).
2. A line family (``synthetic.mca_more``: xraylib's lines and ratios at the
   blank's beam energy) of N photons is added, as Poisson counts, with the
   detector response **measured on that blank** (``docs/studies/mca_scatter/
   scatter_fits.csv``: the elastic width, the low tail and its slope, the
   shelf, the Si escape × Reed; the Fano factor from the Ar Kα and elastic
   widths where that blank has it, else the readout's median, and the noise
   that gives the blank's elastic width with that Fano factor). N is
   0.1, 0.3, 1 or 3 times the box's background counts.
3. Every method is told what a user would know: the calibration (fitted to
   the file's energy column), the beam energy, the measured scattering angle
   and detector, and the element. Each method is calibrated on its clean
   twin (``xrf_shootout``: the same line and detector on a flat 1 count per
   channel, noise-free), and its truth is the family's photons.

The blanks used are the ten with no line in their region (E10-k, E10-f,
readout A; E9.2-a…d and E6.1-a…d, readout B, pre-edge sums). E10-d, E10-i and
E10-j hold traces of Cu and Zn (``scatter_fits.csv``, ``lines_in_region``), so
a Cu or Zn line injected there has no known truth; they are not used.

The lines, per beam energy: 10 keV, Zn K (Kα 8.64 keV, on the Compton
shoulder) and Cu K (8.05 keV); 9.2 keV, Cu K (Kβ under the Compton peak)
and Ni K (7.48 keV); 6.1 keV, Cr K (Kβ under the scatter), Ti K (4.51 keV)
and La L (4.65 keV, with Lβ lines at 5.0–5.4 keV).

**Also measured: the false signal.** Each method is run on the thinned blank
with nothing injected (``zero`` conditions). What it reports there, in
photons per 100 background counts in the box, is the line it would report on
pure scatter.

**A blank set of its own** (``--blank-dir DIR`` where DIR holds a manifest ``blanks.csv``): a folder of blanks
in the same format, with their own fits beside them (``scatter_fits.csv`` and ``quantities.csv``, as
``docs/studies/mca_scatter``'s) and a manifest naming each blank's lines to inject, its template partner and its
half (``id,beam_keV,readout,targets,partner,half,clean``; targets separated by ``;``). Its clean blanks are the
run's default, a condition's draws are seeded by its place in the set's own design, and the run reads nothing of
the committed blanks: a set blank with no Fano factor of its own takes ``FANO_DEFAULT``, not the committed
readouts' medians, and the committed line shapes (``--line-shape``, measured on the committed readouts) are refused
for it, as are the stages of other line shapes. A partner must be measured at its blank's beam energy and readout
(the manifest's columns where given, and the files' headers). An id holds no ``|``, ``,``, ``/``, ``\\`` or space,
each target is a family of the line table, and every id has a row in the set's ``scatter_fits.csv``. **A set is
private** unless its folder holds the marker file ``public.txt`` (``PUBLIC_MARKER``): its spectra and its runs are
never committed, so a run on it (or on any blanks in the repository's git-ignored ``private/``) must write into
``private/`` too (``--out``; paths compared by their real paths, case folded as the system does,
``fitstudies/private_dir.py``), and the log names its blanks by their labels only. **Those
labels (the manifest's ids) are what any output publishes, so they must be anonymous.** The workers are given the
set by the pool's initializer (``use_blank_dir``, with the set's absolute folder); nothing is read from the
environment, so importing this module (or any tool that imports it) always gives the committed blanks. A folder
without a manifest (the model twins of ``xrf_models.py``) is read as before: the committed blanks' ids, fits and
lines.

Outputs: ``conditions.csv``, ``calibration.csv``, ``scores.csv`` (as the
shootout's, one row per condition × method), ``zero.csv`` (the false
signal), ``log.txt``. With ``--robust``, also ``robust.csv``
(``xrf_shootout.robust_score``: one row per condition × method, the
injected conditions and the zero ones). The zero conditions have no line,
so no truth to measure a relative error or a pull against: their rows give
``n`` and ``failed`` only, and leave ``median_rel``, ``median_pull``,
``robust_pull_sd`` and ``coverage_68`` blank (their false signal is in
``zero.csv``).
"""
import os

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):    # one BLAS thread per worker
    os.environ.setdefault(_v, '1')

import argparse
import csv
import hashlib
import importlib
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace

import numpy as np


from fitstudies import private_dir, xrf_shootout as xs                      # noqa: E402
from synthetic import mca, mca_more as mm                    # noqa: E402

BLANKS = os.path.join('tests', 'reference', 'mca_scatter')
FITS = os.path.join('docs', 'studies', 'mca_scatter', 'scatter_fits.csv')
QUANTITIES = os.path.join('docs', 'studies', 'mca_scatter', 'quantities.csv')
CLEAN = ('E10-k', 'E10-f', 'E9.2-a', 'E9.2-b', 'E9.2-c', 'E9.2-d', 'E6.1-a', 'E6.1-b', 'E6.1-c', 'E6.1-d')
TARGETS = {10.0: ('Zn K', 'Cu K'), 9.2: ('Cu K', 'Ni K'), 6.1: ('Cr K', 'Ti K', 'La L')}
READOUT_FANO = {'A': 0.137, 'B': 0.107}        # medians, docs/studies/mca_scatter/summary.md (two widths)
FANO_DEFAULT = mca.xfntr.FANO_SI                # a readout with no median (a blank set's own): the fits' fixed Fano
BACKGROUND = (1000, 3000)                      # counts of the thinned blank in the line's box
RATIOS = (0.1, 0.3, 1.0, 3.0)                  # line photons / those counts
# The injected line's shape (``--line-shape``): 'elastic', the shape measured on each blank's elastic line
# (as committed); 'gaussian', no tail and no shelf; 'line', the shape measured on real lines of the readout
# (fitstudies/xrf_lineshape.py, docs/studies/xrf_models/lines/line_shapes.csv: medians of the 'tail_shelf'
# fits of readout A's six probes, of the 'tail' fits of readout B's fourteen elements, 7 in each of 2 files).
# The width stays the blank's.
LINE_SHAPES = {
    'gaussian': {'A': dict(tail=0.0, shelf=0.0), 'B': dict(tail=0.0, shelf=0.0)},
    'line': {'A': dict(tail=0.034, tail_slope=0.056, shelf=0.126), 'B': dict(tail=0.458, tail_slope=0.058, shelf=0.0)},
}
# larch_each is left out by default: 1.2 s a spectrum (the shootout's X8), 60 CPU hours here
DEFAULT_METHODS = tuple(m for m in xs.METHODS if m != 'larch_each')
# the thinning draws; xrf_tune.py sets another for its tuning draw (in the environment, so workers see it)
SEED = int(os.environ.get('XRF_BLANKS_SEED', 20261125))

# ---- a blank set of its own (--blank-dir with a manifest) -------------------------------------------------------
PUBLIC = dict(folder=BLANKS, fits=FITS, quantities=QUANTITIES, clean=CLEAN)
SET_MANIFEST = 'blanks.csv'
SET_COLUMNS = ('id', 'targets')                # the manifest's required columns (the others may be left out)
QUANTITY_COLUMNS = ('example', 'quantity', 'value')     # the set's quantities.csv: at least these
# a set is private unless its folder holds this marker file (any content): only a public set's runs may be written
# outside the repository's private/
PUBLIC_MARKER = 'public.txt'
ID_FORBIDDEN = '|,/\\'         # and whitespace: an id is a condition name's first part and a file's name
SET = None                     # the blank set in use (blank_set), None: the committed blanks
_SETS = {}                     # {(manifest's absolute path, hash of its bytes, its fits' and quantities' stat): set}
_TRUE = {'true': True, '1': True, 'yes': True, '': True, 'false': False, '0': False, 'no': False}
# git-ignored (.gitignore: /private/): a run on a blank set writes in here (main's --out), unless the set is public
PRIVATE = private_dir.PRIVATE


def _stat(path):
    try:
        st = os.stat(path)
    except OSError:
        return None
    return st.st_size, st.st_mtime_ns


def blank_set(folder):
    """The blank set of ``folder``: {'folder', 'fits', 'quantities' (absolute paths), 'ids', 'clean', 'targets'
    {id: lines}, 'partner' {id: id}, 'half' {id: text}, 'beam' {id: keV or None}, 'readout' {id: text or None},
    'key' (its identity)}; None for a folder without a manifest (the committed blanks, the model twins). A manifest
    that cannot be read as a set raises ValueError, saying why (``_read_set``). Read again whenever the manifest's
    bytes, or its fits' or quantities' size or time, change."""
    if not folder:
        return None
    path = os.path.join(folder, SET_MANIFEST)
    if not os.path.isfile(path):
        return None
    top = os.path.abspath(folder)
    with open(path, 'rb') as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    key = (os.path.abspath(path), digest, _stat(os.path.join(top, 'scatter_fits.csv')),
           _stat(os.path.join(top, 'quantities.csv')))
    if key not in _SETS:
        s = _read_set(top, path)
        s['key'] = key
        _SETS[key] = s
    return _SETS[key]


def is_public_set(folder):
    """True when the set's folder holds the marker file PUBLIC_MARKER: the set is declared public."""
    return bool(folder) and os.path.isfile(os.path.join(folder, PUBLIC_MARKER))


def out_refusal(blank_dir, out, bset=None):
    """Why a run on the blanks of ``blank_dir`` may not write into ``out`` (a sentence), or None. Blanks in the
    repository's private/ (git-ignored), and every blank set not declared public (``is_public_set``), write into
    private/ only. Paths are compared as the system reads them (``private_dir.is_under``: real paths, case folded
    as the system does), relative ones from the working folder."""
    if bset is None:
        bset = blank_set(blank_dir)
    if private_dir.is_under(out, PRIVATE):
        return None
    if blank_dir and private_dir.is_under(blank_dir, PRIVATE):
        return 'the blanks are in private/ (git-ignored, never committed), so --out must be in private/ too'
    if bset is not None and not is_public_set(blank_dir):
        return ("a blank set is private unless its folder holds the marker file %r, so --out must be in the "
                "repository's private/ (git-ignored, never committed)" % PUBLIC_MARKER)
    return None


def _read_set(folder, path):
    def bad(why):
        return ValueError('the blank set manifest %s: %s' % (SET_MANIFEST, why))
    with open(path, encoding='utf-8-sig', newline='') as f:        # a byte-order mark, as some editors save
        reader = csv.DictReader(f)
        if reader.fieldnames:
            reader.fieldnames = [h.strip() for h in reader.fieldnames]
        rows = list(reader)
        columns = reader.fieldnames or ()
    missing = [c for c in SET_COLUMNS if c not in columns]
    if missing:
        raise bad('no %s column (the columns are id,beam_keV,readout,targets,partner,half,clean)'
                  % ' or '.join(missing))
    s = dict(folder=folder, fits=os.path.join(folder, 'scatter_fits.csv'),
             quantities=os.path.join(folder, 'quantities.csv'), ids=(), clean=(), targets={}, partner={}, half={},
             beam={}, readout={})
    ids, clean = [], []
    known = mm.TABLES['lines']
    for n, r in enumerate(rows, 2):
        if None in r:
            raise bad('line %d has more fields than the header' % n)
        if any(v is None for v in r.values()):
            raise bad('line %d is short: it has fewer fields than the header' % n)
        bid = r['id'].strip()
        if not bid:
            raise bad('line %d has no id' % n)
        if any(ch in ID_FORBIDDEN or ch.isspace() for ch in bid):
            raise bad('line %d: the id %r holds a character an id may not (| , / \\ or a space)' % (n, bid))
        if bid in s['targets']:
            raise bad('the id %s is given twice (line %d)' % (bid, n))
        flag = (r.get('clean') or '').strip().lower()
        if flag not in _TRUE:
            raise bad('line %d (%s): clean is %r, not True or False' % (n, bid, r['clean']))
        lines = tuple(t.strip() for t in r['targets'].split(';') if t.strip())
        if _TRUE[flag] and not lines:
            raise bad('line %d (%s) is a clean blank with no targets (the lines to inject)' % (n, bid))
        unknown = [t for t in lines if t not in known]
        if unknown:
            raise bad('line %d (%s): the target %s is not in the line table (a family such as "Cr K" or "La L")'
                      % (n, bid, ', '.join(repr(t) for t in unknown)))
        beam = (r.get('beam_keV') or '').strip()
        try:
            s['beam'][bid] = float(beam) if beam else None
        except ValueError:
            raise bad('line %d (%s): beam_keV %r is not a number' % (n, bid, beam)) from None
        s['readout'][bid] = (r.get('readout') or '').strip() or None
        ids.append(bid)
        if _TRUE[flag]:
            clean.append(bid)
        s['targets'][bid] = lines
        s['half'][bid] = (r.get('half') or '').strip()
        partner = (r.get('partner') or '').strip()
        if partner:
            s['partner'][bid] = partner
    for bid, partner in s['partner'].items():
        if partner == bid:
            raise bad('the partner of %s is %s itself (a template must be another blank)' % (bid, bid))
        if partner not in clean:
            raise bad('the partner of %s, %s, is not a clean blank of the set' % (bid, partner))
        for what, got in (('beam_keV', s['beam']), ('readout', s['readout'])):
            mine, theirs = got[bid], got[partner]
            if mine is not None and theirs is not None and mine != theirs:
                raise bad('the partner of %s, %s, has another %s (%s, not %s): a template must be measured at the '
                          'same beam energy and readout' % (bid, partner, what, theirs, mine))
    for bid, partner in s['partner'].items():      # a template's exposure is scaled by the pair's live times
        for b in (bid, partner):
            path_b = os.path.join(folder, b + '.csv')
            if os.path.isfile(path_b) and header_live_time(read_header(path_b)) is None:
                raise bad('%s and %s are a template pair, but %s.csv gives no live time in its header (live_time_s '
                          "%r): a template is scaled to the data by the pair's live times, so a pair needs both"
                          % (bid, partner, b, read_header(path_b).get('live_time_s', '')))
    if not os.path.isfile(s['fits']):
        raise bad('there is no scatter_fits.csv beside it (the fits of its blanks)')
    with open(s['fits'], encoding='utf-8-sig', newline='') as f:
        fitted = {(r.get('id') or '').strip() for r in csv.DictReader(f)}
    unfitted = [b for b in ids if b not in fitted]
    if unfitted:
        raise bad('%s %s no row in the set\'s scatter_fits.csv' % (', '.join(unfitted),
                                                                    'has' if len(unfitted) == 1 else 'have'))
    if not os.path.isfile(s['quantities']):
        raise bad('there is no quantities.csv beside it (its header row at least)')
    with open(s['quantities'], encoding='utf-8-sig', newline='') as f:
        qcols = [h.strip() for h in (csv.DictReader(f).fieldnames or ())]
    qmissing = [c for c in QUANTITY_COLUMNS if c not in qcols]
    if qmissing:
        raise bad('the set\'s quantities.csv has no %s column' % ' or '.join(qmissing))
    s['ids'], s['clean'] = tuple(ids), tuple(clean)
    return s


def set_entry(s, blank):
    """The id of ``blank`` (a ``load_blank`` dict of a file in the set ``s``'s folder), after checking that the
    manifest has it, that its beam_keV and readout, where the manifest gives them, are the file's header's, and
    that its partner's file, where it is there, has the same beam energy and readout in its header (the manifest's
    columns are optional). Raises ValueError otherwise."""
    bid = blank['id']
    if bid not in s['targets']:
        raise ValueError('blank %s is in the blank set\'s folder but not in its manifest %s' % (bid, SET_MANIFEST))
    beam, readout = s['beam'][bid], s['readout'][bid]
    if beam is not None and abs(beam - blank['beam']) > 1e-6:
        raise ValueError('blank %s: the manifest gives beam_keV %g, its file\'s header %g'
                         % (bid, beam, blank['beam']))
    if readout is not None and readout != blank['readout']:
        raise ValueError('blank %s: the manifest gives readout %s, its file\'s header %s'
                         % (bid, readout, blank['readout']))
    partner = s['partner'].get(bid)
    path = os.path.join(s['folder'], '%s.csv' % partner) if partner else None
    if path and os.path.isfile(path):
        why = partner_mismatch(blank, read_header(path), partner)
        if why:
            raise ValueError(why)
    return bid


def partner_mismatch(blank, head, partner):
    """Why the template partner ``partner`` (its file's header ``head``) cannot be the template of ``blank`` (a
    ``load_blank`` dict): another beam energy or readout in the headers. None when they agree."""
    try:
        beam = float(head['beam_keV'])
    except (KeyError, ValueError):
        return 'blank %s: its partner %s has no beam_keV in its file\'s header' % (blank['id'], partner)
    if abs(beam - blank['beam']) > 1e-6:
        return ('blank %s: its partner %s was measured at another beam energy (its header %g keV, the blank\'s %g): '
                'a template must be measured at the same beam energy and readout' % (blank['id'], partner, beam,
                                                                                     blank['beam']))
    if head.get('readout') != blank['readout']:
        return ('blank %s: its partner %s has another readout (its header %s, the blank\'s %s): a template must be '
                'measured at the same beam energy and readout' % (blank['id'], partner, head.get('readout'),
                                                                 blank['readout']))
    return None


def use_blank_dir(folder=None):
    """Make ``folder`` the blanks of this process: for a blank set, BLANKS (the set's absolute folder), FITS,
    QUANTITIES and CLEAN become the set's and SET the set; for any other folder (or None) the committed ones.
    Returns the set or None. ``main`` gives it to its pool's workers as their initializer; nothing else switches
    a process to a set (nothing is read from the environment)."""
    global BLANKS, FITS, QUANTITIES, CLEAN, SET
    s = blank_set(folder)
    if s is None:
        BLANKS, FITS, QUANTITIES, CLEAN, SET = (PUBLIC['folder'], PUBLIC['fits'], PUBLIC['quantities'],
                                                PUBLIC['clean'], None)
    else:
        BLANKS, FITS, QUANTITIES, CLEAN, SET = s['folder'], s['fits'], s['quantities'], s['clean'], s
    return s


def _tables_of(folder):
    """(fits, quantities) of the blanks of ``folder``: a set's own, else the committed tables."""
    s = blank_set(folder)
    return (s['fits'], s['quantities']) if s else (PUBLIC['fits'], PUBLIC['quantities'])


def targets_of(blank):
    """The lines injected into ``blank``: its set's (by id, ``set_entry``) when it lies in a set's folder, else
    TARGETS by its beam energy."""
    s = blank_set(blank.get('folder'))
    if s is not None:
        return s['targets'][set_entry(s, blank)]
    return TARGETS[blank['beam']]


def header_live_time(head):
    """The live time in s of a blank file's header ``head`` (``read_header``), or None where it gives none that is
    a positive number (``not recorded (...)``)."""
    try:
        v = float(str(head.get('live_time_s', '')).split()[0])
    except (IndexError, ValueError):
        return None
    return v if v > 0 and math.isfinite(v) else None


def read_header(path):
    """{key: value} of a blank file's header (its leading ``# key: value`` lines)."""
    head = {}
    with open(path, encoding='utf-8') as f:
        for line in f:
            if not line.startswith('#'):
                break
            if ':' in line:
                k, v = line[1:].split(':', 1)
                head[k.strip()] = v.strip()
    return head


def load_blank(path):
    """{'id', 'beam', 'readout', 'energy', 'counts', 'calib', 'header'}."""
    head = read_header(path)
    with open(path, encoding='utf-8') as f:
        rows = [ln.split(',') for ln in f if ln.strip() and not ln.startswith('#') and not ln.startswith('energy')]
    d = np.array(rows, float)
    e, c = d[:, 0], d[:, 1]
    ch = np.arange(1, len(e) + 1, dtype=float)
    b, a = np.polyfit(ch, e, 1)                    # keV = a + b·channel, channel 1 first (the reader's convention)
    return dict(id=os.path.splitext(os.path.basename(path))[0], beam=float(head['beam_keV']),
                readout=head['readout'], energy=e, counts=c, calib=(float(a), float(b), 0.0), header=head,
                calib_residual=float(np.max(np.abs(a + b * ch - e))), folder=os.path.dirname(os.path.abspath(path)))


def _table(path):
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def measured(blank_id, folder=None):
    """(Detector, Beam, notes) measured on the blank (mca_scatter's fits; for a blank of a set, the set's own:
    by ``folder``, else by the set in use)."""
    fits, quantities = _tables_of(folder) if folder is not None else (FITS, QUANTITIES)
    in_set = (blank_set(folder) if folder is not None else SET) is not None
    fit = {r['id']: r for r in _table(fits)}[blank_id]
    q = {r['quantity']: r for r in _table(quantities) if r['example'] == blank_id}
    beam = float(fit['beam_keV'])
    fano_row = q.get('fano_from_ArKa_and_elastic')
    if fano_row and fano_row['value']:
        fano, fano_from = float(fano_row['value']), 'this blank (Ar Ka and elastic widths)'
    elif fit['readout'] in READOUT_FANO and not in_set:
        fano, fano_from = READOUT_FANO[fit['readout']], 'readout %s median' % fit['readout']
    elif in_set:        # the committed readouts' medians are not the set's detector's
        fano, fano_from = FANO_DEFAULT, "a blank set's blank: no Fano of its own, the fits' Fano %g" % FANO_DEFAULT
    else:
        fano, fano_from = FANO_DEFAULT, "readout %s: no median, the fits' Fano %g" % (fit['readout'], FANO_DEFAULT)
    fw = float(fit['elastic_fwhm_keV'])
    stat = (2 * math.sqrt(2 * math.log(2))) ** 2 * mca.xfntr.EPS_SI_KEV * fano * beam
    noise = math.sqrt(max(fw ** 2 - stat, 0.03 ** 2))
    det = mca.Detector(noise=noise, fano=fano, tail=float(fit['tail_fraction']),
                       tail_slope=float(fit['tail_slope_keV']), shelf=float(fit['shelf_fraction']),
                       escape=float(fit['escape_fit_x_reed']))
    bm = mca.Beam(energy=beam, angle=float(fit['angle_2theta_deg']),
                  compton_ratio=float(fit['compton_over_rayleigh']), core_scale=float(fit['o1s_core_scale']))
    return det, bm, dict(fano_from=fano_from, elastic_fwhm=fw, high_tail=float(fit['high_tail_fraction'] or 0))


class BlankCond:
    """One blank, one line, one level. ``cond`` is the shootout's condition
    the methods see (the line alone on the blank's channels); ``p`` the
    thinning; ``photons`` the line's photons (0: the false-signal run)."""

    def __init__(self, blank, target, background, ratio, shape='elastic'):
        det, bm, self.notes = measured(blank['id'], blank.get('folder'))
        if shape != 'elastic':
            if blank_set(blank.get('folder')) is not None:
                raise ValueError('line shape %r is measured on the committed readouts, not on those of a blank set '
                                 '(blank %s): a set takes the elastic shape only' % (shape, blank['id']))
            if blank['readout'] not in LINE_SHAPES[shape]:
                raise ValueError('line shape %r is measured for readouts %s only, not %s (blank %s)'
                                 % (shape, ', '.join(LINE_SHAPES[shape]), blank['readout'], blank['id']))
            det = replace(det, **LINE_SHAPES[shape][blank['readout']])
        self.shape = shape
        self.blank = blank
        e = blank['energy']
        self.photons = ratio * background
        self.cond = xs.XCond('%s on blank %s' % (target, blank['id']), blank['id'], target=target,
                             lines={target: self.photons}, elastic=0.0, beam=bm, detector=det, background=0.0,
                             calib=blank['calib'], channels=len(e), e_range=(float(e[0]), float(e[-1])))
        lo, hi = self.cond.box_range()
        box = (e >= lo) & (e <= hi)
        self.box_counts = float(blank['counts'][box].sum())
        self.p = background / self.box_counts
        self.cond = replace(self.cond, thinning=self.p)     # stated to the fits (the template's exposure)
        self.background, self.ratio = background, ratio

    def spectra(self):
        if self.photons > 0:
            return self.cond.spectrum()
        return replace(self.cond, lines={self.cond.target: 1.0}).spectrum()    # the same channels, line ignored

    def draw(self, spec, rng):
        thin = rng.binomial(self.blank['counts'].astype(np.int64), self.p).astype(float)
        if self.photons > 0:
            thin = thin + rng.poisson(spec.expected)
        return thin


def design(blanks=None, folder=None, shape='elastic'):
    """{name: BlankCond} of ``blanks`` (default CLEAN) in ``folder`` (default BLANKS), both read when called."""
    blanks = CLEAN if blanks is None else blanks
    folder = BLANKS if folder is None else folder
    out = {}
    for bid in blanks:
        b = load_blank(os.path.join(folder, bid + '.csv'))
        for t in targets_of(b):
            for bg in BACKGROUND:
                for r in (0.0,) + RATIOS:
                    name = '%s|%s|%d|%g' % (bid, t, bg, r)
                    out[name] = BlankCond(b, t, bg, r, shape)
    return out


_ORDER = {}


def condition_index(name, folder=None, blanks=None):
    """The condition's place in the full design: the ten clean blanks' design
    first, then the conditions of any other blank in ``blanks``, in its order.
    It seeds the condition's random draws, so a run of a few blanks draws the
    same spectra for them as the full run does. The names do not depend on the
    line shape, so the order is the same for every shape. For a blank set the
    full design is the set's own: its clean blanks in the manifest's order."""
    folder = BLANKS if folder is None else folder
    s = blank_set(folder)
    base = s['clean'] if s is not None else PUBLIC['clean']
    blanks = base if blanks is None else blanks
    extra = tuple(b for b in dict.fromkeys(blanks) if b not in base)
    key = (os.path.abspath(folder), None if s is None else s['key'], base, extra)     # the set's identity too
    if key not in _ORDER:
        _ORDER[key] = list(design(base + extra, folder))
    return _ORDER[key].index(name)


def run_blank(args):
    xs._quiet()
    name, bc, methods, reps, ci = args
    spec = bc.spectra()
    truth = mm.family_photons(spec, bc.cond.target) if bc.photons > 0 else 0.0
    n = bc.cond.series
    rows = []
    for rep in reps:
        rng = np.random.default_rng([SEED, 13, ci, rep])
        counts = [bc.draw(spec, rng) for _ in range(n)]
        for m in methods:
            t0 = time.time()
            try:
                r = xs.run_method(m, bc.cond, [spec] * n, counts)
            except Exception:
                r = [None] * n
            dt = (time.time() - t0) / n
            for k, v in enumerate(r):
                rows.append((name, rep, k, m, None if v is None else v[0], None if v is None else v[1], truth, dt))
    return rows


def zero_score(rows, ks, conds, methods):
    """The false signal: calibrated estimate on the bare thinned blank, in
    photons per 100 box counts, its mean, spread and failures."""
    by = {}
    for name, rep, k, m, est, err, truth, dt in rows:
        by.setdefault((name, m), []).append(est)
    out = []
    for name, bc in conds.items():
        for m in methods:
            v = by.get((name, m))
            if v is None:
                continue
            kk = ks[name][m][0]
            good = np.array([x for x in v if x is not None and np.isfinite(x)], float)
            r = dict(condition=name, blank=bc.blank['id'], target=bc.cond.target, background=bc.background, method=m,
                     n=len(v), failed=len(v) - len(good))
            if len(good) >= 3 and np.isfinite(kk) and kk > 0:
                g = good / kk / bc.background * 100
                r.update(false_per100=float(g.mean()), false_se=float(g.std(ddof=1) / math.sqrt(len(g))),
                         false_sd=float(g.std(ddof=1)))
            out.append(r)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', required=True)
    ap.add_argument('--replicates', type=int, default=50, help='series of 10 spectra per condition')
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument('--methods', default='all', help="'all' (every method but larch_each) or a,b")
    ap.add_argument('--blanks', default=None, help='comma-separated blank ids (default: the ten clean ones)')
    ap.add_argument('--chunk', type=int, default=10)
    ap.add_argument('--seed-index', default='full', choices=('full', 'filtered'),
                    help="'full' (default): seed each condition by its place in the full design, so a slice reproduces the full run; 'filtered': by its place in the asked-for list, as the tool did before 2026-11-29 (to remake a committed run that was itself a subset)")
    ap.add_argument('--blank-dir', default=PUBLIC['folder'],
                    help='folder of the blank files (default: the committed blanks; fitstudies/xrf_models.py writes '
                         'model twins of them, with the same ids, so the measured detector is the same). A folder '
                         'with a manifest blanks.csv is a blank set of its own (its own fits, lines and ids; a '
                         'private one lives in private/, git-ignored)')
    ap.add_argument('--line-shape', default='elastic', choices=('elastic',) + tuple(LINE_SHAPES),
                    help="the injected line's shape: the blank's elastic (default), 'gaussian' or 'line' (LINE_SHAPES)")
    ap.add_argument('--robust', action='store_true',
                    help='also write robust.csv (xrf_shootout.robust_score; the zero conditions: n and failed only)')
    ap.add_argument('--honest', action='store_true',
                    help='also write honest.csv (xrf_shootout.honest_score: coverage with refusals counted as not '
                         'covered; the zero conditions: n, failed and the failure rate only)')
    a = ap.parse_args(argv)
    if a.blanks is not None and not [b for b in a.blanks.split(',') if b.strip()]:
        ap.error('--blanks names no blank (leave it out for the default: every clean blank)')
    try:
        bset = blank_set(a.blank_dir)
    except ValueError as e:
        ap.error(str(e))
    why = out_refusal(a.blank_dir, a.out, bset)
    if why:
        ap.error(why)
    if bset is not None and a.line_shape != 'elastic':
        ap.error('--line-shape %s is measured on the committed readouts, not on those of a blank set: a set takes '
                 'the elastic shape only' % a.line_shape)
    if bset is not None and a.blanks:
        unknown = [b for b in a.blanks.split(',') if b not in bset['ids']]
        if unknown:
            ap.error('--blanks: %s not in the manifest of the blank set' % ', '.join(unknown))
    saved = (BLANKS, FITS, QUANTITIES, CLEAN, SET)     # the caller's, given back as they were
    use_blank_dir(a.blank_dir)          # this process's; the workers get it from the pool's initializer
    try:
        _main(a, bset)
    finally:
        _restore(saved)


def _restore(saved):
    global BLANKS, FITS, QUANTITIES, CLEAN, SET
    BLANKS, FITS, QUANTITIES, CLEAN, SET = saved


def _main(a, bset):
    os.makedirs(a.out, exist_ok=True)
    methods = list(DEFAULT_METHODS) if a.methods == 'all' else a.methods.split(',')
    methods, notes = xs.available(methods)
    blanks = tuple(a.blanks.split(',')) if a.blanks else CLEAN
    conds = design(blanks, a.blank_dir, a.line_shape)
    log = open(os.path.join(a.out, 'log.txt'), 'w', encoding='utf-8', newline='\n')

    def say(s):
        print(s, flush=True)
        log.write(s + '\n')
        log.flush()
    say('xrf_blanks %s: %d conditions on %d blanks, methods %s, %d replicates of 10, %d jobs'
        % (time.strftime('%Y-%m-%d %H:%M:%S'), len(conds), len({c.blank['id'] for c in conds.values()}),
           ','.join(methods), a.replicates, a.jobs))
    if bset is not None:        # labels only: a set's folder may be private
        say('a blank set of its own: %d clean blanks (%s), its own fits and lines'
            % (len(bset['clean']), ','.join(bset['clean'])))
    elif a.blank_dir != PUBLIC['folder']:
        say('blanks from %s' % a.blank_dir.replace(os.sep, '/'))
    if a.line_shape != 'elastic':
        say('line shape: %s %s' % (a.line_shape, LINE_SHAPES[a.line_shape]))
    for n in notes:
        say(n)
    t0 = time.time()
    ks = {}
    twins = {}
    for name, bc in conds.items():     # one twin per blank × line (the level does not change it)
        twins.setdefault(name.rsplit('|', 2)[0], (name, bc))
    # a blank set's workers are given it (its absolute folder) as they start; the committed blanks' need nothing
    # (the module's own function, also when this file is run as a script: its __main__ copy is not the workers')
    init = importlib.import_module('fitstudies.xrf_blanks').use_blank_dir
    pool = dict(initializer=init, initargs=(bset['folder'],)) if bset is not None else {}
    with ProcessPoolExecutor(a.jobs, **pool) as ex:
        got = dict(ex.map(xs.calibrate, [v[0] for v in twins.values()], [v[1].cond for v in twins.values()],
                          [methods] * len(twins)))
        for name in conds:
            ks[name] = got[twins[name.rsplit('|', 2)[0]][0]]
        say('calibrated %d blank × line twins in %.0f s' % (len(twins), time.time() - t0))
        futs = []
        # each condition is seeded by its place in the full design, not in the asked-for one,
        # so a run of a few blanks draws the same spectra as the full run
        for fi, (name, bc) in enumerate(conds.items()):
            ci = condition_index(name, a.blank_dir, blanks) if a.seed_index == 'full' else fi
            for start in range(0, a.replicates, a.chunk):
                futs.append(ex.submit(run_blank, (name, bc, methods, range(start, min(start + a.chunk, a.replicates)),
                                                  ci)))
        rows = []
        done = 0
        for f in as_completed(futs):
            rows += f.result()
            done += 1
            if done % max(1, len(futs) // 20) == 0:
                say('%d/%d tasks, %.0f s' % (done, len(futs), time.time() - t0))
    crow = [dict(condition=n, blank=c.blank['id'], readout=c.blank['readout'], beam_kev=c.blank['beam'],
                 target=c.cond.target, line_kev=c.cond.line, fwhm_kev=c.cond.fwhm, background=c.background,
                 ratio=c.ratio, photons=c.photons, box_counts_full=c.box_counts, p=c.p,
                 line_shape=c.shape, noise_kev=c.cond.detector.noise, fano=c.cond.detector.fano, fano_from=c.notes['fano_from'],
                 tail=c.cond.detector.tail, tail_slope=c.cond.detector.tail_slope, shelf=c.cond.detector.shelf,
                 escape_x_reed=c.cond.detector.escape, angle=c.cond.beam.angle, high_tail_not_injected=c.notes['high_tail'],
                 calib_a=c.blank['calib'][0], calib_b=c.blank['calib'][1], calib_residual_kev=c.blank['calib_residual'],
                 fit_range='%.2f-%.2f' % c.cond.fit_range()) for n, c in conds.items()]
    xs.write_csv(os.path.join(a.out, 'conditions.csv'), crow)
    xs.write_csv(os.path.join(a.out, 'calibration.csv'),
                 [dict(condition=n, method=m, k=v[0], seconds=v[1]) for n, d in ks.items() if n in
                  {t[0] for t in twins.values()} for m, v in d.items()])
    inj = {n: c for n, c in conds.items() if c.photons > 0}
    zero = {n: c for n, c in conds.items() if c.photons == 0}
    sc = xs.score([r for r in rows if r[0] in inj], ks, {n: c.cond for n, c in inj.items()}, methods)
    for r in sc:
        c = inj[r['condition']]
        r.update(blank=c.blank['id'], beam_kev=c.blank['beam'], target=c.cond.target, background=c.background,
                 ratio=c.ratio)
    xs.write_csv(os.path.join(a.out, 'scores.csv'), sc)
    xs.write_csv(os.path.join(a.out, 'zero.csv'), zero_score([r for r in rows if r[0] in zero], ks, zero, methods))
    if a.robust:
        rob = {}
        for r in xs.robust_score([r for r in rows if r[0] in inj], ks, inj, methods):
            rob[r['condition'], r['method']] = r
        for r in xs.robust_score([r for r in rows if r[0] in zero], ks, zero, methods, truth_known=False):
            rob[r['condition'], r['method']] = r
        xs.write_csv(os.path.join(a.out, 'robust.csv'),
                     [rob[n, m] for n in conds for m in methods if (n, m) in rob])     # the design's order
    if a.honest:
        hon = {}
        for r in xs.honest_score([r for r in rows if r[0] in inj], ks, inj, methods):
            hon[r['condition'], r['method']] = r
        for r in xs.honest_score([r for r in rows if r[0] in zero], ks, zero, methods, truth_known=False):
            hon[r['condition'], r['method']] = r
        xs.write_csv(os.path.join(a.out, 'honest.csv'),
                     [hon[n, m] for n in conds for m in methods if (n, m) in hon])
    say('done in %.0f s' % (time.time() - t0))
    log.close()


if __name__ == '__main__':
    main()
