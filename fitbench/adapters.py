"""Adapters: an engine plus a choices dict (fitbench.choices) turned into a method id the tools can run, or a plain
reason why not (spec section 6b, equal terms).

The ids are the ones the run files use (fitbench.methods): the reader's ids (``window``, ``fit_data``, ``p1``,
``p1p2``, ``p1p3``, ``p1p2p3``, ``+credible``, ``readereach:m=...``), the shootout's plain ids
(tests/tools/xrf_shootout.py: OTHERS), and the tuned grammar ``library:key=value/...`` that tests/tools/xrf_tune.py
reads with ``parse``. This module reads ids itself, the way ``xrf_tune.parse`` does; it imports no tool.

How an id is found: every id an engine's tool knobs (``KNOBS``) can make is listed with its choices
(``candidates``). The ids fitbench.methods registers come first. ``realise`` returns a candidate with exactly the
asked choices: a registered id wherever one has them, and among those (or, without one, among the others) the one
whose knob settings are closest to the engine's reference method, the earlier one on a tie. A registered id can
so differ from the reference in a setting that is not a choice (PyMca's narrow window is registered only with a
SNIP of 15 channels, not the reference's 30).

Given ``near`` (a method id, as the equal-terms grid gives its base), ``realise`` instead returns the candidate
whose knob settings differ least from ``near``'s, counting a plain id against a tuned one (or the other way) as one
more difference, since the two are different functions of the tools; a registered id wins only a tie. So a
one-factor change from ``pymca:tails=0/bg=s30`` to the narrow window is ``pymca:tails=0/bg=s30/range=narrow``,
with nothing else changed.

What the methods are told is the same for every engine: an id names only tool knobs, never a field of the truth
(line photons, ratio or area); every id runs on the same condition rows."""
from fitbench.choices import CHOICES
from fitbench.engines import ENGINES
from fitbench.methods import CHOICE_IDS, METHODS

_ENGINES = {e.id: e for e in ENGINES}
_OPTIONS = {c.id: tuple(o.id for o in c.options) for c in CHOICES}

# each in-repo engine's reference method (fitbench.methods); its choices are the engine's default
REFERENCE = {'reader': 'p1p3', 'xeray': 'xeray', 'pymca': 'pymca', 'pyxrf': 'pyxrf', 'larch': 'larch',
             'template': 'template:win=2/series=1', 'sherpa': 'sherpa:stat=cash/bkg=poly',
             'bayes': 'bayes:win=2/series=1'}
IN_REPO = tuple(REFERENCE)

