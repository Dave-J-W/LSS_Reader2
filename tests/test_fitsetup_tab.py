"""The MCA tab's Fit setup sub-tab built from the presets' rows (#738 Task 4, B1b): the words of a Custom preset, the
model line, every row's control, the parts and their Advanced folds, greyed rows, and the lock while Fit lines runs
(the owner's answer on #743, 2026-12-17)."""
import numpy as np
import pytest

from lss_core import mcaelements_fit
from lss_core import mcapresets as M
from lss_core.fitcore import pinned
from lss_core.fitcore import presets as P


def test_changed_rows_ignores_file_values_and_compares_modes():
    base = P.built_in('tail-scatter')
    cur = P.built_in('tail-scatter')
    assert M.changed_rows(base, cur) == []
    P.set_path(cur, 'window.range_kev', {'mode': 'pinned', 'value': (5.0, 5.6)})
    assert M.changed_rows(base, cur) == ['window.range_kev']
    other = P.built_in('tail-scatter')
    P.set_path(other, 'window.range_kev', {'mode': 'pinned', 'value': (7.0, 7.9)})
    assert M.changed_rows(cur, other) == []                         # two pins compare by mode, not value


def test_changed_rows_lists_every_row_in_the_tables_order():
    base = P.built_in('gauss')
    cur = P.built_in('gauss')
    want = []
    for o in P.OPTIONS:
        v = P.example_other_value(o)
        if v is not None and not o.status:
            P.set_path(cur, o.path, v)
            want.append(o.path)
    got = M.changed_rows(base, cur)
    # validate() keeps a shape that is off 'held', so the held ticks of an off tail and step read unchanged
    assert [p for p in want if p not in got] in ([], ['line.tail.held', 'line.step.held'])
    assert got == [p for p in want if p in got]


def test_changed_line_lists_three_then_counts():
    rows = ['line.step.on', 'width.from_run', 'statistics.fallback', 'checks.partner_ev', 'escape.mode']
    text = M.changed_line('Tail, scatter held', rows)
    assert text.startswith('from Tail, scatter held · changed: ') and text.endswith('and 2 more')
    cur = P.built_in('tail-scatter')
    P.set_path(cur, 'line.step.on', False)
    assert M.changed_line('Tail, scatter held', ['line.step.on'], cur) == 'from Tail, scatter held · changed: step off'


def test_model_line_reads_the_resolved_options_and_the_words():
    assert 'no fit yet' in M.model_line(None)
    r = P.to_options(P.built_in('tail-scatter'))
    text = M.model_line(r, ['a note'])
    assert text.startswith('Model: two-models; main result: sum.')
    assert 'Each element: a Gaussian with a tail and a step' in text
    each = next(p for p in text.split('. ') if p.startswith('Each element: '))
    assert "no scatter held: the points' beam energies are not known" in each      # no beam given: no scatter, said
    assert 'Not as asked' not in text and 'the scatter:' not in text               # in the elements' part (#824)
    assert text.endswith('Fit notes: a note')
    rung0 = M.model_line(P.to_options(P.built_in('fit-lines')))
    assert 'Each element' not in rung0
    gate = mcaelements_fit.NO_SCATTER % ('no beam energy for every point', '3')
    family = mcaelements_fit.FAMILY_LINES_MISSING % 'V K'     # #832's review L1: a gate note not opening "the scatter"
    ticked = "the scatter: neither part ticked, so none is held"
    preset = "the family's lines inside the window: the per-element fit only"   # the preset's, not the elements' own
    words = [gate, ticked, family, preset]
    line = M.model_line(r._replace(elements=None, words=words))   # no elements' part (the sum alone, or before the
    assert 'scatter' not in line.split('Sum: ')[1] and 'own other lines' not in line   # elements' fit): theirs unsaid
    assert line.endswith('Not as asked: %s.' % preset)  # the rest are, as before
    with_elements = M.model_line(r._replace(words=words))
    each = next(p for p in with_elements.split('. ') if p.startswith('Each element: '))
    assert each.endswith('no scatter held: %s; neither part ticked, so none is held; %s' % (gate, family))
    assert with_elements.endswith('Not as asked: %s.' % preset)
    odd = M.model_line(r._replace(words=['the scatter:', '  ', ' the scatter: ', ' other ']))
    assert 'held:' not in odd and 'held.' in odd and odd.endswith('Not as asked: other.')   # L2: no empty words
    assert 'Target' not in text                         # from file, no family known: nothing said of Target
    p = P.built_in('tail-scatter')                      # #738 Task 5b: a pinned Target in fitcore.target's words
    fam = P.rows(tab='target')[0].allowed[0]
    P.set_path(p, 'target.family', pinned.pinned(fam))
    assert ('Target %s (asked).' % fam) in M.model_line(P.to_options(p))


