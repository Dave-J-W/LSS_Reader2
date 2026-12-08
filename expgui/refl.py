"""The Reflectivity experiment of the experiment layout, made functional (#399; the owner, 2026-12-02: "turn the new
experiment layout into something functional that I can do immersive testing on ... one experiment, polished").

Four pages over one model, as the plan's Design A asks (``docs/gui/experiment_layout.md`` §2): the experiment's
settings are set once and every stage uses them.

- ``ReflModel``: the open SPEC file (``lss_core.Experiment``), the series on show, the settings, the last result
  and its join checks, the workbook in the output folder. Every reduction is ``Experiment.reflectivity``: the code
  the reader's Ref Patch and scripts use, so no number here can differ from theirs. Reductions run in a background
  thread; the window stays usable.
- ``RawPage``: the series' frames as a movie with the boxes Ref Patch sums (``reflectivity.frame_row``), the ROI and
  background counts against Qz, Monc and the absorber per point.
- ``ReducePage``: the settings, Reduce (by itself after a change), the reflectivity atlas (#449, ``expgui.atlas``:
  R or R/RF with everything that goes into it, the ROI close-up of a clicked point, a join's dialog), the join
  factors against the calibrated foils (``Experiment.join_checks``), a joins table with the selected join's
  close-up, the provenance line, Save (the workbook) and Export (``_ref.txt``, ``_rrf.txt``, the covariance
  sidecars).
- ``DynamicsPage``: a burn scan's test (``Experiment.burn``), drawn by ``lss_core.burn.plot``, with its verdict.
- ``ComparePage``: the reflectivities saved in the workbook (``comparetab.CompareTab``), new ones ticked as they come.

Reduce on arrival (the plan's §5) is another session's work: ``ReflModel.reduce_series`` is the hook its pipeline
calls; here the first reflectivity series is reduced when a file opens.
"""
import math
import os

import numpy as np
from PyQt5.QtCore import QObject, QThread, QTimer, Qt, pyqtSignal, pyqtSlot
from PyQt5.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout,
                             QFrame, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton,
                             QScrollArea, QSizePolicy, QSlider, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout,
                             QWidget)

DEFAULTS = dict(slit='21,11', bg_offset=0.5, direction='H', method='joint', qc=0.0217, qoff=0.0, norm=None,
                errors='default', low_qz_slit=False, roi_bad_pixel=False, between_scans=False, drops=None,
                factors=None)
ROI_BAD_PIXEL_FACTOR = 10           # the owner, 2026-12-02 (#395): when the pass is used, the factor is 10
ERRORS = (('default', 'budget, counting × 1.12 (default)'), ('budget', 'budget'), ('legacy', 'legacy'))
SCAN_COLOURS = ('#2f6fdf', '#d95f02', '#1b9e77', '#7570b3', '#e7298a', '#66a61e', '#e6ab02', '#a6761d')
MUTED = '#6b7280'


# ---------------------------------------------------------------- the background thread

_LIVE = set()


class Worker(QThread):
    """Runs ``fn`` in a thread; ``done`` carries its result or the exception. Kept alive in ``_LIVE`` until it
    finishes, so closing a page never destroys a running thread."""
    done = pyqtSignal(object)

    def __init__(self, fn):
        super().__init__(None)
        self.fn = fn
        _LIVE.add(self)
        self.finished.connect(lambda: _LIVE.discard(self))

    def run(self):
        try:
            self.done.emit(self.fn())
        except Exception as e:             # noqa: BLE001 (shown on the page, never raised in Qt)
            import traceback
            e.trace = traceback.format_exc()
            self.done.emit(e)


def wait_workers(timeout_ms=60000):
    """Wait for every reduction in flight (tests, closing)."""
    from PyQt5.QtWidgets import QApplication
    for w in list(_LIVE):
        w.wait(timeout_ms)
    QApplication.processEvents()


# ---------------------------------------------------------------- the model

def parse_slit(text):
    """'21,11' -> (21, 11); ValueError with a sentence otherwise."""
    try:
        h, v = [int(round(float(t))) for t in str(text).replace(' ', '').split(',')]
    except ValueError:
        raise ValueError('Slit: two whole numbers of pixels, "H,V" (e.g. 21,11)')
    if h < 3 or v < 3:
        raise ValueError('Slit: at least 3 pixels each way')
    return h, v


def reflectivity_kwargs(st):
    """``Experiment.reflectivity``'s keywords for the settings dict ``st`` (``DEFAULTS``' keys)."""
    kw = dict(slit=parse_slit(st['slit']), bg_offset=float(st['bg_offset']), direction=st['direction'],
              method=st['method'], qc=float(st['qc']), qoff=float(st['qoff']), low_qz_slit=bool(st['low_qz_slit']))
    if st.get('norm'):
        kw['norm_factor'] = float(st['norm'])
    if st['errors'] != 'default':
        kw['errors'] = st['errors']
    if st.get('roi_bad_pixel'):
        kw['roi_bad_pixel_factor'] = ROI_BAD_PIXEL_FACTOR
    if st.get('between_scans') and st['method'] == 'joint':
        kw['between_scans'] = True
    if st.get('drops'):                    # the atlas's join dialog (#449), as Ref Patch's Drop
        kw['drops'] = {int(j): [list(a) for a in acts] for j, acts in st['drops'].items()}
    if st.get('factors'):                  # a join's factor chosen in the dialog (fit alone, or the foils' ratio)
        kw['factors'] = {int(j): tuple(f) for j, f in st['factors'].items()}
    return kw


def script_line(scans, st):
    """The ``lss_core`` call that remakes the result (the recipe; the Script pane's line in the reader)."""
    kw = reflectivity_kwargs(st)
    parts = ['%s=%r' % (k, v) for k, v in kw.items()]
    return 'ref = exp.reflectivity(%r, %s)' % (list(scans), ', '.join(parts))


