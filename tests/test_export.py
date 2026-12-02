"""#286 (the owner, 2026-11-30: "do all exporting as a processing step on the main config/save file"): a file is
written from a saved workbook result and the export options (lss_core.export), so the window's Export, a script
and a later session write the same bytes; each export is recorded in the workbook as a Saved row of kind
'export'. The legacy fixtures (tests/test_ref_export_golden.py) press the window's Export, which now goes through
the workbook, and still match byte for byte."""
import json
import os

import numpy as np
import pytest

from lss_core import export, workbook
from lss_core.experiment import Experiment


def _read(path):
    with open(path, 'rb') as f:
        return f.read()


def _saved(tmp_path, dataset, recipe_kw='', settings=True, **kw):
    """The scripted reflectivity of synthetic scans 1 and 2, saved in a workbook as the window saves it (R with
    the Qc and Qoff of its R/R_F, and its recipe), the workbook written and opened again (a new session)."""
    res = Experiment(dataset).reflectivity([1, 2], method='legacy', errors='legacy', **kw)
    path = str(tmp_path / 'book' / 'sample_reader.xlsx')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    wb = workbook.Workbook(path)
    st = {'qc': res.settings['qc'], 'qoff': res.settings.get('qoff', 0.0)} if settings else {}
    recipe = "ref = exp.reflectivity([1, 2], method='legacy', errors='legacy'%s)" % recipe_kw
    rid = wb.add_result('reflectivity', [1, 2], data=res.ref, columns=['Qz', 'R', 'dR'], label='R', settings=st,
                        recipe=recipe)
    wb.save()
    return res, workbook.Workbook(path), rid


@pytest.mark.parametrize('kw,recipe_kw', [({}, ''), ({'qoff': 0.0005}, ', qoff=0.0005'),
                                           ({'norm_factor': 2.5}, ', norm_factor=2.5')])
def test_a_saved_result_exports_the_scripts_bytes(kw, recipe_kw, dataset, tmp_path):
    res, wb, rid = _saved(tmp_path, dataset, recipe_kw, **kw)
    script = str(tmp_path / 'script')
    res.save(script)
    base = str(tmp_path / 'extracted_data' / 'sample_S1-2')
    done = export.export_result(wb, rid, base)                           # the folder is made when missing
    assert [os.path.basename(p) for p in done.files] == ['sample_S1-2_ref.txt', 'sample_S1-2_rrf.txt']
    assert not done.missing and not done.replaced
    for end in ('_ref.txt', '_rrf.txt'):
        assert _read(base + end) == _read(script + end), end
    # the export is a step in the record: which result, which version, the formats and the files
    again = workbook.Workbook(wb.path)
    (row, st), = export.exports_of(again, rid)
    assert row['kind'] == export.EXPORT_KIND and row['scans'] == '1,2' and row['id'] == done.recorded
    assert st['result'] == rid and st['result_version'] == 1 and st['formats'] == ['ref', 'rrf']
    assert st['files'] == ['sample_S1-2_ref.txt', 'sample_S1-2_rrf.txt']
    assert [r['id'] for r in export.exportable(again)] == [rid]           # the record itself is not exportable
    done = export.export_result(again, rid, base)                          # again: said to replace the earlier
    assert sorted(os.path.basename(p) for p in done.replaced) == ['sample_S1-2_ref.txt', 'sample_S1-2_rrf.txt']
    assert 'replaced the earlier' in done.text() and len(export.exports_of(workbook.Workbook(wb.path), rid)) == 2


def test_a_result_saved_before_its_edge_was_kept(dataset, tmp_path):
    """Saved before 2026-12-01 (no Qc in its settings): R/R_F from the recipe's qc= and qoff=; else from an R/R_F
    saved beside it; else said to be missing. Its .ort has no header to come from."""
    res, wb, rid = _saved(tmp_path, dataset, ', qc=0.0217, qoff=0.0005', settings=False, qc=0.0217, qoff=0.0005)
    script = str(tmp_path / 'script')
    res.save(script)
    rec = export.Record.from_workbook(wb, rid)
    assert export.edge_of(rec) == (0.0217, 0.0005, 'from its recipe')
    done = export.export(rec, str(tmp_path / 'a'), ('ref', 'rrf', 'ort'))
    assert _read(str(tmp_path / 'a_rrf.txt')) == _read(script + '_rrf.txt')
    assert [f for f, _why in done.missing] == ['ort'] and 'No .ort:' in done.text()
    # no recipe, but an R/R_F saved at the same moment
    rec.recipe = ''
    rec.sibling_rrf = res.rrf
    export.export(rec, str(tmp_path / 'b'), ('rrf',))
    assert _read(str(tmp_path / 'b_rrf.txt')) == _read(script + '_rrf.txt')
    rec.sibling_rrf = None
    done = export.export(rec, str(tmp_path / 'c'), ('ref', 'rrf'))
    assert [os.path.basename(p) for p in done.files] == ['c_ref.txt']
    assert done.missing[0][0] == 'rrf' and 'no Qc was saved' in done.missing[0][1]
    assert export.export(rec, str(tmp_path / 'd'), ('txt',)).missing[0][0] == 'txt'     # not a reflectivity format


