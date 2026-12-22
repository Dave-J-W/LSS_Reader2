"""#636 (the spec of the MCA fit options as presets): the MCA fit options are presets. A drop-down of the six built-ins
and the user's own presets, Save / Rename / Delete, components the reader cannot fit yet said with the reason, and
every edit applied at once as before. Since #640 (the reader's per-element default became the tail shape with the
scatter peak held) the default preset 'tail-scatter' can be fitted, and the window starts at it: its sum fit is the
window's old default, and its per-element fit is #640's default.

Until #738 Task 5b these tests drove the docked Fit options panel (views/mcapresetpanel.py); since then the panel is
gone and the MCA tab's Fit setup sub-tab (views/fitsetup.py, built from the presets' rows) holds every control it
held. Each test checks the same settings of the window (its preset, FitOptions, preferences, the per-element extras,
what a fit used) through the sub-tab. What the sub-tab does differently, on purpose, is said where it is tested:
energies in keV (its rows say keV; the panel showed the tab's eV), "Custom" with a line of what changed for
"(modified)", a preset chosen at once (the panel asked before discarding changes), the background's terms as ticks
only (the panel's legacy name box went), and the parts that do not fold by the file's element count.

Public or synthetic data only: the synthetic SPEC file of the ``loaded`` fixture, and the synthetic seven-element
file of tests/test_gui_mca_elements.py."""
import copy

import numpy as np
import pytest

import sweep
from lss_core import fitlines, mcapresets, preferences
from lss_core.fitcore import pinned
from lss_core.fitcore import presets as P

pytestmark = pytest.mark.gui


def _tab(w):
    """The Fit setup sub-tab, brought forward by "Fit options..." (as the panel was shown by it)."""
    w.showMcaFitOptions()
    return w.mcaFitSetup


def _index(combo, text):
    i = combo.findText(text)
    assert i >= 0, text
    return i


def _choose(t, text):
    """Choose ``text`` in the sub-tab's preset drop-down, as a click does."""
    i = _index(t.presetCombo, text)
    t.presetCombo.setCurrentIndex(i)
    t.presetCombo.activated.emit(i)


def _label(pid):
    return mcapresets.label(mcapresets.built_in(pid), False)


START = mcapresets.DEFAULT          # fittable since #640: untouched preferences start at it
CUSTOM = 'Custom'


def _rung(extra):
    """(ElementsOptions.shape, shape_free, scatter 'model' or 'none') of the per-element extras ``{'preset': p}``, as
    fitcore.presets.to_options reads them (since 2026-12-14 the extras carry the preset whole)."""
    p = extra['preset']
    return P.line_shape(p['line']) + ('model' if p['background']['scatter']['on'] else 'none',)


def _greyed_by_ticks(t):
    """The rows the sub-tab greys for the preset now, beside those greyed with their own status (control_for)."""
    return sorted(o.path for o in P.OPTIONS if o.tab != 'strip' and not o.status
                  and not t.control(o.path).isEnabled())


def test_the_tab_lists_built_ins_then_user_presets(window, recorder):
    from PyQt5.QtCore import Qt
    w = window
    store = {}
    for name in ('beta', 'Alpha', 'gamma'):
        store, words = mcapresets.save_user(store, name, mcapresets.built_in('gauss'))
        assert words is None
    store['beta']['meta']['note'] = 'my own note'
    w.setPreference('mca_presets', store)
    c = _tab(w).presetCombo
    n = len(mcapresets.BUILT_IN)
    assert n == 6
    assert [c.itemText(i) for i in range(n)] == [mcapresets.label(p, False) for p in mcapresets.BUILT_IN]
    assert c.itemData(n, Qt.AccessibleDescriptionRole) == 'separator'
    assert [c.itemText(i) for i in range(n + 1, c.count())] == ['Alpha', 'beta', 'gamma']
    from lss_core import addendum
    from views import mcapresettips
    for i, p in enumerate(mcapresets.BUILT_IN):
        # #719: one short sentence and the pointer; fitcore's text (BUILT_IN_TIPS) is the entry's
        pid = p['meta']['id']
        assert c.itemData(i, Qt.ToolTipRole) == mcapresettips.built_in_tip(pid)
        assert mcapresets.BUILT_IN_TIPS[pid] in addendum.cached().entries[mcapresettips.BUILT_IN_SHORT[pid][1]].text
    # a preset of the user's keeps its own note as its tooltip (user data: no entry, no pointer)
    assert c.itemData(_index(c, 'beta'), Qt.ToolTipRole) == 'my own note'
    assert c.toolTip()
    # the panel folded its per-element groups for a file of one element; the sub-tab's parts do not fold by the
    # file (#738's spec: a control that acts on nothing for this file stays visible and says why): a deliberate change
    assert recorder.exceptions == []


