"""The Experiment layout's "Monitors and detectors": its Pilatus and SDD/Vortex tabs (#918, #921 parts 2 and 3, #933).

The owner, 2026-12-26: "The monitor and detector dialog is just that, a section for each detector. To make it less
intimidating, make it tabbed with monitors, Pilatus, and SDD/Vortex tabs". 2026-12-31: "When you come upon some
decisions ... make them options that can be toggled on and off. If it applies across a data type, like fluorescence,
then put it in the tabs we've already made for each data type."

The tabs hold each data type's pre-reduction options, the Pilatus and Vortex sections of
``lss_core.prereduce.PreReduction``, in the layout's one setting (``expgui.divide``): the Pilatus flat field and
bad-pixel pass, the Vortex dead-time model. A default setting stays the default (``stored`` None, every recipe as
before), and a preference kept before these keys existed reads them at their defaults."""
import itertools

import pytest

pytestmark = pytest.mark.usefixtures('qapp')


@pytest.fixture
def prefs(tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_PREFS', str(tmp_path / 'prefs.json'))
    return tmp_path / 'prefs.json'


@pytest.fixture
def exact(monkeypatch):
    """The old GUI's preference at its default: PILATUS3 frames read with the exact flat field (put back after)."""
    from lss_core import images
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', True)


@pytest.fixture
def legacy(monkeypatch):
    """The old GUI's preference "PILATUS3: as camserver stored" ticked (put back after the test)."""
    from lss_core import images
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)


# ---------------------------------------------------------------- expgui.divide alone

def test_the_detector_keys_default_validate_and_reach_the_object(exact):
    from lss_core import prereduce
    from lss_core.prereduce import PreReduction
    from expgui import divide as D
    v = D.value_of(None)
    assert (v['flat_field'], v['bad_pixel_iterations'], v['bad_pixel_factor'], v['dead_time']) == (None, 0, 1,
                                                                                                   'real/live')
    assert D.stored(None) is None and D.pre(None) == PreReduction() and D.pre(None).is_default()
    # a preference kept before these keys existed (four keys) reads them at their defaults
    old = {'by': 'Monp', 'gain': True, 'gain_monp': True, 'absorbers': False}
    assert D.value_of(old) == dict(D.DEFAULT, by='Monp', absorbers=False)
    assert D.stored({'by': 'Monc', 'gain': True, 'gain_monp': True, 'absorbers': True}) is None
    # a value no control can show is refused, as a bad 'by' is
    for key, bad in (('flat_field', 'legacy'), ('flat_field', True), ('flat_field', 0), ('flat_field', ['exact']),
                     ('bad_pixel_iterations', -1), ('bad_pixel_iterations', 3), ('bad_pixel_iterations', 1.5),
                     ('bad_pixel_iterations', True), ('bad_pixel_iterations', '1'), ('bad_pixel_iterations', None),
                     ('bad_pixel_factor', 0), ('bad_pixel_factor', 41), ('bad_pixel_factor', 2.5),
                     ('bad_pixel_factor', float('nan')), ('bad_pixel_factor', float('inf')),
                     ('dead_time', 'paralysable'), ('dead_time', None)):
        with pytest.raises(ValueError, match=key):
            D.value_of({key: bad})
    one = {'bad_pixel_iterations': 1, 'bad_pixel_factor': 3.0}
    assert D.value_of(one)['bad_pixel_factor'] == 3 and type(D.value_of(one)['bad_pixel_factor']) is int   # 3.0
    # the factor of no pass changes nothing: it reads as its default, so the setting stays the default
    assert D.value_of({'bad_pixel_iterations': 0, 'bad_pixel_factor': 10}) == D.DEFAULT
    assert D.stored({'bad_pixel_factor': 10}) is None
    # the object carries them; the keywords the pages passed in stage 1 cannot (they need pre= itself)
    v = {'flat_field': 'stored', 'bad_pixel_iterations': 2, 'bad_pixel_factor': 10}
    p = D.pre(v)
    assert p == PreReduction(flat_field='stored', bad_pixel_iterations=2, bad_pixel_factor=10)
    assert p.exact_flat_field is False and D.pre({'flat_field': 'exact'}).exact_flat_field is True
    assert D.pre(None).exact_flat_field is None                                            # follows the global
    assert p.frame_kw() == {} and not p.keywords_say_all()
    assert prereduce.recipe(D.pre(None), absfac=None) == ({'absfac': None}, '')            # the default: as before
    assert prereduce.recipe(p, absfac=None)[1] == ("pre=PreReduction(flat_field='stored', bad_pixel_iterations=2, "
                                                   "bad_pixel_factor=10)")
    assert D.DEAD_TIMES == prereduce.DEAD_TIMES == ('real/live',)                         # the one model the core has