def test_another_kind_exports_its_columns(tmp_path):
    wb = workbook.Workbook(str(tmp_path / 'w_reader.xlsx'))
    d = np.column_stack([np.linspace(0.0, 1.0, 5), np.arange(5.0) * 10, np.sqrt(np.arange(5.0) * 10)])
    rid = wb.add_result('line cut', [3], data=d, columns=['Qxy x', 'I', 'dI'], label='S# 3 F# 0')
    assert export.formats_for('line cut') == ('txt',) and export.default_formats('line cut') == ('txt',)
    done = export.export_result(wb, rid, str(tmp_path / 'out' / 'w_S3'), save=False)
    path, = done.files
    assert os.path.basename(path) == 'w_S3_line_cut_S_3_F_0.txt'
    assert np.allclose(np.loadtxt(path), d, rtol=1e-6, atol=0)
    head = open(path).readline()
    assert head.startswith('# %s line cut v1, scans 3:' % rid) and 'Qxy x\tI\tdI' in head
    note = wb.add_result('note', [3], label='a note', settings={'t0': 1.0})
    assert note not in [r['id'] for r in export.exportable(wb)]


def test_the_covariance_is_made_again_from_the_recipe(dataset, tmp_path):
    """'cov' replays the patch from the SPEC file and writes the sidecars the script writes; a saved R the
    replay does not give is refused (hand-off T10)."""
    res, wb, rid = _saved(tmp_path, dataset)
    script = str(tmp_path / 'script')
    res.save(script, covariance='sidecar')
    base = str(tmp_path / 'x')
    done = export.export_result(wb, rid, base, ('ref', 'rrf', 'cov'), spec_file=dataset, save=False)
    assert not done.missing, done.missing
    for end in ('_ref.cov.json', '_rrf.cov.json'):
        a, b = json.load(open(base + end)), json.load(open(script + end))
        a.pop('data_file', None), b.pop('data_file', None)
        assert a == b, end
    assert 'SPEC file is needed' in export.export_result(wb, rid, base, ('cov',), save=False).missing[0][1]
    rec = export.Record.from_workbook(wb, rid)
    rec.data = rec.data * 1.01                                            # not what the recipe makes
    assert 'differs from the saved R' in export.export(rec, base, ('cov',), spec_file=dataset).missing[0][1]


@pytest.mark.gui
def test_the_windows_export_goes_through_the_workbook(window, qapp, recorder, dataset, tmp_path):
    """Export saves the result on show first (once), writes from that saved row and records the step; in a new
    session, without the window, the saved row writes the same bytes."""
    from test_ref_export_golden import reduce_and_save
    w = window
    w.openSpecFile(fname=dataset)
    w.directory = str(tmp_path / 'out')
    os.makedirs(w.directory)
    qapp.processEvents()
    out = str(tmp_path / 'exp' / 'win')
    os.makedirs(os.path.dirname(out))
    ref, rrf = reduce_and_save(w, qapp, recorder, out, [0, 1])
    assert os.path.exists(ref) and os.path.exists(rrf)
    book = workbook.Workbook(w.workbookPath())
    saved = [r for r in book.results('reflectivity') if r['label'] == 'R']
    assert len(saved) == 1                                                 # saved once (automatically, or by Export)
    rid = saved[0]['id']
    st = json.loads(saved[0]['settings'])
    assert st['qc'] == pytest.approx(w.refQc) and 'qoff' in st and st['orso']['wavelength'] > 0
    (row, est), = export.exports_of(book, rid)
    assert est['files'][:2] == ['win_ref.txt', 'win_rrf.txt'] and est['folder'] == os.path.dirname(out)
    w.ui.refExportPushButton.click()                                       # again: nothing new saved
    qapp.processEvents()
    book = workbook.Workbook(w.workbookPath())
    assert len([r for r in book.results('reflectivity') if r['label'] == 'R']) == 1
    assert len(export.exports_of(book, rid)) == 2
    assert any('replaced the earlier' in m for m in recorder.messages)
    later = str(tmp_path / 'later' / 'again')
    done = export.export_result(workbook.Workbook(w.workbookPath()), rid, later, ('ref', 'rrf'))
    assert _read(later + '_ref.txt') == _read(ref) and _read(later + '_rrf.txt') == _read(rrf)
    assert not done.missing
    assert recorder.exceptions == []