def test_the_default_is_shown_and_fits_as_before(loaded, qapp, dataset, recorder):
    from lss_core import mcaelements_fit
    w = loaded
    assert mcapresets.fittable(mcapresets.built_in(mcapresets.DEFAULT))         # since #640
    assert w.mcaPresetBase == ('built-in', 'tail-scatter')
    assert mcapresets.same(w.mcaPreset, mcapresets.built_in('tail-scatter'))
    assert w.mcaFitOptions == fitlines.DEFAULT_OPTIONS
    extra = w.mcaPresetExtra()
    assert list(extra) == ['preset'] and mcapresets.same(extra['preset'], mcapresets.built_in('tail-scatter'))
    # #773: the default's tail frees its length at each point (pulled toward each series' own law in rate)
    assert _rung(extra) == (mcaelements_fit.DEFAULT_SHAPE, ('tail_kev',), mcaelements_fit.DEFAULT_SCATTER)
    t = _tab(w)
    assert t.presetCombo.currentText() == _label('tail-scatter') and t.presetName() == _label('tail-scatter')
    assert t.fallbackLabel.isHidden()
    # the rate blur is off: the rows under it greyed (the panel greyed its detector), and the error of pile-up's tau
    # while tau is the detector's (the panel greyed it so too); nothing else
    assert _greyed_by_ticks(t) == ['background.scatter.detector', 'background.scatter.law_file',
                                   'corrections.sigma_tau_us']
    sweep.state_mca_frames(w, qapp, dataset)
    _choose(t, _label('tail-scatter'))                  # the panel's "Fit now" applied its fields first: the same
    t.fitLinesButton.click()                            # the panel's "Fit now"
    qapp.processEvents()
    assert recorder.exceptions == []
    assert len(w.mcaIntData) == 2
    assert w.command.startswith('Flu Fit lines') and 'gaussian on quadratic background' in w.command
    assert "fitted as today's fit" not in w.command
    assert w.mcaFitOptions == fitlines.DEFAULT_OPTIONS
    assert w.prefs['mca_fit'] == dict(fitlines.peaks.options_to_dict(fitlines.DEFAULT_OPTIONS), x_units='keV')
    assert w.prefs['mca_line_options'] == dict(preferences.DEFAULTS['mca_line_options'], noise_set=False)
    assert t.resultLabel.text() == w.mcaFitSummary() != 'not fitted yet'
    command, rows = w.command, [list(r) for r in w.mcaIntData]
    # the same fit from the options as they were before presets (the window's defaults), by Fit lines: the same
    # command, word for word (no preset words before task 4), and the same numbers
    w.mcaFitOptions = fitlines.DEFAULT_OPTIONS
    w.prefs['mca_line_options'] = dict(preferences.DEFAULTS['mca_line_options'])
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert w.command == command
    assert [list(r) for r in w.mcaIntData] == rows
    assert recorder.exceptions == []


def test_choosing_a_built_in_fills_the_controls_and_says_what_waits(window, recorder):
    """Task 3b: since #640 only the rate blur of the built-ins waits; tail-scatter-rate fits as tail-scatter."""
    w = window
    t = _tab(w)
    blur = t.control('background.scatter.rate_blur')
    assert blur.value() is False
    _choose(t, _label('tail-scatter-rate'))
    assert not any('Discard' in m for m in recorder.messages)          # nothing was changed: nothing to ask
    assert w.mcaPresetBase == ('built-in', 'tail-scatter-rate') and t.presetName() == _label('tail-scatter-rate')
    assert blur.value() is True and blur.isEnabled() and mcapresets.WAITS in blur.toolTip()
    det = t.control('background.scatter.detector')
    # the law it names, shipped since fitbench #60 (the seven-element detector's, fitted below the edge). The panel
    # greyed its detector box while the rate blur waited; the sub-tab greys a row only under an unticked tick (#738's
    # spec: greyed only where an input is missing or the feature is not built), and the blur's tooltip says it waits
    named = mcapresets.built_in('tail-scatter-rate')['background']['scatter']['detector']
    assert named in mcapresets.DETECTORS and det.value() == named and det.isEnabled()
    tail, held = t.control('line.tail.on'), t.control('line.tail.held')
    assert tail.value() is True and tail.isEnabled() and mcapresets.WAITS not in tail.toolTip()
    assert held.isEnabled() and held.value() is True
    for name in ('on', 'elastic', 'compton'):
        box = t.control('background.scatter.' + name)
        assert box.value() is True and box.isEnabled() and mcapresets.WAITS not in box.toolTip()
    lab = t.fallbackLabel
    assert not lab.isHidden() and 'the rate blur' in lab.text() and mcapresets.WAITS in lab.text()
    assert mcapresets.DETECTORS or 'No rate law ships yet' in blur.toolTip()
    extra = w.mcaPresetExtra()
    assert _rung(extra) == ('tail', ('tail_kev',), 'model') and extra['preset']['background']['scatter']['rate_blur'] is True
    assert w.mcaFitOptions.background == 'quadratic' and w.prefs['mca_fit']['background'] == 'quadratic'
    assert w.prefs['mca_preset']['background']['scatter']['rate_blur'] is True
    blur.set_value(False)                                   # the rate blur off: tail-scatter, as fitted
    assert mcapresets.same(w.mcaPreset, mcapresets.built_in('tail-scatter')) and lab.isHidden()
    assert not det.isEnabled() and 'greyed: tick "Rate blur" first' in det.toolTip()
    assert recorder.exceptions == []


def test_choosing_rung_1_reaches_the_per_element_fit(window, qapp, tmp_path, recorder):
    from test_gui_mca_elements import _open, _spec
    w = _open(window, qapp, _spec(tmp_path / 'm7'), tmp_path)
    _choose(_tab(w), _label('gauss'))
    extra = w.mcaPresetExtra()
    assert _rung(extra) == ('gauss', False, 'none')
    seen = []
    real = w.runInBackground
    w.runInBackground = lambda label, fn, *a, **k: (seen.append((fn.__name__, a)), real(label, fn, *a, **k))[1]
    try:
        w.mcaFitLinesPushButton.click()
        qapp.processEvents()
    finally:
        del w.runInBackground
    name, (spectra, total, options) = seen[-1]
    assert name == 'fit_elements_job' and _rung(options) == ('gauss', False, 'none')
    assert mcapresets.same(options['preset'], mcapresets.built_in('gauss'))
    assert w.mcaElementsData is not None and '; line:' not in w.mcaElementsData.method
    assert recorder.exceptions == []