# the tuned functions' knobs (xrf_tune.xeray_t, pymca_t, pyxrf_t, larch_t, reader_each): name, the tool's default,
# and the values the adapters offer (the default first). pyxrf ``esc`` and larch ``width`` are the knobs the
# phase 3 plan's task 2 adds (``esc=1``: scikit-beam's si_escape on; ``width=free``: Larch's vary_noise).
KNOBS = {
    'xeray': (('win', '2', ('2', '1.5', '3')), ('wt', '0', ('0', '1')), ('series', '0', ('0', '1'))),
    'pymca': (('tails', '0', ('0', '1')), ('bg', 's30', ('s30', 's15', 's60', 's100', 'c2', 'c4')),
              ('width', 'fixed', ('fixed', 'free')), ('range', 'full', ('full', 'narrow')),
              ('series', '0', ('0', '1')), ('cont', 'fixed', ('fixed', 'free'))),
    'pyxrf': (('bgw', '0.5', ('0.5', '1', '2', '4')), ('wt', 'data', ('data', 'model')),
              ('range', 'full', ('full', 'narrow')), ('esc', '0', ('0', '1'))),
    'larch': (('scatter', 'full', ('full', 'c2', 'narrow')), ('each', '0', ('0', '1')), ('bg', '0', ('0', '1')),
              ('width', 'fixed', ('fixed', 'free'))),
    'readereach': (('m', 'p1p3', ()),),
    # phase 4 (tests/tools/xrf_template.template_t, xrf_sherpa.sherpa_t, xrf_bayes.bayes_t). The template fit's
    # exp, smooth and terr and the Bayesian fit's prior are settings that make no choice (SETTINGS)
    'template': (('win', '2', ('2', '1.5', '3')), ('series', '1', ('1', '0')), ('exp', '1', ('1', '10')),
                 ('smooth', '0', ('0', '5')), ('terr', '0', ('0', '1'))),
    'sherpa': (('stat', 'cash', ('cash', 'wstat')), ('bkg', 'poly', ('poly', 'template')),
               ('win', '2', ('2', '1.5', '3')), ('series', '1', ('1', '0'))),
    'bayes': (('win', '2', ('2', '1.5', '3')), ('series', '1', ('1', '0')), ('prior', 'flat', ('flat', 'jeffreys')),
              ('width', 'sum', ('sum', 'detector')), ('esc', '1', ('1', '0'))),
    # phase 6 (tests/tools/xrf_recommend.recommend_t): the experiment type whose rule it looks up, and ``reader``:
    # 1 for the reader's option (the reader's own code path, lss_core.fluorescence.fit_line_series_recommended). It
    # makes no choice of its own (it delegates, per call), so it is not among the engines realised from choices
    # (IN_REPO)
    'recommender': (('type', 'time_series', ('time_series', 'single_spectrum', 'xfntr', 'detection_limit')),
                    ('reader', '0', ('0', '1'))),
}
# the tool settings that make no choice of fitbench.choices: (engine, knob) -> what each value other than the
# default does, in plain words. The grid measures them as named variants (fitbench.grid.SETTING_VARIANTS)
SETTINGS = {
    ('template', 'exp'): {'10': 'a ten times longer blank'},
    ('template', 'smooth'): {'5': 'the blank smoothed over 5 channels'},
    ('template', 'terr'): {'1': "the blank's counting noise added to the error (to first order: about 0.73 x "
                                "its real size on a sparse box at one exposure)"},
    ('bayes', 'prior'): {'jeffreys': "Jeffreys' prior on the area instead of a flat one"},
}
# the knobs written in every generated id, as the tuning's ids write them (xrf_tune.VARIANTS); others only when
# they are not the tool's default
_ALWAYS = {'xeray': ('win', 'wt'), 'pymca': ('tails', 'bg'), 'pyxrf': ('bgw', 'wt'), 'larch': ('scatter', 'each'),
           'readereach': ('m',), 'template': ('win', 'series'), 'sherpa': ('stat', 'bkg'), 'bayes': ('win', 'series'),
           'recommender': ('type',)}

# the shootout's plain ids that are not the reader's, as the tuned knobs they equal
_PLAIN = {
    'xeray': ('xeray', {}),
    'pymca': ('pymca', {}),
    'pymca_tails': ('pymca', {'tails': '1'}),
    'pymca_snip60': ('pymca', {'bg': 's60'}),
    'pymca_snip100': ('pymca', {'bg': 's100'}),
    'pymca_poly': ('pymca', {'bg': 'c4'}),
    'pyxrf': ('pyxrf', {}),
    'larch': ('larch', {}),
    'larch_each': ('larch', {'each': '1'}),
}

# the reader's line fits: (statistics, width, escape) of each base id
_READER_FIT = dict(window='box', background='polynomial', lines='main', shape='gaussian', calibration='free_centre',
                   series='from_sum', error='fit')
_READER_BASES = {
    'fit_data': ('data_weights', 'free', 'ignore'),
    'p1': ('poisson', 'free', 'ignore'),
    'p1p2': ('poisson', 'fixed_resolution', 'ignore'),
    'p1p3': ('poisson', 'free', 'strip'),
    'p1p2p3': ('poisson', 'fixed_resolution', 'strip'),
}
_READER_WINDOW = dict(window='box', background='none', lines='main', shape=None, width=None, calibration=None,
                      escape='ignore', statistics=None, series='each', error='sqrt_counts', refusal='never')
_CREDIBLE = ('p1', 'p1p2', 'p1p3', 'p1p2p3')     # the line fits the '+credible' check is offered on (xrf_shootout)

# (engine, choice, option, reason): what an engine declares in fitbench.engines but no tool can run yet. Planned
# engines have no tool at all. The recommenders are left out: they delegate, so what they can run is what the
# engines can. Every option an in-repo engine declares is realised (with the two knobs of the plan's task 2).
_PLANNED = 'the engine is planned: no tool runs it yet'
NOT_RUNNABLE = tuple(
    (e.id, c, o, _PLANNED)
    for e in ENGINES if e.status == 'planned' and e.id not in ('recommender', 'ml_recommender')
    for c in CHOICE_IDS for o in e.supports.get(c, ()))

# words of the truth an id must never name
TRUTH_FIELDS = ('photons', 'line_photons', 'ratio', 'area', 'truth', 'true')


