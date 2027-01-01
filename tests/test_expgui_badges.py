"""The Experiment layout's status-bar badges (gap 4f). The owner, 2026-12-23, on #679 idea 2: a core set on every page
(the normalisation and the settings every experiment shares, the monitor's error model among them, from the e2 answer
on the Errors pane), then each page's own as mockup m679e2 drew them; orange when not the default; a click shows the
control and flashes it."""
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


class _M:
    """A stand-in model: settings over an experiment's DEFAULTS."""

    def __init__(self, mod, **kw):
        self.DEFAULTS = mod.Model.DEFAULTS
        self.DISPLAY_ONLY = getattr(mod.Model, 'DISPLAY_ONLY', ())
        self.ERRORS = getattr(mod.Model, 'ERRORS', True)
        self.settings = dict(self.DEFAULTS, **kw)


def _mods():
    import importlib
    return {e: importlib.import_module(m) for e, m in
            {'reflectivity': 'expgui.refl', 'gid': 'expgui.gid', 'fluorescence': 'expgui.fluo',
             'gixos': 'expgui.gixos', 'gisaxs': 'expgui.gisaxs', 'alignment': 'expgui.align'}.items()}


def test_at_the_defaults_the_core_set_leads_and_nothing_is_orange():
    from expgui import badges as B
    mods = _mods()
    assert B.shared_keys([_M(m) for m in mods.values()]) == []     # no setting every experiment holds, today
    for exp, mod in mods.items():
        got = B.page_badges(exp, _M(mod), None)
        assert [b.key for b in got[:3]] == ['norm', 'absorbers', 'monitor'], exp      # #921: the absorbers switch
        assert all(b.default for b in got), (exp, [b for b in got if not b.default])
        assert got[1].text == 'absorbers out' and got[2].text == 'monitor σ 0.04 %'
    session = B.page_badges('session', None, None)
    assert [b.key for b in session] == ['monitor']


def test_a_changed_setting_is_orange_and_says_it():
    from expgui import badges as B
    mods = _mods()
    refl = B.page_badges('reflectivity', _M(mods['reflectivity'], method='linear', between_scans=False, norm=1.08,
                                            factors={1: 2.0}, drops={1: [3, 4], 2: [[5]]}, qoff=0.001,
                                            low_qz_slit=True, roi_bad_pixel=True, errors='legacy'),
                         {'kind': 'gaussian', 'sigma': 0.02})
    text = {b.key: (b.text, b.default) for b in refl}
    assert text['monitor'] == ('monitor σ 2 %', False)
    assert text['errors'] == ('legacy errors', False)
    assert text['patch'] == ('linear patch', False)
    assert text['between'] == ('no between-scan step', False)
    assert text['factor'] == ('÷ 1.08', False)
    assert text['drops'] == ('3 dropped', False)
    assert {'factors', 'qoff', 'low_qz', 'bad_pixel'} <= set(text)
    # 2027-01-01: GISAXS's norm badge is the global one (its raw-counts mode, which ignored both badges, is gone)
    gisaxs = {b.key: b for b in B.page_badges('gisaxs', _M(mods['gisaxs'], divide={'by': 'none', 'absorbers': False},
                                                           pinhole=False, distance=500.0, db_pos=12,
                                                           background={1: [0]}), None)}
    assert gisaxs['norm'].text == 'counts' and not gisaxs['norm'].default
    assert {'pinhole', 'distance', 'db_pos', 'background'} <= set(gisaxs)
    # #921: Alignment's norm badge is every experiment's, the global normalisation (no exception, the owner)
    align = B.page_badges('alignment', _M(mods['alignment'], divide={'by': 'photons', 'absorbers': False}), None)
    assert align[0].text == '/ Monc photons' and not align[0].default
    assert align[1].text == 'absorbers in' and not align[1].default
    fluo = {b.key: b for b in B.page_badges('fluorescence', _M(mods['fluorescence'], poisson=False, elements=False,
                                                               recommended=True), None)}
    assert fluo['poisson'].text == 'data weights' and fluo['elements'].text == 'sum only' and 'recommended' in fluo


def test_every_tooltip_is_one_short_sentence():
    from lss_core.addendum import too_long
    from expgui import badges as B
    mods = _mods()
    loud = dict(method='linear', between_scans=False, norm=1.08, factors={1: 2.0}, drops={1: [3]}, qoff=0.001,
                low_qz_slit=True, roi_bad_pixel=True, errors={'mode': 'budget', 'counting_scale': 1.5,
                                                              'excess_fraction': 0.01},
                pinhole=False, distance=500.0, db_pos=12, background={1: [0]}, aveframe=3,
                avepoint=2, response='physical+fit', relax=True, per_photon=True, poisson=False, elements=False,
                recommended=True)
    for monitor in (None, {'kind': 'student_t', 'sigma_scan': 0.001, 'width': 1.0, 'nu': 3.0},
                    {'kind': 'counting', 'f': 0.001, 'sigma_dark': 1.0, 'g': 1.0}):
        for exp, mod in mods.items():
            for b in B.page_badges(exp, _M(mod, **{k: v for k, v in loud.items() if k in mod.Model.DEFAULTS}),
                                   monitor):
                assert not too_long(b.tip), (exp, b.key, b.tip)
                # the owner, 2026-12-27: "The normalization badge is the most important and does not have an
                # arbitrary 24 limit"; every other badge keeps it
                assert b.key == 'norm' or len(b.text) <= 24, (exp, b.key, b.text)


def _window(qapp, tmp_path, spec=None):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, spec, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.resize(1920, 1100)
    w.show()
    qapp.processEvents()
    return w


