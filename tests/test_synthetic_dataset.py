"""tests/tools/synthetic_dataset.py (2026-11-23): a synthetic data set with
known truth written to a folder for the reader to open (the Tools menu's
"Open a synthetic data set"). Each kind is read back by the scripting API,
as the window would read it."""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import synthetic_dataset  # noqa: E402


@pytest.mark.parametrize('kind', ['xrr', 'xfntr', 'burn', 'mca', 'gid', 'beamtime'])
def test_each_kind_is_read_back(tmp_path, kind, capsys):
    out = str(tmp_path / kind)
    extra = {'xrr': ['--counts', '0.1', '--fault', 'slits', '--truth', 'water'],
             'mca': ['--beam', '12', '--spectra', '3'],
             'gid': ['--levels', '2', '--points', '9', '--scans-per-level', '2'],
             'beamtime': ['--size', 'small']}.get(kind, [])
    assert synthetic_dataset.main(['--out', out, '--kind', kind] + extra) == 0
    last = capsys.readouterr().out.strip().splitlines()[-1]
    assert last.startswith('SPEC ')
    spec = last[5:]
    assert os.path.dirname(spec) == out
    with open(os.path.join(out, 'truth.json'), encoding='utf-8') as f:
        info = json.load(f)
    from lss_core.experiment import Experiment
    e = Experiment(spec)
    assert sorted(e.scans) == info['scans']
    if kind == 'xrr':
        assert (info['truth'], info['fault'], info['counts']) == ('water', 'slits', 0.1)
        assert len(info['true_join_factors']) == 3
        r = e.reflectivity(sorted(e.scans))
        assert len(r.per_scan) == 4
        assert os.path.exists(os.path.join(out, 'truth.csv'))
    if kind == 'xfntr':
        assert len(e.scans) == 18
    if kind == 'gid':                    # two levels of two scans, read back as GID frames and patched
        assert len(e.scans) == 4 and len(info['levels']) == 2 and info['true_factors']['1'] == 1.0
        assert info['true_factors']['3'] == pytest.approx(0.85)
        res = e.gid(sorted(e.scans))
        assert len(res.levels) == 2 and res.data.size > 1000
    if kind == 'beamtime':               # the printed SPEC file is the first reflectivity one; the others are beside it
        assert os.path.basename(spec) == 'xrr_water' and info['size'] == 'small' and len(info['datasets']) == 12
        for d in info['datasets']:
            assert os.path.isfile(os.path.join(out, d['spec']))
        assert os.path.isfile(os.path.join(out, 'beamtime.json')) and len(e.scans) == 2
        assert len(e.reflectivity(sorted(e.scans)).per_scan) == 2
    if kind == 'mca':                    # study B's hard case at 12 keV: the box holds the line and a little scatter
        assert (len(e.scans), info['beam_keV'], info['element']) == (3, 12.0, 'Zn')
        lo, hi = info['box_keV']
        rows = e.fluorescence(sorted(e.scans), window=(lo, hi)).rows
        assert len(rows) == 3
        mean = sum(r[3] for r in rows) / 3 * 1e6          # counts (monitor 1e6, live = real)
        assert mean == pytest.approx(info['expected_counts_in_box'], rel=0.1)
        assert 0.6 < info['true_line_counts_in_box'] / info['expected_counts_in_box'] < 0.8


def test_the_fault_changes_only_the_monitor(tmp_path):
    """--fault slits: Monc registers 70 % of the slit change at scans 3-4;
    the detector counts are drawn the same (same seed)."""
    from lss_core.experiment import Experiment
    a = synthetic_dataset.xrr_dataset(str(tmp_path / 'a'), seed=2)[0]
    b = synthetic_dataset.xrr_dataset(str(tmp_path / 'b'), fault='slits', seed=2)[0]
    ea, eb = Experiment(a), Experiment(b)
    ma = ea.scans[3].columns['Monc']
    mb = eb.scans[3].columns['Monc']
    assert mb.mean() / ma.mean() == pytest.approx(0.7, rel=0.01)
    assert (ea.scans[1].columns['Monc'] == eb.scans[1].columns['Monc']).all()
