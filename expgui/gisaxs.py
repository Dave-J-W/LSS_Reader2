"""The experiment layout's GISAXS experiment, functional (#399, part 5; the owner, 2026-12-10: every experiment of the
layout functional, GISAXS fifth). Its pages share one model (``GISAXSModel``) whose every number is an lss_core call
made in a worker thread (expgui/base.py's Worker). This module holds what Task 3 of the part builds, the model, the
Input box with its Background and the Raw data page; Reduce & fit, Dynamics and Compare follow.

- Input: the GISAXS series the identification found (lss_core.series kind 'gisaxs') are routed here, and the
  every-scan list follows View > Every scan in Input, as for the other routed experiments. The Background field is
  filled from the list ("Use selected as background") or typed; an empty one means no subtraction (ruling 3 of the
  plan: GISAXS-1 has no background, the field is offered all the same, as GIXOS does);
- Raw data: the frame as Experiment.gisaxs takes it, before it is regridded (``Experiment.gisaxs_frame``): one frame
  or the sum of the series on show, per Monc or raw counts (the preference ``gisaxs_raw_counts``), the background
  subtracted when there is one; log colour, the direct beam marked, the geometry the map is made with (typed distance
  and DBPos, the pinhole box: ruling 1) and Monc and the absorber per frame.

The model's job makes the q map (Experiment.gisaxs) and, for each band that is set, the cut of that map (the qy cut:
a Qz range; the qz cut: a Qxy range; ruling 4) as Experiment.gisaxs_cut makes it. A band is typed or dragged by the
Reduce & fit page; with none set, no cut is made. Nothing is fitted or reduced here."""
import dataclasses
import math

import numpy as np
from PyQt5.QtCore import Qt, QTimer, pyqtSlot
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout,
                             QWidget)

from expgui import base
from expgui.base import ExperimentModel, Worker, figure_card, left_column, message_on, series_label

KINDS = ('gisaxs',)               # the series kind lss_core.series gives a GISAXS series: routed here
DIRECTIONS = ('H', 'V')           # lss_core.gisaxs.DIRECTIONS: H the qy cut (band in Qz), V the qz cut (band in Qxy)
# the window's defaults (Experiment.gisaxs's own): the geometry from the SPEC header (distance, db_pos None), the
# pinhole box ticked (ruling 1), no band set (so no cut is made: ruling 4), no background. ``raw_counts`` is set from
# the preference ``gisaxs_raw_counts`` whenever a reduction starts (``GISAXSModel.follow_preference``)
DEFAULTS = dict(raw_counts=False, pinhole=True, distance=None, db_pos=None, qy_band=None, qz_band=None,
                background=None, log=True)
DISPLAY_ONLY = ('log',)
STOPPED = 'Stopped: the map and plots are as they were'
STOPPING = base.STOPPING
NO_BACKGROUND = 'no background: nothing subtracted'
RAW_BACKGROUND = ('A Background is subtracted per Monc, so not from raw counts: clear the Background, or untick '
                  'Preferences > Reduction options > GISAXS: raw counts')
EV_ANGSTROM = 12.398419843320026      # keV·Å: the photon energy of a wavelength, for the geometry line only


def background_points(exp, scans):
    """{scan: [points]} of every frame of the background ``scans`` on disk (Experiment.frame_files), what
    Experiment.gisaxs takes; None for no background."""
    if not scans:
        return None
    return {int(s): sorted(int(p) for p in exp.frame_files(int(s))) for s in scans}


def map_kwargs(exp, st):
    """The keywords Experiment.gisaxs takes for the settings ``st``: the geometry (typed distance and DBPos, or None
    for the SPEC header's), the pinhole box, raw counts or per Monc, and the background's frames. Reads the disk (the
    background's frame list), so it runs in a worker."""
    db = st.get('db_pos')
    dist = st.get('distance')
    return dict(raw_counts=bool(st.get('raw_counts')), distance=None if dist is None else float(dist),
                db_pos=None if db is None else (float(db[0]), float(db[1])), pinhole=bool(st.get('pinhole', True)),
                background=background_points(exp, st.get('background')))


