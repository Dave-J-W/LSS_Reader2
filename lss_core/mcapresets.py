"""MCA fit presets (#636: the spec of the MCA fit options as presets), without Qt: the reader's facade on
``lss_core.fitcore.presets`` (the fit code's module, synced into the reader by #649, gidder's pull request that brought it).

A preset is one dict (``SCHEMA_VERSION`` 2) that holds every choice of an MCA fit that the Fit options panel
offers: the sum fit's shape, background and escape handling (``sum``), the line model's tail, step and pulls
(``line``), the per-element background with its held scatter (``background``), and since schema 2 (#739, piece A of
#736: one fit model for every kind of data) which fit makes which result and the scan's main result (``fit``). Six
built-in presets (``BUILT_IN``: fitcore's seventh, rung 0 'fit-lines', is not offered until the window fits the sum
alone for it, #739's step 9, the one entry), and the
user's own (a dict of name -> preset kept in a preference), are chosen in the panel. Built-in ``gauss`` (``TODAY``) is
the fit before #632's ladder, rung 1; ``DEFAULT``, 'tail-scatter', is the reader's per-element default since #640
(the tail shape with the scatter peak held, ``mcaelements_fit.DEFAULT_SHAPE``/``DEFAULT_SCATTER``), with the window's
old sum fit, so the default preset changes no output number.

From fitcore: the schema and its names, the built-ins with their labels and tips, the components, ``validate`` and
the fits' options (``fitcore.presets.to_options``, which ``mcaelements_fit.fit_elements`` calls on each scan), and
``slow_warning`` (#810: the words where a preset's window can make the fit very slow, else None). The reader's own: the user-preset store, ``from_legacy`` (the options kept before presets), ``same``, ``label``,
``summary``, ``from_json``'s contract (it raises on text that is not a preset) and ``support``.

``support(preset)`` says, for each component, whether the reader can give fitcore what it needs from the preset alone
(None) or why not (``WAITS``). Since #739's step 9 (the one entry, ``fitcore.model``) the window fits each preset's
model and writes its main result's rows, so neither its model nor its main result waits. Since the sync every part is fitted as asked (any background terms, the tail without
its step, shapes free at each point, a single scatter part, other lines 'none'), except the rate blur: no input
count rates reach the per-element fit from the window or the layout yet, so in the reader it always waits, whatever
law the preset names (the seven-element detector's two laws ship since xrf-fitbench #60, ``DETECTORS``; built-in
tail-scatter-rate names the one fitted below the edge). It is then left out, the scatter held
without it, and the words say so, so that a fit never refuses. What a scan lacks (the beam energies, an edge crossed)
is not a wait of the preset: the fit's notes say it. ``edits(preset)`` names the per-element parts in which a preset
differs from its built-in, for the command and the per-element record.
"""
import copy
import json
import os
import re

from lss_core.fitcore import presets as _fp

SCHEMA_VERSION = _fp.SCHEMA_VERSION
TERMS = _fp.TERMS
LEGACY_TERMS = _fp.LEGACY_TERMS
SHAPES = _fp.SHAPES
WIDTHS = tuple(_fp.WIDTHS)                   # the names; fitcore maps them to fit_line_series' detector_width
ESCAPES = tuple(_fp.ESCAPES)                 # the names; fitcore maps them to its strip_escapes
SOURCES = _fp.SOURCES
OTHER_LINES = _fp.OTHER_LINES

# fitcore's built-ins that the window fits as they say: all but rung 0 ('fit-lines', #739), which the window offers
# once it can fit the sum alone for it (#739's step 9, the one entry); until then the window runs the per-element fit beside every sum
BUILT_IN = [p for p in _fp.BUILT_IN if p['fit']['model'] == 'two-models']
MODELS = _fp.MODELS
MAINS = _fp.MAINS
BUILT_IN_TIPS = _fp.BUILT_IN_TIPS
COMPONENTS = _fp.COMPONENTS
DETECTORS = _fp.DETECTORS
DEFAULT = _fp.DEFAULT
TODAY = _fp.TODAY
# #810 (the owner's ruling of 2026-12-22): the words where a preset's window can make the fit very slow, else None;
# the Fit setup's warning, its tooltip and the run's log line quote them
slow_warning = _fp.slow_warning
_LABELS = _fp.LABELS