def test_editing_back_returns_to_the_preset_name(qapp, recorder):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    t.set_preset(P.built_in('tail-scatter'))
    t.control('line.step.on').set_value(False)
    assert t.presetName() == 'Custom'
    assert t.presetCombo.currentText() == 'Custom'
    assert t.changedLabel.text() == 'from %s · changed: step off' % P.LABELS['tail-scatter']
    t.control('line.step.on').set_value(True)
    assert t.presetName() == P.LABELS['tail-scatter']
    assert t.presetCombo.currentText() == P.LABELS['tail-scatter'] and t.changedLabel.text() == ''
    assert recorder.exceptions == []


@pytest.mark.parametrize('pid', [p['meta']['id'] for p in P.BUILT_IN])
def test_every_built_in_round_trips_through_the_tab(qapp, recorder, pid):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    t.set_preset(P.built_in(pid))
    assert M.changed_rows(P.built_in(pid), t.preset()) == []
    assert t.presetName() == P.LABELS[pid]
    assert recorder.exceptions == []


def test_every_row_but_the_strips_has_a_control_that_takes_another_value(qapp, recorder):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    for o in P.OPTIONS:
        if o.tab == 'strip':
            continue
        c = t.control(o.path)
        v = P.example_other_value(o)
        if v is None or o.status:
            continue
        c.set_value(v)
        got = P._leaf(P.validate(t.preset())[0], o.path)
        want = P._leaf(P.validate(P.set_path(t.base(), o.path, v))[0], o.path)
        assert got == want or (o.filed and pinned.mode(got) == pinned.mode(want)), o.path
    assert recorder.exceptions == []


def test_choosing_a_preset_in_the_combo_sets_every_row_and_says_so(qapp, recorder):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    seen = []
    t.presetChanged.connect(lambda: seen.append('preset'))
    t.settingsChanged.connect(lambda: seen.append('settings'))
    i = t.presetCombo.findText(P.LABELS['gauss'])
    t.presetCombo.setCurrentIndex(i)
    t.presetCombo.activated.emit(i)
    assert seen == ['preset', 'settings']
    assert M.changed_rows(P.built_in('gauss'), t.preset()) == []
    assert recorder.exceptions == []


def test_user_presets_save_rename_and_delete(qapp, recorder, monkeypatch):
    from PyQt5.QtWidgets import QInputDialog, QMessageBox
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    stores = []
    t.userPresetsChanged.connect(stores.append)
    t.control('line.step.on').set_value(False)
    monkeypatch.setattr(QInputDialog, 'getText', staticmethod(lambda *a, **k: ('mine', True)))
    t._save()
    assert list(stores[-1]) == ['mine'] and t.presetName() == 'mine' and t.deleteButton.isEnabled()
    assert stores[-1]['mine']['line']['step']['on'] is False
    monkeypatch.setattr(QInputDialog, 'getText', staticmethod(lambda *a, **k: ('ours', True)))
    t._rename()
    assert list(stores[-1]) == ['ours'] and t.presetName() == 'ours'
    monkeypatch.setattr(QMessageBox, 'question', staticmethod(lambda *a, **k: QMessageBox.Yes))
    t._delete()
    assert stores[-1] == {} and t.presetName() == P.LABELS[M.start_id()]
    assert recorder.exceptions == []


def test_every_tab_part_and_advanced_fold_exists(qapp, recorder):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    for tab in P.TABS:
        if tab != 'strip':
            assert t.part(tab) is not None, tab
    assert t.advancedFolds() and not any(f.isExpanded() for f in t.advancedFolds())
    t.show_all_advanced(True)
    assert all(f.isExpanded() for f in t.advancedFolds()) and t.showAllAdvanced.isChecked()
    assert recorder.exceptions == []


def test_a_row_acting_on_one_fit_says_which(qapp, recorder):
    from PyQt5.QtWidgets import QLabel
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    # the recommender acts on the sum fit only; the peak shape (#739 step 2, the per-element fit's core), the width's
    # source (step 3) and the weights (step 6), the examples before, act on both fits
    c = t.control('statistics.recommend')
    lab = c.parentWidget().layout().labelForField(c)
    assert isinstance(lab, QLabel) and lab.text() == 'Method from the conditions · sum fit only'
    assert c.toolTip().startswith('Method from the conditions, sum fit only.')
    for path, label in (('sum.shape', 'Peak shape'), ('sum.width', 'Width from'), ('statistics.weights', 'Weights')):
        s = t.control(path)
        assert s.parentWidget().layout().labelForField(s).text() == label
    assert recorder.exceptions == []


