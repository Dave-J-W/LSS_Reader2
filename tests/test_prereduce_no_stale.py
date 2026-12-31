"""Pre-reduction stage 5, its groundwork (#937): no cache gives a stale result when a setting changes.

Stage 5 will keep each frame's sums so that a switch of the divisor or the absorbers divides numbers again instead of
reducing again (``docs/notes/2026-12-31-prereduce-stage-5-design.md``). Its cache keys must hold everything a result
is made from. Before any such layer exists, these tests hold the caches the program keeps today to that rule: for
every field of ``lss_core.prereduce.PreReduction``, a reduction made after a switch (the caches warm from the setting
before) is the reduction a fresh process makes with the new setting (``_fresh``: every cache emptied, the file read
again), to the bit, never the old one. Where a field moves the result on the data, the test says so too.

The caches (found by reading the code, 2026-12-31):

- ``lss_core.images.CACHE`` (frames by file; the flat field is applied after it), ``pilatus3``'s headers and
  ``frame_errors`` (per file, the exact reading only), ``mcafiles.read_mca`` (spectra by file, the same budget);
- ``lss_core.gid._DISTANCE_CACHE``: the S4-detector distance a set calibrates to, by ``_distance_key``;
- ``lss_core.qres_run``'s edges (the run's median sigma_Q), by the reduction's keywords;
- ``lss_core.timeline.build``'s ``cache`` and ``fit_cache`` (the height fits a live run keeps between builds);
- the layout's: GID's ``MapKeep`` (by ``map_key``), the Reflectivity Raw page's frames, the GID and GIXOS Raw pages'
  frames (by the setting's repr), the GISAXS Raw page's frame (by ``GISAXSModel.frame_key``).

Not tested here, safe by construction: ``Experiment._beam_fits`` and ``fresnel``'s edge fits (keyed by a digest of
the arrays they are made from), ``pilatus3``'s calibration tables (no setting reaches them), and each model's own
result, kept by its settings key, in which ``settings['divide']`` is.

When these tests were written, six caches gave a stale result, and seven of the tests were ``xfail(strict=True)``.
Each cache was made fresh in a commit of its own after them (the note's step 1); each such test's docstring says what
was stale. Data: the public NX file, a few frames; the synthetic EXAFS line of ``test_exafs`` for the Vortex fields."""
import dataclasses
import os
import time

import numpy as np
import pytest

from lss_core import fresnel
from lss_core import gid as gidmod
from lss_core import images, pilatus3, qres_run
from lss_core.experiment import Experiment
from lss_core.prereduce import DEAD_TIMES, PreReduction as P

SPEC = 'sample_data/NX_school/2026sep/20260923'
needs_nx = pytest.mark.skipif(not os.path.exists(SPEC), reason='NX_school data not present')

# (id, the setting before, the setting after): every field of PreReduction moved away from its default, each switched
# from the setting it is read with (Monp's gain under Monp, the dark rate under per photon, the bad-pixel factor with
# a pass, an empty window's error with the slow points kept: left out, it has none). dead_time has one model
# ('real/live'): there is nothing to switch it to (test_every_field_is_switched).
SWITCHES = [
    ('by-Monp', {}, {'by': 'Monp'}),
    ('by-time', {}, {'by': 'time'}),
    ('by-none', {}, {'by': 'none'}),
    ('by-photons', {}, {'by': 'photons'}),
    ('gain', {}, {'gain': False}),
    ('gain_monp', {'by': 'Monp'}, {'by': 'Monp', 'gain_monp': False}),
    ('absorbers-in', {}, {'absorbers': False}),
    ('absorbers-out', {'absorbers': False}, {}),
    ('absfac', {}, {'absfac': 1.3}),
    ('calibrated_foils', {}, {'calibrated_foils': False}),
    ('flat_field-stored', {}, {'flat_field': 'stored'}),
    ('flat_field-exact', {'flat_field': 'stored'}, {'flat_field': 'exact'}),
    ('bad_pixel_iterations', {}, {'bad_pixel_iterations': 1}),
    ('bad_pixel_factor', {'bad_pixel_iterations': 1}, {'bad_pixel_iterations': 1, 'bad_pixel_factor': 3}),
    ('photons_dark', {'by': 'photons'}, {'by': 'photons', 'photons_dark': False}),
    ('slow_points_out', {}, {'slow_points_out': False}),
    ('empty_window_one_count', {'slow_points_out': False}, {'slow_points_out': False, 'empty_window_one_count': False}),
]
IDS = [s[0] for s in SWITCHES]
# the switches that move each result on its data (measured; the others leave it as it was, to the bit: NX's Monc gain
# is at the reference, no NX header records Monp's gain, scans 6 and 7 have no pixel the bad-pixel pass replaces,
# Reflectivity's patch takes per photon out, the Vortex fields reach no Pilatus frame)
CUT_MOVES = {'by-Monp', 'by-time', 'by-none', 'by-photons', 'absorbers-in', 'absorbers-out', 'absfac',
             'calibrated_foils', 'flat_field-stored', 'flat_field-exact', 'bad_pixel_iterations', 'bad_pixel_factor',
             'photons_dark'}
