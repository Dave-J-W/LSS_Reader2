"""Contributions: the manifest that describes data held by a contributor, its check, and its registry entry
(spec section 8b and 8d; phase 7 plan, task 3).

A contribution is private first: the data stay in the contributor's own data folder and never enter the
repository. The contributor commits one JSON manifest that describes the data and gives, for each file, its path
relative to that folder and its SHA-256. ``check(manifest, data_root)`` reads the files where they are and returns
a list of problems in plain words (empty: the manifest is good). ``register(manifest)`` turns a manifest whose form
is good into a ``fitbench.registry.DataSource``, without its data.

The check only reads. It never writes a file, a cache or a log, and it never repeats a machine path or the
machine's account name in its problems: a problem names the field, not the value.

Standard library only. MCA files are read by ``read_mca_blocks``, a small parser of the SPEC MCA files the reader
reads (the reader's ``mca_routines.mcaread``, through ``lss_core.mcafiles.read_mca``); a test holds its counts
equal to the reader's where the reader is importable. The bench carries no copy of the reader's MCA reader.
"""
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path, PurePosixPath

SCHEMA_VERSION = 1

# the data kinds (spec 8b: blanks, real series with lines, reference standards, detector responses)
KINDS = {
    'blanks': 'Real blanks: excitation scatter only, no sample line.',
    'real_lines': 'Real spectra with a stated line.',
    'series': 'A real series of spectra (a Qz, time or dose series) with a stated line.',
    'standard': 'A reference standard: the certified amount of a sample.',
    'detector_response': 'A detector response: a line measured to give the detector its line shape.',
}
# what the truth is for each kind, for the registry entry
TRUTH = {
    'blanks': 'No line: any line found is a false signal. Lines may be added synthetically on top.',
    'real_lines': "The stated line's energy; its amount from the contributor's reference where one is given.",
    'series': "No absolute truth: the series is checked against resampled copies of its own sum.",
    'standard': 'The certified amount of a standard sample: absolute truth.',
    'detector_response': 'The measured line shape of the detector at the stated energy.',
}
FORMATS = ('mca', 'csv')            # the reader's SPEC MCA files, and two-column energy_keV,counts tables
ACCESS = ('private', 'collaborators', 'public')

# the fields, required and optional, of the manifest and of its parts
TOP_REQUIRED = ('schema_version', 'id', 'contributor', 'kind', 'detector', 'beam', 'readout', 'calibration',
                'files', 'terms', 'publish_derived')
TOP_OPTIONAL = ('title', 'elements', 'experiment', 'note')
PARTS = {
    'detector': (('type',), ('model', 'channels', 'elements', 'note')),
    'beam': (('energy_keV',), ('note',)),
    'readout': (('mode',), ('live_time_s', 'real_time_s', 'note')),
    'calibration': (('offset_keV', 'gain_keV_per_channel'), ('quadratic_keV', 'method', 'note')),
    'terms': (('licence', 'access'), ('note',)),
}
FILE_REQUIRED = ('path', 'sha256', 'format')
FILE_OPTIONAL = ('truth', 'reference', 'note')
TRUTH_FIELDS = ('line', 'energy_keV', 'amount', 'unit', 'uncertainty', 'source', 'note')

# plausible ranges (an inclusive lower and upper bound) for the stated metadata and the files' contents
BEAM_KEV = (1.0, 100.0)
LINE_KEV = (0.1, 100.0)
GAIN_KEV = (1e-4, 0.1)              # keV per channel
OFFSET_KEV = (-2.0, 2.0)
CHANNELS = (64, 65536)
TIME_S = (1e-3, 1e7)
COUNTS_MAX = 1e12                   # per channel
CSV_KEV = (-2.0, 100.0)

ID_RE = re.compile(r'[a-z0-9]+(_[a-z0-9]+)*\Z')
HANDLE_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{1,38}\Z')
SHA_RE = re.compile(r'[0-9a-fA-F]{64}\Z')
ELEMENT_RE = re.compile(r'[A-Z][a-z]?\Z')
# a value that looks like a path or a name of the machine: a drive letter, a UNC share, a home or system folder,
# a home shortcut or an environment variable that expands to one
MACHINE_PATH_RE = re.compile(
    r'(?:^|[\s"\'(=,;])[A-Za-z]:[\\/]'                     # C:\ or C:/
    r'|\\\\[^\\\s]+\\'                                     # \\server\share
    r'|(?:^|[\s"\'(=,;])/(?:home|Users|mnt|media|Volumes|root|var|tmp|opt|srv|private|net|data)(?:/|\b)'
    r'|(?:^|[\s"\'(=,;])~[/\\]'                            # ~/ or ~\
    r'|%(?:USERPROFILE|HOMEPATH|HOMEDRIVE|APPDATA|LOCALAPPDATA|USERNAME|TEMP|TMP)%'
    r'|\$(?:HOME|USER|LOGNAME|TMPDIR)\b|\$\{(?:HOME|USER|LOGNAME|TMPDIR)\}',
    re.IGNORECASE)
