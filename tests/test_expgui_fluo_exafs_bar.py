"""#558: EXAFS' bar the user drags to leave out doubtful points (the owner, on #531, the EXAFS study: "allow user to
drag a bar to exclude doubtful data points"), on the Experiment layout's Fluorescence › Reduce & fit page. The
curve is cut again where the bar is let go without reading the scans (FluoModel.recut, the core's
ExafsResult.recut), and must equal what a fresh Experiment.exafs gives at that level and cut, and what its saved
recipe remakes. Synthetic data only: a scan whose monitor drifts to 0.60 of the beam over its last 6 points."""
import traceback

import numpy as np
import pytest
from matplotlib.backend_bases import MouseEvent

from expgui import fluo as F
from lss_core import exafs as ex
from lss_core import live, preferences, workbook
from lss_core.experiment import Experiment

from test_exafs import BOX, _write_witness
from test_expgui_fluo import _settle, _window


def _page(qapp, tmp_path, drift=6, **settings):
    """(window, model, page, spec, scans): the witness scan on Fluorescence › Reduce & fit, reduced with the box
    ``BOX`` and the settings given."""
    spec = _write_witness(str(tmp_path / 'data'), drift=drift)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    m = w.models['fluorescence']
    page = w.pages[('fluorescence', 'reduce')]
    w.goto('fluorescence', 'reduce')
    m.settings.update(exafs_window=BOX, **settings)
    m.select([1])
    _settle(qapp, m)
    assert m.error is None, m.error
    assert m.result.mode == 'exafs' and m.result.exafs is not None
    return w, m, page, spec


class _Run(int):
    """One reduction the model ran: equal to 1, so ``calls == [1]`` reads as before, and shown with the stack of the
    ``reduce()`` that started it, so that a failing ``calls == []`` names its caller (#757)."""

    def __new__(cls, origin):
        run = super().__new__(cls, 1)
        run.origin = origin
        return run

    def __repr__(self):
        return '<a reduction, its reduce() called from:\n%s>' % self.origin


def _recut_sees(m):
    """Which of ``FluoModel.recut``'s conditions for cutting in place fail, as recut will see them: after its
    ``follow_monitor_doubt``, so with the preference's monitor rule as it reads now (computed here, not written).
    Empty when recut will cut in place. A failing one is named, with the settings that differ from those the result
    was made with (#757: CI saw a level change reduce once, after #763, and it could not be repeated here)."""
    from lss_core import preferences
    r = m.result
    e = getattr(r, 'exafs', None)
    out = [name for name, bad in (
        ('no result', r is None), ('mode %r' % getattr(r, 'mode', None), r is not None and r.mode != 'exafs'),
        ('no EXAFS result', r is not None and e is None), ('merged', bool(getattr(e, 'merged', False))),
        ('no doubt report', e is not None and e.doubt is None), ('a run in flight', bool(m.running)),
        ('no made_settings', m.made_settings is None)) if bad]
    st = dict(m.settings)
    if m.MONITOR_DOUBT:
        st['monitor_doubt'] = preferences.monitor_doubt()
    if m.made_with != (tuple(m.scans), m.settings_key(st)):
        made = dict(m.made_with[1]) if m.made_with else {}
        now = dict(m.settings_key(st))
        diff = sorted(k for k in set(made) | set(now) if made.get(k) != now.get(k))
        out.append('not current: scans %s, made with %s; settings differing: %s'
                   % (list(m.scans), list(m.made_with[0]) if m.made_with else None,
                      '; '.join('%s made %s, now %s' % (k, made.get(k), now.get(k)) for k in diff) or 'none'))
    return out


def _spy(monkeypatch, m):
    """A counter of the reductions the model ``m`` runs (its ``job``, in its worker thread), each with where its
    ``reduce()`` was called. Only ``m``'s: until #757 this spied on the module's fluo_job, which counted every
    Fluorescence model's reductions in the process. CI once saw one run too many, after other tests in the same
    process, and the run could not be traced. A reduction started inside ``recut`` also says which of recut's
    conditions for cutting in place failed (``_recut_sees``, taken as recut began)."""
    calls, origins, recuts = [], [], []
    real_reduce, real_job, real_recut = m.reduce, m.job, m.recut

    def recut(*a, **k):
        recuts.append(_recut_sees(m))
        try:
            return real_recut(*a, **k)
        finally:
            recuts.pop()

    def reduce(*a, **k):
        where = ''.join(traceback.format_stack(limit=12)[:-1])
        if recuts:
            where += 'inside recut, which could not cut in place: %s\n' % ('; '.join(recuts[-1]) or
                                                                          'every condition held as it began')
        origins.append(where)
        return real_reduce(*a, **k)

    def job(*a, **k):
        calls.append(_Run(origins[-1] if origins else 'no reduce() seen'))
        return real_job(*a, **k)
    monkeypatch.setattr(m, 'recut', recut)
    monkeypatch.setattr(m, 'reduce', reduce)
    monkeypatch.setattr(m, 'job', job)
    return calls


