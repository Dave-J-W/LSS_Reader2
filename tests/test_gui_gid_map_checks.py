"""C1 (#465): the window's checks for "is there a GID map?" (getattr(self, 'pilGIDData', None) is None) found the
dead method pilGIDData, never None, so Save GID Data went on to its file dialog with no map."""
import pytest

pytestmark = pytest.mark.gui


def test_no_gid_map_before_one_is_made(window, recorder):
    import mainwindow
    assert not hasattr(mainwindow.MainWindow, 'pilGIDData')
    assert getattr(window, 'pilGIDData', None) is None
    assert recorder.exceptions == []


def test_save_gid_data_without_a_map_says_so(window, recorder):
    window.ui.pilAxesComboBox.setCurrentIndex(window.ui.pilAxesComboBox.findText('Q'))
    recorder.save_name = ''
    window.saveGIDData()
    assert any('Make a GID map first' in m for m in recorder.messages)
    assert recorder.exceptions == []
