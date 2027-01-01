"""Provenance (#938, stage 6 item 4 of the pre-reduction refactor #929). The owner, 2026-12-31: "Every result records
the settings and the factors it was made with (per frame, spectrum or point). Exports and recipes carry them, as
Mantid's NormaliseToMonitor can return its normalisation factors."

Every reduction sets ``result.provenance``, a ``lss_core.prereduce.Provenance``: the PreReduction it was made with and
one ``Factors`` row per frame, spectrum or point. The invariant (``docs/physics_notes.md``, I59): a value times its
row's normalisation number n = divisor / (gain x photons x A(n) x real/live) gives back the counts its reduction
summed. Held here at 1e-12 relative on the public NX file (scans 6-9, their absorbers in, Monc's gain recorded as
2 uA/V on a copy of the header so that the gain is 2.5 and its place is tried; the counts are the same reduction
divided by nothing with the absorbers kept in) and on the synthetic energy scan of ``test_exafs.py`` (the raw counts
in each spectrum's window). File › Export… writes ``<stem>.provenance.json`` beside a run's files and leaves the
files as the page writes them; a result's own ``save`` writes none.
"""
import dataclasses
import json
import os
import shutil
import types

import numpy as np
import pytest

from lss_core import gid, prereduce
from lss_core.experiment import Experiment
from lss_core.fitcore import fluorescence as fluo
from lss_core.prereduce import Factors, PreReduction as P, Provenance

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
RTOL = 1e-12
COUNTS = P(by='none', absorbers=False)          # the same reduction's counts: divided by nothing, the absorbers in


def _close(got, want):
    np.testing.assert_allclose(np.asarray(got, float), np.asarray(want, float), rtol=RTOL, atol=0)


@pytest.fixture(scope='module')
def nx():
    return Experiment(NX)


@pytest.fixture(scope='module')
def nx_gain():
    """NX with Monc's gain recorded as 2 uA/V on scans 6-9: a gain factor of 2.5 (NX records the reference gain)."""
    exp = Experiment(NX)
    for s in (6, 7, 8, 9):
        exp.scans[s].parameters['MoncGain'] = 2e-6
    return exp


def _by_point(prov):
    return {(r.scan, r.point): r for r in prov.rows}


# ---- the rows give back the counts

@needs_nx
@pytest.mark.parametrize('summed', [False, True])
def test_a_cuts_rows_give_back_its_counts(nx_gain, summed):
    """Each frame's cut times its n is the cut of its counts; frames summed are sum N / sum n (Sum All), so the sum
    times sum n is the counts' sum (the counts' own n being 1 a frame). Scan 6's absorbers are in (A(n) = 6.3e6) and
    the gain is 2.5."""
    pre = P()
    c = nx_gain.cut([6, 7], 'Pix H', (40, 60), axes='Pixels', summed=summed, pre=pre)
    raw = nx_gain.cut([6, 7], 'Pix H', (40, 60), axes='Pixels', summed=summed, pre=COUNTS)
    prov = c.provenance
    assert prov.pre is pre and prov.kind == 'pilatus' and prov.reduction == 'Experiment.cut'
    frames = nx_gain.frames([6, 7])
    assert [(r.scan, r.point) for r in prov.rows] == [(f.scan, f.index) for f in frames]
    assert {r.gain for r in prov.rows} == {2.5} and {r.photons for r in prov.rows} == {None}
    assert all(r.absorber_factor > 1e6 for r in prov.rows if r.scan == 6)
    assert [r.divisor for r in prov.rows] == [f.monitor for f in frames]
    if summed:
        assert {r.n for r in raw.provenance.rows} == {1.0}
        _close(c.cuts[0][:, 1] * sum(r.n for r in prov.rows), raw.cuts[0][:, 1] * len(raw.provenance.rows))
    else:
        for cut, counts, r in zip(c.cuts, raw.cuts, prov.rows):
            _close(cut[:, 1] * r.n, counts[:, 1])
    assert raw.provenance.describe().startswith('Experiment.cut: 46 Pilatus frames of scans 6–7; divided by nothing')


