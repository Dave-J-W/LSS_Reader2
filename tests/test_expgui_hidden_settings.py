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


# ---------------------------------------------------------------- 2. the calibrated foils on Absorbers › Foils

OFF = {'calibrated_foils': False}


def test_the_calibrated_foils_are_on_by_default_and_reach_every_experiment_as_the_object(exact):
    from lss_core.addendum import too_long
    from lss_core.prereduce import PreReduction as P
    from expgui import divide as D
    from expgui import refl as R
    v = D.value_of(None)
    assert v['calibrated_foils'] is True and D.pre(None).calibrated_foils is True and D.pre(None) == P()
    old = {'by': 'Monc', 'gain': True, 'gain_monp': True, 'absorbers': True}          # kept before the key existed
    assert D.value_of(old)['calibrated_foils'] is True and D.stored(old) is None
    assert D.stored({'calibrated_foils': True}) is None and D.stored(OFF) == dict(D.DEFAULT, calibrated_foils=False)
    assert D.pre(OFF) == P(calibrated_foils=False) and not D.pre(OFF).keywords_say_all()
    for exp in D.TAKES:                       # the absorbers act on every detector's data: every experiment takes it
        assert D.for_experiment(OFF, exp) == dict(D.DEFAULT, calibrated_foils=False), exp
        assert D.for_experiment(None, exp) is None, exp
    assert D.apply({'absfac': None}, OFF) == {'pre': P(calibrated_foils=False)} and D.apply({}, None) == {}
    assert D.pre(OFF).call_kw('reflectivity') == {'pre': P(calibrated_foils=False)}
    assert "pre=PreReduction(calibrated_foils=False)" in R.script_line([6, 7], dict(R.DEFAULTS, divide=OFF))
    assert 'pre=' not in R.script_line([6, 7], dict(R.DEFAULTS))                       # the default: as before
    # said where the absorbers are out; with them in no factor is taken, so the foils are not named
    assert D.absorbers_text(None) == 'absorbers out' and D.absorbers_text(OFF) == 'absorbers out, 50 µm Al'
    assert D.absorbers_text(dict(OFF, absorbers=False)) == 'absorbers in'
    assert '50 µm Al per unit' in D.absorbers_tip(OFF) and '50 µm' not in D.absorbers_tip(None)
    assert D.describe(OFF).endswith("over the absorbers' transmission, 50 µm Al per unit.")
    assert D.frame_label(OFF, 'gid', gain_known=False) == 'counts / Monc / gain, absorbers out, 50 µm Al'
    for by in D.BYS:
        for val in (dict(OFF, by=by), dict(OFF, by=by, flat_field='stored')):
            assert len(D.absorbers_text(val)) <= 24 and not too_long(D.absorbers_tip(val))
            assert not too_long(D.describe(val)), val


def test_the_foils_tab_shows_the_tick_and_says_each_change(qapp, recorder):
    from expgui import divide as D
    from expgui.absorbersdialog import AbsorbersDialog
    d = AbsorbersDialog()
    got = []
    d.valueChanged.connect(got.append)
    c = d.calibratedCheck
    assert c.objectName() == 'absorbersCalibratedFoilsCheckBox' and c.text() == 'Calibrated foils where known'
    assert c.isChecked() and c.property('addendum') == 'exp.absorbers.calibrated-foils'
    assert '2 to 15 keV' in d.findChild(type(d.transmissionLabel), 'absorbersCalibratedFoilsLabel').text()
    d.set_value(OFF)                                                       # the stored value shown, not said
    assert not c.isChecked() and got == []
    d.set_value(None)
    assert c.isChecked() and got == []
    c.setChecked(False)
    assert got == [dict(D.DEFAULT, calibrated_foils=False)] and d.outCheck.isChecked()
    d.outCheck.setChecked(False)                                           # the switch keeps the foils' choice
    assert got[-1] == dict(D.DEFAULT, calibrated_foils=False, absorbers=False)
    d.outCheck.setChecked(True)
    c.setChecked(True)
    assert got[-1] == D.DEFAULT and D.stored(got[-1]) is None
    d.deleteLater()
    assert recorder.exceptions == []


