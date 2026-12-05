"""lss_core.display's numbers for the image panel (#465): GUI-free."""
import numpy as np
import pytest

from lss_core import display


def old_pil_extents(axes, n, ncols, nrows, pix, xcenter, ycenter, alpha, truealpha, dth, wavelength, dist0,
                    pinhole, pdist):
    """MainWindow.pilExtents before #465, verbatim but for self.* passed in: the reference."""
    pilXMin = np.zeros(n)
    pilYMin = np.zeros(n)
    pilXMax = float(ncols) * np.ones(n) - 1
    pilYMax = float(nrows) * np.ones(n) - 1
    pilXCen = np.asarray(xcenter, dtype=float) * np.ones(n)
    xlabel = 'Pixel X'
    ylabel = 'Pixel Y'
    distance = np.array(dist0)
    if axes == 'Real space (mm)':
        p = float(pix)
        xlabel = 'X from the direct beam [mm]'
        ylabel = 'Y from the direct beam [mm]'
        pilXMin, pilXMax = (pilXMin - pilXCen) * p, (pilXMax - pilXCen) * p
        pilYMin, pilYMax = (pilYMin - ycenter) * p, (pilYMax - ycenter) * p
        pilXCen = 0.0 * pilXCen
    elif axes == 'Angles':
        xlabel = r'$2\theta$' + ' ' + r'$[\deg]$'
        ylabel = r'$\beta$' + ' ' + r'$[\deg]$'
        pilYMin = ((pilYMin - ycenter) * pix / distance + np.arcsin(2 * np.sin(alpha) - np.sin(truealpha))) * 180 / np.pi
        pilYMax = ((pilYMax - ycenter) * pix / distance + np.arcsin(2 * np.sin(alpha) - np.sin(truealpha))) * 180 / np.pi
        if pinhole:
            distance = np.where(np.degrees(dth) > 1.0, np.array(pdist, dtype=float), distance)
        pilXMin = (dth + (pilXMin - xcenter) * pix / distance) * 180.0 / np.pi
        pilXMax = (dth + (pilXMax - xcenter) * pix / distance) * 180.0 / np.pi
        pilXCen = dth * 180.0 / np.pi
    elif axes == 'Q':
        xlabel = r'$Q_{xy}$' + ' ' + r'$[\AA^{-1}]$'
        ylabel = r'$Q_z$' + ' ' + r'$[\AA^{-1}]$'
        pilYMin = 2.0 * np.pi * (np.sin((pilYMin - ycenter) * pix / distance + np.arcsin(2 * np.sin(alpha) - np.sin(truealpha))) + np.sin(truealpha)) / wavelength
        pilYMax = 2.0 * np.pi * (np.sin((pilYMax - ycenter) * pix / distance + np.arcsin(2 * np.sin(alpha) - np.sin(truealpha))) + np.sin(truealpha)) / wavelength
        if pinhole:
            distance = np.where(np.degrees(dth) > 1.0, np.array(pdist, dtype=float), distance)
        pilXMin = 4.0 * np.pi * np.sin((dth + (pilXMin - xcenter) * pix / distance) / 2.0) / wavelength
        pilXMax = 4.0 * np.pi * np.sin((dth + (pilXMax - xcenter) * pix / distance) / 2.0) / wavelength
        pilXCen = 4.0 * np.pi * np.sin(dth / 2.0) / wavelength
    one = np.ones(n)
    return (pilXMin * one, pilXMax * one, pilYMin * one, pilYMax * one, pilXCen * one, xlabel, ylabel, distance)


def _geometry(**over):
    rng = np.random.default_rng(7)
    n = 5
    g = dict(n=n, ncols=487, nrows=195, pixel_mm=0.172, xcenter=rng.uniform(100, 300, n),
             ycenter=rng.uniform(20, 60, n), alpha=rng.uniform(0.001, 0.05, n), truealpha=rng.uniform(0.001, 0.05, n),
             dth=np.array([0.0, 0.01, 0.02, 0.03, 0.2]), wavelength=np.full(n, 0.41328),
             distance=rng.uniform(600, 700, n), pinhole_distance=rng.uniform(300, 400, n), pinhole=False)
    g.update(over)
    return g


@pytest.mark.parametrize('axes', ['Pixels', display.REAL_AXES, 'Angles', 'Q'])
@pytest.mark.parametrize('pinhole', [False, True])
def test_extent_for_is_the_old_pil_extents_to_the_last_bit(axes, pinhole):
    g = _geometry(pinhole=pinhole)
    n = g['n']
    got = display.extent_for(display.FrameGeometry(**g), axes)
    want = old_pil_extents(axes, n, g['ncols'], g['nrows'], g['pixel_mm'], g['xcenter'], g['ycenter'], g['alpha'],
                           g['truealpha'], g['dth'], g['wavelength'], g['distance'], pinhole, g['pinhole_distance'])
    for a, b in zip((got.x0, got.x1, got.y0, got.y1, got.arm), want[:5]):
        assert np.array_equal(a, b)
    assert (got.xlabel, got.ylabel) == want[5:7]
    assert np.array_equal(got.distance, want[7])


