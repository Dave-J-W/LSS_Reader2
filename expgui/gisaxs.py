"""The experiment layout's GISAXS experiment, functional (#399, part 5; the owner, 2026-12-10: every experiment of the
layout functional, GISAXS fifth). Its pages share one model (``GISAXSModel``) whose every number is an lss_core call
made in a worker thread (expgui/base.py's Worker). This module holds the model, the Input box with its Background, the
Raw data page and Reduce & fit (the q map, the qy and qz cuts with their bands typed or dragged, the Geometry, Save,
Export and the card of what waits for a method), and Dynamics (the band's intensity and position per frame
against time), and Compare (the saved cuts overlaid, qy and qz cuts on axes of their own, with a ratio to the first
ticked of each direction).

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
import json
import math
import os
import re

import numpy as np
from PyQt5.QtCore import Qt, QTimer, pyqtSlot
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                             QLineEdit, QPushButton, QVBoxLayout, QWidget)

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
        (lss_core.gisaxs.items, with the recipe the core wrote: its summary, no grid, which Export writes and the
        recipe remakes) and each cut that was made as kind 'gisaxs cut'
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

    def export_stem(self):
        """The stem Export offers: '<SPEC name>_S<scans>' in the output folder (never beside the data, nor in the
        working directory): ``out_dir``, else the layout's own folder for the file (base.default_out_dir).
        ValueError, with a sentence, with no file open."""
        if not self.spec:
            raise ValueError('open a SPEC file first: there is no output folder')
        folder = self.out_dir or base.default_out_dir(self.spec)
        scans = base.scans_text(self.scans).replace(', ', '_')
        return os.path.join(folder, '%s_S%s' % (os.path.basename(self.spec), scans))

    def export(self, stem):
        """The result on show as files: the map as the window's GISAXS Export (lss_core.gisaxs.save:
        ``<stem>_gisaxs.txt``) and each cut that was made as the other cuts are written (GISAXSCut.save, through
        lss_core.cuts.save: ``<stem>_qy_S# …_cut.txt`` and ``<stem>_qz_S# …_cut.txt``). Returns the paths written."""
        from lss_core import gisaxs as gisaxsmod
        r = self.result
        if r is None:
            raise ValueError('reduce first: there is nothing to export')
        stem = base.export_stem(stem, EXPORT_ENDINGS)               # 'x_gisaxs.txt' chosen: not 'x_gisaxs.txt_gisaxs.txt'
        paths = [gisaxsmod.save(stem, r.map)]
        for c, tag in ((r.qy_cut, '_qy_'), (r.qz_cut, '_qz_')):
            if c is not None:
                paths += c.save(stem + tag)
        return paths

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


def parse_band(text):
    """The typed band (1/Å): None for an empty field (no band: no cut), else (low, high); ValueError with a short
    sentence for anything that is not two numbers, low first."""
    t = str(text or '').strip()
    if not t:
        return None
    parts = [p for p in t.replace(',', ' ').replace(';', ' ').replace(':', ' ').split() if p]
    try:
        if len(parts) != 2:
            raise ValueError
        lo, hi = float(parts[0]), float(parts[1])
        if not (math.isfinite(lo) and math.isfinite(hi)):
            raise ValueError
    except ValueError:
        raise ValueError('type the band as "low, high" (1/Å), not %r' % t) from None
    if hi < lo:
        raise ValueError('the band is empty: the low end %g is above the high end %g' % (lo, hi))
    return (lo, hi)


def band_field_text(band):
    """The typed field's text for a band: 'low, high', every digit it holds (a drag sets 4 decimals)."""
    return '' if band is None else '%s, %s' % (repr(float(band[0])), repr(float(band[1])))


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
        'horizontal angle at the sample–detector distance')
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


# ---------------------------------------------------------------- Reduce & fit
CUT_BAND = ('A cut sums every bin of the map whose value lies in the band, both ends included (lss_core.gisaxs.cut: '
            'the sum of the map\'s cells, with its exact error); a band holding no bin makes no cut')
BAND_TIP = {'H': ('The qy cut\'s band: a range of Qz in 1/Å, typed as "low, high" (Return). The cut along Qxy sums the '
                  'map\'s bins between the two Qz values. Empty: no qy cut. Dragging vertically on the map sets the '
                  'same band (to 4 decimals), and a double-click on the map clears it. No default is given: which '
                  'band to cut is for you to say. ' + CUT_BAND),
            'V': ('The qz cut\'s band: a range of Qxy in 1/Å, typed as "low, high" (Return). The cut along Qz sums '
                  'the map\'s bins between the two Qxy values. Empty: no qz cut. Dragging horizontally on the map '
                  'sets the same band (to 4 decimals), and a double-click on the map clears it. No default is '
                  'given: which band to cut is for you to say. ' + CUT_BAND)}
NO_BAND = {'H': 'No band: type a Qz band (1/Å) beside this card, or drag vertically on the map',
           'V': 'No band: type a Qxy band (1/Å) beside this card, or drag horizontally on the map'}
CUT_NAME = {'H': 'qy cut', 'V': 'qz cut'}
BAND_KEY = {'H': 'qy_band', 'V': 'qz_band'}
BAND_AXIS = {'H': 'Qz', 'V': 'Qxy'}
BAND_COLOUR = {'H': 'w', 'V': 'tab:orange'}
# what the plan's Ruling 1 left open: said where the box is
PINHOLE_TIP = ('Ticked (the main window\'s default): the horizontal angle (2θ) takes the S4–S5 pinhole distance at '
               'every Det_Th, as the window\'s GISAXS view does. Ordinary cuts (GID) take it only above Det_Th 1°, '
               'and a GISAXS map\'s Det_Th is under 1°, so the two give different Qxy. Unticked: the header\'s '
               'sample-detector distance. Which one a GISAXS map should use has not been chosen by the owner yet, '
               'so the window\'s is kept')
