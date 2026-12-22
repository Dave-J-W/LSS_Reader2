"""#570 task 3: the seven elements of the MCA detector on the MCA tab, behind the preference ``mca_elements`` (off by
default): the element selector and the four view switches (saved per SPEC file in its workbook Settings), Fit lines
with the elements (fitbench's method, lss_core.fitcore.elements, through ``procjob.fit_elements_job``), ``window.mcaElementsData``, the workbook kind
'fluorescence elements' and the exports ``_flu_combined.txt`` and ``_flu_elements.txt``. Seven-element data is
synthetic (tests/synthetic/mca_elements.py), written under tmp_path."""
import os

import numpy as np
import pytest

import sweep
import synth
from synthetic import mca_elements as me
from lss_core.fitcore import elements as FE

SHARE = [1.0, 0.9, 1.1, 1.3, 0.8, 1.0, 0.7]
# fitbench's method as fit_elements names it with the reader's options (background 'own', the default pull, the
# default line model: rung 3 of #632's ladder, the tail shape held but for its length, which since #773 is free at each
# point and pulled 10 eV toward each element's own law in rate; the synthetic file's beam is fixed, so the scatter
# peak is not held and the method does not name it)
METHOD = ("%s; background: %s; pull: 15 eV on the centre, 15 eV on the FWHM; line: %s, tail_kev free at each point, "
          "the rest held at the series' sum's (each element's own sum's) (pulled toward each one's own law in rate "
          "from a first pass: tail length 10 eV)" % (FE.METHOD, FE.BACKGROUNDS['own'], FE.LINE_SHAPES['tail']))
NAMES = ['mcaElement%dCheckBox' % k for k in range(1, 8)]
SWITCHES = {'mcaShowElementsCheckBox': False, 'mcaShowSumCheckBox': True, 'mcaShowCombinedCheckBox': True,
            'mcaShowRatioCheckBox': False}


def _spec(root, npts=3, missing=(), name='m', **kw):
    root = os.fspath(root)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    rows = np.column_stack([np.zeros(npts), np.zeros(npts), 0.01 + 0.005 * np.arange(npts), np.ones(npts),
                            np.full(npts, 1e5), np.zeros(npts)])
    text = synth.spec_scan(1, name, ['H', 'K', 'L', 'Seconds', 'Monc', 'Vortex'], rows,
                           command='hklscan 0 0 0 0 0.01 0.02 2 1', image=False)
    head, body = text.split('\n', 1)
    spec = synth.write_spec(os.path.join(root, name),
                            [head + '\n#V vortex data:./vortex/%s_1_mca\n' % name + body])
    me.write_mca_elements(os.path.join(root, 'vortex', '%s_1_mca' % name), npts=npts, share=SHARE, missing=missing,
                          name=name, **kw)
    return spec


def _boxes(w):
    from PyQt5.QtWidgets import QCheckBox
    return [w.findChild(QCheckBox, n) for n in NAMES]


def _open(w, qapp, spec, tmp_path, on=True, select=True):
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    w.setPreference('mca_elements', bool(on))      # on by default since 2026-12-10: off is said too
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    if select:
        sweep._select_scans(w, qapp, None)
        sweep._select_images(w, qapp, None)
        w.ui.mcaRanLineEdit.setText('4600:5400')
    return w


@pytest.fixture
def me7(tmp_path):
    return _spec(tmp_path)           # beside its workbook: the directory a file opens with


def _fit(w, qapp):
    calls = []
    real = w.runInBackground
    w.runInBackground = lambda label, fn, *a, **k: (calls.append(fn.__name__), real(label, fn, *a, **k))[1]
    try:
        w.mcaFitLinesPushButton.click()
        qapp.processEvents()
    finally:
        del w.runInBackground
    return calls


# ---- the preference off: nothing new -------------------------------------------------------------------------------

@pytest.mark.gui
def test_preference_off_only_the_data_strips_ticks_are_visible(window, qapp, me7, tmp_path):
    # since #738 (the Data strip, the owner's spec of 2026-12-17) the element ticks, All and Centre show for any file
    # of several elements, the per-element fits on or off (off, they set the Preferences' elements to sum:
    # test_mca_datastrip); the view switches still show only with the per-element fits on
    from PyQt5.QtWidgets import QCheckBox, QPushButton
    w = _open(window, qapp, me7, tmp_path, on=False)
    assert w.prefs.get('mca_elements') is False
    for n in SWITCHES:
        assert not (w.findChild(QCheckBox, n) is not None and w.findChild(QCheckBox, n).isVisible()), n
    assert all(b.isVisible() and b.isChecked() for b in _boxes(w))
    for n in ('mcaElementsAllPushButton', 'mcaElementsCentrePushButton'):
        assert w.findChild(QPushButton, n).isVisible()
    assert 'mca_elements' not in w.windowSettings()
    assert w.mcaChannels() == []
    texts = [w.ui.imageListWidget.item(k).text() for k in range(w.ui.imageListWidget.count())]
    assert len(texts) == 3 and all(t.endswith('ch 1,2,3,4,5,6,7') for t in texts)


# ---- the preference on: the controls -------------------------------------------------------------------------------

@pytest.mark.gui
def test_the_row_and_its_tooltips(window, qapp, me7, tmp_path):
    from PyQt5.QtWidgets import QCheckBox, QPushButton
    w = _open(window, qapp, me7, tmp_path, select=False)
    sweep._select_scans(w, qapp, None)
    assert all(b is not None and b.isVisible() for b in _boxes(w))
    assert [b.text() for b in _boxes(w)] == [str(k) for k in range(1, 8)]
    assert all(b.isChecked() for b in _boxes(w))                 # mca_channels is [] (all) by default
    for n, on in SWITCHES.items():
        b = w.findChild(QCheckBox, n)
        assert b is not None and b.isVisible() and b.isChecked() is on, n
    assert [w.findChild(QCheckBox, n).text() for n in SWITCHES] == ['Elements', 'Sum', 'Combined', 'Ratio']
    for n in ('mcaElementsAllPushButton', 'mcaElementsCentrePushButton'):
        assert w.findChild(QPushButton, n).isVisible()
    assert [w.findChild(QPushButton, n).text() for n in ('mcaElementsAllPushButton',
                                                         'mcaElementsCentrePushButton')] == ['All', 'Centre']
    for n in NAMES + list(SWITCHES) + ['mcaElementsAllPushButton', 'mcaElementsCentrePushButton']:
        assert len(w.findChild(QCheckBox if 'CheckBox' in n else QPushButton, n).toolTip()) > 20, n
    assert w.mcaChannels() == []


