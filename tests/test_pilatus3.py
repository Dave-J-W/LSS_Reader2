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


# ---- #390: the flat field applied exactly ---------------------------------------------------------------

def _exact_case(ff_values, counts):
    """Synthetic: rate-corrected integers c, stored with camserver's arithmetic, inverted."""
    q = pilatus3.quantise(ff_values)
    c = np.asarray(counts, float)
    stored = np.floor(q[:, None] * c[None, :] + 0.5)
    rec = np.floor(stored / q[:, None] + 0.5)
    return c, stored, rec


def test_inversion_recovers_the_integer():
    # measured-like values (an exact binary fraction such as 0.75 makes rounding ties on every 4th count)
    ff = np.array([0.6013, 0.7537, 0.985, 0.997, 1.0, 1.006, 1.013])
    c, stored, rec = _exact_case(ff, np.arange(0, 300001))
    q = pilatus3.quantise(ff)
    for i in range(len(ff)):
        if q[i] >= 1:
            assert np.array_equal(rec[i], c), ff[i]          # exact where q >= 1
        else:
            d = rec[i] - c
            assert np.all(np.abs(d) <= 1)                    # within one count where q < 1
            assert abs(d.mean()) < 0.01                      # and without bias
            assert np.mean(d != 0) <= (1 - q[i]) + 0.01      # in a fraction |1 - q|


def test_exact_flat_field_removes_the_low_count_bias():
    """As stored, a low-count pixel reads c (the flat field unapplied); after inversion FF * c (bias 0.000 %)."""
    ff = np.array([0.985, 0.997, 1.006, 1.013])
    c, stored, rec = _exact_case(ff, np.arange(1, 300001))
    want = ff[:, None] * c[None, :]
    before = stored.sum(axis=1) / want.sum(axis=1) - 1
    after = (ff[:, None] * rec).sum(axis=1) / want.sum(axis=1) - 1
    low = c < 30
    assert np.all(stored[:, low] == c[low])                  # the flat field is not applied at low counts
    assert np.all(np.abs(after) < 5e-5), after               # |b| < 0.005 %
    assert np.max(np.abs(before)) > np.max(np.abs(after))


def test_exact_flat_field_on_a_presented_frame():
    h = pilatus3.parse_header(header_text(2, CUTOFFS[2]))
    ff = pilatus3.presented(pilatus3.flat_field(h))
    q = pilatus3.quantise(ff)
    rng = np.random.default_rng(1)
    c = rng.integers(0, 2000, size=ff.shape).astype(float)
    stored = np.floor(q * c + 0.5)
    stored[pilatus3.presented(pilatus3.camserver_mask(h))] = pilatus3.MASKED
    out = pilatus3.exact_flat_field(stored, h)
    ok = (stored >= 0) & (q > 0) & (q >= 1)
    assert np.allclose(out[ok], ff[ok] * c[ok])
    assert out[376, 152] == pilatus3.MASKED                  # the masked pixel, presented, stays -2
    # frames the folder has no flat field for come back untouched (the same object)
    other = pilatus3.parse_header(header_text(2, CUTOFFS[2], ff='FF_p2-0325_E7246_T3623_vrf_m0p100.tif'))
    assert pilatus3.exact_flat_field(stored, other) is stored
    assert pilatus3.exact_flat_field(stored, None) is stored


def test_read_pilatus_applies_it_by_default(tmp_path):
    from PIL import TiffImagePlugin
    from lss_core import images
    h = pilatus3.parse_header(header_text(1, CUTOFFS[1]))
    q = pilatus3.quantise(pilatus3.flat_field(h))
    c = np.full(q.shape, 20.0)
    stored = np.floor(q * c + 0.5).astype(np.int32)           # file orientation, as camserver writes it
    p = tmp_path / 'frame.tif'
    info = TiffImagePlugin.ImageFileDirectory_v2()
    info[270] = header_text(1, CUTOFFS[1])
    Image.fromarray(stored).save(p, tiffinfo=info)
    as_stored = images.read_pilatus(str(p), exact_flat_field=False)
    exact = images.read_pilatus(str(p))
    assert as_stored.dtype == np.int64 and exact.dtype == np.float64
    assert np.array_equal(as_stored, pilatus3.presented(stored))
    ff = pilatus3.presented(pilatus3.flat_field(h))
    good = pilatus3.quantise(ff) >= 1               # exact there; within one count where q < 1
    assert np.allclose(exact[good], ff[good] * 20)
    assert not exact.flags.writeable