def _fresh(spec, m, level, cut):
    st = m.made_settings
    return Experiment(spec).exafs([1], window=BOX, fitted=False, channels=st.get('channels'),
                                  monitor=st.get('monitor'), monitor_gain=st.get('monitor_gain'),
                                  absorbers=st.get('absorbers'), errors=st.get('errors'),
                                  monitor_doubt=st.get('monitor_doubt'), monc_level=level, drift_cut=cut)


def _event(page, kind, pct, x_ev=None):
    """A mouse event of the doubt card at drift ``pct`` (per cent), drawn first so that its layout is final."""
    page.canDoubt.draw()
    page.canDoubt.draw()          # constrained layout settles on the second
    ax = page.axDoubt
    x0, x1 = ax.get_xlim()
    px, py = ax.transData.transform((x0 + 0.5 * (x1 - x0) if x_ev is None else x_ev, pct))
    ev = MouseEvent('button_%s_event' % kind if kind != 'move' else 'motion_notify_event', page.canDoubt, px, py,
                    button=1)
    return ev


def _drag(page, from_pct, to_pct):
    """Press on the bar at ``from_pct``, move to ``to_pct``, release there, through the canvas' own callbacks."""
    cb = page.canDoubt.callbacks
    cb.process('button_press_event', _event(page, 'press', from_pct))
    assert page.drag is not None
    mid = _event(page, 'move', to_pct)
    cb.process('motion_notify_event', mid)
    cb.process('button_release_event', _event(page, 'release', to_pct))


def _drawn_points(page):
    return sum(len(ln.get_xdata()) for ln in page.figMu.axes[0].lines)


