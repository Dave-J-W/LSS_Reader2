"""The experiment layout's GID experiment, functional (#399, part 3; the owner, 2026-12-10: every experiment of the
layout functional, GID third). Four pages share one model (``GIDModel``) whose every number is an lss_core call made
in a worker thread (expgui/base.py's Worker):

- Raw data: the frames of the series on show fixed in 2θ and β (Experiment.gid_views and gid_view_image, the
  header's S4–detector distance), the usable pinhole columns (lss_core.pinhole.frame_columns), Monc and absorber;
- Reduce & fit: Experiment.gid's map in Qxy × Qz, the Qxy cut over a Qz band with its peak fits
  (GIDResult.fit_cut and cut_distance_errors), the Qz rod at the strongest peak, each peak's d-spacing and coherence
  length (lss_core.gidpeaks), Save and Export;
- Dynamics: a GID burn's peaks against time (Experiment.dynamics, drawn by the main window's DynamicsTab) and the
  burn test's verdict (Experiment.burn with its defaults);
- Compare: the workbook's saved GID cuts overlaid with a linear ratio, and each fitted peak's position against the
  sample position.

Results are saved once per series and settings into the workbook in the output folder (never beside the data), each
with a recipe lss_core.live remakes. Nothing is fitted or reduced here."""
import dataclasses
import glob
import os

import numpy as np
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, pyqtSlot
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
                             QLabel, QLineEdit, QPushButton, QSlider, QTableWidget, QTableWidgetItem, QVBoxLayout,
                             QWidget)

from expgui import base
from expgui.base import ExperimentModel, Worker, figure_card, left_column, message_on, series_label

KINDS = ('gid',)                  # the series a map is made of (ruling 9: burns apart)
BURN = 'burn-gid'                 # the routed GID burns, Dynamics' list (GIDModel.burns)
DEFAULTS = dict(response='beam', distance='calibrate', relax=False, qz_range='', qxy_range='', fit_options=None,
                log=True)
DISPLAY_ONLY = ('log',)
RESPONSES = ('beam', 'fit', 'physical', 'physical+fit', 'none')     # GIDParams.response's choices
STOPPED = 'Stopped: the map and plots are as they were'
STOPPING = 'Stopping…'
PLAY_MS = 250                     # Raw data's movie: one frame per PLAY_MS


@dataclasses.dataclass
class GIDOut:
    """What the job made for the series on show; every array an lss_core result, kept for the pages to draw."""
    scans: list
    gid: object                   # lss_core.experiment.GIDResult
    products: dict                # GIDResult.products('Q'): x (Qxy), y (Qz), data, err meshes
    band: tuple                   # the Qxy cut's Qz band
    band_default: bool            # the band is the default (the whole map), not typed
    cut: np.ndarray               # (N, 3): Qxy, I, dI
    fit_options: object           # the FitOptions the cut was fitted with
    fits: list                    # FitResult per group of peaks
    distance: object              # GIDResult.cut_distance_errors (None: not known)
    peaks: list                   # gidpeaks.PeakRow per peak
    rod_band: tuple               # the rod's Qxy band
    rod_default: str              # '' typed, 'peak' at the strongest peak, 'map' the whole map (no peak fitted)
    rod: np.ndarray               # (N, 3): Qz, I, dI
    map_recipe: str
    cut_recipe: str
    rod_recipe: str
    notes: list                   # the map's warnings and how the bands were chosen
    cut_rows: int = 1             # the Qz rows the cut sums (gidpeaks.rows_summed); 0: EMPTY_BAND, nothing fitted
    rod_rows: int = 1             # the Qxy columns the rod sums; 0: EMPTY_BAND


