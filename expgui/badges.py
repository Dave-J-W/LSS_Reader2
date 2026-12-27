"""The status bar's badges (gap 4f; the owner, 2026-12-23, on #679 idea 2's mockup m679e).

The owner chose: a core set on every page first, the normalisation and every number-changing setting all the
experiments share, then each page's own badges as m679e2 drew them. Main man's reading of the owner's e2 answer on
the Errors pane adds the monitor's error model, the one error setting every experiment shares, to the core set.

- **Core, on every page:** ``norm``, what the page's reductions divide by (the Monitors tab of "Monitors and
  detectors", ``expgui.divide``, one setting for every experiment since #921; Alignment's own monitor row), and
  ``monitor``, the shared monitor model of the Errors pane. Any other key that every
  experiment's ``DEFAULTS`` holds and that changes numbers (``shared_keys``; none today) gets a core badge too.
- **The page's own** (``OWN``): the settings of the experiment on show that change its numbers. Display-only
  settings (the log scale) get none.
- A badge whose setting is away from its default is drawn orange. Preferences' ``state_badges`` (the old GUI's
  setting, read again on every update) shows them always, only when not the default, or never.
- A click shows the badge's control on its page and flashes it; the error badges open the Errors pane; the norm
  badge opens "Monitors and detectors" (#918); a badge with no control in the layout says so in the status bar.
"""

import logging
from collections import namedtuple

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QWidget

from lss_core import errors as errmod
from views import addendumtip

from .errors import KINDS, monitor_of, own_terms, short_text

log = logging.getLogger(__name__)

# key: the badge's name; text: its few words; default: the setting is its default; tip: one sentence;
# target: the objectName of its control, 'errors' for the Errors pane, or None (no control in the layout)
Badge = namedtuple('Badge', 'key text default tip target')

STYLE = 'QLabel { border: 1px solid #8a8f98; border-radius: 8px; padding: 0px 6px; }'
CHANGED_STYLE = 'QLabel { border: 1px solid #b35c00; border-radius: 8px; padding: 0px 6px; background: #fff1e0; }'
FLASH_STYLE = 'border: 2px solid #b35c00; background: #fff1e0;'
MODES = ('on', 'when_not_default', 'off')          # Preferences' state_badges (the old GUI's three)
ENTRY = {'norm': 'exp.badges.norm', 'monitor': 'exp.badges.monitor', 'errors': 'exp.badges.errors'}
PAGE_ENTRY = 'exp.badges.page'                     # every page's own badge but the error model's
NO_CONTROL = 'No control for this in the layout yet: %s'

NORM_TARGET = 'normDialog'      # #918: the norm badge opens "Monitors and detectors" on every page


def _norm_words(st):
    """('/ Monc / gain', is the default, the words for a tooltip) from Alignment's monitor, gain and per-photon
    setting (#921: 'counts' with no monitor, '/ s' over the counting time)."""
    from lss_core import divisor
    mon = st.get('monitor') if 'monitor' in st else 'Monc'
    if not mon:
        return 'counts', False, 'nothing (the counts as recorded)'
    mon = str(mon)
    if mon == divisor.TIME_COLUMN:
        return '/ s', False, 'the counting time'
    if st.get('per_photon') and mon == 'Monc':
        return '/ %s Photons' % mon, False, '%s per incident photon (the gain included)' % mon
    if st.get('monitor_gain', True) and mon in ('Monc', 'Monp'):
        return '/ %s / gain' % mon, mon == 'Monc', '%s counts with the gain correction' % mon
    return '/ %s' % mon, False, '%s counts, no gain correction' % mon


def norm_badge(exp, st, gain_known=False):
    """The core ``norm`` badge of experiment ``exp`` with settings ``st``; None on the Session page. Alignment's
    from its own monitor row; every other experiment's from what every experiment divides by (``st['divide']``,
    ``expgui.divide``). ``gain_known``: the open file records Monp's gain. A click opens Monitors and detectors."""
    from . import divide as D
    if exp == 'alignment':
        text, default, words = _norm_words(st)
        return Badge('norm', text, default, 'Alignment divides y by %s, its own row (click for Monitors and '
                                            'detectors).' % words, NORM_TARGET)
    if exp == 'gisaxs' and st.get('raw_counts'):
        return Badge('norm', 'raw counts', False, 'GISAXS shows the detector\'s raw counts, not per Monc (the '
                                                  'preference for raw counts).', NORM_TARGET)
    if exp in D.TAKES:
        v = st.get('divide')
        return Badge('norm', D.badge_text(v, gain_known=gain_known), D.divide_default(v),
                     '%s (click for Monitors and detectors).' % D.divide_words(v), NORM_TARGET)
    return None


