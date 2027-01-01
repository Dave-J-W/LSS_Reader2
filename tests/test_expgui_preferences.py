"""The Experiment layout's File › Preferences… (the Preferences gap, 2026-12-24): the old window's dialog, hosted on
the shared preferences (the owner, 2026-12-23: the layout becomes the default window once the old window's functions
are "moved in rather than rewritten"). Each row is followed already, wired, or greyed with a clause in its tooltip;
at the defaults the wired rows change no recipe and no number; the old window's dialog is as before."""
import pytest

pytestmark = pytest.mark.usefixtures('qapp')


@pytest.fixture
def prefs(tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_PREFS', str(tmp_path / 'prefs.json'))
    return tmp_path / 'prefs.json'


def _window(qapp, tmp_path, spec=None):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, spec, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.resize(1920, 1100)
    w.show()
    qapp.processEvents()
    return w


def _store(**kw):
    from lss_core import preferences
    p = preferences.load()
    p.update(kw)
    assert preferences.save(p) is None


def _short(widget):
    from views import addendumtip
    return addendumtip.short_part(widget.toolTip(), bool(widget.property('addendum')))


def test_every_row_is_in_one_bucket():
    """Followed, wired or greyed: every preference the dialog shows is in exactly one, and nothing else is."""
    import prefsdialog
    from expgui import prefs as P
    buckets = [set(P.FOLLOWED), set(P.NOTES), set(P.GREYED)]
    assert sum(len(b) for b in buckets) == len(set().union(*buckets))
    assert set().union(*buckets) == prefsdialog.setting_names()


def test_the_action_opens_the_shared_dialog_once(qapp, recorder, tmp_path, prefs):
    from PyQt5.QtWidgets import QAction
    _store(orso_owner_name='A. Owner', state_badges='when_not_default', ref_low_background=5.0)
    w = _window(qapp, tmp_path)
    try:
        a = w.findChild(QAction, 'expPreferencesAction')
        assert a is not None and a.property('addendum') == 'exp.preferences'
        acts = w.menuBar().actions()[0].menu().actions()                                 # File
        k = acts.index(a)
        assert acts[k - 1].isSeparator() and acts[k + 1].isSeparator() and acts[k + 2].text() == '&Close'
        a.trigger()
        qapp.processEvents()
        d = w.preferencesDialog
        assert d.isVisible() and d.parent() is w and d.objectName() == 'preferencesDialog'
        assert d.prefOrsoNameLineEdit.text() == 'A. Owner'                                # the stored preferences
        assert d.prefBadgesComboBox.currentData() == 'when_not_default'
        assert d.prefLowBackgroundSpinBox.value() == 5.0 and d.prefPatchMethodComboBox.currentData() == 'joint'
        a.trigger()                                                                        # one at a time: raised
        qapp.processEvents()
        assert w.preferencesDialog is d and d.isVisible()
        d.close()
        _store(orso_owner_name='B. Owner')                                                  # changed elsewhere
        a.trigger()
        qapp.processEvents()
        assert w.preferencesDialog.prefOrsoNameLineEdit.text() == 'B. Owner'               # closed: built afresh
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_followed_row_acts_at_once(qapp, recorder, tmp_path, prefs, monkeypatch):
    from lss_core import preferences, procpool
    calls = []
    monkeypatch.setattr(procpool, 'start', lambda *a, **k: calls.append('start'))
    monkeypatch.setattr(procpool, 'stop', lambda *a, **k: calls.append('stop'))
    w = _window(qapp, tmp_path)
    try:
        assert w.badgeBar.labels and not w.badgeBar.isHidden()
        d = w.show_preferences()
        d.prefBadgesComboBox.setCurrentIndex(d.prefBadgesComboBox.findData('off'))
        qapp.processEvents()
        assert preferences.load()['state_badges'] == 'off'
        assert not w.badgeBar.labels and w.badgeBar.isHidden()                             # the badges went at once
        if 'gisaxs' in w.models:                  # 2027-01-01: the old GUI's alone; GISAXS follows the badges here
            assert not d.prefGisaxsRawCheckBox.isEnabled() and 'raw_counts' not in w.models['gisaxs'].settings
        d.prefWorkerProcessesCheckBox.setChecked(False)
        d.prefWorkerProcessesCheckBox.setChecked(True)
        assert calls == ['stop', 'start']
        d.prefOrsoAffiliationLineEdit.setText('Somewhere')
        d.prefOrsoAffiliationLineEdit.editingFinished.emit()
        assert preferences.load()['orso_owner_affiliation'] == 'Somewhere'                 # File › Export… reads it
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_wired_rows_change_nothing_at_their_defaults():
    from lss_core import errors as errmod
    from expgui import refl as R
    m = R.ReflModel()
    before = dict(m.settings)
    m.reset_file()
    m.reduce()                                     # no file: nothing reduced, the preferences followed all the same
    assert m.settings == before == R.DEFAULTS
    kw = R.reflectivity_kwargs(m.settings)
    assert 'foil_prior' not in kw and 'saturated' not in kw and 'errors' not in kw
    line = R.script_line([6, 7], m.settings)
    assert ', foil_prior=True, ' in line
    assert line.endswith(", saturated='exclude', %s)" % errmod.script_kw(errmod.DEFAULT))


def test_the_wired_rows_reach_the_next_reduction_or_file_away_from_their_defaults():
    from lss_core import errors as errmod
    from expgui import refl as R
    _store(patch_foil_prior=False, ref_keep_saturated=True, ref_low_background=5.0, ref_patch_method='legacy',
           patch_between_scans=False)
    m = R.ReflModel()
    assert m.settings == R.DEFAULTS                # nothing before a reduction or a file
    m.reduce()
    assert (m.settings['foil_prior'], m.settings['keep_saturated'], m.settings['low_background']) == (False, True, 5.0)
    kw = R.reflectivity_kwargs(m.settings)
    assert kw['foil_prior'] is False and kw['saturated'] == 'keep' and kw['errors'].low_background == 5.0
    line = R.script_line([6, 7], m.settings)
    assert ', foil_prior=False, ' in line and ", saturated='keep', " in line and "'low_background': 5.0" in line
    assert kw['errors'].counting_scale == errmod.DEFAULT.counting_scale
    assert kw['errors'].excess_fraction == errmod.DEFAULT.excess_fraction
    assert m.settings['method'] == 'joint' and m.settings['between_scans'] is True
    m.reset_file()                                 # a file opened: the patch method and the between-scan step
    assert m.settings['method'] == 'legacy' and m.settings['between_scans'] is False
    kw = R.reflectivity_kwargs(m.settings)
    assert 'foil_prior' not in kw                  # the legacy patch takes no foil prior, as before
    _store(patch_foil_prior=True, ref_keep_saturated=False, ref_low_background=3.5)
    m.reduce()                                     # back at the defaults: the keys go again
    assert not {'foil_prior', 'keep_saturated', 'low_background'} & set(m.settings)


def test_the_dialog_writes_reach_the_layout(qapp, recorder, tmp_path, prefs):
    from lss_core import preferences
    w = _window(qapp, tmp_path)
    try:
        assert all(m.auto_save for m in w.models.values())
        d = w.show_preferences()
        d.prefAutoSaveCheckBox.setChecked(False)                                           # at once
        assert not any(m.auto_save for m in w.models.values())
        d.prefPatchFoilPriorCheckBox.setChecked(False)
        d.prefRefKeepSaturatedCheckBox.setChecked(True)
        d.prefLowBackgroundSpinBox.setValue(2.0)
        assert 'foil_prior' not in w.refl.settings                                         # not before a reduction
        w.refl.reduce()
        assert (w.refl.settings['foil_prior'], w.refl.settings['keep_saturated'],
                w.refl.settings['low_background']) == (False, True, 2.0)
        d.prefPatchMethodComboBox.setCurrentIndex(d.prefPatchMethodComboBox.findData('legacy'))
        d.prefPatchBetweenScansCheckBox.setChecked(False)
        assert preferences.load()['ref_patch_method'] == 'legacy'
        page = w.pages[('reflectivity', 'patching')]
        assert w.refl.settings['method'] == 'joint' and page.methodCombo.currentData() == 'joint'
        w.refl.spec = str(tmp_path / 'another.spec')                                       # as another file opens
        w.refl.reset_file()
        w.refl.spec = None                                                                  # (no file to read)
        w.refl.seriesChanged.emit()
        assert page.methodCombo.currentData() == 'legacy' and not page.betweenCheck.isChecked()
    finally:
        w.close()
    w2 = _window(qapp, tmp_path)                    # a window opened later starts with the choice
    try:
        assert not any(m.auto_save for m in w2.models.values())
    finally:
        w2.close()
    assert recorder.exceptions == []


def test_greyed_rows_are_disabled_and_every_tooltip_stays_one_short_sentence(qapp, recorder, tmp_path, prefs):
    import prefsdialog
    from lss_core import addendum as A
    from expgui import prefs as P
    w = _window(qapp, tmp_path)
    try:
        d = w.show_preferences()
        for row in prefsdialog.ROWS:
            if not (row.key and row.name):
                continue
            c = getattr(d, row.name)
            short = _short(c)
            assert not A.too_long(short), (row.key, short)
            if row.key in P.GREYED:
                assert not c.isEnabled() and short.endswith(P.GREYED[row.key] + '.'), row.key
            else:
                assert c.isEnabled(), row.key
                if row.key in P.NOTES:
                    assert short.endswith(P.NOTES[row.key] + '.'), row.key
        # #961 batch C: the foils' range greyed with the calibrated foils, both the layout's on Absorbers › Foils
        assert not d.prefFoilRangeLabel.isEnabled() and _short(d.prefFoilRangeLabel).endswith(P.FOILS_RANGE + '.')
        assert _short(d.prefCalibratedCheckBox).endswith(P.FOILS_TAB + '.')
        lay = d.prefMapDisplayComboBox.parentWidget().layout()
        assert not lay.labelForField(d.prefMapDisplayComboBox).isEnabled()                 # its label greyed too
        d.prefPatchAutoCheckBox.setEnabled(True)
        d.prefPatchAutoCheckBox.setChecked(not d.prefPatchAutoCheckBox.isChecked())       # its box no longer enables it
        assert not d.prefPatchThresholdSpinBox.isEnabled()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_failed_save_is_said_once_and_nothing_acts(qapp, recorder, tmp_path, prefs, monkeypatch):
    """Alone, the layout reads its preferences from the file: a change that could not be saved does not hold, the
    warning says so, and nothing acts on it (the fix round's choice)."""
    from lss_core import preferences
    from expgui.prefs import LayoutPrefs
    w = _window(qapp, tmp_path)
    try:
        monkeypatch.setattr(preferences, 'save', lambda p: 'the disk is full')
        host = LayoutPrefs(w)
        host.setPreference('save_asks_note', False)
        host.setPreference('auto_save', False)
        said = [(t, warn) for _when, t, warn in w.panes.messages if 'could not be saved' in t]
        assert len(said) == 1 and 'the disk is full' in said[0][0] and 'does not hold' in said[0][0] and said[0][1]
        assert host.prefs['auto_save'] is True and all(m.auto_save for m in w.models.values())
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_old_windows_dialog_is_as_before(window, qapp, recorder):
    """Built with no greyed rows and no notes, as the old window builds it: a control is disabled only where its box
    is unticked, and no tooltip carries a layout clause."""
    import prefsdialog
    from expgui import prefs as P
    d = prefsdialog.build(window)
    try:
        clauses = set(P.GREYED.values()) | set(P.NOTES.values())
        for row in prefsdialog.ROWS:
            if not row.name or row.kind == 'custom':
                continue
            c = getattr(d, row.name)
            want = getattr(d, row.enabled_by).isChecked() if row.enabled_by else True
            assert c.isEnabled() == want, row.name
            assert not any(k in c.toolTip() for k in clauses), row.name
        assert d.parent() is window
    finally:
        d.deleteLater()
    assert recorder.exceptions == []


def test_from_the_old_window_every_change_goes_through_it(qapp, recorder, tmp_path, prefs, monkeypatch):
    """Opened from the old window (its child), the dialog shows that window's preferences and every change goes
    through its setPreference, so its next save keeps it; its hooks start or stop the worker processes, not ours."""
    from PyQt5.QtWidgets import QWidget
    from lss_core import preferences, procpool
    calls = []
    monkeypatch.setattr(procpool, 'start', lambda *a, **k: calls.append('start'))
    monkeypatch.setattr(procpool, 'stop', lambda *a, **k: calls.append('stop'))

    class Old(QWidget):
        def __init__(self):
            super().__init__()
            self.prefs = preferences.load()
            self.writes = []

        def setPreference(self, key, value):
            self.writes.append((key, value))
            self.prefs[key] = value
            preferences.save(self.prefs)

    old = Old()
    old.prefs['orso_owner_name'] = 'Only in the old window'
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(old, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.show()
    qapp.processEvents()
    try:
        d = w.show_preferences()
        assert d.prefOrsoNameLineEdit.text() == 'Only in the old window'
        d.prefBadgesComboBox.setCurrentIndex(d.prefBadgesComboBox.findData('off'))
        d.prefAutoSaveCheckBox.setChecked(False)
        d.prefWorkerProcessesCheckBox.setChecked(False)
        assert old.writes == [('state_badges', 'off'), ('auto_save', False), ('worker_processes', False)]
        assert old.prefs['state_badges'] == 'off' and w.badgeBar.isHidden()
        assert not any(m.auto_save for m in w.models.values())                             # the layout's own act
        assert calls == []                                                                  # the old window's hook
        d.prefAutoSaveCheckBox.setChecked(False)                                           # unchanged: nothing
        assert len(old.writes) == 3
    finally:
        w.close()
        old.deleteLater()
    assert recorder.exceptions == []


def test_the_layouts_own_writes_survive_the_old_windows_next_save(qapp, recorder, tmp_path, prefs):
    """The layout's own preferences (the series selector's tick, File › Export…'s formats, the monitor's model, the
    scan list's Whole series) reach the old window's prefs too: its next change saves its whole dict, and keeps them."""
    from PyQt5.QtWidgets import QWidget
    from lss_core import preferences
    from expgui import prefs as layout_prefs
    from expgui.errors import MONITOR_PREF
    from expgui.window import SERIES_SELECTOR_PREF, ExperimentWindow
    from views.scanlist import WHOLE_SERIES_PREF

    class Old(QWidget):
        def __init__(self):
            super().__init__()
            self.prefs = preferences.load()

        def setPreference(self, key, value):
            self.prefs[key] = value
            preferences.save(self.prefs)

    old = Old()
    w = ExperimentWindow(old, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    try:
        w.series_selector_toggled(True)
        w.scanList._keep_whole(False)
        assert layout_prefs.keep(w, 'export_all_formats', ['csv']) is None
        assert layout_prefs.keep(w, MONITOR_PREF, {'kind': 'made up'}) is None
        old.setPreference('state_badges', 'off')
        p = preferences.load()
        assert p[SERIES_SELECTOR_PREF] is True and p[WHOLE_SERIES_PREF] is False
        assert p['export_all_formats'] == ['csv'] and p[MONITOR_PREF] == {'kind': 'made up'}
        assert layout_prefs.keep(w, MONITOR_PREF, None) is None                    # the default: taken out
        old.setPreference('state_badges', 'on')
        assert MONITOR_PREF not in preferences.load() and MONITOR_PREF not in old.prefs
    finally:
        w.close()
        old.deleteLater()
    assert recorder.exceptions == []


def test_from_the_real_old_window_its_prefs_hold_the_change(window, qapp, recorder, tmp_path):
    from lss_core import preferences
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(window, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    try:
        d = w.show_preferences()
        d.prefPatchFoilPriorCheckBox.setChecked(False)
        assert window.prefs['patch_foil_prior'] is False and preferences.load()['patch_foil_prior'] is False
    finally:
        w.close()
    assert recorder.exceptions == []


def test_alone_another_writers_change_is_not_overwritten(qapp, recorder, tmp_path, prefs):
    from lss_core import monitordoubt as md, preferences
    w = _window(qapp, tmp_path)
    try:
        d = w.show_preferences()
        rule = md.Settings.from_prefs({}).as_dict()
        rule['monc_drop'] = 0.07
        _store(orso_owner_name='Another writer', monitor_doubt=rule)                       # after the dialog was built
        d.prefPatchFoilPriorCheckBox.setChecked(False)
        combo = d.prefMonitorDoubtLevelComboBox
        combo.setCurrentIndex(combo.findData(3))
        p = preferences.load()
        assert p['orso_owner_name'] == 'Another writer' and p['patch_foil_prior'] is False
        assert p['monitor_doubt']['level'] == 3 and p['monitor_doubt']['monc_drop'] == 0.07
    finally:
        w.close()
    assert recorder.exceptions == []


def test_reload_keeps_a_patching_choice_and_another_file_is_seeded(tmp_path):
    from expgui import refl as R
    m = R.ReflModel()
    m.spec = str(tmp_path / 'one.spec')
    m.reset_file()
    assert m.settings['method'] == 'joint'
    m.settings.update(method='legacy', between_scans=False)                                # chosen on the strip
    _store(ref_patch_method='joint', patch_between_scans=True)
    m.reset_file()                                                                          # File › Reload
    assert (m.settings['method'], m.settings['between_scans']) == ('legacy', False)
    m.spec = str(tmp_path / 'two.spec')
    m.reset_file()                                                                          # another file
    assert (m.settings['method'], m.settings['between_scans']) == ('joint', True)


def test_the_foil_table_shows_every_column_whole(window, qapp, recorder, tmp_path, prefs):
    """The shared builder (both windows): at the dialog's size, no column of the foil table is cut."""
    import prefsdialog
    d = prefsdialog.build(window)
    w = _window(qapp, tmp_path)
    try:
        for dialog in (d, w.show_preferences()):
            dialog.show()
            qapp.processEvents()
            t = dialog.prefFoilTable
            assert sum(t.columnWidth(c) for c in range(t.columnCount())) <= t.viewport().width()
    finally:
        d.deleteLater()
        w.close()
    assert recorder.exceptions == []


def test_the_layout_alone_starts_the_worker_processes_when_they_are_on(monkeypatch):
    from lss_core import procpool
    from expgui import prefs as P
    calls = []
    monkeypatch.setattr(procpool, 'state', lambda: 'off')
    monkeypatch.setattr(procpool, 'start', lambda *a, **k: calls.append('start'))
    P.start_worker_processes()
    assert calls == ['start']
    _store(worker_processes=False)
    P.start_worker_processes()
    assert calls == ['start']
