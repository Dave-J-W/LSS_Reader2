"""#961 batch C: the hidden settings made visible (the owner, 2027-01-01: "on all the hidden options you are finding:
make accessible in the detector GUI panels (pilatus, vortex, monitors) or if only applicable to a single
experiment-type, find somewhere to put for now until we decide whether to make it a preferences dialog, a new
experiment subtab, or to integrate into existing experiment subtabs").

Each setting changed the Experiment layout's numbers with no control where the data or the experiment is. Each now
has one, which reads and writes the same stored setting or preference the code already reads: it shows the stored
value, a change is kept there and reaches the reduction it governs, and at the default nothing changes."""
import pytest

pytestmark = pytest.mark.usefixtures('qapp')

RULE_PAGES = ('reflectivity', 'gid', 'fluorescence')         # the models whose reductions take the monitor rule


@pytest.fixture
def prefs(tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_PREFS', str(tmp_path / 'prefs.json'))
    return tmp_path / 'prefs.json'


@pytest.fixture
def exact(monkeypatch):
    """The old GUI's preference "PILATUS3: as camserver stored" at its default, unticked (put back after)."""
    from lss_core import images
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', True)


def _window(qapp, tmp_path):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.show()
    qapp.processEvents()
    return w


def _store(**kw):
    from lss_core import preferences
    p = preferences.load()
    p.update(kw)
    assert preferences.save(p) is None


# ---------------------------------------------------------------- 1. the monitor rule on the Monitors tab

def test_the_monitor_rule_adds_nothing_at_its_defaults_and_its_words_keep_the_tooltip_short(exact):
    from lss_core import monitordoubt as md
    from lss_core.addendum import too_long
    from expgui import divide as D
    from expgui import monitorrule as MR
    assert MR.value_of(None) == MR.value_of({}) == md.Settings().as_dict() == MR.DEFAULT
    assert MR.stored(MR.DEFAULT) == {} and MR.word_forms({}) == [] and not MR.own_tests(None)
    for exp in D.TAKES:                                    # at the defaults every tooltip is as before
        for v in (None, {'by': 'Monp'}, {'flat_field': 'stored'}):
            assert D.badge_tip(v, exp, rule=MR.DEFAULT) == D.badge_tip(v, exp) == D.badge_tip(v, exp, rule={})
    two = dict(MR.DEFAULT, level=2)
    assert MR.stored(two) == two and MR.word_forms(two)[0] == 'monitor rule at level 2 (drifts)'
    assert D.badge_tip(None, 'gid', rule=two) == ('Every experiment divides by Monc, with its gain correction; '
                                                  'monitor rule at level 2 (drifts).')
    assert D.badge_tip({'flat_field': 'stored'}, 'reflectivity', rule={'level': 0}) == (
        'Reflectivity divides each frame by Monc, and the patch joins the scans; Pilatus: flat field as stored; '
        'monitor rule at level 0 (none).')
    own = dict(MR.DEFAULT, level=3, monc_drop=0.07, tests=['step'])
    assert MR.own_tests(own) and MR.own_tests(dict(MR.DEFAULT, drift=0.2)) and not MR.own_tests(two)
    assert MR.tests_text(own) == 'Its own tests and thresholds: 1 of the 10 tests; Monc drop 7 %.'
    assert MR.tests_text(dict(MR.DEFAULT, witness_sigma=3.0)).endswith('other values of the preference changed.')
    assert MR.describe(two) == ('The monitor rule is at level 2 (drifts); Reflectivity, the GID maps, the burn '
                                'tests, XFNTR and EXAFS take it.')
    # the longest heads with both Pilatus settings: the rule's words shorten, the tooltip stays one short sentence
    for exp in D.TAKES:
        for by in D.BYS:
            for v in ({'by': by}, {'by': by, 'gain': False, 'flat_field': 'stored', 'bad_pixel_iterations': 2}):
                for rule in (two, own, {'level': 0, 'tests': []}):
                    tip = D.badge_tip(v, exp, False, rule)
                    assert not too_long(tip), tip
                    assert 'monitor rule' in tip, tip


def test_the_monitors_tab_shows_the_rule_and_says_each_change(qapp, recorder):
    from PyQt5.QtWidgets import QDialogButtonBox
    from lss_core import monitordoubt as md
    from expgui import monitorrule as MR
    from expgui.normdialog import NormDialog
    d = NormDialog()
    got, values = [], []
    d.monitorRuleChanged.connect(got.append)
    d.valueChanged.connect(values.append)
    combo = d.ruleLevelCombo
    assert [combo.itemText(i) for i in range(combo.count())] == ['0 none', '1 steps', '2 drifts', '3 strict']
    assert combo.currentData() == 1 and d.monitor_rule() == MR.DEFAULT               # the default on show
    assert d.ruleTestsLabel.text() == 'Its tests and thresholds are at their defaults.'
    assert 'GIXOS, GISAXS and the tracks do not' in d.ruleNote.text()
    assert combo.property('addendum') == d.ruleTestsButton.property('addendum') == 'exp.norm.monitor-rule'
    d.set_monitor_rule({'level': 3, 'monc_drop': 0.07})                                 # shown, not said
    assert combo.currentData() == 3 and d.monitor_rule()['monc_drop'] == 0.07 and got == []
    assert 'Monc drop 7 %' in d.ruleTestsLabel.text()
    d.set_monitor_rule(None)
    assert d.monitor_rule() == MR.DEFAULT and got == []
    combo.setCurrentIndex(combo.findData(2))                                             # the level: said at once
    assert got == [dict(MR.DEFAULT, level=2)] and values == []                           # the divide value untouched
    d.ruleTestsButton.click()                                                            # Tests and thresholds…
    rd = d.ruleDialog
    assert rd.isVisible() and all(b.isChecked() for b in rd.boxes.values()) and len(rd.boxes) == len(md.TESTS)
    assert (rd.spins['monc_drop'].value(), rd.spins['beam_strict'].value(), rd.spins['drift'].value()) == (5, 2, 10)
    rd.boxes['spike'].setChecked(False)
    rd.spins['monc_drop'].setValue(7.0)
    rd.buttons.button(QDialogButtonBox.Cancel).click()                                   # Cancel: nothing
    assert len(got) == 1 and not rd.isVisible()
    d.ruleTestsButton.click()
    assert rd.boxes['spike'].isChecked() and rd.spins['monc_drop'].value() == 5.0         # shown afresh
    rd.boxes['spike'].setChecked(False)
    rd.spins['monc_drop'].setValue(7.0)
    rd.buttons.button(QDialogButtonBox.Ok).click()                                       # OK: said, the level kept
    want = dict(MR.DEFAULT, level=2, monc_drop=0.07, tests=[t for t in md.TESTS if t != 'spike'])
    assert got[-1] == want and not rd.isVisible()
    assert got[-1]['drift'] == MR.DEFAULT['drift'] and got[-1]['ratio_step'] == MR.DEFAULT['ratio_step']
    assert d.ruleTestsLabel.text() == 'Its own tests and thresholds: 9 of the 10 tests; Monc drop 7 %.'
    d.restoreButton.click()                                                              # Restore defaults: it too
    assert got[-1] == MR.DEFAULT and combo.currentData() == 1
    d.deleteLater()
    assert recorder.exceptions == []


def test_a_monitor_rule_change_is_kept_and_reaches_the_experiments_that_take_it(qapp, recorder, tmp_path, prefs):
    from lss_core import preferences
    from expgui import fluo as F
    from expgui import gid as G
    from expgui import monitorrule as MR
    from expgui import refl as R
    w = _window(qapp, tmp_path)
    try:
        d = w.normDialog
        assert d.monitor_rule() == MR.DEFAULT and preferences.load()['monitor_doubt'] == {}
        for exp, model in w.models.items():                  # nothing set before a reduction, as before
            assert 'monitor_doubt' not in model.settings, exp
        d.ruleLevelCombo.setCurrentIndex(d.ruleLevelCombo.findData(2))
        qapp.processEvents()
        two = dict(MR.DEFAULT, level=2)
        assert preferences.load()['monitor_doubt'] == two and preferences.monitor_doubt() == two
        for exp, model in w.models.items():
            if exp in RULE_PAGES:
                assert model.MONITOR_DOUBT and model.settings['monitor_doubt'] == two, exp
            else:                                            # GIXOS, GISAXS, Alignment never take it
                assert not getattr(model, 'MONITOR_DOUBT', False) and 'monitor_doubt' not in model.settings, exp
        # what each reduction is given, and its recipe
        assert R.reflectivity_kwargs(w.refl.settings)['monitor_doubt'] == two
        assert "'level': 2" in R.script_line([6, 7], w.refl.settings)
        assert F.fluo_kwargs(w.models['fluorescence'].settings)['monitor_doubt'] == two
        assert str(two) in G.map_key(None, [6], w.models['gid'].settings)              # the map is made again
        assert 'The monitor rule is at level 2 (drifts)' in w.statusBar().currentMessage()
        for exp, named in (('gid', True), ('reflectivity', True), ('fluorescence', True), ('gixos', False),
                           ('gisaxs', False), ('alignment', False)):
            w.goto(exp, 'reduce')
            qapp.processEvents()
            assert ('monitor rule at level 2 (drifts)' in w.badgeBar.labels['norm'].toolTip()) is named, exp
        d.ruleLevelCombo.setCurrentIndex(d.ruleLevelCombo.findData(1))                   # the default again
        qapp.processEvents()
        assert preferences.load()['monitor_doubt'] == {} and w.refl.settings['monitor_doubt'] == MR.DEFAULT
        w.goto('gid', 'reduce')
        qapp.processEvents()
        assert 'monitor rule' not in w.badgeBar.labels['norm'].toolTip()
        _store(monitor_doubt={'level': 3})                  # changed elsewhere (the old GUI, Preferences…)
        w.open_norm_dialog()
        assert d.ruleLevelCombo.currentData() == 3
        d.hide()
    finally:
        w.close()
    assert recorder.exceptions == []
