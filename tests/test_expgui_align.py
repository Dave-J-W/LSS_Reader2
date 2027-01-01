"""The experiment layout's Alignment & beam experiment, functional (#399; the owner, 2026-12-10: every experiment of the
layout functional, Alignment first, "numbers only ... with no pass or fail verdict"). Its four pages (expgui/align.py)
share one model whose every number is an lss_core call: what a page shows must be what a script gets
(``Experiment.curve(..., fit=True)``, ``peaks.fit_super_gaussian``, ``Experiment.beam_height`` / ``beam_width``,
``lss_core.alignment``'s g_l2, g_l3 and absorber ratio), saved once into the workbook in the output folder (never beside
the data), the session's heights drawn from ``lss_core.timeline``, and the saved curves compared from the workbook."""
import dataclasses
import os
import re
import shutil
import threading
import time

import numpy as np
import pytest

from expgui import align as A
from expgui import base

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
SH_SCANS = [4, 5, 10, 13]                 # NX's sample-height scans (a2scan sh ... oh ...), all at one incidence
VERDICT = re.compile(r'\b(pass(ed|es)?|fail(ed|s)?|ok)\b|(?<![\d.])65(?![\d.])', re.I)


def _settle(qapp, model=None, t=60):
    """Run the event loop until no worker is in flight (they report through queued signals)."""
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if (model is None or not model.running) and not base._LIVE:
            break
    qapp.processEvents()


def _model(qapp, spec, out, scans):
    m = A.AlignModel()
    m.open(spec, out, [])
    m.select(scans)
    assert m.reduce()
    _settle(qapp, m)
    assert m.error is None and m.current()
    return m


def _window(qapp, spec, out_dir, hierarchy='experiment'):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, spec, hierarchy, out_dir)
    w.timer.stop()
    w.show()
    _settle(qapp, w.refl)
    return w


QZS = (0.02, 0.05, 0.08)                  # the three sh scans' incidences, as Qz in their #Q lines
SH_OFFSET, SH_LENGTH = -1.0, 180.0         # their peaks sit at offset - length sin(alpha); the headers' g_l2 is 200


def _three_angle_spec(folder):
    """A SPEC file with three sample-height scans (ascan sh) at three incidences: Q and Wavelength in each header
    (synth's #Q and #W), a Gaussian beam profile (FWHM 0.1 mm) at offset - length sin(alpha), Pilatus / Monc."""
    import synth
    from lss_core import alignment
    os.makedirs(folder)
    texts = []
    for k, qz in enumerate(QZS, start=1):
        alpha = alignment.incidence_deg({'Q': [0, 0, qz], 'Wavelength': synth.WAVELENGTH})
        c = SH_OFFSET - SH_LENGTH * np.sin(np.radians(alpha))
        x = c + np.linspace(-0.3, 0.3, 31)
        y = np.round(10 + 2000 * np.exp(-0.5 * ((x - c) / (0.1 / 2.3548)) ** 2))
        rows = np.column_stack([x, x * 0 + qz, x * 0 + 1.0, x * 0 + 1e5, y])
        texts.append(synth.spec_scan(k, 'angles', ['sh', 'L', 'Seconds', 'Monc', 'Pilatus'], rows,
                                     command='ascan sh %.5f %.5f 30 1' % (x[0], x[-1]), image=False))
    return synth.write_spec(os.path.join(folder, 'angles'), texts)


def _absorber_spec(folder):
    """A SPEC file with one absorber scan: Pilatus falls by 2.5 per foil, Monc and Seconds constant."""
    import synth
    x = np.arange(6.0)
    counts = np.round(2.0e6 / 2.5 ** x)
    rows = np.column_stack([x, x * 0 + 1.0, x * 0 + 1e5, counts])
    os.makedirs(folder)
    return synth.write_spec(os.path.join(folder, 'absorbers'), [synth.spec_scan(
        1, 'absorbers', ['Absorber', 'Seconds', 'Monc', 'Pilatus'], rows, command='ascan absorber 0 5 5 1',
        image=False)])


# ---------------------------------------------------------------- the model is the script

