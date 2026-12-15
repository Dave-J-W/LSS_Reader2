"""What every experiment of the experiment layout shares (#399): the background thread, the model's life cycle
(open a SPEC file, put a series on show, reduce it in a thread, keep the result, save it), the Input group and the
small widgets of a page.

An experiment is a subclass of ``ExperimentModel`` that says which routed series it keeps (``KINDS``), what its
settings are (``DEFAULTS``), how settings are checked (``check``), and which ``lss_core`` call makes its result
(``job``). No number is computed here: ``job`` hands the series to the core, in a ``Worker`` thread, and the page
draws what comes back. Reflectivity (``expgui/refl.py``) was the first; its model is ``ReflModel``.
"""
import dataclasses
import os

import numpy as np
from PyQt5.QtCore import QObject, QThread, Qt, pyqtSignal, pyqtSlot
from PyQt5.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFormLayout, QFrame, QGroupBox, QHBoxLayout,
                             QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QScrollArea, QSizePolicy,
                             QVBoxLayout, QWidget)

MUTED = '#6b7280'
SAVE_STALE_TIP = 'The result on show was made with other settings; it saves once it is reduced again'
COMMAND_SHOWN = 40                  # characters of a scan's command on a selector row (the whole in its tooltip)
STOPPING = 'Stopping…'              # a page's Stop pressed, the run not landed yet (M4 of part 2's final review)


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


# ---------------------------------------------------------------- scans, labels, the output folder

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


def series_label(scans):
    """'S# 6–9' for consecutive scans, else 'S# ' + ``scans_text`` ('S# 2, 7'): never a range over scans not in
    the series."""
    scans = sorted(scans)
    if not scans:
        return ''
    if len(scans) == 1:
        return 'S# %d' % scans[0]
    if scans == list(range(scans[0], scans[-1] + 1)):
        return 'S# %d–%d' % (scans[0], scans[-1])
    return 'S# %s' % scans_text(scans)


def export_stem(name, endings=()):
    """The stem an Export adds its own endings to: a typed or proposed name given with one of ``endings`` or '.txt' loses it,
    so that 'run_gisaxs.txt' does not become 'run_gisaxs.txt_gisaxs.txt' (as MainWindow.exportStem does for the window).
    The first ending that fits is taken off, so list the longer ones first."""
    name = str(name)
    for end in tuple(endings) + ('.txt',):
        if end and name.endswith(end):
            return name[:-len(end)]
    return name


def background_points(exp, scans):
    """{scan: [points]} of every frame of the background ``scans`` on disk (Experiment.every_frame), what
    Experiment.gioxs, gisaxs, diffuse_track, gisaxs_track and cut take; None for no background. GIXOS's and GISAXS's
    pages and their Dynamics jobs pass it."""
    if not scans:
        return None
    return exp.every_frame(scans)


@dataclasses.dataclass
class TrackOut:
    """A Dynamics run of GIXOS or GISAXS: the scans and keywords it was made with, and its track (lss_core.gioxs.Track,
    lss_core.gisaxs.Track)."""
    scans: list
    kw: dict
    track: object


def default_out_dir(spec):
    """The output folder when none is chosen: beside the user's other reader output, never beside the data
    (AGENTS.md rule 7): ~/.lss_reader/experiment_layout/<SPEC file name>, or under $LSS_READER_LAYOUT_OUT when
    set (the tests: each test process its own folder, #454; before, the sweep's parallel workers saved the same
    ~/.lss_reader workbook and one's os.replace took another's .tmp)."""
    root = os.environ.get('LSS_READER_LAYOUT_OUT') or os.path.join(os.path.expanduser('~'), '.lss_reader',
                                                                    'experiment_layout')
    return os.path.join(root, os.path.basename(spec))


def file_part(exp):
    """The open file's part of a result's key: its SPEC path and the Experiment's id (another opening of the same file
    is another Experiment), so that a result of one file, or of an earlier opening of it, is never taken for another's
    (GID's map_key)."""
    return (str(getattr(exp, 'specfile', '')), id(exp))


def experiment_name(model):
    """The experiment's name as the layout shows it (``expgui.layout.EXPERIMENTS``), or 'this experiment'."""
    from expgui import layout
    return layout.EXP_NAME.get(getattr(model, 'NAME', ''), 'this experiment')


# ---------------------------------------------------------------- the model

