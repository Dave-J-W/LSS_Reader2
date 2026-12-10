"""lss_core.mcaelements (#570 task 1): a seven-element MCA scan kept apart, on files from
``synthetic.mca_elements`` (synthetic, written under tmp_path). The sum must be ``combine_channels``' to the bit.
Points and elements given to the writer as ``missing``, ``dead`` and ``dct_blocks`` are (point 0-based, element
number 1-based)."""
import subprocess
import sys

import numpy as np
import pytest

from synthetic import mca_elements as me
from lss_core import mcaelements as E
from lss_core.fitcore.fluorescence import combine_channels
from lss_core.mcafiles import read_mca

SHARE = [1.0, 0.9, 1.1, 1.3, 0.8, 1.0, 0.7]
DTF = [1.0, 1.004, 1.012, 1.026, 1.0, 1.001, 1.02]


def _file(tmp_path, name='a_1_mca', **kw):
    kw.setdefault('share', SHARE)
    kw.setdefault('dt_factors', DTF)
    kw.setdefault('calib_offsets', [0, 0, 0.001, 0, 0, 0, 0])
    p = str(tmp_path / name)
    truth = me.write_mca_elements(p, **kw)
    return p, truth


def _combined(path, channels):
    """What the window gets: combine_channels on the parser's blocks, as mainwindow.updateMcaImageList calls it."""
    data, par = read_mca(path)
    spectra = combine_channels([(data[j], par[j]) for j in range(data['NumOfScans'])], channels)
    return np.asarray([d['Vortex'] for d, _ in spectra])


@pytest.mark.parametrize('subset', [None, [1], [1, 2, 3], [7, 5]])
@pytest.mark.parametrize('missing', [(), ((1, 3),)])
def test_sum_is_combine_channels_to_the_bit(tmp_path, subset, missing):
    p, _ = _file(tmp_path, missing=missing)
    es = E.read(p)
    want = _combined(p, subset)
    got = es.sum(subset)
    keep = np.any(es.present[:, [es.elements.index(k) for k in (subset or es.elements)]], axis=1)
    assert got.dtype == want.dtype
    assert np.array_equal(got[keep], want)


def test_sum_of_a_point_with_no_chosen_element_is_nan(tmp_path):
    p, _ = _file(tmp_path, missing=((1, 3),))
    got = E.read(p).sum([3])
    assert np.isnan(got[1]).all() and not np.isnan(got[0]).any()
    assert len(_combined(p, [3])) == 2          # combine_channels drops that point


def test_fields(tmp_path):
    p, t = _file(tmp_path)
    es = E.read(p)
    P, K, C = t['npts'], 7, t['nbins']
    assert es.elements == (1, 2, 3, 4, 5, 6, 7)
    assert es.counts.shape == (P, K, C) and es.present.shape == (P, K) and es.present.all()
    assert es.calib.shape == (P, K, 3) and es.ctime.shape == (P, K)
    assert es.good_events_cps.shape == es.all_events_cps.shape == es.dt_factor.shape == es.dtc.shape == (P, K)
    assert np.isnan(es.all_events_cps).all()                      # the file wrote 0 = not recorded
    assert np.array_equal(es.good_events_cps, t['good'])
    assert np.allclose(es.dt_factor, np.tile(DTF, (P, 1)))
    assert (es.dtc == 'Enable').all()
    assert np.allclose(es.calib[:, 2, 0], 0.001) and np.allclose(es.calib[:, 0, 0], 0)
    assert np.allclose(es.calib[:, :, 1], 0.01)
    assert np.allclose(es.ctime, 1.0)
    assert np.allclose(es.monc, t['monc']) and np.allclose(es.monp, t['monp']) and not np.allclose(es.monc, es.monp)
    assert np.allclose(es.q, t['q']) and np.allclose(es.energy, 10.0)
    assert list(es.mca_point) == list(range(P)) and list(es.frame) == [i + 1 for i in range(P)]
    assert es.counts.dtype == np.float64
    assert es.calib_differs().tolist() == [False, False, True, False, False, False, False]


def test_nonzero_all_events_is_kept(tmp_path):
    p, t = _file(tmp_path, all_events=250.0)
    assert np.allclose(E.read(p).all_events_cps, 250.0)


def test_no_dct_lines(tmp_path):
    p, _ = _file(tmp_path, dct=False)
    es = E.read(p)
    assert (es.dt_factor == 1.0).all() and np.isnan(es.good_events_cps).all() and np.isnan(es.all_events_cps).all()
    assert (es.dtc == '').all()


