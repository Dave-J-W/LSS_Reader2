"""The monitor rule's preference in every reduction of the window and the Experiment layout (#621).

#601 built the rule (``lss_core.monitordoubt``) into the core's reductions and File > Preferences > Monitor doubt,
which writes the preference ``monitor_doubt``. #621 passes that preference to the window's and the layout's
reductions, writes it into their recipes in full (every key of ``monitordoubt.Settings``, so that a later change of a
default does not change how a saved result remakes) so that ``lss_core.live`` remakes the same points, and says in
Messages (the layout: its notices) which points were left out and why.

Known truth: a synthetic reflectivity set (``synthetic.xrr_images``) whose second scan has one point where Monc read
10 % low and Monp did not (the frames hold the counts of the true beam): Monc/Monp steps there and the detector over
Monc rises the other way, which the rule leaves out at level 2 and keeps at level 0. (The default is level 1 since
2026-12-15, the owner's; the frames' boxes do not decide this dip, so level 1 keeps it: these tests set level 2.) Elsewhere a
substituted rule (``_Stub``, in place of ``Experiment.monitor_doubt`` or ``Experiment._reflectivity_doubt``, so the
window and the core's remake both take it) leaves one known point out at every level but 0. The recipe-text goldens
of the other reductions are tests/test_fitlines_window.py and tests/test_gid_script_window.py.
"""
import dataclasses

import numpy as np
import pytest

import gidkeep
import sweep
import synth

STUB = "the test's stub"


def _full(pref):
    """The rule's settings as a recipe writes them for the preference ``pref``."""
    from lss_core import preferences
    return preferences.monitor_doubt({'monitor_doubt': pref})


class _Stub:
    """A monitordoubt.Report in shape: leaves the (scan, point) pairs ``gone`` out at every level but 0, with a note
    naming each."""

    def __init__(self, settings, gone):
        from lss_core import monitordoubt as md
        self.settings = md.as_settings(settings)
        self.gone = sorted(gone) if self.settings.level else []

    def reasons(self, level=None):
        return {p: STUB for p in self.gone}

    def left_out(self, level=None):
        return list(self.gone)

    def keep(self, scan, n, level=None):
        return [k for k in range(n) if (scan, k) not in self.gone]

    def notes(self, level=None):
        return ['scan %d: point %d left out (%s)' % (s, p, STUB) for s, p in self.gone]


def _stub_rule(monkeypatch, gone):
    """Experiment.monitor_doubt (the fluorescence, GID and burn reductions', the window's and the core's) replaced
    by a _Stub leaving ``gone`` out of the scans judged."""
    from lss_core.experiment import Experiment

    def judge(self, scans, monitor_doubt=None, witness='auto'):
        mine = {int(s) for s in scans}
        return _Stub(monitor_doubt, [g for g in gone if g[0] in mine])
    monkeypatch.setattr(Experiment, 'monitor_doubt', judge)


def _dip_set(root):
    """(SPEC path, scans, (scan, point) of the dip): three scans of a bare water curve, the middle of the second
    scan's points with Monc 10 % low."""
    from synthetic import xrr, xrr_images as xi, xrr_scans as xs
    plan = xs.chain_plan([(0.015, 0.06, 0.0025), (0.05, 0.28, 0.005), (0.26, 0.4, 0.01)], overlap=3)
    d = xs.measure(xrr.bare_water(), plan, seed=5)
    scans = sorted(d.scans)
    r = d.scans[scans[1]]
    k = len(r.qz) // 2
    r.monc[k] = np.round(0.9 * r.monc[k])
    return xi.render(d, root, 'xrr'), scans, (scans[1], k)


def _set_pref(value):
    from lss_core import preferences
    p = preferences.load()
    p['monitor_doubt'] = value
    assert preferences.save(p) is None