class ReflModel(QObject):
    """The Reflectivity experiment's state, shared by its four pages."""
    seriesChanged = pyqtSignal()          # another series on show (its frames, no result yet)
    busy = pyqtSignal(str)                # a reduction started: what
    reduced = pyqtSignal()                # a new result (or an error: ``error``)
    saved = pyqtSignal(str)               # a result saved in the workbook: its id
    burnDone = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.exp = None
        self.spec = None
        self.out_dir = None
        self.series = []                 # dicts: label, scans, kind (reflectivity and burn-ref only)
        self.scans = []                  # the series on show
        self.label = ''
        self.settings = dict(DEFAULTS)
        self.result = None
        self.checks = []
        self.atlas = None                # lss_core.atlas.Atlas of the result (#449), made with it
        self.error = None
        self.made_with = None            # (scans, settings) of the result
        self.running = False
        self.pending = False             # settings changed while reducing: once more afterwards
        self.saved_keys = {}             # (scans, settings key) -> id: never saved twice
        self.last_saved = None
        self.burn = None
        self.burn_error = None
        self.burn_scan = None
        self._frames = None
        self.auto_save = True

    # ---- the file
    def open(self, spec, out_dir=None, series=None):
        from lss_core.experiment import Experiment
        self.exp = Experiment(spec)
        self.spec = spec
        self.out_dir = out_dir or default_out_dir(spec)
        os.makedirs(self.out_dir, exist_ok=True)
        self.series = [dict(label=l, scans=list(s), kind=k) for l, s, k in (series or [])
                       if k in ('reflectivity', 'burn-ref')]
        self.result, self.checks, self.error, self.made_with = None, [], None, None
        self.burn, self.burn_error, self.burn_scan = None, None, None
        self.scans, self.label, self._frames = [], '', None
        self.saved_keys = {}
        self.seriesChanged.emit()

    def reflectivity_series(self):
        return [s for s in self.series if s['kind'] == 'reflectivity']

    def burn_series(self):
        return [s for s in self.series if s['kind'] == 'burn-ref']

    def select(self, scans, label=None):
        """Put a series on show (its frames are read on demand)."""
        self.scans = sorted(int(n) for n in scans)
        self.label = label or series_label(self.scans)
        self._frames = None
        self.settings['drops'] = self.settings['factors'] = None     # a join's choices belong to its series
        self.result, self.checks, self.error, self.made_with, self.atlas = None, [], None, None, None
        self.seriesChanged.emit()

    def frames(self):
        if self._frames is None:
            self._frames = list(self.exp.frames(self.scans)) if self.exp is not None and self.scans else []
        return self._frames

    # ---- reducing
    def settings_key(self, st=None):
        st = st or self.settings
        return tuple(sorted((k, str(v)) for k, v in st.items()))

    def current(self):
        """Whether the result on show was made from the series and settings on show."""
        return self.made_with == (tuple(self.scans), self.settings_key())

    def reduce(self):
        """Reduce the series on show with the settings, in the background (once more after a change made while
        reducing)."""
        if self.exp is None or not self.scans:
            return False
        if self.running:
            self.pending = True
            return False
        try:
            kw = reflectivity_kwargs(self.settings)
        except ValueError as e:
            self.error = e
            self.reduced.emit()
            return False
        scans, key, st = list(self.scans), self.settings_key(), dict(self.settings)
        exp = self.exp

        label = series_label(scans)

        def job():
            r = exp.reflectivity(scans, **kw)
            try:
                checks = exp.join_checks(scans, result=r)
            except Exception:                      # noqa: BLE001 (the checks are a report; the result stands)
                checks = []
            try:                                   # the atlas (#449): what it draws, gathered once per result
                from lss_core import atlas
                at = atlas.atlas(exp, r, checks=checks, label=label)
            except Exception as e:                 # noqa: BLE001 (the page says so; the result stands)
                at = e
            return r, checks, at
        self.running, self.pending = True, False
        self.busy.emit('Reducing %s (%s, %d scans)…' % (series_label(scans), st['method'], len(scans)))
        w = Worker(job)
        w.context = (scans, key, st)
        # a slot of the model, not a lambda: Qt drops the connection when the model goes (its window closed while
        # reducing), where a lambda would call into a deleted model (CI of 0bd00b81)
        w.done.connect(self._worker_done)
        self._worker = w
        w.start()
        return True

    @pyqtSlot(object)
    def _worker_done(self, out):
        w = self.sender()
        if w is not None:
            self._reduced(out, *w.context)

    def reduce_series(self, scans, label=None):
        """The hook for reduce on arrival (the plan's §5, another session's pipeline): put ``scans`` on show and
        reduce them."""
        self.select(scans, label)
        return self.reduce()

    def _reduced(self, out, scans, key, st):
        self.running = False
        if scans != list(self.scans):              # another series went on show meanwhile: drop this one
            if self.pending:
                self.reduce()
            return
        if isinstance(out, Exception):
            self.error, self.result, self.checks, self.atlas = out, None, [], None
        else:
            self.error = None
            self.result, self.checks, self.atlas = out
            self.made_with = (tuple(scans), key)
        self.reduced.emit()
        if self.result is not None and self.auto_save and not self.pending:
            try:
                self.save(auto=True, settings=st)
            except Exception as e:                 # noqa: BLE001 (said on the page)
                self.error = e
                self.reduced.emit()
        if self.pending:
            self.reduce()

    # ---- saving and exporting
    def workbook_path(self):
        from lss_core import workbook
        return workbook.path_for(self.spec, self.out_dir)

    def save(self, auto=False, note='', settings=None):
        """The result into the workbook in the output folder (R, and R/RF when made), with its recipe; a result
        already saved with the same settings is not saved again when ``auto``. Returns the id, or None."""
        from lss_core import workbook
        r = self.result
        if r is None:
            return None
        st = settings or self.settings
        key = (tuple(self.scans), self.settings_key(st))
        if auto and key in self.saved_keys:
            return self.saved_keys[key]
        if not np.any(np.isfinite(np.asarray(r.ref, float)[:, 1])):
            return None                            # nothing to keep: every R is NaN (no monitor, no counts)
        wb = workbook.Workbook(self.workbook_path())
        sett = dict(command='Reflectivity (experiment layout): %s' % provenance(self, st), qc=float(st['qc']),
                    qoff=float(st['qoff']), method=r.method,
                    joins=[dict(join=c.join, scans='%s→%s' % (c.scan_a, c.scan_b), factor=math.exp(c.delta),
                                error=c.err, flags='; '.join(c.flags)) for c in self.checks])
        recipe = script_line(self.scans, st)
        ref = np.asarray(r.ref, float)
        rid = wb.add_result('reflectivity', self.scans, data=ref, columns=['Qz', 'R', 'dR', 'dQz'][:ref.shape[1]],
                            label='R', note=note, settings=sett, recipe=recipe, origin='auto' if auto else 'user')
        if r.rrf is not None and len(r.rrf):
            d = np.asarray(r.rrf, float)
            wb.add_result('reflectivity', self.scans, data=d, columns=['Qz', 'R/RF', 'd(R/RF)', 'dQz'][:d.shape[1]],
                          label='R/RF', settings=sett, recipe=recipe, origin='auto' if auto else 'user')
        wb.save()
        self.saved_keys[key] = rid
        self.last_saved = rid
        self.saved.emit(str(rid))
        return rid

    def export(self, base, covariance=True):
        """``<base>_ref.txt``, ``_rrf.txt`` and, with ``covariance``, their ``.cov.json`` sidecars (on by
        default since 2026-12-01, #340). Returns the paths written."""
        if self.result is None:
            raise ValueError('Reduce first: there is nothing to export.')
        return self.result.save(base, covariance='sidecar' if covariance else None)

    # ---- burn tests
    def run_burn(self, scan):
        if self.exp is None:
            return False
        try:
            slit = parse_slit(self.settings['slit'])
        except ValueError as e:
            self.burn, self.burn_error = None, e
            self.burnDone.emit()
            return False
        exp, st = self.exp, dict(self.settings)
        self.burn_scan = int(scan)
        self.busy.emit('Burn test of S# %d…' % scan)
        w = Worker(lambda: exp.burn(int(scan), slit=slit, bg_offset=float(st['bg_offset']),
                                    direction=st['direction']))
        w.done.connect(self._burned)
        self._burn_worker = w
        w.start()
        return True

    def _burned(self, out):
        if isinstance(out, Exception):
            self.burn, self.burn_error = None, out
        else:
            self.burn, self.burn_error = out, None
        self.burnDone.emit()


def default_out_dir(spec):
    """The output folder when none is chosen: beside the user's other reader output, never beside the data
    (AGENTS.md rule 7): ~/.lss_reader/experiment_layout/<SPEC file name>, or under $LSS_READER_LAYOUT_OUT when
    set (the tests: each test process its own folder, #454; before, the sweep's parallel workers saved the same
    ~/.lss_reader workbook and one's os.replace took another's .tmp)."""
    root = os.environ.get('LSS_READER_LAYOUT_OUT') or os.path.join(os.path.expanduser('~'), '.lss_reader',
                                                                    'experiment_layout')
    return os.path.join(root, os.path.basename(spec))


def series_label(scans):
    scans = sorted(scans)
    if not scans:
        return ''
    return 'S# %d' % scans[0] if len(scans) == 1 else 'S# %d–%d' % (scans[0], scans[-1])


def provenance(model, st=None):
    """The one line under the result (ngui principle 5): scans, method, errors, normalisation, saved."""
    st = st or model.settings
    r = model.result
    bits = [model.label or series_label(model.scans)]
    if r is not None:
        bits.append('%s fit' % r.method if r.method == 'joint' else 'legacy patch')
    bits.append({'default': 'budget errors × 1.12', 'budget': 'budget errors', 'legacy': 'legacy errors'}[st['errors']])
    bits.append('/ Monc')
    bits.append('slit %s, bg %g° %s' % (st['slit'], float(st['bg_offset']), st['direction']))
    if st.get('roi_bad_pixel'):
        bits.append('ROI bad pixels ×%d' % ROI_BAD_PIXEL_FACTOR)
    if st.get('norm'):
        bits.append('÷ %g' % float(st['norm']))
    if model.last_saved and model.current():
        bits.append('saved %s' % model.last_saved)
    return ' · '.join(bits)


