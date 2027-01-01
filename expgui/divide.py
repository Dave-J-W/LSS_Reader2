"""The Experiment layout's global normalisation: what every experiment divides by, its absorbers, and each detector's
own corrections (#921, #918, #933).

The owner, 2026-12-26: "Yes, everything follows monitors tab. But allow users to not use monc at all"; "Add a monp
option"; "Monp gain should also have gain correction but it almost never changes. Monp error can be the same 0.04
percent"; "Remember between sessions and sure, use that color tag". 2026-12-27: "This is the global normalization,
let's make it global. No exceptions. It's honestly kind of simple, there's really only three kinds of data:
monitors, pilatus, vortex. These distinctions of 'dynamics and EXAFS' are artificial when it comes to monitor
normalization"; "it would be nice if the monitors badge had a dropdown menu to select between the 'divide by'
options"; "break out the absorbers into their own badge and dialog, and clicking on the badge (or a checkbox in the
badge) turns on dividing all data by the absorbers estimated transmission, thereby turning the signal levels into
relative efficiencies". 2026-12-31: "When you come upon some decisions ... make them options that can be toggled on
and off. If it applies across a data type, like fluorescence, then put it in the tabs we've already made for each
data type."

The value (``settings['divide']``, pushed by the window into every experiment, and kept in the preferences as
``PREF``; None while it is the default, so that nothing is kept and every recipe stays as it was):

- ``by``: 'Monc', 'photons' (Monc per incident photon, the gain included), 'Monp', 'time' (counts per second) or
  'none' (counts);
- ``gain``: Monc's gain correction, S_ref/S; ``gain_monp``: Monp's, applied only where a scan's header records Monp's
  gain (no file read so far does, so the dialog greys it);
- ``absorbers``: every detector's data (Pilatus frames, Vortex spectra, a detector's SPEC column) over the absorbers'
  transmission, 1/T(n): the absorbers badge's checkbox, on by default (what GIXOS, GISAXS, Fluorescence and the cuts
  always did, and GID maps since #923). Never a monitor: Monc and Monp sit upstream of the absorbers;
- ``calibrated_foils``: the absorbers' factors from the six foils' calibrated thicknesses where they are known (at
  every energy of the aluminium table, 2 to 15 keV), else 50 µm Al per unit: the Absorbers dialog's Foils tab (#961
  batch C), on by default, what the layout always did (the old GUI's preference of that name is its own, greyed in
  the layout's Preferences). Every experiment takes it: the absorbers act on every detector's data;
- **Pilatus frames** (the Pilatus tab): ``flat_field``, None for the default (camserver's flat field applied exactly,
  #390, unless the old GUI's preference "PILATUS3: as camserver stored" says otherwise: ``images.FLAT_FIELD_EXACT``,
  which only the old GUI sets), 'stored' for the legacy reading (the values as camserver stored them, sqrt(N)
  errors), 'exact' for the exact reading against that preference (``flat_field_for``); ``bad_pixel_iterations`` (0:
  off) and ``bad_pixel_factor``, the whole-frame bad-pixel pass (``TwoDDetector.removeBadPix``), over the old GUI's
  ranges (0 to 2, and 1 to 40);
- **Vortex spectra** (the SDD/Vortex tab): ``dead_time``, 'real/live' (each spectrum times its real over its live
  time; the Xspress3 corrects its own), the one model the core has.

A preference kept before a key existed reads that key at its default. Every experiment and every tool on its pages
follows the value: the reductions, Dynamics (burns, runs, tracks), EXAFS, the Raw data views and the Session
timeline's height fits, each taking its keywords from one ``lss_core.prereduce.PreReduction`` (``pre``, #933: the
adapters each page once had are its methods now), each experiment the sections of its own data (``for_experiment``).
The dose stays a count of photons from Monc's calibration: it divides nothing, so it is no normalisation.
"""
import math
import numbers

