"""views.mcalive (#743, drawing Fit lines' results as they come): the live display's state and the result pane's
live artists, without a window."""
import numpy as np
import pytest
from matplotlib.figure import Figure

from lss_core import fitlines
from views import mcalive


class _Fit:
    """A stand-in for a fit: the live state only keeps it."""


def _point(k, I=1.0):
    return ('point', k, fitlines.LivePoint(k, 'sum', sum=(I, 0.1 * I, 2.0 * I, 0.2 * I)))


def test_the_state_takes_xeray_then_the_readers_fit_then_the_point():
    s = mcalive.LiveState([4, 5, 6], axes=([5, 6, 7], [0.01, 0.02, 0.03], [10.0, 10.0, 10.0]))
    x, f = _Fit(), _Fit()
    assert s.take([('xeray', 1, x), ('bad',), ('fit', 99, None)]) == ([1], [])
    assert s.fits[1] is x and s.last == 1 and not s.reader[1]
    assert s.take([('fit', 1, f), ('xeray', 1, x), _point(1)]) == ([1], [1])
    assert s.fits[1] is f and s.reader[1]                    # XeRay's never replaces the reader's
    assert s.count() == 1 and s.note() == mcalive.RUNNING_SUM % (1, 3)
    r = s.rows()
    assert r.shape == (3, 7) and np.array_equal(r[1], [6, 0.02, 10.0, 1.0, 0.1, 2.0, 0.2])
    assert np.isnan(r[[0, 2], 3:]).all() and np.array_equal(r[:, 0], [5, 6, 7])


def test_the_recommended_fit_clears_each_try_and_says_the_method_is_chosen_at_the_end():
    """#743 (d), the owner's m743d (2026-12-20): with the recommended fit on, the fit tried fills in live, marked that
    the method is chosen at the end. Each new try (the recommender's on_method, sent as ('method', i, words)) starts
    the sum's drawing again: its fits and rows are the new try's alone."""
    s = mcalive.LiveState([4, 5, 6], recommended=True)
    assert s.note() == mcalive.RUNNING_SUM % (0, 3) + mcalive.CHOSEN_AT_END
    assert s.trying_note() == mcalive.TRYING_NONE
    assert s.take([('method', 1, "the reader's fit as set")]) == ([], [])
    assert s.trying_note() == mcalive.TRYING % "the reader's fit as set" and s.tries == 1 and s.cleared
    s.cleared = False
    f = _Fit()
    assert s.take([('fit', 0, f), _point(0), ('fit', 1, _Fit()), _point(1)]) == ([0, 1], [0, 1])
    assert s.count() == 2 and not s.cleared
    assert s.note() == mcalive.RUNNING_SUM % (2, 3) + mcalive.TRYING_SHORT % "the reader's fit as set"
    assert s.take([('method', 2, 'p1p3 (p1p3)')]) == ([], [])     # held: the last try stays drawn, no blank
    assert not s.cleared and s.tries == 1 and s.count() == 2 and s.fits[0] is f
    assert s.trying_note() == mcalive.TRYING % "the reader's fit as set"
    s.take([('method', 3, 'p1p2 (p1p2)')])                          # a try that gave nothing: passed over unseen
    got = s.take([('fit', 2, f), _point(2, 5.0)])
    assert got == ([2], [2]) and s.cleared and s.tries == 2 and s.trying == 'p1p2 (p1p2)'
    assert s.count() == 1 and s.fits[:2] == [None, None] and s.reader == [False, False, True]
    assert np.isnan(s.rows()[:2, 3:]).all() and s.rows()[2, 3] == 5.0
    assert s.dirty['pane'] and s.trying_note() == mcalive.TRYING % 'p1p2 (p1p2)'
    s.stop()
    assert s.note() == mcalive.STOPPED_MARK % (1, 3)          # Stop's mark as for the reader's fit
    assert s.take([('method', 3, 'x')]) == ([], []) and s.tries == 2


def test_the_readers_fit_takes_no_method_and_says_nothing_of_one():
    s = mcalive.LiveState([1, 2])
    s.take([('method', 1, 'x'), _point(0)])
    assert s.tries == 0 and not s.cleared and s.count() == 1 and s.note() == mcalive.RUNNING_SUM % (1, 2)
    assert s.trying_note() == ''


def test_a_point_sent_again_for_the_same_k_overwrites_and_never_adds():
    """#743, the Task 1 review: a point may be sent again (a retry); the later one replaces the earlier one, and the
    count stays the number of spectra drawn."""
    s = mcalive.LiveState([1, 2, 3])
    s.take([_point(1, 1.0), _point(1, 7.0)])
    assert s.count() == 1 and s.rows()[1, 3] == 7.0 and s.rows()[1, 4] == pytest.approx(0.7)
    s.take([_point(1, 3.0)])
    assert s.count() == 1 and s.rows()[1, 3] == 3.0
    assert np.isnan(s.rows()[[0, 2], 3]).all()


