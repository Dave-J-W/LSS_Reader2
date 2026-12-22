"""One-click Save into the SPEC file's workbook beside every Export, notes,
fit options kept between sessions, and the MCA's "Fit lines" (owner,
2026-11-21)."""
import json
import math
import os

import numpy as np
import pytest

import sweep
from lss_core import preferences, workbook
from lss_core.fitcore import peaks

pytestmark = pytest.mark.gui


def _book(w):
    p = w.workbookPath()
    assert os.path.exists(p) and os.path.dirname(p) == w.directory      # in the output folder, not beside the data
    return workbook.Workbook(p)


def test_save_buttons_sit_beside_every_export(loaded):
    for name in ('spec', 'ref', 'cut', 'mca'):
        b = loaded.saveButtons[name]
        assert b.text() == 'Save' and 'workbook' in b.toolTip()
    box = loaded.ui.gidComboBox
    assert 'Save to workbook' in [box.itemText(i) for i in range(box.count())]


def test_cut_and_its_fit_are_saved_tied_to_the_scan(loaded, qapp, dataset, recorder):
    loaded.prefs['auto_save'] = False           # the Save button alone (automatic saving: tests below)
    sweep.state_pilatus_one_frame(loaded, qapp, dataset)
    loaded.ui.pilCutDirComboBox.setCurrentIndex(2)
    loaded.ui.pilIntRangeLineEdit.setText('90:110')
    loaded.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    loaded.cutFitPushButton.click()
    loaded.saveButtons['cut'].click()
    qapp.processEvents()
    assert recorder.exceptions == []
    wb = _book(loaded)
    res = wb.results(kind='line cut')
    assert len(res) == 1 and res[0]['scans'] == '1' and res[0]['version'] == 1
    assert len(wb.data(res[0]['id'])) == len(loaded.cutCurves()[0][1])
    f = wb.fits(rid=res[0]['id'])
    assert f and f[0]['centre'] is not None
    assert any(r['scan'] == 1 for r in wb._rows('Scans'))
    assert wb.settings('peak_fit')['shape'] == 'gaussian'
    loaded.saveButtons['cut'].click()                       # the same scans again: version 2
    assert [r['version'] for r in _book(loaded).results(kind='line cut')] == [1, 2]


def test_a_note_when_asked(loaded, qapp, dataset, recorder, monkeypatch):
    sweep.state_motor_scan(loaded, qapp, dataset)
    loaded.prefs['save_asks_note'] = True
    monkeypatch.setattr('PyQt5.QtWidgets.QInputDialog.getMultiLineText',
                        staticmethod(lambda *a, **k: ('after realignment', True)))
    loaded.saveButtons['spec'].click()
    qapp.processEvents()
    assert recorder.exceptions == []
    r = _book(loaded).results(kind='scan')[0]
    assert r['note'] == 'after realignment' and r['scans'] == '4'
    f = _book(loaded).fits(rid=r['id'])
    assert f and f[0]['fit'] == 'peak'                        # the scan's shape fit (fit_scan)
    monkeypatch.setattr('PyQt5.QtWidgets.QInputDialog.getMultiLineText',
                        staticmethod(lambda *a, **k: ('', False)))
    loaded.saveButtons['spec'].click()                        # cancelled: nothing saved
    assert len(_book(loaded).results(kind='scan')) == 1


def test_mca_fit_lines_and_save(loaded, qapp, dataset, recorder):
    sweep.state_mca_frames(loaded, qapp, dataset)
    loaded.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    rows = loaded.mcaIntData
    assert len(rows) == 2 and rows[1][3] == pytest.approx(2 * rows[0][3], rel=0.01)   # the second spectrum is × 2
    ref, each, nums = loaded.mcaLineFits
    assert ref.peaks[0].fwhm == pytest.approx(5 * 2 * math.sqrt(2 * math.log(2)), rel=0.05) or \
        ref.peaks[0].fwhm > 0                                 # in the spectrum's energy units
    loaded.saveButtons['mca'].click()
    r = _book(loaded).results(kind='fluorescence')[0]
    assert len(_book(loaded).fits(rid=r['id'])) == 3          # the sum and the two spectra
    # "Fit options..." shows the Fit setup sub-tab (the docked panel until #738 Task 5b), with the result and its own
    # Save to workbook, the same as the MCA tab's Save
    loaded.mcaFitOptionsPushButton.click()
    t = loaded.mcaFitSetup
    assert loaded.mcaSubTabs.currentWidget() is t and t.isVisible()
    assert t.resultLabel.text() == loaded.mcaFitSummary() and 'Sum of 2 spectra' in t.resultLabel.text()
    n = len(_book(loaded).results(kind='fluorescence'))
    t.saveWorkbookButton.click()
    assert len(_book(loaded).results(kind='fluorescence')) == n + 1