def test_the_preference_as_reductions_take_it():
    """A reduction takes the rule's settings in full (Settings.as_dict: the level, the tests and every threshold at
    today's values), the defaults too, so that a recipe holds them all and a later change of a default cannot change
    how a saved result remakes; an unreadable value is the default's."""
    from lss_core import monitordoubt as md
    from lss_core import preferences
    full = md.Settings().as_dict()
    assert set(full) == {f.name for f in dataclasses.fields(md.Settings)}
    assert preferences.monitor_doubt({'monitor_doubt': {}}) == full
    assert preferences.monitor_doubt({}) == full
    assert preferences.monitor_doubt({'monitor_doubt': full}) == full
    assert preferences.monitor_doubt({'monitor_doubt': {'level': 0}}) == dict(full, level=0)
    assert preferences.monitor_doubt({'monitor_doubt': {'level': 3, 'beam': 0.2}}) == dict(full, level=3, beam=0.2)
    assert preferences.monitor_doubt({'monitor_doubt': {'level': 9}}) == full        # out of range: the default
    assert md.as_settings(_full({'level': 1})) == md.Settings.from_prefs({'level': 1})
    _set_pref({'level': 1})
    assert preferences.monitor_doubt() == dict(full, level=1)                          # read from the file


def test_the_core_and_old_recipes_on_the_dip(tmp_path):
    """The rule leaves the dip out at level 2 and keeps it at level 0, and at the default, level 1, which the detector
    does not confirm it to; a recipe without monitor_doubt= (written before #621) is remade without the rule, as it
    was made."""
    from lss_core import live
    from lss_core.experiment import Experiment
    spec, scans, dip = _dip_set(tmp_path / 'data')
    exp = Experiment(spec)
    r2 = exp.reflectivity(scans, monitor_doubt=_full({'level': 2}))
    r0 = exp.reflectivity(scans, monitor_doubt=_full({'level': 0}))
    assert dip in r2.doubt.left_out() and r0.doubt.left_out() == []
    assert r2.doubt.left_out() == exp.reflectivity(scans, monitor_doubt={'level': 2}).doubt.left_out()
    r1 = exp.reflectivity(scans, monitor_doubt={})
    assert r1.doubt.settings.level == 1 and dip not in r1.doubt.left_out()
    assert len(r0.ref) - len(r2.ref) == len(r2.doubt.left_out())
    old = 'ref = exp.reflectivity(%r, errors=None, between_scans=True, step_error=None)' % scans
    _c, res, _u, _p = live.remake(old, scans, exp)
    assert res.doubt is None and len(res.ref) == len(r0.ref)


def _patch(w, qapp, scans):
    sweep._select_scans(w, qapp, [w.scanRow(s) for s in scans])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    for _ in range(2):
        w.uirefpatch.nextPushButton.click()
        qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.ui.refTab, 'patch did not finish'


def _same_export(w, qapp, recorder, tmp_path, name, spec):
    """The window's export of the reflectivity on show and that of its recipe run as a script, byte for byte; the
    script returned."""
    from lss_core.experiment import Experiment
    recorder.save_name = str(tmp_path / name)
    w.ui.refExportPushButton.click()
    qapp.processEvents()
    script = w.reflectivityScript(str(tmp_path / ('scripted_' + name)))
    exec(compile('exp = Experiment(%r)\n' % spec + script, 'script', 'exec'), {'Experiment': Experiment})
    with open(str(tmp_path / (name + '_ref.txt')), 'rb') as f, \
            open(str(tmp_path / ('scripted_%s_ref.txt' % name)), 'rb') as g:
        assert f.read() == g.read()
    return script


@pytest.mark.gui
def test_the_window_ref_patch_takes_the_preference(window, qapp, recorder, tmp_path):
    """The window's Ref Patch leaves out the points the rule leaves out at the preference's level, says so in
    Messages, writes the rule into its recipe, and the recipe (run as a script and remade by lss_core.live) gives the
    same points, byte for byte in the exported file."""
    from lss_core import live
    from lss_core.experiment import Experiment
    spec, scans, dip = _dip_set(tmp_path / 'data')
    w = window
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    qapp.processEvents()
    got = {}
    for name, pref in (('default', {'level': 2}), ('none', {'level': 0})):     # level 2: it leaves the dip out
        w.setPreference('monitor_doubt', pref)
        before = len(recorder.messages)
        _patch(w, qapp, scans)
        assert recorder.exceptions == []
        script = _same_export(w, qapp, recorder, tmp_path, name, spec)
        assert 'monitor_doubt=%r' % (_full(pref),) in script
        said = [m for m in recorder.messages[before:] if 'monitor rule' in m]
        got[name] = (list(w.refDoubtGone), np.loadtxt(str(tmp_path / (name + '_ref.txt'))), said)
        _c, res, _u, _p = live.remake(script, scans, Experiment(spec))
        assert len(res.ref) == len(got[name][1])
    gone, rows, said = got['default']
    assert dip in gone and said and 'left out' in said[0]
    assert got['none'][0] == [] and not got['none'][2]
    assert len(got['none'][1]) - len(rows) == len(gone)
    assert w.monitorDoubt() == _full({'level': 0})


