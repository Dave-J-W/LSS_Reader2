"""synthetic.beamtime (#398): a whole synthetic beamtime in one folder, sized, with a manifest of the calls that
reduce each data set. The small size is the quick suite's: written once per worker (about 6 s) and used by most
tests here; every manifest call runs on a fresh ``Experiment`` and its result is checked against the truth the
generator wrote beside it, where the reduction can say (the reflectivity curves, the height, the burn's rate, the
fluorescence counts).

Skipped here for speed, and covered by ``tests/test_bench_beamtime.py`` (marker ``bench``): the medium and large
sizes. Their table is checked, not their files.
"""
import hashlib
import json
import math
import os
import re

import numpy as np
import pytest

from lss_core.experiment import Experiment
from synthetic import beamtime as bt


def _hash_dataset(m, d):
    """One hash of every file of data set ``d``: its SPEC file, truth files, frames and spectra files (names and bytes)."""
    h = hashlib.sha256()
    files = [d.spec] + list(d.truth)
    for sub in ('pilatus', 'pilatus1m', 'vortex'):
        folder = os.path.join(m.root, sub)
        if os.path.isdir(folder):
            files += ['%s/%s' % (sub, n) for n in sorted(os.listdir(folder)) if n.startswith(d.name + '_')]
    for rel in files:
        h.update(rel.encode())
        with open(os.path.join(m.root, rel), 'rb') as f:
            h.update(f.read())
    return h.hexdigest()


@pytest.fixture(scope='module')
def small(tmp_path_factory):
    root = tmp_path_factory.mktemp('beamtime')
    return bt.make_beamtime(str(root), 'small', seed=0)


def test_the_small_beamtime_is_as_the_table_says(small):
    m = small
    assert m.size == 'small' and m.seed == 0 and m.version == bt.VERSION and m.complete
    assert [d.name for d in m.datasets] == ['xrr_water', 'xrr_dppc', 'xrr_film', 'gid', 'xfntr', 'mca', 'burn_xrr',
                                            'burn_gid', 'sh', 'dynamics', 'p1m', 'escan']
    assert sorted(set(d.kind for d in m.datasets)) == sorted(bt.KINDS)
    assert m.table == json.loads(json.dumps(bt.asdict(bt.SIZES['small'])))
    assert 150 < m.frames < 300 and 30 < m.spectra < 80 and 2e6 < m.bytes < 40e6     # a few tens of MB at most
    assert m.seconds < 40                                                              # measured about 6 s
    assert m.check() == []
    # the table sizes order as their names say
    f = lambda s: (s.gid_levels * s.gid_scans * s.gid_points + s.burn_xrr_frames + s.burn_gid_frames + s.sh_scans * s.sh_points)
    assert f(bt.SIZES['small']) < f(bt.SIZES['medium']) < f(bt.SIZES['large'])
    assert bt.SIZES['large'].gid_levels <= 19 and bt.SIZES['large'].mca_spectra >= 400
    with pytest.raises(ValueError):
        bt.resolve('huge')


def test_every_call_runs_on_a_fresh_experiment_and_returns_something(small):
    m = small
    for d in m.datasets:
        exp = Experiment(m.spec_path(d))
        assert sorted(exp.scans) == sorted(d.scans) or set(d.scans) <= set(exp.scans), d.name
        res = m.run(d, exp)
        assert res is not None, d.name
        if d.kind in ('xrr', 'pilatus1m'):
            res = res if isinstance(res, list) else [res]
            assert all(len(r.per_scan) >= 1 and r.ref.shape[0] >= 3 for r in res), d.name
        elif d.kind == 'gid':
            assert res.data.size > 1000 and np.isfinite(res.data).sum() > 1000 and len(res.levels) == 2
        elif d.kind in ('xfntr', 'mca'):
            assert len(res.rows) == len(d.scans), d.name
        elif d.kind in ('burn_xrr', 'burn_gid'):
            assert len(res.t) == d.frames and 'intensity' in res.values
        elif d.kind == 'sh':
            assert res.height_mm and res.source == 'height scans'
        elif d.kind == 'dynamics':
            assert len(res.tracks) >= 1 and len(res.frames) > 5
        elif d.kind == 'escan':
            assert res.rows.shape == (d.info.get('points', 12), 5) or res.rows.shape[0] == 12


