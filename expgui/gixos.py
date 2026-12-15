"""The experiment layout's GIXOS & diffuse experiment, functional (#399, part 4; the owner, 2026-12-10: every
experiment of the layout functional, GIXOS fourth). Its pages share one model (``GIXOSModel``) whose every number is
an lss_core call made in a worker thread (expgui/base.py's Worker):

- Input: no routing. The scans are chosen in the every-scan list, always shown here (the owner, 2026-12-12, on #595),
  and so is the background (ruling 1 of the plan): "Use selected" fills Scans, "Use selected as background" fills
  Background; an empty Background means no subtraction;
- Raw data: the mean frame of the scans on show (Experiment.gioxs_frame: the frames normalised as Experiment.gioxs
  reads them), the direct beam's column, the column band as a span dragged on the frame (ruling 3), and Monc and the
  absorber per frame;
- Reduce & fit: the GIOXS profiles against Qz (log y) with the background's profile, the diffuse cut (vertical in the
  column band against β, β − α or Qz, or horizontal in a typed band of rows against Qxy) with the background
  subtracted, Save and Export, and a notice of what waits for a method (F104);
- Dynamics: the band's background-subtracted intensity frame by frame against time, with the trend models of
  lss_core.trends.compare at its own defaults (Experiment.diffuse_track, ruling 4), run in the page's own worker and
  saved once per series and recipe (kind 'other', with its trends; lss_core.gioxs.track_items);
- Compare: the saved GIOXS profiles or the saved diffuse cuts (a switch), overlaid, with a linear ratio to the first
  ticked (base.ComparePage).

The model's job makes the GIOXS profiles (Experiment.gioxs, the main window's GIOXS dialog moved into lss_core) and
the diffuse cut in the same band (Experiment.cut with the background) at once (``gixos_job``). Results are saved once
per series, settings and file into the workbook in the output folder (never beside the data): the profiles as kind
'gioxs' (lss_core.gioxs.items), the cut as the window's cut item (kind 'line cut', lss_core.gid.cut_item), each with
a recipe lss_core.live remakes (ruling 5). Nothing is fitted or reduced here."""
import dataclasses
import json
import math
import os

import numpy as np
from PyQt5.QtCore import Qt, QTimer, pyqtSlot
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                             QLineEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from expgui import base
from expgui.base import ExperimentModel, Worker, figure_card, left_column, message_on, series_label
from lss_core import cuts      # Qt-free and light: the Compare page's axis labels

KINDS = ()                        # no routing: the scans are chosen in the selector (the owner, question G3)
DIRECTIONS = ('Pix V', 'Pix H')   # the cut in the column band (vertical) or in a band of rows (horizontal)
# the dialog's GIOXS defaults (all the frames in one group, 1 point, the band the direct beam's column ± 4: band
# None); the cut vertical, in that band, against β − α (Experiment.cut's diffuse axes, F97; the approved layout's
# caption, "I against β − α at each Qz"); no background
DEFAULTS = dict(band=None, aveframe=None, avepoint=1, direction='Pix V', cut_range='', axes='beta-alpha',
                background=None, log=True)
DISPLAY_ONLY = ('log',)
STOPPED = 'Stopped: the profiles and plots are as they were'
STOPPING = base.STOPPING
NO_BACKGROUND = 'no background: nothing subtracted'
CUT_KIND = 'line cut'             # the workbook kind of the window's cut item (lss_core.live.KINDS['cut'], ruling 5)
CUT_LABEL = 'summed cuts'         # the summed cut's label, as the window and lss_core.live.item_for give it
# what a cut's band sums, said in every tooltip that names one: both ends included, as the GIOXS profiles (since the
# fix of #605, the bug report that Experiment.cut and the window's Line/Area Cuts summed one more)
CUT_BAND = ('A cut sums the columns (or rows) it names, both ends included: columns a–b sum a to b, as the GIOXS '
            'profiles do (Experiment.cut, as the window\'s Line/Area Cuts)')
# what F104 asks of GIXOS that no method has been chosen for yet: said on Reduce & fit, nothing drawn for it
EXPORT_ENDINGS = ('_bg_gio.txt', '_gio.txt', '_sumcut.txt', '_cut.txt')   # what Export adds, taken off a chosen name
WAITING = ('diffuse against Qz at a fixed offset', 'the Yoneda wings', 'the beam-stop mask')
WAITING_TIP = ('The owner\'s feature request F104 (2026-11-23) asks for these, and no method has been chosen for '
               'them yet, so the page draws nothing for them rather than a guess. Diffuse against Qz at a fixed '
               'offset: which offset from the specular rod and which band are not given (the layout\'s second '
               'figure). The Yoneda wings: how '
               'they are found and cut is not given. The beam-stop mask: which pixels a beam stop hides is not '
               'recorded in the SPEC file, and no mask has been given. What GIOXS exports for XModFit is still to be '
               'settled (F104)')


def parse_range(text):
    """(lo, hi) of a typed 'lo:hi' range of pixel rows, None for an empty field; ValueError with a sentence
    otherwise."""
    t = str(text or '').strip()
    if not t:
        return None
    parts = t.split(':')
    try:
        if len(parts) != 2:
            raise ValueError
        lo, hi = float(parts[0]), float(parts[1])
    except ValueError:
        raise ValueError('type the rows as lo:hi (pixels), not %r' % t) from None
    if not hi >= lo:
        raise ValueError('the range\'s hi must not be below its lo (%r)' % t)
    return (lo, hi)


def background_points(exp, scans):
    """{scan: [points]} of every frame of the background ``scans`` on disk (Experiment.frame_files), what
    Experiment.gioxs and Experiment.cut both take; None for no background."""
    if not scans:
        return None
    return {int(s): sorted(int(p) for p in exp.frame_files(int(s))) for s in scans}


@dataclasses.dataclass
class GIXOSOut:
    """What the job made for the series on show; every array an lss_core result, kept for the pages to draw. A
    result of another file or series is never shown: base.ExperimentModel drops a job that lands after the series or
    the file changed, and the saved keys are cleared when a file is opened."""
    gioxs: object                 # lss_core.gioxs.GIOXSResult (Experiment.gioxs)
    cut: object                   # lss_core.experiment.CutResult (Experiment.cut, summed), None when it failed
    scans: list = dataclasses.field(default_factory=list)
    background: object = None     # {scan: [points]} subtracted, None for none
    cut_args: tuple = ()          # (direction, (lo, hi), axes) the cut was made with
    gioxs_recipe: str = ''        # lss_core.gioxs.script: what lss_core.live remakes
    cut_error: object = None      # the cut's exception (the profiles stand without it)
    cut_recipe: str = ''          # lss_core.cuts.script: the cut's, '' when it failed