@needs_nx
def test_a_reflectivitys_rows_give_back_its_counts(nx_gain):
    """Each frame's net signal (its row's R before the patch) times its n is the box's net counts. Reflectivity
    applies no gain whatever the settings (the patch takes each scan's level out): its rows say 1, and it says so."""
    r = nx_gain.reflectivity([6, 7, 8, 9], absorbers_out=True)
    raw = nx_gain.reflectivity([6, 7, 8, 9], pre=COUNTS)
    rows = _by_point(r.provenance)
    assert len(rows) == len(r.provenance.rows) == len(nx_gain.frames([6, 7, 8, 9]))
    assert {x.gain for x in r.provenance.rows} == {1.0} and not r.provenance.gain_applied
    assert 'without a gain or per-photon factor' in r.provenance.describe()
    for scan in r.per_scan:
        assert r.points[scan] == raw.points[scan]
        n = [rows[(scan, p)].n for p in r.points[scan]]
        _close(r.per_scan[scan][:, 1] * n, raw.per_scan[scan][:, 1])
        assert {rows[(scan, p)].absorber_factor for p in r.points[scan]} == {
            float(nx_gain._absorber_factors([scan])[scan])}


def _line(tmp_path, last_empty=False):
    from test_exafs import _write_line
    return Experiment(_write_line(str(tmp_path), last_empty=last_empty))


def _window_counts(exp, scan, window):
    return [float(fluo.window_sum(fluo.normalise_spectrum(d['Vortex'], par, None, par['Calib']), *window)[0])
            for _s, _n, d, par in exp.spectra([scan])]


def test_fluorescences_rows_give_back_each_windows_counts(tmp_path):
    """The synthetic energy scan (one absorber unit in, live 0.95 of real, its gain 2.5): each spectrum's window sum
    times its n is the raw counts in its window; EXAFS's mu times its point's n too."""
    from test_exafs import BOX
    exp = _line(tmp_path)
    counts = _window_counts(exp, 1, BOX)
    flu = exp.fluorescence([1], window=BOX)
    prov = flu.provenance
    assert prov.kind == 'vortex' and prov.divided_by == 'Monc' and len(prov.rows) == len(flu.rows) == len(counts)
    assert {r.gain for r in prov.rows} == {2.5} and all(r.absorber_factor > 3 for r in prov.rows)
    _close([r.real_live for r in prov.rows], [1 / 0.95] * len(counts))
    _close([row[3] * r.n for row, r in zip(flu.rows, prov.rows)], counts)
    ex = exp.exafs([1], window=BOX)
    assert [(r.scan, r.point) for r in ex.provenance.rows] == [(r.scan, r.point) for r in prov.rows]
    _close([row[3] * r.n for row, r in zip(ex.rows, ex.provenance.rows)], counts)
    assert ex.merge().provenance == ex.provenance                     # every point that went into the merged rows


def test_the_rows_follow_the_spectra_a_reduction_keeps(tmp_path):
    """An aborted point (its monitor at 10 counts) is left out as slow, and its factors with it; kept, it has its
    row. EXAFS's rows follow its own cut."""
    from test_exafs import BOX
    exp = _line(tmp_path, last_empty=True)
    left = exp.fluorescence([1], window=BOX)
    kept = exp.fluorescence([1], window=BOX, pre=P(slow_points_out=False))
    assert len(left.rows) == len(left.provenance.rows) == len(kept.rows) - 1 == len(kept.provenance.rows) - 1
    assert kept.provenance.rows[-1].divisor == 10
    ex = exp.exafs([1], window=BOX, pre=P(slow_points_out=False))
    assert len(ex.rows) == len(ex.provenance.rows)


# ---- the provenance follows the PreReduction

