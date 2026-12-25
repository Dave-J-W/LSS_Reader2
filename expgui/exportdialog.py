"""The Experiment layout's File › Export… (gap 4b; issue #795, mockup mexb1).

The owner, 2026-12-23: "Let's move all exporting to a top level menu function, leaving only save results buttons."
One dialog grown from the old window's Export all… (``exportall.py``). On the left, what to export: under each
experiment the runs on show that its pages write today, then its saved results from the workbook. On the right,
what to write: the data files, the figures of the page on show, a copy of the workbook. Below, the folder.

"Reduced data is auto saved, so what's on show is already saved" (the owner): a run on show is offered like a saved
result and written straight from memory, as its page wrote it; exporting does not save it. The plots' own toolbar
save icon stays ("Keep it for now, also export from menu").

The dialog only chooses: ``plan()`` says what to write, and ``ExperimentWindow.export_run`` writes it.
"""
import os

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QGroupBox, QHBoxLayout, QLabel,
                             QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from exportall import FORMAT_TEXT        # the old window's Export all's words for the formats
from lss_core import export
from views import addendumtip

from . import layout as L

DEFAULT_FORMATS = ('ref', 'rrf', 'txt')
FIGURE_FORMATS = ('png', 'svg', 'pdf')
OTHER = 'other'                       # the last top-level item: the saved kinds no experiment claims
# The workbook kinds each experiment saves, read from its save code: Reflectivity's ReflModel.save; GID's
# GIDModel.items; Fluorescence's FluoModel.items; GIXOS's and GISAXS's items; Alignment's save_items. 'burn test'
# (GID's and Fluorescence's Dynamics) and 'other' (the Dynamics runs of GID, GIXOS and GISAXS) are saved by several
# experiments, so they go under Other, with the kinds of the old window that no experiment saves.
SAVED_KINDS = {
    'reflectivity': ('reflectivity',),
    'gid': ('gid map', 'gid cut'),
    'fluorescence': ('fluorescence', 'fluorescence elements', 'exafs'),
    'gixos': ('gioxs', 'line cut'),
    'gisaxs': ('gisaxs map', 'gisaxs cut'),
    'alignment': ('scan',),
}
ROLE = Qt.UserRole                     # an item's ('show', page key) or ('saved', id, kind)


def experiment_of(kind):
    """The experiment whose page saves results of ``kind`` (``SAVED_KINDS``), else ``OTHER``."""
    return next((e for e, kinds in SAVED_KINDS.items() if kind in kinds), OTHER)


def saved_text(row):
    """A saved result's line, as Export all lists it: id, scans, label, version."""
    return '%s   S# %s   %s   v%s' % (row.get('id'), row.get('scans'), row.get('label') or '-', row.get('version'))


