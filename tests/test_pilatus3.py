"""PILATUS3 camserver header and rate-table identification (lss_core/pilatus3.py, #387).

The six Count_cutoff values are those measured on the 200K (S/N 2-0325) at 4.5 keV, 10 keV, 2026-12-02. The
headers are synthetic: the format of camserver's, with no other content of real frames.
"""
import hashlib
import os

import numpy as np
import pytest
from PIL import Image

from lss_core import pilatus3

CUTOFFS = {0.5: 1941040, 1: 1340952, 2: 1175641, 3: 1131208, 6: 1088344, 10: 1074509}
FF_NAME = 'FF_p2-0325_E10000_T4500_vrf_m0p100.tif'


def header_text(t, cutoff, thr=4500, ff=FF_NAME, retrigger=1):
    lines = ['# Pixel_size 172e-6 m x 172e-6 m', '# Silicon sensor, thickness 0.001000 m',
             '# Exposure_time %.7f s' % t, '# Exposure_period %.7f s' % t, '# Tau = 0 s',
             '# Count_cutoff %d counts' % cutoff, '# Threshold_setting: %d eV' % thr,
             '# Gain_setting: autog (vrf = 1.000)', '# N_excluded_pixels = 2',
             '# Excluded_pixels: badpix_mask.tif', '# Flat_field: %s' % ff,
             '# Trim_file: p2-0325_E10000_T4500.bin', '# Image_path: /tmp/',
             '# Ratecorr_lut_directory: ContinuousStandard_v1.1', '# Retrigger_mode: %d' % retrigger,
             '# Wavelength 1.23990 A', '# Start_angle 0.0000 deg.']
    return '\r\n'.join(lines) + '\r\n'


def test_parse_header_fields():
    h = pilatus3.parse_header(header_text(2, 1175641))
    assert h.exposure_s == 2 and h.count_cutoff == 1175641 and h.threshold_ev == 4500
    assert h.flat_field == FF_NAME and h.lut_dir == 'ContinuousStandard_v1.1' and h.retrigger == 1
    assert h.tau_s == 0 and h.sensor_um == pytest.approx(1000)
    assert h.serial == '2-0325' and h.energy_ev == 10000 and h.thr_over_e == pytest.approx(0.45)
    assert h.gain.startswith('autog')


def test_energy_from_wavelength_without_flat_field():
    h = pilatus3.parse_header(header_text(2, 1175641, ff=''))
    assert h.flat_field is None and h.energy_ev == pytest.approx(10000, rel=1e-4)


def test_not_a_camserver_header():
    assert pilatus3.parse_header(None) is None
    assert pilatus3.parse_header('some other description') is None


@pytest.mark.parametrize('t', sorted(CUTOFFS))
def test_count_cutoff_identifies_vrf(t):
    """Each measured cutoff solves to Vrf -0.1210 +- 0.0001 at T/E 0.45 (the issue's acceptance test)."""
    tab = pilatus3.identify_table(pilatus3.parse_header(header_text(t, CUTOFFS[t])))
    assert tab.vrf == pytest.approx(-0.1210, abs=1e-4)
    assert tab.thr_over_e == pytest.approx(0.45) and tab.retrigger
    assert abs(tab.residual_counts) < 0.5


def test_one_vrf_reproduces_all_six_cutoffs():
    """At Vrf -0.121 the model gives every cutoff to within +0.8 to +3.7 counts (MEASURED, 2026-12-02)."""
    d = [pilatus3.count_cutoff(t, -0.121, 0.45) - c for t, c in CUTOFFS.items()]
    assert all(0.5 < x < 4.0 for x in d), d


def test_loss_at_the_identified_table():
    """The count loss of the in-use table (findings of 2026-12-02): 0.22 % at 1e4, 2.19 % at 1e5, 17.3 % at 1e6."""
    tab = pilatus3.identify_table(pilatus3.parse_header(header_text(2, CUTOFFS[2])))
    loss = tab.loss([1e4, 1e5, 4e5, 1e6]) * 100
    assert loss == pytest.approx([0.22, 2.19, 7.75, 17.3], abs=0.01)
    # incoming and observed are inverses on the rising branch
    r = np.array([1e3, 1e5, 1e6, 3e6])
    assert tab.incoming(tab.observed(r)) == pytest.approx(r, rel=1e-6)


def test_grid_point_needs_no_interpolation():
    inc, obs = pilatus3.rate_table(-0.102, 0.5)
    a = np.loadtxt(os.path.join(pilatus3.DATA, 'dec1775', 'ContinuousStandard_v1.1',
                                'ratecorr_vrf_m0p102_thr_0p500_retrigger.dat'))
    assert np.array_equal(inc, a[:, 0]) and np.array_equal(obs, a[:, 1])


def test_flat_field_file_matches_source():
    rec = pilatus3.detector('2-0325')
    ff = rec['flat_fields'][FF_NAME]
    a = np.load(os.path.join(pilatus3.DATA, ff['file']))['ff']
    assert a.shape == (407, 487) and a.dtype == np.float32
    assert hashlib.sha256(a.astype('<f4').tobytes()).hexdigest() == ff['data_sha256']


def test_flat_field_and_mask_for_the_frame():
    h = pilatus3.parse_header(header_text(2, CUTOFFS[2]))
    ff = pilatus3.flat_field(h)
    assert ff.shape == (195, 487)
    # the module's rows only (no gap rows): zero only at camserver's masked pixel
    assert np.argwhere(ff == 0).tolist() == [[42, 376]]
    q = pilatus3.flat_field(h, quantised=True)
    assert np.all(np.abs(q - ff) <= 0.5 / 1024 + 1e-12) and np.allclose(q * 1024, np.round(q * 1024))
    m = pilatus3.camserver_mask(h)
    assert m.sum() == 1 and m[42, 376]
    assert pilatus3.presented(m).shape == (487, 195)
    assert np.array_equal(pilatus3.file_oriented(pilatus3.presented(m)), m)


def test_unknown_flat_field_and_pending_detector():
    h = pilatus3.parse_header(header_text(2, 1175641, thr=3623, ff='FF_p2-0325_E7246_T3623_vrf_m0p100.tif'))
    assert pilatus3.flat_field(h) is None
    assert h.thr_over_e == pytest.approx(0.5, abs=1e-4)
    assert pilatus3.detector('100K-A') is None and 'pending' in pilatus3.detectors()['100K-A']


def test_read_header_from_a_tiff(tmp_path):
    from PIL import TiffImagePlugin
    p = tmp_path / 'frame.tif'
    info = TiffImagePlugin.ImageFileDirectory_v2()
    info[270] = header_text(1, CUTOFFS[1])
    Image.fromarray(np.zeros((195, 487), np.int32)).save(p, tiffinfo=info)
    h = pilatus3.read_header(str(p))
    assert h.count_cutoff == CUTOFFS[1] and h.exposure_s == 1
    assert pilatus3.read_header(str(tmp_path / 'missing.tif')) is None


def test_simulated_clamp_is_cutoff_minus_one_times_q():
    """A full counter is stored as round(q * (Count_cutoff - 1)) (8,560 of 8,560 clamped pixels, 2026-12-02)."""
    tab = pilatus3.identify_table(pilatus3.parse_header(header_text(2, CUTOFFS[2])))
    ff = np.array([0.985, 1.0, 1.013])
    s = pilatus3.simulate_stored(np.full(3, pilatus3.N_FULL), 2, tab, ff)
    cut = round(tab.count_cutoff(2))
    assert cut == CUTOFFS[2]
    assert np.array_equal(s, np.floor(pilatus3.quantise(ff) * (cut - 1) + 0.5))