class ExperimentModel(QObject):
    """One experiment's state, shared by its pages: the open SPEC file (``lss_core.Experiment``), the series of
    ``KINDS`` routed to it, the series on show, the settings, the last result, the workbook in the output folder.

    A subclass gives ``KINDS``, ``NAME``, ``DEFAULTS`` and ``job`` (the core call that makes a result); it may give
    ``check`` (settings that can't be read), ``accept`` and ``reject`` (where a result or a failure is kept),
    ``reset`` (its own results cleared), ``reset_file`` (its own per-file state cleared), ``busy_text``,
    ``job_kwargs`` (more of the model handed to the job), and ``items`` (what ``save`` writes, with its hooks) or
    its own ``save``. A subclass with ``PROGRESS`` True gets ``job(exp, scans, settings, progress=p)``, an
    lss_core.progress.Progress that ``stop`` cancels (Fluorescence's Fit lines, GID's map), and the Stop layer they
    share: ``stop_clicked`` and ``stopping`` for a page's Stop, a run that lands after a Stop taken as stopped (a
    Cancelled, kept as the error while the result on show stays; ``kept_after_stop`` names a result kept all the
    same), a dropped run said (``reduced``) and a run queued behind the one in flight said (``busy``). A good result
    must end up in
    ``self.result`` (``accept``'s default puts it there): auto-save runs only when ``self.result`` is not None. A page
    that should show a result as soon as it is on show calls ``ensure`` from its ``showEvent`` (the reduce-on-show
    hook; Alignment's Raw data and Reduce & fit do).

    A result is kept only if it was made from the file and the scans still on show: one of another file (``open``
    while reducing) or of another series (``select`` while reducing) is dropped, neither kept nor saved."""
    seriesChanged = pyqtSignal()          # another series on show (its frames, no result yet)
    busy = pyqtSignal(str)                # a reduction started: what
    reduced = pyqtSignal()                # a new result (or an error: ``error``)
    saved = pyqtSignal(str)               # a result of the series on show saved in the workbook: its id
    savedOf = pyqtSignal(str, object)     # a page's own result saved, of other scans: (id, its scans) (Fluorescence's
                                          # Dynamics: a burn's, not the series on show's; I3 of part 2's final review)
    settingsChanged = pyqtSignal()        # a page changed the settings (``change``): the other pages' controls follow

    KINDS = ()                            # the routed series kinds this experiment keeps (lss_core.series)
    NAME = ''                             # the experiment id, as in expgui.layout.EXPERIMENTS
    DEFAULTS = {}
    DISPLAY_ONLY = ()                     # settings that change the drawing, not the result: not in the settings key
    REDUCE_ON_CHOOSE = True               # a series chosen in the Data dock is reduced at once (False: only shown)
    PROGRESS = False                      # True: job(..., progress=p), an lss_core.progress.Progress that stop() ends
    MONITOR_DOUBT = False                 # True: its reductions take the monitor rule (#621), settings['monitor_doubt']

    def __init__(self, parent=None):
        super().__init__(parent)
        self.exp = None
        self.spec = None
        self.out_dir = None
        self.series = []                 # dicts: label, scans, kind (of KINDS only)
        self.scans = []                  # the series on show
        self.label = ''
        self.settings = dict(self.DEFAULTS)
        self.result = None
        self.error = None
        self.made_with = None            # (scans, settings key) of the result
        self.made_settings = None        # the settings the result was made with (a copy): what a save writes
        self.running = False
        self.running_for = None          # (exp, spec, scans, settings key) of the reduction in flight
        self.pending = False             # settings changed while reducing: once more afterwards
        self.job_progress = None         # the Progress of the run in flight (PROGRESS models)
        self.saved_keys = {}             # (scans, settings key) -> id: never saved twice
        self.last_saved = None
        self.auto_save = True
        self._frames = None

    # ---- the file
    def open(self, spec, out_dir=None, series=None, exp=None):
        """Open the SPEC file ``spec``; keep the routed ``series`` ((label, scans, kind), of ``KINDS``); the output
        folder is ``out_dir``, else ``default_out_dir`` (never beside the data).

        ``exp``: the ``lss_core.Experiment`` of ``spec`` already read, shared (the window reads a file once for
        every model, M1 of the final review); None reads it here. Sharing one between models, whose workers may
        run at once, is safe: a worker only reads it, and its two caches (``_beam_fits``, ``series_info``) are
        filled with the same values whichever thread fills them first."""
        self.stop()                      # a run whose result would be dropped: ended now (PROGRESS models)
        from lss_core.experiment import Experiment
        if exp is not None and os.path.normcase(exp.specfile) != os.path.normcase(os.path.abspath(spec)):
            raise ValueError('the Experiment given is of another SPEC file')
        self.exp = exp if exp is not None else Experiment(spec)
        self.spec = spec
        self.out_dir = out_dir or default_out_dir(spec)
        os.makedirs(self.out_dir, exist_ok=True)
        self.series = [dict(label=l, scans=list(s), kind=k) for l, s, k in (series or []) if k in self.KINDS]
        self.reset_file()
        self.reset()
        self.scans, self.label, self._frames = [], '', None
        self.saved_keys = {}
        self.seriesChanged.emit()

    def reset_file(self):
        """Clear what belongs to the file rather than to the series on show (``open`` calls it, once the new file
        is read and before ``seriesChanged``); a subclass clears its own."""

    def reset(self):
        """Clear the result of the series on show (``open`` and ``select`` call it); a subclass clears its own."""
        self.result, self.error, self.made_with, self.made_settings = None, None, None, None

    def select(self, scans, label=None):
        """Put a series on show (its frames are read on demand)."""
        if sorted(int(n) for n in scans) != self.scans:
            self.stop()                  # another series: the run in flight would be dropped (the same again runs on)
        self.scans = sorted(int(n) for n in scans)
        self.label = label or series_label(self.scans)
        self._frames = None
        self.reset()
        self.seriesChanged.emit()

    def frames(self):
        if self._frames is None:
            self._frames = list(self.exp.frames(self.scans)) if self.exp is not None and self.scans else []
        return self._frames

    def all_scans(self):
        """Every scan of the open file, in scan order: (number, command, points), for the scan selector."""
        if self.exp is None:
            return []
        out = []
        for n in sorted(self.exp.scans):
            s = self.exp.scans[n]
            points = max((np.shape(v)[0] for v in s.columns.values() if np.ndim(v)), default=0)
            out.append((int(n), s.command, int(points)))
        return out

    # ---- reducing
    def settings_key(self, st=None):
        """The settings ``st`` (default those on show) as a key, without the ``DISPLAY_ONLY`` ones."""
        st = st or self.settings
        return tuple(sorted((k, str(v)) for k, v in st.items() if k not in self.DISPLAY_ONLY))

    def change(self, **kw):
        """Settings changed on a page: the other pages' controls follow (``settingsChanged``); a change of what the
        result is made with (not ``DISPLAY_ONLY``) reduces again (once more after the run in flight)."""
        again = any(k not in self.DISPLAY_ONLY and self.settings.get(k) != v for k, v in kw.items())
        self.settings.update(kw)
        self.settingsChanged.emit()
        if again and self.scans:
            self.reduce()

    def current(self):
        """Whether the result on show was made from the series and settings on show."""
        return self.made_with == (tuple(self.scans), self.settings_key())

    def save_settings(self, settings=None):
        """The settings a save writes the result on show with: those it was made with (``made_settings``), never
        the settings on show, which may have changed since (a change waiting to be reduced: its recipe would not
        remake the data saved). ``settings`` or the settings on show only for a result set by hand.

        **An explicit ``settings`` is ignored once the result has ``made_settings``**: a recipe must remake the
        data saved, so ``save(settings=X)`` of a reduced result writes the settings it was made with, not X (the
        auto-save passes the settings it was made with, so the two agree). To save other settings, reduce with
        them first."""
        if self.made_settings is not None:
            return self.made_settings
        return settings or self.settings

    def save_key(self, settings=None):
        """(scans, settings key) a save of the result on show is recorded under: its own settings' key."""
        return (tuple(self.scans), self.settings_key(self.save_settings(settings)))

    def check(self, settings, scans=None):
        """Raise ValueError, with a sentence, for ``settings`` that can't be read for ``scans`` (the series on
        show; ``self.exp`` is the open file), before any thread starts."""

    def busy_text(self, scans, settings):
        """What the status says while ``scans`` are reduced."""
        return 'Reducing %s (%d scan%s)…' % (series_label(scans), len(scans), '' if len(scans) == 1 else 's')

    def job(self, exp, scans, settings):
        """The core call(s) that make the result of ``scans`` of ``exp`` with ``settings`` (a copy), run in the
        Worker thread. **Use only the arguments:** read none of ``self``'s state (the window's thread changes
        ``self.settings``, ``self.scans`` and ``self.exp`` while it runs, by design when ``pending``) and touch no
        Qt object. Returns the result; an exception becomes ``error``. What else of the model a job needs it gets
        through ``job_kwargs``."""
        raise NotImplementedError('%s has no reduction' % type(self).__name__)

    def job_kwargs(self):
        """More keywords for ``job``, taken from the model when the reduction starts, in the GUI thread, and handed
        to the job with its other arguments (GID's map keep); none by default."""
        return {}

    def accept(self, out, scans=None, settings=None):
        """Keep a good result: ``out``, ``job``'s return value, made from ``scans`` with ``settings`` (the copy
        ``job`` was given; ``self.settings`` may be newer)."""
        self.result = out

    def reject(self, err):
        """Keep a failed reduction's exception: the result goes; except, in a ``PROGRESS`` model, after a Stop (a
        Cancelled): then the result that was on show stays, with the settings it was made with, so that a page's
        "as they were" is true (M2 of part 2's Task 5 review). The auto-save saves nothing after an error."""
        if self.PROGRESS:
            from lss_core import progress as progressmod
            if isinstance(err, progressmod.Cancelled):
                self.error = err
                return
        self.error, self.result = err, None

    def kept_after_stop(self, out):
        """Whether the result ``out`` of a run that lands after a Stop is kept all the same (a ``PROGRESS`` model's
        hook; by default none is: it is taken as stopped)."""
        return False

    def reduce(self):
        """Reduce the series on show with the settings, in the background (once more after a change made while
        reducing). In a ``PROGRESS`` model a run queued behind the one in flight is said (``busy``): after a Stop
        taken by another series being put on show, the pages would read "Stopping…" until a queued run makes the run
        stoppable again (CI of PR 584)."""
        if self.exp is None or not self.scans:
            return False
        self.follow_monitor_doubt()
        if self.running:
            queued, self.pending = not self.pending, True
            if queued and self.PROGRESS:
                self.busy.emit(self.busy_text(list(self.scans), dict(self.settings)))
            return False
        try:
            self.check(self.settings, list(self.scans))
        except ValueError as e:
            self.error = e
            self.reduced.emit()
            return False
        scans, key, st = list(self.scans), self.settings_key(), dict(self.settings)
        exp, spec = self.exp, self.spec
        self.running, self.pending = True, False
        self.running_for = (exp, spec, tuple(scans), key)
        self.busy.emit(self.busy_text(scans, st))
        p = None
        if self.PROGRESS:
            from lss_core import progress as progressmod
            p = progressmod.Progress(self.busy_text(scans, st), track=False)
        self.job_progress = p
        more = self.job_kwargs()                       # taken here, in the GUI thread: the job reads only arguments
        w = Worker((lambda: self.job(exp, scans, st, progress=p, **more)) if p is not None else
                   (lambda: self.job(exp, scans, st, **more)))
        w.context = (exp, spec, scans, key, st)       # what the result was made from: checked when it arrives
        # a slot of the model, not a lambda: Qt drops the connection when the model goes (its window closed while
        # reducing), where a lambda would call into a deleted model (CI of 0bd00b81)
        w.done.connect(self._worker_done)
        self._worker = w
        w.start()
        return True

    def follow_monitor_doubt(self):
        """#621: in a model whose reductions take the monitor rule (``MONITOR_DOUBT``), ``settings['monitor_doubt']``
        set from the preference now (lss_core.preferences.monitor_doubt: its settings in full, the level, the tests
        and every threshold), so that a change in File > Preferences > Monitor doubt reaches the next reduction, its
        settings key and its recipe. Called as a reduction starts, in the GUI thread."""
        if self.MONITOR_DOUBT:
            from lss_core import preferences
            self.settings['monitor_doubt'] = preferences.monitor_doubt()

    @staticmethod
    def doubt_notices(report):
        """#621: the monitor rule's notes of one reduction (a monitordoubt.Report, or None) as notices, (text, level):
        one, a 'warning' where it left points out, else an 'info'; none when it has nothing to say."""
        notes = report.notes() if report is not None else []
        if not notes:
            return []
        return [('The monitor rule (Preferences > Monitor doubt, level %d): %s'
                 % (report.settings.level, ' '.join(notes)), 'warning' if report.left_out() else 'info')]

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

    def stop(self):
        """End the run in flight of a ``PROGRESS`` model (its Progress cancelled: the job raises Cancelled, a process
        is ended at once). Its result is then dropped (another series or file on show) or kept as the error, a
        Cancelled, which the pages say as "stopped" and which ``ensure`` leaves alone until a reduce is asked for.
        Returns whether a run was stopped."""
        p = self.job_progress
        if self.running and p is not None:
            p.cancel()
            return True
        return False

    def stop_clicked(self):
        """A page's Stop pressed (a ``PROGRESS`` model): the run in flight ends (``stop``) and nothing queued after it
        runs. Where that run is of another series or file than the one on show (which was queued behind it), the
        series on show is left with a Cancelled, so that its pages say "stopped" instead of nothing once the run is
        dropped (M1 of part 2's final review). The pages say ``STOPPING`` until the run lands (``busy``). Returns
        whether a run was stopped."""
        from lss_core import progress as progressmod
        self.pending = False
        rf = self.running_for
        stopped = self.stop()
        if self.running and rf is not None and (rf[0] is not self.exp or rf[2] != tuple(self.scans)):
            self.error = progressmod.Cancelled('cancelled')
        if stopped:
            self.busy.emit(STOPPING)
        return stopped

    def stopping(self):
        """Whether a Stop was taken and its run has not landed yet (nothing queued after it)."""
        p = self.job_progress
        return bool(self.running and p is not None and p.cancelled and not self.pending)

    def ensure(self):
        """The reduce-on-show hook: a page put on show calls it, so that the scans on show get a result. Reduces
        them whenever they have no result and no error, also while another reduction runs (``reduce`` then
        queues them as ``pending``: the one in flight, of another file or series, is dropped when it lands, and
        these are reduced next). Only a reduction already in flight for this very file, scans and settings is
        left to land, so that showing a page does not reduce the same series twice. Returns whether a
        reduction started or was queued."""
        if self.exp is None or not self.scans or self.result is not None or self.error is not None:
            return False
        if self.running and self.running_for == (self.exp, self.spec, tuple(self.scans), self.settings_key()):
            return False
        return bool(self.reduce() or self.pending)

    def _reduced(self, out, exp, spec, scans, key, st):
        p = self.job_progress
        # a PROGRESS model's run that lands after a Stop is taken as stopped (a Cancelled), even one whose job had
        # just finished: the page said "stopped", and the result on show stays (unless kept_after_stop)
        if (self.PROGRESS and p is not None and p.cancelled and not isinstance(out, Exception)
                and not self.kept_after_stop(out)):
            from lss_core import progress as progressmod
            out = progressmod.Cancelled('cancelled')
        self.running, self.running_for, self.job_progress = False, None, None
        # another file opened, or another series put on show, meanwhile: drop this one (neither kept nor saved;
        # SPEC files number their scans from 1, so the scans alone don't tell two files apart)
        if exp is not self.exp or spec != self.spec or scans != list(self.scans):
            if self.pending:
                self.reduce()
            if self.PROGRESS and not self.running:
                self.reduced.emit()        # dropped, nothing queued: the pages say so (a Stop button reads again)
            return
        if isinstance(out, Exception):
            self.reject(out)
        else:
            self.error = None
            self.accept(out, list(scans), st)
            self.made_with = (tuple(scans), key)
            self.made_settings = dict(st)
        self.reduced.emit()
        done = (tuple(scans), key)
        # after an error nothing is saved: a result a model keeps through one (Fluorescence after a Stop) was made
        # with other settings, and would be recorded under these
        if (not isinstance(out, Exception) and self.result is not None and self.auto_save and not self.pending
                and done not in self.saved_keys):
            try:
                rid = self.save(auto=True, settings=st)
                if rid is not None:
                    self.saved_keys[done] = rid    # once per series and settings
            except Exception as e:                 # noqa: BLE001 (said on the page)
                self.error = e
                self.reduced.emit()
        if self.pending:
            self.reduce()

    # ---- saving
    def workbook_path(self):
        from lss_core import workbook
        return workbook.path_for(self.spec, self.out_dir)

    def save(self, auto=False, note='', settings=None):
        """The result on show into the workbook in the output folder: each of ``save_items``' (workbook kind, item
        with its 'recipe') stored with its recipe and ``note`` (``write_items``); returns the first id, or None
        (nothing to save: no result, or no items, which is the default). ``auto``: once per scans and settings
        (``save_key``), and an item already stored with the same content is not stored again. The items are made
        with ``save_settings(settings)``, so ``settings`` counts only for a result set by hand: a reduced result is
        saved with the settings it was made with, whatever ``settings`` says.

        Moved here from GID, Fluorescence and Alignment & beam, which wrote three copies of it (the final fix round
        of #399 part 3); what an experiment saves differently are hooks: ``saves_nothing`` (before anything else),
        ``auto_waits`` (an auto-save that waits for more), ``records_key`` (whether the id is recorded under the
        key). Reflectivity keeps its own (one recipe and settings for R and R/RF, no content check)."""
        if self.result is None or self.saves_nothing(auto):
            return None
        key = self.save_key(settings)
        if auto and key in self.saved_keys:
            return self.saved_keys[key]
        if auto and self.auto_waits():
            return None
        items = self.save_items(self.save_settings(settings))
        if not items:
            return None
        todo = []
        for kind, it in items:
            it = dict(it)
            recipe = it.pop('recipe')
            todo.append((kind, it, recipe))
        first = write_items(self.workbook_path(), todo, auto=auto, note=note)
        if self.records_key():
            self.saved_keys[key] = first
        self.last_saved = first
        self.saved.emit(str(first))
        return first

    def items(self, st=None):
        """[(workbook kind, item with its 'recipe')] of the result on show, made with the settings ``st``
        (``save_settings``); none by default."""
        return []

    def save_items(self, st):
        """What ``save`` writes: ``items(st)`` (a subclass whose ``items`` has another shape adapts it here)."""
        return self.items(st)

    def saves_nothing(self, auto):
        """Whether ``save`` saves nothing of the result on show (checked first); False by default."""
        return False

    def auto_waits(self):
        """Whether an auto-save of the result on show waits (Save alone saves it); False by default."""
        return False

    def records_key(self):
        """Whether a save of the result on show is recorded under its key (so not auto-saved again); True by
        default."""
        return True