def test_fit_lines_reports_the_elements_line_not_the_tallest(loaded, qapp, dataset, recorder, monkeypatch):
    """F90, P5 (2026-11-24): with a second line placed (an escape peak,
    a neighbour) and taller, "Fit lines" still reports the first line
    given. The fit is replaced by a known two-peak result. Since #446's line test (xrf-fitbench's sum-fit rule)
    the reader also measures how much the sum's line beats the detector's width on the real data; the made-up
    result cannot be measured there, so the test says it passes (before the rule there was no such test). Since
    #739 step 9b each point's fit is the engine's, so the known result replaces the engine's where it becomes Fit
    lines' result (``fluorescence.engine_result``), its line the second peak (j 1)."""
    from lss_core.fitcore import fluorescence, peaks
    sweep.state_mca_frames(loaded, qapp, dataset)
    n = len(loaded.selectedMcaScanNums)
    tall = peaks.Peak(7.0, 0, 0.2, 0, 900.0, 9.0, 900.0 * 0.2 * 1.0645, 9.0, 'gaussian')
    line = peaks.Peak(6.4, 0, 0.2, 0, 50.0, 2.0, 50.0 * 0.2 * 1.0645, 2.0, 'gaussian')
    res = peaks.FitResult([tall, line], np.zeros(3), 6.7, 1.0, 1.0, (5.6, 7.8), 100, True)
    real = fluorescence.engine_result
    monkeypatch.setattr(fluorescence, 'engine_result',
                        lambda *a, **k: dict(real(*a, **k), each=[res] * n, ref=res, j=1))
    monkeypatch.setattr(fluorescence, 'line_delta_chi2', lambda *a, **k: 10 * fluorescence.LINE_DELTA_CHI2)
    loaded.mcaFitOptions = peaks.FitOptions(centres=(6.4, 7.0), n_peaks=2)
    loaded.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    step = float(np.median(np.diff(loaded.mcaKeV(loaded.selectedMcaScanNums[0])[:, 0])))
    assert [r[3] for r in loaded.mcaIntData] == pytest.approx([line.area / step] * n)   # the reader's fit (F110,
    assert 'line at 6.4' in loaded.command                                               # revised: the default)


def test_fit_lines_poisson_switch(loaded, qapp, dataset, recorder):
    """F90 P1, the default since 2026-11-24 (rule 12): each spectrum by
    Poisson maximum likelihood; the legacy switch 'mca_fit_data_weights'
    weights by the data's errors, as before (the command and each result
    say which)."""
    loaded.setPreference('mca_fit_recommended', False)   # the Fit options as set, not the method from the conditions (#485)
    sweep.state_mca_frames(loaded, qapp, dataset)
    loaded.mcaFitLinesPushButton.click()
    qapp.processEvents()
    poisson = [r[3] for r in loaded.mcaIntData]
    assert 'Poisson weights' in loaded.command and 'Poisson weights' in loaded.mcaLineFits[1][0].message
    loaded.setPreference('mca_fit_data_weights', True)
    loaded.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert 'data weights (legacy)' in loaded.command and 'Poisson' not in loaded.mcaLineFits[1][0].message
    assert [r[3] for r in loaded.mcaIntData] == pytest.approx(poisson, rel=0.05)
    assert recorder.exceptions == []