def test_ticking_step_on_rung_1_makes_custom_and_fits_rung_2(window, recorder):
    """Fix round 1 had this show the fallback (the step waited); since #640 a held step is rung 2 ('gstep'). A free
    step waited until 2026-12-14; since the presets are fitcore's it is fitted free (shape_free ('step',))."""
    w = window
    t = _tab(w)
    _choose(t, _label('gauss'))
    step, held = t.control('line.step.on'), t.control('line.step.held')
    assert step.isEnabled() and step.value() is False and not held.isEnabled()       # off: what is under it greyed
    assert t.fallbackLabel.isHidden()
    step.set_value(True)
    assert w.mcaPreset['line']['step']['on'] and w.prefs['mca_preset']['line']['step']['on']
    assert t.presetName() == CUSTOM and t.changedLabel.text() == 'from %s · changed: step on' % _label('gauss')
    assert step.isEnabled() and held.isEnabled() and t.fallbackLabel.isHidden()
    assert _rung(w.mcaPresetExtra()) == ('gstep', False, 'none')
    held.set_value(False)                                   # a free step: fitted free (it waited before 2026-12-14)
    assert t.fallbackLabel.isHidden() and mcapresets.WAITS not in step.toolTip()
    assert held.isEnabled() and _rung(w.mcaPresetExtra()) == ('gstep', ('step',), 'none')
    assert w.mcaFitOptions == fitlines.DEFAULT_OPTIONS
    step.set_value(False)
    held.set_value(True)
    assert t.presetName() == _label('gauss') and t.fallbackLabel.isHidden()
    assert recorder.exceptions == []


def test_typing_a_decimal_keeps_what_is_typed(window, qapp, recorder):
    """Review round 1 of the panel: each keystroke applied the options and the refresh set every field again, so "1.5"
    became 1 and "0.105" became 0.000 keV, and was saved. The sub-tab's spin boxes send their value when the typing is
    done (Enter or leaving the field), and the refresh after it shows the same. Energies are keV in the sub-tab (its
    rows say keV; the panel showed the tab's eV): a deliberate change."""
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    w = window
    t = _tab(w)
    t.show_all_advanced(True)
    qapp.processEvents()

    def type_in(path, text):
        box = t.control(path).editors[0]
        box.setFocus()
        box.selectAll()
        QTest.keyClicks(box, text)
        QTest.keyClick(box, Qt.Key_Return)
        qapp.processEvents()
        return t.control(path).editors[0]
    assert type_in('sum.noise_kev', '0.105').value() == pytest.approx(0.105)
    assert w.prefs['mca_line_options']['noise_kev'] == pytest.approx(0.105)
    assert w.prefs['mca_line_options']['noise_set'] is True
    assert type_in('sum.half_width_kev', '0.0015').value() == pytest.approx(0.0015)                  # keV on show
    assert w.prefs['mca_fit']['window'] == pytest.approx(0.0015) and w.mcaFitOptions.window == pytest.approx(0.0015)
    assert w.prefs['mca_preset']['sum']['half_width_kev'] == pytest.approx(0.0015)
    assert type_in('line.pull_centre_ev', '7.5').value() == pytest.approx(7.5)
    assert w.prefs['mca_preset']['line']['pull_centre_ev'] == pytest.approx(7.5)
    assert w.mcaPresetExtra()['preset']['line']['pull_centre_ev'] == pytest.approx(7.5)
    assert P.to_options(w.mcaPresetExtra()['preset']).elements.prior_kev[0] == pytest.approx(0.0075)
    assert t.presetName() == CUSTOM
    w.showMcaFitOptions()                                       # shown again: the full refresh shows the same
    assert t.control('sum.noise_kev').value() == pytest.approx(0.105)
    assert t.control('sum.half_width_kev').value() == pytest.approx(0.0015)
    assert recorder.exceptions == []


def test_choosing_the_preset_again_reverts_the_changes(window, recorder):
    """The panel asked "Discard the changes?" first; the sub-tab takes a preset chosen at once (#738's spec: a preset
    sets every row; Custom says what changed until then): a deliberate change."""
    w = window
    t = _tab(w)
    npk = t.control('sum.n_peaks')
    npk.set_value(2)
    assert t.presetName() == CUSTOM and w.mcaPreset['sum']['n_peaks'] == 2
    _choose(t, _label(START))
    assert not any('Discard' in m for m in recorder.messages)
    assert npk.value() == 1 and w.mcaPreset['sum']['n_peaks'] == 1 and w.prefs['mca_fit']['n_peaks'] == 1
    assert t.presetName() == _label(START) and w.mcaPresetBase == ('built-in', START)
    assert recorder.exceptions == []


def test_a_set_of_terms_no_name_holds_survives_a_sync(window, recorder):
    """A set of sum terms no legacy name holds is fitted as it is since 2026-12-14 (FitOptions.terms; before, it was
    fitted as 'quadratic', today's): it reaches mcaFitOptions.terms, and a sync for another option set elsewhere
    loses none of it."""
    import dataclasses
    w = window
    p = copy.deepcopy(w.mcaPreset)
    p['sum']['terms'] = ['slope']
    w.mcaPresetApply(p)
    assert (w.mcaFitOptions.background, w.mcaFitOptions.terms) == ('linear', ('slope',))
    assert fitlines.peaks.background_name(w.mcaFitOptions) == 'slope'
    assert w.prefs['mca_fit']['terms'] == ['slope']
    w.mcaFitOptions = dataclasses.replace(w.mcaFitOptions, n_peaks=2)      # set elsewhere (a script, a restore)
    t = _tab(w)
    assert w.mcaPreset['sum']['terms'] == ['slope'] and w.mcaPreset['sum']['n_peaks'] == 2
    assert w.mcaFitOptions.terms == ('slope',)
    assert t.control('sum.terms').value() == ['slope'] and t.control('sum.n_peaks').value() == 2
    w.mcaFitOptions = dataclasses.replace(w.mcaFitOptions, terms=None)     # elsewhere: the whole linear order
    w.showMcaFitOptions()
    assert w.mcaPreset['sum']['terms'] == ['constant', 'slope']
    assert t.control('sum.terms').value() == ['constant', 'slope']
    assert recorder.exceptions == []