@needs_nx
def test_the_model_equals_the_script_and_saves_once_in_the_output_folder(qapp, recorder, tmp_path):
    from lss_core import live, workbook
    from lss_core.experiment import Experiment
    from lss_core.fitcore import peaks
    out = str(tmp_path / 'out')
    m = _model(qapp, NX, out, SH_SCANS)
    exp = Experiment(NX)
    r = m.result
    assert sorted(r.curves) == SH_SCANS and not r.failed
    for n in SH_SCANS:
        cols = list(exp.scans[n].columns)
        want = exp.curve(n, cols[0], cols[-1], monitor='Monc', monitor_gain=True, per_photon=False, fit=True,
                         absorbers_out=True)          # #921: the layout's default, the absorbers out
        got = r.curves[n]
        assert r.columns[n] == (cols[0], cols[-1], 'Monc')             # the SpecPlot's default x and y, over Monc
        for a in ('x', 'y', 'err'):
            assert np.array_equal(getattr(got, a), getattr(want, a), equal_nan=True)
        assert got.columns == want.columns
        f, wf = r.fits[n], want.fit
        assert getattr(f, 'kind', '') == getattr(wf, 'kind', '') and f.ok == wf.ok
        if wf.peaks:
            assert f.peaks[0].centre == wf.peaks[0].centre and f.peaks[0].fwhm == wf.peaks[0].fwhm
        # the half-cut beam size: the super-Gaussian of drawHeightScanFit, on the curve as drawn
        assert peaks.is_height_scan(exp.scans[n].command)
        sg = peaks.fit_super_gaussian(want.x, want.y, sigma=want.err if np.all(want.err > 0) else None)
        assert r.height[n].ok == sg.ok and (not sg.ok or r.height[n].fwhm == sg.fwhm)
    assert any(r.height[n].ok for n in SH_SCANS)
    assert r.beam_height.height_mm == exp.beam_height(SH_SCANS).height_mm
    assert r.beam_height.source == 'height scans'
    assert r.beam_width.width_mm == exp.beam_width([]).width_mm       # no S1 slit scan on show: the default
    # saved by itself once, in the output folder and not beside the data (rule 7), each curve with its recipe
    path = m.workbook_path()
    assert os.path.dirname(path) == out and os.path.exists(path)
    assert not any(f.endswith('.xlsx') for f in os.listdir(os.path.dirname(NX)))
    rows = workbook.Workbook(path).results(kind='scan')
    assert len(rows) == len(SH_SCANS)
    rid = m.last_saved
    assert rid and m.save(auto=True) == rid
    m.saved_keys.clear()                                              # even asked again: the same content is kept once
    m.save(auto=True)
    assert len(workbook.Workbook(path).results(kind='scan')) == len(SH_SCANS)
    for row in rows:
        call = live.parse(row['recipe'])
        assert call.method == 'curve' and call.kwargs['fit'] is True and call.kwargs['monitor'] == 'Monc'
    # a recipe remakes the curve it was saved with
    n = SH_SCANS[1]
    row = next(x for x in rows if str(x['scans']) == str(n))
    _call, again, used, _pts = live.remake(row['recipe'], [n], exp)
    assert used == [n]
    c = r.curves[n]
    assert np.allclose(np.column_stack((again.x, again.y, again.err)), np.column_stack((c.x, c.y, c.err)),
                       rtol=1e-12, atol=0, equal_nan=True)
    # log y changes the drawing, not the result
    m.settings['log'] = True
    assert m.current()
    # Export: each curve as text, with its columns
    os.makedirs(str(tmp_path / 'exp'))
    paths = m.export(str(tmp_path / 'exp' / 'run'))
    assert len(paths) == len(SH_SCANS) and all(os.path.exists(p) for p in paths)
    with open(paths[0], encoding='utf-8') as fh:
        assert fh.readline().startswith('# Sample_H')
    assert recorder.exceptions == []


def test_on_the_dataset_the_sh_scan_is_the_script_and_a_missing_column_is_said(qapp, recorder, dataset, tmp_path):
    from lss_core.experiment import Experiment
    m = _model(qapp, dataset, str(tmp_path / 'out'), [3, 4])
    r = m.result
    want = Experiment(dataset).curve(4, 'sh', 'Apex2', monitor='Monc', monitor_gain=True, per_photon=False, fit=True)
    assert np.array_equal(r.curves[4].y, want.y) and r.fits[4].peaks[0].centre == want.fit.peaks[0].centre
    assert 3 in r.failed and 3 not in r.curves                        # a scan without columns: said, the others go on
    m.settings['monitor'] = 'NoSuchColumn'
    m.reduce()
    _settle(qapp, m)
    assert 'NoSuchColumn' in str(m.result.failed[4])
    assert recorder.exceptions == []


# ---------------------------------------------------------------- g_l2, g_l3, the absorber ratio