@pytest.mark.gui
def test_a_qc_changed_after_the_patch_is_judged_again(window, qapp, recorder, tmp_path, monkeypatch):
    """Review I1: the rule is judged with the Qc the recipe writes. A rule whose points depend on Qc (substituted:
    the dip left out only below Qc 0.0225) is judged again when Qc changes after the patch: where it leaves out other
    points the window says so, does not save automatically and gives no recipe until Ref Patch is pressed again or Qc
    set back; a Qc that changes nothing changes nothing."""
    from lss_core.experiment import Experiment
    spec, scans, dip = _dip_set(tmp_path / 'data')

    def judge(self, per_scan, pts, settings, qc):
        return _Stub(settings, [dip] if qc < 0.0225 else [])
    monkeypatch.setattr(Experiment, '_reflectivity_doubt', judge)
    w = window
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    w.setPreference('monitor_doubt', {})
    qapp.processEvents()
    w.setRefQc(0.0217)
    _patch(w, qapp, scans)
    assert w.refDoubtGone == [dip] and not w.refDoubtStale
    assert 'monitor_doubt=' in w.reflectivityScript('x')
    w.prefs['auto_save'] = True
    monkeypatch.setattr(w, 'flushAutoSave', lambda: None)        # what would be saved, not saved
    w.autoSavePending = []
    w.setRefQc(0.0220)                                           # the same points: carries on
    qapp.processEvents()
    assert not w.refDoubtStale and 'ref' in w.autoSavePending
    w.autoSavePending = []
    before = len(recorder.messages)
    w.setRefQc(0.0240)                                           # the dip kept now: stale
    qapp.processEvents()
    said = [m for m in recorder.messages[before:] if 'press Ref Patch again' in m]
    assert w.refDoubtStale and len(said) == 1 and 'Qc 0.02400' in said[0]
    assert 'ref' not in w.autoSavePending
    assert w.reflectivityScript('x').startswith('#')
    w.setRefQc(0.0217)                                           # set back: the patch's points again
    qapp.processEvents()
    assert not w.refDoubtStale and 'ref' in w.autoSavePending
    assert 'monitor_doubt=' in w.reflectivityScript('x')
    w.setRefQc(0.0240)
    w.prefs['auto_save'] = False
    _patch(w, qapp, scans)                                       # Ref Patch again: judged at the new Qc
    assert w.refDoubtGone == [] and not w.refDoubtStale
    assert "qc=0.024" in w.reflectivityScript('x')
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_rule_point_on_a_merged_repeat_is_left_out_as_the_core_does(window, qapp, recorder, tmp_path,
                                                                         monkeypatch):
    """Review M1: with repeats merged, a point the rule leaves out of the repeat (substituted: scan 3's point 2) leaves
    out the point at the same position of the scan it went into, in the window as in the core's remake: the export
    and the recipe's run as a script are the same, byte for byte."""
    from lss_core.experiment import Experiment
    spec = synth.make_identical_scans_dataset(tmp_path / 'same')
    monkeypatch.setattr(Experiment, '_reflectivity_doubt',
                        lambda self, per_scan, pts, settings, qc: _Stub(settings, [(3, 2)]))
    w = window
    w.prefs['auto_save'] = False
    w.setPreference('monitor_doubt', {})
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    sweep._select_scans(w, qapp, [0, 1, 2])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    w.uirefpatchsamescan.mergePushButton.click()
    qapp.processEvents()
    w.uirefpatchsamescan.nextPushButton.click()
    qapp.processEvents()
    for _ in range(3):
        if w.ui.PlotWidget.currentWidget() is w.ui.refTab:
            break
        w.uirefpatch.nextPushButton.click()
        qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.ui.refTab, 'patch did not finish'
    assert recorder.exceptions == []
    assert w.refDoubtLeftOut == [(3, 2)] and w.refDoubtGone == [(2, 2)]
    assert w.refMaskUsed == [] and 2 not in w.refMaskedRows        # the rule's, not drawn as masked (review M3)
    script = _same_export(w, qapp, recorder, tmp_path, 'merged', spec)
    assert 'merge=' in script and 'monitor_doubt=%r' % (_full({}),) in script


