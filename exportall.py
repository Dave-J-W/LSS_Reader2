"""File > Export all... (#287; the owner, 2026-11-30: "an 'export all' function that has selectable output formats,
and allows selecting [...] manually (mouse clicks are ctrl-clicks)"). The saved results of the workbook, not raw
scans; into the ``extracted_data`` folder beside the SPEC file. The window does the exporting
(``MainWindow.exportAllRun``, through ``lss_core.export.export_all``); this dialog only chooses."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel,
                             QListWidget, QListWidgetItem, QPushButton, QVBoxLayout)

from lss_core import export

FORMAT_TEXT = {'ref': '_ref.txt', 'rrf': '_rrf.txt', 'ort': '.ort (ORSO)', 'cov': '+ covariance', 'txt': 'columns (.txt)'}


class ExportAllDialog(QDialog):
    """``rows``: lss_core.export.exportable(wb); ``shown``: the result on show (its id, or ''); ``formats``: the
    formats ticked last time; ``folder``: where the files go."""

    def __init__(self, rows, shown='', formats=(), folder='', parent=None):
        super().__init__(parent)
        self.setObjectName('exportAllDialog')
        self.setWindowTitle('Export all')
        self.resize(720, 480)
        self.rows = list(rows)
        self.shown = shown
        lay = QVBoxLayout(self)
        self.folderLabel = QLabel('Into %s' % folder, self)
        self.folderLabel.setObjectName('exportAllFolderLabel')
        self.folderLabel.setWordWrap(True)
        self.folderLabel.setToolTip('The extracted_data folder beside the SPEC file (the owner, 2026-11-30), made if '
                                    'it is missing (Messages then says so). Each result\'s files are named '
                                    '<SPEC file>_<sample>_S<scans> (F105) with each format\'s ending; a file of the '
                                    'same name is replaced, and Messages names it')
        lay.addWidget(self.folderLabel)
        self.listWidget = QListWidget(self)
        self.listWidget.setObjectName('exportAllListWidget')
        self.listWidget.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.listWidget.setToolTip('The results saved in this SPEC file\'s workbook, the latest version of each, newest '
                                   'first. A click picks one, Ctrl-click adds or removes one, Shift-click a run. A '
                                   'reflectivity\'s R/R_F is written with its R (_rrf.txt)')
        for r in self.rows:
            text = '%s   %s   S# %s   %s   v%s   %s' % (r.get('id'), r.get('kind'), r.get('scans'), r.get('label') or '-',
                                                       r.get('version'), str(r.get('saved') or '')[:16])
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, str(r.get('id')))
            it.setData(Qt.UserRole + 1, str(r.get('kind')))
            tip = 'Formats: %s' % ', '.join(FORMAT_TEXT[f] for f in export.formats_for(str(r.get('kind'))))
            if r.get('note'):
                tip += '\nNote: %s' % r.get('note')
            if r.get('stale'):
                tip += '\nOut of date: %s' % r.get('stale')
            it.setToolTip(tip)
            self.listWidget.addItem(it)
        lay.addWidget(self.listWidget, 1)
        row = QHBoxLayout()
        self.allButton = QPushButton('Select all', self)
        self.allButton.setObjectName('exportAllSelectAllPushButton')
        self.allButton.setToolTip('Pick every result in the list')
        self.allButton.clicked.connect(self.listWidget.selectAll)
        self.shownButton = QPushButton('The one on show', self)
        self.shownButton.setObjectName('exportAllShownPushButton')
        self.shownButton.setToolTip('Pick only the result on show (the reflectivity on the Reflectivity tab, as saved)')
        self.shownButton.clicked.connect(self.pick_shown)
        self.shownButton.setEnabled(bool(shown) and any(str(r.get('id')) == shown for r in self.rows))
        row.addWidget(self.allButton)
        row.addWidget(self.shownButton)
        row.addStretch(1)
        lay.addLayout(row)
        fmt = QHBoxLayout()
        fmt.addWidget(QLabel('Formats:', self))
        self.formatBoxes = {}
        want = set(formats or ('ref', 'rrf', 'txt'))
        for f in export.FORMATS:
            box = QCheckBox(FORMAT_TEXT[f], self)
            box.setObjectName('exportAllFormat%sCheckBox' % f.capitalize())
            box.setChecked(f in want)
            box.setToolTip('%s. For the results whose kind has it; remembered for next time' % export.FORMATS[f][1])
            fmt.addWidget(box)
            self.formatBoxes[f] = box
        fmt.addStretch(1)
        lay.addLayout(fmt)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self)
        self.buttons.setObjectName('exportAllButtonBox')
        self.buttons.button(QDialogButtonBox.Ok).setText('Export')
        self.buttons.button(QDialogButtonBox.Ok).setToolTip('Write the ticked formats of the picked results')
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)
        self.listWidget.itemSelectionChanged.connect(self._sync)
        if not self.pick_shown() and self.listWidget.count():
            self.listWidget.item(0).setSelected(True)
        self._sync()

    def pick_shown(self):
        """Pick the result on show alone; False when it is not in the list."""
        hit = False
        for k in range(self.listWidget.count()):
            it = self.listWidget.item(k)
            on = bool(self.shown) and it.data(Qt.UserRole) == self.shown
            it.setSelected(on)
            hit = hit or on
        return hit

    def chosen(self):
        """The ids of the picked results, in the list's order."""
        return [self.listWidget.item(k).data(Qt.UserRole) for k in range(self.listWidget.count())
                if self.listWidget.item(k).isSelected()]

    def formats(self):
        return tuple(f for f, box in self.formatBoxes.items() if box.isChecked())

    def _sync(self):
        """A format applies to the picked kinds: the others are greyed out (kept ticked for next time); Export
        needs a result and a format that applies."""
        kinds = {self.listWidget.item(k).data(Qt.UserRole + 1) for k in range(self.listWidget.count())
                 if self.listWidget.item(k).isSelected()}
        usable = {f for k in kinds for f in export.formats_for(k)}
        for f, box in self.formatBoxes.items():
            box.setEnabled(f in usable)
        ok = self.buttons.button(QDialogButtonBox.Ok)
        ok.setEnabled(bool(kinds) and any(self.formatBoxes[f].isChecked() for f in usable))
