"""#299 (the owner, 2026-11-30): the main window's tabs at the font size of the menu bar. On Windows the menu
bar has the system menu font (Segoe UI 9 pt) and tab bars the dialog font (about 8 pt): here the menu bar's
font is made larger than the tab bars' before a window is built, as on Windows, and the tabs follow."""
import pytest
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import QApplication

pytestmark = pytest.mark.gui


def test_the_tabs_take_the_menu_bars_font(qapp, recorder, tmp_path, monkeypatch):
    from mainwindow import MainWindow
    saved = {k: QApplication.font(k) for k in ('QMenuBar', 'QTabBar')}
    menu = QFont(saved['QMenuBar'])
    menu.setPointSizeF(saved['QTabBar'].pointSizeF() + 3)       # the menu font larger, as on Windows
    try:
        QApplication.setFont(menu, 'QMenuBar')
        w = MainWindow()
        try:
            tabs = w.ui.PlotWidget.tabBar()
            tabs.ensurePolished()                                # class fonts apply when a widget is polished
            assert QApplication.font('QTabBar').pointSizeF() == menu.pointSizeF()
            assert tabs.font().pointSizeF() == QApplication.font('QMenuBar').pointSizeF() == menu.pointSizeF()
        finally:
            w.close()
            w.deleteLater()
    finally:
        for k, f in saved.items():
            QApplication.setFont(f, k)
    assert recorder.exceptions == []