def monitor_badge(monitor_model, takes=True):
    """The core ``monitor`` badge: the monitor model every experiment shares (``monitor_model``: its setting)."""
    m = monitor_of({'monitor_model': monitor_model})
    if m.kind == 'gaussian':
        text = 'monitor σ %.3g %%' % (100 * m.sigma)
    elif m.kind == 'student_t':
        text = 'monitor t ν %g' % m.nu
    else:
        text = 'monitor counting'
    tip = ('The monitor\'s error model, %s, one setting for every experiment (click for the Errors pane).'
           % dict(KINDS)[m.kind])
    if not takes:
        tip = tip[:-1] + '; this page takes no error model.'
    return Badge('monitor', text, m == errmod.MonitorModel(), tip, 'errors')


def errors_badge(st):
    """The page's own error model (the Errors pane's upper part)."""
    kind, _scale, _x = own_terms(st.get('errors'))
    return Badge('errors', '%s errors' % kind, kind == 'default',
                 'This experiment\'s error model: %s (click for the Errors pane).' % short_text(st), 'errors')


def shared_keys(models):
    """The setting keys every experiment model's ``DEFAULTS`` holds, less the display-only ones: core badges."""
    sets = [set(m.DEFAULTS) - set(getattr(m, 'DISPLAY_ONLY', ())) for m in models]
    return sorted(set.intersection(*sets)) if sets else []


def shared_badge(key, st, defaults):
    return Badge(key, '%s: %s' % (key.replace('_', ' '), st.get(key)), st.get(key) == defaults.get(key),
                 'A setting every experiment holds: %s.' % key.replace('_', ' '), None)


def _num(v, kind=float):
    """``v`` as a number, or None when it is not one (a badge then says the value as it is)."""
    try:
        return kind(v)
    except (TypeError, ValueError):
        return None


def _count(drops):
    """How many points a ``drops`` setting drops ({join: [indices]} or lists of them)."""
    if isinstance(drops, dict):
        drops = list(drops.values())
    n = 0
    for d in drops or []:
        n += _count(d) if isinstance(d, (list, tuple, dict)) else 1
    return n


def _reflectivity(st, d):
    out = [errors_badge(st)]
    method = str(st.get('method') or d['method'])
    out.append(Badge('patch', '%s patch' % method, method == d['method'],
                     'The patch method: %s fit (click for its control on Patching).' % method, 'reflMethodComboBox'))
    on = bool(st.get('between_scans', d['between_scans']))
    out.append(Badge('between', 'between-scan step' if on else 'no between-scan step', on == d['between_scans'],
                     'The step between scans is %s the patch\'s error (click for its tick).'
                     % ('in' if on else 'not in'), 'reflBetweenScansCheckBox'))
    if st.get('norm'):
        f = _num(st['norm'])
        f = '%g' % f if f is not None else str(st['norm'])
        out.append(Badge('factor', '÷ %s' % f, False, 'Every point is divided by %s (click for its tick).' % f,
                         'reflNormCheckBox'))
    if st.get('factors'):
        out.append(Badge('factors', 'typed factors', False, 'Join factors typed on Patching replace the fitted ones '
                         '(click for the join\'s factors).', 'reflJoinScaleBox'))
    if st.get('drops'):
        n = _count(st['drops'])
        out.append(Badge('drops', '%d dropped' % n, False, '%d point%s dropped from the patch (click for the joins).'
                         % (n, '' if n == 1 else 's'), 'reflJoinTree'))
    if st.get('qoff'):
        q = _num(st['qoff'])
        q = '%g' % q if q is not None else str(st['qoff'])
        out.append(Badge('qoff', 'Qoff %s' % q, False, 'Qz is shifted by %s Å⁻¹ (click for Qoff).' % q,
                         'reflQoffSpinBox'))
    if st.get('low_qz_slit'):
        out.append(Badge('low_qz', 'low-Qz slit', False, 'The low-Qz slit setting is on (click for its tick).',
                         'reflLowQzCheckBox'))
    if st.get('roi_bad_pixel'):
        out.append(Badge('bad_pixel', 'ROI bad-pixel pass', False, 'The ROI bad-pixel pass is on (click for its '
                                                                   'tick).', 'reflRoiBadPixelCheckBox'))
    return out