def parse_distance(text):
    """The typed sample-detector distance (mm): None for an empty field (the SPEC header's), else a positive number;
    ValueError with a sentence otherwise."""
    t = str(text or '').strip()
    if not t:
        return None
    try:
        v = float(t)
    except ValueError:
        raise ValueError('type the distance in mm (a number), not %r' % t) from None
    if not (math.isfinite(v) and v > 0):
        raise ValueError('the distance must be above 0 mm (%r)' % t)
    return v


def parse_db_pos(text):
    """The typed direct beam (column, row) in pixels: None for an empty field (the SPEC header's DBPos), else two
    numbers; ValueError with a sentence otherwise."""
    t = str(text or '').strip().replace(';', ',')
    if not t:
        return None
    parts = [p for p in t.replace(',', ' ').split() if p]
    try:
        if len(parts) != 2:
            raise ValueError
        col, row = float(parts[0]), float(parts[1])
        if not (math.isfinite(col) and math.isfinite(row)):
            raise ValueError
    except ValueError:
        raise ValueError('type the direct beam as "column, row" (pixels), not %r' % text) from None
    return (col, row)


@dataclasses.dataclass
class GISAXSOut:
    """What the job made for the series on show: the q map (lss_core.gisaxs.GISAXSMap) and the two cuts of it
    (lss_core.gisaxs.GISAXSCut), each None while its band is unset (or when it failed: ``qy_error``, ``qz_error``
    keep the exception; the map stands without it). ``key`` is (scans, the map's recipe): what the result is of. A
    result of another file or series is never shown: base.ExperimentModel drops a job that lands after the series or
    the file changed."""
    map: object
    qy_cut: object
    qz_cut: object
    key: tuple
    background: object = None         # {scan: [points]} subtracted, None for none
    qy_error: object = None
    qz_error: object = None


def gisaxs_job(exp, scans, st, progress=None):
    """The GISAXS q map of ``scans`` with the settings ``st`` (a copy) and the cut of each band that is set, in the
    model's worker thread; only the arguments are read (base.ExperimentModel.job). ``progress``: the Stop, checked
    before each frame the map and its background read and between the steps (a Stop raises Cancelled, never kept as
    a cut's error).

    The map is Experiment.gisaxs (its defaults for the absorbers, the Monc gain and the errors, which the recipe
    names); a cut is lss_core.gisaxs.make_cut of this one map (what Experiment.gisaxs_cut calls: reading the frames
    again for each cut would give the same numbers, more slowly), its recipe naming the experiment's SPEC file: the
    qy cut ('H') over the band ``st['qy_band']`` in Qz, the qz cut ('V') over ``st['qz_band']`` in Qxy. A cut that
    fails (a band holding no bin) leaves the map, with its error kept."""
    from lss_core import gisaxs as gisaxsmod
    from lss_core.progress import Cancelled
    if progress is not None:
        progress.check()
    kw = map_kwargs(exp, st)
    m = exp.gisaxs(list(scans), progress=progress, **kw)
    cuts, errors = {}, {}
    for direction, key in (('H', 'qy_band'), ('V', 'qz_band')):
        band = st.get(key)
        if band is None:
            continue
        if progress is not None:
            progress.check()
        try:
            cuts[direction] = gisaxsmod.make_cut(m, direction, band, exp.specfile, scans, **kw)
        except Cancelled:
            raise                              # a Stop: the run ends, the result on show stays
        except Exception as e:                 # noqa: BLE001 (kept and said; the map stands)
            errors[direction] = e
    if progress is not None:
        progress.check()
    return GISAXSOut(m, cuts.get('H'), cuts.get('V'), (tuple(sorted(int(s) for s in scans)), m.recipe),
                     kw['background'], errors.get('H'), errors.get('V'))


