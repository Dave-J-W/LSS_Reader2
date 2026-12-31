"""What every experiment divides by (#921; the owner, 2026-12-26: "everything follows monitors tab. But allow users
to not use monc at all"; "Add a monp option"; "Monp gain should also have gain correction ... Monp error can be the
same 0.04 percent"; the proposals, "build it with those proposals. But gid tick on by default").

``divide_by`` on each reduction: None or 'Monc' as always (to the bit), 'Monp', 'time' (counts per second) or 'none'
(counts). The invariant (physics_notes I56): a frame's value times what it was divided by is its counts times its
absorber factor, whatever is divided by."""
import dataclasses
import os

import numpy as np
import pytest

from lss_core import absorbers, divisor, errors, gid
from lss_core.experiment import Experiment
from lss_core.prereduce import PreReduction

SPEC = 'sample_data/NX_school/2026sep/20260923'
needs_nx = pytest.mark.skipif(not os.path.exists(SPEC), reason='NX_school data not present')


# ---------------------------------------------------------------- lss_core.divisor alone

def test_the_choices_and_what_each_means():
    assert divisor.check(None) == 'Monc' and divisor.is_default(None) and divisor.is_default('Monc')
    for d in ('Monp', 'time', 'none'):
        assert divisor.check(d) == d and not divisor.is_default(d)
    with pytest.raises(ValueError, match='divide_by'):
        divisor.check('Mond')
    assert [divisor.exact(d) for d in divisor.DIVIDE_BY] == [False, False, True, True]
    assert [divisor.monitor_name(d) for d in divisor.DIVIDE_BY] == ['Monc', 'Monp', None, None]


def test_scan_values_take_the_column_or_ones_and_say_what_is_missing():
    cols = {'monc': [10.0, 20.0], 'Monp': [3.0, 4.0], 'Seconds': [1.0, 2.0]}
    assert list(divisor.scan_values(cols, None)) == [10.0, 20.0]          # 'monc' as frames() reads it
    assert list(divisor.scan_values(cols, 'Monp')) == [3.0, 4.0]
    assert list(divisor.scan_values(cols, 'time')) == [1.0, 2.0]
    assert list(divisor.scan_values(cols, 'none', 2)) == [1.0, 1.0]
    with pytest.raises(ValueError, match='no Monp column'):
        divisor.scan_values({'Monc': [1.0]}, 'Monp')
    with pytest.raises(ValueError, match='0 s or less'):
        divisor.scan_values({'Seconds': [1.0, 0.0]}, 'time')


def test_the_gain_of_what_is_divided_by():
    p = {'MoncGain': 1e-6, 'MonpGain': 2e-6}
    assert divisor.gain(p, 'Monc', True) == (5.0, True)                     # S_ref/S, S_ref = 5 uA/V
    assert divisor.gain(p, 'Monc', False) == (1.0, True)
    assert divisor.gain(p, 'Monp', True) == (2.5, True)                     # #M Monp Gain, where recorded
    assert divisor.gain({'MoncGain': 1e-6}, 'Monp', True) == (1.0, False)   # not recorded: no factor, unknown
    assert divisor.gain(p, 'time', True) == divisor.gain(p, 'none', True) == (1.0, True)
    with pytest.raises(ValueError, match='photon'):
        divisor.gain(p, 'Monp', True, per_photon=True)


def test_the_error_model_drops_the_monitor_only_for_an_exact_divisor():
    m = errors.DEFAULT
    assert divisor.error_model(m, None) is m and divisor.error_model(m, 'Monp') is m   # Monp: Monc's 0.04 %
    for d in ('time', 'none'):
        e = divisor.error_model(m, d)
        assert e.monitor.sigma == 0.0 and np.all(e.monitor.relative([1.0, 1e5]) == 0.0)
        assert (e.mode, e.counting_scale, e.excess_fraction) == (m.mode, m.counting_scale, m.excess_fraction)
        with pytest.raises(ValueError, match='legacy error model'):
            divisor.error_model(errors.LEGACY, d)
    assert divisor.error_model(errors.LEGACY, 'Monp') is errors.LEGACY