class ExportDialog(QDialog):
    """``on_show``: [dict(key=(experiment, stage), exp=experiment, text='on show: …')], the runs on show that a page
    can write (``ticked=False``: one that starts unticked all the same, #884); ``rows``:
    ``lss_core.export.exportable(wb)``; ``shown``: the experiment on show (its runs on show start ticked); ``formats``:
    the saved-result formats ticked last time; ``folder``: where the files go; ``figures``:
    (the page on show's name, how many figures it has); ``workbook``: the workbook's path ('' or missing: no copy)."""

    def __init__(self, on_show=(), rows=(), shown='', formats=None, folder='', figures=('', 0), workbook='',
                 parent=None):
        super().__init__(parent)
        self.setObjectName('expExportDialog')
        self.setWindowTitle('Export')
        self.resize(1100, 560)
        addendumtip.tip(self, 'Write runs on show, saved results, figures or a workbook copy into one folder.',
                        'exp.export.dialog')
        self.folder = str(folder or '')
        self.page_name, self.figure_count = figures
        self.workbook = str(workbook or '')
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        lay.addLayout(top, 1)
        self.tree = QTreeWidget(self)
        self.tree.setObjectName('expExportTree')
        self.tree.setHeaderLabels(['What to export'])
        addendumtip.tip(self.tree, 'Tick what to export: each experiment\'s runs on show, then its saved results.',
                        'exp.export.results')
        self._fill(list(on_show), list(rows), shown)
        self.tree.setMinimumWidth(self._tree_width())     # its labels whole, collapsed ones too (no cut labels)
        top.addWidget(self.tree, 3)
        right = QVBoxLayout()
        top.addLayout(right, 2)
        right.addWidget(self._data_box(formats))
        right.addWidget(self._figures_box())
        right.addWidget(self._workbook_box())
        right.addStretch(1)
        row = QHBoxLayout()
        self.folderLabel = QLabel('', self)
        self.folderLabel.setObjectName('expExportFolderLabel')
        self.folderLabel.setWordWrap(True)
        self.folderLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        addendumtip.tip(self.folderLabel, 'The folder the files go into: extracted_data beside the SPEC file unless '
                                          'changed, made if missing.', 'exp.export.folder')
        self.folderButton = QPushButton('Change…', self)
        self.folderButton.setObjectName('expExportFolderButton')
        addendumtip.tip(self.folderButton, 'Choose another folder for this export.', 'exp.export.folder')
        self.folderButton.clicked.connect(self.choose_folder)
        row.addWidget(self.folderLabel, 1)
        row.addWidget(self.folderButton)
        lay.addLayout(row)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Close, self)
        self.buttons.setObjectName('expExportButtonBox')
        addendumtip.tip(self.buttons, 'Export writes what is ticked into the folder; Close leaves without writing.',
                        'exp.export.dialog')
        ok = self.buttons.button(QDialogButtonBox.Ok)
        ok.setText('Export')
        addendumtip.tip(ok, 'Write what is ticked into the folder; Messages names each file.', 'exp.export.dialog')
        addendumtip.tip(self.buttons.button(QDialogButtonBox.Close), 'Leave without writing anything.',
                        'exp.export.dialog')
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)
        self.show_folder()
        self.tree.itemChanged.connect(self._sync)
        self._sync()

    # ---- building
    def _tree_width(self, most=640):
        """The width the tree needs to show every item's label whole, expanded or not: the widest label with its
        depth's indent, the tick box and the frame and scroll bar; at most ``most`` px (a long label scrolls)."""
        from PyQt5.QtWidgets import QStyle, QTreeWidgetItemIterator
        fm = self.tree.fontMetrics()
        widest = fm.horizontalAdvance(self.tree.headerItem().text(0))
        it = QTreeWidgetItemIterator(self.tree)
        while it.value():
            item, depth = it.value(), 0
            parent = item.parent()
            while parent is not None:
                depth, parent = depth + 1, parent.parent()
            widest = max(widest, fm.horizontalAdvance(item.text(0)) + (depth + 1) * self.tree.indentation())
            it += 1
        style = self.tree.style()
        extra = (style.pixelMetric(QStyle.PM_IndicatorWidth) + style.pixelMetric(QStyle.PM_ScrollBarExtent)
                 + 2 * self.tree.frameWidth() + 3 * fm.averageCharWidth())
        return min(int(widest + extra), most)

    def _fill(self, on_show, rows, shown):
        """One top-level item per experiment in the layout's order, then Other: its runs on show, then its saved
        results. One with nothing to offer is greyed, "(nothing)"."""
        groups = [(e, L.EXP_NAME[e]) for e in L.EXP_IDS] + [(OTHER, 'Other')]
        saved = {e: [] for e, _n in groups}
        for r in rows:
            saved[experiment_of(str(r.get('kind') or ''))].append(r)
        self.groups = {}
        for e, name in groups:
            top = QTreeWidgetItem(self.tree, [name])
            top.setData(0, ROLE, ('experiment', e))
            self.groups[e] = top
            shows = [s for s in on_show if s.get('exp') == e]
            if not shows and not saved[e]:
                top.setText(0, '%s (nothing)' % name)
                top.setFlags(Qt.NoItemFlags)
                continue
            top.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsAutoTristate)
            for s in shows:
                it = QTreeWidgetItem(top, [s['text']])
                it.setData(0, ROLE, ('show', tuple(s['key'])))
                it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                it.setCheckState(0, Qt.Checked if e == shown and s.get('ticked', True) else Qt.Unchecked)
            for r in saved[e]:
                kind = str(r.get('kind') or '')
                it = QTreeWidgetItem(top, [saved_text(r)])
                it.setData(0, ROLE, ('saved', str(r.get('id')), kind))
                it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                it.setCheckState(0, Qt.Unchecked)
                it.setToolTip(0, '%s; formats %s' % (kind, ', '.join(FORMAT_TEXT[f] for f in export.formats_for(kind))))
            top.setExpanded(True)

    def _data_box(self, formats):
        box = QGroupBox('Data', self)
        box.setObjectName('expExportDataGroup')
        addendumtip.tip(box, 'The data files: the runs on show as their pages write them, saved results in the formats '
                             'ticked.', 'exp.export.data')
        v = QVBoxLayout(box)
        self.onShowCheck = QCheckBox('the page\'s files for the ticked on-show runs', box)
        self.onShowCheck.setObjectName('expExportOnShowCheckBox')
        self.onShowCheck.setChecked(True)
        addendumtip.tip(self.onShowCheck, 'Write each ticked run on show as its page writes it, from memory: it is '
                                          'saved already.', 'exp.export.data')
        v.addWidget(self.onShowCheck)
        v.addWidget(QLabel('Saved results:', box))
        self.formatBoxes = {}
        want = set(DEFAULT_FORMATS if formats is None else formats)
        row = QHBoxLayout()
        for f in export.FORMATS:
            c = QCheckBox(FORMAT_TEXT[f], box)
            c.setObjectName('expExportFormat%sCheckBox' % f.capitalize())
            c.setChecked(f in want)
            addendumtip.tip(c, 'Write the ticked saved results as %s where their kind has it; remembered.'
                            % FORMAT_TEXT[f], 'exp.export.data')
            c.toggled.connect(self._sync)
            row.addWidget(c)
            self.formatBoxes[f] = c
        row.addStretch(1)
        v.addLayout(row)
        self.onShowCheck.toggled.connect(self._sync)
        return box

    def _figures_box(self):
        box = QGroupBox('Figures', self)
        box.setObjectName('expExportFiguresGroup')
        addendumtip.tip(box, 'The page on show\'s matplotlib figures, one file each per format; pyqtgraph images are '
                             'not included.', 'exp.export.figures')
        v = QVBoxLayout(box)
        self.figuresCheck = QCheckBox('the figures of the page on show', box)
        self.figuresCheck.setObjectName('expExportFiguresCheckBox')
        self.figuresCheck.setChecked(False)
        n = int(self.figure_count or 0)
        where = ('%s, %d figure%s' % (self.page_name, n, '' if n == 1 else 's') if n else
                 '%s has no figure drawn' % (self.page_name or 'the page on show'))
        addendumtip.tip(self.figuresCheck, 'Write every matplotlib figure drawn on the page on show (%s); not a '
                                           'pyqtgraph image.' % where, 'exp.export.figures')
        self.figuresCheck.setEnabled(n > 0)
        v.addWidget(self.figuresCheck)
        row = QHBoxLayout()
        self.figureBoxes = {}
        for f in FIGURE_FORMATS:
            c = QCheckBox(f.upper(), box)
            c.setObjectName('expExportFig%sCheckBox' % f.capitalize())
            c.setChecked(f == 'png')
            addendumtip.tip(c, 'Write the figures as %s files.' % f.upper(), 'exp.export.figures')
            c.toggled.connect(self._sync)
            row.addWidget(c)
            self.figureBoxes[f] = c
        row.addStretch(1)
        v.addLayout(row)
        self.figuresCheck.toggled.connect(self._sync)
        return box

    def _workbook_box(self):
        box = QGroupBox('Workbook', self)
        box.setObjectName('expExportWorkbookGroup')
        addendumtip.tip(box, 'A copy of this SPEC file\'s workbook of saved results.', 'exp.export.workbook')
        v = QVBoxLayout(box)
        self.workbookCheck = QCheckBox('a copy of the saved results (.xlsx)', box)
        self.workbookCheck.setObjectName('expExportWorkbookCheckBox')
        self.workbookCheck.setChecked(False)
        there = bool(self.workbook) and os.path.exists(self.workbook)
        addendumtip.tip(self.workbookCheck, 'Copy the workbook into the folder as %s.' % self.copy_name()
                        if there else 'Nothing is saved for this SPEC file yet: there is no workbook to copy.',
                        'exp.export.workbook')
        self.workbookCheck.setEnabled(there)
        self.workbookCheck.toggled.connect(self._sync)
        v.addWidget(self.workbookCheck)
        return box

    # ---- the folder
    def copy_name(self):
        """The workbook copy's file name: <workbook name without .xlsx>_copy.xlsx."""
        return workbook_copy_name(self.workbook)

    def show_folder(self):
        self.folderLabel.setText('Into %s' % (self.folder or '(no folder: open a SPEC file)'))

    def choose_folder(self):
        d = QFileDialog.getExistingDirectory(self, 'Export into', self.folder)
        if d:
            self.folder = d
            self.show_folder()
            self._sync()

    # ---- what is ticked
    def _children(self):
        for k in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(k)
            for j in range(top.childCount()):
                yield top.child(j)

    def ticked(self, what):
        """The ticked items' data of ``what`` ('show' or 'saved'), in the tree's order."""
        return [it.data(0, ROLE) for it in self._children()
                if it.checkState(0) == Qt.Checked and (it.data(0, ROLE) or ('',))[0] == what]

    def formats(self):
        """Every saved-result format ticked (one greyed out stays ticked, for next time)."""
        return tuple(f for f, c in self.formatBoxes.items() if c.isChecked())

    def plan(self):
        """What to write: dict(on_show=[page keys], results=[ids], formats=(…), figures=(extensions), workbook=bool,
        folder=str). Nothing is written here: the window writes it (``ExperimentWindow.export_run``)."""
        return dict(on_show=[d[1] for d in self.ticked('show')] if self.onShowCheck.isChecked() else [],
                    results=[d[1] for d in self.ticked('saved')], formats=self.formats(),
                    figures=tuple(f for f, c in self.figureBoxes.items() if c.isChecked())
                    if self.figuresCheck.isChecked() and self.figuresCheck.isEnabled() else (),
                    workbook=self.workbookCheck.isChecked() and self.workbookCheck.isEnabled(), folder=self.folder)

    def _sync(self, *_a):
        """A format applies to the ticked saved results' kinds: the others are greyed out (kept ticked), as Export
        all does. Export needs a folder and something ticked that writes a file."""
        kinds = {d[2] for d in self.ticked('saved')}
        usable = {f for k in kinds for f in export.formats_for(k)}
        for f, c in self.formatBoxes.items():
            c.setEnabled(f in usable)
        p = self.plan()
        data = bool(p['on_show']) or (bool(p['results']) and any(self.formatBoxes[f].isChecked() for f in usable))
        ok = bool(self.folder) and (data or bool(p['figures']) or p['workbook'])
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(ok)


def workbook_copy_name(path):
    """<workbook file name without .xlsx>_copy.xlsx."""
    name = os.path.basename(str(path or 'workbook.xlsx'))
    return (name[:-5] if name.lower().endswith('.xlsx') else name) + '_copy.xlsx'