def gid_job(exp, scans, st, progress=None):
    """The map, the Qxy cut, its fits, the peak table and the rod of ``scans`` with the settings ``st`` (a copy), in
    the model's worker thread; only the arguments are read (base.ExperimentModel.job). ``progress``: the Stop."""
    from lss_core import gid as gidmod
    from lss_core import gidpeaks
    from lss_core.fitcore import peaks
    relax = bool(st.get('relax'))
    res = exp.gid(list(scans), params=dict(response=st['response'], distance=st['distance']), axes='Q',
                  relax=relax, progress=progress)
    prod = res.products('Q')
    if progress is not None:
        progress.check()
    typed = gidpeaks.parse_band(st.get('qz_range'))
    band = typed or gidpeaks.band_of(np.asarray(prod['y'], float)[:, 0])
    opts = st.get('fit_options') or peaks.FitOptions()
    cut = res.cut('Q H', band)                             # outside the map: ValueError with a sentence (ruling 15)
    cut_rows = gidpeaks.rows_summed(np.asarray(prod['y'], float)[:, 0], band)
    if cut_rows:
        fits = res.fit_cut('Q H', band, opts)
        dist = res.cut_distance_errors('Q H', band, fits)
    else:                                                  # a band between two rows: the core's cut is zeros
        fits, dist = [], None
    rows = gidpeaks.peak_rows(fits, dist)
    rtyped = gidpeaks.parse_band(st.get('qxy_range'))
    at_peak = None if rtyped else gidpeaks.rod_band(fits)
    rband = rtyped or at_peak or gidpeaks.band_of(np.asarray(prod['x'], float)[0, :])
    rod = res.cut('Q V', rband)
    rod_rows = gidpeaks.rows_summed(np.asarray(prod['x'], float)[0, :], rband)
    map_recipe = gidmod.script(sorted(int(n) for n in scans), 'Q', res.params, res.frame_shape, relax=relax)
    notes = list(getattr(res, 'warnings', None) or [])
    if not cut_rows:
        notes.append('Qz band %s: %s' % (gidpeaks.band_text(band), gidpeaks.EMPTY_BAND))
    if not rod_rows:
        notes.append('Qxy band %s: %s' % (gidpeaks.band_text(rband), gidpeaks.EMPTY_BAND))
    if not typed:
        notes.append('Qz band: the whole map, %s 1/Å' % gidpeaks.band_text(band))
    if not rtyped:
        notes.append('Rod: %s, Qxy %s 1/Å' % ('at the strongest peak (centre ± FWHM/2)' if at_peak else
                                               'the whole map (no peak fitted)', gidpeaks.band_text(rband)))
    return GIDOut(list(scans), res, prod, band, not typed, cut, opts, fits, dist, rows, rband,
                  '' if rtyped else ('peak' if at_peak else 'map'), rod, map_recipe,
                  gidmod.cut_script(map_recipe, 'Q H', band[0], band[1], opts),
                  gidmod.cut_script(map_recipe, 'Q V', rband[0], rband[1]), notes, cut_rows, rod_rows)