REFL_MOVES = {'by-Monp', 'by-time', 'by-none', 'absorbers-in', 'absorbers-out', 'absfac', 'calibrated_foils',
              'flat_field-stored', 'flat_field-exact'}
# what the distance calibration is given (each frame's counts, monitor and scale): moved by these on NX 12
DISTANCE_MOVES = {'by-Monp', 'by-time', 'by-none', 'by-photons', 'absorbers-in', 'absorbers-out', 'absfac',
                  'calibrated_foils', 'flat_field-stored', 'flat_field-exact', 'bad_pixel_iterations',
                  'bad_pixel_factor', 'photons_dark'}   # photons_dark: per photon GID's scale takes the dark rate (#949)
# the keys the layout's setting holds (expgui.divide.DEFAULT), switched as its controls switch them
LAYOUT_SWITCHES = [s for s in SWITCHES if set(s[1]) | set(s[2]) <= {'by', 'gain', 'gain_monp', 'absorbers',
                                                                     'flat_field', 'bad_pixel_iterations',
                                                                     'bad_pixel_factor'}]


def _fresh(spec=SPEC):
    """What a new process holds: every cache a reduction keeps emptied (the frames and spectra, the camserver headers
    and pixel errors, the calibrated distances, the run's edges, the edge fits' memo) and the file read again."""
    images.CACHE.clear()
    with pilatus3._HEADER_LOCK:
        pilatus3._HEADERS.clear()
    pilatus3._errors_cache().clear()
    gidmod._DISTANCE_CACHE.clear()
    qres_run.clear_cache()
    with fresnel._EDGE_LOCK:
        fresnel._EDGE_FITS.clear()
    return Experiment(spec)


def _same(a, b):
    """Whether two results are equal to the bit: arrays (NaN equal to NaN), dataclasses field by field, lists, tuples
    and dicts item by item, anything else by ==."""
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        a, b = np.asarray(a), np.asarray(b)
        return a.shape == b.shape and (np.array_equal(a, b, equal_nan=True) if a.dtype.kind in 'fc' or
                                       b.dtype.kind in 'fc' else np.array_equal(a, b))
    if dataclasses.is_dataclass(a) and not isinstance(a, type):
        return type(a) is type(b) and all(_same(getattr(a, f.name), getattr(b, f.name))
                                          for f in dataclasses.fields(a))
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return isinstance(b, (list, tuple)) and len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if isinstance(a, float) and isinstance(b, float) and a != a and b != b:
        return True
    return a == b


def test_every_field_is_switched():
    """Each field of PreReduction is switched by one of SWITCHES; dead_time has one model only (a second one is a
    switch to add here)."""
    moved = set()
    for _sid, before, after in SWITCHES:
        moved |= {k for k in set(before) | set(after) if before.get(k) != after.get(k)}
    fields = {f.name for f in dataclasses.fields(P)}
    assert moved == fields - {'dead_time'}
    assert DEAD_TIMES == ('real/live',)