def parse(method_id):
    """``library:key=value/...`` as ``(library, {key: value})``, the way xrf_tune.parse reads it; a plain id gives
    ``(id, {})``."""
    lib, _, rest = method_id.partition(':')
    out = {}
    for kv in filter(None, rest.split('/')):
        k, v = kv.split('=')
        out[k] = v
    return lib, out


def _defaults(lib):
    return {k: d for k, d, _ in KNOBS[lib]}


def engine_of(method_id):
    """The engine an id belongs to."""
    lib, _ = parse(method_id)
    if ':' not in method_id and lib in _PLAIN:
        return _PLAIN[lib][0]
    if lib == 'readereach' or lib.partition('+')[0] in _READER_BASES or lib == 'window':
        return 'reader'
    if lib in KNOBS:
        return lib
    raise ValueError('not an id the tools run: %r' % method_id)


def knobs(method_id):
    """An id's knob settings, every knob filled with the tool's default (the reader's: base, check, each)."""
    lib, o = parse(method_id)
    if engine_of(method_id) == 'reader':
        inner = o['m'] if lib == 'readereach' else lib
        base, _, check = inner.partition('+')
        return {'m': base, 'check': check, 'each': '1' if lib == 'readereach' else '0'}
    if ':' not in method_id:
        if lib not in _PLAIN:
            raise ValueError('not an id the tools run: %r' % method_id)
        lib, o = _PLAIN[lib]
    unknown = set(o) - set(_defaults(lib))
    if unknown:
        raise ValueError('%r: %s is not a knob of the tool' % (method_id, ', '.join(sorted(unknown))))
    return dict(_defaults(lib), **o)


def choices_of(method_id):
    """The choices an id makes, read from the id as fitbench.methods reads it (the tests check they agree)."""
    lib, o = parse(method_id)
    engine = engine_of(method_id)
    plain = ':' not in method_id
    k = knobs(method_id)
    if engine == 'reader':
        if k['m'] == 'window':
            return dict(_READER_WINDOW)
        if k['m'] not in _READER_BASES or (k['check'] and (k['check'] != 'credible' or k['m'] not in _CREDIBLE)):
            raise ValueError('not a reader id: %r' % method_id)
        statistics, width, escape = _READER_BASES[k['m']]
        c = dict(_READER_FIT, statistics=statistics, width=width, escape=escape,
                 refusal='refuse_not_credible' if k['check'] else 'refuse')
        if k['each'] == '1':
            c['series'] = 'each'
    elif engine == 'xeray':
        c = dict(window='box', background='polynomial', lines='main', shape='gaussian', width='free',
                 calibration='free_centre', escape='ignore', refusal='never')
        if k['series'] == '1':
            c.update(statistics='unweighted', series='from_sum', error='fit')
        else:
            c.update(statistics='model_weights' if k['wt'] == '1' else 'unweighted', series='each',
                     error='sqrt_counts' if plain else 'fit')
    elif engine == 'pymca':
        background = 'snip' if k['bg'].startswith('s') else 'polynomial'
        statistics, series = 'data_weights', 'each'
        if k['series'] == '1':
            statistics, series = 'model_weights', 'from_sum'
            if k['cont'] == 'free':
                background = 'free_continuum'
        c = dict(window='lines_1kev' if k['range'] == 'narrow' else 'full', background=background,
                 lines='all_elements', shape='tails' if k['tails'] == '1' else 'gaussian',
                 width='free' if k['width'] == 'free' else 'fixed_resolution', calibration='refined',
                 escape='model', statistics=statistics, series=series, error='fit', refusal='never')
    elif engine == 'pyxrf':
        c = dict(window='lines_1kev' if k['range'] == 'narrow' else 'full', background='snip',
                 lines='all_elements', shape='tails', width='fixed_resolution', calibration='fixed',
                 escape='model' if k['esc'] == '1' else 'ignore',
                 statistics='model_weights' if k['wt'] == 'model' else 'data_weights', series='from_sum',
                 error='none' if plain else 'fit', refusal='never')
    elif engine == 'template':
        c = dict(window='box', background='template', lines='main', shape='gaussian', width='free',
                 calibration='free_centre', escape='ignore', statistics='poisson',
                 series='from_sum' if k['series'] == '1' else 'each', error='fit', refusal='refuse')
    elif engine == 'sherpa':
        if k['stat'] == 'wstat' and k['bkg'] != 'template':
            raise ValueError('%r: the W statistic needs the measured blank (bkg=template)' % method_id)
        c = dict(window='box', background='template' if k['bkg'] == 'template' else 'polynomial', lines='main',
                 shape='gaussian', width='free', calibration='free_centre', escape='ignore',
                 statistics='wstat' if k['stat'] == 'wstat' else 'poisson',
                 series='from_sum' if k['series'] == '1' else 'each', error='profile', refusal='refuse')
    elif engine == 'recommender':
        c = dict.fromkeys(CHOICE_IDS)            # chosen per call, from the conditions it recognises
    elif engine == 'bayes':
        c = dict(window='box', background='polynomial', lines='main', shape='gaussian',
                 width='fixed_resolution' if k['width'] == 'detector' else 'free', calibration='free_centre',
                 escape='model' if k['esc'] == '1' else 'ignore', statistics='poisson',
                 series='from_sum' if k['series'] == '1' else 'each', error='posterior', refusal='refuse')
    else:   # larch
        narrow = k['scatter'] == 'narrow'
        c = dict(window='lines_1kev' if narrow else 'full',
                 background='free_continuum' if narrow or k['bg'] == '1' else 'none', lines='all_elements',
                 shape='tails', width='free' if k['width'] == 'free' else 'fixed_resolution', calibration='fixed',
                 escape='model', statistics='data_weights', series='each' if k['each'] == '1' else 'from_sum',
                 error='none' if method_id == 'larch' else 'fit', refusal='never')
    return {ch: c[ch] for ch in CHOICE_IDS}