WINDOWS_ROOTS = ('documents', 'desktop', 'downloads', 'onedrive', 'appdata')


# ---------------------------------------------------------------------------------------------------------------
# the machine's account, read at check time and kept in memory only

def _account_names():
    """The account names of the machine running the check, from the environment: the user variables and the last
    part of the home folder. Read each time, never stored, never written, never put into a problem."""
    names = set()
    for var in ('USERNAME', 'USER', 'LOGNAME'):
        v = os.environ.get(var, '').strip()
        if v:
            names.add(v)
    for var in ('USERPROFILE', 'HOME'):
        v = os.environ.get(var, '').strip().rstrip('\\/')
        if v:
            names.add(re.split(r'[\\/]', v)[-1])
    return {n.lower() for n in names if len(n) >= 2 and n.lower() not in ('root', 'user', 'admin', 'runner')}


def _holds_account(value, accounts):
    low = value.lower()
    tokens = set(re.split(r'[^a-z0-9]+', low))
    for a in accounts:
        if a in tokens or (len(a) >= 4 and a in low):
            return True
    return False


def _looks_like_machine_path(value):
    if MACHINE_PATH_RE.search(value):
        return True
    low = value.lower().replace('\\', '/')
    return any('/%s/' % r in '/' + low for r in WINDOWS_ROOTS) and ('/' in value or '\\' in value)


def _strings(value, where):
    """Every string in a manifest value, with the name of the field that holds it."""
    if isinstance(value, str):
        yield where, value
    elif isinstance(value, dict):
        for k, v in value.items():
            if isinstance(k, str):
                yield '%s (a field name)' % where, k
            yield from _strings(v, '%s.%s' % (where, k) if where else str(k))
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            yield from _strings(v, '%s[%d]' % (where, i))


# ---------------------------------------------------------------------------------------------------------------
# small checks

def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _in_range(p, where, v, bounds, unit):
    if not _is_number(v):
        p.append('%s must be a number (%s)' % (where, unit))
    elif not bounds[0] <= v <= bounds[1]:
        p.append('%s = %g %s is implausible (expected %g to %g %s)' % (where, v, unit, bounds[0], bounds[1], unit))


def _fields(p, where, d, required, optional):
    if not isinstance(d, dict):
        p.append('%s must be an object (a JSON {...})' % where)
        return False
    for k in required:
        if k not in d:
            p.append('%s: the field %r is missing' % (where, k))
    for k in d:
        if k not in required and k not in optional:
            p.append('%s: unknown field %r (the fields are %s)' % (where, k, ', '.join(required + optional)))
    return True


def _text(p, where, v):
    if not isinstance(v, str) or not v.strip():
        p.append('%s must be a non-empty text' % where)
        return False
    return True


def path_problem(rel):
    """Why ``rel`` is not a plain relative path inside the data folder, or '' if it is one. A plain relative path
    uses forward slashes, has no drive, share or root, and no '.' or '..' part."""
    if not isinstance(rel, str) or not rel.strip():
        return 'is not a non-empty text'
    if rel != rel.strip():
        return 'has spaces at its ends'
    if '\\' in rel:
        return 'holds a backslash (use forward slashes, relative to the data folder)'
    if rel.startswith('//'):
        return 'is a UNC or network path (it must be relative to the data folder)'
    if rel.startswith('/'):
        return 'is an absolute path (it must be relative to the data folder)'
    if re.match(r'[A-Za-z]:', rel):
        return 'starts with a drive letter (it must be relative to the data folder)'
    if ':' in rel:
        return "holds a ':' (a drive, a stream or a URL; it must be a plain relative path)"
    if rel.startswith('~'):
        return "starts with '~' (a home folder; it must be relative to the data folder)"
    parts = rel.split('/')
    if '..' in parts:
        return "holds '..' (it must stay inside the data folder)"
    if '.' in parts or '' in parts:
        return "has an empty or '.' part (write it plainly, e.g. blanks/a.mca)"
    return ''