# ---------------------------------------------------------------- the frames, their headers and pixel errors

def _cut(exp, p):
    """Frames read, normalised per pixel and summed, as the GIXOS page's cut takes them: scan 15's first six frames,
    every column (its frames hold pixels the bad-pixel pass replaces at factor 1, none at 3)."""
    return exp.cut([15], 'Pix V', (0, 194), summed=True, points={15: list(range(6))}, pre=p).cuts


def _refl(exp, p):
    """Each frame's boxes and the patch: scan 6 and the start of scan 7 (their absorbers differ)."""
    r = exp.reflectivity([6, 7], points={6: list(range(19)), 7: list(range(6))}, pre=p)
    return [r.per_scan[6], r.per_scan[7], r.patched, r.ref, r.rrf]


@needs_nx
def test_the_image_cache_keeps_the_file_and_the_reading_is_made_after_it():
    """``images.CACHE`` holds a frame as the file stores it; the exact flat field is applied after it, so the two
    readings, asked for in turn, are each the reading of the file uncached."""
    path = Experiment(SPEC).frames([15])[0].path
    _fresh()
    seq = [images.read_pilatus(path, exact_flat_field=e) for e in (True, False, True, False)]
    exact = images.read_pilatus(path, cache=False, exact_flat_field=True)
    stored = images.read_pilatus(path, cache=False, exact_flat_field=False)
    assert not _same(exact, stored)                                       # NX's frames: the readings differ
    assert _same(seq[0], exact) and _same(seq[2], exact) and _same(seq[1], stored) and _same(seq[3], stored)


@needs_nx
@pytest.mark.parametrize('sid, before, after', SWITCHES, ids=IDS)
def test_a_cut_after_a_switch_is_the_cut_a_fresh_process_makes(sid, before, after):
    exp = Experiment(SPEC)
    old = _cut(exp, P(**before))
    warm = _cut(exp, P(**after))
    fresh = _cut(_fresh(), P(**after))
    assert _same(warm, fresh)
    assert _same(warm, old) is (sid not in CUT_MOVES)


@needs_nx
@pytest.mark.parametrize('sid, before, after', SWITCHES, ids=IDS)
def test_a_reflectivity_after_a_switch_is_the_one_a_fresh_process_makes(sid, before, after):
    exp = Experiment(SPEC)
    old = _refl(exp, P(**before))
    warm = _refl(exp, P(**after))
    fresh = _refl(_fresh(), P(**after))
    assert _same(warm, fresh)
    assert _same(warm, old) is (sid not in REFL_MOVES)


@needs_nx
def test_the_pixel_errors_are_kept_for_the_exact_reading_alone(monkeypatch):
    """``pilatus3.frame_errors`` keeps each frame's camserver errors by its file alone, for the exact reading (its
    docstring: the values it is given must be that reading). Its one caller (``TwoDDetector._camserverErrors``) asks
    for them only when it reads exactly, so a frame read as stored after the exact reading has sqrt(N) errors and no
    camserver errors, and the exact reading after it is the fresh one's."""
    from TwoDDetector import TwoDDetector
    path = Experiment(SPEC).frames([15])[0].path
    asked = []
    real = pilatus3.frame_errors
    monkeypatch.setattr(pilatus3, 'frame_errors', lambda p, v: asked.append(p) or real(p, v))

    def read(exact):
        det = TwoDDetector('Pilatus')
        det.exact_flat_field = exact
        det.openFile(path)
        return np.array(det.imageData), np.array(det.errorData), det.pixelErrors, det.pixelTiers
    _fresh()
    first = read(True)
    stored = read(False)
    again = read(True)
    assert len(asked) == 2                                                # the exact readings only
    assert stored[2] is None and stored[3] is None
    with np.errstate(invalid='ignore'):
        assert _same(stored[1], np.sqrt(stored[0]))
    _fresh()
    fresh = read(True)
    assert _same(again[:2], fresh[:2]) and _same(again[2], fresh[2]) and _same(again[3], fresh[3])
    assert _same(first[:2], fresh[:2]) and not _same(stored[:2], fresh[:2])