def write_items(path, todo, auto=True, note=''):
    """Store ``todo``, [(workbook kind, item, recipe)], in the workbook at ``path``, each with its recipe and ``note``,
    marked 'auto' or 'user'; with ``auto`` an item already stored with the same content is not stored again (its id
    is taken). The workbook is written only when something was added. Returns the first id (None: ``todo`` empty).
    ExperimentModel.save and DynamicsBase.save_once write through it."""
    from lss_core import workbook
    wb = workbook.Workbook(path)
    first, added = None, False
    for kind, it, recipe in todo:
        rid = wb.find_content(workbook.content_key(kind, **it)) if auto else None
        if rid is None:
            rid = wb.add_result(kind, note=note, recipe=recipe, origin='auto' if auto else 'user', **it)
            added = True
        first = rid if first is None else first
    if added:
        wb.save()
    return first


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


def band_selector(ax, onselect, direction, props):
    """A band dragged on a figure's axes ``ax`` (GID's cut zone, the owner's request of 2026-12-12, and GIXOS's column
    band, ruling 3 of #399 part 4): a matplotlib SpanSelector, ``direction`` 'horizontal' or 'vertical', calling
    ``onselect(lo, hi)`` when a drag ends. ``interactive=True``: the band stays shown and its edges resize it;
    ``drag_from_anywhere=False``: a drag inside the band makes a new band; ``button=1``: the left button only. While
    the toolbar's zoom or pan holds the canvas's widget lock, the selector ignores the mouse. A page makes it again
    with its axes (a figure cleared takes them) after ``disconnect_events`` on the old one; a band shown again from
    ``onselect`` is shown after the selector's own release (QTimer, 0 ms), and only a left double-click
    (``band_double_click``) clears it."""
    from matplotlib.widgets import SpanSelector
    return SpanSelector(ax, onselect, direction, useblit=False, props=props, interactive=True,
                        drag_from_anywhere=False, button=1)