def gixos_job(exp, scans, st, progress=None, spec=None):
    """The GIOXS profiles of ``scans`` with the settings ``st`` (a copy) and the diffuse cut in the same band, in the
    model's worker thread; only the arguments are read (base.ExperimentModel.job). ``progress``: the Stop, checked
    before each frame the profiles, the background and the cut read, and between the steps (a Stop raises
    Cancelled, never kept as the cut's error). ``spec``: the SPEC file the recipe names (the model's, taken in the
    GUI thread by job_kwargs).

    The profiles are Experiment.gioxs (the band ``st['band']``, None: the direct beam's column ± 4) with its
    defaults for the absorbers, the Monc gain, the photon rate and the direct beam, which the recipe names; the cut
    Experiment.cut(..., summed=True) with the same background: vertical ('Pix V') in the profiles' band, horizontal
    ('Pix H') in the rows ``st['cut_range']``, against ``st['axes']``. A cut that fails leaves the profiles, with its
    error kept."""
    from lss_core import cuts
    from lss_core import gioxs as gioxsmod
    from lss_core.progress import Cancelled
    if progress is not None:
        progress.check()
    bg = background_points(exp, st.get('background'))
    res = exp.gioxs(list(scans), background=bg, band=st.get('band'), aveframe=st.get('aveframe'),
                    avepoint=int(st.get('avepoint') or 1), progress=progress)
    if progress is not None:
        progress.check()
    direction, axes = st.get('direction') or 'Pix V', st.get('axes') or 'beta-alpha'
    rng = tuple(float(v) for v in res.band) if direction == 'Pix V' else parse_range(st.get('cut_range'))
    cut, cut_error = None, None
    try:
        cut = exp.cut(list(scans), direction, rng, axes=axes, summed=True, background=bg, progress=progress)
    except Cancelled:
        raise                              # a Stop: the run ends, the result on show stays
    except Exception as e:                 # noqa: BLE001 (kept and said; the profiles stand)
        cut_error = e
    if progress is not None:
        progress.check()
    name = spec or getattr(exp, 'specfile', '')
    recipe = gioxsmod.script(name, scans, bg, res.band, res.aveframe, res.avepoint, None, absfac=None,
                             monitor_gain=True, per_photon=False, db_pos=None)
    cut_recipe = cuts.script(name, scans, direction, rng, axes, True, bg) if cut is not None else ''
    return GIXOSOut(res, cut, sorted(int(n) for n in scans), bg, (direction, rng, axes), recipe, cut_error,
                    cut_recipe)


class GIXOSModel(ExperimentModel):
    """The GIXOS & diffuse experiment's state, shared by its pages."""

    KINDS = KINDS
    NAME = 'gixos'
    DEFAULTS = DEFAULTS
    DISPLAY_ONLY = DISPLAY_ONLY
    PROGRESS = True                       # Experiment.gioxs's progress: the Stop

    def reset_file(self):
        """Another file: no band dragged, no background (its scans are of the file before)."""
        self.settings.update(band=None, background=None)

    def check(self, settings, scans=None):
        from lss_core import cuts
        missing = [n for n in list(scans or []) + list(settings.get('background') or [])
                   if self.exp is not None and int(n) not in self.exp.scans]
        if missing:
            raise ValueError('S# %s %s not in this file' % (base.scans_text(missing),
                                                           'is' if len(missing) == 1 else 'are'))
        band = settings.get('band')
        if band is not None and not (len(band) == 2 and float(band[1]) >= float(band[0])):
            raise ValueError('the band is two columns, low and high, not %r' % (band,))
        af = settings.get('aveframe')
        if af is not None and int(af) < 1:
            raise ValueError('Average frames is at least 1 (empty: all the frames in one group)')
        if int(settings.get('avepoint') or 0) < 1:
            raise ValueError('Average points is at least 1')
        d, axes = settings.get('direction'), settings.get('axes')
        if d not in DIRECTIONS:
            raise ValueError('Direction is one of %s' % ', '.join(DIRECTIONS))
        if axes not in cuts.DIFFUSE_AXES:
            raise ValueError('Axis is one of %s' % ', '.join(cuts.DIFFUSE_AXES))
        if cuts.DIRECTIONS.index(d) not in cuts.AXIS_FITS[axes]:
            raise ValueError('the axis %s is for %s cuts' % (cuts.LABELS[axes], 'vertical' if d == 'Pix H' else
                                                             'horizontal'))
        try:
            rows = parse_range(settings.get('cut_range'))
        except ValueError as e:
            raise ValueError('Range: %s' % e) from None
        if d == 'Pix H' and rows is None:
            raise ValueError('Range: type the rows of a horizontal cut (lo:hi)')

    def busy_text(self, scans, settings):
        return 'Making the GIOXS profiles of %s (%d scan%s)…' % (series_label(scans), len(scans),
                                                                 '' if len(scans) == 1 else 's')

    def job_kwargs(self):
        """The SPEC file the recipe names, taken in the GUI thread when the reduction starts
        (base.ExperimentModel.reduce): the job reads only its arguments."""
        return dict(spec=self.spec)

    def job(self, exp, scans, settings, progress=None, spec=None):
        return gixos_job(exp, scans, settings, progress, spec=spec)

    # ---- saving
    def items(self, st=None):
        """(workbook kind, item with its 'recipe') of the result on show (ruling 5): each group's GIOXS profile
        (kind 'gioxs', lss_core.gioxs.items, with the recipe lss_core.gioxs.script wrote) and the diffuse cut as the
        window's cut item (CUT_KIND, lss_core.gid.cut_item, labelled as the window's summed cut, with the recipe
        lss_core.cuts.script wrote); a cut that failed is not saved. base.ExperimentModel.save writes them (once per
        scans and settings with ``auto``). Every number comes from the result, which carries what it was made with,
        so ``st`` is not read."""
        from lss_core import gid as gidmod
        from lss_core import gioxs as gioxsmod
        r = self.result
        if r is None:
            return []
        out = [('gioxs', it) for it in gioxsmod.items(r.gioxs, r.gioxs_recipe)]
        if r.cut is not None and r.cut_recipe:
            d, rng, axes = r.cut_args
            out.append((CUT_KIND, dict(gidmod.cut_item(r.scans, d, range_text(rng), r.cut.cuts[0], axes=axes,
                                                       label=CUT_LABEL), recipe=r.cut_recipe)))
        return out

    def export_stem(self):
        """The stem Export offers: '<SPEC name>_gixos_S<scans>' in the output folder (never beside the data, nor in
        the working directory): ``out_dir``, else the layout's own folder for the file (base.default_out_dir).
        ValueError, with a sentence, with no file open."""
        if not self.spec:
            raise ValueError('open a SPEC file first: there is no output folder')
        folder = self.out_dir or base.default_out_dir(self.spec)
        scans = base.scans_text(self.scans).replace(', ', '_')
        return os.path.join(folder, '%s_gixos_S%s' % (os.path.basename(self.spec), scans))

    def export(self, stem):
        """The result on show as files: the GIOXS profiles as the window's GIOXS Export (lss_core.gioxs.save:
        ``<stem>_frame<a>-<b>_gio.txt`` per group, ``<stem>_bg_gio.txt`` for the background) and the diffuse cut as
        the window's cut Export (lss_core.cuts.save: ``<stem>_S# <first scan>_sumcut.txt``); a cut that failed is
        not written. Returns the paths written."""
        from lss_core import cuts
        from lss_core import gioxs as gioxsmod
        r = self.result
        if r is None:
            raise ValueError('reduce first: there is nothing to export')
        stem = base.export_stem(stem, EXPORT_ENDINGS)               # 'x_gio.txt' chosen: not 'x_gio.txt_frame…_gio.txt'
        paths = gioxsmod.save(stem, r.gioxs)
        if r.cut is not None:
            paths += cuts.save(stem + '_', r.cut.cuts, r.cut.labels, r.cut.summed_label)
        return paths


