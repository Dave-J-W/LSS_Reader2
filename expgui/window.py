"""A prototype of the experiment-type layout (``expgui/layout.py``; plan: ``docs/gui/experiment_layout.md``).

The owner, 2026-12-01: "Propose also two designs hierarchies: experiment tab and sub tabs for dynamics and reduced
data etc, each with multiple figures and an alternative hierarchy where the main tabs are the subtab categories
(reduced data plotting, dynamics, fitting, raw view) and the subtabs are the experiment types. I want to see and
try both."

What can be tried:
  - **Design A** (the owner, 2026-12-23: the Experiment layout becomes the default with design A only; By stage
    dropped): the experiments on the main tabs (Reflectivity, GID, ...), their stages (Raw data, Reduce & fit,
    Dynamics & burn, Compare) on the sub-tabs. ``hierarchy='stage'`` from an older caller or command line still
    opens, as design A.
  - **The Data dock** (left): the open SPEC file's series, as ``lss_core.series`` identifies them, each under the
    experiment it is routed to (``layout.ROUTES``; a burn by its detector angle). Double-click one to go to its
    page. "Mock session" shows every experiment at once.
  - **Reduce on arrival**: with it on, every new series is queued and reduced. In the mock session this is
    simulated (no reduction runs; "Simulate a new scan" adds a series). With a real SPEC file open, a series that
    arrives through ``add_series`` and is routed to a functional experiment is reduced for real, one at a time, by
    that experiment's model (``reduce_series``): queued, reducing, then reduced (the id it was saved under in the
    workbook, which its Compare page lists) or failed (the reason in the tooltip and the status bar).
**Reflectivity is functional** (#399, the owner, 2026-12-02: "one experiment, polished"): its four pages are
``expgui/refl.py``, over one model that reduces a real SPEC file with ``lss_core.Experiment`` (File › Open).
**Alignment & beam** is too (2026-12-10): ``expgui/align.py``, each scan's curve and fit, the beam's size, g_l2,
g_l3 and the absorber ratio, the session's heights, saved scan curves compared. **Fluorescence** is too (2026-12-10):
``expgui/fluo.py``, XFNTR by the main window's Fit lines (lss_core.fitlines) with its Fit check and per-element
pages, EXAFS's first screen, a fluorescence burn on Dynamics, saved curves compared. The other experiments are still
mock pages: their controls are labels that say where each function lives today, their figures mock curves
(``expgui/figures.py``). The main window is unchanged.
"""
import importlib
import logging
import os
import re

from PyQt5.QtCore import QSize, Qt, QTimer, pyqtSlot
from PyQt5.QtGui import QBrush, QColor
from PyQt5.QtWidgets import (QAction, QCheckBox, QDockWidget, QFileDialog, QFrame,
                             QGridLayout,
                             QGroupBox, QHBoxLayout, QLabel, QMainWindow, QPushButton,
                             QScrollArea, QSizePolicy, QStackedWidget, QTabWidget, QTreeWidget,
                             QTreeWidgetItem, QVBoxLayout, QWidget)

from . import layout as L
from . import badges as B
from . import refl as R
from .base import series_label, set_dock_selection
from .errors import MONITOR_PREF
from .panes import DEFAULT_HEIGHT as PANES_HEIGHT, PANES, TITLE as PANE_TITLE, PanesDock, StatusMessages
from ngui import theme
from views import addendumtip
from views.scanlist import ScanListPanel

CELL_ROLE = Qt.UserRole + 40
# The Data dock's selector (the owner, 2026-12-23): the old GUI's scan list by default, the series routed by
# experiment behind a tick, kept in the preferences under SERIES_SELECTOR_PREF.
SERIES_SELECTOR_PREF = 'expgui_series_selector'
DOCK_MAX_SHARE = 0.4               # the Data dock widens to fit its scan lines, up to this share of the window
DOCK_TITLE = {False: 'Data: scans, as in the old GUI', True: 'Data: series, routed by kind'}
# A mock page's placeholder label: its control's text -> (the short tooltip, its Addendum entry); the "today:" line
# under each label says where the function lives now. Any other placeholder takes the general entry.
LIVE_CONTROL = {'timeline': 'Timeline: scans, results, notes, resets'}   # a live figure -> its control's label
PLACEHOLDER_SHORT = 'A placeholder for a control this layout does not have yet.'
PLACEHOLDER_TIPS = {
    'Timeline: scans, results, notes, resets': ('Opened from the main window, the Timeline on the right is its '
                                                'Timeline tab, live; opened alone, an illustration.',
                                                'exp.session.placeholder-timeline'),
    'Every saved result, by experiment': ('A placeholder: today this is the workbook and the Compare tab.',
                                          'exp.session.placeholder-saved-results'),
    'File > Export…': ('A placeholder: today this is this window\'s File › Export….',
                       'exp.session.placeholder-export-all'),
    'Text files from disk: 1-D plots, 2-D maps': ('A placeholder: today these are the Plot and 2D_Plot tabs.',
                                                  'exp.session.placeholder-text-files'),
    'Reduce new data automatically': ('A placeholder: today this is the live updates.',
                                      'exp.session.placeholder-reduce-new'),
    'Remake stale results': ('A placeholder: today this is the live remakes.',
                             'exp.session.placeholder-remake-stale'),
}
log = logging.getLogger(__name__)

# The functional experiments: id -> a module (or its dotted name, imported when first needed) that has ``Model`` (an
# ``ExperimentModel`` class) and ``PAGES`` (stage -> page class, built as ``PAGES[stage](model)``). An experiment
# without an entry, or a stage the module lacks, is a mock page.
EXPERIMENT_MODULES = {'reflectivity': 'expgui.refl', 'alignment': 'expgui.align',
                      'fluorescence': 'expgui.fluo', 'gid': 'expgui.gid', 'gixos': 'expgui.gixos',
                      'gisaxs': 'expgui.gisaxs'}


def experiment_module(exp):
    """The module registered for experiment ``exp``, or None."""
    mod = EXPERIMENT_MODULES.get(exp)
    if isinstance(mod, str):
        mod = importlib.import_module(mod)
    return mod


def functional_names(loaded=None):
    """The names of the experiments that have a module (``loaded``: the ids that loaded; default the registry), in
    the layout's order, as a sentence: 'Reflectivity is', 'Reflectivity and Alignment & beam are'."""
    loaded = EXPERIMENT_MODULES if loaded is None else loaded
    names = [L.EXP_NAME[e] for e in L.EXP_IDS if e in loaded]
    if len(names) > 2:
        text = ', '.join(names[:-1]) + ' and ' + names[-1]
    else:
        text = ' and '.join(names)
    return '%s %s' % (text, 'is' if len(names) == 1 else 'are')

MOCK_SESSION = [   # (series label, scans, routed kind): a session with every experiment in it
    ('S# 2', [2], 'alignment'), ('S# 3', [3], 'direct_beam'), ('S# 4', [4], 'burn-ref'),
    ('S# 6–9', [6, 7, 8, 9], 'reflectivity'), ('S# 11–12', [11, 12], 'gid'), ('S# 14', [14], 'burn-gid'),
    ('S# 16–24', list(range(16, 25)), 'xfntr'), ('S# 26', [26], 'burn-fluo'), ('S# 27–29', [27, 28, 29], 'gixos'),
    ('S# 31', [31], 'gisaxs'), ('S# 33–36', [33, 34, 35, 36], 'reflectivity'),
]
PROVENANCE = {     # the one line under each result (ngui principle 5), as it would read
    'reflectivity': 'S# 6–9 · joint fit · budget errors · / Monc · saved R0007 v2',
    'gid': 'S# 11–12 · pinhole map · background patch · 2 peaks, pseudo-Voigt · saved G0003 v1',
    'fluorescence': 'S# 16–24 · Fit lines, reader\'s fit · escapes stripped · Poisson · saved F0002 v1',
    'gixos': 'S# 27–29 · cuts against β − α · background subtracted · saved D0001 v1',
    'gisaxs': 'S# 31 · qy cut at the Yoneda band · saved S0001 v1',
    'alignment': 'S# 2 · sh fit, Gaussian · FWHM 66 µm · saved A0001 v1',
}
RESULT_LETTER = {'reflectivity': 'R', 'gid': 'G', 'fluorescence': 'F', 'gixos': 'D', 'gisaxs': 'S', 'alignment': 'A'}


def session_from_spec(path, exp=None):
    """The series of the SPEC file ``path`` as (label, scans, routed kind): ``lss_core.series`` identifies them; a
    burn is routed by its detectors and detector angle (``lss_core.series.burn_kind``: the Vortex alone to
    Fluorescence › Dynamics, else GID above 2° Det_Th). Det_Th is read with lss_core.burn.scan_dth_deg, as
    Experiment.burn reads it, but at the scan's point 0 (Experiment.burn reads it at the first point with an image;
    Det_Th is constant during a burn), else from the header. ``exp``: the file's
    ``lss_core.Experiment`` already read (``open_spec`` reads it once for every model), else read here."""
    from lss_core import series as sermod
    from lss_core.experiment import Experiment
    exp = exp if exp is not None else Experiment(path)
    out = []
    for s in sermod.all_series(sermod.scan_info(exp._data, exp._par)):
        scans = sorted(set(int(n) for n in s.data_scans)) or sorted(set(int(n) for n in s.scans.values()))
        kind = s.kind
        if kind == 'burn':
            from lss_core import burn as burnmod
            sc = exp.scans[scans[0]]
            try:                       # as Experiment.burn reads it (#399 part 3); else the header's
                dth = burnmod.scan_dth_deg(sc, 0)
            except (KeyError, TypeError, ValueError, IndexError):
                try:
                    dth = float(sc.parameters.get('Det_Th'))
                except (KeyError, TypeError, ValueError, IndexError):
                    dth = None
            kind = sermod.burn_kind(sc.detectors, dth)
        out.append((series_label(scans), scans, kind))     # as every model names a series ('S# 2, 7', M6)
    return out


