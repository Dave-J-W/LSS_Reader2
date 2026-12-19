"""Before/after of the moves into lss_core of #399 part 3: the main window's GID recipe (gidScript,
gidScriptSettings), its GID cut items and recipes (saveCutsToWorkbook), its burn test recipe (burnScript) and its
Dynamics items (saveDynamicsToWorkbook) are what they were before the move. The goldens under
tests/reference/gid_script_window/ were written once by hand, before the move, with LSS_UPDATE_GID_GOLDEN=1; a test
never writes them otherwise. Synthetic data only: a noiseless pinhole set of two levels of 11 frames
(tests/synthetic/gid_pinhole.py) and the burn sets of tests/synth.py. Numbers are stored at full precision (repr).
Keys, lengths, integers and every word of text are compared exactly; numbers, the numbers inside a recipe's text too,
to a relative tolerance: rel 1e-9 (REL) for those made by arithmetic alone (recipe settings, scan numbers, fit
options), rel 1e-6 (FIT_REL) for those that come out of a fit, since CI's runners differ by about 1e-7 in fitted
values (AGENTS.md: OpenBLAS unpinned, AMD and Intel runners). Which numbers are fitted is said per golden, by the keys
under which they lie (``fitted``). A bool matches a bool alone, an integer an integer alone and a float a float alone.

Since #819 (the owner, 2026-12-18, on #779: "Goldens hold numbers within a tolerance, not incidental structure", as
#796 did for the Fit lines window's goldens) the goldens hold the recipes as values, not as text: each recipe parsed
by tests/recipe_values.py into its skeleton (its statements in order: kinds, assignment targets, imports, the called
functions' names, the positional arguments' count and literal values, any if/for/with around them), held exactly,
and its calls, each call's keyword arguments (GIDParams(...), FitOptions(...), monitor_doubt={...}, errors={...},
db_pos, points) as values. The keyword arguments, and every dict inside them, are compared on the keys the golden
holds: in the parsed values a new keyword, GIDParams or FitOptions field or monitor_doubt threshold passes; a changed
value, a lost key, a changed type or a list of another length fails, and so does any change of the skeleton (a
dropped import, a renamed target, a reordered statement, a call left unassigned, a call added or lost). One recipe
text per golden file stays exact (``TEXT``): the ``default`` case of gid_script.json (its script, angles and
params), the fitted H cut's item of gid_cut_items.json, the ``reflectivity`` burn of burn_script.json and the first
item of dynamics_items.json. So a new field still changes one text in each golden file that holds it: a GIDParams
field gid_script.json's default params (and gid_cut_items.json's kept recipe where the script names it), a
monitor_doubt threshold burn_script.json's and gid_cut_items.json's kept texts, a FitOptions field
gid_cut_items.json's and dynamics_items.json's kept texts; rewrite them with LSS_UPDATE_GID_GOLDEN=1. What each
other case is there to show is asserted in its test, and every recipe is checked to be one lss_core.live.parse
remakes."""
import dataclasses
import json
import os
import re

import numpy as np
import pytest

import gidkeep
import recipe_values
from lss_core import live
import sweep
import synth
from synthetic import gid_pinhole as gp

pytestmark = pytest.mark.gui
HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, 'reference', 'gid_script_window')
UPDATE = os.environ.get('LSS_UPDATE_GID_GOLDEN') == '1'


REL = 1e-9                         # numbers made by arithmetic alone (the ruling of the pre-flight scan)
FIT_REL = 1e-6                     # numbers that come out of a fit (CI's runners differ by about 1e-7 in them)
NUM = re.compile(r'[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?')
# The GID cut golden: the map's sums come out of the patch's fits (the light's response, the calibrated S4-detector
# distance), its peaks out of "Fit peaks"; the cut's range is taken from the map's Q axes, which follow the
# calibrated distance, so the label, the settings' range and the recipe that carry it are compared as fitted too.
CUT_FITTED = ('data', 'fits', 'fit_distance', 'map_xyz', 'label', 'settings', 'recipe', 'recipe_text')
# The Dynamics golden: each item's columns of areas, heights, centres and FWHMs come out of the per-frame peak fits
# (their column sums share the key 'data' with the times and doses, compared as fitted too).
DYN_FITTED = ('data',)
# The one recipe text each golden keeps exact (#819): gid_script's case, burn_script's burn, and the item (by its
# place in the golden's lists) of the two items goldens
TEXT = {'gid_script': 'default', 'burn_script': 'reflectivity', 'gid_cut_items': ('h_fitted', 0, 1, 0),
        'dynamics_items': (0, 1, 0)}


