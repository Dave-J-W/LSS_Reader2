"""The Fit options' energies are in the MCA tab's units, eV, as its Range field is (the owner, 2026-12-08: a saved
centre of 8070, typed as eV, was used as 8070 keV, so Fit lines found no line on any spectrum and only XeRay's results
showed; "Fix it completely"). The tab has worked in eV since 2026-12-01; the fit works in keV. So the dialog shows and
reads eV, the options are kept in keV and saved with ``x_units`` 'keV', and options saved without it whose energies
can only be eV are read as eV, and the reader says so. Since #738 Task 5b the options are the Fit setup sub-tab's rows,
whose labels say keV, and they show and read keV (a deliberate change; the Range field stays in the tab's eV).
Synthetic XFNTR spectra: a line at 6.40 keV."""
import numpy as np
import pytest

import sweep
import synth
from lss_core import workbook as wbmod
from lss_core.fitcore import peaks

pytestmark = pytest.mark.gui

WINDOW = '5600:7200'


@pytest.fixture
def xf(window, qapp, tmp_path):
    spec, truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    window.prefs['auto_save'] = False
    window.ui.PlotWidget.setCurrentWidget(window.ui.mcaTab)
    sweep._select_scans(window, qapp, None)
    sweep._select_images(window, qapp, None)
    window.ui.mcaRanLineEdit.setText(WINDOW)
    window.ownerSpec = spec
    return window


def _type(edit, text):
    edit.setText(text)
    edit.editingFinished.emit()


def _fit(w, qapp):
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    return np.array(w.mcaIntData, float) if len(w.mcaIntData) else np.zeros((0, 7))


def test_the_tab_pins_kev_and_the_fit_gets_it(xf, qapp, recorder):
    """The Fit options panel showed and read the tab's eV ("This fit"'s range and centres, the fixed FWHM). Since #738
    Task 5b they are the Fit setup sub-tab's rows, in keV as their labels say (a deliberate change: the owner's spec
    builds every row from the presets' table, whose energies are keV): the range and the centres pinned there reach
    the FitOptions, which are kept and saved in keV as before."""
    from lss_core.fitcore import pinned
    w = xf
    w.showMcaFitOptions()
    t = w.mcaFitSetup
    t.control('peaks.centres_kev').set_value(pinned.pinned('6.4'))
    t.control('window.range_kev').set_value(pinned.pinned([5.6, 7.2]))
    t.control('sum.fixed_fwhm_kev').set_value(0.0)
    assert w.mcaFitOptions.centres == pytest.approx((6.4,)) and w.mcaFitOptions.x_range == pytest.approx((5.6, 7.2))
    saved = w.prefs['mca_fit']
    assert saved['x_units'] == 'keV' and saved['centres'] == pytest.approx([6.4])
    for path in ('peaks.centres_kev', 'window.range_kev'):
        c = t.control(path)
        assert 'keV' in c.parentWidget().layout().labelForField(c).text()
    rows = _fit(w, qapp)
    assert len(rows) and np.all(np.isfinite(rows[:, 3]))         # the reader's fit on every spectrum
    assert 'line at 6.4' in w.command
    # back to "from file": the window's own again, the Range field and the line found by the fit
    t.control('window.range_kev').set_value(pinned.FILE)
    t.control('peaks.centres_kev').set_value(pinned.FILE)
    assert w.mcaFitOptions.x_range is None and w.mcaFitOptions.centres == ()
    assert recorder.exceptions == []


def test_the_tab_shows_the_options_in_kev_and_keeps_them(xf, qapp, recorder):
    """The options as the fit holds them (keV) show on "from file" as the window uses them, also when they change
    after the sub-tab was built, and a change elsewhere in the sub-tab keeps them exactly."""
    from lss_core.fitcore import pinned
    w = xf
    w.showMcaFitOptions()
    t = w.mcaFitSetup
    w.mcaFitOptions = peaks.FitOptions(centres=(6.40123,), x_range=(5.6, 7.2), n_peaks=1, background='quadratic')
    w.showMcaFitOptions()
    cen, rng = t.control('peaks.centres_kev'), t.control('window.range_kev')
    assert cen.value() == pinned.FILE and cen.editors[0].text() == '6.40123'
    assert rng.value() == pinned.FILE and [e.value() for e in rng.editors] == pytest.approx([5.6, 7.2])
    t.control('sum.terms').set_value(['constant', 'slope'])
    assert w.mcaFitOptions.background == 'linear' and w.mcaFitOptions.centres == (6.40123,)
    assert w.mcaFitOptions.x_range == (5.6, 7.2)
    w.mcaFitOptions = peaks.FitOptions(n_peaks=1, background='quadratic')      # no range: the Range field's, keV
    w.showMcaFitOptions()
    assert [e.value() for e in rng.editors] == pytest.approx([5.6, 7.2]) and cen.editors[0].text() == ''
    assert recorder.exceptions == []


