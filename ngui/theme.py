"""Palette and style sheet of the ngui window only (docs/gui/prototype.md, principle 12).

Nothing here touches the application: no QApplication.setStyle, setPalette or
setStyleSheet. ``apply(widget)`` gives one top-level ngui widget (the window
or one of its sketch dialogs) Qt's Fusion style, one light palette and the
style sheet below. The real window takes only the tab rules, scoped to its own
tab widgets by name (``tab_sheet``, #585).
"""
from PyQt5.QtGui import QColor, QPalette

ACCENT = '#2f6fdf'          # the one accent colour: current tab, primary action of a group
ACCENT_DARK = '#2457b3'
WINDOW = '#eef0f3'          # background behind the cards
CARD = '#ffffff'
BORDER = '#d5d9e0'
TEXT = '#1f2329'
MUTED = '#5d6573'           # captions, provenance, disabled placeholders (still readable)
FIELD = '#f8f9fb'

SHEET = """
QMainWindow#ngui_window, QDialog { background: %(WINDOW)s; }
QWidget { font-size: 9pt; color: %(TEXT)s; }
QFrame[nguiCard="true"] { background: %(CARD)s; border: 1px solid %(BORDER)s; border-radius: 6px; }
QLabel[nguiTitle="true"] { font-weight: 600; font-size: 9.5pt; color: %(TEXT)s; }
QLabel[nguiRole="true"] { color: %(MUTED)s; font-size: 7.5pt; }
QLabel[nguiCaption="true"] { color: %(MUTED)s; font-size: 8pt; }
QLabel:disabled, QCheckBox:disabled, QRadioButton:disabled { color: %(MUTED)s; }
QLineEdit, QComboBox, QAbstractSpinBox, QListWidget, QTableWidget, QPlainTextEdit {
    background: %(FIELD)s; border: 1px solid %(BORDER)s; border-radius: 3px; padding: 1px 4px; }
QLineEdit:disabled, QComboBox:disabled, QAbstractSpinBox:disabled, QListWidget:disabled,
QTableWidget:disabled, QPlainTextEdit:disabled { color: %(MUTED)s; }
QPushButton { background: #f4f5f7; border: 1px solid %(BORDER)s; border-radius: 4px; padding: 3px 10px; }
QPushButton:disabled { color: %(MUTED)s; }
QPushButton[nguiPrimary="true"] { background: %(ACCENT)s; color: white; border: 1px solid %(ACCENT_DARK)s;
    font-weight: 600; }
QPushButton[nguiPrimary="true"]:disabled { background: #7fa3e8; color: white; border-color: #6d93db; }
QPushButton[nguiLink="true"] { background: transparent; border: 1px dashed %(BORDER)s; color: %(ACCENT_DARK)s; }
QToolButton[nguiFold="true"] { border: none; font-weight: 600; font-size: 9.5pt; text-align: left; }
QPushButton[nguiProvenance="true"] { border: none; background: transparent; color: %(MUTED)s; font-size: 8pt;
    text-align: left; padding: 1px 2px; }
QPushButton[nguiProvenance="true"]:hover { color: %(ACCENT_DARK)s; text-decoration: underline; }
QPushButton[nguiProvenance="true"]::menu-indicator { width: 0px; }
QToolButton[nguiToggle="true"] { border: 1px solid %(BORDER)s; border-radius: 4px; padding: 2px 8px;
    background: #f4f5f7; }
QToolButton[nguiToggle="true"]:checked { background: %(ACCENT)s; color: white; border-color: %(ACCENT_DARK)s; }
QLabel[nguiState="true"] { border: 1px solid %(BORDER)s; border-radius: 8px; padding: 0px 8px;
    background: %(CARD)s; color: %(TEXT)s; font-size: 8pt; }
QFrame[nguiVerdict="true"] { background: #fff7f0; border: 1px solid #e07b39; border-left: 5px solid #e07b39;
    border-radius: 6px; }
QLabel[nguiVerdictHead="true"] { font-size: 12pt; font-weight: 600; }
QTabWidget::pane { border: 1px solid %(BORDER)s; border-radius: 4px; background: %(WINDOW)s; top: -1px; }
QTabBar { font-weight: 600; }
QTabBar::tab { background: #e2e5ea; border: 1px solid %(BORDER)s; border-bottom: none; padding: 5px 12px;
    margin-right: 2px; border-top-left-radius: 5px; border-top-right-radius: 5px; color: %(TEXT)s;
    font-weight: normal; }
QTabBar::tab:selected { background: %(CARD)s; border-top: 3px solid %(ACCENT)s; font-weight: 600; }
QTabWidget#ngui_tabs > QTabBar { font-size: 10pt; }
QTabWidget#ngui_tabs > QTabBar::tab { padding: 6px 16px; font-size: 10pt; }
QDockWidget { font-weight: 600; }
QDockWidget::title { background: #e2e5ea; padding: 4px 6px; }
QStatusBar { background: #e2e5ea; border-top: 1px solid %(BORDER)s; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QHeaderView::section { background: #eceef2; border: none; border-right: 1px solid %(BORDER)s;
    padding: 2px 4px; color: %(MUTED)s; }
""" % dict(ACCENT=ACCENT, ACCENT_DARK=ACCENT_DARK, WINDOW=WINDOW, CARD=CARD, BORDER=BORDER, TEXT=TEXT,
           MUTED=MUTED, FIELD=FIELD)