def _same(got, want, where='$', rel=REL, fitted=()):
    """``got`` is ``want``: dict keys, list lengths, integers, None, booleans and the words of a text exactly;
    floats, and the numbers inside a text, to ``rel`` (abs 1e-12 about zero); under a dict key in ``fitted``, to
    FIT_REL. A dict inside a recipe's keyword arguments (recipe_values.held) is compared on the keys ``want`` holds,
    so a new one passes (#819). A bool matches a bool alone (1 == True), an integer an integer alone and a float a
    float alone (a recipe's 3 is not its 3.0)."""
    if isinstance(want, dict):
        assert isinstance(got, dict), where
        if recipe_values.held(where):
            missing = sorted(set(want) - set(got))
            assert not missing, '%s: the window no longer gives %s' % (where, missing)
        else:
            assert sorted(got) == sorted(want), (where, sorted(set(got) ^ set(want)))
        for k in want:
            _same(got[k], want[k], '%s.%s' % (where, k), FIT_REL if k in fitted else rel, fitted)
    elif isinstance(want, list):
        assert isinstance(got, list) and len(got) == len(want), where
        for k, (g, w) in enumerate(zip(got, want)):
            _same(g, w, '%s[%d]' % (where, k), rel, fitted)
    elif isinstance(want, str):
        assert isinstance(got, str) and NUM.split(got) == NUM.split(want), (where, got, want)
        for g, w in zip(NUM.findall(got), NUM.findall(want)):
            assert g == w or float(g) == pytest.approx(float(w), rel=rel, abs=1e-12), (where, g, w)
    elif isinstance(want, bool) or isinstance(got, bool):
        assert isinstance(got, bool) and isinstance(want, bool) and got == want, (where, got, want)
    elif want is None:
        assert got is None, (where, got)
    elif isinstance(want, int):
        assert isinstance(got, int) and got == want, (where, got, want)
    else:
        assert isinstance(got, float), (where, got)
        assert got == pytest.approx(want, rel=rel, abs=1e-12), (where, got, want)


def _golden(name, got, fitted=()):
    got = json.loads(json.dumps(got, sort_keys=True))     # full precision: json writes a float's repr
    path = os.path.join(REF, name + '.json')
    if UPDATE:
        os.makedirs(REF, exist_ok=True)
        with open(path, 'w') as f:
            json.dump(got, f, indent=1, sort_keys=True)
        return
    with open(path) as f:
        want = json.load(f)
    _same(got, want, fitted=fitted)


def _parsed_items(got, keep):
    """The items goldens' ``got`` (lists of [kind, items]) with each item's recipe as values (recipe_values.parse)
    and, in the one item at path ``keep`` (TEXT), the recipe's text beside them as 'recipe_text'."""
    got = json.loads(json.dumps(got))
    node = got
    for k in keep:
        node = node[k]
    node['recipe_text'] = node['recipe']

    def walk(n):
        if isinstance(n, dict):
            for k, v in n.items():
                if k == 'recipe' and isinstance(v, str):
                    n[k] = recipe_values.parse(v)
                else:
                    walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(got)
    return got


def _num(v):
    return None if v is None or not np.isfinite(v) else float(v)


def _fit(g):
    """A fitted group as numbers (its summary text rounds the errors to 2 digits): per peak the centre, FWHM and area
    with their errors, then χ²/dof and the message."""
    return dict(peaks=[[_num(getattr(p, k)) for k in ('centre', 'centre_err', 'fwhm', 'fwhm_err', 'area', 'area_err')]
                       for p in (g.peaks or [])],
                chi2_dof=_num(getattr(g, 'chi2_dof', None)), message=str(getattr(g, 'message', '') or ''))


def _items(items):
    """Workbook items as JSON: arrays by shape and column sums, fits by their summaries."""
    out = []
    for it in items:
        d = {}
        for k, v in sorted(it.items()):
            if k == 'data':
                a = np.asarray(v, float)
                d[k] = dict(shape=list(a.shape), sums=[_num(s) for s in np.nansum(a, axis=0)])
            elif k == 'fits':
                d[k] = [[lab, [_fit(g) for g in groups]] for lab, groups in v]
            elif k == 'fit_distance':
                d[k] = {lab: [None if row is None else [_num(x) for x in row] for row in rows]
                        for lab, rows in v.items()}
            elif k == 'map_xyz':
                d[k] = [_num(np.nansum(np.asarray(a, float))) for a in v]
            elif isinstance(v, (str, int, float, list, dict, type(None))):
                d[k] = v
            else:
                d[k] = repr(v)
        out.append(d)
    return out


def _rows(w, scans):
    """The scan list's rows of ``scans``."""
    lw = w.ui.scanListWidget
    out = []
    for k in range(lw.count()):
        words = lw.item(k).text().replace('#S', ' ').split()
        if words and words[0].isdigit() and int(words[0]) in scans:
            out.append(k)
    return out


@pytest.fixture
def gidset(window, qapp, tmp_path, monkeypatch):
    gidkeep.keep(monkeypatch)
    spec, truth = gp.make_set(str(tmp_path / 'set'), levels=2, points=11)
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, _rows(window, truth.scan_numbers()))
    sweep._select_images(window, qapp)
    return window


def _script_and_settings(w):
    gpar, changed = w.gidScriptSettings()
    return dict(script=w.gidScript('result', 'Q'), angles=w.gidScript('result', 'Angles'), params=repr(gpar),
                changed=list(changed))