# ---- #389: saturation flag, per-frame hard limit, rate bands --------------------------------------------

def test_hard_limit_and_bands():
    h = pilatus3.parse_header(header_text(2, CUTOFFS[2]))
    assert pilatus3.hard_cps(h) == pytest.approx(0.95 * 1175641 / 2)          # 5.58e5 cps, not 1.1e6
    assert pilatus3.hard_cps(None) is None
    assert [pilatus3.band(r) for r in (1e3, 5e4, 5.1e4, 1.5e5, 3e5, 5e5, 6e5)] == \
        ['green', 'green', 'target', 'target', 'amber', 'amber', 'red']
    assert pilatus3.band(float('nan')) is None
    # the band edges are where the model says: losses 1.09, 3.28, 9.27 % at the band tops
    tab = pilatus3.identify_table(h)
    assert tab.loss(5e4) < 0.011 and tab.loss(1.5e5) < 0.033 and tab.loss(5e5) < 0.093
    assert 0.15 * tab.loss(1.5e5) <= 0.005 and 0.15 * tab.loss(5e5) <= 0.014     # the error left (model)


@pytest.mark.parametrize('exact', [False, True])
def test_saturated_pixels_below_the_cutoff_are_flagged(exact):
    """A full counter reads round(q (C - 1)): below C where FF < 1; the exact test flags it, and does not flag
    a pixel that merely reads above 0.95 C."""
    h = pilatus3.parse_header(header_text(2, CUTOFFS[2]))
    ff = pilatus3.presented(pilatus3.flat_field(h))
    q = pilatus3.quantise(ff)
    cut = CUTOFFS[2]
    c = np.full(ff.shape, 1000.0)
    low = np.argwhere((ff > 0.97) & (ff < 0.99))[0]          # a pixel with FF < 1
    c[tuple(low)] = cut - 1                                 # its counter full
    hi = np.argwhere(ff > 1.0)[0]
    c[tuple(hi)] = round(0.97 * cut)                        # bright but not full
    stored = np.floor(q * c + 0.5)
    stored[pilatus3.presented(pilatus3.camserver_mask(h))] = pilatus3.MASKED
    assert stored[tuple(low)] < cut                         # the reason a ">= Count_cutoff" rule misses it
    values = pilatus3.exact_flat_field(stored, h) if exact else stored
    sat = pilatus3.saturated(values, h, exact=exact)
    assert sat[tuple(low)] and not sat[tuple(hi)] and sat.sum() == 1


def test_saturated_without_the_flat_field_is_conservative():
    h = pilatus3.parse_header(header_text(2, CUTOFFS[2], ff='FF_p2-0325_E7246_T3623_vrf_m0p100.tif'))
    v = np.array([0.949, 0.95, 1.0]) * CUTOFFS[2]
    assert pilatus3.saturated(v, h).tolist() == [False, True, True]
    assert pilatus3.saturated(v, None) is None