def test_a_sync_never_puts_stale_terms_back(window, recorder):
    """mcaPresetSync compares the sum's terms too (FitOptions.terms against to_legacy's): terms set elsewhere with the
    same background are taken, not replaced by the preset's old ones (before 2026-12-14 the sync kept the preset's
    terms wherever the background name agreed). A script may set them as a list."""
    import dataclasses
    w = window
    p = copy.deepcopy(w.mcaPreset)
    p['sum']['terms'] = ['constant', 'curvature']
    w.mcaPresetApply(p)
    assert (w.mcaFitOptions.background, w.mcaFitOptions.terms) == ('quadratic', ('constant', 'curvature'))
    w.mcaFitOptions = dataclasses.replace(w.mcaFitOptions, terms=['slope', 'curvature'])   # a script; same background
    t = _tab(w)
    assert w.mcaPreset['sum']['terms'] == ['slope', 'curvature']
    assert t.control('sum.terms').value() == ['slope', 'curvature']
    w.mcaFitOptions = dataclasses.replace(w.mcaFitOptions, terms=('slope', 'curvature'))   # the same, as a tuple
    before = copy.deepcopy(w.mcaPreset)
    w.showMcaFitOptions()
    assert w.mcaPreset == before                            # nothing set elsewhere: the preset untouched
    assert recorder.exceptions == []


def test_an_edit_makes_custom_and_writes_the_preferences(window, recorder):
    w = window
    t = _tab(w)
    t.control('sum.n_peaks').set_value(2)
    assert t.presetName() == CUSTOM and t.presetCombo.currentText() == CUSTOM
    assert w.prefs['mca_fit']['n_peaks'] == 2
    assert w.prefs['mca_preset']['sum']['n_peaks'] == 2
    assert w.mcaFitOptions.n_peaks == 2 and w.mcaPresetBase == ('built-in', START)
    t.control('sum.n_peaks').set_value(1)                   # back as the preset holds it
    assert t.presetName() == _label(START) and t.presetCombo.currentText() == _label(START)
    assert recorder.exceptions == []


def test_choosing_another_preset_with_changes_takes_it(window, recorder):
    """The panel asked before discarding changes (No kept them); the sub-tab takes the preset chosen at once: a
    deliberate change (#738's spec, a preset sets every row)."""
    w = window
    t = _tab(w)
    npk = t.control('sum.n_peaks')
    npk.set_value(2)
    assert t.presetName() == CUSTOM and w.mcaPreset['sum']['n_peaks'] == 2
    _choose(t, _label('tail'))
    assert not any('Discard' in m for m in recorder.messages)
    assert w.mcaPresetBase == ('built-in', 'tail') and w.mcaPreset['line']['tail']['on']
    assert w.mcaPreset['sum']['n_peaks'] == 1 and npk.value() == 1
    assert t.presetName() == _label('tail')
    assert recorder.exceptions == []


def test_save_rename_delete(window, recorder, monkeypatch):
    from PyQt5.QtWidgets import QInputDialog, QMessageBox

    def name(text):
        monkeypatch.setattr(QInputDialog, 'getText', staticmethod(lambda *a, **k: (text, True)))
    w = window
    t = _tab(w)
    c = t.presetCombo
    save, rename, delete = t.saveButton, t.renameButton, t.deleteButton
    assert not rename.isEnabled() and not delete.isEnabled()          # a built-in is the base
    npk = t.control('sum.n_peaks')
    npk.set_value(2)
    name('Mine')
    save.click()
    store = w.prefs['mca_presets']
    assert list(store) == ['Mine'] and store['Mine']['meta']['kind'] == 'user'
    assert store['Mine']['meta']['name'] == 'Mine' and store['Mine']['sum']['n_peaks'] == 2
    n = len(mcapresets.BUILT_IN)
    assert [c.itemText(i) for i in range(n + 1, c.count())] == ['Mine']
    assert c.currentText() == 'Mine' and w.mcaPresetBase == ('user', 'Mine')
    assert rename.isEnabled() and delete.isEnabled()
    recorder.messages.clear()
    name('gauss')                                           # a built-in's name: refused, nothing saved
    save.click()
    assert any("built-in preset's name" in m for m in recorder.messages)        # in the Messages pane
    assert list(w.prefs['mca_presets']) == ['Mine'] and w.mcaPresetBase == ('user', 'Mine')
    npk.set_value(3)
    assert c.currentText() == CUSTOM and t.changedLabel.text().startswith('from Mine · changed: ')
    recorder.question = None
    name('mine')                                            # the same name in another case: asked, No
    save.click()
    assert any("Replace 'Mine'?" in m for m in recorder.messages)
    assert w.prefs['mca_presets']['Mine']['sum']['n_peaks'] == 2
    # Rename and Delete act on the preset of yours as saved (the panel renamed one with changes too, keeping them):
    # with a change on show they wait, a deliberate change
    assert not rename.isEnabled() and not delete.isEnabled()
    npk.set_value(2)
    name('Yours')
    rename.click()
    assert list(w.prefs['mca_presets']) == ['Yours'] and w.mcaPresetBase == ('user', 'Yours')
    assert w.prefs['mca_presets']['Yours']['meta']['name'] == 'Yours'
    assert c.currentText() == 'Yours' and c.findText('Mine') < 0
    recorder.question = QMessageBox.Yes
    delete.click()
    assert any("Delete 'Yours'?" in m for m in recorder.messages)
    assert w.prefs['mca_presets'] == {} and w.mcaPresetBase == ('built-in', START)
    assert c.currentText() == _label(START) and npk.value() == 1
    assert not rename.isEnabled() and not delete.isEnabled()
    assert recorder.exceptions == []