def test_the_card_draws_the_bar_at_the_level_s_cut_and_a_level_change_does_not_reduce(qapp, recorder, tmp_path,
                                                                                    monkeypatch):
    w, m, page, spec = _page(qapp, tmp_path)
    try:
        calls = _spy(monkeypatch, m)
        assert page.findChild(type(page.doubtResetButton), 'fluoExafsDoubtResetButton') is page.doubtResetButton
        assert page.canDoubt.parent().objectName() == 'fluoExafsDoubtCard'
        # the default level is 1 (the preference): no drift test, the bar dashed and grey at the settings' 0.10
        assert m.result.exafs.level == 1 and m.settings['monc_level'] is None
        assert page.levelCombo.currentIndex() == 0 and page.levelCombo.itemText(0) == 'Preference (level 1)'
        assert page.axDoubt is not None and len(page.bar_lines) == 2
        assert [round(float(ln.get_ydata()[0]), 6) for ln in page.bar_lines] == [10.0, -10.0]
        assert all(ln.get_linestyle() == '--' for ln in page.bar_lines)
        assert page.doubtCutLabel.text().startswith('drift test off: drag the bar to set a cut')
        n1 = len(m.result.exafs.rows)
        assert 20 < n1 <= 32 and 'S# 1' in [t.get_text() for t in page.axDoubt.get_legend().get_texts()]
        # level 2: the bar at its cut, 10 %, and the six drifting points' worth of rows left out, no reduce
        assert _recut_sees(m) == []                  # #757: a reduce below is then the level change's own
        page.levelCombo.setCurrentIndex(page.levelCombo.findData(2))
        _settle(qapp, m)
        assert calls == [] and m.settings['monc_level'] == 2 and m.current()
        assert m.result.exafs.level == 2 and len(m.result.exafs.rows) < n1
        assert [round(float(ln.get_ydata()[0]), 6) for ln in page.bar_lines] == [10.0, -10.0]
        assert all(ln.get_linestyle() == '-' for ln in page.bar_lines)
        assert page.doubtCutLabel.text() == "level 2's cut ±10 %"
        texts = [t.get_text() for t in page.axDoubt.get_legend().get_texts()]
        assert any(t.startswith('left out: drift') for t in texts), texts
        want = _fresh(spec, m, 2, None)
        np.testing.assert_array_equal(m.result.exafs.rows, want.rows)
        assert m.result.exafs.notes == want.notes
        # level 3: its own cut, 5 %
        page.levelCombo.setCurrentIndex(page.levelCombo.findData(3))
        assert calls == [] and page.doubtCutLabel.text() == "level 3's cut ±5 %"
        assert [round(float(ln.get_ydata()[0]), 6) for ln in page.bar_lines] == [5.0, -5.0]
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_drag_leaves_out_more_points_without_a_reduce_and_equals_the_core(qapp, recorder, tmp_path,
                                                                           monkeypatch):
    w, m, page, spec = _page(qapp, tmp_path, monc_level=2)
    try:
        calls = _spy(monkeypatch, m)
        wb = workbook.Workbook(m.workbook_path())
        saved_before = len(wb.results('exafs'))
        before = m.result.exafs
        n0, drawn0 = len(before.rows), _drawn_points(page)
        assert _recut_sees(m) == []                  # #757: a reduce below is then the drag's own
        cb = page.canDoubt.callbacks
        cb.process('button_press_event', _event(page, 'press', 10.0))
        assert page.drag is not None
        cb.process('motion_notify_event', _event(page, 'move', 3.0))
        # while dragging: the plots follow, nothing is reduced, set or saved
        dragged = page.drag['cut']
        assert dragged == pytest.approx(0.03, abs=7e-3)         # the mouse's pixel grid: about 0.6 % a pixel here
        assert _drawn_points(page) < drawn0
        assert [float(ln.get_ydata()[0]) for ln in page.bar_lines] == pytest.approx([100 * dragged, -100 * dragged])
        assert m.result.exafs is before and m.settings['drift_cut'] is None and calls == []
        assert len(workbook.Workbook(m.workbook_path()).results('exafs')) == saved_before
        shown = m.result
        assert not m.running and m.current()                         # nothing in flight or stale before the release
        cb.process('button_release_event', _event(page, 'release', 3.0))
        assert m.result is shown and not m.running                   # cut in place at once (FluoModel.recut)
        _settle(qapp, m)
        assert page.drag is None and calls == []                     # no reduce, on release either
        cut = m.settings['drift_cut']
        assert cut == pytest.approx(dragged) and m.current()
        assert m.result.exafs is not before and len(m.result.exafs.rows) < n0 and m.result.exafs.drift_cut == cut
        assert page.doubtCutLabel.text() == 'drift cut ±%.3g %% (dragged)' % (100 * cut)
        assert page.doubtResetButton.isEnabled()
        want = _fresh(spec, m, 2, m.settings['drift_cut'])
        np.testing.assert_array_equal(m.result.exafs.rows, want.rows)
        assert m.result.exafs.notes == want.notes
        # the saved version (once) and the recipe that remakes exactly these rows
        assert len(workbook.Workbook(m.workbook_path()).results('exafs')) == saved_before + 1
        assert 'monc_level=2' in m.result.recipe and 'drift_cut=%r' % cut in m.result.recipe
        _call, res, _used, _pts = live.remake(m.result.recipe, [1], Experiment(spec))
        np.testing.assert_array_equal(res.rows, m.result.exafs.rows)
        assert m.save_settings() is m.made_settings and m.made_settings['drift_cut'] == m.settings['drift_cut']
        assert page.saveButton.isEnabled()
        # a press that does not move the bar changes nothing
        cb.process('button_press_event', _event(page, 'press', 3.0))
        cb.process('button_release_event', _event(page, 'release', 3.0))
        assert m.settings['drift_cut'] == pytest.approx(cut) and calls == []
        # a press far from the bar does not take it
        cb.process('button_press_event', _event(page, 'press', 7.0))
        assert page.drag is None
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_drag_at_level_1_turns_the_drift_test_on_and_the_cut_is_clamped(qapp, recorder, tmp_path, monkeypatch):
    w, m, page, spec = _page(qapp, tmp_path)
    try:
        calls = _spy(monkeypatch, m)
        n0 = len(m.result.exafs.rows)
        assert _recut_sees(m) == []                  # #757: a reduce below is then the drag's own
        _drag(page, 10.0, 5.0)
        _settle(qapp, m)
        assert calls == [] and m.settings['monc_level'] is None and m.settings['drift_cut'] == pytest.approx(0.05, abs=7e-3)
        assert m.result.exafs.level == 1 and len(m.result.exafs.rows) < n0
        assert all(ln.get_linestyle() == '-' for ln in page.bar_lines)
        want = _fresh(spec, m, None, m.settings['drift_cut'])
        np.testing.assert_array_equal(m.result.exafs.rows, want.rows)
        # dragged to 0: clamped at 0.005 (0.5 %), as the core's cut cannot be 0
        _drag(page, 5.0, 0.0)
        _settle(qapp, m)
        assert m.settings['drift_cut'] == pytest.approx(0.005) and calls == []
        assert page.doubtCutLabel.text() == 'drift cut ±0.5 % (dragged)'
    finally:
        w.close()
    assert recorder.exceptions == []