@needs_nx
def test_per_photon_without_the_dark_rate_reaches_the_curves_and_their_recipe():
    """#961 batch B: the Monitors tab's "Per photon: subtract Monc's dark rate" unticked reaches Alignment's curves.
    The old keywords cannot say it, so the page passes the PreReduction itself and its recipe names it, which remakes
    the curve; until then the curves kept the dark rate subtracted while the norm badge read "no dark rate" (NX scan 7
    5.9e-4 high; scan 3, whose Monc counts about 100 per second, a per-photon factor twice as large). At the default the
    recipe reads as before."""
    from expgui import divide as D
    from lss_core import live
    from lss_core.experiment import Experiment
    from lss_core.prereduce import PreReduction
    exp = Experiment(NX)
    value = D.stored({'by': 'photons', 'photons_dark': False})
    st = dict(A.DEFAULTS, divide=D.for_experiment(value, 'alignment'), **D.pre(value).curve_kw())   # as the window
    r = A.align_job(exp, [3, 7], st)
    off = PreReduction(by='photons', photons_dark=False)
    for n in (3, 7):
        x, y, mon = r.columns[n]
        c, want = r.curves[n], exp.curve(n, x, y, pre=off, fit=True)
        kept = exp.curve(n, x, y, pre=PreReduction(by='photons'), fit=True)        # the dark rate subtracted
        assert mon == 'Monc' and c.provenance.pre == off
        assert [f.photons for f in c.provenance.rows] == [f.photons for f in want.provenance.rows]
        assert all(f.photons < g.photons for f, g in zip(c.provenance.rows, kept.provenance.rows))
        assert np.array_equal(c.y, want.y, equal_nan=True) and np.array_equal(c.err, want.err, equal_nan=True)
        recipe = A.script_line(n, x, y, st)
        assert recipe.endswith(", pre=PreReduction(by='photons', photons_dark=False))"), recipe
        _call, again, _used, _pts = live.remake(recipe, [n], exp)
        assert np.array_equal(again.y, c.y, equal_nan=True) and again.provenance.pre == off
    assert np.all(r.curves[7].y < kept.y)                                           # scan 7: finite, and lower
    assert A.divide_text(st) == 'Monc per photon, no dark rate · absorbers out'
    assert 'pre=' not in A.script_line(7, 'L', 'Pilatus', dict(A.DEFAULTS))          # the default: as before
    assert 'pre=' not in A.script_line(7, 'L', 'Pilatus', dict(st, divide=D.stored({'by': 'photons'})))


@needs_nx
def test_g_l2_needs_two_angles_and_says_so_on_the_page(qapp, recorder, tmp_path):
    m = _model(qapp, NX, str(tmp_path / 'out'), SH_SCANS)
    scans, alpha, centres, g_l2, _g_l3, left = m.geometry_inputs()
    assert len(set(alpha)) == 1                                       # NX's sh scans: one incidence
    assert set(scans) | set(left) == set(SH_SCANS)
    with pytest.raises(ValueError, match='different incident angles'):
        m.geometry('g_l2')
    page = A.ReducePage(m)
    page.g_l2Button.click()
    assert page.toolText.toPlainText().startswith('g_l2 not fitted: at least two scans at different incident angles')
    page.absButton.click()                                            # and no absorber scan on show
    assert page.toolText.toPlainText().startswith('Absorber ratio not fitted: no absorber scan on show')
    assert recorder.exceptions == []