@pytest.mark.gui
def test_the_row_is_hidden_for_a_single_element_file(window, qapp, tmp_path):
    dataset = synth.make_dataset(tmp_path / 'one')
    w = window
    w.setPreference('mca_elements', True)
    w.openSpecFile(fname=dataset)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    assert not any(b.isVisible() for b in _boxes(w))


@pytest.mark.gui
def test_the_preference_is_the_default_selection(window, qapp, me7, tmp_path):
    w = window
    w.prefs['mca_channels'] = [2, 3]
    _open(w, qapp, me7, tmp_path, select=False)
    sweep._select_scans(w, qapp, None)
    assert [b.isChecked() for b in _boxes(w)] == [False, True, True, False, False, False, False]
    assert w.mcaChannels() == [2, 3]
    w.setPreference('mca_channels', [5])                 # no selection of this file's own yet: it follows
    qapp.processEvents()
    assert [b.isChecked() for b in _boxes(w)] == [False, False, False, False, True, False, False]
    _boxes(w)[0].setChecked(True)                        # the user's own: kept against the preference
    qapp.processEvents()
    assert w.mcaChannels() == [1, 5]
    w.setPreference('mca_channels', [7])
    qapp.processEvents()
    assert w.mcaChannels() == [1, 5]


@pytest.mark.gui
def test_a_selection_re_sums_without_reading_the_file(window, qapp, me7, tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QPushButton
    import mainwindow
    from lss_core import mcaelements
    w = _open(window, qapp, me7, tmp_path, select=False)
    sweep._select_scans(w, qapp, None)
    count = []
    for mod in (mainwindow.mcafiles, mcaelements):
        real = mod.read_mca
        monkeypatch.setattr(mod, 'read_mca', lambda *a, _r=real, **k: (count.append(a[0]), _r(*a, **k))[1])
    for k in (2, 3, 4, 5, 6):
        _boxes(w)[k].setChecked(False)                   # leave elements 1 and 2
        qapp.processEvents()
    assert w.mcaChannels() == [1, 2]
    texts = [w.ui.imageListWidget.item(k).text() for k in range(w.ui.imageListWidget.count())]
    assert len(texts) == 3 and all(t.endswith('ch 1,2') for t in texts), texts
    w.findChild(QPushButton, 'mcaElementsCentrePushButton').click()
    qapp.processEvents()
    assert w.mcaChannels() == [1] and [b.isChecked() for b in _boxes(w)] == [True] + [False] * 6
    w.findChild(QPushButton, 'mcaElementsAllPushButton').click()
    qapp.processEvents()
    assert w.mcaChannels() == [] and all(b.isChecked() for b in _boxes(w))
    assert count == []                                   # every re-sum from the spectra already read
    # and the sums are the ones the file's own selection gives
    _boxes(w)[0].setChecked(False)
    qapp.processEvents()
    assert [w.mcaPar[n]['Channels'] for n in sorted(w.mcaPar)] == [[2, 3, 4, 5, 6, 7]] * 3


@pytest.mark.gui
def test_selection_and_switches_are_saved_per_file_and_restored(window, qapp, me7, tmp_path):
    from PyQt5.QtWidgets import QCheckBox
    from lss_core import workbook as workbookmod
    w = _open(window, qapp, me7, tmp_path)
    for k in (1, 3, 4, 5):
        _boxes(w)[k].setChecked(False)                   # leave elements 1, 3 and 7
    w.findChild(QCheckBox, 'mcaShowElementsCheckBox').setChecked(True)
    w.findChild(QCheckBox, 'mcaShowRatioCheckBox').setChecked(True)
    w.findChild(QCheckBox, 'mcaShowSumCheckBox').setChecked(False)
    qapp.processEvents()
    assert w.mcaChannels() == [1, 3, 7]
    sweep._select_images(w, qapp, None)
    w.mcaSumAll()
    w.saveMcaToWorkbook()
    saved = workbookmod.read_settings(w.workbookPath())['mca_elements']
    assert saved['elements'] == [1, 3, 7]
    assert (saved['show_elements'], saved['show_sum'], saved['show_combined'], saved['show_ratio']) == \
        (True, False, True, True)
    # opened again: the selection and the switches come back (the window's own state first reset by the open)
    w.openSpecFile(fname=me7)
    w.directory = str(tmp_path)
    qapp.processEvents()
    assert w.mcaChannels() == [1, 3, 7]
    assert w.findChild(QCheckBox, 'mcaShowElementsCheckBox').isChecked()
    assert not w.findChild(QCheckBox, 'mcaShowSumCheckBox').isChecked()
    assert w.findChild(QCheckBox, 'mcaShowRatioCheckBox').isChecked()
    sweep._select_scans(w, qapp, None)
    assert [b.isChecked() for b in _boxes(w)] == [True, False, True, False, False, False, True]


@pytest.mark.gui
def test_a_file_with_no_saved_selection_takes_the_preference(window, qapp, me7, tmp_path):
    w = window
    w.prefs['mca_channels'] = [4]
    _open(w, qapp, me7, tmp_path, select=False)
    sweep._select_scans(w, qapp, None)
    assert w.mcaChannels() == [4]
    w.mcaSumAll()
    w.saveMcaToWorkbook()                                # saved with no selection of the file's own: none stored
    from lss_core import workbook as workbookmod
    assert 'elements' not in workbookmod.read_settings(w.workbookPath())['mca_elements']


# ---- Fit lines, the data, the workbook, the exports ----------------------------------------------------------------

@pytest.fixture
def fitted(window, qapp, me7, tmp_path, recorder):
    """Fit lines off, then on, on the same spectra: what each gave."""
    w = _open(window, qapp, me7, tmp_path, on=False)
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText('4600:5400')
    out = {'w': w, 'tmp': tmp_path}
    out['off_calls'] = _fit(w, qapp)
    out['off_rows'] = repr([list(r) for r in w.mcaIntData])
    out['off_command'] = w.command
    w.saveMcaToWorkbook()
    w.ui.mcaXAxisComboBox.setCurrentIndex(0)
    recorder.save_name = str(tmp_path / 'off')
    w.ui.mcaExportIntPushButton.click()
    qapp.processEvents()
    w.setPreference('mca_elements', True)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText('4600:5400')
    out['on_calls'] = _fit(w, qapp)
    out['on_rows'] = repr([list(r) for r in w.mcaIntData])
    w.saveMcaToWorkbook()
    w.ui.mcaXAxisComboBox.setCurrentIndex(0)                 # x = the frame
    recorder.save_name = str(tmp_path / 'on')
    w.ui.mcaExportIntPushButton.click()
    qapp.processEvents()
    return out


@pytest.mark.gui
def test_fit_lines_runs_the_elements_job_and_the_sum_is_unchanged(fitted, recorder):
    assert fitted['off_calls'] == ['fit_line_series']
    assert fitted['on_calls'] == ['fit_line_series', 'fit_elements_job']     # the sum first, then the elements
    assert fitted['on_rows'] == fitted['off_rows']                   # bit for bit
    w, tmp = fitted['w'], fitted['tmp']
    assert open(tmp / 'on_flu.txt', 'rb').read() == open(tmp / 'off_flu.txt', 'rb').read()
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_elements_data(fitted):
    w = fitted['w']
    d = w.mcaElementsData
    assert d is not None and d.method == METHOD and tuple(d.elements) == (1, 2, 3, 4, 5, 6, 7)
    rows = np.array(w.mcaIntData, float)
    assert list(d.frame) == list(rows[:, 0]) == [1, 2, 3]
    assert np.allclose(d.q, rows[:, 1]) and np.allclose(d.energy, rows[:, 2])
    assert np.isfinite(d.combined_I).all() and np.isfinite(d.combined_dI).all()
    for e in d.elements:
        got = d.each[e]
        assert np.isfinite(got['I']).all() and (got['dI'] > 0).all() and list(got['flag']) == [0, 0, 0]
    assert np.allclose(d.combined_I, sum(d.each[e]['I'] for e in d.elements))      # the elements' intensities added
    assert np.allclose(d.combined_dI, np.sqrt(sum(d.each[e]['dI'] ** 2 for e in d.elements)))
    assert d.each[4]['I'].mean() > d.each[7]['I'].mean()             # element 4 has the bigger share
    assert 'summing_cost' in d.each[1] and 'centre_offset' in d.each[1]


@pytest.mark.gui
def test_the_sum_rows_of_the_workbook_are_the_same_with_the_preference_on(fitted):
    from lss_core import workbook as workbookmod
    wb = workbookmod.Workbook(fitted['w'].workbookPath())
    flu = wb.results(kind='fluorescence')
    assert len(flu) == 2
    a, b = (wb.data(r['id']) for r in flu)
    assert a.shape == b.shape and np.array_equal(a, b)
    assert flu[0]['columns'] == flu[1]['columns']


@pytest.mark.gui
def test_the_workbook_kind_holds_the_long_form_and_reopening_restores_it(fitted, qapp):
    import json

    from lss_core import workbook as workbookmod
    assert 'fluorescence elements' in workbookmod.KINDS
    w = fitted['w']
    wb = workbookmod.Workbook(w.workbookPath())
    res = wb.results(kind='fluorescence elements')
    assert len(res) == 1
    r = res[0]
    # 2026-12-10 (#570 meta tabs): three more columns, the fitted centre, FWHM and chi2 (was the first seven only)
    assert r['columns'] == 'frame, Qz, energy, element, I, dI, flag, centre, fwhm, chi2_dof'
    assert METHOD in r['label'] and METHOD in json.loads(r['settings'])['method']
    assert '1,2,3,4,5,6,7' in r['label'].replace(' ', '')
    long = wb.data(r['id'])
    assert long.shape == (3 * 8, 10)                                  # combined and seven elements, per point
    d = w.mcaElementsData
    for i, (frame, code) in enumerate((f, c) for f in (1, 2, 3) for c in range(0, 8)):
        assert long[i, 0] == frame and long[i, 3] == code             # element 0: the combined result
    comb = long[long[:, 3] == 0]
    assert np.allclose(comb[:, 4], d.combined_I) and np.allclose(comb[:, 5], d.combined_dI)
    e4 = long[long[:, 3] == 4]
    assert np.allclose(e4[:, 4], d.each[4]['I']) and (e4[:, 6] == 0).all()
    assert np.allclose(e4[:, 7], d.each[4]['centre']) and np.allclose(e4[:, 8], d.each[4]['fwhm'])
    assert np.allclose(e4[:, 9], d.each[4]['chi2_dof']) and np.isfinite(e4[:, 7:]).all()
    assert np.allclose(comb[:, 7:], np.column_stack([d.total_centre, d.total_fwhm, d.total_chi2]))
    # reopened: mcaElementsData is back
    before = d
    w.mcaElementsData = None
    w.openSpecFile(fname=w.specFileName)
    w.directory = str(fitted['tmp'])
    qapp.processEvents()
    back = w.mcaElementsData
    assert back is not None and back.method == METHOD and tuple(back.elements) == tuple(before.elements)
    assert np.allclose(back.combined_I, before.combined_I) and np.allclose(back.frame, before.frame)
    assert np.allclose(back.q, before.q) and np.allclose(back.energy, before.energy)
    for e in before.elements:
        assert np.allclose(back.each[e]['I'], before.each[e]['I']) and np.allclose(back.each[e]['dI'],
                                                                                   before.each[e]['dI'])
    # the sum fitted free by fitbench's method, the ratio's denominator, comes back from the Settings
    assert np.isfinite(before.total_I).all() and np.allclose(back.total_I, before.total_I)
    assert np.allclose(back.total_dI, before.total_dI)
    # the kept centre, FWHM and chi2 come back too (#570 meta tabs), the element's and the sum's free fit's
    for e in before.elements:
        for k in ('centre', 'fwhm', 'chi2_dof', 'centre_offset'):
            assert np.allclose(back.each[e][k], before.each[e][k], equal_nan=True), (e, k)
    for k in ('total_centre', 'total_fwhm', 'total_chi2'):
        assert np.isfinite(getattr(before, k)).all() and np.allclose(getattr(back, k), getattr(before, k)), k


@pytest.mark.gui
def test_the_exports(fitted):
    tmp = fitted['tmp']
    assert not os.path.exists(tmp / 'off_flu_combined.txt') and not os.path.exists(tmp / 'off_flu_elements.txt')
    comb = (tmp / 'on_flu_combined.txt').read_text().splitlines()
    assert comb[0].startswith('#') and METHOD in comb[0] and 'elements 1,2,3,4,5,6,7' in comb[0]
    rows = [ln.split('\t') for ln in comb[1:]]
    assert len(rows) == 3 and all(len(r) == 3 for r in rows)
    d = fitted['w'].mcaElementsData
    assert [float(r[0]) for r in rows] == [1.0, 2.0, 3.0]
    assert np.allclose([float(r[1]) for r in rows], d.combined_I)
    el = (tmp / 'on_flu_elements.txt').read_text().splitlines()
    assert el[0].startswith('#') and METHOD in el[0] and 'elements 1,2,3,4,5,6,7' in el[0]
    rows = [ln.split('\t') for ln in el[1:]]
    assert len(rows) == 3 and all(len(r) == 1 + 2 * 7 for r in rows)
    assert np.allclose([float(r[1 + 2 * 3]) for r in rows], d.each[4]['I'])        # element 4's I
    assert np.allclose([float(r[2 + 2 * 3]) for r in rows], d.each[4]['dI'])
    assert any('I1' in c and 'dI1' in c for c in el[0].split('\t')) or 'I1' in el[0]
    assert (tmp / 'on_flu.txt').exists()


@pytest.mark.gui
def test_the_export_names_the_elements_files_and_the_script_says_they_are_not_scripted(fitted, qapp, recorder,
                                                                                         monkeypatch):
    from PyQt5 import QtWidgets
    from lss_core import workbook as workbookmod
    w, tmp = fitted['w'], fitted['tmp']
    captions = []

    def save_name(*a, **k):
        captions.append(k.get('caption', ''))
        return str(tmp / 'again'), ''
    monkeypatch.setattr(QtWidgets.QFileDialog, 'getSaveFileName', staticmethod(save_name))
    w.scriptView.clear()
    w.ui.mcaExportIntPushButton.click()
    qapp.processEvents()
    assert '_flu_combined.txt' in captions[-1] and '_flu_elements.txt' in captions[-1]
    assert (tmp / 'again_flu_elements.txt').exists()
    script = w.scriptView.toPlainText()
    assert 'flu.save(' in script and '# the per-element results' in script and 'not scripted' in script
    # the sum's recipe in the workbook is the same with the preference on as off: no such line
    wb = workbookmod.Workbook(w.workbookPath())
    assert all('per-element' not in (r.get('recipe') or '') for r in wb.results(kind='fluorescence'))
    w.setPreference('mca_elements', False)
    qapp.processEvents()
    w.scriptView.clear()
    w.ui.mcaExportIntPushButton.click()
    qapp.processEvents()
    assert '_flu_combined.txt' not in captions[-1] and '_flu.txt' in captions[-1]
    assert 'per-element' not in w.scriptView.toPlainText()
    assert recorder.exceptions == []


# ---- a point missing an element, a choice with no element at some point ----------------------------------------------

@pytest.mark.gui
def test_points_are_aligned_by_point_not_by_row(window, qapp, tmp_path, recorder):
    spec = _spec(tmp_path / 'gap', npts=3, missing=((1, 3),))        # element 3 absent from point 1
    w = _open(window, qapp, spec, tmp_path)
    for k in range(7):
        _boxes(w)[k].setChecked(k == 2)                              # only element 3
    qapp.processEvents()
    assert w.mcaChannels() == [3]
    texts = [w.ui.imageListWidget.item(k).text() for k in range(w.ui.imageListWidget.count())]
    assert len(texts) == 2                                           # combine_channels drops the point
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText('4600:5400')
    _fit(w, qapp)
    d = w.mcaElementsData
    assert d is not None and tuple(d.elements) == (3,) and len(d.frame) == 2
    qs = [w.mcaPar[n]['Q'][2] for n in sorted(w.mcaPar)]
    assert np.allclose(d.q, qs) and np.allclose(qs, [0.01, 0.02])    # points 0 and 2: not rows 0 and 1
    assert np.isfinite(d.each[3]['I']).all()
    # all seven: point 1 has six elements, element 3's value there is missing and flagged
    from PyQt5.QtWidgets import QPushButton
    w.findChild(QPushButton, 'mcaElementsAllPushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText('4600:5400')
    _fit(w, qapp)
    d = w.mcaElementsData
    assert len(d.frame) == 3
    assert np.isnan(d.each[3]['I'][1]) and d.each[3]['flag'][1] == 1
    assert list(d.each[3]['flag']) == [0, 1, 0] and list(d.each[2]['flag']) == [0, 0, 0]
    assert np.isfinite(d.combined_I).all()
    assert recorder.exceptions == []


# ---- the pure data pieces (lss_core.mcaelements_store) ------------------------------------------------------------

def _fake(P=3, E=(1, 2)):
    from lss_core import mcaelements_store as S
    rng = np.random.default_rng(1)
    each = {}
    for e in E:
        I = rng.uniform(1, 2, P)
        each[e] = dict(I=I, dI=0.1 * I, flag=np.zeros(P, int), centre_offset=np.zeros(P), summing_cost=np.zeros(P))
    each[E[-1]]['I'][1] = np.nan
    each[E[-1]]['dI'][1] = np.nan
    each[E[-1]]['flag'][1] = 1
    return S.ElementsData(method=METHOD, elements=E, frame=np.arange(1, P + 1.0), q=np.linspace(0.01, 0.02, P),
                          energy=np.full(P, 10.0), combined_I=np.arange(P) + 5.0, combined_dI=np.ones(P),
                          each=each, notes={e: [] for e in E})


def test_long_form_round_trip():
    from lss_core import mcaelements_store as S
    d = _fake()
    arr, cols = S.long_rows(d)
    # 2026-12-10 (#570 meta tabs): + centre, fwhm, chi2_dof (NaN here: the fake keeps none)
    assert cols == ['frame', 'Qz', 'energy', 'element', 'I', 'dI', 'flag', 'centre', 'fwhm', 'chi2_dof']
    assert arr.shape == (9, 10) and np.isnan(arr[:, 7:]).all()
    assert list(arr[:3, 3]) == [0, 1, 2] and list(arr[:, 0]) == [1, 1, 1, 2, 2, 2, 3, 3, 3]
    back = S.from_long(arr, METHOD)
    assert tuple(back.elements) == (1, 2) and back.method == METHOD
    assert np.allclose(back.combined_I, d.combined_I)
    assert np.allclose(back.each[2]['I'], d.each[2]['I'], equal_nan=True) and list(back.each[2]['flag']) == [0, 1, 0]


def test_export_texts_name_the_elements_and_the_method():
    from lss_core import mcaelements_store as S
    d = _fake()
    c = S.combined_text(d, 'frame', 'Flu Fit lines')
    assert c.splitlines()[0].startswith('#Flu Fit lines') and METHOD in c.splitlines()[0]
    assert 'elements 1,2' in c.splitlines()[0] and len(c.splitlines()) == 4
    e = S.elements_text(d, 'qz', 'Flu Fit lines')
    head, first = e.splitlines()[0], e.splitlines()[1]
    assert METHOD in head and 'elements 1,2' in head and 'I1' in head and 'dI2' in head
    assert len(first.split('\t')) == 5 and first.split('\t')[0] == str(d.q[0])


# ---- review fixes, round 1 ------------------------------------------------------------------------------------------

def test_each_elements_intensity_uses_its_own_channel_width(tmp_path):
    """I1: elements whose calibrations differ by a few %: their I added are the combined I."""
    from lss_core import mcaelements, mcaelements_fit, mcaelements_store
    from lss_core.fitcore import peaks
    path = str(tmp_path / 'lin_1_mca')
    lins = [0.0100, 0.0103, 0.0097, 0.0100, 0.0100, 0.0100, 0.0100]
    me.write_mca_elements(path, npts=3, share=SHARE, calib_lins=lins, name='lin')
    es = mcaelements.read(path)
    s = mcaelements_fit.series_of(es, None, normalise='Monc')
    opt = peaks.FitOptions(x_range=(4.5, 5.6))
    fit = mcaelements_fit.fit_elements(s['each'], s['total'], dict(options=opt))
    d = mcaelements_store.build(fit, [1, 2, 3], es.q, es.energy)
    tot = sum(d.each[e]['I'] for e in d.elements)
    assert np.allclose(tot, d.combined_I, rtol=1e-9)
    assert np.allclose(np.sqrt(sum(d.each[e]['dI'] ** 2 for e in d.elements)), d.combined_dI, rtol=1e-9)


def _res(rows):
    from types import SimpleNamespace
    return SimpleNamespace(rows=rows)


@pytest.mark.gui
def test_a_remake_clears_the_elements_and_an_unpaired_result_is_not_saved_or_exported(fitted, recorder, qapp):
    from lss_core import workbook as workbookmod
    w, tmp = fitted['w'], fitted['tmp']
    assert w.mcaElementsData is not None
    n_before = len(workbookmod.Workbook(w.workbookPath()).results(kind='fluorescence elements'))
    w.mcaIntData = [list(r) for r in w.mcaIntData] + [[4, 0.03, 10.0, 1.0, 0.1, 1.0, 0.1]]     # one more row than points
    w.saveMcaToWorkbook()
    assert len(workbookmod.Workbook(w.workbookPath()).results(kind='fluorescence elements')) == n_before
    recorder.save_name = str(tmp / 'unpaired')
    w.ui.mcaExportIntPushButton.click()
    qapp.processEvents()
    assert os.path.exists(tmp / 'unpaired_flu.txt') and not os.path.exists(tmp / 'unpaired_flu_elements.txt')
    w.mcaElementsData = fitted['w'].mcaElementsData
    w.showRemade('fluorescence', _res([[1, 0.01, 10.0, 1.0, 0.1]]), 'R9')           # Live's remake of the sum
    assert w.mcaElementsData is None
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_files_own_choice_is_not_the_global_default(window, qapp, me7, tmp_path):
    """With the per-element fits on, the strip's ticks are this file's own choice and the global default
    (mca_channels) stays; a change of the default leaves the file's own. The Preferences dialog showed and set the
    default until #738 Task 5b moved the ticks to the MCA tab's Data strip; it shows them no more."""
    w = _open(window, qapp, me7, tmp_path, select=False)
    sweep._select_scans(w, qapp, None)
    from PyQt5.QtWidgets import QPushButton
    w.findChild(QPushButton, 'mcaElementsCentrePushButton').click()
    qapp.processEvents()
    assert w.mcaChannels() == [1] and w.prefs['mca_channels'] == []
    assert not hasattr(w.buildPreferences(), 'prefMcaChannelBoxes')
    w.setPreference('mca_channels', [1, 3, 4, 5, 6, 7])                  # the default set elsewhere (a script)
    assert w.mcaChannels() == [1]                                         # the file keeps its own


@pytest.mark.gui
def test_with_the_recommended_method_the_sum_is_as_with_the_preference_off(window, qapp, me7, tmp_path, recorder):
    w = _open(window, qapp, me7, tmp_path, on=False)
    w.prefs['mca_fit_recommended'] = True
    out = {}
    out['off_calls'] = _fit(w, qapp)
    off = repr([list(r) for r in w.mcaIntData])
    w.setPreference('mca_elements', True)
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText('4600:5400')
    on_calls = _fit(w, qapp)
    assert 'fit_line_series_recommended' in out['off_calls'] and 'fit_line_series_recommended' in on_calls
    assert 'fit_elements_job' in on_calls                                 # fitbench's method runs beside it
    assert repr([list(r) for r in w.mcaIntData]) == off                   # the sum never changes
    d = w.mcaElementsData
    assert d is not None and len(d.frame) == 3 and np.isfinite(d.combined_I).all()
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_recipe_names_the_method_and_live_leaves_it_alone(fitted, qapp, recorder):
    from lss_core import workbook as workbookmod
    w = fitted['w']
    wb = workbookmod.Workbook(w.workbookPath())
    r = wb.results(kind='fluorescence elements')[0]
    assert r['recipe'].lstrip().startswith('#') and METHOD in r['recipe'] and '1,2,3,4,5,6,7' in r['recipe']
    w.remakeStale(wb, {r['id']: 'the series grew'})
    assert not w.remakeJobs
    assert any('not remade' in m and r['id'] in m for m in recorder.messages)


def _spec2(root):
    root = os.fspath(root)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    texts = []
    for sc in (1, 2):
        rows = np.column_stack([np.zeros(3), np.zeros(3), 0.01 + 0.005 * np.arange(3), np.ones(3), np.full(3, 1e5),
                                np.zeros(3)])
        t = synth.spec_scan(sc, 'm', ['H', 'K', 'L', 'Seconds', 'Monc', 'Vortex'], rows,
                            command='hklscan 0 0 0 0 0.01 0.02 2 1', image=False)
        head, body = t.split(chr(10), 1)
        texts.append(head + chr(10) + '#V vortex data:./vortex/m_%d_mca' % sc + chr(10) + body)
        me.write_mca_elements(os.path.join(root, 'vortex', 'm_%d_mca' % sc), npts=3, share=SHARE, name='m', scans=(sc,))
    return synth.write_spec(os.path.join(root, 'm'), texts)


@pytest.mark.gui
def test_the_cache_keeps_only_the_files_in_use(window, qapp, tmp_path):
    w = _open(window, qapp, _spec2(tmp_path), tmp_path, select=False)
    sweep._select_scans(w, qapp, [0])
    assert len(w.mcaElementsCache) == 1
    sweep._select_scans(w, qapp, [0, 1])
    assert len(w.mcaElementsCache) == 2
    sweep._select_scans(w, qapp, [1])
    assert len(w.mcaElementsCache) == 1 and list(w.mcaElementsCache)[0].endswith('m_2_mca')


# ---- #570 task 4b: fitbench's method in the window ------------------------------------------------------------------

DT = [1.0, 1.004, 1.012, 1.026, 1.0, 1.001, 1.02]


@pytest.mark.gui
def test_the_window_passes_the_dt_factors_and_none_where_an_element_is_absent(window, qapp, tmp_path, recorder):
    spec = _spec(tmp_path / 'dt', npts=3, missing=((1, 3),), dt_factors=DT)
    w = _open(window, qapp, spec, tmp_path)
    seen = []
    real = w.runInBackground
    w.runInBackground = lambda label, fn, *a, **k: (seen.append((fn.__name__, a)), real(label, fn, *a, **k))[1]
    try:
        w.mcaFitLinesPushButton.click()
        qapp.processEvents()
    finally:
        del w.runInBackground
    name, (spectra, total, options) = seen[-1]           # the second job: the sum was fitted first (seen[0])
    assert name == 'fit_elements_job' and sorted(spectra) == [1, 2, 3, 4, 5, 6, 7] and len(total) == 3
    assert spectra[3][1] is None and all(s is not None for s in spectra[2])
    dt = options['dt_factors']
    assert sorted(dt) == sorted(spectra)
    for e in dt:
        for p in range(3):
            if e == 3 and p == 1:
                assert np.isnan(dt[e][p])                     # absent: NaN here; fit_elements takes 1.0 (weight 0)
            else:
                assert dt[e][p] == pytest.approx(DT[e - 1], abs=1e-4), (e, p)
    d = w.mcaElementsData
    assert d is not None and d.method == METHOD and np.isfinite(d.combined_I).all()
    assert np.isfinite(d.total_I).all() and np.isnan(d.each[3]['I'][1]) and d.each[3]['words'][1] == ['absent']
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_result_lists_tooltips_show_fitbenchs_words(window, qapp, tmp_path, recorder):
    spec = _spec(tmp_path / 'words', npts=3, missing=((1, 3),))
    w = _open(window, qapp, spec, tmp_path)
    _fit(w, qapp)
    lw = w.ui.mcaDataListWidget
    assert lw.count() == 3
    tip = lw.item(1).toolTip()
    assert 'element 3: absent' in tip and METHOD in tip
    assert 'reduced χ² excess of the sum minus that of the elements' in tip
    assert 'element 3' not in lw.item(0).toolTip()
    assert recorder.exceptions == []


# ---- final review: the kept result only with the spectra it is of, nothing carried to another file, the saved
# selection kept --------------------------------------------------------------------------------------------------

def _now(w):
    """(the Elements page's point of the first selected spectrum, the result paired with the sum)."""
    return w.mcaElementsPoint(w.selectedMcaScanNums[0]), w.mcaElementsPaired()


def _int_labels(w):
    return [c.get_label() for c in w.ui.mcaIntPlotMplWidget.canvas.ax.containers]


@pytest.mark.gui
def test_other_elements_draw_none_of_the_kept_fits_and_the_same_ones_again_do(window, qapp, me7, tmp_path, recorder):
    """Final review I1: Fit lines with all seven, then Centre: the result kept is of the seven's sum."""
    from PyQt5.QtWidgets import QPushButton
    w = _open(window, qapp, me7, tmp_path)
    _fit(w, qapp)
    pt, paired = _now(w)
    assert pt is not None and paired is not None
    w.findChild(QPushButton, 'mcaElementsCentrePushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    assert w.mcaElementsData is not None                                  # kept in memory, not drawn
    assert _now(w) == (None, None)
    assert 'elements' in w.mcaElementsStale()                               # why, for the tooltips
    st = w.mcaCheckState()
    assert st['elements_at'](0) is None and 'elements' in st['elements_stale'](0)
    w.updateMcaIntPlot()
    assert not any(l == 'combined' or l.startswith('element') for l in _int_labels(w))
    ax = w.ui.mcaIntPlotMplWidget.canvas.ax
    assert 'fit lines again for these spectra' in [t.get_text() for t in ax.texts]
    assert 'elements' in w.ui.mcaIntPlotMplWidget.canvas.toolTip()
    # all seven again: the same spectra, the same values, so the kept result is of them again
    w.findChild(QPushButton, 'mcaElementsAllPushButton').click()
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    pt, paired = _now(w)
    assert pt is not None and paired is not None
    w.updateMcaIntPlot()
    assert 'combined' in _int_labels(w) and w.ui.mcaIntPlotMplWidget.canvas.toolTip() == ''
    assert recorder.exceptions == []


@pytest.mark.gui
def test_other_scans_or_changed_spectra_draw_none_of_the_kept_fits(window, qapp, tmp_path, recorder):
    """Final review I1: a result of scan 1 is not drawn for scans 1 and 2, nor over a spectrum whose values changed."""
    w = _open(window, qapp, _spec2(tmp_path), tmp_path, select=False)
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText('4600:5400')
    _fit(w, qapp)
    assert _now(w)[0] is not None and _now(w)[1] is not None
    n = w.selectedMcaScanNums[0]
    kept = w.nomMcaData[n]
    w.nomMcaData[n] = kept * 1.01                     # as another monitor or calibration would make it
    assert w.mcaElementsPoint(n) is None and 'spectrum %d has changed' % (n + 1) in w.mcaElementsStale(n)
    w.nomMcaData[n] = kept
    assert w.mcaElementsPoint(n) is not None
    sweep._select_scans(w, qapp, [0, 1])
    sweep._select_images(w, qapp, None)
    qapp.processEvents()
    assert w.mcaElementsData is not None and _now(w) == (None, None)
    assert 'scans' in w.mcaElementsStale()
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_new_file_starts_with_no_elements_read_or_fitted(window, qapp, tmp_path, recorder):
    """Final review I2: opening another SPEC file clears the per-element result and what was read for it."""
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir()
    b.mkdir()
    w = _open(window, qapp, _spec(a, name='fa'), a)
    _fit(w, qapp)
    assert w.mcaElementsData is not None and w.mcaElementsCache and w.mcaElementSpectra
    w = _open(w, qapp, _spec(b, name='fb', seed=5), b, select=False)
    assert w.mcaElementsData is None and w.mcaElementsCache == {} and w.mcaElementSpectra == {}
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_reopened_result_pairs_only_with_the_sum_of_its_own_file(window, qapp, tmp_path, recorder):
    """Final review I2 (the reviewer's probe 3): fit and save in A, fit in B, reopen A: B's sum is in memory, A's
    per-element result is restored, and the two are never shown, exported or saved side by side."""
    from lss_core import workbook as workbookmod
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir()
    b.mkdir()
    spec_a = _spec(a, name='fa')
    w = _open(window, qapp, spec_a, a)
    _fit(w, qapp)
    w.saveMcaToWorkbook()
    qapp.processEvents()
    a_book = w.workbookPath()
    saved = len(workbookmod.Workbook(a_book).results(kind='fluorescence elements'))
    assert saved == 1
    w = _open(w, qapp, _spec(b, name='fb', seed=5, energy=10.0), b)
    _fit(w, qapp)
    b_rows = [list(r) for r in w.mcaIntData]
    w = _open(w, qapp, spec_a, a)
    assert [list(r) for r in w.mcaIntData] == b_rows                      # the sum in memory is still B's
    assert w.mcaElementsData is not None                                  # A's, restored
    assert w.mcaElementsPaired() is None
    w.updateMcaIntPlot()
    assert not any(l == 'combined' or l.startswith('element') for l in _int_labels(w))
    recorder.save_name = str(a / 'mixed')
    w.ui.mcaExportIntPushButton.click()
    qapp.processEvents()
    assert os.path.exists(a / 'mixed_flu.txt')
    assert not os.path.exists(a / 'mixed_flu_combined.txt') and not os.path.exists(a / 'mixed_flu_elements.txt')
    w.saveMcaToWorkbook()
    qapp.processEvents()
    assert len(workbookmod.Workbook(a_book).results(kind='fluorescence elements')) == saved
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_reopened_result_of_the_sum_in_memory_is_drawn(window, qapp, me7, tmp_path, recorder):
    """Final review I2: the same file reopened, with the sum it was saved beside still in memory: it pairs."""
    w = _open(window, qapp, me7, tmp_path)
    _fit(w, qapp)
    before = w.mcaElementsData
    w.saveMcaToWorkbook()
    qapp.processEvents()
    w = _open(w, qapp, me7, tmp_path)
    back = w.mcaElementsData
    assert back is not None and back is not before and back.key is not None
    pt, paired = _now(w)
    assert paired is back and pt is not None
    assert pt['each'][4]['I'] == pytest.approx(before.each[4]['I'][0]) and pt['each'][4]['result'] is None
    w.updateMcaIntPlot()
    assert 'combined' in _int_labels(w)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_preference_turned_on_mid_session_applies_the_files_saved_selection(window, qapp, me7, tmp_path,
                                                                                  recorder):
    """Final review I3 (the reviewer's probe 4): the file's saved choice comes back when the preference is turned on
    with the file open, and the next save keeps it."""
    from PyQt5.QtWidgets import QCheckBox, QPushButton
    from lss_core import workbook as workbookmod
    w = _open(window, qapp, me7, tmp_path)
    w.findChild(QPushButton, 'mcaElementsCentrePushButton').click()
    w.findChild(QCheckBox, 'mcaShowRatioCheckBox').setChecked(True)
    qapp.processEvents()
    sweep._select_images(w, qapp, None)
    _fit(w, qapp)
    w.saveMcaToWorkbook()
    qapp.processEvents()
    assert workbookmod.read_settings(w.workbookPath())['mca_elements']['elements'] == [1]
    w.setPreference('mca_elements', False)
    qapp.processEvents()
    w = _open(w, qapp, me7, tmp_path, on=False)
    w.setPreference('mca_elements', True)
    qapp.processEvents()
    assert w.mcaElementsChosen == [1] and w.mcaChannels() == [1]
    assert w.mcaElementsView['show_ratio'] is True
    sweep._select_scans(w, qapp, None)
    assert [b.isChecked() for b in _boxes(w)] == [True] + [False] * 6
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText('4600:5400')
    _fit(w, qapp)
    w.saveMcaToWorkbook()
    qapp.processEvents()
    sec = workbookmod.read_settings(w.workbookPath())['mca_elements']
    assert sec['elements'] == [1] and sec['show_ratio'] is True
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_save_keeps_the_settings_keys_it_does_not_set(window, qapp, me7, tmp_path, recorder):
    """Final review I3: the 'mca_elements' section is merged on a save, never replaced."""
    from lss_core import workbook as workbookmod
    w = _open(window, qapp, me7, tmp_path)
    w.mcaSumAll()
    w.saveMcaToWorkbook()
    path = w.workbookPath()
    wb = workbookmod.Workbook(path)
    wb.set_settings('mca_elements', dict(wb.settings('mca_elements'), future_key='kept'))
    wb.save()
    w = _open(w, qapp, me7, tmp_path)
    w.mcaSumAll()
    w.saveMcaToWorkbook()
    sec = workbookmod.read_settings(path)['mca_elements']
    assert sec['future_key'] == 'kept' and 'show_sum' in sec
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_failure_of_fitbenchs_stage_keeps_the_sum(window, qapp, me7, tmp_path, recorder, monkeypatch):
    """Final review, minor 5: on the default path fitbench's stage fails; the sum is kept, as with the preference
    off, and the message names the per-element fits, not the Range."""
    w = _open(window, qapp, me7, tmp_path, on=False)
    _fit(w, qapp)
    off = repr([list(r) for r in w.mcaIntData])

    real = FE.fit_elements

    def boom(spectra, *a, **k):          # the elements' stage only: since #739 step 9b the sum is the engine's too
        if spectra:
            raise RuntimeError('fitbench refused')
        return real(spectra, *a, **k)
    monkeypatch.setattr(FE, 'fit_elements', boom)
    w = _open(w, qapp, me7, tmp_path)
    w.mcaIntData = []
    seen = len(recorder.messages)
    assert _fit(w, qapp) == ['fit_line_series', 'fit_elements_job']
    assert repr([list(r) for r in w.mcaIntData]) == off and w.mcaElementsData is None
    new = recorder.messages[seen:]
    assert any('per-element fits failed' in m and 'fitbench refused' in m and 'the sum is as it was fitted' in m
               for m in new), new
    assert not any('Range' in m or 'fitting process failed' in m for m in new), new
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_programming_error_in_fitbenchs_stage_reaches_the_excepthook(window, qapp, me7, tmp_path, recorder,
                                                                         monkeypatch):
    """#570 meta tabs, final review, important 1: a TypeError in the per-element job (outside fitbench's own stage,
    whose failures the core keeps as ``failed``) is not made a message, as before the meta tabs: it reaches the
    exception handler, so that the suite sees it."""
    from lss_core import procjob

    def boom(progress, *a, **k):
        raise TypeError('a bug, not a refusal')
    monkeypatch.setattr(procjob, 'fit_elements_job', boom)
    w = _open(window, qapp, me7, tmp_path)
    seen = len(recorder.messages)
    _fit(w, qapp)
    assert [t for t, v, tb in recorder.exceptions] == [TypeError], recorder.exceptions
    assert not any('per-element fits failed' in m for m in recorder.messages[seen:])
    recorder.exceptions.clear()


@pytest.mark.gui
def test_the_preference_off_lets_go_of_what_was_read(window, qapp, me7, tmp_path, recorder):
    """Final review, minor 6: what the per-element views read goes with the preference. Since #421 (the pile-up
    correction, on by default for the seven-element Xspress3X) the files are read per element whatever the
    preference, for the correction's rates, so the listed files' cache stays (before: emptied too); the views'
    spectra and files go, and the rates are the same with the preference on or off."""
    w = _open(window, qapp, me7, tmp_path)
    assert w.mcaElementsCache and w.mcaElementSpectra
    rates = dict(w.mcaRateSpectra)
    w.setPreference('mca_elements', False)
    qapp.processEvents()
    assert w.mcaElementSpectra == {} and w.mcaElementsFiles == []
    assert sorted(w.mcaRateSpectra) == sorted(rates) and w.mcaElementsCache
    assert recorder.exceptions == []


# ---- the elements after the sum (owner, 2026-12-10: "do the individual fits after the sum and sum fit results
# plotting") ---------------------------------------------------------------------------------------------------------

def _fit_watching(w, qapp, on_elements):
    """Fit lines with ``on_elements(label, a, k)`` called as the elements' job is started; its return value, if not
    None, replaces the job's result."""
    real = w.runInBackground

    def run(label, fn, *a, **k):
        if fn.__name__ == 'fit_elements_job':
            got = on_elements(label, a, k)
            if got is not None:
                return got
        return real(label, fn, *a, **k)
    w.runInBackground = run
    try:
        w.mcaFitLinesPushButton.click()
        qapp.processEvents()
    finally:
        del w.runInBackground


def test_the_preference_is_on_by_default():
    from lss_core import preferences
    assert preferences.DEFAULTS['mca_elements'] is True


@pytest.mark.gui
def test_the_sum_is_fitted_and_drawn_before_the_elements_are_fitted(window, qapp, me7, tmp_path, recorder):
    w = _open(window, qapp, me7, tmp_path)
    seen = {}

    def look(label, a, k):
        seen['rows'] = repr([list(r) for r in w.mcaIntData])
        seen['elements'] = w.mcaElementsData
        seen['sum_result'] = k.get('sum_result')
        seen['label'] = label
        seen['button'] = w.mcaFitLinesPushButton.text()
        seen['drawn'] = len(w.ui.mcaIntPlotMplWidget.canvas.ax.containers)
    _fit_watching(w, qapp, look)
    assert seen['rows'] == repr([list(r) for r in w.mcaIntData])     # the sum's rows were there already
    assert seen['elements'] is None and seen['drawn'] >= 1           # drawn, with no elements yet
    assert seen['sum_result'] is not None and seen['sum_result']['step'] > 0   # the sum is not fitted again
    assert seen['label'] == 'Fit lines' and seen['button'] == 'Stop fitting'   # the same button stops it
    assert w.mcaFitLinesPushButton.text() == 'Fit lines'
    assert w.mcaElementsData is not None and np.isfinite(w.mcaElementsData.combined_I).all()
    assert any('the sum is fitted and drawn; now the' in m for m in recorder.messages)
    assert recorder.exceptions == []


@pytest.mark.gui
@pytest.mark.parametrize('auto_save', [True, False])
def test_stopping_the_elements_keeps_the_sum(window, qapp, me7, tmp_path, recorder, auto_save):
    """#743 ruling 1 (main man's reading of the owner's words, 2026-12-20): a Stop in the elements' stage writes none
    of the elements and the sum is saved, as the notice says; with the automatic save off it says the sum is kept."""
    from lss_core import progress as progressmod
    w = _open(window, qapp, me7, tmp_path, on=False)
    _fit(w, qapp)
    off = repr([list(r) for r in w.mcaIntData])
    w = _open(w, qapp, me7, tmp_path)
    w.prefs['auto_save'] = auto_save
    w.prefs['mca_elements'] = True                             # the save's gate for the elements' own items
    saved, elements_saved = [], []
    real_save = w.saveToWorkbook

    def save(kind, items, **k):                                # the workbook's real save, watched
        saved.append((kind, [np.asarray(it['data'], float).copy() for it in items]))
        return real_save(kind, items, **k)
    w.saveToWorkbook = save
    real_el = w.saveMcaElementsToWorkbook
    w.saveMcaElementsToWorkbook = lambda *a, **k: (elements_saved.append(1), real_el(*a, **k))[1]

    def stop(label, a, k):
        raise progressmod.Cancelled()
    _fit_watching(w, qapp, stop)
    qapp.processEvents()                                       # the automatic save runs once the loop is idle
    assert repr([list(r) for r in w.mcaIntData]) == off and w.mcaElementsData is None
    word = 'saved' if auto_save else 'kept'
    n = len(w.mcaLineFits[2])
    assert ('Fit lines: the per-element fits were stopped at 0 of %d; they are not saved, and the sum is %s.'
            % (n, word)) in recorder.messages
    if auto_save:                                              # the sum's rows are written, and no elements
        assert [k for k, _d in saved] == ['fluorescence']
        assert np.array_equal(saved[0][1][0][:, :len(w.mcaIntData[0])], np.asarray(w.mcaIntData, float),
                              equal_nan=True)
    else:
        assert saved == []
    assert elements_saved == [] and w.mcaElementsPaired() is None
    assert w.mcaFitLinesPushButton.text() == 'Fit lines'
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_sum_is_said_kept_where_no_save_follows(window, qapp, me7, tmp_path, recorder):
    """#743 ruling 1: the elements' stopped words say "the sum is kept", not "saved", where no automatic save writes
    it: the workbook's write access held by another reader, or no SPEC file open."""
    import types
    w = _open(window, qapp, me7, tmp_path)
    w.prefs['auto_save'] = True
    assert w.mcaSumSavedWord() == 'saved'
    w.readerLock = types.SimpleNamespace(writable=False)
    assert w.mcaSumSavedWord() == 'kept'
    w.readerLock = None
    w.specFileName = ''
    assert w.mcaSumSavedWord() == 'kept'
    assert recorder.exceptions == []


@pytest.mark.gui
def test_elements_of_rows_replaced_meanwhile_are_dropped(window, qapp, me7, tmp_path, recorder):
    w = _open(window, qapp, me7, tmp_path)
    real = w.runInBackground

    from lss_core import procjob

    def other_rows(label, a, k):
        out = real(label, procjob.fit_elements_job, *a, **k)
        w.mcaIntData = [list(r) for r in w.mcaIntData]       # a Sum All or a merge while the elements ran
        return out
    _fit_watching(w, qapp, other_rows)
    assert w.mcaElementsData is None
    assert any('per-element fits are dropped' in m for m in recorder.messages)
    assert recorder.exceptions == []
