"""The Fit setup sub-tab's previews (#738 Task 7a; the owner's spec of 2026-12-17,
docs/superpowers/specs/2026-12-17-mca-fit-setup-design.md, "Previews"): 1, 2 or 4 panels, each showing one point of
the selected scans refitted with the tab's settings as Fit lines would fit it there.

- **What a panel shows**: its title (the point's role, its number, its beam energy or Qz, its scan where several are
  selected; clicking it picks another point), ◀ ▶ to step it, a state line ("refitting…", the χ²/dof and the area
  beside the one before), and the plot: the data, the model, its components (lines, or stacked areas) and the ghost
  (dashed: the model it replaced).
- **Above the panels**: 1 / 2 / 4, the **Background** button, one selector for every panel (the reader's sum fit, or
  one element of the per-element fit), "jog all" ◀◀ ◀ ▶ ▶▶ (a tenth of the scan or one point), and the ticks ghost,
  components, stacked and log.
- **The Background plot** (#738 Task 9; ``BackgroundPlot``), below the panels while the button is down: the hottest
  point's fit (``fitpreview.hottest_of``) over a wide range, each background piece on its own
  (``fitpreview.background_of``, ``fitcore.background_pieces``), solid inside the fit window and dashed outside. It
  makes no fit: it draws the refit of the panel on the hottest point, or, where no panel shows it, the series' fit the
  previews hold there; it follows the selector and redraws with each generation's fit, never an older one's. Hidden,
  it takes no room: the panels' canvases keep their size. Its button is a preview control, not a preset row; its state
  lasts the session. So does "Auto-detected peak labeling" beside its words (the owner's m03b answer, 2026-12-20:
  off, 3σ, 4σ, 5σ; 4σ, ``fitpreview.LINE_Z``, by default): a change relabels the drawing on show
  (``fitpreview.unmodelled_of``), with no fit and no piece made again.
- **Which refit**: the sum is ``lss_core.fitpreview.refit_point`` with the held shapes of Fit lines' fit of the series
  (``held_from``); under Model 'per-element' or 'fit-lines' it is the engine's fit of the sum there (``refit_sum`` on
  ``sum_held``, the series fitted by ``sum_job`` as the window does; #809 item 3); an element is
  ``fitpreview.refit_element`` (``fitcore.elements.fit_point``, #776) with the
  per-element fit's ``held``. Both equal the series' fit at that point to the bit. The series' fits are cached, the
  sum's by ``fitpreview.plan_key`` and the elements' by ``fitpreview.elements_key``, made from what the fits receive
  (the plan, the per-element options), not from the preset's rows alone: a change of a row neither depends
  on refits only the shown points; any other change fits the series again first, in the background, while the panels
  say "refitting the series' sum…" and keep their ghosts. A per-element change ``fit_point`` refuses (ValueError)
  fits that series again too.
- **Threads**: the series' fit is started and never waited for (``start_job``: ``procjob.start``, a process of its
  own, a thread when worker processes are off; ``set_starter`` replaces it): a QTimer polls it, no nested event loop
  runs. A change that needs another series' fit stops the one in flight; so do the lock (``pause(True)``) and the
  window's close (``cancel``). A jog, a point picked or a panel count refits the points only; one with no series' fit
  in hand schedules the pass, which alone starts one. The sum's points are refitted in this thread, a few ms each
  (docs/notes/2026-12-17-fit-setup-preview-budget.md); the per-element points, 35 to 45 ms each with seven elements
  (the Addendum's entry), on a thread through ``procpool.ordered_map`` (``fitpreview.refit_elements_job``), polled. Every change raises the generation (``fitpreview.Generations``); a result of an older one is not drawn.
- **When**: a spin box or tick refits 300 ms after the last change (``DEBOUNCE_MS``), a typed field at once on its
  editing finished (``attach``: the tab's ``settingsChanged`` and ``editingFinished``). ``pause(True)`` while Fit lines
  runs (the tab's ``set_locked``); ``set_fitted`` and ``set_fitted_elements`` then file its results under the keys of
  what it fitted (its plan, its spectra), at once, and the panels show them.
  ``set_lazy(True)`` (the window's): nothing is fitted while the panels are hidden, only on their showing.

``McaCheckPanels`` (#738 Task 7b) gives the Fit check sub-tab the same 1 / 2 / 4 switch and panels (``PreviewPanel``,
``point_words``, ``jogged``), drawing Fit lines' stored fit of the series at the default points, never a refit.

It never imports mainwindow: the window hands it a ``fitpreview.Series`` (or a callable making one).
"""
import collections
import copy
import logging
import time

