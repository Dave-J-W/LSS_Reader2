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


def _with_ctime(path, times):
    """The file's ``#@CTIME`` lines replaced in turn by ``#@CTIME <times[k]>`` (a string each)."""
    with open(path) as fh:
        lines = fh.read().split('\n')
    k = iter(times)
    with open(path, 'w') as fh:
        fh.write('\n'.join('#@CTIME ' + next(k) if ln.startswith('#@CTIME ') else ln for ln in lines))


def test_real_and_live_times_are_kept_beside_the_preset(tmp_path):
    """#890: a single-element processor writes #@CTIME as preset, real, live, the live time falling as the rate
    rises; ElementSpectra keeps real and live beside ctime, which stays the preset (its readers, the pile-up's rates
    and rate(), unchanged). A line with fewer numbers leaves the missing ones NaN. The seven-element files' equal
    numbers read back equal."""
    p = str(tmp_path / 's_1_mca')
    me.write_mca_elements(p, nchan=1, channel_lines=False)
    _with_ctime(p, ['10 10.0002 9.92278', '10 10.0001 7.5', '15'])
    es = E.read(p)
    assert np.array_equal(es.ctime[:, 0], [10.0, 10.0, 15.0])
    assert np.array_equal(es.real[:, 0][:2], [10.0002, 10.0001]) and np.isnan(es.real[2, 0])
    assert np.array_equal(es.live[:, 0][:2], [9.92278, 7.5]) and np.isnan(es.live[2, 0])
    assert np.array_equal(es.rate(), es.counts.sum(axis=2) / es.ctime)            # rate() still per preset second
    from lss_core import pileup
    assert np.array_equal(pileup.element_rates(es), es.counts.sum(axis=2) / es.ctime)
    p7, _ = _file(tmp_path, name='b_1_mca')
    es7 = E.read(p7)
    assert np.array_equal(es7.real, es7.ctime) and np.array_equal(es7.live, es7.ctime)
    # an element absent at a point has no times
    p8, _ = _file(tmp_path, name='c_1_mca', missing=((1, 3),))
    es8 = E.read(p8)
    assert np.isnan(es8.real[1, 2]) and np.isnan(es8.live[1, 2]) and np.isfinite(es8.real[0, 2])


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


def _with_dct(path, text):
    """Every ``#@DCT`` line of the file at ``path`` replaced by ``#@DCT <text>`` (#658: the older formats' lines)."""
    with open(path) as fh:
        lines = fh.read().split('\n')
    with open(path, 'w') as fh:
        fh.write('\n'.join('#@DCT ' + text if ln.startswith('#@DCT ') else ln for ln in lines))


@pytest.mark.parametrize('third', ['1.6', '0', '0.016'])
def test_a_dct_line_with_no_flag_is_not_taken_as_a_factor(tmp_path, third):
    """#658 part 1: the earlier one-channel Xspress3 writes ``#@DCT a b x``, three numbers and no flag; x is a
    dead-time percentage or fraction (0 in some files), not a factor, and the counts were not multiplied by it. The
    factor is 1, the events are kept, and the line is kept as written."""
    p = str(tmp_path / 's_1_mca')
    me.write_mca_elements(p, nchan=1, channel_lines=False, dt_factors=[1.0])
    _with_dct(p, '250000 249800 ' + third)
    es = E.read(p)
    assert (es.dt_factor == 1.0).all() and (es.dtc == '').all()
    assert (es.good_events_cps == 250000).all() and (es.all_events_cps == 249800).all()
    assert (es.dct_raw == '250000 249800 ' + third).all()
    S = es.counts.sum(axis=2)
    assert np.array_equal(es.rate(), S / es.ctime) and np.isfinite(es.rate()).all()
    assert np.array_equal(es.counts_raw(), es.counts)


def test_a_flag_other_than_enable_leaves_the_counts_as_they_are(tmp_path):
    """#658 part 1: only 'Enable' means the counts were multiplied by f (as Experiment._dt_factors already reads it);
    with another flag the factor is 1 and the flag and the line are kept."""
    p, t = _file(tmp_path, flag='Disable')
    es = E.read(p)
    assert (es.dtc == 'Disable').all() and (es.dt_factor == 1.0).all()
    assert np.array_equal(es.good_events_cps, t['good'])
    assert np.array_equal(es.rate(), es.counts.sum(axis=2) / es.ctime)
    assert es.dct_raw[0, 3] == '1300 0 %.3f Disable' % DTF[3]
    on = E.read(_file(tmp_path, name='b_1_mca')[0])                 # 'Enable': the factor as written, as before
    assert np.allclose(on.dt_factor, np.tile(DTF, (on.counts.shape[0], 1))) and (on.dct_raw != '').all()


