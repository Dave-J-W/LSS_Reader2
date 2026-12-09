"""The data-plot toolkit (#465 plan 4): the atlas's look with lines 60 % heavier (owner, 2026-12-09), drawn as
ErrorbarContainers so that Plot options and the declutter passes read them as before. Headless figures."""
import numpy as np
import pytest
from matplotlib.colors import to_rgba
from matplotlib.container import ErrorbarContainer
from matplotlib.figure import Figure

from views import plot as V


def _ax():
    return Figure().add_subplot(111)


@pytest.fixture(autouse=True)
def _weight_restored():
    yield
    V.set_weight(2.0)


def test_the_widths_are_their_factors_times_the_weight():
    assert V.weight() == 2.0 and V.WEIGHT == 2.0
    for w in (2.0, 2.5):
        V.set_weight(w)
        assert V.WEIGHT == w and V.weight() == w          # V.<NAME> follows set_weight at call time
        assert (V.LINE_LW, V.ERROR_LW, V.FIT_LW, V.MARKER_MEW, V.CURVE_LW, V.EMPHASIS_LW, V.REF_LW) ==             pytest.approx((0.6 * w, 0.8 * w, 1.0 * w, 0.4 * w, 0.5 * w, 2.2 * w, 0.9 * w))
    assert V.MARKER_MS == 3.4 and V.ERROR_ALPHA == 0.75 and V.LOG_CLIP == 1e-3
    V.set_weight(100)
    assert V.weight() == 5.0                              # clamped to 0.5..5
    V.set_weight(0)
    assert V.weight() == 0.5


def test_a_curve_drawn_after_set_weight_has_the_new_widths():
    V.set_weight(3.0)
    c = V.points(_ax(), [1, 2], [1.0, 2.0], [0.1, 0.1], joined=True)
    assert c.lines[0].get_linewidth() == pytest.approx(1.8) and c.lines[2][0].get_linewidth()[0] == pytest.approx(2.4)
    assert V.fit_line(_ax(), [1, 2], [1.0, 2.0]).get_linewidth() == pytest.approx(3.0)


def test_markerless_curves_keep_their_error_bars():
    ax = _ax()
    c = V.points(ax, [1, 2, 3], [1.0, 2.0, 3.0], [0.1, 0.2, 0.3], joined=True, markers=False)
    assert c.lines[0].get_marker() in ('None', None, '') and c.lines[0].get_linestyle() == '-'
    assert c.lines[2][0].get_segments()
    d = V.points(ax, [1, 2], [1.0, 2.0], [0.1, 0.2], markers=False)
    assert d.lines[0] is None and d.lines[2][0].get_segments()       # no line, no marker: the bars alone


def test_ref_line_draws_a_vertical_or_horizontal_line_ref_lw_wide():
    ax = _ax()
    v = V.ref_line(ax, x=1.5)
    h = V.ref_line(ax, y=2.0, colour_='r', ls='-')
    assert v.get_linewidth() == pytest.approx(V.REF_LW) and h.get_linewidth() == pytest.approx(V.REF_LW)
    assert list(v.get_xdata()) == [1.5, 1.5] and list(h.get_ydata()) == [2.0, 2.0]
    assert v.get_linestyle() == ':' and h.get_color() == 'r'
    with pytest.raises(ValueError):
        V.ref_line(ax)


def test_points_draw_one_errorbar_container_in_the_scan_colour():
    ax = _ax()
    c = V.points(ax, [1, 2, 3], [1.0, 2.0, 3.0], [0.1, 0.2, 0.3], k=1, label='S 7', joined=True)
    assert isinstance(c, ErrorbarContainer) and ax.containers == [c] and c.get_label() == 'S 7'
    line = c.lines[0]
    assert line.get_color() == V.SCAN_COLOURS[1] and line.get_marker() == 'o'
    assert line.get_linewidth() == pytest.approx(V.LINE_LW) and line.get_markersize() == V.MARKER_MS
    bars = c.lines[2][0]
    assert bars.get_linewidth()[0] == pytest.approx(V.ERROR_LW)
    assert tuple(bars.get_colors()[0]) == pytest.approx(to_rgba(V.SCAN_COLOURS[1], V.ERROR_ALPHA))
    assert not c.lines[1]                                           # no caps
    assert V.points(ax, [1, 2], [1.0, 2.0], k=0).lines[0].get_linestyle() == 'None'   # points only by default


