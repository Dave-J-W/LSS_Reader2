"""The experiment layout's GID experiment, functional (#399, part 3; the owner, 2026-12-10: every experiment of the
layout functional, GID third). Four pages share one model (``GIDModel``) whose every number is an lss_core call made
in a worker thread (expgui/base.py's Worker):

- Raw data: the frames of the series on show fixed in 2θ and β (Experiment.gid_views and gid_view_image, the
  header's S4–detector distance), the usable pinhole columns (lss_core.pinhole.frame_columns), Monc and absorber;
- Reduce & fit: Experiment.gid's map in Qxy × Qz, the Qxy cut over a Qz band with its peak fits
  (GIDResult.fit_cut and cut_distance_errors), the Qz rod at the strongest peak, each peak's d-spacing and coherence
  length (lss_core.gidpeaks), and Save (File › Export… writes the files, #795);
- Dynamics: a GID burn's peaks against time (Experiment.dynamics, drawn by the main window's DynamicsTab) and the
  burn test's verdict (Experiment.burn with its defaults);
- Compare: the workbook's saved GID cuts overlaid with a linear ratio, and each fitted peak's position against the
  sample position.

Results are saved once per series and settings into the workbook in the output folder (never beside the data), each
with a recipe lss_core.live remakes. Nothing is fitted or reduced here."""
import collections
import dataclasses
import glob
import textwrap
import threading

import numpy as np
from PyQt5.QtCore import Qt, QTimer, pyqtSlot
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
                             QLabel, QLineEdit, QPushButton, QSlider, QTableWidget, QTableWidgetItem, QVBoxLayout,
                             QWidget)

from expgui import base
from expgui import divide as _divide
from expgui.base import ExperimentModel, Worker, figure_card, left_column, message_on, series_label
from expgui.errors import errors_kw, model_of as errors_model
from views import addendumtip

KINDS = ('gid',)                  # the series a map is made of (ruling 9: burns apart)
BURN = 'burn-gid'                 # the routed GID burns, Dynamics' list (GIDModel.burns)
DEFAULTS = dict(response='beam', distance='calibrate', relax=False, qz_range='', qxy_range='', fit_options=None,
                log=True, distance_peak_per_monitor=True, distance_per_monc=True)   # the last two: #937, on (the owner,
                                                                                    # 2026-12-31: "turn on by default")
DISTANCE_OPTIONS = ('distance_peak_per_monitor', 'distance_per_monc')   # #937: GIDParams' calibration options
DISPLAY_ONLY = ('log',)
RESPONSES = ('beam', 'fit', 'physical', 'physical+fit', 'none')     # GIDParams.response's choices
STOPPED = 'Stopped: the map and plots are as they were'
STOPPING = base.STOPPING          # Stop pressed, the run not landed yet
PLAY_MS = 250                     # Raw data's movie: one frame per PLAY_MS
FRAME_TIP = 'The frame in %s, on its pixels\' exact 2θ and β.'     # Raw data's frame card (#961: it said per Monc)
MAP_KEYS = ('response', 'distance', 'relax', 'monitor_doubt', 'divide') + DISTANCE_OPTIONS   # a map's settings (the
                                                                 # monitor rule, #621; what it divides by, #921); the
                                                                 # bands and fits are not


file_part = base.file_part           # the open file's part of a map_key (base.file_part)


def map_key(exp, scans, st):
    """The key of the map that ``scans`` of the open file ``exp`` with the settings ``st`` make: the file
    (file_part, so a map of one file, or of an earlier opening of it, is never found for another), the scans (sorted),
    MAP_KEYS, and the PILATUS3 reading the setting stands for (``divide.flat_field_exact``): at its default the flat
    field follows the old GUI's preference (``images.FLAT_FIELD_EXACT``), which may change while the window is open,
    so a map read the other way is never taken (#937)."""
    return ((file_part(exp), tuple(sorted(int(n) for n in scans))) + tuple(str(st.get(k)) for k in MAP_KEYS)
            + (_divide.flat_field_exact(st.get('divide')),))


class MapKeep:
    """The last maps made (GIDResult), by map_key, at most ``size``, the least recently used going first: a band
    changed or dragged on the map reuses its map instead of making it again (2 to 30 s). Filled and read by gid_job
    in the worker thread, under one lock; the model only makes it and empties it (another file). GIDResult's products
    are kept read-only (ruling 14), so a kept map is shared safely. Once ``clear`` has named the open file's part
    (file_part), a put of another file's map (a job of the file before, landing late) is dropped: it would never be
    found, and would only hold a slot and its memory."""

    def __init__(self, size=2):
        self.size = size
        self._lock = threading.Lock()
        self._maps = collections.OrderedDict()
        self._file = None                 # the file part accepted (clear's); None: any

    def __len__(self):
        with self._lock:
            return len(self._maps)

    def get(self, key):
        """The map kept under ``key``, or None; a map found becomes the most recently used."""
        with self._lock:
            res = self._maps.get(key)
            if res is not None:
                self._maps.move_to_end(key)
            return res

    def put(self, key, res):
        """Keep ``res`` under ``key``; dropped when ``key`` is of another file than the one ``clear`` named."""
        with self._lock:
            if self._file is not None and key[0] != self._file:
                return
            self._maps[key] = res
            self._maps.move_to_end(key)
            while len(self._maps) > self.size:
                self._maps.popitem(last=False)

    def clear(self, file_part=None):
        """Empty the keep; ``file_part``: the open file's (file_part), the only one whose maps are kept from now on
        (None: any)."""
        with self._lock:
            self._maps.clear()
            self._file = file_part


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
    map_key: tuple = ()           # map_key of the map (Task 6b: kept in GIDModel.maps while only the bands change)


def gid_job(exp, scans, st, progress=None, keep=None):
    """The map, the Qxy cut, its fits, the peak table and the rod of ``scans`` with the settings ``st`` (a copy), in
    the model's worker thread; only the arguments are read (base.ExperimentModel.job). ``progress``: the Stop.
    ``keep``: a MapKeep; the map kept under this map_key is taken instead of made again (a band change), and a map
    made is put in it."""
    from lss_core import gid as gidmod
    from lss_core import gidpeaks
    from lss_core.fitcore import peaks
    relax = bool(st.get('relax'))
    key = map_key(exp, scans, st)
    res = keep.get(key) if keep is not None else None
    if res is None:
        p = _divide.pre(st.get('divide'))                  # #921, #933: the global normalisation
        opts = {k: True for k in DISTANCE_OPTIONS if st.get(k)}   # #937: named when on; off is GIDParams' default
        nkw = (dict(params=dict(response=st['response'], distance=st['distance'], **opts, **p.gid_params()),
                    divide_by=p.divide_by) if p.keywords_say_all() else
               dict(params=dict(response=st['response'], distance=st['distance'], **opts), pre=p))
        res = exp.gid(list(scans), axes='Q', relax=relax, progress=progress, monitor_doubt=st.get('monitor_doubt'),
                      **nkw, **errors_kw(st))                                                       # #621
        if keep is not None:
            keep.put(key, res)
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
    whole = gidpeaks.band_of(np.asarray(prod['x'], float)[0, :])
    peak_band = None if rtyped else gidpeaks.rod_band(fits)
    # the strongest peak's band kept inside the map (a peak fitted off it: the rod would raise and lose the result)
    at_peak = gidpeaks.clamp_band(peak_band, whole) if peak_band is not None else None
    rband = rtyped or at_peak or whole
    rod = res.cut('Q V', rband)
    rod_rows = gidpeaks.rows_summed(np.asarray(prod['x'], float)[0, :], rband)
    md = st.get('monitor_doubt')                           # #621: the monitor rule the map was made with
    more = [] if md is None else ['monitor_doubt=%r' % (md,)]
    from lss_core import errors as errmod
    # the Errors pane's model, always named (#961), as every other recipe names it: lss_core.live remakes a 'gid'
    # recipe without errors= under 'legacy' (written before 2026-11-28), which the map was not made with
    more.append(errmod.script_kw(errors_model(st) or errmod.DEFAULT))
    from lss_core import divisor
    p = _divide.pre(st.get('divide'))
    if not p.keywords_say_all():                           # #933: the object, the map's params as made from it
        more.append('pre=%r' % (p,))
    elif divisor.script_kw(p.divide_by):                   # #921: what the frames were divided by, not Monc
        more.append(divisor.script_kw(p.divide_by))
    map_recipe = gidmod.script(sorted(int(n) for n in scans), 'Q', res.params, res.frame_shape, relax=relax,
                               more=more)
    notes = list(getattr(res, 'warnings', None) or [])
    notes += [t for t, _level in base.ExperimentModel.doubt_notices(getattr(res, 'doubt', None))]
    if not cut_rows:
        notes.append('Qz band %s: %s' % (gidpeaks.band_text(band), gidpeaks.EMPTY_BAND))
    if not rod_rows:
        notes.append('Qxy band %s: %s' % (gidpeaks.band_text(rband), gidpeaks.EMPTY_BAND))
    if not typed:
        notes.append('Qz band: the whole map, %s 1/Å' % gidpeaks.band_text(band))
    if not rtyped:
        how = ('at the strongest peak (centre ± FWHM/2)' if at_peak else
               'the whole map (the strongest peak\'s band %s 1/Å lies off the map)' % gidpeaks.band_text(peak_band)
               if peak_band is not None else 'the whole map (no peak fitted)')
        notes.append('Rod: %s, Qxy %s 1/Å' % (how, gidpeaks.band_text(rband)))
    return GIDOut(list(scans), res, prod, band, not typed, cut, opts, fits, dist, rows, rband,
                  '' if rtyped else ('peak' if at_peak else 'map'), rod, map_recipe,
                  gidmod.cut_script(map_recipe, 'Q H', band[0], band[1], opts),
                  gidmod.cut_script(map_recipe, 'Q V', rband[0], rband[1]), notes, cut_rows, rod_rows, key)


