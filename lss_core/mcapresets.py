"""MCA fit presets (#636: the spec of the MCA fit options as presets), without Qt.

A preset is one dict (``SCHEMA_VERSION`` 1) that holds every choice of an MCA fit that the Fit options panel
offers: the sum fit's shape, background and escape handling (``sum``), the line model's tail, step and pulls
(``line``) and the per-element background with its held scatter (``background``). Six built-in presets, and the
user's own (a dict of name -> preset kept in a preference), are chosen in the panel. Built-in ``gauss`` is
exactly today's window defaults, so the default preset changes no output number.

This module is the stand-in until fitbench's ``fitcore.presets`` is synced (gidder's sync): ``source()`` returns
that module when it exists, and the lists below are then read from it.

``support(preset)`` says, for each component, whether the reader's present fit code can fit it (None) or why not
(``WAITS``). A preset that cannot be fitted can still be chosen, edited and saved; ``to_legacy`` then gives the
options of today's fit with words naming what was replaced, so that a fit never refuses.
"""
import copy
import json

SCHEMA_VERSION = 1
TERMS = ('constant', 'slope', 'curvature', 'cubic')
LEGACY_TERMS = {
    'none': (),
    'constant': ('constant',),
    'linear': ('constant', 'slope'),
    'quadratic': ('constant', 'slope', 'curvature'),
    'cubic': ('constant', 'slope', 'curvature', 'cubic'),
}
WAITS = "waits for fitbench's presets (gidder's sync)"
SHAPES = ('gaussian', 'lorentzian', 'pseudo-voigt')
WIDTHS = ('auto', 'detector', 'sum')
ESCAPES = ('none', 'strip', 'auto', 'fit')
SOURCES = ('own', 'scale', 'held')
OTHER_LINES = ('family', 'none')
_STAND_IN = ' (stand-in text until fitbench\'s presets are synced)'

DEFAULT = 'tail-scatter'
TODAY = 'gauss'
DETECTORS = ()


def source():
    """fitbench's presets module (``lss_core.fitcore.presets``) when it is importable, else None."""
    try:
        from lss_core.fitcore import presets
        return presets
    except ImportError:
        return None


def _today():
    return {
        'meta': {'name': 'gauss', 'kind': 'built-in', 'version': SCHEMA_VERSION, 'fitcore': '', 'note': '',
                 'id': 'gauss'},
        'sum': {'shape': 'gaussian', 'terms': list(LEGACY_TERMS['quadratic']), 'half_width_kev': 0.0,
                'fixed_fwhm_kev': 0.0, 'width': 'auto', 'noise_kev': 0.12, 'escape': 'strip', 'n_peaks': 1,
                'max_peaks': 3, 'min_prominence': 5.0, 'fix_centres': False},
        'line': {'tail': {'on': False, 'held': False}, 'step': {'on': False, 'held': False},
                 'pull_centre_ev': 15.0, 'pull_fwhm_ev': 15.0, 'fwhm_bounds_kev': [0.03, 0.5]},
        'background': {'source': 'own', 'terms': ['constant', 'slope'],
                       'scatter': {'on': False, 'elastic': False, 'compton': False, 'rate_blur': False,
                                   'detector': None, 'law_file': None, 'other_lines': 'family'}},
    }