class GISAXSModel(ExperimentModel):
    """The GISAXS experiment's state, shared by its pages."""

    KINDS = KINDS
    NAME = 'gisaxs'
    DEFAULTS = DEFAULTS
    DISPLAY_ONLY = DISPLAY_ONLY
    PROGRESS = True                       # Experiment.gisaxs's progress: the Stop

    def __init__(self, parent=None):
        super().__init__(parent)
        self.follow_preference()

    def follow_preference(self):
        """``settings['raw_counts']`` set from the preference ``gisaxs_raw_counts`` (the window's: Preferences >
        Reduction options > GISAXS: raw counts) now, so that a change there reaches the next reduction, its settings
        key and its recipe. Called as a reduction or a frame read starts, in the GUI thread. A change is announced
        (``settingsChanged``) so that the pages' controls and a frame on show follow; that starts no reduction (only
        ``change`` does), so a reduction the caller starts is the one and only."""
        from lss_core import preferences
        on = bool(preferences.load().get('gisaxs_raw_counts', False))
        if self.settings.get('raw_counts') != on:
            self.settings['raw_counts'] = on
            self.settingsChanged.emit()

    def reduce(self):
        self.follow_preference()
        return super().reduce()

    def reset_file(self):
        """Another file: no band, no background and no typed geometry (they are of the file before)."""
        self.settings.update(qy_band=None, qz_band=None, background=None, distance=None, db_pos=None)

    def check(self, settings, scans=None):
        missing = [n for n in list(scans or []) + list(settings.get('background') or [])
                   if self.exp is not None and int(n) not in self.exp.scans]
        if missing:
            raise ValueError('S# %s %s not in this file' % (base.scans_text(missing),
                                                           'is' if len(missing) == 1 else 'are'))
        for key, what in (('qy_band', 'qy cut (Qz)'), ('qz_band', 'qz cut (Qxy)')):
            band = settings.get(key)
            if band is not None and not (len(band) == 2 and float(band[1]) >= float(band[0])):
                raise ValueError('the band of the %s is two values, low and high, not %r' % (what, band))
        d = settings.get('distance')
        if d is not None and not float(d) > 0:
            raise ValueError('the distance must be above 0 mm')
        db = settings.get('db_pos')
        if db is not None and len(db) != 2:
            raise ValueError('the direct beam is a column and a row, not %r' % (db,))
        if settings.get('raw_counts') and settings.get('background'):
            raise ValueError(RAW_BACKGROUND)

    def busy_text(self, scans, settings):
        return 'Making the GISAXS map of %s (%d scan%s)…' % (series_label(scans), len(scans),
                                                             '' if len(scans) == 1 else 's')

    def job(self, exp, scans, settings, progress=None):
        return gisaxs_job(exp, scans, settings, progress)

    # ---- saving
    def items(self, st=None):
        """(workbook kind, item with its 'recipe') of the result on show (ruling 6): the map as kind 'gisaxs map'
        (lss_core.gisaxs.items, with the recipe the core wrote) and each cut that was made as kind 'gisaxs cut'
        (lss_core.gisaxs.cut_items, with its own recipe). base.ExperimentModel.save writes them, once per scans and
        settings with ``auto``. Every number comes from the result, which carries what it was made with."""
        from lss_core import gisaxs as gisaxsmod
        r = self.result
        if r is None:
            return []
        out = [('gisaxs map', it) for it in gisaxsmod.items(r.map, r.map.recipe)]
        for c in (r.qy_cut, r.qz_cut):
            if c is not None:
                out += [('gisaxs cut', it) for it in gisaxsmod.cut_items(c)]
        return out

    # ---- what a page asks
    def frame_key(self):
        """What the frame the Raw page shows depends on, besides the series: the geometry, raw counts or per Monc,
        and the background (the pages read a frame again when it changes)."""
        st = self.settings
        return (bool(st.get('raw_counts')), st.get('distance'), st.get('db_pos'), bool(st.get('pinhole', True)),
                tuple(st.get('background') or ()))


