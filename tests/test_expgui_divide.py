"""The Experiment layout's one normalisation setting and the norm badge's dialog, "Monitors and detectors" (#921, #918;
the owner, 2026-12-26: "everything follows monitors tab. But allow users to not use monc at all"; "Remember between
sessions and sure, use that color tag"; "build it with those proposals. But gid tick on by default")."""
import os

import pytest

pytestmark = pytest.mark.usefixtures('qapp')


@pytest.fixture
def prefs(tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_PREFS', str(tmp_path / 'prefs.json'))
    return tmp_path / 'prefs.json'


# ---------------------------------------------------------------- expgui.divide alone

def test_the_value_and_what_each_page_passes():
    from expgui import divide as D
    assert D.value_of(None) == D.DEFAULT == {'by': 'Monc', 'gain': True, 'gain_monp': True, 'gid_absorbers': True}
    assert D.stored(None) is None and D.stored(dict(D.DEFAULT)) is None and D.is_default({'by': 'Monc'})
    with pytest.raises(ValueError, match='by'):
        D.value_of({'by': 'Mond'})
    # the default changes no call but GID's, whose maps take the absorbers out with the gain (the owner)
    assert D.core_kw(None) == {} and D.divide_by(None) is None
    assert D.gid_params(None) == {'normalise': 'absorbers', 'gain': True}
    assert D.gid_params({'gid_absorbers': False}) == {'normalise': 'monitor', 'gain': True}
    assert D.gid_params({'by': 'photons'}) == {'normalise': 'photons', 'gain': False}
    assert D.core_kw({'by': 'photons'}) == {'per_photon': True}
    assert D.core_kw({'gain': False}) == {'monitor_gain': False}
    assert D.core_kw({'by': 'Monp'}) == {'divide_by': 'Monp'}                     # Monp's gain where recorded
    assert D.core_kw({'by': 'Monp', 'gain_monp': False}) == {'divide_by': 'Monp', 'monitor_gain': False}
    assert D.core_kw({'by': 'time'}) == {'divide_by': 'time', 'monitor_gain': False}
    assert D.align_settings({'by': 'time'}) == {'monitor': 'Seconds', 'monitor_gain': False, 'per_photon': False}
    assert D.align_settings({'by': 'none'})['monitor'] is None
    assert D.align_settings(None) == {'monitor': 'Monc', 'monitor_gain': True, 'per_photon': False}


def test_the_words_are_short():
    from lss_core.addendum import too_long
    from expgui import divide as D
    for v in [None] + [{'by': b} for b in D.BYS] + [{'gain': False}, {'gid_absorbers': False}]:
        assert not too_long(D.describe(v)), v
        for exp in D.TAKES:                   # the badge's words have no length limit (the owner), its tip does
            assert not too_long(D.badge_tip(v, exp)), (v, exp)
    assert D.badge_text(None) == '/ Monc / gain' and D.badge_text({'by': 'none'}) == 'counts'
    assert D.badge_text({'by': 'Monp'}, gain_known=False) == '/ Monp'
    assert D.badge_text(None, 'gid') == '/ Monc / gain · absorbers out'
    assert D.badge_text({'by': 'time', 'gid_absorbers': False}, 'gid') == '/ s · absorbers in'
    assert D.badge_text({'by': 'photons', 'gid_absorbers': False}, 'gid') == '/ Monc photons · absorbers out'
    # Reflectivity: the patch takes a gain or a per-photon factor out with each scan's level, so neither is named
    assert D.badge_text(None, 'reflectivity') == D.badge_text({'by': 'photons'}, 'reflectivity') == '/ Monc'
    assert D.page_default({'gain': False}, 'reflectivity') and not D.page_default({'gain': False}, 'gid')
    assert not D.page_default({'gid_absorbers': False}, 'gid') and D.page_default({'gid_absorbers': False}, 'gixos')


# ---------------------------------------------------------------- the window

def _window(qapp, tmp_path):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.show()
    qapp.processEvents()
    return w


def test_the_dialog_sets_every_experiment_keeps_it_and_restores_the_default(qapp, recorder, tmp_path, prefs):
    from lss_core import preferences
    from expgui import badges as B
    from expgui import divide as D
    w = _window(qapp, tmp_path)
    try:
        d = w.normDialog
        assert not d.isVisible() and d.windowTitle() == 'Monitors and detectors'
        assert [d.tabs.tabText(i) for i in range(d.tabs.count())] == ['Monitors']
        assert d.byButtons['Monc'].isChecked() and d.gainMonc.isChecked() and d.gidAbsorbers.isChecked()
        assert not d.gainMonp.isEnabled() and not d.monpNote.isHidden()           # no file records Monp's gain
        w.goto('gid', 'reduce')
        qapp.processEvents()
        w.badge_clicked(w.badgeBar.badges['norm'])
        qapp.processEvents()
        assert d.isVisible()
        assert w.badgeBar.labels['norm'].text() == '/ Monc / gain · absorbers out'
        assert 'absorbers' not in w.badgeBar.labels                               # in the norm badge, not apart
        assert w.badgeBar.labels['norm'].styleSheet() == B.STYLE                  # the default: not orange
        d.byButtons['time'].setChecked(True)                                       # applies at once
        qapp.processEvents()
        want = dict(D.DEFAULT, by='time')
        for exp in D.TAKES:
            assert w.models[exp].settings['divide'] == want, exp
        al = w.models['alignment'].settings
        assert (al['monitor'], al['monitor_gain'], al['per_photon']) == ('Seconds', False, False)
        assert preferences.load()[D.PREF] == want                                  # remembered between sessions
        assert w.badgeBar.labels['norm'].text() == '/ s · absorbers out'
        assert w.badgeBar.labels['norm'].styleSheet() == B.CHANGED_STYLE          # the colour tag
        assert 'counting time' in w.statusBar().currentMessage()
        assert not d.gainMonc.isEnabled()                                          # a gain only for Monc
        d.gidAbsorbers.setChecked(False)
        qapp.processEvents()
        assert w.models['gid'].settings['divide']['gid_absorbers'] is False
        assert w.badgeBar.labels['norm'].text() == '/ s · absorbers in'
        d.restoreButton.click()
        qapp.processEvents()
        for exp in D.TAKES:
            assert w.models[exp].settings.get('divide') is None, exp
        assert D.PREF not in preferences.load()
        assert w.models['alignment'].settings['monitor'] == 'Monc'
        assert w.badgeBar.labels['norm'].styleSheet() == B.STYLE
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_kept_choice_comes_back_in_the_next_session(qapp, recorder, tmp_path, prefs):
    from lss_core import preferences
    from expgui import divide as D
    p = preferences.load()
    p[D.PREF] = dict(D.DEFAULT, by='Monp')
    preferences.save(p)
    w = _window(qapp, tmp_path)
    try:
        assert w.divide == dict(D.DEFAULT, by='Monp')
        assert w.models['reflectivity'].settings['divide']['by'] == 'Monp'
        assert w.models['alignment'].settings['monitor'] == 'Monp'
        assert w.normDialog.byButtons['Monp'].isChecked()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_each_page_passes_it_and_names_it_in_its_recipe():
    from expgui import gid as G
    from expgui import refl as R
    st = dict(R.DEFAULTS, divide={'by': 'none'})
    assert R.reflectivity_kwargs(st)['divide_by'] == 'none'
    assert "divide_by='none'" in R.script_line([6, 7], st)
    assert 'divide_by' not in R.script_line([6, 7], dict(R.DEFAULTS))         # the default: the recipe as before
    a = G.map_key(None, [1], dict(G.DEFAULTS))
    b = G.map_key(None, [1], dict(G.DEFAULTS, divide={'by': 'Monp'}))
    assert a != b                                                              # another divisor: the map made again


def test_alignment_greys_gain_and_photon_where_they_do_nothing(qapp, recorder, tmp_path):
    from expgui import align as A
    m = A.AlignModel()
    box = A.ColumnsBox(m)
    for mon, gain, photon in (('Monc', True, True), ('Monp', True, False), ('', False, False)):
        k = box.monCombo.findData(mon)
        if k < 0:
            box.monCombo.addItem(mon or 'none', mon)
            k = box.monCombo.findData(mon)
        box.monCombo.setCurrentIndex(k)
        box.enable_gain()
        assert (box.gainCheck.isEnabled(), box.photonCheck.isEnabled()) == (gain, photon), mon
    assert recorder.exceptions == []