def test_a_flat_field_choice_keeps_the_default_the_default(monkeypatch):
    """The Pilatus tab sets None where its choice is what the default reads now, so that Exact chosen again leaves a
    default setting; against the old GUI's preference it sets the reading it names."""
    from lss_core import images
    from expgui import divide as D
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', True)                  # the old GUI's preference at its default
    assert D.flat_field_for(True) is None and D.flat_field_for(False) == 'stored'
    assert D.flat_field_exact(None) is True and D.flat_field_exact({'flat_field': 'stored'}) is False
    assert D.stored({'flat_field': D.flat_field_for(True)}) is None
    assert D.pilatus_words(None) == [] and D.pilatus_words({'flat_field': 'exact'}) == []
    assert D.pilatus_words({'flat_field': 'stored'}) == ['flat field as stored']
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)                 # "PILATUS3: as camserver stored" ticked
    assert D.flat_field_for(False) is None and D.flat_field_for(True) == 'exact'
    assert D.flat_field_exact(None) is False and D.flat_field_exact({'flat_field': 'exact'}) is True
    assert D.pilatus_words(None) == ['flat field as stored']               # what the frames are read as, named
    assert D.pilatus_words({'flat_field': 'exact'}) == ['exact flat field']


def test_each_experiment_is_given_its_own_detector_s_section(exact):
    """A Pilatus setting reaches the four experiments of Pilatus frames; Fluorescence (Vortex spectra) and Alignment
    (SPEC columns) take it at its default, so that a change on the Pilatus tab does not fit their lines again."""
    from expgui import divide as D
    assert set(D.TAKES) == set(D.DETECTOR_OF)
    assert D.PILATUS_PAGES == ('reflectivity', 'gid', 'gixos', 'gisaxs')
    v = {'flat_field': 'stored', 'bad_pixel_iterations': 1, 'bad_pixel_factor': 10}
    for exp in D.PILATUS_PAGES:
        assert D.for_experiment(v, exp) == D.value_of(v), exp
    assert D.for_experiment(v, 'fluorescence') is None and D.for_experiment(v, 'alignment') is None
    both = dict(v, by='Monp', absorbers=False)                             # the global keys reach every experiment
    assert D.for_experiment(both, 'fluorescence') == D.for_experiment(both, 'alignment') == dict(
        D.DEFAULT, by='Monp', absorbers=False)
    assert D.for_experiment(both, 'gid') == D.value_of(both)
    assert D.for_experiment(None, 'gid') is None and D.for_experiment(v, 'another') == D.value_of(v)