@needs_nx
def test_g_l2_and_g_l3_equal_the_core_on_synthetic_centres_and_angles(qapp, recorder, tmp_path, monkeypatch):
    from lss_core import alignment
    scans = [5, 10, 13]                                               # each with a fitted centre
    m = _model(qapp, NX, str(tmp_path / 'out'), scans)
    angles = {id(m.exp.scans[n].parameters): a for n, a in zip(scans, (0.1, 0.25, 0.4))}
    monkeypatch.setattr(alignment, 'incidence_deg', lambda p: angles[id(p)])
    offset, length = -2.0, 1180.0
    for n in scans:                                                   # centres on the line, before the 3-decimal round
        f = m.result.fits[n]
        a = angles[id(m.exp.scans[n].parameters)]
        f.peaks[0] = dataclasses.replace(f.peaks[0], centre=offset - length * np.sin(np.radians(a)))
    used, alpha, centres, g_l2, g_l3, left = m.geometry_inputs()
    assert used == scans and not left
    assert centres == [float(format(m.result.fits[n].peaks[0].centre, '.3f')) for n in scans]
    want = alignment.fit_g_l2(alpha, centres, g_l2)
    got = m.geometry('g_l2')
    assert (got.offset, got.length) == (want.offset, want.length)
    assert got.length == pytest.approx(length, rel=1e-3)
    want3 = alignment.fit_g_l3(alpha, centres, g_l2, g_l3)
    got3 = m.geometry('g_l3')
    assert (got3.offset, got3.length) == (want3.offset, want3.length)
    page = A.ReducePage(m)
    page.g_l2Button.click()
    text = page.toolText.toPlainText().splitlines()
    assert text[:3] == [':Old Values:', '-----------------------------------------', 'Scan \t Alpha \t Sh Nom \t Sh Cen '
                                                                                     '\t N-C']
    assert text[3].startswith('5 \t 0.10000 ')                       # the scan number itself
    assert 'new g_l2\t= %.3f' % want.length in text and 'offset\t= %.3f' % want.offset in text
    assert 'old g_l2\t= %.3f' % g_l2[0] in text
    ax = page.figT.axes[0]
    assert len(ax.lines) == 2 and ax.get_xlabel() == 'Alpha [Degrees]'
    page.g_l3Button.click()
    assert 'new (g_l2-g_l3)\t= %.3f' % want3.length in page.toolText.toPlainText().splitlines()
    assert recorder.exceptions == []


def test_g_l2_end_to_end_on_three_sh_scans_at_three_incidences(qapp, recorder, tmp_path):
    """M3 of the review: the angles from the headers (Q, Wavelength) and the centres from the curves' fits, nothing
    substituted, against alignment.fit_g_l2 on the same inputs."""
    from lss_core import alignment
    from lss_core.experiment import Experiment
    spec = _three_angle_spec(str(tmp_path / 'data'))
    m = A.AlignModel()
    m.open(spec, str(tmp_path / 'out'), [])
    assert [s['label'] for s in m.series] == ['S# 1 · sh', 'S# 2 · sh', 'S# 3 · sh']
    m.select([1, 2, 3])
    m.reduce()
    _settle(qapp, m)
    exp = Experiment(spec)
    alpha = [alignment.incidence_deg(exp.scans[n].parameters) for n in (1, 2, 3)]
    assert len(set(alpha)) == 3
    centres = []
    for n in (1, 2, 3):
        f = exp.curve(n, 'sh', 'Pilatus', monitor='Monc', monitor_gain=True, per_photon=False, fit=True).fit
        assert f.peaks
        centres.append(float(format(f.peaks[0].centre, '.3f')))
    g_l2 = [exp.scans[n].parameters['g_l2'] for n in (1, 2, 3)]
    used, a, c, g, _g3, left = m.geometry_inputs()
    assert (used, a, c, g, left) == ([1, 2, 3], alpha, centres, g_l2, {})
    want = alignment.fit_g_l2(alpha, centres, g_l2)
    page = A.ReducePage(m)
    page.g_l2Button.click()
    got = m.last_tool[1]
    assert (got.offset, got.length) == (want.offset, want.length)
    assert got.length == pytest.approx(SH_LENGTH, rel=1e-2) and got.offset == pytest.approx(SH_OFFSET, abs=1e-2)
    assert g_l2[0] == 200.0 and 'old g_l2\t= 200.000' in page.toolText.toPlainText().splitlines()
    assert 'new g_l2\t= %.3f' % want.length in page.toolText.toPlainText().splitlines()
    assert recorder.exceptions == []


@needs_nx
def test_save_is_off_while_a_change_waits_and_a_save_meanwhile_keeps_its_recipe(qapp, recorder, tmp_path):
    """I1 of the review, measured there on NX S# 5: "/ photon" ticked, then Save before the re-reduce lands. Since
    #921's second round per photon is the global normalisation's (the norm badge), which the window puts in the
    model's settings as here."""
    from lss_core import live, workbook
    from lss_core.experiment import Experiment
    from expgui import divide as D
    m = _model(qapp, NX, str(tmp_path / 'out'), [5])
    page = A.ReducePage(m)
    assert page.saveButton.isEnabled()
    m.settings.update(D.pre({'by': 'photons'}).curve_kw())          # a change waiting, as the old tick left one
    m.settingsChanged.emit()
    assert not m.current() and not page.saveButton.isEnabled()
    from views import addendumtip       # the stale words keep the pointer to the Save entry (tranche 4a)
    assert page.saveButton.toolTip().startswith(base.SAVE_STALE_TIP + addendumtip.SEP)
    assert page.saveButton.property('addendum') == 'specplot.save'
    assert m.reduce()
    rid = m.save(auto=False)                                          # before the reduction lands
    wb = workbook.Workbook(m.workbook_path())
    row = next(r for r in wb.results(kind='scan') if r['id'] == rid)
    assert 'per_photon=False' in row['recipe']
    _c, again, _u, _p = live.remake(row['recipe'], [5], Experiment(NX))
    saved = np.asarray(wb.data(rid), float)                           # its recipe remakes its data (task 4b)
    assert saved.shape[0] == len(again.y)
    assert np.allclose(saved[:, :3], np.column_stack((again.x, again.y, again.err)), rtol=1e-12, atol=0,
                       equal_nan=True)
    _settle(qapp, m)
    assert m.current() and page.saveButton.isEnabled()
    rows = workbook.Workbook(m.workbook_path()).results(kind='scan')
    assert len(rows) == 3                                             # made, saved by hand, the per-photon one
    assert 'per_photon=True' in next(r for r in rows if r['id'] == m.last_saved)['recipe']
    assert recorder.exceptions == []