class Page(QWidget):
    """One cell of the table: its left column (groups of controls, each with where it lives today) and
    its figures, drawn on first show."""

    def __init__(self, key, cell, window):
        super().__init__()
        self.key, self.cell, self.window = key, cell, window
        self.setObjectName('expPage_%s_%s' % key if key[1] else 'expPage_session')
        self.drawn = False
        self.canvases = []
        self.live = {}              # a figure's kind -> the live widget drawn instead (the Session page's Timeline)
        self.today = {}             # a control's label -> its "today:" line
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        exp, stage = key
        title = QLabel('<b>%s</b>' % (L.EXP_NAME[exp] + ' · ' + L.STAGE_NAME[stage] if stage else 'Session'))
        title.setToolTip(dict((e[0], e[3]) for e in L.EXPERIMENTS).get(exp, '') + (
            '\n' + L.STAGE_TIP.get(stage, '') if stage else ''))
        lv.addWidget(title)
        if exp != 'session':
            mock = QLabel('<span style="color:#a05a00">Mock page: not functional yet (%s)</span>' % functional_names(
                getattr(window, 'modules', None)))
            if exp in getattr(window, 'load_errors', {}):
                mock.setText(mock.text() + '<br>Could not load: %s' % window.load_errors[exp])
            mock.setWordWrap(True)
            mock.setToolTip('The layout of this page as planned (docs/gui/experiment_layout.md): its controls are '
                            'labels, its figures illustrative curves. Only the experiments named reduce real '
                            'data in this build (#399)')
            lv.addWidget(mock)
        for gtitle, items in cell.get('groups', []):
            box = QGroupBox(gtitle)
            bv = QVBoxLayout(box)
            bv.setSpacing(2)
            for control, was in items:
                lab = QLabel('• %s' % control)
                lab.setWordWrap(True)
                short, key = PLACEHOLDER_TIPS.get(control, (PLACEHOLDER_SHORT, 'exp.placeholder'))
                addendumtip.tip(lab, short, key)
                bv.addWidget(lab)
                today = QLabel('<span style="color:%s">today: %s</span>' % (theme.MUTED, was))
                today.setWordWrap(True)
                today.setStyleSheet('margin-left: 10px; font-size: 90%;')
                self.today[control] = today
                bv.addWidget(today)
            lv.addWidget(box)
        if stage in ('raw', 'reduce', 'dynamics'):
            auto = L.AUTO_REDUCTION.get({'reduce': exp, 'dynamics': 'burn-ref' if exp == 'reflectivity' else
                                         'burn-gid' if exp == 'gid' else 'burn-fluo' if exp == 'fluorescence' else
                                         exp}.get(stage, ''), '')
            if auto and stage != 'raw':
                note = QLabel('<i>Reduced on arrival: %s</i>' % auto)
                note.setWordWrap(True)
                lv.addWidget(note)
        lv.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(left)
        scroll.setMinimumWidth(270)
        scroll.setMaximumWidth(340)
        h.addWidget(scroll)
        right = QWidget()
        self.grid = QGridLayout(right)
        self.grid.setContentsMargins(0, 0, 0, 0)
        h.addWidget(right, 1)
        right_v = right
        self.figures = list(cell.get('figures', []))
        self.right = right_v
        if stage == 'reduce':
            prov = QLabel('<span style="color:%s">provenance: %s · Add a note…</span>' % (theme.MUTED, PROVENANCE[exp]))
            prov.setToolTip('Every result keeps one line of where it came from (ngui principle 5)')
            self.provenance = prov
        else:
            self.provenance = None

    def showEvent(self, ev):
        super().showEvent(ev)
        if not self.drawn:
            self.draw()

    def draw(self):
        """Build the figures (once)."""
        from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
        from matplotlib.figure import Figure
        from . import figures as expfigures
        n = len(self.figures)
        cols = 1 if n == 1 else 2
        for i, (kind, caption) in enumerate(self.figures):
            card = QFrame()
            card.setFrameShape(QFrame.StyledPanel)
            v = QVBoxLayout(card)
            v.setContentsMargins(4, 4, 4, 4)
            cap = QLabel(caption)
            cap.setWordWrap(True)
            cap.setStyleSheet('font-weight: 600;')
            v.addWidget(cap)
            span = 2 if (n % 2 == 1 and i == n - 1 and n > 1) else 1
            live = self.live.get(kind)
            if live is not None:            # the owner, 2026-12-23: the main window's Timeline, live
                cap.setText('The session: the main window\'s Timeline, live')
                cap.setToolTip('The main window\'s Timeline tab, drawn here too as it is drawn there: clicks, notes '
                               'and choices act there; zoom and scroll are this page\'s own')
                v.addWidget(live, 1)
                if LIVE_CONTROL.get(kind) in self.today:
                    self.today[LIVE_CONTROL[kind]].setText('<span style="color:%s">today: the panel on the right, '
                                                           'live (the main window\'s Timeline tab)</span>' % theme.MUTED)
                self.grid.addWidget(card, i // cols, i % cols, 1, span)
                continue
            fig = Figure(figsize=(4, 3), layout='constrained')
            canvas = FigureCanvasQTAgg(fig)
            canvas.setObjectName('expFig_%s' % kind)
            canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            canvas.setMinimumHeight(170)
            import matplotlib
            with matplotlib.rc_context({'font.size': 8.5}):      # small text: four figures to a page
                expfigures.draw(fig.add_subplot(111), kind, seed=i)
            v.addWidget(canvas, 1)
            self.grid.addWidget(card, i // cols, i % cols, 1, span)
            self.canvases.append(canvas)
        if self.provenance is not None:
            self.grid.addWidget(self.provenance, (n + cols - 1) // cols, 0, 1, cols)
        self.drawn = True


def _file_energy(exp):
    """The open file's energy (keV) from its first scan's wavelength, for the Absorbers dialog's calculator; None
    without a file or a wavelength."""
    from lss_core import absorbers as ab
    try:
        wl = next(iter(exp.scans.values())).parameters.get('Wavelength')
        return ab.energy_kev(wl) if isinstance(wl, (int, float)) and wl > 0 else None
    except (AttributeError, StopIteration, TypeError, ValueError):
        return None


class ExperimentWindow(QMainWindow):
    """Design A over the pages (``layout.CELLS``), the Data dock with the routed series, and reduce on arrival."""

    def __init__(self, parent=None, spec_path=None, hierarchy='experiment', out_dir=None, old_window=None,
                 mock=None):
        """``mock``: with no ``spec_path``, the mock session (True) or no file at all (False); by default the mock
        session only for the prototype on its own, never for the reader's window (opened from the old window): a
        fresh start shows no file (the flip, 2026-12-24).
        ``old_window``: the old window it is opened from (MainWindow.showExperimentLayouts), kept as ``oldWindow``
        and never its Qt parent (the fix round of the flip, 2026-12-24: a child of the hidden old window made Qt count
        no visible window, so closing the Addendum or any parentless dialog ended the program). A ``parent`` that is
        an old window (``prefs.is_old_window``) is taken as ``old_window``, as callers before the fix passed it."""
        from . import prefs as layout_prefs
        if old_window is None and layout_prefs.is_old_window(parent):
            old_window, parent = parent, None
        super().__init__(parent)
        self.oldWindow = old_window                # before anything below reads it (the Timeline, the preferences)
        self.startsMock = (old_window is None) if mock is None else bool(mock)
        self.setObjectName('ExperimentLayoutWindow')
        try:
            self._build(spec_path, out_dir)
        except Exception:                          # a half-built window: its work stopped, then deleted (the caller
            try:                                   # shows the old GUI instead, LSS_Reader.show_start)
                self.stop_work(timers=True)
            except Exception:                      # noqa: BLE001 (what was made goes all the same)
                log.info('the half-built layout\'s work not stopped', exc_info=True)
            self.deleteLater()
            raise

    def _build(self, spec_path, out_dir):
        """The window's parts, the models, menus, docks and pages; then ``spec_path`` opened, or the mock session."""
        self.setWindowTitle('LSS Reader — experiment layouts (prototype)')
        self.resize(1440, 900)
        theme.apply(self)
        self.models, self.modules, self.load_errors = {}, {}, {}
        for exp in L.EXP_IDS:                      # one that fails to load stays a mock page; the others go on
            if exp not in EXPERIMENT_MODULES:
                continue
            try:
                mod = experiment_module(exp)
                if not hasattr(mod, 'Model') or not hasattr(mod, 'PAGES'):
                    raise AttributeError('the module has no Model or PAGES')
                self.models[exp] = mod.Model(self)
                self.modules[exp] = mod
            except Exception as e:                 # noqa: BLE001 (said in the log and the status bar)
                if exp == 'reflectivity':          # the window's own experiment: no window without it
                    raise
                self.load_errors[exp] = e
                log.exception('Experiment %s could not be loaded', exp)
        self.refl = self.models['reflectivity']
        self.out_dir = None
        self.spec_path = None
        self.pages = {}
        for k, cell in L.CELLS.items():
            mod = self.modules.get(k[0])
            if mod is not None and k[1] in mod.PAGES:
                self.pages[k] = mod.PAGES[k[1]](self.models[k[0]])
            else:
                self.pages[k] = Page(k, cell, self)
        if self.load_errors:
            self.say('Not loaded, shown as mock pages: %s' % '; '.join(
                '%s (%s)' % (L.EXP_NAME[e], err) for e, err in self.load_errors.items()), warning=True)
        self.pages[('session', '')] = Page(('session', ''), L.SESSION, self)
        # the owner, 2026-12-23 ("Embed the Timeline"): opened from the main window, the Session page's first panel
        # is that window's Timeline, live (MainWindow.timelineFollower); opened alone, the illustration stays
        follower = getattr(self.oldWindow, 'timelineFollower', None)
        self.sessionTimeline = follower() if callable(follower) else None
        if self.sessionTimeline is not None:
            self.pages[('session', '')].live['timeline'] = self.sessionTimeline
        if hasattr(self.refl, 'joinRequested'):     # a join clicked in the atlas: Patching on show at it (#882)
            self.refl.joinRequested.connect(lambda _j: self.goto('reflectivity', 'patching'))
        for exp, model in self.models.items():
            model.saved.connect(lambda rid, e=exp: self.result_saved(rid, e))
            model.savedOf.connect(lambda rid, scans, e=exp: self.result_saved(rid, e, scans))
            model.busy.connect(self.job_busy)
            model.reduced.connect(self.result_made)
            model.reduced.connect(lambda e=exp: self.model_reduced(e))
            if hasattr(model, 'noted'):             # #864: Reflectivity's Qoff set by itself, its run's median
                model.noted.connect(self.note)
        self.follow_auto_save()
        self.build_menus()
        self.hierarchy = 'experiment'      # design A only (the owner, 2026-12-23); the argument is kept for old callers
        self.main = None
        self.current = ('reflectivity', 'reduce')
        self.session = []           # dicts: label, scans, kind, exp, stage, status, result
        self.counter = {}
        central = QWidget()
        cv = QVBoxLayout(central)
        cv.setContentsMargins(4, 4, 4, 4)
        bar = QHBoxLayout()
        self.auto = QCheckBox('Reduce on arrival')
        self.auto.setObjectName('expAutoReduceCheckBox')
        self.auto.setChecked(True)
        addendumtip.tip(self.auto, 'Reduce every new series by its experiment\'s pipeline as soon as its data are on '
                                   'disk.', 'exp.session.auto-reduce')
        self.auto.toggled.connect(self.auto_toggled)
        bar.addWidget(self.auto)
        new = self.simulateButton = QPushButton('Simulate a new scan')
        new.setObjectName('expSimulatePushButton')
        new.setToolTip('Add a series of the next kind to the session, as if it had just been measured')
        new.clicked.connect(self.simulate_new)
        bar.addWidget(new)
        mock = self.mockButton = QPushButton('Mock session')
        mock.setObjectName('expMockPushButton')
        mock.setToolTip('A session with every experiment in it')
        mock.clicked.connect(lambda: self.load_session(MOCK_SESSION, 'mock session'))
        bar.addWidget(mock)
        cv.addLayout(bar)
        import flowrow                             # wraps on a narrow window, so the Data dock can be wide (12-23)
        flowrow.wrap_row(bar, 'expTopBar')
        self.banner = QLabel('')
        self.banner.setObjectName('expBannerLabel')
        self.banner.setStyleSheet('background:#fff7d6; border:1px solid #e6d58a; padding:3px;')
        self.banner.hide()
        cv.addWidget(self.banner)
        self.host = QVBoxLayout()
        cv.addLayout(self.host, 1)
        self.setCentralWidget(central)
        dock = QDockWidget(DOCK_TITLE[False], self)
        dock.setObjectName('expDataDock')
        self.dataDock = dock
        holder = QWidget()
        hv = QVBoxLayout(holder)
        hv.setContentsMargins(0, 0, 0, 0)
        self.seriesSelectorBox = QCheckBox('Series selector (new)')
        self.seriesSelectorBox.setObjectName('expSeriesSelectorCheckBox')
        addendumtip.tip(self.seriesSelectorBox, 'Show the series routed by experiment instead of the old GUI\'s scan '
                                                'list; both choose the same scans.', 'exp.session.series-selector')
        hv.addWidget(self.seriesSelectorBox)
        self.scanList = ScanListPanel()
        self.scanList.chosen.connect(self.scans_chosen)
        self.tree = QTreeWidget()
        self.tree.setObjectName('expDataTree')
        self.tree.setHeaderLabels(['Series', 'Status'])
        self.tree.setColumnWidth(0, 170)
        addendumtip.tip(self.tree, 'The session\'s scans as the scan identification sees them, each under the '
                                   'experiment it goes to; double-click one for its page.', 'exp.session.data-tree')
        self.tree.itemDoubleClicked.connect(self.tree_clicked)
        self.dataStack = QStackedWidget()
        self.dataStack.setObjectName('expDataStack')
        self.dataStack.addWidget(self.scanList)
        self.dataStack.addWidget(self.tree)
        hv.addWidget(self.dataStack, 1)
        dock.setWidget(holder)
        self.addDockWidget(Qt.LeftDockWidgetArea, dock)
        set_dock_selection(self.scanList.selected_scans)
        self.dockAction = dock.toggleViewAction()
        self.dockAction.setText('&Data dock')
        self.dockAction.setObjectName('expDataDockAction')
        addendumtip.tip(self.dockAction, 'Show or hide the Data dock, the one place scans are chosen.',
                        'exp.session.data-dock-action')
        self.viewMenu.addAction(self.dockAction)
        self.build_panes()
        self.viewMenu.addSeparator()
        og = self.oldGuiAction = QAction('Switch to the old GUI', self)     # the flip (2026-12-24)
        og.setObjectName('expOldGuiAction')
        addendumtip.tip(og, 'Shows the old GUI on this file instead of the layout, and starts in it next time.',
                        'exp.old-gui')
        og.triggered.connect(self.switch_to_old_gui)
        self.viewMenu.addAction(og)
        self.oldGui = None                         # the old window built by the switch when opened alone
        self.seriesSelectorBox.setChecked(series_selector_shown())
        self.show_selector(self.seriesSelectorBox.isChecked())
        self.seriesSelectorBox.toggled.connect(self.series_selector_toggled)
        for model in self.models.values():         # the scan list follows the series on show of the page on show
            model.seriesChanged.connect(self.follow_series)
        self.reading = None                        # the open file's lss_core.Experiment (the scan list's lines)
        self.real = False
        self.arriving = None                       # the real series being reduced on arrival: (series, model)
        self.arrivalTimer = QTimer(self)           # polls the model's worker (no event loop of its own here)
        self.arrivalTimer.setInterval(100)
        self.arrivalTimer.timeout.connect(self.arrival_step)
        self.timer = QTimer(self)
        self.timer.setInterval(400)
        self.timer.timeout.connect(self.advance)
        self.build_tabs()
        if spec_path:
            self.open_spec(spec_path, out_dir)
        elif self.startsMock:
            self.load_session(MOCK_SESSION, 'mock session')
        else:                                      # the reader's window with no file: empty, Mock session a click away
            self.load_session([], 'no file open')

    # ---- a real file (#399) ----

    def build_menus(self):
        m = self.menuBar().addMenu('&File')
        a = QAction('&Open SPEC file…', self)
        a.setObjectName('expOpenAction')
        a.setShortcut('Ctrl+O')
        a.setToolTip('Open a SPEC file: its series are identified and routed; Reflectivity reduces them')
        a.triggered.connect(self.choose_spec)
        m.addAction(a)
        b = QAction('Output &folder…', self)
        b.setObjectName('expOutputAction')
        b.setToolTip('Where the workbook (<SPEC file>_reader.xlsx) goes, never beside the data; File › Export… writes '
                     'into extracted_data beside the SPEC file')
        b.triggered.connect(self.choose_out)
        m.addAction(b)
        e = QAction('&Export…', self)               # gap 4b (#795, mexb1): every write-out of the layout
        e.setObjectName('expExportAction')
        e.setShortcut('Ctrl+E')
        e.triggered.connect(self.export_dialog)
        m.addAction(e)
        self.exportAction = e
        m.setToolTipsVisible(True)                  # the Export item says why it is greyed
        self.follow_export_action()
        c = QAction('&Reload', self)
        c.setObjectName('expReloadAction')
        c.setShortcut('F5')
        c.setToolTip('Read the SPEC file again (new scans since it was opened)')
        c.triggered.connect(lambda: self.spec_path and self.open_spec(self.spec_path, self.out_dir))
        m.addAction(c)
        m.addSeparator()
        pr = QAction('&Preferences…', self)      # the Preferences gap (2026-12-24): the old window's dialog, hosted
        pr.setObjectName('expPreferencesAction')
        addendumtip.tip(pr, 'The preferences both windows share; rows the layout does not follow are greyed.',
                        'exp.preferences')
        pr.triggered.connect(self.show_preferences)
        m.addAction(pr)
        self.preferencesAction = pr
        self.preferencesDialog = None
        m.addSeparator()
        q = QAction('&Close', self)
        q.setShortcut('Ctrl+W')
        q.triggered.connect(self.close)
        m.addAction(q)
        v = self.menuBar().addMenu('&View')
        v.setObjectName('expViewMenu')
        v.setToolTipsVisible(True)
        self.viewMenu = v                          # its Data dock item is added with the dock
        self.build_settings_menu()
        import framecopy                           # #581: the same action as the main window's Tools menu
        from lss_toolbox import menu as toolsmenu, studies
        from . import prefs as layout_prefs
        # the Tools gap (2026-12-24): the old window's Tools menu moved in, the catalogue and Studies, then Compress
        t = toolsmenu.install(self, spec_file=lambda: self.spec_path, open_spec=self.open_spec,
                              notify=lambda text: self.say(text),
                              choose=lambda path: layout_prefs.keep(self, studies.PREF, path))
        t.setTitle('&Tools')
        t.setObjectName('expToolsMenu')
        self.toolsMenu = t
        t.addSeparator()
        self.compressAction = framecopy.make_action(self, self.compress_frames)
        t.addAction(self.compressAction)
        h = self.menuBar().addMenu('&Help')
        h.setObjectName('expHelpMenu')
        h.setToolTipsVisible(True)
        # the Help gap (2026-12-24): the old window's Help menu, in its order, each item doing what the old one does
        ec = QAction('&Error contributions…', self)
        ec.setObjectName('expErrorContributionsAction')
        addendumtip.tip(ec, 'Opens a window with every contribution to the error bars, its formula and example '
                        'figures.', 'main.error-contributions')
        ec.triggered.connect(self.show_error_contributions)
        h.addAction(ec)
        self.errorWindow = None
        doc = QAction('&Documentation', self)
        doc.setObjectName('expDocumentationAction')
        addendumtip.tip(doc, 'Opens the quick-start guide: open, reduce, export.', 'main.documentation')
        doc.triggered.connect(self.show_documentation)
        h.addAction(doc)
        ad = QAction('&Addendum…', self)
        ad.setObjectName('expAddendumAction')
        ad.setToolTip(addendumtip.ACTION_TIP)
        ad.triggered.connect(lambda: __import__('views.addendumwindow', fromlist=['x']).open_addendum())
        h.addAction(ad)
        ab = QAction('&About', self)
        ab.setObjectName('expAboutAction')
        ab.setToolTip('The version, the commit it was built from, and the copyright.')
        ab.triggered.connect(self.show_about)
        h.addAction(ab)

    # ---- Help (the Help gap, 2026-12-24: views.helpmenu, shared with the old window) ----

    def show_documentation(self):
        """Help › Documentation: the quick-start guide, as the old window opens it. Returns the QUrl."""
        from lss_core.resources import resource
        from views import helpmenu
        return helpmenu.open_documentation(resource, lambda text: self.say(text, warning=True))

    def show_about(self):
        """Help › About: the old window's box (views.helpmenu.about_text). Returns the box, shown."""
        from PyQt5.QtCore import Qt
        from PyQt5.QtWidgets import QMessageBox
        from lss_core.resources import resource
        from views import helpmenu
        box = QMessageBox(self)
        box.setAttribute(Qt.WA_DeleteOnClose)       # one box per opening, gone once closed
        box.setObjectName('expAboutBox')
        box.setWindowTitle('About')
        box.setText(helpmenu.about_text(resource))
        box.open()
        return box

    def show_error_contributions(self):
        """Help › Error contributions…: the old window's window (#213), kept once made and refreshed each time it is
        opened; its examples are on NX (the layout's own results are in the Errors pane). Returns the window."""
        from PyQt5.QtCore import Qt
        from PyQt5.QtWidgets import QApplication
        from errorwindow import ErrorContributionsWindow
        w = self.errorWindow
        if w is None:
            w = self.errorWindow = ErrorContributionsWindow(self)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            w.reflectivity.refresh()
            if w.gidShown:
                w.gid.refresh()
        finally:
            QApplication.restoreOverrideCursor()
        w.show()
        w.raise_()
        return w

    def show_preferences(self):
        """File › Preferences…: the old window's dialog on the shared preferences (``expgui.prefs``), one at a time."""
        from . import prefs
        return prefs.open_dialog(self)

    def build_settings_menu(self):
        """The Settings menu (#961 batch C), between View and Tools: Experiment options (interim), the temporary home
        of the settings that change one experiment's numbers and had no control in the layout (``expgui.interim``;
        the owner, 2027-01-01, will choose between a preferences dialog, a new experiment subtab, or the existing
        subtabs). The dialog is built here, hidden, and reads the preferences afresh when it shows."""
        from .interim import TITLE, InterimDialog
        s = self.menuBar().addMenu('&Settings')
        s.setObjectName('expSettingsMenu')
        s.setToolTipsVisible(True)
        self.settingsMenu = s
        a = QAction(TITLE + '…', self)
        a.setObjectName('expInterimAction')
        addendumtip.tip(a, 'One experiment\'s settings that had no control in the layout, in a temporary home.',
                        'exp.interim')
        a.triggered.connect(self.show_interim)
        s.addAction(a)
        self.interimAction = a
        self.interimDialog = InterimDialog(self)

    def show_interim(self):
        """Settings › Experiment options (interim): the dialog, read afresh from the preferences, raised. Returns it."""
        d = self.interimDialog
        d.refresh()
        d.show()
        d.raise_()
        d.activateWindow()
        return d

    def follow_auto_save(self):
        """Every model's auto-save as Preferences' "Save every reduction automatically" holds it (on by default), read
        when the window opens and when a file opens (the old GUI may have changed it); the dialog's change acts at
        once (``expgui.prefs``)."""
        from lss_core import preferences
        on = bool(preferences.load().get('auto_save', True))
        for model in self.models.values():
            model.auto_save = on

    # ---- File > Export… (gap 4b; #795, mockup mexb1) ----

    def follow_export_action(self):
        """File › Export… is offered once a SPEC file is open, and says why it is greyed before."""
        a = getattr(self, 'exportAction', None)
        if a is None:
            return
        on = bool(self.spec_path) and bool(getattr(self, 'real', False))
        a.setEnabled(on)
        addendumtip.tip(a, 'Write runs on show, saved results, figures or a workbook copy into one folder.' if on
                        else 'Open a SPEC file first: File › Export… writes its runs and saved results.',
                        'exp.export.dialog')

    def export_pages(self):
        """[((experiment, stage), page)] of the pages that write their run on show (``base.ExportsOnShow``), in the
        layout's order."""
        return [((e, s[0]), self.pages[(e, s[0])]) for e in L.EXP_IDS for s in L.stages_of(e)
                if hasattr(self.pages.get((e, s[0])), 'export_to')]

    def export_offers(self):
        """The runs on show the dialog lists: one per page with a result to write (a page without one is left out).
        One whose page reduces, or whose result is of older settings than those on show (the test that greys Save),
        says so: ' (reducing)', ' (settings changed since)'."""
        out = []
        for key, page in self.export_pages():
            parts = getattr(page, 'export_parts', None)
            if callable(parts):                    # a page with several write-outs (#884): one line each, keyed
                try:                               # (experiment, stage, part); unticked when the page says so
                    ticked = page.export_ticked() if callable(getattr(page, 'export_ticked', None)) else True
                    out += [dict(key=key + (part,), exp=key[0], text='on show: %s (%s)' % (what, page.export_series()),
                                 ticked=ticked) for part, what in parts()]
                except Exception:                  # noqa: BLE001 (a page that cannot say is not offered)
                    log.exception('Export: %s could not say its write-outs', key)
                continue
            try:
                if not page.has_export():
                    continue
                state = page.export_state()
                text = 'on show: %s (%s)%s' % (page.export_what(), page.export_series(),
                                               ' (%s)' % state if state else '')
            except Exception:                      # noqa: BLE001 (a page that cannot say is not offered)
                log.exception('Export: %s could not say its run on show', key)
                continue
            out.append(dict(key=key, exp=key[0], text=text))
        return out

    def export_canvases(self, page):
        """[(canvas, card title)] of the matplotlib figures the page shows that have something drawn, in the page's
        order. The title is the figure card's caption (``base.figure_card``), else the nearest objectName."""
        from matplotlib.backend_bases import FigureCanvasBase
        out = []
        for w in page.findChildren(QWidget):
            if not isinstance(w, FigureCanvasBase) or not w.isVisibleTo(page) or not w.figure.axes:
                continue
            title, p = '', w
            while p is not None and p is not page and not title:
                cap = getattr(p, 'caption', None)
                title = cap.text() if isinstance(cap, QLabel) else ''
                p = p.parentWidget()
            p = w
            while p is not None and p is not page and not title:
                title = p.objectName()
                p = p.parentWidget()
            out.append((w, title or 'figure'))
        return out

    def page_name(self, key):
        return 'Session' if key[0] == 'session' else '%s › %s' % (L.EXP_NAME.get(key[0], key[0]),
                                                                  L.STAGE_NAME.get(key[1], key[1]))

    def make_export_dialog(self):
        """The File › Export… dialog for what is on show now (``exportdialog.ExportDialog``), not yet shown."""
        from lss_core import export, preferences, workbook
        from .exportdialog import DEFAULT_FORMATS, ExportDialog
        wbp = self.refl.workbook_path()
        rows = []
        if os.path.exists(wbp):
            try:
                rows = export.exportable(workbook.Workbook(wbp))
            except Exception as e:                 # noqa: BLE001 (said; the runs on show are still offered)
                self.say('Export: the workbook %s could not be read: %s' % (wbp, e), warning=True)
        want = preferences.load().get('export_all_formats') or list(DEFAULT_FORMATS)
        key = tuple(self.cell_shown())
        figures = (self.page_name(key), len(self.export_canvases(self.pages[key])) if key in self.pages else 0)
        return ExportDialog(self.export_offers(), rows, key[0], want, export.extracted_folder(self.spec_path), figures,
                            wbp, self)

    def export_dialog(self):
        """File › Export…: choose in the dialog, then ``export_run`` writes it. Returns the paths written."""
        from PyQt5.QtWidgets import QDialog
        if not self.spec_path:
            self.say('Open a SPEC file first: File › Export… writes its runs and saved results.')
            return []
        d = self.exportDialog = self.make_export_dialog()
        if d.exec_() == QDialog.Accepted:
            return self.export_run(d.plan())
        return []

    @staticmethod
    def provenance_beside(page, stem, paths, part=(), spec=''):
        """[``<stem>.provenance.json``] for the run ``page`` just wrote from ``stem`` as ``paths`` (#938; the owner:
        "Exports and recipes carry them, as Mantid's NormaliseToMonitor can return its normalisation factors"): the
        settings and the factors per frame, spectrum or point it was made with (``page.export_provenance``, a
        lss_core.prereduce.Provenance), with its recipe as made, its error model and its monitor rule (#961 row 2,
        ``madewith.complete``; ``spec`` the SPEC file the recipe opens), naming the files it goes with; [] where the
        page wrote nothing or its run has none. A sidecar: the files themselves are as the page wrote them."""
        from . import madewith
        get = getattr(page, 'export_provenance', None)
        prov = get(*part) if paths and callable(get) else None
        if prov is None:
            return []
        return [madewith.complete(page, prov, part, spec).save(stem, files=paths)]

    def export_run(self, plan):
        """Write ``plan`` (``ExportDialog.plan()``) into its folder: each ticked run on show by its page (``export_to``,
        the stem ``<folder>/<SPEC file>_<series>``, from memory, not saved: the owner, "Reduced data is auto saved"),
        with its provenance beside its files (``provenance_beside``, #938; a page that writes none says why once, its
        ``NO_PROVENANCE``, #961 row 13);
        the ticked saved results in the formats ticked (``lss_core.export.export_all`` with Export all's options, the
        ORSO owner; each export recorded in the workbook, saved once after, as ``MainWindow.exportAllRun`` does); the
        figures of the page on show, each with its title, the run's provenance sentence and the program in the file's
        metadata (``madewith.figure_metadata``, #961 row 12); a copy of the workbook. The folder is made just before
        the first write, and taken away again when nothing went into it. Messages says one line per run, result, the
        figures and the copy (naming a file of the same name replaced), and one for a folder made; a failure is said
        as a warning and never raised, and one failure stops nothing else. The formats are kept in the preferences
        ('export_all_formats', as Export all keeps them) when saved results were ticked. Returns the paths written."""
        import shutil
        from lss_core import export, preferences, workbook
        from . import madewith
        from .base import series_label
        from .exportdialog import workbook_copy_name
        written, lines = [], []                     # lines: (text, warning), said once the folder's fate is known
        folder = plan.get('folder') or (export.extracted_folder(self.spec_path) if self.spec_path else '')
        if not folder or not self.spec_path:
            self.say('Export: open a SPEC file first.', warning=True)
            return written
        rids = list(plan.get('results') or [])
        formats = tuple(plan.get('formats') or ())
        prefs = preferences.load()                 # the ORSO header's owner (below)
        if rids:
            from . import prefs as layout_prefs
            err = layout_prefs.keep(self, 'export_all_formats', list(formats))
            if err:
                lines.append(('Export: the formats ticked were not kept for next time: %s' % err, True))
        made = []

        def ensure():
            """The folder, made now if missing (OSError when it cannot be)."""
            if not os.path.isdir(folder):
                os.makedirs(folder, exist_ok=True)
                made.append(folder)

        def present():
            return set(os.listdir(folder)) if os.path.isdir(folder) else set()

        def said(what, paths, replaced):
            text = 'Export: %s: wrote %s to %s' % (what, ', '.join(os.path.basename(p) for p in paths), folder)
            if replaced:
                text += '; replaced the earlier %s' % (os.path.basename(replaced[0]) if len(replaced) == 1 else
                                                       '%d files' % len(replaced))
            lines.append((text + '.', False))

        spec_part = export.slug(os.path.basename(self.spec_path))
        told = set()                               # #961 row 13: the pages that said why they write no provenance
        for key in plan.get('on_show') or []:
            key = tuple(key)
            what = '%s, the run on show' % self.page_name(key)
            try:
                page = self.pages[key[:2]]                 # (experiment, stage), and a part of its write-outs (#884)
                stem = os.path.join(folder, '%s_%s' % (spec_part, export.slug(page.export_series()) or 'run'))
                ensure()
                before = present()
                paths = list(page.export_to(stem, *key[2:]) or [])
            except Exception as e:                 # noqa: BLE001 (said)
                lines.append(('Export: %s was not written: %s' % (what, e), True))
                continue
            side = None
            try:                                   # #938: what the run was made with, beside its files (never in them)
                side = self.provenance_beside(page, stem, paths, key[2:], self.spec_path)
            except Exception as e:                 # noqa: BLE001 (said; its files stand)
                lines.append(('Export: %s: its provenance was not written: %s' % (what, e), True))
            paths += side or []
            written += paths
            said(what, paths, [p for p in paths if os.path.basename(p) in before])
            why = getattr(page, 'NO_PROVENANCE', '')   # #961 row 13: a page that writes none says why, once
            if paths and side == [] and why and key[:2] not in told:
                told.add(key[:2])
                lines.append(('Export: %s: %s' % (self.page_name(key[:2]), why), False))
        if rids:
            try:
                ensure()
                wb = workbook.Workbook(self.refl.workbook_path())
                options = dict(owner_name=prefs.get('orso_owner_name', ''),        # MainWindow.exportOptions
                               owner_affiliation=prefs.get('orso_owner_affiliation', ''))
                _f, _made, dones = export.export_all(wb, rids, formats, folder, self.spec_path, options,
                                                     record=True, save=False, provenance=True)   # #961 row 6
            except Exception as e:                 # noqa: BLE001 (said)
                lines.append(('Export: the saved results were not written: %s' % e, True))
                dones = []
            for d in dones:
                written += d.files
                lines.append(('Export: %s' % d.text(), bool(d.missing and not d.files)))
            if any(d.recorded for d in dones):
                try:
                    wb.save()
                except Exception as e:             # noqa: BLE001 (said; the files are written all the same)
                    lines.append(('Export: the exports were not recorded in the workbook: %s' % e, True))
        exts = tuple(plan.get('figures') or ())
        if exts:
            key = tuple(self.cell_shown())
            what = 'the figures of %s' % self.page_name(key)
            page = self.pages.get(key)
            try:                                   # the series in every stem: no series' frame replaces another's
                if callable(getattr(page, 'export_series', None)):
                    series = page.export_series()
                else:
                    m = getattr(page, 'model', None)
                    series = (m.label or series_label(m.scans)) if m is not None else ''
            except Exception:                      # noqa: BLE001 (the file name goes without it)
                series = ''
            stem = os.path.join(folder, '_'.join(p for p in (spec_part, export.slug(series)) if p))
            paths, replaced = [], []
            canvases = self.export_canvases(page) if page is not None else []
            sentence, by = '', madewith.program() if canvases else ''
            try:                                   # #961 row 12: the run's provenance sentence in each file
                prov = page.export_provenance() if callable(getattr(page, 'export_provenance', None)) else None
                sentence = prov.describe() if prov is not None else ''
            except Exception:                      # noqa: BLE001 (the figures are written without it)
                log.exception('Export: the provenance sentence of %s could not be had', what)
            for n, (canvas, title) in enumerate(canvases, 1):
                for ext in exts:
                    path = '%s_%d_%s.%s' % (stem, n, export.slug(title) or 'figure', ext)
                    try:
                        ensure()
                        existed = os.path.exists(path)
                        canvas.figure.savefig(path, format=ext,
                                              metadata=madewith.figure_metadata(ext, title, sentence, by))
                    except Exception as e:         # noqa: BLE001 (said; the other figures go on)
                        lines.append(('Export: %s: figure %d (%s) was not written: %s' % (what, n, ext.upper(), e),
                                      True))
                        continue
                    paths.append(path)
                    if existed:
                        replaced.append(path)
            if paths:
                said(what, paths, replaced)
            elif not canvases:
                lines.append(('Export: %s: no figure is drawn on the page on show.' % what, True))
            written += paths
        if plan.get('workbook'):
            wbp = self.refl.workbook_path()
            dst = os.path.join(folder, workbook_copy_name(wbp))
            try:
                if not os.path.exists(wbp):
                    raise OSError('nothing is saved yet (no %s)' % os.path.basename(wbp))
                ensure()
                existed = os.path.exists(dst)
                shutil.copyfile(wbp, dst)
            except OSError as e:
                lines.append(('Export: the workbook was not copied: %s' % e, True))
            else:
                written.append(dst)
                said('a copy of the workbook', [dst], [dst] if existed else [])
        if made and not written:                   # made for nothing: taken away again, and not said
            try:
                os.rmdir(folder)
                made.clear()
            except OSError:                        # something is in it after all: it stays, and is said
                pass
        if made:
            self.say('Export: made the folder %s.' % folder)
        for text, warning in lines:
            self.say(text, warning=warning)
        return written

    # ---- Tools > Compress frames to a copy… (#581; framecopy) ----

    def compress_frames(self, src=None, dst=None, workers=None):
        """The two folders asked for when not given, refused with the reason when tiffpack.check_folders says no,
        then the copy on a worker thread; the status bar shows its progress with Cancel. When it ends, the summary
        goes to the main window's Messages (this window's parent) and its first line to this status bar. Returns
        the running ``BackgroundTask``, or None."""
        import framecopy
        from lss_core import tiffpack
        from lss_core.progress import BackgroundTask
        if getattr(self, 'compressTask', None) is not None:
            self.say_compress('%s is already running; wait for it or press Cancel in the status bar.'
                              % framecopy.LABEL, 'info')
            return None
        if src is None or dst is None:
            start = os.path.dirname(self.spec_path) if self.spec_path else ''
            got = framecopy.ask_folders(self, start)
            if got is None:
                return None
            src, dst = got
        why = tiffpack.check_folders(src, dst)
        if why:
            self.say_compress('Not compressed: %s.' % why)
            return None
        self.ensure_status_progress()
        self.compressTask = BackgroundTask(framecopy.work, (src, dst), {'workers': workers}, label=framecopy.LABEL)
        self.compressFolders = (src, dst)
        self.compressTimer = QTimer(self)
        self.compressTimer.setInterval(200)
        self.compressTimer.timeout.connect(self.compress_poll)
        self.compressTimer.start()
        return self.compressTask

    def ensure_status_progress(self):
        """The status bar's progress widget (statusprogress: label, percent bar, Cancel), made when first needed."""
        if getattr(self, 'statusProgress', None) is None:
            import statusprogress
            self.statusProgress = statusprogress.StatusProgress(self.statusBar())
            self.statusBar().addPermanentWidget(self.statusProgress)
            self.statusProgressTimer = QTimer(self)
            self.statusProgressTimer.setInterval(100)
            self.statusProgressTimer.timeout.connect(self.statusProgress.refresh)
            self.statusProgressTimer.start()

    def compress_poll(self):
        """The copy's end: its summary said (compress_frames), the task forgotten."""
        task = self.compressTask
        if task is None or not task.done:
            return
        import framecopy
        self.compressTimer.stop()
        self.compressTask = None
        src, dst = self.compressFolders
        self.statusProgress.refresh()
        if task.error is not None:
            if isinstance(task.error, ValueError):
                self.say_compress('Not compressed: %s' % task.error)
            else:
                self.say_compress('Compressing %s stopped by an error: %s. What was copied stays; run it again to '
                                  'carry on.' % (src, task.error), 'error')
            return
        s = task.result
        self.compressSummary = s
        self.say_compress(framecopy.summary_text(src, dst, s), 'warning' if s.kept or s.stopped else 'info')

    def say_compress(self, text, level='warning'):
        """``text`` to the main window's Messages when this window was opened from one, and its first line to
        this status bar (the whole in its tooltip)."""
        import framecopy
        self.compressMessage = text
        notify = getattr(self.oldWindow, 'notify', None)
        if callable(notify):
            self.toOld = True                      # not said back here by GID › Map & cuts (classic) (#884)
            try:
                notify(text, title=framecopy.LABEL, level=level)
            except RuntimeError:                   # the main window already deleted: this status bar only
                pass
            finally:
                self.toOld = False
        lines = text.split('\n')
        self.say(lines[1] if len(lines) > 1 and lines[0].startswith('Compressed ') else lines[0],
                 warning=level == 'warning')
        self.statusBar().setToolTip(text)

    def choose_spec(self):
        start = os.path.dirname(self.spec_path) if self.spec_path else ''
        path, _ = QFileDialog.getOpenFileName(self, 'Open a SPEC file', start)
        if path:
            self.open_spec(path, self.out_dir)

    def choose_out(self):
        d = QFileDialog.getExistingDirectory(self, 'Output folder (workbook and exports)', self.out_dir or '')
        if d:
            self.out_dir = d
            if self.spec_path:
                self.open_spec(self.spec_path, d)

    def open_spec(self, path, out_dir=None):
        """Open a real SPEC file: its series routed into the Data dock, Reflectivity's model on it, the first
        reflectivity series put on show and reduced. The file is read once (one ``lss_core.Experiment``), and every
        model opens that one."""
        from lss_core.experiment import Experiment
        self.follow_auto_save()
        try:
            reading = Experiment(path)
            series = session_from_spec(path, exp=reading)
            self.refl.open(path, out_dir, series, exp=reading)
        except Exception as e:                     # said, and the mock session instead
            self.load_session(MOCK_SESSION, 'mock session (the SPEC file could not be read: %s)' % e)
            self.say('Not opened: %s' % e, warning=True)
            return False
        failed = {}
        for exp, model in self.models.items():     # another experiment's failure is its own
            if model is not self.refl:
                try:
                    model.open(path, self.refl.out_dir, series, exp=reading)
                except Exception as e:             # noqa: BLE001 (said in the status bar and the log)
                    failed[exp] = e
                    log.exception('Experiment %s could not open the file', exp)
        self.spec_path, self.out_dir = path, self.refl.out_dir
        self.real = True
        if getattr(self, 'specFileLabel', None) is not None:
            self.specFileLabel.setText(os.path.basename(path))
        self.update_badges()                        # the models read the file's settings without a signal
        self.reading = reading
        self.load_session(series, path)
        self.simulateButton.setEnabled(False)
        self.simulateButton.setToolTip('Only in the mock session, whose results are simulated. With a real file, a '
                                       'series arrives through the window\'s add_series, and Reduce on arrival '
                                       'reduces it for real')
        self.auto.setToolTip('A series that arrives (add_series) is queued and reduced by its experiment, one at a '
                             'time, and its saved result shows on that experiment\'s Compare page. The first '
                             'reflectivity series is reduced when the file opens, and every series you choose. '
                             'The series being reduced is put on show, so the Reduce & fit pages follow it. '
                             'Unticking takes series still queued back to new; ticking queues none already '
                             'listed. Series arrive only through add_series: the layout does not yet watch the '
                             'file for new scans (Reload reads it again)')
        first = sorted(self.refl.reflectivity_series(), key=lambda s: -len(s['scans']))   # the fullest first
        if first:
            self.refl.select(first[0]['scans'], first[0]['label'])
            self.refl.reduce()
        for exp, model in self.models.items():       # the others: the fullest series on show; a model may reduce on show
            if model is not self.refl and exp not in failed and model.series:
                fullest = max(model.series, key=lambda s: len(s['scans']))    # max keeps the first of a tie
                model.select(fullest['scans'], fullest['label'])
        self.goto('reflectivity', 'reduce')
        self.follow_series()
        for s in self.session:
            if s['exp'] in failed:
                s['status'] = 'mock'
        self.refresh_tree()
        msg = '%s: %d series; output in %s' % (os.path.basename(path), len(series), self.out_dir)
        if self.load_errors:
            msg += '. Not loaded, shown as mock pages: %s' % '; '.join('%s (%s)' % (L.EXP_NAME[e], err)
                                                                       for e, err in self.load_errors.items())
        if failed:
            msg +='. Could not open the file: %s' % '; '.join('%s (%s)' % (L.EXP_NAME[e], err)
                                                              for e, err in failed.items())
        self.say(msg, warning=bool(self.load_errors or failed))
        return True

    def closeEvent(self, ev):
        """Closing stops every experiment's run in flight first (a Fit lines process is ended at once): its result
        would be dropped with its model anyway (M1 of part 2's Task 5 review). The flip (2026-12-24): the old window
        hidden for this one (its ``hiddenForLayout``) closes after it, so its own closeEvent runs (background tasks,
        splitter sizes, the reader lock) and the program ends; unless that window is closing this one."""
        self.closedSinceShown = True               # the old window's closeEvent then does not close this one again
        self.stop_work()
        super().closeEvent(ev)
        owner = self.oldWindow
        if (owner is not None and getattr(owner, 'hiddenForLayout', False) and not owner.isVisible()
                and not getattr(owner, 'closingNow', False)):
            owner.close()

    def stop_work(self, timers=False):
        """What closing stops (closeEvent; a layout that failed while built or shown, MainWindow.dropExperimentLayouts
        and __init__): every experiment's run, Fluorescence's Compare presets, the frame copy (said); with ``timers``
        (the window is let go, not closed: a closed one may be shown again and goes on), the window's timers too.
        Safe on a half-built window. First the old window's pages that GID › Map & cuts (classic) borrowed go back
        (#884), before the old window closes or this one goes."""
        self.give_back_old()
        for model in getattr(self, 'models', {}).values():
            model.stop()
        for page in getattr(self, 'pages', {}).values():     # Fluorescence's Compare presets (#636 §4): ended at once
            stop = getattr(page, 'stop_compare', None)
            if stop is not None:
                stop()
        task = getattr(self, 'compressTask', None)
        if task is not None:                       # #581: the copy stops after the files under way; run it again to
            task.cancel()                          # carry on (its manifest)
            self.compressTimer.stop()
            self.compressTask = None
            self.say_compress('Compressing %s to %s was stopped by closing the Experiment layout window, after the '
                              'files under way; run it again on the same folders to carry on.' % self.compressFolders)
        for name in ('timer', 'arrivalTimer') if timers else ():
            timer = getattr(self, name, None)
            if timer is not None:
                timer.stop()

    def give_back_old(self):
        """#884: what the pages borrowed from the old window (GID › Map & cuts (classic), ``expgui.gidclassic``) given
        back to its places; before that window shows (MainWindow.giveBackBorrowed) and when this one closes. Safe on
        a half-built window; a page that fails is said in the log, the others go on."""
        for key, page in list(getattr(self, 'pages', {}).items()):
            give = getattr(page, 'give_back', None)
            if callable(give):
                try:
                    give()
                except Exception:                  # noqa: BLE001 (the others go back all the same)
                    log.exception('%s could not give back what it borrowed', key)

    def take_old_later(self):
        """#884: the old window hidden again for this one (MainWindow.switchToLayout): a page on show that borrows
        from it (GID › Map & cuts (classic)) takes its pages again, after the events in hand."""
        for page in list(getattr(self, 'pages', {}).values()):
            later = getattr(page, 'take_later', None)
            if callable(later) and page.isVisible():
                later()

    def switch_to_old_gui(self):
        """View › Switch to the old GUI (the flip, 2026-12-24). Opened from the old window: that window keeps the
        choice for the next start and is shown maximized on this SPEC file (MainWindow.switchToOldGui), and this one
        hides. Opened alone: the choice kept (``prefs.keep``), an old window built as the program builds it
        (mainwindow.make_window, in this application) and shown maximized on this file, and this one closed; one
        that cannot be built is said here, the choice put back. Returns the old window, or None."""
        from lss_core import preferences as prefs_store
        from . import prefs as layout_prefs
        owner = layout_prefs.old_window(self)
        if owner is not None and callable(getattr(owner, 'switchToOldGui', None)):
            owner.switchToOldGui()
            self.hide()
            return owner
        before = prefs_store.load().get('start_window')
        layout_prefs.keep(self, 'start_window', 'old')       # before the window reads the file
        try:
            import mainwindow
            w = mainwindow.make_window()
        except Exception as e:                     # noqa: BLE001 (said; the layout stays)
            log.exception('the old GUI could not be built')
            layout_prefs.keep(self, 'start_window', before)
            self.say('The old GUI could not be built (%s: %s), so the layout stays.' % (type(e).__name__, e),
                     warning=True)
            return None
        self.oldGui = w
        if self.spec_path and os.path.exists(self.spec_path):
            w.openSpecFileNamed(self.spec_path)
        w.showMaximized()
        self.close()
        return w

    def job_busy(self, text):
        """A job started (or a Stop is taken): its text in the status bar, remembered to clear when the job ends."""
        self.busy_message = text
        self.statusBar().showMessage(text)

    def result_made(self):
        """A job ended (result, error or dropped): the status bar's "Making …" goes (#639; the pages say the rest),
        unless something else has been said there since."""
        if getattr(self, 'busy_message', None) is not None and self.statusBar().currentMessage() == self.busy_message:
            self.statusBar().clearMessage()
        self.busy_message = None
        self.refresh_tree()

    def result_saved(self, rid, exp='reflectivity', scans=None):
        """A result ``rid`` of experiment ``exp`` saved: the Data dock's rows of its scans read "reduced". ``scans``:
        the scans the result is of (a page's own result, as Fluorescence's Dynamics' burn: the model's ``savedOf``);
        None: the model's series on show (its ``saved``)."""
        model = self.models[exp]
        of = set(model.scans if scans is None else (int(n) for n in scans))
        for s in self.session:     # every row of the experiment inside the saved scans (one result may span several)
            if s['exp'] == model.NAME and s['scans'] and set(s['scans']) <= of:
                s['status'], s['result'] = 'reduced', '%s' % rid
        self.refresh_tree()

    # ---- the tabs: design A ----

    def dynamics_together_page(self):
        """The Session's "Dynamics together" page, a placeholder: the owner, 2026-12-23 (#795 Q2): design A "with a
        'Dynamics together' page in Session" for interleaved runs. It will hold one time axis for every experiment's
        dynamics in a run that interleaves them (GID with MCA, say), as design B's Dynamics stage did."""
        page = QWidget()
        page.setObjectName('expDynamicsTogetherPage')
        v = QVBoxLayout(page)
        v.setContentsMargins(12, 12, 12, 12)
        note = QLabel('<span style="color:%s">Not built yet. This page will show every experiment\'s dynamics of an '
                      'interleaved run (GID with MCA, say) on one time axis.</span>' % theme.MUTED)
        note.setObjectName('expDynamicsTogetherNote')
        note.setWordWrap(True)
        addendumtip.tip(note, 'Not built yet: every experiment\'s dynamics of an interleaved run on one time axis.',
                        'exp.session.dynamics-together')
        v.addWidget(note)
        v.addStretch(1)
        return page

    def build_tabs(self):
        """The Session tab (its overview, and the "Dynamics together" placeholder), then each experiment's tab with
        its stages as sub-tabs (design A)."""
        main = QTabWidget()
        main.setObjectName('expMainTabs')
        # the chips are drawn 12 px (theme.chip_icon): the bar's own icon size (28 px at 150 %) left each experiment's
        # tab ~16 px of nothing, which the bold titles of the tab on show now need
        main.setIconSize(QSize(12, 12))
        sess = self.sessionTabs = QTabWidget()
        sess.setObjectName('expSubTabs_session')
        sess.setDocumentMode(True)
        sess.addTab(self.pages[('session', '')], 'Overview')
        sess.setTabToolTip(0, 'The session: timeline, every result, files, reduce on arrival')
        self.dynamicsTogether = self.dynamics_together_page()
        sess.addTab(self.dynamicsTogether, 'Dynamics together')
        sess.setTabToolTip(1, 'Not built yet: every experiment\'s dynamics of an interleaved run on one time axis')
        sess.currentChanged.connect(self.tab_changed)
        main.addTab(sess, 'Session')
        main.setTabToolTip(0, 'The session: its overview, and the dynamics of an interleaved run together')
        for o in L.EXPERIMENTS:
            sub = QTabWidget()
            sub.setObjectName('expSubTabs_%s' % o[0])
            sub.setDocumentMode(True)
            for i in L.stages_of(o[0]):
                key = (o[0], i[0])
                sub.addTab(self.pages[key], i[1].replace('&', '&&'))
                sub.setTabToolTip(sub.count() - 1, i[-1])
                sub.widget(sub.count() - 1).setProperty('cell', key)
            sub.currentChanged.connect(self.tab_changed)
            main.addTab(sub, o[1].replace('&', '&&'))
            main.setTabIcon(main.count() - 1, theme.chip_icon(L.EXP_COLOUR[o[0]]))
            main.setTabToolTip(main.count() - 1, o[3])
        main.currentChanged.connect(self.tab_changed)
        self.main = main
        self.host.addWidget(main)
        self.goto(*self.current)

    def cell_shown(self):
        """(experiment, stage) on show, or ('session', '')."""
        w = self.main.currentWidget()
        if isinstance(w, QTabWidget):
            w = w.currentWidget()
        return w.property('cell') if w is not None and w.property('cell') else ('session', '')

    def tab_changed(self, *_a):
        if self.main is not None:
            self.current = tuple(self.cell_shown())
            self.follow_series()
            self.update_script()
            self.update_errors()
            self.update_badges()

    # ---- the panes: Script, Messages, Errors (#679 idea 1, the owner's m679c3) ----

    def build_panes(self):
        """The bottom dock across the whole window (the Data dock ends above it), short, hidden; View › Script,
        Messages and Errors show its panes; the status bar's Messages button and red dot (``expgui.panes``)."""
        self.panes = PanesDock(self)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.panes)
        self.setCorner(Qt.BottomLeftCorner, Qt.BottomDockWidgetArea)
        self.setCorner(Qt.BottomRightCorner, Qt.BottomDockWidgetArea)
        self._panes_sized = False
        self.panes.visibilityChanged.connect(self.panes_shown)
        self.viewMenu.addSeparator()
        self.paneActions = {}
        for name in PANES:
            act = QAction(PANE_TITLE[name], self)
            act.setObjectName('expPaneAction_%s' % name)
            act.setCheckable(True)
            addendumtip.tip(act, 'Shows or hides the %s pane, at the bottom of the window.' % PANE_TITLE[name],
                            'exp.panes.view-%s' % name)
            act.toggled.connect(lambda on, n=name: self.panes.show_pane(n, on))
            self.viewMenu.addAction(act)
            self.paneActions[name] = act
        self.panes.shownChanged.connect(lambda n, on: self.paneActions[n].setChecked(on))
        self.specFileLabel = QLabel('')                    # the open file's name, as the old GUI's SpecFile label
        self.specFileLabel.setObjectName('expSpecFileLabel')
        self.specFileLabel.setStyleSheet('color: %s;' % theme.MUTED)
        addendumtip.tip(self.specFileLabel, 'The SPEC file open in the layout.', 'exp.badges.file')
        self.statusBar().addPermanentWidget(self.specFileLabel)
        self.statusMessages = StatusMessages(self.panes)
        self.statusBar().addPermanentWidget(self.statusMessages)
        for text, warning in getattr(self, '_early_messages', []):     # said before the panes were built
            self.panes.add_message(text, warning)
            if warning:
                self.statusMessages.warned(text)
        self._early_messages = []
        self.build_errors()
        self.build_divide()
        self.build_badges()

    # ---- the Errors pane: each experiment's own model, the monitor's shared (the owner, 2026-12-23, mockup e2) ----

    def build_errors(self):
        """The Errors pane edits the experiment on show; the monitor's model, kept in the preferences
        (``MONITOR_PREF``), is put in every experiment's settings that takes an error model."""
        from lss_core import errors as errmod, preferences
        self.errorsPanel = self.panes.views['errors']
        mon = preferences.load().get(MONITOR_PREF)
        try:
            self.monitor_model = dict(mon) if mon and errmod.MonitorModel(**mon) else None
        except (TypeError, ValueError):            # a preference that can't be read: the default
            self.monitor_model = None
        for model in self.models.values():
            if getattr(model, 'ERRORS', True) and self.monitor_model:
                model.settings['monitor_model'] = dict(self.monitor_model)
            model.settingsChanged.connect(self.update_errors)
        self.errorsPanel.ownChanged.connect(self.errors_own_changed)
        self.errorsPanel.monitorChanged.connect(self.errors_monitor_changed)
        self.errorsPanel.copyRequested.connect(self.errors_copy)
        self.update_errors()

    def errors_model_shown(self):
        """The model of the experiment on show that takes an error model, or None (Session, Alignment, a mock)."""
        model = self.models.get(self.cell_shown()[0]) if self.main is not None else None
        return model if model is not None and getattr(model, 'ERRORS', True) else None

    def update_errors(self):
        """The Errors pane follows the experiment on show (its title names it) and its settings."""
        if getattr(self, 'errorsPanel', None) is None:
            return
        exp = self.cell_shown()[0] if self.main is not None else 'session'
        model = self.models.get(exp)
        st = dict(model.settings if model is not None else {}, monitor_model=self.monitor_model)
        self.errorsPanel.show_for(st, takes=self.errors_model_shown() is not None,
                                  note=None if model is not None else 'Session')
        self.panes.set_title('errors', 'Errors · %s' % L.EXP_NAME[exp] if exp in L.EXP_NAME else 'Errors')

    def errors_own_changed(self, value):
        model = self.errors_model_shown()
        if model is None:
            return
        model.change(errors=value)
        self.say('Errors · %s: %s' % (L.EXP_NAME.get(model.NAME, model.NAME), self.errorsPanel.describe_text()))

    def errors_monitor_changed(self, value):
        """The monitor's model: every experiment's that takes one (each reduces again), and the preference."""
        if value == self.monitor_model:
            return
        self.monitor_model = value
        for model in self.models.values():
            if getattr(model, 'ERRORS', True):
                model.change(monitor_model=None if value is None else dict(value))
        from . import prefs as layout_prefs
        err = layout_prefs.keep(self, MONITOR_PREF, None if value is None else dict(value))   # default: nothing kept
        self.update_errors()
        self.say('Monitor (every experiment): %s' % self.errorsPanel.monitor_model().describe())
        if err:
            self.say('The monitor\'s model was not kept in the preferences: %s' % err, warning=True)

    def errors_copy(self):
        """Every experiment that takes an error model gets the on-show one's own terms."""
        model = self.errors_model_shown()
        if model is None:
            return
        value = model.settings.get('errors')
        for other in self.models.values():
            if other is not model and getattr(other, 'ERRORS', True):
                other.change(errors=value)
        self.say('Errors: %s\'s model copied to every experiment.' % L.EXP_NAME.get(model.NAME, model.NAME))

    # ---- what every experiment divides by (#921) and the norm badge's dialog (#918) ----

    def build_divide(self):
        """The global normalisation, what every experiment divides by, its absorbers and each detector's corrections,
        one setting kept in the preferences (``divide.PREF``; the owner, 2026-12-26: "everything follows monitors
        tab", "Remember between sessions"; 2026-12-27: "let's make it global. No exceptions"): put in the settings of
        every experiment, its own detector's section only (``divide.for_experiment``; None while that is the
        default), Alignment's curves set from it. Made here, hidden: the norm badge's drop-down
        (``normMenu``), its dialog "Monitors and detectors" (``normdialog.NormDialog``) and the absorbers badge's
        dialog (``absorbersdialog.AbsorbersDialog``); the View menu opens both dialogs."""
        from PyQt5.QtWidgets import QMenu
        from lss_core import preferences
        from . import divide as D
        from .absorbersdialog import AbsorbersDialog
        from .normdialog import NormDialog
        try:
            self.divide = D.stored(preferences.load().get(D.PREF))
        except (TypeError, ValueError):            # a preference that can't be read: the default
            self.divide = None
        for exp, model in self.models.items():
            given = D.for_experiment(self.divide, exp) if exp in D.TAKES else None   # its own detector's section
            if given is not None:
                model.settings['divide'] = given
        if self.divide is not None and 'alignment' in self.models:
            self.models['alignment'].settings.update(D.pre(self.divide).curve_kw())
        self.normDialog = NormDialog(self, self.divide, self.monitor_rule())
        self.normDialog.valueChanged.connect(self.divide_changed)
        self.normDialog.monitorRuleChanged.connect(self.monitor_rule_changed)     # #961 batch C
        self.normDialog.errorsRequested.connect(lambda: self.panes.show_pane('errors', True))
        self.normDialog.absorbersRequested.connect(self.open_absorbers_dialog)
        self.absorbersDialog = AbsorbersDialog(self, self.divide)
        self.absorbersDialog.valueChanged.connect(self.divide_changed)
        self.normMenu = QMenu(self)
        self.normMenu.setObjectName(B.NORM_TARGET)
        self.normMenu.setToolTipsVisible(True)
        view = getattr(self, 'viewMenu', None)
        if view is not None:
            view.addSeparator()
            for name, text, slot in (('expNormAction', 'Monitors and detectors…', self.open_norm_dialog),
                                     ('expAbsorbersAction', 'Absorbers…', self.open_absorbers_dialog)):
                a = QAction(text, self)
                a.setObjectName(name)
                a.triggered.connect(slot)
                view.addAction(a)

    def fill_norm_menu(self):
        """The norm badge's drop-down (the owner, 2026-12-27: "it would be nice if the monitors badge had a dropdown
        menu to select between the 'divide by' options, since doing that quickly is part of the workflow"): the five
        choices, the gain correction of the monitor chosen, then Monitors and detectors…."""
        from PyQt5.QtWidgets import QActionGroup
        from . import divide as D
        v = D.value_of(self.divide)
        menu = self.normMenu
        menu.clear()
        group = QActionGroup(menu)
        group.setExclusive(True)
        for by in D.BYS:
            a = menu.addAction(D.LABELS[by])
            a.setObjectName('normMenu_%s' % by)
            a.setCheckable(True)
            a.setChecked(v['by'] == by)
            group.addAction(a)
            a.triggered.connect(lambda _c=False, b=by: self.divide_changed(dict(D.value_of(self.divide), by=b)))
        menu.addSeparator()
        exp = next((m.exp for m in self.models.values() if getattr(m, 'exp', None) is not None), None)
        key = {'Monc': 'gain', 'Monp': 'gain_monp'}.get(v['by'])
        g = menu.addAction('Gain correction')
        g.setObjectName('normMenu_gain')
        g.setCheckable(True)
        g.setEnabled(key == 'gain' or (key == 'gain_monp' and D.monp_gain_known(exp)))
        g.setChecked(bool(D.monitor_gain(v)) or v['by'] == 'photons')
        g.setToolTip('The monitor\'s gain from the scan header (per photon includes it).')
        if key is not None:
            g.triggered.connect(lambda on, k=key: self.divide_changed(dict(D.value_of(self.divide), **{k: on})))
        menu.addSeparator()
        d = menu.addAction('Monitors and detectors…')
        d.setObjectName('normMenu_dialog')
        d.triggered.connect(self.open_norm_dialog)

    def show_norm_menu(self):
        """The norm badge clicked: its drop-down, at the badge (Qt keeps it on the screen)."""
        from PyQt5.QtCore import QPoint
        from PyQt5.QtGui import QCursor
        self.fill_norm_menu()
        lab = getattr(self, 'badgeBar', None) and self.badgeBar.labels.get('norm')
        self.normMenu.popup(lab.mapToGlobal(QPoint(0, 0)) if lab is not None else QCursor.pos())

    def open_absorbers_dialog(self):
        """The absorbers badge's button: Absorbers, up to date with the setting and at the open file's energy."""
        exp = next((m.exp for m in self.models.values() if getattr(m, 'exp', None) is not None), None)
        self.absorbersDialog.set_value(self.divide)
        self.absorbersDialog.set_energy(_file_energy(exp))
        self.absorbersDialog.show()
        self.absorbersDialog.raise_()
        self.absorbersDialog.activateWindow()

    def absorbers_toggled(self, on):
        """The absorbers badge's checkbox (#921): every detector's data over T(n), or the absorbers kept in."""
        from . import divide as D
        self.divide_changed(dict(D.value_of(self.divide), absorbers=bool(on)))

    def open_norm_dialog(self):
        """The norm badge clicked: "Monitors and detectors", up to date with the file and the monitor's model."""
        from . import divide as D
        exp = next((m.exp for m in self.models.values() if getattr(m, 'exp', None) is not None), None)
        self.normDialog.set_monp_gain_known(D.monp_gain_known(exp))
        self.normDialog.set_value(self.divide)
        self.normDialog.set_monitor_rule(self.monitor_rule())     # the old GUI or Preferences may have changed it
        self.normDialog.set_error_text(self.errorsPanel.monitor_model().describe())
        self.normDialog.show()
        self.normDialog.raise_()
        self.normDialog.activateWindow()

    def divide_changed(self, value):
        """The global normalisation changed (the norm badge's drop-down, Monitors and detectors, the absorbers badge
        or its dialog): each experiment whose part of it changed reduces again (``divide.for_experiment``: each takes
        the value but the other detector's section, so a Pilatus tab change leaves Fluorescence's line fits as they
        are), Alignment's curves follow, both dialogs show it, the preference keeps it (nothing for the default),
        Messages says what every experiment now divides by."""
        from . import divide as D
        from . import prefs as layout_prefs
        value = D.stored(value)
        if value == self.divide:
            return
        flipped = D.value_of(value)['absorbers'] != D.value_of(self.divide)['absorbers']
        self.divide = value
        self.normDialog.set_value(value)
        self.absorbersDialog.set_value(value)
        al = self.models.get('alignment')
        dropped = None
        self._hold_badges = True                    # one rebuild of the badges below, not one per experiment
        try:
            for exp, model in self.models.items():
                if exp in D.TAKES:
                    kw = {'divide': D.for_experiment(value, exp)}
                    if model is al:                 # its curves' monitor, gain, per photon and absorbers too
                        kw.update(D.pre(value).curve_kw())
                    if exp == 'reflectivity' and flipped and model.settings.get('factors'):
                        from .refl import factors_for_absorbers     # typed join factors: the rows' units changed
                        kw['factors'], dropped = factors_for_absorbers(model, D.value_of(value)['absorbers'])
                    model.change(**kw)
        finally:
            self._hold_badges = False
        if dropped:
            self.say(dropped, warning=True)
        err = layout_prefs.keep(self, D.PREF, None if value is None else dict(value))
        self.update_badges()
        opened = next((m.exp for m in self.models.values() if getattr(m, 'exp', None) is not None), None)
        self.say(D.describe(value, D.monp_gain_known(opened)))   # #961: Monp's gain said only where recorded
        if err:
            self.say('What every experiment divides by was not kept in the preferences: %s' % err, warning=True)

    def monitor_rule(self, prefs=None):
        """The monitor rule as the preference ``monitor_doubt`` holds it now, whole (``preferences.monitor_doubt``):
        what the experiments that take it read as each reduction starts. ``prefs``: the preferences, else those of
        the old window the layout was opened from, else the file (``prefs.LayoutPrefs``)."""
        from lss_core import preferences
        from . import prefs as layout_prefs
        return preferences.monitor_doubt(layout_prefs.LayoutPrefs(self).prefs if prefs is None else prefs)

    def monitor_rule_changed(self, rule):
        """The Monitors tab's monitor rule changed (#961 batch C): the preference ``monitor_doubt`` keeps it (``{}`` at
        the defaults), as File › Preferences…'s Monitor doubt row keeps it, through the old window when opened from it;
        the experiments whose reductions take the rule (``MONITOR_DOUBT``) follow at once (``change``: the series on
        show reduced again), the others never take it (the owner's decision, not changed here); the badges follow and
        Messages says it. A rule that was not kept (a failed save, said as a warning) is shown back as it holds."""
        from . import monitorrule as MR
        from . import prefs as layout_prefs
        host = layout_prefs.LayoutPrefs(self)
        host.setPreference(MR.PREF, MR.stored(rule))
        now = self.monitor_rule(host.prefs)
        if now != MR.value_of(rule):
            self.normDialog.set_monitor_rule(now)
            return
        self._hold_badges = True                    # one rebuild of the badges below, not one per experiment
        try:
            for model in self.models.values():
                if getattr(model, 'MONITOR_DOUBT', False):
                    model.change(monitor_doubt=dict(now))
        finally:
            self._hold_badges = False
        self.update_badges()
        self.say(MR.describe(now))

    # ---- the badges: a core set on every page, then the page's own (the owner, 2026-12-23, #679 idea 2) ----

    def build_badges(self):
        """The status bar's badges, right of Messages (``expgui.badges``): they follow the page on show, every
        experiment's settings and the file."""
        self.badgeBar = B.BadgeBar()
        self.statusBar().addPermanentWidget(self.badgeBar)
        self.badgeBar.clicked.connect(self.badge_clicked)
        self.badgeBar.absorbersToggled.connect(self.absorbers_toggled)
        self.shared_keys = B.shared_keys(self.models.values())
        for model in self.models.values():
            model.settingsChanged.connect(self.update_badges)
            model.seriesChanged.connect(self.update_badges)     # a series or a file: some reset settings quietly
            model.reduced.connect(self.update_badges)
        self.update_badges()

    def update_badges(self):
        """The badges of the page on show, as Preferences' ``state_badges`` says (read each time: the old GUI may
        change it)."""
        from lss_core import preferences
        if getattr(self, 'badgeBar', None) is None or getattr(self, '_hold_badges', False):
            return
        exp = self.cell_shown()[0] if self.main is not None else 'session'
        model = self.models.get(exp)
        p = preferences.load()
        mode = p.get('state_badges', 'on')
        self.badgeBar.show_badges(B.page_badges(exp, model, self.monitor_model, self.shared_keys,
                                                rule=preferences.monitor_doubt(p)),     # #961 batch C
                                  mode if mode in B.MODES else 'on')

    def badge_clicked(self, badge):
        """A badge clicked: the Errors pane for the error models, else its control put on show and flashed; with
        no control in the layout, its tooltip said."""
        if badge.target == 'errors':
            self.panes.show_pane('errors', True)
            return
        if badge.target == B.NORM_TARGET:           # #921: the norm badge drops down its choices
            self.show_norm_menu()
            return
        if badge.target == B.ABSORBERS_TARGET:      # the absorbers badge's button: the Absorbers dialog
            self.open_absorbers_dialog()
            return
        w = self.findChild(QWidget, badge.target) if badge.target else None
        if w is None:
            self.say(B.NO_CONTROL % badge.tip)
            return
        a = w
        while a is not None and a is not self:     # every tab on the way to it put on show, outermost last
            tabs = a.parentWidget().parentWidget() if a.parentWidget() is not None else None
            if isinstance(tabs, QTabWidget) and tabs.indexOf(a) >= 0:
                tabs.setCurrentWidget(a)
            a = a.parentWidget()
        QTimer.singleShot(0, lambda: B.flash(w))

    def panes_shown(self, visible):
        """The first time the panes show: the dock made short (``PANES_HEIGHT``); a height dragged since stays."""
        if visible and not self._panes_sized:
            self._panes_sized = True
            QTimer.singleShot(0, lambda: self.resizeDocks([self.panes], [PANES_HEIGHT], Qt.Vertical))

    def note(self, text):
        """``text`` in the Messages pane only: a routine line (#864: a Qoff set by itself, the run's median) leaves the
        status bar's line as it is, which may say something that matters more (a page that cannot open). Before the
        panes exist it waits, as ``say``'s lines do."""
        if getattr(self, 'panes', None) is None:
            self.__dict__.setdefault('_early_messages', []).append((text, False))
            return
        self.panes.add_message(text, False)

    def say(self, text, warning=False, timeout=0):
        """``text`` in the status bar and in Messages; a warning opens the Messages pane and lights the status bar's
        dot (the owner, m679c: Messages opens itself only on a warning)."""
        self.statusBar().showMessage(text, timeout)
        if getattr(self, 'panes', None) is None:
            self.__dict__.setdefault('_early_messages', []).append((text, warning))
            return
        self.panes.add_message(text, warning)
        if warning:
            self.statusMessages.warned(text)

    def model_reduced(self, exp):
        """A job of ``exp`` ended: an error said in Messages as a warning (a Stop taken is not one), and the Script
        pane follows the result on show."""
        from lss_core import progress as progressmod
        model = self.models.get(exp)
        err = getattr(model, 'error', None)
        if err is not None and not isinstance(err, progressmod.Cancelled) and err is not getattr(
                model, '_said_error', None):
            model._said_error = err
            self.say('%s: %s' % (L.EXP_NAME.get(exp, exp), err), warning=True)
        self.update_script()

    def update_script(self):
        """The Script pane: the recipe of the result on show (``ExperimentModel.script_text``)."""
        if getattr(self, 'panes', None) is None or self.main is None:
            return
        model = self.models.get(self.cell_shown()[0])
        try:
            text = model.script_text() if model is not None else ''
        except Exception:                          # a recipe that cannot be written is no reason to fail the page
            text = ''
        if text:                                   # runnable as copied, in the SPEC file's folder (SCRIPTING.md)
            from .madewith import script_head
            text = script_head(self.spec_path) + text
        self.panes.set_script(text)

    def goto(self, exp, stage):
        """Show the page (exp, stage)."""
        if exp == 'session':
            self.main.setCurrentIndex(0)
            self.sessionTabs.setCurrentIndex(0)
            self.current = ('session', '')
            return
        o = L.EXP_IDS.index(exp)
        i = [s[0] for s in L.stages_of(exp)].index(stage)
        self.main.setCurrentIndex(o + 1)
        self.main.widget(o + 1).setCurrentIndex(i)
        self.current = (exp, stage)

    # ---- the session: routed series, reduce on arrival ----

    def load_session(self, series, source):
        self.session = []
        self.counter = {}
        self.arriving = None
        self.arrivalTimer.stop()
        real = source == self.spec_path
        self.real = real                           # before the loop: add_series sets each status by it
        for label, scans, kind in series:
            self.add_series(label, scans, kind, quiet=True)
        self.fill_scan_list(real)
        self.follow_export_action()
        self.setWindowTitle('LSS Reader — experiment layouts (%s functional) — %s' % (
            functional_names(self.modules).rsplit(' ', 1)[0], source))
        if real:                                   # nothing simulated: Reflectivity's series are reduced for real
            for s in self.session:
                s['status'] = 'new' if s['exp'] in self.models else 'mock'
        else:
            self.simulateButton.setEnabled(True)
        self.refresh_tree()
        if self.auto.isChecked() and not real:
            self.timer.start()

    def add_series(self, label, scans, kind, quiet=False):
        exp, stage = L.route(kind)
        auto = self.auto.isChecked()
        if self.real:                              # a real file: only an experiment with a model can reduce it
            status = ('queued' if auto else 'new') if exp in self.models else 'mock'
        else:
            status = 'queued' if auto else 'new'
        s = dict(label=label, scans=list(scans), kind=kind, exp=exp, stage=stage, status=status, result='', note='')
        self.session.append(s)
        if not quiet:
            self.banner.setText('New %s series %s → %s › %s (%s)' % (kind, label, L.EXP_NAME[exp], L.STAGE_NAME[stage],
                                                                   s['status']))
            self.banner.show()
            self.refresh_tree()
            if s['status'] == 'queued':
                (self.arrivalTimer if self.real else self.timer).start()
        return s

    def simulate_new(self):
        kinds = ['reflectivity', 'gid', 'xfntr', 'burn-ref', 'gisaxs', 'gixos']
        k = kinds[len(self.session) % len(kinds)]
        last = max([max(s['scans']) for s in self.session] or [0])
        n = 3 if k in ('reflectivity', 'xfntr') else 1
        scans = list(range(last + 2, last + 2 + n))
        label = 'S# %d' % scans[0] if n == 1 else 'S# %d–%d' % (scans[0], scans[-1])
        return self.add_series(label, scans, k)

    def advance(self):
        """One step of the simulated pipeline: a queued series starts reducing, a reducing one is reduced and its
        result is noted in the data dock."""
        busy = False
        for s in self.session:
            if s['status'] == 'reducing':
                letter = RESULT_LETTER.get(s['exp'], 'X')
                self.counter[letter] = self.counter.get(letter, 0) + 1
                s['status'], s['result'] = 'reduced', '%s%04d v1' % (letter, self.counter[letter])
                busy = True
                break
        for s in self.session:
            if s['status'] == 'queued':
                s['status'] = 'reducing'
                busy = True
                break
        self.refresh_tree()
        if not busy:
            self.timer.stop()
            if self.banner.isVisible() and self.session and self.session[-1]['status'] == 'reduced':
                self.banner.setText(re.sub(r'\((queued|new|reducing)\)$', '(reduced: %s)' % self.session[-1]['result'],
                                           self.banner.text()))

    @pyqtSlot(bool)
    def auto_toggled(self, on):
        """With a real file, unticking Reduce on arrival takes the series still queued (not yet reducing) back to
        'new'. Ticking it queues nothing already listed: only series that arrive afterwards."""
        if self.real and not on:
            for s in self.session:
                if s['status'] == 'queued':
                    s['status'] = 'new'
            self.refresh_tree()

    def arrival_step(self):
        """One step of the real reduce on arrival (a SPEC file open), run by a timer so that the window stays alive:
        a series in flight is waited for (its model's worker), then judged; else the next queued series is handed to
        its experiment's model (``reduce_series``), one at a time. A series that cannot be reduced ends ``failed``
        with its reason in ``note`` (an honest refusal, not a crash)."""
        if self.arriving is not None:
            s, model, key, before = self.arriving
            if model.running:
                return
            self.arriving = None
            self.finish_arrival(s, model, key, before)
        if not self.real:
            self.arrivalTimer.stop()
            return
        s = next((x for x in self.session if x['status'] == 'queued' and x['exp'] in self.models), None)
        if s is None:
            self.arrivalTimer.stop()
            return
        model = self.models[s['exp']]
        if model.running:                          # a run of the user's own: this one waits for it
            return
        s['status'] = 'reducing'
        self.refresh_tree()
        try:
            started = model.reduce_series(s['scans'], s['label'])
        except Exception as e:                     # noqa: BLE001 (said as the series' status)
            log.exception('Reduce on arrival of %s failed', s['label'])
            self.fail_arrival(s, e)
            return
        if started:
            run = model.running_for                # what this run was started with: its own settings key
            self.arriving = (s, model, (run[3] if run else model.settings_key()), model.last_saved)
        else:                                      # refused before it started: the model said why
            self.fail_arrival(s, model.error or 'the reduction did not start')

    def finish_arrival(self, s, model, key, before):
        """Judge a landed run. Its result is credited only with what its own run saved: the id under the settings key
        the run was started with, or the model's ``last_saved`` if that changed during the run; never a previous
        series' id. A run that saved nothing is 'reduced' with an empty result."""
        scans = tuple(sorted(int(n) for n in s['scans']))
        if model.error is not None:
            self.fail_arrival(s, model.error)
        elif model.made_with is None or model.made_with[0] != scans:
            self.fail_arrival(s, 'another series was put on show meanwhile, so this result was dropped')
        else:
            s['status'] = 'reduced'
            rid = model.saved_keys.get((scans, key))
            if not rid and model.last_saved != before:
                rid = model.last_saved
            s['result'] = str(rid) if rid else ''
            s['note'] = '' if rid else 'reduced, nothing to save for this series'
            self.refresh_tree()

    def fail_arrival(self, s, why):
        s['status'], s['note'] = 'failed', str(why)
        self.say('Reduce on arrival of %s failed: %s' % (s['label'], why), warning=True, timeout=10000)
        self.refresh_tree()

    def refresh_tree(self):
        self.tree.clear()
        for exp in L.EXP_IDS:
            mine = [s for s in self.session if s['exp'] == exp]
            top = QTreeWidgetItem([L.EXP_NAME[exp], '%d series' % len(mine)])
            top.setIcon(0, theme.chip_icon(L.EXP_COLOUR[exp]))
            top.setData(0, CELL_ROLE, (exp, 'reduce'))
            self.tree.addTopLevelItem(top)
            for s in mine:
                it = QTreeWidgetItem(['%s · %s' % (s['label'], s['kind']), s['result'] or s['status']])
                it.setData(0, CELL_ROLE, (s['exp'], s['stage']))
                it.setData(0, CELL_ROLE + 1, list(s['scans']))
                it.setToolTip(0, '%s: scans %s → %s › %s. On arrival: %s' % (
                    s['kind'], ', '.join(map(str, s['scans'])), L.EXP_NAME[s['exp']], L.STAGE_NAME[s['stage']],
                    L.AUTO_REDUCTION.get(s['kind'], 'its pipeline')))
                if s.get('note'):
                    it.setToolTip(1, s['note'])
                colour = {'new': '#888888', 'queued': '#b8860b', 'reducing': '#2f6fdf', 'reduced': '#1b7a3a',
                          'mock': '#b0b0b0', 'failed': '#b3261e'}
                it.setForeground(1, QBrush(QColor(colour.get(s['status'], '#000000'))))
                top.addChild(it)
            top.setExpanded(True)

    def tree_clicked(self, item, _col=0):
        cell = item.data(0, CELL_ROLE)
        scans = item.data(0, CELL_ROLE + 1)
        if scans and cell:
            self.choose(cell, scans, item.text(0).split(' · ')[0])
        if cell:
            self.goto(*cell)

    def choose(self, cell, scans, label):
        """Put ``scans`` (named ``label``) on show on the page ``cell`` (experiment, stage), with a real file open:
        what both Data dock selectors do. A burn is chosen on its Dynamics page; any other series is selected in its
        experiment's model, and reduced if the model reduces on choosing."""
        if not (getattr(self, 'real', False) and scans and cell and cell[0] in self.models):
            return
        model = self.models[cell[0]]
        if cell[0] == 'reflectivity' and cell[1] == 'dynamics':     # a burn: chosen on the Dynamics page
            page = self.pages[('reflectivity', 'dynamics')]
            k = page.combo.findData(scans[0])
            if k >= 0:
                page.combo.setCurrentIndex(k)
        elif hasattr(self.pages.get(cell), 'choose_series'):        # a burn of another experiment: on its page
            self.pages[cell].choose_series(scans)
        else:
            model.select(scans, label)
            if model.REDUCE_ON_CHOOSE:
                model.reduce()

    # ---- the Data dock's scan list, the old GUI's (the owner, 2026-12-23) ----

    def fill_scan_list(self, real):
        """The scan list's rows: with a real file, every scan of it in file order with its SPEC scan line and its
        series (``lss_core.series``); in the mock session, the mock series' scans."""
        if real and self.reading is not None:
            data = self.reading._data
            nums = [n for n in dict.fromkeys(data.get('ScanNums', [])) if n in data]
            self.scanList.fill([(n, data[n]['ScanLine']) for n in nums], self.reading.series_info()[1])
            self.widen_dock()
            return
        from types import SimpleNamespace
        rows, groups = [], []
        for s in self.session:
            groups.append(SimpleNamespace(id=s['label'], kind=s['kind'], data_scans=list(s['scans']), aux=[],
                                          scans={i + 1: n for i, n in enumerate(s['scans'])}, n=len(s['scans']),
                                          inferred=False, status='mock'))
            rows += [(n, '#S %d  (mock %s scan)' % (n, s['kind'])) for n in s['scans']]
        self.scanList.fill(sorted(rows), groups)
        self.widen_dock()

    def showEvent(self, event):
        """Shown: the Data dock widened to its lines once the window has its size (``widen_dock``; a dock
        resized before the window is shown keeps its first width)."""
        super().showEvent(event)
        self.closedSinceShown = False              # closing it again runs its closeEvent again
        if not getattr(self, '_dock_widened', False):  # the first show only: a width dragged since stays
            self._dock_widened = True
            QTimer.singleShot(0, self.widen_dock)

    def widen_dock(self):
        """The Data dock as wide as its longest scan line, so no line is cut (the owner, 2026-12-23: "Dock only,
        wider"), at most ``DOCK_MAX_SHARE`` of the window; it can still be dragged narrower or wider."""
        lst = self.scanList.list
        fm = lst.fontMetrics()
        texts = [lst.item(k).text() for k in range(lst.count())]
        if not texts:
            return
        need = max(fm.horizontalAdvance(t) for t in texts) + lst.verticalScrollBar().sizeHint().width() + 4 * \
            lst.frameWidth() + 24
        cap = int(DOCK_MAX_SHARE * max(self.width(), 1200))
        self.resizeDocks([self.dataDock], [min(need, cap)], Qt.Horizontal)

    def series_of(self, scans):
        """The session's series holding most of ``scans`` (the first in file order on a tie), or None."""
        want = set(int(n) for n in scans)
        best, most = None, 0
        for s in self.session:
            k = len(want & set(s['scans']))
            if k > most:
                best, most = s, k
        return best

    def scans_chosen(self, scans):
        """Scans selected in the scan list: put on show on the page of the series they belong to (its experiment
        and stage, as routed), as a double-click on that series in the series selector does; the page is shown when
        it is another experiment's, or a Dynamics page. Scans outside every series go to the experiment on show."""
        scans = sorted(int(n) for n in scans)
        s = self.series_of(scans)
        exp = self.current[0] if self.current else 'session'
        unrouted = exp in self.models and not getattr(self.models[exp], 'KINDS', ())
        if s is None or unrouted:           # GIXOS has no routed series: its scans are picked here, on its page
            if getattr(self, 'real', False) and exp in self.models:
                self.choose((exp, 'reduce'), scans, series_label(scans))
            else:
                self.say('Scans %s are not part of a series; go to an experiment\'s page and select them there.'
                         % series_label(scans), timeout=8000)
            return
        cell = (s['exp'], s['stage'])
        label = s['label'] if sorted(s['scans']) == scans else series_label(scans)
        if not self.current or self.current[0] != cell[0] or cell[1] != 'reduce':
            self.goto(*cell)                       # first: the list then follows the page the scans go to
        self.choose(cell, scans, label)

    def follow_series(self):
        """The scan list selects the series on show of the experiment on show (another selector, a page or a
        run put it there), without choosing it again. A Dynamics page's burn is its page's own, not the model's
        series on show, so there the list keeps what it has."""
        exp, stage = self.current if getattr(self, 'current', None) else ('session', '')
        if stage == 'dynamics':
            return
        model = self.models.get(exp)
        if model is not None and model.scans and getattr(self, 'scanList', None) is not None:
            self.scanList.show_selection(model.scans)

    def show_selector(self, series):
        """The Data dock shows the series selector (``series``) or the old GUI's scan list."""
        self.dataStack.setCurrentWidget(self.tree if series else self.scanList)
        self.dataDock.setWindowTitle(DOCK_TITLE[bool(series)])

    @pyqtSlot(bool)
    def series_selector_toggled(self, on):
        """The tick beside the list: the series selector or the scan list, the choice kept in the preferences."""
        self.show_selector(on)
        from . import prefs as layout_prefs
        err = layout_prefs.keep(self, SERIES_SELECTOR_PREF, bool(on))
        if err:
            self.say('The choice is not kept: %s' % err, warning=True, timeout=8000)


def series_selector_shown():
    """Whether the Data dock shows the series selector: the preference ``expgui_series_selector``, off by default
    (the owner, 2026-12-23: the old sequential scan list is preferred for now)."""
    from lss_core import preferences
    return bool(preferences.load().get(SERIES_SELECTOR_PREF, False))


def open_window(parent=None, spec_path=None):
    """Build and show the window beside ``parent``."""
    w = ExperimentWindow(parent, spec_path)
    w.show()
    return w


def start_alone(app, spec=None, hierarchy='experiment', out=None, maximized=False, mock=True):
    """The layout on its own in the application ``app`` (``python -m expgui``; the program's start when the old
    window cannot be built, LSS_Reader.start_layout_alone): F1's Addendum, the worker processes as the program starts
    them, the window built on ``spec`` and shown (``maximized``); with no ``spec``, the mock session when ``mock``
    (the prototype), else no file (the program's start). Returns the window."""
    from views import addendumf1
    addendumf1.install(app)
    from . import prefs
    prefs.start_worker_processes()             # as the old window's program starts them (Preferences' worker processes)
    w = ExperimentWindow(None, spec, hierarchy, out, mock=mock)
    w.showMaximized() if maximized else w.show()
    return w


def main(argv=None):
    import sys
    from PyQt5.QtWidgets import QApplication
    argv = sys.argv if argv is None else argv
    import argparse
    p = argparse.ArgumentParser(prog='python -m expgui', description='The experiment layout: %s functional, '
                                'the other experiments mock (docs/gui/experiment_layout.md)' %
                                functional_names().rsplit(' ', 1)[0])
    p.add_argument('spec', nargs='?', help='a SPEC file to open (File › Open otherwise)')
    p.add_argument('--out', help='output folder for the workbook and exports (default ~/.lss_reader/'
                                 'experiment_layout/<SPEC file>)')
    p.add_argument('--hierarchy', choices=('experiment', 'stage'), default='experiment',
                   help='kept so older command lines still run; either opens design A (By stage was dropped)')
    a = p.parse_args(argv[1:])
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))    # .ui files and icons, as the reader
    app = QApplication.instance() or QApplication(argv[:1])
    w = start_alone(app, a.spec, a.hierarchy, a.out)       # noqa: F841 (kept alive while the program runs)
    try:
        return app.exec_()
    finally:
        from lss_core import procpool
        procpool.stop()


if __name__ == '__main__':
    raise SystemExit(main())