@needs_nx
def test_the_provenance_follows_the_prereduction(nx):
    f = nx.frames([6])
    plain = nx.cut([6], 'Pix H', (40, 60), pre=P()).provenance
    monp = nx.cut([6], 'Pix H', (40, 60), pre=P(by='Monp')).provenance
    kept_in = nx.cut([6], 'Pix H', (40, 60), pre=P(absorbers=False)).provenance
    photons = nx.cut([6], 'Pix H', (40, 60), pre=P(by='photons')).provenance
    assert [r.divisor for r in plain.rows] == [x.monitor for x in f]
    assert [r.divisor for r in monp.rows] == list(nx.scans[6].columns['Monp'][[x.index for x in f]])
    assert monp.divided_by == 'Monp' and monp.pre == P(by='Monp') and 'divided by Monp' in monp.describe()
    assert {r.absorber_factor for r in kept_in.rows} == {1.0} and {r.absorber_factor for r in plain.rows} != {1.0}
    assert 'the absorbers kept in' in kept_in.describe()
    assert {r.gain for r in photons.rows} == {1.0} and all(0 < r.photons < 1e-6 for r in photons.rows)
    for p, q in zip(plain.rows, photons.rows):          # the same frame, its n M / (A x M/N) against M / (A x gain)
        assert q.n == pytest.approx(p.n * p.gain / q.photons, rel=1e-12)
    assert 'per incident photon' in photons.describe()


@needs_nx
def test_curves_gisaxs_and_gioxs_carry_theirs(nx):
    c = nx.curve(6, 'L', 'Pilatus', monitor='Monc', absorbers_out=True)
    assert c.provenance.kind == 'columns' and len(c.provenance.rows) == len(c.y)
    raw = nx.curve(6, 'L', 'Pilatus')                                   # divided by nothing, the absorbers in
    _close(c.y * [r.n for r in c.provenance.rows], raw.y)
    assert raw.provenance.describe() == 'Experiment.curve: 19 SPEC points of scan 6; raw counts, nothing divided ' \
                                        'or multiplied.'
    m = nx.gisaxs([12])
    assert m.provenance.reduction == 'Experiment.gisaxs' and len(m.provenance.rows) == len(m.labels)
    assert all(r.divisor is None for r in nx.gisaxs([12], raw_counts=True).provenance.rows)
    g = nx.gioxs([12])
    assert g.provenance.reduction == 'Experiment.gioxs' and len(g.provenance.rows) == len(nx.frames([12]))


def test_gids_rows_are_what_its_frame_scale_multiplies():
    """GID's maps divide each frame by its monitor and multiply it by ``frame_scale``: the rows hold its parts
    (``gid.frame_parts``), per photon with Monc's dark rate subtracted at the scan's rate or not, as the map's
    ``photons_dark`` says; and the map's PreReduction is its own normalisation (a script's default map is per
    monitor as collected, the absorbers in, whatever the background's keywords say)."""
    frames = [types.SimpleNamespace(gain=g, wavelength=12.398419843320026 / 10.0, absorber=n, scan=1, point=k,
                                    params={'MoncGain': 5e-6}, monitor=1e5 + k, rate=400.0)
              for k, (g, n) in enumerate([(1.0, 0), (2.5, 3), (1.0, 5)])]
    for norm, dark in [(m, True) for m in gid.NORMALISE] + [('photons', False)]:
        gp = gid.GIDParams(normalise=norm, gain=norm != 'photons', photons_dark=dark)
        prov = gid.provenance(frames, gp, gid.pre_of(gp, P()))
        _close([r.scale for r in prov.rows], [gid.frame_scale(f, norm, dark=dark)[0] for f in frames])
        assert [r.point for r in prov.rows] == [0, 1, 2]
        assert prov.pre.absorbers == (norm != 'monitor') and prov.pre.per_photon == (norm == 'photons')
        assert prov.pre.photons_dark == dark
    off = gid.provenance(frames, gid.GIDParams(normalise='photons', photons_dark=False), P(by='photons'))
    on = gid.provenance(frames, gid.GIDParams(normalise='photons'), P(by='photons'))
    assert all(a.photons > b.photons for a, b in zip(on.rows, off.rows))      # 1 / (1 - D/r): the dark taken out
    assert gid.pre_of(gid.GIDParams(), P()) == P(gain=False, gain_monp=False, absorbers=False)