# what F104 asks of GISAXS that no method has been chosen for yet: said on Reduce & fit, nothing drawn for it
WAITING = ('the Yoneda-band finder', 'the DWBA refraction correction', 'the beam-stop mask')
WAITING_TIP = ('The owner\'s GISAXS feature request (F104, issue #279) asks for these, and no method has been chosen '
               'for them yet, so the page draws nothing for them rather than a guess. The Yoneda-band finder: how the '
               'band is found and how wide it is are not given, so a band is typed or dragged by hand. The DWBA '
               'refraction correction: the map\'s Qz is the geometric one, with no refraction at the surface; which '
               'model and which refractive index to correct with are not given. The beam-stop mask: which pixels a '
               'beam stop hides is not recorded in the SPEC file, and no mask has been given')
# what Export adds, taken off a chosen name: the map's, a summed cut's (several frames: GISAXSCut.save) and a cut's
EXPORT_ENDINGS = ('_gisaxs.txt', '_sumcut.txt', '_cut.txt')
DRAG = (('qy cut (Qz band)', 'H'), ('qz cut (Qxy band)', 'V'))


class ReducePage(QWidget):
    """GISAXS › Reduce & fit: the q map (Experiment.gisaxs) on a log colour scale with the two bands drawn, the qy cut
    (a Qz band, summed along Qxy) and the qz cut (a Qxy band, summed along Qz), each band typed in a field or dragged
    on the map (the same setting), the Geometry the map is made with, Reduce and Stop, Save and Export, and a card
    naming what waits for a method (F104). Saved by itself once per series, settings and file. Nothing is computed
    here: the map and the cuts are the model's job (``gisaxs_job``)."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('gisaxsReducePage')
        self.history = None
        self.band_msg = {'H': '', 'V': ''}            # what a typed band that cannot be read says, on its card
        self.target = 'H'                             # the cut a drag on the map sets
        self.selector = None
        self._shown = None                            # the selector's extents as show_band set them
        self._patches = []                            # the other cut's band, drawn static
        self._manual = False                          # "Use SPEC values" unticked (the fields may still be empty)
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('GISAXS · Reduce & fit', 'The q map and the qy and qz cuts of it, each band typed or '
                                 'dragged by hand (Experiment.gisaxs, Experiment.gisaxs_cut)')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        self.edits = {}
        for d in DIRECTIONS:
            box = QGroupBox('%s' % CUT_NAME[d])
            box.setToolTip(BAND_TIP[d])
            f = QFormLayout(box)
            e = QLineEdit()
            e.setObjectName('gisaxsReduce%sBandLineEdit' % ('Qy' if d == 'H' else 'Qz'))
            e.setPlaceholderText('low, high')
            e.setToolTip(BAND_TIP[d])
            f.addRow('%s band (1/Å)' % BAND_AXIS[d], e)
            lv.addWidget(box)
            self.edits[d] = e
            e.editingFinished.connect(lambda d=d: self.band_typed(d))
        box = QGroupBox('Map')
        f = QFormLayout(box)
        self.dragCombo = QComboBox()
        self.dragCombo.setObjectName('gisaxsReduceDragComboBox')
        for label, d in DRAG:
            self.dragCombo.addItem(label, d)
        self.dragCombo.setToolTip('Which band a drag on the map sets: the qy cut\'s Qz band (dragged vertically) or '
                                  'the qz cut\'s Qxy band (dragged horizontally). The other band stays drawn, '
                                  'dashed. The two cannot be dragged at once: one drag, one band. A dragged edge is '
                                  'rounded to 4 decimals (1/Å); a drag narrower than 1e-4 1/Å counts as a click and '
                                  'changes nothing, so a band that narrow is typed')
        f.addRow('Drag sets', self.dragCombo)
        self.log = QCheckBox('Log scale')
        self.log.setObjectName('gisaxsReduceLogCheckBox')
        self.log.setToolTip('The map\'s colours and the cuts\' intensity axes on a log scale (display only; points at '
                            'or below zero are not drawn)')
        f.addRow(self.log)
        lv.addWidget(box)
        box = QGroupBox('Geometry')
        box.setToolTip('What the q map is made from (Experiment.gisaxs): the SPEC header\'s sample-detector distance '
                       'and direct beam (DBPos), unless typed here, as the main window\'s GISAXS controls')
        f = QFormLayout(box)
        self.useSpec = QCheckBox('Use SPEC values')
        self.useSpec.setObjectName('gisaxsReduceUseSpecCheckBox')
        self.useSpec.setToolTip('Ticked (the default): the distance and the direct beam come from the SPEC header. '
                                'Unticked: type them below (Return); an empty field keeps the header\'s value. The '
                                'page does not judge which is right')
        f.addRow(self.useSpec)
        self.distanceEdit = QLineEdit()
        self.distanceEdit.setObjectName('gisaxsReduceDistanceLineEdit')
        self.distanceEdit.setToolTip('The sample-detector distance in mm, typed (Return). Empty: the SPEC header\'s '
                                     'S2D_Dist (shown in grey). Offered when Use SPEC values is unticked')
        f.addRow('Distance (mm)', self.distanceEdit)
        self.dbEdit = QLineEdit()
        self.dbEdit.setObjectName('gisaxsReduceDBPosLineEdit')
        self.dbEdit.setToolTip('The direct beam\'s column and row in pixels, typed as "column, row" (Return). Empty: '
                               'the SPEC header\'s DBPos (shown in grey). Offered when Use SPEC values is unticked')
        f.addRow('DBPos (col, row)', self.dbEdit)
        self.pinholeCheck = QCheckBox('Pinhole distance')
        self.pinholeCheck.setObjectName('gisaxsReducePinholeCheckBox')
        self.pinholeCheck.setToolTip(PINHOLE_TIP)
        f.addRow(self.pinholeCheck)
        lv.addWidget(box)
        box = QGroupBox('Reduce')
        f = QFormLayout(box)
        row = QHBoxLayout()
        self.reduceButton = QPushButton('Reduce')
        self.reduceButton.setObjectName('gisaxsReduceReducePushButton')
        self.reduceButton.setToolTip('Make the map and the cuts again with the settings on show (a page put on show '
                                     'does it by itself)')
        self.stopButton = QPushButton('Stop')
        self.stopButton.setObjectName('gisaxsReduceStopPushButton')
        self.stopButton.setToolTip('End the map and cuts being made: they stop before the next frame is read; the map '
                                   'and plots on show stay')
        row.addWidget(self.reduceButton)
        row.addWidget(self.stopButton)
        f.addRow(row)
        lv.addWidget(box)
        box = QGroupBox('Save')
        f = QFormLayout(box)
        self.saveButton = QPushButton('Save')
        self.saveButton.setObjectName('gisaxsReduceSavePushButton')
        self.saveButton.setToolTip('Save the map (kind gisaxs map) and each cut that was made (kind gisaxs cut) into '
                                   'the workbook in the output folder again, as your own copy (each result is saved '
                                   'by itself once per series, settings and file already), each with its recipe. The '
                                   'map is saved as its recipe and a summary (its shape, Q ranges, total, geometry), '
                                   'not cell by cell: Export writes its cells, and the recipe remakes them')
        self.exportButton = QPushButton('Export…')
        self.exportButton.setObjectName('gisaxsReduceExportPushButton')
        self.exportButton.setToolTip('Write the map as the window\'s Export GISAXS (_gisaxs.txt) and each cut as the '
                                     'other cuts are written (_qy_…_cut.txt, _qz_…_cut.txt); offered in the output '
                                     'folder, never beside the data')
        f.addRow(self.saveButton)
        f.addRow(self.exportButton)
        lv.addWidget(box)
        self.provenance = QLabel('')
        self.provenance.setObjectName('gisaxsReduceProvenanceLabel')
        self.provenance.setWordWrap(True)
        self.provenance.setToolTip('The series, the call and settings the result on show was made with (raw counts or '
                                   'per Monc, the geometry, the background, or none: nothing subtracted, and the '
                                   'bands of its cuts, Qz or Qxy in 1/Å), and its workbook id once saved')
        lv.addWidget(self.provenance)
        self.status = QLabel('')
        self.status.setObjectName('gisaxsReduceStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        c1, self.figQ, self.canQ = figure_card('The q map', height=300)
        c1.setObjectName('gisaxsReduceMapCard')
        c1.setToolTip('The GISAXS q map (Experiment.gisaxs: the frame regridded onto Qxy and Qz in 1/Å) on a log '
                      'colour scale; bins outside the data are not drawn. The qy cut\'s Qz band (white) and the qz '
                      'cut\'s Qxy band (orange) are drawn: drag on the map to set the band chosen under Drag sets '
                      '(drag an edge to resize it, a drag inside the band makes a new band), double-click to clear '
                      'it. A drag narrower than 1e-4 1/Å counts as a click (type such a band). With the toolbar\'s '
                      'zoom or pan on, a drag zooms or pans instead')
        rv.addWidget(c1, 3)
        row2 = QHBoxLayout()
        self.cards, self.figs, self.cans = {}, {}, {}
        for d in DIRECTIONS:
            c, fig, can = figure_card('The %s' % CUT_NAME[d], height=200)
            c.setObjectName('gisaxsReduce%sCutCard' % ('Qy' if d == 'H' else 'Qz'))
            c.setToolTip('The %s ± its exact error (Experiment.gisaxs_cut of the map above): the map\'s bins in the '
                         '%s band summed, along %s. %s' % (CUT_NAME[d], BAND_AXIS[d], 'Qxy' if d == 'H' else 'Qz',
                                                           CUT_BAND))
            self.cards[d], self.figs[d], self.cans[d] = c, fig, can
            row2.addWidget(c)
        rv.addLayout(row2, 2)
        self.waiting = QGroupBox('Waiting for a method (F104, #279)')
        self.waiting.setObjectName('gisaxsReduceWaitingCard')
        self.waiting.setToolTip(WAITING_TIP)
        wv = QVBoxLayout(self.waiting)
        self.waitingLabel = QLabel('\n'.join('• %s' % w for w in WAITING))
        self.waitingLabel.setObjectName('gisaxsReduceWaitingLabel')
        self.waitingLabel.setToolTip(WAITING_TIP)
        wv.addWidget(self.waitingLabel)
        rv.addWidget(self.waiting)
        h.addWidget(right, 1)
        self.dragCombo.currentIndexChanged.connect(self.target_changed)
        self.log.toggled.connect(self.log_changed)
        self.useSpec.toggled.connect(self.use_spec_changed)
        self.distanceEdit.returnPressed.connect(self.distance_typed)
        self.dbEdit.returnPressed.connect(self.db_typed)
        self.pinholeCheck.toggled.connect(self.pinhole_changed)
        self.reduceButton.clicked.connect(model.reduce)
        self.stopButton.clicked.connect(model.stop_clicked)
        self.saveButton.clicked.connect(self.save)
        self.exportButton.clicked.connect(self.export)
        self._dbl = self.canQ.mpl_connect('button_press_event', self.map_double_clicked)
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
        """The controls follow the settings (changed here or on another page); the bands drawn on the map follow
        them at once, before the run they start has landed."""
        st = self.model.settings
        for d in DIRECTIONS:
            if not self.edits[d].hasFocus() and not self.band_msg[d]:
                self.edits[d].setText(band_field_text(st.get(BAND_KEY[d])))
        on = bool(st.get('log', True))
        pin = bool(st.get('pinhole', True))
        for box, v in ((self.log, on), (self.pinholeCheck, pin)):
            if box.isChecked() != v:
                box.blockSignals(True)
                box.setChecked(v)
                box.blockSignals(False)
        typed = st.get('distance') is not None or st.get('db_pos') is not None
        use = not (typed or self._manual)
        if self.useSpec.isChecked() != use:
            self.useSpec.blockSignals(True)
            self.useSpec.setChecked(use)
            self.useSpec.blockSignals(False)
        self.distanceEdit.setEnabled(not use)
        self.dbEdit.setEnabled(not use)
        g = self.model.result.map.geometry if self.model.result is not None else None
        self.distanceEdit.setPlaceholderText('the SPEC header\'s' if g is None else 'SPEC header: %g' % g.distance)
        self.dbEdit.setPlaceholderText('the SPEC header\'s' if g is None else 'SPEC header: %g, %g'
                                       % (g.xcenter, g.ycenter))
        if not self.distanceEdit.hasFocus():
            d = st.get('distance')
            self.distanceEdit.setText('' if d is None else '%g' % d)
        if not self.dbEdit.hasFocus():
            b = st.get('db_pos')
            self.dbEdit.setText('' if b is None else '%g, %g' % (b[0], b[1]))
        self.show_band()
        if self.model.result is not None:
            self.draw_bands()

    def target_changed(self, *_a):
        self.target = self.dragCombo.currentData() or 'H'
        if self.model.result is not None:
            self.draw_map()                       # the selector of the other direction

    def log_changed(self, on):
        self.model.change(log=bool(on))
        if self.model.result is not None:
            self.draw_map()
            self.draw_cuts()

    def use_spec_changed(self, on):
        """Ticked: the header's values (typed ones cleared); unticked: the fields are offered."""
        self._manual = not on
        if on:
            self.model.change(distance=None, db_pos=None)
        self.sync()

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
            self.status.setText('DBPos: %s' % e)
            return
        self.model.change(db_pos=v)

    def pinhole_changed(self, on):
        self.model.change(pinhole=bool(on))

    def band_typed(self, d):
        """A band typed (Return, or the field left): empty clears it; a reading that fails is said on the cut's card
        and the setting stays; else the model's band, which reduces again."""
        try:
            band = parse_band(self.edits[d].text())
        except ValueError as e:
            self.band_msg[d] = str(e)
            self.draw_cut(d)
            return
        self.band_msg[d] = ''
        self.model.change(**{BAND_KEY[d]: band})
        self.edits[d].setText(band_field_text(band))
        self.draw_cut(d)

    # ---- dragging a band
    def band_on_show(self, d=None):
        return self.model.settings.get(BAND_KEY[d or self.target])

    def make_selector(self, ax):
        """The target cut's band as a span on the map's axes (base.band_selector: GID's settings), made again with
        the axes: vertical for the qy cut (a Qz range), horizontal for the qz cut (a Qxy range)."""
        # a matplotlib callback, not a slot connected to a worker's signal (the @pyqtSlot rule is about those)
        self.selector = base.band_selector(ax, self.span_selected, 'vertical' if self.target == 'H' else 'horizontal',
                                           dict(facecolor=BAND_COLOUR[self.target], alpha=0.25))
        self.show_band()

    def show_band(self):
        """The selector shows the target's band on show; hidden while there is none, so that a press anywhere starts
        one."""
        s = self.selector
        if s is None:
            return
        band = self.band_on_show()
        if band is not None:
            s.extents = (float(band[0]), float(band[1]))
            self._shown = tuple(float(v) for v in s.extents)
        else:
            self._shown = None
        s.set_visible(band is not None)
        self.canQ.draw_idle()

    def draw_bands(self):
        """The band of the cut a drag does not set, drawn static and dashed; redrawn as the settings change."""
        ax = self.figQ.axes[0] if self.figQ.axes and self.model.result is not None else None
        for p in self._patches:
            try:
                p.remove()
            except (ValueError, NotImplementedError):
                pass
        self._patches = []
        if ax is None:
            return
        other = 'V' if self.target == 'H' else 'H'
        band = self.band_on_show(other)
        if band is not None:
            span = ax.axhspan if other == 'H' else ax.axvspan
            self._patches.append(span(float(band[0]), float(band[1]), facecolor=BAND_COLOUR[other], alpha=0.2,
                                      edgecolor=BAND_COLOUR[other], ls='--', lw=0.8))
        self.canQ.draw_idle()

    def span_selected(self, lo, hi):
        """A drag ended: the target's band, rounded to 4 decimals (what a field shows), into the model's setting, which
        reduces again; a drag that rounds to no width, or a release on the band as shown (a press on an edge let go
        without a move), is a click, nothing changes, and the band on show is shown again after the selector's own
        release is done (QTimer, 0 ms: on a zero span matplotlib hides the selector after calling this)."""
        lo, hi = sorted((round(float(lo), 4), round(float(hi), 4)))
        if hi <= lo or (float(lo), float(hi)) == self._shown:
            QTimer.singleShot(0, self.show_band)
            return
        d = self.target
        self.band_msg[d] = ''
        self.model.change(**{BAND_KEY[d]: (lo, hi)})
        QTimer.singleShot(0, self.show_band)

    def map_double_clicked(self, event):
        """A left double-click on the map clears the target's band (so its cut): not while the toolbar's zoom or pan
        holds the canvas's widget lock (the mouse is theirs then)."""
        if not base.band_double_click(event, self.canQ) or self.model.result is None:
            return
        self.band_msg[self.target] = ''
        self.model.change(**{BAND_KEY[self.target]: None})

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
        stem = QFileDialog.getSaveFileName(self, 'Export the map and the cuts (a stem)', start)[0]
        if stem:
            self.export_to(stem)

    def export_to(self, stem):
        try:
            os.makedirs(os.path.dirname(stem) or '.', exist_ok=True)
            paths = self.model.export(stem)
        except Exception as e:                     # noqa: BLE001 (said)
            self.status.setText('Not exported: %s' % e)
            return []
        self.status.setText('Exported %d file%s: %s' % (len(paths), '' if len(paths) == 1 else 's',
                                                        ', '.join(os.path.basename(p) for p in paths)))
        return paths

    # ---- the state and the drawing
    def show_provenance(self, *_a):
        """A save: the provenance line names its id."""
        self.provenance.setText(provenance(self.model) if self.model.scans else '')

    def show_state(self, *_a):
        """A run started, queued or stopping (``busy``): the status, buttons and provenance only; the cards are drawn
        when a result lands (``reduced``). With no result on show the cards' message follows."""
        m = self.model
        r = m.result
        self.status.setText(status_text(m))
        self.stopButton.setEnabled(bool(m.running) and not m.stopping())
        self.reduceButton.setEnabled(m.exp is not None and bool(m.scans))
        self.saveButton.setEnabled(r is not None)
        self.exportButton.setEnabled(r is not None)
        self.show_provenance()
        if r is None:
            self.draw_map()
            self.draw_cuts()

    def show_result(self, *_a):
        """A result landed (or an error, ``reduced``), or another series: everything drawn once. After a Stop or
        settings that cannot be read the result on show stays, and so do its plots."""
        self.show_state()
        if self.model.result is not None:          # show_state drew the cards' message already
            self.sync()
            self.draw_map()
            self.draw_cuts()

    def draw_map(self):
        from matplotlib.colors import LogNorm
        from lss_core import gisaxs as gisaxsmod
        if self.selector is not None:              # its axes go with clf: its canvas events go with them
            self.selector.disconnect_events()
            self.selector, self._shown = None, None
        self._patches = []
        self.figQ.clf()
        ax = self.figQ.add_subplot(111)
        r = self.model.result
        if r is None:
            message_on(ax, self.status.text() or 'Choose scans')
            self.canQ.draw_idle()
            return
        m = r.map
        data = np.asarray(m.data, float)
        shown = np.where(np.isfinite(data) & (data != gisaxsmod.FILL), data, np.nan)    # outside the data: not drawn
        pos = shown[np.isfinite(shown) & (shown > 0)]
        norm = LogNorm(vmin=float(pos.min()), vmax=float(pos.max())) if (
            self.model.settings.get('log', True) and pos.size and pos.max() > pos.min()) else None
        if norm is not None:
            shown = np.where(shown > 0, shown, np.nan)
        ax.pcolormesh(m.qxy, m.qz, np.ma.masked_invalid(shown), norm=norm, cmap='viridis', shading='nearest',
                      rasterized=True)
        ax.set_xlabel('Qxy (1/Å)')
        ax.set_ylabel('Qz (1/Å)')
        n = len(m.labels)
        ax.set_title('%s · %s' % (m.labels[0] if n == 1 else 'sum of %d frames' % n,
                                  'raw counts' if m.settings.get('raw_counts') else 'per Monc'), fontsize=8)
        self.make_selector(ax)
        self.draw_bands()
        self.canQ.draw_idle()

    def draw_cuts(self):
        for d in DIRECTIONS:
            self.draw_cut(d)

    def draw_cut(self, d):
        from views import plot as V
        fig = self.figs[d]
        fig.clf()
        ax = fig.add_subplot(111)
        r = self.model.result
        cut = None if r is None else (r.qy_cut if d == 'H' else r.qz_cut)
        err = None if r is None else (r.qy_error if d == 'H' else r.qz_error)
        if self.band_msg[d]:
            message_on(ax, self.band_msg[d])
        elif r is None:
            message_on(ax, self.status.text() or 'Choose scans')
        elif cut is None and err is not None:
            message_on(ax, 'No cut: %s' % err)
        elif cut is None:
            message_on(ax, NO_BAND[d])
        else:
            c = np.asarray(cut.data, float)
            log = bool(self.model.settings.get('log', True))
            V.points(ax, c[:, 0], c[:, 1], c[:, 2], k=0 if d == 'H' else 1, joined=True, log=log,
                     label=CUT_NAME[d])
            if log:
                ax.set_yscale('log', nonpositive='mask')
            ax.set_xlabel('%s (1/Å)' % ('Qxy' if d == 'H' else 'Qz'))
            ax.set_ylabel('I, %s %s 1/Å' % (BAND_AXIS[d], band_text(cut.range)))
        self.cans[d].draw_idle()