def status_text(m):
    """What a page says under its controls: what to do, what runs, a failure; '' when a result is on show."""
    from lss_core import progress as progressmod
    if m.exp is None or not m.scans:
        return 'Choose scans: select them in the list and press Use selected'
    if m.running:
        return STOPPING if m.stopping() else 'Making the GIOXS profiles… Stop ends it'
    if isinstance(m.error, progressmod.Cancelled):
        return STOPPED
    if m.error is not None:
        return str(m.error)
    return ''


def range_text(rng):
    """'lo:hi' of a cut's range, each end the shortest text that reads back as the same float (repr), a whole number
    without its '.0' ('43:51', as the window writes it): the saved label names the band the recipe remakes."""
    def end(v):
        r = repr(float(v))
        return r[:-2] if r.endswith('.0') else r
    return '%s:%s' % (end(rng[0]), end(rng[1]))


def band_text(band):
    """'lo–hi' of a band of columns (or rows): the first and last it sums, as lss_core.gioxs.band_columns takes them
    (a band (42.3, 50.3) about a fractional direct beam reads '42–50', the columns summed)."""
    from lss_core import gioxs as gioxsmod
    return '%d–%d' % gioxsmod.band_columns(band)


def provenance(model):
    """The one line under the result: the series, how it was made (the settings it was made with), saved."""
    r = model.result
    st = model.made_settings if r is not None and model.made_settings is not None else model.settings
    bits = [model.label or series_label(model.scans)]
    if r is not None:
        g = r.gioxs
        bits.append('Experiment.gioxs, columns %s%s, %s, %d point%s averaged' % (
            band_text(g.band), '' if st.get('band') is not None else ' (the direct beam ± 4)',
            'all frames in one group' if g.aveframe is None else '%d frames a group' % g.aveframe,
            g.avepoint, '' if g.avepoint == 1 else 's'))
        bits.append('background S# %s' % base.scans_text(sorted(r.background)) if r.background else NO_BACKGROUND)
        if r.cut_args:
            from lss_core import cuts
            d, rng, axes = r.cut_args
            bits.append('cut %s %s against %s' % ('columns' if d == 'Pix V' else 'rows', band_text(rng),
                                                  cuts.LABELS.get(axes, axes).split(' (')[0]))
    if model.last_saved and model.current():
        bits.append('saved %s' % model.last_saved)
    return ' · '.join(bits)


class SeriesBox(base.SeriesBox):
    """GIXOS's Input group: no routed series; the scans and the background chosen in the every-scan list, always
    shown here (ruling 1), or typed."""

    def __init__(self, model):
        super().__init__(model, KINDS, 'gixos', title='Input', selector='always', background=True)
        self.scanList.setToolTip('Every scan of the open SPEC file: select the sample scans and press Use selected '
                                 '(Scans), or the background scans and press Use selected as background '
                                 '(Background). Shown here whatever View > Every scan in Input says: GIXOS has no '
                                 'routed series. A row\'s tooltip holds its whole command')


# ---------------------------------------------------------------- Raw data
def frame_job(exp, scans):
    """Experiment.gioxs_frame of ``scans``, in the page's worker thread (only the arguments are read)."""
    return exp.gioxs_frame(list(scans))