def test_a_dynamics_run_holds_its_frames_and_its_spectra(tmp_path):
    from synthetic import dynamics as sd
    from lss_core import dynamics
    spec, _truth = sd.make_run(tmp_path)
    exp = Experiment(spec)
    res = dynamics.run(exp, list(exp.scans))
    prov = res.provenance
    assert prov.reduction == 'Experiment.dynamics' and [p.kind for p in prov.parts] == ['pilatus', 'vortex']
    assert sorted((r.scan, r.point) for r in prov.parts[0].rows) == sorted(res.frames)
    assert sorted((r.scan, r.point + 1) for r in prov.parts[1].rows) == sorted(res.spectra)
    assert prov.describe().startswith('Experiment.dynamics: %d Pilatus frames of scans 1, 3, 5, 7, 9, 11 and %d '
                                      'Vortex spectra' % (len(res.frames), len(res.spectra)))


# ---- a background leaves its trace (#961 row 4)

def _counts(exp, frame):
    """A frame's counts as the background image reads them (its reading, flat field and bad-pixel pass): the image
    of that frame alone under ``COUNTS``, divided by 1 with the absorbers in and no gain."""
    return exp._background_image({frame.scan: [frame.index]}, None, COUNTS)[0]


@needs_nx
def test_a_background_subtracted_is_a_part_of_its_own(nx_gain):
    """The audit's check (#961 row 4): GIOXS of scan 6 with every frame of scan 7 as its background gave the record of
    GIOXS without one. Now it holds that record, as it was, and a part for the background: reduction 'background',
    scan 7's frames, the factor (GIOXS takes B off at 1) and a note; the cut, GISAXS's map and a scripted GID map with
    ``background=`` too, at the factor given."""
    pre = P()
    plain = nx_gain.gioxs([6], pre=pre).provenance
    sub = nx_gain.gioxs([6], background=[7], pre=pre).provenance
    assert sub.to_dict() != plain.to_dict() and 'background_factor' not in plain.to_dict()
    own, bg = sub.parts
    assert own.to_dict() == plain.to_dict()
    assert (bg.reduction, bg.kind, bg.background_factor) == ('background', 'pilatus', 1.0)
    assert [(r.scan, r.point) for r in bg.rows] == [(f.scan, f.index) for f in nx_gain.frames([7])]
    assert bg.notes[0].startswith('background × 1 subtracted') and {r.gain for r in bg.rows} == {2.5}
    assert 'and the background (27 Pilatus frames of scan 7) × 1 subtracted;' in sub.describe()
    d = json.loads(json.dumps(sub.to_dict(), allow_nan=False))
    assert d['parts'][1]['reduction'] == 'background' and d['parts'][1]['background_factor'] == 1.0
    some = {7: [0, 3, 5]}
    for res in (nx_gain.cut([6], 'Pix V', (90, 100), background=some, background_factor=0.5, pre=pre),
                nx_gain.gisaxs([6], points={6: [0]}, background=some, background_factor=0.5, pre=pre),
                nx_gain.gid([12], background=some, background_factor=0.5, pre=pre)):
        part = res.provenance.parts[-1]
        assert (part.reduction, part.background_factor) == ('background', 0.5), res.provenance.reduction
        assert [(r.scan, r.point) for r in part.rows] == [(7, 0), (7, 3), (7, 5)]
        assert res.provenance.parts[0].reduction != 'background' and len(res.provenance.parts) == 2


@needs_nx
def test_the_background_parts_rows_give_back_its_image_and_its_counts(nx_gain):
    """The background part's rows are the normalisation ``Experiment._background_image`` applies: B is the mean of
    the frames' counts over their n, and each frame's own image (that frame alone as the background) times its n is
    its counts (I60), the derivation's n = M / (A(n) g) its row's; 1e-12. Scan 7's absorbers are in at 31 units and
    scan 8's at 24 (A(n) = 1.5e5 and 5.6e3), Monc's gain 2.5; NX is at one energy, so the first scan's absorber
    factor, which the image takes for every frame, is each frame's own."""
    pre = P()
    bg = {7: [0, 1, 2], 8: [0, 1]}
    part = nx_gain.cut([6], 'Pix V', (90, 100), background=bg, pre=pre).provenance.parts[-1]
    frames = [f for f in nx_gain.frames([7, 8]) if f.index in bg[f.scan]]
    assert [(r.scan, r.point) for r in part.rows] == [(f.scan, f.index) for f in frames]
    assert {r.gain for r in part.rows} == {2.5} and {r.absorber for r in part.rows} == {31, 24}
    counts = [_counts(nx_gain, f) for f in frames]
    _close(np.mean([c / r.n for c, r in zip(counts, part.rows)], axis=0), nx_gain._background_image(bg, None, pre)[0])
    for f, c, r in zip(frames, counts, part.rows):
        assert r.divisor / (r.absorber_factor * r.gain) == pytest.approx(r.n, rel=1e-15)
        _close(nx_gain._background_image({f.scan: [f.index]}, None, pre)[0] * r.n, c)


