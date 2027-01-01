"""The monitor rule on the Monitors tab of "Monitors and detectors" (#961 batch C).

The owner, 2027-01-01: "on all the hidden options you are finding: make accessible in the detector GUI panels
(pilatus, vortex, monitors) or if only applicable to a single experiment-type, find somewhere to put for now".

The rule (``lss_core.monitordoubt``, #601) leaves out the points where the monitor or the detector misbehaved. It is
the preference ``monitor_doubt``, shared with the old GUI, whose Preferences › Monitor doubt row the layout's File ›
Preferences… hosts: its level (0-3), the tests it uses and their thresholds (``monitordoubt.Settings.as_dict()``;
``{}`` keeps the defaults). The experiments whose models take it (``ExperimentModel.MONITOR_DOUBT``: Reflectivity and
its burn test, the GID maps and GID's burn test, XFNTR and EXAFS) read it as each reduction starts
(``follow_monitor_doubt``) and write it into their recipes; GIXOS, GISAXS, the tracks, GID Dynamics and
Fluorescence's burn do not take it. Which experiments take it, and how its 2000 counts/s cut meets the SDD/Vortex
tab's Slow points tick, are the owner's decisions (#961, decision 3): nothing here changes either.

``value_of`` the whole rule, ``stored`` what the preference keeps, ``word_forms`` the words for the norm badge's
tooltip away from the defaults, ``tests_text`` the Monitors tab's line on the tests and thresholds, ``describe`` the
sentence for Messages. The tab's controls are ``expgui.normdialog``'s (its "Tests and thresholds…" dialog is
``normdialog.RuleDialog``).
"""
from lss_core import monitordoubt as md

PREF = 'monitor_doubt'
ENTRY = 'exp.norm.monitor-rule'
DEFAULT = md.Settings().as_dict()
LEVEL_TEXT = {level: '%d %s' % (level, name) for level, name in md.LEVELS.items()}     # as the old row's combo
# who takes it, in words (the models with MONITOR_DOUBT, and the burn tests of Reflectivity and GID)
TAKEN_BY = 'Reflectivity, the GID maps, the burn tests, XFNTR and EXAFS'


def thresholds():
    """The thresholds "Tests and thresholds…" sets, as the old row's dialog sets them, in per cent
    (``prefsdialog.MONITOR_THRESHOLDS``: (field, label, tooltip, Addendum key or ''))."""
    import prefsdialog
    return prefsdialog.MONITOR_THRESHOLDS


def tip_of(test):
    """A test's tooltip, the old row's words (``prefsdialog.MONITOR_TESTS_TIP``) as a sentence."""
    import prefsdialog
    t = prefsdialog.MONITOR_TESTS_TIP.get(test) or test
    return t[:1].upper() + t[1:] + '.'


def value_of(rule):
    """The whole rule from ``rule`` (the preference's dict, possibly partial, or None): ``Settings.from_prefs``, whose
    unknown keys and bad values keep their defaults, as a dict."""
    return md.Settings.from_prefs(dict(rule or {})).as_dict()


def stored(rule):
    """What the preference keeps for ``rule``: ``{}`` at the defaults (the preference's own default), else the whole
    rule, as the old row writes it."""
    v = value_of(rule)
    return {} if v == DEFAULT else v


def is_default(rule):
    return value_of(rule) == DEFAULT


def own_tests(rule):
    """Whether ``rule``'s tests or thresholds (anything but its level) are away from their defaults."""
    v = value_of(rule)
    v['level'] = DEFAULT['level']
    return v != DEFAULT


def word_forms(rule):
    """The words for the norm badge's tooltip where ``rule`` is away from its defaults, longest first, so that the
    tooltip takes the longest that keeps it one short sentence; [] at the defaults: 'monitor rule at level 2 (drifts)'
    ('… with its own tests or thresholds'), 'monitor rule level 2' (', own tests'), 'monitor rule 2'."""
    v = value_of(rule)
    if v == DEFAULT:
        return []
    own = own_tests(v)
    level = v['level']
    return ['monitor rule at level %d (%s)%s' % (level, md.LEVELS[level],
                                                 ' with its own tests or thresholds' if own else ''),
            'monitor rule level %d%s' % (level, ', own tests' if own else ''),
            'monitor rule %d' % level]


def tests_text(rule):
    """The Monitors tab's line on the tests and thresholds: at their defaults, or how many tests are used and the
    thresholds the dialog sets that are away from theirs ('8 of the 10 tests; Monc drop 7 %')."""
    v = value_of(rule)
    parts = []
    if tuple(v['tests']) != tuple(DEFAULT['tests']):
        parts.append('%d of the %d tests' % (len(v['tests']), len(md.TESTS)))
    shown = set()
    for field, label, _tip, _key in thresholds():
        shown.add(field)
        if abs(v[field] - DEFAULT[field]) > 1e-12:
            parts.append('%s %g %%' % (label, round(100 * v[field], 1)))
    if any(v[k] != DEFAULT[k] for k in DEFAULT if k not in ('level', 'tests') and k not in shown):
        parts.append('other values of the preference changed')
    if not parts:
        return 'Its tests and thresholds are at their defaults.'
    return 'Its own tests and thresholds: %s.' % '; '.join(parts)


def describe(rule):
    """One sentence for Messages: the rule now, and who takes it."""
    v = value_of(rule)
    own = ' with its own tests or thresholds' if own_tests(v) else ''
    return 'The monitor rule is at level %d (%s)%s; %s take it.' % (v['level'], md.LEVELS[v['level']], own, TAKEN_BY)