@needs_nx
def test_a_reduction_follows_the_old_gui_s_reading_when_its_flat_field_is_none(monkeypatch):
    """``flat_field`` None reads as ``images.FLAT_FIELD_EXACT`` (the old GUI's preference "PILATUS3: as camserver
    stored"), which the old GUI sets while the program runs: a reduction after it changed is the fresh one."""
    exp = Experiment(SPEC)
    exact = _cut(exp, P())
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)
    warm = _cut(exp, P())
    assert _same(warm, _cut(_fresh(), P())) and not _same(warm, exact)


# ---------------------------------------------------------------- the Vortex spectra (synthetic EXAFS line)

VORTEX_MOVES = {'by-time', 'by-none', 'by-photons', 'gain', 'absorbers-in', 'absorbers-out', 'absfac',
                'calibrated_foils', 'photons_dark', 'slow_points_out', 'empty_window_one_count'}
# the synthetic line has no Monp column: its spectra cannot be divided by Monp (Experiment.fluorescence says so)
VORTEX_SWITCHES = [s for s in SWITCHES if 'Monp' not in (s[1].get('by'), s[2].get('by'))]


@pytest.mark.parametrize('sid, before, after', VORTEX_SWITCHES, ids=[s[0] for s in VORTEX_SWITCHES])
def test_fluorescence_and_exafs_after_a_switch_are_what_a_fresh_process_makes(tmp_path, sid, before, after):
    """``mcafiles.read_mca`` keeps each spectrum file as read (copies handed out); the dead time, the divisor, the
    absorbers and the Vortex options of stage 4 (#936) are applied after it. The synthetic line's last point is aborted
    (Monc 10, an empty window), so the Vortex options move it. The default error model (the legacy one cannot divide
    by the counting time or nothing)."""
    from lss_core import exafs
    from test_exafs import BOX, _write_line
    spec = _write_line(str(tmp_path), last_empty=True)

    def both(exp, p):
        flu = exp.fluorescence([1], window=BOX, pre=p)
        ex = exafs.exafs(exp, [1], window=BOX, pre=p)
        return [np.asarray(flu.rows, float), flu.doubt_notes, ex.rows, ex.notes]
    exp = Experiment(spec)
    old = both(exp, P(**before))
    warm = both(exp, P(**after))
    fresh = both(_fresh(spec), P(**after))
    assert _same(warm, fresh)
    if sid in VORTEX_MOVES:
        assert not _same(warm, old)


# ---------------------------------------------------------------- GID: the calibrated S4-detector distance

class _AtThePatch(Exception):
    """Raised in place of the pinhole patch once its inputs are taken (``_gid_inputs``)."""


def _gid_inputs(exp, p, scans=(12,)):
    """(frames, params) that ``Experiment.gid`` hands the pinhole patch under ``p`` (the patch itself not run): NX 12,
    four frames of a Det_Th scan, the GID page's defaults."""
    got = {}

    def stop(frames, params, log=None, progress=None, workers=None):
        got['in'] = (frames, params)
        raise _AtThePatch()
    real = gidmod.pinhole_patch
    gidmod.pinhole_patch = stop
    try:
        exp.gid(list(scans), params=dict(response='beam', distance='calibrate'), pre=p)
    except _AtThePatch:
        pass
    finally:
        gidmod.pinhole_patch = real
    return got['in']


def _inputs_calibration(monkeypatch):
    """``gid.set_distance`` replaced by one that answers with a digest of all it reads (each level's frames: counts,
    monitor, scale, geometry; the rows the light is fitted on), so that a cached answer given for other inputs
    shows, and no calibration (15 s on NX 11) is run."""
    from gidkeep import digest

    def fake(byqz, params=None):
        return dict(source='calibrated', distance_mm=271.0, error_mm=0.1, header_mm=271.0, level='low Qz', frames=4,
                    chi2_dof=1.0, light=True, tried=[], calibration=None,
                    inputs=digest(byqz, params.row_min, params.row_max))
    monkeypatch.setattr(gidmod, 'set_distance', fake)