def test_the_foils_tick_is_kept_and_reaches_every_experiment(qapp, recorder, tmp_path, prefs, exact):
    from lss_core import preferences
    from expgui import divide as D
    w = _window(qapp, tmp_path)
    try:
        w.open_absorbers_dialog()
        w.absorbersDialog.calibratedCheck.setChecked(False)
        qapp.processEvents()
        want = dict(D.DEFAULT, calibrated_foils=False)
        assert w.divide == want and preferences.load()[D.PREF] == want
        for exp in D.TAKES:
            assert w.models[exp].settings['divide'] == want, exp
        assert '50 µm Al per unit' in w.statusBar().currentMessage()
        w.goto('fluorescence', 'reduce')
        qapp.processEvents()
        assert w.badgeBar.labels['absorbers'].text() == 'absorbers out, 50 µm Al'
        w.normDialog.restoreButton.click()                                 # Monitors and detectors' restore: kept
        qapp.processEvents()
        assert w.divide == want and w.absorbersDialog.calibratedCheck.isChecked() is False
        w.absorbersDialog.calibratedCheck.setChecked(True)                 # the default: nothing kept
        qapp.processEvents()
        assert w.divide is None and D.PREF not in preferences.load()
        for exp in D.TAKES:
            assert w.models[exp].settings.get('divide') is None, exp
        assert w.badgeBar.labels['absorbers'].text() == 'absorbers out'
        w.absorbersDialog.hide()
    finally:
        w.close()
    assert recorder.exceptions == []


@pytest.mark.skipif(not __import__('os').path.exists('sample_data/NX_school/2026sep/20260923'),
                    reason='NX_school data not present')
def test_the_foils_tick_moves_a_reduction_by_the_two_factors_ratio_and_its_recipe_remakes_it():
    """On NX scan 6 (absorber setting 41, at the file's energy), GIXOS's profile with 50 µm Al per unit is the one
    with the calibrated foils times the ratio of the two factors, point by point; its recipe names the object and
    remakes it. At the default the recipe is as before."""
    import numpy as np
    from lss_core import absorbers as ab
    from lss_core import live
    from lss_core.experiment import Experiment
    from expgui import gixos as X
    exp = Experiment('sample_data/NX_school/2026sep/20260923')
    base = X.gixos_job(exp, [6], dict(X.DEFAULTS))
    off = X.gixos_job(exp, [6], dict(X.DEFAULTS, divide=OFF))
    assert 'pre=' not in base.gioxs_recipe
    assert 'pre=PreReduction(calibrated_foils=False)' in off.gioxs_recipe
    n = 41
    assert exp.frames([6])[0].absorber == n
    ratio = ab.attenuation(exp.absorber_model(6, False), n) / ab.attenuation(exp.absorber_model(6, True), n)
    assert 0.2 < ratio < 0.5                                               # the calibrated foils are thicker
    (_n, a), (_m, b) = base.gioxs.profiles[0], off.gioxs.profiles[0]
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = np.isfinite(a[:, 1]) & (a[:, 1] != 0)
    assert ok.sum() > 100
    assert np.allclose(b[ok, 1], ratio * a[ok, 1], rtol=1e-12, atol=0)
    assert np.array_equal(b[:, 0], a[:, 0], equal_nan=True)
    _call, again, _scans, _points = live.remake(off.gioxs_recipe, [6], exp)
    assert np.array_equal(np.asarray(again.profiles[0][1], float), b, equal_nan=True)


# ---------------------------------------------------------------- 3. the Pilatus tab says what its default reads

def _notes(d):
    """(the legacy note shown, the default line shown, the default line's text)."""
    return not d.flatLegacyNote.isHidden(), not d.flatDefaultNote.isHidden(), d.flatDefaultNote.text()