# ---------------------------------------------------------------- Dynamics
TIMES = (('Clock', 'clock'), ('Exposure', 'exposure'))       # Experiment.gisaxs_track's time= (as burn's)
DYNAMICS_DIRECTIONS = (('qy cut (Qz band)', 'H'), ('qz cut (Qxy band)', 'V'))
NO_TRACK_BAND = {'H': 'No qy cut band: set a Qz band on Reduce & fit (typed, or dragged on the map), then Run',
                 'V': 'No qz cut band: set a Qxy band on Reduce & fit (typed, or dragged on the map), then Run'}
SUMMARY_TIP = ('The trend comparison\'s summary (lss_core.trends.compare with its defaults: the models by AICc, a 5 % '
               'change at 95 % confidence), of the band\'s intensity, fitted with the frames\' own errors without the '
               'background\'s part, which every frame shares; below, once a track is on show, how the times were read '
               'and which frames have no position')
POSITION_AXIS = {'H': 'Qxy', 'V': 'Qz'}


@dataclasses.dataclass
class TrackOut:
    """A Dynamics run: the scans and keywords it was made with, and its lss_core.gisaxs.Track."""
    scans: list
    kw: dict
    track: object


def track_job(exp, scans, kw):
    """Experiment.gisaxs_track of ``scans`` with the keywords ``kw`` (the direction, band, time axis, background scans
    and the map's settings the page read in the GUI thread), in the page's worker thread (only the arguments are
    read): the map's keywords are made as the model makes them (``map_kwargs``), the background scans becoming every
    frame of theirs on disk."""
    mk = map_kwargs(exp, dict(kw))
    return TrackOut(list(scans), dict(kw), exp.gisaxs_track(list(scans), kw['direction'], kw['band'],
                                                            time=kw['time'], **mk))


