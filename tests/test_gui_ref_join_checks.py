"""#231 (the core is lss_core.joinchecks, #230; PHYSICS_ISSUES P29): the Ref
Patch checks each join and changes nothing. A slit-change join whose step
against the truth is about -ln(Monc/Monp) says "the monitor's step (P29)"; a
step far off the truth, or a slope change across the join, is flagged; the why
is in the join table's tooltip (rule 9), and the patch says so once in
Messages."""
import math

import numpy as np
import pytest

import sweep

pytestmark = pytest.mark.gui

Q_A = np.linspace(0.05, 0.11, 13)
Q_B = np.linspace(0.09, 0.15, 13)


def _scan(q, slope=-40.0, level=1.0):
    r = level * np.exp(slope * q)
    return np.column_stack([q, r, 0.002 * r])


def _checks(w, mon, step, slope_b=-40.0, slits=True):
    w.scanqzframe = {1: _scan(Q_A), 2: _scan(Q_B, slope_b, 0.3)}
    w.refScale = {1: 1.0}
    pa, pb = {'S1T': 0.1, 'Absorber': 2}, {'S1T': 0.2 if slits else 0.1, 'Absorber': 1}
    known = (0.3, 0.005)
    return w.refJoinChecks(1, 2, (0.3 * math.exp(step), 0.0015), known, mon, pa, pb)


def test_a_p29_join_says_the_step_is_the_monitors(window, recorder):
    ck = _checks(window, 1.5, -math.log(1.5))
    assert ck['p29'] is True and ck['slits'] == ['S1'] and ck['truth'] == 'foils'
    assert ck["q"] == [pytest.approx(0.09), pytest.approx(0.11)] and not ck['slope_flagged']
    (tag, why), = window.refCheckTags(ck)
    assert 'P29' in tag and 'Monc missed part of the beam' in why and 'x1.50' in why
    assert recorder.exceptions == []


def test_monc_that_followed_the_slits_is_no_flag(window, recorder):
    ck = _checks(window, 1.5, 0.002)                    # the step is the foils', Monc followed (NX's joins)
    assert ck['p29'] is False and window.refCheckTags(ck) == []
    ck = _checks(window, 1.5, -math.log(1.5), slits=False)      # no slit moved: not judged
    assert ck['p29'] is None
    ck = _checks(window, 1.0, 0.25)                     # far off the foils, not the monitor's
    (tag, why), = window.refCheckTags(ck)
    assert ck['p29'] is None and 'off the foils' in tag and 'not the monitor' in why
    assert recorder.exceptions == []


def test_a_slope_change_is_flagged(window, recorder):
    ck = _checks(window, 1.0, 0.0, slope_b=-30.0)
    assert ck['slope_flagged'] and ck['slope_z'] > 3
    assert any(t.startswith('slope changes') for t, _ in window.refCheckTags(ck))
    assert recorder.exceptions == []


def test_the_patch_keeps_the_checks_and_reports_once(loaded, qapp, recorder):
    w = loaded
    w.prefs['auto_save'] = False
    sweep._select_scans(w, qapp, [0, 1])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    w.uirefpatch.nextPushButton.click()
    qapp.processEvents()
    (row,) = w.refResultJoins
    ck = row['checks']
    assert ck['q'][0] < ck['q'][1] and set(ck) >= {'p29', 'slope_z', 'slits', 'step', 'monitor'}
    # three P29 joins and a slope change, as a run where Monc missed the slits: the run's verdict comes once
    p29 = dict(ck, p29=True, step=-math.log(1.4), monitor=1.4, truth='foils', slits=['S1'], z=-40.0,
               slope_flagged=False)
    w.refResultJoins = [dict(row, join=k + 1, checks=dict(p29)) for k in range(3)]
    w.refResultJoins.append(dict(row, join=4, checks=dict(ck, p29=None, z=None, slope_flagged=True, slope_z=5.0)))
    recorder.messages.clear()
    w.refJoinCheckReport()
    text = ' '.join(recorder.messages)
    assert 'join 1' in text and 'P29' in text and 'slope changes (z +5.0)' in text
    assert 'Monc missed part of the added beam at slit changes' in text
    recorder.messages.clear()
    w.refJoinCheckReport()
    assert not any('at slit changes' in m for m in recorder.messages)        # the run's verdict once per file
    w.updateRefPlotData()
    assert 'slope' in w.refFlagMarks and len(w.refFlagMarks['slope']) >= 1
    w.refResultJoins = [dict(row, checks={})]                              # an old row without checks
    w.refJoinCheckReport()
    w.updateRefPlotData()
    assert recorder.exceptions == []


def test_a_moved_sample_is_flagged_and_its_height_is_not(window, recorder):
    """#375: a join where Sample_X moved says so (the beam on another spot); Sample_H, which follows the angle, does
    not count."""
    window.scanqzframe = {1: _scan(Q_A), 2: _scan(Q_B, -40.0, 0.3)}
    window.refScale = {1: 1.0}
    pa = {'S1T': 0.1, 'Absorber': 2, 'Sample_X': 3.0, 'Sample_H': 0.1}
    ck = window.refJoinChecks(1, 2, (0.3, 0.0015), (0.3, 0.005), 1.0, pa, dict(pa, Sample_X=5.0, Sample_H=0.4))
    assert ck['moved'] == {'Sample_X': pytest.approx(2.0)}
    tags = dict(window.refCheckTags(ck))
    assert 'sample moved' in tags and 'Sample_X +2' in tags['sample moved'] and 'Sample_H is not counted' in tags['sample moved']
    ck = window.refJoinChecks(1, 2, (0.3, 0.0015), (0.3, 0.005), 1.0, pa, dict(pa, Sample_H=0.4))
    assert ck['moved'] == {} and 'sample moved' not in dict(window.refCheckTags(ck))
    assert recorder.exceptions == []