def test_the_bar_follows_the_page_the_settings_and_the_preference(qapp, recorder, tmp_path, prefs):
    from lss_core import preferences
    from expgui import badges as B
    w = _window(qapp, tmp_path)
    try:
        bar = w.badgeBar
        w.goto('gid', 'reduce')
        qapp.processEvents()
        assert list(bar.labels)[:3] == ['norm', 'absorbers', 'monitor'] and 'response' in bar.labels
        assert bar.labels['norm'].text() == '/ Monc / gain' + B.MENU_MARK       # #921: a drop-down; the absorbers apart
        assert bar.labels['absorbers'].text() == 'absorbers out' and bar.labels['absorbers'].isChecked()
        w.goto('reflectivity', 'reduce')
        qapp.processEvents()
        assert 'patch' in bar.labels and 'response' not in bar.labels
        w.models['reflectivity'].change(method='linear')
        qapp.processEvents()
        assert bar.labels['patch'].text() == 'linear patch'
        assert bar.labels['patch'].styleSheet() == B.CHANGED_STYLE
        m = w.models['reflectivity']                   # a setting changed without a signal (a reset on a series)
        m.settings['drops'] = {1: [2]}
        m.seriesChanged.emit()
        qapp.processEvents()
        assert bar.labels['drops'].text() == '1 dropped'
        m.settings['drops'] = None
        m.seriesChanged.emit()
        qapp.processEvents()
        assert 'drops' not in bar.labels
        # the shared monitor, set in the Errors pane, shows on every page
        w.errorsPanel.fields['sigma'].setText('2')
        w.errorsPanel.fields['sigma'].editingFinished.emit()
        qapp.processEvents()
        from expgui import layout as L
        for exp, stage in (('reflectivity', 'reduce'), ('alignment', L.stages_of('alignment')[0][0]), ('session', '')):
            w.goto(exp, stage)
            qapp.processEvents()
            assert bar.labels['monitor'].text() == 'monitor σ 2 %', exp
        # Preferences' State badges: only the changed ones, then none
        p = preferences.load()
        p['state_badges'] = 'when_not_default'
        preferences.save(p)
        w.goto('reflectivity', 'reduce')
        qapp.processEvents()
        assert set(bar.labels) == {'monitor', 'patch'}
        p['state_badges'] = 'off'
        preferences.save(p)
        w.update_badges()
        assert bar.labels == {} and not bar.isVisible()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_click_shows_the_control_or_the_pane(qapp, recorder, tmp_path, prefs):
    from PyQt5.QtWidgets import QWidget
    from expgui import badges as B
    w = _window(qapp, tmp_path)
    try:
        mods = _mods()
        loud = dict(method='linear', between_scans=False, norm=1.08, factors={1: 2.0}, drops={1: [3]}, qoff=0.001,
                    low_qz_slit=True, roi_bad_pixel=True, pinhole=False, distance=500.0, db_pos=12,
                    background={1: [0]}, aveframe=3, avepoint=2, relax=True, elements=False, recommended=True)
        for exp, mod in mods.items():                  # every control a badge names is in the window
            for b in B.page_badges(exp, _M(mod, **{k: v for k, v in loud.items() if k in mod.Model.DEFAULTS}),
                                   None):
                if b.target not in (None, 'errors'):
                    assert w.findChild(QWidget, b.target) is not None, (exp, b.key, b.target)
        w.goto('reflectivity', 'reduce')
        qapp.processEvents()
        w.badge_clicked(w.badgeBar.badges['patch'])
        qapp.processEvents()
        assert tuple(w.cell_shown()) == ('reflectivity', 'patching')
        w.goto('gid', 'reduce')
        qapp.processEvents()
        w.badge_clicked(w.badgeBar.badges['monitor'])
        qapp.processEvents()
        assert w.panes.isVisible() and w.panes.frames['errors'].isVisible()
        w.badge_clicked(w.badgeBar.badges['norm'])       # #921: the norm badge drops down its choices
        assert w.normMenu.isVisible() and not w.normDialog.isVisible()
        w.normMenu.hide()
        w.badge_clicked(w.badgeBar.badges['absorbers'])  # the absorbers badge's button: the Absorbers dialog
        qapp.processEvents()
        assert w.absorbersDialog.isVisible() and w.absorbersDialog.windowTitle() == 'Absorbers'
        w.absorbersDialog.hide()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_second_flash_while_one_runs_leaves_the_control_as_it_was(qapp):
    import time
    from PyQt5.QtWidgets import QComboBox
    from expgui import badges as B
    box = QComboBox()
    box.setStyleSheet('QComboBox { color: black; }')
    B.flash(box, ms=20)
    assert 'b35c00' in box.styleSheet()
    B.flash(box, ms=20)                                # clicked again mid-flash: no second sequence
    end = time.time() + 2
    while time.time() < end and box.property('badgeFlashing'):
        qapp.processEvents()
    assert box.styleSheet() == 'QComboBox { color: black; }' and not box.property('badgeFlashing')
    assert B.page_badges('gixos', _M(_mods()['gixos'], avepoint='abc'), None)[-1].key == 'avepoint'


@needs_nx
def test_the_open_file_is_named(qapp, recorder, tmp_path, prefs):
    import shutil
    folder = tmp_path / 'data'
    shutil.copytree(os.path.dirname(NX), str(folder))
    spec = str(folder / os.path.basename(NX))
    w = _window(qapp, tmp_path, spec)
    try:
        assert w.specFileLabel.text() == os.path.basename(NX)
        from expgui.base import wait_workers
        wait_workers()
        qapp.processEvents()
    finally:
        w.close()
    assert recorder.exceptions == []