def test_stop_keeps_the_count_drawn_marks_it_and_takes_nothing_more():
    s = mcalive.LiveState([1, 2, 3, 4])
    s.take([('fit', 0, _Fit()), _point(0), ('xeray', 2, _Fit()), _point(2)])
    s.stop()
    assert s.take([_point(3)]) == ([], []) and s.count() == 2
    assert s.stopped == 2 and s.note() == mcalive.STOPPED_MARK % (2, 4)
    s.stop()
    assert s.stopped == 2                                     # a second Stop keeps the first count
    assert [f is not None for f in s.shown_fits()] == [True, False, False, False]   # the reader's fits alone


def test_after_the_sums_landing_the_state_is_in_the_elements_stage():
    rows = [[1.0]]
    s = mcalive.LiveState([1, 2], elements=(3, 1))
    assert s.elements == [1, 3] and s.owns_pane() and not s.has_elements()
    s.land_sum(rows)
    assert s.stage == 'elements' and not s.owns_pane() and s.rows_then is rows
    assert s.note() == mcalive.RUNNING_ELEMENTS % (0, 2)
    s.stop()
    # #743 ruling 1 (main man's reading of the owner's words, 2026-12-20): the elements not saved, the sum saved
    assert s.note() == 'elements stopped at 0 of 2, not saved; the sum is saved'
    s.sum_word = 'kept'                                       # the window's, where no save follows (auto-save off)
    assert s.note() == 'elements stopped at 0 of 2, not saved; the sum is kept'


def test_the_throttle_allows_one_full_draw_per_full_every_s(monkeypatch):
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 1.0)
    s = mcalive.LiveState([1])
    assert s.wait_for_full('elements', 10.0) == 0.0
    s.drew_full('elements', 10.0)
    assert s.wait_for_full('elements', 10.4) == pytest.approx(0.6)
    assert s.wait_for_full('meta', 10.4) == 0.0 and s.wait_for_full('elements', 11.0) == 0.0


def test_the_next_full_draw_waits_as_long_as_the_last_one_took_after_its_end(monkeypatch):
    """#743, the final review's I2: the throttle counts from the END of the last full draw (the canvas renders it in
    a later pass of the event loop). The next is allowed at max(start + FULL_EVERY_S, end + as long as the draw
    took), so a long draw leaves the window free at least as long as it took. Since the backlog's B3 the draw's
    length is the render's own (the canvas's ``_lss_draw_took``), passed as ``took``."""
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 1.0)
    w = mcalive.full_wait
    assert w(5.0, None, None) == 0.0                                 # never drawn whole
    assert w(12.4, 10.0, 12.4, 2.4) == pytest.approx(2.4)            # a 2.4 s draw: 2.4 s free after it
    assert w(14.0, 10.0, 12.4, 2.4) == pytest.approx(0.8) and w(14.8, 10.0, 12.4, 2.4) == 0.0
    assert w(10.1, 10.0, 10.1, 0.1) == pytest.approx(0.9)            # a 0.1 s draw: still one a second
    assert w(11.0, 10.0, 10.1, 0.1) == 0.0
    assert w(10.4, 10.0, None) == pytest.approx(0.6)                 # asked, not rendered yet: from its start
    assert w(10.4, 10.0, 9.0) == pytest.approx(0.6)                  # the canvas's last render is an older one
    assert w(10.4, 10.0, 9.0, 0.2) == pytest.approx(0.6)
    s = mcalive.LiveState([1])
    s.drew_full('elements', 10.0)
    assert s.wait_for_full('elements', 12.4, drawn_at=12.4, took=2.4) == pytest.approx(2.4)
    assert s.wait_for_full('meta', 12.4, drawn_at=12.4) == 0.0


def test_an_unrelated_render_delays_the_next_full_draw_only_as_long_as_it_took(monkeypatch):
    """#743, the backlog's B3: any full render of the canvas (a pick on a clean page, a resize) sets its end; the
    wait counts from that end only as long as that render took, not from the live draw's start to it. The last live
    draw was asked at t=100, a pick of 0.5 s rendered until t=120.5, and the next point comes at t=130: it draws at
    once (it waited about 11 s before)."""
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 1.0)
    w = mcalive.full_wait
    assert w(130.0, 100.0, 120.5, 0.5) == 0.0
    assert w(130.0, 100.0, 120.5, 2.4) == 0.0                        # a long one too, long since ended
    assert w(120.7, 100.0, 120.5, 0.5) == pytest.approx(0.3)         # just after it: as long as it took
    s = mcalive.LiveState([1])
    s.drew_full('elements', 100.0)
    assert s.wait_for_full('elements', 130.0, drawn_at=120.5, took=0.5) == 0.0