class GIDModel(ExperimentModel):
    """The GID experiment's state, shared by its four pages."""

    KINDS = KINDS
    NAME = 'gid'
    DEFAULTS = DEFAULTS
    DISPLAY_ONLY = DISPLAY_ONLY
    PROGRESS = True                       # the map's Stop (Experiment.gid's progress)
    MONITOR_DOUBT = True                  # #621: the map takes the monitor rule

    def __init__(self, parent=None):
        super().__init__(parent)
        self.burns = []                   # the routed GID burns ('burn-gid'): Dynamics' list
        self.maps = MapKeep()             # the maps made, by map_key (Task 6b): a band change keeps its map

    def open(self, spec, out_dir=None, series=None, exp=None):
        """Open the SPEC file as every experiment does; its routed GID burns go to ``burns`` (Dynamics), not to the
        series a map is made of (ruling 9). The maps of the file before are dropped, and so is any a job still
        running for it puts after this (MapKeep keeps only this file's, by its file_part)."""
        self.burns = [dict(label=l, scans=list(s), kind=k) for l, s, k in (series or []) if k == BURN]
        super().open(spec, out_dir, series, exp=exp)
        self.maps.clear(file_part(self.exp))

    def reset_file(self):
        """Another file: the window's Fit options as the preferences hold them now (its "Fit peaks"), no band
        typed."""
        from lss_core import preferences
        from lss_core.fitcore import peaks
        self.settings.update(fit_options=peaks.options_from_dict(preferences.load().get('peak_fit')), qz_range='',
                             qxy_range='')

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
        bands = {}
        for key, what in (('qz_range', 'Qz band'), ('qxy_range', 'Qxy band')):
            try:
                bands[key] = gidpeaks.parse_band(settings.get(key))
            except ValueError as e:
                raise ValueError('%s: %s' % (what, e)) from None
        self.check_bands_on_map(settings, scans, bands)

    def check_bands_on_map(self, settings, scans, bands):
        """A typed band wholly outside the map on show is refused before any thread starts, so that the map stays on
        show and the status says why (GIDResult.cut's own test: no row at or above lo, or none at or below hi). Only
        where the result on show is of the same map (scans and MAP_KEYS); otherwise the job decides. The map's
        extents are read from the products kept in the result (picked, not computed)."""
        r, made = self.result, self.made_settings
        if r is None or made is None or list(r.scans) != sorted(int(n) for n in (scans or [])):
            return
        if any(str(made.get(k)) != str(settings.get(k)) for k in MAP_KEYS):
            return
        axes = (('qz_range', 'Qz', np.asarray(r.products['y'], float)[:, 0]),
                ('qxy_range', 'Qxy', np.asarray(r.products['x'], float)[0, :]))
        for key, what, axis in axes:
            band = bands.get(key)
            if band is None:
                continue
            lo, hi = float(band[0]), float(band[1])
            if not np.any(axis >= lo) or not np.any(axis <= hi):
                raise ValueError('the %s band %g:%g is outside the map (%s %.4g to %.4g 1/Å); the map on show stays'
                                 % (what, lo, hi, what, np.nanmin(axis), np.nanmax(axis)))

    def busy_text(self, scans, settings):
        return 'Making the GID map of %s (%d scan%s)…' % (series_label(scans), len(scans),
                                                          '' if len(scans) == 1 else 's')

    def job_kwargs(self):
        """The map keep, taken in the GUI thread when the reduction starts (base.ExperimentModel.reduce) and handed to
        the job, which reads only its arguments; what is in the keep is read under its lock."""
        return dict(keep=self.maps)

    def job(self, exp, scans, settings, progress=None, keep=None):
        return gid_job(exp, scans, settings, progress, keep=keep)

    # ---- saving
    def how_made(self):
        """How the map on show was made (#961 rows 2 and 6): the model's, its monitor rule's report being the map's
        inside the result (``core``)."""
        from . import madewith
        made = madewith.of_model(self)
        if made:
            made['core'] = getattr(self.result, 'gid', None)
        return made

    def result_provenance(self):
        """The map's provenance (#961 row 6, as ``ReducePage.export_provenance``): its cuts and peaks are made from
        it."""
        return getattr(getattr(self.result, 'gid', None), 'provenance', None)

    def items(self, st=None):
        """(workbook kind, item with its 'recipe') of the result on show: the map ('gid map', as the window's Save
        GID: lss_core.live.item_for), the Qxy cut with its fits and the rod ('gid cut', lss_core.gid.cut_item);
        base.ExperimentModel.save writes them (once per scans and settings with ``auto``). Every number comes from
        the result, which carries what it was made with, so ``st`` is not read."""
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

    def export(self, stem):
        """The result on show as files: the window's three "Save GID" files (GIDResult.save), the Qxy cut
        ``<stem>_qxy_cut.txt`` and the rod ``<stem>_qz_cut.txt`` (lss_core.cuts.save, the window's cut files) and the
        peak table ``<stem>_peaks.txt`` (lss_core.gidpeaks.write). A cut (rod) whose band holds no row (column) of
        the map (gidpeaks.EMPTY_BAND) is not written, and neither is the peak table of such a cut, which was not
        fitted. Returns the paths written."""
        from lss_core import cuts, gidpeaks
        r = self.result
        if r is None:
            raise ValueError('reduce first: there is nothing to export')
        before = set(glob.glob(glob.escape(stem) + '*'))
        r.gid.save(stem)
        paths = sorted(set(glob.glob(glob.escape(stem) + '*')) - before)
        if r.cut_rows:                    # an EMPTY_BAND cut is not written as zeros, nor its (unfitted) peak table
            paths += cuts.save(stem, [r.cut], ['_qxy'])
        if r.rod_rows:
            paths += cuts.save(stem, [r.rod], ['_qz'])
        if r.cut_rows:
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
                                                            ', relaxed' if st.get('relax') else ''),
            counts_words(model, st)]               # #961: it named no normalisation
    if model.last_saved and model.current():
        bits.append('saved %s' % model.last_saved)
    return ' · '.join(bits)
def counts_words(model, st):
    """What the map's frames are in under the settings ``st``, from both badges (``divide.frame_label``, as GISAXS's
    ``counts_words``), Monp's gain said only where the open file records one."""
    known = _divide.monp_gain_known(getattr(model, 'exp', None))
    return _divide.frame_label(st.get('divide'), 'gid', gain_known=known)