def test_the_reductions_find_the_truth(small):
    m = small
    root = m.root
    for name in ('xrr_water', 'xrr_dppc', 'xrr_film'):          # the stitched curve is the true R(Qz)
        r = m.run(name)
        tr = np.loadtxt(os.path.join(root, 'truth', name + '.csv'), delimiter=',')
        ratio = r.ref[:, 1] / np.interp(r.ref[:, 0], tr[:, 0], tr[:, 1])
        assert np.median(ratio) == pytest.approx(1.0, abs=0.03), name           # measured 1.000, 0.996 (water, film)
        assert np.all(np.abs(ratio - 1) < 0.25), name
        t = json.load(open(os.path.join(root, 'truth', name + '.json')))
        assert len(t['true_join_factors']) == len(t['scans']) - 1
    for name in ('burn_xrr', 'burn_gid'):                       # the exponential fit's rate is 1/tau
        res = m.run(name)
        k = -res.trends['intensity'].fits['exponential'].params[1]
        tau = json.load(open(os.path.join(root, 'truth', name + '.json')))['tau_s']
        assert k == pytest.approx(1 / tau, rel=0.15), name                       # measured 0.99 of it (reflectivity)
    h = m.run('sh')                                              # sqrt(2 pi) sigma, invariant I42
    want = json.load(open(os.path.join(root, 'truth', 'sh.json')))['height_mm']
    assert h.height_mm == pytest.approx(np.mean(want), rel=0.15)
    for name in ('xfntr', 'mca'):                                # the window sums follow the true line counts
        rows = m.run(name).rows
        tr = np.loadtxt(os.path.join(root, 'truth', name + '.csv'), delimiter=',')
        assert np.corrcoef([r[3] for r in rows], tr[:, 1])[0, 1] > 0.98, name
    assert np.all(np.diff(np.loadtxt(os.path.join(root, 'truth', 'mca.csv'), delimiter=',')[:, 1]) < 0)   # a decaying line
    e = m.run('escan')                                           # mu(E) has the step at 6.3 keV
    mu = e.rows[:, 3]
    assert mu[e.rows[:, 0] > 6400].mean() > 1.4 * mu[e.rows[:, 0] < 6200].mean()


def test_the_manifest_files_are_whole_and_say_what_is_on_disk(small):
    m = small
    again = bt.Manifest.load(m.root)
    assert again.to_json() == m.to_json() and again.root == m.root
    on_disk = json.load(open(os.path.join(m.root, 'beamtime.json')))
    assert 'root' not in on_disk and all(not os.path.isabs(d['spec']) for d in on_disk['datasets'])
    for d in m.datasets:
        assert os.path.isfile(os.path.join(m.root, d.spec)) and d.spec == d.name
        assert d.truth and all(os.path.isfile(os.path.join(m.root, t)) for t in d.truth)
        for t in d.truth:
            if t.endswith('.json'):
                json.load(open(os.path.join(m.root, t)))
        # the sizes are what is there, counted independently
        n_tif = sum(len(re.findall(r'^%s_SCAN-\d+_\d+\.tif$' % d.name, n, re.M)) for sub in ('pilatus', 'pilatus1m')
                    for n in ['\n'.join(os.listdir(os.path.join(m.root, sub)))] if os.path.isdir(os.path.join(m.root, sub)))
        assert n_tif == d.frames, d.name
        exp = Experiment(m.spec_path(d))
        if d.kind in ('xrr', 'gid', 'burn_xrr', 'burn_gid', 'sh', 'pilatus1m'):        # one frame per point
            pts = sum(len(next(v for v in exp.scans[n].columns.values())) for n in d.scans)
            assert d.frames == pts, d.name
        if d.kind in ('xfntr', 'mca'):
            assert d.spectra == len(d.scans)
        if d.kind == 'escan':
            assert d.spectra == sum(len(exp.scans[n].columns['en']) for n in d.scans)
    # the SPEC files share one pilatus/ (and vortex/, pilatus1m/), every file named by its SPEC file
    names = [d.name for d in m.datasets]
    for sub, ext in (('pilatus', r'\.tif'), ('vortex', r'_\d+_mca'), ('pilatus1m', r'\.tif')):
        for f in os.listdir(os.path.join(m.root, sub)):
            assert any(f.startswith(n + '_') for n in names) and re.search(ext + '$', f), (sub, f)
    assert os.path.isdir(os.path.join(m.root, 'pilatus')) and len(os.listdir(os.path.join(m.root, 'pilatus1m'))) == 3
    assert m.get('p1m').frames == 3 and m.get('xrr_film').info['sample'] == 'film'
    with pytest.raises(KeyError):
        m.get('nothing')