# ---------------------------------------------------------------------------------------------------------------
# the form

def load(manifest):
    """The manifest as a dict: ``manifest`` itself if it is one, else the JSON file it names (read only)."""
    if isinstance(manifest, dict):
        return manifest
    with open(manifest, 'r', encoding='utf-8') as f:
        return json.load(f)


def check_form(manifest):
    """The problems of the manifest's form and stated metadata, without reading any data file."""
    p = []
    m = manifest
    if not _fields(p, 'the manifest', m, TOP_REQUIRED, TOP_OPTIONAL):
        return p
    if m.get('schema_version') != SCHEMA_VERSION:
        p.append('schema_version must be %d (this check reads version %d), not %r'
                 % (SCHEMA_VERSION, SCHEMA_VERSION, m.get('schema_version')))
    if 'id' in m and (not isinstance(m['id'], str) or not ID_RE.match(m['id'])):
        p.append('id must be a short lower-case name (letters, digits and single underscores), e.g. "sdd_blanks_10kev"')
    if 'contributor' in m:
        c = m['contributor']
        if isinstance(c, str) and '@' in c:
            p.append('contributor looks like an e-mail address: give a handle instead (no name, no e-mail)')
        elif not isinstance(c, str) or not HANDLE_RE.match(c):
            p.append('contributor must be a handle: 2 to 39 letters, digits, "-" or "_", no spaces '
                     '(no name, no e-mail)')
    if 'kind' in m and m['kind'] not in KINDS:
        p.append('kind %r is not one of %s' % (m['kind'], ', '.join(KINDS)))
    for k in ('title', 'experiment', 'note'):
        if k in m:
            _text(p, k, m[k])
    if 'elements' in m:
        els = m['elements']
        if not isinstance(els, list) or not all(isinstance(e, str) and ELEMENT_RE.match(e) for e in els):
            p.append('elements must be a list of element symbols, e.g. ["Br", "Zn"]')
    if 'publish_derived' in m and not isinstance(m['publish_derived'], bool):
        p.append('publish_derived must be true or false: whether numbers derived from the data may be published')

    for part, (req, opt) in PARTS.items():
        if part in m and _fields(p, part, m[part], req, opt):
            d = m[part]
            for k in ('note', 'type', 'model', 'mode', 'method', 'licence'):
                if k in d:
                    _text(p, '%s.%s' % (part, k), d[k])
    det, beam, ro, cal, terms = (m.get(k) if isinstance(m.get(k), dict) else {} for k in
                                 ('detector', 'beam', 'readout', 'calibration', 'terms'))
    if 'channels' in det:
        if not isinstance(det['channels'], int) or isinstance(det['channels'], bool):
            p.append('detector.channels must be a whole number')
        else:
            _in_range(p, 'detector.channels', det['channels'], CHANNELS, 'channels')
    if 'elements' in det and (not isinstance(det['elements'], int) or isinstance(det['elements'], bool)
                              or not 1 <= det['elements'] <= 64):
        p.append('detector.elements must be a whole number from 1 to 64 (the detector elements)')
    beam_kev = beam.get('energy_keV')
    if 'energy_keV' in beam:
        _in_range(p, 'beam.energy_keV', beam_kev, BEAM_KEV, 'keV')
    for k in ('live_time_s', 'real_time_s'):
        if k in ro:
            _in_range(p, 'readout.%s' % k, ro[k], TIME_S, 's')
    if _is_number(ro.get('live_time_s')) and _is_number(ro.get('real_time_s')) \
            and ro['live_time_s'] > ro['real_time_s'] * 1.001:
        p.append('readout.live_time_s is longer than readout.real_time_s (the live time is part of the real time)')
    if 'gain_keV_per_channel' in cal:
        _in_range(p, 'calibration.gain_keV_per_channel', cal['gain_keV_per_channel'], GAIN_KEV, 'keV per channel')
    if 'offset_keV' in cal:
        _in_range(p, 'calibration.offset_keV', cal['offset_keV'], OFFSET_KEV, 'keV')
    if 'quadratic_keV' in cal and not (_is_number(cal['quadratic_keV']) and abs(cal['quadratic_keV']) < 1e-4):
        p.append('calibration.quadratic_keV must be a small number (keV per channel squared, under 1e-4)')
    if 'access' in terms and terms['access'] not in ACCESS:
        p.append('terms.access %r is not one of %s' % (terms['access'], ', '.join(ACCESS)))

    files = m.get('files')
    if 'files' in m:
        if not isinstance(files, list) or not files:
            p.append('files must be a non-empty list')
            files = []
    seen = {}
    for i, f in enumerate(files or ()):
        where = 'files[%d]' % i
        if not _fields(p, where, f, FILE_REQUIRED, FILE_OPTIONAL):
            continue
        if 'path' in f:
            why = path_problem(f['path'])
            if why:
                p.append('%s.path %s' % (where, why))
            elif f['path'].lower() in seen:
                p.append('%s.path is the same file as files[%d].path' % (where, seen[f['path'].lower()]))
            else:
                seen[f['path'].lower()] = i
        if 'sha256' in f and (not isinstance(f['sha256'], str) or not SHA_RE.match(f['sha256'])):
            p.append('%s.sha256 must be 64 hexadecimal characters (the SHA-256 of the file)' % where)
        if 'format' in f and f['format'] not in FORMATS:
            p.append('%s.format %r is not one of %s (detector images are not taken)'
                     % (where, f['format'], ', '.join(FORMATS)))
        for key in ('truth', 'reference'):
            if key in f and _fields(p, '%s.%s' % (where, key), f[key], (), TRUTH_FIELDS):
                t = f[key]
                for k in ('line', 'unit', 'source', 'note'):
                    if k in t:
                        _text(p, '%s.%s.%s' % (where, key, k), t[k])
                if 'energy_keV' in t:
                    _in_range(p, '%s.%s.energy_keV' % (where, key), t['energy_keV'], LINE_KEV, 'keV')
                    if _is_number(t['energy_keV']) and _is_number(beam_kev) and t['energy_keV'] >= beam_kev:
                        p.append('%s.%s.energy_keV is at or above beam.energy_keV: a fluorescence line lies '
                                 'below the beam energy' % (where, key))
                for k in ('amount', 'uncertainty'):
                    if k in t and not (_is_number(t[k]) and t[k] >= 0):
                        p.append('%s.%s.%s must be a number, zero or more' % (where, key, k))
        kind = m.get('kind')
        stated = [f.get(k) for k in ('truth', 'reference') if isinstance(f.get(k), dict)]
        if kind in ('real_lines', 'series', 'detector_response') and not any('line' in t for t in stated):
            p.append('%s: a %s file states its line (truth.line or reference.line)' % (where, kind))
        if kind == 'standard' and not (isinstance(f.get('reference'), dict) and 'amount' in f['reference']):
            p.append('%s: a standard gives its certified amount (reference.amount)' % where)
        if kind == 'blanks' and any('line' in t for t in stated):
            p.append('%s: a blank has no line; use kind "real_lines" for spectra with a line' % where)

    # privacy: no field may hold a machine path or the account name of the machine running the check
    accounts = _account_names()
    for where, s in _strings(m, ''):
        if not where.endswith('.path') and _looks_like_machine_path(s):
            p.append('%s looks like a path of a machine: give no local paths in a manifest' % where)
        if accounts and _holds_account(s, accounts):
            p.append('%s holds the account name of the machine running the check: remove it' % where)
    return p