def band_double_click(event, canvas):
    """Whether the canvas's button press ``event`` is a left double-click inside its axes while the toolbar's zoom or
    pan does not hold the canvas's widget lock (the mouse is theirs then): the one gesture that clears a dragged
    band."""
    return bool(event.dblclick and event.button == 1 and event.inaxes is not None
                and not canvas.widgetlock.locked())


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


SCAN_SELECTOR_PREF = 'expgui_scan_selector'


class _SelectorSwitch(QObject):
    """The one switch of the every-scan list (#595): ``changed(on)`` when View > Every scan in Input is toggled, so
    every Input box with a selector shows or hides it at once."""
    changed = pyqtSignal(bool)


_SWITCH = []


def selector_switch():
    """The process's one _SelectorSwitch (made at its first use)."""
    if not _SWITCH:
        _SWITCH.append(_SelectorSwitch())
    return _SWITCH[0]


def scan_selector_shown():
    """Whether the Input boxes show the list of every scan: the preference ``expgui_scan_selector``, off by default
    (owner, 2026-12-12, #595: "cool but needs to be an option not default")."""
    from lss_core import preferences
    return bool(preferences.load().get(SCAN_SELECTOR_PREF, False))


def set_scan_selector(on):
    """Show (``on``) or hide the every-scan list in every Input box, at once, and keep the choice in the preferences.
    Returns the preferences' save error, or None."""
    from lss_core import preferences
    prefs = preferences.load()
    prefs[SCAN_SELECTOR_PREF] = bool(on)
    err = preferences.save(prefs)
    selector_switch().changed.emit(bool(on))
    return err


def selector_row(number, command, points):
    """A scan selector row's text: "S# n  command  (k pts)", the command cut to ``COMMAND_SHOWN`` characters."""
    return 'S# %d  %s  (%d pts)' % (number, command[:COMMAND_SHOWN], points)