from lss_core import divisor, images, prereduce
from lss_core.prereduce import PreReduction

PREF = 'exp_normalisation'
DEFAULT = {'by': 'Monc', 'gain': True, 'gain_monp': True, 'absorbers': True,
           'flat_field': None, 'bad_pixel_iterations': 0, 'bad_pixel_factor': 1, 'dead_time': 'real/live',
           'photons_dark': True, 'slow_points_out': True, 'empty_window_one_count': True,     # these three: #936
           'calibrated_foils': True}                                                           # #961 batch C
BYS = ('Monc', 'photons', 'Monp', 'time', 'none')
LABELS = {'Monc': 'Monc', 'photons': 'Monc Photons (per incident photon)', 'Monp': 'Monp',
          'time': 'Count time (per second)', 'none': 'Nothing'}
SHORT = {'Monc': 'Monc', 'photons': 'Monc Photons', 'Monp': 'Monp', 'time': 'Count time', 'none': 'Nothing'}
TAKES = ('reflectivity', 'gid', 'gixos', 'gisaxs', 'fluorescence', 'alignment')    # every experiment (no exception)
FLAT_FIELDS = (None,) + prereduce.FLAT_FIELDS          # None: the default reading (exact, or the old GUI's preference)
# the bad-pixel pass over the old GUI's boxes' ranges (pilBPCiteSpinBox, pilBPCfacSpinBox)
BAD_PIXEL_ITERATIONS = (0, 2)
BAD_PIXEL_FACTORS = (1, 40)
DEAD_TIMES = prereduce.DEAD_TIMES
DEAD_TIME_LABELS = {'real/live': 'Real/live'}
# each detector's own keys: an experiment whose data are not that detector's takes them at their defaults
# (``for_experiment``), so that a change on one detector's tab reduces only its experiments again
DETECTOR_KEYS = {'pilatus': ('flat_field', 'bad_pixel_iterations', 'bad_pixel_factor'),
                 'vortex': ('dead_time', 'slow_points_out', 'empty_window_one_count')}
NORM_KEYS = ('absfac', 'monitor_gain', 'per_photon', 'divide_by', 'absorbers_out')   # the old keywords pre replaces
DETECTOR_OF = {'reflectivity': 'pilatus', 'gid': 'pilatus', 'gixos': 'pilatus', 'gisaxs': 'pilatus',
               'fluorescence': 'vortex', 'alignment': None}     # Alignment's curves: SPEC columns, neither
PILATUS_PAGES = tuple(e for e, d in DETECTOR_OF.items() if d == 'pilatus')


def _whole(name, v, span):
    """``v`` as an int within ``span`` (lo, hi): a whole number (a float such as 2.0 too, never a bool), else
    ValueError."""
    lo, hi = span
    if (isinstance(v, bool) or not isinstance(v, numbers.Real) or not math.isfinite(v) or v != int(v)
            or not lo <= v <= hi):
        raise ValueError('%s: a whole number from %d to %d, not %r' % (name, lo, hi, v))
    return int(v)