def test_the_sums_terms_reach_the_fit_options(window, recorder):
    """The sum's background terms are ticks (the panel also had the legacy name box, 'linear', 'cubic', 'custom terms';
    it went with the panel: the ticks are the one control, a deliberate change). A set no order holds is fitted as it
    is (FitOptions.terms), the whole order again as before."""
    w = window
    t = _tab(w)
    terms = t.control('sum.terms')
    assert terms.value() == ['constant', 'slope', 'curvature']
    terms.set_value(['constant', 'slope'])
    assert w.mcaFitOptions.background == 'linear' and w.mcaPreset['sum']['terms'] == ['constant', 'slope']
    terms.set_value(['slope'])
    assert mcapresets.WAITS not in terms.toolTip() and terms.isEnabled()
    assert (w.mcaFitOptions.background, w.mcaFitOptions.terms) == ('linear', ('slope',))   # fitted as typed
    assert w.mcaPreset['sum']['terms'] == ['slope'] and t.fallbackLabel.isHidden()
    terms.set_value(['constant', 'slope'])
    assert (w.mcaFitOptions.background, w.mcaFitOptions.terms) == ('linear', None)        # the whole order again
    terms.set_value(list(mcapresets.TERMS))
    assert w.mcaPreset['sum']['terms'] == list(mcapresets.TERMS) and w.mcaFitOptions.background == 'cubic'
    assert recorder.exceptions == []


def test_the_per_element_extras_reach_the_fit(window, qapp, tmp_path, recorder):
    from test_gui_mca_elements import _open, _spec
    w = _open(window, qapp, _spec(tmp_path / 'm7'), tmp_path)
    assert w.mcaElementsViewOn()
    t = _tab(w)
    assert w.mcaPresetExtra()['preset']['background']['source'] == 'own'
    t.control('background.source').set_value('scale')
    assert w.mcaPreset['background']['source'] == 'scale'
    assert w.mcaPresetExtra()['preset']['background']['source'] == 'scale'
    assert w.prefs['mca_preset']['background']['source'] == 'scale'
    assert 'Unused' in t.control('background.terms').toolTip()
    seen = []
    real = w.runInBackground
    w.runInBackground = lambda label, fn, *a, **k: (seen.append((fn.__name__, a)), real(label, fn, *a, **k))[1]
    try:
        w.mcaFitLinesPushButton.click()
        qapp.processEvents()
    finally:
        del w.runInBackground
    name, (spectra, total, options) = seen[-1]
    assert name == 'fit_elements_job' and options['preset']['background']['source'] == 'scale'
    assert w.mcaElementsData is not None and 'scale' in w.mcaElementsCommand()
    assert recorder.exceptions == []


def test_gauss_step_and_a_free_tail_reach_the_per_element_fit(window, qapp, tmp_path, recorder):
    """Since 2026-12-14 (fitcore.presets.to_options) every part is fitted as asked: 'gauss-step' chosen, and then a
    user's change to it with the tail on and free (it waited before), each reach the plan's elements_extra['preset']
    that the per-element job gets, and the job fits it."""
    from test_gui_mca_elements import _open, _spec
    from lss_core import mcaelements_fit
    w = _open(window, qapp, _spec(tmp_path / 'm7'), tmp_path)
    t = _tab(w)
    seen = []
    real = w.runInBackground
    w.runInBackground = lambda label, fn, *a, **k: (seen.append((fn.__name__, a)), real(label, fn, *a, **k))[1]
    try:
        _choose(t, _label('gauss-step'))
        w.mcaFitLinesPushButton.click()
        qapp.processEvents()
        name, (_spectra, _total, options) = seen[-1]
        assert name == 'fit_elements_job' and _rung(options) == ('gstep', False, 'none')
        assert mcapresets.same(options['preset'], mcapresets.built_in('gauss-step'))
        tail, held = t.control('line.tail.on'), t.control('line.tail.held')
        tail.set_value(True)
        held.set_value(False)
        assert t.presetName() == CUSTOM and t.fallbackLabel.isHidden()
        assert mcapresets.WAITS not in tail.toolTip() and mcapresets.WAITS not in held.toolTip()
        w.mcaFitLinesPushButton.click()
        qapp.processEvents()
    finally:
        del w.runInBackground
    name, (_spectra, _total, options) = seen[-1]
    assert name == 'fit_elements_job' and _rung(options) == ('tail', ('tail', 'tail_kev'), 'none')
    assert options['preset']['line']['tail'] == {'on': True, 'held': False}
    eo, _notes = mcaelements_fit.preset_options(options['preset'], w.mcaFitOptions, None, 'none', None, None, None)
    assert (eo.shape, eo.shape_free) == ('tail', ('tail', 'tail_kev'))
    assert w.mcaElementsData is not None
    assert w.mcaUsedPreset()['line']['tail'] == {'on': True, 'held': False}
    assert recorder.exceptions == []


