"""lss_core.monitordoubt (#601): the monitor rule for every technique, its two witnesses and their known faults.

Known truth: series built from a beam on the sample (F), Monp reading the beam upstream of S1 (B), Monc reading F
except where it misreads, and a detector witness reading the sample's flux over Monc. The cases are the faults each
witness knows (the module docstring), the hardware it must not mistake for a fault (a slit change between scans),
and the beam moving on S1, which Monc reads right and Monc/Monp alone cannot tell from a misreading. The real-data
tests are ``tests/test_real_monitor_doubt.py`` (private, rule 16).
"""
import numpy as np
import pytest

from lss_core import monitordoubt as md

N = 40
X = np.linspace(6.0, 6.4, N)


def _series(seed=0, monc_noise=0.002, monp_noise=0.0005, wit_noise=0.005, trend=0.0):
    """(Monc rate, Monp rate, witness) of a steady series: the beam B, a smooth trend of Monc/Monp (the deflector,
    ``trend`` over the series), and noise on each."""
    rng = np.random.default_rng(seed)
    beam = 2e5 * np.ones(N)
    monp = beam * np.exp(monp_noise * rng.standard_normal(N))
    on_sample = 0.5 * beam * np.exp(trend * ((X - X[0]) / np.ptp(X)) ** 2)      # what passes S1
    monc = on_sample * np.exp(monc_noise * rng.standard_normal(N))
    wit = (on_sample / monc) * np.exp(wit_noise * rng.standard_normal(N))       # the sample's flux over Monc
    return monc, monp, wit


def _reasons(d, level, settings=None):
    out, why = d.out(level, settings=settings)
    return {int(k): str(why[k]) for k in np.flatnonzero(out)}


def test_settings_from_the_preference():
    """The preference ``monitor_doubt`` sets the level, the tests used and every threshold; a key that is unknown, or
    whose value has the wrong type or is out of range, keeps the default; {} and None are the defaults (level 1 since 2026-12-15, the owner's)."""
    s = md.Settings.from_prefs({})
    assert s == md.Settings() == md.as_settings(None) == md.as_settings({}) and s.level == 1 == md.LEVEL
    s = md.Settings.from_prefs({'level': 3, 'tests': ['ratio', 'step', 'nonsense'], 'ratio_step': 0.05,
                                'neighbours': 4, 'beam': -1, 'drift': 'x', 'unknown': 1})
    assert s.level == 3 and s.tests == ('step', 'ratio') and s.ratio_step == 0.05 and s.neighbours == 4
    assert s.beam == md.Settings().beam and s.drift == md.Settings().drift
    assert md.Settings.from_prefs({'level': 7}).level == 1 and md.Settings.from_prefs({'level': True}).level == 1
    assert md.Settings.from_prefs({'monitor_doubt': {'level': 3}, 'burn': {}}).level == 3     # the whole prefs dict
    assert md.Settings.from_prefs(s.as_dict()) == s and md.as_settings(s) is s
    assert md.Settings().as_dict()['tests'] == list(md.TESTS)


def test_the_line_through_neighbours_keeps_to_its_segment():
    """``local_deviation`` draws each point's line through neighbours of its own hardware segment only: a level that
    changes at a slit change is no deviation."""
    v = np.where(np.arange(N) < 20, 1.0, 1.5)
    d_one = md.local_deviation(v, X)
    d_seg = md.local_deviation(v, X, segment=(np.arange(N) >= 20).astype(int))
    assert np.nanmax(np.abs(d_one[18:22])) > 0.1 and np.allclose(d_seg, 0.0, atol=1e-12)