@pytest.mark.parametrize('pref_exact', [True, False])
def test_the_pilatus_tab_says_which_reading_its_default_gives_and_why(qapp, recorder, monkeypatch, pref_exact):
    """One of the two lines always says what the flat field's default reads and why (it follows the old GUI's
    preference "PILATUS3: as camserver stored", ``images.FLAT_FIELD_EXACT``), and a choice made here says what the
    default would read; what the default follows, and the value at the default, are as before."""
    from lss_core import images
    from expgui import divide as D
    from expgui import normdialog as N
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', pref_exact)
    d = N.NormDialog()
    got = []
    d.valueChanged.connect(got.append)
    pref = 'the old GUI\'s preference "PILATUS3: as camserver stored"'
    assert d.flatButtons[pref_exact].isChecked() and D.flat_field_exact(None) is pref_exact   # the default, as before
    if pref_exact:
        assert _notes(d) == (False, True, 'The default reads Exact now: it follows %s, which is unticked.' % pref)
    else:
        assert _notes(d)[:2] == (True, False) and N.flat_default_text(None) == ''
    d.flatButtons[not pref_exact].setChecked(True)                          # the other reading, chosen here
    assert got[-1] == dict(D.DEFAULT, flat_field='exact' if not pref_exact else 'stored')
    assert _notes(d) == (False, True, 'Chosen here; the default would read %s, as %s is %s.'
                         % (N.FLAT_LABELS[pref_exact], pref, 'unticked' if pref_exact else 'ticked'))
    d.flatButtons[pref_exact].setChecked(True)                              # the default's reading: the default
    assert got[-1] == D.DEFAULT and D.stored(got[-1]) is None
    assert _notes(d)[:2] == ((False, True) if pref_exact else (True, False))
    # a choice kept while the old GUI's preference changed since: the default would read the same
    d.set_value({'flat_field': 'exact' if pref_exact else 'stored'})
    assert _notes(d)[2] == ('Chosen here; the default would read %s too, as %s is %s.'
                            % (N.FLAT_LABELS[pref_exact], pref, 'unticked' if pref_exact else 'ticked'))
    d.deleteLater()
    assert recorder.exceptions == []


# ---------------------------------------------------------------- 4. Settings › Experiment options (interim)

DEFAULT_PEAKS = 'Peak fits: gaussian, linear background, as many peaks as found, up to 3, prominence 5 σ.'
DEFAULT_LINES = ('Preset: Tail, scatter held (default at the release). Line fit: gaussian, quadratic background, 1 '
                 'peak, prominence 5 σ. Lines: width auto, noise 0.12 keV, escapes stripped, pile-up auto.')