def test_the_norm_badge_and_messages_name_a_pilatus_setting_away_from_its_default(monkeypatch):
    from lss_core import images
    from lss_core.addendum import too_long
    from expgui import divide as D
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', True)
    st = {'flat_field': 'stored'}
    assert D.badge_text(st, 'gid') == '/ Monc / gain · flat field as stored'
    assert D.badge_text(st, 'reflectivity') == '/ Monc · flat field as stored'
    assert D.badge_text(st, 'fluorescence') == D.badge_text(st, 'alignment') == '/ Monc / gain'
    two = {'bad_pixel_iterations': 2, 'bad_pixel_factor': 10}
    assert D.badge_text(two, 'gixos') == '/ Monc / gain · bad-pixel pass ×2'
    for exp in D.PILATUS_PAGES:
        assert not D.page_default(st, exp) and D.page_default(None, exp), exp
    assert D.page_default(st, 'fluorescence') and D.page_default(st, 'alignment')
    assert D.badge_tip(st, 'gid') == ('Every experiment divides by Monc, with its gain correction; Pilatus: flat field '
                                      'as stored.')
    assert D.describe(None) == ('Every experiment divides by Monc, with its gain correction; every detector\'s data '
                                'over the absorbers\' transmission.')                  # as before at the defaults
    assert D.describe(dict(st, bad_pixel_iterations=1, bad_pixel_factor=10)) == (
        'Every experiment divides by Monc, with its gain correction; absorbers out; Pilatus: flat field as stored, '
        'bad-pixel pass ×1 at factor 10.')
    # every combination stays one short sentence (the status bar shows Messages' line; a tooltip's rule 9)
    for flat_exact, by, gain, absorbers, ff, bad in itertools.product(
            (True, False), D.BYS, (True, False), (True, False), D.FLAT_FIELDS, (0, 2)):
        monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', flat_exact)
        v = dict(by=by, gain=gain, gain_monp=gain, absorbers=absorbers, flat_field=ff, bad_pixel_iterations=bad,
                 bad_pixel_factor=40)
        assert not too_long(D.describe(v)), v
        for exp in D.TAKES:
            assert not too_long(D.badge_tip(v, exp)), (v, exp)


# ---------------------------------------------------------------- the dialog alone

def _emitted(d):
    got = []
    d.valueChanged.connect(got.append)
    return got


def test_the_pilatus_tab_round_trips_and_a_default_stays_the_default(qapp, recorder, exact):
    from expgui import divide as D
    from expgui.normdialog import NormDialog
    d = NormDialog()
    got = _emitted(d)
    assert [d.tabs.tabText(i) for i in range(d.tabs.count())] == ['Monitors', 'Pilatus', 'SDD/Vortex']
    assert [d.tabs.widget(i).property('addendum') for i in (1, 2)] == ['exp.norm.pilatus', 'exp.norm.vortex']
    assert d.tabs.widget(1).objectName() == 'normPilatusTab' and d.tabs.widget(2).objectName() == 'normVortexTab'
    # the defaults on show
    assert d.flatButtons[True].isChecked() and not d.flatButtons[False].isChecked()
    assert d.flatButtons[True].text() == 'Exact' and d.flatButtons[False].text() == 'As camserver stored'
    assert d.badIterationsSpin.value() == 0 and d.badFactorSpin.value() == 1 and not d.badFactorSpin.isEnabled()
    assert (d.badIterationsSpin.minimum(), d.badIterationsSpin.maximum()) == (0, 2)        # the old GUI's ranges
    assert (d.badFactorSpin.minimum(), d.badFactorSpin.maximum()) == (1, 40)
    assert d.flatLegacyNote.isHidden()
    # each control round-trips through value()
    d.flatButtons[False].setChecked(True)
    assert got[-1] == d.value() == dict(D.DEFAULT, flat_field='stored') and D.stored(d.value()) is not None
    d.flatButtons[True].setChecked(True)                                   # Exact again: the default, None
    assert got[-1]['flat_field'] is None and D.stored(d.value()) is None and d.value() == D.DEFAULT
    d.badIterationsSpin.setValue(2)
    assert got[-1]['bad_pixel_iterations'] == 2 and d.badFactorSpin.isEnabled()
    d.badFactorSpin.setValue(10)
    assert got[-1] == dict(D.DEFAULT, bad_pixel_iterations=2, bad_pixel_factor=10)
    d.badIterationsSpin.setValue(0)                                        # the pass off: its factor's default too
    assert got[-1] == D.DEFAULT and D.stored(got[-1]) is None
    assert not d.badFactorSpin.isEnabled() and d.badFactorSpin.value() == 1
    n = len(got)
    d.deadButtons['real/live'].setChecked(True)                            # the one model: already on, no change
    assert d.deadButtons['real/live'].isChecked() and d.deadButtons['real/live'].text() == 'Real/live'
    assert len(got) == n
    # set_value shows a value without saying it, and value() gives it back
    v = dict(D.DEFAULT, flat_field='stored', bad_pixel_iterations=1, bad_pixel_factor=7)
    d.set_value(v)
    assert len(got) == n and d.value() == v
    assert d.flatButtons[False].isChecked() and d.badIterationsSpin.value() == 1 and d.badFactorSpin.value() == 7
    assert d.badFactorSpin.isEnabled()
    d.set_value(None)
    assert d.value() == D.DEFAULT and d.flatButtons[True].isChecked() and d.badIterationsSpin.value() == 0
    assert len(got) == n
    # Restore defaults: both tabs and the monitors back, the absorbers' switch left as it is
    d.set_value(dict(v, by='Monp', absorbers=False))
    d.restoreButton.click()
    assert got[-1] == d.value() == dict(D.DEFAULT, absorbers=False)
    assert d.flatButtons[True].isChecked() and d.badIterationsSpin.value() == 0
    d.deleteLater()
    assert recorder.exceptions == []


