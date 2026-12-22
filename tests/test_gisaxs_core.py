"""GISAXS in the core (#399 part 5, Task 1): the main window's q map (``MainWindow.showPilGISAXS``) moved into
lss_core.gisaxs, ``Experiment.gisaxs`` reading the frames from disk, and the window calling the core.

The golden (``tests/reference/gisaxs_golden.npz``) holds the window's numbers before the move, on the synthetic
beamtime (the window's scan list row 1, scan 2, taken through one absorber foil): its q map (Qxy and Qz axes, data
and error), an H and a V cut of the map (the GISAXS view's cuts, as they were) and the exported
``_gisaxs.txt`` (its length, its first lines and a hash of the whole text; the golden is of the CRLF text that
np.savetxt writes on Windows, so the test turns any export to CRLF before it hashes it) for
one frame and Sum All over three frames, with the pinhole box ticked and unticked, with the SPEC geometry and a typed
one (the beam left of, at and right of the image's centre). ``LSS_UPDATE_GISAXS_GOLDEN=1`` rewrote it once, on the
code before the move; since then it rewrites the cut keys only (the cut's two deliberate changes: the band's last bin,
the exact error), never the map or the export. Once more, for #682 (the owner's a2 of 2026-12-20, provisional: below
Det_Th 1° the map's horizontal angle takes the sample-detector distance), the pinhole-ticked cases were rewritten from
the window, after checking that the ticked maps, at this set's Det_Th 0, equalled the old unticked ones to 1e-12; the
unticked cases are those made before the move.

**Made on Windows, read anywhere** (the final review of #399 part 5, the GISAXS experiment of the experiment layout;
the controller's ruling). The map is scipy's ``griddata`` on a Delaunay triangulation of the pixels' (Qxy, Qz); where
four pixels make a near-degenerate quad, a one-ulp difference in sin or arctan on another platform can flip qhull's
diagonal, and the cells inside that quad then interpolate other corners. So:

- Qxy, Qz and the band ends are compared to 1e-12, every cell;
- the data and error are compared to 1e-12 in every cell but at most ``FLIP_ALLOWANCE`` (0.5 %) of them, which may
  differ where a diagonal flips; how many differ is said in the assert message, and on Windows, where the golden was
  made, none may (``sys.platform == 'win32'``);
- a cut point is compared to 1e-12 unless its band holds such a cell;
- the export is compared by its numbers, parsed, at the precision it prints ('%.4e': 1e-4 relative plus one unit in
  its last place), with the same cell allowance; its line count exactly; and on Windows its text exactly too (the
  first lines and the hash of the CRLF text, as before).

This is pre-emptive, for a risk of a new test on another platform, and nothing is looser on Windows."""
import hashlib
import io
import os
import sys
import types

import numpy as np
import pytest

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'gisaxs_golden.npz')
UPDATE = os.environ.get('LSS_UPDATE_GISAXS_GOLDEN', '') == '1'

# (name, frames selected, Sum All, pinhole box, typed geometry (distance, DBPos column, row) or None for SPEC's)
CASES = [
    ('one_pin_spec', [0], False, True, None),
    ('one_nopin_spec', [0], False, False, None),
    ('sum3_pin_spec', [0, 1, 2], True, True, None),
    ('sum3_nopin_spec', [0, 1, 2], True, False, None),
    ('one_pin_typed_left', [0], False, True, (600.0, 60.0, 90.0)),
    ('one_nopin_typed_centre', [0], False, False, (550.0, 97.0, 100.0)),
    ('sum3_pin_typed_right', [0, 1, 2], True, True, (600.0, 150.0, 90.0)),
]
HEAD_LINES = 5
FLIP_ALLOWANCE = 0.005           # the share of a map's cells that may differ where a triangulation diagonal flips
WINDOWS = sys.platform == 'win32'                  # where the golden was made: no cell may differ there


