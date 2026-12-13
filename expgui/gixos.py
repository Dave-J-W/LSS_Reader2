"""The experiment layout's GIXOS & diffuse experiment, functional (#399, part 4; the owner, 2026-12-10: every
experiment of the layout functional, GIXOS fourth). Its pages share one model (``GIXOSModel``) whose every number is
an lss_core call made in a worker thread (expgui/base.py's Worker):

- Input: no routing. The scans are chosen in the every-scan list, always shown here (the owner, 2026-12-12, on #595),
  and so is the background (ruling 1 of the plan): "Use selected" fills Scans, "Use selected as background" fills
  Background; an empty Background means no subtraction;
- Raw data: the mean frame of the scans on show (Experiment.gioxs_frame: the frames normalised as Experiment.gioxs
  reads them), the direct beam's column, the column band as a span dragged on the frame (ruling 3), and Monc and the
  absorber per frame.

The model's job makes the GIOXS profiles (Experiment.gioxs, the main window's GIOXS dialog moved into lss_core) and
the diffuse cut in the same band (Experiment.cut with the background) at once (``gixos_job``). Nothing is fitted or
reduced here."""
import dataclasses
import math

import numpy as np
from PyQt5.QtCore import Qt, QTimer, pyqtSlot
from PyQt5.QtWidgets import QCheckBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from expgui import base
from expgui.base import ExperimentModel, Worker, figure_card, left_column, message_on, series_label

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


def out_key(exp, scans, st):
    """The key of the result ``scans`` of the open file ``exp`` make with the settings ``st``: the file
    (base.file_part: another file's, or another opening's, is never taken for it), the scans (sorted) and the
    settings without the display-only ones."""
    return ((base.file_part(exp), tuple(sorted(int(n) for n in scans))) +
            tuple(sorted((k, str(v)) for k, v in st.items() if k not in DISPLAY_ONLY)))


@dataclasses.dataclass
class GIXOSOut:
    """What the job made for the series on show; every array an lss_core result, kept for the pages to draw."""
    gioxs: object                 # lss_core.gioxs.GIOXSResult (Experiment.gioxs)
    cut: object                   # lss_core.experiment.CutResult (Experiment.cut, summed), None when it failed
    key: tuple                    # out_key
    scans: list = dataclasses.field(default_factory=list)
    background: object = None     # {scan: [points]} subtracted, None for none
    cut_args: tuple = ()          # (direction, (lo, hi), axes) the cut was made with
    gioxs_recipe: str = ''        # lss_core.gioxs.script: what lss_core.live remakes
    cut_error: object = None      # the cut's exception (the profiles stand without it)


def gixos_job(exp, scans, st, progress=None, spec=None):
    """The GIOXS profiles of ``scans`` with the settings ``st`` (a copy) and the diffuse cut in the same band, in the
    model's worker thread; only the arguments are read (base.ExperimentModel.job). ``progress``: the Stop.
    ``spec``: the SPEC file the recipe names (the model's, taken in the GUI thread by job_kwargs).

    The profiles are Experiment.gioxs (the band ``st['band']``, None: the direct beam's column ± 4); the cut
    Experiment.cut(..., summed=True) with the same background: vertical ('Pix V') in the profiles' band, horizontal
    ('Pix H') in the rows ``st['cut_range']``, against ``st['axes']``. A cut that fails leaves the profiles, with its
    error kept."""
    from lss_core import gioxs as gioxsmod
    bg = background_points(exp, st.get('background'))
    res = exp.gioxs(list(scans), background=bg, band=st.get('band'), aveframe=st.get('aveframe'),
                    avepoint=int(st.get('avepoint') or 1), progress=progress)
    if progress is not None:
        progress.check()
    direction, axes = st.get('direction') or 'Pix V', st.get('axes') or 'beta-alpha'
    rng = tuple(float(v) for v in res.band) if direction == 'Pix V' else parse_range(st.get('cut_range'))
    cut, cut_error = None, None
    try:
        cut = exp.cut(list(scans), direction, rng, axes=axes, summed=True, background=bg)
    except Exception as e:                 # noqa: BLE001 (kept and said; the profiles stand)
        cut_error = e
    recipe = gioxsmod.script(spec or getattr(exp, 'specfile', ''), scans, bg, res.band, res.aveframe, res.avepoint,
                             None)
    return GIXOSOut(res, cut, out_key(exp, scans, st), sorted(int(n) for n in scans), bg, (direction, rng, axes),
                    recipe, cut_error)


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


def band_text(band):
    """'lo–hi' of a band of columns."""
    return '%g–%g' % (float(band[0]), float(band[1]))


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
                                   'each Qz")')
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
            for v in (band[0] - 0.5, band[1] + 0.5):            # the default band's edges, the selector hidden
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
        band, default = on
        s.extents = (band[0] - 0.5, band[1] + 0.5)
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


PAGES = {'raw': RawPage}
Model = GIXOSModel                    # expgui/window.py's registry asks every experiment module for Model and PAGES