import numpy as np
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (QAction, QButtonGroup, QCheckBox, QComboBox, QGridLayout, QHBoxLayout,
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
GHOSTS = 256                   # the fits kept as ghosts, by spectrum
POLL_MS = 40                   # how often a series' fit in flight is looked at
STOPPED = 'stopped: change a setting to refit'
BG_KEY = 'mca.fit-setup.background-plot'
NOT_FITTED = 'not fitted here'
BG_TOTAL_COLOUR = '#1f5fbf'
BG_PIECE_COLOURS = ('#7f7f7f', '#ff7f0e', '#2ca02c', '#9467bd', '#8c564b', '#e377c2', '#17becf', '#bcbd22')
# the owner's m03b answer (through main man, 2026-12-20, #738): beside the Background plot, 4σ the default
# (fitpreview.LINE_Z); the threshold (sigma) of the labels of peaks no model covers, None: off, no labels
PEAK_LABELS = 'Auto-detected peak labeling'
PEAK_LABEL_CHOICES = (('off', None), ('3σ', 3.0), ('4σ', 4.0), ('5σ', 5.0))
PEAK_LABELS_TIP = 'How strong an unmodelled peak must be to get a label; 4σ labels noise on about 1 spectrum in 150.'


def start_job(fn, args, kwargs):
    """The series' fit started, not waited for: ``fn(progress, *args, **kwargs)`` in a process of its own
    (``procjob.start``; a thread when worker processes are off). Returns the task (``done``, ``get()``, ``cancel()``),
    which the previews poll. Its progress is tracked, so the status bar may show it with its Cancel."""
    from lss_core import procjob
    return procjob.start(fn, args, kwargs, label=LABEL)


def start_thread(fn, args, kwargs):
    """The per-element points' refits started on a thread, not waited for (``procpool.ordered_map`` inside hands them
    to the worker processes where they are up): a process of their own would cost more than the refits."""
    return progressmod.BackgroundTask(fn, args, kwargs, label=LABEL, track=False, name='lss-preview-points')


def _fmt(v):
    return '%.4g' % v if v is not None and np.isfinite(v) else '—'


def point_words(s, k):
    """Point ``k`` of the series ``s`` (a ``fitpreview.Series``) in a panel's title and menu: its number from 1, its
    beam energy or Qz, and its scan where several are selected (the previews' and the Fit check's panels)."""
    text = 'point %d' % (k + 1)
    if s.xs is not None and k < len(s.xs) and s.xs[k] is not None and np.isfinite(s.xs[k]):
        text += ' · %s %.5g' % (s.x_name.split(',')[0] if s.x_name else '', s.xs[k])
    if s.names is not None and len(set(s.names)) > 1:
        text += ' · scan %s' % s.names[k]
    return text


def jogged(k, step, n):
    """Point ``k`` moved by ``step`` within a scan of ``n`` points."""
    return int(min(max(k + int(step), 0), n - 1))


def _one_sentence(text):
    """``text`` as a tooltip's short part (rule 9: one sentence, at most ``addendum.LIMIT`` characters)."""
    from lss_core import addendum
    t = ' '.join(str(text).split())
    if addendum.too_long(t):
        t = t.split('. ')[0]
        if len(t) > addendum.LIMIT:
            t = t[:addendum.LIMIT - 1] + '…'
    return t


TIPS = dict(prev='This panel to the point before.', title='The point shown; click to pick another.',
            next='This panel to the point after.',
            state="The refit's state, or its chi2/dof and area beside the ones before.")


class PreviewPanel(QWidget):
    """One preview: title (a menu of the points), ◀ ▶, the state line, and a matplotlib canvas. ``prefix``, ``key`` and
    ``tips`` (a dict like ``TIPS``): its widgets' names, Addendum entry and tooltips (the Fit check's panels, #738
    Task 7b, have their own); ``fixed``: the title and state line never change the panel's size hint, so that new
    text never moves a neighbour; they are elided to the column's width, their full text the tooltip."""
    picked = pyqtSignal(int, int)          # (panel index, point) chosen from the title's menu
    stepped = pyqtSignal(int, int)         # (panel index, -1 or +1)

    def __init__(self, index, parent=None, prefix='fitPreview', key=KEY, tips=None, fixed=False):
        super().__init__(parent)
        self.index = index
        n = index + 1
        tips = dict(TIPS, **(tips or {}))
        self.fixed, self.key, self.tips = bool(fixed), key, tips
        self._full = {'title': '', 'state': ''}       # the texts a fixed panel elides
        self.setObjectName('%sPanel%d' % (prefix, n))
        v = QVBoxLayout(self)
        v.setContentsMargins(2, 2, 2, 2)
        v.setSpacing(1)
        row = QHBoxLayout()
        self.prevButton = QToolButton(self)
        self.prevButton.setText('◀')
        self.prevButton.setObjectName('%sPrev%d' % (prefix, n))
        addendumtip.tip(self.prevButton, tips['prev'], key)
        self.prevButton.clicked.connect(lambda _c=False: self.stepped.emit(self.index, -1))
        self.title = QToolButton(self)
        self.title.setObjectName('%sTitle%d' % (prefix, n))
        self.title.setPopupMode(QToolButton.InstantPopup)
        self.title.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.title.setSizePolicy(QSizePolicy.Ignored if fixed else QSizePolicy.Expanding, QSizePolicy.Fixed)
        addendumtip.tip(self.title, tips['title'], key)
        self.menu = QMenu(self.title)
        self.title.setMenu(self.menu)
        self.nextButton = QToolButton(self)
        self.nextButton.setText('▶')
        self.nextButton.setObjectName('%sNext%d' % (prefix, n))
        addendumtip.tip(self.nextButton, tips['next'], key)
        self.nextButton.clicked.connect(lambda _c=False: self.stepped.emit(self.index, +1))
        row.addWidget(self.prevButton)
        row.addWidget(self.title, 1)
        row.addWidget(self.nextButton)
        v.addLayout(row)
        self.state = QLabel(self)
        self.state.setObjectName('%sState%d' % (prefix, n))
        self.state.setWordWrap(not fixed)
        if fixed:
            self.state.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        addendumtip.tip(self.state, tips['state'], key)
        v.addWidget(self.state)
        self.figure = Figure(figsize=(3.2, 2.2), dpi=72)
        self.figure.subplots_adjust(left=0.16, right=0.98, top=0.97, bottom=0.16)
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setObjectName('%sCanvas%d' % (prefix, n))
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
        self._set_text('title', text)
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

    def _set_text(self, which, text):
        """The title's or the state line's ``text``: as it is, or (``fixed``) elided to the width, the full text then
        the tooltip (the fixed tooltip where there is none)."""
        w = self.title if which == 'title' else self.state
        if not self.fixed:
            w.setText(text)
            return
        self._full[which] = text or ''
        addendumtip.tip(w, _one_sentence(text) if text else self.tips[which], self.key)
        self._elide(which)

    def text_of(self, which):
        """The full text of the title ('title') or the state line ('state'), however it is elided."""
        return self._full[which] if self.fixed else (self.title if which == 'title' else self.state).text()

    def _elide(self, which):
        w = self.title if which == 'title' else self.state
        text = self._full[which]
        room = max(w.width() - (26 if which == 'title' else 4), 8)
        w.setText(w.fontMetrics().elidedText(text, Qt.ElideRight, room) if text else '')

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.fixed:
            for which in ('title', 'state'):
                self._elide(which)

    def begin_wait(self, text, ghost=True):
        """Waiting for a refit: ``text`` said; the model on show becomes the ghost (dashed), where ghosts are on."""
        self._set_text('state', text)
        x, y = self.model_line.get_data()
        if len(x):
            self.ghost_line.set_data(x, y)
        self.ghost_line.set_visible(bool(ghost))
        self.model_line.set_data([], [])
        self._clear_parts()
        self.canvas.draw_idle()

    def blank(self, text):
        """Nothing to draw: ``text`` said, the plot emptied."""
        self._set_text('state', text)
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
        self._set_text('state', self._words(result, before))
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


def _piece_label(it):
    """A piece's name in the legend: 'family:8.905' as 'family line 8.905 keV'; a stripped escape says so."""
    name = it['name']
    if name.startswith('family:'):
        return 'family line %s keV' % name.split(':', 1)[1]
    if name == 'escape' and not it['in_fit']:
        return 'escape (stripped before the fit)'
    return name


def _split_at(x, inside):
    """(solid, dashed) masks of ``x``: solid where ``inside``, dashed elsewhere and at the samples beside the
    window's edges, so that the two parts meet."""
    inside = np.asarray(inside, bool)
    dashed = ~inside
    near = np.zeros(len(x), bool)
    near[:-1] |= dashed[1:]
    near[1:] |= dashed[:-1]
    return inside, dashed | (inside & near)


class BackgroundPlot(QWidget):
    """The Background plot (#738 Task 9; the owner's spec of 2026-12-17, "Previews"): one wide canvas, and a line of
    words under it with "Auto-detected peak labeling" beside them (the owner's m03b answer, 2026-12-20: off, 3σ, 4σ,
    5σ; 4σ by default), whose change ``relabel``s the drawing on show. ``draw`` takes ``fitpreview.background_of``'s
    dict; ``blank`` says why nothing is drawn. Its size policy ignores its size hint, so that on show it shares the
    panels' room by stretch and never raises the window's minimum size. Test hooks: ``drawn`` ({name: {'x', 'y',
    'solid', 'dashed'}}), ``names``, ``marks``, ``labels``, ``label_energies``, ``window``, ``data_range``,
    ``generation``, ``source``."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('fitPreviewBackground')
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        v = QVBoxLayout(self)
        v.setContentsMargins(2, 2, 2, 2)
        v.setSpacing(1)
        self.figure = Figure(figsize=(6.4, 2.4), dpi=72)
        self.figure.subplots_adjust(left=0.08, right=0.78, top=0.97, bottom=0.14)    # the legend right of it
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setObjectName('fitPreviewBackgroundCanvas')
        self.canvas.setParent(self)
        self.canvas.setMinimumSize(160, 80)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        addendumtip.tip(self.canvas, "The hottest point's background pieces over a wide range.", BG_KEY)
        v.addWidget(self.canvas, 1)
        self.wordsLabel = QLabel(self)
        self.wordsLabel.setObjectName('fitPreviewBackgroundWordsLabel')
        self.wordsLabel.setWordWrap(True)
        self.wordsLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        addendumtip.tip(self.wordsLabel, 'What the Background plot shows, and what it leaves out.', BG_KEY)
        row = QHBoxLayout()                 # the words, and beside them "Auto-detected peak labeling" (m03b)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.wordsLabel, 1)
        self.peakLabelsLabel = QLabel(PEAK_LABELS, self)
        self.peakLabelsLabel.setObjectName('fitPreviewPeakLabelsLabel')
        self.peakLabelsCombo = QComboBox(self)
        self.peakLabelsCombo.setObjectName('fitPreviewPeakLabelsComboBox')
        self.peakLabelsCombo.setAccessibleName(PEAK_LABELS)
        self.peakLabelsLabel.setBuddy(self.peakLabelsCombo)
        for text, z in PEAK_LABEL_CHOICES:
            self.peakLabelsCombo.addItem(text, z)
        self.peakLabelsCombo.setCurrentIndex([z for _t, z in PEAK_LABEL_CHOICES].index(F.LINE_Z))
        for w in (self.peakLabelsLabel, self.peakLabelsCombo):
            addendumtip.tip(w, PEAK_LABELS_TIP, BG_KEY)
        row.addWidget(self.peakLabelsLabel)
        row.addWidget(self.peakLabelsCombo)
        v.addLayout(row)
        self.ax = self.figure.add_subplot(111)
        self._reset()

    def _reset(self):
        self.drawn, self.names, self.marks, self.labels, self.in_fit = {}, [], {}, [], {}
        self.label_energies = []            # where each label's dotted line stands, keV
        self.window = self.data_range = self.generation = self.source = None
        self._last = None                   # (spectrum, bg) drawn: restyled for the log tick while paused
        self.key = None                     # what the drawing is of: (generation, choice, point, the fit's source)
        self.logy = None

    def blank(self, text):
        """Nothing drawn: ``text`` said."""
        self.ax.clear()
        self._reset()
        self.wordsLabel.setText(text or '')
        self.canvas.draw_idle()

    def restyle(self, logy):
        """The last drawing again on a log or linear axis, of the same fit and generation."""
        if self._last is not None and bool(logy) != self.logy:
            key = self.key
            self.draw(*self._last, logy=logy, generation=self.generation, source=self.source)
            self.key = key

    def line_z(self):
        """"Auto-detected peak labeling": the threshold chosen (sigma), None where it is off."""
        return self.peakLabelsCombo.currentData()

    def relabel(self):
        """The last drawing again, of the same fit and generation, its labels made at the threshold chosen now
        (``fitpreview.unmodelled_of``): no fit, and no piece made again."""
        if self._last is not None:
            spectrum, bg = self._last
            key = self.key
            self.draw(spectrum, dict(bg, unmodelled=F.unmodelled_of(bg, self.line_z())), logy=self.logy,
                      generation=self.generation, source=self.source)
            self.key = key

    def legend_texts(self):
        leg = self.ax.get_legend()
        return [t.get_text() for t in leg.get_texts()] if leg is not None else []

    def draw(self, spectrum, bg, logy=True, generation=None, source=None):
        """Draw ``bg`` (``fitpreview.background_of``'s dict) over ``spectrum`` (N, 3): the data with y clipped to it,
        each piece solid inside the fit window and dashed outside ("not fitted here"), the total, the window shaded,
        the scatter's shape and sizing windows marked, and the lines the model does not cover labelled. Every piece
        ``pieces()`` gives is drawn, so those in the fit's model add up to the total; where the scatter is not held
        there is no scatter piece, and ``pieces()``' words say so."""
        from matplotlib.transforms import blended_transform_factory
        x = np.asarray(bg['x_kev'], float)
        if not len(x) or not bg['items']:
            self.blank('; '.join(bg['words']) or 'nothing to draw')
            return
        ax = self.ax
        ax.clear()
        self._reset()
        ax.tick_params(labelsize=7)
        ax.set_xlabel('energy, keV', fontsize=7)
        lo, hi = float(x[0]), float(x[-1])
        d = np.asarray(spectrum, float)
        m = (d[:, 0] >= lo) & (d[:, 0] <= hi)
        ax.plot(d[m, 0], d[m, 1], '.', ms=2.5, color='#333333', label='data', zorder=2)
        self.names.append('data')
        words = list(bg['words'])
        window = bg['window']
        self.window = tuple(window) if window else None
        if window:
            ax.axvspan(window[0], window[1], color=BG_TOTAL_COLOUR, alpha=0.10, lw=0, label='fit window', zorder=0)
        sw = bg.get('scatter_windows') or {}
        if sw.get('shape'):
            a, b = sw['shape']
            ax.axvspan(a, b, facecolor='none', edgecolor='#ff7f0e', hatch='//', alpha=0.25, lw=0,
                       label="the scatter's shape window", zorder=0)
            self.marks['shape'] = (float(a), float(b))
        if sw.get('sizing') and len(sw['sizing']) == 2:
            a, b = sw['sizing']
            for k, e in enumerate((a, b)):
                ax.axvline(e, color='#d62728', ls='-.', lw=0.9, zorder=1,
                           label="the scatter's sizing window" if k == 0 else '_nolegend_')
            self.marks['sizing'] = (float(a), float(b))
        items = bg['items']
        wlo, whi = window if window else (hi, lo)
        in_fit = {it['name']: bool(it['in_fit']) for it in items}
        dashed_any = False
        colours = iter(BG_PIECE_COLOURS * 4)
        rows = [(it['name'], _piece_label(it), it['y'], it['fitted_inside_window'], next(colours), 1.0)
                for it in items]
        rows.append(('total', 'total', np.asarray(bg['total'], float), True, BG_TOTAL_COLOUR, 1.6))
        for name, label, y, fitted, colour, lw in rows:
            y = np.asarray(y, float)
            inside = (x >= wlo) & (x <= whi) & bool(fitted)
            solid, dashed = _split_at(x, inside)
            ys, yd = np.where(solid, y, np.nan), np.where(dashed, y, np.nan)
            if np.isfinite(ys).any():
                ax.plot(x, ys, '-', lw=lw, color=colour, label=label, zorder=3)
            if np.isfinite(yd).any():
                ax.plot(x, yd, '--', lw=lw, color=colour, zorder=3,
                        label='_nolegend_' if np.isfinite(ys).any() else label)
                dashed_any = True
            self.drawn[name] = dict(x=x, y=y, solid=(x, ys), dashed=(x, yd))
            self.in_fit[name] = name != 'total' and in_fit.get(name, False)
            self.names.append(name)
        if dashed_any:
            ax.plot([], [], '--', lw=1.0, color='#777777', label=NOT_FITTED)
        ys = d[m, 1]
        ys = ys[np.isfinite(ys)]
        if logy:
            ys = ys[ys > 0]
        trans = blended_transform_factory(ax.transData, ax.transAxes)
        for u in bg.get('unmodelled') or ():
            text = u['label']               # hedged, or an escape's (fitpreview.unmodelled_lines)
            ax.axvline(u['energy'], color='#999999', ls=':', lw=0.8, zorder=1)
            ax.text(u['energy'], 0.97, text, transform=trans, rotation=90, va='top', ha='right', fontsize=6,
                    color='#555555')
            self.labels.append(text)
            self.label_energies.append(float(u['energy']))
        ax.set_yscale('log', nonpositive='mask') if logy else ax.set_yscale('linear')
        ax.set_xlim(lo, hi)
        if len(ys):
            a, b = float(ys.min()), float(ys.max())
            self.data_range = (a, b)
            if logy:
                ax.set_ylim(a / 1.3, b * 1.3)
            else:
                pad = 0.05 * ((b - a) or abs(b) or 1.0)
                ax.set_ylim(a - pad, b + pad)
        # right of the axes: clear of the low-energy end, where the polynomial runs off, and of the labels
        ax.legend(fontsize=6, loc='upper left', bbox_to_anchor=(1.005, 1.0), borderaxespad=0.0, framealpha=0.6)
        self.generation, self.source = generation, source
        self._last, self.logy = (spectrum, bg), bool(logy)
        self.wordsLabel.setText('; '.join(w for w in words if w))
        self.canvas.draw_idle()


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
        self._fitted = None                 # (data id, sum key) of the last Fit lines result handed over
        self._shown = collections.OrderedDict()     # (choice, spectrum id) -> the result drawn there: the next ghost
        self._lazy = False
        self._dirty = False
        self._starter = start_job
        self._job = None                    # the series' fit in flight: dict(task, kind, key, poisson, data_id)
        self._pjobs = []                    # the per-element points' refits in flight, each for some panels
        self._point_starter = start_thread
        self._now = None                    # the pass's plan and keys, for one generation and series
        self._typed = {}
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._refit_now)
        self._poll = QTimer(self)           # polls the series' fit in flight: nothing waits for it
        self._poll.setInterval(POLL_MS)
        self._poll.timeout.connect(self._poll_job)
        self._ghost, self._components, self._stacked, self._log = True, True, False, True
        self._bg_on = False                 # the Background plot on show (a view setting, kept for the session)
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
        self.backgroundButton.setCheckable(True)
        addendumtip.tip(self.backgroundButton, "Shows the hottest point's background pieces over a wide energy range, "
                                               "below the previews.", BG_KEY)
        self.backgroundButton.toggled.connect(self.show_background)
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
        body = QVBoxLayout()                          # no spacing: the hidden plot adds nothing, not even a gap
        body.setSpacing(0)
        self.grid = QGridLayout()
        self.grid.setSpacing(2)
        body.addLayout(self.grid, 1)
        self.background = BackgroundPlot(self)        # hidden: no room taken, the panels' canvases as without it
        self.background.hide()
        body.addWidget(self.background, 1)
        v.addLayout(body, 1)
        self.background_canvas = self.background.canvas
        self.peakLabelsCombo = self.background.peakLabelsCombo         # beside the plot, shown and hidden with it
        self.peakLabelsLabel = self.background.peakLabelsLabel
        self.peakLabelsCombo.currentIndexChanged.connect(lambda _i: self.background.relabel())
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
    def set_starter(self, starter):
        """``starter(fn, args, kwargs)``: starts ``fn(progress, *args, **kwargs)`` and returns its task at once
        (``done``, ``get()``, ``cancel()``), which the previews poll; None: ``start_job``."""
        self._starter = starter or start_job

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

    def set_series(self, series, kind=None, selection=None):
        """Show ``series`` (a ``fitpreview.Series``, a callable making one when it is first needed, or None: no scan
        selected); ``kind`` (``fitpreview.KINDS``) in place of its own. ``selection``: what names the spectra
        selected (the file and scans): the same again (a replot, a live update) keeps the points the user chose;
        another, or None, sets the default points."""
        same = selection is not None and selection == getattr(self, '_selection', None)
        self._selection = selection
        self._source = series
        self._series = None
        self._kind = kind
        if not same:
            self._points = []
        if series is None:
            self._fill_which(None)
        self._changed(0)

    def set_settings(self, preset, at_once=False):
        """The settings now (a preset dict): refit after ``DEBOUNCE_MS`` of quiet, or ``at_once``."""
        self._preset = copy.deepcopy(preset)
        self._changed(0 if at_once else DEBOUNCE_MS)

    def pause(self, on):
        """``on``: Fit lines runs; a series' fit in flight is stopped, nothing is refitted and the panels keep the last
        state. Off: what was stopped or changed meanwhile is refitted."""
        on = bool(on)
        if on == self.paused:
            return
        self.paused = on
        self.generations.next()
        self._now = None
        if on:
            self._dirty = self._dirty or self._timer.isActive() or self._job is not None
            self._timer.stop()
            self._cancel_points()
            self._cancel_job()
            self.statusLabel.setText(PAUSED)
        else:
            self.statusLabel.setText('')
            if self._dirty:
                self._schedule(0)

    def cancel(self):
        """Stop the series' fit in flight, if any (the window's close)."""
        self._timer.stop()
        self._cancel_points()
        self._cancel_job()

    def set_fitted(self, result, plan, series):
        """Fit lines' fit (``fit_line_series``' result) made with ``plan`` (its ``fitlines.Plan``) on ``series`` (a
        ``Series`` of the spectra it fitted): filed at once under the key of what it fitted (``plan_key``), whatever
        the panels show later, and the panels change to those spectra; the fits it replaces become their ghosts."""
        if callable(series) and not isinstance(series, F.Series):
            series = series()
        if series is None:
            return
        key = F.plan_key(plan, series.data_id)
        self._remember(self._sum_cache, key, (result, F.sum_held(result, plan.fit['poisson'])))   # #809 item 3
        self._fitted = (series.data_id, key)
        if self._series is None or self._series.data_id != series.data_id:
            self._source = series
            self._series = None
            self._kind = None
        self._changed(0)

    def set_fitted_elements(self, efit, eopts):
        """Fit lines' per-element fit (``mcaelements_fit.ElementsFit``), made with ``eopts``
        (``fitlines.elements_options``' dict) after the sum ``set_fitted`` was last given: filed at once under the key
        of what it fitted (``elements_key``), so that the Element choice shows it for those spectra only."""
        fitted = getattr(self, '_fitted', None)
        if fitted is None or not getattr(efit, 'held', None):
            return
        data_id, sum_key = fitted
        self._remember(self._el_cache, F.elements_key(eopts, sum_key), efit)
        self._el_data.add(data_id)
        if self._series is not None:
            self._fill_which(self._series)
        self._changed(0)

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
            self._points[i] = (role, jogged(k, step, self.n_points))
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
        self._changed(0)

    def choice(self):
        return self._choice

    def show_background(self, on):
        """The Background plot below the panels (``on``), drawn from the fits in hand (never a fit of its own), or
        hidden (the panels take its room back)."""
        on = bool(on)
        if self.backgroundButton.isChecked() != on:
            self.backgroundButton.blockSignals(True)
            self.backgroundButton.setChecked(on)
            self.backgroundButton.blockSignals(False)
        self._bg_on = on
        self.background.setVisible(on)
        if on:
            self._update_background()

    def background_shown(self):
        return self._bg_on

    def element_choices(self):
        """[(text, data, enabled)] of the selector."""
        m = self.whichCombo.model()
        return [(self.whichCombo.itemText(i), self.whichCombo.itemData(i), m.item(i).isEnabled())
                for i in range(self.whichCombo.count())]

    # ---------------------------------------------------------------- test hooks
    def background_line_names(self):
        """The Background plot's lines: 'data', each piece drawn, 'total' ([] where nothing is drawn)."""
        return list(self.background.names)

    def background_drawn(self):
        return self.background.drawn

    def background_ylim(self):
        return tuple(self.background.ax.get_ylim())

    def background_data_range(self):
        """(least, greatest) of the data drawn (positive ones on a log axis)."""
        return self.background.data_range

    def background_window(self):
        return self.background.window

    def background_marks(self):
        return dict(self.background.marks)

    def background_labels(self):
        return list(self.background.labels)

    def background_label_energies(self):
        """keV of each label's dotted line, in the labels' order."""
        return list(self.background.label_energies)

    def background_legend(self):
        return self.background.legend_texts()

    def background_words(self):
        return self.background.wordsLabel.text()

    def background_generation(self):
        """The generation the plot shows, or None where it shows none."""
        return self.background.generation

    def background_source(self):
        """dict(choice, point, source ('refit': a panel's; 'series': the series' fit)) of what the plot shows."""
        return self.background.source

    def series(self):
        """The ``Series`` shown, or None."""
        return self._get_series()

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
        """A refit is due, or a series' fit or the per-element points' refits are in flight."""
        return self._timer.isActive() or self._job is not None or bool(self._pjobs)

    def refitting_points(self):
        """True while the per-element points' refits run in the background."""
        return bool(self._pjobs)

    def in_flight(self):
        """The kind of the series' fit in flight ('sum' or 'elements'), or None."""
        return None if self._job is None else self._job['kind']

    def pending_ms(self):
        """The ms a refit waits for (the debounce's interval), or None where none is due."""
        return self._timer.interval() if self._timer.isActive() else None

    def sum_fit(self):
        """(Fit lines' fit of the series, held) under the settings now, where fitted; else None."""
        s = self._series
        return None if s is None else self._sum_cache.get(self._sum_key(s, self._preset_now()))

    def wait_idle(self, timeout=60):
        """Wait, handling events, until no refit is due or in flight (at most ``timeout`` s); True when idle."""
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

    def _changed(self, ms):
        """Something the panels show changed: a new generation, refitted after ``ms``."""
        self.generations.next()
        self._now = None
        self._schedule(ms)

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
        """On show, the pass again: the window's settings may have moved while hidden (a typed Range, a script), and
        the keys, made from the plan, tell whether anything is to refit."""
        super().showEvent(event)
        self.refresh()

    def refresh(self):
        """The window's settings may have changed outside the tab's rows (the tab shown again, a script): the plan is
        made again and, where its keys moved, the series refitted. A refit already due keeps its time."""
        self._now = None
        if not self.paused and not self._timer.isActive():
            self._schedule(0)

    def _refit_now(self):
        """One pass (``_pass``), in the window's thread; it never waits: a series' fit it needs is started and polled,
        and the pass runs again when it ends."""
        self._timer.stop()
        if self.paused or (self._lazy and not self.isVisible()):
            self._dirty = True
            return
        self._dirty = False
        try:
            self._pass()
        except Exception as e:              # noqa: BLE001 (a preview never takes the window down)
            log.exception('Fit setup previews: the refit failed')
            self._blank('the refit failed: %s' % e)

    def _get_series(self):
        if self._series is None and self._source is not None:
            src = self._source
            s = src() if callable(src) and not isinstance(src, F.Series) else src
            if s is not None and self._kind:
                s.kind = self._kind
            self._series = s
            self._fill_which(s)
        return self._series

    def _ensure_points(self, s):
        if self._points and all(k < len(s.data) for _r, k in self._points):
            return
        self._points = F.default_points(s.kind, s.levels, s.edge_index, panels=self._n)
        self._layout_panels()

    def _sum_key(self, s, preset, plan=None):
        """The sum's key: of what its fit receives (``fitpreview.plan_key``)."""
        return F.plan_key(plan if plan is not None else self._plan(s, preset), s.data_id)

    def _resolve(self, s):
        """The plan and the sum's key now (``_now``), or None where the plan is refused (said in the panels)."""
        gen = self.generations.current
        now = self._now
        if now is not None and now['gen'] == gen and now['series'] is s:
            return now
        preset = self._preset_now()
        try:
            plan = self._plan(s, preset)
        except Exception as e:              # noqa: BLE001 (fitlines.Refused and what a bad setting raises)
            self._cancel_job()
            self._blank(str(e))
            return None
        self._now = dict(gen=gen, series=s, preset=preset, plan=plan, sum_key=self._sum_key(s, preset, plan))
        return self._now

    def _resolve_elements(self, s, now, got):
        """The per-element options now, in ``now``: the window's options for the plan, their key, and the fit code's
        options ``fit_point`` is handed (``fitpreview.element_point_options``: None, the series' own, under
        'fit-lines')."""
        if 'el_key' in now:
            return now
        spectra, eopts_for = s.element_inputs()
        eopts = eopts_for(now['plan'])
        now['eopts'] = eopts
        now['el_key'] = F.elements_key(eopts, now['sum_key'])
        now['eo'] = F.element_point_options(now['plan'], spectra, s.data, eopts, got[0])
        return now

    def _pass(self):
        s = self._get_series()
        if s is None or not s.data:
            self._cancel_job()
            self._blank(SELECT)
            return
        gen = self.generations.current
        self._ensure_points(s)
        self._fill_which(s)                  # the per-element fits ticked or not since: the selector says it now
        now = self._resolve(s)
        if now is None:
            return
        got = self._sum_cache.get(now['sum_key'])
        if got is None:
            self._start(s, now, 'sum')
            return
        if self._choice != SUM and s.element_inputs() is None:
            self._choice = SUM
            self._fill_which(s)
        if self._choice == SUM:
            self._cancel_job()
            if self._unmoved(now):
                return
            self.statusLabel.setText('')
            self._refit_sum(s, got[1], gen, range(len(self._points)))
            return
        try:
            self._resolve_elements(s, now, got)
        except Exception as e:              # noqa: BLE001
            self._blank(str(e))
            return
        efit = self._el_cache.get(now['el_key'])
        if efit is None:
            self._start(s, now, 'elements', got)
            return
        self._cancel_job()
        if self._unmoved(now):
            return
        self.statusLabel.setText('')
        self._refit_elements(s, now, efit, gen, range(len(self._points)))

    def _unmoved(self, now):
        """True where the panels already show this generation's fits, keys and points (a refresh that found nothing
        moved); else these are noted as drawn."""
        mark = (now['gen'], now['sum_key'], now.get('el_key'), self._choice, tuple(self._points))
        if mark == getattr(self, '_drawn_mark', None):
            return True
        self._drawn_mark = mark
        return False

    @staticmethod
    def _remember(cache, key, value):
        cache[key] = value
        cache.move_to_end(key)
        while len(cache) > CACHE:
            cache.popitem(last=False)

    def _plan(self, s, preset):
        return s.plan_for(preset) if s.plan_for is not None else F.plan_from_preset(s.data, preset)

    # ---------------------------------------------------------------- the series' fits, never waited for
    def _start(self, s, now, kind, got=None):
        """Start the series' fit the settings now need (``kind`` 'sum' or 'elements'), unless it is the one in flight;
        a fit in flight for other settings is stopped first."""
        key = now['sum_key'] if kind == 'sum' else now['el_key']
        job = self._job
        if job is not None and job['key'] == key:
            return                           # the one in flight is the one needed: it is polled
        self._cancel_job()
        plan = now['plan']
        if kind == 'sum':                    # #809 item 3: the model in force (the engine's first half, or Fit lines)
            inp = s.element_inputs() if F.engine_model(plan) else None
            fn, args, kw = F.sum_job(plan, *((inp[0], inp[1](plan)) if inp else ()))
        else:
            from lss_core import procjob
            spectra, _ = s.element_inputs()
            fn, args, kw = procjob.fit_elements_job, (spectra, s.data, now['eopts']), dict(
                sum_result=F.elements_sum(got[0]))     # refitted for these settings, whatever made the sum (S6)
        try:
            task = self._starter(fn, args, kw)
        except Exception as e:              # noqa: BLE001
            log.info('Fit setup previews: the series fit did not start', exc_info=True)
            self._blank("the series' fit did not start: %s" % e)
            return
        self._job = dict(task=task, kind=kind, key=key, poisson=plan.fit['poisson'], data_id=s.data_id)
        self._begin_wait(SUM_REFIT if kind == 'sum' else ELEMENTS_REFIT)
        self._poll.start()

    def _cancel_job(self):
        job, self._job = self._job, None
        if not self._pjobs:
            self._poll.stop()
        if job is not None and not job['task'].done:
            try:
                job['task'].cancel()
            except Exception:               # noqa: BLE001 (a task already ended)
                log.info('Fit setup previews: the fit in flight was not stopped', exc_info=True)

    def _poll_job(self):
        self._poll_points()
        job = self._job
        if job is None:
            if not self._pjobs:
                self._poll.stop()
            return
        if not job['task'].done:
            return
        if not self._pjobs:
            self._poll.stop()
        self._job = None
        try:
            res = job['task'].get()
        except progressmod.Cancelled:
            self._blank(STOPPED)
            return
        except Exception as e:              # noqa: BLE001 (a failed fit is said in the panels)
            log.info('Fit setup previews: the series fit failed', exc_info=True)
            self._blank("the series' fit failed: %s" % e)
            return
        if job['kind'] == 'sum':
            if not isinstance(res, dict):
                self._blank("the series' fit gave no result")
                return
            self._remember(self._sum_cache, job['key'], (res, F.sum_held(res, job['poisson'])))
        else:
            if not getattr(res, 'held', None):
                self._blank("the series' per-element fit failed: %s" % (getattr(res, 'failed', '') or 'no record'))
                return
            self._remember(self._el_cache, job['key'], res)
            self._el_data.add(job['data_id'])
            if self._series is not None:
                self._fill_which(self._series)
        self._schedule(0)                    # the pass again: drawn if still current, else what is needed now

    # ---------------------------------------------------------------- the points, in this thread
    def _point_rows_now(self, s):
        """The per-element options now (``now['eo']``), whose point-level rows the engine's Sum refits take (#809
        item 3), or None where they cannot be made (the series' own then)."""
        now = self._now
        got = self._sum_cache.get(now['sum_key']) if now is not None else None
        if got is None:
            return None
        try:
            return self._resolve_elements(s, now, got)['eo']
        except Exception:                   # noqa: BLE001 (the series' own, as fitted)
            log.info('Fit setup previews: the point-level rows not read', exc_info=True)
            return None

    def _refit_sum(self, s, held, gen, idx):
        now_eo = None
        if 'engine' in held and s.element_inputs() is not None:     # #809 item 3: the engine's sum
            now_eo = self._point_rows_now(s)
        out = []
        for i in idx:
            k = self._points[i][1]
            try:
                r = F.refit_sum((gen, k, s.data[k], held, now_eo))
            except Exception as e:          # noqa: BLE001 (a point the fit refuses says so)
                r = dict(generation=gen, point=k, model=None, components={}, area=None, words='refit failed: %s' % e)
            out.append((i, r))
        self.refit_count += len(out)
        self._draw(s, out, gen, lambda k: s.data[k])

    def _refit_elements(self, s, now, efit, gen, idx):
        """Panels ``idx`` refitted with the per-element fit ``efit``; a change ``fit_point`` refuses drops it, and the
        series is fitted again by the next pass (never from here)."""
        spectra, _ = s.element_inputs()
        els = sorted(spectra)
        if self._choice not in els:
            self._choice = SUM
            self._fill_which(s)
            self._schedule(0)
            return
        e = els.index(self._choice)
        idx = list(idx)
        tasks = [(gen, self._points[i][1], s.data[self._points[i][1]],
                  [spectra[el][self._points[i][1]] for el in els], efit.held, e, now['eo']) for i in idx]
        # 35 to 45 ms a point with seven elements (the Addendum's budget): off the window's thread, on the worker
        # processes where they are up (procpool.ordered_map). A newer request supersedes an older one for its panels
        # only (a jog of one panel leaves the others' refits running); one of an older generation, or left with no
        # panel, is stopped
        for pj in list(self._pjobs):
            pj['idx'] = [i for i in pj['idx'] if i not in idx]
            if pj['gen'] != gen or not pj['idx']:
                self._pjobs.remove(pj)
                if not pj['task'].done:
                    pj['task'].cancel()
        self._pjobs.append(dict(task=self._point_starter(F.refit_elements_job, (tasks,), {}), gen=gen, idx=idx,
                                pos={i: q for q, i in enumerate(idx)}, el_key=now['el_key'], choice=self._choice,
                                series=s))
        for i in idx:
            self._panels[i].begin_wait(REFITTING, self._ghost)
        if self.background.generation != gen:
            self._update_background()
        self._poll.start()

    def _cancel_points(self):
        pjs, self._pjobs = self._pjobs, []
        for pj in pjs:
            if not pj['task'].done:
                pj['task'].cancel()

    def _poll_points(self):
        for pj in [p for p in self._pjobs if p['task'].done]:
            if pj in self._pjobs:
                self._pjobs.remove(pj)
                self._land_points(pj)

    def _land_points(self, pj):
        """Draw a finished request's refits for the panels still its own (``pj['idx']``)."""
        try:
            res = pj['task'].get()
        except progressmod.Cancelled:
            return
        except ValueError:                  # a change fit_point refuses: the series is to be fitted again
            self._el_cache.pop(pj['el_key'], None)
            self._schedule(0)
            return
        except Exception as e:              # noqa: BLE001 (said in the panels)
            log.info('Fit setup previews: the per-element refits failed', exc_info=True)
            self._blank('the refit failed: %s' % e)
            return
        s = pj['series']
        if s is not self._series or pj['choice'] != self._choice or not pj['idx']:
            return
        spectra, _ = s.element_inputs()
        self.refit_count += len(res)
        out = [(i, res[pj['pos'][i]]) for i in pj['idx']]
        self._draw(s, out, pj['gen'], lambda k: spectra[pj['choice']][k])

    def _redraw_points(self, idx):
        """Refit panels ``idx`` at their points with the series' fit in hand. With none in hand, the pass (which
        starts it, once) is scheduled: a jog, a point picked or a panel count never starts one itself."""
        s = self._series
        if s is None or self.paused:
            self._schedule(0)
            return
        now = self._resolve(s)
        if now is None:
            return
        got = self._sum_cache.get(now['sum_key'])
        if got is None:
            self._schedule(0)
            return
        gen = self.generations.current
        if self._choice == SUM:
            self._refit_sum(s, got[1], gen, list(idx))
            return
        try:
            self._resolve_elements(s, now, got)
        except Exception:                   # noqa: BLE001 (said by the pass)
            self._schedule(0)
            return
        efit = self._el_cache.get(now['el_key'])
        if efit is None:
            self._schedule(0)
            return
        self._refit_elements(s, now, efit, gen, list(idx))

    def _draw(self, s, out, gen, spectrum_of):
        if not self.generations.is_current(gen):
            return False                     # an older generation's: not drawn
        for i, r in out:
            k = r['point']
            p = self._panels[i]
            p.point = k
            p.choice = self._choice               # the choice its refit is of (the Background plot checks it)
            sid = (self._choice, s.id_of(k))      # by the spectrum, not its place: Fit lines may leave some out
            before = self._shown.get(sid)
            p.set_title(self._title(s, i, k), [(j, self._point_words(s, j)) for j in range(len(s.data))], k)
            p.show_fit(spectrum_of(k), r, before, ghost=self._ghost, components=self._components,
                       stacked=self._stacked, logy=self._log)
            self._shown[sid] = {key: val for key, val in r.items() if key not in ('fit', 'scale')}
            self._shown.move_to_end(sid)
            while len(self._shown) > GHOSTS:
                self._shown.popitem(last=False)
        self.statusLabel.setText(PAUSED if self.paused else '')
        self._update_background()
        self.refitted.emit(gen)
        return True

    def _point_words(self, s, k):
        return point_words(s, k)

    def _title(self, s, i, k):
        role = self._points[i][0]
        return '%s · %s' % (role, self._point_words(s, k))

    def _begin_wait(self, text):
        self.statusLabel.setText(text)
        for p in self.panel_widgets():
            p.begin_wait(text, self._ghost)
        self.background.blank(text)                  # never an older generation's fit

    def _blank(self, text):
        self.statusLabel.setText(text)
        for p in self._panels:
            p.blank(text)
            p.set_title('', [], None)
        self.background.blank(text)

    # ---------------------------------------------------------------- the Background plot (#738 Task 9)
    def _beam_at(self, s, now, k):
        """Point ``k``'s beam energy (keV, or None): the energy scan's own, else the plan's."""
        if s.xs is not None and s.x_name.startswith('E') and k < len(s.xs):
            b = s.xs[k]
            if b is not None and np.isfinite(b):
                return float(b)
        b = getattr(now['plan'], 'beam_kev', None)
        return float(b) if b is not None and np.isfinite(b) else None

    def _panel_at(self, k, gen):
        """The panel showing point ``k`` with this generation's refit of the choice on show (its fit carried), or
        None."""
        for p in self.panel_widgets():
            r = p.result
            if p.point == k and r is not None and r.get('generation') == gen and r.get('fit') is not None and \
                    getattr(p, 'choice', None) == self._choice:
                return p
        return None

    def _update_background(self):
        """Draw the Background plot from the fits in hand for the generation now: the refit of the panel on the
        hottest point, else the series' fit there; nothing is fitted here. A series' fit or the hottest point's refit
        still in flight leaves it blank, saying so. Made again only when what it is of changes (the generation, the
        choice, the point, the fit drawn); a log tick restyles it."""
        if not self._bg_on:
            return
        bp = self.background
        if self.paused:                              # Fit lines runs: the last drawing stays, as the panels' do
            if bp.generation is not None:
                bp.restyle(self._log)
            else:
                bp.blank(PAUSED)
            return
        gen = self.generations.current
        s = self._series
        if s is None or not s.data:
            bp.blank(SELECT)
            return
        if self._job is not None:
            bp.blank(SUM_REFIT if self._job['kind'] == 'sum' else ELEMENTS_REFIT)
            return
        hot = F.hottest_of(s.kind, s.levels, s.edge_index)
        if any(pj['gen'] == gen and any(self._points[i][1] == hot for i in pj['idx'] if i < len(self._points))
               for pj in self._pjobs):
            bp.blank(REFITTING)                      # the hottest point's refit is on its way: drawn when it lands
            return
        panel = self._panel_at(hot, gen)
        refit = panel.result if panel is not None else None
        key = (gen, self._choice, hot, 'series' if refit is None else id(refit))
        if bp.generation is not None and bp.key == key:      # the hottest point's fit unchanged: nothing made again
            bp.restyle(self._log)
            return
        now = self._resolve(s)
        if now is None:
            return
        got = self._sum_cache.get(now['sum_key'])
        if got is None:
            bp.blank(F.NO_FIT_YET)
            return
        extra = []
        if self._choice == SUM:
            series_fit, spectrum, element = got[0], s.data[hot], None
            beam = self._beam_at(s, now, hot)
        else:
            inp = s.element_inputs()
            if inp is None:
                bp.blank(s.off() or NO_ELEMENT_SPECTRA)
                return
            try:
                self._resolve_elements(s, now, got)
            except Exception as e:          # noqa: BLE001 (said in the plot, as the panels say it)
                bp.blank(str(e))
                return
            series_fit = self._el_cache.get(now['el_key'])
            els = sorted(inp[0]) if inp else []
            if series_fit is None or self._choice not in els:
                bp.blank(F.NO_FIT_YET)
                return
            element, spectrum, beam = els.index(self._choice), inp[0][self._choice][hot], None
            if refit is None and not F.same_options(now['eo'], series_fit.held['options']):
                extra.append("the series' fit at this point, made before the point-level edit: put a panel on "
                             "point %d to see the edit" % (hot + 1))
        bg = F.background_of(series_fit, hot, spectrum, refit=refit, element=element, beam_kev=beam,
                             line_z=bp.line_z())
        if spectrum is None or not bg['items']:              # nothing drawn: its words alone
            bp.blank('; '.join(bg['words']))
            return
        bg['words'] = ['point %d, the hottest: %s' % (hot + 1, 'its panel\'s refit' if bg['source'] == 'refit'
                                                       else "the series' fit there")] + bg['words'] + extra
        bp.draw(spectrum, bg, self._log, gen, dict(choice=self._choice, point=hot, source=bg['source']))
        bp.key = key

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
        if attr == 'log':
            self._update_background()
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
        elif s.off():
            why = s.off()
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


# ---- the Fit check's 1 / 2 / 4 (#738 Task 7b)

CHECK_KEY = 'mca.check-panels'
CHECK_TIPS = dict(state="Fit lines' fit at this point: its chi2/dof and the line's area.")
CHECK_FIT = "Fit lines' fit at this point"
CHECK_SWITCH_TIPS = {1: 'The Fit check alone.',
                     2: "The Fit check, and Fit lines' fit at one more point.",
                     4: "The Fit check, and Fit lines' fit at three more points."}


class McaCheckPanels(QWidget):
    """The Fit check's 1 / 2 / 4 switch and its extra panels (#738 Task 7b; the owner's spec of 2026-12-17, "Fit check
    1 / 2 / 4": the same switch and panel layout as the previews, "showing the series fit (not refits) at those points").

    It holds ``host`` (the Fit check's canvas and toolbar) and, beside it (below it on a portrait screen), 1 or 3
    ``PreviewPanel``s. The Fit check stays the first panel, as it was: its spectrum box, Play and click-to-pick are the
    window's and never touch these. The others show Fit lines' stored fit of the series (``fitpreview.result_of``) at
    ``fitpreview.check_points``, each stepped with ◀ ▶ or picked from its title; nothing is refitted. With 1 panel they
    are hidden and nothing is drawn. ``switch``: the 1 / 2 / 4 buttons, for the window's row of controls. Signal
    ``panelsChanged(n)``: the user's choice, which the window keeps (a view setting, not a preset row).

    The data come from ``set_source(fn)``: ``fn()`` gives (series, spectra, fits, j, selection, why) or None (no
    spectra):
    ``series`` a ``fitpreview.Series`` (the default points and the titles), ``spectra`` the spectra as Fit lines fitted
    them (N, 3), ``fits`` its fit of each ([] before Fit lines), ``j`` the line's index in each fit, ``selection`` what
    names the spectra (the same again keeps the points the user chose), ``why`` what the panels say with no fits
    (None: "no fit yet"; ``fitpreview.FIT_STALE`` where Fit lines' fits are of other spectra). A point missing from
    a list of fits says ``fitpreview.NO_FIT_HERE``. While Fit lines runs (#743) the window hands it the fits so far
    with ``why`` ``fitpreview.NO_FIT_YET``, and ``live_fits`` redraws only the panels whose point got a fit.
    ``refresh()`` reads it again."""
    panelsChanged = pyqtSignal(int)

    def __init__(self, host, parent=None, panels=1, portrait=None):
        super().__init__(parent)
        from views.fitsetup import portrait_screen
        self.setObjectName('mcaCheckPanels')
        self.host = host
        self._n = panels if panels in PANELS else 1
        self._source = None
        self._series = None
        self._spectra = []
        self._fits = []
        self._j = None
        self._why = None
        self._selection = None
        self._points = None                 # None: not chosen yet (no data); []: none to show (one spectrum)
        self.switch = QWidget(parent)
        self.switch.setObjectName('mcaCheckPanelsSwitch')
        h = QHBoxLayout(self.switch)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.panelGroup = QButtonGroup(self)
        self.panelGroup.setExclusive(True)
        self.panelButtons = {}
        for n in PANELS:
            b = QToolButton(self.switch)
            b.setText(str(n))
            b.setCheckable(True)
            b.setObjectName('mcaCheckPanels%d' % n)
            addendumtip.tip(b, CHECK_SWITCH_TIPS[n], CHECK_KEY)
            b.clicked.connect(lambda _c=False, n=n: self.set_panels(n))
            self.panelGroup.addButton(b)
            self.panelButtons[n] = b
            h.addWidget(b)
        self.panelButtons[self._n].setChecked(True)
        self.note = QLabel(self.switch)
        self.note.setObjectName('mcaCheckPanelsNote')
        addendumtip.tip(self.note, 'Why fewer panels are shown than chosen.', CHECK_KEY)
        h.addSpacing(4)
        h.addWidget(self.note)
        from PyQt5.QtWidgets import QBoxLayout
        self.box = QBoxLayout(QBoxLayout.LeftToRight, self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(2)
        host.setParent(self)
        self.box.addWidget(host, 2)
        # in a scroll area (the review of 7b): three panels one above the other never raise the page's (and the
        # window's) minimum height; on a short screen the column scrolls
        from PyQt5.QtWidgets import QFrame, QScrollArea
        self.extras = QScrollArea(self)
        self.extras.setObjectName('mcaCheckExtras')
        self.extras.setWidgetResizable(True)
        self.extras.setFrameShape(QFrame.NoFrame)
        self.extras.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)    # its share by the stretch alone
        body = QWidget()
        body.setObjectName('mcaCheckExtrasBody')
        self.grid = QGridLayout(body)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(2)
        self.extras.setWidget(body)
        self.box.addWidget(self.extras, 1)
        self._panels = []
        for i in range(max(PANELS) - 1):
            p = PreviewPanel(i, body, prefix='mcaCheckExtra', key=CHECK_KEY, tips=CHECK_TIPS, fixed=True)
            p.canvas.setMinimumSize(120, 80)
            p.picked.connect(self._picked)
            p.stepped.connect(lambda i, s: self.jog(s, which=i))
            p.hide()
            self._panels.append(p)
        self._portrait = portrait_screen(self) if portrait is None else bool(portrait)
        self._layout()

    # ---------------------------------------------------------------- the interface
    def panels(self):
        """The count chosen: 1, 2 or 4 (the Fit check is one of them)."""
        return self._n

    def set_panels(self, n):
        """1, 2 or 4 panels, the extra ones at their default points, and ``panelsChanged``; the count already chosen
        does nothing (the points jogged stay)."""
        n = int(n)
        if n not in PANELS:
            raise ValueError('panels: one of %s' % (PANELS,))
        self.panelButtons[n].setChecked(True)
        if n == self._n:
            return
        self._n = n
        self._points = None
        self.panelsChanged.emit(n)
        self.refresh()

    def set_source(self, fn):
        self._source = fn

    def refresh(self):
        """The data again from the source (the window's Fit check state), drawn where more than 1 panel is shown."""
        if self._n == 1:
            self._layout()
            return
        got = self._source() if self._source is not None else None
        if got is None:
            self.set_series(None, [], [], None)
        else:
            self.set_series(*got)

    def set_series(self, series, spectra, fits, j, selection=None, why=None):
        """Show Fit lines' ``fits`` of ``spectra`` (see the class's docs; ``series`` None: no spectra, the panels say
        "select a scan"). The same ``selection`` again keeps the points the user chose; ``why``: what the panels say
        with no fits (None: "no fit yet")."""
        same = selection is not None and selection == self._selection
        self._selection = selection
        self._series = series
        self._spectra = [np.asarray(d, float) for d in (spectra or [])]
        self._fits = list(fits or [])
        self._j = j
        self._why = why
        if not same or not all(k < len(self._spectra) for _r, k in self._points or ()):
            self._points = None
        if self._n == 1:
            self._layout()
            return
        if series is None or not self._spectra:
            self._points = None
            self._layout()
            for p in self.panel_widgets():
                p.blank(SELECT)
                p.set_title('', [], None)
            return
        if self._points is None:            # may be []: one spectrum, the Fit check alone
            self._points = F.check_points(series.kind, series.levels, series.edge_index, panels=self._n)
        self._layout()
        self._draw(range(len(self._points)))

    def jog(self, step, which=None):
        """Move every extra panel (``which`` None) or extra panel ``which`` by ``step`` points, within the scan."""
        if not self._points or not self._spectra:
            return
        idx = range(len(self._points)) if which is None else [int(which)]
        for i in idx:
            role, k = self._points[i]
            self._points[i] = (role, jogged(k, step, len(self._spectra)))
        self._draw(idx)

    def live_fits(self, fits, changed):
        """#743: Fit lines' fits so far (None where a spectrum is not fitted yet; XeRay's, which has no model, until
        the reader's comes), redrawn only in the extra panels whose point is among ``changed``."""
        if self._n == 1 or not self._points or not self._spectra:
            return
        # overwrites _fits/_j/_why only until the next set_series, which every non-live path goes through
        self._fits = list(fits or [])
        self._j = 0
        self._why = F.NO_FIT_YET
        ks = set(changed)
        idx = [i for i, (_r, k) in enumerate(self._points) if k in ks]
        if idx:
            self._draw(idx)

    def portrait(self):
        return self._portrait

    def set_portrait(self, on):
        """The extra panels below the Fit check, side by side (``on``), or right of it, one above the other."""
        self._portrait = bool(on)
        self._layout()

    # ---------------------------------------------------------------- test hooks
    def points(self):
        return [k for _r, k in self._points or ()]

    def roles(self):
        return [r for r, _k in self._points or ()]

    def panel_widgets(self):
        """The extra panels on show: none with 1 panel; before any data, 1 or 3 blank ones; else one per point (none
        with one spectrum, fewer where the scan has fewer points than panels)."""
        if self._n == 1:
            return []
        return self._panels[:self._n - 1 if self._points is None else len(self._points)]

    # ---------------------------------------------------------------- inside
    def _layout(self):
        from PyQt5.QtWidgets import QBoxLayout
        self.box.setDirection(QBoxLayout.TopToBottom if self._portrait else QBoxLayout.LeftToRight)
        show = self.panel_widgets()
        for p in self._panels:
            self.grid.removeWidget(p)
            if p not in show:
                p.hide()
                if p.result is not None or p.title.text():      # never an old selection's fit, even hidden
                    p.blank('')
                    p.set_title('', [], None)
        for i, p in enumerate(show):
            self.grid.addWidget(p, 0 if self._portrait else i, i if self._portrait else 0)
            p.show()
        self.extras.setVisible(bool(show))
        self.note.setText(self._why_fewer())

    def _why_fewer(self):
        """'' or why fewer panels are shown than chosen: the scan has fewer spectra (the spec: the count drops)."""
        if self._n == 1 or self._points is None or len(self._points) >= self._n - 1:
            return ''
        ns = len(self._spectra)
        return 'one spectrum: the Fit check alone' if ns <= 1 else '%d spectra: %d panels' % (ns, len(self._points) + 1)

    def _draw(self, idx):
        s = self._series
        n = len(self._spectra)
        menu = [(k, point_words(s, k)) for k in range(n)]
        for i in idx:
            role, k = self._points[i]
            p = self._panels[i]
            p.point = k
            p.set_title('%s · %s' % (role, point_words(s, k)), menu, k)
            fit = self._fits[k] if k < len(self._fits) else None
            missing = self._why or (F.NO_FIT_HERE if self._fits else F.NO_FIT_YET)
            r = F.result_of(fit, self._spectra[k][:, 0], self._j, point=k, words=CHECK_FIT, missing=missing)
            p.show_fit(self._spectra[k], r, None, ghost=False)

    def _picked(self, i, k):
        if i < len(self._points or ()):
            self._points[i] = (self._points[i][0] if self._points[i][1] == k else F.FILLER, int(k))
            self._draw([i])
