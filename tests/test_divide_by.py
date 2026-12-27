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