def test_monc_against_monp_and_the_detector_verdict():
    """A ratio step is Monc moving against Monp. The detector confirms a misreading (it stands off the other way),
    vetoes the beam moving on S1 (it followed Monc), or cannot say (no witness there): level 1 leaves out the
    confirmed ones, level 2 all but the vetoed, level 3 all."""
    monc, monp, wit = _series()
    monc[10] *= 1.08
    wit[10] /= 1.08                     # Monc read 8 % high: the witness over it reads low
    monc[20] *= 0.92                    # the beam dipped on S1: Monc read it, the sample saw it ...
    wit[30] = np.nan
    monc[30] *= 0.92                    # ... and here no witness can say which
    d = md.judge(X, monc, monp, wit)
    assert _reasons(d, 1) == {10: 'ratio'}
    assert _reasons(d, 2) == {10: 'ratio', 30: 'ratio'}
    assert _reasons(d, 3) == {10: 'ratio', 20: 'ratio', 30: 'ratio'}
    assert list(np.flatnonzero(d.kept_by_detector())) == [20]
    v = d.verdict(d.d_ratio, d.step * d.sigma, d.sigma)
    assert v[10] == 1 and v[20] == -1 and v[30] == 0
    # without Monp nothing of this is seen: #559's step needs a Monc drop and a witness that does not follow
    d0 = md.judge(X, monc, None, wit)
    assert _reasons(d0, 2) == {} and _reasons(d0, 3) == {20: 'drop', 30: 'drop'}


def test_a_noisy_witness_does_not_decide():
    """The detector decides only where its scatter is a quarter of the step or less: a witness scattering 3 % neither
    confirms nor vetoes a 6 % step, which level 2 then leaves out."""
    monc, monp, wit = _series(wit_noise=0.03, seed=2)
    monc[20] *= 0.94
    d = md.judge(X, monc, monp, wit)
    assert d.sigma > 0.25 * 0.06
    assert d.verdict(d.d_ratio, d.step * d.sigma, d.sigma)[20] == 0
    assert _reasons(d, 2).get(20) == 'ratio' and 20 not in _reasons(d, 1)


def test_the_beam_changing_during_a_point():
    """The beam itself (Monp) fell 30 % mid-count, Monc and the detector with it: left out at level 2 (``beam``, 10 %
    or more); a 5 % change only at level 3 (2 %). A level that steps between points is not a change mid-count."""
    monc, monp, wit = _series()
    for k, f in ((15, 0.70), (25, 0.95)):
        monc[k] *= f
        monp[k] *= f
    d = md.judge(X, monc, monp, wit)
    assert _reasons(d, 2) == {15: 'beam'}
    assert _reasons(d, 3) == {15: 'beam', 25: 'beam'}
    assert _reasons(d, 1) == {}
    monc, monp, wit = _series()
    monc[20:] *= 0.8                     # the beam's level steps between two points (the undulator's gap moved):
    monp[20:] *= 0.8                     # every point counted a steady beam, and divides out
    d = md.judge(X, monc, monp, wit)
    assert _reasons(d, 2) == {} and 'beam' not in _reasons(d, 3).values()   # level 3's 'drop' is #559's strict


def test_a_dump_just_before_the_beam_went_off():
    """#831: the beam fell to a quarter during point 3, then went off (Monc below 2000 counts/s). Only three points
    with beam on stand beside the dump, so each of their lines (three neighbours) held it: they read 0.5 to 0.9 (ln)
    off, the beam test took the dump for a step and kept it. Each line is now kept clear of the larger excursions
    beside it: the dump is left out at level 2, and the good points read no deviation of their own (too few
    neighbours once the dump leaves their lines). Level 1, which runs no beam test, is unchanged. Monc's own line
    (level 3's 'drop') is bent the same way and is left as it is: it also feeds level 1's step test (#831)."""
    monc, monp, wit = _series()
    monc[3] *= 0.24
    monp[3] *= 0.24
    monc[4:] = 70.0                     # counts/s: the beam off
    monp[4:] = 70.0
    on = monc >= md.MIN_MONITOR_CPS
    d = md.judge(X, np.where(on, monc, np.nan), np.where(on, monp, np.nan), None)
    d.off = ~on
    assert 3 in _reasons(d, 2) and _reasons(d, 2)[3] == 'beam'
    assert not ({0, 1, 2} & set(_reasons(d, 2)))
    assert 'beam' not in {_reasons(d, 3).get(k) for k in (0, 1, 2)}    # level 3's 'drop' reads Monc's own line: #831
    assert np.all(np.isnan(d.d_beam[:3])) and d.d_beam[3] == pytest.approx(np.log(0.24), abs=0.01)
    assert md.local_deviation(np.where(on, monp, np.nan), X)[2] > 0.5      # as it was: the dump bent their lines
    assert {k for k in _reasons(d, 1) if k < 4} == set()