def test_the_interim_dialog_opens_from_the_settings_menu_and_changes_nothing_at_the_defaults(qapp, recorder,
                                                                                             tmp_path, prefs):
    from PyQt5.QtWidgets import QAction, QMenu
    from expgui import refl as R
    w = _window(qapp, tmp_path)
    try:
        titles = [a.text().replace('&', '') for a in w.menuBar().actions()]
        assert titles.index('Settings') == titles.index('View') + 1 == titles.index('Tools') - 1
        menu = w.findChild(QMenu, 'expSettingsMenu')
        a = w.findChild(QAction, 'expInterimAction')
        assert a in menu.actions() and a.text() == 'Experiment options (interim)…'
        assert a.property('addendum') == 'exp.interim'
        stored = prefs.read_text() if prefs.exists() else None
        a.trigger()
        qapp.processEvents()
        d = w.interimDialog
        assert d.isVisible() and d.windowTitle() == 'Experiment options (interim)' and d.parent() is w
        intro = d.introLabel.text()
        assert intro.startswith('A temporary home') and ('until the owner chooses between a preferences dialog, a new '
                                                         'experiment subtab, or the existing subtabs') in intro
        assert [b.title() for b in (d.foilPriorCheck.parent(), d.peakFitLabel.parent(), d.elementsCheck.parent())] == [
            'Reflectivity', 'GID', 'Fluorescence']
        # the defaults on show, as the code reads them, and nothing written
        assert d.foilPriorCheck.isChecked() and d.lowBackgroundSpin.value() == 3.5
        assert not d.keepSaturatedCheck.isChecked()
        assert not d.dataWeightsCheck.isChecked() and not d.recommendedCheck.isChecked() and d.elementsCheck.isChecked()
        assert d.peakFitLabel.text() == DEFAULT_PEAKS and d.mcaFitLabel.text() == DEFAULT_LINES
        assert (prefs.read_text() if prefs.exists() else None) == stored
        w.refl.reduce()                             # no file: the preferences followed all the same, as before
        assert not {'foil_prior', 'keep_saturated', 'low_background'} & set(w.refl.settings)
        assert 'foil_prior' not in R.reflectivity_kwargs(w.refl.settings)
        d.hide()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_each_interim_control_keeps_its_preference_and_reaches_what_reads_it(qapp, recorder, tmp_path, prefs):
    from lss_core import preferences
    from expgui import interim as I
    from expgui import refl as R
    _store(peak_fit={'shape': 'lorentzian', 'n_peaks': 2, 'x_range': [0.1, 0.5]})       # the old GUI's Fit options…
    w = _window(qapp, tmp_path)
    try:
        d = w.show_interim()
        # Reflectivity: kept, and taken at its next reduction, as File › Preferences…'s rows
        d.foilPriorCheck.setChecked(False)
        d.lowBackgroundSpin.setValue(5.0)
        d.keepSaturatedCheck.setChecked(True)
        p = preferences.load()
        assert (p['patch_foil_prior'], p['ref_low_background'], p['ref_keep_saturated']) == (False, 5.0, True)
        assert 'foil_prior' not in w.refl.settings
        w.refl.reduce()
        kw = R.reflectivity_kwargs(w.refl.settings)
        assert kw['foil_prior'] is False and kw['saturated'] == 'keep' and kw['errors'].low_background == 5.0
        line = R.script_line([6, 7], w.refl.settings)
        assert ', foil_prior=False, ' in line and ", saturated='keep', " in line and "'low_background': 5.0" in line
        pd = w.show_preferences()                   # one preference: File › Preferences… shows the same
        assert not pd.prefPatchFoilPriorCheckBox.isChecked() and pd.prefLowBackgroundSpinBox.value() == 5.0
        assert pd.prefRefKeepSaturatedCheckBox.isChecked()
        pd.close()
        # Fluorescence: kept, and each file opened starts with them
        d.dataWeightsCheck.setChecked(True)
        d.recommendedCheck.setChecked(True)
        d.elementsCheck.setChecked(False)
        p = preferences.load()
        assert (p['mca_fit_data_weights'], p['mca_fit_recommended'], p['mca_elements']) == (True, True, False)
        fm = w.models['fluorescence']
        fm.reset_file()                                                      # as a file opens
        assert (fm.settings['poisson'], fm.settings['recommended'], fm.settings['elements']) == (False, True, False)
        # GID: the stored peak fits shown, what GID takes when a file opens
        gm = w.models['gid']
        gm.reset_file()
        assert d.peakFitLabel.text() == 'Peak fits: %s.' % I.fit_options_text(gm.settings['fit_options'])
        assert d.peakFitLabel.text() == ('Peak fits: lorentzian, linear background, 2 peaks, prominence 5 σ, range '
                                         '0.1 to 0.5.')
        _store(mca_line_options={'width': 'detector', 'noise_kev': 0.1, 'strip_escape': False, 'pileup': False})
        d.hide()
        d.show()                                                             # read afresh when it shows
        assert d.mcaFitLabel.text().endswith('Lines: width detector, noise 0.1 keV, no escapes, pile-up off.')
        # back at the defaults: Reflectivity's keys go again
        d.foilPriorCheck.setChecked(True)
        d.lowBackgroundSpin.setValue(3.5)
        d.keepSaturatedCheck.setChecked(False)
        w.refl.reduce()
        assert not {'foil_prior', 'keep_saturated', 'low_background'} & set(w.refl.settings)
        assert d.classicButton.isEnabled()                                   # the way to the old Fit options…
        d.classicButton.click()
        qapp.processEvents()
        assert tuple(w.cell_shown()) == ('gid', 'classic')
        d.hide()
    finally:
        w.close()
    assert recorder.exceptions == []