class SeriesBox(QGroupBox):
    """The Input group: the experiment's series, the one on show chosen here, typed, picked from every scan of the
    file (``selector``), or double-clicked in the Data dock.

    ``kinds``: the series kinds listed (none: an experiment without routing, GIXOS, has no Series row);
    ``prefix``: the objectNames' prefix ('refl', 'align', …); ``reduce_on_choose``: reduce at once when a series is
    chosen; ``selector``: add the list of every scan, shown as View > Every scan in Input says (True) or always
    ('always': GIXOS, whose scans are chosen there, the owner, 2026-12-12); ``background``: add the Background field
    and, with a selector, "Use selected as background" (the model's ``background`` setting: a tuple of scans, None for
    none, ruling 1 of #399 part 4). Both default off, so the other experiments are unchanged."""

    def __init__(self, model, kinds, prefix, title='Input', reduce_on_choose=True, selector=False, background=False):
        super().__init__(title)
        self.model, self.kinds, self.prefix = model, tuple(kinds), prefix
        self.reduce_on_choose = reduce_on_choose
        self.selector_always = selector == 'always'
        name = experiment_name(model)
        tail = '_%s' % self.kinds[0] if self.kinds else ''
        f = QFormLayout(self)
        self.combo = QComboBox(self)
        self.combo.setObjectName('%sSeriesComboBox%s' % (prefix, tail))
        self.combo.setToolTip('The series of this experiment in the open SPEC file, as the scan identification '
                              '(lss_core.series) found them; the Data dock shows the same, routed. Choosing one puts '
                              'it on show on every page of %s' % name)
        if self.kinds:
            f.addRow('Series', self.combo)
        else:                            # no routing: no series to choose (kept, hidden, so refill stays one code)
            self.combo.hide()
        self.scansEdit = QLineEdit()
        self.scansEdit.setObjectName('%sScansLineEdit%s' % (prefix, tail))
        self.scansEdit.setPlaceholderText('or scans: 6-9, 12' if self.kinds else 'scans: 6-9, 12')
        self.scansEdit.setToolTip('Scans typed by hand ("6-9, 12"), for a series the identification missed; '
                                  'Return puts them on show' if self.kinds else
                                  'The scans on show: typed by hand ("6-9, 12", Return puts them on show) or filled by '
                                  'Use selected from the list below')
        f.addRow('Scans', self.scansEdit)
        self.scanList = self.useButton = None
        self.backgroundEdit = self.backgroundButton = None
        self._listed_for = False         # the Experiment the selector lists (False: not listed yet)
        if selector:
            self.scanList = QListWidget()
            self.scanList.setObjectName('%sScanSelector' % prefix)
            self.scanList.setSelectionMode(QAbstractItemView.ExtendedSelection)
            self.scanList.setMinimumHeight(140)
            self.scanList.setToolTip('Every scan of the open SPEC file, whatever the identification made of it: '
                                     'select one or several (Ctrl, Shift) and press Use selected to put them on '
                                     'show on every page of %s. A row\'s tooltip holds its whole command' % name)
            f.addRow(self.scanList)
            self.useButton = QPushButton('Use selected')
            self.useButton.setObjectName('%sUseSelectedButton' % prefix)
            self.useButton.setToolTip('Put the selected scans on show as one series%s' % (
                ', and reduce them' if reduce_on_choose else ''))
            self.useButton.clicked.connect(self.use_selected)
            f.addRow(self.useButton)
        if background:
            self.backgroundEdit = QLineEdit()
            self.backgroundEdit.setObjectName('%sBackgroundLineEdit' % prefix)
            self.backgroundEdit.setPlaceholderText('none: nothing subtracted')
            self.backgroundEdit.setToolTip('The background scans (taken with the sample lowered, say), whose frames '
                                           'are averaged into one background image and subtracted. Filled by Use '
                                           'selected as background, or typed ("12, 13") and Return. Empty: no '
                                           'background, nothing subtracted (the saved recipe records '
                                           'background=None)')
            f.addRow('Background', self.backgroundEdit)
            self.backgroundEdit.returnPressed.connect(self.background_typed)
            if selector:
                self.backgroundButton = QPushButton('Use selected as background')
                self.backgroundButton.setObjectName('%sUseBackgroundButton' % prefix)
                self.backgroundButton.setToolTip('The scans selected in the list become the background (the '
                                                 'Background field); the scans on show stay')
                self.backgroundButton.clicked.connect(self.use_selected_background)
                f.addRow(self.backgroundButton)
            model.settingsChanged.connect(self.refill_background)
        if selector:
            if self.selector_always:     # shown whatever View > Every scan in Input says
                self.show_selector(True)
            else:
                self.show_selector(scan_selector_shown())
                selector_switch().changed.connect(self.show_selector)
        self.combo.activated.connect(self.chosen)
        self.scansEdit.returnPressed.connect(self.typed)
        model.seriesChanged.connect(self.refill)
        self.refill()

    @pyqtSlot(bool)
    def show_selector(self, on):
        """The every-scan list and Use selected (and Use selected as background) shown or hidden (View > Every scan
        in Input, #595); hidden, they keep their rows and still follow the series on show."""
        for wdg in (self.scanList, self.useButton, self.backgroundButton):
            if wdg is not None:
                wdg.setVisible(bool(on))

    def series(self):
        return [s for s in self.model.series if s['kind'] in self.kinds]

    def shows(self):
        """Whether choosing in this box puts a series on show (and so the box follows the series on show)."""
        return True

    def refill(self):
        self.combo.blockSignals(True)
        self.combo.clear()
        ss = self.series()
        if not ss:
            self.combo.addItem('none in this file' if self.model.exp is not None else 'open a SPEC file')
        for s in ss:
            self.combo.addItem('%s · %s' % (s['label'], s['kind']), s['scans'])
        if self.shows() and self.model.scans:
            k = self.combo.findData(self.model.scans)
            if k >= 0:
                self.combo.setCurrentIndex(k)
        self.combo.blockSignals(False)
        if self.model.scans and self.shows():
            self.scansEdit.setText(scans_text(self.model.scans))
        self.refill_selector()
        self.refill_background(force=True)

    def refill_background(self, force=False):
        """The Background field follows the model's ``background`` setting: a change on another page
        (``settingsChanged``), unless the field is being typed in; another file or series (``refill``, ``force``)
        always, so that no background of the file before is left in it."""
        if self.backgroundEdit is None or (self.backgroundEdit.hasFocus() and not force):
            return
        bg = self.model.settings.get('background')
        self.backgroundEdit.setText(scans_text(bg) if bg else '')
        self.backgroundEdit.setStyleSheet('')

    def set_background(self, scans):
        """The background scans ``scans`` (empty: none, nothing subtracted) into the model's settings: a change
        reduces again."""
        scans = tuple(sorted(int(n) for n in scans))
        self.model.change(background=scans or None)
        self.backgroundEdit.setText(scans_text(scans) if scans else '')    # in normal form, focus or not ("3, 4")
        self.backgroundEdit.setStyleSheet('')

    def background_typed(self):
        try:
            scans = parse_scans(self.backgroundEdit.text())
        except ValueError:
            self.backgroundEdit.setStyleSheet('color: #a00000;')
            return
        self.backgroundEdit.setStyleSheet('')
        self.set_background(scans)

    def use_selected_background(self):
        """The selector's selected scans as the background (the scans on show stay)."""
        scans = [int(it.data(Qt.UserRole)) for it in self.scanList.selectedItems()]
        if scans:
            self.set_background(scans)

    def refill_selector(self):
        """The selector's rows, listed again only when another file is open; the rows selected are the series on
        show, however it was chosen (the combo, typed scans, this list or the Data dock)."""
        if self.scanList is None:
            return
        if self._listed_for is not self.model.exp:
            self._listed_for = self.model.exp
            self.scanList.clear()
            for n, command, points in self.model.all_scans():
                it = QListWidgetItem(selector_row(n, command, points))
                it.setData(Qt.UserRole, n)
                it.setToolTip('S# %d: %s (%d points)' % (n, command, points))
                self.scanList.addItem(it)
            self.useButton.setEnabled(self.scanList.count() > 0)
            if self.backgroundButton is not None:
                self.backgroundButton.setEnabled(self.scanList.count() > 0)
        shown = set(self.model.scans)
        self.scanList.blockSignals(True)
        for k in range(self.scanList.count()):
            it = self.scanList.item(k)
            it.setSelected(int(it.data(Qt.UserRole)) in shown)
        self.scanList.blockSignals(False)

    def chosen(self, k):
        scans = self.combo.itemData(k)
        if scans and self.shows():
            self.model.select(scans, self.combo.itemText(k).split(' · ')[0])
            if self.reduce_on_choose:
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
            if self.reduce_on_choose:
                self.model.reduce()

    def use_selected(self):
        """The selector's selected scans on show, as one series."""
        scans = sorted(int(it.data(Qt.UserRole)) for it in self.scanList.selectedItems())
        if not scans:
            return
        self.model.select(scans)
        if self.reduce_on_choose:
            self.model.reduce()