class RawPage(QWidget):
    """GIXOS & diffuse › Raw data: the mean frame of the scans on show (Experiment.gioxs_frame: each frame normalised
    as Experiment.gioxs reads it), log colour, the direct beam's column marked, the column band the profiles and the
    cut sum as a span dragged on the frame (ruling 3: GID's settings, base.band_selector), and Monc and the absorber
    per frame. The frames are read in a worker of the page's own, once per series. A band dragged reduces again; a
    left double-click puts the default band (the direct beam ± 4) back."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('gixosRawPage')
        self.history = None               # no session history list here (the window's load_session reads it)
        self.frame, self.frame_for, self.frame_error = None, None, None
        self.running = False              # gioxs_frame in flight
        self.running_for = None
        self.selector = None              # the band on the frame (make_selector); None with no frame
        self._shown = None                # the selector's extents as show_band set them (a release there: a click)
        self._drawn = None                # ((band, default), log) the frame was drawn with
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('GIXOS & diffuse · Raw data', 'The mean Pilatus frame of the scans on show, with the '
                                 'direct beam\'s column, the column band and the monitor')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        box = QGroupBox('Frame')
        f = QFormLayout(box)
        self.log = QCheckBox('Log scale')
        self.log.setObjectName('gixosRawLogCheckBox')
        self.log.setToolTip('The mean frame on a log colour scale (display only)')
        f.addRow(self.log)
        lv.addWidget(box)
        self.geometry = QLabel('')
        self.geometry.setObjectName('gixosRawGeometryLabel')
        self.geometry.setWordWrap(True)
        self.geometry.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.geometry.setToolTip('The frames averaged, the direct beam\'s pixel (the SPEC header\'s DBPos) and the '
                                 'column band the GIOXS profiles and the vertical cut sum')
        lv.addWidget(self.geometry)
        self.provenance = QLabel('')
        self.provenance.setObjectName('gixosRawProvenanceLabel')
        self.provenance.setWordWrap(True)
        self.provenance.setToolTip('The series, the call and settings the result on show was made with (its '
                                   'background, or none: nothing subtracted), and the diffuse cut\'s band and x '
                                   'axis (Experiment.cut; β − α by default, as the layout\'s "I against β − α at '
                                   'each Qz"). ' + CUT_BAND)
        lv.addWidget(self.provenance)
        self.status = QLabel('')
        self.status.setObjectName('gixosRawStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        c1, self.figF, self.canF = figure_card('The mean frame and the column band', height=300)
        c1.setObjectName('gixosRawFrameCard')
        c1.setToolTip('The mean of the frames of the scans on show, each per Monc times its absorber factor and Monc '
                      'gain (Experiment.gioxs_frame, as Experiment.gioxs reads them), in pixels; dashed, the direct '
                      'beam\'s column (DBPos). The column band the profiles and the vertical cut sum: drag across '
                      'the frame to set it (a drag inside the band makes a new band; drag an edge to resize it), '
                      'double-click to put the default back (the direct beam ± 4 columns, dotted). A drag narrower '
                      'than one column is a click and changes nothing. With the toolbar\'s zoom or pan on, a drag '
                      'zooms or pans instead')
        rv.addWidget(c1, 3)
        c2, self.figM, self.canM = figure_card('Monc and the absorber, frame by frame', height=140)
        c2.setObjectName('gixosRawMonitorCard')
        c2.setToolTip('The monitor count (Monc) of each frame and its absorber number, as the SPEC file gives them')
        rv.addWidget(c2, 1)
        h.addWidget(right, 1)
        self.log.toggled.connect(self.log_changed)
        self._dbl = self.canF.mpl_connect('button_press_event', self.frame_double_clicked)
        model.seriesChanged.connect(self.series_changed)
        model.settingsChanged.connect(self.sync)
        model.reduced.connect(self.show_state)
        model.busy.connect(self.show_state)
        model.saved.connect(self.show_state)
        self.sync()
        self.draw_all()

    def showEvent(self, ev):
        super().showEvent(ev)
        self.load()

    def series_changed(self):
        self.frame, self.frame_for, self.frame_error = None, None, None
        self.draw_all()
        if self.isVisible():
            self.load()

    def sync(self):
        """The controls follow the settings: a Log scale changed on another page, or another band, redraws the frame
        once the event that changed it is done (QTimer, 0 ms: a band set by a drag is set inside the selector's own
        release, which must not lose its axes)."""
        on = bool(self.model.settings.get('log', True))
        if self.log.isChecked() != on:
            self.log.blockSignals(True)
            self.log.setChecked(on)
            self.log.blockSignals(False)
        if self.frame is not None and self._drawn != (self.band_on_show(), on):
            QTimer.singleShot(0, self.draw_frame)

    def log_changed(self, on):
        self.model.change(log=bool(on))

    def band_on_show(self):
        """(band, default) the frame shows: the band set (a drag), else the frame's default band; None with no
        frame."""
        if self.frame is None:
            return None
        band = self.model.settings.get('band')
        if band is None:
            return (tuple(float(v) for v in self.frame.band), True)
        return (tuple(float(v) for v in band), False)

    def _key(self):
        m = self.model
        return (m.exp, tuple(m.scans)) if m.exp is not None and m.scans else None

    def load(self):
        """Read the frames of the series on show (frame_job) unless they are read or being read; while another
        series' are read, this one is read once they land. Returns whether a read started."""
        key = self._key()
        if key is None or (self.frame_for == key and (self.frame is not None or self.frame_error is not None)):
            return False
        if self.running:
            return False
        self.running, self.running_for = True, key
        exp, scans = key[0], list(key[1])
        w = Worker(lambda: frame_job(exp, scans))
        w.key = key
        w.done.connect(self._frame_done)        # a slot, not a lambda: the page may go first
        w.start()
        self.draw_all()
        return True

    @pyqtSlot(object)
    def _frame_done(self, out):
        w = self.sender()
        self.running = False
        if w is None or w.key != self._key():           # another series or file meanwhile: dropped
            if self.isVisible():
                self.load()
            self.draw_all()
            return
        self.frame_for = w.key
        if isinstance(out, Exception):
            self.frame, self.frame_error = None, out
        else:
            self.frame, self.frame_error = out, None
        self.draw_all()

    def show_state(self, *_a):
        """The status and the provenance line follow the model (a run started, landed, failed or saved)."""
        self.provenance.setText(provenance(self.model) if self.model.scans else '')
        self.status.setText(self.status_line())

    def status_line(self):
        m = self.model
        if m.exp is None or not m.scans:
            return status_text(m)
        if self.running:
            return 'Reading the frames…'
        if self.frame_error is not None:
            return 'The frames could not be read: %s' % self.frame_error
        return status_text(m)

    def draw_all(self):
        self.show_state()
        self.draw_frame()
        self.draw_monitor()

    def draw_frame(self):
        from matplotlib.colors import LogNorm
        from lss_core import gioxs as gioxsmod
        if self.selector is not None:              # its axes go with clf: its canvas events go with them
            self.selector.disconnect_events()
            self.selector, self._shown = None, None
        self.figF.clf()
        ax = self.figF.add_subplot(111)
        fv = self.frame
        if fv is None:
            message_on(ax, self.status_line() or 'Reading the frames…')
            self.geometry.setText('')
            self._drawn = None
            self.canF.draw_idle()
            return
        img = np.asarray(fv.image, float)
        nrows, ncols = img.shape
        pos = img[np.isfinite(img) & (img > 0)]
        norm = LogNorm(vmin=float(pos.min()), vmax=float(pos.max())) if (
            self.model.settings.get('log', True) and pos.size and pos.max() > pos.min()) else None
        ax.imshow(np.where(img > 0, img, np.nan) if norm is not None else img, norm=norm, cmap='viridis',
                  aspect='auto', interpolation='nearest', extent=(-0.5, ncols - 0.5, nrows - 0.5, -0.5))
        ax.axvline(fv.beam[0], color='r', ls='--', lw=0.8)
        ax.plot([fv.beam[0]], [fv.beam[1]], 'r+', ms=8)
        band, default = self.band_on_show()
        if default:
            first, last = gioxsmod.band_columns(band)           # the columns summed (a fractional beam: truncated)
            for v in (first - 0.5, last + 0.5):                 # the default band's edges, the selector hidden
                ax.axvline(v, color='w', ls=':', lw=0.8)
        ax.set_xlim(-0.5, ncols - 0.5)
        ax.set_ylim(nrows - 0.5, -0.5)
        ax.set_xlabel('column (pixel)')
        ax.set_ylabel('row (pixel)')
        ax.set_title('Mean of %d frame%s' % (len(fv.frames), '' if len(fv.frames) == 1 else 's'), fontsize=8)
        self._drawn = ((band, default), bool(self.model.settings.get('log', True)))
        self.geometry.setText(
            'Mean of %d frames of %s; direct beam column %.1f, row %.1f (DBPos); band columns %s (%s)'
            % (len(fv.frames), series_label(sorted({fr.scan for fr in fv.frames})), fv.beam[0], fv.beam[1],
               band_text(band), 'the direct beam ± 4' if default else 'dragged'))
        self.make_selector(ax)
        self.canF.draw_idle()

    def make_selector(self, ax):
        """The band as a span on the frame's axes (base.band_selector: GID's settings), made again with the axes."""
        # a matplotlib callback, not a slot connected to a worker's signal (the @pyqtSlot rule is about those)
        self.selector = base.band_selector(ax, self.span_selected, 'horizontal', dict(facecolor='w', alpha=0.25))
        self.show_band()

    def show_band(self):
        """The selector shows the band on show, at its columns' outer edges; hidden while that band is the default,
        so that no hidden edge is grabbed and a press anywhere starts a new band (the dotted lines still mark it)."""
        s = self.selector
        on = self.band_on_show()
        if s is None or on is None:
            return
        from lss_core import gioxs as gioxsmod
        band, default = on
        first, last = gioxsmod.band_columns(band)               # the columns summed, at their outer edges
        s.extents = (first - 0.5, last + 0.5)
        self._shown = tuple(float(v) for v in s.extents)
        s.set_visible(not default)
        self.canF.draw_idle()

    def span_selected(self, lo, hi):
        """A drag ended: the columns whose centres it covers, its ends kept on the frame (gidpeaks.clamp_band), into
        the model's band, which reduces again. Narrower than one column, or a release on the band as shown (a press on
        an edge let go without a move): a click, nothing changes, and the band on show is shown again after the
        selector's own release is done (QTimer, 0 ms: on a zero span matplotlib hides the selector after calling
        this)."""
        from lss_core import gidpeaks
        fv = self.frame
        if fv is None:
            return
        lo, hi = sorted((float(lo), float(hi)))
        if hi - lo < 1.0 or (lo, hi) == self._shown:
            QTimer.singleShot(0, self.show_band)
            return
        ncols = fv.shape[1]
        kept = gidpeaks.clamp_band((lo, hi), (-0.5, ncols - 0.5))
        if kept is None or kept[1] - kept[0] < 1.0:
            QTimer.singleShot(0, self.show_band)
            return
        band = (float(math.ceil(kept[0])), float(math.floor(kept[1])))     # the centres inside: a whole column
        self.model.change(band=band)
        QTimer.singleShot(0, self.show_band)       # at its columns' edges (the same columns again: not redrawn)

    def frame_double_clicked(self, event):
        """A left double-click on the frame: the default band again (the direct beam ± 4). Not while the toolbar's
        zoom or pan holds the canvas's widget lock (the mouse is theirs then)."""
        if not base.band_double_click(event, self.canF) or self.frame is None:
            return
        self.model.change(band=None)

    def draw_monitor(self):
        self.figM.clf()
        am = self.figM.add_subplot(111)
        fv = self.frame
        if fv is None:
            message_on(am, self.status_line() or 'No frames')
        else:
            n = np.arange(1, len(fv.frames) + 1)
            am.plot(n, [fr.monitor for fr in fv.frames], 'o-', ms=3, lw=0.8, color='C0')
            am.set_ylabel('Monc')
            ab = am.twinx()
            ab.step(n, [fr.absorber for fr in fv.frames], where='mid', color='C3', lw=0.8)
            ab.set_ylabel('absorber', color='C3')
            am.set_xlabel('frame')
        self.canM.draw_idle()