# the one part of a preset the reader cannot fit from the preset alone (support)
WAITS = "no input count rates reach the fit from the window yet"
# a Fit setup row the window applies from its own setting until the Fit setup tab is that setting's one home (#738's
# B1 moves the preferences into the tab, writing through to them)
WAITS_WINDOW = "the window uses its own setting until the Fit setup tab (#738's B1)"
# the rows of fitcore's WINDOW_PATHS that the window applies: the recommender's switch and the escape's scale
# (fitlines.plan), and since #738 Task 5a the rows the Fit setup sub-tab writes through to the window's own
# preferences and its Data strip (MainWindow.mcaFitSetupChanged)
WINDOW_TAKEN = ('statistics.recommend', 'escape.scale', 'code.legacy_dialog', 'beside.pymca', 'corrections.pileup',
                'corrections.tau_us', 'corrections.sigma_tau_us', 'checks.elements', 'strip.elements',
                'strip.normalise', 'strip.calibration', 'strip.monitor_rule')
# the rows of WINDOW_PATHS that the window does not yet read from the preset
WINDOW_OWN = tuple(p for p in _fp.WINDOW_PATHS if p not in WINDOW_TAKEN)

# support()'s components: every switch of COMPONENTS that a reason could be given for, and the Fit setup rows the
# window takes from its own settings (WINDOW_OWN)
_SUPPORT_PATHS = ('sum.terms', 'line.tail', 'line.step', 'line.pull_centre_ev', 'line.pull_fwhm_ev',
                  'line.fwhm_bounds_kev', 'background.source', 'background.terms', 'background.scatter.elastic',
                  'background.scatter.compton', 'background.scatter.rate_blur', 'background.scatter.other_lines',
                  'fit.model', 'fit.main') + WINDOW_OWN

# the Fit setup tab's rows that came after the panel (#738 A1b): edits() names them by their labels
A1B_PATHS = _fp.TAB_ONLY
# the line's rows read only with the tail on, and only with the step on (``edits``)
TAIL_ROWS = ('line.free_share', 'line.free_length', 'line.pull_share', 'line.pull_length_ev', 'line.pull_target')
STEP_ROWS = ('line.free_step',)

# the sum fit's FitOptions fields a preset sets (to_legacy's first part)
FIT_FIELDS = ('shape', 'background', 'terms', 'n_peaks', 'max_peaks', 'min_prominence', 'window', 'fwhm',
              'fix_centres')


def source():
    """the fit code's presets module (``lss_core.fitcore.presets``), which this module is built on."""
    return _fp


def _key(text):
    return str(text).strip().lower()


def built_in(id_or_label):
    """A deep copy of the built-in preset with this id or label (case-insensitive), or None."""
    return _fp.built_in(id_or_label)


def validate(preset):
    """(a complete preset, words): ``fitcore.presets.validate`` wholly. Missing keys are taken from today's (built-in
    ``gauss``), types coerced, values clamped (a huge integer is not a number), an unknown term dropped, a shape that
    is off held; each fix is named in the words. The built-ins' ids and labels match in any case (``built_in``)."""
    return _fp.validate(preset)


def support(preset):
    """{component path: None where the reader can fit it as asked, else the reason (``WAITS``)}. Since fitcore's
    presets are synced every part is fitted as asked; only the rate blur waits, wherever the scatter is held with it,
    whatever detector or law file the preset names: the window and the layout pass the per-element fit no input count
    rates yet (it is then left out, as tail-scatter). A script that passes 'rate' and a law
    still reaches fitcore's rate blur (``mcaelements_fit.preset_options``); there a law file that cannot be read, or
    a scan with no rates, is said by the fit's notes (``fitcore.presets.to_options``)."""
    p, _ = validate(preset)
    out = dict.fromkeys(_SUPPORT_PATHS)
    sc = p['background']['scatter']
    if sc['on'] and sc['rate_blur']:
        out['background.scatter.rate_blur'] = WAITS
    for row in _fp.OPTIONS:
        if row.path in WINDOW_OWN and _fp._leaf(p, row.path) != row.default:
            out[row.path] = WAITS_WINDOW
    return out


def start_id():
    """The built-in the window starts at, and goes back to: ``DEFAULT`` where the reader can fit it (since #640),
    else ``TODAY``."""
    return DEFAULT if fittable(built_in(DEFAULT)) else TODAY


def fittable(preset):
    return all(v is None for v in support(preset).values())