def _close(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.allclose(a, b, rtol=1e-12, atol=0, equal_nan=True)


def _off(got, ref):
    """The cells of ``got`` not equal to ``ref`` to 1e-12 (a boolean array of the map's shape)."""
    got, ref = np.asarray(got, float), np.asarray(ref, float)
    assert got.shape == ref.shape, (got.shape, ref.shape)
    return ~np.isclose(got, ref, rtol=1e-12, atol=0, equal_nan=True)


def _within_flips(off, what):
    """At most FLIP_ALLOWANCE of the cells off, and none on Windows; the count is in the message."""
    n, size = int(np.count_nonzero(off)), int(np.size(off))
    say = '%s: %d of %d cells differ beyond 1e-12 (allowance %.1f %%)' % (what, n, size, 100 * FLIP_ALLOWANCE)
    if WINDOWS:
        assert n == 0, say + ', on Windows, where the golden was made'
    assert n <= FLIP_ALLOWANCE * size, say


def _printed(got, ref):
    """Whether each of ``got`` (read back from a '%.4e' text) is ``ref`` as printed: within 1e-4 relative plus one unit
    in the last of its five digits (both NaN counts as equal)."""
    got, ref = np.asarray(got, float), np.asarray(ref, float)
    scale = np.abs(np.where(np.isfinite(ref) & (ref != 0), ref, 1.0))
    ulp = np.where(ref == 0, 0.0, 10.0 ** (np.floor(np.log10(scale)) - 4))
    with np.errstate(invalid='ignore'):
        ok = np.abs(got - ref) <= 1e-4 * np.abs(ref) + ulp
    return ok | (np.isnan(got) & np.isnan(ref))


def _cut_points_clear(off, qxy, qz, tag, band):
    """Which points of the ``tag`` cut over ``band`` hold no cell of ``off`` in their band (lss_core.gisaxs._band of the
    golden's axes)."""
    _axis, cells = gisaxs._band(types.SimpleNamespace(qxy=np.asarray(qxy), qz=np.asarray(qz)), tag, band)
    clear = ~np.any(off.ravel()[cells], axis=1)
    # a floor, so that scattered flipped cells can never empty the cut's check: at least 90 % of its points compared
    assert np.mean(clear) >= 0.9, '%s cut: only %d of %d points hold no differing cell' % (tag, clear.sum(), clear.size)
    return clear


def _window_case(w, qapp, recorder, tmp_path, k, case):
    """What the window shows and exports for one case: the map, an H and a V cut, the export text's summary (the golden's
    keys); and the export's numbers, parsed (rows × Qxy, Qz, I, dI)."""
    import sweep
    _name, frames, summed, pinhole, typed = case
    sweep._select_scans(w, qapp, [1])                  # row 1 of the scan list: scan 2, through one absorber foil
    sweep._select_images(w, qapp, frames)
    w.flushPendingSelection()
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()
    w.ui.gixSumCheckBox.setChecked(summed)
    w.ui.pilPinholeCheckBox.setChecked(pinhole)
    w.ui.pilSpecCheckBox.setChecked(typed is None)
    if typed is not None:
        w.ui.pilSDDistLineEdit.setText(repr(typed[0]))
        w.ui.pilDBPosLineEdit.setText('%r,%r' % (typed[1], typed[2]))
    qapp.processEvents()
    i = w.ui.gisaxsComboBox.findText('Show GISAXS')
    w.ui.gisaxsComboBox.setCurrentIndex(i)
    w.ui.gisaxsComboBox.activated.emit(i)
    qapp.processEvents()
    assert w.pilGISAXSshow == 1
    out = {'data': np.array(w.pilDataBin), 'error': np.array(w.pilErrorDataBin),
           'qxy': np.array(w.pilXbin), 'qz': np.array(w.pilYbin)}
    qz = w.pilYbin[:, 0]
    qxy = w.pilXbin[0, :]
    for tag, index, axis in (('H', 0, qz), ('V', 1, qxy)):
        lo, hi = np.quantile(axis, [0.3, 0.6])
        w.ui.pilCutDirComboBox.setCurrentIndex(index)
        w.ui.pilIntRangeLineEdit.setText('%.6f:%.6f' % (lo, hi))
        w.updateCutData()
        out['cut_' + tag] = np.array(w.cutData)
        out['range_' + tag] = np.array([lo, hi])
    recorder.save_name = str(tmp_path / ('export_%d' % k))
    w.savePilGISAXS()
    with open(str(tmp_path / ('export_%d_gisaxs.txt' % k)), 'rb') as f:
        raw = f.read()
    raw = raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')       # the golden is of the CRLF text (Windows)
    lines = raw.decode().split('\n')
    out['export_head'] = np.array(lines[:HEAD_LINES])
    out['export_lines'] = np.array(len(lines))
    out['export_sha'] = np.array(hashlib.sha256(raw).hexdigest())
    return out, np.loadtxt(io.BytesIO(raw), ndmin=2)


def test_window_gisaxs_golden(loaded, qapp, recorder, tmp_path):
    """The window's GISAXS q map, its H and V cuts and its export equal the golden written before the map moved into
    lss_core: 1e-12 relative, but for the cells a flipped triangulation diagonal may change on another platform (the
    module docstring: at most FLIP_ALLOWANCE of them, none on Windows); the export by its printed numbers, and on Windows
    its text exactly."""
    w = loaded
    got, printed = {}, {}
    for k, case in enumerate(CASES):
        out, printed[case[0]] = _window_case(w, qapp, recorder, tmp_path, k, case)
        for key, v in out.items():
            got['%s_%s' % (case[0], key)] = v
    assert recorder.exceptions == []
    if UPDATE:
        # only the cuts are rewritten (a deliberate change of the cut, docs/OUTPUT_DECISIONS.md); the map, the band
        # ends and the export stay what the window made before the move
        with np.load(GOLDEN) as ref:
            kept = {k: ref[k] for k in ref.files}
        assert sorted(kept) == sorted(got)
        kept.update({k: v for k, v in got.items() if '_cut_' in k})
        np.savez_compressed(GOLDEN, **kept)
    with np.load(GOLDEN) as ref:
        assert sorted(ref.files) == sorted(got)
        for name, *_rest in CASES:
            g, r = (lambda key: got['%s_%s' % (name, key)]), (lambda key: ref['%s_%s' % (name, key)])
            for key in ('qxy', 'qz', 'range_H', 'range_V'):
                assert _close(g(key), r(key)), (name, key)
            off = _off(g('data'), r('data')) | _off(g('error'), r('error'))
            _within_flips(off, '%s map' % name)
            for tag in ('H', 'V'):
                cut, want = np.asarray(g('cut_' + tag), float), np.asarray(r('cut_' + tag), float)
                assert cut.shape == want.shape and _close(cut[:, 0], want[:, 0]), (name, tag)
                band = [float('%.6f' % v) for v in r('range_' + tag)]          # the band as the window typed it
                clear = _cut_points_clear(off, r('qxy'), r('qz'), tag, band)
                assert _close(cut[clear, 1:], want[clear, 1:]), (name, tag)
            # the export: its line count exactly; its numbers as printed ('%.4e'); on Windows its text exactly
            assert np.array_equal(g('export_lines'), r('export_lines')), name
            rows = printed[name]
            assert rows.shape == (r('data').size, 4), (name, rows.shape)
            for j, key in ((0, 'qxy'), (1, 'qz')):
                assert np.all(_printed(rows[:, j], r(key).ravel())), (name, key)
            bad = ~(_printed(rows[:, 2], r('data').ravel()) & _printed(rows[:, 3], r('error').ravel()))
            _within_flips(bad, '%s export' % name)
            if WINDOWS:
                for key in ('export_head', 'export_sha'):
                    assert np.array_equal(g(key), r(key)), (name, key)


# ---- the core --------------------------------------------------------------------------------------------------

from scipy.interpolate import griddata                           # noqa: E402

from lss_core import gisaxs                                      # noqa: E402


def _old_pixel_q(g):
    """The pixels' (Qxy, Qz) as MainWindow.showPilGISAXS computed them before the move, unclamped (a copy)."""
    pil_y_deg = np.arctan(-(g.ycenter - np.arange(0, g.nrows)) * g.pix_size / g.distance) + np.arcsin(
        2 * np.sin(g.alpha) - np.sin(g.truealpha))
    pil_x_deg = g.dth + np.arctan(-(g.xcenter - np.arange(0, g.ncols)) * g.pix_size / g.h_distance)
    pil_x_deg, pil_y_deg = np.meshgrid(pil_x_deg, pil_y_deg)
    xbin = 2.0 * np.pi / g.wavelength * np.sqrt(np.cos(g.truealpha) ** 2 + np.cos(pil_y_deg) ** 2 - 2 * np.cos(
        g.truealpha) * np.cos(pil_y_deg) * np.cos(pil_x_deg))
    return xbin, 2.0 * np.pi / g.wavelength * (np.sin(g.truealpha) + np.sin(pil_y_deg))


def _old_window_map(data, error, g):
    """The window's arithmetic as MainWindow.showPilGISAXS had it before the move (a copy, for the comparison):
    (Qxy, Qz meshes, data, error) of the regridded map."""
    pil_x = np.arange(0, g.ncols)
    pil_y = np.arange(0, g.nrows)
    pil_y_deg = np.arctan(-(g.ycenter - pil_y) * g.pix_size / g.distance) + np.arcsin(
        2 * np.sin(g.alpha) - np.sin(g.truealpha))
    pil_x_deg = g.dth + np.arctan(-(g.xcenter - pil_x) * g.pix_size / g.h_distance)
    pil_x_deg, pil_y_deg = np.meshgrid(pil_x_deg, pil_y_deg)
    xbin = 2.0 * np.pi / g.wavelength * np.sqrt(np.cos(g.truealpha) ** 2 + np.cos(pil_y_deg) ** 2 - 2 * np.cos(
        g.truealpha) * np.cos(pil_y_deg) * np.cos(pil_x_deg))
    ybin = 2.0 * np.pi / g.wavelength * (np.sin(g.truealpha) + np.sin(pil_y_deg))
    row = xbin[0]
    row_span = abs(row[-1] - row[0])
    if not (row_span > 0 and np.isfinite(row_span)):
        row_span = np.ptp(row)
    nqxy = len(row)
    if row_span > 0 and np.isfinite(row_span):
        nqxy = max(2, int(nqxy * (np.max(xbin) - np.min(xbin)) / row_span))
    qxyrange = np.linspace(np.min(xbin), np.max(xbin), nqxy)
    qxy, qz = np.meshgrid(qxyrange, ybin[:, 0])
    pts = (xbin.ravel(), ybin.ravel())
    return (qxy, qz, griddata(pts, data.ravel(), (qxy, qz), method='linear', fill_value=1e-10),
            griddata(pts, error.ravel(), (qxy, qz), method='linear', fill_value=1e-10))


def _geometry(xcenter, ncols=41, nrows=60, distance=1000.0, h_distance=800.0, dth=0.0):
    return gisaxs.Geometry(distance, xcenter, 30.5, h_distance, 0.0024, 0.0021, dth, 1.2, 0.172, ncols, nrows)


def _frame(rng, g):
    data = rng.poisson(30.0, (g.nrows, g.ncols)).astype(float)
    return data, np.sqrt(data + 1.0)


# the beam left of, at (symmetric ends: the fold's zero span) and right of the centre of 41 columns (20)
BEAMS = (('left', 8.5), ('centre', 20.0), ('right', 33.0))


@pytest.mark.parametrize('h_distance', [800.0, 1000.0], ids=['pinhole', 'header'])
@pytest.mark.parametrize('xcenter', [b[1] for b in BEAMS], ids=[b[0] for b in BEAMS])
def test_qmap_is_the_windows_arithmetic(xcenter, h_distance):
    g = _geometry(xcenter, h_distance=h_distance)
    d, e = _frame(np.random.default_rng(1), g)
    m = gisaxs.qmap(d, e, g)
    qxy, qz, data, err = _old_window_map(d, e, g)
    assert np.array_equal(m.qxy, qxy) and np.array_equal(m.qz, qz)
    assert np.array_equal(m.data, data) and np.array_equal(m.error, err)
    assert m.extent == [qxy[0][0], qxy[0][-1], qz[0][0], qz[-1][0]]
    assert m.geometry is g and m.qxy.shape == m.data.shape == m.error.shape == m.inside.shape


def test_the_pixel_where_beta_is_alpha_and_two_theta_is_zero_has_qxy_zero_not_nan():
    """At the pixel where β = α and 2θ = 0, cos²α + cos²β − 2 cosα cosβ cos2θ rounds a hair below 0 for some α
    (here α = 0.00228656 rad, the beam on row 30 and column 20, Det_Th 0): its square root was NaN, and the bin count
    from the Qxy span raised 'cannot convert float NaN to integer' (the window's Show GISAXS too, the arithmetic being
    the same). Found on real frames by the private test of #399 part 5, the experiment layout's GISAXS experiment."""
    a = 0.00228656
    g = gisaxs.Geometry(1000.0, 20.0, 30.0, 800.0, a, a, 0.0, 1.2, 0.172, 41, 60)
    beta = np.arcsin(2 * np.sin(a) - np.sin(a))                     # the old arithmetic at that pixel: the premise
    assert np.cos(a) ** 2 + np.cos(beta) ** 2 - 2 * np.cos(a) * np.cos(beta) < 0
    qxy, qz = gisaxs.pixel_q(g)
    assert np.all(np.isfinite(qxy)) and qxy[30, 20] == 0.0
    d, e = _frame(np.random.default_rng(7), g)
    m = gisaxs.qmap(d, e, g)
    assert np.all(np.isfinite(m.qxy)) and np.all(np.isfinite(m.qz))
    # every other pixel is exactly as the old arithmetic had it
    with np.errstate(invalid='ignore'):
        old, _qz = _old_pixel_q(g)
    keep = np.isfinite(old)
    assert np.count_nonzero(~keep) >= 1 and np.array_equal(qxy[keep], old[keep]) and np.array_equal(qz, _qz)


def test_the_geometry_is_frozen_and_the_frame_must_fit_it():
    g = _geometry(20.0)
    with pytest.raises(Exception):
        g.distance = 1.0
    d, e = _frame(np.random.default_rng(2), g)
    with pytest.raises(ValueError):
        gisaxs.qmap(d[:, :-1], e[:, :-1], g)


@pytest.mark.parametrize('xcenter', [b[1] for b in BEAMS], ids=[b[0] for b in BEAMS])
def test_the_weight_matrix_is_the_linear_regridding(xcenter):
    """W @ values.ravel() equals scipy's griddata (linear, 1e-10 outside) to 1e-12 for any frame: in the cells inside
    the hull of the pixels, and outside it (no weights there: ``apply`` gives the fill value)."""
    from scipy import sparse
    g = _geometry(xcenter)
    rng = np.random.default_rng(3)
    d, e = _frame(rng, g)
    m = gisaxs.qmap(d, e, g)
    assert sparse.isspmatrix_csr(m.W) and m.W.shape == (m.qxy.size, g.nrows * g.ncols)
    assert (~m.inside).any() and m.inside.any()                          # the grid is wider than the data's hull
    qxy_pix, qz_pix = gisaxs.pixel_q(g)
    pts = (qxy_pix.ravel(), qz_pix.ravel())
    for values in (d, e, rng.normal(size=d.shape) * 5.0 - 2.0):
        ref = griddata(pts, values.ravel(), (m.qxy, m.qz), method='linear', fill_value=gisaxs.FILL)
        atol = 1e-12 * float(np.max(np.abs(values)))
        raw = (m.W @ values.ravel()).reshape(m.qxy.shape)
        assert np.allclose(raw[m.inside], ref[m.inside], rtol=1e-12, atol=atol)
        assert np.all(raw[~m.inside] == 0.0)
        out = m.apply(values)
        assert np.allclose(out, ref, rtol=1e-12, atol=atol)
        assert np.all(out[~m.inside] == gisaxs.FILL) and np.all(ref[~m.inside] == gisaxs.FILL)
    assert np.allclose(np.asarray(m.W.sum(axis=1)).ravel()[m.inside.ravel()], 1.0, rtol=0, atol=1e-12)
    assert np.allclose(m.apply(d), m.data, rtol=1e-12, atol=1e-12 * float(np.max(d)))


def _old_window_cut(m, index, start, end):
    """The window's GISAXS-view cut as it was (a copy)."""
    if index == 0:
        ini = np.where(m.qz[:, 0] >= start)[0][0]
        fin = np.where(m.qz[:, 0] <= end)[0][-1]
        return np.vstack((m.qxy[0, :], np.sum(m.data[ini:fin, :], axis=0),
                          np.sqrt(np.sum(m.error[ini:fin, :] ** 2, axis=0)))).transpose()
    ini = np.where(m.qxy[0, :] >= start)[0][0]
    fin = np.where(m.qxy[0, :] <= end)[0][-1]
    return np.vstack((m.qz[:, 0], np.sum(m.data[:, ini:fin], axis=1),
                      np.sqrt(np.sum(m.error[:, ini:fin] ** 2, axis=1)))).transpose()


def test_cut_includes_both_ends_of_the_band():
    """Defect A (#399 part 5, ruling 2): the window's cut summed [first bin at or above low : last bin at or below high],
    leaving the last bin out; the cut sums every bin in [low, high] (as Experiment.cut does for pixels since #605,
    the fix that made a cut include both ends of its band), ends falling exactly on bins included."""
    g = _geometry(8.5)
    m = gisaxs.qmap(*_frame(np.random.default_rng(4), g), g)
    for index, name, axis in ((0, 'H', m.qz[:, 0]), (1, 'V', m.qxy[0, :])):
        i, j = len(axis) // 4, len(axis) // 2
        lo, hi = axis[i], axis[j]                                   # the ends fall exactly on bins
        c = gisaxs.cut(m, name, (lo, hi))
        old = _old_window_cut(m, index, lo, hi)
        assert c.shape == old.shape and c.shape[1] == 3
        assert np.array_equal(c[:, 0], old[:, 0])
        rows = m.data[i:j + 1, :] if index == 0 else m.data[:, i:j + 1]
        ax = 0 if index == 0 else 1
        assert np.allclose(c[:, 1], rows.sum(axis=ax), rtol=1e-13, atol=0)
        last = m.data[j, :] if index == 0 else m.data[:, j]
        assert np.allclose(c[:, 1], old[:, 1] + last, rtol=1e-13, atol=0)         # the old sum lacked the last bin
        one = gisaxs.cut(m, name, (lo, lo))                                       # a band of one bin is that bin
        assert np.allclose(one[:, 1], (m.data[i, :] if index == 0 else m.data[:, i]), rtol=1e-13, atol=0)
    assert gisaxs.cut(m, 'H', (lo, hi)).shape == (m.qxy.shape[1], 3)
    with pytest.raises(ValueError):
        gisaxs.cut(m, 'Q H', (lo, hi))
    with pytest.raises(ValueError):                                               # no bin between two neighbours
        gisaxs.cut(m, 'H', (0.5 * (m.qz[3, 0] + m.qz[4, 0]),) * 2)


def test_save_writes_the_windows_format(tmp_path):
    g = _geometry(33.0)
    m = gisaxs.qmap(*_frame(np.random.default_rng(5), g), g)
    path = gisaxs.save(str(tmp_path / 'map'), m)
    assert path == str(tmp_path / 'map') + '_gisaxs.txt' and m.save(str(tmp_path / 'again')).endswith('_gisaxs.txt')
    rows = []
    for i in range(len(m.data)):                                         # the window's loop
        for j in range(len(m.data[0])):
            rows.append([m.qxy[i][j], m.qz[i][j], m.data[i][j], m.error[i][j]])
    old = tmp_path / 'old.txt'
    np.savetxt(str(old), np.array(rows), fmt='%.4e\t%.4e\t%.4e\t%.4e')
    assert open(path, 'rb').read() == old.read_bytes()
    assert open(path).readline().count('\t') == 3


# ---- the cut's exact error (defect B) --------------------------------------------------------------------------

MC_DRAWS = 3000
MC_SIGMAS = 4.0                  # a point's ratio of sample to exact SD may stray this many of its own SDs


def _poisson_map(xcenter=8.5, level=30.0, seed=7):
    """A small map whose frame is Poisson with mean ``level`` everywhere: the true σ of every pixel is sqrt(level)."""
    g = _geometry(xcenter)
    lam = np.full((g.nrows, g.ncols), level)
    return gisaxs.qmap(lam, np.sqrt(lam), g), lam


@pytest.mark.parametrize('direction, band_of', [('H', lambda m: (m.qz[10, 0], m.qz[40, 0])),
                                                ('V', lambda m: (m.qxy[0, 8], m.qxy[0, 30]))])
def test_the_cut_error_is_the_dense_variance_formula(direction, band_of):
    """σ² of a cut point is Σ_p (Σ_band W_cp)² σ_p², and the covariance is A diag(σ²) Aᵀ: both against a dense-matrix
    computation, on a small frame with unequal pixel errors; the diagonal of the covariance is the cut's σ²."""
    g = _geometry(8.5)
    data, err = _frame(np.random.default_rng(11), g)
    m = gisaxs.qmap(data, err, g)
    band = band_of(m)
    c = gisaxs.cut(m, direction, band)
    cov = gisaxs.cut_covariance(m, direction, band)
    dense = m.W.toarray()                                            # cells × pixels
    cells = np.arange(m.qxy.size).reshape(m.qxy.shape)
    if direction == 'H':
        inside = (m.qz[:, 0] >= band[0]) & (m.qz[:, 0] <= band[1])
        groups = [cells[inside, j] for j in range(m.qxy.shape[1])]
    else:
        inside = (m.qxy[0, :] >= band[0]) & (m.qxy[0, :] <= band[1])
        groups = [cells[i, inside] for i in range(m.qxy.shape[0])]
    a = np.array([dense[gr].sum(axis=0) for gr in groups])            # (N, pixels)
    var = (a ** 2) @ (err.ravel() ** 2)
    assert np.allclose(c[:, 2], np.sqrt(var), rtol=1e-12, atol=0)
    assert cov.shape == (len(c), len(c)) and np.allclose(cov, cov.T, rtol=1e-12, atol=0)
    assert np.allclose(cov, a @ np.diag(err.ravel() ** 2) @ a.T, rtol=1e-10, atol=1e-12 * var.max())
    assert np.allclose(np.diag(cov), c[:, 2] ** 2, rtol=1e-12, atol=0)
    assert np.all(np.linalg.eigvalsh(cov) > -1e-9 * var.max())      # a covariance


def test_the_cut_error_matches_a_monte_carlo_of_poisson_frames():
    """Defect B: regrid MC_DRAWS Poisson frames with the same map and cut each. The spread of every cut point matches the
    exact σ within the sampling error of a sample SD (for n draws, relative SD 1/sqrt(2(n-1)), from the chi-squared
    distribution of a sample variance; MC_SIGMAS of them), and the window's old error, the map's cells added in
    quadrature, is below it for a qz cut (V, summed across Qxy, where the map's cells are finer than the pixels and share
    them) and above it for a qy cut (H, along Qxy and summed down Qz, whose grid rows match the pixel rows: each cell
    interpolates two neighbouring pixels of its row and averages their noise)."""
    rng = np.random.default_rng(20261215)
    m, lam = _poisson_map()
    n = MC_DRAWS
    draws = rng.poisson(lam.ravel()[:, None] * np.ones((1, n))).astype(float)            # pixels × draws
    tol = MC_SIGMAS / np.sqrt(2.0 * (n - 1))
    for direction, band in (('H', (m.qz[12, 0], m.qz[36, 0])), ('V', (m.qxy[0, 8], m.qxy[0, 30]))):
        exact = gisaxs.cut(m, direction, band)[:, 2]
        _axis, cells = gisaxs._band(m, direction, band)
        sums = np.array([(m.W @ draws[:, j])[cells].sum(axis=1) for j in range(n)])        # draws × N
        sample = sums.std(axis=0, ddof=1)
        ratio = sample / exact
        assert np.all(np.abs(ratio - 1.0) < tol), (direction, ratio.min(), ratio.max(), tol)
        old = np.sqrt(np.sum(m.error.ravel()[cells] ** 2, axis=1))                        # the window's quadrature
        if direction == 'V':                     # along Qxy the cells oversample the pixels: correlated, old too small
            assert np.all(old < exact), direction
            assert np.all(old / sample < 1.0 - tol), (direction, (old / sample).max())      # below the real spread
        else:                                    # along Qz a cell takes about two pixels: old was too large (as coded)
            assert np.median(old / sample) > 1.0 + tol, (direction, np.median(old / sample))


# ---- Experiment.gisaxs on the synthetic beamtime ----------------------------------------------------------------

@pytest.fixture(scope='module')
def beamtime(tmp_path_factory):
    import synth
    from lss_core.experiment import Experiment
    spec = synth.make_dataset(tmp_path_factory.mktemp('gisaxs'))
    return spec, Experiment(spec)


def _experiment_case(exp, case, **kw):
    _name, frames, _summed, pinhole, typed = case
    if typed is not None:
        kw.update(distance=typed[0], db_pos=(typed[1], typed[2]))
    return exp.gisaxs([2], points={2: list(frames)}, pinhole=pinhole, **kw)


def test_experiment_gisaxs_is_the_windows_golden(beamtime):
    """Experiment.gisaxs on the set, read from disk, equals the window's map before the move (the golden) to 1e-12,
    one frame and summed, pinhole ticked and unticked, SPEC and typed geometry: Qxy and Qz in every cell, the data and
    error in every cell but those a flipped triangulation diagonal may change on another platform (the module
    docstring: at most FLIP_ALLOWANCE, none on Windows), and each cut point whose band holds none of them."""
    _spec, exp = beamtime
    with np.load(GOLDEN) as ref:
        for case in CASES:
            m = _experiment_case(exp, case)
            k = case[0]
            for key, got in (('qxy', m.qxy), ('qz', m.qz)):
                assert _close(got, ref['%s_%s' % (k, key)]), (k, key)
            off = _off(m.data, ref[k + '_data']) | _off(m.error, ref[k + '_error'])
            _within_flips(off, '%s map' % k)
            # the cuts' sums, of the golden's map and of this one, over a band between grid points (the golden's band
            # ends fall on grid points, where a 1e-16 difference can move a bin in or out); the error needs the weight
            # matrix, which the golden's map does not have (test_the_cut_error_is_the_dense_variance_formula)
            old = types.SimpleNamespace(data=ref[k + '_data'])
            for tag, axis in (('H', m.qz[:, 0]), ('V', m.qxy[0, :])):
                a, b = len(axis) // 5, len(axis) // 2
                band = (0.5 * (axis[a] + axis[a + 1]), 0.5 * (axis[b] + axis[b + 1]))
                rows = slice(a + 1, b + 1)
                total = (np.sum(old.data[rows, :], axis=0) if tag == 'H' else np.sum(old.data[:, rows], axis=1))
                clear = _cut_points_clear(off, m.qxy, m.qz, tag, band)
                assert _close(gisaxs.cut(m, tag, band)[clear, 1], total[clear]), (k, tag)
            assert m.scans == [2] and m.labels == ['S# 2_F# %d' % j for j in case[1]]
            assert m.settings['summed'] == (len(case[1]) > 1) and m.settings['pinhole'] == case[3]


def test_experiment_gisaxs_raw_counts_is_the_windows_preference(beamtime, window, qapp, recorder, tmp_path):
    """raw_counts=True is the window's 'gisaxs_raw_counts': the raw counts, their mean when summed."""
    import sweep
    spec, exp = beamtime
    w = window
    w.prefs['gisaxs_raw_counts'] = True
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    for frames, summed in (([0], False), ([0, 1, 2], True)):
        sweep._select_scans(w, qapp, [w.scanRow(2)])
        sweep._select_images(w, qapp, frames)
        w.flushPendingSelection()
        w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
        w.ui.gixSumCheckBox.setChecked(summed)
        qapp.processEvents()
        i = w.ui.gisaxsComboBox.findText('Show GISAXS')
        w.ui.gisaxsComboBox.setCurrentIndex(i)
        w.ui.gisaxsComboBox.activated.emit(i)
        qapp.processEvents()
        m = exp.gisaxs([2], points={2: frames}, raw_counts=True)
        assert _close(m.data, w.pilDataBin) and _close(m.error, w.pilErrorDataBin)
        assert _close(m.qxy, w.pilXbin) and _close(m.qz, w.pilYbin)
        per_monc = exp.gisaxs([2], points={2: frames})
        assert not _close(per_monc.data, m.data)
    assert recorder.exceptions == []


def test_a_background_is_subtracted_before_the_regridding_as_cut_does(beamtime):
    """background= takes factor x B off each normalised frame (the regridding is linear: map(d - f B) = map(d) -
    f map(B)); an empty background means none."""
    _spec, exp = beamtime
    frames = {2: [0, 1]}
    plain = exp.gisaxs([2], points=frames, absfac=1.0)
    B, eB = exp.gid_background({1: [0]}, absfac=1.0)
    sub = exp.gisaxs([2], points=frames, absfac=1.0, background={1: [0]}, background_factor=0.5)
    assert sub.settings['background'] and sub.settings['background_factor'] == 0.5
    ins = plain.inside                                       # the fill outside the data is not subtracted from
    assert np.allclose(sub.data[ins], (plain.data - 0.5 * plain.apply(B))[ins], rtol=1e-9,
                       atol=1e-12 * float(np.abs(B).max()))
    assert np.all(sub.data[~ins] == gisaxs.FILL)
    assert np.all(sub.error[plain.inside] >= plain.error[plain.inside] - 1e-12)      # the background's σ is added
    assert not np.allclose(sub.error, plain.error)
    scans = exp.gisaxs([2], points=frames, absfac=1.0, background=[1], background_factor=0.5)
    assert scans.settings['background']
    # a background given as scans is every frame of theirs (Experiment.every_frame, which the pages' background_points
    # pass too): the same map as those frames named
    from expgui import base
    every = exp.every_frame([1])
    assert every == {1: sorted(exp.frame_files(1))} and base.background_points(exp, (1,)) == every
    assert base.background_points(exp, ()) is None and base.background_points(exp, None) is None
    named = exp.gisaxs([2], points=frames, absfac=1.0, background=every, background_factor=0.5)
    assert np.array_equal(named.data, scans.data) and np.array_equal(named.error, scans.error)
    big = dict(points=frames, absfac=1.0, background={1: [0]}, background_factor=50.0)
    assert exp.gisaxs([2], **big).data.min() < 0.0
    assert exp.gisaxs([2], ignore_negative=True, **big).data.min() >= 0.0
    for empty in (None, {}, []):
        none = exp.gisaxs([2], points=frames, absfac=1.0, background=empty, background_factor=0.5)
        assert np.array_equal(none.data, plain.data) and np.array_equal(none.error, plain.error)
        assert not none.settings['background']
    with pytest.raises(ValueError):
        exp.gisaxs([2], raw_counts=True, background={1: [0]})


def test_progress_stops_it_between_frames(beamtime):
    from lss_core.progress import Cancelled, Progress
    _spec, exp = beamtime
    seen = []

    class StopAfterTwo(Progress):
        def update(self, done=None, total=None, text=None):
            seen.append(done)
            if done is not None and done >= 2:
                self.cancel()
            super().update(done, total, text)

    with pytest.raises(Cancelled):
        exp.gisaxs([2], points={2: [0, 1, 2, 3]}, progress=StopAfterTwo())
    assert seen == [0, 1, 2]                                             # stopped before the third frame was read
    p = Progress()
    exp.gisaxs([2], points={2: [0, 1]}, progress=p)
    assert p.fraction == 1.0


def test_no_frames_is_refused(beamtime):
    _spec, exp = beamtime
    with pytest.raises(ValueError):
        exp.gisaxs([2], points={2: []})


def test_the_recipe_is_remade_to_the_same_arrays(beamtime, tmp_path):
    """The map's recipe (gisaxs.script, set by Experiment.gisaxs), remade by lss_core.live, gives the same arrays; its
    workbook item (kind 'gisaxs map') is what live.item_for makes of the remade result, and saves into the workbook."""
    from lss_core import live, timeline, workbook
    spec, exp = beamtime
    kw = dict(pinhole=False, absfac=1.5, monitor_gain=False, distance=600.0, db_pos=(60.0, 90.0))
    m = exp.gisaxs([2], points={2: [0, 1]}, **kw)
    recipe = gisaxs.script(spec, [2], **kw)
    assert recipe == gisaxs.script(spec, [2], raw_counts=False, distance=600.0, db_pos=(60.0, 90.0), pinhole=False,
                                   absfac=1.5, monitor_gain=False)
    assert recipe.startswith('gisaxs = exp.gisaxs([2], raw_counts=False, distance=600.0, db_pos=(60.0, 90.0), '
                             'pinhole=False, errors=')
    assert recipe.endswith("\ngisaxs.save('sample')")
    for word in ('absfac=1.5', 'monitor_gain=False', 'per_photon=False', 'background=None', 'background_factor=1.0',
                 'ignore_negative=False'):
        assert word in recipe, word
    assert 'points' not in recipe and 'progress' not in recipe
    assert exp.gisaxs([2], **kw).recipe == recipe
    call, again, used, _pts = live.remake(recipe, [2], exp, then={2: 0}, now={2: 4})
    assert call.method == 'gisaxs' and used == [2]
    plain = exp.gisaxs([2], **kw)
    assert np.array_equal(again.data, plain.data) and np.array_equal(again.error, plain.error)
    # a point selection carried over, as every other recipe's
    _, picked, _, _ = live.remake(live.with_scans(recipe, [2], {2: [0, 1]}), [2], exp)
    assert np.array_equal(picked.data, m.data)
    its = gisaxs.items(m, recipe)
    assert len(its) == 1 and its[0]['label'] == 'GISAXS map' and its[0]['recipe'] == recipe
    assert its[0]['scans'] == [2] and its[0]['settings']['pinhole'] is False
    kind, remade = live.item_for(call, again, used)
    assert kind == 'gisaxs map' and len(remade) == 1 and 'recipe' not in remade[0]
    assert 'map_xyz' not in remade[0] and remade[0]['settings']['map_summary'] == gisaxs.summary(again)
    assert timeline.RESULT_KINDS['gisaxs'][0] == 'gisaxs map'
    wb = workbook.Workbook(str(tmp_path / 'gisaxs.xlsx'))
    wb.add_result(kind, **its[0])
    assert wb.results(kind='gisaxs map')[0]['recipe'] == recipe
    # a recipe from the window's defaults names none of the typed geometry
    default = gisaxs.script(spec, [2, 1], errors='legacy')
    assert default.startswith("gisaxs = exp.gisaxs([1, 2], raw_counts=False, distance=None, db_pos=None, pinhole=True, "
                              "errors='legacy', absfac=None, monitor_gain=True")


def test_the_saved_map_item_holds_no_grid_and_its_recipe_remakes_the_map(beamtime, tmp_path):
    """The 'gisaxs map' workbook item is the recipe and a small summary, never the grid (the final review of #399 part
    5, the GISAXS experiment of the experiment layout, found a whole grid taking seconds per save in the window's
    thread): no Maps rows, no Data rows, a few hundred bytes of settings. The recipe read back from the workbook remakes
    the whole map (lss_core.live) to 1e-12, and the summary says what the map is."""
    import json

    from lss_core import live, workbook
    spec, exp = beamtime
    m = exp.gisaxs([2])                                            # every frame, as the page reduces a series
    its = gisaxs.items(m, m.recipe)
    assert len(its) == 1 and 'map_xyz' not in its[0] and 'data' not in its[0]
    s = its[0]['settings']['map_summary']
    assert s == gisaxs.summary(m)
    assert s['shape'] == list(m.data.shape) and s['cells'] == m.data.size
    assert s['finite_cells'] == int(np.count_nonzero(np.isfinite(m.data) & np.isfinite(m.error)))
    assert s['total'] == pytest.approx(float(np.sum(m.data[np.isfinite(m.data)])), rel=1e-12)
    assert s['extent'] == [float(v) for v in m.extent]
    assert s['qxy_range'] == [float(m.qxy.min()), float(m.qxy.max())]
    assert s['qz_range'] == [float(m.qz.min()), float(m.qz.max())]
    assert s['geometry']['distance'] == m.geometry.distance and s['geometry']['ncols'] == m.geometry.ncols
    wb_path = str(tmp_path / 'gisaxs.xlsx')
    wb = workbook.Workbook(wb_path)
    it = dict(its[0])
    rid = wb.add_result('gisaxs map', recipe=it.pop('recipe'), **it)
    wb.save()
    wb = workbook.Workbook(wb_path)
    row = wb.results(kind='gisaxs map')[0]
    assert row['id'] == rid and row['points'] in (0, None)
    text = row['settings']
    assert len(text) < 4000, len(text)                             # the summary, not 95 000 cells
    assert json.loads(text)['map_summary']['shape'] == list(m.data.shape)
    assert not [r for r in wb.wb['Maps'].iter_rows(min_row=2, values_only=True) if r[0] == rid]
    assert not [r for r in wb.wb['Data'].iter_rows(min_row=2, values_only=True) if r[0] == rid]
    _call, again, _used, _pts = live.remake(row['recipe'], [2], exp)
    assert again.labels == m.labels
    for key in ('qxy', 'qz', 'data', 'error'):
        assert _close(getattr(again, key), getattr(m, key)), key


# ---- Experiment.gisaxs_cut -------------------------------------------------------------------------------------

@pytest.mark.parametrize('direction, frames', [('H', [0]), ('V', [0, 1])])
def test_experiment_gisaxs_cut_is_the_cut_of_its_map(beamtime, tmp_path, direction, frames):
    """gisaxs_cut(scans, direction, range, **map_kw) is gisaxs.cut of the map gisaxs(scans, **map_kw) makes, with the
    map's and its own recipe, the covariance of its points, and a save through lss_core.cuts (one frame: the frame's
    '_cut.txt'; summed frames: '_sumcut.txt')."""
    _spec, exp = beamtime
    kw = dict(pinhole=False, absfac=1.5, monitor_gain=False, distance=600.0, db_pos=(60.0, 90.0))
    m = exp.gisaxs([2], points={2: frames}, **kw)
    axis = m.qz[:, 0] if direction == 'H' else m.qxy[0, :]
    band = (float(axis[len(axis) // 5]), float(axis[len(axis) // 2]))
    c = exp.gisaxs_cut([2], direction, band, points={2: frames}, **kw)
    assert isinstance(c, gisaxs.GISAXSCut) and c.direction == direction and c.range == band
    assert np.array_equal(c.data, gisaxs.cut(m, direction, band))
    assert c.map_recipe == m.recipe and c.scans == [2] and c.labels == m.labels
    assert c.recipe == gisaxs.cut_script(exp.specfile, [2], direction, band, **kw)
    assert np.allclose(np.diag(c.covariance), c.data[:, 2] ** 2, rtol=1e-12, atol=0)
    paths = c.save(str(tmp_path / 'out'))
    if len(frames) == 1:
        assert paths == [str(tmp_path / 'out') + 'S# 2_F# 0_cut.txt']
    else:
        assert paths == [str(tmp_path / 'out') + 'S# 2_sumcut.txt']
    back = np.loadtxt(paths[0])                                                   # the format of cuts.save: x '%.4f'
    assert np.allclose(back[:, 0], c.data[:, 0], rtol=0, atol=1e-4) and np.allclose(back[:, 1:], c.data[:, 1:], rtol=1e-3, atol=0)
    with pytest.raises(ValueError):
        exp.gisaxs_cut([2], 'Q H', band)


def test_the_cut_recipe_is_remade_and_saved_as_a_gisaxs_cut(beamtime, tmp_path):
    """The cut's recipe, remade by lss_core.live, gives the same cut and the same arrays; its item is of kind
    'gisaxs cut' and goes into the workbook with the recipe."""
    from lss_core import live, workbook
    spec, exp = beamtime
    kw = dict(pinhole=True, absfac=None, monitor_gain=True)
    band = (0.09, 0.16)
    c = exp.gisaxs_cut([2], 'V', band, points={2: [0, 1]}, **kw)
    recipe = gisaxs.cut_script(spec, [2], 'V', band, **kw)
    assert recipe.startswith("gisaxs_cut = exp.gisaxs_cut([2], 'V', (0.09, 0.16), raw_counts=False, distance=None, ")
    assert recipe.endswith("\ngisaxs_cut.save('sample')") and 'points' not in recipe and 'progress' not in recipe
    assert exp.gisaxs_cut([2], 'V', band, **kw).recipe == recipe
    with pytest.raises(ValueError):
        gisaxs.cut_script(spec, [2], 'X', band)
    with pytest.raises(TypeError):
        gisaxs.cut_script(spec, [2], 'V', band, colour='red')
    call, again, used, _pts = live.remake(live.with_scans(recipe, [2], {2: [0, 1]}), [2], exp)
    assert call.method == 'gisaxs_cut' and used == [2] and live.KINDS['gisaxs_cut'] == 'gisaxs cut'
    assert np.array_equal(again.data, c.data)
    kind, remade = live.item_for(call, again, used)
    assert kind == 'gisaxs cut' and len(remade) == 1 and 'recipe' not in remade[0]
    its = gisaxs.cut_items(c)
    assert its[0]['recipe'] == c.recipe and its[0]['columns'] == ['Qz', 'I', 'dI'] and its[0]['label'].startswith('GISAXS cut, V')
    wb = workbook.Workbook(str(tmp_path / 'gisaxs_cut.xlsx'))
    wb.add_result(kind, **its[0])
    got = wb.results(kind='gisaxs cut')
    assert len(got) == 1 and got[0]['recipe'] == c.recipe


def test_the_windows_gisaxs_cut_reports_a_band_between_two_bins(loaded, qapp, recorder):
    """A band holding no bin (between two neighbouring bins of the map) is reported as a message of the window, as other
    bad input is, and no exception leaves the slot; a band with bins then cuts again."""
    import sweep
    w = loaded
    sweep._select_scans(w, qapp, [1])
    sweep._select_images(w, qapp, [0])
    w.flushPendingSelection()
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()
    i = w.ui.gisaxsComboBox.findText('Show GISAXS')
    w.ui.gisaxsComboBox.setCurrentIndex(i)
    w.ui.gisaxsComboBox.activated.emit(i)
    qapp.processEvents()
    assert w.pilGISAXSshow == 1
    qz = w.pilYbin[:, 0]
    mid = 0.5 * (qz[3] + qz[4])
    w.ui.pilCutDirComboBox.setCurrentIndex(0)
    recorder.messages.clear()
    w.ui.pilIntRangeLineEdit.setText('%.8f:%.8f' % (mid, mid))
    w.updateCutData()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert any('no Qz bin lies in the band' in m for m in recorder.messages), recorder.messages
    recorder.messages.clear()
    w.ui.pilIntRangeLineEdit.setText('%.8f:%.8f' % (qz[3], qz[8]))
    w.updateCutData()
    assert recorder.exceptions == [] and recorder.messages == [] and w.cutData.shape[1] == 3


def test_gisaxs_frame_is_what_gisaxs_regrids_and_make_cut_is_gisaxs_cut(beamtime):
    """Experiment.gisaxs_frame (the normalised frame, no regridding) is the frame Experiment.gisaxs hands to qmap, and
    gisaxs.make_cut on a held map is Experiment.gisaxs_cut (#399 part 5: the Raw page reads the frame without the q
    map; a page that holds a map makes its cuts through make_cut)."""
    _spec, exp = beamtime
    for kw in (dict(points={2: [0]}), dict(points={2: [0, 1, 2]}), dict(points={2: [0, 1]}, raw_counts=True),
               dict(points={2: [0, 1]}, background={1: [0]}, distance=600.0, db_pos=(60.0, 90.0), pinhole=False)):
        fr = exp.gisaxs_frame([2], **kw)
        m = exp.gisaxs([2], **kw)
        assert isinstance(fr, gisaxs.GISAXSFrame)
        assert np.array_equal(fr.data.ravel(), m.pixel_data) and np.array_equal(fr.error.ravel(), m.pixel_error)
        assert fr.geometry == m.geometry and fr.labels == m.labels and fr.scans == m.scans
        assert fr.settings == m.settings
        assert len(fr.monitor) == len(fr.absorber) == len(fr.labels) and all(x > 0 for x in fr.monitor)
    cut_kw = dict(points={2: [0, 1]}, background={1: [0]})
    c = exp.gisaxs_cut([2], 'H', (0.02, 0.1), **cut_kw)
    m = exp.gisaxs([2], **cut_kw)
    again = gisaxs.make_cut(m, 'H', (0.02, 0.1), exp.specfile, [2], background={1: [0]})
    assert np.array_equal(again.data, c.data) and again.recipe == c.recipe and again.map_recipe == c.map_recipe
    assert again.summed_label == c.summed_label == 'S# 2' and again.labels == c.labels
    assert exp.gisaxs_frame([2], points={2: [0]}, progress=None).geometry == exp.gisaxs([2], points={2: [0]}).geometry


# ---- Experiment.gisaxs_track: the band's intensity and centroid per frame (#399 part 5, Task 5) --------------------

TRACK_POINTS = {2: [0, 1, 2, 3]}
TRACK_BANDS = {'H': (0.02, 0.1), 'V': (0.09, 0.16)}


def _by_hand(exp, direction, band, i, **kw):
    """Frame ``i``'s numbers from the cut of that frame alone (``gisaxs_cut``), its covariance and the centroid's
    gradient, written out as a dense computation."""
    c = exp.gisaxs_cut([2], direction, band, points={2: [i]}, **kw)
    x, intensity = c.data[:, 0], c.data[:, 1]
    cov = c.covariance
    one = np.ones(len(x))
    y = float(intensity.sum())
    out = dict(y=y, sigma=float(np.sqrt(one @ cov @ one)))
    if y > 0:
        xbar = float(np.sum(x * intensity) / y)
        g = (x - xbar) / y
        out.update(position=xbar, position_sigma=float(np.sqrt(g @ cov @ g)))
    else:
        out.update(position=np.nan, position_sigma=np.nan)
    return out


@pytest.mark.parametrize('direction', ['H', 'V'])
@pytest.mark.parametrize('background', [None, {1: [0]}], ids=['no background', 'background'])
def test_the_track_is_the_cut_of_each_frame_summed_by_hand(beamtime, direction, background):
    """Per frame: y is the frame's cut summed, sigma is sqrt(1' C 1) of the cut's covariance (not the points added in
    quadrature), the position the intensity-weighted centroid and its sigma the delta method on C, each against a
    dense computation made from ``gisaxs_cut`` of that frame alone; the times and frames are ``_track_times``'
    and ``trends.compare`` is given y and the frame-independent part of sigma."""
    from lss_core import trends
    _spec, exp = beamtime
    band = TRACK_BANDS[direction]
    kw = dict(absfac=1.0, background=background, background_factor=0.5)
    tr = exp.gisaxs_track([2], direction, band, points=TRACK_POINTS, **kw)
    assert isinstance(tr, gisaxs.Track) and tr.direction == direction and tr.band == band
    n = len(TRACK_POINTS[2])
    assert tr.frames == [(2, i) for i in TRACK_POINTS[2]] and tr.labels == ['S# 2_F# %d' % i for i in TRACK_POINTS[2]]
    for i in range(n):
        want = _by_hand(exp, direction, band, i, **kw)
        for name in ('y', 'sigma', 'position', 'position_sigma'):
            assert np.allclose(getattr(tr, name)[i], want[name], rtol=1e-9, atol=0, equal_nan=True), (i, name)
    quad = [np.sqrt(np.sum(exp.gisaxs_cut([2], direction, band, points={2: [i]}, **kw).data[:, 2] ** 2))
            for i in range(n)]
    if direction == 'H':                        # summed along the cut's own axis the points share pixels
        assert not np.allclose(tr.sigma, quad, rtol=1e-3)           # so: not added in quadrature
    frames = [f for f in exp.frames([2]) if f.index in TRACK_POINTS[2]]
    t, used, _notes = exp._track_times(frames, 'clock')
    assert np.array_equal(tr.t, t) and tr.time == used
    assert np.allclose(tr.sigma ** 2, tr.sigma_frame ** 2 + tr.shared ** 2, rtol=1e-9)
    if background is None:
        assert np.all(tr.shared == 0) and np.array_equal(tr.sigma, tr.sigma_frame) and tr.background is None
    else:
        assert np.all(tr.shared > 0) and tr.background == background
    ref = trends.compare(tr.t, tr.y, tr.sigma_frame)
    assert tr.compare.best == ref.best and tr.compare.summary('s') == ref.summary('s')
    assert exp.gisaxs_track([2], direction, band, time='exposure', points=TRACK_POINTS, **kw).time == 'exposure'


def test_the_backgrounds_part_is_what_it_adds_to_the_variance(beamtime):
    """One background is subtracted from every frame: its part of a frame's variance is the difference between the
    track with it and without (the map's pixel sigma adds f^2 sigma_B^2 and nothing else), and no part of it is
    left in sigma_frame."""
    _spec, exp = beamtime
    kw = dict(absfac=1.0, points=TRACK_POINTS, background_factor=0.5)
    plain = exp.gisaxs_track([2], 'V', TRACK_BANDS['V'], **kw)
    sub = exp.gisaxs_track([2], 'V', TRACK_BANDS['V'], background={1: [0]}, **kw)
    assert np.allclose(sub.sigma ** 2 - plain.sigma ** 2, sub.shared ** 2, rtol=1e-8)
    assert np.allclose(sub.sigma_frame, plain.sigma, rtol=1e-8)
    assert not np.allclose(sub.y, plain.y)


def test_a_frame_regridded_with_a_held_map_is_the_map_of_its_own():
    """``remap`` gives what ``qmap`` does for another frame of the same geometry (the triangulation and weights are
    the geometry's), data and error."""
    g = _geometry(8.5)
    rng = np.random.default_rng(3)
    first = gisaxs.qmap(*_frame(rng, g), g)
    data, err = _frame(rng, g)
    mine = gisaxs.remap(first, data, err)
    own = gisaxs.qmap(data, err, g)
    assert np.allclose(mine.data, own.data, rtol=1e-12, atol=0) and np.allclose(mine.error, own.error, rtol=1e-12, atol=0)
    assert np.array_equal(mine.pixel_data, own.pixel_data) and mine.geometry == g
    for direction, band in (('H', (own.qz[10, 0], own.qz[40, 0])), ('V', (own.qxy[0, 8], own.qxy[0, 30]))):
        assert np.allclose(gisaxs.cut(mine, direction, band), gisaxs.cut(own, direction, band), rtol=1e-10, atol=1e-14)
    with pytest.raises(ValueError):
        gisaxs.remap(first, data[:-1], err[:-1])


def test_a_series_at_one_geometry_reuses_its_map_and_a_changed_geometry_makes_its_own(beamtime, monkeypatch):
    """Frames of one geometry share a triangulation (``remap``), and the track's numbers are the same as with a map made
    for each; a frame whose header gives another geometry (the synthetic beamtime's incidence changes from frame to
    frame) gets its own, and its numbers are those of ``gisaxs_cut`` of that frame alone."""
    from lss_core.experiment import Experiment
    _spec, exp = beamtime
    pts = TRACK_POINTS
    own = exp.gisaxs_track([2], 'H', TRACK_BANDS['H'], points=pts)
    for i in pts[2]:
        want = exp.gisaxs_cut([2], 'H', TRACK_BANDS['H'], points={2: [i]})
        assert np.allclose(own.y[i], want.data[:, 1].sum(), rtol=1e-10, atol=0)
    first = exp.gisaxs_frame([2], points={2: [0]}).geometry
    real = Experiment.gisaxs_frame

    def one_geometry(self, *a, **kw):
        fr = real(self, *a, **kw)
        fr.geometry = first
        return fr
    monkeypatch.setattr(Experiment, 'gisaxs_frame', one_geometry)
    calls = []
    real_remap = gisaxs.remap
    monkeypatch.setattr(gisaxs, 'remap', lambda m, d, e: calls.append(1) or real_remap(m, d, e))
    reused = exp.gisaxs_track([2], 'H', TRACK_BANDS['H'], points=pts)
    assert len(calls) == len(pts[2]) - 1                                  # the first map is made, the rest remapped
    monkeypatch.setattr(gisaxs, 'remap', lambda m, d, e: gisaxs.qmap(d, e, m.geometry))      # a map made for each
    fresh = exp.gisaxs_track([2], 'H', TRACK_BANDS['H'], points=pts)
    for name in ('y', 'sigma', 'position', 'position_sigma'):
        assert np.allclose(getattr(reused, name), getattr(fresh, name), rtol=1e-10, atol=0), name


def _bump_map(seed=5):
    g = _geometry(8.5)
    xx, yy = np.meshgrid(np.arange(g.ncols), np.arange(g.nrows))
    lam = 30.0 + 400.0 * np.exp(-((xx - 22.0) ** 2) / 30.0 - ((yy - 30.0) ** 2) / 80.0)
    return gisaxs.qmap(lam, np.sqrt(lam), g), lam


@pytest.mark.parametrize('direction, band_of', [('H', lambda m: (m.qz[12, 0], m.qz[48, 0])),
                                                ('V', lambda m: (m.qxy[0, 5], m.qxy[0, 40]))])
def test_the_centroid_and_its_sigma_match_a_monte_carlo_of_poisson_frames(direction, band_of):
    """The delta-method sigma of the intensity and the centroid, against the spread of MC_DRAWS Poisson frames
    (the same map regridded each time, the band summed and its centroid taken): within MC_SIGMAS sampling errors of a
    sample SD. A bump makes the centroid a real moment, and the sums' exact variance is the same MC's."""
    rng = np.random.default_rng(20261216)
    m, lam = _bump_map()
    band = band_of(m)
    mom = gisaxs.band_moments(m, direction, band)
    axis, cells = gisaxs._band(m, direction, band)
    n = MC_DRAWS
    ys, xs = np.empty(n), np.empty(n)
    for j in range(n):
        frame = rng.poisson(lam).astype(float)
        mj = gisaxs.remap(m, frame, np.sqrt(lam))
        mm = gisaxs.band_moments(mj, direction, band)
        ys[j], xs[j] = mm.y, mm.position
    tol = MC_SIGMAS / np.sqrt(2.0 * (n - 1))
    assert abs(ys.std(ddof=1) / np.sqrt(mom.var_y) - 1.0) < tol
    assert abs(xs.std(ddof=1) / np.sqrt(mom.var_position) - 1.0) < tol
    assert abs(xs.mean() - mom.position) < MC_SIGMAS * np.sqrt(mom.var_position / n)
    cov = gisaxs.cut_covariance(m, direction, band)
    c = gisaxs.cut(m, direction, band)
    g = (c[:, 0] - mom.position) / c[:, 1].sum()
    assert np.isclose(mom.var_position, g @ cov @ g, rtol=1e-10, atol=0)
    assert np.isclose(mom.var_y, np.ones(len(c)) @ cov @ np.ones(len(c)), rtol=1e-10, atol=0)
    assert np.isclose(mom.y, c[:, 1].sum(), rtol=1e-12, atol=0)


def test_a_band_that_sums_to_nothing_has_no_position_and_the_notes_say_why(beamtime):
    """Where the band's sum is not above 0 the centroid is NaN, never a number from a ratio of sums of either sign,
    and no frame is refused; the notes name the frames. A background taken off too hard makes such frames."""
    g = _geometry(8.5)
    for level in (-5.0,):
        m = gisaxs.qmap(np.full((g.nrows, g.ncols), level), np.ones((g.nrows, g.ncols)), g)
        mom = gisaxs.band_moments(m, 'H', (m.qz[10, 0], m.qz[40, 0]))
        assert np.isnan(mom.position) and np.isnan(mom.var_position) and np.isfinite(mom.var_y)
    _spec, exp = beamtime
    tr = exp.gisaxs_track([2], 'H', TRACK_BANDS['H'], points=TRACK_POINTS, absfac=1.0, background={1: [0]},
                          background_factor=50.0)
    assert np.array_equal(np.isnan(tr.position), ~(tr.y > 0)) and np.array_equal(np.isnan(tr.position_sigma),
                                                                              np.isnan(tr.position))
    assert (any('no position for' in n for n in tr.notes)) == bool(np.any(np.isnan(tr.position)))
    assert np.all(np.isfinite(tr.sigma))


def test_the_tracks_refusals(beamtime):
    _spec, exp = beamtime
    with pytest.raises(ValueError, match='direction'):
        exp.gisaxs_track([2], 'X', (0.0, 0.1))
    with pytest.raises(ValueError, match='time'):
        exp.gisaxs_track([2], 'H', (0.02, 0.1), time='weekly')
    with pytest.raises(TypeError):
        exp.gisaxs_track([2], 'H', (0.02, 0.1), colour='red')
    with pytest.raises(ValueError, match='raw_counts'):
        exp.gisaxs_track([2], 'H', (0.02, 0.1), raw_counts=True, background={1: [0]})
    with pytest.raises(ValueError, match='no Qz bin'):
        exp.gisaxs_track([2], 'H', (50.0, 60.0), points=TRACK_POINTS)
    with pytest.raises(ValueError, match='no frames'):
        exp.gisaxs_track([2], 'H', (0.02, 0.1), points={2: []})
    with pytest.raises(ValueError):
        gisaxs.track_script('x', [2], 'X', (0, 1))
    with pytest.raises(ValueError):
        gisaxs.track_script('x', [2], 'H', (0, 1), time='weekly')
    with pytest.raises(TypeError):
        gisaxs.track_script('x', [2], 'H', (0, 1), colour='red')


def test_the_track_recipe_is_remade_and_saved_as_kind_other(beamtime, tmp_path):
    """The recipe names every keyword, remakes the same track through lss_core.live (kind 'other', one item with its
    intensity trend) and goes into the workbook with the recipe."""
    from lss_core import live, workbook
    spec, exp = beamtime
    kw = dict(absfac=1.0, background={1: [0]}, background_factor=0.5)
    tr = exp.gisaxs_track([2], 'V', TRACK_BANDS['V'], time='exposure', points=TRACK_POINTS, **kw)
    recipe = tr.recipe
    assert recipe.startswith("gisaxs_track = exp.gisaxs_track([2], 'V', (0.09, 0.16), time='exposure', raw_counts=False, ")
    assert 'points' not in recipe and 'progress' not in recipe and 'background={1: [0]}' in recipe
    assert recipe == gisaxs.track_script(spec, [2], 'V', TRACK_BANDS['V'], 'exposure', **kw)
    call, again, used, _pts = live.remake(live.with_scans(recipe, [2], TRACK_POINTS), [2], exp)
    assert call.method == 'gisaxs_track' and used == [2] and live.KINDS['gisaxs_track'] == 'other'
    assert 'gisaxs_track' in live.METHODS and 'gisaxs_track' in live.ERRORS_METHODS
    for name in ('t', 'y', 'sigma', 'sigma_frame', 'shared', 'position', 'position_sigma'):
        assert np.array_equal(getattr(again, name), getattr(tr, name), equal_nan=True), name
    kind, remade = live.item_for(call, again, used)
    assert kind == 'other' and len(remade) == 1 and 'recipe' not in remade[0] and remade[0]['trends'][0][0] == 'intensity'
    (kind2, item, rec), = gisaxs.track_items(tr)
    assert kind2 == gisaxs.TRACK_KIND == 'other' and rec == recipe and item['label'] == 'GISAXS track, V 0.09:0.16'
    assert item['columns'] == gisaxs.TRACK_COLUMNS and item['data'].shape == (4, 6) and item['time_axis'] == 'exposure'
    assert item['settings']['band'] == [0.09, 0.16] and item['settings']['background'] is True
    wb = workbook.Workbook(str(tmp_path / 'track.xlsx'))
    rid = wb.add_result(kind2, recipe=rec, **item)
    got = wb.results(kind='other')
    assert len(got) == 1 and got[0]['recipe'] == recipe and [t['quantity'] for t in wb.trends(rid)][:1] == ['intensity']


def test_a_band_with_no_pixel_under_it_has_no_sum_no_error_and_no_position(beamtime, monkeypatch):
    """Where every bin of the band lies outside the data's hull (no pixel has any weight), the cut's sum is only the
    fill, with an error of exactly 0: nothing was measured. The moments are NaN (never a 0 error to trends.compare) and
    the track's notes name the frames. A constructed map: the weight rows of the band's cells emptied."""
    from dataclasses import replace
    g = _geometry(8.5)
    m = gisaxs.qmap(*_frame(np.random.default_rng(4), g), g)
    band = (m.qz[10, 0], m.qz[14, 0])
    W, inside = m.W, m.inside.copy()
    rows = np.nonzero((m.qz[:, 0] >= band[0]) & (m.qz[:, 0] <= band[1]))[0]
    keep = np.ones(m.qxy.shape[0])
    keep[rows] = 0.0
    cells_keep = np.repeat(keep, m.qxy.shape[1])
    empty = replace(m, _weights=(W.multiply(cells_keep[:, None]).tocsr(), inside & (keep[:, None] > 0)))
    c = gisaxs.cut(empty, 'H', band)
    assert np.all(c[:, 2] == 0)                                       # the exact error of nothing: 0, with a sum of fill
    mom = gisaxs.band_moments(empty, 'H', band)
    assert mom.no_pixel and np.isnan([mom.y, mom.var_y, mom.position, mom.var_position]).all()
    assert not gisaxs.band_moments(m, 'H', band).no_pixel
    _spec, exp = beamtime
    real = gisaxs.band_moments
    calls = []

    def second_empty(mm, d, r, shared=None):
        calls.append(1)
        return gisaxs.BandMoments(np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, True) if len(calls) == 2 else \
            real(mm, d, r, shared)
    monkeypatch.setattr(gisaxs, 'band_moments', second_empty)
    tr = exp.gisaxs_track([2], 'H', TRACK_BANDS['H'], points=TRACK_POINTS)
    assert np.isnan([tr.y[1], tr.sigma[1], tr.sigma_frame[1], tr.position[1], tr.position_sigma[1]]).all()
    assert np.all(np.isfinite(np.delete(tr.sigma, 1))) and np.all(np.delete(tr.sigma_frame, 1) > 0)
    assert any('no pixel lies under the band in S# 2_F# 1' in n for n in tr.notes)
    assert not any('no position for' in n or 'without a finite sum' in n for n in tr.notes)


def test_the_tracks_progress_counts_up_and_stop_works_between_frames_and_the_folder_is_listed_once(beamtime, monkeypatch):
    from lss_core import experiment as expmod
    from lss_core.progress import Cancelled, Progress
    _spec, exp = beamtime
    texts = []

    class Watch(Progress):
        def update(self, done=None, total=None, text=None):
            texts.append((done, total, text))
            super().update(done, total, text)

    listed = []
    real_list = expmod.FrameListing._list
    monkeypatch.setattr(expmod.FrameListing, '_list', lambda self, *a: listed.append(1) or real_list(self, *a))
    ref = exp.gisaxs_track([2], 'H', TRACK_BANDS['H'], points=TRACK_POINTS)
    assert len(listed) == 1                                           # one listing of the folder for the whole series
    listed.clear()
    p = Watch()
    tr = exp.gisaxs_track([2], 'H', TRACK_BANDS['H'], points=TRACK_POINTS, progress=p)
    assert [t[2] for t in texts[:-1]] == ['GISAXS track: frame %d of 4' % k for k in (1, 2, 3, 4)]
    assert [t[0] for t in texts] == [0, 1, 2, 3, 4] and texts[-1][2] == 'GISAXS track: done' and p.fraction == 1.0
    assert np.array_equal(tr.y, ref.y) and np.array_equal(tr.position, ref.position)       # numbers do not change

    class StopAfterTwo(Progress):
        def update(self, done=None, total=None, text=None):
            if done == 2:
                self.cancel()
            super().update(done, total, text)
    with pytest.raises(Cancelled):
        exp.gisaxs_track([2], 'H', TRACK_BANDS['H'], points=TRACK_POINTS, progress=StopAfterTwo())


def test_frame_angles_is_what_the_four_products_carry(beamtime):
    """Invariant (#684, the task to share the frame geometry of cut, GIOXS, GID and GISAXS): ``Experiment._frame_angles``
    is the one place a frame's wavelength, α, true incidence, 2θ and direct-beam centre are taken, so the GISAXS frame,
    the GID frame, the GIOXS geometry and a cut's geometry carry exactly its values, for the header's direct beam and a
    typed one."""
    _spec, exp = beamtime
    f = exp.frames([2])[0]
    for db_pos in (None, (61.5, 88.0)):
        a = exp._frame_angles(f, 195, db_pos)
        g = exp.gisaxs_frame([2], points={2: [f.index]}, db_pos=db_pos).geometry
        assert (g.wavelength, g.alpha, g.truealpha, g.dth) == (a.wavelength, a.alpha, a.incidence, a.two_theta)
        assert (g.xcenter, g.ycenter) == a.centre
        gid, det = exp.gid_frames([2], points={2: [f.index]}, db_pos=db_pos)
        a = exp._frame_angles(f, det.NCOLS, db_pos)
        q = gid[0]
        assert (q.wavelength, q.alpha, q.true_alpha, q.dth, q.centre) == (a.wavelength, a.alpha, a.incidence, a.two_theta,
                                                                 a.centre)
        gx = exp._gioxs_geometry(f, det.NCOLS, db_pos)
        assert gx.cen == a.centre and gx.alpha == a.alpha and gx.wavelength == a.wavelength and gx.truealpha == a.incidence
        assert exp._frame_angles(f, det.NCOLS, db_pos, two_theta=False).two_theta is None


def test_a_cuts_geometry_is_frame_angles(beamtime, monkeypatch):
    """Invariant (#684): ``Experiment.cut`` builds each frame's cuts.Geometry from ``_frame_angles`` too (its fourth
    caller); the Geometry it builds is caught on its way in, for the header's direct beam and a typed one."""
    from lss_core import experiment as experimentmod
    _spec, exp = beamtime
    f = exp.frames([2])[0]
    real = experimentmod.cutmod.Geometry
    seen = []

    def catch(*args, **kwargs):
        g = real(*args, **kwargs)
        seen.append(g)
        return g

    monkeypatch.setattr(experimentmod.cutmod, 'Geometry', catch)
    for db_pos in (None, (61.5, 88.0)):
        seen.clear()
        exp.cut([2], 'Pix H', (40, 60), points={2: [f.index]}, db_pos=db_pos)
        _gid, det = exp.gid_frames([2], points={2: [f.index]}, db_pos=db_pos)
        a = exp._frame_angles(f, det.NCOLS, db_pos)
        assert seen, 'the cut built no Geometry'
        g = seen[0]
        assert (g.wavelength, g.alpha, g.truealpha, g.dth) == (a.wavelength, a.alpha, a.incidence, a.two_theta)
        assert (g.xcenter, g.ycenter) == a.centre


# ---- #682: the map's horizontal distance below Det_Th 1° (the owner's a2 of 2026-12-20, provisional) ----------------

def test_the_horizontal_distance_rule():
    """The pinhole distance only when the box is ticked and Det_Th is above 1°, as Experiment.cut and lss_core.pinhole
    take it; the sample-detector distance (or a typed one) otherwise."""
    rad = np.radians
    assert gisaxs.horizontal_distance(1022.5, 685.0, rad(0.0)) == 1022.5
    assert gisaxs.horizontal_distance(1022.5, 685.0, rad(1.0)) == 1022.5          # 1° itself: not above
    assert gisaxs.horizontal_distance(1022.5, 685.0, rad(1.2)) == 685.0
    assert gisaxs.horizontal_distance(1022.5, 685.0, rad(-1.2)) == 685.0          # either side of the beam
    assert gisaxs.horizontal_distance(1022.5, 685.0, rad(5.0), pinhole=False) == 1022.5


def test_below_det_th_1_the_map_takes_the_sample_detector_distance(beamtime):
    """At the set's Det_Th (0) the pinhole box changes nothing: the geometry's horizontal distance is S2D_Dist (or the
    typed distance) and the ticked map equals the unticked one, bit for bit. With Det_Th 2° (a Det_Th column added)
    the ticked frame takes the header's pinhole distance."""
    from lss_core.experiment import Experiment, pinhole_distance
    spec, exp = beamtime
    p = exp.scans[2].parameters
    assert pinhole_distance(p) != p['S2D_Dist']                    # the header has both: a choice to make
    for typed in (None, 600.0):
        on = exp.gisaxs_frame([2], points={2: [0]}, pinhole=True, distance=typed)
        off = exp.gisaxs_frame([2], points={2: [0]}, pinhole=False, distance=typed)
        want = p['S2D_Dist'] if typed is None else typed
        assert on.geometry.h_distance == off.geometry.h_distance == want
        a = gisaxs.qmap(on.data, on.error, on.geometry)
        b = gisaxs.qmap(off.data, off.error, off.geometry)
        assert np.array_equal(a.qxy, b.qxy) and np.array_equal(a.data, b.data, equal_nan=True)
    raised = Experiment(spec)
    cols = raised.scans[2].columns
    cols['Det_Th'] = np.full(len(next(iter(cols.values()))), 2.0)
    fr = raised.gisaxs_frame([2], points={2: [0]}, pinhole=True)
    assert np.degrees(fr.geometry.dth) == pytest.approx(2.0)
    assert fr.geometry.h_distance == pinhole_distance(p)