# ---------------------------------------------------------------- a Dynamics page's runs

class DynamicsBase(QWidget):
    """The run, queue and save-once machine of a Dynamics page that runs one series at a time in its own Worker
    (Fluorescence's and GID's; moved here from expgui/fluo.py's DynamicsPage, #399 part 3):

    - Run while one runs runs again, with what is on show, once it lands (``pending``: the tree clicked twice runs
      both, the second drawn; I2 of part 2's final review);
    - a run of another file is dropped; a run of another series or settings than those on show is saved (its items
      are right with their own recipes) but not drawn, and the page says so (``notice``);
    - a run is saved once per series and settings (``saved_keys``, ``save_once``), and the window marks the Data
      dock's rows of its scans (the model's ``savedOf``: I3 of part 2's final review).

    A page calls ``init_runs(model)`` first, builds ``combo`` (its rows' data the scans, None for the series on
    show), ``summary``, ``status``, ``fig`` and ``can``, and gives:

    - ``kwargs()``: the run's keywords from what is on show (a ValueError is said with ``KW_ERROR``);
    - ``job()``: the module-level function the worker calls as ``job(exp, scans, kw)``, looked up when Run is
      pressed (only the arguments are read in the thread);
    - ``save(out, scans, kw)``: the landed run into the workbook, through ``save_once``; a page whose result
      carries its scans and keywords may have ``save(out)`` instead and override ``save_landed`` to call it (GID);
    - ``draw_result(r)``: the result on show; ``draw_message(text)`` where the page shows more than its figure."""

    WHAT = 'The run'                  # the notice's subject: '<WHAT> of S# 1 landed after …'
    CHOOSE = 'Choose a series: a burn scan, or a series on show'
    BUSY = 'Running %s…'              # the status while the series %s runs
    KW_ERROR = '%s'                   # a ValueError of kwargs() on the status

    def init_runs(self, model):
        self.model = model
        self.history = None               # no session history list here (the window's load_session reads it)
        self.result = None
        self.error = None
        self.running = False
        self.pending = False              # Run asked for while one runs: run again, with what is on show, after it
        self.notice = ''                  # a result landed that is not of what is on show: saved, not drawn
        self.saved_keys = {}
        self.last_saved = None

    def scans(self):
        d = self.combo.currentData()
        return list(d) if d else list(self.model.scans)

    def series_picked(self, *_a):
        """Another series here (or another on show): the result drawn goes; a run in flight lands saved, not drawn
        (``_done``)."""
        self.result, self.error, self.notice = None, None, ''
        self.draw()

    def run(self):
        """Run the series here with the settings on show; while one runs, run again once it lands (``pending``)."""
        m = self.model
        scans = self.scans()
        if m.exp is None or not scans:
            self.status.setText(self.CHOOSE)
            return
        try:
            kw = self.kwargs()
        except ValueError as e:
            self.status.setText(self.KW_ERROR % e)
            return
        if self.running:
            self.pending = True
            self.status.setText('%s waits for the run in flight' % series_label(scans))
            return
        self.running, self.pending, self.notice = True, False, ''
        self.status.setText(self.BUSY % series_label(scans))
        exp, job = m.exp, self.job()
        w = Worker(lambda: job(exp, scans, kw))
        w.exp, w.scans, w.kw = exp, scans, kw
        w.done.connect(self._done)          # a slot, not a lambda: the page may go first
        w.start()

    def on_show(self, scans, kw):
        """Whether a run of ``scans`` with keywords ``kw`` is of the series and settings on show here."""
        try:
            return list(scans) == self.scans() and kw == self.kwargs()
        except ValueError:                  # a setting typed that cannot be read: nothing is of it
            return False

    @pyqtSlot(object)
    def _done(self, out):
        """A run landed. Of another file: dropped. Of another series or settings than those on show (another picked,
        the series on show changed, the tree clicked meanwhile): saved, since its items are right with their own
        recipes, but not drawn, and the page says so. Then a Run asked for meanwhile runs."""
        w = self.sender()
        self.running = False
        if w is None or w.exp is not self.model.exp:           # another file meanwhile: dropped
            self.pending = False
            self.draw()
            return
        shown = self.on_show(w.scans, w.kw)
        failed = isinstance(out, Exception)
        err, rid = (out if failed else None), None
        if not failed:
            try:
                rid = self.save_landed(out, w.scans, w.kw)
            except Exception as e:                 # noqa: BLE001 (said on the page)
                err = e
        if shown:
            self.result, self.error, self.last_saved = (None if failed else out), err, rid
        elif not failed and err is None:
            self.notice = ('%s of %s landed after another series or settings were put on show: saved %s, not drawn'
                           % (self.WHAT, series_label(w.scans), rid))
        else:                                       # not on show and failed: said, not dropped silently
            self.notice = '%s of %s failed: %s' % (self.WHAT, series_label(w.scans), err)
        if self.pending:
            self.pending = False
            self.run()
        self.draw()

    def save_landed(self, out, scans, kw):
        """A landed run ``out`` of ``scans`` with ``kw`` saved; returns its (first) id."""
        return self.save(out, scans, kw)

    def save_once(self, key, scans, items):
        """Save once per ``key`` (the series and its recipe) and workbook: ``items()`` gives [(workbook kind, item,
        recipe)], each stored in the workbook in the output folder unless one with the same content is there
        already; the window marks the Data dock's rows of ``scans`` (``savedOf``). Returns the first id (None:
        nothing to save). The workbook is in the key since the window builds its pages once: the same scans and
        settings on another file are saved there (they were not, the first file's id said instead)."""
        key = (self.model.workbook_path(),) + tuple(key)
        if key in self.saved_keys:
            return self.saved_keys[key]
        todo = items()
        if not todo:
            return None
        first = write_items(self.model.workbook_path(), todo, auto=True)
        self.saved_keys[key] = first
        self.model.savedOf.emit(str(first), list(scans))
        return first

    def saved_text(self):
        """The status under a result on show: running, not saved (why), or its id."""
        return ('Running…' if self.running else 'Not saved: %s' % self.error if self.error is not None
                else 'saved %s' % self.last_saved if self.last_saved else '')

    def draw(self):
        self.fig.clf()
        r = self.result
        if r is None:
            text = (str(self.error) if self.error is not None else 'Running…' if self.running else
                    self.notice or 'Choose a series and Run')
            self.summary.setText('')
            self.status.setText(text)
            self.draw_message(text)
        else:
            self.draw_result(r)
            self.status.setText(self.saved_text())
        self.can.draw_idle()

    def draw_message(self, text):
        message_on(self.fig.add_subplot(111), text)

    def draw_result(self, r):
        raise NotImplementedError