def _gid(st, d):
    from . import divide as D
    response = str(st.get('response') or d['response'])
    distance = str(st.get('distance') or d['distance'])
    relax = bool(st.get('relax'))
    v = D.value_of(st.get('divide'))
    out = v['gid_absorbers'] or v['by'] == 'photons'        # #921: per incident photon takes them out too
    return [errors_badge(st),
            Badge('absorbers', 'absorbers %s' % ('out' if out else 'in'), out == D.DEFAULT['gid_absorbers'],
                  'GID maps %s the absorbers (click for Monitors and detectors).' % ('take out' if out else 'keep'),
                  NORM_TARGET),
            Badge('response', 'response: %s' % response, response == d['response'],
                  'The column response the patch divides out: %s (click for its box).' % response,
                  'gidReduceResponseComboBox'),
            Badge('distance', 'distance: %s' % distance, distance == d['distance'],
                  'The S4–detector distance the map is made at: %s (click for its box).' % distance,
                  'gidReduceDistanceComboBox'),
            Badge('relax', 'relax: %s' % ('on' if relax else 'off'), relax == bool(d['relax']),
                  'The relaxed fit of the geometry is %s (click for its tick).' % ('on' if relax else 'off'),
                  'gidReduceRelaxCheckBox')]


def _preset_badge(st):
    from lss_core import mcapresets
    pre = st.get('preset')
    if not isinstance(pre, dict):
        return Badge('preset', 'preset: %s' % mcapresets.DEFAULT, True,
                     'The line-fit preset: %s.' % mcapresets.label(mcapresets.built_in(mcapresets.DEFAULT), False),
                     None)
    meta = pre.get('meta') or {}
    custom = not mcapresets.same(pre, mcapresets.base_of(pre))
    name = 'custom' if custom else (meta.get('id') or meta.get('name') or '?')
    default = not custom and meta.get('kind') == 'built-in' and meta.get('id') == mcapresets.DEFAULT
    return Badge('preset', 'preset: %s' % name, default,
                 'The line-fit preset: %s, set in the main window\'s Fit setup.' % mcapresets.label(pre, custom), None)


def _fluorescence(st, d):
    poisson = bool(st.get('poisson', d['poisson']))
    elements = bool(st.get('elements', d['elements']))
    out = [errors_badge(st),
           Badge('poisson', 'Poisson' if poisson else 'data weights', poisson == d['poisson'],
                 'The line fits weigh each channel by %s, set in the main window\'s Fit setup.'
                 % ('the model (Poisson)' if poisson else 'its data'), None),
           _preset_badge(st),
           Badge('elements', '+ elements' if elements else 'sum only', elements == d['elements'],
                 'The per-element fits after the sum are %s (click for their tick).' % ('on' if elements else 'off'),
                 'fluoElementsCheckBox')]
    if st.get('recommended'):
        out.append(Badge('recommended', 'recommender', False, 'The recommender picks the fit options (click for its '
                                                              'tick).', 'fluoRecommendedCheckBox'))
    return out


def _gixos(st, d):
    out = [errors_badge(st)]
    if st.get('background'):
        out.append(Badge('background', 'background', False, 'A background is subtracted (click for its field).',
                         'gixosBackgroundLineEdit'))
    if st.get('aveframe'):
        out.append(Badge('aveframe', 'frames × %s' % st['aveframe'], False, 'Frames are averaged %s at a time (click '
                                                                           'for the field).' % st['aveframe'],
                         'gixosReduceAveFrameLineEdit'))
    if _num(st.get('avepoint') or 1, int) != _num(d.get('avepoint', 1), int):
        out.append(Badge('avepoint', 'points × %s' % st['avepoint'], False, 'Points are averaged %s at a time (click '
                                                                           'for the box).' % st['avepoint'],
                         'gixosReduceAvePointSpinBox'))
    return out