def test_a_bar_below_zero_on_a_log_axis_stops_at_a_thousandth_of_its_point():
    y, s = np.array([1.0, 1.0]), np.array([0.5, 2.0])
    assert V.lower_error(y, s, log=False) == pytest.approx([0.5, 2.0])
    assert V.lower_error(y, s, log=True) == pytest.approx([0.5, 1.0 - 1e-3])
    ax = _ax()
    c = V.points(ax, [1, 2], y, s, log=True)
    seg = c.lines[2][0].get_segments()
    assert [p[0][1] for p in seg] == pytest.approx([0.5, 1e-3])
    assert [p[1][1] for p in seg] == pytest.approx([1.5, 3.0])


def test_a_point_at_or_below_zero_on_a_log_axis_gets_no_lower_bar():
    y, s = np.array([-1.0, 0.0, 1.0]), np.array([0.5, 0.5, 2.0])
    assert V.lower_error(y, s, log=True) == pytest.approx([0.0, 0.0, 1.0 - 1e-3])
    c = V.points(_ax(), [1, 2, 3], y, s, log=True)
    assert c.lines[2][0].get_segments()[2][0][1] == pytest.approx(1e-3)


def test_colours_cycle_through_the_eight_scan_colours():
    assert [V.colour(k) for k in (0, 7, 8)] == [V.SCAN_COLOURS[0], V.SCAN_COLOURS[7], V.SCAN_COLOURS[0]]


def test_each_point_is_given_the_scans_it_came_from():
    per_scan = {6: np.array([0.02, 0.03, 0.04]), 7: np.array([0.035, 0.04, 0.05])}
    assert V.scans_of(np.array([0.02, 0.04, 0.05, 0.9]), per_scan) == [(6,), (6, 7), (7,), ()]


def test_by_scan_draws_a_group_per_scan_and_shared_points_half_in_each():
    ax = _ax()
    q = np.array([0.02, 0.04, 0.05])
    got = V.by_scan(ax, q, [1.0, 0.5, 0.2], [0.1, 0.05, 0.02], [(6,), (6, 7), (7,)], order=[6, 7], label='#0')
    assert len(got) == 3 and len(ax.containers) == 3
    one, shared, two = (c.lines[0] for c in got)
    assert one.get_color() == V.SCAN_COLOURS[0] and two.get_color() == V.SCAN_COLOURS[1]
    assert shared.get_fillstyle() == 'left' and shared.get_markerfacecoloralt() == V.SCAN_COLOURS[1]
    assert [c.get_label() for c in got] == ['#0 S# 6', '_#0 S# 6, 7', '#0 S# 7']   # shared points: no legend entry
    unknown = V.by_scan(_ax(), q, [1.0, 0.5, 0.2], None, [(), (), ()], order=[6, 7], label='#0')
    assert len(unknown) == 1 and unknown[0].get_label() == '#0'                       # no scan known: one curve
    assert unknown[0].lines[0].get_color() == V.SCAN_COLOURS[0]
    mixed = V.by_scan(_ax(), q, [1.0, 0.5, 0.2], None, [(6,), (), (7,)], order=[6, 7], label='#0')
    assert [c.get_label() for c in mixed] == ['#0 S# 6', '#0 S# 7', '#0 no scan']      # unknown among known: grey
    assert mixed[2].lines[0].get_color() == V.GREY


def test_fit_lines_and_the_legend():
    ax = _ax()
    V.points(ax, [1, 2], [1.0, 2.0], label='S 1')
    f = V.fit_line(ax, [1, 2], [1.0, 2.0], label='Fit (peak)')
    assert f.get_linewidth() == pytest.approx(V.FIT_LW) and f.get_linestyle() == '--'
    lg = V.legend(ax, loc=2)
    assert lg.get_frame_on() is False
    ref = _ax()
    ref.plot([1, 2], label='x')
    assert lg.get_texts()[0].get_fontsize() == ref.legend().get_texts()[0].get_fontsize() != 6.5   # matplotlib's size
    assert [t.get_text() for t in lg.get_texts()] == ['S 1', 'Fit (peak)']