class DynamicsPage(base.DynamicsBase):
    """GISAXS › Dynamics: the band's intensity and its position (the intensity-weighted centroid along the cut's axis)
    frame by frame against time (Experiment.gisaxs_track: each frame's map cut over the band, its points summed), the
    trend models of lss_core.trends.compare at its own defaults on the intensity (no verdict of the page's own). The
    series, geometry and background are those on show (the model's); the band is the model's qy band (a Qz range) or
    qz band (a Qxy range), by the direction here, and the time axis is the page's. Run runs it in the page's own
    worker; it is saved once per series and recipe (kind 'other', with its trend, lss_core.gisaxs.track_items). The
    run, its queue and the save once are base.DynamicsBase's."""

    WHAT = 'The track'
    CHOOSE = 'Choose scans: select them in the list and press Use selected'
    BUSY = 'Making the maps of %s frame by frame…'
    KW_ERROR = '%s'

    def __init__(self, model):
        super().__init__()
        self.init_runs(model)
        self.setObjectName('gisaxsDynamicsPage')
        self._picked = None               # (Experiment, scans) of the series the result drawn is of
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('GISAXS · Dynamics', 'The band\'s intensity and position frame by frame against '
                                 'time (Experiment.gisaxs_track)')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        box = QGroupBox('Track')
        box.setToolTip('Each frame of the scans on show made into a map of its own and cut over the band set on '
                       'Reduce & fit, the points of the cut summed (the band\'s intensity) and their centroid taken '
                       '(its position), with the background subtracted (Experiment.gisaxs_track). ' + CUT_BAND)
        f = QFormLayout(box)
        self.directionCombo = QComboBox()
        self.directionCombo.setObjectName('gisaxsDynamicsDirectionComboBox')
        for text, key in DYNAMICS_DIRECTIONS:
            self.directionCombo.addItem(text, key)
        self.directionCombo.setToolTip('Which cut\'s band is tracked: the qy cut\'s (a Qz band, the cut along Qxy) or '
                                       'the qz cut\'s (a Qxy band, the cut along Qz), as set on Reduce & fit. The '
                                       'position is the centroid along the cut\'s axis (Qxy for the qy cut, Qz for the '
                                       'qz cut). With no band set there, Run says how to set one; none is chosen for you')
        f.addRow('Cut', self.directionCombo)
        self.timeCombo = QComboBox()
        self.timeCombo.setObjectName('gisaxsDynamicsTimeComboBox')
        for text, key in TIMES:
            self.timeCombo.addItem(text, key)
        self.timeCombo.setToolTip('Clock: the wall time at the middle of each frame, from the scans\' point times '
                                  '(or each scan\'s #D and the counts before), in seconds since the first frame '
                                  'began. Exposure: the counting time accumulated over the frames, at the middle of '
                                  'each, as the burn test\'s. Where the clock cannot be read, the counting time is '
                                  'used, and the notes say so')
        f.addRow('Time', self.timeCombo)
        self.bandLabel = QLabel('')
        self.bandLabel.setObjectName('gisaxsDynamicsBandLabel')
        self.bandLabel.setWordWrap(True)
        f.addRow('Band', self.bandLabel)
        self.runButton = QPushButton('Run')
        self.runButton.setObjectName('gisaxsDynamicsRunPushButton')
        self.runButton.setToolTip('Make the map of every frame of the scans on show, sum the band of its cut and take '
                                  'the band\'s centroid, and fit the trend models to the intensity '
                                  '(lss_core.trends.compare, with its own defaults); saved by itself once per series '
                                  'and settings')
        f.addRow(self.runButton)
        lv.addWidget(box)
        self.summary = QLabel('')
        self.summary.setObjectName('gisaxsDynamicsSummaryLabel')
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.summary.setToolTip(SUMMARY_TIP)
        lv.addWidget(self.summary)
        self.status = QLabel('')
        self.status.setObjectName('gisaxsDynamicsStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        c, self.fig, self.can = figure_card('The band\'s intensity and position against time, with the intensity\'s '
                                            'trends', height=420)
        c.setObjectName('gisaxsDynamicsCard')
        c.setToolTip('Above, each frame\'s band summed over its cut, the background subtracted, ± its exact error '
                     '(the cut\'s points share pixels, so it is not their errors added in quadrature), against '
                     'time; the trend models fitted (the best thick). The background\'s part of the error is the '
                     'same in every frame (one background is subtracted from all), so the trends are fitted without '
                     'it. Below, the intensity-weighted centroid of the cut\'s points along its axis, ± its error '
                     'from the full covariance. The centroid is model-free: no fit, no threshold, and it moves with '
                     'the background under the band. A frame whose band sums to 0 or less has no position, and the '
                     'notes say which. ' + CUT_BAND)
        h.addWidget(c, 1)
        self.runButton.clicked.connect(self.run)
        self.timeCombo.currentIndexChanged.connect(self.settings_changed)
        self.directionCombo.currentIndexChanged.connect(self.settings_changed)
        model.seriesChanged.connect(self.series_changed)
        model.settingsChanged.connect(self.settings_changed)
        self.series_changed()
        self.show_band()

    def scans(self):
        """The series on show (the model's): GISAXS has no routed series to pick from here."""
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
        """Another band, direction, geometry, background or time axis: the band on show is said, and a result drawn with
        others goes."""
        self.show_band()
        if self.result is None:
            return
        try:
            same = self.result.kw == self.kwargs()
        except ValueError:
            same = False
        if not same:
            self.series_picked()

    def show_band(self):
        """The band on show for the chosen cut, or how to set one."""
        d = self.directionCombo.currentData()
        band = self.model.settings.get(BAND_KEY[d])
        self.bandLabel.setText('%s %s 1/Å' % (BAND_AXIS[d], band_text(band)) if band is not None else
                               'none set: ' + NO_TRACK_BAND[d].split(': ', 1)[1])
        self.bandLabel.setToolTip('The model\'s %s band, the one Reduce & fit types or drags. ' % CUT_NAME[d] + CUT_BAND)

    def kwargs(self):
        """The run's keywords from what is on show: the cut's direction and its band (the model's), the time axis here,
        the background scans and the map's settings (raw counts, typed distance and direct beam, the pinhole box),
        checked as Reduce & fit checks them. ValueError, with how to set a band, where none is set."""
        m = self.model
        st = m.settings
        m.check(st, self.scans())
        d = self.directionCombo.currentData()
        band = st.get(BAND_KEY[d])
        if band is None:
            raise ValueError(NO_TRACK_BAND[d])
        bg = st.get('background')
        db = st.get('db_pos')
        dist = st.get('distance')
        return dict(direction=d, band=(float(band[0]), float(band[1])), time=self.timeCombo.currentData(),
                    background=tuple(sorted(int(s) for s in bg)) if bg else None,
                    raw_counts=bool(st.get('raw_counts')), distance=None if dist is None else float(dist),
                    db_pos=None if db is None else (float(db[0]), float(db[1])), pinhole=bool(st.get('pinhole', True)))

    def job(self):
        return track_job

    def save(self, out, scans, kw):
        """The track ``out`` into the workbook in the output folder, once per series and recipe (kind 'other', with its
        trend: lss_core.gisaxs.track_items); the window marks the Data dock's rows of the scans (``savedOf``).
        Returns its id."""
        from lss_core import gisaxs as gisaxsmod
        tr = out.track
        return self.save_once((tuple(scans), tr.recipe), scans, lambda: gisaxsmod.track_items(tr))

    def draw_result(self, r):
        from lss_core import burn
        from lss_core import gisaxs as gisaxsmod
        tr = r.track
        axi = self.fig.add_subplot(211)
        axp = self.fig.add_subplot(212, sharex=axi)
        col = burn.COLOURS['intensity']
        axi.errorbar(tr.t, tr.y, tr.sigma, fmt='o', color=col, ms=3, elinewidth=0.8, capsize=0, label='frames')
        c = tr.compare
        ok = np.isfinite(tr.t)
        if np.any(ok):
            tt = np.linspace(float(np.min(tr.t[ok])), float(np.max(tr.t[ok])), 300)
            for name, fit in c.fits.items():
                if fit.ok:
                    best = name == c.best
                    axi.plot(tt, fit(tt), burn.STYLES[name], color=col, lw=1.8 if best else 0.9,
                             alpha=1.0 if best else 0.45, label=name)
        axi.set_ylabel('I, the band summed')
        axi.set_title('%s · %s' % (gisaxsmod.track_label(tr).split(', ', 1)[1],
                                   'background S# %s' % base.scans_text(sorted(tr.background)) if tr.background
                                   else NO_BACKGROUND), fontsize=8)
        axi.legend(fontsize=7, frameon=False)
        axp.errorbar(tr.t, tr.position, tr.position_sigma, fmt='o', color=burn.COLOURS['centre'], ms=3,
                     elinewidth=0.8, capsize=0)
        axp.set_xlabel('Time %s (s)' % ('by the clock' if tr.time == 'clock' else 'under the beam'))
        axp.set_ylabel('%s centroid (1/Å)' % POSITION_AXIS[tr.direction])
        self.summary.setText(c.summary('s'))
        self.summary.setToolTip(SUMMARY_TIP + '\n\n' + '\n'.join(tr.notes + c.notes))

    def draw_message(self, text):
        """No result on show: the summary's tooltip loses the notes of the run that went."""
        self.summary.setToolTip(SUMMARY_TIP)
        super().draw_message(text)


