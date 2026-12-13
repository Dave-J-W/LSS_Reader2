"""GIOXS in the core (#399 part 4, Task 1): the window's reduction (``MainWindow.pilGioxsRun``) moved into
lss_core.gioxs, ``Experiment.gioxs`` reading the frames from disk, and the window calling the core.

The golden (``tests/reference/gioxs_golden.npz``) holds the window's numbers before the move: its profiles, the
background profile and the names, for Average frames all, 2 and 3 and Average points 1 and 3, on a synthetic
GIXOS-like set (tests/synthetic/gid_pinhole: Det_Th 0.3°, a flat diffuse truth, and a level taken with the sample
1 mm lower at 0.4 of the counts as the background). ``LSS_UPDATE_GIOXS_GOLDEN=1`` rewrote it once, on the code
before the move; it is never rewritten after."""
import os

import numpy as np
import pytest

from synthetic import gid_pinhole as gp

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'gioxs_golden.npz')
UPDATE = os.environ.get('LSS_UPDATE_GIOXS_GOLDEN', '') == '1'
POINTS = 4                     # frames per scan
SAMPLE, BACKGROUND = (1, 2), (3,)
AVEFRAMES = ('all', 2, 3)      # 'all': the dialog's default, every selected frame in one group
AVEPOINTS = (1, 3)


def gixos_set(root):
    """(SPEC path, truth): two sample scans of POINTS frames at Det_Th 0.3° and a Qz just above the specular one, and
    two scans with the sample 1 mm lower at 0.4 of the counts (the background; only the first is used), Poisson
    counts (seed 448)."""
    truth = gp.RodTruth(rods=(), tilt_per_deg=0.0, diffuse=2e-3)
    q = 1.001 * float(gp.level_betas(1)[0][0])
    return gp.make_set(str(root), name='gixos', levels=[q, q], scans_per_level=2, points=POINTS, dth=(0.3, 0.3),
                       seed=448, truth=truth, level_scales=[1.0, 0.4],
                       sample_h=[None, gp._P_VALUES['Sample_H'] - 1.0])


def _rows(w, scans):
    return [w.scanRow(n) for n in scans]


def _window_gioxs(w, qapp, spec, tmp_path):
    """The window with the sample scans' frames read against the background scan's frames; returns the frames."""
    import sweep
    w.prefs['auto_save'] = False
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, _rows(w, BACKGROUND))
    w.flushPendingSelection()
    sweep._select_images(w, qapp)
    qapp.processEvents()
    w.addBGImagestoList()
    sweep._select_scans(w, qapp, _rows(w, SAMPLE))
    w.flushPendingSelection()
    sweep._select_images(w, qapp)
    qapp.processEvents()
    lw = w.ui.backgroundListWidget
    lw.selectAll()
    qapp.processEvents()
    assert len(w.selectedBgFrameNums) == POINTS
    assert len(w.selectedPilFramesNums) == POINTS * len(SAMPLE)
    assert set(w.pilGIOXSData) >= set(int(i) for i in w.selectedPilFramesNums)


def _run(w, qapp, aveframe, avepoint):
    w.uipdgioxs.frameLineEdit.setText(str(len(w.selectedPilFramesNums) if aveframe == 'all' else aveframe))
    w.uipdgioxs.pointLineEdit.setText(str(avepoint))
    w.pilGioxsRun()
    qapp.processEvents()
    data = [np.array(w.gioxsdata[k], float) for k in sorted(w.gioxsdata)]
    names = [w.gioxsname[k] for k in sorted(w.gioxsname)]
    return data, np.array(w.gioxsbgdata, float), names


def _key(aveframe, avepoint):
    return '%s_%s' % (aveframe, avepoint)


def _close(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=1e-12, atol=0, equal_nan=True)


def test_window_gioxs_golden(window, qapp, recorder, tmp_path):
    """The window's GIOXS numbers equal the golden written before the reduction moved into lss_core (1e-12
    relative): the profiles of each group, the background profile and the export names."""
    spec, _ = gixos_set(tmp_path / 'data')
    w = window
    _window_gioxs(w, qapp, spec, tmp_path)
    w.gioxsDisplay()
    qapp.processEvents()
    got = {}
    for af in AVEFRAMES:
        for ap in AVEPOINTS:
            data, bg, names = _run(w, qapp, af, ap)
            k = _key(af, ap)
            got[k + '_bg'] = bg
            got[k + '_names'] = np.array(names)
            for i, d in enumerate(data):
                got['%s_data_%d' % (k, i)] = d
    assert recorder.exceptions == []
    if UPDATE:
        os.makedirs(os.path.dirname(GOLDEN), exist_ok=True)
        np.savez(GOLDEN, **got)
    with np.load(GOLDEN) as ref:
        assert sorted(ref.files) == sorted(got)
        for k in got:
            if k.endswith('_names'):
                assert list(ref[k]) == list(got[k]), k
            else:
                assert _close(got[k], ref[k]), k
    # the groups as the dialog makes them: all in one, 2 by 2, and 3, 3, 2 (the remainder last)
    assert [len([k for k in got if k.startswith(_key(af, 1) + '_data_')]) for af in AVEFRAMES] == [1, 4, 3]
    assert list(got[_key(3, 1) + '_names']) == ['_frame0-2_gio.txt', '_frame3-5_gio.txt', '_frame6-7_gio.txt']