def _distance_after_switch(before, after):
    exp = Experiment(SPEC)
    old = gidmod.patch_distance(*_gid_inputs(exp, P(**before)))[1]['inputs']
    warm = gidmod.patch_distance(*_gid_inputs(exp, P(**after)))[1]['inputs']
    exp = _fresh()
    fresh = gidmod.patch_distance(*_gid_inputs(exp, P(**after)))[1]['inputs']
    return old, warm, fresh


@needs_nx
@pytest.mark.parametrize('sid, before, after', SWITCHES, ids=IDS)
def test_the_distance_cache_gives_a_switched_setting_its_own_calibration(monkeypatch, sid, before, after):
    """``_DISTANCE_CACHE`` (16 sets) keys a calibration on each frame's counts, background, monitor, absorber, angles,
    gain and scale, and the settings that make the levels (``_distance_key``): a switch that changes what the
    calibration is given finds no calibration of the setting before."""
    _inputs_calibration(monkeypatch)
    old, warm, fresh = _distance_after_switch(before, after)
    assert warm == fresh
    assert (warm == old) is (sid not in DISTANCE_MOVES)


@needs_nx
def test_the_distance_cache_key_holds_each_frame_s_scale(monkeypatch):
    """``_distance_key`` holds each frame's scale and gain, which ``set_distance`` reads (``strongest_peak``'s
    profile). Until #937 it left them out, and a calibration made with the calibrated foils was given for 50 um Al per
    unit (on NX 11 the calibrated distance is the same to the bit either way, one scale per level, so no NX map was
    stale). NX's Monc gain is at the reference, a factor of 1, so a gain is put on NX 12's frames by hand."""
    _inputs_calibration(monkeypatch)
    old, warm, fresh = _distance_after_switch({}, {'calibrated_foils': False})
    assert fresh != old                                                   # the calibration is given other scales
    assert warm == fresh
    frames, params = _gid_inputs(Experiment(SPEC), P())
    gained = [dataclasses.replace(f, gain=1.1) for f in frames]
    assert gidmod._distance_key(gained, params) != gidmod._distance_key(frames, params)



@needs_nx
def test_the_distance_cache_key_follows_per_photon_s_dark_rate():
    """Per photon, each frame's scale takes Monc's dark rate off at its scan's rate (``PreReduction.photons_dark``,
    #936's follow-up for GID), so the key that holds the scale holds that setting too: a calibration made with the
    dark rate subtracted is never given for one without it."""
    frames, params = _gid_inputs(Experiment(SPEC), P(by='photons'))
    assert params.photons_dark is True and all(f.rate for f in frames)
    off = dataclasses.replace(params, photons_dark=False)
    assert gidmod._distance_key(frames, off) != gidmod._distance_key(frames, params)

# ---------------------------------------------------------------- the run's median sigma_Q (qres_run's edges)

RUN = dict(slit=(21, 11), bg_offset=0.5, direction='H')               # expgui.refl.run_reduce at the defaults


def _run(exp, p):
    return [(e.scan, e.sigma_q, e.qoff, e.chi2_dof, e.error) for e in exp.qres_run(qc=0.0217, **RUN,
                                                                                    **p.call_kw('reflectivity')).edges]


@needs_nx
@pytest.mark.parametrize('after', [{'by': 'Monp'}, {'absorbers': False}, {'flat_field': 'stored'}],
                         ids=['by-Monp', 'absorbers-in', 'flat_field-stored'])
def test_the_run_resolution_keeps_each_setting_s_edges_apart(after):
    """``qres_run`` keeps each edge fitted by the reduction's keywords (``Experiment.qres_run``: NX's scans 3 and 6),
    the object itself where its keywords cannot say it (its repr names every field away from its default). Each
    switch moves scan 6's sigma_Q (near nothing on NX, so the absorbers' rounding moves it too)."""
    exp = Experiment(SPEC)
    old = _run(exp, P())
    warm = _run(exp, P(**after))
    assert _same(warm, _run(_fresh(), P(**after))) and not _same(warm, old)