def test_a_dct_line_of_another_shape_is_kept_but_not_read(tmp_path):
    """#658 part 1: some later one-channel files write eight numbers (four pairs); before, the third was taken as the
    factor (a count) and another count as the flag. Now no number is read from a shape the reader does not know."""
    eight = '40000 1.00080 35000 1.00060 50000 1.00070 20000 1.00050'
    p = str(tmp_path / 's_1_mca')
    me.write_mca_elements(p, nchan=1, channel_lines=False, dt_factors=[1.0])
    _with_dct(p, eight)
    es = E.read(p)
    assert (es.dt_factor == 1.0).all() and (es.dtc == '').all()
    assert np.isnan(es.good_events_cps).all() and np.isnan(es.all_events_cps).all()
    assert (es.dct_raw == eight).all()


def test_no_dct_lines_keep_no_text(tmp_path):
    p, _ = _file(tmp_path, dct=False)
    assert (E.read(p).dct_raw == '').all()


DANTE_LINS = [0.0115, 0.0112, 0.0109, 0.0106]   # keV per channel, one per element: gains a few % apart, as such files'
DANTE_OFFS = [-0.64, -0.60, -0.62, -0.58]


def test_a_four_element_file_with_no_channel_lines_is_read_as_four_elements(tmp_path):
    """#658 part 2: a four-element Dante writes each point's elements as consecutive blocks of one ``Point:`` with their
    own ``#@CALIB`` and no ``#@CHANNEL``; it was read as one element with four times the points. Both the
    per-element read and the window's sum (combine_channels on the parser's blocks) now see four elements."""
    p = str(tmp_path / 'd_12_mca')
    t = me.write_mca_elements(p, npts=3, nchan=4, channel_lines=False, dct=False, energy=30.0,
                              calib_lins=DANTE_LINS, calib_offsets=DANTE_OFFS)
    assert E.is_multi_element(p) is True
    es = E.read(p)
    assert es.elements == (1, 2, 3, 4) and es.counts.shape == (3, 4, t['nbins']) and es.present.all()
    assert np.array_equal(es.counts, t['counts'])
    assert np.allclose(es.calib[:, :, 1], np.tile(DANTE_LINS, (3, 1)))
    assert es.calib_differs().tolist() == [False, True, True, True]
    assert np.allclose(es.monc, t['monc'])
    data, par = read_mca(p)
    spectra = combine_channels([(data[j], par[j]) for j in range(data['NumOfScans'])], None)
    assert len(spectra) == 3 and all(q.get('CalibMismatch') for _, q in spectra)
    assert np.array_equal(es.sum(), np.asarray([d['Vortex'] for d, _ in spectra]))
    assert all(par[j].get('ChannelFrom') == 'Point' for j in range(data['NumOfScans']))


def test_repeated_points_with_one_calibration_stay_points(tmp_path):
    """#658 part 2's limit: older single-element files repeat a ``Point:`` with the same calibration (a point saved
    twice, or not known to be another element). They read as before: every block a point, one element."""
    p = str(tmp_path / 'v_82_mca')
    me.write_mca_elements(p, npts=3, nchan=2, channel_lines=False, dct=False)
    assert E.is_multi_element(p) is False
    es = E.read(p)
    assert es.elements == (1,) and es.counts.shape[:2] == (6, 1)
    data, par = read_mca(p)
    assert not any('Channel' in par[j] or 'ChannelFrom' in par[j] for j in range(data['NumOfScans']))


def test_channel_lines_win_over_points(tmp_path):
    """Files with ``#@CHANNEL`` (the seven-element Xspress3X) are grouped by it, never by ``Point:``."""
    p, _ = _file(tmp_path, calib_offsets=[0, 0.001, 0.002, 0, 0, 0, 0])
    data, par = read_mca(p)
    assert not any('ChannelFrom' in par[j] for j in range(data['NumOfScans']))
    assert E.read(p).elements == (1, 2, 3, 4, 5, 6, 7)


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
