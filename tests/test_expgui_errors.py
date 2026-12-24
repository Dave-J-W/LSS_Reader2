"""The Experiment layout's Errors pane (gap 4g, mockup e2). The owner, 2026-12-23: "E2, with refinements to the per
experiment error models on the to dos. The one thing in common is the monitor's contribution". Each experiment keeps
its own model, edited for the experiment on show; the monitor's model is one setting for every experiment, kept in the
preferences; "Copy to every experiment" gives the others the own terms; recipes at the defaults are unchanged."""
import os

import pytest

pytestmark = pytest.mark.usefixtures('qapp')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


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


def test_own_terms_and_the_shared_monitor_make_the_model():
    from lss_core import errors as errmod
    from expgui import errors as E
    assert E.model_of({'errors': 'default'}) is None and E.model_of({}) is None       # the core's default: as before
    assert E.model_of({'errors': 'budget'}) == errmod.as_model('budget')
    custom = E.own_value('budget', 1.2, 0.002)
    assert custom == {'mode': 'budget', 'counting_scale': 1.2, 'excess_fraction': 0.002}
    assert E.own_terms(custom) == ('budget', 1.2, 0.002) and E.own_value('budget', 1, 0) == 'budget'
    mon = E.monitor_value(errmod.MonitorModel(kind='student_t', nu=5.0))
    assert mon == {'kind': 'student_t', 'sigma_scan': 3.9e-4, 'width': 0.94, 'nu': 5.0}   # the fields its kind uses
    assert E.monitor_value(errmod.MonitorModel()) is None
    m = E.model_of({'errors': 'default', 'monitor_model': mon})                         # the default's own terms,
    assert m.counting_scale == errmod.DEFAULT.counting_scale                             # the shared monitor
    assert m.excess_fraction == errmod.DEFAULT.excess_fraction and m.monitor.kind == 'student_t'
    assert E.model_of({'errors': 'legacy', 'monitor_model': mon}) == errmod.LEGACY       # legacy takes no monitor
    assert E.short_text({'errors': 'default'}).startswith('budget, counting × %g' % errmod.DEFAULT.counting_scale)


def test_recipes_at_the_defaults_are_unchanged_and_say_the_monitor_when_set():
    from lss_core import errors as errmod
    from expgui import refl as R
    st = dict(R.DEFAULTS)
    assert R.script_line([6, 7], st).endswith(errmod.script_kw(errmod.DEFAULT) + ')')
    st['monitor_model'] = {'kind': 'gaussian', 'sigma': 0.001}
    line = R.script_line([6, 7], st)
    assert "'kind': 'gaussian', 'sigma': 0.001" in line
    assert "'counting_scale': %r" % errmod.DEFAULT_COUNTING_SCALE in line


def test_the_pane_edits_the_experiment_on_show_and_shares_the_monitor(qapp, recorder, tmp_path, prefs):
    from lss_core import preferences
    from expgui.errors import MONITOR_PREF
    w = _window(qapp, tmp_path)
    try:
        p = w.errorsPanel
        w.paneActions['errors'].setChecked(True)
        w.goto('reflectivity', 'reduce')
        qapp.processEvents()
        assert 'Errors · Reflectivity' in w.panes.titles['errors'].text()
        assert p.ownBox.isVisible() and p.monitorFrame.isVisible()
        assert 'every experiment' in p.findChild(type(p.noErrors), 'expErrorsMonitorTitle').text()
        p.ownCombo.setCurrentIndex(p.ownCombo.findData('budget'))                        # Reflectivity's own
        p.scaleEdit.setText('1.3')
        p.scaleEdit.editingFinished.emit()
        qapp.processEvents()
        assert w.models['reflectivity'].settings['errors'] == {'mode': 'budget', 'counting_scale': 1.3,
                                                              'excess_fraction': 0.0}
        assert w.models['gid'].settings.get('errors') in (None, 'default')                 # the others keep theirs
        page = w.pages[('reflectivity', 'reduce')]
        assert page.errCombo.currentData() == 'budget'                                     # the page's box follows
        page.read_settings()                                                               # and keeps the custom one
        assert w.models['reflectivity'].settings['errors']['counting_scale'] == 1.3
        p.kindCombo.setCurrentIndex(p.kindCombo.findData('counting'))                      # the monitor: shared
        p.fields['g'].setText('2')
        p.fields['g'].editingFinished.emit()
        qapp.processEvents()
        want = {'kind': 'counting', 'f': 0.0, 'sigma_dark': 0.0, 'g': 2.0}
        for name, model in w.models.items():
            assert model.settings.get('monitor_model') == (want if model.ERRORS else None), name
        assert preferences.load()[MONITOR_PREF] == want
        assert not p.fields['sigma'].isVisible() and p.fields['g'].isVisible()            # its kind's fields only
        w.goto('gid', 'reduce')
        qapp.processEvents()
        assert 'Errors · GID' in w.panes.titles['errors'].text() and p.kindCombo.currentData() == 'counting'
        w.goto('reflectivity', 'reduce')
        qapp.processEvents()
        p.copyButton.click()                                                               # the own terms, to all
        qapp.processEvents()
        for name, model in w.models.items():
            if model.ERRORS:
                assert model.settings['errors'] == {'mode': 'budget', 'counting_scale': 1.3,
                                                    'excess_fraction': 0.0}, name
        w.goto('alignment', 'raw')
        qapp.processEvents()
        assert not p.ownBox.isVisible() and p.noErrors.isVisible() and p.monitorFrame.isVisible()
        assert 'Alignment' in p.noErrors.text()
    finally:
        w.close()
    assert recorder.exceptions == []
    w2 = _window(qapp, tmp_path)                                                           # kept for the next window
    try:
        assert w2.models['gisaxs'].settings['monitor_model'] == want and w2.errorsPanel.kindCombo.currentData() == \
            'counting'
    finally:
        w2.close()


@needs_nx
def test_a_shared_monitor_reaches_a_real_reduction_and_its_recipe(qapp, recorder, tmp_path, prefs):
    import shutil
    folder = tmp_path / 'data'
    shutil.copytree(os.path.dirname(NX), str(folder))
    spec = str(folder / os.path.basename(NX))
    w = _window(qapp, tmp_path, spec)
    try:
        m = w.models['reflectivity']
        w.goto('reflectivity', 'reduce')
        qapp.processEvents()
        if not m.scans:
            pytest.skip('no reflectivity series in the public file')
        from expgui.base import wait_workers
        wait_workers(); qapp.processEvents()
        before = m.result.patched[:, 2].copy() if m.result is not None else None
        p = w.errorsPanel
        p.fields['sigma'].setText('2')                                                     # 2 % monitor σ
        p.fields['sigma'].editingFinished.emit()
        wait_workers(); qapp.processEvents()
        qapp.processEvents()
        assert m.settings['monitor_model'] == {'kind': 'gaussian', 'sigma': 0.02}
        assert "'sigma': 0.02" in m.script_text()
        if before is not None:
            after = m.result.patched[:, 2]
            assert after.shape == before.shape and (after >= before * (1 - 1e-9)).all() and (after > before).any()
    finally:
        w.close()
    assert recorder.exceptions == []
