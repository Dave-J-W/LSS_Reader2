"""The Experiment layout's global normalisation: what every experiment divides by, and its absorbers (#921, #918).

The owner, 2026-12-26: "everything follows monitors tab. But allow users to not use monc at all"; "Remember between
sessions and sure, use that color tag". 2026-12-27: "This is the global normalization, let's make it global. No
exceptions"; "it would be nice if the monitors badge had a dropdown menu to select between the 'divide by' options";
"break out the absorbers into their own badge and dialog, and clicking on the badge (or a checkbox in the badge) turns
on dividing all data by the absorbers estimated transmission"; "The absorbers dialog needs a tab with information on
the absorber thicknesses themselves"."""
import pytest

pytestmark = pytest.mark.usefixtures('qapp')


@pytest.fixture
def prefs(tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_PREFS', str(tmp_path / 'prefs.json'))
    return tmp_path / 'prefs.json'


# ---------------------------------------------------------------- expgui.divide alone

def test_the_value_and_what_each_page_passes():
    from expgui import divide as D
    # #918's Pilatus and SDD/Vortex tabs (2026-12-31): the detectors' keys after the monitors' and the absorbers'
    assert D.value_of(None) == D.DEFAULT == {'by': 'Monc', 'gain': True, 'gain_monp': True, 'absorbers': True,
                                             'flat_field': None, 'bad_pixel_iterations': 0, 'bad_pixel_factor': 1,
                                             'dead_time': 'real/live', 'photons_dark': True,
                                             'slow_points_out': True, 'empty_window_one_count': True,   # #936
                                             'calibrated_foils': True}                          # #961 batch C
    assert D.stored(None) is None and D.stored(dict(D.DEFAULT)) is None and D.is_default({'by': 'Monc'})
    assert D.value_of({'gid_absorbers': False})['absorbers'] is False          # the first build's key, read
    with pytest.raises(ValueError, match='by'):
        D.value_of({'by': 'Mond'})
    # the default changes no call but those that keep the absorbers in by default: GID maps, Reflectivity, Alignment
    # (#933: each reduction's keywords are the one PreReduction's, D.pre; the layout's adapters went into it)
    P = D.pre
    assert P(None).divisor_kw() == {} and D.divide_by(None) is None and P(None).frame_kw() == {}
    assert P(None).reflectivity_kw() == {'absorbers_out': True}
    assert P({'absorbers': False}).reflectivity_kw() == {}
    assert P({'absorbers': False}).frame_kw() == {'absfac': 1.0}                  # absfac 1: the absorbers kept in
    assert P(None).gid_params() == {'normalise': 'absorbers', 'gain': True}
    assert P({'absorbers': False}).gid_params() == {'normalise': 'monitor', 'gain': True}
    assert P({'by': 'photons'}).gid_params() == {'normalise': 'photons', 'gain': False}
    assert P({'by': 'photons', 'absorbers': False}).gid_params() == {'normalise': 'photons', 'gain': False,
                                                                     'absfac': 1.0}
    assert P({'by': 'photons'}).divisor_kw() == {'per_photon': True}
    assert P({'gain': False}).divisor_kw() == {'monitor_gain': False}
    assert P({'by': 'Monp'}).divisor_kw() == {'divide_by': 'Monp'}               # Monp's gain where recorded
    assert P({'by': 'Monp', 'gain_monp': False}).divisor_kw() == {'divide_by': 'Monp', 'monitor_gain': False}
    assert P({'by': 'time'}).divisor_kw() == {'divide_by': 'time', 'monitor_gain': False}
    assert P({'by': 'time'}).curve_kw() == {'monitor': 'Seconds', 'monitor_gain': False, 'per_photon': False,
                                             'absorbers_out': True}
    assert P({'by': 'none', 'absorbers': False}).curve_kw()['monitor'] is None
    assert P(None).curve_kw() == {'monitor': 'Monc', 'monitor_gain': True, 'per_photon': False,
                                  'absorbers_out': True}
    assert 'alignment' in D.TAKES                                                  # no exception (the owner)


def test_the_words_are_short():
    from lss_core.addendum import too_long
    from expgui import divide as D
    for v in [None] + [{'by': b} for b in D.BYS] + [{'gain': False}, {'absorbers': False}]:
        assert not too_long(D.describe(v)), v
        assert not too_long(D.absorbers_tip(v)), v
        assert len(D.absorbers_text(v)) <= 24, v
        for exp in D.TAKES:                   # the badge's words have no length limit (the owner), its tip does
            assert not too_long(D.badge_tip(v, exp)), (v, exp)
    assert D.badge_text(None) == '/ Monc / gain' and D.badge_text({'by': 'none'}) == 'counts'
    assert D.badge_text({'by': 'Monp'}, gain_known=False) == '/ Monp'
    assert D.badge_text(None, 'gid') == '/ Monc / gain'                           # the absorbers: their own badge
    assert D.badge_text({'by': 'time', 'absorbers': False}, 'gid') == '/ s'
    assert D.absorbers_text(None) == 'absorbers out' and D.absorbers_text({'absorbers': False}) == 'absorbers in'
    # Reflectivity: the patch takes a gain or a per-photon factor out with each scan's level, so neither is named
    assert D.badge_text(None, 'reflectivity') == D.badge_text({'by': 'photons'}, 'reflectivity') == '/ Monc'
    assert D.page_default({'gain': False}, 'reflectivity') and not D.page_default({'gain': False}, 'gid')
    assert D.page_default({'absorbers': False}, 'gid')                            # the norm badge: the divisor only


# ---------------------------------------------------------------- the window

def _window(qapp, tmp_path):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.show()
    qapp.processEvents()
    return w


def _menu_action(w, name):
    w.fill_norm_menu()
    return next(a for a in w.normMenu.actions() if a.objectName() == name)


def test_the_norm_badge_drops_down_the_choices_and_every_experiment_follows(qapp, recorder, tmp_path, prefs):
    from lss_core import preferences
    from expgui import badges as B
    from expgui import divide as D
    w = _window(qapp, tmp_path)
    try:
        w.goto('gid', 'reduce')
        qapp.processEvents()
        bar = w.badgeBar
        assert bar.labels['norm'].text() == '/ Monc / gain' + B.MENU_MARK and bar.labels['norm'].styleSheet() == B.STYLE
        w.badge_clicked(bar.badges['norm'])                                        # a click: the drop-down
        # (shown at once; offscreen Qt cannot grab the keyboard for a popup, which then closes at the next events)
        assert w.normMenu.isVisible() and not w.normDialog.isVisible()
        texts = [a.text() for a in w.normMenu.actions() if a.text()]
        assert texts == [D.LABELS[b] for b in D.BYS] + ['Gain correction', 'Monitors and detectors…']
        assert _menu_action(w, 'normMenu_Monc').isChecked() and _menu_action(w, 'normMenu_gain').isChecked()
        w.normMenu.hide()
        _menu_action(w, 'normMenu_time').trigger()                                 # applies at once
        qapp.processEvents()
        want = dict(D.DEFAULT, by='time')
        for exp in D.TAKES:
            assert w.models[exp].settings['divide'] == want, exp
        al = w.models['alignment'].settings
        assert (al['monitor'], al['monitor_gain'], al['per_photon'], al['absorbers_out']) == ('Seconds', False,
                                                                                               False, True)
        assert preferences.load()[D.PREF] == want                                  # remembered between sessions
        bar = w.badgeBar
        assert bar.labels['norm'].text() == '/ s' + B.MENU_MARK
        assert bar.labels['norm'].styleSheet() == B.CHANGED_STYLE                 # the colour tag
        assert 'counting time' in w.statusBar().currentMessage()
        assert not _menu_action(w, 'normMenu_gain').isEnabled()                    # no gain for a count time
        assert w.normDialog.byButtons['time'].isChecked()                          # the dialog follows
        _menu_action(w, 'normMenu_Monc').trigger()
        qapp.processEvents()
        _menu_action(w, 'normMenu_gain').trigger()                                 # the gain off, from the menu
        qapp.processEvents()
        assert w.divide == dict(D.DEFAULT, gain=False) and not w.normDialog.gainMonc.isChecked()
        _menu_action(w, 'normMenu_dialog').trigger()
        qapp.processEvents()
        assert w.normDialog.isVisible() and w.normDialog.windowTitle() == 'Monitors and detectors'
        w.normDialog.hide()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_absorbers_badge_switches_them_for_every_experiment(qapp, recorder, tmp_path, prefs):
    from lss_core import preferences
    from expgui import badges as B
    from expgui import divide as D
    w = _window(qapp, tmp_path)
    try:
        for exp, stage in (('reflectivity', 'reduce'), ('fluorescence', 'reduce'), ('alignment', 'raw')):
            w.goto(exp, stage)
            qapp.processEvents()
            assert list(w.badgeBar.labels)[:3] == ['norm', 'absorbers', 'monitor'], exp
        check = w.badgeBar.labels['absorbers']
        assert check.isChecked() and check.text() == 'absorbers out'
        check.setChecked(False)                                                    # the badge's checkbox
        qapp.processEvents()
        want = dict(D.DEFAULT, absorbers=False)
        assert w.divide == want and preferences.load()[D.PREF] == want
        for exp in D.TAKES:
            assert w.models[exp].settings['divide'] == want, exp
        assert w.models['alignment'].settings['absorbers_out'] is False
        bar = w.badgeBar                                                            # the bar made again: its words
        assert bar.labels['absorbers'].text() == 'absorbers in' and not bar.labels['absorbers'].isChecked()
        assert bar.labels['absorbers'].parentWidget().styleSheet() == B.FRAME_STYLE % ('#b35c00', '#fff1e0')
        assert not w.absorbersDialog.outCheck.isChecked()                          # the dialog follows
        assert 'absorbers kept in' in w.statusBar().currentMessage()
        bar.absorbersButton.click()                                                # "…": the Absorbers dialog
        qapp.processEvents()
        d = w.absorbersDialog
        assert d.isVisible() and d.windowTitle() == 'Absorbers'
        assert [d.tabs.tabText(i) for i in range(d.tabs.count())] == ['Correction', 'Foils']
        d.outCheck.setChecked(True)                                                # the dialog's switch, the same
        qapp.processEvents()
        assert w.divide is None and D.PREF not in preferences.load()
        assert w.badgeBar.labels['absorbers'].isChecked()
        d.hide()
        # the Monitors tab's Restore defaults leaves the absorbers' switch as it is
        w.badgeBar.labels['absorbers'].setChecked(False)
        qapp.processEvents()
        _menu_action(w, 'normMenu_Monp').trigger()
        qapp.processEvents()
        assert w.divide == dict(D.DEFAULT, by='Monp', absorbers=False)
        w.normDialog.restoreButton.click()
        qapp.processEvents()
        assert w.divide == dict(D.DEFAULT, absorbers=False)
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_monitors_tab_points_to_the_absorbers_and_the_view_menu_opens_both(qapp, recorder, tmp_path, prefs):
    from PyQt5.QtWidgets import QAction, QPushButton
    w = _window(qapp, tmp_path)
    try:
        d = w.normDialog
        assert [d.tabs.tabText(i) for i in range(d.tabs.count())] == ['Monitors', 'Pilatus', 'SDD/Vortex']   # #918
        assert d.byButtons['Monc'].isChecked() and d.gainMonc.isChecked()
        assert not d.gainMonp.isEnabled() and not d.monpNote.isHidden()           # no file records Monp's gain
        assert not hasattr(d, 'gidAbsorbers')                                      # moved to the absorbers badge
        assert 'upstream of the absorbers' in d.absorbersLabel.text()
        assert 'divided by their transmission' in d.absorbersLabel.text()
        d.findChild(QPushButton, 'normAbsorbersPushButton').click()
        qapp.processEvents()
        assert w.absorbersDialog.isVisible()
        w.absorbersDialog.hide()
        for name, dialog in (('expNormAction', w.normDialog), ('expAbsorbersAction', w.absorbersDialog)):
            w.findChild(QAction, name).trigger()
            qapp.processEvents()
            assert dialog.isVisible(), name
            dialog.hide()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_foils_tab_gives_the_calibrated_thicknesses_and_a_setting_s_transmission(qapp, recorder):
    from PyQt5.QtWidgets import QTableWidget
    from lss_core import absorbers as ab
    from expgui.absorbersdialog import AbsorbersDialog
    d = AbsorbersDialog()
    t = d.findChild(QTableWidget, 'absorbersFoilsTable')
    assert t.rowCount() == 6
    assert [float(t.item(k, 2).text()) for k in range(6)] == list(ab.CAL_FOILS_UM)
    assert [t.item(k, 0).text() for k in range(6)] == ['1', '2', '4', '8', '16', '32']
    assert [float(t.item(k, 1).text()) for k in range(6)] == [50.0 * 2 ** k for k in range(6)]
    assert [float(t.item(k, 4).text()) for k in range(6)] == list(ab.CAL_FOILS_RUN_UM)
    d.energySpin.setValue(10.0)
    d.settingSpin.setValue(24)
    text = d.transmissionLabel.text()
    want = ab.transmission(10.0, 24)
    assert 'Foils in: 8 + 16' in text and '1/T = %.4g' % want['factor'] in text and '1294.8 µm' in text
    d.settingSpin.setValue(0)
    assert 'none' in d.transmissionLabel.text() and '±' not in d.transmissionLabel.text()
    d.set_energy(None)                                                             # no file: left as it is
    assert d.energySpin.value() == 10.0
    assert recorder.exceptions == []


def test_a_kept_choice_comes_back_in_the_next_session(qapp, recorder, tmp_path, prefs):
    from lss_core import preferences
    from expgui import divide as D
    p = preferences.load()
    p[D.PREF] = dict(D.DEFAULT, by='Monp', absorbers=False)
    preferences.save(p)
    w = _window(qapp, tmp_path)
    try:
        assert w.divide == dict(D.DEFAULT, by='Monp', absorbers=False)
        assert w.models['reflectivity'].settings['divide']['by'] == 'Monp'
        assert w.models['alignment'].settings['monitor'] == 'Monp'
        assert w.models['alignment'].settings['absorbers_out'] is False
        assert w.normDialog.byButtons['Monp'].isChecked() and not w.absorbersDialog.outCheck.isChecked()
    finally:
        w.close()
    assert recorder.exceptions == []


class _Recorder:
    """A stand-in Experiment that keeps the keywords each call got."""
    kw = None

    def diffuse_track(self, scans, band, **kw):
        self.kw = kw
        return 'track'

    def gioxs_frame(self, scans, **kw):
        self.kw = kw
        return 'frame'

    def gid_views(self, scans, **kw):
        self.kw = kw
        return []

    def gid_view_image(self, view, **kw):
        self.kw = kw


def test_each_page_and_tool_passes_both_and_names_them_in_its_recipe():
    from expgui import align as A
    from expgui import divide as D
    from expgui import fluo as F
    from expgui import gid as G
    from expgui import gixos as X
    from expgui import refl as R
    st = dict(R.DEFAULTS, divide={'by': 'none'})
    assert R.reflectivity_kwargs(st)['divide_by'] == 'none'
    assert R.reflectivity_kwargs(st)['absorbers_out'] is True                     # the default: the absorbers out
    assert "divide_by='none'" in R.script_line([6, 7], st) and 'absorbers_out=True' in R.script_line([6, 7], st)
    off = dict(R.DEFAULTS, divide={'absorbers': False})
    assert 'absorbers_out' not in R.reflectivity_kwargs(off) and 'absorbers_out' not in R.script_line([6, 7], off)
    a = G.map_key(None, [1], dict(G.DEFAULTS))
    b = G.map_key(None, [1], dict(G.DEFAULTS, divide={'by': 'Monp'}))
    c = G.map_key(None, [1], dict(G.DEFAULTS, divide={'absorbers': False}))
    assert len({a, b, c}) == 3                                                     # either change: the map again
    assert D.pre({'by': 'time', 'absorbers': False}).frame_kw() == {'divide_by': 'time', 'monitor_gain': False,
                                                                   'absfac': 1.0}      # the GID page's tools'
    assert D.pre(None).frame_kw() == {}
    ek = F.exafs_kwargs(dict(F.DEFAULTS, divide={'by': 'photons', 'absorbers': False}))
    assert ek['per_photon'] is True and ek['absfac'] == 1.0                        # EXAFS no exception
    assert 'divide_by' not in F.exafs_kwargs(dict(F.DEFAULTS)) and 'absfac' not in F.exafs_kwargs(dict(F.DEFAULTS))
    line = A.script_line(5, 'Sample_H', 'Pilatus', dict(A.DEFAULTS))
    assert line.endswith('fit=True, absorbers_out=True)')
    assert A.divide_text(dict(A.DEFAULTS)) == 'Monc × gain · absorbers out'
    assert A.divide_text(dict(A.DEFAULTS, monitor=None, absorbers_out=False)) == 'nothing (counts) · absorbers in'
    # the tools: the diffuse track, the Raw data views of GIXOS and GID
    rec = _Recorder()
    X.track_job(rec, [1], dict(band=None, direction='H', time='clock', background=None,
                               divide={'by': 'none', 'absorbers': False}))
    assert rec.kw['divide_by'] == 'none' and rec.kw['absfac'] == 1.0
    X.frame_job(rec, [1], {'by': 'Monp'})
    assert rec.kw == {'divide_by': 'Monp'}
    G.views_job(rec, [1], {'by': 'time'})
    assert rec.kw == {'divide_by': 'time'}
    G.image_job(rec, object(), {'absorbers': False})       # #961: the object, so that the gain and per photon reach it
    assert rec.kw == {'pre': D.pre({'absorbers': False})}
    G.image_job(rec, object(), None)
    assert rec.kw == {'pre': D.pre(None)} and rec.kw['pre'].absorbers is True


def test_alignment_follows_the_global_choice_and_names_it(qapp, recorder):
    from expgui import align as A
    from expgui import divide as D
    m = A.AlignModel()
    box = A.ColumnsBox(m)
    assert not hasattr(box, 'monCombo') and not hasattr(box, 'gainCheck') and not hasattr(box, 'photonCheck')
    assert box.divideLabel.text() == 'Monc × gain · absorbers out' and not box.divideLabel.isEnabled()
    m.change(**D.pre({'by': 'photons', 'absorbers': False}).curve_kw())
    assert box.divideLabel.text() == 'Monc per photon · absorbers in'
    assert recorder.exceptions == []
