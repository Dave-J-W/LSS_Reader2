"""lss_core.alignment: the g_l2, g_l3 and absorber-ratio fits, on data with a known truth."""
import numpy as np
import pytest

from lss_core import alignment as al

ALPHA = np.array([0.05, 0.1, 0.15])


def test_g_l2_recovers_truth():
    centres = 0.12 - 678.0 * np.sin(np.radians(ALPHA))
    f = al.fit_g_l2(ALPHA, centres, [670.0] * 3)
    assert f.kind == 'g_l2'
    assert f.offset == pytest.approx(0.12, abs=1e-6)
    assert f.length == pytest.approx(678.0, abs=1e-6)
    np.testing.assert_allclose(f.old_nominal, -np.sin(np.radians(ALPHA)) * 670.0)
    np.testing.assert_allclose(f.new_nominal, centres, atol=1e-6)
    np.testing.assert_allclose(f.model(ALPHA), centres, atol=1e-6)


def test_g_l3_recovers_truth():
    centres = -0.3 - 250.0 * np.sin(np.radians(ALPHA))
    g_l2, g_l3 = [678.0] * 3, [420.0] * 3
    f = al.fit_g_l3(ALPHA, centres, g_l2, g_l3)
    assert f.kind == 'g_l3'
    assert f.offset == pytest.approx(-0.3, abs=1e-6)
    assert f.length == pytest.approx(250.0, abs=1e-6)
    np.testing.assert_allclose(f.old_nominal, np.sin(np.radians(ALPHA)) * (420.0 - 678.0))


def _abs_data(source, ratio=1.6, dead=1e-7):
    x = np.arange(0, 9, dtype=float)
    rate = al.AbsorberRatio(x, x, source, ratio, dead).model(x)
    return x, rate, np.full_like(x, 1000.0), np.ones_like(x)


@pytest.mark.parametrize('source', [1e5, 1e6, 1e7])
def test_absorber_ratio_recovers_truth_at_low_source_rates(source):
    # the fixed start (source 1e10, ratio 1.5, dead 1e-8) stalls near ratio 0.97 at 1e5 and 1e6 (not at 1e7 with
    # this dead time); the data-seeded start does not
    f = al.fit_absorber_ratio(*_abs_data(source))
    assert f.ratio == pytest.approx(1.6, abs=1e-4)
    assert f.converged
    if source < 1e7:
        assert f.start == 'data'


def test_absorber_ratio_keeps_the_fixed_start_where_it_converges():
    from scipy.optimize import leastsq
    x, rate, monc, sec = _abs_data(1e8, dead=1e-8)
    f = al.fit_absorber_ratio(x, rate, monc, sec)
    fp = leastsq(al._abs_residual, [1.0e+10, 1.5, 1.0e-8], args=(x, f.y), maxfev=5000)[0]
    assert f.start == 'fixed' and f.converged
    assert (f.source, f.ratio, f.dead) == (fp[0], fp[1], fp[2])
    assert f.ratio == pytest.approx(1.6, abs=1e-4)


def test_refusals():
    with pytest.raises(ValueError):
        al.fit_g_l2([0.1], [1.0], [678.0])
    with pytest.raises(ValueError):
        al.fit_g_l2([0.1, 0.1], [1.0, 1.1], [678.0] * 2)
    with pytest.raises(ValueError):
        al.fit_g_l3([0.1], [1.0], [678.0], [420.0])
    with pytest.raises(ValueError):
        al.fit_g_l3([0.1, 0.1], [1.0, 1.1], [678.0] * 2, [420.0] * 2)


def test_incidence_deg_matches_dialog_formula():
    par = {'Q': [0.0, 0.0, 0.0123456], 'Wavelength': 1.2}
    want = round(np.arctan(round(0.0123456, 3) * 1.2 / 4 / np.pi) * 180 / np.pi, 5)
    assert al.incidence_deg(par) == want