def raw_frame_words(model, divide):
    """What GID › Raw data's frame is in under ``divide``: as every Raw view, over its divisor, times that divisor's
    gain or per incident photon, the absorbers as the badge says (#961 batch B: ``Experiment.gid_view_image`` with
    ``pre=``), 'counts / Monc / gain, absorbers out'; Monp's gain said only where the open file records one."""
    known = _divide.monp_gain_known(getattr(model, 'exp', None))
    return _divide.frame_label(divide, 'gid', gain_known=known)


# ---------------------------------------------------------------- Raw data
def views_job(exp, scans, divide=None):
    """Experiment.gid_views of ``scans``, in the page's worker thread (only the arguments are read); ``divide`` the
    global normalisation (#921): each frame over what every experiment divides by."""
    p = _divide.pre(divide)
    if not p.keywords_say_all():                           # #933: its flat field and bad-pixel pass too
        return exp.gid_views(list(scans), pre=p)
    return exp.gid_views(list(scans), **({} if p.divide_by is None else {'divide_by': p.divide_by}))


def image_job(exp, view, divide=None):
    """Experiment.gid_view_image of ``view``, in a worker thread (only the arguments are read), under the whole global
    normalisation ``divide``, given as the object (#961): the divisor's gain or per incident photon, as every other
    Raw view takes it (before, the keywords passed only the absorbers, #921, and the frame was per monitor count
    whatever the norm badge said), the absorbers, and the Pilatus tab (#933)."""
    return exp.gid_view_image(view, pre=_divide.pre(divide))


class RawPage(QWidget):
    """GID › Raw data: the frames of the series on show as a movie fixed in 2θ and β (each frame's image as the norm and
    absorbers badges divide it: over its divisor, times that divisor's gain or per incident photon, the absorbers as
    the badge says, on its pixels' exact 2θ and β, Experiment.gid_view_image; its card says which,
    ``raw_frame_words``), the usable pinhole columns of each frame (Experiment.gid_views:
    lss_core.pinhole.frame_columns, the header's S4–detector distance), and the divisor and the absorber per frame.
    The frames are read in a worker of the page's own, once per series; each image as it is asked for."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('gidRawPage')
        self.views, self.views_for, self.views_error = None, None, None
        self.running = False              # gid_views in flight
        self.running_for = None
        self.image = None                 # (frame index, (image, 2θ edges, β edges)) on show
        self.views_divide = self.image_divide = None    # the normalisation they were read with (#961: the labels)
        self.image_busy = False
        self.want = 0                     # the frame asked for (the slider)
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('GID · Raw data', 'The Pilatus frames of the series on show, fixed in 2θ, with the '
                                 'pinhole\'s usable columns and the monitor')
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
        self.log.setToolTip('The frame\'s counts on a log colour scale (display only)')
        f.addRow(self.log)
        lv.addWidget(box)
        self.geometry = QLabel('')
        self.geometry.setObjectName('gidRawGeometryLabel')
        self.geometry.setWordWrap(True)
        self.geometry.setTextInteractionFlags(Qt.TextSelectableByMouse)
        addendumtip.tip(self.geometry, 'The frame on show: its scan and point, Det_Th, Qz, the S4–detector distance '
                                       'and its usable columns.', 'exp.gid.raw-geometry')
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
        self.frameCard = c1
        addendumtip.tip(c1, FRAME_TIP % raw_frame_words(model, model.settings.get('divide')), 'exp.gid.raw-frame')
        self.lineCut = base.line_cut(c1, self.canF, ('2θ', 'β'), ('deg', 'deg'), 'y', 'gidRawCut', self)
        rv.addWidget(c1, 3)
        c2, self.figP, self.canP = figure_card('Pinhole columns', height=160,
                                               tip='The pinhole\'s usable columns, frame by frame.')
        c2.setObjectName('gidRawPinholeCard')
        addendumtip.tip(c2, 'Each frame\'s usable columns, lowest to highest, and the direct beam\'s column.',
                        'exp.gid.raw-pinhole')
        rv.addWidget(c2, 2)
        c3, self.figM, self.canM = figure_card(
            _divide.DIVISOR_CAPTION % _divide.divisor_name(model.settings.get('divide')), height=140,
            tip=_divide.DIVISOR_TIPS[0])
        c3.setObjectName('gidRawMonitorCard')
        c3.setToolTip(_divide.DIVISOR_TIPS[1])          # #961: it plots the divisor, which it called Monc
        self.monitorCard = c3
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
        """The controls follow the settings; a Log scale changed on another page redraws the frame. A change of what
        the frames are read with (the global normalisation, ``_key``) reads them again while the page is on show, as
        GISAXS's Raw data does (#937: before, the frame read with the setting before stayed until the page was shown
        again)."""
        on = bool(self.model.settings.get('log', True))
        if self.log.isChecked() != on:
            self.log.blockSignals(True)
            self.log.setChecked(on)
            self.log.blockSignals(False)
            self.draw_frame()
        key = self._key()
        if self.isVisible() and key is not None and key != self.views_for:
            QTimer.singleShot(0, self.load)
        self.show_labels()

    def show_labels(self):
        """The frame card's tooltip and the divisor card's caption say what is on show (#961: "counts per Monc" and
        "Monc" whatever was divided by): the normalisation the image and the views were read with, else, with none on
        show, the one they will be read with. Returns the divisor's name."""
        shown = bool(self.views) and self.image is not None
        divide = self.image_divide if shown else self.model.settings.get('divide')
        addendumtip.tip(self.frameCard, FRAME_TIP % raw_frame_words(self.model, divide), 'exp.gid.raw-frame')
        name = _divide.divisor_name(self.views_divide if self.views else self.model.settings.get('divide'))
        self.monitorCard.caption.setText(_divide.DIVISOR_CAPTION % name)
        return name

    def log_changed(self, on):
        self.model.change(log=bool(on))
        self.draw_frame()

    def _key(self):
        m = self.model
        # #921: the global normalisation in the key, so that a change reads the frames again; #947: and the PILATUS3
        # reading a flat field of None stands for (the old GUI's preference, which may change while the page is open)
        return ((m.exp, tuple(m.scans), repr(m.settings.get('divide')), _divide.flat_field_exact(m.settings.get('divide')))
                if m.exp is not None and m.scans else None)

    def load(self):
        """Read the frames of the series on show (views_job) unless they are read or being read; while another
        series' are read, this one is read once they land (``_views_done`` drops them and calls ``load``). Returns
        whether a read started."""
        key = self._key()
        if key is None or (self.views_for == key and (self.views is not None or self.views_error is not None)):
            return False
        if self.running:
            return False
        self.running, self.running_for = True, key
        exp, scans, divide = key[0], list(key[1]), self.model.settings.get('divide')
        w = Worker(lambda: views_job(exp, scans, divide))
        w.key, w.divide = key, divide
        w.done.connect(self._views_done)        # a slot, not a lambda: the page may go first
        w.start()
        self.draw_all()
        return True

    @pyqtSlot(object)
    def _views_done(self, out):
        w = self.sender()
        self.running = False
        if w is None or w.key != self._key():           # another series or file meanwhile: dropped
            if self.isVisible():
                self.load()
            self.draw_all()
            return
        self.views_for, self.views_divide = w.key, w.divide
        if isinstance(out, Exception):
            self.views, self.views_error = None, out
        else:
            self.views, self.views_error = list(out), None
        # the image on show was read with the views before (another setting, #937): show_frame reads it again, where
        # it reused an image of the same index
        self.image = None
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
        divide = self.model.settings.get('divide')
        w = Worker(lambda: image_job(exp, view, divide))
        w.k, w.views, w.divide = k, self.views, divide
        w.done.connect(self._image_done)
        w.start()

    @pyqtSlot(object)
    def _image_done(self, out):
        w = self.sender()
        self.image_busy = False
        if w is None or w.views is not self.views:      # another series meanwhile: dropped, and the frame
            if self.views:                              # asked for of the series on show read now (its views may
                self.show_frame(self.want)              # have landed while this image was read)
            return
        if isinstance(out, Exception):
            self.status.setText('Frame %d not read: %s' % (w.k + 1, out))
        else:
            self.image, self.image_divide = (w.k, out), w.divide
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
        self.show_labels()
        if not self.views or self.image is None:
            message_on(ax, self.status.text() or 'Reading the frame…')
            self.geometry.setText('')
            self.lineCut.attach(None)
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
        words = _divide.frame_label(self.model.settings.get('divide'), 'gid',
                                    gain_known=_divide.monp_gain_known(self.model.exp))
        ax.set_title('S# %d pt %d · Det_Th %.3f° · %s' % (v.scan, v.point, v.dth_deg, words), fontsize=8)
        self.geometry.setText(
            'Frame %d of %d: S# %d pt %d, Det_Th %.3f°, Qz %.4f 1/Å; S4–detector %.1f mm (header); usable columns %s'
            % (k + 1, len(self.views), v.scan, v.point, v.dth_deg, v.qz, v.distance_mm,
               '%d–%d (2θ %.2f–%.2f°)' % (v.columns + v.usable_two_theta) if v.columns is not None else 'none'))
        self.lineCut.attach(ax)
        self.canF.draw_idle()

    def draw_marks(self):
        self.figP.clf()
        self.figM.clf()
        ap = self.figP.add_subplot(111)
        am = self.figM.add_subplot(111)
        name = self.show_labels()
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
            am.set_ylabel(name)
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