def base_of(preset):
    """The built-in a preset is compared with: its ``meta['id']`` where that is a built-in's id, else ``DEFAULT``
    (a user's preset, which keeps no id)."""
    pid = ((preset or {}).get('meta') or {}).get('id') if isinstance(preset, dict) else None
    ids = [b['meta']['id'] for b in BUILT_IN]
    return built_in(pid if pid in ids else DEFAULT)


def _ev(v):
    return '%g' % v if v else 'none'


def edits(preset):
    """The per-element parts in which ``preset`` differs from its built-in (``base_of``), in short words, in a fixed
    order: the line's tail and step, the held scatter, the background's source and terms, the pulls, the FWHM's
    bounds, then the fit section's model and main result (#739), then the Fit setup tab's later rows by their labels
    (``A1B_PATHS``, #738), leaving out a part's own rows where that part is off, as the scatter's are left out
    without the scatter: nothing reads them there (``TAIL_ROWS`` without the tail, ``STEP_ROWS`` without the step;
    fitcore's ``line_shape`` and the tail length's pull read them only with the tail on; since #773 the built-ins'
    tail frees its length and pulls it, so a preset with the tail off differs from them in those rows alone). [] for
    an unedited built-in (and the default). The sum section is not named here: Fit lines' command
    describes the sum fit itself. For the command and the per-element record (``fitlines.elements_extra_words``)."""
    p, _ = validate(preset)
    b, _ = validate(base_of(p))
    li, bl = p['line'], b['line']
    out = []
    tail, step, btail, bstep = li['tail'], li['step'], bl['tail'], bl['step']
    if tail['on'] != btail['on']:
        out.append(('tail' if tail['held'] else 'tail free') if tail['on'] else 'no tail')
    elif tail['on'] and tail['held'] != btail['held']:
        out.append('tail held' if tail['held'] else 'tail free')
    if step['on'] != bstep['on']:
        if step['on']:
            out.append('step' if step['held'] else 'step free')
        else:
            out.append('tail without step' if tail['on'] else 'no step')
    elif step['on'] and step['held'] != bstep['held']:
        out.append('step held' if step['held'] else 'step free')
    sc, bs = p['background']['scatter'], b['background']['scatter']
    if sc['on'] != bs['on']:
        out.append('scatter held' if sc['on'] else 'no scatter')
    if sc['on']:
        # what the base holds, or with no scatter in the base what a built-in holding it does: both parts, family
        ref = bs if bs['on'] else dict(bs, elastic=True, compton=True, rate_blur=False, detector=None, law_file=None,
                                       other_lines='family')
        parts = (sc['elastic'], sc['compton'])
        if parts != (ref['elastic'], ref['compton']):
            out.append({(True, False): 'scatter: elastic only', (False, True): 'scatter: Compton only',
                        (False, False): 'scatter: no part', (True, True): 'scatter: elastic and Compton'}[parts])
        if sc['other_lines'] != ref['other_lines']:
            out.append('other lines: %s' % sc['other_lines'])
        if sc['rate_blur'] != ref['rate_blur']:
            out.append('rate blur' if sc['rate_blur'] else 'no rate blur')
        if sc['rate_blur'] and (sc['detector'], sc['law_file']) != (ref['detector'], ref['law_file']):
            # the file first: fitcore uses the file's law where a preset gives both (built-in tail-scatter-rate
            # names the shipped detector, so a law file put in its place keeps that detector beside it)
            out.append('rate law: %s' % ('file %s' % os.path.basename(sc['law_file']) if sc['law_file'] else
                                         'detector %s' % sc['detector'] if sc['detector'] else 'none'))
    bg, bb = p['background'], b['background']
    if bg['source'] != bb['source']:
        out.append('background: %s' % bg['source'])
    if bg['terms'] != bb['terms']:
        out.append('terms: %s' % (', '.join(bg['terms']) or 'none'))
    pulls = (li['pull_centre_ev'], li['pull_fwhm_ev'])
    if pulls != (bl['pull_centre_ev'], bl['pull_fwhm_ev']):
        out.append('pulls: none' if not any(pulls) else 'pulls: %s/%s eV' % tuple(_ev(v) for v in pulls))
    if li['fwhm_bounds_kev'] != bl['fwhm_bounds_kev']:
        out.append('FWHM bounds: %g-%g eV' % tuple(1000 * v for v in li['fwhm_bounds_kev']))
    if p['fit']['model'] != b['fit']['model']:
        out.append('model: %s' % p['fit']['model'])
    if p['fit']['main'] != b['fit']['main']:
        out.append('main result: %s' % p['fit']['main'])
    unread = (TAIL_ROWS if not tail['on'] else ()) + (STEP_ROWS if not step['on'] else ())
    for row in _fp.OPTIONS:              # the Fit setup tab's rows (#738 A1b), by their labels
        if row.path in A1B_PATHS and row.path not in unread and _fp._leaf(p, row.path) != _fp._leaf(b, row.path):
            v = _fp._leaf(p, row.path)
            if row.filed:                # #738 A1c: from file, or the value pinned
                v = 'from file' if v.get('mode') == 'file' else v.get('value')
            out.append('%s: %s' % (row.label.split(' (')[0].lower(), 'blank' if v is None else
                                   ('on' if v else 'off') if isinstance(v, bool) else
                                   '-'.join('%g' % t for t in v) if isinstance(v, (list, tuple)) else v))
    return out