@needs_nx
def test_the_diffuse_track_carries_its_cuts_record_and_its_background(nx_gain):
    """#961 row 8: a diffuse track had no provenance. Now it has its cut's: the frames it cut, each frame's sum times
    its row's n its counts (the same track divided by nothing with the absorbers in; 1e-12), and the background's part
    beside them, at the factor given. GISAXS's track: tests/test_expgui_gisaxs.py, on the track its page runs."""
    pre = P()
    tr = nx_gain.diffuse_track([6], pre=pre)
    prov = tr.provenance
    assert prov.reduction == 'Experiment.diffuse_track' and prov.kind == 'pilatus' and not prov.parts
    assert [(r.scan, r.point) for r in prov.rows] == tr.frames and {r.gain for r in prov.rows} == {2.5}
    _close(tr.y * [r.n for r in prov.rows], nx_gain.diffuse_track([6], pre=COUNTS).y)
    sub = nx_gain.diffuse_track([6], background=[7], background_factor=0.5, pre=pre).provenance
    own, bg = sub.parts
    assert sub.reduction == 'Experiment.diffuse_track' and own.rows == prov.rows
    assert (bg.reduction, bg.background_factor) == ('background', 0.5)
    assert [(r.scan, r.point) for r in bg.rows] == [(f.scan, f.index) for f in nx_gain.frames([7])]


def test_background_parts_stay_apart_and_each_frame_once_when_records_are_combined():
    """A track's frames each had the one background taken off (#961 row 4): combined, the frames' rows follow one
    another and the background's frames are there once, a part of its own per factor; ``with_background`` of None is
    the record as it was."""
    rows = (Factors.of(6, 0, 2e5, 1.0, 41, 6.3e6), Factors.of(6, 1, 2e5, 1.0, 41, 6.3e6))
    brow = (Factors.of(7, 0, 2e5, 1.0, 31, 1.5e5),)
    own = [Provenance(P(), 'pilatus', (r,), 'Experiment.gisaxs_frame', 'Monc') for r in rows]
    part = Provenance(P(), 'pilatus', brow, 'background', 'Monc', ('note',), background_factor=1.0)
    frames = [prereduce.with_background(p, part) for p in own]
    assert prereduce.with_background(own[0], None) is own[0]
    track = Provenance.combined(frames, 'Experiment.gisaxs_track')
    assert track.reduction == 'Experiment.gisaxs_track' and [p.reduction for p in track.parts] == [
        'Experiment.gisaxs_frame', 'background']
    assert track.parts[0].rows == rows and track.parts[1].rows == brow and track.parts[1].background_factor == 1.0
    other = dataclasses.replace(part, background_factor=0.5)
    assert len(Provenance.combined([frames[0], prereduce.with_background(own[1], other)]).parts) == 3


# ---- for JSON, and the file