def test_display_cue_uses_the_header():
    from lss_core import display
    h = pilatus3.parse_header(header_text(2, CUTOFFS[2]))
    assert display.saturation_limits(h) == (1.5e5, pytest.approx(0.95 * CUTOFFS[2] / 2))
    assert display.saturation_limits(None) == (display.SOFT_CPS, display.HARD_CPS)
    ff = pilatus3.presented(pilatus3.flat_field(h))
    q = pilatus3.quantise(ff)
    c = np.full(ff.shape, 100.0)
    c[10, 10] = 2 * 2e5                       # 2e5 cps: amber
    c[20, 20] = CUTOFFS[2] - 1                # full
    frame = pilatus3.exact_flat_field(np.floor(q * c + 0.5), h)
    soft, hard, top = display.saturation(frame, 999.0, header=h)   # the header's 2 s, not SPEC's time
    assert soft[10, 10] and not hard[10, 10]
    assert hard[20, 20] and soft[20, 20]
    assert hard.sum() == 1 and soft.sum() == 2
    assert top == pytest.approx(frame[20, 20] / 2)
    text = display.saturation_text(int(soft.sum()), int(hard.sum()), *display.saturation_limits(h), top_cps=top)
    assert text == '1 px saturated or > 5.6e5 cps: absorber needed'
    assert display.saturation_text(1, 0, 1.5e5, 5.6e5, top_cps=2e5) == '1 px > 1.5e5 cps (peak 2e5: amber)'
    # frames without a header: the limits as before
    s0, h0, _ = display.saturation(frame, 2.0)
    assert h0.sum() == int(np.sum(frame / 2 > display.HARD_CPS))


# ---- #388: counting uncertainty, saturated points included ----------------------------------------------

def _frame_setup(t=2):
    h = pilatus3.parse_header(header_text(t, CUTOFFS[t]))
    tab = pilatus3.identify_table(h)
    ff = pilatus3.presented(pilatus3.flat_field(h))
    return h, tab, ff


@pytest.mark.parametrize('exact', [False, True])
def test_raw_counts_are_recovered(exact):
    h, tab, ff = _frame_setup()
    rng = np.random.default_rng(3)
    raw = rng.integers(0, 600000, size=ff.shape).astype(float)      # counts the counter saw in 2 s
    stored = pilatus3.simulate_stored(raw, 2, tab, ff)
    stored[ff == 0] = pilatus3.MASKED
    values = pilatus3.exact_flat_field(stored, h) if exact else stored
    pe = pilatus3.pixel_uncertainty(values, h, exact=exact)
    ok = ~pe.masked & (pilatus3.quantise(ff) >= 1)
    # c is recovered exactly where q >= 1, so n to within the integer rounding of c (slope g <= 1.2 here)
    assert np.allclose(pe.raw[ok], raw[ok], atol=1.0)
    assert pe.masked[ff == 0].all() and np.isnan(pe.value[ff == 0]).all()
    assert not np.isnan(pe.sigma_stat[~pe.masked]).any()           # no NaN from a -2 pixel (D11)


@pytest.mark.parametrize('rate', [1e3, 1e5, 4e5])
def test_sigma_stat_covers_the_scatter(rate):
    """Monte Carlo: Poisson counts on the counter, stored by camserver's arithmetic; the conservative sigma
    equals the scatter of the value (within 5 %), and the dead-time form is within L of it."""
    h, tab, ff = _frame_setup()
    t = 2.0
    mean_n = t * float(tab.observed(rate))
    rng = np.random.default_rng(int(rate))
    pix = np.argwhere((ff > 1.0) & (ff < 1.01))[:400]          # pixels with q >= 1
    draws = rng.poisson(mean_n, size=(300, len(pix))).astype(float)
    vals, sig, sig_dt = [], [], []
    for d in draws:
        raw = np.zeros(ff.shape)
        raw[tuple(pix.T)] = d
        stored = pilatus3.simulate_stored(raw, t, tab, ff)
        v = pilatus3.exact_flat_field(stored, h)
        pe = pilatus3.pixel_uncertainty(v, h, exact=True)
        pd = pilatus3.pixel_uncertainty(v, h, exact=True, form='dead-time')
        vals.append(pe.value[tuple(pix.T)])
        sig.append(pe.sigma_stat[tuple(pix.T)])
        sig_dt.append(pd.sigma_stat[tuple(pix.T)])
    spread = np.std(np.array(vals), axis=0, ddof=1)
    ratio = np.median(np.mean(sig, axis=0) / spread)
    assert ratio == pytest.approx(1.0, abs=0.05), ratio
    loss = float(tab.loss(rate))
    assert np.median(np.mean(sig_dt, axis=0) / np.mean(sig, axis=0)) == pytest.approx(1.0, abs=1.5 * loss + 0.01)


