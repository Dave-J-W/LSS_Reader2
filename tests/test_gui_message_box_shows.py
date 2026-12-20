"""#845: a QMessageBox shown (not exec'd) under the test platform.

On Windows, Qt 5.15's ``QMessageBox::showEvent`` asks the platform for the window's native system menu, to grey its
Close item when the box has no escape button. The offscreen and minimal platforms have no native interface, so that
call dereferences a null pointer and the process dies ("Windows fatal exception: access violation"). It happens
with any parent, modality or icon. On the real Windows platform, which users get, the box shows fine (measured
2026-12-20). CI runs on Linux, where the call is not compiled in, so only a Windows test run met it:
``test_gui_reader_lock.py``'s two tests of the release-request box (the workbook's non-modal "… asks for the write
access" box).

``conftest.py`` gives QMessageBox, on Windows under those two platforms only, a Python ``showEvent`` and
``closeEvent`` that do Qt's work but the system-menu call (``_message_boxes_show_offscreen``). These tests hold what
the window relies on, on every platform: Qt's own code on Linux and the real Windows platform, the stand-in on
Windows under offscreen."""
import sys

import pytest

pytestmark = pytest.mark.gui


def _box(qapp, *buttons):
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import QMessageBox
    box = QMessageBox(QMessageBox.Question, 'Workbook', 'Someone asks for the write access to this workbook.')
    made = [box.addButton(text, role) for text, role in buttons]
    box.setWindowModality(Qt.NonModal)
    return box, made


def test_a_non_modal_box_shows_and_a_button_closes_it(qapp):
    from PyQt5.QtWidgets import QMessageBox
    box, (release, keep) = _box(qapp, ('Release', QMessageBox.AcceptRole), ('Keep', QMessageBox.RejectRole))
    clicked = []
    box.buttonClicked.connect(clicked.append)
    box.show()
    qapp.processEvents()
    assert box.isVisible() and not box.isModal()
    release.click()
    qapp.processEvents()
    assert clicked == [release] and not box.isVisible()


def test_a_box_with_no_button_gets_ok_when_shown(qapp):
    from PyQt5.QtWidgets import QMessageBox
    box, _made = _box(qapp)
    box.show()
    qapp.processEvents()
    assert [box.standardButton(b) for b in box.buttons()] == [QMessageBox.Ok]
    box.buttons()[0].click()
    qapp.processEvents()
    assert not box.isVisible()


@pytest.mark.parametrize('roles, closes', [
    (('AcceptRole', 'RejectRole'), True),          # one RejectRole button: the escape button
    (('AcceptRole',), True),                       # a single button is the escape button
    (('AcceptRole', 'AcceptRole'), False),         # no escape button: close() is refused, as Qt refuses it
])
def test_close_follows_the_escape_button(qapp, roles, closes):
    from PyQt5.QtWidgets import QMessageBox
    box, _made = _box(qapp, *[('b%d' % i, getattr(QMessageBox, r)) for i, r in enumerate(roles)])
    box.show()
    qapp.processEvents()
    box.close()
    qapp.processEvents()
    assert box.isVisible() is (not closes)
    box.hide()


def test_the_stand_in_is_on_only_where_qt_would_crash(qapp):
    from PyQt5.QtGui import QGuiApplication
    from PyQt5.QtWidgets import QMessageBox
    import conftest
    wanted = sys.platform == 'win32' and QGuiApplication.platformName() in ('offscreen', 'minimal')
    assert conftest._offscreen_platform_on_windows() is wanted
    assert (QMessageBox.showEvent is conftest._offscreen_box_show) is wanted
    assert (QMessageBox.closeEvent is conftest._offscreen_box_close) is wanted