def test_at_its_default_the_pilatus_tab_follows_the_old_gui_s_preference(qapp, recorder, legacy):
    """With "PILATUS3: as camserver stored" ticked in the old GUI, the default reads frames as stored: the tab says
    so, Exact is a setting of its own, and As camserver stored chosen again is the default."""
    from expgui import divide as D
    from expgui.normdialog import NormDialog
    d = NormDialog()
    got = _emitted(d)
    assert d.flatButtons[False].isChecked() and not d.flatLegacyNote.isHidden()
    assert 'PILATUS3: as camserver stored' in d.flatLegacyNote.text()
    d.flatButtons[True].setChecked(True)
    assert got[-1] == dict(D.DEFAULT, flat_field='exact') and d.flatLegacyNote.isHidden()
    d.flatButtons[False].setChecked(True)
    assert got[-1] == D.DEFAULT and D.stored(got[-1]) is None and not d.flatLegacyNote.isHidden()
    d.set_value({'flat_field': 'exact'})
    assert d.flatButtons[True].isChecked() and d.flatLegacyNote.isHidden()
    d.deleteLater()
    assert recorder.exceptions == []


# ---------------------------------------------------------------- the window

def _window(qapp, tmp_path):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.show()
    qapp.processEvents()
    return w


def test_a_pilatus_change_reaches_the_pilatus_experiments_and_is_kept(qapp, recorder, tmp_path, prefs, exact):
    from lss_core import preferences
    from expgui import badges as B
    from expgui import divide as D
    w = _window(qapp, tmp_path)
    try:
        d = w.normDialog
        d.flatButtons[False].setChecked(True)                              # As camserver stored
        qapp.processEvents()
        want = dict(D.DEFAULT, flat_field='stored')
        assert w.divide == want and preferences.load()[D.PREF] == want
        for exp in D.PILATUS_PAGES:
            assert w.models[exp].settings['divide'] == want, exp
        for exp in ('fluorescence', 'alignment'):                          # not their data: nothing to reduce again
            assert w.models[exp].settings.get('divide') is None, exp
        assert 'flat field as stored' in w.statusBar().currentMessage()
        w.goto('gid', 'reduce')
        qapp.processEvents()
        norm = w.badgeBar.labels['norm']
        assert norm.text() == '/ Monc / gain · flat field as stored' + B.MENU_MARK
        assert norm.styleSheet() == B.CHANGED_STYLE
        w.goto('fluorescence', 'reduce')
        qapp.processEvents()
        norm = w.badgeBar.labels['norm']
        assert norm.text() == '/ Monc / gain' + B.MENU_MARK and norm.styleSheet() == B.STYLE
        d.badIterationsSpin.setValue(1)                                    # both settings at once
        qapp.processEvents()
        assert w.divide == dict(want, bad_pixel_iterations=1)
        assert w.models['gisaxs'].settings['divide'] == dict(want, bad_pixel_iterations=1)
        d.restoreButton.click()                                            # every setting back: nothing kept
        qapp.processEvents()
        assert w.divide is None and D.PREF not in preferences.load()
        for exp in D.TAKES:
            assert w.models[exp].settings.get('divide') is None, exp
        assert d.flatButtons[True].isChecked() and d.badIterationsSpin.value() == 0
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_preference_kept_before_the_detector_keys_comes_back_with_them_at_their_defaults(qapp, recorder, tmp_path,
                                                                                           prefs, exact):
    from lss_core import preferences
    from expgui import divide as D
    p = preferences.load()
    p[D.PREF] = {'by': 'Monp', 'gain': True, 'gain_monp': True, 'absorbers': False}     # as #924 kept it
    preferences.save(p)
    w = _window(qapp, tmp_path)
    try:
        assert w.divide == dict(D.DEFAULT, by='Monp', absorbers=False)
        assert w.models['fluorescence'].settings['divide'] == w.models['gid'].settings['divide'] == w.divide
        d = w.normDialog
        assert d.byButtons['Monp'].isChecked() and d.flatButtons[True].isChecked()
        assert d.badIterationsSpin.value() == 0 and d.badFactorSpin.value() == 1
        assert d.deadButtons['real/live'].isChecked()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_vortex_options_and_per_photon_s_dark_rate_round_trip(qapp, recorder):
    """#936: the SDD/Vortex tab's slow points and empty window and the Monitors tab's dark rate (live with Monc
    Photons only), ticked by default; each round-trips, a default stays the default, the Fluorescence page's badge
    names them away from their defaults, and Fluorescence takes the object (its recipe names it)."""
    from expgui import divide as D
    from expgui import fluo as F
    from expgui.normdialog import NormDialog
    from lss_core import fitlines
    from lss_core.prereduce import PreReduction
    d = NormDialog()
    got = _emitted(d)
    assert d.slowPoints.isChecked() and d.emptyWindow.isChecked() and d.photonsDark.isChecked()
    assert not d.photonsDark.isEnabled()                                     # Monc: per photon not asked for
    d.slowPoints.setChecked(False)
    assert got[-1] == dict(D.DEFAULT, slow_points_out=False) and D.stored(got[-1]) is not None
    d.emptyWindow.setChecked(False)
    assert got[-1] == dict(D.DEFAULT, slow_points_out=False, empty_window_one_count=False)
    d.byButtons['photons'].setChecked(True)
    assert d.photonsDark.isEnabled()
    d.photonsDark.setChecked(False)
    assert got[-1]['photons_dark'] is False
    v = got[-1]
    assert D.pre(v) == PreReduction(by='photons', photons_dark=False, slow_points_out=False,
                                    empty_window_one_count=False)
    assert D.badge_text(v, 'fluorescence') == ('/ Monc photons · no dark rate · Vortex: slow points kept, empty '
                                               'windows without error')
    assert not D.page_default(dict(D.DEFAULT, slow_points_out=False), 'fluorescence')
    assert D.page_default(dict(D.DEFAULT, slow_points_out=False), 'gid')           # a Vortex setting: not GID's
    assert D.for_experiment(dict(D.DEFAULT, slow_points_out=False), 'gid') is None
    d.restoreButton.click()
    assert got[-1] == D.DEFAULT and d.slowPoints.isChecked() and d.emptyWindow.isChecked()
    # the Fluorescence page: the object where a Vortex option is off, its recipe naming it; the keywords otherwise
    off = dict(D.DEFAULT, slow_points_out=False)
    kw = D.apply(dict(F.fluo_kwargs(dict(F.DEFAULTS)), monitor_gain=True), off)
    assert kw['pre'] == PreReduction(slow_points_out=False) and 'monitor_gain' not in kw and 'absfac' not in kw
    text = fitlines.fluorescence_recipe([1], kw)
    assert 'pre=PreReduction(slow_points_out=False)' in text
    assert 'pre=' not in fitlines.fluorescence_recipe([1], D.apply(F.fluo_kwargs(dict(F.DEFAULTS)), None))
    assert 'pre' in F.exafs_kwargs(dict(F.DEFAULTS, divide=off))
    d.deleteLater()
    assert recorder.exceptions == []
