"""The Experiment layout's global normalisation: what every experiment divides by, and its absorbers (#921, #918).

The owner, 2026-12-26: "Yes, everything follows monitors tab. But allow users to not use monc at all"; "Add a monp
option"; "Monp gain should also have gain correction but it almost never changes. Monp error can be the same 0.04
percent"; "Remember between sessions and sure, use that color tag". 2026-12-27: "This is the global normalization,
let's make it global. No exceptions. It's honestly kind of simple, there's really only three kinds of data:
monitors, pilatus, vortex. These distinctions of 'dynamics and EXAFS' are artificial when it comes to monitor
normalization"; "it would be nice if the monitors badge had a dropdown menu to select between the 'divide by'
options"; "break out the absorbers into their own badge and dialog, and clicking on the badge (or a checkbox in the
badge) turns on dividing all data by the absorbers estimated transmission, thereby turning the signal levels into
relative efficiencies".

The value (``settings['divide']``, pushed by the window into every experiment, and kept in the preferences as
``PREF``; None while it is the default, so that nothing is kept and every recipe stays as it was):

- ``by``: 'Monc', 'photons' (Monc per incident photon, the gain included), 'Monp', 'time' (counts per second) or
  'none' (counts);
- ``gain``: Monc's gain correction, S_ref/S; ``gain_monp``: Monp's, applied only where a scan's header records Monp's
  gain (no file read so far does, so the dialog greys it);
- ``absorbers``: every detector's data (Pilatus frames, Vortex spectra, a detector's SPEC column) over the absorbers'
  transmission, 1/T(n): the absorbers badge's checkbox, on by default (what GIXOS, GISAXS, Fluorescence and the cuts
  always did, and GID maps since #923). Never a monitor: Monc and Monp sit upstream of the absorbers.

Every experiment and every tool on its pages follows it: the reductions, Dynamics (burns, runs, tracks), EXAFS, the
Raw data views and the Session timeline's height fits, each taking its keywords from one
``lss_core.prereduce.PreReduction`` (``pre``, #933: the adapters each page once had are its methods now). The dose stays a count of photons from Monc's calibration: it
divides nothing, so it is no normalisation.
"""
from lss_core import divisor
from lss_core.prereduce import PreReduction

PREF = 'exp_normalisation'
DEFAULT = {'by': 'Monc', 'gain': True, 'gain_monp': True, 'absorbers': True}
BYS = ('Monc', 'photons', 'Monp', 'time', 'none')
LABELS = {'Monc': 'Monc', 'photons': 'Monc Photons (per incident photon)', 'Monp': 'Monp',
          'time': 'Count time (per second)', 'none': 'Nothing'}
SHORT = {'Monc': 'Monc', 'photons': 'Monc Photons', 'Monp': 'Monp', 'time': 'Count time', 'none': 'Nothing'}
TAKES = ('reflectivity', 'gid', 'gixos', 'gisaxs', 'fluorescence', 'alignment')    # every experiment (no exception)


def value_of(value):
    """The whole setting from ``value`` (a dict, possibly partial or None): DEFAULT with its known keys (the first
    build's ``gid_absorbers``, kept by a preference of then, read as ``absorbers``)."""
    out = dict(DEFAULT)
    given = dict(value or {})
    if 'gid_absorbers' in given and 'absorbers' not in given:
        given['absorbers'] = given['gid_absorbers']
    for k, v in given.items():
        if k in out:
            out[k] = v
    if out['by'] not in BYS:
        raise ValueError('by: one of %s, not %r' % (', '.join(BYS), out['by']))
    for k in ('gain', 'gain_monp', 'absorbers'):
        out[k] = bool(out[k])
    return out


def stored(value):
    """What the settings and the preferences hold for ``value``: None for the default, else the whole dict."""
    v = value_of(value)
    return None if v == DEFAULT else v


def is_default(value):
    return value_of(value) == DEFAULT


def pre(value):
    """The core's ``lss_core.prereduce.PreReduction`` for ``value`` (#933): every reduction and tool takes its keywords
    from it (``frame_kw``, ``reflectivity_kw``, ``curve_kw``, ``gid_params``), or the object itself as ``pre=``."""
    return PreReduction(**value_of(value))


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
    out with each scan's level ('/ Monc'). The absorbers have a badge of their own. ``gain_known``: the open file
    records Monp's gain."""
    v = value_of(value)
    by = 'Monc' if v['by'] == 'photons' else v['by']
    if exp == 'reflectivity':
        return divisor.describe(by, False)
    return divisor.describe(by, monitor_gain(v), v['by'] == 'photons', gain_known if by == 'Monp' else True)


def divide_default(value):
    """True where what is divided by is the default, Monc with its gain (Monp's gain tick matters only for Monp)."""
    v = value_of(value)
    return v['by'] == 'Monc' and v['gain']


def page_default(value, exp):
    """Whether page ``exp``'s norm badge shows its default: Reflectivity's divisor alone (its patch takes a gain out),
    any other page's divisor and gain."""
    v = value_of(value)
    if exp == 'reflectivity':
        return divide_by(v) is None
    return divide_default(v)


def divide_words(value):
    """What every experiment divides by, as a clause: 'Every experiment divides by Monc, with its gain correction'."""
    v = value_of(value)
    words = {'Monc': 'Monc', 'photons': 'Monc per incident photon', 'Monp': 'Monp',
             'time': 'the counting time (counts per second)', 'none': 'nothing (counts)'}[v['by']]
    gain = ''
    if v['by'] in ('Monc', 'Monp'):
        gain = ', with its gain correction' if monitor_gain(v) else ', without the gain correction'
    return 'Every experiment divides by %s%s' % (words, gain)


def badge_tip(value, exp):
    """The norm badge's tooltip, one sentence (the badge's words may be long, its tooltip stays short)."""
    v = value_of(value)
    if exp == 'reflectivity':
        words = {'Monc': 'Monc', 'photons': 'Monc', 'Monp': 'Monp', 'time': 'the counting time',
                 'none': 'nothing'}[v['by']]
        return ('Reflectivity divides each frame by %s, and the patch joins the scans (click to choose).' % words)
    return '%s (click to choose).' % divide_words(v)


def absorbers_text(value):
    """The absorbers badge's words: 'absorbers out' (every detector's data over T(n)) or 'absorbers in'."""
    return 'absorbers %s' % ('out' if value_of(value)['absorbers'] else 'in')


def absorbers_tip(value):
    """The absorbers badge's tooltip, one sentence."""
    if value_of(value)['absorbers']:
        return 'Every detector\'s data is divided by the absorbers\' transmission (untick to keep them in).'
    return 'The absorbers are kept in: no data is divided by their transmission (tick to take them out).'


def describe(value):
    """One sentence for Messages: what every experiment now divides by, and its absorbers."""
    v = value_of(value)
    ab = ('every detector\'s data over the absorbers\' transmission' if v['absorbers'] else
          'the absorbers kept in')
    return '%s; %s.' % (divide_words(v), ab)