def test_the_gid_recipe_is_as_before(gidset, qapp, recorder):
    w = gidset
    got = dict(default=_script_and_settings(w))
    base = w.gidParams
    w.gidParams = dataclasses.replace(base, response='physical', distance='header')
    got['response_distance'] = _script_and_settings(w)
    w.gidParams = dataclasses.replace(base, pinhole=False)
    got['legacy'] = _script_and_settings(w)
    w.gidParams = base
    w.pilGIDRelax = 1
    got['relax'] = _script_and_settings(w)
    w.pilGIDRelax = 0
    w.ui.pilSpecCheckBox.setChecked(False)
    got['db_pos'] = _script_and_settings(w)
    w.ui.pilSpecCheckBox.setChecked(True)
    w.ui.pilBPCiteSpinBox.setValue(2)
    w.ui.pilBPCfacSpinBox.setValue(3)
    got['bad_pixels'] = _script_and_settings(w)
    w.ui.pilBPCiteSpinBox.setValue(0)
    every_other = list(range(0, w.ui.imageListWidget.count(), 2))
    sweep._select_images(w, qapp, every_other)
    got['subset'] = _script_and_settings(w)
    _the_cases_points(w, got, every_other)
    _golden('gid_script', _parsed_cases(got))
    assert recorder.exceptions == []


def _parsed_cases(got):
    """The GID recipe golden's cases with their script, angles and params as values (recipe_values.parse), and in
    the case of TEXT their text beside them as 'text' (#819)."""
    out = {}
    for case, d in got.items():
        out[case] = dict(d, **{k: recipe_values.parse(d[k]) for k in ('script', 'angles', 'params')})
        if case == TEXT['gid_script']:
            out[case]['text'] = {k: d[k] for k in ('script', 'angles', 'params')}
    return out


def _the_cases_points(w, got, every_other):
    """What each case of the GID recipe golden is there to show, asserted on the recipes as values (#819: its golden
    holds no text but the default's). In every case the Angles recipe is the Q recipe with axes='Angles', and the
    recipe's GIDParams names the fields gidScriptSettings says changed, at the values of the params. Each other case
    is the default's recipe with the one change its setup made, and nothing else."""
    from lss_core.errors import script_kw
    calls = {case: recipe_values.calls(d['script']) for case, d in got.items()}
    params = {case: recipe_values.calls(d['params']) for case, d in got.items()}
    for case, d in got.items():
        q, angles = calls[case], recipe_values.calls(d['angles'])
        assert q['exp.gid'][1]['axes'] == 'Q' and angles['exp.gid'][1]['axes'] == 'Angles', case
        assert dict(angles, **{'exp.gid': (angles['exp.gid'][0], dict(angles['exp.gid'][1], axes='Q'))}) == q, case
        (args, fields), = params[case].values()
        assert list(params[case]) == ['GIDParams'] and args == [], case
        assert q['GIDParams'] == ([], {k: fields[k] for k in d['changed']}), case
        assert q['exp.gid'][0] == [[1, 2]] and q['gid.save'] == (['result'], {}), case
        # review H1: every case's recipe has the default's statements (its import, `gid = exp.gid(...)`,
        # `gid.save(...)`, in that order), its Angles recipe too, and each is a recipe live.parse remakes
        want = recipe_values.skeleton(got['default']['script'])
        assert recipe_values.skeleton(d['script']) == want == recipe_values.skeleton(d['angles']), case
        for text, axes in ((d['script'], 'Q'), (d['angles'], 'Angles')):
            call = live.parse(text)
            assert call.method == 'gid' and call.kwargs['axes'] == axes and call.gid_cut is None, (case, text)

    def changed(case, gid=None, gidparams=None, fields=None):
        """``case`` is the default with these keywords added to exp.gid, GIDParams' keywords these, and the params'
        fields these changed."""
        base, want = calls['default'], dict(calls['default'])
        want['exp.gid'] = (base['exp.gid'][0], dict(base['exp.gid'][1], **(gid or {})))
        if gidparams is not None:
            want['GIDParams'] = ([], gidparams)
        assert calls[case] == want, (case, got[case]['script'])
        p = params['default']['GIDParams'][1]
        assert params[case]['GIDParams'][1] == dict(p, **(fields or {})), (case, got[case]['params'])
        assert set(got[case]['changed']) == set(gidparams or base['GIDParams'][1]), case

    # response_distance: the light's response and the S4-detector distance as typed, not the beam's and calibrated
    changed('response_distance', gidparams=dict(response='physical', distance='header', beam_levels='shared'),
            fields=dict(response='physical', distance='header'))
    # legacy: the old (non-pinhole) path, so GIDParams names pinhole=False alone and the recipe gives the error
    # model (the pinhole path takes it from the params)
    errors = recipe_values.calls('f(%s)' % script_kw(w.errorModel))['f'][1]
    assert sorted(errors) == ['errors'] and isinstance(errors['errors'], dict), errors
    changed('legacy', gid=errors, gidparams=dict(pinhole=False), fields=dict(pinhole=False))
    # relax: the patch relaxed (the window's pilGIDRelax), relax=True
    changed('relax', gid=dict(relax=True))
    assert calls['relax']['exp.gid'][1]['relax'] is True
    # db_pos: the SPEC box unticked, so the direct beam's position is the window's centre, written into the recipe
    changed('db_pos', gid=dict(db_pos=(float(w.xcenter[0]), float(w.ycenter[0]))))
    # bad_pixels: the bad-pixel spin boxes at 2 iterations and factor 3, as integers
    changed('bad_pixels', gid=dict(bad_pixel_iterations=2, bad_pixel_factor=3))
    assert all(type(calls['bad_pixels']['exp.gid'][1][k]) is int for k in ('bad_pixel_iterations', 'bad_pixel_factor'))
    # subset: every other image selected, so the recipe names each scan's frames (its points, by scan number)
    points = {}
    for i in every_other:
        points.setdefault(int(w.pilScanNum[i]), []).append(int(w.pilFrameNum[i]))
    assert sorted(points) == [1, 2] and all(0 < len(v) < 11 for v in points.values()), points
    changed('subset', gid=dict(points=points))
    assert all(type(k) is int for k in calls['subset']['exp.gid'][1]['points']), got['subset']['script']