def status_text(m):
    """What a page says under its controls: what to do, what runs, a failure; '' when a result is on show."""
    from lss_core import progress as progressmod
    if m.exp is None or not m.scans:
        return 'Choose scans: select a series, or the scans in the list and press Use selected'
    if m.running:
        return STOPPING if m.stopping() else 'Making the GISAXS map… Stop ends it'
    if isinstance(m.error, progressmod.Cancelled):
        return STOPPED
    if m.error is not None:
        return str(m.error)
    return ''


def band_text(band):
    """'lo–hi' of a Qz or Qxy band, 4 decimals (1/Å)."""
    return '%.4f–%.4f' % (float(band[0]), float(band[1]))


def geometry_text(g, st):
    """The geometry a map is made with, said, not judged (ruling 7): the sample-detector distance, the direct beam's
    column and row, the pinhole distance when the horizontal angle takes it, α and the energy, each marked "typed" or
    "SPEC header" as it came."""
    typed_d = st.get('distance') is not None
    typed_b = st.get('db_pos') is not None
    hd = ('pinhole distance %.1f mm' % g.h_distance) if abs(g.h_distance - g.distance) > 1e-9 else (
        'horizontal angle at the same distance')
    return ('distance %.1f mm (%s), direct beam column %.1f, row %.1f (%s), %s, α %.4f°, %.3f keV'
            % (g.distance, 'typed' if typed_d else 'SPEC header', g.xcenter, g.ycenter,
               'typed' if typed_b else 'SPEC header', hd, math.degrees(g.alpha), EV_ANGSTROM / g.wavelength))


def provenance(model):
    """The one line under the result: the series, how it was made (the settings it was made with), the geometry,
    saved."""
    r = model.result
    st = model.made_settings if r is not None and model.made_settings is not None else model.settings
    bits = [model.label or series_label(model.scans)]
    if r is not None:
        m = r.map
        frames = len(m.labels)
        how = ('raw counts' + (', their mean' if frames > 1 else '')) if st.get('raw_counts') else (
            'per Monc' + (', ΣN/ΣM of %d frames' % frames if frames > 1 else ''))
        bits.append('Experiment.gisaxs, %s' % how)
        bits.append(geometry_text(m.geometry, st))
        bits.append('background S# %s' % base.scans_text(sorted(r.background)) if r.background else NO_BACKGROUND)
        for c, name in ((r.qy_cut, 'qy cut, Qz'), (r.qz_cut, 'qz cut, Qxy')):
            if c is not None:
                bits.append('%s %s 1/Å' % (name, band_text(c.range)))
    if model.last_saved and model.current():
        bits.append('saved %s' % model.last_saved)
    return ' · '.join(bits)


class SeriesBox(base.SeriesBox):
    """GISAXS's Input group: the GISAXS series of the file routed here, the scans and the background chosen in the
    every-scan list (shown as View > Every scan in Input says, as for the other routed experiments) or typed."""

    def __init__(self, model):
        super().__init__(model, KINDS, 'gisaxs', title='Input', selector=True, background=True)


# ---------------------------------------------------------------- Raw data
def frame_job(exp, scans, point, st, progress=None):
    """The frame of ``scans`` as Experiment.gisaxs takes it, without the q map (Experiment.gisaxs_frame), in the page's
    worker thread (only the arguments are read): ``point`` (scan, point) for one frame, None for the series summed;
    ``st`` a copy of the settings; ``progress`` the read's Stop, which a page cancels when what it shows has moved
    on. Returns the lss_core.gisaxs.GISAXSFrame: the frame before it is regridded (raw counts or per Monc, the
    background subtracted), the geometry, and each frame's Monc and absorber."""
    points = None if point is None else {int(point[0]): [int(point[1])]}
    return exp.gisaxs_frame(list(scans), points=points, progress=progress, **map_kwargs(exp, st))