# ---------------------------------------------------------------- Compare
CUT_KIND = 'gisaxs cut'
CUT_AXIS = {'H': 'Qxy (1/Å)', 'V': 'Qz (1/Å)'}        # a qy cut ('H') is drawn against Qxy, a qz cut ('V') against Qz
COMPARE_TITLE = {'H': 'qy cuts (against Qxy)', 'V': 'qz cuts (against Qz)'}   # Compare's panel titles (not CUT_NAME)
_RECIPE_DIRECTION = re.compile(r"gisaxs_cut\(\s*\[[^\]]*\]\s*,\s*'([HV])'")


def cut_direction(row):
    """'H' or 'V' for a saved 'gisaxs cut' row: the direction in its settings, else the one its recipe names
    (``exp.gisaxs_cut(scans, 'H', ...)``), else the one its x column names (Qxy: 'H'; Qz: 'V'); None when it names none."""
    try:
        st = json.loads(row.get('settings') or '{}')
        if isinstance(st, dict) and st.get('direction') in DIRECTIONS:
            return st['direction']
    except (TypeError, ValueError):
        pass
    found = _RECIPE_DIRECTION.search(str(row.get('recipe') or ''))
    if found:
        return found.group(1)
    return {'qxy': 'H', 'qz': 'V'}.get(base.item_columns(row)[0].lower())