@needs_nx
def test_the_run_resolution_follows_the_old_gui_s_reading(monkeypatch):
    """The edges are keyed on the reading the reduction's keywords stand for (``qres_run._reading``): their flat field
    of None follows ``images.FLAT_FIELD_EXACT``, the old GUI's preference, so after it changes the edges are fitted
    again (until #937 the edges read the other way were given: scan 6's sigma_Q 3.0e-8 for a fresh 9.8e-8)."""
    exp = Experiment(SPEC)
    exact = _run(exp, P())
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)
    warm = _run(exp, P())
    fresh = _run(_fresh(), P())
    assert not _same(fresh, exact)
    assert _same(warm, fresh)


# ---------------------------------------------------------------- the Session timeline's height fits

@needs_nx
@pytest.mark.parametrize('after', [{'by': 'Monp'}, {'by': 'time'}, {'by': 'none'}], ids=['Monp', 'time', 'none'])
def test_the_timeline_s_kept_height_fits_follow_the_divisor(after):
    """``timeline.build``'s ``cache`` (the spans and height scans taken over, keyed on the fit's divisor) and
    ``fit_cache`` (each fit by a digest of the columns it is made from, the divisor's included), kept between builds
    as a live run keeps them: a build after a switch is a fresh build."""
    from lss_core import timeline

    def heights(tl):
        return [(h.scan, h.fit, h.y) for h in tl.heights]
    exp = Experiment(SPEC)
    cache, fits = {}, {}
    old = heights(timeline.build(exp, cache=cache, fit_cache=fits, pre=P()))
    warm = heights(timeline.build(exp, cache=cache, fit_cache=fits, pre=P(**after)))
    fresh = heights(timeline.build(_fresh(), pre=P(**after)))
    assert _same(warm, fresh) and not _same(warm, old)


# ---------------------------------------------------------------- the layout: GID's maps kept (MapKeep)

def _layout(before_after):
    from expgui import divide as D
    return D.stored(before_after)


@needs_nx
@pytest.mark.parametrize('sid, before, after', LAYOUT_SWITCHES, ids=[s[0] for s in LAYOUT_SWITCHES])
def test_a_kept_gid_map_is_keyed_on_every_key_of_the_layout_s_setting(sid, before, after):
    """``map_key`` holds the GID experiment's ``settings['divide']`` (its str): a switch of any of its keys makes
    another key, so the map kept for the setting before is not taken (a kept map is taken only by the same key)."""
    from expgui import gid as G
    exp = Experiment(SPEC)
    keys = [G.map_key(exp, [11], dict(G.DEFAULTS, divide=_layout(v))) for v in (before, after)]
    assert keys[0] != keys[1]


@needs_nx
def test_a_kept_gid_map_is_not_taken_for_the_other_pilatus_reading(monkeypatch):
    """The layout stores the flat field's default as None, which stands for ``images.FLAT_FIELD_EXACT``, the old
    GUI's preference; ``map_key`` holds the reading it stands for, so after the preference changes the GID page makes
    the map again rather than take the one read the other way (until #937 it took it, NX 12's map read exactly given
    for the stored reading)."""
    from expgui import gid as G
    exp = Experiment(SPEC)
    st = dict(G.DEFAULTS, divide=None, monitor_doubt=None)
    keep = G.MapKeep()
    exact = G.gid_job(exp, [12], st, keep=keep)
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)
    warm = G.gid_job(exp, [12], st, keep=keep)
    fresh = G.gid_job(_fresh(), [12], st)
    assert not _same(fresh.products['data'], exact.products['data'])
    assert _same(warm.products['data'], fresh.products['data'])


# ---------------------------------------------------------------- the layout's Raw pages