def test_status_rows_are_greyed_with_their_reason(qapp, recorder):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    n = 0
    for o in P.OPTIONS:
        if o.status and o.tab != 'strip':
            c = t.control(o.path)
            assert not c.isEnabled() and o.status in c.toolTip()
            n += 1
    assert n >= 2                                     # code.fitting (#751) and window.mode (the one engine)
    assert not t.loadRatesButton.isEnabled()
    # #738 Task 5b: Target's greyed stand-in went; the row target.family (gidder's #783, the Target code) is its
    # control, lit, from file or pinned, with the family guessed shown beside it
    target = t.control('target.family')
    assert target.isEnabled() and target.mode is not None and t.targetGuess.text().startswith('guessed: ')
    assert recorder.exceptions == []


def test_the_panels_live_notes_are_the_tabs(qapp, recorder):
    """#738 Task 5b: what the Fit options panel said live is said here. A row under an unticked tick is greyed and
    says which tick; the rate blur, which no input count rates reach yet, says so and names its law; the line under
    the preset bar says what Fit lines leaves out; the per-element terms say when the sum's background is taken."""
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    t.set_preset(P.built_in('gauss'))
    held = t.control('line.step.held')
    assert not held.isEnabled() and 'greyed: tick "Step" first' in held.toolTip()
    t.control('line.step.on').set_value(True)
    assert held.isEnabled() and 'greyed' not in held.toolTip()
    sigma = t.control('corrections.sigma_tau_us')
    assert not sigma.isEnabled() and 'type a tau first' in sigma.toolTip()
    t.control('corrections.tau_us').set_value(1.2)
    assert sigma.isEnabled()
    assert t.fallbackLabel.isHidden()
    t.set_preset(P.built_in('tail-scatter-rate'))
    blur = t.control('background.scatter.rate_blur')
    assert M.WAITS in blur.toolTip() and blur.isEnabled()
    assert not t.fallbackLabel.isHidden() and 'the rate blur' in t.fallbackLabel.text()
    det = t.control('background.scatter.detector')
    assert det.isEnabled()                                   # under the rate blur, ticked
    t.control('background.scatter.rate_blur').set_value(False)
    assert not det.isEnabled() and t.fallbackLabel.isHidden()
    t.control('background.source').set_value('scale')
    assert 'Unused' in t.control('background.terms').toolTip()
    assert recorder.exceptions == []


def test_the_preset_items_say_what_each_is_and_a_choice_note_follows_its_value(qapp, recorder, monkeypatch):
    from PyQt5.QtCore import Qt
    from views import mcapresettips
    from views.fitsetup import FitSetupTab
    from views import fitsetupcontrols
    store, _ = M.save_user({}, 'mine', P.built_in('gauss'))
    store['mine']['meta']['note'] = 'my own note'
    t = FitSetupTab(store=store)
    c = t.presetCombo
    for p in M.BUILT_IN:
        pid = p['meta']['id']
        i = c.findText(P.LABELS[pid])
        assert c.itemData(i, Qt.ToolTipRole) == mcapresettips.built_in_tip(pid)
    assert c.itemData(c.findText('mine'), Qt.ToolTipRole) == 'my own note'
    assert c.itemData(len(M.BUILT_IN), Qt.AccessibleDescriptionRole) == 'separator'
    # the fit code's notes on a choice (presets.CHOICE_NOTES, gidder's #739 step 4) follow the value
    row = next(o for o in P.OPTIONS if o.kind == 'choice' and o.tab != 'strip')
    monkeypatch.setattr(P, 'CHOICE_NOTES', {(row.path, row.allowed[0]): 'a note'}, raising=False)
    ctl = fitsetupcontrols.control_for(row)
    box = ctl.editors[0]
    assert box.itemText(0) == '%s (a note)' % row.allowed[0] and box.itemData(0, Qt.ToolTipRole) == 'a note'
    assert box.itemData(0) == row.allowed[0]
    assert recorder.exceptions == []