# ---------------------------------------------------------------- the dialogs' text, before and after the move

def _before_g_l(kind, labels, alpha, centre, g_l2, g_l3=None):
    """The g_l2 or g_l3 dialog's text as ``MainWindow.g_l2plot`` / ``g_l3plot`` wrote it before the move into
    lss_core (7dee0bbc^): their own leastsq of ``g_lfunction`` and their own formulas, line by line, ``'\\n'`` for
    the blank lines; "new (g_l2_g_l3)" as it read then."""
    from scipy.optimize import leastsq

    def g_lfunction(par, x, y):
        return y - par[0] + par[1] * np.sin(x * np.pi / 180)
    start = g_l2[0] if kind == 'g_l2' else g_l2[0] - g_l3[0]
    fp = leastsq(g_lfunction, [0, start], args=(np.array(alpha), np.array(centre)), maxfev=5000)[0]
    nom, cen = ('Sh Nom', 'Sh Cen') if kind == 'g_l2' else ('Oh Nom', 'Oh Cen')
    out = [':Old Values:', '-----------------------------------------', 'Scan \t Alpha \t %s \t %s \t N-C' % (nom, cen)]
    for j, i in enumerate(labels):
        s = np.sin(alpha[j] * np.pi / 180)
        old = -s * g_l2[j] if kind == 'g_l2' else s * (g_l3[j] - g_l2[j])
        out.append(str(i) + ' \t %.5f ' % alpha[j] + '\t %.4f' % old + '\t %.4f ' % centre[j] +
                   '\t %.4f ' % (old - centre[j]))
    out += ['\n', ':New Values:', '-----------------------------------------',
            'Scan \t Alpha \t %s \t %s \t N-C' % (nom, cen)]
    for j, i in enumerate(labels):
        s = np.sin(alpha[j] * np.pi / 180)
        out.append(str(i) + ' \t %.5f ' % alpha[j] + '\t %.4f' % (fp[0] - s * fp[1]) + '\t %.4f ' % centre[j] +
                   '\t %.4f ' % (-s * fp[1] + fp[0] - centre[j]))
    out.append('\n')
    if kind == 'g_l2':
        out += ['old g_l2\t= %.3f' % g_l2[0], 'new g_l2\t= %.3f' % fp[1], 'offset\t= %.3f' % fp[0]]
    else:
        out += ['old (g_l2-g_l3)\t= %.3f' % (g_l2[0] - g_l3[0]), 'new (g_l2_g_l3)\t= %.3f' % fp[1],
                'offset\t\t= %.3f' % fp[0]]
    return out


CENTRES = [0.031, -0.142, -0.310]


def test_geometry_lines_are_the_dialogs_lines_from_before_the_move():
    """M10 of the final review: the lines lss_core now writes, against the dialogs' own formulas before the move
    (a blank line was '\\n' there, '' here); the one change is g_l3's "new (g_l2-g_l3)", which read "g_l2_g_l3"."""
    labels = [5, 9, 12]
    f2 = al.fit_g_l2(ALPHA, CENTRES, [670.0] * 3)
    want = _before_g_l('g_l2', labels, ALPHA, CENTRES, [670.0] * 3)
    assert [l or '\n' for l in al.geometry_lines(f2, labels, [670.0] * 3)] == want
    f3 = al.fit_g_l3(ALPHA, CENTRES, [678.0] * 3, [420.0] * 3)
    want = _before_g_l('g_l3', labels, ALPHA, CENTRES, [678.0] * 3, [420.0] * 3)
    want[-2] = want[-2].replace('g_l2_g_l3', 'g_l2-g_l3')
    assert [l or '\n' for l in al.geometry_lines(f3, labels, [678.0] * 3, [420.0] * 3)] == want