TAB = '#e2e5ea'             # a tab not on show (SHEET's QTabBar::tab)
TAB_HOVER = '#f4f5f7'       # a tab under the mouse, not on show
HANDLE_HOVER = '#9db9ef'    # a splitter's handle under the mouse: a light ACCENT


def handle_sheet():
    """A splitter handle's own sheet (#585): drawn BORDER grey, a light accent under the mouse, so that a division
    that can be dragged is seen. For the QSplitterHandle itself: on a QSplitter a sheet reaches every control of its
    panes (a spin box 56 -> 46 px, measured). Only the background is drawn on a handle (a border was not)."""
    return ('QSplitterHandle { background: %s; }\nQSplitterHandle:hover { background: %s; }\n'
            % (BORDER, HANDLE_HOVER))


def tab_sheet(*names, font_pt=None, pane=True):
    """SHEET's tab rules (the pane's border; tabs on a light grey with a border; the tab on show white and bold under a
    3 px ACCENT top edge), scoped to the QTabWidgets named ``names`` and to their own tab bars only, for a window
    outside ngui (the main window, #585): no Fusion, no palette, nothing else of the sheet. A tab under the mouse
    turns lighter; a disabled tab is written in MUTED; the scroll arrows of a bar wider than its window stay opaque.

    ``font_pt``: the tabs' text size in points (a style sheet otherwise takes the parent's font, not one set for the
    QTabBar class). The bar's own font is the bold one: Qt sizes every tab by the bar's font, so the tab on show has
    room for its bold title (with a normal bar font it was cut at both ends), the others a little more room.

    ``pane=False``: the tab rules only, for a sheet set on the tab bar itself. A sheet on a QTabWidget (which the
    pane's rule needs) reaches every widget of its pages: in the main window it changed their controls' sizes (combo
    boxes up to 87 px wider, spin boxes 10 px narrower, measured), so there the bars take the sheet."""
    rules = []
    font = 'font-size: %rpt; ' % float(font_pt) if font_pt else ''      # the size exactly, as set
    for name in names:
        w = 'QTabWidget#%s' % name
        if pane:
            rules.append("""
%(w)s::pane { border: 1px solid %(BORDER)s; border-radius: 4px; background: %(WINDOW)s; top: -1px; }""" % dict(
                w=w, BORDER=BORDER, WINDOW=WINDOW))
        rules.append("""
%(w)s > QTabBar { %(font)sfont-weight: 600; }
%(w)s > QTabBar::tab { background: %(TAB)s; border: 1px solid %(BORDER)s; border-bottom: none; padding: 5px 12px;
    margin-right: 2px; border-top-left-radius: 5px; border-top-right-radius: 5px; color: %(TEXT)s;
    font-weight: normal; }
%(w)s > QTabBar::tab:selected { background: %(CARD)s; border-top: 3px solid %(ACCENT)s; font-weight: 600; }
%(w)s > QTabBar::tab:hover:!selected { background: %(TAB_HOVER)s; }
%(w)s > QTabBar::tab:disabled { color: %(MUTED)s; }
%(w)s > QTabBar QToolButton { background: %(CARD)s; border: 1px solid %(BORDER)s; border-radius: 3px; }
%(w)s > QTabBar QToolButton:disabled { background: %(WINDOW)s; }
""" % dict(w=w, ACCENT=ACCENT, WINDOW=WINDOW, CARD=CARD, BORDER=BORDER, TEXT=TEXT, MUTED=MUTED, TAB=TAB,
           TAB_HOVER=TAB_HOVER, font=font))
    return ''.join(rules).lstrip('\n')


def palette():
    p = QPalette()
    for group in (QPalette.Active, QPalette.Inactive, QPalette.Disabled):
        p.setColor(group, QPalette.Window, QColor(WINDOW))
        p.setColor(group, QPalette.Base, QColor(FIELD))
        p.setColor(group, QPalette.AlternateBase, QColor('#f1f3f6'))
        p.setColor(group, QPalette.Button, QColor('#f4f5f7'))
        p.setColor(group, QPalette.Highlight, QColor(ACCENT))
        p.setColor(group, QPalette.HighlightedText, QColor('white'))
        p.setColor(group, QPalette.ToolTipBase, QColor('#fffdf2'))
        p.setColor(group, QPalette.ToolTipText, QColor(TEXT))
        fg = QColor(MUTED) if group == QPalette.Disabled else QColor(TEXT)
        for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
            p.setColor(group, role, fg)
    return p


def apply(top):
    """Fusion style, the palette and the sheet on ``top`` and every widget under it."""
    from PyQt5.QtWidgets import QApplication, QStyleFactory, QWidget
    style = getattr(top, '_ngui_style', None)
    if style is None:
        style = QStyleFactory.create('Fusion')
        if style is not None:
            # Not a child of the window: children are deleted in creation order, so the style went before the
            # widgets that still use it (a matplotlib toolbar's buttons unpolished against it: an access
            # violation when the window was deleted). It is disposed of after the window instead.
            style.setParent(QApplication.instance())
            style.setObjectName('ngui_style')
            top.destroyed.connect(style.deleteLater)
        top._ngui_style = style
    top.setPalette(palette())
    top.setStyleSheet(SHEET)
    if style is not None:
        for w in [top] + top.findChildren(QWidget):
            w.setStyle(style)


def chip_icon(colour, size=12):
    """A small rounded colour square for a tab title (always beside its text)."""
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QIcon, QPainter, QPixmap
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(colour))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(1, 1, size - 2, size - 2, 3, 3)
    p.end()
    return QIcon(pm)