def test_the_rate_blur_tooltip_names_its_law_file(window, recorder):
    """The rate blur waits in the window whatever law it names: no input count rates reach the per-element fit from
    the window yet (fix round 1 of the plan "presets on fitcore"). As coded before (64cdfcc8): with a law file named
    it was fittable, and the fallback label hid. Now the line under the preset bar stays, the row's tooltip gives the
    reason and names the file, ahead of the shipped detector the built-in names (fitcore uses the file where both are
    given; the seven-element detector's laws ship since fitbench #60); with no law at all it names none (it said that
    no law ships while none did)."""
    w = window
    t = _tab(w)
    p = mcapresets.built_in('tail-scatter-rate')
    w.mcaPresetApply(p, base=('built-in', 'tail-scatter-rate'))
    blur, lab = t.control('background.scatter.rate_blur'), t.fallbackLabel
    assert not lab.isHidden() and mcapresets.WAITS in blur.toolTip()
    assert mcapresets.DETECTORS or 'No rate law ships yet' in blur.toolTip()
    p['background']['scatter']['law_file'] = 'my_rate_law.json'
    w.mcaPresetApply(p, base=('built-in', 'tail-scatter-rate'))
    assert not lab.isHidden() and mcapresets.WAITS in blur.toolTip() and 'count rates' in lab.text()
    assert 'The rate law named: the file my_rate_law.json' in blur.toolTip()
    assert 'the rate blur' in lab.text() and lab.toolTip()
    assert w.mcaPresetExtra()['preset']['background']['scatter']['law_file'] == 'my_rate_law.json'
    assert t.control('background.scatter.law_file').value() == 'my_rate_law.json'
    assert recorder.exceptions == []


def test_fit_options_brings_the_tab_forward_in_kev(window, qapp, recorder):
    """"Fit options..." shows the MCA tab's Fit setup sub-tab (the docked panel went, #738 Task 5b). Its energies are
    keV, as its rows say (the panel showed the tab's eV): a deliberate change. A pinned centre reaches the window's
    FitOptions (the panel's "This fit"), and is the preset's filed row, pinned."""
    w = window
    t = _tab(w)
    qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.ui.mcaTab and w.mcaSubTabs.currentWidget() is t
    assert 'mcafit' not in (getattr(w, 'docks', None) or {})
    p = copy.deepcopy(w.mcaPreset)
    p['sum']['half_width_kev'] = 0.4
    p['sum']['fixed_fwhm_kev'] = 0.15
    p['line']['fwhm_bounds_kev'] = [0.04, 0.3]
    w.mcaPresetApply(p)
    win = t.control('sum.half_width_kev')
    assert win.value() == pytest.approx(0.4)
    assert t.control('sum.fixed_fwhm_kev').value() == pytest.approx(0.15)
    assert t.control('line.fwhm_bounds_kev').value() == pytest.approx([0.04, 0.3])
    lab = win.parentWidget().layout().labelForField(win)
    assert 'keV' in lab.text()
    assert w.mcaFitOptions.window == pytest.approx(0.4) and w.prefs['mca_fit']['window'] == pytest.approx(0.4)
    win.set_value(0.5)
    assert w.mcaPreset['sum']['half_width_kev'] == pytest.approx(0.5) and w.mcaFitOptions.window == pytest.approx(0.5)
    assert w.mcaPreset['line']['fwhm_bounds_kev'] == [0.04, 0.3]               # untouched fields keep their keV
    t.control('peaks.centres_kev').set_value(pinned.pinned('6.4'))
    assert w.mcaFitOptions.centres == pytest.approx((6.4,)) and 'centres' not in w.prefs['mca_preset']['sum']
    assert pinned.mode(w.prefs['mca_preset']['peaks']['centres_kev']) == 'pinned'
    for path in ('line.pull_centre_ev', 'background.source', 'sum.half_width_kev', 'sum.noise_kev'):
        assert t.control(path).toolTip(), path
    assert t.saveButton.toolTip()
    assert recorder.exceptions == []


def test_a_restored_workbook_option_shows_as_custom(window, recorder):
    w = window
    section = dict(fitlines.peaks.options_to_dict(fitlines.peaks.FitOptions(background='linear', n_peaks=1)),
                   x_units='keV')
    assert w.applySetting('mca_fit', 'background', 'linear', section)
    assert w.mcaFitOptions.background == 'linear'
    assert w.mcaPreset['sum']['terms'] == ['constant', 'slope'] and w.mcaPresetBase == ('built-in', START)
    t = _tab(w)
    assert t.presetName() == CUSTOM and 'background terms' in t.changedLabel.text()
    assert t.control('sum.terms').value() == ['constant', 'slope']
    assert recorder.exceptions == []


def _fit(w, qapp, dataset):
    sweep.state_mca_frames(w, qapp, dataset)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()


def test_the_command_names_the_preset(loaded, qapp, dataset, recorder):
    """#636: every fit's command says which preset it used, and what of it the reader could not fit (since #640 only
    the rate blur waits, so tail-scatter-rate stands for the preset that is partly left out)."""
    w = loaded
    w.prefs['auto_save'] = False
    t = _tab(w)
    _choose(t, _label('gauss'))
    _fit(w, qapp, dataset)
    assert w.command.endswith("preset 'gauss'") and '(left out' not in w.command
    _choose(t, _label('tail-scatter-rate'))
    _fit(w, qapp, dataset)
    assert "preset 'tail-scatter-rate' (left out: the rate blur" in w.command
    assert w.mcaLinesFit['preset']['meta']['id'] == 'tail-scatter-rate'
    assert recorder.exceptions == []