@needs_nx
def test_a_scan_that_raises_is_said_in_its_row_and_the_others_stand(qapp, recorder, tmp_path, monkeypatch):
    m = A.AlignModel()
    m.open(NX, str(tmp_path / 'out'), [])
    real = m.exp.curve

    def curve(n, *a, **k):
        if int(n) == 4:
            raise RuntimeError('a reader fault')
        return real(n, *a, **k)
    monkeypatch.setattr(m.exp, 'curve', curve)
    m.select([4, 5])
    m.reduce()
    _settle(qapp, m)
    assert m.error is None and isinstance(m.result.failed[4], RuntimeError) and 5 in m.result.curves
    page = A.ReducePage(m)
    assert [page.fitTable.item(0, c).text() for c in range(2)] == ['S# 4', 'not made']
    assert page.fitTable.item(0, 1).toolTip() == 'a reader fault'
    assert page.fitTable.item(1, 1).text() == getattr(m.result.fits[5], 'kind', '')
    assert recorder.exceptions == []


def test_the_provenance_line_names_the_settings_the_result_was_made_with(qapp, recorder, dataset, tmp_path):
    """M2 of the final review: after "/ photon" was ticked, the line read "/ Monc per photon … settings changed
    since" above the curve normalised by the gain."""
    from expgui import divide as D
    m = _model(qapp, dataset, str(tmp_path / 'out'), [4])
    page = A.ReducePage(m)
    assert '/ Monc × gain' in page.provenanceLabel.text()
    m.settings.update(D.pre({'by': 'photons'}).curve_kw())          # #921: per photon, the global normalisation's
    m.settingsChanged.emit()
    text = page.provenanceLabel.text()
    assert '/ Monc × gain' in text and 'per photon' not in text and 'settings changed since' in text
    m.reduce()
    _settle(qapp, m)
    text = page.provenanceLabel.text()
    assert '/ Monc per photon' in text and 'settings changed since' not in text
    assert recorder.exceptions == []


def test_compare_ticks_belong_to_their_file(qapp, recorder, dataset, tmp_path):
    """M6 of the review: workbook ids start again in every workbook, so ticks and the ids seen are reset when
    another file opens."""
    other = str(tmp_path / 'b' / 'other_run')
    os.makedirs(os.path.dirname(other))
    shutil.copy(dataset, other)
    m = _model(qapp, dataset, str(tmp_path / 'out'), [4])
    page = A.ComparePage(m)
    assert [e.rid for e in page.entries] == ['R0001'] and page.ticked_ids() == ['R0001']
    page.list.item(0).setCheckState(0)                                # Qt.Unchecked
    m.open(other, str(tmp_path / 'out_b'), [])
    m.select([4])
    m.reduce()
    _settle(qapp, m)
    assert [e.rid for e in page.entries] == ['R0001'] and page.ticked_ids() == ['R0001']    # new to this file
    assert recorder.exceptions == []


def test_the_absorber_ratio_is_the_core_fit_of_the_column_on_show(qapp, recorder, tmp_path):
    from lss_core import alignment
    from lss_core.experiment import Experiment
    spec = _absorber_spec(str(tmp_path / 'data'))
    m = _model(qapp, spec, str(tmp_path / 'out'), [1])
    c = Experiment(spec).scans[1].columns
    want = alignment.fit_absorber_ratio(c['Absorber'], c['Pilatus'], c['Monc'], c['Seconds'])
    got = m.absorber_ratio()
    assert (got.ratio, got.source, got.dead) == (want.ratio, want.source, want.dead)
    assert got.ratio == pytest.approx(2.5, rel=1e-3)
    page = A.ReducePage(m)
    page.absButton.click()
    assert page.toolText.toPlainText().splitlines() == A.absorber_lines(1, want)
    assert page.toolText.toPlainText().splitlines()[1] == 'Absorber Ratio:\t%s' % want.ratio
    assert recorder.exceptions == []