def test_options_saved_before_in_ev_are_read_as_ev(window):
    """Saved without x_units (before 2026-12-08), an energy no line can have in keV is the tab's eV: a centre or a
    range bound at or above 100, a fixed FWHM at or above 2, a window half width at or above 5. keV values stay."""
    default = peaks.FitOptions(background='quadratic', n_peaks=1)
    o, note = window.mcaFitOptionsFromSaved({'centres': [8070.0], 'fix_centres': True, 'x_range': [5000, 5500],
                                             'fwhm': 150.0, 'window': 400.0}, default)
    assert o.centres == pytest.approx((8.07,)) and o.x_range == pytest.approx((5.0, 5.5))
    assert o.fwhm == pytest.approx(0.15) and o.window == pytest.approx(0.4) and o.fix_centres
    assert 'eV' in note and '8070' in note
    o, note = window.mcaFitOptionsFromSaved({'centres': [6.4], 'x_range': [5.6, 7.2], 'fwhm': 0.15}, default)
    assert o.centres == (6.4,) and o.x_range == (5.6, 7.2) and o.fwhm == 0.15 and note == ''
    o, note = window.mcaFitOptionsFromSaved({'centres': [8070.0], 'x_units': 'keV'}, default)    # marked: as it is
    assert o.centres == (8070.0,) and note == ''


def test_a_workbook_centre_saved_in_ev_is_restored_as_ev(xf, qapp, recorder):
    """The owner's case: a workbook saved a centre typed as 8070 (eV) and fixed it. Reopened, it is 8.07 keV, the
    message says it in eV, and with the line in the Range the fit gives every spectrum a number."""
    w = xf
    saved = dict(peaks.options_to_dict(peaks.FitOptions(background='linear', n_peaks=1, centres=(6400.0,),
                                                        fix_centres=True)))
    import os
    spec = w.ownerSpec                      # reopened, the window looks beside the SPEC file (synthetic, in tmp_path)
    wb = wbmod.Workbook(wbmod.path_for(spec, os.path.dirname(spec)))
    wb.set_settings('mca_fit', saved)
    wb.save()
    recorder.messages.clear()
    w.openSpecFile(fname=w.ownerSpec)
    qapp.processEvents()
    assert w.mcaFitOptions.centres == pytest.approx((6.4,)) and w.mcaFitOptions.fix_centres
    said = [m for m in recorder.messages if m.startswith('Settings restored')]
    assert len(said) == 1 and 'centres [] -> [6400 eV]' in said[0], said
    assert any('read as eV' in m for m in recorder.messages)
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(WINDOW)
    rows = _fit(w, qapp)
    assert len(rows) and np.all(np.isfinite(rows[:, 3]))
    assert recorder.exceptions == []


def test_a_line_named_outside_the_range_is_left_out_and_said(xf, qapp, recorder):
    """A centre for another line (the owner's case: Cu Ka restored on a scan of another element) made the fit refuse
    every spectrum. That fit leaves it out, finds the line in the range, says so, and the options keep it."""
    w = xf
    w.mcaFitOptions = peaks.FitOptions(centres=(8.07,), fix_centres=True, n_peaks=1, background='quadratic')
    recorder.messages.clear()
    rows = _fit(w, qapp)
    assert len(rows) and np.all(np.isfinite(rows[:, 3]))          # the reader's fit on every spectrum
    assert 'line at 6.4' in w.command
    hint = [m for m in recorder.messages if 'outside the Range' in m]
    assert hint and '8070 eV' in hint[0] and '5600:7200 eV' in hint[0] and 'leaves it out' in hint[0], recorder.messages
    assert w.mcaFitOptions.centres == (8.07,)                     # the options as set
    assert recorder.exceptions == []


def test_a_line_named_inside_the_range_is_still_used(xf, qapp, recorder):
    w = xf
    w.mcaFitOptions = peaks.FitOptions(centres=(6.4,), n_peaks=1, background='quadratic')
    recorder.messages.clear()
    rows = _fit(w, qapp)
    assert len(rows) and np.all(np.isfinite(rows[:, 3]))
    assert not any('outside the' in m for m in recorder.messages)
    assert w.mcaLinesFit['options'].centres == (6.4,)
    assert recorder.exceptions == []
