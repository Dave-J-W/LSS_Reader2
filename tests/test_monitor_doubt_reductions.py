"""The monitor rule's preference in every reduction of the window and the Experiment layout (#621).

#601 built the rule (``lss_core.monitordoubt``) into the core's reductions and File > Preferences > Monitor doubt,
which writes the preference ``monitor_doubt``. #621 passes that preference to the window's and the layout's
reductions, writes it into their recipes so that ``lss_core.live`` remakes the same points, and says in Messages (the
layout: its notices) which points were left out and why.

Known truth: a synthetic reflectivity set (``synthetic.xrr_images``) whose second scan has one point where Monc read
10 % low and Monp did not (the frames hold the counts of the true beam): Monc/Monp steps there and the detector over
Monc rises the other way, which the rule leaves out at its default level 2 and keeps at level 0. The recipe-text
goldens of the other reductions are tests/test_fitlines_window.py and tests/test_gid_script_window.py.
"""
import numpy as np
import pytest

import sweep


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
    """{} is the default (level 2) and stays {} once the dialog has written every key at its default; a change keeps
    only what differs, so a recipe says only what it was made with beyond the defaults."""
    from lss_core import monitordoubt as md
    from lss_core import preferences
    assert preferences.monitor_doubt({'monitor_doubt': {}}) == {}
    assert preferences.monitor_doubt({'monitor_doubt': md.Settings().as_dict()}) == {}
    assert preferences.monitor_doubt({'monitor_doubt': dict(md.Settings().as_dict(), level=0)}) == {'level': 0}
    assert preferences.monitor_doubt({'monitor_doubt': {'level': 3, 'beam': 0.2}}) == {'level': 3, 'beam': 0.2}
    assert preferences.monitor_doubt({'monitor_doubt': {'level': 9}}) == {}        # out of range: the default
    _set_pref({'level': 1})
    assert preferences.monitor_doubt() == {'level': 1}                              # read from the file


def test_the_core_and_old_recipes_on_the_dip(tmp_path):
    """The rule leaves the dip out at the default and keeps it at level 0; a recipe without monitor_doubt= (written
    before #621) is remade without the rule, as it was made."""
    from lss_core import live
    from lss_core.experiment import Experiment
    spec, scans, dip = _dip_set(tmp_path / 'data')
    exp = Experiment(spec)
    r2 = exp.reflectivity(scans, monitor_doubt={})
    r0 = exp.reflectivity(scans, monitor_doubt={'level': 0})
    assert dip in r2.doubt.left_out() and r0.doubt.left_out() == []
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
    for name, pref in (('default', {}), ('none', {'level': 0})):
        w.setPreference('monitor_doubt', pref)
        before = len(recorder.messages)
        _patch(w, qapp, scans)
        assert recorder.exceptions == []
        recorder.save_name = str(tmp_path / name)
        w.ui.refExportPushButton.click()
        qapp.processEvents()
        script = w.reflectivityScript(str(tmp_path / ('scripted_' + name)))
        assert 'monitor_doubt=%r' % (pref,) in script
        said = [m for m in recorder.messages[before:] if 'monitor rule' in m]
        got[name] = (list(w.refDoubtGone), np.loadtxt(str(tmp_path / (name + '_ref.txt'))), said)
        exec(compile('exp = Experiment(%r)\n' % spec + script, 'script', 'exec'), {'Experiment': Experiment})
        with open(str(tmp_path / (name + '_ref.txt')), 'rb') as f, \
                open(str(tmp_path / ('scripted_%s_ref.txt' % name)), 'rb') as g:
            assert f.read() == g.read()
        _c, res, _u, _p = live.remake(script, scans, Experiment(spec))
        assert len(res.ref) == len(got[name][1])
    gone, rows, said = got['default']
    assert dip in gone and said and 'left out' in said[0]
    assert got['none'][0] == [] and not got['none'][2]
    assert len(got['none'][1]) - len(rows) == len(gone)
    assert w.monitorDoubt() == {'level': 0}


@pytest.mark.gui
def test_the_window_writes_the_rule_into_the_other_recipes(window, qapp, recorder):
    """The burn test's keywords and the GID patch's background key follow the preference (#621); their recipe text
    at the default is held by tests/test_gid_script_window.py's goldens."""
    from lss_core import burn as burnmod
    w = window
    w.setPreference('monitor_doubt', {'level': 0})
    assert w.monitorDoubt() == {'level': 0}
    text = burnmod.script(1, dict(estimator='separated', monitor_doubt=w.monitorDoubt()))
    assert "monitor_doubt={'level': 0}" in text
    w.setPreference('monitor_doubt', {})
    assert w.monitorDoubt() == {}
    assert recorder.exceptions == []


def test_the_layout_reflectivity_takes_the_preference(qapp, tmp_path):
    """The layout's Reflectivity reads the preference as a reduction starts (``follow_monitor_doubt``), passes it to
    Experiment.reflectivity, writes it into the recipe (``script_line``), and lss_core.live remakes the same points;
    the legacy patch is given none."""
    from expgui import refl as R
    from lss_core import live
    from lss_core.experiment import Experiment
    spec, scans, dip = _dip_set(tmp_path / 'data')
    m = R.ReflModel()
    m.open(spec, str(tmp_path / 'out'), [('S# 1-3', scans, 'reflectivity')])
    exp = Experiment(spec)
    sizes = {}
    for pref in ({}, {'level': 0}):
        _set_pref(pref)
        m.follow_monitor_doubt()
        st = dict(m.settings)
        assert st['monitor_doubt'] == pref
        r = exp.reflectivity(scans, **R.reflectivity_kwargs(st))
        recipe = R.script_line(scans, st)
        assert 'monitor_doubt=%r' % (pref,) in recipe
        _c, res, _u, _p = live.remake(recipe, scans, exp)
        assert np.array_equal(np.asarray(res.ref, float), np.asarray(r.ref, float), equal_nan=True)
        assert (dip in r.doubt.left_out()) == (pref == {})
        notices = R.base.ExperimentModel.doubt_notices(r.doubt)
        assert bool(notices) == (pref == {}) and (not notices or notices[0][1] == 'warning')
        sizes[repr(pref)] = len(r.ref)
    assert sizes["{'level': 0}"] - sizes['{}'] == 1
    assert 'monitor_doubt' not in R.reflectivity_kwargs(dict(st, method='legacy'))


def test_the_layout_writes_the_rule_into_its_other_recipes():
    """Fluorescence (XFNTR and EXAFS) and GID pass the rule and write it into their recipes; a GID map made with
    another rule is not reused from the map keep."""
    from expgui import fluo as F, gid as G
    from lss_core import exafs, fitlines
    st = dict(F.DEFAULTS, monitor_doubt={'level': 0})
    kw = F.fluo_kwargs(st)
    assert kw['monitor_doubt'] == {'level': 0}
    assert "monitor_doubt={'level': 0})" in fitlines.fluorescence_recipe([1, 2], kw)
    assert 'monitor_doubt' not in F.fluo_kwargs(F.DEFAULTS)            # not read yet: none passed
    assert 'monitor_doubt={}' in exafs.script_line([1], (6.3, 6.5), monitor_doubt={})
    assert 'monitor_doubt' in G.MAP_KEYS
    assert F.FluoModel.MONITOR_DOUBT and G.GIDModel.MONITOR_DOUBT