def _make_built_ins():
    gauss = _today()
    step = copy.deepcopy(gauss)
    step['line']['step'] = {'on': True, 'held': True}
    tail = copy.deepcopy(gauss)
    tail['line']['tail'] = {'on': True, 'held': True}
    tail['line']['step'] = {'on': True, 'held': True}
    gs = copy.deepcopy(gauss)
    gs['background']['scatter'].update(on=True, elastic=True, compton=True, other_lines='family')
    ts = copy.deepcopy(tail)
    ts['background'] = copy.deepcopy(gs['background'])
    tsr = copy.deepcopy(ts)
    tsr['background']['scatter'].update(rate_blur=True, detector=None)
    labels = [
        ('gauss', "Gaussian, straight background (today's fit)", gauss),
        ('gauss-step', 'Gaussian + step', step),
        ('tail', 'Tail (Hypermet)', tail),
        ('gauss-scatter', 'Gaussian, scatter held', gs),
        ('tail-scatter', 'Tail, scatter held (default at the release)', ts),
        ('tail-scatter-rate', 'Tail, scatter held with the rate blur', tsr),
    ]
    tips = {
        'gauss': ("Today's fit, as the window has had it: Gaussian peaks on a quadratic background in the sum "
                  "fit and a straight background in the per-element fit. Chosen so that nothing changes for "
                  "someone who does not touch the options" + _STAND_IN),
        'gauss-step': ("Gaussian peaks plus a step (the shelf a photopeak leaves on its low side), held in "
                       "proportion to its line, so that the background is not asked to fit the shelf" + _STAND_IN),
        'tail': ("Hypermet line shape: a Gaussian with a low-side tail and a step, both held in proportion to "
                 "the line, as the detector's incomplete charge collection makes them" + _STAND_IN),
        'gauss-scatter': ("Gaussian peaks, with the elastic and Compton scatter peaks held as part of the "
                          "background instead of fitted free, so that a fluorescence line under them is not "
                          "mistaken for scatter" + _STAND_IN),
        'tail-scatter': ("The Hypermet tail and step with the scatter held: the preset at the release, which "
                         "describes the spectrum with the fewest free numbers" + _STAND_IN),
        'tail-scatter-rate': ("Tail and held scatter, with the detector's count-rate blur applied to the "
                              "scatter: for runs at a high count rate" + _STAND_IN),
    }
    out = []
    for pid, lab, p in labels:
        p['meta'] = {'name': pid, 'kind': 'built-in', 'version': SCHEMA_VERSION, 'fitcore': '', 'note': lab,
                     'id': pid}
        out.append(p)
    return out, tips, {pid: lab for pid, lab, _ in labels}


BUILT_IN, BUILT_IN_TIPS, _LABELS = _make_built_ins()

COMPONENTS = [
    {'name': 'sum', 'label': 'Sum fit', 'group': 'sum',
     'tooltip': 'How the sum of the spectra is fitted: line shape, polynomial background, width and escape '
                'handling, and how many peaks to look for.',
     'params': ['sum.shape', 'sum.terms', 'sum.half_width_kev', 'sum.fixed_fwhm_kev', 'sum.width', 'sum.noise_kev',
                'sum.escape', 'sum.n_peaks', 'sum.max_peaks', 'sum.min_prominence', 'sum.fix_centres'],
     'needs': [], 'parent': None},
    {'name': 'line', 'label': 'Line model', 'group': 'line',
     'tooltip': "The shape of each element's line in the per-spectrum fits.",
     'params': [], 'needs': [], 'parent': None},
    {'name': 'line.tail', 'label': 'Tail', 'group': 'line',
     'tooltip': "A low-side tail on each line, from charge lost in the detector; held in proportion to the line "
                "so that it is not a free number per line.",
     'params': ['line.tail', 'line.tail.on', 'line.tail.held'], 'needs': [WAITS], 'parent': 'line'},
    {'name': 'line.step', 'label': 'Step', 'group': 'line',
     'tooltip': "A step under each line, from photoelectrons that escape the detector; held in proportion to "
                "the line.",
     'params': ['line.step', 'line.step.on', 'line.step.held'], 'needs': [WAITS], 'parent': 'line'},
    {'name': 'line.pull', 'label': 'Pulls', 'group': 'line',
     'tooltip': "How far a fitted line centre and width may stray from the calibration before the fit is "
                "pulled back, in eV (centre, width); and the allowed range of the width in keV.",
     'params': ['line.pull_centre_ev', 'line.pull_fwhm_ev', 'line.fwhm_bounds_kev'], 'needs': [],
     'parent': 'line'},
    {'name': 'background', 'label': 'Background', 'group': 'background',
     'tooltip': 'Where the per-element fit gets its background: its own polynomial, a scaled copy of the sum '
                "fit's, or one held from the sum fit.",
     'params': ['background.source', 'background.terms'], 'needs': [], 'parent': None},
    {'name': 'background.scatter', 'label': 'Scatter held', 'group': 'background',
     'tooltip': 'Hold the elastic and Compton scatter peaks as part of the background, so that they neither '
                'hide nor mimic a fluorescence line.',
     'params': ['background.scatter', 'background.scatter.on', 'background.scatter.elastic',
                'background.scatter.compton', 'background.scatter.rate_blur', 'background.scatter.detector',
                'background.scatter.law_file', 'background.scatter.other_lines'],
     'needs': [WAITS], 'parent': 'background'},
]