def _strip_meta(p):
    q = copy.deepcopy(p)
    q.pop('meta', None)
    return q


def _strip_noise(p):
    q = _strip_meta(p)
    q['sum'].pop('noise_kev', None)         # the detector's noise is the window's, not the method's (#636)
    return q


def _strip_unread(p):
    q = _strip_noise(p)
    sc = q['background']['scatter']
    if not (sc.get('on') and sc.get('rate_blur')):
        sc['detector'] = sc['law_file'] = None    # the rate law is read only under the rate blur
    return q


def same(a, b):
    """True when two presets are equal, ignoring ``meta``, ``sum.noise_kev`` (the detector's noise stays the
    window's when a preset is chosen) and the rate law (detector, law file) where the rate blur is off: nothing
    reads it there (``edits`` leaves it out there too). Since xrf-fitbench #60 built-in tail-scatter-rate names the
    seven-element detector's shipped law, so the blur unticked on it is tail-scatter."""
    return _strip_unread(validate(a)[0]) == _strip_unread(validate(b)[0])


def from_legacy(mca_fit, line_options):
    """The preset that holds the options kept in the preferences ``mca_fit`` and ``mca_line_options``
    (either may be None): their sum fit, with the line and background of ``start_id()`` (``DEFAULT`` since #640). It is
    that built-in when they are the window's defaults; else it is named so too (the panel shows it as modified), with
    the base in ``meta['id']``."""
    from lss_core import fitlines
    from lss_core import preferences
    base = fitlines.DEFAULT_OPTIONS
    mca_fit = mca_fit if isinstance(mca_fit, dict) else None              # junk kept in a preference: today's
    line_options = line_options if isinstance(line_options, dict) else None
    o, _note = fitlines.options_from_saved(mca_fit, base)
    lo = dict(preferences.DEFAULTS['mca_line_options'])
    lo.update(line_options or {})
    base_id = start_id()
    p = built_in(base_id)
    said = (mca_fit or {}).get('background')
    note = ''
    if said is not None and not (isinstance(said, str) and said in LEGACY_TERMS):
        note = "the kept background %r is not one of %s; read as today's" % (said, ', '.join(LEGACY_TERMS))
    if o.terms is not None:                 # a set of terms kept with the options (peaks.FitOptions.terms)
        p['sum']['terms'] = [t for t in TERMS if t in o.terms]
    elif o.background in LEGACY_TERMS:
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
    p['meta'] = {'name': base_id, 'kind': 'built-in', 'version': SCHEMA_VERSION, 'fitcore': '', 'note': note,
                 'id': base_id}
    return p


