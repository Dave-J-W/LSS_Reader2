"""F17 in the window (#237): a Pilatus 1M scan's frames are found in pilatus1m/ (its header's #B5), beside a 100K
scan whose frames stay in pilatus/; the frames say which detector made them; a missing pilatus1m/ is asked for
once, on its own."""
import os
import shutil

import numpy as np
import pytest

import sweep
from test_pilatus_1m import _write_1m, W, H

pytestmark = pytest.mark.gui


def _open(w, qapp, spec, tmp_path):
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path / 'out')
    qapp.processEvents()


def test_both_detectors_list_their_frames(window, qapp, recorder, tmp_path):
    spec = _write_1m(str(tmp_path / 'data'))
    w = window
    _open(w, qapp, spec, tmp_path)
    home = os.path.dirname(spec)
    assert w.pilDirs == {'pilatus': os.path.join(home, 'pilatus'), 'pilatus1m': os.path.join(home, 'pilatus1m')}
    # one scan at a time (scans with different columns are not listed together, as before)
    def frames_of(row):
        sweep._select_scans(w, qapp, [row])
        qapp.processEvents()
        return [w.ui.imageListWidget.item(k).text() for k in range(w.ui.imageListWidget.count())]
    t1 = frames_of(w.scanRow(1))
    assert len(t1) == 3 and all(t.startswith('S# 1\t') and '1M' not in t for t in t1)
    assert all(os.sep + 'pilatus' + os.sep in p for p in w.pilFileNames)
    t2 = frames_of(w.scanRow(2))
    assert len(t2) == 4 and all(t.startswith('S# 2\t') and t.endswith('\tPilatus 1M') for t in t2)
    assert all(os.sep + 'pilatus1m' + os.sep in p for p in w.pilFileNames)
    assert w.pil_PDist[0] == w.pil_Dist[0]                     # no S4 distance in #B5: the sample-detector one
    sweep._select_images(w, qapp, [0])
    qapp.processEvents()
    assert np.shape(w.pilData[0]) == (W, H) and w.pilTitle(0).endswith('· Pilatus 1M')
    assert w.dataCounts({1: 3, 2: 4}) == {1: 3, 2: 4}         # frames on disk, each scan in its own folder (live)
    assert recorder.exceptions == []


def test_a_missing_1m_folder_is_asked_for_alone(window, qapp, recorder, tmp_path):
    spec = _write_1m(str(tmp_path / 'data'))
    shutil.rmtree(os.path.join(os.path.dirname(spec), 'pilatus1m'))
    w = window
    _open(w, qapp, spec, tmp_path)
    assert any('"pilatus1m" was not found' in m for m in recorder.messages)
    assert not any('"pilatus" was not found' in m for m in recorder.messages)      # the 100K folder is there
    sweep._select_scans(w, qapp, [w.scanRow(1)])
    assert w.ui.imageListWidget.count() == 3                  # the 100K scan still lists its frames
    sweep._select_scans(w, qapp, [w.scanRow(2)])
    assert w.ui.imageListWidget.count() == 0                  # the 1M scan: its folder was not chosen
    assert recorder.exceptions == []