def value_of(value):
    """The whole setting from ``value`` (a dict, possibly partial or None): DEFAULT with its known keys (the first
    build's ``gid_absorbers``, kept by a preference of then, read as ``absorbers``; a key a preference of before
    lacks, at its default). ValueError for a value no control can show: ``by`` not one of BYS, ``flat_field`` not one
    of FLAT_FIELDS, a bad-pixel number not a whole number within its range, ``dead_time`` not one of DEAD_TIMES. The
    bad-pixel factor of no pass (0 iterations) reads as its default: it changes nothing, so the setting stays the
    default and no experiment reduces again for it."""
    out = dict(DEFAULT)
    given = dict(value or {})
    if 'gid_absorbers' in given and 'absorbers' not in given:
        given['absorbers'] = given['gid_absorbers']
    for k, v in given.items():
        if k in out:
            out[k] = v
    if out['by'] not in BYS:
        raise ValueError('by: one of %s, not %r' % (', '.join(BYS), out['by']))
    for k in ('gain', 'gain_monp', 'absorbers', 'photons_dark', 'slow_points_out', 'empty_window_one_count',
              'calibrated_foils'):
        out[k] = bool(out[k])
    ff = out['flat_field']
    if not (ff is None or (isinstance(ff, str) and ff in FLAT_FIELDS)):
        raise ValueError('flat_field: None, %s, not %r' % (' or '.join(repr(f) for f in FLAT_FIELDS[1:]), ff))
    out['bad_pixel_iterations'] = _whole('bad_pixel_iterations', out['bad_pixel_iterations'], BAD_PIXEL_ITERATIONS)
    out['bad_pixel_factor'] = _whole('bad_pixel_factor', out['bad_pixel_factor'], BAD_PIXEL_FACTORS)
    if not out['bad_pixel_iterations']:
        out['bad_pixel_factor'] = DEFAULT['bad_pixel_factor']
    if out['dead_time'] not in DEAD_TIMES:
        raise ValueError('dead_time: one of %s, not %r' % (', '.join(DEAD_TIMES), out['dead_time']))
    return out


def stored(value):
    """What the settings and the preferences hold for ``value``: None for the default, else the whole dict."""
    v = value_of(value)
    return None if v == DEFAULT else v


def is_default(value):
    return value_of(value) == DEFAULT


def pre(value):
    """The core's ``lss_core.prereduce.PreReduction`` for ``value`` (#933): every reduction and tool takes its keywords
    from it (``frame_kw``, ``reflectivity_kw``, ``curve_kw``, ``gid_params``), or the object itself as ``pre=``; the
    Pilatus and Vortex sections only as the object."""
    return PreReduction(**value_of(value))


def for_experiment(value, exp):
    """What experiment ``exp`` is given of the global ``value`` (its ``settings['divide']``, the window's): the whole
    of it but the other detector's keys, which it takes at their defaults (``DETECTOR_KEYS``; Alignment's curves come
    from SPEC columns and take neither); None where that is the default. So a change on the Pilatus tab reduces
    Reflectivity, GID, GIXOS and GISAXS again, not Fluorescence's line fits. An experiment not in ``DETECTOR_OF``
    takes the whole value."""
    v = value_of(value)
    if exp in DETECTOR_OF:
        for det, keys in DETECTOR_KEYS.items():
            if det != DETECTOR_OF[exp]:
                v.update((k, DEFAULT[k]) for k in keys)
    return stored(v)


def flat_field_exact(value):
    """Whether Pilatus frames are read with camserver's flat field applied exactly under ``value``: its
    ``flat_field`` where set, else the old GUI's preference (``images.FLAT_FIELD_EXACT``: True unless "PILATUS3: as
    camserver stored" is ticked there), as ``PreReduction.exact_flat_field`` None reads it."""
    ff = value_of(value)['flat_field']
    return bool(images.FLAT_FIELD_EXACT) if ff is None else ff == 'exact'


def flat_field_for(exact):
    """The ``flat_field`` the Pilatus tab sets for a choice, exact (True) or as camserver stored (False): None where
    the choice is what the default reads now (exact, unless the old GUI's preference says stored), so that a default
    setting stays the default (``stored`` None, every recipe as before); else 'exact' or 'stored'."""
    exact = bool(exact)
    if exact == bool(images.FLAT_FIELD_EXACT):
        return None
    return 'exact' if exact else 'stored'


def pilatus_words(value):
    """The Pilatus tab's settings away from what the program reads by default, a few words each ([] at the
    defaults): 'flat field as stored' (the legacy reading, chosen here or by the old GUI's preference), 'exact flat
    field' (chosen here against that preference), 'bad-pixel pass ×2' (its iterations)."""
    v = value_of(value)
    out = []
    if not flat_field_exact(v):
        out.append('flat field as stored')
    elif v['flat_field'] == 'exact' and not images.FLAT_FIELD_EXACT:
        out.append('exact flat field')
    if v['bad_pixel_iterations']:
        out.append('bad-pixel pass ×%d' % v['bad_pixel_iterations'])
    return out