def to_legacy(preset):
    """(FitOptions fields, line options, elements extras, words) for the window's fit code:

    - the fields: ``fitcore.presets.to_options``' sum ``FitOptions``, its ``FIT_FIELDS``: ``terms`` None where the sum's
      terms are a whole polynomial order (``background`` that order, bit for bit the fit of before), else the terms
      themselves with ``background`` the lowest order that holds them (``peaks.background_name`` describes it);
    - the line options: 'width', 'noise_kev' and 'strip_escape' (``fitlines.line_options``' keys);
    - the extras: ``{'preset': the validated preset}``, which ``mcaelements_fit.fit_elements`` turns into the
      per-element fit's ``ElementsOptions`` with ``to_options`` on each scan;
    - the words: the fixes ``validate`` made, and the parts ``support`` names, each fitted without (one per reason):
      tail-scatter-rate fits as tail-scatter in the window."""
    from lss_core import fitlines
    p, words = validate(preset)
    words = list(words)
    s = p['sum']
    fo = _fp.to_options(p).sum['options']
    fields = {k: getattr(fo, k) for k in FIT_FIELDS}
    line_opts = {'width': s['width'], 'noise_kev': s['noise_kev'], 'strip_escape': fitlines.ESCAPES[s['escape']]}
    names = {'background.scatter.rate_blur': ('the rate blur', 'it')}
    names.update({o.path: ('%s %r' % (o.label, _fp._leaf(p, o.path)), 'it') for o in _fp.OPTIONS
                  if o.path in WINDOW_OWN})
    for key, why in support(p).items():
        if why:
            what, without = names.get(key, (key, 'it'))
            words.append('%s: %s; fitted without %s' % (what, why, without))
    return fields, line_opts, {'preset': p}, words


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