# ---------------------------------------------------------------------------------------------------------------
# the files

def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


# numbers as the reader parses them (lss_core.numbers.spec_number): an int for an integer, else a float
_INT = re.compile(r'[+-]?\d+\Z')
_FLOAT = re.compile(r'[+-]?(?:\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)\Z')


def _number(token):
    if _INT.match(token):
        return int(token)
    if _FLOAT.match(token):
        return float(token)
    raise ValueError('not a number')            # the token itself is not repeated: it is the file's text


def read_mca_blocks(path):
    """The blocks of a SPEC MCA file, one dict per ``#S`` block that holds a spectrum:
    ``{'scan': the #S line's words after '#S', 'counts': [...], 'chann': [...] or None, 'calib': [...] or None}``.

    The format, as the reader reads it (``mca_routines.mcaread``): the file starts with ``#F``; a block starts at
    a ``#S`` line; header lines follow (``#@CHANN n first last step``, ``#@CALIB a b c``, and others, not read
    here; ``#@CHANNEL`` names a detector element and is not ``#@CHANN``); the spectrum starts on the line that
    begins with ``@A`` and continues on the lines that follow, each ending in a backslash but the last, up to a
    blank line. A file that does not start with ``#F`` holds no block (``[]``). A token in the spectrum that is
    not a number raises ValueError, as it does in the reader.

    Where the reader is stricter, this parser also ends a spectrum at the end of the file or at the next ``#``
    line (the reader needs the blank line), and reads a one-line spectrum whole (the reader drops that line's
    last two characters, taking them for a continuation)."""
    with open(path, 'r', encoding='utf-8') as f:
        lines = f.read().splitlines()
    if not lines or not lines[0].startswith('#F'):
        return []
    out, i = [], 0
    while i < len(lines):
        if not lines[i].startswith('#S'):
            i += 1
            continue
        block = {'scan': lines[i][2:].strip(), 'counts': None, 'chann': None, 'calib': None}
        i += 1
        while i < len(lines) and not lines[i].startswith(('@A', '#S')):
            ln = lines[i]
            if ln.startswith('#@CHANN') and not ln.startswith('#@CHANNEL'):
                block['chann'] = [_number(t) for t in ln[7:].split()]
            elif ln.startswith('#@CALIB'):
                block['calib'] = [_number(t) for t in ln[7:].split()]
            i += 1
        if i < len(lines) and lines[i].startswith('@A'):
            counts = []
            ln = lines[i][2:]
            while True:
                ln = ln.rstrip()
                more = ln.endswith('\\')
                counts += [_number(t) for t in (ln[:-1] if more else ln).split()]
                i += 1
                if i >= len(lines) or not lines[i].strip() or lines[i].startswith('#'):
                    break
                ln = lines[i]
            block['counts'] = counts
            out.append(block)
    return out


