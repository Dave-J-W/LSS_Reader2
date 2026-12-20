"""m01 a2 (the owner's answer through main man, 2026-12-20): the Fit setup sub-tab's row "Default for new files" in
Checks and output, under Per-element fits. Its seven ticks show and set the preference ``mca_channels``, the detector
elements a newly opened file starts with when its workbook holds no choice of its own ([]: all). The open file's own
choice (the Data strip's ticks, kept in its workbook with the per-element fits on) is never changed by it, nothing is
redrawn, and no preset sees it. Seven-element data is synthetic (tests/synthetic/mca_elements.py, through
tests/test_gui_mca_elements.py's ``_spec`` and ``_open``), written under tmp_path."""
import pytest

import sweep
from test_gui_mca_elements import _boxes, _open, _spec

TIP = ("The detector elements a newly opened file starts with when its workbook holds no choice of its own; this "
       "file's own ticks are in the Data strip.")
ROW = 'mcaDefaultElementsRow'
NAMES = ['mcaDefaultElement%dCheckBox' % k for k in range(1, 8)]


@pytest.fixture
def me7(tmp_path):
    return _spec(tmp_path)           # beside its workbook: the directory a file opens with


def _row(w):
    from PyQt5.QtWidgets import QCheckBox
    return [w.mcaFitSetup.findChild(QCheckBox, n) for n in NAMES]


def _ticks(boxes):
    return [b.isChecked() for b in boxes]


def _list(w):
    return [w.ui.imageListWidget.item(k).text() for k in range(w.ui.imageListWidget.count())]


def test_all_or_none_ticked_is_all():
    """The one rule the Data strip and the row share (views.mcadatastrip.elements_choice): every element ticked, or
    none, is all ([]); a tick of an element not among those offered is left out."""
    from views.mcadatastrip import elements_choice
    assert elements_choice([], range(1, 8)) == []
    assert elements_choice(range(1, 8), range(1, 8)) == []
    assert elements_choice([2, 3], range(1, 8)) == [2, 3]
    assert elements_choice([1, 2, 3], (1, 2, 3)) == []
    assert elements_choice([2, 9], (1, 2, 3)) == [2]
    assert elements_choice([9], (1, 2, 3)) == []


@pytest.mark.gui
def test_the_row_sits_under_per_element_fits_and_shows_mca_channels(window, qapp, recorder):
    from PyQt5.QtWidgets import QFormLayout, QWidget
    from views.addendumtip import short_part
    w = window
    tab = w.mcaFitSetup
    form = tab.part('checks').form
    under, _ = form.getWidgetPosition(tab.control('checks.elements'))
    row = tab.findChild(QWidget, ROW)
    at, role = form.getWidgetPosition(row)
    assert (at, role) == (under + 1, QFormLayout.FieldRole)
    assert form.itemAt(at, QFormLayout.LabelRole).widget().text() == 'Default for new files'
    boxes = _row(w)
    assert all(b is not None for b in boxes) and [b.text() for b in boxes] == [str(k) for k in range(1, 8)]
    assert w.prefs.get('mca_channels', []) == [] and all(_ticks(boxes))        # [] is all: every tick on
    for b in boxes + [row]:
        assert short_part(b.toolTip(), True) == TIP and b.property('addendum') == 'mca.fit-setup.default-elements'
    w.setPreference('mca_channels', [2, 3])                                     # set elsewhere (a script): shown
    assert _ticks(boxes) == [False, True, True, False, False, False, False]
    assert recorder.exceptions == []


@pytest.mark.gui
def test_ticking_writes_mca_channels_and_all_or_none_is_stored_as_all(window, qapp, recorder):
    w = window
    boxes = _row(w)
    w.setPreference('mca_channels', [2, 3])
    boxes[3].setChecked(True)                                                   # element 4 added
    assert w.prefs['mca_channels'] == [2, 3, 4]
    boxes[1].setChecked(False)
    assert w.prefs['mca_channels'] == [3, 4]
    for k in (0, 1, 4, 5, 6):                                                   # every element ticked: all
        boxes[k].setChecked(True)
    assert w.prefs['mca_channels'] == [] and all(_ticks(boxes))
    w.setPreference('mca_channels', [5])
    boxes[4].setChecked(False)                                                  # none ticked: all, and shown so
    assert w.prefs['mca_channels'] == [] and all(_ticks(boxes))
    assert recorder.exceptions == []