class GIDModel(ExperimentModel):
    """The GID experiment's state, shared by its four pages."""
    settingsChanged = pyqtSignal()        # a page changed the settings: the other pages' controls follow

    KINDS = KINDS
    NAME = 'gid'
    DEFAULTS = DEFAULTS
    PROGRESS = True                       # the map's Stop (Experiment.gid's progress)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.burns = []                   # the routed GID burns ('burn-gid'): Dynamics' list

    def open(self, spec, out_dir=None, series=None, exp=None):
        """Open the SPEC file as every experiment does; its routed GID burns go to ``burns`` (Dynamics), not to the
        series a map is made of (ruling 9)."""
        self.burns = [dict(label=l, scans=list(s), kind=k) for l, s, k in (series or []) if k == BURN]
        super().open(spec, out_dir, series, exp=exp)

    def reset_file(self):
        """Another file: the window's Fit options as the preferences hold them now (its "Fit peaks"), no band
        typed."""
        from lss_core import preferences
        from lss_core.fitcore import peaks
        self.settings.update(fit_options=peaks.options_from_dict(preferences.load().get('peak_fit')), qz_range='',
                             qxy_range='')

    def settings_key(self, st=None):
        st = st or self.settings
        return tuple(sorted((k, str(v)) for k, v in st.items() if k not in DISPLAY_ONLY))

    def check(self, settings, scans=None):
        from lss_core import gid as gidmod
        from lss_core import gidpeaks
        missing = [n for n in (scans or []) if self.exp is not None and int(n) not in self.exp.scans]
        if missing:
            raise ValueError('S# %s %s not in this file' % (base.scans_text(missing),
                                                           'is' if len(missing) == 1 else 'are'))
        if settings.get('response') not in RESPONSES:
            raise ValueError('Response is one of %s' % ', '.join(RESPONSES))
        if settings.get('distance') not in gidmod.DISTANCES:
            raise ValueError('Distance is one of %s' % ', '.join(gidmod.DISTANCES))
        for key, what in (('qz_range', 'Qz band'), ('qxy_range', 'Qxy band')):
            try:
                gidpeaks.parse_band(settings.get(key))
            except ValueError as e:
                raise ValueError('%s: %s' % (what, e)) from None

    def busy_text(self, scans, settings):
        return 'Making the GID map of %s (%d scan%s)…' % (series_label(scans), len(scans),
                                                          '' if len(scans) == 1 else 's')

    def job(self, exp, scans, settings, progress=None):
        return gid_job(exp, scans, settings, progress)

    def reduce(self):
        """As the base's, and a run queued behind the one in flight is said (``busy``), as Fluorescence's: after a
        Stop taken by another series being put on show, the pages would read "Stopping…" until a queued run makes the
        run stoppable again (CI of PR 584)."""
        queued = self.running and not self.pending
        started = super().reduce()
        if queued and self.pending:
            self.busy.emit(self.busy_text(list(self.scans), dict(self.settings)))
        return started

    def reject(self, err):
        """A failed run's exception is kept and its result goes, except after a Stop (a Cancelled): then the map on
        show stays, with the settings it was made with (``STOPPED``). Base's auto-save saves nothing after an
        error."""
        from lss_core import progress as progressmod
        if isinstance(err, progressmod.Cancelled):
            self.error = err
            return
        super().reject(err)

    def _reduced(self, out, *context):
        """A run that lands after a Stop is taken as stopped (a Cancelled), even one whose job had just finished."""
        p = self.job_progress
        if p is not None and p.cancelled and not isinstance(out, Exception):
            from lss_core import progress as progressmod
            out = progressmod.Cancelled('cancelled')
        exp, spec, scans = context[:3]
        dropped = exp is not self.exp or spec != self.spec or scans != list(self.scans)
        super()._reduced(out, *context)
        if dropped and not self.running:
            self.reduced.emit()            # dropped, nothing queued: the pages say so

    def stop_clicked(self):
        """Stop pressed: the run in flight ends (``stop``) and nothing queued after it runs; where that run is of
        another series or file than the one on show, the series on show is left with a Cancelled (its pages say
        "stopped"). Returns whether a run was stopped."""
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

    def change(self, **kw):
        """Settings changed on a page: the other pages' controls follow (settingsChanged); a change of what the
        result is made with reduces again (once more after the run in flight)."""
        again = any(k not in DISPLAY_ONLY and self.settings.get(k) != v for k, v in kw.items())
        self.settings.update(kw)
        self.settingsChanged.emit()
        if again and self.scans:
            self.reduce()

    # ---- saving
    def items(self):
        """(workbook kind, item with its 'recipe') of the result on show: the map ('gid map', as the window's Save
        GID: lss_core.live.item_for), the Qxy cut with its fits and the rod ('gid cut', lss_core.gid.cut_item)."""
        from dataclasses import asdict
        from lss_core import gid as gidmod
        from lss_core import gidpeaks, live
        r = self.result
        if r is None:
            return []
        kind, its = live.item_for(live.parse(r.map_recipe), r.gid, r.scans)
        out = [(kind, dict(its[0], settings=asdict(r.gid.params), recipe=r.map_recipe))]
        if r.cut_rows:                    # a cut that sums no row (EMPTY_BAND) is not saved as zeros
            out.append(('gid cut', dict(gidmod.cut_item(r.scans, 'Q H', gidpeaks.band_text(r.band), r.cut,
                                                        fits=r.fits, distance=r.distance), recipe=r.cut_recipe)))
        if r.rod_rows:
            out.append(('gid cut', dict(gidmod.cut_item(r.scans, 'Q V', gidpeaks.band_text(r.rod_band), r.rod),
                                        recipe=r.rod_recipe)))
        return out

    def save(self, auto=False, note='', settings=None):
        """The result on show into the workbook in the output folder; ``auto``: once per scans and settings, and an
        item already stored with the same content is not stored again. Returns the first id, or None."""
        from lss_core import workbook
        if self.result is None:
            return None
        key = self.save_key(settings)
        if auto and key in self.saved_keys:
            return self.saved_keys[key]
        items = self.items()
        if not items:
            return None
        wb = workbook.Workbook(self.workbook_path())
        first, added = None, False
        for kind, it in items:
            it = dict(it)
            recipe = it.pop('recipe')
            if auto:
                same = wb.find_content(workbook.content_key(kind, **it))
                if same is not None:
                    first = first or same
                    continue
            rid = wb.add_result(kind, note=note, recipe=recipe, origin='auto' if auto else 'user', **it)
            first, added = first or rid, True
        if added:
            wb.save()
        self.saved_keys[key] = first
        self.last_saved = first
        self.saved.emit(str(first))
        return first

    def export(self, stem):
        """The result on show as files: the window's three "Save GID" files (GIDResult.save), the Qxy cut
        ``<stem>_qxy_cut.txt`` and the rod ``<stem>_qz_cut.txt`` (lss_core.cuts.save, the window's cut files) and the
        peak table ``<stem>_peaks.txt`` (lss_core.gidpeaks.write). Returns the paths written."""
        from lss_core import cuts, gidpeaks
        r = self.result
        if r is None:
            raise ValueError('reduce first: there is nothing to export')
        before = set(glob.glob(glob.escape(stem) + '*'))
        r.gid.save(stem)
        paths = sorted(set(glob.glob(glob.escape(stem) + '*')) - before)
        if r.cut_rows:                    # an EMPTY_BAND cut is not written as zeros
            paths += cuts.save(stem, [r.cut], ['_qxy'])
        if r.rod_rows:
            paths += cuts.save(stem, [r.rod], ['_qz'])
        paths.append(gidpeaks.write(stem + '_peaks.txt', r.peaks))
        return paths