@pytest.mark.parametrize('exact', [False, True])
def test_low_counts_add_no_rounding_variance(exact):
    """An empty pixel has sigma 0, as sqrt(stored) always gave it. At 9 counts the rate correction moves
    nothing (c = n), so an exact value's sigma is the counting part alone, FF sqrt(c); a stored value adds
    the flat field's rounding, (q - 1) c squared (stored 9 for q c = 9.24, say)."""
    h, tab, ff = _frame_setup()
    raw = np.zeros(ff.shape)
    raw[200:210, 100:110] = 9.0
    stored = pilatus3.simulate_stored(raw, 2, tab, ff)
    v = pilatus3.exact_flat_field(stored, h) if exact else stored
    pe = pilatus3.pixel_uncertainty(v, h, exact=exact)
    empty = (raw == 0) & ~pe.masked
    assert np.all(pe.sigma_stat[empty] == 0)
    box = (slice(200, 210), slice(100, 110))
    expect = ff[box] * 3.0                                        # the value is FF c in both modes
    if not exact:
        expect = np.sqrt(expect ** 2 + np.minimum(1 / 12, ((pilatus3.quantise(ff[box]) - 1) * 9) ** 2))
    assert pe.sigma_stat[box] == pytest.approx(expect, rel=1e-3)   # g sqrt(n): the table's dead time at 4.5 cps


def test_every_full_counter_is_flagged_and_the_box_is_a_lower_bound():
    h, tab, ff = _frame_setup()
    raw = np.full(ff.shape, 2000.0)
    lowff = np.argwhere((ff > 0.9) & (ff < 0.99))[:50]           # FF < 1: these read below Count_cutoff
    raw[tuple(lowff.T)] = pilatus3.N_FULL
    stored = pilatus3.simulate_stored(raw, 2, tab, ff)
    stored[ff == 0] = pilatus3.MASKED
    assert np.all(stored[tuple(lowff.T)] < CUTOFFS[2])
    for exact in (False, True):
        v = pilatus3.exact_flat_field(stored, h) if exact else stored
        pe = pilatus3.pixel_uncertainty(v, h, exact=exact)
        assert pe.saturated[tuple(lowff.T)].all() and pe.saturated.sum() == len(lowff)    # recall 1, no false
        assert np.isnan(pe.sigma_stat[tuple(lowff.T)]).all()
        r, c = lowff[0]
        b = pilatus3.box_uncertainty(pe, (r - 2, r + 3, c - 2, c + 3))
        assert b.lower_bound and np.isnan(b.sigma_stat) and 0 < b.saturated_fraction < 1
        assert b.band == 'red'
    clean = pilatus3.box_uncertainty(pe, (100, 110, 50, 60))
    assert not clean.lower_bound and clean.n_pixels == 100 and clean.band == 'green'
    assert clean.sigma_stat == pytest.approx(np.sqrt(np.sum(pe.sigma_stat[100:110, 50:60] ** 2)))
    assert clean.sigma_rate == pytest.approx(np.sum(pe.sigma_rate[100:110, 50:60]))


def test_masked_pixels_are_left_out_and_counted():
    h, tab, ff = _frame_setup()
    stored = pilatus3.simulate_stored(np.full(ff.shape, 100.0), 2, tab, ff)
    stored[376, 152] = pilatus3.MASKED                             # camserver's pixel, presented
    pe = pilatus3.pixel_uncertainty(stored, h, exact=False)
    b = pilatus3.box_uncertainty(pe, (370, 380, 150, 155))
    assert b.n_masked == 1 and b.n_pixels == 49 and np.isfinite(b.value) and np.isfinite(b.sigma_stat)
    extra = np.zeros(ff.shape, bool)
    extra[371, 151] = True
    b2 = pilatus3.box_uncertainty(pilatus3.pixel_uncertainty(stored, h, exact=False, mask=extra),
                                  (370, 380, 150, 155))
    assert b2.n_masked == 2 and b2.n_pixels == 48