def test_export_all_writes_several_results_into_extracted_data(dataset, tmp_path):
    """#287's scripted form: several saved results, the formats that apply to each, F105 names, the folder made
    beside the SPEC file, every export recorded."""
    res, wb, rid = _saved(tmp_path, dataset)
    d = np.column_stack([np.linspace(0.0, 1.0, 4), np.arange(4.0) + 1, np.ones(4)])
    cut = wb.add_result('line cut', [1], data=d, columns=['Qz x', 'I', 'dI'], label='summed cuts')
    folder, made, dones = export.export_all(wb, [rid, cut], ('ref', 'rrf', 'txt'), spec_file=dataset)
    assert made and folder == os.path.join(os.path.dirname(dataset), 'extracted_data')
    assert [os.path.basename(p) for p in dones[0].files] == ['sample_S1-2_ref.txt', 'sample_S1-2_rrf.txt']
    assert [os.path.basename(p) for p in dones[1].files] == ['sample_S1_line_cut_summed_cuts.txt']
    script = str(tmp_path / 'script')
    res.save(script)
    assert _read(dones[0].files[0]) == _read(script + '_ref.txt')
    again = workbook.Workbook(wb.path)
    assert {st['result'] for _r, st in export.exports_of(again)} == {rid, cut}
    _f, made, dones = export.export_all(again, [cut], ('ort',), spec_file=dataset)      # nothing that applies
    assert not made and not dones[0].files and 'none of the formats ticked' in dones[0].text()


@pytest.mark.gui
def test_file_export_all(window, qapp, recorder, dataset, tmp_path):
    """File > Export all...: the saved results listed, the one on show picked, Ctrl-click adds another, formats
    that do not apply greyed out; the files in extracted_data beside the SPEC file, a message per result and one
    for the folder made; the script line writes the same bytes."""
    from test_ref_export_golden import reduce_and_save
    w = window
    w.openSpecFile(fname=dataset)
    w.directory = str(tmp_path / 'out')
    os.makedirs(w.directory)
    qapp.processEvents()
    assert w.ui.actionExportAll.toolTip() and w.ui.actionExportAll in w.ui.menuFile.actions()
    w.exportAll()
    assert any('Nothing is saved' in m for m in recorder.messages)          # no workbook yet
    os.makedirs(str(tmp_path / 'exp'))
    reduce_and_save(w, qapp, recorder, str(tmp_path / 'exp' / 'win'), [0, 1])
    wb = w.openWorkbook()
    d = np.column_stack([np.linspace(0.0, 1.0, 4), np.arange(4.0) + 1, np.ones(4)])
    cut = wb.add_result('line cut', [1], data=d, columns=['Qz x', 'I', 'dI'], label='S# 1 F# 0')
    w.saveWorkbook(wb)
    recorder.messages.clear()
    w.exportAll()
    dlg = w.exportAllDialog
    rows = {dlg.listWidget.item(k).data(256): dlg.listWidget.item(k) for k in range(dlg.listWidget.count())}
    ref = w.shownResults['reflectivity']
    assert set(rows) == {ref, cut} and dlg.chosen() == [ref]                # the one on show, picked
    assert dlg.formatBoxes['ref'].isEnabled() and not dlg.formatBoxes['txt'].isEnabled()
    rows[cut].setSelected(True)                                            # Ctrl-click adds the cut
    assert sorted(dlg.chosen()) == sorted([ref, cut]) and dlg.formatBoxes['txt'].isEnabled()
    dlg.formatBoxes['ort'].setChecked(False)
    assert dlg.formats() == ('ref', 'rrf', 'txt')
    dones = w.exportAllRun(dlg.chosen(), dlg.formats())
    folder = os.path.join(os.path.dirname(dataset), 'extracted_data')
    assert any('Made the folder %s' % folder in m for m in recorder.messages)
    names = sorted(os.listdir(folder))
    assert names == ['sample_S1-2_ref.txt', 'sample_S1-2_rrf.txt', 'sample_S1_line_cut_S_1_F_0.txt']
    assert sum('exported' in m for m in recorder.messages) == 2 and len(dones) == 2
    assert w.prefs['export_all_formats'] == ['ref', 'rrf', 'txt']
    assert _read(os.path.join(folder, 'sample_S1-2_ref.txt')) == _read(str(tmp_path / 'exp' / 'win_ref.txt'))
    book = workbook.Workbook(w.workbookPath())
    assert len(export.exports_of(book, ref)) == 2 and len(export.exports_of(book, cut)) == 1
    # the script line, run as written, gives the same files (into another folder)
    line = w.scriptView.toPlainText().strip().split('\n')[-2:]
    assert line[0] == 'from lss_core import export, workbook' and 'export.export_all(' in line[1]
    other = str(tmp_path / 'scripted')
    export.export_all(workbook.Workbook(w.workbookPath()), [ref, cut], ('ref', 'rrf', 'txt'), folder=other,
                      spec_file=dataset, record=False)
    for n in names:
        assert _read(os.path.join(other, n)) == _read(os.path.join(folder, n)), n
    w.exportAllRun([ref], ('ref',))                                        # again: the replaced file is said
    assert any('replaced the earlier sample_S1-2_ref.txt' in m for m in recorder.messages)
    assert recorder.exceptions == []
