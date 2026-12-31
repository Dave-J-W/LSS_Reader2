"""GID's distance calibration has two options (#937, stage 5 of the pre-reduction refactor #929; the owner, 2026-12-31:
decisions become options). ``GIDParams`` leaves both off, the calibration as it was, so a script or a recipe that does
not name them calibrates as before; the GID page has both on by default (the owner, 2026-12-31: "turn on by default"),
and its recipes name them:

- ``distance_peak_per_monitor``: the calibration's strongest peak is found per monitor alone, the frames' scale left
  out (the absorbers' factor, the gain, per photon);
- ``distance_per_monc``: the distance is calibrated on each frame's Monc count whatever the map divides by.

Each takes a setting out of what the calibration reads and out of its cache key, so a change of that setting reuses
the calibrated distance (15 of a switch's 17 s on NX 11, docs/notes/2026-12-31-prereduce-stage-5-design.md). The
calibration itself is replaced by the no-stale tests' stand-in, which answers with a digest of all it reads (each
level's counts, monitor, scale and geometry), so what it reads is compared exactly and nothing slow is run."""
import dataclasses

import pytest

from lss_core import gid as gidmod
from lss_core.experiment import Experiment
from lss_core.prereduce import PreReduction as P
from test_prereduce_no_stale import SPEC, _AtThePatch, _inputs_calibration, needs_nx

OPTIONS = ('distance_peak_per_monitor', 'distance_per_monc')


def test_the_options_are_off_by_default_and_named_in_a_recipe_only_when_on():
    gp = gidmod.GIDParams()
    assert not gp.distance_peak_per_monitor and not gp.distance_per_monc
    assert not any(o in repr(gp) for o in OPTIONS) and not any(o in gp.changed() for o in OPTIONS)
    for o in OPTIONS:
        on = gidmod.GIDParams(**{o: True})
        assert '%s=True' % o in repr(on) and o in on.changed()


def _inputs(exp, p, **options):
    """(frames, params) Experiment.gid hands the pinhole patch for NX 12 under ``p`` with ``options`` (the patch not
    run)."""
    got = {}

    def stop(frames, params, log=None, progress=None, workers=None):
        got['in'] = (frames, params)
        raise _AtThePatch()
    real = gidmod.pinhole_patch
    gidmod.pinhole_patch = stop
    try:
        exp.gid([12], params=dict(response='beam', distance='calibrate', **options), pre=p)
    except _AtThePatch:
        pass
    finally:
        gidmod.pinhole_patch = real
    return got['in']


def _reads(exp, p, **options):
    """A digest of what the calibration reads for NX 12 under ``p`` and ``options``, the cache emptied first."""
    gidmod._DISTANCE_CACHE.clear()
    return gidmod.patch_distance(*_inputs(exp, p, **options))[1]['inputs']


@needs_nx
def test_per_monc_the_calibration_reads_monc_whatever_is_divided_by(monkeypatch):
    _inputs_calibration(monkeypatch)
    exp = Experiment(SPEC)
    monc = _reads(exp, P(), distance_per_monc=True)
    assert _reads(exp, P(by='Monp'), distance_per_monc=True) == monc
    assert _reads(exp, P(by='time'), distance_per_monc=True) == monc
    assert _reads(exp, P(), distance_per_monc=False) == monc              # Monc: the same calibration either way
    assert _reads(exp, P(by='Monp')) != monc                              # off: each divisor its own, as before


@needs_nx
def test_per_monitor_alone_the_calibration_reads_no_scale(monkeypatch):
    _inputs_calibration(monkeypatch)
    exp = Experiment(SPEC)
    alone = _reads(exp, P(), distance_peak_per_monitor=True)
    assert _reads(exp, P(absorbers=False), distance_peak_per_monitor=True) == alone
    assert _reads(exp, P(by='photons'), distance_peak_per_monitor=True) == alone
    assert _reads(exp, P(calibrated_foils=False), distance_peak_per_monitor=True) == alone
    assert _reads(exp, P(absorbers=False)) != _reads(exp, P())             # off: the scale is read, as before


@needs_nx
def test_a_switch_keeps_the_key_only_for_the_setting_an_option_takes_out():
    exp = Experiment(SPEC)
    monc, monp = _inputs(exp, P(), distance_per_monc=True), _inputs(exp, P(by='Monp'), distance_per_monc=True)
    assert gidmod._distance_key(*monc) == gidmod._distance_key(*monp)
    kept, out = (_inputs(exp, P(absorbers=a), distance_peak_per_monitor=True) for a in (False, True))
    assert gidmod._distance_key(*kept) == gidmod._distance_key(*out)
    # each option keeps only its own setting out: per Monc still reads the scale, per monitor still the divisor
    kept, out = (_inputs(exp, P(absorbers=a), distance_per_monc=True) for a in (False, True))
    assert gidmod._distance_key(*kept) != gidmod._distance_key(*out)
    monc, monp = _inputs(exp, P(), distance_peak_per_monitor=True), _inputs(exp, P(by='Monp'),
                                                                            distance_peak_per_monitor=True)
    assert gidmod._distance_key(*monc) != gidmod._distance_key(*monp)


@needs_nx
def test_the_map_still_divides_by_the_divisor():
    """Per Monc is the calibration's alone: the frames the map is made of keep the divisor's number, each with its
    Monc count beside it (``GIDFrame.monc``)."""
    exp = Experiment(SPEC)
    frames, params = _inputs(exp, P(by='Monp'), distance_per_monc=True)
    monp = exp.scans[12].columns['Monp']
    moncs = exp.scans[12].columns['Monc']
    assert params.distance_per_monc
    for f, m in zip(frames, exp.frames([12], divide_by='Monp')):
        assert f.monitor == m.monitor == float(monp[m.index]) and f.monc == float(moncs[m.index])
    assert [g.monitor for g in gidmod.calibration_frames(frames, params)] == [f.monc for f in frames]


def test_the_gid_page_offers_both_options_on_and_live_with_a_calibrated_distance(qapp, tmp_path):
    """On by default (the owner, 2026-12-31: "turn on by default"); each tick turns its own option off."""
    from expgui import gid as G
    assert all(G.DEFAULTS[o] is True for o in OPTIONS) and set(OPTIONS) <= set(G.MAP_KEYS)
    m = G.GIDModel()
    assert all(m.settings[o] is True for o in OPTIONS)
    page = G.ReducePage(m)
    assert page.peakPerMonitor.objectName() == 'gidReducePeakPerMonitorCheckBox'
    assert page.perMonc.objectName() == 'gidReduceCalibratePerMoncCheckBox'
    page.sync()
    assert page.peakPerMonitor.isEnabled() and page.perMonc.isEnabled()
    assert page.peakPerMonitor.isChecked() and page.perMonc.isChecked()
    page.perMonc.setChecked(False)
    assert m.settings['distance_per_monc'] is False and m.settings['distance_peak_per_monitor'] is True
    page.peakPerMonitor.setChecked(False)
    assert m.settings['distance_peak_per_monitor'] is False
    m.settings['distance'] = 'header'
    page.sync()
    assert not page.peakPerMonitor.isEnabled() and not page.perMonc.isEnabled()
    page.deleteLater()
