"""The Studies window (Tools > Studies…; ``python -m lss_toolbox --studies``): the summaries, figures and tables of
the studies in ``docs/studies`` and, when it has been downloaded, of the private companion repository
LSS_Reader2-private (``lss_toolbox.studies``; owner, 2026-12-08). It only reads: nothing is written into either
repository. Like the Tools window, it names only itself, so its controls are not in the GUI inventory.
"""
import os
import sys

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt

from . import studies
from .window import ImageView, _pointed, _pointed_text, open_path

STATUS_TIPS = {
    'private': 'Made from private data. It stays in the private repository until it is put in a release tranche.',
    'candidate': ('Proposed for the next release tranche. Before it is copied into the public repository, the owner '
                  'checks that it can\'t be linked to a lab group and that raw data can\'t be reverse-engineered '
                  'from it (the private repository\'s RELEASE.md).'),
    'released': 'Published in the public repository; the header\'s "released" says where.',
    'never': 'Not to be published; the header\'s "reason" says why.',
    'unknown': 'The header\'s status is none of private, candidate, released, never, so it is treated as private.',
    'public': 'In the public repository, docs/studies.',
}

# the controls whose long explanation is an entry of the manual's Addendum
KEYS = {'public': 'studies.public', 'choose': 'studies.choose-folder', 'where': 'studies.private-repository',
        'figures': 'studies.figures', 'files': 'studies.files', 'trail': 'studies.trail'}

TIPS = {
    'filter': 'Show only the studies whose title, folder, status, date or header fields contain this text '
              '(for example "candidate", or an issue number).',
    'public': 'Also lists the public studies of this checkout (docs/studies).',
    'choose': 'Chooses the folder of your clone of %s.' % studies.REPO_NAME,
    'reload': 'Look for the private repository again and read every study afresh, for example after a git pull.',
    'folder': 'Open the study\'s folder in the system\'s file browser.',
    'figures': 'Every image of the study, in subfolders too.',
    'files': 'Every file of the study; a double click opens it.',
    'trail': "The study's step cards as a flowchart, then every card.",
    'where': 'The private studies are not downloaded.',
}


class Host:
    """What the program around the window offers, all optional: ``chosen()`` the folder chosen before, or None;
    ``choose(path)`` keeps a newly chosen folder and returns an error text or None; ``notify(text)`` a line in its
    messages. Without them (the window on its own) the preferences file is read and written directly."""

    def __init__(self, chosen=None, choose=None, notify=None):
        self.chosen = chosen or _chosen_from_file
        self.choose = choose or _choose_into_file
        self.notify = notify


def _chosen_from_file():
    from lss_core import preferences
    value = preferences.load().get(studies.PREF)
    return value if isinstance(value, str) and value else None


def _choose_into_file(path):
    from lss_core import preferences
    stored = preferences.load()
    stored[studies.PREF] = path
    return preferences.save(stored)


