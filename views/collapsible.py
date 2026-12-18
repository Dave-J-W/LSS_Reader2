"""A group that folds: an arrow button for its title over its content (a form). Used by the MCA tab's Fit setup
sub-tab (#738: each part, and each part's Advanced fold) and the older Fit options panel (``views.mcapresetpanel``)."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFormLayout, QToolButton, QVBoxLayout, QWidget

from views import addendumtip


class Collapsible(QWidget):
    """A group that folds: an arrow button for its title over its content (a form)."""

    def __init__(self, title, name, tip, parent=None, expanded=True):
        """``tip``: the title's (short, key) pair (``addendumtip.tip``); a click on the title folds the group."""
        super().__init__(parent)
        self.setObjectName(name)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        self.button = b = QToolButton(self)
        b.setText(title)
        b.setCheckable(True)
        b.setChecked(True)
        b.setAutoRaise(True)
        b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        b.setArrowType(Qt.DownArrow)
        addendumtip.tip(b, *tip)
        self.content = QWidget(self)
        self.form = QFormLayout(self.content)
        self.form.setContentsMargins(14, 0, 0, 0)
        lay.addWidget(b)
        lay.addWidget(self.content)
        b.toggled.connect(self._toggled)
        if not expanded:
            self.setExpanded(False)

    def _toggled(self, on):
        self.button.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
        self.content.setVisible(bool(on))

    def setExpanded(self, on):
        self.button.setChecked(bool(on))
        self._toggled(bool(on))

    def isExpanded(self):
        return self.button.isChecked()