def vortex_words(value):
    """The SDD/Vortex tab's settings away from their defaults (#936), a few words each ([] at the defaults): 'slow
    points kept', 'empty windows without error'. The dead time has one model only, so it is never named."""
    v = value_of(value)
    out = []
    if not v['slow_points_out']:
        out.append('slow points kept')
    if not v['empty_window_one_count']:
        out.append('empty windows without error')
    return out


def detector_words(value):
    """The detectors' settings away from their defaults, as a clause ('' at the defaults): 'Pilatus: flat field as
    stored, bad-pixel pass ×2 at factor 3', 'Vortex: slow points kept' (#936), '; '-joined."""
    v = value_of(value)
    words = pilatus_words(v)
    if v['bad_pixel_iterations']:
        words[-1] = '%s at factor %d' % (words[-1], v['bad_pixel_factor'])
    parts = ['Pilatus: %s' % ', '.join(words)] if words else []
    if vortex_words(v):
        parts.append('Vortex: %s' % ', '.join(vortex_words(v)))
    return '; '.join(parts)


def apply(kw, value, kind='frame'):
    """``kw`` (a reduction's keywords, a dict) with the global normalisation ``value`` (#933, #936): the object's old
    keywords where they say all of it (``PreReduction.call_kw``), so that a recipe reads as before, else the object
    itself, ``pre=``, with the old normalisation keywords (``NORM_KEYS``) taken out of ``kw`` (a page's own, kept from
    before the global choice, would clash with it). Returns a new dict."""
    extra = pre(value).call_kw(kind)
    out = {k: v for k, v in kw.items() if not ('pre' in extra and k in NORM_KEYS)}
    out.update(extra)
    return out


def divide_by(value):
    """The core's ``divide_by``: None for Monc (with or without photons), else 'Monp', 'time' or 'none'."""
    return pre(value).divide_by


def monitor_gain(value):
    """The gain asked for, for what is divided by: Monc's tick, Monp's, none for the counting time and nothing."""
    return pre(value).monitor_gain


def monp_gain_known(exp):
    """Whether a scan of the open file ``exp`` records Monp's gain (#M Monp Gain): the dialog's Monp tick is live
    then; no file read so far does."""
    try:
        return any(s.parameters.get('MonpGain') for s in exp.scans.values())
    except AttributeError:
        return False


def badge_text(value, exp=None, gain_known=True):
    """The norm badge's words for ``value`` on page ``exp``, as long as they need to be (the owner, 2026-12-27: "The
    normalization badge is the most important and does not have an arbitrary 24 limit"): '/ Monc / gain',
    '/ Monc photons', '/ Monp', '/ s' or 'counts'; Reflectivity's without a gain or per photon, which its patch takes
    out with each scan's level ('/ Monc'). The absorbers have a badge of their own. On a page of Pilatus frames the
    Pilatus tab's settings away from their defaults follow ('/ Monc / gain · flat field as stored', ``pilatus_words``).
    ``gain_known``: the open file records Monp's gain."""
    v = value_of(value)
    by = 'Monc' if v['by'] == 'photons' else v['by']
    if exp == 'reflectivity':
        text = divisor.describe(by, False)
    else:
        text = divisor.describe(by, monitor_gain(v), v['by'] == 'photons', gain_known if by == 'Monp' else True)
    more = pilatus_words(v) if exp in PILATUS_PAGES else []
    if exp == 'fluorescence':                       # #936: the SDD/Vortex tab's, on the page of Vortex spectra
        more = ['Vortex: %s' % ', '.join(vortex_words(v))] if vortex_words(v) else []
    if v['by'] == 'photons' and not v['photons_dark'] and exp != 'reflectivity':
        more = ['no dark rate'] + more
    return ' · '.join([text] + more)


