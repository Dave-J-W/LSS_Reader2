"""Pre-reduction stage 4 (#936): the Vortex chain on the EXAFS template, its decisions made options (the owner,
2026-12-31: "make them options that can be toggled on and off. If it applies across a data type, like fluorescence,
then put it in the tabs we've already made for each data type"). In the Vortex section of PreReduction:
``slow_points_out`` (the points of a Monc below 2000 counts/s left out and said, as EXAFS always did) and
``empty_window_one_count`` (an empty window's error one count's, as EXAFS's); in the divisor's section
``photons_dark`` (per photon, Monc's dark rate subtracted, as Fluorescence and the cuts always did). All on by default:
the template's; off gives a path its old behaviour back.
"""
import numpy as np

from lss_core import exafs, prereduce
from lss_core.experiment import Experiment
from lss_core.fitcore import fluorescence as fluo
from lss_core.prereduce import PreReduction as P
from test_exafs import ABSORBER, BOX, E, _write_line


def test_fluorescence_leaves_a_slow_point_out_unless_the_option_is_off(tmp_path):
    """The synthetic scan's last point was aborted: its Monc counted 10 in 2 s. Before #936 Fluorescence kept it
    unless the monitor rule ran; now it leaves it out and says so, as EXAFS does; the option off keeps it."""
    exp = Experiment(_write_line(str(tmp_path), last_empty=True))
    out = exp.fluorescence([1], window=BOX, errors='legacy', monitor_gain=False)
    assert len(out.rows) == len(E) and len(out.spectra) == len(E)
    assert out.doubt_notes == ['1 point whose Monc counted below 2000 counts/s (a beam off or slow) left out']
    kept = exp.fluorescence([1], window=BOX, errors='legacy', pre=P(gain=False, slow_points_out=False))
    assert len(kept.rows) == len(E) + 1 and kept.doubt_notes is None
    assert np.array_equal(np.asarray(kept.rows)[:-1], np.asarray(out.rows))     # the other points as they were
    plain = Experiment(_write_line(str(tmp_path / 'plain')))
    assert plain.fluorescence([1], window=BOX, errors='legacy').doubt_notes is None   # nothing slow: nothing said


def test_an_empty_window_gets_one_counts_error_unless_the_option_is_off(tmp_path):
    """The aborted point's window held no count: before #936 Fluorescence gave it 0 with error 0; now one count's
    error, real/live x A(n) x gain / M, as EXAFS gives (the option off: 0 again)."""
    exp = Experiment(_write_line(str(tmp_path), last_empty=True))
    on = exp.fluorescence([1], window=BOX, errors='legacy', pre=P(gain=False, slow_points_out=False))
    off = exp.fluorescence([1], window=BOX, errors='legacy',
                           pre=P(gain=False, slow_points_out=False, empty_window_one_count=False))
    _s, _n, data, par = exp.spectra([1])[-1]
    a = fluo.absorber_factor(exp.absorber_model(1), ABSORBER)
    assert on.rows[-1][3] == 0 and on.rows[-1][4] == fluo.real_live(par) * a * 1.0 / float(data['Monc'])
    assert off.rows[-1][3] == 0 and off.rows[-1][4] == 0
    assert [r[4] for r in on.rows[:-1]] == [r[4] for r in off.rows[:-1]]        # a window with counts: unchanged
    e_on = exafs.exafs(exp, [1], window=BOX, errors='legacy', monitor_gain=False, min_monitor_cps=0)
    assert e_on.rows[-1, 3] == 0 and e_on.rows[-1, 4] > 0                     # EXAFS's floor, the template


def test_exafs_takes_the_vortex_options_from_the_object(tmp_path):
    exp = Experiment(_write_line(str(tmp_path), last_empty=True))
    dflt = exafs.exafs(exp, [1], window=BOX, errors='legacy', monitor_gain=False)
    assert len(dflt.rows) == len(E)                                           # the slow point out, as always
    kept = exafs.exafs(exp, [1], window=BOX, errors='legacy', pre=P(gain=False, slow_points_out=False))
    assert len(kept.rows) == len(E) + 1 and kept.rows[-1, 4] > 0              # kept, with one count's error
    bare = exafs.exafs(exp, [1], window=BOX, errors='legacy',
                       pre=P(gain=False, slow_points_out=False, empty_window_one_count=False))
    assert bare.rows[-1, 4] == 0                                              # the floor off
    assert np.array_equal(bare.rows[:-1], kept.rows[:-1])


def test_an_option_off_is_named_in_a_recipe():
    for p in (P(slow_points_out=False), P(empty_window_one_count=False), P(by='photons', photons_dark=False)):
        assert not p.keywords_say_all()
        kw, extra = prereduce.recipe(p, absfac=None, monitor_gain=True, per_photon=False, divide_by=None)
        assert extra == 'pre=' + p.script() and p.changes() and 'PreReduction(' in extra
    assert P().keywords_say_all() and 'slow' in P(slow_points_out=False).describe()


def test_an_exafs_file_says_what_i0_is(tmp_path):
    """#936 (found by stage 6's tracing): a saved EXAFS file said "I0: the monitor (gain-corrected)" and its command
    line named no divisor, whatever I0 was; both say it now, through recut and merge too."""
    exp = Experiment(_write_line(str(tmp_path)))
    plain = exafs.exafs(exp, [1], window=BOX)
    assert plain.i0 == exafs.I0_DEFAULT and 'I0=' not in plain.command           # the default: as before
    timed = exafs.exafs(exp, [1], window=BOX, divide_by='time')
    assert timed.i0.startswith("the spectrum's real time") and timed.command.endswith(', I0=real time')
    assert timed.merge().i0 == timed.i0 and timed.recut(0).i0 == timed.i0
    path = str(tmp_path / 'timed.dat')
    timed.merge().save(path)
    with open(path, encoding='utf-8') as f:
        text = f.read()
    assert "I0: the spectrum's real time (counts per second)" in text and 'I0: the monitor' not in text
    assert exafs.i0_words(per_photon=True)[1] == 'Monc photons' and exafs.i0_words(monitor_gain=False)[1]