def _cut_items(w, qapp, monkeypatch, direction, fit):
    axis = w.pilGIDYAxs_Q[:, 0] if direction == 0 else w.pilGIDXAxs_Q[0, :]
    lo, hi = float(axis[len(axis) // 4]), float(axis[3 * len(axis) // 4])
    w.ui.pilCutDirComboBox.setCurrentIndex(direction)
    w.ui.pilIntRangeLineEdit.setText('%r:%r' % (lo, hi))
    w.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    if fit:
        w.fitCuts()
        qapp.processEvents()
    got = []
    monkeypatch.setattr(w, 'saveToWorkbook', lambda kind, items, auto=False: got.append([kind, _items(items)]))
    w.saveCutsToWorkbook()
    return got, (lo, hi)


def test_the_gid_cut_items_and_recipes_are_as_before(gidset, qapp, recorder, monkeypatch):
    w = gidset
    w.gidPatchPushButton.click()
    qapp.processEvents()
    h, h_range = _cut_items(w, qapp, monkeypatch, 0, True)
    w.cutFitResults = []
    v, v_range = _cut_items(w, qapp, monkeypatch, 1, False)
    got = dict(h_fitted=h, v=v)
    assert got['h_fitted'] and got['h_fitted'][0][0] == 'gid cut'
    assert 'fits = gid.fit_cut(' in got['h_fitted'][0][1][0]['recipe']
    # the cut directions (#819: the golden keeps the fitted H cut's recipe text alone): one item each, the H cut
    # (Q H, a band of Qz) cut and fitted over the range typed, the V cut (Q V, a band of Qxy) cut and not fitted,
    # both of the one map (the same exp.gid and GIDParams), and each item's settings name its direction and range
    assert [len(got[k]) for k in got] == [1, 1] and [len(got[k][0][1]) for k in got] == [1, 1]
    (hi_item,), (v_item,) = got['h_fitted'][0][1], got['v'][0][1]
    hc, vc = recipe_values.calls(hi_item['recipe']), recipe_values.calls(v_item['recipe'])
    assert hc['gid.cut'] == (['Q H', h_range], {}), hi_item['recipe']
    assert hc['gid.fit_cut'][0][:2] == ['Q H', h_range] and hc['gid.fit_cut'][0][2:] == ['<call peaks.FitOptions>']
    assert vc['gid.cut'] == (['Q V', v_range], {}) and 'gid.fit_cut' not in vc, v_item['recipe']
    assert sorted(hc) == sorted(list(vc) + ['gid.fit_cut', 'peaks.FitOptions']), (hc, vc)
    assert all(hc[k] == vc[k] for k in ('exp.gid', 'GIDParams', 'gid.save')), (hc, vc)
    assert hi_item['settings']['direction'].startswith('Q H Cut') and v_item['settings']['direction'].startswith(
        'Q V Cut'), (hi_item['settings'], v_item['settings'])
    assert hi_item['settings']['range'] == '%r:%r' % h_range and v_item['settings']['range'] == '%r:%r' % v_range
    # review H1: the statements a cut's recipe needs to remake: the V cut's are the map's import, `gid = exp.gid(...)`
    # and `gid.save(...)`, then `cut = gid.cut(...)`; the H cut's the same with the peaks import first and
    # `fits = gid.fit_cut(...)` last; live.parse remakes each, the H cut fitted and the V cut not
    hs, vs = recipe_values.skeleton(hi_item['recipe']), recipe_values.skeleton(v_item['recipe'])
    assert len(hs) == 6 and len(vs) == 4 and hs[1:4] == vs[:3], (hs, vs)
    assert hs[0] == dict(kind='from', module='lss_core.fitcore', level=0, names=['peaks']), hs[0]
    assert vs[0] == dict(kind='from', module='lss_core.gid', level=0, names=['GIDParams']), vs[0]
    assert [(st['kind'], st.get('targets'), st['value']['call']) for st in vs[1:]] == [
        ('assign', ['gid'], 'exp.gid'), ('expr', None, 'gid.save'), ('assign', ['cut'], 'gid.cut')], vs
    assert (hs[4]['targets'], hs[4]['value']['call'], hs[5]['targets'], hs[5]['value']['call']) == (
        ['cut'], 'gid.cut', ['fits'], 'gid.fit_cut'), hs
    for item, direction, rng, fitted in ((hi_item, 'Q H', h_range, True), (v_item, 'Q V', v_range, False)):
        call = live.parse(item['recipe'])
        assert call.method == 'gid' and call.gid_cut == ([direction, rng], {}) and call.fitted is fitted, item
    _golden('gid_cut_items', _parsed_items(got, TEXT['gid_cut_items']), fitted=CUT_FITTED)
    assert recorder.exceptions == []


def test_the_windows_gid_cut_is_the_cores(gidset, qapp, recorder, monkeypatch):
    """#598: the window's H and V cuts of the Q map are lss_core.gid.cut_map's (GIDResult.cut's arithmetic, one
    copy); test_the_gid_cut_items_and_recipes_are_as_before holds their numbers to the golden written from the
    window's own copy. A band outside the map is said, not an IndexError."""
    import mainwindow
    w = gidset
    w.gidPatchPushButton.click()
    qapp.processEvents()
    calls = []
    real = mainwindow.gidmod.cut_map

    def spy(*a):
        calls.append(a[5:])
        return real(*a)
    monkeypatch.setattr(mainwindow.gidmod, 'cut_map', spy)
    for k, direction in ((0, 'H'), (1, 'V')):
        axis = w.pilGIDYAxs_Q[:, 0] if k == 0 else w.pilGIDXAxs_Q[0, :]
        lo, hi = float(axis[len(axis) // 4]), float(axis[3 * len(axis) // 4])
        w.ui.pilCutDirComboBox.setCurrentIndex(k)
        w.ui.pilIntRangeLineEdit.setText('%r:%r' % (lo, hi))
        w.ui.pilLineAreaPushButton.click()
        qapp.processEvents()
        assert calls[-1] == (direction, (lo, hi))
        want = real(w.pilGIDXAxs_Q, w.pilGIDYAxs_Q, w.pilGIDData_Q, w.pilGIDDataErr_Q,
                    getattr(w, 'pilGIDErrParts_Q', None), direction, (lo, hi))
        assert np.array_equal(w.cutData, want, equal_nan=True)
        assert w.gidCutKind == (('H', lo, hi) if k == 0 else None)
    before = w.cutData
    top = float(np.nanmax(w.pilGIDXAxs_Q)) + 1.0
    w.ui.pilIntRangeLineEdit.setText('%r:%r' % (top, top + 0.1))        # beyond the map's Qxy: no column in the band
    w.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    assert w.cutData is before and any('outside the map' in str(m) for m in recorder.messages)
    assert w.ui.pilIntRangeLineEdit.text() != '%r:%r' % (top, top + 0.1)      # the range box reset, as before
    assert recorder.exceptions == []


def _burn_script(window, qapp, spec, tmp_path):
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [0])
    sweep._select_images(window, qapp)
    window.ui.pilBurnPushButton.click()
    qapp.processEvents()
    return window.burnScript


def test_the_burn_recipe_is_as_before(window, qapp, recorder, tmp_path):
    got = dict(reflectivity=_burn_script(window, qapp, synth.make_burn_dataset(tmp_path / 'ref'), tmp_path),
               gid=_burn_script(window, qapp, synth.make_gid_burn_dataset(tmp_path / 'gid'), tmp_path))
    assert all(s.startswith(('burn = exp.burn(1', 'from lss_core')) for s in got.values())
    # the two kinds (#819: the golden keeps the reflectivity burn's text alone): a Pilatus burn test and a
    # static-angle GID burn both give the burn test's recipe of scan 1 on every frame (no points) and no model
    # chosen, with the window's monitor rule and error model in full; the recipe names no kind, so the two are the
    # same values
    from lss_core.errors import script_kw
    errors = recipe_values.calls('f(%s)' % script_kw(window.errorModel))['f'][1]['errors']
    for kind, s in got.items():
        calls = recipe_values.calls(s)
        args, kw = calls['exp.burn']
        assert args == [1] and 'points' not in kw and 'choose' not in kw, (kind, s)
        assert kw['estimator'] == 'separated' and kw['monitor_doubt'] == window.monitorDoubt(), (kind, s)
        assert kw['errors'] == errors and calls['print'] == (['<call burn.summary>'], {}), (kind, s)
    assert recipe_values.calls(got['gid']) == recipe_values.calls(got['reflectivity']), got
    # review H1: both are `burn = exp.burn(1, ...)` then `print(burn.summary())`, and live.parse remakes each
    for kind, s in got.items():
        assert [(st['kind'], st.get('targets'), st['value']['call']) for st in recipe_values.skeleton(s)] == [
            ('assign', ['burn'], 'exp.burn'), ('expr', None, 'print')], (kind, s)
        call = live.parse(s)
        assert call.method == 'burn' and call.args == [1], (kind, s)
    assert recipe_values.skeleton(got['gid']) == recipe_values.skeleton(got['reflectivity']), got
    _golden('burn_script', dict({k: recipe_values.parse(s) for k, s in got.items()},
                                **{TEXT['burn_script'] + '_text': got[TEXT['burn_script']]}))
    assert recorder.exceptions == []


def test_the_dynamics_items_are_as_before(window, qapp, recorder, tmp_path, monkeypatch):
    import warnings
    spec = synth.make_gid_burn_dataset(tmp_path / 'gid')
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [0])
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        window.dynamicsTab.usePushButton.click()
    qapp.processEvents()
    assert window.dynamicsResult is not None
    got = []
    monkeypatch.setattr(window, 'saveToWorkbook', lambda kind, items, auto=False: got.append([kind, _items(items)]))
    window.saveDynamicsToWorkbook()
    assert got and got[0][0] == 'other'
    # one run, so one recipe for every item (#819: the golden keeps the first item's text alone)
    assert len(got) == 1 and len({it['recipe'] for it in got[0][1]}) == 1, got
    # review H1: the recipe is the FitOptions import and `run = exp.dynamics(...)`, and live.parse remakes it
    recipe = got[0][1][0]['recipe']
    sk = recipe_values.skeleton(recipe)
    assert sk[0] == dict(kind='from', module='lss_core.fitcore.peaks', level=0, names=['FitOptions']), sk
    assert [(st['kind'], st.get('targets'), st['value']['call']) for st in sk[1:]] == [
        ('assign', ['run'], 'exp.dynamics')], sk
    call = live.parse(recipe)
    assert call.method == 'dynamics' and call.args == [[1]], recipe
    _golden('dynamics_items', _parsed_items(got, TEXT['dynamics_items']), fitted=DYN_FITTED)
    assert recorder.exceptions == []


def test_the_recipes_compared_as_values_are_no_loophole():
    """#819's relaxation on copies of the goldens (no window): in the parsed values a new keyword, GIDParams field or
    monitor_doubt threshold passes; a changed value, a number moved past its tolerance, a lost key, a changed type, a
    list of another length, a call added or lost, a change of a recipe's statements (review H1: a dropped import, a
    renamed target, a call left unassigned, statements reordered, a statement added or put under an if), a new key
    outside the keyword arguments and a changed word or number of a kept text all fail. recipe_values.held is pinned
    to the paths below a call's '().kw' (review L3), and a recipe that is not Python or holds a literal Python cannot
    evaluate fails with an AssertionError (review I1, I2)."""
    import copy

    def load(name):
        with open(os.path.join(REF, name + '.json')) as f:
            return json.load(f)
    gid, cut, burn = load('gid_script'), load('gid_cut_items'), load('burn_script')

    def passes(want, edit, fitted=()):
        got = copy.deepcopy(want)
        edit(got)
        try:
            _same(got, want, fitted=fitted)
        except AssertionError:
            return False
        return True

    def moved(path, factor):
        def edit(g):
            *head, last = path
            for k in head:
                g = g[k]
            g[last] *= factor
        return edit
    q = ('db_pos', 'script', 'calls', 'exp.gid()', 'kw')
    fields = ('default', 'params', 'calls', 'GIDParams()', 'kw')
    h_recipe = ('h_fitted', 0, 1, 0, 'recipe')
    doubt = h_recipe + ('calls', 'exp.gid()', 'kw', 'monitor_doubt')

    def at(path, f):
        def edit(g):
            for k in path:
                g = g[k]
            f(g)
        return edit
    # new keys pass: a keyword of exp.gid, a GIDParams field (in the recipe and in the params), a FitOptions field,
    # a monitor_doubt threshold, a burn keyword
    assert passes(gid, at(q, lambda d: d.update(new_keyword=1.0)))
    assert passes(gid, at(fields, lambda d: d.update(new_field='x')))
    assert passes(gid, at(('default', 'script', 'calls', 'GIDParams()', 'kw'), lambda d: d.update(new_field=2)))
    assert passes(cut, at(h_recipe + ('calls', 'peaks.FitOptions()', 'kw'), lambda d: d.update(new=1)), CUT_FITTED)
    assert passes(cut, at(doubt, lambda d: d.update(new_threshold=0.5)), CUT_FITTED)
    assert passes(burn, at(('gid', 'calls', 'exp.burn()', 'kw'), lambda d: d.update(new_keyword=None)))
    # a changed value fails: a word, a number past REL (1e-9) in the recipe and the params, past FIT_REL (1e-6) in
    # the cut's recipe (in its calls and in its statements); within them it passes
    assert not passes(gid, at(fields, lambda d: d.update(response='physical')))
    assert not passes(gid, moved(q + ('db_pos', 0), 1 + 1e-8))
    assert passes(gid, moved(q + ('db_pos', 0), 1 + 1e-11))
    assert not passes(gid, moved(fields + ('hard_slit_offset_mm',), 1 + 1e-8))
    assert not passes(cut, moved(doubt + ('monc_drop',), 1 + 1e-5), CUT_FITTED)
    assert passes(cut, moved(doubt + ('monc_drop',), 1 + 1e-7), CUT_FITTED)
    assert not passes(cut, moved(h_recipe + ('calls', 'gid.cut()', 'args', 1, 0), 1 + 1e-5), CUT_FITTED)
    cut_range = h_recipe + ('statements', 4, 'value', 'args', 1, 'literal', 0)
    assert not passes(cut, moved(cut_range, 1 + 1e-5), CUT_FITTED)
    assert passes(cut, moved(cut_range, 1 + 1e-7), CUT_FITTED)
    assert not passes(burn, moved(('gid', 'calls', 'exp.burn()', 'kw', 'errors', 'sigma'), 1 + 1e-8))
    # a lost key fails: a GIDParams keyword, a params field, a monitor_doubt threshold, a burn keyword
    assert not passes(gid, at(('default', 'script', 'calls', 'GIDParams()', 'kw'), lambda d: d.pop('beam_levels')))
    assert not passes(gid, at(fields, lambda d: d.pop('row_max')))
    assert not passes(cut, at(doubt, lambda d: d.pop('spike')), CUT_FITTED)
    assert not passes(burn, at(('gid', 'calls', 'exp.burn()', 'kw'), lambda d: d.pop('beam_mm')))
    # a changed type fails: a bool for its integer and an integer for its bool, an integer for its float and a float
    # for its integer, a dict for a scalar
    assert not passes(gid, at(fields, lambda d: d.update(pinhole=1)))
    assert not passes(gid, at(fields, lambda d: d.update(columns=True)))
    assert not passes(gid, at(fields, lambda d: d.update(hard_slit_offset_mm=32)))
    assert not passes(gid, at(fields, lambda d: d.update(columns=3.0)))
    assert not passes(gid, at(('relax', 'script', 'calls', 'exp.gid()', 'kw'), lambda d: d.update(relax=1)))
    assert not passes(gid, at(('bad_pixels', 'script', 'calls', 'exp.gid()', 'kw'),
                              lambda d: d.update(bad_pixel_factor=3.0)))
    assert not passes(cut, at(doubt, lambda d: d.update(level={'level': 1})), CUT_FITTED)
    # a list of another length fails: db_pos, monitor_doubt's tests, the scans, a subset's points
    assert not passes(gid, at(q + ('db_pos',), lambda d: d.append(1.0)))
    assert not passes(cut, at(doubt + ('tests',), lambda d: d.pop()), CUT_FITTED)
    assert not passes(gid, at(('default', 'script', 'calls', 'exp.gid()', 'args', 0), lambda d: d.append(3)))
    assert not passes(gid, at(('subset', 'script', 'calls', 'exp.gid()', 'kw', 'points', '1'), lambda d: d.pop()))
    # a call added or lost fails, and so does a new key beside a call's args and kw, a case's or an item's new key
    assert not passes(gid, at(('default', 'script', 'calls'), lambda d: d.update({'new()': dict(args=[], kw={})})))
    assert not passes(gid, at(('default', 'script', 'calls'), lambda d: d.pop('gid.save()')))
    assert not passes(cut, at(('v', 0, 1, 0, 'recipe', 'calls'), lambda d: d.update({'again()': dict(args=[], kw={})})),
                      CUT_FITTED)
    assert not passes(gid, at(('default', 'script', 'calls', 'exp.gid()'), lambda d: d.update(more=1)))
    assert not passes(gid, at(('default',), lambda d: d.update(new_key=1)))
    assert not passes(cut, at(('v', 0, 1, 0), lambda d: d.update(new_key=1)), CUT_FITTED)
    # review H1, the reviewer's three mutations on the parsed goldens: legacy's import line dropped, relax's
    # `gid = exp.gid(` made `g = exp.gid(`, the V cut's `cut = gid.cut(` left unassigned (`gid.cut(`)
    assert not passes(gid, at(('legacy', 'script', 'statements'), lambda d: d.pop(0)))
    assert not passes(gid, at(('relax', 'script', 'statements', 1), lambda d: d.update(targets=['g'])))
    assert not passes(cut, at(('v', 0, 1, 0, 'recipe', 'statements', 3),
                              lambda d: (d.pop('targets'), d.update(kind='expr'))), CUT_FITTED)
    # and on the kept texts, through the parser: the same three, statements reordered, a statement added, one under
    # an if; a new keyword in the text still passes
    default, h_text = gid['default']['text']['script'], cut['h_fitted'][0][1][0]['recipe_text']
    want_default, want_h = gid['default']['script'], cut['h_fitted'][0][1][0]['recipe']

    def text_passes(text, want, fitted=()):
        try:
            _same(recipe_values.parse(text), want, fitted=fitted)
        except AssertionError:
            return False
        return True
    lines = default.split('\n')
    assert text_passes(default, want_default) and text_passes(h_text, want_h, CUT_FITTED)
    assert text_passes(default.replace("axes='Q'", "axes='Q', new_keyword=1"), want_default)
    assert lines[0] == 'from lss_core.gid import GIDParams' and lines[1].startswith('gid = exp.gid(')
    for mutated in ('\n'.join(lines[1:]), default.replace('gid = exp.gid(', 'g = exp.gid('),
                    '\n'.join([lines[0], lines[2], lines[1]]), default + '\nimport os', default + '\nx = 5',
                    '\n'.join(lines[:1] + ['if False:'] + ['    ' + s for s in lines[1:]])):
        assert not text_passes(mutated, want_default), mutated
    assert '\ncut = gid.cut(' in h_text
    assert not text_passes(h_text.replace('\ncut = gid.cut(', '\ngid.cut('), want_h, CUT_FITTED)
    # held is pinned: below a call's '().kw' only, never a call named '...kw', a positional dict's key 'kw', a
    # keyword named 'kwargs' or a path without the call's '()'
    held = recipe_values.held
    assert held('$.c.script.calls.exp.gid().kw') and held('$.c.script.calls.exp.gid().kw.monitor_doubt')
    assert held('$.c.script.calls.f().kw.errors.sigma')
    for where in ('$.c.script.calls.x.kw()', '$.c.script.calls.f().args[0].kw', '$.c.script.calls.f().kwargs',
                  '$.c.script.calls.f().kw_extra', '$.c.script.kw', '$.c.kw.x', '$.c.script.statements[0].value',
                  '$.c.script.calls', '$.c.script.calls.exp.gid()'):
        assert not held(where), where
    assert not passes(gid, at(('default', 'script', 'statements', 1), lambda d: d.update(kw=1)))
    # a recipe that is not Python, or a literal with an unhashable key: an AssertionError that says so
    with pytest.raises(AssertionError, match='not Python'):
        recipe_values.parse('gid = exp.gid([1, 2]')
    with pytest.raises(AssertionError, match='cannot be evaluated'):
        recipe_values.parse('f(x={[1]: 2})')
    # the kept texts: a word or a number of the default's script and of the reflectivity burn's text
    assert not passes(gid, at(('default', 'text'), lambda d: d.update(script=d['script'].replace("'Q'", "'Qz'"))))
    assert not passes(gid, at(('default', 'text'), lambda d: d.update(script=d['script'].replace('[1, 2]', '[1, 3]'))))
    assert not passes(burn, lambda d: d.update(reflectivity_text=d['reflectivity_text'].replace('0.05', '0.06')))
    # each golden keeps one text, at the place TEXT names
    assert sorted(k for k in gid if 'text' in gid[k]) == ['default']
    assert sorted(k for k in burn if k.endswith('_text')) == ['reflectivity_text']
    assert 'recipe_text' in cut['h_fitted'][0][1][0] and 'recipe_text' not in cut['v'][0][1][0]
    dyn = load('dynamics_items')
    assert ['recipe_text' in it for it in dyn[0][1]] == [True] + [False] * (len(dyn[0][1]) - 1)


def test_a_window_save_of_dynamics_has_a_recipe_that_remakes_it(window, qapp, recorder, tmp_path, monkeypatch):
    """#600: the window's Dynamics save carries the run's recipe with the error model it ran with (as the Experiment
    layout's Dynamics page does), and live.remake gives the same items from it."""
    import warnings
    from lss_core import dynamics, live
    from lss_core.experiment import Experiment
    spec = synth.make_gid_burn_dataset(tmp_path / 'gid')
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [0])
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        window.dynamicsTab.usePushButton.click()
    qapp.processEvents()
    got = []
    monkeypatch.setattr(window, 'saveToWorkbook', lambda kind, items, auto=False: got.append(items))
    window.saveDynamicsToWorkbook()
    items = got[0]
    assert items and all('errors=' in it['recipe'] for it in items)
    assert len({it['recipe'] for it in items}) == 1
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        call, res, used, _pts = live.remake(items[0]['recipe'], items[0]['scans'], Experiment(spec))
    _kind, again = live.item_for(call, res, used)
    assert len(again) == len(items)
    for a, b in zip(again, items):
        assert a['columns'] == b['columns'] and a['label'] == b['label']
        assert np.allclose(np.asarray(a['data'], float), np.asarray(b['data'], float), equal_nan=True)
    assert recorder.exceptions == []


# ---------------------------------------------------------------- the final fix round of #399 part 3
def test_the_window_takes_the_pinhole_distance_by_the_cores_rule(window, qapp, recorder, tmp_path, monkeypatch):
    """One distance rule: the window's frame list takes each frame's S4 (pinhole) distance from
    lss_core.experiment.pinhole_distance, the core's rule, not from a copy of it."""
    import mainwindow
    from lss_core import experiment
    gidkeep.keep(monkeypatch)
    calls = []

    def spy(params):
        calls.append(params)
        return experiment.pinhole_distance(params)
    monkeypatch.setattr(mainwindow, 'pinhole_distance', spy)
    spec, truth = gp.make_set(str(tmp_path / 'set'), levels=2, points=11)
    window.prefs['auto_save'] = False
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, _rows(window, truth.scan_numbers()))
    job = getattr(window, 'gidJob', None)
    if job is not None:
        job.wait(120)
    qapp.processEvents()
    assert window.pil_PDist and len(calls) >= len(window.pil_PDist)
    assert recorder.exceptions == []