def test_rate_systematic_is_separate_and_sized_by_the_loss():
    h, tab, ff = _frame_setup()
    pix = (200, 100)
    raw = np.zeros(ff.shape)
    raw[pix] = 2 * float(tab.observed(4e5))                        # 4e5 cps incoming
    pe = pilatus3.pixel_uncertainty(pilatus3.simulate_stored(raw, 2, tab, ff), h, exact=False)
    assert pe.loss[pix] == pytest.approx(float(tab.loss(4e5)), abs=1e-4)          # 7.75 %
    assert pe.sigma_rate[pix] == pytest.approx(0.15 * pe.loss[pix] * pe.value[pix])
    assert pe.sigma_rate[pix] > pe.sigma_stat[pix]                 # at 4e5 cps the systematic dominates


def test_uncertainty_needs_the_header_and_flat_field():
    h, tab, ff = _frame_setup()
    assert pilatus3.pixel_uncertainty(np.zeros(ff.shape), None) is None
    other = pilatus3.parse_header(header_text(2, CUTOFFS[2], ff='FF_p2-0325_E7246_T3623_vrf_m0p100.tif'))
    assert pilatus3.pixel_uncertainty(np.zeros(ff.shape), other) is None
    with pytest.raises(ValueError):
        pilatus3.pixel_uncertainty(np.zeros(ff.shape), h, form='naive')


# ---- #391: per-pixel mask tiers -------------------------------------------------------------------------

def test_mask_tiers_counts_and_roles():
    h = pilatus3.parse_header(header_text(2, CUTOFFS[2]))
    t = pilatus3.mask_tiers(h, oriented='file')
    assert t.shape == (195, 487)
    assert t[42, 376] == 0 and int(np.sum(t == 0)) == 1
    assert int(np.sum(t == 1)) == 2712                                 # 2 pixels deep around the module
    assert t[2, 100] == 2 and t[7, 100] == 2 and t[8, 100] != 2
    assert t[100, 60] == 3 and t[97, 200] == 3 and t[100, 200] == pilatus3.TIER_NONE
    # 164 in the survey of 2026-12-02 counted the edge ramp too (0.1-99.9 % band); those pixels are tier 2 here
    assert int(np.sum(t == 4)) == 76
    p = pilatus3.mask_tiers(h)
    assert p.shape == (487, 195) and np.array_equal(pilatus3.file_oriented(p), t)
    sig, bg = pilatus3.excluded(t, 'signal'), pilatus3.excluded(t, 'background')
    assert sig[0, 0] and sig[42, 376] and not sig[3, 100] and bg[3, 100] and not bg[100, 60]
    with pytest.raises(ValueError):
        pilatus3.excluded(t, 'other')
    assert pilatus3.touches_chip_boundary(t, (90, 100, 150, 160))
    assert not pilatus3.touches_chip_boundary(t, (100, 110, 150, 160))
    assert pilatus3.mask_tiers(None) is None
    assert pilatus3.mask_tiers(pilatus3.parse_header(header_text(2, CUTOFFS[2], ff='FF_p9-9999_E1_T1.tif'))) is None


def test_cue_text_for_quiet_frames_and_small_numbers():
    """A frame with a header and nothing above the limits has no note (a ValueError before, 2026-12-03)."""
    from lss_core import display
    assert display.saturation_text(0, 0, 1.5e5, 5.6e5, top_cps=50.0) == ''
    assert display._short(50.0) == '50' and display._short(1.5e5) == '1.5e5'