def test_one_excursion_among_ten_neighbours_is_judged_as_before():
    """#831: a line of five neighbours or more takes one excursion in its stride and is left as it was, to the bit:
    only lines of three or four neighbours are kept clear of the larger excursions in them."""
    monc, monp, wit = _series()
    monc[15] *= 0.70
    monp[15] *= 0.70
    np.testing.assert_array_equal(md.excursion_deviation(monp, X), md.local_deviation(monp, X))
    d = md.judge(X, monc, monp, wit)
    assert _reasons(d, 2) == {15: 'beam'}


def test_glitches_across_a_set():
    """A beam dip at the same energy in two of three scans is a glitch: every scan's point there is left out at level
    2, the third scan's too; a dip in one scan of three is not."""
    sets = {}
    for i in range(3):
        monc, monp, wit = _series(seed=10 + i)
        if i < 2:
            monc[17] *= 0.95
            monp[17] *= 0.95            # a monochromator glitch: the beam dips, both monitors see it
        if i == 2:
            monc[30] *= 0.95
            monp[30] *= 0.95            # a dip in one scan only
        sets[i] = md.judge(X, monc, monp, wit)
    found = md.mark_glitches(sets, 0.002)
    assert found == [pytest.approx(X[17])]
    for i in range(3):
        assert _reasons(sets[i], 2) == {17: 'glitch'}, i
    assert md.mark_glitches({0: sets[0]}, 0.002) == []          # one scan alone: no glitch


def test_the_detector_alone_jumping_at_one_point():
    """The witness jumps 20 % at one point while Monc and Monc/Monp hold: the sample or the detector hiccupped
    (``spike``, level 2). A level change of the witness that stays (a real change), or one inside ``real``, is not a
    spike."""
    monc, monp, wit = _series()
    wit[12] *= 1.2
    d = md.judge(X, monc, monp, wit)
    assert _reasons(d, 2) == {12: 'spike'} and _reasons(d, 1) == {}
    w2 = wit.copy()
    w2[12] /= 1.2
    w2[25:] *= 1.5                      # the witness changes for real from here on
    assert _reasons(md.judge(X, monc, monp, w2), 2) == {}
    real = np.zeros(N, bool)
    real[10:15] = True
    assert _reasons(md.judge(X, monc, monp, wit, real=real), 2) == {}


def test_an_empty_detector_and_the_beam_off():
    """A point whose detector recorded nothing (``empty``) is left out from level 1; so is one whose beam was off
    (``off``, set by ``scan_doubt``: Monc below the owner's 2000 counts/s)."""
    monc, monp, wit = _series()
    empty = np.zeros(N, bool)
    empty[5] = True
    d = md.judge(X, monc, monp, wit, empty=empty)
    d.off = np.arange(N) == 6
    assert _reasons(d, 1) == {5: 'empty', 6: 'off'} == _reasons(d, 2)
    assert _reasons(d, 0) == {}


def test_a_slow_drift_of_monc_against_monp():
    """Monc/Monp falls 15 % over the last 10 points. Where the witness follows Monc (the beam walking on S1), level
    2 keeps them and level 3 leaves them out; with no witness to say, level 2 leaves out those past 10 %. A smooth
    trend of 20 % over the series (the deflector along a reflectivity scan) is no drift."""
    monc, monp, wit = _series(trend=0.2)
    assert _reasons(md.judge(X, monc, monp, wit), 3) == {}
    monc, monp, wit = _series()
    ramp = np.ones(N)
    ramp[-10:] = np.linspace(0.985, 0.85, 10)
    monc_w = monc * ramp                # the beam on the sample fell with Monc: the witness follows
    d = md.judge(X, monc_w, monp, wit, wsegment=np.zeros(N, int))
    late = {k for k, r in _reasons(d, 3).items() if r in ('ratio drift', 'drop', 'ratio')}
    assert late and late <= set(range(N - 10, N))
    assert not any(r == 'ratio drift' for r in _reasons(d, 2).values())
    d2 = md.judge(X, monc_w, monp, None)
    flagged = {k for k, r in _reasons(d2, 2).items() if r == 'ratio drift'}
    lr = np.log(ramp)
    assert set(np.flatnonzero(lr < -0.12)) <= flagged <= set(np.flatnonzero(lr < -0.08)), flagged