def format_id(lib, k):
    """A generated tuned id: the knobs always written, then the others that are not the tool's default."""
    d = _defaults(lib)
    keys = [n for n, _, _ in KNOBS[lib] if n in _ALWAYS[lib] or k[n] != d[n]]
    return lib + ':' + '/'.join('%s=%s' % (n, k[n]) for n in keys)


def _generated(engine):
    """Every id the engine's tool knobs make, without settings the tool ignores or repeats."""
    if engine == 'reader':
        out = ['window'] + list(_READER_BASES) + [b + '+credible' for b in _CREDIBLE]
        return out + ['readereach:m=' + m for m in out[1:]]
    grid = [{}]
    for name, _, values in KNOBS[engine]:
        grid = [dict(g, **{name: v}) for g in grid for v in values]
    out = []
    for k in grid:
        if engine == 'xeray' and k['series'] == '1' and k['wt'] != '0':
            continue        # the series step has no weighted refit: wt is ignored
        if engine == 'xeray' and k['series'] == '1':
            k = {n: v for n, v in k.items() if n != 'wt'}
            out.append('xeray:' + '/'.join('%s=%s' % (n, k[n]) for n in ('win', 'series')))
            continue
        if engine == 'pymca' and k['series'] == '0' and k['cont'] != 'fixed':
            continue        # cont applies to the series step only
        if engine == 'larch' and k['scatter'] == 'narrow' and k['bg'] == '1':
            continue        # the narrow fit has Larch's background already
        if engine == 'sherpa' and k['stat'] == 'wstat' and k['bkg'] != 'template':
            continue        # W takes the measured blank as its background: the tool refuses it on a quadratic
        out.append(format_id(engine, k))
    return out


_CANDIDATES = {}


def candidates(engine_id):
    """Every id the engine's tool can run, as ``[(method_id, choices)]``: the ids fitbench.methods registers first
    (in its order), then the other knob settings. An empty list for an engine no tool runs."""
    if engine_id not in _CANDIDATES:
        if engine_id not in IN_REPO:
            return []
        seen, out = set(), []
        registered = [m.id for m in METHODS if m.engine == engine_id]
        for i in registered + _generated(engine_id):
            key = (i,) if i in registered else (':' in i, tuple(sorted(knobs(i).items())))
            if i in registered:
                seen.add((':' in i, tuple(sorted(knobs(i).items()))))
            elif key in seen:
                continue
            seen.add(key)
            out.append((i, choices_of(i)))
        _CANDIDATES[engine_id] = out
    return list(_CANDIDATES[engine_id])


def _distance(engine_id, method_id, near=None):
    """How many knob settings differ from the reference method's (or from ``near``'s, a method id; then a plain id
    against a tuned one, or the other way, counts as one more)."""
    ref = knobs(near or REFERENCE[engine_id])
    n = sum(v != ref.get(k) for k, v in knobs(method_id).items())
    if near is not None:
        n += (':' in method_id) != (':' in near)
    return n


def _registered(engine_id):
    return {m.id for m in METHODS if m.engine == engine_id}