class SummaryBrowser(QtWidgets.QTextBrowser):
    """A study's Markdown, with its images read from the study's folder and fitted to the pane's width. Links to a
    file of the study open it; other links open in the system's browser."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.base, self.text, self.rendered_width = '', '', 0
        self.setOpenLinks(False)
        self.anchorClicked.connect(self._follow)
        self.refit = QtCore.QTimer(self)                # the images fitted again once a resize settles
        self.refit.setSingleShot(True)
        self.refit.setInterval(150)
        self.refit.timeout.connect(self._render_again)

    def image_width(self):
        return max(200, self.viewport().width() - 30)

    def local(self, url):
        """The file of the study a relative or file: URL names, or None."""
        if url.scheme() not in ('', 'file') or not self.base:
            return None
        rel = url.toLocalFile() if url.scheme() == 'file' else url.path()
        if not rel:
            return None
        path = os.path.normpath(rel if os.path.isabs(rel) else os.path.join(self.base, rel))
        return path if os.path.isfile(path) else None

    def loadResource(self, kind, url):
        if kind == QtGui.QTextDocument.ImageResource:
            path = self.local(url)
            if path:
                image = QtGui.QImage(path)
                if not image.isNull():
                    width = self.image_width()
                    if image.width() > width:
                        image = image.scaledToWidth(width, Qt.SmoothTransformation)
                    return image
        return super().loadResource(kind, url)

    def show_markdown(self, text, base):
        self.base, self.text = base, text
        self.rendered_width = self.image_width()
        self.document().clear()                         # also forgets the images fitted to the old width
        self.setMarkdown(text)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.text and abs(self.image_width() - self.rendered_width) > 40:
            self.refit.start()

    def _render_again(self):
        bar = self.verticalScrollBar()
        at = bar.value() / bar.maximum() if bar.maximum() else 0.0
        self.show_markdown(self.text, self.base)
        bar.setValue(int(round(at * bar.maximum())))

    def _follow(self, url):
        if url.hasFragment() and not url.path():
            self.scrollToAnchor(url.fragment())
            return
        path = self.local(url)
        if path and path.lower().endswith('.md'):
            try:
                with open(path, encoding='utf-8', errors='replace') as f:
                    self.show_markdown(studies.read_header(f.read().lstrip('﻿'))[1], os.path.dirname(path))
            except OSError:
                pass
            return
        open_path(path or url.toString())


class StudiesWindow(QtWidgets.QMainWindow):
    """The studies, in a tree by repository, beside the chosen study's summary, figures and files."""

    def __init__(self, parent=None, host=None):
        super().__init__(parent)
        self.setObjectName('studiesWindow')
        self.setWindowTitle('Studies')
        self.host = host or Host()
        self.session_choice = None          # a chosen folder that could not be written to the preferences
        self.private_dir, self.private_how = None, ''
        self.private, self.public = [], []
        self.current = None

        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        top = QtWidgets.QHBoxLayout()
        self.where = QtWidgets.QLabel()
        self.where.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.where.setObjectName('studiesWhereLabel')
        self.filterEdit = QtWidgets.QLineEdit()
        self.filterEdit.setPlaceholderText('Filter')
        self.filterEdit.setClearButtonEnabled(True)
        self.filterEdit.setMinimumWidth(220)
        self.filterEdit.setObjectName('studiesFilterEdit')
        self.filterEdit.setToolTip(TIPS['filter'])
        self.publicBox = QtWidgets.QCheckBox('Public studies')
        self.publicBox.setChecked(True)
        self.publicBox.setObjectName('studiesPublicBox')
        _pointed(self.publicBox, TIPS['public'], KEYS['public'])
        self.chooseButton = QtWidgets.QPushButton('Choose folder…')
        self.chooseButton.setObjectName('studiesChooseButton')
        _pointed(self.chooseButton, TIPS['choose'], KEYS['choose'])
        self.reloadButton = QtWidgets.QPushButton('Reload')
        self.reloadButton.setObjectName('studiesReloadButton')
        self.reloadButton.setToolTip(TIPS['reload'])
        top.addWidget(self.where, 1)
        top.addWidget(self.filterEdit)
        top.addWidget(self.publicBox)
        top.addWidget(self.chooseButton)
        top.addWidget(self.reloadButton)
        lay.addLayout(top)

        split = QtWidgets.QSplitter(Qt.Horizontal)
        self.tree = QtWidgets.QTreeWidget()
        self.tree.setObjectName('studiesTree')
        self.tree.setHeaderLabels(['Study', 'Status', 'Date'])
        self.tree.setUniformRowHeights(True)
        self.tree.setSortingEnabled(True)
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        header.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeToContents)
        split.addWidget(self.tree)

        right = QtWidgets.QWidget()
        rlay = QtWidgets.QVBoxLayout(right)
        rlay.setContentsMargins(0, 0, 0, 0)
        head = QtWidgets.QHBoxLayout()
        self.meta = QtWidgets.QLabel()
        self.meta.setObjectName('studiesMetaLabel')
        self.meta.setWordWrap(True)
        self.meta.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.folderButton = QtWidgets.QPushButton('Open folder')
        self.folderButton.setObjectName('studiesFolderButton')
        self.folderButton.setToolTip(TIPS['folder'])
        head.addWidget(self.meta, 1)
        head.addWidget(self.folderButton, 0, Qt.AlignTop)
        rlay.addLayout(head)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName('studiesTabs')
        self.summary = SummaryBrowser()
        self.tabs.addTab(self.summary, 'Summary')
        figs = QtWidgets.QSplitter(Qt.Horizontal)
        self.figureList = QtWidgets.QListWidget()
        self.figureList.setObjectName('studiesFigureList')
        _pointed(self.figureList, TIPS['figures'], KEYS['figures'])
        self.figure = ImageView()
        figs.addWidget(self.figureList)
        figs.addWidget(self.figure)
        figs.setSizes([260, 900])
        self.tabs.addTab(figs, 'Figures')
        self.fileList = QtWidgets.QListWidget()
        self.fileList.setObjectName('studiesFileList')
        _pointed(self.fileList, TIPS['files'], KEYS['files'])
        self.tabs.addTab(self.fileList, 'Files')
        self.trailView = SummaryBrowser()
        self.trailView.setObjectName('studiesTrailView')
        _pointed(self.trailView, TIPS['trail'], KEYS['trail'])
        self.tabs.addTab(self.trailView, 'Trail')
        rlay.addWidget(self.tabs, 1)
        split.addWidget(right)
        split.setSizes([420, 980])
        lay.addWidget(split, 1)

        self.filterEdit.textChanged.connect(self.fill_tree)
        self.publicBox.toggled.connect(self.fill_tree)
        self.chooseButton.clicked.connect(self.choose_folder)
        self.reloadButton.clicked.connect(self.reload)
        self.folderButton.clicked.connect(self.open_folder)
        self.tree.currentItemChanged.connect(self._current_changed)
        self.figureList.currentRowChanged.connect(self.show_figure)
        self.fileList.itemDoubleClicked.connect(self.open_file)
        self.reload()

    # ------------------------------------------------------------ reading

    def reload(self, *_):
        chosen = self.session_choice or self.host.chosen()
        self.private_dir, self.private_how = studies.find_private(chosen=chosen)
        self.private = studies.scan(self.private_dir, 'private') if self.private_dir else []
        public = studies.public_dir()
        self.public = studies.scan(public, 'public') if public else []
        if self.private_dir:
            short = os.path.join(os.path.basename(os.path.dirname(self.private_dir)), 'studies')
            self.where.setText('Private studies: %d, in %s' % (len(self.private), short))
            _pointed(self.where, '%s: the private repository, %s.' % (self.private_dir, self.private_how),
                     KEYS['where'])
        else:
            self.where.setText('Private studies: not downloaded' if self.private_how == 'not downloaded'
                               else 'Private studies: none found')
            _pointed(self.where, ('%s.' % (self.private_how[0].upper() + self.private_how[1:])
                                  if self.private_how != 'not downloaded' else TIPS['where']), KEYS['where'])
        self.fill_tree()

    def all_studies(self):
        return self.private + (self.public if self.publicBox.isChecked() else [])

    # ------------------------------------------------------------ the tree

    def _group(self, label, tip):
        g = QtWidgets.QTreeWidgetItem([label, '', ''])
        g.setToolTip(0, tip)
        g.setFlags(Qt.ItemIsEnabled)
        f = g.font(0)
        f.setBold(True)
        g.setFont(0, f)
        self.tree.addTopLevelItem(g)
        return g

    def _study_item(self, parent, s):
        it = QtWidgets.QTreeWidgetItem(parent, [s.title, s.status, s.date])
        it.setData(0, Qt.UserRole, s)
        lines = ['%s/%s' % (s.kind, s.name), s.path]
        lines += ['%s: %s' % kv for kv in sorted(s.meta.items()) if kv[0] != 'title']
        lines += s.problems
        it.setToolTip(0, '\n'.join(lines))
        it.setToolTip(1, STATUS_TIPS.get(s.status, ''))
        return it

    def fill_tree(self, *_):
        text = self.filterEdit.text().strip().lower()
        keep = self.current.path if self.current is not None else None
        self.tree.setSortingEnabled(False)
        self.tree.clear()
        if self.private_dir:
            g = self._group('Private', 'The private repository: %s (%s)' % (self.private_dir, self.private_how))
            for s in self.private:
                if s.matches(text):
                    self._study_item(g, s)
        else:
            self._group('Private: not downloaded', _pointed_text(TIPS['where'], KEYS['where']))
        if self.publicBox.isChecked():
            if studies.public_dir():
                g = self._group('Public', 'This checkout\'s docs/studies')
                for s in self.public:
                    if s.matches(text):
                        self._study_item(g, s)
            else:
                self._group('Public: on GitHub', 'This program carries no documents; the public studies are at '
                            + studies.PUBLIC_URL)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(0, Qt.AscendingOrder)
        self.tree.expandAll()
        items = self.study_items()
        pick = next((it for it in items if it.data(0, Qt.UserRole).path == keep), items[0] if items else None)
        if pick is not None:
            self.tree.setCurrentItem(pick)
        else:
            self.show_study(None)

    def study_items(self):
        """The tree's study rows, top to bottom."""
        out = []
        for i in range(self.tree.topLevelItemCount()):
            g = self.tree.topLevelItem(i)
            out += [g.child(j) for j in range(g.childCount())]
        return out

    def _current_changed(self, item, _previous=None):
        s = item.data(0, Qt.UserRole) if item is not None else None
        if s is not None:
            self.show_study(s)

    # ------------------------------------------------------------ one study

    def show_study(self, s):
        self.current = s
        self.figureList.clear()
        self.fileList.clear()
        self.folderButton.setEnabled(s is not None)
        if s is None:
            self.meta.setText('')
            self.summary.show_markdown('*No study to show.*', '')
            self.figure.show_image(None, '')
            self.tabs.setTabText(1, 'Figures')
            self.tabs.setTabText(2, 'Files')
            self.show_trail(None)
            return
        parts = [s.status]
        if s.meta.get('issue'):
            parts.append('issue #' + s.meta['issue'].lstrip('#'))
        if s.meta.get('script'):
            parts.append('made by ' + s.meta['script'] + (' at ' + s.meta['commit'] if s.meta.get('commit') else ''))
        if s.date:
            parts.append(s.date)
        if s.meta.get('released'):
            parts.append('released: ' + s.meta['released'])
        if s.meta.get('reason'):
            parts.append('not published: ' + s.meta['reason'])
        self.meta.setText('%s\n%s' % (s.title, ' · '.join(parts)))
        self.meta.setToolTip('\n'.join([STATUS_TIPS.get(s.status, ''), s.path] + s.problems))
        if s.summary:
            self.summary.show_markdown(s.body, os.path.dirname(s.summary))
        else:
            self.summary.show_markdown('*No summary in this folder.* See its figures and files.', s.path)
        for f in s.figures:
            self.figureList.addItem(f)
        for f in s.files:
            try:
                size = os.path.getsize(os.path.join(s.path, f))
            except OSError:
                size = 0
            item = QtWidgets.QListWidgetItem('%s   (%s)' % (f, _size(size)))
            item.setData(Qt.UserRole, f)
            self.fileList.addItem(item)
        self.tabs.setTabText(1, 'Figures (%d)' % len(s.figures))
        self.tabs.setTabText(2, 'Files (%d)' % len(s.files))
        if s.figures:
            self.figureList.setCurrentRow(0)
        else:
            self.figure.show_image(None, 'No figures in this study.')
        self.show_trail(s)

    def show_trail(self, s):
        """The Trail tab: the trail's README.md as python -m lss_toolbox.trail drew it, or how to draw it."""
        from lss_toolbox import trail
        folder = getattr(s, 'trail', None) if s is not None else None
        n = len(trail.read_trail(folder)) if folder else 0
        self.tabs.setTabText(3, 'Trail (%d)' % n if n else 'Trail')
        self.tabs.setTabEnabled(3, bool(n))
        if not n:
            self.trailView.show_markdown('*No step cards in this study.*', '')
            return
        readme = os.path.join(folder, trail.README)
        if os.path.isfile(readme):
            with open(readme, encoding='utf-8', errors='replace') as f:
                text = ''.join(line for line in f if not line.startswith('<!--'))
        else:
            text = ('*%d step cards, not drawn yet.* Draw them with `python -m lss_toolbox.trail %s`.'
                    % (n, folder))
        self.trailView.show_markdown(text, folder)

    def show_figure(self, row):
        s = self.current
        if s is None or not 0 <= row < len(s.figures):
            return
        self.figure.show_image(os.path.join(s.path, s.figures[row]), s.figures[row])

    def open_file(self, item):
        if self.current is not None:
            open_path(os.path.join(self.current.path, item.data(Qt.UserRole)))

    def open_folder(self, *_):
        if self.current is not None:
            open_path(self.current.path)

    # ------------------------------------------------------------ choosing the clone

    def _say(self, text):
        self.statusBar().showMessage(text, 15000)
        if self.host.notify:
            self.host.notify(text)

    def choose_folder(self, *_):
        start = os.path.dirname(os.path.dirname(self.private_dir)) if self.private_dir else os.path.expanduser('~')
        path = QtWidgets.QFileDialog.getExistingDirectory(self, 'The folder of your clone of %s' % studies.REPO_NAME,
                                                          start)
        if not path:
            return
        if studies.studies_dir(path) is None:
            self._say('%s holds no studies folder: choose your clone of %s.' % (path, studies.REPO_NAME))
            return
        err = self.host.choose(path)
        self.session_choice = path if err else None
        if err:
            self._say('The folder could not be kept in the preferences (%s); it holds for this session.' % err)
        if os.environ.get(studies.ENV):
            self._say('%s is set, and wins over the folder chosen.' % studies.ENV)
        self.reload()


def _size(n):
    for unit in ('bytes', 'kB', 'MB', 'GB'):
        if n < 1024 or unit == 'GB':
            return ('%d %s' if unit == 'bytes' else '%.1f %s') % (n, unit)
        n /= 1024.0


def main(argv=None):
    """The window on its own."""
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
    from views import addendumf1
    addendumf1.install(app)
    w = StudiesWindow()
    w.resize(1400, 900)
    w.show()
    return app.exec_()


if __name__ == '__main__':
    sys.exit(main())