class RawPage(QWidget):
    """GISAXS › Raw data: the frame of the series on show, one frame or the sum, as Experiment.gisaxs takes it (raw
    counts or per Monc, as the preference says, the background subtracted), on a log colour scale with the direct
    beam marked; the geometry the map is made with (typed distance and DBPos, the pinhole box), and Monc and the
    absorber per frame. The frame is read in a worker of the page's own, once per series, frame choice and
    settings."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('gisaxsRawPage')
        self.history = None               # no session history list here (the window's load_session reads it)
        self.frame, self.frame_for, self.frame_error = None, None, None
        self.running = False              # exp.gisaxs_frame in flight
        self.running_for = None
        self.progress = None              # its Progress: cancelled when what it reads is no longer on show
        self._drawn = None                # (frame_for, log) the frame was drawn with
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('GISAXS · Raw data', 'The Pilatus frame of the series on show before it is regridded, '
                                 'with the direct beam, the geometry and the monitor')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        box = QGroupBox('Frame')
        f = QFormLayout(box)
        self.frameCombo = QComboBox()
        self.frameCombo.setObjectName('gisaxsRawFrameComboBox')
        self.frameCombo.setToolTip('The frame shown: one frame of the series on show, or the sum of them all, as '
                                   'Experiment.gisaxs takes them (several frames: the counts and monitors summed '
                                   'and normalised once, ΣN/ΣM; with raw counts, their mean)')
        f.addRow('Frame', self.frameCombo)
        self.log = QCheckBox('Log scale')
        self.log.setObjectName('gisaxsRawLogCheckBox')
        self.log.setToolTip('The frame on a log colour scale (display only)')
        f.addRow(self.log)
        self.counts = QLabel('')
        self.counts.setObjectName('gisaxsRawCountsLabel')
        self.counts.setWordWrap(True)
        self.counts.setToolTip('Per Monc (each frame divided by its monitor, times its absorber factor) unless the '
                               'preference Reduction options > GISAXS: raw counts is ticked, which shows the counts '
                               'as the detector gave them, as the main window\'s GISAXS view does')
        f.addRow(self.counts)
        lv.addWidget(box)
        box = QGroupBox('Geometry')
        box.setToolTip('What the q map is made from (Experiment.gisaxs): the SPEC header\'s sample-detector distance '
                       'and direct beam (DBPos), unless typed here, as the main window\'s GISAXS controls')
        f = QFormLayout(box)
        self.distanceEdit = QLineEdit()
        self.distanceEdit.setObjectName('gisaxsRawDistanceLineEdit')
        self.distanceEdit.setPlaceholderText('the SPEC header\'s')
        self.distanceEdit.setToolTip('The sample-detector distance in mm, typed (Return). Empty: the SPEC header\'s '
                                     'S2D_Dist. No default is given here: which distance is right is for the '
                                     'experiment to say')
        f.addRow('Distance (mm)', self.distanceEdit)
        self.dbEdit = QLineEdit()
        self.dbEdit.setObjectName('gisaxsRawDBPosLineEdit')
        self.dbEdit.setPlaceholderText('the SPEC header\'s')
        self.dbEdit.setToolTip('The direct beam\'s column and row in pixels, typed as "column, row" (Return). '
                               'Empty: the SPEC header\'s DBPos. The page does not judge which is right')
        f.addRow('Direct beam', self.dbEdit)
        self.pinholeCheck = QCheckBox('Pinhole distance')
        self.pinholeCheck.setObjectName('gisaxsRawPinholeCheckBox')
        self.pinholeCheck.setToolTip('Ticked (the window\'s default): the horizontal angle (2θ) takes the S4–S5 '
                                     'pinhole distance at every Det_Th, as the main window\'s GISAXS view does. '
                                     'Unticked: the header\'s sample-detector distance. They differ for GISAXS, whose '
                                     'Det_Th is under 1°, where a GID cut would take the header\'s')
        f.addRow(self.pinholeCheck)
        lv.addWidget(box)
        self.geometry = QLabel('')
        self.geometry.setObjectName('gisaxsRawGeometryLabel')
        self.geometry.setWordWrap(True)
        self.geometry.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.geometry.setToolTip('The frame shown and the geometry the map is made with, as it came (typed or the SPEC '
                                 'header\'s); shown, not judged')
        lv.addWidget(self.geometry)
        self.provenance = QLabel('')
        self.provenance.setObjectName('gisaxsRawProvenanceLabel')
        self.provenance.setWordWrap(True)
        self.provenance.setToolTip('The series, the call and settings the result on show was made with (raw counts or '
                                   'per Monc, the geometry, the background, or none: nothing subtracted, and the '
                                   'bands of its cuts, Qz or Qxy in 1/Å)')
        lv.addWidget(self.provenance)
        self.status = QLabel('')
        self.status.setObjectName('gisaxsRawStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        c1, self.figF, self.canF = figure_card('The frame', height=300)
        c1.setObjectName('gisaxsRawFrameCard')
        c1.setToolTip('The frame as Experiment.gisaxs reads it before it is regridded (Experiment.gisaxs_frame), in '
                      'pixels; dashed, the direct beam\'s column and row (the geometry on the left). One frame or the '
                      'sum of the series, as chosen')
        rv.addWidget(c1, 3)
        c2, self.figM, self.canM = figure_card('Monc and the absorber, frame by frame', height=140)
        c2.setObjectName('gisaxsRawMonitorCard')
        c2.setToolTip('The monitor count (Monc) of each frame and its absorber number, as the SPEC file gives them; '
                      'the frame shown is marked')
        rv.addWidget(c2, 1)
        h.addWidget(right, 1)
        self.log.toggled.connect(self.log_changed)
        self.frameCombo.activated.connect(self.frame_chosen)
        self.distanceEdit.returnPressed.connect(self.distance_typed)
        self.dbEdit.returnPressed.connect(self.db_typed)
        self.pinholeCheck.toggled.connect(self.pinhole_changed)
        model.seriesChanged.connect(self.series_changed)
        model.settingsChanged.connect(self.sync)
        model.reduced.connect(self.show_state)
        model.busy.connect(self.show_state)
        model.saved.connect(self.show_state)
        self.fill_frames()
        self.sync()
        self.draw_all()

    def showEvent(self, ev):
        super().showEvent(ev)
        self.load()

    # ---- the controls
    def fill_frames(self):
        """The Frame combo: the sum, then each frame of the series on show (the core's frame records)."""
        self.frameCombo.blockSignals(True)
        self.frameCombo.clear()
        self.frameCombo.addItem('Sum of all')
        for fr in (self.model.frames() if self.model.exp is not None and self.model.scans else []):
            self.frameCombo.addItem('S# %d · F# %d' % (fr.scan, fr.index))
        self.frameCombo.setCurrentIndex(0)
        self.frameCombo.blockSignals(False)

    def point(self):
        """(scan, point) of the frame chosen, None for the sum."""
        k = self.frameCombo.currentIndex()
        frames = self.model.frames()
        return None if k <= 0 or k > len(frames) else (frames[k - 1].scan, frames[k - 1].index)

    def frame_chosen(self, *_a):
        self.load()
        self.draw_all()

    def sync(self):
        """The controls follow the settings (changed here or on another page); a frame whose settings changed is read
        again when the page is on show."""
        st = self.model.settings
        on = bool(st.get('log', True))
        if self.log.isChecked() != on:
            self.log.blockSignals(True)
            self.log.setChecked(on)
            self.log.blockSignals(False)
        if not self.distanceEdit.hasFocus():
            d = st.get('distance')
            self.distanceEdit.setText('' if d is None else '%g' % d)
        if not self.dbEdit.hasFocus():
            b = st.get('db_pos')
            self.dbEdit.setText('' if b is None else '%g, %g' % (b[0], b[1]))
        pin = bool(st.get('pinhole', True))
        if self.pinholeCheck.isChecked() != pin:
            self.pinholeCheck.blockSignals(True)
            self.pinholeCheck.setChecked(pin)
            self.pinholeCheck.blockSignals(False)
        self.show_counts()
        key = self._key()
        if self.isVisible() and key is not None and key != self.frame_for:      # also after an error: corrected, read
            QTimer.singleShot(0, self.load)
        elif self.frame is not None and self._drawn != (self.frame_for, on):    # only what the frame depends on
            QTimer.singleShot(0, self.draw_frame)

    def show_counts(self):
        self.counts.setText('raw counts (the preference)' if self.model.settings.get('raw_counts') else 'per Monc')

    def log_changed(self, on):
        self.model.change(log=bool(on))

    def distance_typed(self):
        try:
            v = parse_distance(self.distanceEdit.text())
        except ValueError as e:
            self.status.setText('Distance: %s' % e)
            return
        self.model.change(distance=v)

    def db_typed(self):
        try:
            v = parse_db_pos(self.dbEdit.text())
        except ValueError as e:
            self.status.setText('Direct beam: %s' % e)
            return
        self.model.change(db_pos=v)

    def pinhole_changed(self, on):
        self.model.change(pinhole=bool(on))

    # ---- reading the frame
    def _key(self):
        m = self.model
        if m.exp is None or not m.scans:
            return None
        return (m.exp, tuple(m.scans), self.point(), m.frame_key())

    def load(self):
        """Read the frame of the series on show (frame_job) unless it is read or being read; one being read for
        something no longer on show is cancelled and this one is read once it has landed. The sum is taken from the
        model's result when that is of the series and settings on show (no second read). Returns whether a read
        started."""
        self.model.follow_preference()
        self.show_counts()
        key = self._key()
        if key is None or (self.frame_for == key and (self.frame is not None or self.frame_error is not None)):
            return False
        if self.running:
            if self.running_for != key and self.progress is not None:
                self.progress.cancel()
            return False
        held = self.held_frame(key)
        if held is not None:
            self.frame, self.frame_error, self.frame_for = held, None, key
            self.draw_all()
            return False
        from lss_core import progress as progressmod
        self.running, self.running_for = True, key
        self.progress = p = progressmod.Progress('Reading the GISAXS frame', track=False)
        exp, scans, point, _fk = key
        st = dict(self.model.settings)
        w = Worker(lambda: frame_job(exp, list(scans), point, st, progress=p))
        w.key = key
        w.done.connect(self._frame_done)        # a slot, not a lambda: the page may go first
        w.start()
        self.draw_all()
        return True

    def held_frame(self, key):
        """The frame of the sum as a GISAXSFrame from the model's result, when that was made from the series and
        settings on show: the map holds the frame it was regridded from (``pixel_data``), so no second read is made.
        None otherwise (a single frame, or no current result)."""
        m = self.model
        r = m.result
        if key[2] is not None or r is None or not m.current():
            return None
        from lss_core import gisaxs as gisaxsmod
        g = r.map.geometry
        shape = (g.nrows, g.ncols)
        return gisaxsmod.GISAXSFrame(np.asarray(r.map.pixel_data, float).reshape(shape),
                                     np.asarray(r.map.pixel_error, float).reshape(shape), g, list(r.map.labels),
                                     list(r.map.scans), dict(r.map.settings))

    def closeEvent(self, ev):
        if self.progress is not None and self.running:
            self.progress.cancel()
        super().closeEvent(ev)

    def series_changed(self):
        if self.progress is not None and self.running:
            self.progress.cancel()                # the read is of the series before
        self.frame, self.frame_for, self.frame_error = None, None, None
        self.fill_frames()
        self.draw_all()
        if self.isVisible():
            self.load()

    @pyqtSlot(object)
    def _frame_done(self, out):
        from lss_core import progress as progressmod
        w = self.sender()
        self.running, self.progress = False, None
        if w is None or w.key != self._key() or isinstance(out, progressmod.Cancelled):
            # another series, file or setting meanwhile, or the read was cancelled: dropped, the one on show read next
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
        """The status and the provenance line follow the model (a run started, landed, failed or saved); the status
        of a run that is no longer in flight is cleared with it (#639)."""
        self.provenance.setText(provenance(self.model) if self.model.scans else '')
        self.status.setText(self.status_line())

    def status_line(self):
        m = self.model
        if m.exp is None or not m.scans:
            return status_text(m)
        if self.running:
            return 'Reading the frame…'
        if self.frame_error is not None:
            return 'The frame could not be read: %s' % self.frame_error
        return status_text(m)

    def draw_all(self):
        self.show_state()
        self.draw_frame()
        self.draw_monitor()

    def draw_frame(self):
        from matplotlib.colors import LogNorm
        self.figF.clf()
        ax = self.figF.add_subplot(111)
        m = self.frame
        if m is None:
            message_on(ax, self.status_line() or 'Reading the frame…')
            self.geometry.setText('')
            self._drawn = None
            self.canF.draw_idle()
            return
        g = m.geometry
        img = np.asarray(m.data, float)
        pos = img[np.isfinite(img) & (img > 0)]
        norm = LogNorm(vmin=float(pos.min()), vmax=float(pos.max())) if (
            self.model.settings.get('log', True) and pos.size and pos.max() > pos.min()) else None
        ax.imshow(np.where(img > 0, img, np.nan) if norm is not None else img, norm=norm, cmap='viridis',
                  aspect='auto', interpolation='nearest', extent=(-0.5, g.ncols - 0.5, g.nrows - 0.5, -0.5))
        ax.axvline(g.xcenter, color='r', ls='--', lw=0.8)
        ax.axhline(g.ycenter, color='r', ls='--', lw=0.8)
        ax.plot([g.xcenter], [g.ycenter], 'r+', ms=8)
        ax.set_xlim(-0.5, g.ncols - 0.5)
        ax.set_ylim(g.nrows - 0.5, -0.5)
        ax.set_xlabel('column (pixel)')
        ax.set_ylabel('row (pixel)')
        self._drawn = (self.frame_for, bool(self.model.settings.get('log', True)))
        n = len(m.labels)
        ax.set_title('%s · %s' % (m.labels[0] if n == 1 else 'sum of %d frames' % n,
                                  'raw counts' if m.settings.get('raw_counts') else 'per Monc'), fontsize=8)
        self.geometry.setText('%s: %s' % ('Frame ' + m.labels[0] if n == 1 else 'Sum of %d frames' % n,
                                          geometry_text(g, self.model.settings)))
        self.canF.draw_idle()

    def draw_monitor(self):
        self.figM.clf()
        am = self.figM.add_subplot(111)
        frames = self.model.frames() if self.model.exp is not None and self.model.scans else []
        if not frames:
            message_on(am, self.status_line() or 'No frames')
        else:
            n = np.arange(1, len(frames) + 1)
            am.plot(n, [fr.monitor for fr in frames], 'o-', ms=3, lw=0.8, color='C0')
            am.set_ylabel('Monc')
            ab = am.twinx()
            ab.step(n, [fr.absorber for fr in frames], where='mid', color='C3', lw=0.8)
            ab.set_ylabel('absorber', color='C3')
            am.set_xlabel('frame')
            p = self.point()
            if p is not None:
                k = [(fr.scan, fr.index) for fr in frames].index(p) + 1
                am.axvline(k, color='k', ls=':', lw=0.8)
        self.canM.draw_idle()


PAGES = {'raw': RawPage}
Model = GISAXSModel                   # expgui/window.py's registry asks every experiment module for Model and PAGES