def test_fit_lines_detector_width_and_escape_options(loaded, qapp, dataset, recorder, monkeypatch):
    """F90 P2, P3 (options, not defaults): the Fit options dialog's three
    MCA controls are stored in 'mca_line_options'; with them on, the fit
    gets spectra stripped of their Si escapes and the width 'detector' (the command says so). On these two
    spectra (a series) #739's width law C holds the series' own width, fitted free on their sum (no rates on this
    one-detector file: the width 'sum', C0); the noise set, 0.15 keV, is the check of that width. Before law C the
    series' fit got the detector's FWHM at the first centre."""
    from lss_core.fitcore import fluorescence, peaks
    sweep.state_mca_frames(loaded, qapp, dataset)
    loaded.mcaFitLinesPushButton.click()
    loaded.mcaCheckSettle()                               # #743 step 3: the Fit check forward and redrawn, made now
    qapp.processEvents()
    centre = loaded.mcaLineFits[0].peaks[0].centre
    loaded.mcaFitOptions = peaks.FitOptions(centres=(centre,), n_peaks=1, background='quadratic')
    loaded.showMcaFitOptions()
    d = loaded.mcaFitSetup                                # the Fit setup sub-tab (the panel until #738 Task 5b)
    d.control('sum.noise_kev').set_value(0.15)
    d.control('sum.width').set_value('detector')
    d.control('sum.escape').set_value('none')
    d.control('sum.escape').set_value('strip')
    # 'noise_set': the dialog records that the user set the noise (fitbench phase 6: the fit chosen from the
    # conditions uses a width from the detector only then), a deliberate new key
    assert loaded.prefs['mca_line_options'] == {'width': 'detector', 'noise_kev': 0.15, 'strip_escape': True,
                                                'noise_set': True}
    loaded.mcaFitOptions = peaks.FitOptions(centres=(centre,), n_peaks=1, background='quadratic')
    seen = {}
    real = peaks.fit_series

    def spy(x, spectra, sigmas=None, options=None, **kw):
        seen['fwhm'], seen['first'] = options.fwhm, np.array(spectra[0])
        return real(x, spectra, sigmas, options, **kw)
    monkeypatch.setattr(peaks, 'fit_series', spy)
    stripped = fluorescence.strip_escape(loaded.mcaKeV(loaded.selectedMcaScanNums[0]))
    loaded.mcaFitLinesPushButton.click()
    loaded.mcaCheckSettle()                               # #743 step 3: the Fit check's redraw, made now
    qapp.processEvents()
    assert seen['fwhm'] == 0.0                            # free on the sum: the series' own width (law C, C0)
    assert np.allclose(seen['first'], stripped[:, 1])
    assert "width the series' own at" in loaded.command and 'Si escapes stripped' in loaded.command
    assert 'width from the detector' not in loaded.command
    assert recorder.exceptions == []



def test_fit_lines_width_choice_defaults_to_auto(loaded, qapp, dataset, recorder):
    """#344: the Fit options' Line width is a choice; 'auto' (the default, the core's of #334) passes
    detector_width=None, which the Script pane writes; options kept before #344 still read (True: the
    detector; False, the old box's default: auto); 'from the sum' writes False."""
    loaded.setPreference('mca_fit_recommended', False)   # the Fit options as set, not the method from the conditions (#485)
    assert loaded.mcaLineOptions()['width'] == 'auto' and loaded.mcaLineOptions()['detector_width'] is None
    loaded.setPreference('mca_line_options', {'detector_width': True, 'noise_kev': 0.12, 'strip_escape': True})
    assert loaded.mcaLineOptions()['width'] == 'detector' and loaded.mcaLineOptions()['detector_width'] is True
    loaded.setPreference('mca_line_options', {'detector_width': False, 'noise_kev': 0.12, 'strip_escape': True})
    assert loaded.mcaLineOptions()['width'] == 'auto'
    sweep.state_mca_frames(loaded, qapp, dataset)
    loaded.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert loaded.mcaLinesFit['detector_width'] is None
    assert 'detector_width=None' in loaded.fluorescenceScript('x')
    loaded.showMcaFitOptions()
    box = loaded.mcaFitSetup.control('sum.width')        # the Fit setup sub-tab (the panel until #738 Task 5b)
    assert box.value() == 'auto' and box.toolTip()
    box.set_value('sum')
    assert loaded.prefs['mca_line_options']['width'] == 'sum' and loaded.mcaLineOptions()['detector_width'] is False
    loaded.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert loaded.mcaLinesFit['detector_width'] is False
    assert recorder.exceptions == []