# ---------------------------------------------------------------- the pages in the window

@needs_nx
def test_every_page_builds_and_draws(qapp, recorder, tmp_path):
    from expgui import window as W
    assert W.EXPERIMENT_MODULES['alignment'] == 'expgui.align'
    spec = str(tmp_path / '20260923')
    shutil.copy(NX, spec)                             # never read sample_data in place from a window (rule 7)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        assert W.functional_names(w.modules) == ('Reflectivity, GID, Fluorescence, GIXOS & diffuse, GISAXS and '
                                                 'Alignment & beam are')
        m = w.models['alignment']
        assert isinstance(m, A.AlignModel)
        # the file's own alignment scans listed after the routed series (none on NX): its sh scans, one each; the
        # GID detector scans and the burns not; the window put the fullest (the first) on show
        assert [s['label'] for s in m.series] == ['S# %d · sh' % n for n in SH_SCANS]
        assert m.scans == [SH_SCANS[0]]
        for st, cls in A.PAGES.items():
            assert isinstance(w.pages[('alignment', st)], cls)
            assert w.pages[('alignment', st)].objectName() == 'align%sPage' % st.capitalize()
        # the scans picked in the Data dock (the one selector since the owner's "Dock only, wider"), on the Raw page
        w.goto('alignment', 'raw')
        qapp.processEvents()
        raw = w.pages[('alignment', 'raw')]
        w.scanList.show_selection(SH_SCANS)
        assert w.scanList.selected_scans() == SH_SCANS
        w.scans_chosen(w.scanList.selected_scans())                    # what the list sends once the selection settles
        _settle(qapp, m)
        assert w.cell_shown()[0] == 'alignment'
        assert m.scans == SH_SCANS and m.result is not None and m.last_saved
        ax = raw.fig.axes[0]
        assert len(ax.containers) == len(SH_SCANS)                    # one error bar set per scan
        # #921: what y is divided by is the global normalisation's (the norm badge): nothing, then Monc again
        first = m.last_saved
        w.divide_changed({'by': 'none'})
        _settle(qapp, m)
        assert m.current() and m.settings['monitor'] is None and m.last_saved != first
        red = w.pages[('alignment', 'reduce')]
        assert red.columns.divideLabel.text().startswith('nothing (counts)')   # the pages' lines follow
        assert raw.columns.divideLabel.text() == red.columns.divideLabel.text()
        w.divide_changed(None)
        _settle(qapp, m)
        # Reduce & fit: the table, the half-cut size, the beam, the fits and residuals, numbers only
        w.goto('alignment', 'reduce')
        qapp.processEvents()
        assert red.fitTable.rowCount() == len(SH_SCANS)
        kinds = [red.fitTable.item(k, 1).text() for k in range(len(SH_SCANS))]
        from lss_core.experiment import Experiment
        core = Experiment(spec)
        for k, n in enumerate(SH_SCANS):                              # the numbers on the page are the core's
            cols = list(core.scans[n].columns)
            f = core.curve(n, cols[0], cols[-1], monitor='Monc', monitor_gain=True, per_photon=False, fit=True,
                           absorbers_out=True).fit                    # #921: the layout's default
            assert kinds[k] == getattr(f, 'kind', '')
            if f.peaks:
                p = f.peaks[0]
                cells = [red.fitTable.item(k, c).text() for c in range(2, 6)]
                assert cells == [A._pm(p.centre, p.centre_err), A._pm(p.fwhm, p.fwhm_err),
                                 A._pm(p.height, p.height_err), '%.3g' % f.chi2_dof]
        assert 'half-cut' in red.heightLabel.text() and 'µm' in red.heightLabel.text()
        assert red.beamLabel.text().startswith('beam height %.4g mm (height scans)' % m.result.beam_height.height_mm)
        assert red.figF.axes[0].lines and red.figR.axes[0].lines
        red.g_l2Button.click()
        red.absButton.click()
        texts = [lab.text() for lab in red.findChildren(base.QLabel)]
        texts += [red.fitTable.item(r, c).text() for r in range(red.fitTable.rowCount())
                  for c in range(red.fitTable.columnCount())]
        texts.append(red.toolText.toPlainText())
        bad = [t for t in texts if VERDICT.search(re.sub(r'<[^>]+>', ' ', t))]
        assert bad == []                                              # no verdict, no threshold
        # Dynamics: the session's timeline, made in the background
        w.goto('alignment', 'dynamics')
        dyn = w.pages[('alignment', 'dynamics')]
        dyn.runButton.click()
        _settle(qapp)
        tl, rate = dyn.timeline
        assert len(tl.heights) == len(SH_SCANS) and tl.of_kind('set-zero')
        ah = dyn.figH.axes[0]
        assert ah.containers and ah.lines                             # the centres, the set sh 0 line(s)
        assert dyn.figM.axes[0].lines
        # Compare: what Reduce saved, listed; the ratio of a curve to the same curve is 1
        red.saveButton.click()                                        # a second version of each, the same data
        w.goto('alignment', 'compare')
        cmp_ = w.pages[('alignment', 'compare')]
        cmp_.refresh()
        assert len(cmp_.entries) >= 2 * len(SH_SCANS)
        same = [k for k in range(cmp_.list.count()) if cmp_.entries[k].scans == [SH_SCANS[1]]]
        pair = (same[0], same[-1])                                    # made over Monc, then saved again by hand
        assert np.array_equal(cmp_.entries[pair[0]].data, cmp_.entries[pair[1]].data, equal_nan=True)
        for k in range(cmp_.list.count()):
            cmp_.list.item(k).setCheckState(2 if k in pair else 0)    # Qt.Checked
        (_e, _x, ratio, _s), = cmp_.ratios()
        assert np.isfinite(ratio).any() and np.allclose(ratio[np.isfinite(ratio)], 1.0)
        assert cmp_.figC.axes[0].containers                           # the fitted centres
        for st in A.PAGES:
            w.goto('alignment', st)
            qapp.processEvents()
            assert w.cell_shown() == ('alignment', st) and w.pages[('alignment', st)].isVisible()
    finally:
        base.wait_workers()
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


