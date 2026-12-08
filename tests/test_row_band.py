"""#506 (owner, 2026-12-07: "flag it only"): a 1M signal box's share of a flat band along the beam's row, which the
reader's background boxes (across the row) leave in the net. Synthetic 1M scans (``synthetic.pilatus1m``) with a
band of known size: the share ``reflectivity.row_band_share`` reads is the true one, frames at
``ROW_BAND_WARN`` or more are flagged, and the net is as without the flag. Nothing here is a real pixel."""
import numpy as np
import pytest

from synthetic import pilatus1m as p1m
from lss_core import reflectivity as refl
from lss_core.experiment import Experiment
from TwoDDetector import TwoDDetector

# a followed scan whose spot sits 3.5 px from the beam pixel on every frame, without the streak (which would put
# some of the spot in the band's windows), and a band whose share of the box grows as the spot fades with Qz
QUIET = dict(first_frame_lag=False, streak_share=0.0)
BAND = (1900.0, 1.5, 150.0)           # counts per pixel per second on the band's line, σ across, half-length


def _truth(kind, j, row, col, boxes):
    """The band's true share of the box: the band's counts per column of the box's rows (flat along the row) over
    the box's mean counts per column of spot and band (the flat background cancels against the background boxes,
    which the band does not reach)."""
    spot, band, _ = p1m.expected_parts(kind, j, row, col)
    rows, cols = boxes[0]
    # the reader's image is the TIFF turned by 270° (reader row = file column, reader column = H - 1 - file row)
    rd_spot, rd_band = np.rot90(spot, 3), np.rot90(band, 3)
    assert rd_spot.shape == (p1m.W, p1m.H)
    b = rd_band[rows, cols].sum(axis=0).mean()
    s = rd_spot[rows, cols].sum(axis=0).mean()
    for bb in boxes[1:3]:                                  # the band is not in the cross-row background boxes
        assert rd_band[bb].sum() <= 1e-6 * rd_band[rows, cols].sum()
    return b / (b + s)


def _shares(tmp_path, noise, **override):
    spec, truth = p1m.make_run(tmp_path, kinds=('following',), noise=noise, seed=5, **override)
    kind = p1m.replace(p1m.PRESETS['following'], **override)
    exp = Experiment(spec)
    det = TwoDDetector('Pilatus')
    track = None
    got, want = [], []
    for f, t in zip(exp.frames([1]), truth):
        det.openFile(f.path)
        image, error = np.array(det.imageData), np.array(det.errorData)
        if track is None:
            track = refl.SpotTrack(exp.scans[1].parameters['Wavelength'], f.distance)
        row, info = refl.frame_row(det, image, error, f.monitor, f.beam_xy, f.qz, (21, 11), 0.5, 'H', f.distance,
                                   track.params is None and not track.history, axis='columns', track=track)
        got.append(info['row_band'])
        want.append(_truth(kind, t.point, t.file_row, t.file_col, det.roiParts['boxes']))
    return np.array(got), np.array(want), exp


def test_the_share_read_is_the_bands_true_share(tmp_path):
    got, want, _ = _shares(tmp_path, False, band=BAND, **QUIET)
    assert want.min() < 0.3 and want.max() > 0.7            # the scan crosses the flag's threshold
    assert np.allclose(got, want, atol=0.01)


def test_without_a_band_the_share_is_about_nothing(tmp_path):
    got, want, _ = _shares(tmp_path, True, **QUIET)
    assert np.allclose(want, 0.0)
    assert np.all(np.abs(got) < 0.05)


def test_with_noise_the_flagged_frames_are_those_whose_band_is_half_the_box(tmp_path):
    got, want, exp = _shares(tmp_path, True, band=BAND, **QUIET)
    sure = np.abs(want - refl.ROW_BAND_WARN) > 0.1            # leave the frames near the threshold to the noise
    assert sure.sum() >= 6
    assert np.array_equal((got >= refl.ROW_BAND_WARN)[sure], (want >= refl.ROW_BAND_WARN)[sure])
    res = exp.reflectivity([1])
    assert [(s, p) for s, p, _, _ in res.row_band] == [(1, k) for k in range(len(want))]
    assert np.allclose([r[3] for r in res.row_band], got, atol=1e-12)
    flagged = [(s, p) for s, p, _, _ in res.row_band_flagged]
    assert flagged == [(1, k) for k in range(len(got)) if got[k] >= refl.ROW_BAND_WARN]
    assert any('band along the row' in n for _, n in res.notes)