def test_a_slit_change_between_scans_flags_nothing():
    """Single points taken one after another (``series_doubt``): Monc/Monp jumps 40 % where S1 opened between two
    scans, which is no fault; the same jump with the slits unchanged is a ratio step."""
    class Scan:
        def __init__(self, n, monc, monp, s1):
            self.number = n
            self.command = 'getandsave_mca 10'
            self.columns = {'Monc': np.array([monc]), 'Monp': np.array([monp]), 'Seconds': np.array([1.0]),
                            'Epoch': np.array([10.0 * n])}
            self.parameters = {'S1T': s1, 'S1B': s1, 'MoncGain': 5e-6, 'Absorber': 0}
    rng = np.random.default_rng(3)
    scans = []
    for n in range(24):
        opened = n >= 12
        scans.append(Scan(n, 1e5 * (1.4 if opened else 1.0) * (1 + 0.002 * rng.standard_normal()),
                          2e5 * (1 + 0.0005 * rng.standard_normal()), 0.2 if opened else 0.1))
    d = md.series_doubt(scans)
    assert list(np.unique(d.segment)) == [0, 1] and _reasons(d, 3) == {}
    for sc in scans:
        sc.parameters['S1T'] = sc.parameters['S1B'] = 0.1
    d = md.series_doubt(scans)
    assert list(np.unique(d.segment)) == [0] and 12 in _reasons(d, 2)


def test_hardware_and_the_scans_not_judged():
    """Segments break wherever the hardware key changes (a return to an earlier setting too); a scan of a motor
    that moves the beam path upstream of Monc, or a slit, is an alignment scan and is not judged; the axis of each
    kind of scan."""
    assert list(md.segments(['a', 'a', 'b', 'b', 'a'])) == [0, 0, 1, 1, 2]
    k1 = md.hardware_key({'S1T': 0.1, 'MoncGain': 5e-6, 'Absorber': 2})
    assert k1 == md.hardware_key({'S1T': 0.10000001, 'MoncGain': 5e-6, 'Absorber': 2})
    assert k1 != md.hardware_key({'S1T': 0.11, 'MoncGain': 5e-6, 'Absorber': 2})
    assert md.scan_motors('a2scan  sh -2 -1  oh -1.2 -0.8  20 1') == ('sh', 'oh')
    for c in ('ascan ih -1 1 20 1', 'a2scan s1t 0 1 s1b 0 1 10 1', 'ascan en 9.9 10.1 100 1', 'ascan chi 0 1 2 3'):
        assert md.beam_path_motor(c), c
    for c in ('ascan dth 12 22 18 10', 'a2scan sh -2 -1 oh -1 0 20 1', 'hklscan 0 0 0 0 0.01 0.5 20 1',
              'escan 10 9.9 10.1 1', 'getandsave_mca 10', 'a2scan s4l 0 1 s4r 0 1 10 1'):
        assert not md.beam_path_motor(c) or c.startswith('a2scan s4l'), c

    class Scan:
        number = 1
        command = 'hklscan  0 0  0 0  0.015 0.03  15 10'
        columns = {'H': np.zeros(3), 'K': np.zeros(3), 'L': np.array([0.015, 0.02, 0.03]), 'Monc': np.ones(3)}
    assert md.scan_axis(Scan)[0] == 'L'
    Scan.command = 'ascan dth 12 22 18 10'
    Scan.columns = {'Det_Th': np.arange(3.0), 'Monc': np.ones(3)}
    assert md.scan_axis(Scan)[0] == 'Det_Th'