# ---------------------------------------------------------------- Reduce & fit
def facts_text(r):
    """The map's facts under the result (read, not computed): its Qz levels (name, scans, frames, 2θ range), the
    S4–detector distance it was made at and how (the patch's join details), and how the bands were chosen."""
    lines = ['%s: S# %s, %d frames, 2θ %.3f–%.3f°' % (n, base.scans_text([int(s) for s in k]), f, lo, hi)
             for n, k, f, lo, hi in r.gid.levels]
    dist = ((r.gid.info or {}).get('join') or {}).get('distance')
    if dist:
        if dist.get('source') == 'calibrated':
            lines.append('S4–detector %.1f ± %.1f mm, calibrated (header %.1f mm)'
                         % (dist['distance_mm'], dist['error_mm'], dist['header_mm']))
        elif dist.get('source') == 'set':
            lines.append('S4–detector %.1f mm, as typed (header %.1f mm)' % (dist['distance_mm'], dist['header_mm']))
        else:
            lines.append('S4–detector %.1f mm, the header value' % dist['header_mm'])
    return '\n'.join(lines + list(r.notes))


class ReducePage(base.ExportsOnShow, QWidget):
    """GID › Reduce & fit: Experiment.gid's map in Qxy × Qz (the pinhole patch with the Response and Distance
    chosen), the Qxy cut over a Qz band with its peaks fitted as the window's "Fit peaks" (GIDResult.fit_cut, the
    centres' S4–detector distance σ beside), the Qz rod at the strongest peak, and each peak's d-spacing and
    coherence length (lss_core.gidpeaks). Saved by itself once per series and settings; Save. File › Export… writes
    the result on show (``export_to``, the model's ``export``; the page's Export… moved there, #795)."""

    EXPORT_WHAT = 'the GID map, cuts and peaks'

    def export_provenance(self):
        """The map's provenance (#938): its cuts and peaks are made from it."""
        return getattr(getattr(self.model.result, 'gid', None), 'provenance', None)

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('gidReducePage')
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('GID · Reduce & fit', 'The pinhole map, its Qxy cut with the peaks fitted, a Qz rod, '
                                 'and each peak\'s d-spacing and coherence length (Experiment.gid)')
        box = QGroupBox('Map')
        addendumtip.tip(box, 'The map is made with these settings and every other worksheet setting at its default.',
                        'exp.gid.map')
        f = QFormLayout(box)
        self.responseCombo = QComboBox()
        self.responseCombo.setObjectName('gidReduceResponseComboBox')
        for r in RESPONSES:
            self.responseCombo.addItem(r, r)
        addendumtip.tip(self.responseCombo, 'The column response the patch divides out, as the GID worksheet\'s '
                                            'Response.', 'gid.response')
        f.addRow('Response', self.responseCombo)
        from lss_core import gid as gidmod
        self.distanceCombo = QComboBox()
        self.distanceCombo.setObjectName('gidReduceDistanceComboBox')
        for d in gidmod.DISTANCES:
            self.distanceCombo.addItem(d, d)
        addendumtip.tip(self.distanceCombo, 'The S4–detector distance the map is made at: calibrated from single '
                                            'frames, or the header\'s.', 'gid.distance-mode')
        f.addRow('Distance', self.distanceCombo)
        # #937: two options of the calibration (the owner, 2026-12-31: decisions become options), on by default (the
        # owner, 2026-12-31: "turn on by default"); off, each is the calibration as it was
        self.peakPerMonitor = QCheckBox('Peak per monitor alone')
        self.peakPerMonitor.setObjectName('gidReducePeakPerMonitorCheckBox')
        addendumtip.tip(self.peakPerMonitor, 'The calibration finds its peak per monitor alone, so a change of the '
                                             'absorbers or per photon reuses the distance.', 'exp.gid.distance-options')
        f.addRow(self.peakPerMonitor)
        self.perMonc = QCheckBox('Calibrate per Monc')
        self.perMonc.setObjectName('gidReduceCalibratePerMoncCheckBox')
        addendumtip.tip(self.perMonc, 'The distance is calibrated per Monc whatever is divided by, so a change of '
                                      'divisor reuses it.', 'exp.gid.distance-options')
        f.addRow(self.perMonc)
        self.relax = QCheckBox('Relax')
        self.relax.setObjectName('gidReduceRelaxCheckBox')
        self.relax.setToolTip('The relaxed Q grid (the window\'s "GID Patch Relax")')
        f.addRow(self.relax)
        self.log = QCheckBox('Log scale')
        self.log.setObjectName('gidReduceLogCheckBox')
        self.log.setToolTip('The map on a log colour scale (display only)')
        f.addRow(self.log)
        lv.addWidget(box)
        box = QGroupBox('Cuts')
        f = QFormLayout(box)
        self.qzEdit = QLineEdit()
        self.qzEdit.setObjectName('gidReduceQzLineEdit')
        self.qzEdit.setPlaceholderText('the whole map')
        addendumtip.tip(self.qzEdit, 'The Qz band (lo:hi, 1/Å) summed into the Qxy cut; empty: the whole map.',
                        'exp.gid.qz-band')
        f.addRow('Qz band', self.qzEdit)
        self.qxyEdit = QLineEdit()
        self.qxyEdit.setObjectName('gidReduceQxyLineEdit')
        self.qxyEdit.setPlaceholderText('at the strongest peak')
        addendumtip.tip(self.qxyEdit, 'The Qxy band (lo:hi, 1/Å) summed into the Qz rod; empty: the strongest '
                                      'fitted peak\'s centre ± FWHM/2.', 'exp.gid.qxy-band')
        f.addRow('Qxy band', self.qxyEdit)
        row = QHBoxLayout()
        self.reduceButton = QPushButton('Reduce')
        self.reduceButton.setObjectName('gidReduceReducePushButton')
        self.reduceButton.setToolTip('Make the map, its cuts and fits again with the settings on show (a page put on '
                                     'show does it by itself)')
        self.stopButton = QPushButton('Stop')
        self.stopButton.setObjectName('gidReduceStopPushButton')
        self.stopButton.setToolTip('End the map being made: it stops as the next Qz level is done; the map on show '
                                   'stays')
        row.addWidget(self.reduceButton)
        row.addWidget(self.stopButton)
        f.addRow(row)
        lv.addWidget(box)
        box = QGroupBox('Save')
        f = QFormLayout(box)
        self.saveButton = QPushButton('Save')
        self.saveButton.setObjectName('gidReduceSavePushButton')
        addendumtip.tip(self.saveButton, 'Save the map, the Qxy cut with its fits and the rod into the workbook again, '
                                         'as your own copy.', 'exp.gid.save')
        f.addRow(self.saveButton)
        lv.addWidget(box)
        self.facts = QLabel('')
        self.facts.setObjectName('gidReduceFactsLabel')
        self.facts.setWordWrap(True)
        self.facts.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.facts.setToolTip('The map\'s Qz levels, the S4–detector distance it was made at and how, and how the '
                              'bands were chosen')
        lv.addWidget(self.facts)
        self.provenance = QLabel('')
        self.provenance.setObjectName('gidReduceProvenanceLabel')
        self.provenance.setWordWrap(True)
        self.provenance.setToolTip('The series, the call and settings the result on show was made with, and its '
                                   'workbook id once saved')
        lv.addWidget(self.provenance)
        self.status = QLabel('')
        self.status.setObjectName('gidReduceStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        c1, self.figMap, self.canMap = figure_card('The map in Qxy × Qz', height=260)
        c1.setObjectName('gidReduceMapCard')
        addendumtip.tip(c1, 'The map on its Q grid, with the Qz band of the cut and the Qxy band of the rod marked.',
                        'exp.gid.map-card')
        rv.addWidget(c1, 3)
        row = QHBoxLayout()
        row.addWidget(QLabel('Drag sets'))
        self.dragCombo = QComboBox()
        self.dragCombo.setObjectName('gidReduceDragComboBox')
        self.dragCombo.addItem('Qz band (the Qxy cut)', 'qz')
        self.dragCombo.addItem('Qxy band (the rod)', 'qxy')
        addendumtip.tip(self.dragCombo, 'What a drag on the map sets: the Qz band of the Qxy cut or the Qxy band of '
                                        'the rod.', 'exp.gid.drag')
        row.addWidget(self.dragCombo)
        row.addStretch(1)
        rv.addLayout(row)
        self.selector = None              # the band being set on the map (make_selector); None with no map
        self._shown = None                # the selector's extents as show_band set them (a release there: a click)
        self._dbl = None
        c2, self.figCut, self.canCut = figure_card('The Qxy cut and its peaks', height=180)
        c2.setObjectName('gidReduceCutCard')
        c2.setToolTip('The cut ± its error (GIDResult.cut), each fitted peak\'s centre (line) and FWHM (band)')
        rv.addWidget(c2, 2)
        c3, self.figRod, self.canRod = figure_card('The Qz rod', height=160)
        c3.setObjectName('gidReduceRodCard')
        c3.setToolTip('The rod ± its error: the map summed over the Qxy band, against Qz')
        rv.addWidget(c3, 2)
        self.table = QTableWidget(0, len(gidpeaks_columns()))
        self.table.setObjectName('gidReducePeakTable')
        self.table.setHorizontalHeaderLabels(list(gidpeaks_columns()))
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        addendumtip.tip(self.table, 'Each fitted peak: centre, FWHM, area, d-spacing and coherence length.',
                        'exp.gid.peak-table')
        self.table.setMaximumHeight(140)
        rv.addWidget(self.table, 1)
        h.addWidget(right, 1)
        self.responseCombo.currentIndexChanged.connect(self.map_changed)
        self.distanceCombo.currentIndexChanged.connect(self.map_changed)
        self.peakPerMonitor.toggled.connect(self.map_changed)
        self.perMonc.toggled.connect(self.map_changed)
        self.relax.toggled.connect(self.map_changed)
        self.log.toggled.connect(self.log_changed)
        self.qzEdit.editingFinished.connect(self.bands_typed)
        self.qxyEdit.editingFinished.connect(self.bands_typed)
        self.dragCombo.currentIndexChanged.connect(self.draw_map)
        self._dbl = self.canMap.mpl_connect('button_press_event', self.map_double_clicked)
        self.reduceButton.clicked.connect(model.reduce)
        self.stopButton.clicked.connect(model.stop_clicked)
        self.saveButton.clicked.connect(self.save)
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

    def sync(self):
        st = self.model.settings
        for wdg, val in ((self.responseCombo, st.get('response')), (self.distanceCombo, st.get('distance'))):
            wdg.blockSignals(True)
            wdg.setCurrentIndex(max(0, wdg.findData(val)))
            wdg.blockSignals(False)
        relog = self.log.isChecked() != bool(st.get('log', True))     # Log scale changed on another page: redraw
        calibrated = st.get('distance') == 'calibrate'                # #937: the options are the calibration's
        self.peakPerMonitor.setEnabled(calibrated)
        self.perMonc.setEnabled(calibrated)
        for wdg, val in ((self.relax, bool(st.get('relax'))), (self.log, bool(st.get('log', True))),
                         (self.peakPerMonitor, bool(st.get('distance_peak_per_monitor'))),
                         (self.perMonc, bool(st.get('distance_per_monc')))):
            wdg.blockSignals(True)
            wdg.setChecked(val)
            wdg.blockSignals(False)
        for wdg, key in ((self.qzEdit, 'qz_range'), (self.qxyEdit, 'qxy_range')):
            if not wdg.hasFocus():
                wdg.setText(str(st.get(key) or ''))
        if relog:
            self.draw_map()

    def map_changed(self, *_a):
        self.model.change(response=self.responseCombo.currentData(), distance=self.distanceCombo.currentData(),
                          relax=self.relax.isChecked(), distance_peak_per_monitor=self.peakPerMonitor.isChecked(),
                          distance_per_monc=self.perMonc.isChecked())

    def log_changed(self, on):
        self.model.change(log=bool(on))
        self.draw_map()

    def bands_typed(self):
        self.model.change(qz_range=self.qzEdit.text().strip(), qxy_range=self.qxyEdit.text().strip())

    def save(self):
        try:
            self.model.save(auto=False)
        except Exception as e:                     # noqa: BLE001 (said)
            self.status.setText('Not saved: %s' % e)

    def show_provenance(self, *_a):
        """A save: the provenance line names its id."""
        self.provenance.setText(provenance(self.model) if self.model.scans else '')

    def show_state(self, *_a):
        """A run started, queued or stopping (``busy``): the status, buttons and provenance only; the map, cuts and
        table are drawn when a result lands (``reduced``). With no result on show the cards' message follows."""
        m = self.model
        r = m.result
        self.status.setText(status_text(m))
        self.stopButton.setEnabled(bool(m.running) and not m.stopping())
        self.reduceButton.setEnabled(m.exp is not None and bool(m.scans))
        self.saveButton.setEnabled(r is not None)
        self.show_provenance()
        if r is None:
            self.draw_map()
            self.draw_cuts()

    def show_result(self, *_a):
        """A result landed (or an error, ``reduced``), or another series: everything drawn once."""
        r = self.model.result
        self.show_state()
        self.facts.setText(facts_text(r) if r is not None else '')
        self.fill_table()
        if r is not None:                          # show_state drew the cards' message already
            self.draw_map()
            self.draw_cuts()

    def fill_table(self):
        from lss_core import gidpeaks
        r = self.model.result
        rows = r.peaks if r is not None else []
        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for c, text in enumerate(gidpeaks.cells(row)):
                it = QTableWidgetItem(text)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                self.table.setItem(i, c, it)

    def draw_map(self, *_a):
        from matplotlib.colors import LogNorm
        if self.selector is not None:              # its axes go with clf: its canvas events go with them
            self.selector.disconnect_events()
            self.selector, self._shown = None, None
        self.figMap.clf()
        ax = self.figMap.add_subplot(111)
        r = self.model.result
        if r is None:
            message_on(ax, self.status.text() or 'Choose scans')
            self.canMap.draw_idle()
            return
        p = r.products
        d = np.asarray(p['data'], float)
        pos = d[np.isfinite(d) & (d > 0)]
        norm = LogNorm(vmin=float(pos.min()), vmax=float(pos.max())) if (
            self.model.settings.get('log', True) and pos.size and pos.max() > pos.min()) else None
        ax.pcolormesh(p['x'], p['y'], d, shading='nearest', norm=norm, cmap='viridis')
        which = self.dragCombo.currentData()
        if which == 'qz':
            ax.axvspan(r.rod_band[0], r.rod_band[1], color='C1', alpha=0.15, lw=0)     # the other band: a shade
            for v in r.band:
                ax.axhline(v, color='w', ls=':', lw=0.8)                                 # the band being set
        else:
            ax.axhspan(r.band[0], r.band[1], color='w', alpha=0.2, lw=0)
            for v in r.rod_band:
                ax.axvline(v, color='C1', ls=':', lw=0.8)
        ax.set_xlabel('Qxy (1/Å)')
        ax.set_ylabel('Qz (1/Å)')
        self.make_selector(ax, which)
        self.canMap.draw_idle()

    def make_selector(self, ax, which):
        """The band being set as a SpanSelector on the map's axes (made again with the axes: draw_map clears the
        figure). drag_from_anywhere=False: a drag inside the band makes a new band, only its edges resize it. While
        the toolbar's zoom or pan holds the canvas's widget lock, the selector ignores the mouse."""
        props = dict(facecolor='w', alpha=0.25) if which == 'qz' else dict(facecolor='C1', alpha=0.25)
        # a matplotlib callback, not a slot connected to a worker's signal (the @pyqtSlot rule is about those)
        self.selector = base.band_selector(ax, lambda lo, hi, w=which: self.span_selected(w, lo, hi),
                                           'vertical' if which == 'qz' else 'horizontal', props)
        self.show_band()

    def show_band(self):
        """The selector shows the band being set; hidden while that band is its default (the field empty), so that
        no hidden edge is grabbed and a press anywhere starts a new band (draw_map's dotted lines still mark it)."""
        r, s = self.model.result, self.selector
        if r is None or s is None:
            return
        qz = self.dragCombo.currentData() == 'qz'
        band = r.band if qz else r.rod_band
        default = r.band_default if qz else r.rod_default != ''
        s.extents = (float(band[0]), float(band[1]))
        self._shown = tuple(float(v) for v in s.extents)
        s.set_visible(not default)
        self.canMap.draw_idle()

    def _grid_step(self, which):
        """The map's row (Qz) or column (Qxy) spacing, the narrowest band a drag can set."""
        p = self.model.result.products
        v = np.asarray(p['y'], float)[:, 0] if which == 'qz' else np.asarray(p['x'], float)[0, :]
        d = np.abs(np.diff(v[np.isfinite(v)]))
        return float(np.nanmin(d[d > 0])) if np.any(d > 0) else 0.0

    def span_selected(self, which, lo, hi):
        """A drag ended: the band (clamped to the map) into its field, and reduced as if typed. Narrower than one
        row or column of the map: a click (the selector also calls this with a zero span on a click, and has hidden
        itself), so nothing changes and the band on show is shown again. So is a press on a shown band's edge let go
        without a move (the band as shown): the edge of a double-click's press, say, which has cleared the field.
        The band is shown again after the selector's own release is done (QTimer, 0 ms): on a zero span matplotlib
        hides the selector, calls this, then marks its selection not completed, which would undo show_band and leave
        the next click unanswered."""
        from lss_core import gidpeaks
        r = self.model.result
        if r is None:
            return
        lo, hi = sorted((float(lo), float(hi)))
        if hi - lo < self._grid_step(which) or (lo, hi) == self._shown:
            QTimer.singleShot(0, self.show_band)
            return
        p = r.products
        v = np.asarray(p['y'], float)[:, 0] if which == 'qz' else np.asarray(p['x'], float)[0, :]
        mlo, mhi = gidpeaks.band_of(v)
        lo, hi = max(lo, mlo), min(hi, mhi)
        if not hi > lo:
            QTimer.singleShot(0, self.show_band)
            return
        (self.qzEdit if which == 'qz' else self.qxyEdit).setText(gidpeaks.band_text((lo, hi)))
        self.bands_typed()

    def map_double_clicked(self, event):
        """A double-click on the map: the band being set goes back to its default (its field cleared). Not while the
        toolbar's zoom or pan holds the canvas's widget lock (the mouse is theirs then); only the left button's."""
        if not base.band_double_click(event, self.canMap) or self.model.result is None:
            return
        (self.qzEdit if self.dragCombo.currentData() == 'qz' else self.qxyEdit).setText('')
        self.bands_typed()

    def draw_cuts(self):
        self.figCut.clf()
        self.figRod.clf()
        ac = self.figCut.add_subplot(111)
        ar = self.figRod.add_subplot(111)
        r = self.model.result
        if r is None:
            message_on(ac, self.status.text() or 'Choose scans')
            message_on(ar, self.status.text() or 'Choose scans')
        else:
            self.draw_cut(ac, r)
            self.draw_rod(ar, r)
        self.canCut.draw_idle()
        self.canRod.draw_idle()

    @staticmethod
    def draw_cut(ac, r):
        """The Qxy cut with its peaks; a band that sums no row: gidpeaks.EMPTY_BAND, not a line of zeros."""
        from lss_core import gidpeaks
        if not r.cut_rows:
            message_on(ac, '%s (Qz %s)' % (gidpeaks.EMPTY_BAND, gidpeaks.band_text(r.band)))
        else:
            ac.errorbar(r.cut[:, 0], r.cut[:, 1], r.cut[:, 2], fmt='o-', ms=2, lw=0.8, elinewidth=0.5)
            for row in r.peaks:
                ac.axvline(row.centre, color='C3', lw=0.8)
                ac.axvspan(row.centre - row.fwhm / 2, row.centre + row.fwhm / 2, color='C3', alpha=0.12)
            ac.set_xlabel('Qxy (1/Å)')
            ac.set_ylabel('I, Qz %s' % ('%.4g–%.4g' % r.band))
            if not r.peaks:
                why = '; '.join(g.message for g in r.fits if not g.ok and g.message)[:120]
                ac.set_title('No peak fitted', fontsize=7)
                if why:
                    base.note_on(ac, textwrap.wrap(why, 60))

    @staticmethod
    def draw_rod(ar, r):
        """The Qz rod; a band that sums no column: gidpeaks.EMPTY_BAND."""
        from lss_core import gidpeaks
        if not r.rod_rows:
            message_on(ar, '%s (Qxy %s)' % (gidpeaks.EMPTY_BAND, gidpeaks.band_text(r.rod_band)))
        else:
            ar.errorbar(r.rod[:, 0], r.rod[:, 1], r.rod[:, 2], fmt='o-', ms=2, lw=0.8, elinewidth=0.5, color='C1')
            ar.set_xlabel('Qz (1/Å)')
            ar.set_ylabel('I, Qxy %s' % ('%.4g–%.4g' % r.rod_band))


def gidpeaks_columns():
    from lss_core import gidpeaks
    return gidpeaks.COLUMNS


# ---------------------------------------------------------------- Dynamics
@dataclasses.dataclass
class DynOut:
    """A Dynamics run: the series' peaks against time and the burn test of its first scan, each with its own error
    (one failing does not hide the other)."""
    scans: list
    kw: dict
    run: object = None            # lss_core.dynamics.DynamicsResult (Experiment.dynamics)
    run_error: object = None
    burn: object = None           # lss_core.burn.BurnResult (Experiment.burn) of scans[0]
    burn_error: object = None
    burn_kw: dict = None          # the keywords the burn test ran with: kw['burn'] and the beam size found


def burn_beam(exp, scan):
    """(width, height) in mm of the beam for a burn's dose per mm², as the main window's burnBeam finds it when no
    size is typed: exp.beam_width() (the S1 horizontal slit scans, else the owner's 1 mm) and
    exp.beam_height(near=scan); None only when the height is not known (the burn is analysed all the same, the dose
    in photons, as in the window). As in the window, a size that cannot be found raises (beam_width's or
    beam_height's error), and so does one that is not positive (ValueError): the page says it as the burn test's
    error. lss_core calls only; run in the page's worker."""
    width = exp.beam_width().width_mm
    bh = exp.beam_height(near=int(scan))
    if bh.height_mm is None:
        return None
    height = bh.height_mm
    if width is None or not width > 0 or not height > 0:
        raise ValueError('the beam size must be positive')
    return (float(width), float(height))


def dynamics_job(exp, scans, kw):
    """``Experiment.dynamics(scans, fit=..., dose=..., errors=...)`` and ``Experiment.burn(scans[0], **kw['burn'])``
    with the beam size the window would pass (``burn_beam``, ``beam_mm`` where known), in the page's worker thread
    (only the arguments are read); each one's exception kept in its place (a beam size that cannot be found is the
    burn test's)."""
    out = DynOut(list(scans), kw)
    more = dict(kw.get('norm') or {})          # #921: the global normalisation, as every reduction takes it
    try:
        out.run = exp.dynamics(list(scans), fit=kw['fit'], dose=kw['dose'], errors=kw['errors'], **more)
    except Exception as e:                 # noqa: BLE001 (kept and said; the burn test still runs)
        out.run_error = e
    try:
        bkw = dict(kw['burn'], **dict(kw.get('burn_norm', more) or {}))   # the absorbers switch in both geometries
        beam = burn_beam(exp, scans[0])
        if beam is not None:
            bkw['beam_mm'] = beam
        out.burn_kw = bkw
        out.burn = exp.burn(int(scans[0]), **bkw)
    except Exception as e:                 # noqa: BLE001 (kept and said)
        out.burn_error = e
    return out


class DynamicsPage(base.ExportsOnShow, base.DynamicsBase):
    """GID › Dynamics: a GID burn's peaks against time (Experiment.dynamics: lss_core.dynamics.run, as the main
    window's Dynamics tab runs it for GID frames, drawn by that same tab) and the burn test of its first scan
    (Experiment.burn with its defaults: the existing verdict), saved once per series and settings with their recipes
    (kind 'other' and 'burn test'). The run, its queue and the save once are base.DynamicsBase's. File › Export…
    writes the run on show (``export_to``: ``<stem>_dynamics.txt``); the tab's Export button is left out here (#795)."""

    EXPORT_WHAT = 'the Dynamics run (_dynamics.txt)'

    WHAT = 'The run'
    CHOOSE = 'Choose a series: a GID burn, or a series on show'
    BUSY = 'Following the peaks of %s…'

    def __init__(self, model):
        super().__init__()
        from dynamicstab import DynamicsTab
        self.init_runs(model)
        self.setObjectName('gidDynamicsPage')
        self.extra = []                   # (label, scans) choose_series added, kept while the file is the same
        self._file = None                 # the Experiment the combo was filled for
        self._picked = None               # (Experiment, scans) of the series the result drawn is of
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('GID · Dynamics', 'A GID burn\'s peaks against time (Experiment.dynamics) and the '
                                 'burn test\'s verdict (Experiment.burn)')
        box = QGroupBox('Input')
        f = QFormLayout(box)
        self.combo = QComboBox()
        self.combo.setObjectName('gidDynamicsComboBox')
        self.combo.setToolTip('The GID burn scans of the open file (an ascan ih with the Pilatus above 2° Det_Th, '
                              'routed "burn-gid"), then the series on show on the other GID pages')
        f.addRow('Series', self.combo)
        lv.addWidget(box)
        self.summary = QLabel('')
        self.summary.setObjectName('gidDynamicsSummaryLabel')
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.summary.setToolTip('The burn test\'s summary of the first scan of the series (BurnResult.summary, the '
                                'main window\'s words; threshold 5 %, 95 % confidence)')
        lv.addWidget(self.summary)
        self.status = QLabel('')
        self.status.setObjectName('gidDynamicsStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.tab = DynamicsTab(self, export=False)      # File › Export… writes the run (#795)
        self.tab.usePushButton.setText('Run')
        addendumtip.tip(self.tab.usePushButton, 'Follow the peaks of the series frame by frame and test the first '
                                                'scan for a change in time.', 'dynamics.use')
        self.tab.runRequested = self.run
        rv.addWidget(self.tab, 3)
        c, self.fig, self.can = figure_card('Peak against time', height=240,
                                            tip='Burn: the peak against time, with the models\' fits.')
        c.setObjectName('gidDynamicsBurnCard')
        c.setToolTip('The burn test of the first scan: the peak\'s intensity, centre and width against time with the '
                     'trend models fitted (lss_core.burn.plot)')
        rv.addWidget(c, 2)
        h.addWidget(right, 1)
        self.combo.currentIndexChanged.connect(self.series_picked)
        model.seriesChanged.connect(self.refill)
        self.refill()

    def _index_of(self, scans):
        """The combo's row whose scans are ``scans`` (None: 'The series on show'), -1 when none is."""
        for k in range(self.combo.count()):
            d = self.combo.itemData(k)
            if (d is None and scans is None) or (d is not None and scans is not None and list(d) == list(scans)):
                return k
        return -1

    def refill(self):
        """The combo again after the model's series changed (seriesChanged fires on every select and open): the
        file's GID burns, the series choose_series added (dropped with another file), then 'The series on show'.
        What is picked stays picked, and the result drawn stays, unless the series it is of really changed:
        another file, or 'The series on show' picked and now another series (the pre-flight scan, P13). With nothing
        picked yet, or the series picked gone with its file, the first row is picked: the file's first burn, as
        Fluorescence's Dynamics picks it."""
        m = self.model
        if self._file is not m.exp:
            self._file, self.extra = m.exp, []
        had, cur = self.combo.currentIndex() >= 0, self.combo.currentData()
        self.combo.blockSignals(True)
        self.combo.clear()
        for label, scans in [(s['label'], list(s['scans'])) for s in m.burns] + list(self.extra):
            if self._index_of(scans) < 0:
                self.combo.addItem(label, list(scans))
        self.combo.addItem('The series on show', None)
        k = self._index_of(cur) if had else 0
        self.combo.setCurrentIndex(k if k >= 0 else 0)
        self.combo.blockSignals(False)
        if self._picked != (m.exp, self.scans()):
            self.series_picked()

    def series_picked(self, *_a):
        """Another series here (or another file): the result drawn goes; a run in flight lands saved, not drawn."""
        self._picked = (self.model.exp, self.scans())
        super().series_picked()

    def choose_series(self, scans):
        """Put ``scans`` on show here and run (the window's tree: a burn chosen in the Data dock); a series not in
        the list is added to it, and kept there by ``refill`` while the file is the same."""
        k = self._index_of(list(scans))
        if k < 0:
            self.extra.append((series_label(scans), list(scans)))
            self.combo.blockSignals(True)
            self.combo.insertItem(self.combo.count() - 1, series_label(scans), list(scans))
            self.combo.blockSignals(False)
            k = self._index_of(list(scans))
        if k != self.combo.currentIndex():
            self.combo.setCurrentIndex(k)
        else:
            self.series_picked()
        self.run()

    def kwargs(self):
        """The run's keywords: the tab's peak shape, the dose in photons (as the window), the error model (the
        reduction's default, written into the run's recipe), the burn test's estimator."""
        from lss_core import burn
        from lss_core import errors as errmod
        from lss_core.fitcore import peaks
        from lss_core import preferences
        return dict(fit=peaks.FitOptions(shape=self.tab.shape()), dose='photons',
                    errors=errors_model(self.model.settings) or errmod.DEFAULT,
                    burn=dict(estimator=burn.DEFAULT_ESTIMATOR,
                              monitor_doubt=preferences.monitor_doubt()),    # #621: the burn test takes the rule
                    norm=_divide.pre(self.model.settings.get('divide')).call_kw('frame'),   # #921, #933
                    burn_norm=_divide.pre(self.model.settings.get('divide')).call_kw('burn'))   # both geometries

    def job(self):
        return dynamics_job

    def save_landed(self, out, scans, kw):
        return self.save(out)              # a DynOut carries its scans and keywords

    def save(self, out):
        """The run ``out`` into the workbook in the output folder, once per series and settings: its peaks' items
        (kind 'other', lss_core.dynamics.workbook_items via live.item_for) and the burn test ('burn test'), each with
        its recipe; the window marks the Data dock's rows of the scans (``savedOf``). Returns the first id."""
        from lss_core import burn, dynamics, live
        from lss_core import errors as errmod
        rrec = dynamics.recipe(out.scans, fit=out.kw['fit'], dose=out.kw['dose'], errors=out.kw['errors'],
                               **dict(out.kw.get('norm') or {}))

        def items():
            todo = []
            if out.run is not None:               # #961 row 6: each with its own provenance, the run's or the burn's
                kind, its = live.item_for(live.parse(rrec), out.run, out.scans)
                todo += base.with_provenance([(kind, it, rrec) for it in its], out.run.provenance)
            if out.burn is not None:
                # the errors keyword always written: live.remake reads a burn recipe without one as errors='legacy'
                # (live.ERRORS_METHODS), and the page's burn ran with errors.DEFAULT (the pre-flight scan, P10)
                brec = burn.script(out.scans[0], out.burn_kw or out.kw['burn'], choices=out.burn.choices(),
                                   extra=errmod.script_kw(errmod.DEFAULT))
                kind, its = live.item_for(live.parse(brec), out.burn, [out.scans[0]])
                todo += base.with_provenance([(kind, it, brec) for it in its], out.burn.provenance)
            return todo
        # the burn's keywords too (the estimator, the beam size): a burn made otherwise is another item
        return self.save_once((tuple(out.scans), rrec, repr(out.burn_kw)), out.scans, items)

    # ---- File › Export… (base.ExportsOnShow)
    def has_export(self):
        """A run on show with a frame (one with none has nothing to write)."""
        r = self.result
        return r is not None and r.run is not None and bool(r.run.frames)

    def export_series(self):
        return series_label(self.result.scans) if self.result is not None else ''

    def export_provenance(self):
        """The run's provenance (#938): its GID frames' and its MCA spectra's."""
        return getattr(getattr(self.result, 'run', None), 'provenance', None)

    def export_made(self):
        """How the run on show was made (#961 row 2, ``expgui.madewith``): its recipe as its save writes it, the
        error model it ran with, and no monitor rule: GID Dynamics does not take it (``monitorrule.TAKEN_BY``)."""
        from lss_core import dynamics
        r = self.result
        if r is None or r.run is None:
            return {}
        kw = r.kw
        return dict(what='GID Dynamics', settings=dict(kw), errors=kw['errors'], takes_rule=False, core=r.run,
                    recipes=[dynamics.recipe(r.scans, fit=kw['fit'], dose=kw['dose'], errors=kw['errors'],
                                             **dict(kw.get('norm') or {}))])

    def export_state(self):
        """'reducing' while a run is in flight; 'settings changed since' when the run on show is not of the series and
        settings on show here (``on_show``, the test that says a landed run is not drawn)."""
        r = self.result
        if self.running:
            return 'reducing'
        return '' if r is None or self.on_show(r.scans, r.kw) else 'settings changed since'

    def export_files(self, stem):
        """The run as the window's Dynamics Export writes it (DynamicsResult.save: ``<stem>_dynamics.txt``); a run
        with no frame is not written (ValueError, saying why)."""
        r = self.result
        if r is None or r.run is None:
            raise ValueError('run first: there is nothing to export')
        if not r.run.frames:
            raise ValueError('the run has no frame (%s)' % ('; '.join(r.run.notes) or 'none read'))
        return [r.run.save(stem)]

    def draw_message(self, text):
        self.tab.clear(text)
        super().draw_message(text)

    def draw_result(self, r):
        from lss_core import burn
        if r.run is not None:             # a run with no peak too: its map and cuts, its notes in the tooltip
            self.tab.show_result(r.run)
        else:
            self.tab.clear('The peaks could not be followed: %s' % r.run_error)
        if r.burn is not None:
            burn.plot(r.burn, self.fig, title='S# %d · GID burn' % r.burn.scan)
            self.summary.setText(r.burn.summary())
        else:
            self.summary.setText('')
            message_on(self.fig.add_subplot(111), 'The burn test failed: %s' % r.burn_error)


# ---------------------------------------------------------------- Compare
class ComparePage(base.ComparePage):
    """GID › Compare: the workbook's saved GID cuts ('gid cut', made here or by the main window's cuts), ticked to
    overlay, with a linear ratio to the first ticked (base.ComparePage); Qxy cuts and Qz rods are told apart by the
    direction each was saved with, so a rod is never divided by a cut. Below, each fitted peak of the ticked cuts
    (the Fits sheet, compare.peak_positions) against the sample position of its first scan, d on the right."""

    def __init__(self, model):
        self.peaks = []                   # compare.peak_positions of the workbook, at each refresh
        super().__init__(model, 'gid cut', label=None, x_label='Qxy (1/Å)', ratio='linear', prefix='gid',
                         title='GID · Compare')

    @staticmethod
    def direction(row):
        """The direction a saved cut was made in ('Q H', 'Q V', …), from its saved settings; '' when none."""
        import json
        try:
            st = json.loads(row.get('settings') or '{}')
        except (TypeError, ValueError):
            st = {}
        return str(st.get('direction') or '') if isinstance(st, dict) else ''

    def item_axes(self, row):
        d = self.direction(row).split()
        if len(d) == 2 and d[0].upper() == 'Q':           # 'Pix H' / 'Pix V' cuts stay apart, on their own columns
            if d[1].upper().startswith('V'):
                return ('Qz', 'I')
            if d[1].upper().startswith('H'):
                return ('Qxy', 'I')
        return base.item_columns(row)

    def build_more(self):
        c2, self.figK, self.canK = figure_card('Peaks against position', height=200,
                                               tip='Each fitted peak against the sample position.')
        c2.setObjectName('gidComparePeaksCard')
        addendumtip.tip(c2, 'The fitted peaks of the ticked cuts ± their σ, against Sample_X of each cut\'s first '
                            'scan.', 'exp.gid.compare-peaks')
        self.cards.addWidget(c2, 1)
        self.peakNote = QLabel('')
        self.peakNote.setObjectName('gidComparePeakNoteLabel')
        self.peakNote.setWordWrap(True)
        self.cards.addWidget(self.peakNote)

    def positions(self):
        """{scan: Sample_X} of the open file (the header parameter), where it is a number."""
        m = self.model
        out = {}
        if m.exp is None:
            return out
        for n, s in m.exp.scans.items():
            v = s.parameters.get('Sample_X')
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                out[int(n)] = float(v)
        return out

    def read_more(self, wb):
        from lss_core import compare
        self.peaks = compare.peak_positions(wb, positions=self.positions())

    def draw_more(self, shown):
        from lss_core import gidpeaks
        from views.plot import SCAN_COLOURS
        self.figK.clf()
        ax = self.figK.add_subplot(111)
        ids = {e.rid for e in shown}
        pts = [p for p in self.peaks if p['rid'] in ids and np.isfinite(p['centre']) and
               self.columns.get(p['rid'], ('', ''))[0] == 'Qxy']       # a rod's centres are Qz, not Qxy
        note = ''
        if not shown:
            message_on(ax, 'No curve ticked')
        elif not pts:
            message_on(ax, 'No ticked cut was saved with a peak fit')
        else:
            by_sx = all(p['sx'] is not None for p in pts)
            for p in pts:
                x = p['sx'] if by_sx else (p['scans'][0] if p['scans'] else np.nan)
                ax.errorbar([x], [p['centre']], [p['sigma']] if np.isfinite(p['sigma']) else None, fmt='o', ms=4,
                            color=SCAN_COLOURS[(p['peak'] - 1) % len(SCAN_COLOURS)])
            ax.set_xlabel('Sample_X (header)' if by_sx else 'first scan')
            ax.set_ylabel('centre Qxy (1/Å)')
            ax.secondary_yaxis('right', functions=(gidpeaks.secondary_d, gidpeaks.secondary_d)).set_ylabel('d (Å)')
            note = ('%d peaks of %d ticked cuts; colour: the peak\'s number within its fit'
                    % (len(pts), len({p['rid'] for p in pts})) +
                    ('' if by_sx else '; against the first scan: a cut\'s scan has no Sample_X in the header'))
        self.peakNote.setText(note)
        self.canK.draw_idle()


from expgui.gidclassic import ClassicPage        # noqa: E402 (#884: Map & cuts (classic), the old GUI's pages)

PAGES = {'raw': RawPage, 'reduce': ReducePage, 'classic': ClassicPage, 'dynamics': DynamicsPage,
         'compare': ComparePage}
Model = GIDModel                      # expgui/window.py's registry asks every experiment module for Model and PAGES