def test_the_flag_leaves_the_net_as_it_was(tmp_path, monkeypatch):
    """The share is read after the net, from a copy: each frame's row is the one it is with the share not read."""
    spec, _ = p1m.make_run(tmp_path, kinds=('following',), seed=5, band=BAND, **QUIET)
    exp = Experiment(spec)

    def rows():
        det = TwoDDetector('Pilatus')
        track, out = None, []
        for f in exp.frames([1]):
            det.openFile(f.path)
            if track is None:
                track = refl.SpotTrack(exp.scans[1].parameters['Wavelength'], f.distance)
            row, info = refl.frame_row(det, np.array(det.imageData), np.array(det.errorData), f.monitor, f.beam_xy,
                                       f.qz, (21, 11), 0.5, 'H', f.distance, not out, axis='columns', track=track)
            out.append((row.tobytes(), info['centre']))
        return out
    with_flag = rows()
    monkeypatch.setattr(refl, 'row_band_share', lambda *a, **k: 0.0)
    assert rows() == with_flag


@pytest.mark.parametrize('where', ['left', 'right', 'both'])
def test_a_band_window_off_the_frame_is_left_out(where):
    """Near the frame's edge only the window on the frame is read; with none on it, NaN."""
    img = np.zeros((60, 80))
    img[20:31, :] = 2.0                                        # the band, on the box's rows
    cols = {'left': slice(2, 11), 'right': slice(70, 79), 'both': slice(36, 45)}[where]
    sig = np.s_[20:31, cols]
    boxes = [sig, np.s_[0:11, cols], np.s_[45:56, cols]]
    share = refl.row_band_share(img, boxes)
    if where == 'both':
        assert share == pytest.approx(1.0)
        assert np.isnan(refl.row_band_share(img, boxes, window=(40, 60)))
    else:
        assert share == pytest.approx(1.0)


def test_each_curve_row_takes_the_largest_share_of_the_frames_at_its_qz():
    from lss_core import orso
    rb = [(1, 0, 0.10, 0.2), (2, 0, 0.10, 0.7), (1, 1, 0.20, 0.4), (1, 2, 0.30, float('nan'))]
    got = orso.row_band_column([0.10, 0.20, 0.25, 0.30], rb)
    assert got[:2].tolist() == [0.7, 0.4] and np.isnan(got[2]) and np.isnan(got[3])


@pytest.mark.parametrize('sqz', [None, 0.002])
def test_the_ort_flags_the_rows_and_has_the_column_after_sqz(tmp_path, sqz):
    from lss_core import orso
    if not orso.available():
        pytest.skip('orsopy is not installed')
    q = np.array([0.1, 0.2, 0.3])
    d = np.column_stack([q, [1e-3, 1e-5, 1e-7], [1e-5, 1e-7, 1e-8]])
    rb = [(1, 0, 0.1, 0.05), (1, 1, 0.2, 0.62), (1, 2, 0.3, 0.9)]
    path = orso.write_ort(str(tmp_path / 'a.ort'), d, 'spec', [1], 1.0, sqz=sqz, row_band=rb)
    text = open(path, encoding='utf-8').read()
    assert '2 rows of this curve (Qz 0.2000, 0.3000)' in text and '#506' in text
    rows = np.loadtxt(path)
    if sqz is None:                                   # ORSO's fourth column is sQz: no row_band without one
        assert rows.shape == (3, 3) and 'row_band' not in text.split('# data_set')[0].split('columns:')[-1]
    else:
        assert rows.shape == (3, 5) and np.allclose(rows[:, 4], [0.05, 0.62, 0.9])
    plain = orso.write_ort(str(tmp_path / 'b.ort'), d, 'spec', [1], 1.0, sqz=sqz)
    assert '#506' not in open(plain, encoding='utf-8').read()