def test_recipes_name_it_only_when_it_is_not_monc():
    assert divisor.script_kw(None) == divisor.script_kw('Monc') == ''
    assert divisor.script_kw('time') == "divide_by='time'"
    assert [divisor.describe(d) for d in divisor.DIVIDE_BY] == ['/ Monc / gain', '/ Monp / gain', '/ s', 'counts']
    assert divisor.describe('Monc', per_photon=True) == '/ Monc photons'
    assert divisor.describe('Monp', True, gain_known=False) == '/ Monp'


def test_the_core_recipe_writers_keep_their_text_for_monc():
    from lss_core import cuts, gioxs, gisaxs
    from lss_core.fitlines import fluorescence_keywords
    assert gisaxs.script('x', [1]) == gisaxs.script('x', [1], divide_by='Monc')
    assert "divide_by='none'" in gisaxs.script('x', [1], divide_by='none')
    assert gioxs.script('x', [1], None, None, None, 1, None) == gioxs.script('x', [1], None, None, None, 1, None,
                                                                             divide_by=None)
    assert gioxs.script('x', [1], None, None, None, 1, None, divide_by='Monp').count("divide_by='Monp'") == 1
    base = cuts.script('x', [1], 'Pix V', (1, 2))
    assert "monitor_gain=True" in base and 'divide_by' not in base
    assert "divide_by='time'" in cuts.script('x', [1], 'Pix V', (1, 2), divide_by='time')
    assert 'divide_by' not in ', '.join(fluorescence_keywords((1, 2)))
    assert fluorescence_keywords((1, 2), divide_by='none')[-1] == "divide_by='none'"


def test_a_monp_gain_line_is_read_should_a_file_record_one(tmp_path):
    """No file read so far records Monp's gain (the dialog greys its tick); the parser reads one as it reads Monc's."""
    spec = tmp_path / 'g'
    spec.write_text('#F g\n#E 1765000000\n#D Thu Dec 10 00:00:00 2026\n\n'
                    '#S 1  ascan  Sample_H -1 1 2 1\n#D Thu Dec 10 00:00:01 2026\n#M Monc Gain 5 uA/V\n'
                    '#M Monp Gain 2 uA/V\n#N 4\n#L Sample_H  Monc  Monp  Seconds\n'
                    '-1 100 40 1\n0 101 41 1\n1 99 39 1\n')
    exp = Experiment(str(spec))
    p = exp.scans[1].parameters
    assert p['MoncGain'] == pytest.approx(5e-6) and p['MonpGain'] == pytest.approx(2e-6)
    assert divisor.gain(p, 'Monp', True) == (2.5, True)


# ---------------------------------------------------------------- the reductions on the public NX file

@pytest.fixture(scope='module')
def nx():
    return Experiment(SPEC)


@needs_nx
def test_the_invariant_value_times_divisor_is_the_same_whatever_is_divided_by(nx):
    """I56: one frame's cut, value x divisor (x the gain applied) is the same for Monc, Monp, the counting time and
    nothing: the counts times the absorber factor. NX scan 6's first two frames, a vertical cut in the beam."""
    s = nx.scans[6]
    cols = s.columns
    out = {}
    for d in (None, 'Monp', 'time', 'none'):
        c = nx.cut([6], 'Pix V', (90, 100), points={6: [0, 1]}, divide_by=d)
        out[d] = np.asarray(c.cuts[0], float)[:, 1], np.asarray(c.cuts[1], float)[:, 1]
    g = divisor.gain(s.parameters, 'Monc', True)[0]                         # 1 at 5 uA/V, as NX records
    for k in (0, 1):
        counts = out[None][k] * cols['Monc'][k] / g
        assert np.allclose(out['Monp'][k] * cols['Monp'][k], counts, rtol=1e-9)
        assert np.allclose(out['time'][k] * cols['Seconds'][k], counts, rtol=1e-9)
        assert np.allclose(out['none'][k], counts, rtol=1e-9)