def test_to_dict_is_json_and_save_writes_the_sidecar(tmp_path):
    rows = (Factors.of(6, 0, 2.2e5, 2.5, 41, 6.3e6), Factors.of(6, 1, 1e5, 1.0, None, 1.0, 1.05, photons=True),
            Factors(7, 2, float('nan'), 1.0, None, 0, 1.0))
    a = Provenance(P(flat_field='stored'), 'pilatus', rows[:2], 'Experiment.cut', 'Monc')
    b = Provenance(P(), 'vortex', rows[2:], 'Experiment.fluorescence', 'Monc')
    both = Provenance.combined([a, None, b], 'a run')
    for prov in (a, both):
        d = json.loads(json.dumps(prov.to_dict(), allow_nan=False))
        assert (d['format'] == prereduce.PROVENANCE_FORMAT and d['version'] == prereduce.PROVENANCE_VERSION == 2
                and d['describe'] == prov.describe())      # 2 since #960: the reading, the error model, the derivation
    d = a.to_dict()
    assert d['pre']['script'] == "PreReduction(flat_field='stored')" and d['pre']['fields']['flat_field'] == 'stored'
    assert d['rows'][1]['photons'] == 1.0 and d['rows'][1]['gain'] == 1.0 and d['rows'][0]['n'] == 2.2e5 / 6.3e6 / 2.5
    assert both.to_dict()['parts'][1]['rows'][0]['divisor'] is None                     # NaN: null
    path = a.save(str(tmp_path / 'run'), files=[str(tmp_path / 'run_ref.txt')])
    assert path == str(tmp_path / 'run.provenance.json')
    with open(path, encoding='utf-8') as f:
        saved = json.load(f)
    assert list(saved)[:4] == ['format', 'version', 'producer', 'files'] and saved['files'] == ['run_ref.txt']
    assert saved['rows'] == d['rows'] and saved['producer']['name'] == 'LSS_Reader'
    assert Provenance.combined([None]) is None and Provenance.combined([a, a]).rows == rows[:2] * 2


def test_a_saved_result_keeps_its_provenance_in_the_workbook(tmp_path, monkeypatch):
    """#961 row 6: the workbook kept no provenance. ``add_result(provenance=)`` and ``add_provenance`` keep it on the
    Maps sheet in pieces (here 40 characters, to make many), none starting with '=' (a cell would be a formula), and
    ``provenance`` reads it back after a save; a result saved without one, and an id not saved, read None."""
    from lss_core import workbook
    monkeypatch.setattr(workbook, 'PROVENANCE_CHUNK', 40)
    prov = Provenance(P(), 'pilatus', tuple(Factors.of(6, k, 2.2e5 + k, 2.5, 41, 6.3e6) for k in range(30)),
                      'Experiment.cut', 'Monc', ('a == b, c = d',))
    d = dict(prov.to_dict(), derivation=prov.derivation().to_dict())
    path = str(tmp_path / 'wb.xlsx')
    wb = workbook.Workbook(path)
    item = dict(data=np.ones((3, 3)), columns=['x', 'I', 'dI'], label='Pix V')
    a = wb.add_result('line cut', [6], provenance=d, **item)
    b = wb.add_result('line cut', [6], **item)
    c = wb.add_result('gid cut', [6], **item)
    wb.add_provenance(c, d)
    with pytest.raises(KeyError):
        wb.add_provenance('R9999', d)
    wb.save()
    wb = workbook.Workbook(path)
    assert wb.provenance(a) == wb.provenance(c) == json.loads(json.dumps(d)) and wb.provenance(b) is None
    pieces = [r[8] for r in wb.wb['Maps'].iter_rows(min_row=2, values_only=True) if r[6] == 'provenance']
    assert len(pieces) > 100 and not any(str(t).startswith('=') for t in pieces)
    assert wb.data(a).shape == (3, 3) and wb.provenance('R9999') is None


def test_a_foils_model_is_written_as_its_script():
    from lss_core import absorbers
    d = Provenance(P(absfac=absorbers.calibrated(10.0)), 'pilatus').to_dict()
    assert d['pre']['fields']['absfac'] == 'absorbers.calibrated(10.0)'
    json.dumps(d, allow_nan=False)


# ---- File › Export… writes it beside the files, and the files stay as they were