def test_after_the_landing_the_first_full_draw_still_waits_as_long_as_the_last_render_took(monkeypatch):
    """#743, the backlog's B2: the sum's landing forgets when each display was last drawn whole (``land_sum``), so
    the next one had no start to count from and drew at once: under 'two-models', with Elements on show, the
    landing's whole redraw (up to about 2.4 s) was followed at once by the first element batch's. With no start, a
    recent render of the canvas still keeps the window free as long as it took after its end."""
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 1.0)
    w = mcalive.full_wait
    assert w(12.5, None, 12.4, 2.4) == pytest.approx(2.3)            # the landing's 2.4 s redraw ended at 12.4
    assert w(14.8, None, 12.4, 2.4) == 0.0 and w(20.0, None, 12.4, 2.4) == 0.0
    assert w(12.45, None, 12.4, 0.1) == pytest.approx(0.05)          # a short one: as long as it took, no more
    assert w(12.4, None, 12.4) == 0.0                                # its length not known: nothing to keep
    s = mcalive.LiveState([1, 2], elements=(1, 2))
    s.drew_full('elements', 10.0)
    s.land_sum([[1.0]])
    assert s.wait_for_full('elements', 12.5, drawn_at=12.4, took=2.4) == pytest.approx(2.3)
    assert s.wait_for_full('elements', 15.0, drawn_at=12.4, took=2.4) == 0.0


def test_the_route_of_a_batch_in_the_sums_stage():
    """#743, the final review's I1: in the sum's stage only the Fit check (blitted) and the pane draw per batch; the
    Elements page and Element checks are drawn whole only for a batch with an element point, through the throttle;
    a batch of fits alone (XeRay's or the reader's) draws neither whole, and only marks them."""
    r = mcalive.route
    assert r('sum', 'check', fits=True) == ({'elements'}, 'check')
    assert r('sum', 'check', sums=True) == ({'elements', 'pane'}, 'check')
    assert r('sum', 'pane', fits=True) == ({'check', 'elements'}, None)
    assert r('sum', 'pane', sums=True) == ({'check', 'elements'}, 'pane')
    for where in ('elements', 'meta'):
        assert r('sum', where, fits=True)[1] is None             # XeRay's or the reader's fits: nothing drawn whole
        assert r('sum', where, sums=True)[1] is None             # 'two-models': the sum's points alone
        assert r('sum', where, fits=True, sums=True, elements=True)[1] == 'full'
        assert r('sum', where, sums=True, elements=True, wait=0.4)[1] == 'later'
    assert r('sum', 'elements', fits=True)[0] == {'check', 'elements'}    # marked, to be drawn when asked
    assert r('sum', 'meta', sums=True, elements=True)[0] == {'check', 'elements', 'pane'}
    assert r('sum', None, fits=True) == ({'check', 'elements'}, None)


def test_the_route_of_a_batch_in_the_elements_stage():
    """#743 ruling 2 (main man's reading of the owner's m743c, 2026-12-20): the Fit check's (b) shows the newest
    element's fit while the elements come, blitted like the sum's; the other displays as before."""
    r = mcalive.route
    assert r('elements', 'check', elements=True) == ({'elements', 'meta', 'pane'}, 'check')
    assert r('elements', 'pane', elements=True) == ({'check', 'elements', 'meta'}, 'pane')
    assert r('elements', 'elements', elements=True) == ({'check', 'meta', 'pane'}, 'full')
    assert r('elements', 'meta', elements=True, wait=0.2) == ({'check', 'elements', 'pane'}, 'later')
    assert r('elements', 'elements') == (set(), None)
    assert r('elements', 'check') == (set(), None)                # nothing of the elements: nothing drawn