_src = source()
if _src is not None:
    # after the sync, support() and to_legacy() give way to fitcore.presets.validate/to_options
    BUILT_IN = getattr(_src, 'BUILT_IN', BUILT_IN)
    COMPONENTS = getattr(_src, 'COMPONENTS', COMPONENTS)
    DETECTORS = getattr(_src, 'DETECTORS', DETECTORS)
    DEFAULT = getattr(_src, 'DEFAULT', DEFAULT)
    TODAY = getattr(_src, 'TODAY', TODAY)


def _key(text):
    return str(text).strip().lower()


def built_in(id_or_label):
    """A deep copy of the built-in preset with this id or label (case-insensitive), or None."""
    k = _key(id_or_label)
    for p in BUILT_IN:
        pid = p['meta'].get('id', p['meta']['name'])
        if k == _key(pid) or k == _key(_LABELS.get(pid, pid)):
            return copy.deepcopy(p)
    return None


def _num(value, default, words, what, lo=None, hi=None, integer=False):
    try:
        v = float(value)
        if v != v or v in (float('inf'), float('-inf')):
            raise ValueError
        if integer:
            v = int(round(v))
    except (TypeError, ValueError):
        words.append('%s %r is not a number; taken as %g' % (what, value, default))
        return default
    c = v
    if lo is not None and c < lo:
        c = lo
    if hi is not None and c > hi:
        c = hi
    if c != v:
        words.append('%s %g is out of range; taken as %g' % (what, v, c))
    return c


def _choice(value, allowed, default, words, what):
    if value in allowed:
        return value
    words.append('%s %r is not one of %s; taken as %r' % (what, value, ', '.join(map(str, allowed)), default))
    return default


_TRUE = ('true', 'yes', '1')
_FALSE = ('false', 'no', '0')