DEFAULTS = {e: dict(next(m.choices for m in METHODS if m.id == REFERENCE[e])) for e in IN_REPO}


def _full(engine_id, choices):
    """The asked choices, every choice id given (the missing ones from the engine's default), checked."""
    unknown = set(choices) - set(CHOICE_IDS)
    if unknown:
        raise ValueError('unknown choice: %s' % ', '.join(sorted(unknown)))
    c = dict(DEFAULTS.get(engine_id, dict.fromkeys(CHOICE_IDS)), **choices)
    for ch, o in c.items():
        if o is not None and o not in _OPTIONS[ch]:
            raise ValueError('unknown option %r for the choice %r' % (o, ch))
    return c


def realise(engine_id, choices, near=None):
    """The tool's method id for these choices, or None with a plain reason: ``(method_id | None, reason)``.
    Choices not given are the engine's default (``DEFAULTS``); None means the choice does not apply. ``near`` (a
    method id of the engine): among the ids with exactly these choices, the one whose knob settings differ least
    from it, a registered id only on a tie (without it: a registered id first, then the closest to the
    reference)."""
    if engine_id not in _ENGINES:
        raise ValueError('unknown engine: %r' % engine_id)
    if engine_id not in IN_REPO:
        return None, _PLANNED
    c = _full(engine_id, choices)
    supports = _ENGINES[engine_id].supports
    off = [(ch, o) for ch, o in c.items() if o is not None and o not in supports.get(ch, ())]
    if off:
        return None, 'not supported by the engine: ' + '; '.join('%s %s' % (ch, o) for ch, o in off)
    found = [(i, cc) for i, cc in candidates(engine_id) if cc == c]
    if found:
        registered = _registered(engine_id)
        if near is not None:
            if engine_of(near) != engine_id:
                raise ValueError('%r is not an id of the engine %r' % (near, engine_id))
            best = min(range(len(found)), key=lambda n: (_distance(engine_id, found[n][0], near),
                                                         found[n][0] not in registered, n))
        else:
            best = min(range(len(found)), key=lambda n: (found[n][0] not in registered,
                                                         _distance(engine_id, found[n][0]), n))
        return found[best][0], 'realised'
    # no id makes exactly these choices: name the nearest id that makes the asked changes from the default, and
    # what else it changes
    wanted, nearest, diff = gap(engine_id, c)
    words = ', '.join('%s %s' % (ch, o) for ch, o in wanted)
    if nearest is None:
        return None, 'the tool has no knob for it yet: no id it runs has %s together' % words
    return None, ('the tool has no knob for it yet: the nearest id with %s, %s, also has %s'
                  % (words, nearest, '; '.join('%s %s, not %s' % d for d in diff)))


def gap(engine_id, choices):
    """For choices no id makes exactly: ``(wanted, nearest id | None, differences)``. ``wanted``: the asked
    ``(choice, option)`` that differ from the engine's default; ``nearest``: the id with all of them and the fewest
    other differences (None if no id has them together); ``differences``: ``(choice, its option, the asked
    option)`` where the nearest id differs from the asked choices. ``realise`` words its reason from this; the
    equal-terms page words it with the options' labels."""
    c = _full(engine_id, choices)
    wanted = [(ch, o) for ch, o in c.items() if o != DEFAULTS[engine_id][ch]]
    pool = [ic for ic in candidates(engine_id) if all(ic[1][ch] == o for ch, o in wanted)]
    if not pool:
        return wanted, None, []
    near = min(pool, key=lambda ic: (sum(ic[1][ch] != c[ch] for ch in CHOICE_IDS), _distance(engine_id, ic[0])))
    return wanted, near[0], [(ch, near[1][ch], c[ch]) for ch in CHOICE_IDS if near[1][ch] != c[ch]]


def one_factor(engine_id, base=None, near=None):
    """Every supported option that is not the base's, one choice changed at a time:
    ``[(choice_id, option, method_id | None, reason)]``. The base is the engine's default unless given: a choices
    dict, or a method id (its choices, and ``near`` defaults to it). ``near`` (a method id) is passed to
    ``realise``: each change keeps that id's other knob settings wherever an id with the asked choices does."""
    if isinstance(base, str):
        near = base if near is None else near
        base = choices_of(base)
    b = _full(engine_id, base or {})
    supports = _ENGINES[engine_id].supports
    out = []
    for ch in CHOICE_IDS:
        for o in supports.get(ch, ()):
            if o != b[ch]:
                out.append((ch, o) + realise(engine_id, dict(b, **{ch: o}), near))
    return out
