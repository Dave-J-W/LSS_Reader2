"""The Experiment layout's one normalisation setting, what every experiment divides by (#921, #918).

The owner, 2026-12-26: "Yes, everything follows monitors tab. But allow users to not use monc at all"; "Add a monp
option"; "Monp gain should also have gain correction but it almost never changes. Monp error can be the same 0.04
percent"; "Remember between sessions and sure, use that color tag"; on the proposals (Alignment keeps its own row,
"Nothing" changes only the divisor): "Yes, build it with those proposals. But gid tick on by default."

The value (``settings['divide']``, pushed by the window into every experiment that reduces frames or spectra, and kept
in the preferences as ``PREF``; None while it is the default, so that nothing is kept and every recipe stays as it
was):

- ``by``: 'Monc', 'photons' (Monc per incident photon, the gain included), 'Monp', 'time' (counts per second) or
  'none' (counts);
- ``gain``: Monc's gain correction, S_ref/S; ``gain_monp``: Monp's, applied only where a scan's header records Monp's
  gain (no file read so far does, so the dialog greys it);
- ``gid_absorbers``: GID maps take the absorbers out (x 1/T(n) per frame), on by default (the owner).

Alignment keeps its own monitor row: a change here sets it (``align_settings``), and the user may change it there.
Dynamics (burns and tracks), the Raw data views, the dose and EXAFS keep Monc.
"""
from lss_core import divisor

PREF = 'exp_normalisation'
DEFAULT = {'by': 'Monc', 'gain': True, 'gain_monp': True, 'gid_absorbers': True}
BYS = ('Monc', 'photons', 'Monp', 'time', 'none')
LABELS = {'Monc': 'Monc', 'photons': 'Monc Photons (per incident photon)', 'Monp': 'Monp',
          'time': 'Count time (per second)', 'none': 'Nothing'}
TAKES = ('reflectivity', 'gid', 'gixos', 'gisaxs', 'fluorescence')     # pages whose jobs read settings['divide']


def value_of(value):
    """The whole setting from ``value`` (a dict, possibly partial or None): DEFAULT with its known keys."""
    out = dict(DEFAULT)
    for k, v in dict(value or {}).items():
        if k in out:
            out[k] = v
    if out['by'] not in BYS:
        raise ValueError('by: one of %s, not %r' % (', '.join(BYS), out['by']))
    for k in ('gain', 'gain_monp', 'gid_absorbers'):
        out[k] = bool(out[k])
    return out


def stored(value):
    """What the settings and the preferences hold for ``value``: None for the default, else the whole dict."""
    v = value_of(value)
    return None if v == DEFAULT else v


def is_default(value):
    return value_of(value) == DEFAULT


def divide_by(value):
    """The core's ``divide_by``: None for Monc (with or without photons), else 'Monp', 'time' or 'none'."""
    by = value_of(value)['by']
    return None if by in ('Monc', 'photons') else by


def monitor_gain(value):
    """The gain asked for, for what is divided by: Monc's tick, Monp's, none for the counting time and nothing."""
    v = value_of(value)
    if v['by'] in ('Monc', 'photons'):
        return v['gain'] or v['by'] == 'photons'
    if v['by'] == 'Monp':
        return v['gain_monp']
    return False


def core_kw(value):
    """The keywords of ``gioxs``, ``gisaxs``, ``cut`` and ``fluorescence`` for ``value``, only those away from the
    core's defaults (monitor_gain True, per_photon False, divide_by None), so that the default's recipes stay."""
    v = value_of(value)
    kw = {}
    if divide_by(v) is not None:
        kw['divide_by'] = divide_by(v)
    if v['by'] == 'photons':
        kw['per_photon'] = True
    elif not monitor_gain(v):
        kw['monitor_gain'] = False
    return kw


def gid_params(value):
    """GIDParams settings for ``value``: per incident photon, else the absorbers out (the tick) or per monitor, with
    the divisor's gain."""
    v = value_of(value)
    if v['by'] == 'photons':
        return {'normalise': 'photons', 'gain': False}
    return {'normalise': 'absorbers' if v['gid_absorbers'] else 'monitor', 'gain': bool(monitor_gain(v))}


def align_settings(value):
    """Alignment's own row set from ``value``: its monitor column, gain and per photon."""
    v = value_of(value)
    column = {'Monc': 'Monc', 'photons': 'Monc', 'Monp': 'Monp', 'time': divisor.TIME_COLUMN, 'none': None}[v['by']]
    return {'monitor': column, 'monitor_gain': bool(monitor_gain(v)) and v['by'] != 'photons',
            'per_photon': v['by'] == 'photons'}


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
    out with each scan's level ('/ Monc'); GID's with its absorbers, ' · absorbers out' or ' · absorbers in'.
    ``gain_known``: the open file records Monp's gain."""
    v = value_of(value)
    by = 'Monc' if v['by'] == 'photons' else v['by']
    if exp == 'reflectivity':
        return divisor.describe(by, False)
    text = divisor.describe(by, monitor_gain(v), v['by'] == 'photons', gain_known if by == 'Monp' else True)
    if exp == 'gid':
        text += ' · absorbers %s' % ('out' if gid_absorbers_out(v) else 'in')
    return text


def gid_absorbers_out(value):
    """Whether GID maps take the absorbers out: the tick, or per incident photon, which takes them out anyway."""
    v = value_of(value)
    return v['gid_absorbers'] or v['by'] == 'photons'


def divide_default(value):
    """True where what is divided by is the default, Monc with its gain (Monp's gain tick matters only for Monp)."""
    v = value_of(value)
    return v['by'] == 'Monc' and v['gain']


def page_default(value, exp):
    """Whether page ``exp``'s norm badge shows its default: Reflectivity's divisor alone (its patch takes a gain out),
    GID's divisor and absorbers, any other page's divisor and gain."""
    v = value_of(value)
    if exp == 'reflectivity':
        return divide_by(v) is None
    if exp == 'gid':
        return divide_default(v) and v['gid_absorbers'] == DEFAULT['gid_absorbers']
    return divide_default(v)


def badge_tip(value, exp):
    """The norm badge's tooltip, one sentence (the badge's words may be long, its tooltip stays short)."""
    v = value_of(value)
    if exp == 'reflectivity':
        words = {'Monc': 'Monc', 'photons': 'Monc', 'Monp': 'Monp', 'time': 'the counting time',
                 'none': 'nothing'}[v['by']]
        return ('Reflectivity divides each frame by %s, and the patch joins the scans (click for Monitors and '
                'detectors).' % words)
    if exp == 'gid':
        return '%s (click for Monitors and detectors).' % describe(v)[:-1]
    return '%s (click for Monitors and detectors).' % divide_words(v)


def divide_words(value):
    """What every experiment divides by, as a clause: 'Every experiment divides by Monc, with its gain correction'."""
    v = value_of(value)
    words = {'Monc': 'Monc', 'photons': 'Monc per incident photon', 'Monp': 'Monp',
             'time': 'the counting time (counts per second)', 'none': 'nothing (counts)'}[v['by']]
    gain = ''
    if v['by'] in ('Monc', 'Monp'):
        gain = ', with its gain correction' if monitor_gain(v) else ', without the gain correction'
    return 'Every experiment divides by %s%s' % (words, gain)


def describe(value):
    """One sentence for Messages: what every experiment now divides by, and GID's absorbers."""
    v = value_of(value)
    gid = 'GID maps take the absorbers out' if v['gid_absorbers'] or v['by'] == 'photons' else \
        'GID maps keep the absorbers in'
    return '%s; %s.' % (divide_words(v), gid)