@pytest.mark.gui
def test_with_per_element_fits_on_the_files_own_choice_is_untouched(window, qapp, me7, tmp_path, recorder,
                                                                    monkeypatch):
    from PyQt5.QtWidgets import QPushButton
    w = _open(window, qapp, me7, tmp_path, select=False)
    sweep._select_scans(w, qapp, None)
    w.findChild(QPushButton, 'mcaElementsCentrePushButton').click()            # this file's own choice: element 1
    qapp.processEvents()
    assert w.mcaChannels() == [1] and w.prefs['mca_channels'] == []
    strip, listed = _ticks(_boxes(w)), _list(w)
    redrawn = []
    monkeypatch.setattr(w, 'updateMcaImageList', lambda *a, **k: redrawn.append('list'))
    monkeypatch.setattr(w, 'mcaRebuildSpectra', lambda *a, **k: redrawn.append('sums'))
    _row(w)[4].setChecked(False)                                                # the default: all but element 5
    qapp.processEvents()
    assert w.prefs['mca_channels'] == [1, 2, 3, 4, 6, 7]
    assert w.mcaChannels() == [1] and w.mcaElementsChosen == [1]
    assert _ticks(_boxes(w)) == strip and _list(w) == listed and redrawn == []
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_file_with_no_choice_of_its_own_keeps_the_sum_it_shows(window, qapp, me7, tmp_path, recorder, monkeypatch):
    """A default is for files opened later: the open file, which took the default as it opened, keeps that sum."""
    w = _open(window, qapp, me7, tmp_path, select=False)
    sweep._select_scans(w, qapp, None)
    assert w.mcaElementsChosen is None and w.mcaChannels() == []
    strip, listed = _ticks(_boxes(w)), _list(w)
    redrawn = []
    monkeypatch.setattr(w, 'updateMcaImageList', lambda *a, **k: redrawn.append('list'))
    monkeypatch.setattr(w, 'mcaRebuildSpectra', lambda *a, **k: redrawn.append('sums'))
    for k in (1, 2, 3):
        _row(w)[k].setChecked(False)
    qapp.processEvents()
    assert w.prefs['mca_channels'] == [1, 5, 6, 7]
    assert w.mcaChannels() == [] and _ticks(_boxes(w)) == strip and _list(w) == listed and redrawn == []
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_data_strip_with_per_element_fits_off_updates_the_row(window, qapp, me7, tmp_path, recorder):
    w = _open(window, qapp, me7, tmp_path, on=False, select=False)
    sweep._select_scans(w, qapp, None)
    sent = []
    w.mcaFitSetup.defaultElementsChosen.connect(sent.append)
    for k in (2, 3, 4, 5, 6):
        _boxes(w)[k].setChecked(False)                                         # the strip: elements 1 and 2
        qapp.processEvents()
    assert w.prefs['mca_channels'] == [1, 2]
    assert _ticks(_row(w)) == [True, True, False, False, False, False, False]
    assert sent == []                                                           # followed quietly: no loop
    from PyQt5.QtWidgets import QPushButton
    w.findChild(QPushButton, 'mcaElementsAllPushButton').click()
    qapp.processEvents()
    assert w.prefs['mca_channels'] == [] and all(_ticks(_row(w))) and sent == []
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_preset_applied_leaves_the_row_and_mca_channels_alone(window, qapp, recorder):
    from lss_core import mcapresets
    w = window
    tab = w.mcaFitSetup
    w.setPreference('mca_channels', [2, 3])
    name, changed = tab.presetName(), tab.changed()
    _row(w)[5].setChecked(True)                                                 # the row is no row of the preset
    assert w.prefs['mca_channels'] == [2, 3, 6]
    assert tab.presetName() == name and tab.changed() == changed
    combo = tab.presetCombo
    other = next(i for i in range(combo.count())
                 if (combo.itemData(i) or (None,))[0] == 'built-in' and combo.itemText(i) != name)
    combo.setCurrentIndex(other)
    combo.activated.emit(other)                                                 # a preset chosen, as the user does
    qapp.processEvents()
    assert w.prefs['mca_channels'] == [2, 3, 6]
    assert _ticks(_row(w)) == [False, True, True, False, False, True, False]
    w.mcaPresetApply(mcapresets.built_in(mcapresets.start_id()), base=('built-in', mcapresets.start_id()))
    qapp.processEvents()
    assert w.prefs['mca_channels'] == [2, 3, 6]
    assert _ticks(_row(w)) == [False, True, True, False, False, True, False]
    assert 'mca_channels' not in mcapresets.to_json(tab.preset())
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_new_file_opened_with_no_saved_choice_starts_with_the_default(window, qapp, me7, tmp_path, recorder):
    w = _open(window, qapp, me7, tmp_path, select=False)
    sweep._select_scans(w, qapp, None)
    for k in (0, 2, 3, 5, 6):
        _row(w)[k].setChecked(False)                                            # the default: elements 2 and 5
    qapp.processEvents()
    assert w.prefs['mca_channels'] == [2, 5] and w.mcaChannels() == []        # the open file keeps its sum
    second = _spec(tmp_path / 'second', name='n')                               # no workbook: no choice of its own
    w = _open(w, qapp, second, tmp_path / 'second', select=False)
    sweep._select_scans(w, qapp, None)
    assert w.mcaElementsChosen is None and w.mcaChannels() == [2, 5]
    assert _ticks(_boxes(w)) == [False, True, False, False, True, False, False]
    assert all(t.endswith('ch 2,5') for t in _list(w)) and len(_list(w)) == 3
    assert _ticks(_row(w)) == [False, True, False, False, True, False, False]
    assert recorder.exceptions == []