def test_frame_geometry_compares_by_identity_without_raising():
    a, b = display.FrameGeometry(**_geometry()), display.FrameGeometry(**_geometry())
    assert (a == a) is True and (a == b) is False     # ndarray fields: no field-wise ==, so no ambiguity error
    assert len({a, b}) == 2                           # hashable too


def test_colour_frame_marks_the_pixels_matplotlib_calls_bad():
    a = np.array([[0.0, -1.0, np.nan], [np.inf, -np.inf, 10.0]])
    drawn, levels = display.colour_frame(a, True, 1.0, 100.0)
    assert levels == (0.0, 2.0)
    assert np.isneginf(drawn[[0, 0, 0, 1, 1], [0, 1, 2, 0, 1]]).all()
    assert drawn[1, 2] == 1.0
    drawn, levels = display.colour_frame(a, False, -5.0, 5.0)
    assert levels == (-5.0, 5.0)
    assert drawn[0, 0] == 0.0 and drawn[0, 1] == -1.0
    assert np.isneginf(drawn[[0, 1, 1], [2, 0, 1]]).all()


def test_pixel_at_is_the_old_readout_inside_and_none_outside():
    extent, shape = (0.0, 486.0, 0.0, 194.0), (195, 487)
    for x, y in ((0.0, 0.0), (10.3, 5.7), (485.99, 193.99), (243.0, 97.0)):
        old_col = int(np.abs(x - extent[0]) * shape[1] / np.abs(extent[1] - extent[0]))
        old_row = int(np.abs(y - extent[2]) * shape[0] / np.abs(extent[3] - extent[2]))
        assert display.pixel_at(extent, shape, x, y) == (old_row, old_col)
    assert display.pixel_at(extent, shape, -0.5, 10.0) is None     # the old readout mirrored it to column 0
    assert display.pixel_at(extent, shape, 10.0, 194.0) is None
    assert display.pixel_at((0, 0, 0, 1), shape, 0, 0) is None


def test_box_rect_is_the_old_outline_arithmetic():
    extent, shape, on = (-1.5, 2.5, 0.1, 0.9), (195, 487), (40, 60, 100, 130)
    x0, x1, y0, y1 = extent
    dx, dy = (x1 - x0) / shape[1], (y1 - y0) / shape[0]
    want = (x0 + on[2] * dx, y0 + on[0] * dy, (on[3] - on[2]) * dx, (on[1] - on[0]) * dy)
    assert display.box_rect(on, extent, shape) == want


def test_screen_labels_are_html_and_others_lose_their_dollars():
    assert display.screen_label(r'$2\theta$ $[\deg]$') == '2θ [°]'
    assert display.screen_label(r'$Q_z$ $[\AA^{-1}]$') == 'Q<sub>z</sub> [Å<sup>−1</sup>]'
    assert display.screen_label('Pixel X') == 'Pixel X'
    assert display.screen_label('$x$ [mm]') == 'x [mm]'


def test_tile_grid_is_one_row_up_to_three_tiles_else_two():
    got = [display.tile_grid(n) for n in range(1, 7)]
    assert got == [(1, 1), (1, 2), (1, 3), (2, 2), (2, 3), (2, 3)]
    assert all(type(r) is int and type(c) is int for r, c in got)


def test_colour_levels_on_both_scales():
    lo, hi = display.colour_levels(True, 1.0, 1000.0)
    assert (lo, hi) == (0.0, 3.0) and type(lo) is float and type(hi) is float
    assert display.colour_levels(False, -5, 5) == (-5.0, 5.0)
    assert all(type(v) is float for v in display.colour_levels(False, -5, 5))


def test_map_name_keeps_known_maps_and_falls_back_to_the_default():
    assert display.map_name('jet') == 'jet'
    for bad in ('no such map', None, ''):
        assert display.map_name(bad) == display.DEFAULT_CMAP


def test_box_drawing_facts_match_the_matplotlib_outlines():
    import roipanel                      # imports matplotlib but not Qt
    assert display.BOX_COLOURS == {'signal': roipanel.SIGNAL_COLOUR, 'bg': roipanel.BG_COLOUR}
    # withStroke keeps its arguments in the private _gc dict; there is no public reader of the width
    assert roipanel.STROKE[0]._gc['linewidth'] == display.BOX_HALO
    assert display.BOX_WIDTH == 1.0 and display.NOTE_RGBA == (0.75, 0.0, 0.0, 0.8)