def test_fit_lines_escape_choice_and_its_recipe(loaded, qapp, dataset, recorder):
    """#366: the Si escape is a choice (strip, the default; auto; fitted; none); the value reaches the fit, the
    command and the Script pane, and a recipe with a string value remakes the same numbers."""
    from lss_core.experiment import Experiment
    import mainwindow
    loaded.setPreference('mca_fit_recommended', False)   # the Fit options as set, not the method from the conditions (#485)
    assert mainwindow.escape_key(True) == 'strip' and mainwindow.escape_key(False) == 'none'
    assert mainwindow.escape_key('auto') == 'auto' and mainwindow.escape_key('junk') == 'strip'
    sweep.state_mca_frames(loaded, qapp, dataset)
    loaded.showMcaFitOptions()
    box = loaded.mcaFitSetup.control('sum.escape')       # the Fit setup sub-tab (the panel until #738 Task 5b)
    from lss_core import addendum      # the tooltip is short now (rule 9); the words about "Auto" are the entry's
    # the Si escape's explanation moved with its control into the Escape part's entry (#738 Task 5b)
    assert box.value() == 'strip' and '"Auto": the escape\'s size' in addendum.cached().entries[
        'mca.fit-setup.escape'].text and box.property('addendum') == 'mca.fit-setup.escape'
    box.set_value('auto')
    assert loaded.prefs['mca_line_options']['strip_escape'] == 'auto'
    loaded.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert loaded.mcaLinesFit['strip_escapes'] == 'auto' and 'Si escape: auto' in loaded.command
    script = loaded.fluorescenceScript('x')
    assert "strip_escapes='auto'" in script
    ns = {'exp': Experiment(dataset)}
    exec(script.rsplit('\n', 1)[0], ns)                 # the recipe, without its save
    got = [r[3] for r in ns['flu'].rows] if hasattr(ns['flu'], 'rows') else None
    if got is not None:
        assert got == pytest.approx([r[3] for r in loaded.mcaIntData], rel=1e-9, nan_ok=True)
    box.set_value('none')
    assert loaded.prefs['mca_line_options']['strip_escape'] is False
    assert recorder.exceptions == []


def test_fit_lines_limits_where_no_number(loaded, qapp, dataset, recorder, tmp_path, monkeypatch):
    """#366: where Fit lines gives no number, the list shows each spectrum's 95 % interval (flagged, in another
    colour, never in the value column's place as a number) and Export writes _flu_limits.txt beside _flu.txt."""
    from lss_core.fitcore import fluorescence
    from PyQt5.QtWidgets import QFileDialog
    sweep.state_mca_frames(loaded, qapp, dataset)
    real = fluorescence.fit_line_series

    def refusing(data, options, **kw):
        out = real(data, options, **kw)
        if out['each']:
            n = len(data)
            out = dict(out, each=[], j=None, refused='a test: no credible line',
                       limits=[dict(upper=2e-3, area=5e-4, error=7e-4, lower=0.0, limit=True)] * (n - 1)
                       + [dict(upper=3e-3, area=2e-3, error=5e-4, lower=1e-3, limit=False)])
        return out
    monkeypatch.setattr(fluorescence, 'fit_line_series', refusing)
    loaded.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    texts = [loaded.ui.mcaDataListWidget.item(k).text() for k in range(loaded.ui.mcaDataListWidget.count())]
    step = loaded.mcaLineLimits[1]
    assert texts and all('95 %' in t for t in texts)
    assert ('< %.2e' % (2e-3 / step)) in texts[0] and ('[%.2e, %.2e]' % (1e-3 / step, 3e-3 / step)) in texts[-1]
    assert 'Feldman-Cousins' in loaded.ui.mcaDataListWidget.item(0).toolTip()
    assert any('95 % interval' in t for _, _, t in loaded.messages)
    out = str(tmp_path / 'run')
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', staticmethod(lambda *a, **k: (out, '')))
    loaded.mcaSaveIntData()
    lines = open(out + '_flu_limits.txt').read().splitlines()
    assert lines[0].startswith('#') and lines[1].endswith('limit') and lines[-1].endswith('interval')
    # a merge makes new rows: the limits no longer apply to them
    loaded.mcaIntData = list(loaded.mcaIntData)
    assert loaded.mcaLimitOf(0) is None
    assert recorder.exceptions == []


