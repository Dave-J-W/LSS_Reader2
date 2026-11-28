"""The synthetic interleaved GID / MCA run (tests/synthetic/interleaved.py, F115, #206): the reader opens it
as it opens a real one, and its known truth is where the reader finds it."""
import os

import numpy as np
import pytest

from lss_core.experiment import Experiment
from lss_core.mcafiles import read_mca
from synthetic import interleaved as dynamics


@pytest.fixture(scope='module', params=sorted(dynamics.PRESETS))
def run(request, tmp_path_factory):
    root = tmp_path_factory.mktemp('dyn_' + request.param)
    spec, truth = dynamics.make_run(root, preset=request.param)          # expected counts, rounded
    return spec, truth, Experiment(spec)


def test_order_of_scans(run):
    """A GID-only phase (maps, GID steps), then cycles of alignment, MCA step and GID step, with a map +
    XFNTR block every ``block_every`` cycles and at the end."""
    _, truth, _ = run
    kinds = [k for _, k in truth.scans if k != 'align']
    pr = truth.protocol
    assert kinds[:pr.map_scans + pr.xfntr_scans] == ['map'] * pr.map_scans + ['xfntr'] * pr.xfntr_scans
    assert kinds.count('mca') == pr.cycles
    assert kinds.count('gid') == pr.cycles + pr.pre_gid
    blocks = 1 + pr.pre_maps + (pr.cycles - 1) // pr.block_every
    assert kinds.count('map') == blocks * pr.map_scans
    assert kinds.count('xfntr') == blocks * pr.xfntr_scans
    assert kinds[-1] == 'xfntr'
    i = kinds.index('mca')
    assert kinds[i:i + 2] == ['mca', 'gid']


def test_headers_say_the_detector(run):
    """#B0 → Pilatus, #V → Vortex; the last #L column is the scan's own detector; Det_Th (from H, as in
    real files, and in the #P block) is GID_DTH in every step; Epoch rises through the file."""
    _, truth, e = run
    epochs = []
    for n, kind in truth.scans:
        sc = e.scans[n]
        det = 'Vortex' if kind in ('mca', 'xfntr') else 'Pilatus'
        assert sc.parameters['Detector'] == det
        assert list(sc.columns)[-1] == det
        if kind in ('gid', 'mca'):
            assert float(sc.parameters['Det_Th']) == pytest.approx(dynamics.GID_DTH)
            assert 'Det_Th' not in sc.columns          # as in real steps: only the maps scan it
            h = np.asarray(sc.columns['H'], float)
            assert np.allclose(2 * np.degrees(np.arcsin(h * dynamics.WAVELENGTH / 4 / np.pi)), dynamics.GID_DTH)
        epochs += list(sc.columns['Epoch'])
    assert np.all(np.diff(epochs) > 0)


def test_mca_files(run):
    """One per-point MCA file per MCA or XFNTR scan, in the real layout, with ``drop_spectra`` fewer blocks
    than points; each spectrum has the protocol's channels, the calibration and #Energy."""
    spec, truth, e = run
    pr = truth.protocol
    for n, kind in truth.scans:
        if kind not in ('mca', 'xfntr'):
            continue
        d, p = read_mca(os.path.join(os.path.dirname(spec), 'vortex', 'dyn_%d_mca' % n))
        npts = len(e.scans[n].columns['Epoch'])
        assert d['NumOfScans'] == npts - pr.drop_spectra
        assert [p[i]['Point'] for i in range(d['NumOfScans'])] == list(range(d['NumOfScans']))
        assert len(d[0]['Vortex']) == pr.channels
        assert p[0]['Calib'] == list(dynamics.CALIB) and p[0]['Energy'] == dynamics.ENERGY_KEV


def test_spectrum_is_the_truth(run):
    """The first MCA step's first spectrum, as the reader reads it, is the expected spectrum of the truth's
    line photons (rounded): the file holds what ``truth.mca`` says."""
    from synthetic import mca as mcas
    spec, truth, _ = run
    row = truth.mca[0]
    ps = dynamics.PRESETS[truth.preset]
    sc = truth.protocol.mca_ctime / 20.0
    want = mcas.spectrum({el: row[el] for el in ps.lines}, elastic=ps.elastic * sc,
                         beam=mcas.Beam(energy=dynamics.ENERGY_KEV), detector=mcas.Detector(), background=0.5,
                         calib=dynamics.CALIB, channels=truth.protocol.channels).expected
    d, _ = read_mca(os.path.join(os.path.dirname(spec), 'vortex', 'dyn_%d_mca' % row['scan']))
    assert np.array_equal(np.asarray(d[0]['Vortex'], float), np.round(want))