def _settle(qapp, busy=(), t=120):
    """Run the event loop until the pages' workers have landed (``busy``: objects whose ``running`` and, where they
    have one, ``image_busy`` must be False)."""
    from expgui import base
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if not base._LIVE and not any(getattr(b, 'running', False) or getattr(b, 'image_busy', False)
                                      for b in busy):
            break
    qapp.processEvents()


def _model(cls, tmp_path, scans, monkeypatch):
    """An experiment's model on NX with ``scans`` on show; its reduce is not run (the Raw pages read their own
    frames, and a setting changed reduces only the experiment's result)."""
    m = cls()
    m.open(SPEC, str(tmp_path / 'out'), [])
    m.select(scans)
    monkeypatch.setattr(m, 'reduce', lambda: False)
    return m


@needs_nx
def test_the_reflectivity_raw_page_reads_its_frame_again_for_each_pilatus_setting(qapp, recorder, tmp_path,
                                                                                    monkeypatch):
    """The Reflectivity Raw page keeps the frames it read (``RawPage._frames``), keyed on the series, the reading
    (the Pilatus tab's flat field, or the old GUI's preference it follows by default) and the bad-pixel pass (the
    Pilatus tab's, #941):
    after each switch the frame it gives is a fresh page's, and a switch of what is divided by keeps the frames (the
    page shows counts per Monc)."""
    from expgui import refl as R
    m = _model(R.ReflModel, tmp_path, [15], monkeypatch)
    page, other = R.RawPage(m), R.RawPage(m)
    f = m.frames()[0]

    def frame(pg):
        image, error = pg._frame_data(f)
        return image, error, pg.det.pixelTiers

    def fresh():
        """``other`` as a page just made: nothing read, nothing kept, every cache of the process emptied."""
        _fresh()
        other._frames, other._frames_for, other.det = {}, None, None
        return frame(other)
    moves = {'flat_field-stored', 'flat_field-exact', 'bad_pixel_iterations', 'bad_pixel_factor'}
    for sid, before, after in LAYOUT_SWITCHES:
        m.settings['divide'] = _layout(before)
        old = frame(page)
        m.settings['divide'] = _layout(after)
        warm = frame(page)
        assert _same(warm, fresh()), sid
        assert _same(warm, old) is (sid not in moves), sid
    m.settings['divide'] = None
    exact = frame(page)
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)               # the old GUI's preference
    warm = frame(page)
    assert _same(warm, fresh()) and not _same(warm, exact)
    page.close()
    other.close()
    assert recorder.exceptions == []


def _gid_raw(qapp, tmp_path, monkeypatch):
    from expgui import gid as G
    m = _model(G.GIDModel, tmp_path, [12], monkeypatch)
    page = G.RawPage(m)
    page.show()
    _settle(qapp, [page])
    assert page.views and page.image is not None and page.image[0] == 0
    return m, page


def _gid_image_fresh(m, page):
    from expgui import gid as G
    _fresh()
    return G.image_job(m.exp, page.views[0], m.settings.get('divide'))[0]


@needs_nx
def test_the_gid_raw_page_follows_a_setting_changed_while_it_is_on_show(qapp, recorder, tmp_path, monkeypatch):
    """A setting changed while the GID Raw page is on show (the norm badge's drop-down, the absorbers badge, the
    Pilatus tab) reads its frames again (its ``sync``, as GISAXS's); until #937 the frame on show stayed as it was
    read."""
    m, page = _gid_raw(qapp, tmp_path, monkeypatch)
    before = np.array(page.image[1][0])
    m.change(divide=_layout({'absorbers': False}))
    _settle(qapp, [page])
    shown = np.array(page.image[1][0])
    want = _gid_image_fresh(m, page)
    page.close()
    assert recorder.exceptions == []
    assert not _same(want, before)                                        # NX 12: absorber 12 in, A = 99.7
    assert _same(shown, want)