def test_absorber_fields_are_the_dialogs_fields_from_before_the_move():
    x, rate, monc, sec = _abs_data(1e8, dead=1e-8)
    f = al.fit_absorber_ratio(x, rate, monc, sec)
    fp = [f.source, f.ratio, f.dead]
    assert al.absorber_fields(8, f) == (str(7 + 1), str(fp[1]), '%.3e' % fp[0], '%.3e' % fp[2])
    stalled = al.AbsorberRatio(x, x, 1e6, 0.97, 1e-8, converged=False)
    assert al.absorber_fields(1, stalled)[1] == '0.97 (not converged)'
    assert al.absorber_lines(1, f) == ['Scan:\t1', 'Absorber Ratio:\t%s' % f.ratio, 'I_source (ph/s):\t%.3e' % f.source,
                                       'Dead time (S):\t%.3e' % f.dead]


@pytest.mark.gui
@pytest.mark.parametrize('which', ['g_l2', 'g_l3'])
def test_the_g_l_dialogs_write_the_lines_they_wrote_before_the_move(loaded, qapp, recorder, which):
    """M10 of the final review, through the dialog itself: its text browser against the same appends of the
    formulas from before the move (only "new (g_l2-g_l3)" changed)."""
    import sweep
    from PyQt5.QtWidgets import QTextBrowser
    sweep._select_scans(loaded, qapp, [0, 1])       # scans 1 and 2, at two incidences
    loaded.scanCenter = {1: CENTRES[0], 2: CENTRES[1]}
    getattr(loaded, 'cal' + which)()
    ui = getattr(loaded, 'ui' + which)
    recorder.messages.clear()
    getattr(ui, which + 'CalPushButton').click()
    qapp.processEvents()
    assert recorder.exceptions == [] and recorder.messages == []
    alpha = getattr(loaded, which + 'alpha')
    g_l2 = [loaded.specPar[i]['g_l2'] for i in loaded.selectedScanNums]
    g_l3 = [loaded.specPar[i]['g_l3'] for i in loaded.selectedScanNums] if which == 'g_l3' else None
    lines = _before_g_l(which, [i + 1 for i in loaded.selectedScanNums], alpha, CENTRES[:2], g_l2, g_l3)
    if which == 'g_l3':
        lines[-2] = lines[-2].replace('g_l2_g_l3', 'g_l2-g_l3')
    before = QTextBrowser()
    for line in lines:
        before.append(line)
    assert getattr(ui, which + 'TextBrowser').toPlainText() == before.toPlainText()
    assert ('new (g_l2-g_l3)' in before.toPlainText()) == (which == 'g_l3')


@pytest.mark.gui
@pytest.mark.parametrize('typed, said', [('0.01', 'one centre per selected scan: 1 typed for 2 scans'),
                                         ('0.01, 0.02, 0.03', '3 typed for 2 scans'),
                                         ('0.01, oops', 'could not be read')])
def test_typed_centres_of_the_wrong_count_are_said_as_such(loaded, qapp, recorder, typed, said):
    """M3 of the final review: a wrong count of typed centres was said as "select at least two scans taken at
    different incident angles"; text that is not numbers raised in the slot."""
    import sweep
    sweep._select_scans(loaded, qapp, [0, 1])
    loaded.scanCenter = {1: CENTRES[0], 2: CENTRES[1]}
    for which in ('g_l2', 'g_l3'):
        getattr(loaded, 'cal' + which)()
        ui = getattr(loaded, 'ui' + which)
        getattr(ui, which + 'centercheckBox').setChecked(True)
        getattr(ui, which + 'CenterLineEdit').setText(typed)
        recorder.messages.clear()
        getattr(ui, which + 'CalPushButton').click()
        qapp.processEvents()
        assert recorder.exceptions == []
        assert len(recorder.messages) == 1 and said in recorder.messages[0]
        assert 'different incident angles' not in recorder.messages[0]
        assert getattr(loaded, which + 'center') == CENTRES[:2]          # the fitted centres are kept