def frame_label(value, exp=None, *, gain_known):
    """What a page's counts are in, as the norm badge and the absorbers badge say, for a label or a title (the owner,
    2027-01-01: "We must make the reduction less black-boxed in all cases"): 'counts / Monc / gain, absorbers out',
    'counts / s, absorbers in', or 'counts, absorbers in', the detector's counts as recorded (once GISAXS's raw
    counts). On a page of Pilatus frames the Pilatus tab's settings away from their defaults follow, as on the badge
    ('counts / Monc / gain, absorbers out · flat field as stored'). ``gain_known``: the open file records Monp's gain
    (``monp_gain_known``), as the badge is told, so that '/ gain' is said of Monp only where one was applied; it must
    be given."""
    v = value_of(value)
    words = badge_text(v, exp, gain_known).split(' · ')
    head = 'counts ' + words[0] if words[0].startswith('/') else words[0]
    return ' · '.join(['%s, %s' % (head, absorbers_text(v))] + words[1:])


# #961 (the labels audit, 2027-01-01): Reflectivity's Raw frame and the atlas's close-up divide each frame by its Monc
# alone and keep the absorbers in, whatever the two badges say (whether they should follow them is the owner's
# decision); their labels say so
PER_MONC = 'counts / Monc, absorbers in'
# what a Raw page's "… and absorber" card plots as each frame's divisor: its Monc (per photon too: the photon factor
# is a gain on top), Monp, counting time (the Seconds column) or 1
DIVISOR_NAMES = {'Monc': 'Monc', 'photons': 'Monc', 'Monp': 'Monp', 'time': 'Count time (s)',
                 'none': 'Divisor 1 (none)'}


# a Raw page's card of each frame's divisor and absorber (GID, GIXOS): its caption names the divisor plotted
DIVISOR_CAPTION = '%s and absorber'
DIVISOR_TIPS = ('What each frame is divided by, and its absorber, frame by frame.',
                'Each frame\'s divisor (its Monc, Monp, counting time or 1, as the norm badge says) and its absorber '
                'number, as the SPEC file gives them')


def divisor_name(value):
    """What each frame is divided by under ``value``, as a Raw page's card plots it (the frames listed with the
    divisor, ``Experiment.frames(divide_by=...)``): 'Monc', 'Monp', 'Count time (s)' or 'Divisor 1 (none)' (#961:
    the card was labelled Monc whatever it plotted)."""
    return DIVISOR_NAMES[value_of(value)['by']]


def divide_default(value):
    """True where what is divided by is the default, Monc with its gain (Monp's gain tick matters only for Monp)."""
    v = value_of(value)
    return v['by'] == 'Monc' and v['gain']


def page_default(value, exp):
    """Whether page ``exp``'s norm badge shows its default: Reflectivity's divisor alone (its patch takes a gain out),
    any other page's divisor and gain; on a page of Pilatus frames, the Pilatus tab's settings too, and on
    Fluorescence's the SDD/Vortex tab's (#936)."""
    v = value_of(value)
    own = (exp not in PILATUS_PAGES or not pilatus_words(v)) and (exp != 'fluorescence' or not vortex_words(v))
    if exp == 'reflectivity':
        return divide_by(v) is None and own
    return divide_default(v) and own


MONP_NO_GAIN = ', without a gain correction as none is recorded'


def divide_words(value, gain_known=True):
    """What every experiment divides by, as a clause: 'Every experiment divides by Monc, with its gain correction'.
    ``gain_known``: the open file records Monp's gain (``monp_gain_known``); where it does not, Monp's gain tick applies
    nothing and the clause says so (``MONP_NO_GAIN``, #961), as the badge does."""
    v = value_of(value)
    words = {'Monc': 'Monc', 'photons': 'Monc per incident photon', 'Monp': 'Monp',
             'time': 'the counting time (counts per second)', 'none': 'nothing (counts)'}[v['by']]
    gain = ''
    if v['by'] == 'Monp' and monitor_gain(v) and not gain_known:
        gain = MONP_NO_GAIN
    elif v['by'] in ('Monc', 'Monp'):
        gain = ', with its gain correction' if monitor_gain(v) else ', without the gain correction'
    return 'Every experiment divides by %s%s' % (words, gain)