@needs_nx
def test_reflectivity_monc_is_the_bit_and_the_others_say_so(nx):
    base = nx.reflectivity([6, 7])
    same = nx.reflectivity([6, 7], divide_by='Monc')
    assert np.array_equal(base.ref, same.ref) and 'divide_by' not in same.settings
    t = nx.reflectivity([6, 7], divide_by='time')
    assert t.settings['divide_by'] == 'time' and len(t.ref) == len(base.ref)
    assert np.all(np.isfinite(t.ref[:, 1]))
    with pytest.raises(ValueError, match='legacy error model'):
        nx.reflectivity([6, 7], divide_by='none', errors='legacy')


@needs_nx
def test_gid_takes_the_absorbers_out_and_the_gain_on_the_first_frames(nx):
    """GIDParams.gain (#921) times each frame by its divisor's gain (S_ref/S: 1 at NX's 5 uA/V, here forced to 2 to
    see it), with the absorbers out on top; per incident photon needs Monc. Scan 11's first 9 frames (quick, as
    test_gid_normalise)."""
    frames, det = nx.gid_frames([11])
    frames = frames[:9]
    gp = gid.GIDParams.for_detector(np.shape(frames[0].data))
    assert gp.gain is False and gid.GIDParams().gain is False                # as collected by default in the core

    def patched(fr, **kw):
        return np.asarray(gid.map_arrays(gid.pinhole_patch(fr, dataclasses.replace(gp, **kw))[0])[2], float)

    base = patched(frames)
    a12 = absorbers.calibrated(10.0).factor(12)
    two = [dataclasses.replace(f, gain=2.0) for f in frames]
    ok = np.isfinite(base) & (base != 0)
    assert np.allclose(patched(two)[ok] / base[ok], 2.0, rtol=1e-6)                       # the gain alone
    assert np.allclose(patched(two, normalise='absorbers')[ok] / base[ok], 2.0 * a12, rtol=1e-6)
    assert gid.frame_scale(two[0], 'absorbers')[1].endswith('gain ×2')
    with pytest.raises(ValueError, match='needs Monc'):
        nx.gid([11], params=dict(normalise='photons'), divide_by='Monp')


@needs_nx
def test_alignment_never_divides_a_column_by_itself_and_a_time_is_exact(nx):
    c = nx.curve(5, 'Sample_H', 'Monc', monitor='Monc')
    assert c.columns[1] == 'Monc' and np.array_equal(c.y, np.asarray(nx.scans[5].columns['Monc'], float))
    t = nx.curve(5, 'Sample_H', 'Pilatus', monitor='Seconds')
    y = np.asarray(nx.scans[5].columns['Pilatus'], float)
    s = np.asarray(nx.scans[5].columns['Seconds'], float)
    assert np.allclose(t.err, np.sqrt(y) / s)                               # no y^2/m^3 term for a time


# ---------------------------------------------------------------- Fluorescence (synthetic: the NX file has none)

def test_fluorescence_divides_by_the_real_time_or_nothing_and_refuses_a_missing_monp(tmp_path):
    import synth
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    exp = Experiment(str(spec))
    scans = [1, 2, 3]
    base = exp.fluorescence(scans, window=(1, 30))
    same = exp.fluorescence(scans, window=(1, 30), divide_by='Monc')
    assert np.array_equal(np.asarray(base.rows, float), np.asarray(same.rows, float))
    sp = exp.spectra(scans)
    monc = np.array([d['Monc'] for _s, _n, d, _p in sp], float)
    real = np.array([p['Time'][1] for _s, _n, _d, p in sp], float)
    B = np.asarray(base.rows, float)[:, 3]
    t = exp.fluorescence(scans, window=(1, 30), divide_by='time')
    n = exp.fluorescence(scans, window=(1, 30), divide_by='none')
    assert t.divide_by == 'time' and n.divide_by == 'none' and base.divide_by is None
    assert np.allclose(np.asarray(t.rows, float)[:, 3], B * monc / real, rtol=1e-12)   # counts x real/live / real
    assert np.allclose(np.asarray(n.rows, float)[:, 3], B * monc, rtol=1e-12)          # real/live and absorbers stay
    with pytest.raises(ValueError, match='record only Monc'):
        exp.fluorescence(scans, window=(1, 30), divide_by='Monp')
    with pytest.raises(ValueError, match='legacy error model'):
        exp.fluorescence(scans, window=(1, 30), divide_by='time', errors='legacy')