def test_reset_brings_the_level_s_own_cut_back(qapp, recorder, tmp_path, monkeypatch):
    w, m, page, spec = _page(qapp, tmp_path, monc_level=2)
    try:
        calls = _spy(monkeypatch, m)
        level_rows = np.array(m.result.exafs.rows)
        assert not page.doubtResetButton.isEnabled()
        assert _recut_sees(m) == []                  # #757: a reduce below is then the drag's or the reset's own
        _drag(page, 10.0, 3.0)
        _settle(qapp, m)
        assert m.settings['drift_cut'] is not None and page.doubtResetButton.isEnabled()
        page.doubtResetButton.click()
        _settle(qapp, m)
        assert m.settings['drift_cut'] is None and m.made_settings['drift_cut'] is None and calls == []
        assert m.current() and m.result.exafs.drift_cut is None
        np.testing.assert_array_equal(m.result.exafs.rows, level_rows)
        assert 'drift_cut' not in m.result.recipe and 'monc_level=2' in m.result.recipe
        assert page.doubtCutLabel.text() == "level 2's cut ±10 %" and not page.doubtResetButton.isEnabled()
        _call, res, _used, _pts = live.remake(m.result.recipe, [1], Experiment(spec))
        np.testing.assert_array_equal(res.rows, level_rows)
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_level_change_equals_the_core_and_its_recipe_remakes_it(qapp, recorder, tmp_path, monkeypatch):
    w, m, page, spec = _page(qapp, tmp_path)
    try:
        calls = _spy(monkeypatch, m)
        assert _recut_sees(m) == []                  # #757: a reduce below is then a level change's own
        for level in (0, 3, 2, 1):
            page.levelCombo.setCurrentIndex(page.levelCombo.findData(level))
            _settle(qapp, m)
            assert m.current() and m.result.exafs.level == level
            want = _fresh(spec, m, level, None)
            np.testing.assert_array_equal(m.result.exafs.rows, want.rows)
            assert m.result.exafs.notes == want.notes
            _call, res, _used, _pts = live.remake(m.result.recipe, [1], Experiment(spec))
            np.testing.assert_array_equal(res.rows, m.result.exafs.rows)
            assert 'monc_level=%d' % level in m.result.recipe
        assert calls == []
        assert sorted(ex.MONC_LEVELS) == [0, 1, 2, 3]
        # back to the preference item: monc_level None again, and the recipe at the defaults names neither key
        page.levelCombo.setCurrentIndex(0)
        _settle(qapp, m)
        assert m.settings['monc_level'] is None and calls == []
        assert 'monc_level' not in m.result.recipe and 'drift_cut' not in m.result.recipe
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_recipe_at_the_defaults_names_neither_the_level_nor_the_cut(qapp, recorder, tmp_path):
    w, m, page, spec = _page(qapp, tmp_path)
    try:
        assert 'monc_level' not in m.result.recipe and 'drift_cut' not in m.result.recipe
        assert m.result.recipe == ex.script_line([1], BOX, fitted=False, **F.exafs_kwargs(m.made_settings))
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_preference_item_follows_the_preference_s_level(qapp, recorder, tmp_path):
    saved = preferences.load()
    try:
        preferences.save(dict(saved, monitor_doubt={'level': 2}))
        w, m, page, spec = _page(qapp, tmp_path)
        try:
            assert page.levelCombo.itemText(0) == 'Preference (level 2)'
            assert [page.levelCombo.itemText(i) for i in range(1, 5)] == ['0 none', '1 steps', '2 drifts',
                                                                          '3 strict']
            assert m.result.exafs.level == 2 and m.settings['monc_level'] is None
            assert [round(float(ln.get_ydata()[0]), 6) for ln in page.bar_lines] == [10.0, -10.0]
            assert page.doubtCutLabel.text() == "level 2's cut ±10 %"
            # the preference moves: the next cut follows it (the rule is read again, as a reduce reads it), and
            # the result, no longer made with the settings on show, is reduced again rather than cut in place
            preferences.save(dict(saved, monitor_doubt={'level': 3}))
            page.levelCombo.setCurrentIndex(page.levelCombo.findData(1))
            _settle(qapp, m)
            assert m.result.exafs.level == 1 and m.current()
            assert m.made_settings['monitor_doubt']['level'] == 3
            page.sync()
            assert page.levelCombo.itemText(0) == 'Preference (level 3)'
        finally:
            w.close()
    finally:
        preferences.save(saved)
    assert recorder.exceptions == []