def badge_tip(value, exp, gain_known=True, rule=None):
    """The norm badge's tooltip, one sentence (the badge's words may be long, its tooltip stays short); on a page of
    Pilatus frames with the Pilatus tab away from its defaults, its words in place of '(click to choose)'.
    ``gain_known``: as for ``divide_words``. ``rule``: the monitor rule (the preference ``monitor_doubt``) on a page
    whose reductions take it, None elsewhere (#961 batch C): away from its defaults its words follow too
    (``monitorrule.word_forms``, the longest that keeps the tooltip one short sentence)."""
    from lss_core.addendum import too_long
    v = value_of(value)
    if exp == 'reflectivity':
        words = {'Monc': 'Monc', 'photons': 'Monc', 'Monp': 'Monp', 'time': 'the counting time',
                 'none': 'nothing'}[v['by']]
        head = 'Reflectivity divides each frame by %s, and the patch joins the scans' % words
    else:
        head = divide_words(v, gain_known)
    own = pilatus_words(v) if exp in PILATUS_PAGES else []
    more = ['Pilatus: %s' % ', '.join(own)] if own else []
    if rule is not None:
        from . import monitorrule
        for form in monitorrule.word_forms(rule):
            tip = '%s; %s.' % (head, '; '.join(more + [form]))
            if not too_long(tip):
                return tip
    if more:
        return '%s; %s.' % (head, '; '.join(more))
    return '%s (click to choose).' % head


NOMINAL_FOILS = '50 µm Al'             # the absorbers' factors without the calibrated foils: 50 µm Al per unit


def absorbers_text(value):
    """The absorbers badge's words: 'absorbers out' (every detector's data over T(n)) or 'absorbers in'; 'absorbers
    out, 50 µm Al' where the factors are 50 µm Al per unit, the calibrated foils off (#961 batch C: a setting away from
    its default is never silent; with the absorbers in no factor is taken, so the foils are not named)."""
    v = value_of(value)
    if v['absorbers'] and not v['calibrated_foils']:
        return 'absorbers out, %s' % NOMINAL_FOILS
    return 'absorbers %s' % ('out' if v['absorbers'] else 'in')


def absorbers_tip(value):
    """The absorbers badge's tooltip, one sentence."""
    v = value_of(value)
    if v['absorbers'] and not v['calibrated_foils']:
        return ('Every detector\'s data is divided by the absorbers\' transmission, %s per unit, not the calibrated '
                'foils (untick to keep them in).' % NOMINAL_FOILS)
    if v['absorbers']:
        return 'Every detector\'s data is divided by the absorbers\' transmission (untick to keep them in).'
    return 'The absorbers are kept in: no data is divided by their transmission (tick to take them out).'


def describe(value, gain_known=True):
    """One sentence for Messages: what every experiment now divides by, its absorbers and, away from their defaults,
    the detectors' settings (``detector_words``; the absorbers then in the badge's two words, so that the sentence
    stays short). ``gain_known``: as for ``divide_words``."""
    v = value_of(value)
    det = detector_words(v)
    if det:
        return '%s; %s; %s.' % (divide_words(v, gain_known), absorbers_text(v), det)
    ab = ('every detector\'s data over the absorbers\' transmission' if v['absorbers'] else
          'the absorbers kept in')
    if v['absorbers'] and not v['calibrated_foils']:          # #961 batch C
        ab += ', %s per unit' % NOMINAL_FOILS
    return '%s; %s.' % (divide_words(v, gain_known), ab)