def test_the_same_seed_gives_identical_files_and_another_seed_does_not(small, tmp_path):
    # every kind but the two slowest to write (dynamics, mca) a second time, from the same seed: byte for byte
    kinds = [k for k in bt.KINDS if k not in ('dynamics', 'mca')]
    again = bt.make_beamtime(str(tmp_path / 'again'), 'small', seed=0, kinds=kinds)
    assert [d.name for d in again.datasets] == [d.name for d in small.datasets if d.kind in kinds]
    for d in again.datasets:
        assert _hash_dataset(again, d) == _hash_dataset(small, small.get(d.name)), d.name
        assert (d.frames, d.spectra, d.bytes, d.call, d.scans) == tuple(
            getattr(small.get(d.name), k) for k in ('frames', 'spectra', 'bytes', 'call', 'scans')), d.name
    other = bt.make_beamtime(str(tmp_path / 'other'), 'small', seed=1, kinds=['xrr', 'xfntr', 'sh', 'burn_gid'])
    assert [d.name for d in other.datasets] == ['xrr_water', 'xrr_dppc', 'xrr_film', 'xfntr', 'burn_gid', 'sh']
    for d in other.datasets:
        assert _hash_dataset(other, d) != _hash_dataset(small, small.get(d.name)), d.name
    f1 = np.loadtxt(os.path.join(small.root, 'truth', 'xfntr.csv'), delimiter=',')
    f2 = np.loadtxt(os.path.join(other.root, 'truth', 'xfntr.csv'), delimiter=',')
    assert np.allclose(f1, f2)                                    # the truth does not depend on the seed ...
    r1 = np.array([r[3] for r in small.run('xfntr').rows])
    r2 = np.array([r[3] for r in other.run('xfntr').rows])
    assert not np.allclose(r1, r2) and np.corrcoef(r1, r2)[0, 1] > 0.99      # ... the counts do


def test_it_writes_only_under_its_root(tmp_path, monkeypatch):
    cwd = tmp_path / 'cwd'
    cwd.mkdir()
    (tmp_path / 'sentinel.txt').write_text('x')
    monkeypatch.chdir(cwd)
    bt.make_beamtime(str(tmp_path / 'root'), 'small', seed=2, kinds=['xrr', 'gid', 'escan', 'burn_xrr'])
    assert sorted(os.listdir(tmp_path)) == ['cwd', 'root', 'sentinel.txt'] and os.listdir(cwd) == []
    assert sorted(os.listdir(tmp_path / 'root')) == ['beamtime.json', 'burn_xrr', 'escan', 'gid', 'pilatus', 'truth',
                                                     'vortex', 'xrr_dppc', 'xrr_film', 'xrr_water']
    with pytest.raises(ValueError):
        bt.make_beamtime(str(tmp_path / 'bad'), kinds=['nonsense'])


def test_a_custom_size_and_a_subset_of_kinds(tmp_path):
    sz = bt.Size('mini', xrr_samples=('water',), gid_levels=1, gid_points=5, xfntr_points=4, mca_spectra=3,
                 burn_xrr_frames=4, burn_gid_frames=4, sh_scans=1, sh_points=6, escan_points=5)
    m = bt.make_beamtime(str(tmp_path), sz, seed=3, kinds=['xrr', 'gid', 'xfntr', 'mca', 'escan', 'sh', 'burn_xrr'])
    assert m.size == 'mini' and [d.name for d in m.datasets] == ['xrr_water', 'gid', 'xfntr', 'mca', 'burn_xrr', 'sh', 'escan']
    assert m.get('gid').frames == 5 and m.get('mca').spectra == 3 and m.get('burn_xrr').frames == 4
    assert m.get('sh').frames == 6 and m.get('escan').spectra == 5
    assert m.run('sh').height_mm