@needs_nx
def test_a_timeline_of_a_file_closed_meanwhile_is_dropped(qapp, recorder, dataset, tmp_path, monkeypatch):
    gate = threading.Event()
    real = A.timeline_job

    def slow(exp):
        gate.wait(30)
        return real(exp)
    monkeypatch.setattr(A, 'timeline_job', slow)
    m = A.AlignModel()
    m.open(NX, str(tmp_path / 'out'), [])
    page = A.DynamicsPage(m)
    page.run()
    assert page.running
    m.open(dataset, str(tmp_path / 'out2'), [])                      # another file while it runs
    gate.set()
    _settle(qapp)
    assert page.timeline is None and not page.running
    page.run()                                                         # this file's own: kept
    _settle(qapp)
    assert page.timeline is not None and page.drawn_for is m.exp
    assert recorder.exceptions == []


def test_a_fit_arriving_after_its_window_closed_is_dropped_quietly(qapp, recorder, dataset, tmp_path, monkeypatch):
    """M9 of the final review (the spec's public test for every experiment): the window closed and deleted while an
    Alignment fit runs; the model goes with it, and the worker's result finds nobody."""
    from PyQt5 import sip
    gate = threading.Event()
    real = A.align_job

    def held(exp, scans, st):
        gate.wait(30)
        return real(exp, scans, st)
    monkeypatch.setattr(A, 'align_job', held)
    spec = str(tmp_path / 'run')
    shutil.copy(dataset, spec)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    m = w.models['alignment']
    m.select([4])
    assert m.reduce() and m.running and base._LIVE                    # in flight, held
    w.close()
    sip.delete(w)                                                     # the window goes, its model with it
    assert sip.isdeleted(m)
    gate.set()
    base.wait_workers()
    qapp.processEvents()
    assert recorder.exceptions == []