# ---------------------------------------------------------------- the Compare page

RATIOS = ('linear', 'loglog')


def item_columns(row):
    """(x, y) column names of a workbook 'Saved' row (its ``columns``, "x, y, dy"), or ('', '') when it names none."""
    names = [c.strip() for c in str(row.get('columns') or '').split(',') if c.strip()]
    return (names[0] if names else '', names[1] if len(names) > 1 else '')


class ComparePage(QWidget):
    """An experiment's Compare page: the results of one ``kind`` (and ``label``, None: every label) saved in the
    open SPEC file's workbook (``lss_core.compare.entries``), ticked to overlay, with a ratio to the first ticked:
    ``ratio`` 'linear' (``compare.linear_ratio``: cuts and scan curves, whose y may be 0 or negative) or 'loglog'
    (``compare.ratio``: reflectivities, interpolated in log R against log Qz). ``x_label``: the x axis when a saved
    item names no columns.

    **Columns** (the saved item's x and y): curves of other columns are not compared. A new item comes ticked only
    when its columns are the reference's, the first ticked item's (or, with none ticked, those most items share), and
    the ratio is taken only over ticked curves with the first's columns; any other ticked by hand is drawn and
    named, never divided.

    The workbook is read again when an item is saved, another file is open, or the page is put on show; not when
    only another series is put on show. Ticks and the ids seen belong to one workbook (ids start again in each).

    A subclass may add cards in ``build_more`` (to ``self.cards``, the right column's layout, before the first
    refresh), read more of the workbook in ``read_more(wb)`` (at each refresh) and draw it in ``draw_more(shown)``.
    ``item_axes`` and ``curve`` choose other columns of the saved items (Fluorescence's x and y).
    Alignment's Compare is this page with a card of fitted centres (``expgui/align.py``)."""

    def __init__(self, model, kind, label=None, x_label='x', ratio='linear', prefix=None, title=None):
        if ratio not in RATIOS:
            raise ValueError('ratio is one of %s, not %r' % (RATIOS, ratio))
        super().__init__()
        self.model, self.kind, self.label, self.x_label, self.ratio_kind = model, kind, label, x_label, ratio
        prefix = prefix or model.NAME
        self.setObjectName('%sComparePage' % prefix)
        self.history = None
        self.entries = []                 # lss_core.compare.Entry of the workbook's items of ``kind``
        self.columns = {}                 # rid -> (x, y) of the item (``item_axes``)
        self.rows = []                    # the workbook's 'Saved' rows of ``kind``, as last read
        self.seen = set()                 # rids listed before: a new one may come ticked
        self.listed_for = None            # the workbook listed: ticks and seen ids belong to it
        self.not_ratioed = []             # ticked entries of other columns than the first's: drawn, not divided
        what = 'saved %s item' % kind
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column(title or '%s · Compare' % experiment_name(model),
                                 'Every %s in this SPEC file\'s workbook, overlaid' % what)
        box = QGroupBox('Saved')
        v = QVBoxLayout(box)
        self.list = QListWidget()
        self.list.setObjectName('%sCompareList' % prefix)
        self.list.setMinimumHeight(220)
        self.list.setToolTip('The workbook\'s "%s" items (lss_core.compare.entries), in the order saved; tick to '
                             'overlay. A new one comes ticked when its x and y columns are those of the first '
                             'ticked (with none ticked, those most items share): curves of other columns are not '
                             'compared. '
                             'A row\'s tooltip names its columns' % kind)
        v.addWidget(self.list)
        self.ratioCheck = QCheckBox('Ratio to the first ticked')
        self.ratioCheck.setObjectName('%sCompareRatioCheckBox' % prefix)
        self.ratioCheck.setChecked(True)
        self.ratioCheck.setToolTip(
            'Each ticked curve with the first\'s columns over the first, on the first\'s x points, ' +
            ('interpolated linearly (compare.linear_ratio); none outside the x range both cover'
             if ratio == 'linear' else 'interpolated in log y against log x (compare.ratio); none outside the x '
                                       'range both cover') + '. A curve of other columns is never divided')
        v.addWidget(self.ratioCheck)
        self.status = QLabel('')
        self.status.setObjectName('%sCompareStatusLabel' % prefix)
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        self.note = QLabel('')
        self.note.setObjectName('%sCompareNoteLabel' % prefix)
        self.note.setWordWrap(True)
        self.note.setToolTip('Ticked curves whose x and y columns are not the first ticked curve\'s: overlaid, but '
                             'not in the ratio')
        v.addWidget(self.note)
        lv.addWidget(box)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        self.cards = QVBoxLayout(right)
        self.cards.setContentsMargins(0, 0, 0, 0)
        c1, self.figO, self.canO = figure_card('The ticked curves overlaid, and their ratio to the first', height=260)
        c1.setObjectName('%sCompareCard' % prefix)
        c1.setToolTip('Each ticked saved curve (the workbook\'s data, compare.entries) ± its error; below, each one '
                      'after the first with the first\'s columns over the first, on the first\'s x points (%s), ± '
                      'the two relative errors in quadrature' % (
                          'compare.linear_ratio: interpolated linearly' if ratio == 'linear' else
                          'compare.ratio: interpolated in log y against log x'))
        self.cards.addWidget(c1, 2)
        h.addWidget(right, 1)
        self.list.itemChanged.connect(self.draw)
        self.ratioCheck.toggled.connect(self.draw)
        model.saved.connect(self.refresh)
        model.seriesChanged.connect(self.file_changed)
        self.build_more()
        self.refresh()

    def build_more(self):
        """A subclass adds its cards to ``self.cards`` here, before the first refresh."""

    def item_axes(self, row):
        """(x, y) names of a workbook 'Saved' row as this page compares it (default: its first two columns,
        ``item_columns``); only curves of the first ticked curve's names are divided."""
        return item_columns(row)

    def curve(self, e):
        """The (N, 2 or 3) array x, y[, dy] this page draws and divides for entry ``e`` (default: its data as
        saved, whose first columns are x, y, dy)."""
        return np.asarray(e.data, float)

    def showEvent(self, ev):
        super().showEvent(ev)
        self.refresh()                    # saved meanwhile by another window, say

    def workbook(self):
        """The workbook path of the open file, or None."""
        return self.model.workbook_path() if self.model.spec is not None else None

    def file_changed(self):
        """Another series on show: nothing to read again; another file (or output folder): its workbook."""
        if self.workbook() != self.listed_for:
            self.refresh()

    def read_more(self, wb):
        """A subclass reads more of the workbook ``wb`` here (each refresh)."""

    def draw_more(self, shown):
        """A subclass draws its own cards here, for the ticked entries ``shown``."""

    def refresh(self, *_a):
        from lss_core import compare, workbook
        m = self.model
        ticked = set(self.ticked_ids())
        path = self.workbook()
        if path != self.listed_for:                  # another file (or output folder): its ids are its own
            ticked, self.seen, self.listed_for = set(), set(), path
        self.entries, self.columns, self.rows = [], {}, []
        msg = ''
        wb = None
        if path is None:
            msg = 'Open a SPEC file: its saved %s items are compared here.' % self.kind
        elif not os.path.exists(path):
            msg = 'Nothing saved yet: each result is saved by itself as it is made.'
        else:
            try:
                wb = workbook.Workbook(path)
                self.entries = compare.entries(wb, kind=self.kind, label=self.label)
                self.rows = list(wb.results(self.kind))
                self.columns = {str(r['id']): self.item_axes(r) for r in self.rows}
            except Exception as e:                 # noqa: BLE001 (said)
                msg = 'The workbook could not be read: %s' % e
                self.entries, self.columns, self.rows, wb = [], {}, [], None
        if wb is not None:
            try:
                self.read_more(wb)
            except Exception as e:                 # noqa: BLE001 (said)
                msg = 'The workbook could not be read: %s' % e
        listed = {e.rid for e in self.entries}
        first = next((e.rid for e in self.entries if e.rid in ticked), None)
        ref = self.columns.get(first) if first is not None else self.common_columns()
        self.list.blockSignals(True)
        self.list.clear()
        for e in self.entries:
            cols = self.columns.get(e.rid, ('', ''))
            it = QListWidgetItem('%s · %s' % (e.title(), e.label))
            it.setData(Qt.UserRole, e.rid)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            on = e.rid in ticked or (e.rid not in self.seen and cols == ref)
            it.setCheckState(Qt.Checked if on else Qt.Unchecked)
            it.setToolTip(self._tip(e, cols))
            self.list.addItem(it)
        self.list.blockSignals(False)
        self.seen |= listed
        if not msg:
            msg = '%d saved %s item%s in %s' % (len(self.entries), self.kind, '' if len(self.entries) == 1 else 's',
                                               os.path.basename(path))
        self.status.setText(msg)
        self.draw()

    @staticmethod
    def _tip(e, cols):
        return '%s, saved %s%s; columns %s' % (e.label, e.saved, ' · %s' % e.note if e.note else '',
                                               ', '.join(c for c in cols if c) or 'not named')

    def reaxis(self):
        """The columns compared have changed (a subclass's x, y or normalisation), the entries not: the columns and
        the rows' tooltips are made again from the rows already read, and the page drawn, without reading the
        workbook."""
        self.columns = {str(r['id']): self.item_axes(r) for r in self.rows}
        by = {e.rid: e for e in self.entries}
        for k in range(self.list.count()):
            it = self.list.item(k)
            e = by.get(it.data(Qt.UserRole))
            if e is not None:
                it.setToolTip(self._tip(e, self.columns.get(e.rid, ('', ''))))
        self.draw()

    def common_columns(self):
        """The (x, y) columns most of the listed items share, the newest's on a tie; None with nothing listed. The
        reference with nothing ticked: one odd newest item does not leave the others unticked."""
        count, newest = {}, {}
        for k, e in enumerate(self.entries):
            cols = self.columns.get(e.rid, ('', ''))
            count[cols] = count.get(cols, 0) + 1
            newest[cols] = k
        return max(count, key=lambda c: (count[c], newest[c])) if count else None

    def ticked_ids(self):
        return [self.list.item(k).data(Qt.UserRole) for k in range(self.list.count())
                if self.list.item(k).checkState() == Qt.Checked]

    def shown(self):
        """The ticked entries with data to draw, in the list's order."""
        ids = self.ticked_ids()
        return [e for rid in ids for e in self.entries if e.rid == rid and e.data is not None and np.ndim(e.data) == 2
                and len(e.data) and e.data.shape[1] >= 2]

    def ratios(self):
        """(entry, x, ratio, σ) of every ticked curve after the first that has the first's columns, over the first
        (``compare.linear_ratio`` or ``compare.ratio``); those of other columns go to ``not_ratioed``."""
        from lss_core import compare
        shown = self.shown()
        self.not_ratioed = []
        if len(shown) < 2:
            return []
        ref = self.curve(shown[0])
        want = self.columns.get(shown[0].rid)
        fn = compare.linear_ratio if self.ratio_kind == 'linear' else compare.ratio
        out = []
        for e in shown[1:]:
            if self.columns.get(e.rid) != want:
                self.not_ratioed.append(e)
                continue
            out.append((e,) + tuple(fn(ref, self.curve(e))))
        return out

    def draw(self, *_a):
        from views.plot import SCAN_COLOURS
        shown = self.shown()
        self.figO.clf()
        if not shown:
            self.not_ratioed = []
            self.note.setText('')
            message_on(self.figO.add_subplot(111), 'Tick saved curves to overlay them' if self.entries else
                       self.status.text())
            self.canO.draw_idle()
            self.draw_more(shown)
            return
        ratios = self.ratios()
        ratio = self.ratioCheck.isChecked() and len(shown) > 1
        if ratio:
            gs = self.figO.add_gridspec(2, 1, height_ratios=[3, 1])
            ax = self.figO.add_subplot(gs[0])
            rax = self.figO.add_subplot(gs[1], sharex=ax)
        else:
            ax, rax = self.figO.add_subplot(111), None
        for k, e in enumerate(shown):
            d = self.curve(e)
            err = d[:, 2] if d.shape[1] > 2 else None
            ax.errorbar(d[:, 0], d[:, 1], err, fmt='o-', ms=3, lw=0.8, elinewidth=0.6,
                        color=SCAN_COLOURS[k % len(SCAN_COLOURS)], label=e.title())
        x0, y0 = self.columns.get(shown[0].rid, ('', ''))
        ax.set_ylabel(y0 or shown[0].label)
        if self.ratio_kind == 'loglog' and any(np.any(self.curve(e)[:, 1] > 0) for e in shown):
            ax.set_yscale('log')
        ax.legend(fontsize=6, frameon=False)
        if rax is not None:
            colour = {e.rid: SCAN_COLOURS[k % len(SCAN_COLOURS)] for k, e in enumerate(shown)}
            for e, x, r, s in ratios:
                rax.errorbar(x, r, None if not len(s) or np.all(np.isnan(s)) else s, fmt='o-', ms=2, lw=0.8,
                             color=colour[e.rid])
            rax.axhline(1.0, color='0.5', lw=0.8)
            rax.set_ylabel('ratio to %s' % shown[0].rid, fontsize=7)
            rax.set_xlabel(x0 or self.x_label)
        else:
            ax.set_xlabel(x0 or self.x_label)
        self.note.setText('' if not (ratio and self.not_ratioed) else 'Not in the ratio (other columns than %s): %s' % (
            shown[0].rid, '; '.join('%s (%s)' % (e.rid, ', '.join(c for c in self.columns.get(e.rid, ()) if c)
                                                 or 'none named') for e in self.not_ratioed)))
        self.canO.draw_idle()
        self.draw_more(shown)