def test_a_result_remakes_after_its_preset_is_deleted(loaded, qapp, dataset, recorder, monkeypatch):
    from PyQt5.QtWidgets import QInputDialog, QMessageBox
    from lss_core import live, workbook
    from lss_core.experiment import Experiment
    w = loaded
    w.prefs['auto_save'] = False
    t = _tab(w)
    monkeypatch.setattr(QInputDialog, 'getText', staticmethod(lambda *a, **k: ('Mine', True)))
    t.saveButton.click()
    assert w.mcaPresetBase == ('user', 'Mine')
    _fit(w, qapp, dataset)
    assert w.command.endswith("preset 'Mine' (user)")
    rows = np.asarray(w.mcaIntData, float)
    t.saveWorkbookButton.click()                             # the panel's "Save to workbook", the tab's Save
    qapp.processEvents()
    recorder.question = QMessageBox.Yes
    t.deleteButton.click()
    assert w.prefs['mca_presets'] == {}
    row = workbook.Workbook(w.workbookPath()).results(kind='fluorescence')[-1]
    assert '# preset: {' in row['recipe'] and '"name":"Mine"' in row['recipe']
    call, res, used, pts = live.remake(row['recipe'], w.mcaSumScript[0], Experiment(dataset))
    assert np.allclose(np.asarray(res.rows, float), rows, equal_nan=True, rtol=1e-9)
    assert recorder.exceptions == []


def test_the_workbook_keeps_and_restores_the_preset(loaded, qapp, dataset, recorder):
    from lss_core import workbook
    w = loaded
    w.prefs['auto_save'] = False
    t = _tab(w)
    _choose(t, _label('gauss-step'))
    saved = copy.deepcopy(w.mcaPreset)
    _fit(w, qapp, dataset)
    w.saveButtons['mca'].click()
    qapp.processEvents()
    sec = workbook.read_settings(w.workbookPath())['mca_preset']
    kept = sec['json']             # the reader decodes a JSON text it finds in a cell
    assert mcapresets.same(mcapresets.from_json(kept) if isinstance(kept, str) else mcapresets.validate(kept)[0],
                           saved)
    _choose(t, _label('gauss'))
    assert not mcapresets.same(w.mcaPreset, saved)
    changes = w.restoreWorkbookSettings()
    assert any(s == 'mca_preset' for s, k, o, n in changes)
    assert mcapresets.same(w.mcaPreset, saved) and w.mcaPresetBase == ('built-in', 'gauss-step')
    assert _tab(w).presetName() == _label('gauss-step')
    assert recorder.exceptions == []


def test_flu_header_has_the_preset_line(loaded, qapp, dataset, recorder, tmp_path, monkeypatch):
    """#636: the preset in _flu.txt's second header line. Changed deliberately by #739 step 9 (the export names the
    main result it wrote, #736's A): a third header line, '#main result: ...', follows it after Fit lines."""
    from PyQt5.QtWidgets import QFileDialog
    w = loaded
    w.prefs['auto_save'] = False
    w.directory = str(tmp_path)
    _fit(w, qapp, dataset)
    stem = str(tmp_path / 'out')
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', staticmethod(lambda *a, **k: (stem, '')))
    w.mcaSaveIntData()
    lines = open(stem + '_flu.txt').read().splitlines()
    assert lines[0].startswith('#Flu Fit lines') and lines[1].startswith('#preset: {')
    assert mcapresets.same(mcapresets.from_json(lines[1][len('#preset: '):]), w.mcaPreset)
    assert lines[2] == "#main result: the sum's fit" and not lines[3].startswith('#')
    assert recorder.exceptions == []


def test_the_scripted_export_writes_the_same_header(tmp_path):
    """#636: the layout's result (FluorescenceResult.preset) writes the window's second header line."""
    import synth
    from lss_core.experiment import Experiment
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    exp = Experiment(spec)
    flu = exp.fluorescence(sorted(exp.scans))
    flu.preset = mcapresets.built_in('gauss')
    flu.save(str(tmp_path / 's'), x='frame')
    head = open(str(tmp_path / 's_flu.txt')).read().splitlines()[:2]
    assert head[1] == '#preset: ' + mcapresets.to_json(flu.preset)
    flu.preset = None
    flu.save(str(tmp_path / 't'), x='frame')
    assert not open(str(tmp_path / 't_flu.txt')).read().splitlines()[1].startswith('#preset')


def test_a_chosen_preset_never_changes_the_detector_noise(window, recorder, monkeypatch):
    """Final review of #636: the detector's noise is the detector's, not the method's. Choosing, choosing again and
    deleting a preset keep the window's noise and its noise_set flag, and a noise alone never makes a preset Custom
    (the panel's "(modified)")."""
    from PyQt5.QtWidgets import QMessageBox
    w = window
    w.setPreference('mca_line_options', dict(w.mcaLineOptions(), noise_kev=0.105, noise_set=True))
    t = _tab(w)
    _choose(t, _label('gauss'))                                     # the preset's own noise is 0.12
    lo = w.prefs['mca_line_options']
    assert (lo['noise_kev'], lo['noise_set']) == (0.105, True)
    assert w.mcaPreset['sum']['noise_kev'] == 0.105 and w.prefs['mca_preset']['sum']['noise_kev'] == 0.105
    assert t.presetName() == _label('gauss')                         # a noise difference alone is not Custom
    assert t.control('sum.noise_kev').value() == pytest.approx(0.105)
    # not set by the user: a user preset saved with noise 0.2 changes neither the noise nor the flag
    w.setPreference('mca_line_options', dict(w.mcaLineOptions(), noise_kev=0.12, noise_set=False))
    mine = mcapresets.built_in('gauss')
    mine['sum']['noise_kev'] = 0.2
    store, words = mcapresets.save_user({}, 'Mine', mine)
    assert words is None
    w.setPreference('mca_presets', store)
    t = _tab(w)
    _choose(t, 'Mine')
    lo = w.prefs['mca_line_options']
    assert (lo['noise_kev'], lo['noise_set']) == (0.12, False) and w.mcaPreset['sum']['noise_kev'] == 0.12
    assert t.presetName() == 'Mine'
    # deleting it goes back to the start preset, still with the window's noise
    recorder.question = QMessageBox.Yes
    t.deleteButton.click()
    lo = w.prefs['mca_line_options']
    assert (lo['noise_kev'], lo['noise_set']) == (0.12, False)
    assert recorder.exceptions == []