def test_a_cut_after_the_preference_moved_reduces_once_even_with_nothing_else_changed(qapp, recorder, tmp_path,
                                                                                       monkeypatch):
    """#558 review: the bar let go where it started, after the preference moved. The recut reads the preference
    first, so change() sees no difference; the model reduces anyway, once, rather than leave the page stale."""
    saved = preferences.load()
    try:
        preferences.save(dict(saved, monitor_doubt={'level': 2}))
        w, m, page, spec = _page(qapp, tmp_path)
        try:
            calls = _spy(monkeypatch, m)
            assert m.result.exafs.level == 2 and m.current()
            preferences.save(dict(saved, monitor_doubt={'level': 3}))
            assert m.recut(None, None) is False
            _settle(qapp, m)
            assert calls == [1] and m.current() and m.result.exafs.level == 3
        finally:
            w.close()
    finally:
        preferences.save(saved)
    assert recorder.exceptions == []


def test_another_series_starts_at_its_level_s_own_cut(qapp, recorder, tmp_path, monkeypatch):
    """#558 review: a dragged cut belongs to the series it was dragged on; the level chosen stays."""
    w, m, page, spec = _page(qapp, tmp_path, monc_level=2)
    try:
        _drag(page, 10.0, 3.0)
        _settle(qapp, m)
        assert m.settings['drift_cut'] is not None
        m.select([])
        assert m.settings['drift_cut'] is None and m.settings['monc_level'] == 2
        m.select([1])
        _settle(qapp, m)
        assert m.current() and m.result.exafs.drift_cut is None and m.result.exafs.level == 2
        assert page.doubtCutLabel.text() == "level 2's cut ±10 %"
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_merged_result_is_reduced_again_not_cut(qapp, recorder, tmp_path, monkeypatch):
    """The model's fallback: where the result cannot be cut again, ``change`` reduces with the new level."""
    w, m, page, spec = _page(qapp, tmp_path)
    try:
        calls = _spy(monkeypatch, m)
        m.result.exafs = m.result.exafs.merge()
        assert m.recut(2, None) is False
        _settle(qapp, m)
        assert calls == [1] and m.result.exafs.level == 2 and not m.result.exafs.merged and m.current()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_spy_names_why_recut_could_not_cut_in_place(qapp, recorder, tmp_path, monkeypatch):
    """#757: ``_recut_sees`` names each of recut's conditions for cutting in place that fails, and a reduction
    started inside recut carries it, so that a failing ``calls == []`` says which one held. Here the monitor rule's
    preference moves after the reduce (the case recut reads first), and a run is said to be in flight."""
    saved = preferences.load()
    try:
        w, m, page, spec = _page(qapp, tmp_path)
        try:
            calls = _spy(monkeypatch, m)
            assert _recut_sees(m) == []
            preferences.save(dict(saved, monitor_doubt={'level': 3}))
            seen = _recut_sees(m)
            assert len(seen) == 1 and seen[0].startswith('not current: scans [1], made with [1]; settings differing: '
                                                         'monitor_doubt made '), seen
            assert "'level': 1" in seen[0] and "now {'level': 3" in seen[0], seen
            monkeypatch.setattr(m, 'running', True)
            assert _recut_sees(m)[0] == 'a run in flight'
            monkeypatch.setattr(m, 'running', False)
            assert m.recut(2, None) is False
            _settle(qapp, m)
            assert calls == [1] and m.current() and m.result.exafs.level == 2
            assert 'inside recut, which could not cut in place: not current: ' in calls[0].origin
            assert 'monitor_doubt made ' in calls[0].origin
        finally:
            w.close()
    finally:
        preferences.save(saved)
    assert recorder.exceptions == []