# ---------------------------------------------------------------- Reduce & fit
def axes_for(direction):
    """The diffuse axes a cut in ``direction`` can take (lss_core.cuts.AXIS_FITS): β, β − α and Qz for a vertical
    cut, Qxy for a horizontal one."""
    from lss_core import cuts
    d = cuts.DIRECTIONS.index(direction)
    return [a for a in cuts.DIFFUSE_AXES if d in cuts.AXIS_FITS[a]]


class ReducePage(QWidget):
    """GIXOS & diffuse › Reduce & fit: the GIOXS profiles of the scans on show against Qz on a log scale, each group
    labelled as the window's legend ('F #a-b'), with the background's profile (Experiment.gioxs); the diffuse cut,
    vertical in the column band (against β, β − α or Qz) or horizontal in a typed band of rows (against Qxy), with
    the background subtracted (Experiment.cut, summed); the settings (Average frames, Average points, Direction,
    Axis, Range), Reduce and Stop, Save and Export; and a card saying what waits for a method (F104). Saved by
    itself once per series, settings and file."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('gixosReducePage')
        self.history = None
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('GIXOS & diffuse · Reduce & fit', 'The GIOXS profiles against Qz and the diffuse '
                                 'cut, with the background subtracted (Experiment.gioxs, Experiment.cut)')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        box = QGroupBox('GIOXS')
        box.setToolTip('Experiment.gioxs, as the main window\'s GIOXS dialog, with these settings; the column band is '
                       'dragged on Raw data (the default: the direct beam\'s column ± 4)')
        f = QFormLayout(box)
        self.aveFrameEdit = QLineEdit()
        self.aveFrameEdit.setObjectName('gixosReduceAveFrameLineEdit')
        self.aveFrameEdit.setPlaceholderText('all in one group')
        self.aveFrameEdit.setToolTip('Frames averaged into each profile, in order (the dialog\'s Average frames); '
                                     'the last group takes what is left. Empty: all the frames in one group, the '
                                     'dialog\'s default')
        f.addRow('Average frames', self.aveFrameEdit)
        self.avePointSpin = QSpinBox()
        self.avePointSpin.setObjectName('gixosReduceAvePointSpinBox')
        self.avePointSpin.setRange(1, 999)
        self.avePointSpin.setKeyboardTracking(False)
        self.avePointSpin.setToolTip('Neighbouring points averaged along Qz (the dialog\'s Average points). Their '
                                     'errors are carried exactly, the background\'s part included, as the window '
                                     'carries them since #448 (the fix that made the average\'s error exact). 1, '
                                     'the default: none averaged')
        f.addRow('Average points', self.avePointSpin)
        lv.addWidget(box)
        box = QGroupBox('Cut')
        box.setToolTip('Experiment.cut of the scans on show, the frames summed (the window\'s Sum), with the same '
                       'background subtracted from each frame first. ' + CUT_BAND)
        f = QFormLayout(box)
        self.directionCombo = QComboBox()
        self.directionCombo.setObjectName('gixosReduceDirectionComboBox')
        self.directionCombo.addItem('Vertical', 'Pix V')
        self.directionCombo.addItem('Horizontal', 'Pix H')
        self.directionCombo.setToolTip('Vertical (Pix V): the column band the profiles sum, along the rows. '
                                       'Horizontal (Pix H): the rows typed in Range, along the columns')
        f.addRow('Direction', self.directionCombo)
        self.axisCombo = QComboBox()
        self.axisCombo.setObjectName('gixosReduceAxisComboBox')
        self.axisCombo.setToolTip('The cut\'s x axis, one of Experiment.cut\'s diffuse-scattering axes: β (the exit '
                                  'angle), β − α (α from Qz, so the specular row is at 0; the default, as the '
                                  'layout\'s "I against β − α") or Qz for a vertical cut, Qxy for a horizontal one. '
                                  'The axis changes x only, not the intensities')
        f.addRow('Axis', self.axisCombo)
        self.rangeEdit = QLineEdit()
        self.rangeEdit.setObjectName('gixosReduceRangeLineEdit')
        self.rangeEdit.setToolTip('The pixel rows (lo:hi) a horizontal cut sums. A vertical cut sums the column band '
                                  'of the profiles (dragged on Raw data), so this is off for it. No default: type '
                                  'the rows. ' + CUT_BAND)
        f.addRow('Range', self.rangeEdit)
        row = QHBoxLayout()
        self.reduceButton = QPushButton('Reduce')
        self.reduceButton.setObjectName('gixosReduceReducePushButton')
        self.reduceButton.setToolTip('Make the profiles and the cut again with the settings on show (a page put on '
                                     'show does it by itself)')
        self.stopButton = QPushButton('Stop')
        self.stopButton.setObjectName('gixosReduceStopPushButton')
        self.stopButton.setToolTip('End the profiles and the cut being made: they stop before the next frame is read '
                                   '(a sample frame, a background frame or a frame of the cut); the profiles and plots '
                                   'on show stay')
        row.addWidget(self.reduceButton)
        row.addWidget(self.stopButton)
        f.addRow(row)
        lv.addWidget(box)
        box = QGroupBox('Save')
        f = QFormLayout(box)
        self.saveButton = QPushButton('Save')
        self.saveButton.setObjectName('gixosReduceSavePushButton')
        self.saveButton.setToolTip('Save the profiles (kind gioxs, one per group) and the cut (the window\'s cut item) '
                                   'into the workbook in the output folder again, as your own copy (each result is '
                                   'saved by itself once per series, settings and file already), each with its '
                                   'recipe. The cut\'s saved label names its band as typed. ' + CUT_BAND)
        self.exportButton = QPushButton('Export…')
        self.exportButton.setObjectName('gixosReduceExportPushButton')
        self.exportButton.setToolTip('Write the profiles as the window\'s GIOXS Export (_frame<a>-<b>_gio.txt, '
                                     '_bg_gio.txt for the background) and the cut as its cut Export (_sumcut.txt); '
                                     'offered in the output folder, never beside the data')
        f.addRow(self.saveButton)
        f.addRow(self.exportButton)
        lv.addWidget(box)
        self.provenance = QLabel('')
        self.provenance.setObjectName('gixosReduceProvenanceLabel')
        self.provenance.setWordWrap(True)
        self.provenance.setToolTip('The series, the call and settings the result on show was made with (its '
                                   'background, or none: nothing subtracted), the cut\'s band and x axis, and its '
                                   'workbook id once saved. ' + CUT_BAND)
        lv.addWidget(self.provenance)
        self.status = QLabel('')
        self.status.setObjectName('gixosReduceStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        c1, self.figG, self.canG = figure_card('The GIOXS profiles against Qz', height=240)
        c1.setObjectName('gixosReduceGioxsCard')
        c1.setToolTip('Each group\'s profile ± its error (Experiment.gioxs: the mean frame of the group summed over '
                      'the column band, minus the background\'s profile), labelled as the window\'s legend (F #first-'
                      'last frame); the background\'s own profile when one is subtracted, summed on the same rows '
                      'and drawn on the same Qz (the sample frames\' geometry, whatever incidence the background '
                      'records). Qz from the header distance, as the window. Log y: points at or below zero are not '
                      'drawn')
        rv.addWidget(c1, 3)
        c2, self.figC, self.canC = figure_card('The diffuse cut', height=200)
        c2.setObjectName('gixosReduceCutCard')
        c2.setToolTip('The cut ± its error (Experiment.cut, the frames summed, the background subtracted from each '
                      'frame first): vertical in the column band, or horizontal in the rows typed, against the axis '
                      'chosen. ' + CUT_BAND)
        rv.addWidget(c2, 2)
        self.waiting = QGroupBox('Waiting for a method (F104)')
        self.waiting.setObjectName('gixosReduceWaitingCard')
        self.waiting.setToolTip(WAITING_TIP)
        wv = QVBoxLayout(self.waiting)
        self.waitingLabel = QLabel('\n'.join('• %s' % w for w in WAITING))
        self.waitingLabel.setObjectName('gixosReduceWaitingLabel')
        self.waitingLabel.setToolTip(WAITING_TIP)
        wv.addWidget(self.waitingLabel)
        rv.addWidget(self.waiting)
        h.addWidget(right, 1)
        self.aveFrameEdit.editingFinished.connect(self.aveframe_typed)
        self.avePointSpin.valueChanged.connect(self.avepoint_changed)
        self.directionCombo.currentIndexChanged.connect(self.direction_changed)
        self.axisCombo.currentIndexChanged.connect(self.axis_changed)
        self.rangeEdit.editingFinished.connect(self.range_typed)
        self.reduceButton.clicked.connect(model.reduce)
        self.stopButton.clicked.connect(model.stop_clicked)
        self.saveButton.clicked.connect(self.save)
        self.exportButton.clicked.connect(self.export)
        model.reduced.connect(self.show_result)
        model.busy.connect(self.show_state)
        model.saved.connect(self.show_provenance)
        model.seriesChanged.connect(self.series_changed)
        model.settingsChanged.connect(self.sync)
        self.sync()
        self.show_result()

    def showEvent(self, ev):
        super().showEvent(ev)
        self.model.ensure()

    def series_changed(self):
        self.show_result()
        if self.isVisible():
            QTimer.singleShot(0, self.model.ensure)     # after a chooser's own reduce: once, not twice

    # ---- the settings
    def sync(self):
        """The controls follow the settings (changed here or on another page)."""
        st = self.model.settings
        af = st.get('aveframe')
        if not self.aveFrameEdit.hasFocus():
            self.aveFrameEdit.setText('' if af is None else str(int(af)))
        d = st.get('direction') or 'Pix V'
        self.avePointSpin.blockSignals(True)
        self.avePointSpin.setValue(int(st.get('avepoint') or 1))
        self.avePointSpin.blockSignals(False)
        self.directionCombo.blockSignals(True)
        self.directionCombo.setCurrentIndex(max(0, self.directionCombo.findData(d)))
        self.directionCombo.blockSignals(False)
        from lss_core import cuts
        self.axisCombo.blockSignals(True)
        self.axisCombo.clear()
        for a in (axes_for(d) if d in DIRECTIONS else []):
            self.axisCombo.addItem(cuts.LABELS.get(a, a).split(' (')[0], a)
        self.axisCombo.setCurrentIndex(max(0, self.axisCombo.findData(st.get('axes'))))
        self.axisCombo.blockSignals(False)
        horizontal = d == 'Pix H'
        self.rangeEdit.setEnabled(horizontal)
        self.rangeEdit.setPlaceholderText('rows lo:hi' if horizontal else 'the column band')
        if not self.rangeEdit.hasFocus():
            self.rangeEdit.setText(str(st.get('cut_range') or ''))

    def aveframe_typed(self):
        """Average frames typed: a whole number from 1, or empty (all the frames in one group)."""
        t = self.aveFrameEdit.text().strip()
        if not t:
            self.model.change(aveframe=None)
            return
        try:
            v = int(t)
            if v < 1:
                raise ValueError
        except ValueError:
            af = self.model.settings.get('aveframe')
            self.aveFrameEdit.setText('' if af is None else str(int(af)))
            self.status.setText('Average frames: a whole number from 1, or empty for all the frames in one group '
                                '(not %r)' % t)
            return
        self.model.change(aveframe=v)

    def avepoint_changed(self, v):
        self.model.change(avepoint=int(v))

    def direction_changed(self, *_a):
        """Another direction: the axis kept where it fits that direction, else the default's (β − α) for a vertical
        cut and Qxy, the one there is, for a horizontal one."""
        d = self.directionCombo.currentData()
        fits = axes_for(d)
        axes = self.model.settings.get('axes')
        if axes not in fits:
            axes = DEFAULTS['axes'] if DEFAULTS['axes'] in fits else fits[0]
        self.model.change(direction=d, axes=axes)

    def axis_changed(self, *_a):
        a = self.axisCombo.currentData()
        if a is not None:
            self.model.change(axes=a)

    def range_typed(self):
        self.model.change(cut_range=self.rangeEdit.text().strip())

    # ---- Save and Export
    def save(self):
        try:
            self.model.save(auto=False)
        except Exception as e:                     # noqa: BLE001 (said)
            self.status.setText('Not saved: %s' % e)

    def export(self):
        try:
            start = self.model.export_stem()
        except ValueError as e:
            self.status.setText('Not exported: %s' % e)
            return
        stem = QFileDialog.getSaveFileName(self, 'Export the GIOXS profiles and the cut (a stem)', start)[0]
        if stem:
            self.export_to(stem)

    def export_to(self, stem):
        try:
            os.makedirs(os.path.dirname(stem) or '.', exist_ok=True)
            paths = self.model.export(stem)
        except Exception as e:                     # noqa: BLE001 (said)
            self.status.setText('Not exported: %s' % e)
            return []
        self.status.setText('Exported %d files: %s' % (len(paths), ', '.join(os.path.basename(p) for p in paths)))
        return paths

    # ---- the state and the drawing
    def show_provenance(self, *_a):
        """A save: the provenance line names its id."""
        self.provenance.setText(provenance(self.model) if self.model.scans else '')

    def show_state(self, *_a):
        """A run started, queued or stopping (``busy``): the status, buttons and provenance only; the cards are
        drawn when a result lands (``reduced``). With no result on show the cards' message follows."""
        m = self.model
        r = m.result
        self.status.setText(status_text(m))
        self.stopButton.setEnabled(bool(m.running) and not m.stopping())
        self.reduceButton.setEnabled(m.exp is not None and bool(m.scans))
        self.saveButton.setEnabled(r is not None)
        self.exportButton.setEnabled(r is not None)
        self.show_provenance()
        if r is None:
            self.draw_gioxs()
            self.draw_cut()

    def show_result(self, *_a):
        """A result landed (or an error, ``reduced``), or another series: everything drawn once. After a Stop or
        settings that cannot be read the result on show stays, and so do its plots."""
        self.show_state()
        if self.model.result is not None:          # show_state drew the cards' message already
            self.draw_gioxs()
            self.draw_cut()

    def draw_gioxs(self):
        from views import plot as V
        self.figG.clf()
        ax = self.figG.add_subplot(111)
        r = self.model.result
        if r is None:
            message_on(ax, self.status.text() or 'Choose scans')
            self.canG.draw_idle()
            return
        g = r.gioxs
        for k, (label, data) in enumerate(g.profiles):
            d = np.asarray(data, float)
            V.points(ax, d[:, 0], d[:, 1], d[:, 2], k=k, joined=True, log=True, label=label)
        if g.background is not None:
            b = np.asarray(g.background, float)
            V.points(ax, b[:, 0], b[:, 1], b[:, 2], k=len(g.profiles), joined=True, log=True, label='background')
        ax.set_yscale('log', nonpositive='mask')
        ax.set_xlabel('Qz (1/Å)')
        ax.set_ylabel('Intensity')
        ax.set_title('columns %s · %s' % (band_text(g.band), 'background subtracted' if g.background is not None
                                          else NO_BACKGROUND), fontsize=8)
        V.legend(ax)
        self.canG.draw_idle()

    def draw_cut(self):
        from lss_core import cuts
        from views import plot as V
        self.figC.clf()
        ax = self.figC.add_subplot(111)
        r = self.model.result
        if r is None:
            message_on(ax, self.status.text() or 'Choose scans')
        elif r.cut is None:
            message_on(ax, 'The cut could not be made: %s' % r.cut_error)
        else:
            d, rng, axes = r.cut_args
            c = np.asarray(r.cut.cuts[0], float)
            V.points(ax, c[:, 0], c[:, 1], c[:, 2], k=0, joined=True, label=CUT_LABEL)
            ax.set_xlabel(cuts.axis_label(d, axes))
            ax.set_ylabel('I, %s %s' % ('columns' if d == 'Pix V' else 'rows', band_text(rng)))
            ax.set_title('background subtracted' if r.background else NO_BACKGROUND, fontsize=8)
        self.canC.draw_idle()