def test_a_filed_row_shows_the_files_value_and_says_a_misfit(qapp, recorder):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    c = t.control('window.range_kev')
    t.set_file_facts(pinned.FileFacts(spectrum_kev=(1.0, 10.0), suggested={'window.range_kev': (7.8, 8.4)}))
    assert c.value() == pinned.FILE and [e.value() for e in c.editors] == [7.8, 8.4]
    assert not c.editors[0].isEnabled()
    c.set_value(pinned.pinned([11.0, 12.0]))
    assert t.presetName() == 'Custom' and c.editors[0].isEnabled()
    assert 'outside the spectra' in c.misfit.text() and not c.misfit.isHidden()
    c.set_value(pinned.FILE)
    assert c.misfit.isHidden() and t.presetName() != 'Custom'
    assert recorder.exceptions == []


def test_the_tab_and_the_strip_are_locked_while_fit_lines_runs(qapp, recorder):
    from views.fitsetup import FitSetupTab
    from views.mcadatastrip import McaDataStrip
    t, s = FitSetupTab(), McaDataStrip()
    calib = s.calibFields[0].isEnabled()                  # off while the calibration is the file's
    t.set_locked()
    s.set_locked()
    assert not t.controlsBox.isEnabled() and not t.control('line.step.on').isEnabled()
    assert t.locked() == 'fitting… (Stop to change)' and not t.lockLabel.isHidden()
    assert not s.norm.isEnabled() and not s.elementBoxes[0].isEnabled() and s.locked() == t.locked()
    t.set_locked(None)
    s.set_locked(None)
    assert t.controlsBox.isEnabled() and t.locked() is None and t.lockLabel.isHidden()
    assert s.norm.isEnabled() and s.elementBoxes[0].isEnabled() and s.calibFields[0].isEnabled() == calib
    assert s.locked() is None
    assert recorder.exceptions == []


def test_a_decimal_box_steps_by_a_tenth_of_its_values_order(qapp, recorder):
    """#738 Task 7a's review: an arrow step of the detector noise went from 0.12 to 1.12 keV (a step of 1). A number's
    step is a tenth of its default's order of magnitude; with a default of 0, by its unit or its range."""
    from views.fitsetupcontrols import control_for
    controls = {o.path: control_for(o) for o in P.OPTIONS if o.kind in ('number', 'bounds', 'integer')}
    step = {p: [e.singleStep() for e in c.editors] for p, c in controls.items()}
    assert step['sum.noise_kev'] == [pytest.approx(0.01)]
    assert step['line.pull_centre_ev'] == [pytest.approx(1.0)]
    assert step['line.pull_share'] == [pytest.approx(0.01)]
    assert step['checks.partner_ev'] == [pytest.approx(10.0)]
    assert step['corrections.tau_us'] == [pytest.approx(0.1)]       # 0 by default: a hundredth of its range, 0 to 10
    assert step['sum.fixed_fwhm_kev'] == [pytest.approx(0.01)]      # 0 by default, unbounded: 10 eV
    assert step['line.fwhm_bounds_kev'] == [pytest.approx(0.01)] * 2
    assert step['window.range_kev'] == [pytest.approx(0.01)] * 2
    ints = [x for o in P.OPTIONS if o.kind == 'integer' for x in step[o.path]]
    assert ints and set(ints) == {1}
    assert recorder.exceptions == []


@pytest.mark.parametrize('case', ['no beams', 'no edge known', 'above the edge', 'no edge in the window',
                                  "the family's lines missing"])
def test_every_note_of_the_gate_is_said_as_the_elements_own(case, monkeypatch):
    """Fit setup's model line takes the gate's notes (mcaelements_fit.line_model) as the elements' own words by their
    templates (mcaelements_fit.GATE_NOTES; #832's follow-up): every note the gate gives on the held scatter is one, so
    that a new note left out of GATE_NOTES fails here. Target's checks are the window's, said under "Not as asked"."""
    from lss_core import exafs
    zn = 8.6389                                          # keV: Zn Ka1
    args = {'no beams': (None, zn, None),
            'no edge known': ([9.0, 9.5, 10.0], None, None),
            'above the edge': ([10.0, 10.1, 10.2], zn, None),
            'no edge in the window': ([5.0, 5.1, 5.2], zn, (8.3, 9.2)),
            "the family's lines missing": (list(np.linspace(4.3, 4.9, 10)), 3.9, (3.6, 4.2))}[case]
    if case == "the family's lines missing":             # an edge with no rows in the line table (made up)
        table = dict(exafs.edge_table(), **{'Xx L': (4.5, 3.9)})
        monkeypatch.setattr(exafs, 'edge_table', lambda: table)
    notes = mcaelements_fit.line_model('tail', 'model', *args)[5]
    assert notes, case
    assert all(M.elements_word(n) for n in notes), notes
    assert not M.elements_word('Target Zn K: its main line is outside the window')