def _flag(value, default, path, words):
    """A real bool, the ints 0 and 1, or the strings true/false/yes/no/1/0 (any case); else ``default`` and words."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        k = value.strip().lower()
        if k in _TRUE:
            return True
        if k in _FALSE:
            return False
    words.append('%s %r is not true or false; taken as %s' % (path, value, default))
    return default


def _terms(value, default, words, what):
    if not isinstance(value, (list, tuple)):
        words.append('%s is not a list; taken as %s' % (what, ', '.join(default) or 'none'))
        return list(default)
    out = []
    for t in value:
        if t not in TERMS:
            words.append('%s: unknown term %r dropped' % (what, t))
        elif t not in out:
            out.append(t)
    return [t for t in TERMS if t in out]


def validate(preset):
    """(a complete preset, words): missing keys taken from today's (built-in ``gauss``), types coerced, values
    clamped, an unknown term dropped. Each fix is named in the words."""
    words = []
    t = _today()
    p = preset if isinstance(preset, dict) else {}
    out = {}
    m = p.get('meta') if isinstance(p.get('meta'), dict) else {}
    out['meta'] = {'name': str(m.get('name', '')), 'kind': 'built-in' if m.get('kind') == 'built-in' else 'user',
                   'version': SCHEMA_VERSION, 'fitcore': str(m.get('fitcore', '')), 'note': str(m.get('note', ''))}
    if 'id' in m:
        out['meta']['id'] = str(m['id'])
    for sec in ('sum', 'line', 'background'):
        if not isinstance(p.get(sec), dict):
            if sec not in p:
                words.append("'%s' is missing; taken from today's fit" % sec)
            else:
                words.append("'%s' is not a section; taken from today's fit" % sec)
    s = p.get('sum') if isinstance(p.get('sum'), dict) else {}
    ts = t['sum']
    o = {}
    o['shape'] = _choice(s.get('shape', ts['shape']), SHAPES, ts['shape'], words, 'sum.shape')
    o['terms'] = _terms(s.get('terms', ts['terms']), ts['terms'], words, 'sum.terms')
    o['half_width_kev'] = _num(s.get('half_width_kev', 0.0), 0.0, words, 'sum.half_width_kev', lo=0.0)
    o['fixed_fwhm_kev'] = _num(s.get('fixed_fwhm_kev', 0.0), 0.0, words, 'sum.fixed_fwhm_kev', lo=0.0)
    o['width'] = _choice(s.get('width', ts['width']), WIDTHS, ts['width'], words, 'sum.width')
    o['noise_kev'] = _num(s.get('noise_kev', ts['noise_kev']), ts['noise_kev'], words, 'sum.noise_kev', lo=0.0)
    o['escape'] = _choice(s.get('escape', ts['escape']), ESCAPES, ts['escape'], words, 'sum.escape')
    o['n_peaks'] = _num(s.get('n_peaks', ts['n_peaks']), ts['n_peaks'], words, 'sum.n_peaks', lo=0, integer=True)
    o['max_peaks'] = _num(s.get('max_peaks', ts['max_peaks']), ts['max_peaks'], words, 'sum.max_peaks', lo=1,
                          integer=True)
    o['min_prominence'] = _num(s.get('min_prominence', ts['min_prominence']), ts['min_prominence'], words,
                               'sum.min_prominence', lo=0.0)
    o['fix_centres'] = _flag(s.get('fix_centres', ts['fix_centres']), ts['fix_centres'], 'sum.fix_centres', words)
    out['sum'] = o

    li = p.get('line') if isinstance(p.get('line'), dict) else {}
    tl = t['line']
    o = {}
    for name in ('tail', 'step'):
        v = li.get(name) if isinstance(li.get(name), dict) else {}
        o[name] = {'on': _flag(v.get('on', False), False, 'line.%s.on' % name, words),
                   'held': _flag(v.get('held', False), False, 'line.%s.held' % name, words)}
    o['pull_centre_ev'] = _num(li.get('pull_centre_ev', tl['pull_centre_ev']), tl['pull_centre_ev'], words,
                               'line.pull_centre_ev', lo=0.0)
    o['pull_fwhm_ev'] = _num(li.get('pull_fwhm_ev', tl['pull_fwhm_ev']), tl['pull_fwhm_ev'], words,
                             'line.pull_fwhm_ev', lo=0.0)
    fb = li.get('fwhm_bounds_kev', tl['fwhm_bounds_kev'])
    try:
        if not isinstance(fb, (list, tuple)) or len(fb) != 2:
            raise ValueError
        lo, hi = sorted(float(x) for x in fb)
        if not 0 < lo < hi or hi == float('inf'):
            raise ValueError
        if list(fb) != [lo, hi]:
            words.append('line.fwhm_bounds_kev sorted to %g, %g' % (lo, hi))
    except (TypeError, ValueError):
        words.append('line.fwhm_bounds_kev %r is not two numbers with 0 < low < high; taken as %s'
                     % (fb, tl['fwhm_bounds_kev']))
        lo, hi = tl['fwhm_bounds_kev']
    o['fwhm_bounds_kev'] = [lo, hi]
    out['line'] = o

    b = p.get('background') if isinstance(p.get('background'), dict) else {}
    tb = t['background']
    o = {}
    o['source'] = _choice(b.get('source', tb['source']), SOURCES, tb['source'], words, 'background.source')
    o['terms'] = _terms(b.get('terms', tb['terms']), tb['terms'], words, 'background.terms')
    sc = b.get('scatter') if isinstance(b.get('scatter'), dict) else {}
    ts_ = tb['scatter']
    det = sc.get('detector')
    law = sc.get('law_file')
    o['scatter'] = {
        'on': _flag(sc.get('on', False), False, 'background.scatter.on', words),
        'elastic': _flag(sc.get('elastic', False), False, 'background.scatter.elastic', words),
        'compton': _flag(sc.get('compton', False), False, 'background.scatter.compton', words),
        'rate_blur': _flag(sc.get('rate_blur', False), False, 'background.scatter.rate_blur', words),
        'detector': None if det in (None, '') else str(det),
        'law_file': None if law in (None, '') else str(law),
        'other_lines': _choice(sc.get('other_lines', ts_['other_lines']), OTHER_LINES, ts_['other_lines'], words,
                               'background.scatter.other_lines')}
    out['background'] = o
    return out, words


def _legacy_name(terms):
    for name, ts in LEGACY_TERMS.items():
        if tuple(terms) == ts:
            return name
    return None


def support(preset):
    """{component path: None when the reader can fit it, else the reason (``WAITS``)}."""
    p, _ = validate(preset)
    out = {}
    out['sum.terms'] = None if _legacy_name(p['sum']['terms']) else WAITS
    out['line.tail'] = WAITS if p['line']['tail']['on'] else None
    out['line.step'] = WAITS if p['line']['step']['on'] else None
    out['line.pull_centre_ev'] = None
    out['line.pull_fwhm_ev'] = None
    out['line.fwhm_bounds_kev'] = None
    out['background.source'] = None
    b = p['background']
    out['background.terms'] = (None if (b['source'] in ('scale', 'held') or tuple(b['terms']) == ('constant', 'slope'))
                               else WAITS)
    out['background.scatter'] = WAITS if b['scatter']['on'] else None
    return out


def fittable(preset):
    return all(v is None for v in support(preset).values())


def _strip_meta(p):
    q = copy.deepcopy(p)
    q.pop('meta', None)
    return q


def same(a, b):
    """True when two presets are equal, ignoring ``meta``."""
    return _strip_meta(validate(a)[0]) == _strip_meta(validate(b)[0])


def from_legacy(mca_fit, line_options):
    """The preset that holds the options kept in the preferences ``mca_fit`` and ``mca_line_options``
    (either may be None). It is built-in ``gauss`` when they are today's defaults; else it is named 'gauss' too
    (the panel shows it as modified) with the base in ``meta['id']``."""
    from lss_core import fitlines
    from lss_core import preferences
    base = fitlines.DEFAULT_OPTIONS
    mca_fit = mca_fit if isinstance(mca_fit, dict) else None              # junk kept in a preference: today's
    line_options = line_options if isinstance(line_options, dict) else None
    o, _note = fitlines.options_from_saved(mca_fit, base)
    lo = dict(preferences.DEFAULTS['mca_line_options'])
    lo.update(line_options or {})
    p = built_in(TODAY)
    said = (mca_fit or {}).get('background')
    note = ''
    if said is not None and not (isinstance(said, str) and said in LEGACY_TERMS):
        note = "the kept background %r is not one of %s; read as today's" % (said, ', '.join(LEGACY_TERMS))
    if o.background in LEGACY_TERMS:
        p['sum']['terms'] = list(LEGACY_TERMS[o.background])
    p['sum'].update(shape=o.shape, n_peaks=int(o.n_peaks), max_peaks=int(o.max_peaks),
                    min_prominence=float(o.min_prominence), half_width_kev=float(o.window),
                    fixed_fwhm_kev=float(o.fwhm), fix_centres=bool(o.fix_centres))
    width = lo.get('width')
    if width not in WIDTHS:
        width = 'detector' if lo.get('detector_width') else 'auto'
    p['sum']['width'] = width
    p['sum']['noise_kev'] = float(lo.get('noise_kev', 0.12))
    p['sum']['escape'] = fitlines.escape_key(lo.get('strip_escape', True))
    p, _ = validate(p)
    p['meta'] = {'name': 'gauss', 'kind': 'built-in', 'version': SCHEMA_VERSION, 'fitcore': '', 'note': note,
                 'id': 'gauss'}
    return p


def to_legacy(preset):
    """(FitOptions fields, line options, elements extras, words) for the reader's present fit code. Parts it
    cannot fit are replaced by today's values, and the words say which and why (one per reason)."""
    from lss_core import fitlines
    p, words = validate(preset)
    words = list(words)
    sup = support(p)
    s = p['sum']
    if sup['sum.terms']:
        background = fitlines.DEFAULT_OPTIONS.background
        words.append("the sum fit's background terms %s: %s; fitted as %s" % (
            ', '.join(s['terms']) or 'none', sup['sum.terms'], background))
    else:
        background = _legacy_name(s['terms'])
    fields = {'shape': s['shape'], 'background': background, 'n_peaks': s['n_peaks'], 'max_peaks': s['max_peaks'],
              'min_prominence': s['min_prominence'], 'window': s['half_width_kev'], 'fwhm': s['fixed_fwhm_kev'],
              'fix_centres': s['fix_centres']}
    line_opts = {'width': s['width'], 'noise_kev': s['noise_kev'], 'strip_escape': fitlines.ESCAPES[s['escape']]}
    elements = {'background': p['background']['source'],
                'prior_kev': (p['line']['pull_centre_ev'] / 1000.0, p['line']['pull_fwhm_ev'] / 1000.0),
                'fwhm_bounds': tuple(p['line']['fwhm_bounds_kev'])}
    # sum.terms is handled above (the background falls back to today's); the rest are named here
    names = {'line.tail': 'the tail', 'line.step': 'the step', 'background.terms': "the per-element background's terms",
             'background.scatter': 'the held scatter'}
    for key, why in sup.items():
        if why and key in names:
            words.append('%s: %s; fitted without it' % (names[key], why))
    return fields, line_opts, elements, words