@pytest.mark.gui
def test_the_window_writes_the_rule_into_the_other_recipes(window, qapp, recorder):
    """The burn test's keywords and the GID patch's background key follow the preference (#621); their recipe text
    at the default is held by tests/test_gid_script_window.py's goldens."""
    from lss_core import burn as burnmod
    w = window
    w.setPreference('monitor_doubt', {'level': 0})
    assert w.monitorDoubt() == _full({'level': 0})
    text = burnmod.script(1, dict(estimator='separated', monitor_doubt=w.monitorDoubt()))
    assert 'monitor_doubt=%r' % (_full({'level': 0}),) in text
    w.setPreference('monitor_doubt', {})
    assert w.monitorDoubt() == _full({})
    assert recorder.exceptions == []


def _open_mca(w, qapp, tmp_path):
    from test_fitlines_window import EL_RANGE, _elements_spec
    spec = _elements_spec(tmp_path / 'm')
    w.prefs['auto_save'] = False
    w.setPreference('mca_elements', False)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(EL_RANGE)
    return spec


@pytest.mark.gui
def test_the_window_sum_all_and_fit_lines_leave_the_point_out(window, qapp, recorder, tmp_path, monkeypatch):
    """Review I3: a rule that leaves out point 1 of scan 1 (of three spectra, one per point): Sum All's and Fit lines'
    rows lack it at the default and hold it at level 0; their recipe writes the settings in full, Messages name the
    point, and lss_core.live remakes the same rows."""
    from lss_core import live
    from lss_core.experiment import Experiment
    _stub_rule(monkeypatch, [(1, 1)])
    w = window
    spec = _open_mca(w, qapp, tmp_path)
    for pref in ({}, {'level': 0}):
        w.setPreference('monitor_doubt', pref)
        for run in (w.mcaSumAll, w.mcaFitLines):
            before = len(recorder.messages)
            run()
            qapp.processEvents()
            assert recorder.exceptions == []
            rows = np.asarray(w.mcaIntData, float)
            script = w.fluorescenceScript('x')
            assert 'monitor_doubt=%r' % (_full(pref),) in script, script
            said = [m for m in recorder.messages[before:] if 'monitor rule' in m]
            if pref:
                assert len(rows) == 3 and not said
            else:
                assert len(rows) == 2 and 2 not in rows[:, 0].astype(int).tolist()      # frame 2: point 1
                assert len(said) == 1 and 'point 1' in said[0] and STUB in said[0]
            _c, res, _u, _p = live.remake(script, [1], Experiment(spec))
            again = np.asarray(res.rows, float)
            assert len(again) == len(rows)
            if run == w.mcaSumAll:
                assert again[:, 3] == pytest.approx(rows[:, 3], rel=1e-9)


def _gid_open(w, qapp, tmp_path, monkeypatch):
    from synthetic import gid_pinhole as gp
    from test_gid_script_window import _rows
    gidkeep.keep(monkeypatch)
    spec, truth = gp.make_set(str(tmp_path / 'set'), levels=2, points=11)
    w.prefs['auto_save'] = False
    w.prefs['gid_background_patch'] = False      # patched in the window, with the substituted rule
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, _rows(w, truth.scan_numbers()))
    sweep._select_images(w, qapp)
    return spec, sorted(truth.scan_numbers())


