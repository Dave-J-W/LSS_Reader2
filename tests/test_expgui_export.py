"""File › Export… in the Experiment layout (gap 4b; issue #795, mockup mexb1). The owner, 2026-12-23: "Let's move all
exporting to a top level menu function, leaving only save results buttons", and "Reduced data is auto saved, so
what's on show is already saved": the run on show is offered like a saved result and written from memory, and
exporting does not save it. The dialog only chooses (``plan()``); the window writes (``export_run``). Public data
only: the NX school file, copied to a temporary folder."""
import os
import re
import shutil

import pytest

pytestmark = pytest.mark.usefixtures('qapp')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
EXPORT_WORDS = re.compile(r'export|save image|save as|save figure|write .*to (a )?file', re.I)


@pytest.fixture
def prefs(tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_PREFS', str(tmp_path / 'prefs.json'))
    return tmp_path / 'prefs.json'


@pytest.fixture(scope='module')
def nx(tmp_path_factory):
    """The NX school file in a folder of its own (its extracted_data folder is where File › Export… writes by
    default)."""
    folder = tmp_path_factory.mktemp('nx') / 'data'
    shutil.copytree(os.path.dirname(NX), str(folder))
    return str(folder / os.path.basename(NX))


def _window(qapp, tmp_path, spec=None):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, spec, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.resize(1920, 1100)
    w.show()
    qapp.processEvents()
    return w


def _reduced(qapp, tmp_path, spec):
    """The layout on the NX file with Reflectivity › Reduce & fit on show, its series reduced and auto-saved."""
    from expgui.base import wait_workers
    w = _window(qapp, tmp_path, spec)
    m = w.models['reflectivity']
    w.goto('reflectivity', 'reduce')
    for _ in range(3):
        wait_workers()
        qapp.processEvents()
    if not m.scans or m.result is None:
        w.close()
        pytest.skip('no reflectivity series reduced in the public file')
    return w, m


def _children(d, exp):
    top = d.groups[exp]
    return [top.child(k) for k in range(top.childCount())]


def test_the_dialog_groups_ticks_and_greys_as_asked(qapp, recorder, tmp_path):
    """Without a window: one item per experiment then Other; a kind goes to the experiment that saves it, a kind
    several or none save to Other; only the experiment on show has its run ticked; a format applies to the ticked
    saved results' kinds; Export needs something that writes a file."""
    from PyQt5.QtCore import Qt
    from expgui import layout as L
    from expgui.exportdialog import ExportDialog
    on_show = [dict(key=('reflectivity', 'reduce'), exp='reflectivity', text='on show: R (S# 1–2)'),
               dict(key=('gid', 'dynamics'), exp='gid', text='on show: the Dynamics run (S# 5)')]
    rows = [dict(id='R0001', kind='reflectivity', scans='1,2', label='R', version=1),
            dict(id='R0002', kind='gid cut', scans='3', label='Q H', version=2),
            dict(id='R0003', kind='burn test', scans='5', label='', version=1),
            dict(id='R0004', kind='mystery', scans='6', label='x', version=1)]
    d = ExportDialog(on_show, rows, 'reflectivity', ['ort'], str(tmp_path), ('Reflectivity › Reduce & fit', 0), '')
    try:
        tops = [d.tree.topLevelItem(k).text(0) for k in range(d.tree.topLevelItemCount())]
        assert tops[:-1] == [L.EXP_NAME[e] if e in ('reflectivity', 'gid') else '%s (nothing)' % L.EXP_NAME[e]
                             for e in L.EXP_IDS] and tops[-1] == 'Other'
        assert not d.groups['fluorescence'].flags() & Qt.ItemIsEnabled                   # greyed: nothing to offer
        refl = _children(d, 'reflectivity')
        assert [c.text(0) for c in refl] == ['on show: R (S# 1–2)', 'R0001   S# 1,2   R   v1']
        assert [c.checkState(0) for c in refl] == [Qt.Checked, Qt.Unchecked]              # saved ones start unticked
        gid = _children(d, 'gid')
        assert [c.data(0, Qt.UserRole) for c in gid] == [('show', ('gid', 'dynamics')), ('saved', 'R0002', 'gid cut')]
        assert gid[0].checkState(0) == Qt.Unchecked                                       # not the experiment on show
        assert [c.data(0, Qt.UserRole)[1] for c in _children(d, 'other')] == ['R0003', 'R0004']
        ok = d.buttons.button(d.buttons.Ok)
        assert ok.text() == 'Export' and ok.isEnabled()
        assert not any(b.isEnabled() for b in d.formatBoxes.values())                     # no saved result ticked
        assert d.formatBoxes['ort'].isChecked() and not d.formatBoxes['ref'].isChecked()  # the formats kept
        assert not d.figuresCheck.isEnabled() and not d.workbookCheck.isEnabled()        # no figure, no workbook
        assert d.plan() == dict(on_show=[('reflectivity', 'reduce')], results=[], formats=('ort',), figures=(),
                                workbook=False, folder=str(tmp_path))
        d.onShowCheck.setChecked(False)
        assert d.plan()['on_show'] == [] and not ok.isEnabled()                            # nothing writes a file
        gid[1].setCheckState(0, Qt.Checked)                                                # a GID cut: txt only
        assert [f for f, b in d.formatBoxes.items() if b.isEnabled()] == ['txt'] and not ok.isEnabled()
        d.formatBoxes['txt'].setChecked(True)
        assert ok.isEnabled() and d.plan()['results'] == ['R0002'] and d.plan()['formats'] == ('ort', 'txt')
        refl[1].setCheckState(0, Qt.Checked)
        assert {f for f, b in d.formatBoxes.items() if b.isEnabled()} == {'ref', 'rrf', 'ort', 'cov', 'txt'}
        assert d.plan()['results'] == ['R0001', 'R0002']                                   # in the tree's order
        assert d.folderLabel.text() == 'Into %s' % tmp_path
    finally:
        d.close()
    assert recorder.exceptions == []


def test_export_is_greyed_until_a_file_is_open(qapp, recorder, tmp_path, prefs):
    from PyQt5.QtWidgets import QAction
    w = _window(qapp, tmp_path)
    try:
        a = w.findChild(QAction, 'expExportAction')
        assert a is not None and not a.isEnabled() and 'Open a SPEC file first' in a.toolTip()
        assert a.shortcut().toString() == 'Ctrl+E'
        menu = w.menuBar().actions()[0].menu()                                           # File
        names = [x.objectName() for x in menu.actions()]
        assert names.index('expExportAction') == names.index('expOutputAction') + 1     # after Output folder…
        assert w.export_dialog() == [] and 'Open a SPEC file first' in w.panes.messages[-1][1]
    finally:
        w.close()
    assert recorder.exceptions == []


def test_no_layout_page_writes_out_but_the_old_window_keeps_its_buttons(qapp, recorder, tmp_path, prefs):
    """The pages keep Save; their Export… and Save image… went to File › Export… (#795). The shared Dynamics tab
    and spectra panel keep theirs in the old window."""
    from PyQt5.QtWidgets import QAbstractButton
    import dynamicstab
    from views.spectra import SpectraPanel
    w = _window(qapp, tmp_path)
    try:
        found = sorted({b.objectName() or b.text() for p in w.pages.values() for b in p.findChildren(QAbstractButton)
                        if EXPORT_WORDS.search(b.text().replace('&', ''))})
        assert found == []
        pages = [p for p in w.pages.values() if hasattr(p, 'export_to')]
        assert sorted(type(p).__module__ + '.' + type(p).__name__ for p in pages) == sorted(
            ['expgui.%s.ReducePage' % m for m in ('refl', 'gid', 'fluo', 'gixos', 'gisaxs', 'align')] +
            ['expgui.%s.DynamicsPage' % m for m in ('gid', 'gixos', 'gisaxs', 'fluo', 'refl')] +   # #961 row 8
            ['expgui.gidclassic.ClassicPage'])       # #884: the classic map and cuts
        assert not any(p.has_export() for p in pages)                                     # nothing on show yet
    finally:
        w.close()
    tab, panel = dynamicstab.DynamicsTab(), SpectraPanel()
    assert tab.exportPushButton.objectName() == 'dynamicsExportPushButton'
    assert panel.save_button.objectName() == 'spectraSaveImagePushButton'
    tab.close()
    panel.close()
    assert recorder.exceptions == []


@needs_nx
def test_the_dialog_lists_the_run_on_show_and_its_auto_save(qapp, recorder, tmp_path, prefs, nx):
    from PyQt5.QtCore import Qt
    from lss_core import export
    w, m = _reduced(qapp, tmp_path, nx)
    try:
        assert w.exportAction.isEnabled() and m.last_saved
        d = w.make_export_dialog()
        try:
            items = [(c.data(0, Qt.UserRole), c.checkState(0)) for c in _children(d, 'reflectivity')]
            assert items[0] == (('show', ('reflectivity', 'reduce')), Qt.Checked)
            assert _children(d, 'reflectivity')[0].text(0).startswith('on show: R, R/RF and the covariance (S# ')
            saved = {data[1]: state for data, state in items if data[0] == 'saved'}
            assert saved.get(m.last_saved) == Qt.Unchecked                                  # the auto-save, unticked
            others = [c for e in d.groups if e != 'reflectivity' for c in _children(d, e)
                      if c.data(0, Qt.UserRole)[0] == 'show']
            assert all(c.checkState(0) == Qt.Unchecked for c in others)                    # not on show
            assert d.folder == export.extracted_folder(nx)
            assert d.figuresCheck.isEnabled() and d.workbookCheck.isEnabled()
            assert d.plan()['on_show'] == [('reflectivity', 'reduce')]
            assert not _children(d, 'reflectivity')[0].text(0).endswith('since)')            # of what is on show
            fm = d.tree.fontMetrics()                     # no cut labels: the tree is as wide as its widest label
            widest = max(fm.horizontalAdvance(c.text(0)) + 2 * d.tree.indentation()
                         for e in d.groups for c in _children(d, e))
            assert d.tree.minimumWidth() > widest
        finally:
            d.close()
        # a result of older settings, or a page reducing, says so (the test that greys Save)
        text = lambda: next(o['text'] for o in w.export_offers() if o['key'] == ('reflectivity', 'reduce'))  # noqa
        m.made_with = (m.made_with[0], ('older',))
        assert text().endswith(') (settings changed since)')
        m.running = True
        assert text().endswith(') (reducing)')
        m.running = False
    finally:
        w.close()
    assert recorder.exceptions == []


@needs_nx
def test_export_run_writes_the_run_a_saved_result_a_figure_and_the_workbook(qapp, recorder, tmp_path, prefs, nx,
                                                                            monkeypatch):
    import json
    from lss_core import workbook
    w, m = _reduced(qapp, tmp_path, nx)
    try:
        rid = m.last_saved
        wb_path = m.workbook_path()
        before = len(workbook.Workbook(wb_path).results('reflectivity'))
        folder = str(tmp_path / 'exported' / 'here')
        said = len(w.panes.messages)
        plan = dict(on_show=[('reflectivity', 'reduce')], results=[rid], formats=('ref', 'rrf'), figures=('png',),
                    workbook=True, folder=folder)
        paths = w.export_run(plan)
        names = sorted(os.path.basename(p) for p in paths)
        assert all(os.path.dirname(p) == folder and os.path.exists(p) for p in paths)
        assert sorted(os.listdir(folder)) == names
        stem = '20260923_S_' + re.sub(r'[^0-9]+', '_', m.label.split('S#')[-1]).strip('_')
        assert {stem + '_ref.txt', stem + '_rrf.txt', stem + '_ref.cov.json'} <= set(names)   # the run on show
        assert any(n.endswith('_ref.txt') and n != stem + '_ref.txt' for n in names)          # the saved result
        assert any(n.endswith('_rrf.txt') and n != stem + '_rrf.txt' for n in names)
        assert any(re.fullmatch(re.escape(stem) + r'_1_\w[\w.\-]*\.png', n) for n in names)  # a figure
        assert '20260923_reader_copy.xlsx' in names                                           # the workbook copy
        new = w.panes.messages[said:]
        assert not any(warn for _t, _x, warn in new), new
        text = '\n'.join(x for _t, x, _w in new)
        assert 'made the folder' in text and 'Reflectivity › Reduce & fit, the run on show: wrote' in text
        assert '%s: exported' % rid in text and 'a copy of the workbook' in text and 'the figures of' in text
        assert all(n in text for n in names)                                                  # Messages names them
        # not saved again (the owner: it is saved already); the export of the saved one is recorded
        assert len(workbook.Workbook(wb_path).results('reflectivity')) == before
        assert workbook.Workbook(wb_path).results('export')
        with open(str(prefs)) as f:
            assert json.load(f)['export_all_formats'] == ['ref', 'rrf']                       # kept for next time
        # a failure is said as a warning and never raised
        page = w.pages[('reflectivity', 'reduce')]

        def broken(stem):
            raise OSError('disk full')
        monkeypatch.setattr(page, 'export_to', broken)
        said = len(w.panes.messages)
        assert w.export_run(dict(on_show=[('reflectivity', 'reduce')], folder=folder)) == []
        assert [(x, warn) for _t, x, warn in w.panes.messages[said:]] == [
            ('Export: Reflectivity › Reduce & fit, the run on show was not written: disk full', True)]
        # nothing written: no folder is left made for nothing, and none is said
        empty = str(tmp_path / 'never' / 'made')
        said = len(w.panes.messages)
        assert w.export_run(dict(on_show=[('reflectivity', 'reduce')], folder=empty)) == []
        assert not os.path.exists(empty)
        assert not any('made the folder' in x for _t, x, _w in w.panes.messages[said:])
        assert w.export_run(dict(on_show=[], results=[], figures=(), workbook=False, folder=empty)) == []
        assert not os.path.exists(empty)
    finally:
        w.close()
    assert recorder.exceptions == []


def _pdf_info(path, key):
    """The text of ``key`` in a PDF's info dictionary as Matplotlib writes it: a literal string (\\, ( and ) escaped),
    UTF-16 with its byte-order mark where it is not ASCII."""
    with open(path, 'rb') as f:
        raw = f.read()
    i = raw.rindex(b'/%s (' % key.encode()) + len(key) + 3
    out = bytearray()
    while raw[i:i + 1] != b')':
        if raw[i:i + 1] == b'\\':
            i += 1
            out += {b'n': b'\n', b'r': b'\r'}.get(raw[i:i + 1], raw[i:i + 1])
        else:
            out += raw[i:i + 1]
        i += 1
    b = bytes(out)
    return b[2:].decode('utf-16-be') if b.startswith(b'\xfe\xff') else b.decode('latin-1')


@needs_nx
def test_an_exported_figure_carries_its_title_the_run_s_sentence_and_the_program(qapp, recorder, tmp_path, prefs,
                                                                                   nx):
    """#961 row 12: each figure File › Export… writes carries its card's title, the provenance sentence of the run it
    shows and the reader with its version, under each format's own keys (PNG text chunks, the PDF info dictionary,
    SVG's Dublin Core), and saves without a warning."""
    import warnings
    import xml.etree.ElementTree as ET
    from PIL import Image
    from expgui import madewith
    w, m = _reduced(qapp, tmp_path, nx)
    try:
        sentence, by = m.result.provenance.describe(), madewith.program()
        assert sentence.startswith('Experiment.reflectivity: ') and by.startswith('LSS_Reader ')
        titles = [t for _c, t in w.export_canvases(w.pages[('reflectivity', 'reduce')])]
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            paths = w.export_run(dict(figures=('png', 'pdf', 'svg'), folder=str(tmp_path / 'figures')))
        assert not caught, [str(c.message) for c in caught]
        assert titles and len(paths) == 3 * len(titles)
        dc = '{http://purl.org/dc/elements/1.1/}'
        for n, title in enumerate(titles, 1):
            png, pdf, svg = [p for p in paths if '_%d_' % n in os.path.basename(p)]
            with Image.open(png) as im:
                assert (im.text['Title'], im.text['Description'], im.text['Software']) == (title, sentence, by)
            assert [_pdf_info(pdf, k) for k in ('Title', 'Subject', 'Creator')] == [title, sentence, by]
            root = ET.parse(svg).getroot()
            assert root.find('.//%stitle' % dc).text == title and root.find('.//%sdescription' % dc).text == sentence
            assert root.find('.//%screator//%stitle' % (dc, dc)).text == by
    finally:
        w.close()
    assert recorder.exceptions == []


@needs_nx
def test_a_result_the_layout_saved_is_written_as_orso_with_its_corrections(qapp, recorder, tmp_path, prefs, nx):
    """#961 row 7: the layout's save keeps the .ort's header as the old window's save does (the wavelength, the start,
    the sample, the corrections in the layout's settings, the edge's Qc and beta), so that a Reflectivity it saved is
    written as R, ORSO and the covariance; one saved without a header is refused in words that say why and what
    helps."""
    import dataclasses
    from lss_core import export, workbook
    from expgui import refl
    w, m = _reduced(qapp, tmp_path, nx)
    try:
        rid = m.last_saved
        wb = workbook.Workbook(m.workbook_path())
        rec = export.Record.from_workbook(wb, rid)
        o, made = rec.settings['orso'], m.made_settings
        assert o['wavelength'] == pytest.approx(1.23984) and o['start'] > 0 and o['beta'] > 0
        assert o['qc'] == float(made['qc']) and o['corrections'] == refl.corrections(m, made)
        assert o['corrections'][0] == 'frames normalised: ' + refl.rows_label(m, made)
        assert any(c.startswith('error model: budget') for c in o['corrections'])
        _f, _made, (done,) = export.export_all(wb, [rid], ('ref', 'ort', 'cov'), str(tmp_path / 'saved'), nx, {},
                                               record=False)
        assert not done.missing, done.missing
        ends = sorted(p[len(done.base):] for p in done.files)
        assert ends == ['.ort', '_ref.cov.json', '_ref.txt', '_rrf.cov.json']
        with open(done.base + '.ort', encoding='utf-8') as f:
            head = ' '.join(line[1:].strip() for line in f if line.startswith('#'))
        assert 'frames normalised: ' + refl.rows_label(m, made) in head and 'ROI 21,11 pixels' in head
        bare = dataclasses.replace(rec, settings={k: v for k, v in rec.settings.items() if k != 'orso'})
        assert export.export(bare, str(tmp_path / 'bare'), ('ort',)).missing == [(
            'ort', '%s was saved without the ORSO header (the old window kept none before 2026-12-01, the Experiment '
                   'layout none before 2027-01-01): reduce it again and Save, in either window' % rid)]
    finally:
        w.close()
    assert recorder.exceptions == []


def test_figure_metadata_takes_each_format_s_keys():
    from expgui import madewith
    assert madewith.figure_metadata('png', 't', 's', 'p') == {'Title': 't', 'Description': 's', 'Software': 'p'}
    assert madewith.figure_metadata('pdf', 't', 's', 'p') == {'Title': 't', 'Subject': 's', 'Creator': 'p'}
    assert madewith.figure_metadata('svg', 't', '', 'p') == {'Title': 't', 'Creator': 'p'}      # no run: no sentence
    assert madewith.figure_metadata('eps', 't', 's', 'p') is None


@needs_nx
def test_export_run_says_replaced_files_and_failures_but_stops_for_none(qapp, recorder, tmp_path, prefs, nx,
                                                                         monkeypatch):
    """A second export of the same plan names the files it replaced; a workbook that cannot be saved leaves the
    files written and says the exports were not recorded; a figure that cannot be written in one format stops none
    of the others."""
    from lss_core import workbook
    from matplotlib.figure import Figure
    w, m = _reduced(qapp, tmp_path, nx)
    try:
        folder = str(tmp_path / 'twice')
        plan = dict(on_show=[('reflectivity', 'reduce')], results=[m.last_saved], formats=('ref',), figures=('png',),
                    workbook=True, folder=folder)
        first = w.export_run(plan)
        said = len(w.panes.messages)
        assert sorted(w.export_run(plan)) == sorted(first)
        new = [(x, warn) for _t, x, warn in w.panes.messages[said:]]
        assert not any(warn for _x, warn in new) and not any('made the folder' in x for x, _w in new)
        replaced = [x for x, _w in new if '; replaced the earlier' in x]
        assert len(replaced) == 4                    # the run on show, the saved result, the figures, the copy
        assert any(x.endswith('replaced the earlier 20260923_reader_copy.xlsx.') for x in replaced)
        # the workbook cannot be saved: the files are written and named all the same, and a warning says so
        def locked(self):
            raise OSError('the workbook is locked')
        monkeypatch.setattr(workbook.Workbook, 'save', locked)
        folder2 = str(tmp_path / 'locked')
        said = len(w.panes.messages)
        paths = w.export_run(dict(results=[m.last_saved], formats=('ref', 'rrf'), folder=folder2))
        names = sorted(os.path.basename(p) for p in paths)
        assert len(names) == 3 and sum(n.endswith(('_ref.txt', '_rrf.txt')) for n in names) == 2
        assert sum(n.endswith('.provenance.json') for n in names) == 1         # #961 row 6: its provenance beside
        assert sorted(os.listdir(folder2)) == names
        new = [(x, warn) for _t, x, warn in w.panes.messages[said:]]
        assert any(all(n in x for n in names) and not warn for x, warn in new)
        assert ('Export: the exports were not recorded in the workbook: the workbook is locked', True) in new
        monkeypatch.undo()
        # an SVG that cannot be written: every PNG still is, and each failure is said with its figure and format
        real = Figure.savefig

        def no_svg(self, path, *a, **k):
            if k.get('format') == 'svg':
                raise RuntimeError('no SVG today')
            return real(self, path, *a, **k)
        monkeypatch.setattr(Figure, 'savefig', no_svg)
        n = len(w.export_canvases(w.pages[('reflectivity', 'reduce')]))
        assert n >= 1
        folder3 = str(tmp_path / 'figures')
        said = len(w.panes.messages)
        paths = w.export_run(dict(figures=('svg', 'png'), folder=folder3))
        assert len(paths) == n and all(p.endswith('.png') and os.path.exists(p) for p in paths)
        warns = [x for _t, x, warn in w.panes.messages[said:] if warn]
        assert warns == ['Export: the figures of Reflectivity › Reduce & fit: figure %d (SVG) was not written: '
                         'no SVG today' % k for k in range(1, n + 1)]
    finally:
        w.close()
    assert recorder.exceptions == []