def status_text(m):
    """What a page says under its controls: what to do, what runs, a failure; '' when a result is on show."""
    from lss_core import progress as progressmod
    if m.exp is None or not m.scans:
        return 'Choose scans: a series above, or scans picked in the list'
    if m.running:
        return STOPPING if m.stopping() else 'Making the map… Stop ends it'
    if isinstance(m.error, progressmod.Cancelled):
        return STOPPED
    if m.error is not None:
        return str(m.error)
    return ''


def provenance(model):
    """The one line under the result: the series, how it was made (the settings it was made with), saved."""
    r = model.result
    st = model.made_settings if r is not None and model.made_settings is not None else model.settings
    bits = [model.label or series_label(model.scans),
            'Experiment.gid, response %s, distance %s%s' % (st.get('response'), st.get('distance'),
                                                            ', relaxed' if st.get('relax') else '')]
    if model.last_saved and model.current():
        bits.append('saved %s' % model.last_saved)
    return ' · '.join(bits)


class SeriesBox(base.SeriesBox):
    """GID's Input group: its routed map series, typed scans, or any scan picked."""

    def __init__(self, model):
        super().__init__(model, KINDS, 'gid', title='Input', selector=True)
        self.combo.setToolTip('The GID series lss_core.series found in the open SPEC file (Det_Th scans at one or '
                              'more Qz levels). Choosing one puts it on show on every GID page; burns are on '
                              'Dynamics')