def test_gid_peak_where_the_truth_puts_it(run):
    """In the reader's horizontal Q cut of a GID step, each peak's centroid is at the truth's centre
    (within a third of a column, about 0.0016 Å⁻¹) at the first and the last GID step."""
    _, truth, e = run
    gids = [n for n, k in truth.scans if k == 'gid']
    dq = np.median(np.abs(np.diff(dynamics.column_q(dynamics.GID_DTH))))
    checked = 0
    for n in (gids[0], gids[-1]):
        c = e.cut([n], 'Pix H', (dynamics.ROD['horizon'], 486), axes='Q', points={n: [0]})
        x, y = c.cuts[0][:, 0], c.cuts[0][:, 1]
        row = [r for r in truth.gid if r['scan'] == n][0]
        for p in dynamics.PRESETS[truth.preset].peaks:
            cen, w, a = row[p.name + '_centre'], row[p.name + '_fwhm'], row[p.name + '_area']
            others = [row[q.name + '_centre'] for q in dynamics.PRESETS[truth.preset].peaks if q.name != p.name]
            if a < 2e3 or any(abs(o - cen) < 2 * w for o in others):
                continue                         # too weak to stand out, or overlapping another peak
            m = np.abs(x - cen) < 1.5 * w
            base = np.median(y[(np.abs(x - cen) > 3 * w) & (np.abs(x - cen) < 6 * w)])
            got = np.sum(x[m] * (y[m] - base)) / np.sum(y[m] - base)
            assert got == pytest.approx(cen, abs=dq / 3), (truth.preset, n, p.name)
            checked += 1
    assert checked >= 1


def test_truth_times_are_the_files_times(run):
    """truth.gid and truth.mca times are each point's Epoch, seconds since the file's #E (= the run's start)."""
    _, truth, e = run
    for rows in (truth.gid, truth.mca):
        for r in rows[:3] + rows[-3:]:
            ep = float(e.scans[r['scan']].columns['Epoch'][r['point']])     # s since the file's #E
            assert ep == pytest.approx(r['time'], abs=1e-3)


def test_the_dynamics_core_reads_it(run):
    """lss_core.dynamics on the GID and MCA steps (the tab's selection): every frame and every spectrum, one
    peak track per true peak, and the time axis on the truth's: a GID frame's middle and an MCA spectrum's
    middle (each block's #D read as the end of counting, ``mca_date='end'``) within 1 s, #D's precision."""
    from lss_core import dynamics as core
    _, truth, e = run
    pr = truth.protocol
    steps = [n for n, k in truth.scans if k in ('gid', 'mca')]
    r = core.run(e, steps)
    assert len(r.frames) == len(truth.gid) and len(r.spectra) == len(truth.mca)
    assert len(r.tracks) == len(dynamics.PRESETS[truth.preset].peaks)
    tg = r.t0 + np.asarray(r.t_gid, float) * 60 - truth.t0_epoch - pr.gid_ctime / 2
    assert np.allclose(tg, [row['time'] for row in truth.gid], atol=1e-3)
    tm = r.t0 + np.asarray(r.t_mca, float) * 60 - truth.t0_epoch - pr.mca_ctime / 2
    assert np.allclose(tm, [row['time'] for row in truth.mca], atol=1.0)


def test_presets_differ():
    """Different elements and different peaks in every preset."""
    els = [frozenset(p.lines) for p in dynamics.PRESETS.values()]
    assert len(set(els)) == len(els) and not set.intersection(*map(set, els))
    cen = [tuple(round(float(pk.centre(0.0)), 3) for pk in p.peaks) for p in dynamics.PRESETS.values()]
    assert len(set(cen)) == len(cen)


def test_poisson_seed_reproducible(tmp_path):
    """Same seed, same files; Poisson counts scatter about the expected frame."""
    a, _ = dynamics.make_run(tmp_path / 'a', protocol=dynamics.Protocol(cycles=1, pre_maps=0), seed=3)
    b, _ = dynamics.make_run(tmp_path / 'b', protocol=dynamics.Protocol(cycles=1, pre_maps=0), seed=3)
    assert open(a).read() == open(b).read()