def test_a_chosen_preset_keeps_the_pile_up_settings(window, recorder):
    """#421: the pile-up correction's switch and tau are the detector's, not a preset's: choosing a preset rewrites
    mca_line_options from the preset but keeps 'pileup', 'pileup_tau_us' and 'pileup_sigma_tau_us' as they were."""
    w = window
    w.setPreference('mca_line_options', dict(w.mcaLineOptions(), pileup=False, pileup_tau_us=0.7,
                                             pileup_sigma_tau_us=0.05))
    _choose(_tab(w), _label('gauss'))
    lo = w.prefs['mca_line_options']
    assert (lo['pileup'], lo['pileup_tau_us'], lo['pileup_sigma_tau_us']) == (False, 0.7, 0.05)
    assert recorder.exceptions == []


def test_a_noise_typed_in_the_tab_still_sets_it(window, recorder):
    w = window
    _tab(w).control('sum.noise_kev').set_value(0.09)
    lo = w.prefs['mca_line_options']
    assert (lo['noise_kev'], lo['noise_set']) == (0.09, True)
    assert recorder.exceptions == []


def test_a_workbook_restore_writes_no_preference_and_no_notice_for_the_same_preset(loaded, qapp, dataset, recorder):
    w = loaded
    w.prefs['auto_save'] = False
    t = _tab(w)
    _choose(t, _label('gauss-step'))
    _fit(w, qapp, dataset)
    w.saveButtons['mca'].click()
    qapp.processEvents()
    saved = copy.deepcopy(w.mcaPreset)
    _choose(t, _label('gauss'))
    kept = {k: copy.deepcopy(w.prefs.get(k)) for k in ('mca_fit', 'mca_line_options', 'mca_preset', 'mca_presets')}
    on_disk = preferences.load()
    changes = w.restoreWorkbookSettings()
    assert any(s == 'mca_preset' for s, k, o, n in changes)
    assert mcapresets.same(w.mcaPreset, saved) and w.mcaFitOptions.n_peaks == mcapresets.to_legacy(saved)[0]['n_peaks']
    assert {k: w.prefs.get(k) for k in kept} == kept                 # no preference written
    assert preferences.load() == on_disk
    # the same preset reached another way (its note differs): no change, so no "preset X -> preset X" notice
    w.mcaPreset['meta']['note'] = 'reached from the drop-down'
    assert not any(s == 'mca_preset' for s, k, o, n in w.restoreWorkbookSettings())
    assert recorder.exceptions == []


def test_a_restored_preset_width_and_escape_hold_in_memory_until_the_next_choice(loaded, qapp, recorder):
    w = loaded
    w.prefs['auto_save'] = False
    t = _tab(w)
    _choose(t, _label('gauss'))
    kept = copy.deepcopy(w.prefs.get('mca_line_options'))
    p = copy.deepcopy(mcapresets.built_in('gauss'))
    p['sum']['width'], p['sum']['escape'] = 'sum', 'none'
    assert w.mcaLineOptions()['width'] != 'sum'
    assert w.mcaPresetRestore(mcapresets.to_json(p)) is not False
    lo = w.mcaLineOptions()
    assert lo['width'] == 'sum' and fitlines.escape_key(lo['strip_escape']) == 'none'
    assert w.prefs.get('mca_line_options') == kept                    # held in memory, no preference written
    w.mcaFitOptions.n_peaks = 2                                       # a script's change: the sync rebuilds the sum
    w.mcaPresetSync()                                                 # and keeps the restored width and escape
    assert w.mcaPreset['sum']['n_peaks'] == 2
    assert w.mcaPreset['sum']['width'] == 'sum' and w.mcaPreset['sum']['escape'] == 'none'
    _choose(t, _label('tail-scatter'))                               # a choice in the sub-tab ends the override
    assert w.mcaLineOverride is None
    assert w.mcaLineOptions()['width'] == mcapresets.built_in('tail-scatter')['sum']['width']
    assert recorder.exceptions == []


def test_the_elements_command_names_the_preset_the_fit_used(loaded, qapp, dataset, recorder):
    w = loaded
    w.prefs['auto_save'] = False
    src = _tab(w).control('background.source')
    src.set_value('scale')
    used = copy.deepcopy(w.mcaPreset)
    w.mcaLinesFit = {'preset': used}                                 # what a fit leaves
    w.mcaElementsData = None
    src.set_value('own')                                             # the sub-tab moves on after the fit
    assert w.mcaPresetExtra()['preset']['background']['source'] == 'own'
    assert w.mcaUsedExtra()['preset']['background']['source'] == 'scale'
    assert w.mcaUsedPreset()['background']['source'] == 'scale'
    assert recorder.exceptions == []