class ComparePage(base.ComparePage):
    """GISAXS › Compare: the workbook's saved 'gisaxs cut' items (made on Reduce & fit or by the main window's recipes),
    ticked to overlay. A qy cut (direction H) is against Qxy and a qz cut (V) against Qz, so the two directions are
    drawn on axes of their own, side by side, and the ratio (linear, base.ComparePage) is to the first ticked cut of
    the same direction, never across directions. Maps ('gisaxs map') and the time tracks are not overlaid here."""

    def __init__(self, model):
        self.directions = {}              # rid -> 'H', 'V' or None (``cut_direction``)
        super().__init__(model, CUT_KIND, label=None, x_label='Q (1/Å)', ratio='linear', prefix='gisaxs',
                         title='GISAXS · Compare')
        self.ratioCheck.setToolTip(
            'Each ticked cut after the first of its direction, over that first, on its x points, interpolated '
            'linearly (compare.linear_ratio); none outside the x range both cover. A qy cut is never divided by a qz '
            'cut, and a cut that names no direction is never divided: each direction has its own axes and its own first '
            'ticked')

    def item_axes(self, row):
        """A cut that names its direction is ('Q', 'I') whichever it is, so that a qy cut and a qz cut saved together
        both come ticked (their x axes are told apart by ``groups``, not by the columns); a row that names none keeps
        its own columns."""
        d = cut_direction(row)
        self.directions[str(row['id'])] = d
        return base.item_columns(row) if d is None else ('Q (1/Å)', 'I')

    def _tip(self, e, cols):
        d = self.directions.get(e.rid)
        return super()._tip(e, cols) + ('' if d is None else ' · %s' % COMPARE_TITLE[d])

    def groups(self, shown):
        """The shown entries by direction, H first: a list of (direction, [entries]); rows naming none are one group
        of their own (None)."""
        out = []
        for d in ('H', 'V', None):
            mine = [e for e in shown if self.directions.get(e.rid) == d]
            if mine:
                out.append((d, mine))
        return out

    def ratios(self):
        """(entry, x, ratio, σ) of every ticked cut after the first of its direction that has that first's columns,
        over it; the others of a group go to ``not_ratioed``. A cut that names no direction (group None) is never
        divided, even by another of its kind: its x axis is not known to be the same, so it is only named."""
        from lss_core import compare
        self.not_ratioed = []
        out = []
        for d, mine in self.groups(self.shown()):
            if d is None:
                self.not_ratioed += mine
                continue
            if len(mine) < 2:
                continue
            ref, want = self.curve(mine[0]), self.columns.get(mine[0].rid)
            for e in mine[1:]:
                if self.columns.get(e.rid) != want:
                    self.not_ratioed.append(e)
                    continue
                out.append((e,) + tuple(compare.linear_ratio(ref, self.curve(e))))
        return out

    def draw(self, *_a):
        from views.plot import SCAN_COLOURS
        shown = self.shown()
        self.figO.clf()
        if not shown:
            self.not_ratioed = []
            self.note.setText('')
            message_on(self.figO.add_subplot(111), 'Tick saved cuts to overlay them' if self.entries else
                       self.status.text())
            self.canO.draw_idle()
            self.draw_more(shown)
            return
        groups = self.groups(shown)
        ratios = self.ratios()
        ratio = self.ratioCheck.isChecked() and any(len(mine) > 1 for _d, mine in groups)
        colour = {e.rid: SCAN_COLOURS[k % len(SCAN_COLOURS)] for k, e in enumerate(shown)}
        gs = self.figO.add_gridspec(2 if ratio else 1, len(groups), **({'height_ratios': [3, 1]} if ratio else {}))
        for col, (d, mine) in enumerate(groups):
            ax = self.figO.add_subplot(gs[0, col])
            rax = self.figO.add_subplot(gs[1, col], sharex=ax) if ratio else None
            for e in mine:
                c = self.curve(e)
                ax.errorbar(c[:, 0], c[:, 1], c[:, 2] if c.shape[1] > 2 else None, fmt='o-', ms=3, lw=0.8,
                            elinewidth=0.6, color=colour[e.rid], label=e.title())
            x0, y0 = self.columns.get(mine[0].rid, ('', ''))
            x0 = CUT_AXIS.get(d) or x0
            ax.set_ylabel(y0 or mine[0].label)
            ax.set_title(COMPARE_TITLE.get(d, 'cuts of no named direction'), fontsize=8)
            ax.legend(fontsize=6, frameon=False)
            if rax is None:
                ax.set_xlabel(x0 or self.x_label)
                continue
            rax.set_xlabel(x0 or self.x_label)
            rax.axhline(1.0, color='0.5', lw=0.8)
            rax.set_ylabel('ratio to %s' % mine[0].rid, fontsize=7)
            for e, x, r, s in ratios:
                if e.rid in {m.rid for m in mine}:
                    rax.errorbar(x, r, None if not len(s) or np.all(np.isnan(s)) else s, fmt='o-', ms=2, lw=0.8,
                                 color=colour[e.rid])
        self.note.setText('' if not (ratio and self.not_ratioed) else 'Not in the ratio (no direction named, or '
                          'other columns than the first of their direction): %s' % '; '.join(
                              '%s (%s)' % (e.rid, ', '.join(c for c in self.columns.get(e.rid, ()) if c) or 'none named')
                              for e in self.not_ratioed))
        self.canO.draw_idle()
        self.draw_more(shown)


PAGES = {'raw': RawPage, 'reduce': ReducePage, 'dynamics': DynamicsPage, 'compare': ComparePage}
Model = GISAXSModel                   # expgui/window.py's registry asks every experiment module for Model and PAGES