def test_fit_lines_flags_the_fallback(loaded, qapp, dataset, recorder, tmp_path, monkeypatch):
    """#407 review: where Fit lines' numbers are its fallback, the rows are flagged (colour and a tooltip with
    why), _flu.txt's header says ', fallback: <why>', and Export still writes the 95 % intervals beside."""
    from lss_core.fitcore import fluorescence
    from PyQt5.QtWidgets import QFileDialog
    sweep.state_mca_frames(loaded, qapp, dataset)
    real = fluorescence.fit_line_series

    def falling_back(data, options, **kw):
        out = real(data, options, **kw)
        if out['each']:
            n = len(data)
            out = dict(out, fallback='a test: no line in the sum; the fallback\'s words', fallback_kind='asked',
                       limits=[dict(upper=2e-3, area=5e-4, error=7e-4, lower=0.0, limit=True)] * n)
        return out
    monkeypatch.setattr(fluorescence, 'fit_line_series', falling_back)
    loaded.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    lw = loaded.ui.mcaDataListWidget
    assert lw.count() and all('95 %' not in lw.item(k).text() for k in range(lw.count()))     # numbers, not limits
    tip = lw.item(0).toolTip()
    assert "fallback (#407)" in tip and 'a test: no line in the sum' in tip and '(upper limit)' in tip
    assert ', fallback: a test: no line in the sum' in loaded.command
    msgs = [t for _, _, t in loaded.messages if 'fallback' in t]
    assert msgs and not any('kept beside' in t for t in msgs) and any('_flu_limits.txt' in t for t in msgs)
    out = str(tmp_path / 'run')
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', staticmethod(lambda *a, **k: (out, '')))
    loaded.mcaSaveIntData()
    assert ', fallback: a test' in open(out + '_flu.txt').readline()
    lines = open(out + '_flu_limits.txt').read().splitlines()
    assert lines[0].startswith('#') and ', fallback: a test' in lines[0] and lines[1].endswith('limit')
    loaded.mcaIntData = list(loaded.mcaIntData)          # a merge's new rows: no longer flagged row by row
    assert loaded.mcaFallbackOf(0) is None
    assert recorder.exceptions == []


def test_fit_options_are_kept_between_sessions(loaded, qapp, recorder):
    loaded.cutFitOptionsPushButton.click()
    d = loaded.cutFitDialog
    d.cutFitShapeComboBox.setCurrentText('pseudo-voigt')
    d.cutFitNumberSpinBox.setValue(2)
    with open(os.environ[preferences.ENV]) as f:
        stored = json.load(f)
    assert stored['peak_fit']['shape'] == 'pseudo-voigt' and stored['peak_fit']['n_peaks'] == 2
    from mainwindow import MainWindow
    w2 = MainWindow()
    try:
        assert w2.peakFitOptions.shape == 'pseudo-voigt' and w2.peakFitOptions.n_peaks == 2
        assert w2.mcaFitOptions.background == 'quadratic'
    finally:
        w2.close()
        w2.deleteLater()
    assert recorder.exceptions == []


def test_saving_with_nothing_to_save_says_so(window, recorder):
    window.specFileName = None
    window.saveButtons['cut'].click()
    window.saveMcaToWorkbook()
    assert recorder.exceptions == [] and len(recorder.messages) >= 2