@pytest.mark.gui
def test_the_window_gid_patch_leaves_the_frame_out(window, qapp, recorder, tmp_path, monkeypatch):
    """Review I3: a rule that leaves out one frame of the series: the window's GID Patch is made of one frame fewer
    at the default and of all at level 0, its recipe writes the settings in full, Messages name the point, and the
    core's remake of the recipe patches the same frames."""
    import mainwindow
    from lss_core import live
    from lss_core.experiment import Experiment
    w = window
    spec, scans = _gid_open(w, qapp, tmp_path, monkeypatch)
    i = w.selectedPilFramesNums[-1]
    pt = (int(w.pilScanNum[i]), int(w.pilFrameNum[i]))
    _stub_rule(monkeypatch, [pt])
    seen = []
    real = mainwindow.gidmod.pinhole_patch

    def spy(frames, *a, **k):
        seen.append(len(frames))
        return real(frames, *a, **k)
    monkeypatch.setattr(mainwindow.gidmod, 'pinhole_patch', spy)
    n = len(w.selectedPilFramesNums)
    for pref in ({}, {'level': 0}):
        w.setPreference('monitor_doubt', pref)
        before = len(recorder.messages)
        del seen[:]
        w.gidPatchPushButton.click()
        qapp.processEvents()
        assert recorder.exceptions == []
        assert seen == [n - 1 if not pref else n]
        script = w.gidScript('result', 'Q')
        assert 'monitor_doubt=%r' % (_full(pref),) in script
        said = [m for m in recorder.messages[before:] if 'monitor rule' in m]
        if pref:
            assert not said
        else:
            assert len(said) == 1 and 'point %d' % pt[1] in said[0] and STUB in said[0]
        del seen[:]
        _c, res, _u, _p = live.remake(script, scans, Experiment(spec))
        assert seen and seen[-1] == (n - 1 if not pref else n)


@pytest.mark.gui
def test_a_gid_patch_of_frames_all_left_out_is_refused(window, qapp, recorder, tmp_path, monkeypatch):
    """Review M10: a rule that leaves out every selected frame: GID Patch makes no map and says why, without an
    error."""
    w = window
    spec, scans = _gid_open(w, qapp, tmp_path, monkeypatch)
    _stub_rule(monkeypatch, [(int(w.pilScanNum[i]), int(w.pilFrameNum[i])) for i in w.selectedPilFramesNums])
    w.setPreference('monitor_doubt', {})
    recorder.messages.clear()
    w.gidPatchPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    said = [m for m in recorder.messages if 'left out every selected frame' in m]
    assert len(said) == 1 and 'no map' in said[0]
    assert w.pilGIDshow == 0
    w.prefs['gid_background_patch'] = True
    w.gidBackgroundStart()                       # nor a background patch of no frame
    assert getattr(w, 'gidJob', None) is None
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_window_burn_test_leaves_the_point_out(window, qapp, recorder, tmp_path, monkeypatch):
    """Review I3: a rule that leaves out point 3 of the burn scan: the burn test's points lack it at the default and
    hold it at level 0, its recipe writes the settings in full, Messages name the point, and lss_core.live remakes
    the same points."""
    from lss_core import live
    from lss_core.experiment import Experiment
    spec = synth.make_burn_dataset(tmp_path / 'ref')
    _stub_rule(monkeypatch, [(1, 3)])
    w = window
    w.prefs['auto_save'] = False
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp)
    for pref in ({}, {'level': 0}):
        w.setPreference('monitor_doubt', pref)
        before = len(recorder.messages)
        w.ui.pilBurnPushButton.click()
        qapp.processEvents()
        assert recorder.exceptions == []
        pts = [int(p) for p in w.burnResult.points]
        assert (3 in pts) == bool(pref)                 # level 0 keeps it
        assert 'monitor_doubt=%r' % (_full(pref),) in w.burnScript
        said = [m for m in recorder.messages[before:] if 'monitor rule' in m]
        if pref:
            assert not said
        else:
            assert len(said) == 1 and 'point 3' in said[0] and STUB in said[0]
        _c, res, _u, _p = live.remake(w.burnScript, [1], Experiment(spec))
        assert [int(p) for p in res.points] == pts