# ---------------------------------------------------------------- #921's second round: no exceptions, and the absorbers
# The owner, 2026-12-27: "This is the global normalization, let's make it global. No exceptions ... there's really only
# three kinds of data: monitors, pilatus, vortex"; "clicking on the badge ... turns on dividing all data by the
# absorbers estimated transmission, thereby turning the signal levels into relative efficiencies".

@needs_nx
def test_reflectivity_with_the_absorbers_out_gives_the_same_r(nx, monkeypatch):
    """I57: R and its errors do not change when every scan's rows are divided by their absorbers' transmission: the
    patch normalises R to 1 below Qc and measures each join, and the foils' prior moves with the rows (its steps
    become 1). The scans' own rows are x 1/T(n). NX scans 6-9 (#A 41, 31, 24, 18) with the sandwich step error: the
    default bootstrap is seeded from the rows themselves, so it draws other numbers (R within 2e-4 there)."""
    monkeypatch.setenv('LSS_READER_STEP_ERROR', 'sandwich')
    scans = [6, 7, 8, 9]
    a = nx.reflectivity(scans)
    b = nx.reflectivity(scans, absorbers_out=True)
    assert b.settings['absorbers_out'] is True and 'absorbers_out' not in a.settings
    assert np.allclose(b.ref[:, 1:3], a.ref[:, 1:3], rtol=1e-12, atol=0) and np.array_equal(b.ref[:, 0], a.ref[:, 0])
    fac = nx._absorber_factors(scans)
    for n in scans:
        assert fac[n] == pytest.approx(absorbers.attenuation(nx.absorber_model(n), nx.scans[n].parameters['Absorber']))
        assert np.allclose(b.per_scan[n][:, 1:] / a.per_scan[n][:, 1:], fac[n], rtol=1e-12, equal_nan=True)
    typed = nx.reflectivity(scans, norm_factor=2.0, absorbers_out=True)    # a typed norm divides the normalised R
    assert np.allclose(typed.ref[:, 1], a.ref[:, 1] / 2.0, rtol=1e-12)
    ca, cb = nx.join_checks(scans, result=a), nx.join_checks(scans, result=b)   # their truth moves with the rows
    assert len(ca) == len(cb) == 3
    for x, y in zip(ca, cb):                             # the step error, ln(fitted) - ln(truth), the same
        assert (x.truth is None) == (y.truth is None)
        if x.truth is not None:
            assert y.step == pytest.approx(x.step, abs=1e-9)


@needs_nx
def test_a_curve_takes_the_absorbers_out_of_a_detector_never_a_monitor(nx):
    """Alignment's curves (Experiment.curve): a detector's column x 1/T(n) (NX scan 5, an a2scan at #A 52, has no
    Absorber column: the scan's #A for every point); a monitor or a clock as recorded."""
    a52 = absorbers.attenuation(nx.absorber_model(5), 52)
    det = nx.curve(5, 'Sample_H', 'Pilatus', monitor='Monc')
    out = nx.curve(5, 'Sample_H', 'Pilatus', monitor='Monc', absorbers_out=True)
    assert np.allclose(out.y, det.y * a52, rtol=1e-12) and np.allclose(out.err, det.err * a52, rtol=1e-12)
    assert out.columns[1].endswith('x 1/T(n)')
    for y in ('Monc', 'Monp', 'Seconds', 'Epoch'):
        assert np.array_equal(nx.curve(5, 'Sample_H', y, absorbers_out=True).y, nx.curve(5, 'Sample_H', y).y), y