def _gisaxs(st, d):
    out = [errors_badge(st)]
    if st.get('background'):
        out.append(Badge('background', 'background', False, 'A background is subtracted (click for its field).',
                         'gisaxsBackgroundLineEdit'))
    if not st.get('pinhole', d['pinhole']):
        out.append(Badge('pinhole', 'no pinhole box', False, 'The map uses the whole frame, not the pinhole box '
                                                             '(click for its tick).', 'gisaxsReducePinholeCheckBox'))
    if st.get('distance') is not None:
        out.append(Badge('distance', 'distance typed', False, 'The map is made at the typed distance, %s mm (click '
                                                              'for the field).' % st['distance'],
                         'gisaxsReduceDistanceLineEdit'))
    if st.get('db_pos') is not None:
        out.append(Badge('db_pos', 'DBPos typed', False, 'The map is made at the typed direct-beam position (click '
                                                         'for the field).', 'gisaxsReduceDBPosLineEdit'))
    return out


OWN = {'reflectivity': _reflectivity, 'gid': _gid, 'fluorescence': _fluorescence, 'gixos': _gixos,
       'gisaxs': _gisaxs}


def page_badges(exp, model, monitor_model, shared=()):
    """The badges of the page of experiment ``exp`` (its ``model``, None on the Session page), in order: the core
    set, then its own."""
    from . import divide as D
    st = dict(model.settings) if model is not None else {}
    out = []
    nb = norm_badge(exp, st, D.monp_gain_known(getattr(model, 'exp', None))) if model is not None else None
    if nb is not None:
        out.append(nb)
    out.append(monitor_badge(monitor_model, takes=model is not None and getattr(model, 'ERRORS', True)))
    if model is not None:
        out += [shared_badge(k, st, model.DEFAULTS) for k in shared]
        own = OWN.get(exp)
        try:
            out += own(st, model.DEFAULTS) if own is not None else []
        except (KeyError, TypeError, ValueError, AttributeError):    # a model unlike the experiment's: no own badges
            log.exception('The badges of %s could not be made', exp)
    return out


class BadgeBar(QWidget):
    """The badges at the right of the status bar, left of Messages: one label each, orange when not the default."""

    clicked = pyqtSignal(object)            # the Badge clicked

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('expBadgeBar')
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.row.setSpacing(4)
        self.labels = {}                    # badge key -> its QLabel, in the order shown
        self.badges = {}

    def show_badges(self, badges, mode='on'):
        """Show ``badges`` (a list of ``Badge``) as Preferences' ``state_badges`` ``mode`` says."""
        for lab in self.labels.values():
            self.row.removeWidget(lab)
            lab.hide()                      # not painted at its old place until it goes
            lab.deleteLater()
        self.labels, self.badges = {}, {}
        for b in badges:
            if mode == 'off' or (mode == 'when_not_default' and b.default):
                continue
            lab = QLabel(b.text)
            lab.setObjectName('expBadge_%s' % b.key)
            lab.setCursor(Qt.PointingHandCursor)
            lab.setStyleSheet(STYLE if b.default else CHANGED_STYLE)
            addendumtip.tip(lab, b.tip, ENTRY.get(b.key, PAGE_ENTRY))
            lab.mousePressEvent = lambda ev, bb=b: ev.button() == Qt.LeftButton and self.clicked.emit(bb)
            self.row.addWidget(lab)
            self.labels[b.key] = lab
            self.badges[b.key] = b
        self.setVisible(bool(self.labels))


def flash(widget, times=2, ms=260):
    """Draw ``widget`` with an orange border ``times`` times, then as it was; a click while it flashes adds none."""
    try:
        if widget.property('badgeFlashing'):
            return
        before = widget.styleSheet()
        widget.setProperty('badgeFlashing', True)
    except RuntimeError:                        # the window went before it began
        return
    if not before.strip() or '{' in before:     # rules (or none): add a rule for this widget's class
        on = (before + ' %s { %s }' % (widget.metaObject().className(), FLASH_STYLE)).strip()
    else:                                       # bare declarations: add ours
        on = before + ' ' + FLASH_STYLE

    def step(i=0):
        try:
            widget.setStyleSheet(before if i >= 2 * times or i % 2 else on)
            if i >= 2 * times:
                widget.setProperty('badgeFlashing', False)
                return
        except RuntimeError:                    # the window went while it flashed
            return
        QTimer.singleShot(ms, lambda: step(i + 1))
    step()
