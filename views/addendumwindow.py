"""Help › Addendum…: the manual's Addendum in the reader, one window per application (the spec of 2026-12-14). A tree
of the 14 sections with their entries, a search, the entry's text; links move between entries, or open a manual
chapter."""
import logging
import os

from PyQt5 import sip
from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (QApplication, QLineEdit, QSplitter, QTextBrowser, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                             QWidget)

from lss_core import addendum

MANUAL_URL = 'https://github.com/Dave-J-W/LSS_Reader2/blob/main/docs/manual/'
KEY, SECTION = Qt.UserRole, Qt.UserRole + 1
_win = None
log = logging.getLogger(__name__)


class AddendumWindow(QWidget):
    def __init__(self, book=None):
        super().__init__(None, Qt.Window)
        self.setObjectName('addendumWindow')
        self.setWindowTitle('Addendum')
        self.book = book or addendum.cached()
        self.search = QLineEdit()
        self.search.setObjectName('addendumSearch')
        self.search.setPlaceholderText('Search the Addendum')
        self.search.setClearButtonEnabled(True)
        self.tree = QTreeWidget()
        self.tree.setObjectName('addendumTree')
        self.tree.setHeaderHidden(True)
        self.text = QTextBrowser()
        self.text.setObjectName('addendumText')
        self.text.setOpenLinks(False)
        self.text.anchorClicked.connect(self._link)
        left = QWidget()
        lay = QVBoxLayout(left)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.search)
        lay.addWidget(self.tree)
        split = QSplitter()
        split.addWidget(left)
        split.addWidget(self.text)
        split.setStretchFactor(1, 3)
        outer = QVBoxLayout(self)
        outer.addWidget(split)
        self.resize(900, 600)
        self._items = {}
        self._fill()
        self.tree.currentItemChanged.connect(self._chosen)
        self.search.textChanged.connect(self._filter)

    def _fill(self):
        for n, s in sorted(self.book.sections.items()):
            top = QTreeWidgetItem(['%d. %s' % (n, s.name)])
            top.setData(0, SECTION, n)
            self.tree.addTopLevelItem(top)
            for e in sorted((e for e in self.book.entries.values() if e.section == n), key=lambda e: e.title.lower()):
                it = QTreeWidgetItem([e.title])
                it.setData(0, KEY, e.key)
                top.addChild(it)
                self._items[e.key] = it

    def _chosen(self, item, _old=None):
        if item is None:
            return
        key = item.data(0, KEY)
        if key:
            self.text.setMarkdown(addendum.entry_markdown(self.book.entries[key], self.book))
        else:
            self.text.setMarkdown(addendum.section_markdown(item.data(0, SECTION), self.book))

    def _filter(self, text):
        t = text.strip().lower()
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            seen = 0
            for j in range(top.childCount()):
                it = top.child(j)
                e = self.book.entries[it.data(0, KEY)]
                hit = not t or t in e.title.lower() or t in e.text.lower()
                it.setHidden(not hit)
                seen += hit
            top.setHidden(bool(t) and not seen)
            top.setExpanded(bool(t) and bool(seen))

    def show_entry(self, key):
        it = self._items.get(key)
        if it is None:
            return False
        if it.isHidden() or it.parent().isHidden():
            self.search.clear()                      # the filter must not hide the entry being shown
        it.parent().setExpanded(True)
        if self.tree.currentItem() is it:
            self._chosen(it)
        else:
            self.tree.setCurrentItem(it)             # currentItemChanged renders it, once
        return True

    def show_section(self, number):
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            if top.data(0, SECTION) == number:
                self.tree.setCurrentItem(top)
                self._chosen(top)
                return True
        return False

    def _link(self, url):
        s = url.toString()
        if s.startswith('#') or s.startswith('addendum.md#'):
            key = s.split('#', 1)[1]
            if not self.show_entry(key):
                log.warning('Addendum: a link to the unknown entry %r', key)
        elif '.md' in s and '://' not in s:
            open_manual(s)
        else:
            QDesktopServices.openUrl(url)


def open_addendum(key=None):
    """Show (or raise) the window, at the entry ``key`` when there is one."""
    global _win
    if _win is None or sip.isdeleted(_win):
        _win = AddendumWindow()
    # a modal dialog blocks every window outside its own tree: while one is open, the Addendum is its child window
    modal = QApplication.activeModalWidget()
    if modal is not None and _win.parentWidget() is not modal:
        _win.setParent(modal, Qt.Window)
    elif modal is None and _win.parentWidget() is not None:
        _win.setParent(None, Qt.Window)
    _win.show()
    _win.raise_()
    _win.activateWindow()
    if key:
        _win.show_entry(key)
    return _win


def open_manual(name):
    """A manual chapter (``name``, e.g. '08_fluorescence.md#fit-lines'): the local file, else its page on GitHub."""
    path = os.path.join(addendum.manual_dir(), name.split('#', 1)[0])
    url = QUrl.fromLocalFile(path) if os.path.exists(path) else QUrl(MANUAL_URL + name)
    QDesktopServices.openUrl(url)