def _read_mca(path):
    """The spectra of a SPEC MCA file, as lists of counts (``read_mca_blocks``; nothing is kept)."""
    return [b['counts'] for b in read_mca_blocks(path)]


def _read_csv(path):
    """(energies, counts) of a two-column table: '#' comment lines, one header line, then energy_keV,counts."""
    e, c = [], []
    header = False
    with open(path, 'r', encoding='utf-8') as f:
        for n, line in enumerate(f, 1):
            s = line.strip()
            if not s or s.startswith('#'):
                continue
            cells = [x.strip() for x in s.split(',')]
            if len(cells) != 2:
                raise ValueError('line %d has %d columns, not 2 (energy_keV,counts)' % (n, len(cells)))
            try:
                a, b = float(cells[0]), float(cells[1])
            except ValueError:
                if header or e:
                    raise ValueError('line %d is not two numbers' % n) from None
                header = True
                continue
            e.append(a)
            c.append(b)
    return e, c


def _counts_problems(where, spectra, det):
    p = []
    if not spectra:
        return ['%s holds no spectrum' % where]
    for j, y in enumerate(spectra):
        w = where if len(spectra) == 1 else '%s, spectrum %d' % (where, j + 1)
        if not CHANNELS[0] <= len(y) <= CHANNELS[1]:
            p.append('%s has %d channels (expected %d to %d)' % (w, len(y), CHANNELS[0], CHANNELS[1]))
        if isinstance(det.get('channels'), int) and len(y) != det['channels']:
            p.append('%s has %d channels, not the %d of detector.channels' % (w, len(y), det['channels']))
        bad = [v for v in y if not _is_number(v)]
        if bad:
            p.append('%s holds counts that are not numbers' % w)
            continue
        if any(v < 0 for v in y):
            p.append('%s holds negative counts' % w)
        if any(v != int(v) for v in y):
            p.append('%s holds counts that are not whole numbers (raw counts are wanted)' % w)
        if y and max(y) > COUNTS_MAX:
            p.append('%s holds a channel above %g counts' % (w, COUNTS_MAX))
        if not any(v > 0 for v in y):
            p.append('%s holds no counts at all' % w)
    return p