# ---------------------------------------------------------------- Raw data
def views_job(exp, scans):
    """Experiment.gid_views of ``scans``, in the page's worker thread (only the arguments are read)."""
    return exp.gid_views(list(scans))


def image_job(exp, view):
    """Experiment.gid_view_image of ``view``, in a worker thread (only the arguments are read)."""
    return exp.gid_view_image(view)


class RawPage(QWidget):
    """GID › Raw data: the frames of the series on show as a movie fixed in 2θ and β (each frame's image per Monc on
    its pixels' exact 2θ and β, Experiment.gid_view_image), the usable pinhole columns of each frame
    (Experiment.gid_views: lss_core.pinhole.frame_columns, the header's S4–detector distance), and Monc and the
    absorber per frame. The frames are read in a worker of the page's own, once per series; each image as it is
    asked for."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('gidRawPage')
        self.history = None               # no session history list here (the window's load_session reads it)
        self.views, self.views_for, self.views_error = None, None, None
        self.running = False              # gid_views in flight
        self.running_for = None
        self.pending = False              # another series put on show meanwhile: read it once that lands
        self.image = None                 # (frame index, (image, 2θ edges, β edges)) on show
        self.image_busy = False
        self.want = 0                     # the frame asked for (the slider)
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('GID · Raw data', 'The Pilatus frames of the series on show, fixed in 2θ, with the '
                                 'pinhole\'s usable columns and the monitor')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        box = QGroupBox('Frames')
        f = QFormLayout(box)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setObjectName('gidRawFrameSlider')
        self.slider.setToolTip('The frame on show, in the window\'s list order (scan, then point)')
        f.addRow('Frame', self.slider)
        self.playButton = QPushButton('Play')
        self.playButton.setObjectName('gidRawPlayPushButton')
        self.playButton.setCheckable(True)
        self.playButton.setToolTip('Step through the frames, one each %d ms, again from the first after the last'
                                   % PLAY_MS)
        f.addRow(self.playButton)
        self.log = QCheckBox('Log scale')
        self.log.setObjectName('gidRawLogCheckBox')
        self.log.setToolTip('The frame\'s counts per Monc on a log colour scale (display only)')
        f.addRow(self.log)
        lv.addWidget(box)
        self.geometry = QLabel('')
        self.geometry.setObjectName('gidRawGeometryLabel')
        self.geometry.setWordWrap(True)
        self.geometry.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.geometry.setToolTip('The frame on show: its scan and point, Det_Th, Qz, the S4–detector distance its '
                                 'angles are drawn at (the header\'s: the calibrated one is a product of the map, on '
                                 'Reduce & fit) and its usable columns with their 2θ (lss_core.pinhole.frame_columns)')
        lv.addWidget(self.geometry)
        self.status = QLabel('')
        self.status.setObjectName('gidRawStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        c1, self.figF, self.canF = figure_card('The frame, fixed in 2θ', height=300)
        c1.setObjectName('gidRawFrameCard')
        c1.setToolTip('The frame\'s counts per Monc on its pixels\' exact 2θ and β (lss_core.pinhole.pixel_angles: '
                      'the pinhole geometry, not a grid), every frame on the same limits; dotted, the edges of the '
                      'usable columns')
        rv.addWidget(c1, 3)
        c2, self.figP, self.canP = figure_card('The pinhole\'s usable columns, frame by frame', height=160)
        c2.setObjectName('gidRawPinholeCard')
        c2.setToolTip('Each frame\'s usable columns, lowest to highest (lss_core.pinhole.frame_columns: inside the S5 '
                      'window and the footprint seen through S4), and the direct beam\'s column; the frame on show '
                      'marked')
        rv.addWidget(c2, 2)
        c3, self.figM, self.canM = figure_card('Monc and the absorber, frame by frame', height=140)
        c3.setObjectName('gidRawMonitorCard')
        c3.setToolTip('The monitor count (Monc) of each frame and its absorber number, as the SPEC file gives them')
        rv.addWidget(c3, 2)
        h.addWidget(right, 1)
        self.timer = QTimer(self)
        self.timer.setInterval(PLAY_MS)
        self.timer.timeout.connect(self.step)
        self.slider.valueChanged.connect(self.show_frame)
        self.playButton.toggled.connect(self.play)
        self.log.toggled.connect(self.log_changed)
        model.seriesChanged.connect(self.series_changed)
        model.settingsChanged.connect(self.sync)
        self.sync()
        self.draw_all()

    def showEvent(self, ev):
        super().showEvent(ev)
        self.load()

    def series_changed(self):
        self.views, self.views_for, self.views_error, self.image = None, None, None, None
        self.playButton.setChecked(False)
        self.draw_all()
        if self.isVisible():
            self.load()

    def sync(self):
        self.log.blockSignals(True)
        self.log.setChecked(bool(self.model.settings.get('log', True)))
        self.log.blockSignals(False)

    def log_changed(self, on):
        self.model.change(log=bool(on))
        self.draw_frame()

    def _key(self):
        m = self.model
        return (m.exp, tuple(m.scans)) if m.exp is not None and m.scans else None

    def load(self):
        """Read the frames of the series on show (views_job) unless they are read or being read; while another
        series' are read, this one is read once they land (``pending``). Returns whether a read started."""
        key = self._key()
        if key is None or (self.views_for == key and (self.views is not None or self.views_error is not None)):
            return False
        if self.running:
            self.pending = self.running_for != key
            return False
        self.running, self.running_for, self.pending = True, key, False
        exp, scans = key[0], list(key[1])
        w = Worker(lambda: views_job(exp, scans))
        w.key = key
        w.done.connect(self._views_done)        # a slot, not a lambda: the page may go first
        w.start()
        self.draw_all()
        return True

    @pyqtSlot(object)
    def _views_done(self, out):
        w = self.sender()
        self.running = False
        if w is None or w.key != self._key():           # another series or file meanwhile: dropped
            self.pending = False
            if self.isVisible():
                self.load()
            self.draw_all()
            return
        self.views_for = w.key
        if isinstance(out, Exception):
            self.views, self.views_error = None, out
        else:
            self.views, self.views_error = list(out), None
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(0, len(self.views or []) - 1))
        self.slider.setValue(0)
        self.slider.blockSignals(False)
        self.draw_all()
        if self.views:
            self.show_frame(0)

    def show_frame(self, k):
        """Put frame ``k`` on show: its image is read in a worker (image_job); while one is read, the latest asked
        for is read next."""
        self.want = int(k)
        if not self.views or self.image_busy:
            return
        if self.image is not None and self.image[0] == self.want:
            self.draw_frame()
            return
        self.image_busy = True
        exp, view, k = self.model.exp, self.views[self.want], self.want
        w = Worker(lambda: image_job(exp, view))
        w.k, w.views = k, self.views
        w.done.connect(self._image_done)
        w.start()

    @pyqtSlot(object)
    def _image_done(self, out):
        w = self.sender()
        self.image_busy = False
        if w is None or w.views is not self.views:      # another series meanwhile: dropped
            return
        if isinstance(out, Exception):
            self.status.setText('Frame %d not read: %s' % (w.k + 1, out))
        else:
            self.image = (w.k, out)
        if self.want != w.k:
            self.show_frame(self.want)
        self.draw_frame()
        self.draw_marks()

    def play(self, on):
        if on and self.views:
            self.timer.start()
            self.playButton.setText('Pause')
        else:
            self.timer.stop()
            self.playButton.setText('Play')

    def step(self):
        if not self.views:
            self.playButton.setChecked(False)
            return
        if not self.image_busy:
            self.slider.setValue((self.slider.value() + 1) % len(self.views))

    def limits(self):
        """(2θ, β) limits (degrees) every frame of the series is drawn on."""
        v = self.views
        return ((min(x.two_theta[0] for x in v), max(x.two_theta[1] for x in v)),
                (min(x.beta[0] for x in v), max(x.beta[1] for x in v)))

    def draw_all(self):
        m = self.model
        if m.exp is None or not m.scans:
            text = 'Choose scans: a series above, or scans picked in the list'
        elif self.running:
            text = 'Reading the frames…'
        elif self.views_error is not None:
            text = 'The frames could not be read: %s' % self.views_error
        else:
            text = ''
        self.status.setText(text)
        self.draw_frame()
        self.draw_marks()

    def draw_frame(self):
        from matplotlib.colors import LogNorm
        self.figF.clf()
        ax = self.figF.add_subplot(111)
        if not self.views or self.image is None:
            message_on(ax, self.status.text() or 'Reading the frame…')
            self.geometry.setText('')
            self.canF.draw_idle()
            return
        k, (img, tth, beta) = self.image
        v = self.views[k]
        pos = img[np.isfinite(img) & (img > 0)]
        norm = LogNorm(vmin=float(pos.min()), vmax=float(pos.max())) if (
            self.model.settings.get('log', True) and pos.size and pos.max() > pos.min()) else None
        ax.pcolormesh(tth, beta, img, shading='flat', norm=norm, cmap='viridis')
        if v.columns is not None:
            lo, hi = v.columns
            for c in (lo, hi + 1):                       # the edges of the usable columns, on every row
                ax.plot(tth[:, c], beta[:, c], ':', color='w', lw=1.0)
        (t0, t1), (b0, b1) = self.limits()
        ax.set_xlim(t0, t1)
        ax.set_ylim(b0, b1)
        ax.set_xlabel('2θ (deg)')
        ax.set_ylabel('β (deg)')
        ax.set_title('S# %d pt %d · Det_Th %.3f°' % (v.scan, v.point, v.dth_deg), fontsize=8)
        self.geometry.setText(
            'Frame %d of %d: S# %d pt %d, Det_Th %.3f°, Qz %.4f 1/Å; S4–detector %.1f mm (header); usable columns %s'
            % (k + 1, len(self.views), v.scan, v.point, v.dth_deg, v.qz, v.distance_mm,
               '%d–%d (2θ %.2f–%.2f°)' % (v.columns + v.usable_two_theta) if v.columns is not None else 'none'))
        self.canF.draw_idle()

    def draw_marks(self):
        self.figP.clf()
        self.figM.clf()
        ap = self.figP.add_subplot(111)
        am = self.figM.add_subplot(111)
        if not self.views:
            message_on(ap, self.status.text() or 'No frames')
            message_on(am, self.status.text() or 'No frames')
        else:
            n = np.arange(1, len(self.views) + 1)
            lo = np.array([v.columns[0] if v.columns else np.nan for v in self.views], float)
            hi = np.array([v.columns[1] if v.columns else np.nan for v in self.views], float)
            ap.vlines(n, lo, hi, color='C0', lw=3, label='usable columns')
            ap.plot(n, [v.geom.c0 for v in self.views], 'k.', ms=3, label='direct beam column')
            am.plot(n, [v.monitor for v in self.views], 'o-', ms=3, lw=0.8, color='C0')
            am.set_ylabel('Monc')
            ab = am.twinx()
            ab.step(n, [v.absorber for v in self.views], where='mid', color='C3', lw=0.8)
            ab.set_ylabel('absorber', color='C3')
            if self.image is not None:
                for a in (ap, am):
                    a.axvline(self.image[0] + 1, color='0.5', lw=0.8)
            ap.set_ylabel('column')
            ap.legend(fontsize=6, frameon=False)
            am.set_xlabel('frame')
        self.canP.draw_idle()
        self.canM.draw_idle()


PAGES = {'raw': RawPage}
Model = GIDModel                      # the registry of expgui/window.py asks every experiment module for Model and PAGES