def test_the_rule_on_replicates():
    """200 seeded series with the owner's noise (Monc/Monp 0.2 %, Monp 0.05 %, the witness 0.5 %) and a 20 % trend of
    Monc/Monp: level 2 leaves out no good point. Three Monc misreadings of 8 % each (up or down) and three beam dips
    on S1 per series: level 2 leaves out nearly every misreading and keeps nearly every dip, the detector telling
    them apart."""
    rng = np.random.default_rng(5)
    false = caught = lost = 0
    for t in range(200):
        monc, monp, wit = _series(seed=100 + t, trend=0.2)
        false += len(_reasons(md.judge(X, monc, monp, wit), 2))
        k = rng.choice(np.arange(6, N - 6), 6, replace=False)
        bad, dip = k[:3], k[3:]
        f = np.where(rng.random(3) < 0.5, 0.92, 1.08)
        monc[bad] *= f
        wit[bad] /= f
        monc[dip] *= 0.92
        out = _reasons(md.judge(X, monc, monp, wit), 2)
        caught += len(set(out) & set(bad.tolist()))
        lost += len(set(out) & set(dip.tolist()))
    assert false == 0, false
    assert caught >= 0.97 * 600 and lost <= 0.03 * 600, (caught, lost)


def test_the_levels_of_559_are_kept():
    """With Monp absent (or its tests off) the levels are #559's: 1 the step at a Monc drop, 2 also a drift over
    10 %, 3 also every Monc drop and a drift over 5 % (``exafs.MonitorDoubt`` keeps the name)."""
    d = md.Doubt(np.arange(9) * 0.01 + 6.3, d_monc=np.array([0, -0.1, -0.1, 0, 0, 0, -0.06, 0, np.nan]),
                 step=np.array([0, 6.0, 1.0, 6.0, 0, 0, 0, 0, 0]),
                 drift=np.array([0, 0.0, 0.0, 0, 0.12, 0.07, 0.0, 0.03, np.nan]), sigma=0.01)
    want = {0: [], 1: [1], 2: [1, 4], 3: [1, 2, 4, 5, 6]}
    only = md.Settings(tests=('step', 'drift', 'drop'))
    for level, idx in want.items():
        assert list(np.flatnonzero(d.out(level)[0])) == idx
        assert list(np.flatnonzero(d.out(level, settings=only)[0])) == idx


def test_the_notes_say_which_and_why():
    """The note names each reason with #559's words for its own tests, and the ratio flags the detector vetoed."""
    why = np.array(['', 'step', 'ratio', 'beam', 'drift', ''], dtype=object)
    text = md.note('scan 4', why, level=2, witness='the elastic', drift_where=' on its side of the edge', kept=2)
    assert text.startswith('scan 4: 4 points left out where Monc and the detector disagreed (level 2, drifts): '
                           '1 where Monc dropped and the elastic over it stood more than 4 sigma off its neighbours; '
                           '1 where the elastic over Monc drifted more than 10 % off its line on its side of the edge; '
                           '1 where Monc moved against Monp by 3 % or more; 1 where the beam itself (Monp) changed by '
                           '10 % or more during the point'), text
    assert text.endswith('2 points where Monc moved against Monp kept, the elastic following Monc (the beam moved on '
                         'S1)'), text


def test_the_public_beamtime(tmp_path):
    """The NX school file (public): its reflectivity series has no point the rule leaves out at level 2, so passing
    the preference changes nothing there; its first scans had the beam off, and are said so."""
    from lss_core.experiment import Experiment
    exp = Experiment('sample_data/NX_school/2026sep/20260923')
    rep = exp.monitor_doubt(sorted(exp.scans))
    gone = rep.reasons(2)
    assert gone and set(gone.values()) == {'off'}, gone
    assert not [p for p in gone if p[0] in (6, 7, 8, 9)]
    assert all('beam was off' in n for n in rep.notes(2))
