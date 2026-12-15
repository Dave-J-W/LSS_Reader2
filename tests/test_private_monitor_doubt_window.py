"""The window's Ref Patch takes the monitor rule's preference (#621) on the owner's real data: private data, not in the
repository (AGENTS.md rule 16). Skipped where they are absent.

#621 passes the preference ``monitor_doubt`` (File > Preferences > Monitor doubt, the rule of #601) to the window's
reductions. The window's Ref Patch reads its frames in its own loop and judges them with the core's own function
(``Experiment._reflectivity_doubt``), so on the first private file with a reflectivity series whose frames are all
here (``test_real_monitor_doubt._with_frames``), at the default (``{}``, level 1 since 2026-12-15):

- the points the window leaves out are those ``Experiment.reflectivity(..., monitor_doubt={})`` leaves out;
- where the patch window opens (no repeats to merge), the points it patches per scan are the core's kept points;
- at level 0 the window leaves out nothing.

Nothing here names a file, a scan or a number of the data; a failure says only counts.
"""
import pytest

import sweep
from test_real_monitor_doubt import FILES, _with_frames

pytestmark = [pytest.mark.private, pytest.mark.gui]


def _first_series():
    from lss_core.experiment import Experiment
    for path in FILES:
        try:
            exp = Experiment(path)
        except Exception:                      # noqa: BLE001 (a file the reader cannot open is not this test's)
            continue
        scans = _with_frames(exp, 'rod', 4)
        if len(scans) >= 2:
            return path, exp, scans
    return None


def _press(w, qapp, scans):
    sweep._select_scans(w, qapp, [w.scanRow(s) for s in scans])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()


def _close(w, qapp):
    for name in ('uirefpatch', 'uirefpatchsamescan'):
        d = getattr(w, name, None)
        if d is not None and d.isVisible():
            d.close()
    qapp.processEvents()


@pytest.mark.skipif(not FILES, reason='the private SPEC files are not here')
def test_the_window_ref_patch_leaves_out_what_the_core_does(window, qapp, recorder, tmp_path):
    found = _first_series()
    if found is None:
        pytest.skip('no reflectivity series with its frames here')
    path, exp, scans = found
    w = window
    w.openSpecFile(fname=path)
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    qapp.processEvents()
    w.setPreference('monitor_doubt', {})
    _press(w, qapp, scans)
    assert recorder.exceptions == []
    mine = sorted(w.refDoubtLeftOut)
    r = exp.reflectivity(scans, errors=w.errorModel, method=w.refMethodUsed, monitor_doubt={},
                         saturated='keep' if w.prefs.get('ref_keep_saturated', False) else 'exclude')
    theirs = sorted((int(a), int(b)) for a, b in (r.doubt.left_out() if r.doubt is not None else []))
    assert mine == theirs, ('left out: window %d, core %d, in common %d'
                            % (len(mine), len(theirs), len(set(mine) & set(theirs))))
    opened = getattr(w, 'uirefpatch', None) is not None and w.uirefpatch.isVisible() and not w.refMerged
    if opened and not w.refMaskUsed:          # no stored mask: the kept points are the core's
        for n in r.per_scan:
            have = [int(p) for p in w.refRowPoints.get(n, w.refRowPoints.get(str(n), []))]
            assert sorted(have) == sorted(int(p) for p in r.points[n]), (
                'kept points of the series\' scan %d of %d: window %d, core %d'
                % (sorted(r.per_scan).index(n) + 1, len(r.per_scan), len(have), len(r.points[n])))
    _close(w, qapp)
    w.setPreference('monitor_doubt', {'level': 0})
    _press(w, qapp, scans)
    assert w.refDoubtLeftOut == [] and w.refDoubtGone == []
    _close(w, qapp)
    assert recorder.exceptions == []