def test_the_panes_artists_are_made_once_then_moved_in_place():
    ax = Figure().add_subplot()
    s = mcalive.LiveState([1, 2, 3])
    pane = mcalive.PaneLive()
    rows = s.rows()
    series = mcalive.pane_series(s, rows, False, {})
    assert [k for k, *_ in series] == ['sum', 'xeray']
    pane.build(ax, rows[:, 0], series)
    made = list(ax.containers)
    assert len(made) == 2 and pane.attached(ax, ['sum', 'xeray']) and not pane.attached(ax, ['sum'])
    s.take([_point(1, 5.0)])
    rows = s.rows()
    pane.update(rows[:, 0], mcalive.pane_series(s, rows, False, {}))
    assert len(ax.containers) == 2 and all(a is b for a, b in zip(ax.containers, made))   # moved, not made again
    y = np.asarray(made[0].lines[0].get_ydata(), float)
    assert np.isnan(y[0]) and y[1] == 5.0
    assert np.allclose(made[0].lines[2][0].get_segments()[1], [[2.0, 4.5], [2.0, 5.5]])
    ax.clear()
    assert not pane.attached(ax, ['sum', 'xeray'])           # a cleared pane is drawn anew


def test_the_pane_autoscales_to_the_error_bars_and_tells_a_users_zoom():
    """#743, the final review's M7: the live pane's autoscale takes the error bars in (``relim`` leaves collections
    out), and a zoom or pan by the user since (the limits differ from those it set) is told, so that it is kept."""
    ax = Figure().add_subplot()
    s = mcalive.LiveState([1, 2, 3])
    s.take([('point', 0, fitlines.LivePoint(0, 'sum', sum=(1.0, 10.0, 1.0, 0.1))),
            ('point', 1, fitlines.LivePoint(1, 'sum', sum=(2.0, 10.0, 2.0, 0.1)))])
    rows = s.rows()
    pane = mcalive.PaneLive()
    pane.build(ax, rows[:, 0], mcalive.pane_series(s, rows, False, {}))
    assert not pane.zoomed(ax)
    pane.autoscale(ax)
    lo, hi = ax.get_ylim()
    assert lo <= -9.0 and hi >= 12.0                          # 1 - 10 and 2 + 10: the bars, not only the points
    assert not pane.zoomed(ax)
    ax.set_ylim(0.5, 2.5)                                     # the user zooms
    assert pane.zoomed(ax)
    pane.build(ax, rows[:, 0], mcalive.pane_series(s, rows, False, {}))
    assert not pane.zoomed(ax)                                # a whole draw: scaled anew


def test_the_newest_elements_point_is_not_moved_by_the_check_fits_and_an_element_without_values_is_not_drawn():
    s = mcalive.LiveState([7, 8, 9], elements=(1, 2))
    assert s.last_el is None
    lp = fitlines.LivePoint(1, 'elements', each={1: (3.0, 0.3), 2: (float('nan'), float('nan'))},
                            combined=(7.0, 0.5), results={}, words={}, total=(6.9, 0.45))
    s.take([('point', 1, lp)])
    s.take([('fit', 2, _Fit()), ('xeray', 0, _Fit())])       # the Fit check's fits move ``last``, not ``last_el``
    assert s.last == 0 and s.last_el == 1
    series = mcalive.pane_series(s, s.rows(), True, {'show_combined': True, 'show_elements': True})
    assert [k for k, *_ in series] == ['sum', 'xeray', 'combined', 'element 1']   # element 2: no finite value


def test_the_elements_data_of_the_points_so_far():
    from lss_core.fitcore import peaks

    def fit(centre, fwhm=0.2):
        return peaks.FitResult([peaks.Peak(centre, 0.01, fwhm, 0.01, 10.0, 0.5, 2.0, 0.1)], np.zeros(1), 0.0, 1.0, 1.2,
                               (4.0, 6.0), 50, True)
    s = mcalive.LiveState([7, 8], elements=(1, 2), axes=([8, 9], [0.01, 0.02], [10.0, 10.0]))
    lp = fitlines.LivePoint(1, 'elements', each={1: (3.0, 0.3), 2: (4.0, 0.4)}, combined=(7.0, 0.5),
                            results={1: fit(5.01), 2: fit(4.99)}, words={1: ['pulled: x (y)'], 2: []},
                            free_sum=fit(5.0), total=(6.9, 0.45), cost=0.2)
    s.take([('point', 1, lp)])
    d = s.elements_data()
    assert d.elements == (1, 2) and np.array_equal(d.frame, [8, 9])
    assert np.isnan(d.combined_I[0]) and d.combined_I[1] == 7.0 and d.total_I[1] == 6.9
    assert d.each[1]['I'][1] == 3.0 and d.each[1]['flag'].tolist() == [1, 0]
    assert d.each[1]['centre_offset'][1] == pytest.approx(0.01) and d.each[2]['summing_cost'][1] == 0.2
    assert d.each[1]['words'][1] == ['pulled: x (y)'] and d.total_results[1] is lp.free_sum
    assert d.method == mcalive.RUNNING_SUM % (0, 2)          # the sum's stage: no sum row taken yet