def test_dct_is_keyed_by_block_not_by_line_count(tmp_path):
    # only two blocks carry #@DCT, and one element of point 0 is absent: counting #@DCT lines would shift them
    p, _ = _file(tmp_path, dct_blocks=((0, 3), (1, 6)), missing=((0, 5),))
    es = E.read(p)
    has_dct = {(0, 2), (1, 5)}                                   # (point, element index)
    assert not es.present[0, 4]
    for pt in range(es.counts.shape[0]):
        for k in range(7):
            if es.present[pt, k]:
                assert (es.dtc[pt, k] == 'Enable') == ((pt, k) in has_dct), (pt, k)
                assert es.dt_factor[pt, k] == (DTF[k] if (pt, k) in has_dct else 1.0)


def test_rate_raw_and_variance(tmp_path):
    p, _ = _file(tmp_path)
    es = E.read(p)
    S = es.counts.sum(axis=2)
    assert np.array_equal(es.rate(), S / (es.dt_factor * es.ctime))
    assert np.allclose(es.counts_raw() * es.dt_factor[:, :, None], es.counts, rtol=1e-12, atol=0)
    raw = es.counts / es.dt_factor[:, :, None]
    for sel in (None, [1, 4], [2]):
        idx = [es.elements.index(k) for k in (sel or es.elements)]
        want = sum(es.dt_factor[:, i, None] ** 2 * raw[:, i, :] for i in idx)
        assert np.allclose(es.sum_variance(sel), want, rtol=1e-12)


def test_missing_and_dead_elements(tmp_path):
    p, _ = _file(tmp_path, missing=((1, 2),), dead=(5,))
    es = E.read(p)
    assert es.counts.shape[:2] == (3, 7) and es.elements == (1, 2, 3, 4, 5, 6, 7)
    assert not es.present[1, 1] and es.present.sum() == 20
    assert np.isnan(es.rate()[1, 1]) and not np.isnan(es.rate()[0, 1])
    assert (es.counts[1, 1] == 0).all() and np.isnan(es.ctime[1, 1]) and np.isnan(es.calib[1, 1]).all()
    assert es.present[:, 4].all() and (es.counts[:, 4] == 0).all() and (es.rate()[:, 4] == 0).all()
    assert np.isnan(es.sum_variance([2])[1]).all()
    assert not np.isnan(es.sum()).any() and es.sum().shape == (3, 1000)


def test_missing_first_element_still_starts_a_new_point(tmp_path):
    p, _ = _file(tmp_path, missing=((1, 1),))
    es = E.read(p)
    assert es.counts.shape[0] == 3 and not es.present[1, 0] and es.present[1, 1:].all()
    assert np.array_equal(es.sum()[1], _combined(p, None)[1])


def test_single_element_file(tmp_path):
    p = str(tmp_path / 's_1_mca')
    me.write_mca_elements(p, nchan=1, channel_lines=False)
    assert E.is_multi_element(p) is False
    es = E.read(p)
    assert es.counts.shape == (3, 1, 1000) and es.elements == (1,) and es.present.all()
    assert np.array_equal(es.sum(), _combined(p, None)) and es.sum().dtype == _combined(p, None).dtype


def test_is_multi_element(tmp_path):
    p, _ = _file(tmp_path)
    assert E.is_multi_element(p) is True
    assert E.is_multi_element(read_mca(p)) is True


def test_scan_selects_blocks_by_the_scan_number(tmp_path):
    p, t = _file(tmp_path, scans=(4, 9))
    both = E.read(p)
    one = E.read(p, scan=9)
    assert both.counts.shape[0] == 2 * t['npts'] and one.counts.shape[0] == t['npts']
    assert np.array_equal(one.counts, both.counts[t['npts']:])
    assert list(one.mca_point) == list(range(t['npts']))      # numbered within the selection
    with pytest.raises(ValueError):
        E.read(p, scan=5)


def test_a_file_that_is_not_a_spec_file_raises(tmp_path):
    p = tmp_path / 'bad_mca'
    p.write_text('not a spec file\n')
    with pytest.raises(ValueError):
        E.read(str(p))


def test_importing_loads_no_qt_and_no_views():
    code = ('import sys; import lss_core.mcaelements; '
            'bad = [m for m in sys.modules if m.split(".")[0] in ("PyQt5", "views")]; '
            'print("BAD", bad) if bad else print("OK")')
    out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, timeout=120)
    assert out.stdout.strip() == 'OK', out.stdout + out.stderr