def test_cached_builds_once_reuses_and_rebuilds_what_is_broken(tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_SYNTHETIC_CACHE', str(tmp_path))
    sz = bt.Size('tiny', xrr_samples=('water',), gid_levels=1, gid_points=4, xfntr_points=3, mca_spectra=2,
                 burn_xrr_frames=3, sh_scans=1, sh_points=4, escan_points=4)
    kinds = ['xrr', 'gid', 'xfntr', 'escan']
    calls = []
    real = bt.make_beamtime

    def counting(*a, **k):
        calls.append(a)
        return real(*a, **k)
    monkeypatch.setattr(bt, 'make_beamtime', counting)
    m = bt.cached(sz, seed=5, kinds=kinds)
    assert len(calls) == 1 and m.root == bt.cache_path(sz, 5) and m.root.startswith(str(tmp_path))
    assert '-v%d-tiny-s5' % bt.VERSION in m.root and m.check() == []
    assert os.listdir(tmp_path) == [os.path.basename(m.root)]                      # no private build folder left behind
    stamp = os.path.getmtime(m.spec_path('gid'))
    again = bt.cached(sz, seed=5, kinds=kinds)                                      # reused: nothing rebuilt
    assert len(calls) == 1 and os.path.getmtime(again.spec_path('gid')) == stamp and again.to_json() == m.to_json()
    # a missing frame: rebuilt
    victim = os.path.join(m.root, 'pilatus', sorted(os.listdir(os.path.join(m.root, 'pilatus')))[0])
    os.remove(victim)
    assert bt.cached(sz, seed=5, kinds=kinds).check() == [] and len(calls) == 2 and os.path.exists(victim)
    # no manifest (a build that died): rebuilt
    os.remove(os.path.join(m.root, 'beamtime.json'))
    assert bt.cached(sz, seed=5, kinds=kinds).check() == [] and len(calls) == 3
    # a changed file: rebuilt
    with open(m.spec_path('xfntr'), 'a') as f:
        f.write('# edited\n')
    assert bt.cached(sz, seed=5, kinds=kinds).check() == [] and len(calls) == 4
    # a manifest marked incomplete: rebuilt
    mm = bt.Manifest.load(m.root)
    mm.complete = False
    mm.save()
    assert bt.cached(sz, seed=5, kinds=kinds).complete and len(calls) == 5
    # other kinds, or another seed: another build
    bt.cached(sz, seed=5, kinds=['xrr'])
    assert len(calls) == 6
    other = bt.cached(sz, seed=6, kinds=['xrr'])
    assert len(calls) == 7 and other.root != m.root
    # the default folder is in the system's temp folder when the variable is not set
    monkeypatch.delenv('LSS_SYNTHETIC_CACHE')
    import tempfile
    assert bt.cache_root() == os.path.join(tempfile.gettempdir(), 'lss_synthetic_cache')


def test_compressed_frames_read_the_same_as_uncompressed_ones(tmp_path):
    """Compression (the small size's default) changes the files, not a pixel."""
    kinds = ['xrr', 'burn_gid', 'sh']
    kw = dict(xrr_samples=('water',), burn_gid_frames=3, sh_scans=1, sh_points=4)
    a = bt.make_beamtime(str(tmp_path / 'z'), bt.Size('z', compress=True, **kw), seed=4, kinds=kinds)
    b = bt.make_beamtime(str(tmp_path / 'n'), bt.Size('n', compress=False, **kw), seed=4, kinds=kinds)
    from lss_core.images import read_pilatus
    for d in a.datasets:
        pa = sorted(os.listdir(os.path.join(a.root, 'pilatus')))
        pb = sorted(os.listdir(os.path.join(b.root, 'pilatus')))
        assert pa == pb
    for f in sorted(os.listdir(os.path.join(a.root, 'pilatus')))[::5]:
        x = read_pilatus(os.path.join(a.root, 'pilatus', f), cache=False)
        y = read_pilatus(os.path.join(b.root, 'pilatus', f), cache=False)
        assert np.array_equal(x, y), f
    assert a.bytes < 0.6 * b.bytes