# ------------------------------------------------------------------------------- the Fit setup tab's words (#738 B1b)
def _same_value(a, b):
    """Two stored values equal, numbers within a part in 1e9 (a spin box rounds what it shows)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b if isinstance(a, bool) and isinstance(b, bool) else False
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= 1e-9 * max(1.0, abs(float(a)), abs(float(b)))
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_same_value(x, y) for x, y in zip(a, b))
    return a == b


def changed_rows(base, current):
    """The ``OPTIONS`` paths in which ``current`` differs from ``base`` (both validated first), in the table's order.
    A filed row (from file or pinned, ``fitcore.pinned``) compares by its mode only, so that a new file never makes a
    preset Custom (#738's spec, "Behaviour"); a number compares within a part in 1e9."""
    from lss_core.fitcore import pinned as _pin
    b, _ = validate(base)
    c, _ = validate(current)
    out = []
    for row in _fp.OPTIONS:
        x, y = _fp._leaf(b, row.path), _fp._leaf(c, row.path)
        if row.filed:
            if _pin.mode(x) != _pin.mode(y):
                out.append(row.path)
        elif not _same_value(x, y):
            out.append(row.path)
    return out


def _value_words(row, v):
    from lss_core.fitcore import pinned as _pin
    if row.filed:
        return 'pinned' if _pin.mode(v) == 'pinned' else 'from file'
    if v is None:
        return 'blank'
    if isinstance(v, bool):
        return 'on' if v else 'off'
    if isinstance(v, (list, tuple)):
        return ', '.join(str(t) for t in v) if row.kind == 'terms' else '-'.join('%g' % t for t in v)
    if isinstance(v, float):
        return '%g' % v
    return str(v)


def changed_line(base_label, rows, current=None):
    """The Fit setup tab's line under a Custom preset: 'from <base_label> · changed: ' and the rows changed, by their
    short labels (with their values where ``current``, the preset now, is given: 'step off'); at most three, then
    'and N more'."""
    by_path = {o.path: o for o in _fp.OPTIONS}
    cur = validate(current)[0] if current is not None else None
    items = []
    for path in rows:
        row = by_path.get(path)
        name = row.label.split(' (')[0].split(', keV')[0].split(', eV')[0].lower() if row else str(path)
        if row is not None and cur is not None:
            name = '%s %s' % (name, _value_words(row, _fp._leaf(cur, path)))
        items.append(name)
    text = ', '.join(items[:3]) + (' and %d more' % (len(items) - 3) if len(items) > 3 else '')
    return 'from %s · changed: %s' % (base_label, text)


def elements_word(word):
    """Whether ``word`` (one of a fit's words) is the elements' own, about their held scatter: made from one of the
    reader's gate's notes (``mcaelements_fit.GATE_NOTES``: the scatter peak not held, and why; the family's own lines
    missing from the line table), or the preset's own on the scatter (``fitcore.presets``' words opening "the
    scatter:"). ``model_line`` says these in the elements' part, and no other."""
    w = str(word)
    return w.startswith('the scatter:') or any(p.match(w) for p in _gate_patterns())


def _gate_patterns():
    """The gate's note templates as regular expressions (each %s any text), made once."""
    if not _GATE:
        from lss_core import mcaelements_fit
        for t in mcaelements_fit.GATE_NOTES:
            _GATE.append(re.compile('^' + '.+'.join(re.escape(part.replace('%%', '%')) for part in t.split('%s'))
                                    + '$', re.S))
    return _GATE


_GATE = []


def model_line(resolved, notes=None):
    """The Fit setup tab's model line: one paragraph built from what a fit actually used, ``resolved`` (the
    ``fitcore.presets.PresetOptions`` its options came from) and ``notes`` (the fit's notes, a text or a list), never
    from the controls. What was not fitted as asked (``resolved.words``) is said after the model, so that where the
    controls ask for something the code cannot do yet both show; the elements' own words on their held scatter
    (``elements_word``) are said in the elements' part instead, after their scatter, and not at all where no
    elements' part is said (the sum's fit holds no scatter). None: no fit yet."""
    if resolved is None:
        return 'Model: no fit yet; Fit lines fills this line.'
    s = resolved.sum or {}
    fo = s.get('options')
    eo = resolved.elements
    fit = resolved.fit or {}
    extra = resolved.extra or {}
    parts = ['Model: %s; main result: %s.' % (fit.get('model', 'two-models'), fit.get('main', 'sum'))]
    from lss_core.fitcore import target as _target        # #738 Task 5b: Target asked, and the family fitted
    if extra.get('target') or extra.get('family'):       # from file with no family known: each path guesses its own
        parts.append('%s.' % _target.describe(extra.get('target'), extra.get('family')))
    if fo is not None:
        terms = fo.terms if getattr(fo, 'terms', None) else _fp.LEGACY_TERMS.get(fo.background, ())
        width = {None: 'chosen by the fit', True: "the detector's", False: "the series sum's"}.get(
            s.get('detector_width'), str(s.get('detector_width')))
        esc = {False: 'none', True: 'stripped', 'auto': 'auto', 'fit': 'fitted'}.get(s.get('strip_escapes'),
                                                                                   str(s.get('strip_escapes')))
        parts.append('Sum: %s peaks on %s; width %s; Si escape %s; %s weights%s.' % (
            fo.shape, ', '.join(terms) or 'no background term', width, esc,
            'Poisson' if extra.get('poisson', True) else 'data',
            "; the family's lines at the edge: %s" % extra['family'] if extra.get('family') else ''))
    words = [str(w).strip() for w in (resolved.words or ())]
    held = [w[len('the scatter:'):].strip() if w.startswith('the scatter:') else w      # said after "...held:"
            for w in words if w and elements_word(w)]
    held = [w for w in held if w]
    words = [w for w in words if w and not elements_word(w)]
    if eo is not None and fit.get('model') != 'fit-lines':
        shape = {'gauss': 'a Gaussian', 'gtail': 'a Gaussian with a tail', 'gstep': 'a Gaussian with a step',
                 'tail': 'a Gaussian with a tail and a step'}.get(eo.shape, eo.shape)
        scatter = {'none': 'no scatter held', 'model': 'the scatter held (%s)' % ' and '.join(eo.scatter_parts),
                   'model_rate': 'the scatter held with the rate blur'}.get(eo.scatter, eo.scatter)
        parts.append('Each element: %s%s; background %s of %s; %s%s.' % (
            shape, ' (%s free at each point)' % ', '.join(eo.shape_free) if eo.shape_free else '', eo.background,
            ', '.join(eo.terms) or 'no term', scatter, ': %s' % '; '.join(held) if held else ''))
    if words:
        parts.append('Not as asked: %s.' % '; '.join(words))
    if notes:
        n = notes if isinstance(notes, str) else '; '.join(str(t) for t in notes if t)
        if n:
            parts.append('Fit notes: %s' % n)
    return ' '.join(parts)


def to_json(preset):
    """The preset as one line of JSON (the reader's form, for a recipe's comment line and the workbook; fitcore's
    ``to_json`` validates first and indents)."""
    return json.dumps(preset, sort_keys=True, separators=(',', ':'))


def from_json(text):
    """The preset in ``text``, validated (``fitcore.presets.from_json``). Raises ``ValueError`` where the text is not
    a preset: not JSON (fitcore's words say so and give today's), or JSON that is not a dict; the reason is its
    message. fitcore's own ``from_json`` never raises; the reader's callers (``mainwindow.mcaPresetRestore``,
    ``live.recipe_preset``) catch this ``ValueError`` and treat the text as no preset."""
    p, words = _fp.from_json(text)
    if words and (words[0].startswith('not JSON') or words[0].startswith('not a preset')):
        raise ValueError(words[0])
    return p