def check_files(manifest, data_root):
    """The problems of the files: each inside data_root, readable, with its stated hash, in its stated format
    and with plausible contents. Reads only."""
    p = []
    root = Path(data_root)
    if not root.is_dir():
        return ['the data folder given to the check is not a folder']
    root = root.resolve()
    det = manifest.get('detector') if isinstance(manifest.get('detector'), dict) else {}
    for i, f in enumerate(manifest.get('files') or ()):
        if not isinstance(f, dict) or not isinstance(f.get('path'), str) or path_problem(f['path']):
            continue                      # its form is already reported
        where = 'files[%d] (%s)' % (i, PurePosixPath(f['path']).name)
        target = root.joinpath(*f['path'].split('/'))
        try:
            real = target.resolve()
        except (OSError, RuntimeError):
            p.append('%s cannot be resolved' % where)
            continue
        if real != root and root not in real.parents:
            p.append('%s leads outside the data folder (through a link)' % where)
            continue
        if not real.is_file():
            p.append('%s is not a file in the data folder (missing, or a folder)' % where)
            continue
        try:
            digest = _sha256(real)
        except OSError:
            p.append('%s cannot be read' % where)
            continue
        if isinstance(f.get('sha256'), str) and SHA_RE.match(f['sha256']) and digest != f['sha256'].lower():
            p.append('%s: the SHA-256 does not match (the file differs from the one described)' % where)
            continue
        fmt = f.get('format')
        try:
            if fmt == 'mca':
                spectra = _read_mca(real)
                if not spectra:
                    p.append('%s is not an MCA file the reader can read (no spectrum found)' % where)
                    continue
                p += _counts_problems(where, spectra, det)
            elif fmt == 'csv':
                e, c = _read_csv(real)
                if not e:
                    p.append('%s holds no rows' % where)
                    continue
                if any(b <= a for a, b in zip(e, e[1:])):
                    p.append('%s: the energies do not increase from row to row' % where)
                if min(e) < CSV_KEV[0] or max(e) > CSV_KEV[1]:
                    p.append('%s: energies from %g to %g keV are implausible (expected %g to %g keV)'
                             % (where, min(e), max(e), CSV_KEV[0], CSV_KEV[1]))
                p += _counts_problems(where, [c], {})
        except RuntimeError as ex:
            p.append('%s cannot be checked: %s' % (where, ex))
        except (OSError, UnicodeDecodeError):
            p.append('%s cannot be read as text (%s)' % (where, fmt))
        except Exception as ex:          # the reader's parser on a malformed file
            p.append('%s cannot be read as %s (%s)' % (where, fmt, type(ex).__name__ if fmt == 'mca' else ex))
    return p


def check(manifest, data_root):
    """Every problem of a contribution, in plain words: the manifest's form and metadata, then its files under
    data_root. An empty list: the contribution is good. ``manifest`` is a dict or the path of its JSON file.
    Reads only; writes nothing."""
    try:
        m = load(manifest)
    except (OSError, ValueError) as ex:
        return ['the manifest cannot be read as JSON (%s)' % type(ex).__name__]
    p = check_form(m)
    if isinstance(m, dict):
        p += check_files(m, data_root)
    return p


# ---------------------------------------------------------------------------------------------------------------
# the registry

def register(manifest):
    """The ``fitbench.registry.DataSource`` of a manifest whose form is good: status 'contributions', the data
    held by the contributor. Raises ValueError with the problems otherwise. Reads no data file."""
    from fitbench.registry import DataSource
    m = load(manifest)
    p = check_form(m)
    if p:
        raise ValueError('the manifest is not good:\n- ' + '\n- '.join(p))
    n = len(m['files'])
    lines = sorted({t['line'] for f in m['files'] for t in (f.get('truth'), f.get('reference'))
                    if isinstance(t, dict) and 'line' in t})
    today = 'Contributed by %s: %d file%s (%s, beam %g keV%s), held by the contributor, not in the repository.' % (
        m['contributor'], n, '' if n == 1 else 's', m['detector']['type'], m['beam']['energy_keV'],
        ', lines ' + ', '.join(lines) if lines else '')
    return DataSource(id='contrib_' + m['id'], label=m.get('title') or KINDS[m['kind']].rstrip('.'),
                      truth=TRUTH[m['kind']], today=today, status='contributions')


def main(argv=None):
    """python -m fitbench.contrib MANIFEST DATA_FOLDER: print the problems, exit 1 if there are any."""
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print('usage: python -m fitbench.contrib MANIFEST.json DATA_FOLDER')
        return 2
    p = check(argv[0], argv[1])
    for x in p:
        print('- ' + x)
    print('the contribution is good' if not p else '%d problem%s' % (len(p), '' if len(p) == 1 else 's'))
    return 1 if p else 0


if __name__ == '__main__':
    sys.exit(main())