@needs_nx
def test_the_gid_raw_page_shown_again_after_a_switch_shows_the_new_setting(qapp, recorder, tmp_path, monkeypatch):
    """Shown again after a setting changed, the GID Raw page reads its frames again (its key holds the setting) and
    drops the image read with the views before; until #937 ``show_frame`` reused it, as an image of the same index."""
    m, page = _gid_raw(qapp, tmp_path, monkeypatch)
    before = np.array(page.image[1][0])
    page.hide()
    m.change(divide=_layout({'absorbers': False}))
    page.show()
    _settle(qapp, [page])
    shown = np.array(page.image[1][0])
    want = _gid_image_fresh(m, page)
    page.close()
    assert recorder.exceptions == []
    assert not _same(want, before)
    assert _same(shown, want)


def _gixos_raw(qapp, tmp_path, monkeypatch):
    from expgui import gixos as X
    m = _model(X.GIXOSModel, tmp_path, [12], monkeypatch)
    page = X.RawPage(m)
    page.show()
    _settle(qapp, [page])
    assert page.frame is not None
    return m, page


def _gixos_fresh(m):
    from expgui import gixos as X
    _fresh()
    return X.frame_job(m.exp, list(m.scans), m.settings.get('divide'))


@needs_nx
def test_the_gixos_raw_page_shown_again_after_a_switch_shows_the_new_setting(qapp, recorder, tmp_path, monkeypatch):
    """The GIXOS Raw page keeps its mean frame by the series and the setting's repr: shown again, it reads the frames
    with the new setting."""
    m, page = _gixos_raw(qapp, tmp_path, monkeypatch)
    before = page.frame
    page.hide()
    m.change(divide=_layout({'absorbers': False}))
    page.show()
    _settle(qapp, [page])
    shown = page.frame
    want = _gixos_fresh(m)
    page.close()
    assert recorder.exceptions == []
    assert not _same(want.image, before.image) and _same(shown, want)


@needs_nx
def test_the_gixos_raw_page_follows_a_setting_changed_while_it_is_on_show(qapp, recorder, tmp_path, monkeypatch):
    """A setting changed while the GIXOS Raw page is on show reads its frames again (its ``sync``, as GISAXS's); until
    #937 the mean frame read with the setting before stayed until the page was shown again."""
    m, page = _gixos_raw(qapp, tmp_path, monkeypatch)
    before = page.frame
    m.change(divide=_layout({'absorbers': False}))
    _settle(qapp, [page])
    shown = page.frame
    want = _gixos_fresh(m)
    page.close()
    assert recorder.exceptions == []
    assert not _same(want.image, before.image)
    assert _same(shown, want)


def _gisaxs_raw(qapp, tmp_path, monkeypatch):
    from expgui import gisaxs as S
    m = _model(S.GISAXSModel, tmp_path, [12], monkeypatch)
    page = S.RawPage(m)
    page.show()
    _settle(qapp, [page])
    assert page.frame is not None
    return m, page


def _gisaxs_fresh(m):
    from expgui import gisaxs as S
    _fresh()
    return S.frame_job(m.exp, list(m.scans), None, dict(m.settings))


@needs_nx
@pytest.mark.parametrize('on_show', [True, False], ids=['on-show', 'shown-again'])
def test_the_gisaxs_raw_page_reads_its_frame_again_after_a_switch(qapp, recorder, tmp_path, monkeypatch, on_show):
    """The GISAXS Raw page keys its frame on ``GISAXSModel.frame_key``, which holds ``settings['divide']`` since
    #937 (the frame is read with it, ``map_kwargs``): a switch while it is on show reads the frame again (its ``sync``),
    and so does showing it again after one. Before, the frame read with the setting before stayed."""
    m, page = _gisaxs_raw(qapp, tmp_path, monkeypatch)
    before = page.frame
    if not on_show:
        page.hide()
    m.change(divide=_layout({'absorbers': False}))
    if not on_show:
        page.show()
    _settle(qapp, [page])
    shown = page.frame
    want = _gisaxs_fresh(m)
    page.close()
    assert recorder.exceptions == []
    assert not _same(want.data, before.data)
    assert _same(shown, want)