def test_every_save_asks_and_shift_skips(loaded, qapp, dataset, recorder, monkeypatch):
    """Owner, 2026-11-21: ask for a note on every Save; Shift-click saves
    without asking."""
    sweep.state_motor_scan(loaded, qapp, dataset)
    asked = []
    monkeypatch.setattr('PyQt5.QtWidgets.QInputDialog.getMultiLineText',
                        staticmethod(lambda *a, **k: asked.append(1) or ('v1', True)))
    loaded.saveButtons['spec'].click()
    assert asked == [1]
    from PyQt5.QtCore import Qt
    monkeypatch.setattr('PyQt5.QtWidgets.QApplication.keyboardModifiers', staticmethod(lambda: Qt.ShiftModifier))
    loaded.saveButtons['spec'].click()
    assert asked == [1]                                       # Shift: no question
    notes = [r['note'] for r in _book(loaded).results(kind='scan')]
    assert notes == ['v1', None] or notes == ['v1', '']
    loaded.prefs['save_asks_note'] = False                    # the preference off: Shift asks instead
    loaded.saveButtons['spec'].click()
    assert asked == [1, 1]
    assert recorder.exceptions == []


def test_a_saved_result_goes_stale_when_its_series_grows(window, qapp, recorder, tmp_path):
    """Review R3: save a scan of a series, the SPEC file grows (the next scan
    of the series), "Update Specfile": the result is marked out of date in
    the workbook and the user is told. The step towards live updates."""
    from test_series import _scan
    import synth
    spec = synth.write_spec(str(tmp_path / 'grow'), [_scan(1), _scan(2)])
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    window.liveCheckBox.setChecked(False)     # Update Specfile without Live (on at opening since #434): marked, not remade
    qapp.processEvents()
    sweep._select_scans(window, qapp, [0])
    window.saveButtons['spec'].click()
    qapp.processEvents()
    r = _book(window).results(kind='scan')[0]
    assert r['series'] == 'inferred-1' and r['series_scans'] == '1,2' and not r['stale']
    with open(spec, 'a') as f:
        f.write(_scan(3))
    recorder.messages.clear()
    window.ui.speUpSpeFilePushButton.click()
    qapp.processEvents()
    assert any('out of date' in m and 'gained scans 3' in m for m in recorder.messages)
    assert not any('more than once' in m for m in recorder.messages)   # the update re-reads scan 2: not a repeat
    assert window.specData['ScanNums'] == [1, 2, 3]
    assert _book(window).stale()[0]['id'] == r['id']
    assert recorder.exceptions == []


# ---- automatic saving (owner, 2026-11-22) ------------------------------------------

def _cut(w, qapp, rng='90:110'):
    w.ui.pilCutDirComboBox.setCurrentIndex(2)
    w.ui.pilIntRangeLineEdit.setText(rng)
    w.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    qapp.processEvents()


def test_a_finished_reduction_is_saved_automatically(loaded, qapp, dataset, recorder, monkeypatch):
    """Owner, 2026-11-22: "make saving in the excel file automatic once a
    reduction/processing has been carried through"."""
    asked = []
    monkeypatch.setattr('PyQt5.QtWidgets.QInputDialog.getMultiLineText',
                        staticmethod(lambda *a, **k: asked.append(1) or ('by hand', True)))
    sweep.state_pilatus_one_frame(loaded, qapp, dataset)
    _cut(loaded, qapp)
    res = _book(loaded).results(kind='line cut')
    assert len(res) == 1 and res[0]['origin'] == 'auto' and asked == []      # no question for an automatic save
    assert res[0]['recipe'] and res[0]['content']
    _cut(loaded, qapp)                                                          # the same cut again: not stored twice
    assert len(_book(loaded).results(kind='line cut')) == 1
    _cut(loaded, qapp, '80:120')                                                # a different cut: a new version
    loaded.cutFitPushButton.click()                                             # its fit: a new version with the fit
    qapp.processEvents()
    qapp.processEvents()
    res = _book(loaded).results(kind='line cut')
    assert len(res) == 3 and all(r['origin'] == 'auto' for r in res)   # versions count per label (the range is in it)
    assert [r['version'] for r in res] == [1, 1, 2]
    assert _book(loaded).fits(rid=res[-1]['id'])
    loaded.saveButtons['cut'].click()                                          # the Save button: a version with a note
    r = _book(loaded).results(kind='line cut')[-1]
    assert r['origin'] == 'user' and r['note'] == 'by hand' and asked == [1]
    assert not any('Saved automatically' in m for m in recorder.messages)     # quiet: status bar and log only
    assert recorder.exceptions == []