@pytest.fixture
def prefs(tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_PREFS', str(tmp_path / 'prefs.json'))
    return tmp_path / 'prefs.json'


@pytest.fixture(scope='module')
def nx_copy(tmp_path_factory):
    folder = tmp_path_factory.mktemp('nx') / 'data'
    shutil.copytree(os.path.dirname(NX), str(folder))
    return str(folder / os.path.basename(NX))


@needs_nx
def test_a_saved_result_exported_gets_the_provenance_it_had_on_show(qapp, recorder, tmp_path, prefs, nx_copy):
    """#961 row 6: a result exported on show got a .provenance.json, the same result exported saved (File › Export…
    of ticked saved results) none: the workbook kept no provenance. Now the save keeps it, and the saved export writes
    <base>.provenance.json from it, the same as the one written on show but for the files it names. A result saved
    before then has none, and Messages says so."""
    from lss_core import export, workbook
    from test_expgui_export import _reduced
    w, m = _reduced(qapp, tmp_path, nx_copy)
    try:
        rid = m.last_saved
        shown = w.export_run(dict(on_show=[('reflectivity', 'reduce')], folder=str(tmp_path / 'shown')))
        saved = w.export_run(dict(results=[rid], formats=('ref', 'rrf'), folder=str(tmp_path / 'saved')))
        a = [p for p in shown if p.endswith(prereduce.PROVENANCE_ENDING)]
        b = [p for p in saved if p.endswith(prereduce.PROVENANCE_ENDING)]
        assert len(a) == 1 and len(b) == 1
        rec = export.Record.from_workbook(workbook.Workbook(m.workbook_path()), rid)
        base = os.path.join(str(tmp_path / 'saved'), export.base_for(nx_copy, rec))
        assert b[0] == base + prereduce.PROVENANCE_ENDING
        with open(a[0], encoding='utf-8') as f:
            on_show = json.load(f)
        with open(b[0], encoding='utf-8') as f:
            got = json.load(f)
        assert got['files'] == [os.path.basename(p) for p in saved if p != b[0]] and got['rows'] and got['derivation']
        assert {k: v for k, v in got.items() if k != 'files'} == {k: v for k, v in on_show.items() if k != 'files'}
        # a result saved before results kept their provenance: no sidecar, and Messages says so
        wb = workbook.Workbook(m.workbook_path())
        old = wb.add_result('reflectivity', m.scans, data=wb.data(rid), columns=['Qz', 'R', 'dR'], label='R')
        wb.save()
        said = len(w.panes.messages)
        paths = w.export_run(dict(results=[old], formats=('ref',), folder=str(tmp_path / 'old')))
        assert paths and not any(p.endswith(prereduce.PROVENANCE_ENDING) for p in paths)
        text = [x for _t, x, _w in w.panes.messages[said:]]
        assert any(x.startswith('Export: %s: exported' % old) and 'No provenance: saved before results kept' in x
                   for x in text), text
    finally:
        w.close()
    assert recorder.exceptions == []


@needs_nx
def test_file_export_writes_the_provenance_beside_the_files_as_they_were(qapp, recorder, tmp_path, prefs, nx_copy):
    from test_expgui_export import _reduced
    w, m = _reduced(qapp, tmp_path, nx_copy)
    try:
        folder = str(tmp_path / 'exported')
        paths = w.export_run(dict(on_show=[('reflectivity', 'reduce')], folder=folder))
        side = [p for p in paths if p.endswith(prereduce.PROVENANCE_ENDING)]
        data = [p for p in paths if p not in side]
        assert len(side) == 1 and data and sorted(os.listdir(folder)) == sorted(os.path.basename(p) for p in paths)
        stem = side[0][:-len(prereduce.PROVENANCE_ENDING)]
        with open(side[0], encoding='utf-8') as f:
            saved = json.load(f)
        prov = m.result.provenance
        assert saved['files'] == [os.path.basename(p) for p in data]
        assert saved['reduction'] == 'Experiment.reflectivity' and saved['describe'] == prov.describe()
        assert saved['rows'] == [r.to_dict() for r in prov.rows] and prov.rows
        assert any(os.path.basename(side[0]) in x and not warn for _t, x, warn in w.panes.messages)
        # the files: byte for byte what the page writes by itself (the result's own save), which writes no sidecar
        own = tmp_path / 'own'
        os.makedirs(str(own))
        mine = m.export(str(own / os.path.basename(stem)))
        assert sorted(os.path.basename(p) for p in mine) == sorted(os.path.basename(p) for p in data)
        assert not any(n.endswith(prereduce.PROVENANCE_ENDING) for n in os.listdir(str(own)))
        for p in data:
            with open(p, 'rb') as a, open(str(own / os.path.basename(p)), 'rb') as b:
                assert a.read() == b.read(), p
    finally:
        w.close()
    assert recorder.exceptions == []


def test_each_page_names_the_result_it_writes(qapp):
    """The layout's pages whose result holds its core result inside say which one's provenance goes beside the
    files: the EXAFS curve's or XFNTR's, the GID map's, the Dynamics run's, the GIOXS profiles', the GISAXS map's,
    the curves' joined; and the other Dynamics pages (#961 row 8) their track's or their burn test's."""
    from expgui import align, base, fluo, gisaxs, gixos, refl
    from expgui import gid as gidpage
    ns = types.SimpleNamespace

    def page(result, scans=()):
        return ns(model=ns(result=result, scans=list(scans)), result=result)
    assert fluo.ReducePage.export_provenance(page(ns(mode='xfntr', flu=ns(provenance='x'), exafs=None))) == 'x'
    assert fluo.ReducePage.export_provenance(page(ns(mode='exafs', flu=None, exafs=ns(provenance='e')))) == 'e'
    assert fluo.ReducePage.export_provenance(page(None)) is None
    assert gidpage.ReducePage.export_provenance(page(ns(gid=ns(provenance='g')))) == 'g'
    assert gidpage.DynamicsPage.export_provenance(page(ns(run=ns(provenance='d')))) == 'd'
    assert gixos.ReducePage.export_provenance(page(ns(gioxs=ns(provenance='p')))) == 'p'
    assert gisaxs.ReducePage.export_provenance(page(ns(map=ns(provenance='q')))) == 'q'
    assert base.ExportsOnShow.export_provenance(page(ns(provenance='r'))) == 'r'
    # #961 row 8: the Dynamics pages' runs, a track's or a burn test's
    assert gixos.DynamicsPage.export_provenance(page(ns(track=ns(provenance='t')))) == 't'
    assert gisaxs.DynamicsPage.export_provenance(page(ns(track=ns(provenance='u')))) == 'u'
    assert fluo.DynamicsPage.export_provenance(page(ns(provenance='b'))) == 'b'
    assert refl.DynamicsPage.export_provenance(ns(model=ns(burn=ns(provenance='c')))) == 'c'
    # #961 row 6: each model keeps with a save what its page writes beside the result on show
    one = Provenance(P(), 'columns', (Factors.of(1, 0, 10.0),), 'Experiment.curve', 'Monc')
    curves = ns(curves={1: ns(provenance=one)})
    for model, reduce_page, result, scans in [
            (fluo.FluoModel, fluo.ReducePage, ns(mode='xfntr', flu=ns(provenance='x'), exafs=None), ()),
            (fluo.FluoModel, fluo.ReducePage, ns(mode='exafs', flu=None, exafs=ns(provenance='e')), ()),
            (fluo.FluoModel, fluo.ReducePage, None, ()),
            (gidpage.GIDModel, gidpage.ReducePage, ns(gid=ns(provenance='g')), ()),
            (gixos.GIXOSModel, gixos.ReducePage, ns(gioxs=ns(provenance='p')), ()),
            (gisaxs.GISAXSModel, gisaxs.ReducePage, ns(map=ns(provenance='q')), ()),
            (align.AlignModel, align.ReducePage, curves, [1]),
            (refl.ReflModel, refl.ReducePage, ns(provenance='r'), ())]:
        kept = model.result_provenance(ns(result=result, scans=list(scans)))
        assert kept == reduce_page.export_provenance(page(result, scans)), model.__name__
    one = Provenance(P(), 'columns', (Factors.of(1, 0, 10.0),), 'Experiment.curve', 'Monc')
    two = Provenance(P(), 'columns', (Factors.of(2, 0, 20.0),), 'Experiment.curve', 'Monc')
    joined = align.ReducePage.export_provenance(page(ns(curves={1: ns(provenance=one), 2: ns(provenance=two)}),
                                                     [2, 1]))
    assert [r.scan for r in joined.rows] == [2, 1] and joined.reduction == 'Experiment.curve'
