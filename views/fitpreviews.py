"""The Fit setup sub-tab's previews (#738 Task 7a; the owner's spec of 2026-12-17,
docs/superpowers/specs/2026-12-17-mca-fit-setup-design.md, "Previews"): 1, 2 or 4 panels, each showing one point of
the selected scans refitted with the tab's settings as Fit lines would fit it there.

- **What a panel shows**: its title (the point's role, its number, its beam energy or Qz, its scan where several are
  selected; clicking it picks another point), ◀ ▶ to step it, a state line ("refitting…", the χ²/dof and the area
  beside the one before), and the plot: the data, the model, its components (lines, or stacked areas) and the ghost
  (dashed: the model it replaced).
- **Above the panels**: 1 / 2 / 4, the Background plot's button (a later task: shown greyed), one selector for every
  panel (the reader's sum fit, or one element of the per-element fit), "jog all" ◀◀ ◀ ▶ ▶▶ (a tenth of the scan or one
  point), and the ticks ghost, components, stacked and log.
- **Which refit**: the sum is ``lss_core.fitpreview.refit_point`` with the held shapes of Fit lines' fit of the series
  (``held_from``); an element is ``fitpreview.refit_element`` (``fitcore.elements.fit_point``, #776) with the
  per-element fit's ``held``. Both equal the series' fit at that point to the bit. The series' fits are cached, the
  sum's by ``fitpreview.sum_key`` and the elements' by ``fitpreview.element_key``: a change of a row neither depends
  on refits only the shown points; any other change fits the series again first, in the background, while the panels
  say "refitting the series' sum…" and keep their ghosts. A per-element change ``fit_point`` refuses (ValueError)
  fits that series again too.
- **Threads**: the series' fit goes to the callable ``set_runner`` gives (the window's ``runInBackground``; without
  one, a worker thread waited for here, handling events); the shown points are refitted in this thread, a few ms
  each (docs/notes/2026-12-17-fit-setup-preview-budget.md; the per-element ``fit_point`` measured in the Addendum's
  entry). Every change raises the generation (``fitpreview.Generations``); a result of an older one is not drawn.
- **When**: a spin box or tick refits 300 ms after the last change (``DEBOUNCE_MS``), a typed field at once on its
  editing finished (``attach``: the tab's ``settingsChanged`` and ``editingFinished``). ``pause(True)`` while Fit lines
  runs (the tab's ``set_locked``); ``set_fitted`` and ``set_fitted_elements`` then make its results the panels' fits.
  ``set_lazy(True)`` (the window's): nothing is fitted while the panels are hidden, only on their showing.

It never imports mainwindow: the window hands it a ``fitpreview.Series`` (or a callable making one) and the runner.
"""
import collections
import copy
import logging
import time