@needs_nx
def test_a_burn_follows_the_divisor_frame_by_frame(nx):
    """A burn test's per-frame intensity (NX scan 15's first 8 frames, the moments estimator: a sum, linear in the
    counts) over nothing is the one over Monc times Monc / gain; over Monc the burn is as before, to the bit."""
    pts = list(range(8))
    a = nx.burn(15, points=pts, companion=False, estimator='moments')
    same = nx.burn(15, points=pts, companion=False, estimator='moments', divide_by='Monc')
    b = nx.burn(15, points=pts, companion=False, estimator='moments', divide_by='none')
    ya, yb = np.asarray(a.values['intensity'][0], float), np.asarray(b.values['intensity'][0], float)
    assert np.array_equal(np.asarray(same.values['intensity'][0], float), ya)
    monc = np.asarray(nx.scans[15].columns['Monc'], float)[list(a.points)]
    g = divisor.gain(nx.scans[15].parameters, 'Monc', True)[0]
    assert np.allclose(yb / ya, monc / g, rtol=1e-9)


@needs_nx
def test_the_timeline_height_fits_follow_the_divisor(nx):
    from lss_core import timeline
    a = timeline.build(nx)
    b = timeline.build(nx, divide_by='none')
    assert a.heights and len(a.heights) == len(b.heights)
    h = next(x for x in b.heights if x.y is not None)
    assert np.allclose(h.y, np.asarray(nx.scans[h.scan].columns['Pilatus'], float))     # counts: nothing divided
    ha = next(x for x in a.heights if x.scan == h.scan)
    m = np.asarray(nx.scans[h.scan].columns['Monc'], float)
    assert np.allclose(ha.y, np.asarray(nx.scans[h.scan].columns['Pilatus'], float) / m * m.mean())


def test_a_height_scan_with_no_monitor_is_its_counts():
    from lss_core import dose
    cols = {'sh': [0.0, 1.0, 2.0], 'Pilatus': [100.0, 400.0, 900.0], 'Monc': [2.0, 2.0, 2.0]}
    x, y, s = dose.height_scan_data(cols, monitor=None)
    x2, y2, s2 = dose.height_scan_data(cols)
    assert np.allclose(y, [100.0, 400.0, 900.0]) and np.allclose(y2, y / 2.0) and np.allclose(s2, s / 2.0)


def test_the_recipes_name_the_divisor_and_the_absorbers_only_away_from_the_defaults():
    from lss_core import burn, dynamics
    assert 'divide_by' not in dynamics.recipe([3], dose='photons') and 'absfac' not in dynamics.recipe([3])
    r = dynamics.recipe([3], dose='photons', divide_by='time', absfac=1.0, monitor_gain=False)
    assert "divide_by='time'" in r and 'absfac=1.0' in r and 'monitor_gain=False' in r
    f = burn.fluorescence_script([3], window=(5.0, 6.0), divide_by='none', absfac=1.0)
    assert "divide_by='none'" in f and 'absfac=1.0' in f


def _exafs_set(tmp_path):
    import test_exafs as tx
    return tx, tx._write(str(tmp_path / 'ex'), scans=(1,))