# ---------------------------------------------------------------- Dynamics
TIMES = (('Clock', 'clock'), ('Exposure', 'exposure'))       # Experiment.diffuse_track's time= (as burn's)
SUMMARY_TIP = ('The trend comparison\'s summary (lss_core.trends.compare with its defaults: the models by AICc, a 5 % '
               'change at 95 % confidence), fitted with the frames\' own errors without the background\'s part, which '
               'every frame shares; below, once a track is on show, how the times were read')


@dataclasses.dataclass
class TrackOut:
    """A Dynamics run: the scans and keywords it was made with, and its lss_core.gioxs.Track."""
    scans: list
    kw: dict
    track: object


def track_job(exp, scans, kw):
    """Experiment.diffuse_track of ``scans`` with the keywords ``kw`` (the band, direction, background scans and time
    axis the page read in the GUI thread), in the page's worker thread (only the arguments are read): the background
    scans become every frame of theirs on disk, as Reduce & fit's job takes them (``background_points``)."""
    bg = background_points(exp, kw.get('background'))
    return TrackOut(list(scans), dict(kw), exp.diffuse_track(list(scans), kw.get('band'), background=bg,
                                                             direction=kw['direction'], time=kw['time']))


class DynamicsPage(base.DynamicsBase):
    """GIXOS & diffuse › Dynamics: the band's background-subtracted intensity frame by frame against time
    (Experiment.diffuse_track: each frame's cut with the background, summed over its points; ruling 4), with the
    trend models of lss_core.trends.compare at its own defaults (no verdict of the page's own). The series, band,
    direction and background are those on show (the model's); the time axis is the page's. Run runs it in the page's
    own worker; it is saved once per series and recipe (kind 'other', with its trends, lss_core.gioxs.track_items).
    The run, its queue and the save once are base.DynamicsBase's."""

    WHAT = 'The track'
    CHOOSE = 'Choose scans: select them in the list and press Use selected'
    BUSY = 'Summing the band of %s frame by frame…'
    KW_ERROR = '%s'

    def __init__(self, model):
        super().__init__()
        self.init_runs(model)
        self.setObjectName('gixosDynamicsPage')
        self._picked = None               # (Experiment, scans) of the series the result drawn is of
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('GIXOS & diffuse · Dynamics', 'The band\'s intensity frame by frame against time, '
                                 'with the background subtracted (Experiment.diffuse_track)')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        box = QGroupBox('Track')
        box.setToolTip('Each frame of the scans on show cut alone in the band of Reduce & fit (the column band dragged '
                       'on Raw data for a vertical cut, the rows typed for a horizontal one), the background '
                       'subtracted, and its points summed (Experiment.diffuse_track). ' + CUT_BAND)
        f = QFormLayout(box)
        self.timeCombo = QComboBox()
        self.timeCombo.setObjectName('gixosDynamicsTimeComboBox')
        for text, key in TIMES:
            self.timeCombo.addItem(text, key)
        self.timeCombo.setToolTip('Clock: the wall time at the middle of each frame, from the scans\' point times '
                                  '(or each scan\'s #D and the counts before), in seconds since the first frame '
                                  'began. Exposure: the counting time accumulated over the frames, at the middle of '
                                  'each, as the burn test\'s. Where the clock cannot be read, the counting time is '
                                  'used, and the notes say so')
        f.addRow('Time', self.timeCombo)
        self.runButton = QPushButton('Run')
        self.runButton.setObjectName('gixosDynamicsRunPushButton')
        self.runButton.setToolTip('Sum the band of every frame of the scans on show and fit the trend models to it '
                                  '(lss_core.trends.compare, with its own defaults); saved by itself once per series '
                                  'and settings')
        f.addRow(self.runButton)
        lv.addWidget(box)
        self.summary = QLabel('')
        self.summary.setObjectName('gixosDynamicsSummaryLabel')
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.summary.setToolTip(SUMMARY_TIP)
        lv.addWidget(self.summary)
        self.status = QLabel('')
        self.status.setObjectName('gixosDynamicsStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        c, self.fig, self.can = figure_card('The band against time, with its trends', height=360)
        c.setObjectName('gixosDynamicsCard')
        c.setToolTip('Each frame\'s band, the background subtracted, ± its whole error (its counting and monitor '
                     'parts, the background\'s included), against time; the trend models fitted (the best thick). '
                     'The background\'s part of the error is the same in every frame (one background is subtracted '
                     'from all), so the trends are fitted without it. The band is the cut\'s. ' + CUT_BAND)
        h.addWidget(c, 1)
        self.runButton.clicked.connect(self.run)
        self.timeCombo.currentIndexChanged.connect(self.settings_changed)
        model.seriesChanged.connect(self.series_changed)
        model.settingsChanged.connect(self.settings_changed)
        self.series_changed()

    def scans(self):
        """The series on show (the model's): GIXOS has no routed series to pick from."""
        return list(self.model.scans)

    def series_changed(self):
        """Another series on show (or another file): the result drawn goes, unless it is of this series still; a run
        in flight lands saved, not drawn (base.DynamicsBase._done)."""
        if self._picked != (self.model.exp, self.scans()):
            self.series_picked()

    def series_picked(self, *_a):
        self._picked = (self.model.exp, self.scans())
        super().series_picked()

    def settings_changed(self, *_a):
        """Another band, direction, background or time axis: a result drawn with others goes."""
        if self.result is None:
            return
        try:
            same = self.result.kw == self.kwargs()
        except ValueError:
            same = False
        if not same:
            self.series_picked()

    def kwargs(self):
        """The run's keywords from what is on show: the model's band (None: the direct beam ± 4), direction, rows
        (a horizontal band) and background scans, checked as Reduce & fit checks them, and the time axis here."""
        m = self.model
        st = m.settings
        m.check(st, self.scans())
        d = st.get('direction') or 'Pix V'
        band = st.get('band') if d == 'Pix V' else parse_range(st.get('cut_range'))
        bg = st.get('background')
        return dict(band=None if band is None else (float(band[0]), float(band[1])), direction=d,
                    background=tuple(sorted(int(s) for s in bg)) if bg else None, time=self.timeCombo.currentData())

    def job(self):
        return track_job

    def save(self, out, scans, kw):
        """The track ``out`` into the workbook in the output folder, once per series and recipe (kind 'other', with
        its trends: lss_core.gioxs.track_items); the window marks the Data dock's rows of the scans (``savedOf``).
        Returns its id."""
        from lss_core import gioxs as gioxsmod
        tr = out.track
        return self.save_once((tuple(scans), tr.recipe), scans, lambda: gioxsmod.track_items(tr))

    def draw_result(self, r):
        from lss_core import burn
        from lss_core import gioxs as gioxsmod
        tr = r.track
        ax = self.fig.add_subplot(111)
        col = burn.COLOURS['intensity']
        ax.errorbar(tr.t, tr.y, tr.sigma, fmt='o', color=col, ms=3, elinewidth=0.8, capsize=0, label='frames')
        c = tr.compare
        ok = np.isfinite(tr.t)
        if np.any(ok):
            tt = np.linspace(float(np.min(tr.t[ok])), float(np.max(tr.t[ok])), 300)
            for name, fit in c.fits.items():
                if fit.ok:
                    best = name == c.best
                    ax.plot(tt, fit(tt), burn.STYLES[name], color=col, lw=1.8 if best else 0.9,
                            alpha=1.0 if best else 0.45, label=name)
        ax.set_xlabel('Time %s (s)' % ('by the clock' if tr.time == 'clock' else 'under the beam'))
        ax.set_ylabel('I, the band summed')
        ax.set_title('%s · %s' % (gioxsmod.track_label(tr).split(', ', 1)[1],
                                  'background S# %s' % base.scans_text(sorted(tr.background)) if tr.background
                                  else NO_BACKGROUND), fontsize=8)
        ax.legend(fontsize=7, frameon=False)
        self.summary.setText(c.summary('s'))
        self.summary.setToolTip(SUMMARY_TIP + '\n\n' + '\n'.join(tr.notes + c.notes))

    def draw_message(self, text):
        """No result on show: the summary's tooltip loses the notes of the run that went."""
        self.summary.setToolTip(SUMMARY_TIP)
        super().draw_message(text)


# ---------------------------------------------------------------- Compare
COMPARE_KINDS = (('GIOXS profiles', 'gioxs'), ('Diffuse cuts', CUT_KIND))
COMPARE_KIND_TIP = ('Which saved results are listed, one kind at a time because a profile against Qz and a cut against '
                    'β − α or Qxy do not share an x axis. GIOXS profiles: the workbook\'s "gioxs" items (made here or by '
                    'the main window\'s GIOXS dialog). Diffuse cuts: every "line cut" item, those saved here and the '
                    'main window\'s own Line and Area Cuts alike, since both are the same kind in the workbook and '
                    'the workbook does not say which page made one; each is listed with the x axis it was saved with, '
                    'and a cut is only ever divided by one of the same axis, so a cut against pixels never meets one '
                    'against β − α. Items of the same axis whose x points differ are compared on the first ticked item\'s '
                    'points: the others are interpolated onto them (linearly), and the ratio is empty (NaN) outside the '
                    'x range both cover')


PROFILE_AXES = ('Qz (1/Å)', 'Intensity')       # the GIOXS profiles' axes, as the Reduce & fit page labels them


class ComparePage(base.ComparePage):
    """GIXOS & diffuse › Compare: the workbook's saved GIOXS profiles ('gioxs') or diffuse cuts ('line cut'), one kind
    at a time (a switch, as Fluorescence's XFNTR and EXAFS), ticked to overlay, with a linear ratio to the first ticked
    (base.ComparePage). A cut's x is the axis it was saved with (its settings), so cuts of different axes are drawn
    and named, never divided. Ticks are kept for each kind when the switch is moved."""

    def __init__(self, model):
        self.memory = {}                  # kind -> (ticked ids, ids seen) of the kind left
        super().__init__(model, 'gioxs', label=None, x_label='Qz (1/Å)', ratio='linear', prefix='gixos',
                         title='GIXOS & diffuse · Compare')

    def build_more(self):
        box = QGroupBox('Results')
        box.setObjectName('gixosCompareGroupBox')
        f = QFormLayout(box)
        self.kindCombo = QComboBox()
        self.kindCombo.setObjectName('gixosCompareKindComboBox')
        for text, key in COMPARE_KINDS:
            self.kindCombo.addItem(text, key)
        self.kindCombo.setToolTip(COMPARE_KIND_TIP)
        f.addRow('Kind', self.kindCombo)
        self.cards.insertWidget(0, box)
        self.kindCombo.currentIndexChanged.connect(self.kind_changed)

    def kind_changed(self, *_a):
        """The other kind: its saved items listed, with the ticks it had when it was left (new items come ticked)."""
        kind = self.kindCombo.currentData()
        if kind == self.kind:
            return
        self.memory[self.kind] = (set(self.ticked_ids()), set(self.seen))
        self.kind = kind
        ticked, seen = self.memory.get(kind, (set(), set()))
        self.seen = set(seen)
        self.refresh()
        self.list.blockSignals(True)
        for k in range(self.list.count()):
            it = self.list.item(k)
            if it.data(Qt.UserRole) in seen:
                it.setCheckState(Qt.Checked if it.data(Qt.UserRole) in ticked else Qt.Unchecked)
        self.list.blockSignals(False)
        self.draw()

    def item_axes(self, row):
        """A profile: its columns (Qz, I). A cut: the x axis it was saved with (settings' direction and axes: β − α,
        Qxy, pixels …) and I; a cut that names none keeps its columns."""
        if self.kind == CUT_KIND:
            try:
                st = json.loads(row.get('settings') or '{}')
                if isinstance(st, dict) and st.get('axes'):
                    return (cuts.axis_label(str(st.get('direction') or ''), str(st['axes'])), 'I')
            except (TypeError, ValueError):
                pass
        if self.kind == 'gioxs':                    # #639: named with its unit, as the Reduce & fit page does
            return PROFILE_AXES
        return base.item_columns(row)


PAGES = {'raw': RawPage, 'reduce': ReducePage, 'dynamics': DynamicsPage, 'compare': ComparePage}
Model = GIXOSModel                    # expgui/window.py's registry asks every experiment module for Model and PAGES