# ---------------------------------------------------------------- shared widgets

def figure_card(caption, height=200):
    """A titled card holding one matplotlib canvas: (card, figure, canvas)."""
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg, NavigationToolbar2QT
    from matplotlib.figure import Figure
    card = QFrame()
    card.setFrameShape(QFrame.StyledPanel)
    v = QVBoxLayout(card)
    v.setContentsMargins(4, 4, 4, 4)
    cap = QLabel(caption)
    cap.setWordWrap(True)
    cap.setStyleSheet('font-weight: 600;')
    v.addWidget(cap)
    fig = Figure(figsize=(4, 3), layout='constrained')
    canvas = FigureCanvasQTAgg(fig)
    canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
    canvas.setMinimumHeight(height)
    v.addWidget(canvas, 1)
    bar = NavigationToolbar2QT(canvas, card)
    bar.setIconSize(bar.iconSize() * 0.7)
    v.addWidget(bar)
    card.caption = cap
    return card, fig, canvas


def message_on(ax, text):
    ax.clear()
    ax.set_axis_off()
    ax.text(0.5, 0.5, text, ha='center', va='center', wrap=True, color=MUTED, transform=ax.transAxes)


def left_column(title, tip=''):
    """(scroll area, layout) of a page's left column, with its title."""
    left = QWidget()
    lv = QVBoxLayout(left)
    lv.setContentsMargins(0, 0, 0, 0)
    t = QLabel('<b>%s</b>' % title)
    t.setToolTip(tip)
    lv.addWidget(t)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(left)
    scroll.setMinimumWidth(290)
    scroll.setMaximumWidth(360)
    return scroll, lv


class SeriesBox(QGroupBox):
    """The Input group: the experiment's series, the one on show chosen here or by a double-click in the Data
    dock."""

    def __init__(self, model, kinds=('reflectivity',), title='Input'):
        super().__init__(title)
        self.model, self.kinds = model, kinds
        f = QFormLayout(self)
        self.combo = QComboBox()
        self.combo.setObjectName('reflSeriesComboBox_%s' % kinds[0])
        self.combo.setToolTip('The series of this experiment in the open SPEC file, as the scan identification '
                              '(lss_core.series) found them; the Data dock shows the same, routed. Choosing one puts '
                              'it on show on every Reflectivity page')
        f.addRow('Series', self.combo)
        self.scansEdit = QLineEdit()
        self.scansEdit.setObjectName('reflScansLineEdit_%s' % kinds[0])
        self.scansEdit.setPlaceholderText('or scans: 6-9, 12')
        self.scansEdit.setToolTip('Scans typed by hand ("6-9, 12"), for a series the identification missed; '
                                  'Return puts them on show')
        f.addRow('Scans', self.scansEdit)
        self.combo.activated.connect(self.chosen)
        self.scansEdit.returnPressed.connect(self.typed)
        model.seriesChanged.connect(self.refill)
        self.refill()

    def series(self):
        return [s for s in self.model.series if s['kind'] in self.kinds]

    def refill(self):
        self.combo.blockSignals(True)
        self.combo.clear()
        ss = self.series()
        if not ss:
            self.combo.addItem('none in this file' if self.model.exp is not None else 'open a SPEC file')
        for s in ss:
            self.combo.addItem('%s · %s' % (s['label'], s['kind']), s['scans'])
        if self.kinds == ('reflectivity',) and self.model.scans:
            k = self.combo.findData(self.model.scans)
            if k >= 0:
                self.combo.setCurrentIndex(k)
        self.combo.blockSignals(False)
        if self.model.scans and self.kinds == ('reflectivity',):
            self.scansEdit.setText(scans_text(self.model.scans))

    def chosen(self, k):
        scans = self.combo.itemData(k)
        if scans and self.kinds == ('reflectivity',):
            self.model.select(scans, self.combo.itemText(k).split(' · ')[0])
            self.model.reduce()

    def typed(self):
        try:
            scans = parse_scans(self.scansEdit.text())
        except ValueError:
            self.scansEdit.setStyleSheet('color: #a00000;')
            return
        self.scansEdit.setStyleSheet('')
        if scans:
            self.model.select(scans)
            self.model.reduce()


def parse_scans(text):
    """'6-9, 12' -> [6, 7, 8, 9, 12]."""
    out = []
    for part in str(text).replace(';', ',').split(','):
        part = part.strip().replace('–', '-')
        if not part:
            continue
        if '-' in part:
            a, b = [int(x) for x in part.split('-', 1)]
            out.extend(range(min(a, b), max(a, b) + 1))
        else:
            out.append(int(part))
    return sorted(set(out))


def scans_text(scans):
    scans = sorted(scans)
    if len(scans) > 2 and scans == list(range(scans[0], scans[-1] + 1)):
        return '%d-%d' % (scans[0], scans[-1])
    return ', '.join(str(s) for s in scans)


# ---------------------------------------------------------------- Reduce & fit