import numpy as np
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (QAction, QApplication, QButtonGroup, QCheckBox, QComboBox, QGridLayout, QHBoxLayout,
                             QLabel, QMenu, QPushButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from lss_core import fitpreview as F
from lss_core import progress as progressmod
from views import addendumtip

log = logging.getLogger(__name__)

KEY = 'mca.fit-setup.previews'
DEBOUNCE_MS = 300              # a spin box or tick refits this long after the last change (the owner's spec)
LABEL = 'Fit setup preview'    # the runner's label: the status bar shows it while the series is fitted
SELECT = 'select a scan'
REFITTING = 'refitting…'
SUM_REFIT = "refitting the series' sum…"
ELEMENTS_REFIT = "refitting the series' per-element fit…"
PAUSED = 'paused while Fit lines runs'
SUM = 'sum'
PANELS = (1, 2, 4)
NO_ELEMENT_FIT = 'no per-element fit of these spectra yet: Fit lines makes one'
NO_ELEMENT_SPECTRA = 'this file has no per-element spectra'
COMPONENT_COLOURS = ('#7f7f7f', '#2ca02c', '#9467bd', '#8c564b', '#e377c2', '#17becf', '#bcbd22', '#ff7f0e')
CACHE = 6                      # series' fits kept, of each kind


def run_here(label, fn, *args, process=False, **kwargs):
    """The runner without a window: ``fn(progress, *args, **kwargs)`` on a worker thread, waited for here while events
    are handled (as the window's ``waitForTask``); returns its result or raises what it raised."""
    task = progressmod.BackgroundTask(fn, args, kwargs, label=label, name='lss-preview')
    try:
        while not task.wait(0.02):
            QApplication.processEvents()
    finally:
        if not task.done:
            task.cancel()
    return task.get()


def _fmt(v):
    return '%.4g' % v if v is not None and np.isfinite(v) else '—'


class PreviewPanel(QWidget):
    """One preview: title (a menu of the points), ◀ ▶, the state line, and a matplotlib canvas."""
    picked = pyqtSignal(int, int)          # (panel index, point) chosen from the title's menu
    stepped = pyqtSignal(int, int)         # (panel index, -1 or +1)

    def __init__(self, index, parent=None):
        super().__init__(parent)
        self.index = index
        n = index + 1
        self.setObjectName('fitPreviewPanel%d' % n)
        v = QVBoxLayout(self)
        v.setContentsMargins(2, 2, 2, 2)
        v.setSpacing(1)
        row = QHBoxLayout()
        self.prevButton = QToolButton(self)
        self.prevButton.setText('◀')
        self.prevButton.setObjectName('fitPreviewPrev%d' % n)
        addendumtip.tip(self.prevButton, 'This panel to the point before.', KEY)
        self.prevButton.clicked.connect(lambda _c=False: self.stepped.emit(self.index, -1))
        self.title = QToolButton(self)
        self.title.setObjectName('fitPreviewTitle%d' % n)
        self.title.setPopupMode(QToolButton.InstantPopup)
        self.title.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.title.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        addendumtip.tip(self.title, 'The point shown; click to pick another.', KEY)
        self.menu = QMenu(self.title)
        self.title.setMenu(self.menu)
        self.nextButton = QToolButton(self)
        self.nextButton.setText('▶')
        self.nextButton.setObjectName('fitPreviewNext%d' % n)
        addendumtip.tip(self.nextButton, 'This panel to the point after.', KEY)
        self.nextButton.clicked.connect(lambda _c=False: self.stepped.emit(self.index, +1))
        row.addWidget(self.prevButton)
        row.addWidget(self.title, 1)
        row.addWidget(self.nextButton)
        v.addLayout(row)
        self.state = QLabel(self)
        self.state.setObjectName('fitPreviewState%d' % n)
        self.state.setWordWrap(True)
        addendumtip.tip(self.state, "The refit's state, or its chi2/dof and area beside the ones before.", KEY)
        v.addWidget(self.state)
        self.figure = Figure(figsize=(3.2, 2.2), dpi=72)
        self.figure.subplots_adjust(left=0.16, right=0.98, top=0.97, bottom=0.16)
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setObjectName('fitPreviewCanvas%d' % n)
        self.canvas.setParent(self)
        self.canvas.setMinimumSize(160, 120)
        v.addWidget(self.canvas, 1)
        self.ax = self.figure.add_subplot(111)
        self.ax.tick_params(labelsize=7)
        self.data_line, = self.ax.plot([], [], '.', ms=3, color='#333333', zorder=2)
        self.model_line, = self.ax.plot([], [], '-', lw=1.6, color='#1f5fbf', zorder=4)
        self.ghost_line, = self.ax.plot([], [], '--', lw=1.3, color='#999999', zorder=3)
        self.component_lines = []
        self.stack = []
        self.point = None
        self.result = None

    def set_title(self, text, choices, current):
        """The title ``text``, and its menu: ``choices`` [(point, words)], ``current`` checked."""
        self.title.setText(text)
        self.menu.clear()
        for k, words in choices:
            a = QAction(words, self.menu)
            a.setCheckable(True)
            a.setChecked(k == current)
            a.triggered.connect(lambda _c=False, k=k: self.picked.emit(self.index, k))
            self.menu.addAction(a)

    def _clear_parts(self):
        for ln in self.component_lines:
            ln.remove()
        for poly in self.stack:
            poly.remove()
        self.component_lines, self.stack = [], []

    def begin_wait(self, text, ghost=True):
        """Waiting for a refit: ``text`` said; the model on show becomes the ghost (dashed), where ghosts are on."""
        self.state.setText(text)
        x, y = self.model_line.get_data()
        if len(x):
            self.ghost_line.set_data(x, y)
        self.ghost_line.set_visible(bool(ghost))
        self.model_line.set_data([], [])
        self._clear_parts()
        self.canvas.draw_idle()

    def blank(self, text):
        """Nothing to draw: ``text`` said, the plot emptied."""
        self.state.setText(text)
        for ln in (self.data_line, self.model_line, self.ghost_line):
            ln.set_data([], [])
        self._clear_parts()
        self.result = None
        self.canvas.draw_idle()

    def show_fit(self, spectrum, result, before, ghost=True, components=True, stacked=False, logy=True):
        """Draw ``result`` (``refit_point``'s or ``refit_element``'s dict) on ``spectrum`` (N, 3), with ``before`` (the
        result it replaced at this point, or None) as the ghost."""
        self.result = result
        ax = self.ax
        self._clear_parts()
        d = None if spectrum is None else np.asarray(spectrum, float)
        model = result.get('model')
        if model is not None and len(model[0]):
            lo, hi = float(np.min(model[0])), float(np.max(model[0]))
            pad = 0.15 * (hi - lo) if hi > lo else 0.05
            lo, hi = lo - pad, hi + pad
        elif d is not None and len(d):
            lo, hi = float(np.nanmin(d[:, 0])), float(np.nanmax(d[:, 0]))
        else:
            lo, hi = 0.0, 1.0
        ys = []
        if d is not None and len(d):
            m = (d[:, 0] >= lo) & (d[:, 0] <= hi)
            self.data_line.set_data(d[m, 0], d[m, 1])
            ys.append(d[m, 1])
        else:
            self.data_line.set_data([], [])
        if model is not None:
            self.model_line.set_data(model[0], model[1])
            ys.append(np.asarray(model[1], float))
        else:
            self.model_line.set_data([], [])
        prev = (before or {}).get('model') if before is not None else None
        if prev is not None:
            self.ghost_line.set_data(prev[0], prev[1])
        else:
            self.ghost_line.set_data([], [])
        self.ghost_line.set_visible(bool(ghost))
        comps = result.get('components') or {}
        if components and model is not None and comps:
            x = model[0]
            if stacked:
                base = np.zeros(len(x))
                for k, (name, y) in enumerate(comps.items()):
                    top = base + np.asarray(y, float)
                    self.stack.append(ax.fill_between(x, base, top, color=COMPONENT_COLOURS[k % len(COMPONENT_COLOURS)],
                                                      alpha=0.35, lw=0, label=name, zorder=1))
                    base = top
            else:
                for k, (name, y) in enumerate(comps.items()):
                    ln, = ax.plot(x, y, '-', lw=0.9, color=COMPONENT_COLOURS[k % len(COMPONENT_COLOURS)], label=name,
                                  zorder=3)
                    self.component_lines.append(ln)
        if logy:
            ax.set_yscale('log', nonpositive='mask')
        else:
            ax.set_yscale('linear')
        ax.set_xlim(lo, hi)
        y = np.concatenate([np.asarray(a, float).ravel() for a in ys]) if ys else np.zeros(0)
        y = y[np.isfinite(y)]
        if logy:
            y = y[y > 0]
        if len(y):
            ymin, ymax = float(y.min()), float(y.max())
            if logy:
                ax.set_ylim(ymin / 1.5, ymax * 1.5)
            else:
                span = (ymax - ymin) or abs(ymax) or 1.0
                ax.set_ylim(ymin - 0.05 * span, ymax + 0.05 * span)
        self.state.setText(self._words(result, before))
        self.canvas.draw_idle()

    @staticmethod
    def _words(result, before):
        if result.get('model') is None:
            return result.get('words') or 'no fit'
        text = 'χ²/dof %s · area %s ± %s' % (_fmt(result.get('chi2_dof')), _fmt(result.get('area')),
                                              _fmt(result.get('d_area')))
        if before is not None and before.get('area') is not None:
            text += ' (was %s)' % _fmt(before['area'])
        return text


class FitPreviews(QWidget):
    """The previews (module docs). Signal ``refitted(generation)``: the panels were drawn for that generation."""
    refitted = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('fitPreviews')
        self.generations = F.Generations()
        self.paused = False
        self.refit_count = 0                # points refitted, every panel's (a test hook)
        self._source = None                 # a Series, a callable making one, or None (no scan selected)
        self._series = None
        self._kind = None
        self._preset = None
        self._tab = None
        self._points = []                   # [(role, point)] per panel shown
        self._n = 4
        self._choice = SUM
        self._sum_cache = collections.OrderedDict()      # sum_key -> (fit_line_series result, held)
        self._el_cache = collections.OrderedDict()       # element_key -> the reader's ElementsFit
        self._el_data = set()               # data ids with a per-element fit: the Element choice lights up
        self._pending = None                # Fit lines' results, made the panels' fits at the next pass
        self._pending_el = None
        self._shown = {}                    # (choice, point) -> the result drawn there: the next ghost
        self._lazy = False
        self._dirty = False
        self._busy = False
        self._again = False
        self._runner = run_here
        self._typed = {}
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._refit_now)
        self._ghost, self._components, self._stacked, self._log = True, True, False, True
        self._build()
        self._layout_panels()
        self._blank(SELECT)

    # ---------------------------------------------------------------- building
    def _build(self):
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        bar = QHBoxLayout()
        self.panelGroup = QButtonGroup(self)
        self.panelGroup.setExclusive(True)
        self.panelButtons = {}
        for n in PANELS:
            b = QToolButton(self)
            b.setText(str(n))
            b.setCheckable(True)
            b.setObjectName('fitPreviewPanels%d' % n)
            addendumtip.tip(b, 'Show %d preview%s.' % (n, '' if n == 1 else 's'), KEY)
            b.clicked.connect(lambda _c=False, n=n: self.set_panels(n))
            self.panelGroup.addButton(b)
            self.panelButtons[n] = b
            bar.addWidget(b)
        self.panelButtons[self._n].setChecked(True)
        self.backgroundButton = QPushButton('Background', self)
        self.backgroundButton.setObjectName('fitPreviewBackgroundPushButton')
        self.backgroundButton.setEnabled(False)
        addendumtip.tip(self.backgroundButton, 'The wide-range Background plot; it comes in a later build.', KEY)
        bar.addWidget(self.backgroundButton)
        self.whichCombo = QComboBox(self)
        self.whichCombo.setObjectName('fitPreviewWhichComboBox')
        addendumtip.tip(self.whichCombo, "Every panel shows the reader's sum fit or one element's fit.", KEY)
        self.whichCombo.activated.connect(lambda i: self.set_choice(self.whichCombo.itemData(i)))
        bar.addWidget(self.whichCombo)
        self.whichLabel = QLabel(self)
        self.whichLabel.setObjectName('fitPreviewWhichLabel')
        self.whichLabel.setStyleSheet('color: #777777;')
        addendumtip.tip(self.whichLabel, 'Why the Element choice is greyed.', KEY)
        bar.addWidget(self.whichLabel)
        bar.addStretch(1)
        bar.addWidget(QLabel('jog all', self))
        self.jogButtons = {}
        for name, text, tip, step in (('Back10', '◀◀', 'Every panel back by a tenth of the scan.', -10),
                                      ('Back', '◀', 'Every panel back by one point.', -1),
                                      ('Forward', '▶', 'Every panel on by one point.', +1),
                                      ('Forward10', '▶▶', 'Every panel on by a tenth of the scan.', +10)):
            b = QToolButton(self)
            b.setText(text)
            b.setObjectName('fitPreviewJog' + name)
            addendumtip.tip(b, tip, KEY)
            b.clicked.connect(lambda _c=False, s=step: self.jog(s if abs(s) == 1 else self._tenth(s)))
            self.jogButtons[name] = b
            bar.addWidget(b)
        v.addLayout(bar)
        ticks = QHBoxLayout()
        self.ticks = {}
        for attr, text, tip, on in (('ghost', 'ghost', 'Draws the fit each refit replaced, dashed.', self._ghost),
                                    ('components', 'components', "Draws the fit's parts: background, lines, scatter.",
                                     self._components),
                                    ('stacked', 'stacked', 'Draws the parts as stacked areas.', self._stacked),
                                    ('log', 'log', 'A log intensity axis.', self._log)):
            c = QCheckBox(text, self)
            c.setObjectName('fitPreview%sCheckBox' % attr.capitalize())
            c.setChecked(on)
            addendumtip.tip(c, tip, KEY)
            c.toggled.connect(lambda checked, a=attr: self._tick(a, checked))
            self.ticks[attr] = c
            ticks.addWidget(c)
        ticks.addStretch(1)
        self.statusLabel = QLabel(self)
        self.statusLabel.setObjectName('fitPreviewStatusLabel')
        self.statusLabel.setWordWrap(True)
        addendumtip.tip(self.statusLabel, 'What the previews are doing, or why they show nothing.', KEY)
        ticks.addWidget(self.statusLabel, 1)
        v.addLayout(ticks)
        self.grid = QGridLayout()
        self.grid.setSpacing(2)
        v.addLayout(self.grid, 1)
        self._panels = []
        for i in range(max(PANELS)):
            p = PreviewPanel(i, self)
            p.picked.connect(self._picked)
            p.stepped.connect(lambda i, s: self.jog(s, which=i))
            self._panels.append(p)
        self._fill_which(None)

    def _layout_panels(self):
        for p in self._panels:
            self.grid.removeWidget(p)
            p.hide()
        n = len(self._points) if self._points else self._n
        n = max(1, min(n, self._n))
        cols = 1 if n == 1 else 2
        for i in range(n):
            self.grid.addWidget(self._panels[i], i // cols, i % cols)
            self._panels[i].show()

    # ---------------------------------------------------------------- the interface
    def set_runner(self, runner):
        """``runner(label, fn, *args, process=True, **kwargs)``: runs ``fn(progress, *args, **kwargs)`` in the background
        and returns its result (the window's ``runInBackground``); None: ``run_here``."""
        self._runner = runner or run_here

    def set_lazy(self, on):
        """``on``: fit only while shown; a change while hidden waits for the showing."""
        self._lazy = bool(on)

    def attach(self, tab):
        """Follow a Fit setup tab: its ``settingsChanged`` refits after ``DEBOUNCE_MS``, its ``editingFinished`` at once;
        its ``preset()`` is the settings."""
        self._tab = tab
        tab.settingsChanged.connect(lambda: self.set_settings(tab.preset()))
        if hasattr(tab, 'editingFinished'):
            tab.editingFinished.connect(self._finished)

    def set_series(self, series, kind=None):
        """Show ``series`` (a ``fitpreview.Series``, a callable making one when it is first needed, or None: no scan
        selected); ``kind`` (``fitpreview.KINDS``) in place of its own."""
        self._source = series
        self._series = None
        self._kind = kind
        self._points = []
        if series is None:
            self._fill_which(None)
        self.generations.next()
        self._schedule(0)

    def set_settings(self, preset, at_once=False):
        """The settings now (a preset dict): refit after ``DEBOUNCE_MS`` of quiet, or ``at_once``."""
        self._preset = copy.deepcopy(preset)
        self.generations.next()
        self._schedule(0 if at_once else DEBOUNCE_MS)

    def pause(self, on):
        """``on``: Fit lines runs; nothing is refitted and the panels keep the last state. Off: a change made
        meanwhile is refitted."""
        on = bool(on)
        if on == self.paused:
            return
        self.paused = on
        self.generations.next()
        if on:
            self._dirty = self._dirty or self._timer.isActive()
            self._timer.stop()
            self.statusLabel.setText(PAUSED)
        else:
            self.statusLabel.setText('')
            if self._dirty:
                self._schedule(0)

    def set_fitted(self, result, poisson, series=None):
        """Fit lines' fit of the series (``fit_line_series``' result; ``poisson``: its weights) becomes the panels'
        fit under the settings now, the panels' fits it replaces their ghosts. ``series``: what it fitted (a
        ``Series`` or a callable), where the panels should change to it."""
        if series is not None:
            self._source = series
            self._series = None
            self._kind = None
        self._pending = (result, bool(poisson))
        self.generations.next()
        self._schedule(0)

    def set_fitted_elements(self, efit):
        """Fit lines' per-element fit (``mcaelements_fit.ElementsFit``) of the series shown: kept under the settings
        now, so that the Element choice shows it."""
        self._pending_el = efit
        self.generations.next()
        self._schedule(0)

    def panels(self):
        return len(self._points) if self._points else min(self._n, max(self.n_points, 1))

    def set_panels(self, n):
        """1, 2 or 4 panels, at the default points for that many."""
        n = int(n)
        if n not in PANELS:
            raise ValueError('panels: one of %s' % (PANELS,))
        self._n = n
        self.panelButtons[n].setChecked(True)
        self._points = []
        s = self._series
        if s is not None:
            self._ensure_points(s)
        self._layout_panels()
        self._redraw_points(range(len(self._points)))

    def jog(self, step, which=None):
        """Move every panel (``which`` None) or panel ``which`` by ``step`` points, within the scan."""
        if not self._points or not self.n_points:
            return
        idx = range(len(self._points)) if which is None else [int(which)]
        for i in idx:
            role, k = self._points[i]
            self._points[i] = (role, int(min(max(k + int(step), 0), self.n_points - 1)))
        self._redraw_points(idx)

    def ghost(self, on):
        self.ticks['ghost'].setChecked(bool(on))

    def set_choice(self, choice):
        """``'sum'`` (the reader's sum fit) or an element number (its per-element fit), for every panel."""
        if choice is None:
            return
        self._choice = choice
        i = self.whichCombo.findData(choice)
        if i >= 0:
            self.whichCombo.setCurrentIndex(i)
        self.generations.next()
        self._schedule(0)

    def choice(self):
        return self._choice

    def element_choices(self):
        """[(text, data, enabled)] of the selector."""
        m = self.whichCombo.model()
        return [(self.whichCombo.itemText(i), self.whichCombo.itemData(i), m.item(i).isEnabled())
                for i in range(self.whichCombo.count())]

    # ---------------------------------------------------------------- test hooks
    @property
    def n_points(self):
        s = self._series
        return len(s.data) if s is not None else 0

    def points(self):
        return [k for _r, k in self._points]

    def roles(self):
        return [r for r, _k in self._points]

    def panel_widgets(self):
        return self._panels[:len(self._points)] if self._points else self._panels[:self.panels()]

    def example_settings(self, step=False):
        """The settings now with the line's step ``step`` (a row the sum does not depend on)."""
        from lss_core.fitcore import presets as P
        p = copy.deepcopy(self._preset_now())
        P.set_path(p, 'line.step.on', bool(step))
        return p

    def typing(self, path, ch):
        """Type ``ch`` into row ``path``'s field, not finished: nothing is refitted yet."""
        if self._tab is not None:
            from PyQt5.QtTest import QTest
            QTest.keyClicks(self._tab.control(path).editors[0], ch)
            return
        self._typed[path] = self._typed.get(path, '') + ch

    def editing_finished(self, path):
        """Row ``path``'s typing finished: refit at once."""
        if self._tab is not None:
            from PyQt5.QtTest import QTest
            QTest.keyClick(self._tab.control(path).editors[0], Qt.Key_Return)
            return
        from lss_core.fitcore import presets as P
        p = copy.deepcopy(self._preset_now())
        P.set_path(p, path, float(self._typed.pop(path, '0') or 0))
        self.set_settings(p, at_once=True)

    def busy(self):
        return self._busy or self._timer.isActive()

    def pending_ms(self):
        """The ms a refit waits for (the debounce's interval), or None where none is due."""
        return self._timer.interval() if self._timer.isActive() else None

    def sum_fit(self):
        """(Fit lines' fit of the series, held) under the settings now, where fitted; else None."""
        s = self._series
        return None if s is None else self._sum_cache.get(F.sum_key(self._preset_now(), s.data_id))

    def wait_idle(self, timeout=60):
        """Wait, handling events, until no refit is due or running (at most ``timeout`` s); True when idle."""
        from PyQt5.QtTest import QTest
        t0 = time.monotonic()
        while self.busy() and time.monotonic() - t0 < timeout:
            QTest.qWait(10)
        return not self.busy()

    # ---------------------------------------------------------------- the refits
    def _preset_now(self):
        if self._tab is not None:
            return self._tab.preset()
        if self._preset is None:
            from lss_core import mcapresets
            self._preset = mcapresets.built_in(mcapresets.start_id())
        return self._preset

    def _schedule(self, ms):
        if self.paused:
            self._dirty = True
            return
        self._timer.start(int(ms))

    def _finished(self, _path=None):
        """A typed field's editing finished: a refit waiting for the quiet runs now."""
        if self._timer.isActive():
            self._timer.stop()
            self._refit_now()

    def showEvent(self, event):
        super().showEvent(event)
        if self._dirty and not self.paused:
            self._schedule(0)

    def _refit_now(self):
        self._timer.stop()
        if self.paused or (self._lazy and not self.isVisible()):
            self._dirty = True
            return
        if self._busy:                      # a series' fit is being waited for: go round again after it
            self._again = True
            return
        self._busy = True
        try:
            while True:
                self._again = False
                self._dirty = False
                self._pass()
                if not self._again or self.paused:
                    break
        except Exception as e:              # noqa: BLE001 (a preview never takes the window down)
            log.exception('Fit setup previews: the refit failed')
            self._blank('the refit failed: %s' % e)
        finally:
            self._busy = False

    def _get_series(self):
        if self._series is None and self._source is not None:
            src = self._source
            s = src() if callable(src) and not isinstance(src, F.Series) else src
            if s is not None and self._kind:
                s.kind = self._kind
            old = getattr(self, '_last_id', None)
            self._series = s
            self._last_id = None if s is None else s.data_id
            if self._last_id != old:
                self._shown = {}
            self._fill_which(s)
        return self._series

    def _ensure_points(self, s):
        if self._points and all(k < len(s.data) for _r, k in self._points):
            return
        self._points = F.default_points(s.kind, s.levels, s.edge_index, panels=self._n)
        self._layout_panels()

    def _pass(self):
        s = self._get_series()
        if s is None:
            self._blank(SELECT)
            return
        if not s.data:
            self._blank(SELECT)
            return
        gen = self.generations.current
        preset = self._preset_now()
        self._ensure_points(s)
        self._take_pending(s, preset)
        self.statusLabel.setText('')
        got = self._sum_for(s, preset, gen)
        if got is None:
            return
        if not self.generations.is_current(gen):
            self._again = True
            return
        if self._choice == SUM:
            self._refit_sum(s, got[1], gen, range(len(self._points)))
            return
        if self._element_ready(s, preset, got, gen):
            self._refit_elements(s, preset, got, gen, range(len(self._points)))

    def _take_pending(self, s, preset):
        """Fit lines' results, kept under the settings now (the tab is locked while it runs: they are its)."""
        if self._pending is not None:
            result, poisson = self._pending
            self._pending = None
            self._remember(self._sum_cache, F.sum_key(preset, s.data_id), (result, F.held_from(result, poisson)))
        if self._pending_el is not None:
            efit, self._pending_el = self._pending_el, None
            if getattr(efit, 'held', None):
                self._remember(self._el_cache, F.element_key(preset, s.data_id), efit)
                self._el_data.add(s.data_id)
                self._fill_which(s)

    @staticmethod
    def _remember(cache, key, value):
        cache[key] = value
        cache.move_to_end(key)
        while len(cache) > CACHE:
            cache.popitem(last=False)

    def _plan(self, s, preset):
        return s.plan_for(preset) if s.plan_for is not None else F.plan_from_preset(s.data, preset)

    def _sum_for(self, s, preset, gen):
        """(Fit lines' fit of the series, held) under ``preset``: cached, else fitted by the runner. None: not fitted,
        and the panels say why."""
        key = F.sum_key(preset, s.data_id)
        got = self._sum_cache.get(key)
        if got is not None:
            self._sum_cache.move_to_end(key)
            return got
        try:
            plan = self._plan(s, preset)
        except Exception as e:              # noqa: BLE001 (fitlines.Refused and what a bad setting raises)
            self._blank(str(e))
            return None
        self._begin_wait(SUM_REFIT)
        try:
            res = self._runner(LABEL, plan.job(), plan.data, plan.options, process=True, **plan.kwargs())
        except progressmod.Cancelled:
            self._blank('stopped: change a setting to refit')
            return None
        except Exception as e:              # noqa: BLE001 (a failed fit is said in the panels)
            log.info('Fit setup previews: the series fit failed', exc_info=True)
            self._blank("the series' fit failed: %s" % e)
            return None
        if not isinstance(res, dict):       # the runner refused (the same label running): try again shortly
            self._dirty = True
            self._timer.start(250)
            return None
        got = (res, F.held_from(res, plan.fit['poisson']))
        self._remember(self._sum_cache, key, got)
        return got

    def _refit_sum(self, s, held, gen, idx):
        out = []
        for i in idx:
            k = self._points[i][1]
            try:
                r = F.refit_point((gen, k, s.data[k], held))
            except Exception as e:          # noqa: BLE001 (a point the fit refuses says so)
                r = dict(generation=gen, point=k, model=None, components={}, area=None, words='refit failed: %s' % e)
            out.append((i, r))
        self.refit_count += len(out)
        self._draw(s, out, gen, lambda k: s.data[k])

    def _element_ready(self, s, preset, got, gen):
        """The per-element fit of the series under ``preset`` is cached (or fitted now). False: not, said."""
        inp = s.element_inputs()
        if inp is None:
            self._choice = SUM
            self._fill_which(s)
            self._refit_sum(s, got[1], gen, range(len(self._points)))
            return False
        if self._el_cache.get(F.element_key(preset, s.data_id)) is not None:
            return True
        return self._fit_elements(s, preset, got, gen)

    def _fit_elements(self, s, preset, got, gen):
        spectra, eopts_for = s.element_inputs()
        try:
            eopts = eopts_for(self._plan(s, preset))
        except Exception as e:              # noqa: BLE001
            self._blank(str(e))
            return False
        from lss_core import procjob
        self._begin_wait(ELEMENTS_REFIT)
        try:
            efit = self._runner(LABEL, procjob.fit_elements_job, spectra, s.data, eopts, sum_result=got[0],
                                process=True)
        except progressmod.Cancelled:
            self._blank('stopped: change a setting to refit')
            return False
        except Exception as e:              # noqa: BLE001
            log.info('Fit setup previews: the per-element fit failed', exc_info=True)
            self._blank("the series' per-element fit failed: %s" % e)
            return False
        if not hasattr(efit, 'each'):       # the runner refused: try again shortly
            self._dirty = True
            self._timer.start(250)
            return False
        if not getattr(efit, 'held', None):
            self._blank("the series' per-element fit failed: %s" % (getattr(efit, 'failed', '') or 'no record'))
            return False
        self._remember(self._el_cache, F.element_key(preset, s.data_id), efit)
        self._el_data.add(s.data_id)
        if not self.generations.is_current(gen):
            self._again = True
            return False
        return True

    def _refit_elements(self, s, preset, got, gen, idx, retry=True):
        from lss_core import mcaelements_fit
        spectra, eopts_for = s.element_inputs()
        els = sorted(spectra)
        if self._choice not in els:
            self._choice = SUM
            self._fill_which(s)
            self._refit_sum(s, got[1], gen, idx)
            return
        e = els.index(self._choice)
        ekey = F.element_key(preset, s.data_id)
        efit = self._el_cache[ekey]
        try:
            eo = mcaelements_fit.elements_options_of(spectra, s.data, eopts_for(self._plan(s, preset)), got[0])
        except Exception as ex:             # noqa: BLE001
            self._blank(str(ex))
            return
        out = []
        try:
            for i in idx:
                k = self._points[i][1]
                out.append((i, F.refit_element((gen, k, s.data[k], [spectra[el][k] for el in els], efit.held, e, eo))))
        except ValueError:                  # a change fit_point refuses: the series is fitted again
            self._el_cache.pop(ekey, None)
            if retry and self._fit_elements(s, preset, got, gen):
                self._refit_elements(s, preset, got, gen, idx, retry=False)
            return
        self.refit_count += len(out)
        self._draw(s, out, gen, lambda k: spectra[self._choice][k])

    def _redraw_points(self, idx):
        """Refit panels ``idx`` at their points with the series' fit in hand; none in hand: a whole pass."""
        s = self._series
        if s is None or self.paused or self._busy:
            self._schedule(0)
            return
        preset = self._preset_now()
        got = self._sum_cache.get(F.sum_key(preset, s.data_id))
        if got is None:
            self._schedule(0)
            return
        gen = self.generations.current
        if self._choice == SUM:
            self._refit_sum(s, got[1], gen, list(idx))
        elif self._el_cache.get(F.element_key(preset, s.data_id)) is not None:
            self._refit_elements(s, preset, got, gen, list(idx))
        else:
            self._schedule(0)

    def _draw(self, s, out, gen, spectrum_of):
        if not self.generations.is_current(gen):
            return False                     # an older generation's: not drawn
        for i, r in out:
            k = r['point']
            p = self._panels[i]
            p.point = k
            before = self._shown.get((self._choice, k))
            p.set_title(self._title(s, i, k), [(j, self._point_words(s, j)) for j in range(len(s.data))], k)
            p.show_fit(spectrum_of(k), r, before, ghost=self._ghost, components=self._components,
                       stacked=self._stacked, logy=self._log)
            self._shown[(self._choice, k)] = r
        self.statusLabel.setText(PAUSED if self.paused else '')
        self.refitted.emit(gen)
        return True

    def _point_words(self, s, k):
        text = 'point %d' % (k + 1)
        if s.xs is not None and k < len(s.xs) and s.xs[k] is not None and np.isfinite(s.xs[k]):
            text += ' · %s %.5g' % (s.x_name.split(',')[0] if s.x_name else '', s.xs[k])
        if s.names is not None and len(set(s.names)) > 1:
            text += ' · scan %s' % s.names[k]
        return text

    def _title(self, s, i, k):
        role = self._points[i][0]
        return '%s · %s' % (role, self._point_words(s, k))

    def _begin_wait(self, text):
        self.statusLabel.setText(text)
        for p in self.panel_widgets():
            p.begin_wait(text, self._ghost)

    def _blank(self, text):
        self.statusLabel.setText(text)
        for p in self._panels:
            p.blank(text)
            p.set_title('', [], None)

    def _picked(self, i, k):
        if i < len(self._points):
            self._points[i] = (self._points[i][0] if self._points[i][1] == k else F.FILLER, int(k))
            self._redraw_points([i])

    def _tenth(self, sign):
        return (1 if sign > 0 else -1) * max(1, int(round(self.n_points / 10.0)))

    def _tick(self, attr, on):
        setattr(self, '_' + attr, bool(on))
        if attr == 'ghost':
            for p in self._panels:
                p.ghost_line.set_visible(bool(on))
                p.canvas.draw_idle()
            return
        s = self._series
        if s is None:
            return
        for i, p in enumerate(self.panel_widgets()):
            if p.result is not None and p.point is not None:
                spec = s.data[p.point] if self._choice == SUM else (s.elements or {}).get(self._choice, [None] *
                                                                                          len(s.data))[p.point]
                p.show_fit(spec, p.result, self._shown_before(p), ghost=self._ghost, components=self._components,
                           stacked=self._stacked, logy=self._log)

    def _shown_before(self, p):
        """The ghost a redraw keeps: what the panel shows as its ghost now."""
        x, y = p.ghost_line.get_data()
        return dict(model=(x, y)) if len(x) else None

    def _fill_which(self, s):
        """The selector: Sum, then each element, greyed with the reason where the per-element fit cannot be shown."""
        c = self.whichCombo
        c.blockSignals(True)
        c.clear()
        c.addItem('Sum', SUM)
        why = ''
        els = []
        if s is None:
            why = SELECT
        elif s.elements_off:
            why = s.elements_off
        elif s.elements is None and s.load_elements is None:
            why = NO_ELEMENT_SPECTRA
        elif s.data_id not in self._el_data:
            why = NO_ELEMENT_FIT
        if s is not None and not why:
            inp = s.element_inputs()
            els = sorted(inp[0]) if inp else []
            if not els:
                why = NO_ELEMENT_SPECTRA
        for e in els:
            c.addItem('Element %s' % e, e)
        if why:
            c.addItem('Element', None)
            item = c.model().item(c.count() - 1)
            item.setEnabled(False)
            c.setItemData(c.count() - 1, why, Qt.ToolTipRole)
            if self._choice != SUM:
                self._choice = SUM
        i = c.findData(self._choice)
        c.setCurrentIndex(i if i >= 0 else 0)
        c.blockSignals(False)
        self.whichLabel.setText(why if why and why != SELECT else '')