def test_the_windows_line_cut_items_are_cut_items(loaded, qapp, dataset, recorder, monkeypatch, tmp_path):
    """saveCutsToWorkbook's line cuts go through lss_core.gid.cut_item as its GID cut does, and their items are what
    the window wrote before: label '<label>, <direction> <range>', columns, settings, fits, no fit_distance."""
    import mainwindow
    w = loaded
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    sweep.state_pilatus_one_frame(w, qapp, dataset)
    w.ui.pilCutDirComboBox.setCurrentIndex(2)
    w.ui.pilIntRangeLineEdit.setText('90:110')
    w.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    w.cutFitPushButton.click()
    labels = []
    real = mainwindow.gidmod.cut_item

    def spy(*a, **k):
        labels.append(k.get('label'))
        return real(*a, **k)
    monkeypatch.setattr(mainwindow.gidmod, 'cut_item', spy)
    got = []
    monkeypatch.setattr(w, 'saveToWorkbook', lambda kind, items, auto=False: got.append((kind, items)))
    w.saveCutsToWorkbook()
    (kind, items), = got
    curves = w.cutCurves()
    assert kind == 'line cut' and curves and labels == [c[0] for c in curves]
    direction, rng = str(w.ui.pilCutDirComboBox.currentText()), str(w.ui.pilIntRangeLineEdit.text())
    fits = dict(w.cutFitResults)
    assert fits
    for it, (label, x, y, sg, _scale) in zip(items, curves):
        assert it['label'] == '%s, %s %s' % (label, direction, rng)
        assert it['columns'] == [direction.split()[0] + ' x', 'I', 'dI'] and it['scans'] == [1]
        assert it['settings'] == dict(direction=direction, range=rng, axes=str(w.ui.pilAxesComboBox.currentText()))
        assert it['fits'] == ([(label, fits[label])] if label in fits else [])
        assert np.array_equal(it['data'], np.column_stack([x, y, sg]), equal_nan=True)
        assert 'fit_distance' not in it and 'recipe' in it
    assert recorder.exceptions == []