class ReducePage(QWidget):
    """Reflectivity › Reduce & fit."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('reflReducePage')
        self.history = None
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Reflectivity · Reduce & fit',
                                 'Configure the reduction and see it made at once; Experiment.reflectivity, the code '
                                 'of the reader\'s Ref Patch and of scripts')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        lv.addWidget(self._settings_box())
        lv.addWidget(self._actions_box())
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        g = QGridLayout(right)
        g.setContentsMargins(0, 0, 0, 0)
        from expgui.atlas import AtlasWidget
        self.atlasWidget = AtlasWidget(self, model)            # #449: in place of the R and R/RF cards
        self.figR, self.canR = self.atlasWidget.fig, self.atlasWidget.canvas
        self.atlasWidget.joinApplied.connect(self.join_applied)
        c3, self.figJ, self.canJ = figure_card('Join factors ± error, against the calibrated foils (×)')
        jc = QWidget()
        jv = QVBoxLayout(jc)
        jv.setContentsMargins(0, 0, 0, 0)
        jl = QLabel('Joins: select one for its close-up')
        jl.setStyleSheet('font-weight: 600;')
        jv.addWidget(jl)
        self.joinTable = QTableWidget(0, 6)
        self.joinTable.setObjectName('reflJoinTableWidget')
        self.joinTable.setHorizontalHeaderLabels(['join', 'scans', 'Qz overlap', 'factor', 'vs foils', 'flags'])
        self.joinTable.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.joinTable.horizontalHeader().setStretchLastSection(True)
        self.joinTable.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.joinTable.setSelectionMode(QAbstractItemView.SingleSelection)
        self.joinTable.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.joinTable.setToolTip('Every join of the patch, checked (Experiment.join_checks, the reader\'s join '
                                  'checks): the factor scan b is multiplied by and its error; against the calibrated '
                                  'foils where the absorbers differ (the step in % and its pull z); the flags (slit '
                                  'blades moved, Monc/Monp jump, a slope change, P29). Select a row for its close-up')
        self.joinTable.setMaximumHeight(150)
        jv.addWidget(self.joinTable)
        c4, self.figC, self.canC = figure_card('The selected join: scan a and scan b × its factor in the overlap',
                                               height=150)
        jv.addWidget(c4, 1)
        g.addWidget(self.atlasWidget, 0, 0, 1, 2)
        g.addWidget(c3, 1, 0)
        g.addWidget(jc, 1, 1)
        for w in (c3, jc):                                     # the atlas takes the height (#449)
            w.setMaximumHeight(340)
        g.setRowStretch(0, 4)
        g.setRowStretch(1, 1)
        self.provenanceLabel = QLabel('')
        self.provenanceLabel.setObjectName('reflProvenanceLabel')
        self.provenanceLabel.setWordWrap(True)
        self.provenanceLabel.setToolTip('Where the result on show came from (ngui principle 5): the series, the patch '
                                        'method, the error model, the normalisation, the ROI, the saved version. The '
                                        'recipe that remakes it is in the workbook (Saved sheet)')
        g.addWidget(self.provenanceLabel, 2, 0, 1, 2)
        h.addWidget(right, 1)
        self.joinTable.itemSelectionChanged.connect(self.draw_closeup)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(450)
        self.timer.timeout.connect(self.model.reduce)
        model.reduced.connect(self.show_result)
        model.seriesChanged.connect(self.show_result)
        model.busy.connect(lambda text: self.status.setText(text))
        model.saved.connect(lambda rid: self.show_result())
        self.show_result()

    # ---- the left column
    def _settings_box(self):
        box = QGroupBox('ROI and patch')
        f = QFormLayout(box)
        st = self.model.settings
        self.slitEdit = QLineEdit(st['slit'])
        self.slitEdit.setObjectName('reflSlitLineEdit')
        self.slitEdit.setToolTip('The ROI box, horizontal and vertical pixels ("H,V"), as the Reflectivity tab\'s '
                                 'Slit(H,V); the reader sums slit − 2 (PHYSICS_ISSUES P12). On the Pilatus 1M the box '
                                 'turns with the frame (#238)')
        f.addRow('Slit (H,V) px', self.slitEdit)
        self.bgSpin = QDoubleSpinBox()
        self.bgSpin.setObjectName('reflBgOffsetSpinBox')
        self.bgSpin.setRange(0.0, 5.0)
        self.bgSpin.setDecimals(3)
        self.bgSpin.setSingleStep(0.05)
        self.bgSpin.setValue(float(st['bg_offset']))
        self.bgSpin.setSuffix(' °')
        self.bgSpin.setToolTip('How far the background boxes sit from the signal box, in degrees (the Reflectivity '
                               'tab\'s BG offset)')
        f.addRow('Background offset', self.bgSpin)
        self.dirCombo = QComboBox()
        self.dirCombo.setObjectName('reflDirectionComboBox')
        self.dirCombo.addItems(['H', 'V'])
        self.dirCombo.setCurrentText(st['direction'])
        self.dirCombo.setToolTip('Where the background boxes are: H beside the signal box (left and right), V above '
                                 'and below')
        f.addRow('Background direction', self.dirCombo)
        self.methodCombo = QComboBox()
        self.methodCombo.setObjectName('reflMethodComboBox')
        self.methodCombo.addItem('joint fit (default)', 'joint')
        self.methodCombo.addItem('legacy (as before 2026-11-22)', 'legacy')
        self.methodCombo.setToolTip('How each join\'s factor is fitted: the joint fit of both scans in the overlap '
                                    '(lss_core.patching, the default since 2026-11-22, with the foil prior), or the '
                                    'legacy interpolated ratio, byte for byte the old files')
        f.addRow('Patch', self.methodCombo)
        self.qcSpin = QDoubleSpinBox()
        self.qcSpin.setObjectName('reflQcSpinBox')
        self.qcSpin.setRange(0.0, 0.2)
        self.qcSpin.setDecimals(4)
        self.qcSpin.setSingleStep(0.0005)
        self.qcSpin.setValue(float(st['qc']))
        self.qcSpin.setSuffix(' 1/Å')
        self.qcSpin.setToolTip('The critical edge used for R/RF (water: 0.0217 1/Å)')
        f.addRow('Qc', self.qcSpin)
        self.qoffSpin = QDoubleSpinBox()
        self.qoffSpin.setObjectName('reflQoffSpinBox')
        self.qoffSpin.setRange(-0.01, 0.01)
        self.qoffSpin.setDecimals(5)
        self.qoffSpin.setSingleStep(0.0001)
        self.qoffSpin.setValue(float(st['qoff']))
        self.qoffSpin.setSuffix(' 1/Å')
        self.qoffSpin.setToolTip('A Qz offset added before R/RF (the Reflectivity tab\'s Qoff)')
        f.addRow('Qoff', self.qoffSpin)
        self.normCheck = QCheckBox('divide by')
        self.normCheck.setObjectName('reflNormCheckBox')
        self.normCheck.setToolTip('Divide R by a normalisation factor (the Reflectivity tab\'s "Divide by")')
        self.normSpin = QDoubleSpinBox()
        self.normSpin.setObjectName('reflNormSpinBox')
        self.normSpin.setRange(1e-6, 1e9)
        self.normSpin.setDecimals(6)
        self.normSpin.setValue(1.0)
        self.normSpin.setEnabled(False)
        row = QHBoxLayout()
        row.addWidget(self.normCheck)
        row.addWidget(self.normSpin, 1)
        f.addRow('Normalise', row)
        self.errCombo = QComboBox()
        self.errCombo.setObjectName('reflErrorsComboBox')
        for key, text in ERRORS:
            self.errCombo.addItem(text, key)
        self.errCombo.setToolTip('The error model: the budget with its counting part × 1.12 (the default since '
                                 '2026-11-28), the budget alone, or the legacy errors')
        f.addRow('Errors', self.errCombo)
        self.lowCheck = QCheckBox('low-Qz slit (height 5 at 0.02 < Qz < 0.03)')
        self.lowCheck.setObjectName('reflLowQzCheckBox')
        self.lowCheck.setToolTip('As the Pilatus tab\'s low-Qz correction; always on for each scan\'s first frame, '
                                 'as coded (PHYSICS_ISSUES P18)')
        f.addRow(self.lowCheck)
        self.badCheck = QCheckBox('ROI bad-pixel pass (factor %d)' % ROI_BAD_PIXEL_FACTOR)
        self.badCheck.setObjectName('reflRoiBadPixelCheckBox')
        self.badCheck.setToolTip('A bad-pixel pass over the three ROI boxes before the sums; off by default, factor '
                                 '10 when used (the owner, 2026-12-02, #395; C62)')
        f.addRow(self.badCheck)
        self.betweenCheck = QCheckBox('between-scan step error (joint fit)')
        self.betweenCheck.setObjectName('reflBetweenScansCheckBox')
        self.betweenCheck.setToolTip('An extra error per join for what changes on the sample between scans (the '
                                     'measured table, DATA_NEEDS 17c); off by default. The values never change, only '
                                     'the errors')
        f.addRow(self.betweenCheck)
        for w in (self.slitEdit,):
            w.editingFinished.connect(self.changed)
        for w in (self.bgSpin, self.qcSpin, self.qoffSpin, self.normSpin):
            w.valueChanged.connect(self.changed)
        for w in (self.dirCombo, self.methodCombo, self.errCombo):
            w.currentIndexChanged.connect(self.changed)
        for w in (self.normCheck, self.lowCheck, self.badCheck, self.betweenCheck):
            w.toggled.connect(self.changed)
        self.normCheck.toggled.connect(self.normSpin.setEnabled)
        return box

    def _actions_box(self):
        box = QGroupBox('Result')
        v = QVBoxLayout(box)
        self.autoCheck = QCheckBox('Reduce as settings change')
        self.autoCheck.setObjectName('reflAutoReduceCheckBox')
        self.autoCheck.setChecked(True)
        self.autoCheck.setToolTip('Remake the result by itself 0.45 s after a setting changes (in the background)')
        v.addWidget(self.autoCheck)
        row = QHBoxLayout()
        self.reduceButton = QPushButton('Reduce')
        self.reduceButton.setObjectName('reflReducePushButton')
        self.reduceButton.setToolTip('Reduce the series on show now (Experiment.reflectivity: every frame summed as '
                                     'Ref Patch sums it, the scans patched)')
        self.reduceButton.clicked.connect(self.model.reduce)
        self.saveButton = QPushButton('Save')
        self.saveButton.setObjectName('reflSavePushButton')
        self.saveButton.setToolTip('Save the result in this SPEC file\'s workbook in the output folder, as a new '
                                   'version (each result is also saved by itself when made; a Save adds a version '
                                   'you chose)')
        self.saveButton.clicked.connect(lambda: self.model.save(auto=False))
        self.exportButton = QPushButton('Export…')
        self.exportButton.setObjectName('reflExportPushButton')
        self.exportButton.setToolTip('Write <name>_ref.txt and <name>_rrf.txt, and the covariance sidecars '
                                     '<name>_ref.cov.json / _rrf.cov.json (on by default, #340), for XModFit')
        self.exportButton.clicked.connect(self.export)
        for b in (self.reduceButton, self.saveButton, self.exportButton):
            row.addWidget(b)
        v.addLayout(row)
        self.status = QLabel('')
        self.status.setObjectName('reflStatusLabel')
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(self.status)
        return box

    def read_settings(self):
        st = self.model.settings
        st['slit'] = self.slitEdit.text().strip()
        st['bg_offset'] = self.bgSpin.value()
        st['direction'] = self.dirCombo.currentText()
        st['method'] = self.methodCombo.currentData()
        st['qc'] = self.qcSpin.value()
        st['qoff'] = self.qoffSpin.value()
        st['norm'] = self.normSpin.value() if self.normCheck.isChecked() else None
        st['errors'] = self.errCombo.currentData()
        st['low_qz_slit'] = self.lowCheck.isChecked()
        st['roi_bad_pixel'] = self.badCheck.isChecked()
        st['between_scans'] = self.betweenCheck.isChecked()

    def changed(self, *_a):
        self.read_settings()
        self.show_result()
        if self.autoCheck.isChecked() and self.model.scans:
            self.timer.start()

    def export(self):
        if self.model.result is None:
            self.status.setText('Reduce first: there is nothing to export.')
            return
        start = os.path.join(self.model.out_dir or '', '%s_S%s' % (os.path.basename(self.model.spec or 'run'),
                                                                   scans_text(self.model.scans).replace(', ', '_')))
        name, _ = QFileDialog.getSaveFileName(self, 'Export reflectivity (the name gets _ref.txt, _rrf.txt)', start)
        if not name:
            return
        for end in ('_ref.txt', '_rrf.txt'):
            if name.endswith(end):
                name = name[:-len(end)]
        try:
            paths = self.model.export(name)
        except Exception as e:                     # noqa: BLE001 (said)
            self.status.setText('Not exported: %s' % e)
            return
        self.status.setText('Exported: %s' % ', '.join(os.path.basename(p) for p in paths))

    # ---- the figures
    def show_result(self, *_a):
        m = self.model
        r = m.result
        self.provenanceLabel.setText('<span style="color:%s">provenance: %s%s</span>' % (
            MUTED, provenance(m), '' if r is None or m.current() else ' · <b>settings changed since</b>'))
        if m.error is not None:
            self.status.setText('<span style="color:#a00000">Not reduced: %s</span>' % m.error)
            self.status.setToolTip(getattr(m.error, 'trace', str(m.error)))
        elif r is not None:
            self.status.setText('%s: %d points from %d scans; %d join%s%s.' % (
                m.label, len(r.ref), len(r.order), max(len(r.order) - 1, 0), '' if len(r.order) == 2 else 's',
                ', saved %s' % m.last_saved if m.last_saved and m.current() else ''))
        elif not m.scans:
            self.status.setText('Choose a series (Input, or double-click one in the Data dock).')
        for b in (self.saveButton, self.exportButton):
            b.setEnabled(r is not None)
        self.reduceButton.setEnabled(bool(m.scans))
        self.draw_curves()
        self.fill_joins()
        self.draw_joins()
        self.draw_closeup()

    def draw_curves(self):
        """The atlas (#449) of the result on show, or why there is none."""
        m, r = self.model, self.model.result
        w = self.atlasWidget
        if r is None:
            w.show_message('Reducing…' if m.running else ('No result: %s' % m.error if m.error else
                                                          'Choose a series: it is reduced at once'))
            return
        if isinstance(m.atlas, Exception) or m.atlas is None:
            w.show_message('The atlas could not be made: %s' % m.atlas)
            return
        if w.atlas is not m.atlas:
            w.set_atlas(m.atlas)

    def join_applied(self, j, drops, factor, restore):
        """The join dialog's Apply (#449): the drops and the factor into the settings, reduced again."""
        st = self.model.settings
        d = {int(k): [list(a) for a in v] for k, v in (st.get('drops') or {}).items()}
        f = {int(k): tuple(v) for k, v in (st.get('factors') or {}).items()}
        if restore:
            d.pop(j, None)
        if drops:
            d.setdefault(j, []).append(list(drops))
        if factor is not None:
            f[j] = tuple(factor)
        elif not restore:
            f.pop(j, None)
        st['drops'], st['factors'] = d or None, f or None
        self.show_result()
        self.model.reduce()

    def fill_joins(self):
        t = self.joinTable
        t.blockSignals(True)
        t.setRowCount(0)
        for c in self.model.checks:
            r = t.rowCount()
            t.insertRow(r)
            vs = '' if c.step is None else '%+.1f %% (z %+.1f)' % (100 * c.step, c.z)
            cells = [str(c.join), '%s→%s' % (c.scan_a, c.scan_b), '%.3f–%.3f' % (c.q_lo, c.q_hi),
                     '%.4f ± %.2f %%' % (math.exp(c.delta), 100 * c.err), vs, '; '.join(c.flags) or 'ok']
            for k, text in enumerate(cells):
                it = QTableWidgetItem(text)
                if k == 5 and c.flags:
                    it.setForeground(Qt.darkYellow)
                it.setToolTip(c.summary())
                t.setItem(r, k, it)
        t.blockSignals(False)
        if t.rowCount():
            t.selectRow(0)

    def draw_joins(self):
        fig = self.figJ
        fig.clf()
        ax = fig.add_subplot(111)
        cs = self.model.checks
        if not cs:
            message_on(ax, 'No joins yet' if self.model.result is None else 'One scan: no join')
            self.canJ.draw_idle()
            return
        j = [c.join for c in cs]
        ax.errorbar(j, [math.exp(c.delta) for c in cs], [math.exp(c.delta) * c.err for c in cs], fmt='o',
                    color='#2f6fdf', label='fitted')
        kn = [(c.join, math.exp(c.known), math.exp(c.known) * (c.known_err or 0)) for c in cs
              if c.known is not None and c.truth == 'foils']
        if kn:
            ax.errorbar([k[0] for k in kn], [k[1] for k in kn], [k[2] for k in kn], fmt='x', ms=8, color='#d95f02',
                        label='calibrated foils')
        same = [c.join for c in cs if c.truth == 'same absorber']
        if same:
            ax.plot(same, [1.0] * len(same), '+', ms=9, color='#1b9e77', label='same absorber: 1')
        ax.set_xticks(j)
        ax.set_xlabel('join')
        ax.set_ylabel('factor (scan b ×)')
        ax.set_yscale('log')
        ax.legend(fontsize=7, frameon=False)
        self.canJ.draw_idle()

    def draw_closeup(self):
        fig = self.figC
        fig.clf()
        ax = fig.add_subplot(111)
        r, cs = self.model.result, self.model.checks
        rows = self.joinTable.selectionModel().selectedRows() if self.joinTable.selectionModel() else []
        if r is None or not cs:
            message_on(ax, 'Select a join')
            self.canC.draw_idle()
            return
        c = cs[rows[0].row() if rows else 0]
        a = np.asarray(r.per_scan[c.scan_a], float)
        b = np.asarray(r.per_scan[c.scan_b], float)
        lo, hi = c.q_lo, c.q_hi
        pad = 0.6 * (hi - lo) + 1e-4
        f = math.exp(c.delta)
        for d, scale, colour, name in ((a, 1.0, '#2f6fdf', 'S# %s' % c.scan_a),
                                       (b, f, '#d95f02', 'S# %s × %.4f' % (c.scan_b, f))):
            s = (d[:, 0] >= lo - pad) & (d[:, 0] <= hi + pad)
            ax.errorbar(d[s, 0], d[s, 1] * scale, d[s, 2] * scale, fmt='o', ms=3, lw=0.8, color=colour, label=name)
        ax.axvspan(lo, hi, color='#dddddd', alpha=0.5, lw=0)
        ax.set_yscale('log')
        ax.set_xlabel('Qz (1/Å)')
        ax.set_ylabel('R (each scan, unpatched)')
        ax.set_title('join %d%s' % (c.join, ': ' + '; '.join(c.flags) if c.flags else ''), fontsize=8)
        ax.legend(fontsize=7, frameon=False)
        self.canC.draw_idle()


# ---------------------------------------------------------------- Raw data

class RawPage(QWidget):
    """Reflectivity › Raw data: the frames as Ref Patch sums them."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('reflRawPage')
        self.history = None
        self.det = None
        self._drawn_key = None           # _key() of the last frame drawn: the view is set when it changes
        self._frames = {}                # path -> (image, error, pixel tiers), read once per series, oldest first
        self._frames_for = None          # (the model's experiment, its scans, the PILATUS3 reading) the frames belong to
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Reflectivity · Raw data', 'What was measured, before any patch: each frame with the '
                                 'boxes Ref Patch sums, and the counts in them')
        lv.addWidget(SeriesBox(model))
        box = QGroupBox('Frames')
        f = QFormLayout(box)
        self.logCheck = QCheckBox('log scale')
        self.logCheck.setObjectName('reflRawLogCheckBox')
        self.logCheck.setChecked(True)
        self.logCheck.setToolTip('Counts on a log scale (negative and masked pixels shown as the lowest colour)')
        f.addRow(self.logCheck)
        self.zoomCheck = QCheckBox('zoom on the ROI')
        self.zoomCheck.setObjectName('reflRawZoomCheckBox')
        self.zoomCheck.setChecked(True)
        self.zoomCheck.setToolTip('Show the region around the boxes; untick for the whole frame. A zoom made with the '
                                  'toolbar is kept while the frames play')
        f.addRow(self.zoomCheck)
        self.fpsCombo = QComboBox()
        self.fpsCombo.setObjectName('reflRawFpsComboBox')
        self.fpsCombo.addItems(['2 fps', '5 fps', '10 fps'])
        self.fpsCombo.setToolTip('Frames per second of Play')
        f.addRow('Play', self.fpsCombo)
        self.info = QLabel('')
        self.info.setObjectName('reflRawInfoLabel')
        self.info.setWordWrap(True)
        self.info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        f.addRow(self.info)
        lv.addWidget(box)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QSplitter(Qt.Vertical)
        top = QWidget()
        tv = QVBoxLayout(top)
        tv.setContentsMargins(0, 0, 0, 0)
        # the frame on an image panel (#465 plan 2: the wheel zooms, a drag pans); the card is built by hand
        from views.image import ImagePanel
        c1 = QFrame()
        c1.setFrameShape(QFrame.StyledPanel)
        cv = QVBoxLayout(c1)
        cv.setContentsMargins(4, 4, 4, 4)
        cap = QLabel('The frame: the ROI (white) and its two background boxes (cyan), where Ref Patch sums them')
        cap.setWordWrap(True)
        cap.setStyleSheet('font-weight: 600;')
        cv.addWidget(cap)
        self.panel = ImagePanel(c1)
        self.panel.setObjectName('reflRawFramePanel')
        self.panel.setMinimumHeight(260)
        self.panel.setToolTip('The frame in counts per Monc (counts when the monitor is not positive), row 0 at the '
                              'bottom, with the boxes Ref Patch sums. The wheel zooms and a drag pans; the zoom is '
                              'kept while the frames play')
        cv.addWidget(self.panel, 1)
        tv.addWidget(c1, 1)
        bar = QHBoxLayout()
        self.prevButton = QPushButton('◀')
        self.prevButton.setObjectName('reflRawPrevPushButton')
        self.playButton = QPushButton('Play')
        self.playButton.setObjectName('reflRawPlayPushButton')
        self.playButton.setCheckable(True)
        self.nextButton = QPushButton('▶')
        self.nextButton.setObjectName('reflRawNextPushButton')
        for b, tip in ((self.prevButton, 'The frame before (left arrow)'),
                       (self.playButton, 'Play the frames as a movie, the zoom and scale kept'),
                       (self.nextButton, 'The next frame (right arrow)')):
            b.setToolTip(tip)
            bar.addWidget(b)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setObjectName('reflRawFrameSlider')
        self.slider.setToolTip('The frame on show, in the order of the scans and their points')
        bar.addWidget(self.slider, 1)
        self.frameLabel = QLabel('')
        bar.addWidget(self.frameLabel)
        tv.addLayout(bar)
        right.addWidget(top)
        bottom = QWidget()
        bl = QHBoxLayout(bottom)
        bl.setContentsMargins(0, 0, 0, 0)
        c2, self.figN, self.canN = figure_card('ROI (●) and background (○) counts per Monc against Qz, by scan')
        c3, self.figM, self.canM = figure_card('Monc and absorber per point')
        bl.addWidget(c2)
        bl.addWidget(c3)
        right.addWidget(bottom)
        right.setSizes([560, 300])
        h.addWidget(right, 1)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)
        self.prevButton.clicked.connect(lambda: self.slider.setValue(self.slider.value() - 1))
        self.nextButton.clicked.connect(lambda: self.slider.setValue(self.slider.value() + 1))
        self.playButton.toggled.connect(self.play)
        self.slider.valueChanged.connect(self.draw_frame)
        self.logCheck.toggled.connect(lambda *_: self.draw_frame())
        self.zoomCheck.toggled.connect(lambda *_: self.draw_frame())      # a new key: the zoom view, or the whole frame
        model.seriesChanged.connect(self.refresh)
        model.reduced.connect(self.draw_counts)
        self.shown_once = False
        self.refresh()

    def showEvent(self, ev):
        super().showEvent(ev)
        if not self.shown_once:
            self.shown_once = True
            self.refresh()

    def reading_changed(self):
        """The PILATUS3 reading preference changed (``images.FLAT_FIELD_EXACT``): the frame on the screen is read
        again and drawn at once, at the same zoom (the main window's setPreference calls this). Nothing before the
        page is first shown."""
        if self.shown_once:
            self.draw_frame()

    def refresh(self, *_a):
        self._drawn_key = None           # the next frame is shown with the zoom box's view, or whole
        if not self.isVisible() and not self.shown_once:
            return
        frames = self.model.frames()
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(len(frames) - 1, 0))
        self.slider.setValue(0)
        self.slider.blockSignals(False)
        self.draw_frame()
        self.draw_counts()
        self.draw_monitors()

    def play(self, on):
        self.playButton.setText('Pause' if on else 'Play')
        if on:
            self.timer.setInterval(int(1000 / int(self.fpsCombo.currentText().split()[0])))
            self.timer.start()
        else:
            self.timer.stop()

    def step(self):
        n = self.slider.maximum()
        self.slider.setValue(0 if self.slider.value() >= n else self.slider.value() + 1)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Left:
            self.slider.setValue(self.slider.value() - 1)
        elif e.key() == Qt.Key_Right:
            self.slider.setValue(self.slider.value() + 1)
        elif e.key() == Qt.Key_Space:
            self.playButton.toggle()
        else:
            super().keyPressEvent(e)

    def boxes(self, k, f, image, error):
        """The boxes Ref Patch sums on frame ``k`` of the series (``reflectivity.frame_row``; on the 1M the spot the
        result found there, the box turned with the frame)."""
        from lss_core import display, reflectivity as refl
        st = self.model.settings
        slit = parse_slit(st['slit'])
        frames = self.model.frames()
        first = next(i for i, g in enumerate(frames) if g.scan == f.scan) == k
        r = self.model.result
        sp = self.model.exp.scans[f.scan].parameters
        direction = st['direction']
        if sp.get('DetectorModel') == 'Pilatus 1M':
            spot = r.spots.get((f.scan, f.index)) if r is not None else None
            if spot is None:
                return None, 'Pilatus 1M: reduce first to see where its spot was found'
            slit = (slit[1], slit[0])
            direction = 'V' if direction == 'H' else 'H'
            s = slit[0] if direction == 'H' else slit[1]
            bg = float(st['bg_offset']) * f.distance * math.pi / 180 / refl.PIXEL_MM / s
            use = ([5, slit[1]] if (first or st['low_qz_slit']) and 0.02 < f.qz < 0.03 else list(slit))
            return display.roi_boxes(use, spot[:2], bg, direction), ('spot found' if spot[2] else 'spot not found: '
                                                                     'at the prediction')
        _, info = refl.frame_row(self.det, image, error, f.monitor, f.beam_xy, f.qz, slit, float(st['bg_offset']),
                                 direction, f.distance, low_qz_slit=first or bool(st['low_qz_slit']))
        moved = info['offset']
        return (display.roi_boxes(info['slit'], info['centre'], info['bg'], direction),
                'centre %d, %d (%+d, %+d px from the beam pixel)' % (info['centre'][0], info['centre'][1],
                                                                     moved[0], moved[1]))

    FRAMES_KEPT = 256                  # frames held in memory at most (oldest dropped first)
    FRAMES_BYTES = 400e6               # and at most this many bytes (a 1M frame and its error take 16 MB; the
                                       # window beside it holds ~110 MB)

    def _frame_data(self, f):
        """(image, error) of frame ``f`` as floats, read from disk once per series and kept (``self._frames``).
        Read again after the PILATUS3 reading preference changes ("as camserver stored", which is
        ``images.FLAT_FIELD_EXACT``): the values, their errors and the pixels' tiers depend on it."""
        from lss_core import images
        key = (self.model.exp, tuple(self.model.scans), bool(images.FLAT_FIELD_EXACT))
        if self._frames_for is None or self._frames_for[0] is not key[0] or self._frames_for[1:] != key[1:]:
            self._frames, self._frames_for = {}, key           # another series, SPEC file or reading: nothing kept
        if self.det is None:
            from TwoDDetector import TwoDDetector
            self.det = TwoDDetector('Pilatus')
        hit = self._frames.get(f.path)
        if hit is None:
            if self.det.openFile(f.path) == -1:              # not read: nothing kept, said by draw_frame
                raise IOError('%s could not be opened' % os.path.basename(f.path))
            hit = (np.array(self.det.imageData, float), np.array(self.det.errorData, float),
                   getattr(self.det, 'pixelTiers', None))
            self._frames[f.path] = hit
            while len(self._frames) > self.FRAMES_KEPT or (
                    len(self._frames) > 1 and sum(v[0].nbytes + v[1].nbytes for v in self._frames.values())
                    > self.FRAMES_BYTES):
                self._frames.pop(next(iter(self._frames)))
        else:
            self.det.pixelTiers = hit[2]         # the boxes (frame_row) read the detector's tiers of this frame
        return hit[0], hit[1]

    def draw_frame(self, *_a):
        from lss_core import display
        panel = self.panel
        frames = self.model.frames()
        if not frames:
            panel.clear('Choose a series: its frames play here' if self.model.exp is not None else
                        'Open a SPEC file (File › Open)')
            self._drawn_key = None
            self.frameLabel.setText('')
            return
        k = min(self.slider.value(), len(frames) - 1)
        f = frames[k]
        try:
            image, error = self._frame_data(f)
        except Exception as e:                     # noqa: BLE001 (a frame that cannot be read is said)
            panel.clear('Frame not read: %s' % e)
            self._drawn_key = None
            return
        per = f.monitor is not None and f.monitor > 0
        shown = image / f.monitor if per else image
        log = self.logCheck.isChecked()
        try:
            vmin, vmax = display.robust_limits([shown], log)
            ok = bool(np.isfinite(shown).any() and np.isfinite(vmin) and np.isfinite(vmax))
        except Exception:                          # noqa: BLE001 (nothing to scale)
            ok = False
        if not ok:
            panel.clear('No counts on this frame')
            self._drawn_key = None
            return
        vmin, vmax = display.safe_limits(vmin, vmax, log)
        panel.set_scale(log, vmin, vmax, unit='counts / Monc' if per else 'counts', redraw=False)   # set_frame draws
        rows, cols = shown.shape
        panel.set_frame(0, shown, (-0.5, cols - 0.5, -0.5, rows - 0.5), '%d / %d' % (k + 1, len(frames)))
        panel.set_labels('column (px)', 'row (px)')
        try:
            boxes, note = self.boxes(k, f, image, error)    # from the raw frame, never the per-Monc copy
        except Exception as e:                     # noqa: BLE001
            boxes, note = None, 'boxes not drawn: %s' % e
        specs, centre = [], None
        for i, (name, (r0, r1, c0, c1)) in enumerate(boxes or []):
            specs.append(dict(rect=(c0 - 0.5, r0 - 0.5, c1 - c0, r1 - r0), role='signal' if i == 0 else 'bg',
                              dashed=False))
            if i == 0:
                centre = ((c0 + c1) / 2.0, (r0 + r1) / 2.0)
        panel.set_overlays(0, boxes=specs)
        key = self._key()
        if key != self._drawn_key:                 # a new series or the zoom box changed: the view; else the user's
            if self.zoomCheck.isChecked() and centre is not None:
                span = max(60, int(3 * max(parse_slit(self.model.settings['slit']))))
                panel.set_view_range(((centre[0] - span, centre[0] + span),
                                      (centre[1] - 0.6 * span, centre[1] + 0.6 * span)))
            else:
                panel.fit_all()
        self._drawn_key = key
        self.frameLabel.setText('%d / %d' % (k + 1, len(frames)))
        self.info.setText('S# %d point %d · Qz %.4f 1/Å · Monc %.4g · absorber %s<br>%s' % (
            f.scan, f.index, f.qz, f.monitor, f.absorber, note))

    def _key(self):
        return (tuple(self.model.scans), self.zoomCheck.isChecked())

    def draw_counts(self, *_a):
        fig = self.figN
        fig.clf()
        ax = fig.add_subplot(111)
        r = self.model.result
        if r is None:
            message_on(ax, 'Reducing…' if self.model.running else 'The counts appear when the series is reduced')
            self.canN.draw_idle()
            return
        for k, n in enumerate(r.order):
            d = np.asarray(r.per_scan[n], float)
            c = SCAN_COLOURS[k % 8]
            ax.plot(d[:, 0], d[:, 3], 'o', ms=3, color=c, label='S# %s' % n)
            ax.plot(d[:, 0], 0.5 * (d[:, 5] + d[:, 6]), 'o', ms=3, mfc='none', color=c)
        ax.set_yscale('log')
        ax.set_xlabel('Qz (1/Å)')
        ax.set_ylabel('counts / Monc')
        ax.legend(fontsize=7, frameon=False, ncol=2)
        self.canN.draw_idle()

    def draw_monitors(self):
        fig = self.figM
        fig.clf()
        frames = self.model.frames()
        if not frames:
            message_on(fig.add_subplot(111), 'No frames')
            self.canM.draw_idle()
            return
        ax = fig.add_subplot(111)
        x = np.arange(len(frames))
        ax.plot(x, [f.monitor for f in frames], '.-', color='#333333', lw=0.8, label='Monc')
        ax.set_yscale('log')
        ax.set_xlabel('point (in order)')
        ax.set_ylabel('Monc')
        ax2 = ax.twinx()
        ax2.step(x, [f.absorber if f.absorber is not None else np.nan for f in frames], where='mid',
                 color='#d95f02', lw=1, label='absorber')
        ax2.set_ylabel('absorber', color='#d95f02')
        self.canM.draw_idle()


# ---------------------------------------------------------------- Dynamics & burn

class DynamicsPage(QWidget):
    """Reflectivity › Dynamics & burn: a burn scan's test, with the ROI of the experiment's settings."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('reflDynamicsPage')
        self.history = None
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Reflectivity · Dynamics & burn', 'How the reflected intensity changes with time '
                                 'on a burn scan (Experiment.burn, the Burn test tab\'s code)')
        box = QGroupBox('Input')
        f = QFormLayout(box)
        self.combo = QComboBox()
        self.combo.setObjectName('reflBurnComboBox')
        self.combo.setToolTip('The burn scans of the open file routed to Reflectivity (Det_Th below 2°); the ROI is '
                              'the experiment\'s (Reduce & fit\'s slit and background)')
        f.addRow('Burn scan', self.combo)
        self.runButton = QPushButton('Burn test')
        self.runButton.setObjectName('reflBurnPushButton')
        self.runButton.setToolTip('Each frame\'s reflected intensity per Monc against time, the trend models '
                                  'compared by AICc, the time to a 5 % change')
        self.runButton.clicked.connect(self.run)
        f.addRow(self.runButton)
        lv.addWidget(box)
        self.verdict = QLabel('')
        self.verdict.setObjectName('reflBurnVerdictLabel')
        self.verdict.setWordWrap(True)
        self.verdict.setStyleSheet('background:#fff4e5; border:1px solid #f0b46a; padding:6px;')
        self.verdict.setToolTip('The verdict card (ngui\'s burn page): stable or changing, and the confident time to '
                                'a 5 % change')
        self.verdict.hide()
        lv.addWidget(self.verdict)
        lv.addStretch(1)
        h.addWidget(scroll)
        c, self.fig, self.can = figure_card('Reflected intensity against time, every model fitted (the best thick), '
                                            'the 5 % time dotted', height=320)
        h.addWidget(c, 1)
        model.seriesChanged.connect(self.refill)
        model.burnDone.connect(self.show_burn)
        self.refill()
        self.show_burn()

    def refill(self):
        self.combo.clear()
        for s in self.model.burn_series():
            for n in s['scans']:
                self.combo.addItem('S# %d' % n, n)
        self.runButton.setEnabled(self.combo.count() > 0)
        if not self.combo.count():
            self.combo.addItem('no reflectivity burn scan in this file')

    def run(self):
        n = self.combo.currentData()
        if n is not None:
            self.model.run_burn(n)
            self.show_burn(running=True)

    def show_burn(self, running=False):
        from lss_core import burn as burnmod
        m = self.model
        self.fig.clf()
        if running:
            message_on(self.fig.add_subplot(111), 'Burn test of S# %s…' % m.burn_scan)
        elif m.burn_error is not None:
            message_on(self.fig.add_subplot(111), 'No burn test: %s' % m.burn_error)
        elif m.burn is None:
            message_on(self.fig.add_subplot(111), 'Choose a burn scan and press Burn test')
        else:
            try:
                burnmod.plot(m.burn, self.fig, title='S# %d' % m.burn_scan, fontsize=8)
            except Exception as e:                 # noqa: BLE001
                self.fig.clf()
                message_on(self.fig.add_subplot(111), 'Not drawn: %s' % e)
            t, q = m.burn.safe_time()
            v = {k: w for k, w in burnmod.verdicts(m.burn.trends).items() if w != 'best '}
            head = ', '.join('%s %s' % (burnmod.LABELS.get(k, k), w) for k, w in v.items())
            limit = ('no limit: no trend fitted' if math.isinf(t) and not m.burn.limit_judged()
                     else 'no 5 %% change within the scan (%.3g %s)' % (m.burn.span(), m.burn.x_unit())
                     if math.isinf(t) else '5 %% change of the %s in ≥ %.3g %s' % (q, t, m.burn.x_unit()))
            self.verdict.setText('<b>S# %d: %s</b><br>%s' % (m.burn_scan, head, limit))
            try:
                self.verdict.setToolTip(burnmod.summary_text(m.burn))
            except Exception:                  # noqa: BLE001 (#400: no model fitted)
                self.verdict.setToolTip('')
            self.verdict.show()
        self.can.draw_idle()


# ---------------------------------------------------------------- Compare

class ComparePage(QWidget):
    """Reflectivity › Compare: the reflectivities saved in the workbook, new ones ticked as they come."""

    def __init__(self, model):
        super().__init__()
        import comparetab
        self.model = model
        self.setObjectName('reflComparePage')
        self.history = None
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 6, 6, 6)
        t = QLabel('<b>Reflectivity · Compare</b> — every reflectivity saved in this SPEC file\'s workbook (made here '
                   'or in the reader), newest ticked as it arrives')
        t.setWordWrap(True)
        v.addWidget(t)
        self.tab = comparetab.CompareTab(self)
        self.tab.rrfChanged = self.refresh
        self.atlasCheck = QCheckBox('Atlas view')
        self.atlasCheck.setObjectName('reflCompareAtlasCheckBox')
        self.atlasCheck.setChecked(True)
        self.atlasCheck.setToolTip('Draw the ticked curves as the reflectivity atlas\'s comparison view (#449, '
                                   'atlasplot.COMPARE): one colour and marker per dataset, a ±1σ band, the ratio to '
                                   'the first with its propagated 1σ band (when "Ratio to the first" is ticked); the '
                                   'clutter of the detail view off. Untick for the plain overlay')
        self.tab.layout().itemAt(0).layout().insertWidget(3, self.atlasCheck)
        self._plain_draw = self.tab.draw
        self.tab.draw = self.draw                     # the tab's own signals call it (relist, ticks, ratio)
        self.atlasCheck.toggled.connect(lambda *_: self.draw())
        v.addWidget(self.tab, 1)
        model.saved.connect(lambda *_: self.refresh())
        model.seriesChanged.connect(self.refresh)
        self.refresh()

    def refresh(self):
        from lss_core import compare, workbook
        m = self.model
        if m.spec is None:
            self.tab.show_entries([], 'Open a SPEC file: its saved reflectivities are compared here.')
            return
        path = m.workbook_path()
        if not os.path.exists(path):
            self.tab.show_entries([], 'Nothing saved yet: each reduction is saved by itself as it is made.')
            return
        try:
            items = compare.entries(workbook.Workbook(path), label=self.tab.label())
        except Exception as e:                     # noqa: BLE001
            self.tab.show_entries([], 'The workbook could not be read: %s' % e)
            return
        self.tab.show_entries(items, '%d saved %s curve%s in %s' % (len(items), self.tab.label(),
                                                                    '' if len(items) == 1 else 's',
                                                                    os.path.basename(path)))

    def draw(self):
        """The ticked curves: the atlas's comparison view (#449) when "Atlas view" is ticked, else the plain
        overlay of the reader's Compare tab."""
        if not self.atlasCheck.isChecked():
            return self._plain_draw()
        import atlasplot
        from lss_core import atlas
        tab = self.tab
        shown = [e for e in tab.shown() if e.data is not None and e.data.ndim == 2 and len(e.data)
                 and e.data.shape[1] >= 2]
        fig = tab.plotWidget.canvas.fig
        if not shown:
            return self._plain_draw()                 # its sentence: tick curves, or nothing saved yet
        curves = []
        for e in shown:
            d = np.asarray(e.data, float)
            sig = d[:, 2] if d.shape[1] > 2 else np.zeros(len(d))
            curves.append(atlas.from_curve(d[:, 0], d[:, 1], sig, label=e.title()))
        style = atlasplot.COMPARE.but(ratio=tab.ratioCheckBox.isChecked())
        atlasplot.draw(fig, curves, style)
        fig.axes[0].set_ylabel(tab.label())
        tab.axes = list(fig.axes)
        tab.plotWidget.canvas.ax = fig.axes[0]
        tab.plotWidget.canvas.draw()


PAGES = {'raw': RawPage, 'reduce': ReducePage, 'dynamics': DynamicsPage, 'compare': ComparePage}