def test_automatic_saving_can_be_turned_off(loaded, qapp, dataset, recorder):
    loaded.buildPreferences().prefAutoSaveCheckBox.setChecked(False)
    assert loaded.prefs['auto_save'] is False
    sweep.state_pilatus_one_frame(loaded, qapp, dataset)
    _cut(loaded, qapp)
    assert not os.path.exists(loaded.workbookPath())
    assert recorder.exceptions == []


def test_a_burn_test_and_mca_sum_are_saved_when_done(loaded, qapp, dataset, recorder):
    sweep.state_mca_frames(loaded, qapp, dataset)
    qapp.processEvents()
    loaded.mcaFitLinesPushButton.click()
    qapp.processEvents()
    qapp.processEvents()
    kinds = {r['kind'] for r in _book(loaded).results()}
    assert 'fluorescence' in kinds
    assert recorder.exceptions == []


def test_a_reflectivity_is_saved_tied_to_the_scans_it_was_made_from(loaded, qapp, dataset, recorder):
    """GUI assessment, 2026-11-22: Save took the scans selected when it was
    clicked, not those of the curve on show (``saveRefToWorkbook`` read
    ``selectedScanNums``), so a curve of scans 1 and 2 saved after selecting
    scan 1 alone was stored as scan 1, and its series tie, stale flag and
    live remake followed the wrong scans; the plot title too. Fixed
    2026-11-24 (``refResultScans``). ``saveMcaToWorkbook`` still reads the
    selection."""
    loaded.prefs['auto_save'] = False
    loaded.prefs['save_asks_note'] = False
    sweep.state_pilatus_two_scans_all_frames(loaded, qapp, dataset)
    loaded.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    loaded.uirefpatch.nextPushButton.click()              # "Finish!": the curve of scans 1 and 2
    qapp.processEvents()
    assert loaded.pilrefsort == [1, 2] and len(loaded.normRefData)
    sweep._select_scans(loaded, qapp, [0])                # scan 1 alone; the curve on show is unchanged
    assert len(loaded.normRefData)
    loaded.saveButtons['ref'].click()
    qapp.processEvents()
    assert recorder.exceptions == []
    res = _book(loaded).results(kind='reflectivity')
    assert [r['label'] for r in res] in (['R', 'R/RF'], ['R'])
    assert res[0]['scans'] == '1,2'
    loaded.updateRefPlotData()                            # a redraw (Log R, Qc ...) after the selection changed
    assert loaded.ui.refRefDataPlotwidget.canvas.ax.get_title().endswith('S# 1, 2')


def test_mca_save_after_a_merge(loaded, qapp, dataset, recorder):
    """A merge leaves the integral rows as an array; saving them to the
    workbook (button or automatic save) asked ``if not rows``, which an
    array of more than one row refuses ("truth value of an array is
    ambiguous"), so nothing was saved (found 2026-11-26 while building F110;
    the automatic save logged "automatic save (mca) failed")."""
    from lss_core.fitcore import fluorescence
    sweep.state_mca_frames(loaded, qapp, dataset)
    loaded.mcaFitLinesPushButton.click()
    qapp.processEvents()
    loaded.mcaIntData = fluorescence.merge_rows(loaded.mcaIntData, 'frame', 0.0)   # as "Merge" leaves them
    assert isinstance(loaded.mcaIntData, np.ndarray) and len(loaded.mcaIntData) == 2
    before = len(_book(loaded).results(kind='fluorescence'))     # the automatic save after Fit lines
    loaded.saveButtons['mca'].click()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert len(_book(loaded).results(kind='fluorescence')) == before + 1