def user_names(store):
    return sorted(store or {}, key=lambda n: (n.lower(), n))


def user_match(store, name):
    """The existing user name that ``name`` matches, ignoring case, or None."""
    k = _key(name or '')
    for n in store or {}:
        if _key(n) == k:
            return n
    return None


def _reserved(name):
    return built_in(name) is not None


def save_user(store, name, preset):
    """(the store with ``preset`` kept as ``name``, None), or (the store unchanged, words) when the name is empty
    or is a built-in's id or label. Names match ignoring case: saving 'mine' when 'Mine' exists replaces it under
    the new spelling (the GUI asks first, with ``user_match``)."""
    store = dict(store or {})
    name = (name or '').strip()
    if not name:
        return store, 'a preset needs a name'
    if _reserved(name):
        return store, "'%s' is a built-in preset's name; choose another" % name
    p, _ = validate(preset)
    p['meta'].update(name=name, kind='user')
    p['meta'].pop('id', None)
    old = user_match(store, name)
    if old is not None:
        del store[old]
    store[name] = p
    return store, None


def rename_user(store, old, new):
    store = dict(store or {})
    new = (new or '').strip()
    if old not in store:
        return store, "there is no preset '%s'" % old
    if not new:
        return store, 'a preset needs a name'
    if _reserved(new):
        return store, "'%s' is a built-in preset's name; choose another" % new
    if any(n != old and _key(n) == _key(new) for n in store):
        return store, "a preset '%s' exists already" % new
    p = copy.deepcopy(store.pop(old))
    p.setdefault('meta', {})['name'] = new
    store[new] = p
    return store, None


def delete_user(store, name):
    store = dict(store or {})
    found = user_match(store, name)
    if found is not None:
        del store[found]
    return store


def label(preset, modified):
    m = (preset or {}).get('meta', {})
    pid = m.get('id') if m.get('kind') == 'built-in' else None
    base = _LABELS.get(pid) or m.get('name') or pid or ''
    return base + (' (modified)' if modified else '')


def summary(preset):
    m = (preset or {}).get('meta', {})
    if m.get('kind') == 'built-in':
        return "preset '%s'" % m.get('id', m.get('name', ''))
    return "preset '%s' (user)" % m.get('name', '')


def to_json(preset):
    return json.dumps(preset, sort_keys=True, separators=(',', ':'))


def from_json(text):
    return validate(json.loads(text))[0]