def test_exafs_divides_by_the_global_choice_and_its_checks_keep_monc(tmp_path):
    """EXAFS no exception (the owner): I0 is the divisor. Over nothing mu is the line's counts (I0 1), over the count
    time per real second, per incident photon at each point's own energy (Monc's photons per count change across the
    edge); the synthetic scan has no Monp column (Monb), which is said. Over Monc, as before, to the bit."""
    from lss_core import exafs, flux
    tx, path = _exafs_set(tmp_path)
    exp = Experiment(path)
    win = (tx.LINE_KEV - 0.2, tx.LINE_KEV + 0.2)
    kw = dict(window=win, errors='legacy', monitor_gain=False)
    a = exafs.exafs(exp, [1], **kw)
    assert np.array_equal(exafs.exafs(exp, [1], divide_by='Monc', **kw).rows, a.rows)
    kw.pop('errors')
    n = exafs.exafs(exp, [1], divide_by='none', **kw)
    t = exafs.exafs(exp, [1], divide_by='time', **kw)
    real = np.array([p['Time'][1] for _s, _n, _d, p in exp.spectra([1])], float)
    assert np.allclose(n.rows[:, 1], 1.0) and np.allclose(n.rows[:, 3], a.rows[:, 3] * a.rows[:, 1], rtol=1e-12)
    assert np.allclose(t.rows[:, 1], real) and np.allclose(t.rows[:, 3], a.rows[:, 3] * a.rows[:, 1] / real,
                                                           rtol=1e-12)
    with pytest.raises(ValueError, match='record only Monc'):
        exafs.exafs(exp, [1], divide_by='Monp', **kw)
    ph = exafs.exafs(exp, [1], window=win, per_photon=True)
    gain = exp.scans[1].parameters['MoncGain']
    rates = [float(d['Monc']) / float(p['Time'][1]) for _s, _n, d, p in exp.spectra([1])]
    f = np.array([flux.photon_factor(gain, e, r)[0] for e, r in zip(tx.E, rates)])
    assert np.allclose(ph.rows[:, 3] / a.rows[:, 3], f, rtol=1e-9)        # per point: not one factor for the scan
    # #936: Monc's dark rate subtracted at each point's own rate, as Fluorescence and the cuts do (the option, on by
    # default); off, the factor as before #936
    f0 = np.array([flux.photon_factor(gain, e, None)[0] for e in tx.E])
    off = exafs.exafs(exp, [1], window=win, pre=PreReduction(by='photons', photons_dark=False))
    assert np.allclose(off.rows[:, 3] / a.rows[:, 3], f0, rtol=1e-9)
    assert f0.max() / f0.min() > 1.01
    assert n.scans == t.scans == a.scans                 # the beam checks and the monitor rule: Monc's, the same points


@needs_nx
def test_the_absorbers_stay_in_where_their_factor_is_not_known(nx, monkeypatch):
    """Above 15 keV the foils are not known: with the absorbers in, ``absorber_model`` refuses (give absfac=), as every
    reduction that takes them out by default always has. Reflectivity, whose R does not depend on them (I57), keeps
    such a scan's absorbers in and says so; a curve keeps the column and says so; a scan with no #A has none."""
    real = nx.absorber_model

    def unknown(scan, calibrated_foils=True):
        if scan == 7:
            raise ValueError('scan 7 has absorber 31 in, and its factor is not known (30 keV): give absfac=')
        return real(scan, calibrated_foils)
    monkeypatch.setattr(nx, 'absorber_model', unknown)
    monkeypatch.setenv('LSS_READER_STEP_ERROR', 'sandwich')
    with pytest.raises(ValueError, match='give absfac'):
        nx._absorber_factors([6, 7])
    why = {}
    fac = nx._absorber_factors([6, 7], why)
    assert fac[7] == 1.0 and fac[6] > 1e6 and 'not known' in why[7]
    a = nx.reflectivity([6, 7])
    b = nx.reflectivity([6, 7], absorbers_out=True)
    assert np.allclose(b.ref[:, 1:3], a.ref[:, 1:3], rtol=1e-12)
    assert any('scan 7: its absorbers kept in' in str(t) for _j, t in b.notes)
    assert np.allclose(b.per_scan[7][:, 1:], a.per_scan[7][:, 1:], rtol=1e-12, equal_nan=True)
    monkeypatch.setattr(nx, 'absorber_model', lambda scan, calibrated_foils=True: unknown(7))
    c = nx.curve(5, 'Sample_H', 'Pilatus', monitor='Monc', absorbers_out=True)
    assert 'absorbers in: factor not known' in c.columns[1]
    assert np.array_equal(c.y, nx.curve(5, 'Sample_H', 'Pilatus', monitor='Monc').y)