def test_a_file_without_scans_opens_every_alignment_page_empty(qapp, recorder, tmp_path):
    """M9 of the final review (the spec's public test for every experiment): a file with no scans opens, every
    Alignment page says what to do, and nothing raises (the session's timeline included)."""
    bad = tmp_path / 'not_spec'
    bad.write_bytes(b'\x00\x01 not a SPEC file')
    w = _window(qapp, str(bad), str(tmp_path / 'out'))
    try:
        m = w.models['alignment']
        assert m.exp is not None and m.series == [] and m.scans == [] and m.result is None
        assert m.all_scans() == [] and not m.ensure() and not m.reduce()
        for st in A.PAGES:
            w.goto('alignment', st)
            qapp.processEvents()
            assert w.pages[('alignment', st)].isVisible()
        raw, red = w.pages[('alignment', 'raw')], w.pages[('alignment', 'reduce')]
        assert raw.status.text().startswith('Choose scans') and red.status.text().startswith('Choose scans')
        assert not red.saveButton.isEnabled()
        assert w.pages[('alignment', 'compare')].status.text().startswith('Nothing saved yet')
        dyn = w.pages[('alignment', 'dynamics')]
        dyn.runButton.click()
        _settle(qapp)
        assert not dyn.running and dyn.status.text()                  # its sentence, whatever the timeline says
    finally:
        base.wait_workers()
        w.close()
        w.deleteLater()
    assert recorder.exceptions == []


# ---------------------------------------------------------------- the core helpers the pages use

def test_the_linear_ratio_of_a_curve_to_itself_is_one_and_nan_outside_the_overlap():
    from lss_core import compare
    x = np.linspace(0, 1, 11)
    a = np.column_stack([x, 2 + x, 0.1 + 0 * x])
    _q, r, s = compare.linear_ratio(a, a)
    assert np.allclose(r, 1.0) and np.all(np.isfinite(s))
    b = np.column_stack([x[::-1] * 0.5 + 0.5, 4 + 2 * (x[::-1] * 0.5 + 0.5), 0 * x + 0.2])   # unsorted, x in 0.5..1
    q, r, _s = compare.linear_ratio(a, b)
    assert np.array_equal(q, x)
    assert np.all(np.isnan(r[x < 0.5])) and np.allclose(r[x >= 0.5], 2.0)
    _q, r, s = compare.linear_ratio(a[:, :2], a[:, :2])
    assert np.allclose(r, 1.0) and np.all(np.isnan(s))                   # no errors: no σ


@needs_nx
def test_monc_per_second_is_monc_over_seconds_point_by_point():
    from lss_core import timeline
    from lss_core.experiment import Experiment
    exp = Experiment(NX)
    tr = timeline.column_track(exp, 'Monc')
    rate = timeline.column_rate(exp, 'Monc')
    assert np.array_equal(rate.t, tr.t) and np.array_equal(rate.scans, tr.scans)
    for n in SH_SCANS:
        cols = exp.scans[n].columns
        assert np.allclose(rate.y[rate.scans == n], np.asarray(cols['Monc'], float) / np.asarray(cols['Seconds'], float))
    assert rate.unit == 'counts/s' and rate.name == 'Monc/Seconds'


def test_the_linear_ratio_errors_add_in_quadrature():
    from lss_core import compare
    x = np.linspace(0, 1, 5)
    a = np.column_stack([x, 0 * x + 2.0, 0 * x + 0.1])
    b = np.column_stack([x, 0 * x + 4.0, 0 * x + 0.2])
    _q, r, s = compare.linear_ratio(a, b)
    # r = 4/2; σ = √((0.2/2)² + (4 × 0.1/2²)²) = √0.02
    assert np.allclose(r, 2.0) and np.allclose(s, np.sqrt(0.02))
    a[2, 1] = 0.0                                                    # where the reference is 0: no ratio
    _q, r, s = compare.linear_ratio(a, b)
    assert np.isnan(r[2]) and np.isnan(s[2]) and np.isfinite(r[[0, 1, 3, 4]]).all()


def test_a_rate_is_nan_where_its_divisor_is_missing_or_not_positive(tmp_path):
    import synth
    from lss_core import timeline
    from lss_core.experiment import Experiment
    x = np.arange(4.0)
    rows = np.column_stack([x, [1.0, 0.0, 2.0, -1.0], x * 0 + 100, x])
    os.makedirs(str(tmp_path / 'd'))
    spec = synth.write_spec(str(tmp_path / 'd' / 'rates'), [synth.spec_scan(
        1, 'rates', ['sh', 'Seconds', 'Monc', 'Pilatus'], rows, command='ascan sh 0 3 3 1', image=False)])
    exp = Experiment(spec)
    rate = timeline.column_rate(exp, 'Monc')
    assert np.array_equal(rate.y, [100.0, np.nan, 50.0, np.nan], equal_nan=True)     # 0 s and -1 s: no rate
    none = timeline.column_rate(exp, 'Monc', per='NoSuchColumn')
    assert np.all(np.isnan(none.y)) and none.notes == ['S# 1: no NoSuchColumn'] and none.unit == ''