def test_the_layout_reflectivity_takes_the_preference(qapp, tmp_path):
    """The layout's Reflectivity reads the preference as a reduction starts (``follow_monitor_doubt``), passes it to
    Experiment.reflectivity, writes it into the recipe in full (``script_line``), and lss_core.live remakes the same
    points; the legacy patch is given none."""
    from expgui import refl as R
    from lss_core import live
    from lss_core.experiment import Experiment
    spec, scans, dip = _dip_set(tmp_path / 'data')
    m = R.ReflModel()
    m.open(spec, str(tmp_path / 'out'), [('S# 1-3', scans, 'reflectivity')])
    exp = Experiment(spec)
    sizes = {}
    for pref in ({'level': 2}, {'level': 0}):
        _set_pref(pref)
        m.follow_monitor_doubt()
        st = dict(m.settings)
        assert st['monitor_doubt'] == _full(pref)
        r = exp.reflectivity(scans, **R.reflectivity_kwargs(st))
        recipe = R.script_line(scans, st)
        assert 'monitor_doubt=%r' % (_full(pref),) in recipe
        _c, res, _u, _p = live.remake(recipe, scans, exp)
        assert np.array_equal(np.asarray(res.ref, float), np.asarray(r.ref, float), equal_nan=True)
        assert (dip in r.doubt.left_out()) == (pref == {'level': 2})
        notices = R.base.ExperimentModel.doubt_notices(r.doubt)
        assert bool(notices) == (pref == {'level': 2}) and (not notices or notices[0][1] == 'warning')
        sizes[repr(pref)] = len(r.ref)
    assert sizes["{'level': 0}"] - sizes["{'level': 2}"] == 1
    assert 'monitor_doubt' not in R.reflectivity_kwargs(dict(st, method='legacy'))


def test_the_layout_fluorescence_leaves_the_point_out(tmp_path, monkeypatch):
    """Review I3: a rule that leaves out point 1 of scan 1: the layout's XFNTR result (fluo_job) lacks it in its rows
    and its spectra list at the default and holds it at level 0, its recipe writes the settings in full, its notices
    name the point, and lss_core.live remakes the same rows."""
    from expgui import fluo as F
    from lss_core import live
    from lss_core.experiment import Experiment
    from test_fitlines_window import _elements_spec
    _stub_rule(monkeypatch, [(1, 1)])
    spec = _elements_spec(tmp_path / 'm')
    exp = Experiment(spec)
    for pref in ({}, {'level': 0}):
        out = F.fluo_job(exp, [1], dict(F.DEFAULTS, monitor_doubt=_full(pref)))
        assert out.mode == 'xfntr'
        rows = np.asarray(out.flu.rows, float)
        if pref:
            assert out.ids == [(1, 1), (1, 2), (1, 3)] and len(rows) == 3
            assert not any(STUB in t for t, _lv in out.notices)
        else:
            assert out.ids == [(1, 1), (1, 3)] and len(rows) == 2
            said = [t for t, lv in out.notices if STUB in t]
            assert len(said) == 1 and 'point 1' in said[0]
            assert [lv for t, lv in out.notices if STUB in t] == ['warning']
        assert 'monitor_doubt=%r' % (_full(pref),) in out.recipe
        _c, res, _u, _p = live.remake(out.recipe, [1], exp)
        assert np.asarray(res.rows, float) == pytest.approx(rows, rel=1e-12, nan_ok=True)


def test_the_layout_writes_the_rule_into_its_other_recipes():
    """Fluorescence (XFNTR and EXAFS) and GID pass the rule and write it into their recipes in full; a GID map made
    with another rule is not reused from the map keep."""
    from expgui import fluo as F, gid as G
    from lss_core import exafs, fitlines
    full = _full({'level': 0})
    st = dict(F.DEFAULTS, monitor_doubt=full)
    kw = F.fluo_kwargs(st)
    assert kw['monitor_doubt'] == full
    assert 'monitor_doubt=%r)' % (full,) in fitlines.fluorescence_recipe([1, 2], kw)
    assert 'monitor_doubt' not in F.fluo_kwargs(F.DEFAULTS)            # not read yet: none passed
    assert 'monitor_doubt=%r' % (full,) in exafs.script_line([1], (6.3, 6.5), monitor_doubt=full)
    assert 'monitor_doubt' in G.MAP_KEYS
    assert F.FluoModel.MONITOR_DOUBT and G.GIDModel.MONITOR_DOUBT
