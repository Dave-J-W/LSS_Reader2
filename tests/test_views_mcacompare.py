"""#636 §4, task 2: the Compare presets pages D1 to D5 (views.mcacompare), drawn on a bare matplotlib Figure from a
CompareData the test double made (tests/fake_compare.py). No fit is made to draw them."""
import numpy as np
import pytest
from matplotlib.backend_bases import MouseEvent
from matplotlib.figure import Figure

import fake_compare as FC
from lss_core import mcacompare as MC
from lss_core import mcapresets
from views import mcacompare as CV


def _entry(layout):
    """The long text of a page's tooltip, which moved to its Addendum entry (#719): the tooltip is one short sentence
    and a pointer, and the characterisations of the page's caveats read the entry."""
    from lss_core import addendum
    return addendum.cached().entries[layout.key].text

PAGES = (CV.ONE_POINT, CV.ALONG, CV.PARAMS, CV.WARRANTED, CV.VS_COUNTS)


def _draw(layout, st):
    fig = Figure(figsize=(8, 11))
    axes = layout.build(fig)
    layout.draw(axes, st)
    return fig, axes


def _st(cd, **kw):
    st = dict(cmp=cd, waits=False, why='', why_tip='', picked=0, spectra=list(range(cd.P)), xkey='frame',
              xlabel='Frame')
    st.update(kw)
    return st


def _texts(fig):
    return [t.get_text() for ax in fig.axes for t in ax.texts]


def _labelled(fig):
    return [l for ax in fig.axes for l in ax.lines if not l.get_label().startswith('_')]


def _line(ax, label):
    found = [l for l in ax.lines if l.get_label() == label]
    assert len(found) == 1, (label, [l.get_label() for l in ax.lines])
    return found[0]


@pytest.fixture
def cd(monkeypatch):
    return FC.compare_data(monkeypatch)


@pytest.mark.parametrize('layout', PAGES, ids=lambda l: l.name)
def test_each_page_waits_says_none_yet_or_again(layout):
    for st, text in ((dict(waits=True), CV.WAITS_TEXT), (dict(waits=False, cmp=None, why=''), CV.NONE_YET),
                     (dict(waits=False, cmp=None, why='other spectra'), CV.AGAIN), (None, CV.WAITS_TEXT)):
        fig, _axes = _draw(layout, st)
        assert text in _texts(fig) and not _labelled(fig)
    assert len(CV.WAITS_TEXT.split()) <= 5 and MC.WAITS not in CV.WAITS_TEXT


def test_the_titles_name_the_reference_and_the_gaps(monkeypatch):
    cd = FC.compare_data(monkeypatch, fail=(mcapresets.label(mcapresets.built_in('tail'), False),))
    fig, _ = _draw(CV.ALONG, _st(cd))
    title = ' '.join(fig._suptitle.get_text().split())
    assert 'reference: %s' % cd.reference in title and 'failed: %s' % cd.names[1] in title
    cd.comparison.rows[2].failed = 'stopped'
    assert CV.gaps(cd) == 'stopped: 1 of 3 presets not fitted; failed: %s' % cd.names[1]


def test_d1_draws_every_model_the_references_parts_and_one_residual_panel_each(cd):
    fig, axes = _draw(CV.ONE_POINT, _st(cd, picked=2))
    spec = axes['spec']
    for n in cd.names:
        l = _line(spec, n)
        assert l.get_color() == cd.colour(n)
        assert np.allclose(l.get_ydata(), MC.curves(cd, n, 2)['model'])
    ref = cd.reference
    labels = [l.get_label() for l in spec.lines]
    assert '%s: core' % ref in labels and '%s: background' % ref in labels
    assert 'the data (as fitted)' in labels
    for k, n in enumerate(cd.names):
        r = axes['r%d' % k]
        assert r.get_visible() and r.get_title(loc='left').startswith(n + ': χ²/dof')
        assert np.allclose(r.lines[-1].get_ydata(), MC.curves(cd, n, 2)['pearson'])
        assert 'against %s' % ref in r.get_title(loc='left')
    assert not axes['r%d' % len(cd.names)].get_visible()
    assert 'D1 One point: spectrum 3 of 4' in fig._suptitle.get_text()


def test_d1_says_the_held_scatter_is_one_curve(cd):
    fig, axes = _draw(CV.ONE_POINT, _st(cd))
    assert 'elastic and Compton' in _entry(CV.ONE_POINT) and 'not split' in _entry(CV.ONE_POINT)
    cd2 = cd
    cd2.reference = cd.names[2]              # tail-scatter holds the scatter: its part is drawn as one
    fig, axes = _draw(CV.ONE_POINT, _st(cd2))
    assert '%s: held scatter (elastic + Compton)' % cd2.names[2] in [l.get_label() for l in axes['spec'].lines]


def test_one_point_numbers_by_hand(cd):
    text = CV.one_point_numbers(cd, cd.names[1], 0)
    assert text.startswith('χ²/dof 1.1 (1 ± ') and 'lag-1 0.05' in text and 'runs z 0.2 (0 ± 1)' in text
    assert 'area +1.00 %% against %s' % cd.reference in text


def test_d2_draws_the_four_series_and_names_the_reference(cd):
    fig, axes = _draw(CV.ALONG, _st(cd))
    for n in cd.names:
        al = MC.along(cd, n)
        for key in ('vs_ref_pct', 'vs_ref_sigma', 'median_pct'):
            l = _line(axes[key], n)
            assert np.allclose(l.get_ydata(), al[key], equal_nan=True) and l.get_color() == cd.colour(n)
        assert np.allclose(_line(axes['chi2'], n).get_ydata(), al['chi2_dof'])
    assert np.allclose(_line(axes['vs_ref_pct'], cd.reference).get_ydata(), 0.0)
    for key in ('vs_ref_pct', 'vs_ref_sigma'):
        assert cd.reference in axes[key].get_ylabel()
    assert len(axes['vs_ref_sigma'].patches) == 2                      # the ±1 and ±2 bands
    opened = [l for l in axes['area'].lines if l.get_label() == '_nolegend_' and l.get_markerfacecolor() == 'none']
    # every preset with the tail on has it at its bound at point 0 (the double): one open marker each, in its colour
    assert sorted(l.get_color() for l in opened) == sorted(cd.colour(n) for n in cd.names[1:])
    assert all(len(l.get_xdata()) == 1 for l in opened)


def test_d3_draws_a_parameter_only_for_the_presets_that_have_it(cd):
    fig, axes = _draw(CV.PARAMS, _st(cd))
    assert [l.get_label() for l in axes['tail'].lines if not l.get_label().startswith('_')] == list(cd.names[1:])
    assert [l.get_label() for l in axes['elastic'].lines if not l.get_label().startswith('_')] == [cd.names[2]]
    assert np.allclose(_line(axes['centre'], cd.names[0]).get_ydata(), MC.stat(cd, cd.names[0], 'centre'))


def test_d3_says_no_preset_has_a_parameter(monkeypatch):
    cd = FC.compare_data(monkeypatch, ids=('gauss',))
    fig, axes = _draw(CV.PARAMS, _st(cd))
    assert CV.NO_PARAM in [t.get_text() for t in axes['tail'].texts]


def test_d4_draws_the_likelihood_ratio_line_only_for_a_nested_pair(monkeypatch):
    free = mcapresets.built_in('gauss')
    free['line']['tail'] = {'on': True, 'held': False}
    cd = FC.compare_data(monkeypatch, presets=[('G', mcapresets.built_in('gauss')), ('Tail free', free),
                                               ('T', mcapresets.built_in('tail'))])
    fig, axes = _draw(CV.WARRANTED, _st(cd))
    lines = [l for l in axes['dchi2'].lines if l.get_gid() == 'lr line']
    assert len(lines) == 1 and lines[0].get_color() == cd.colour('Tail free')
    assert np.allclose(lines[0].get_ydata(), MC.lr_line(cd, 'Tail free')[0])      # per point: compare's F test
    assert lines[0].get_drawstyle() == 'steps-mid' and 'F test 95 %' in lines[0].get_label()
    d, k = MC.delta(cd, 'T')
    assert np.allclose(_line(axes['dchi2'], 'T').get_ydata(), d) and np.allclose(_line(axes['dk'], 'T').get_ydata(), k)
    assert 'G' not in [l.get_label() for l in axes['dchi2'].lines]         # the reference against itself: not drawn
    assert 'against G' in axes['dchi2'].get_ylabel() and 'adds no fitted parameter' in _entry(CV.WARRANTED)


def test_d5_draws_against_the_lines_top_log_x(cd):
    fig, axes = _draw(CV.VS_COUNTS, _st(cd))
    for n in cd.names:
        assert np.allclose(_line(axes['chi2'], n).get_xdata(), MC.tops(cd, n))
        assert np.allclose(_line(axes['r1'], n).get_ydata(), MC.stat(cd, n, 'r1'))
    assert axes['chi2'].get_xscale() == 'log' and len(axes['chi2'].patches) == 1


def test_hover_gives_compares_words_and_bounds(cd):
    fig, axes = _draw(CV.ALONG, _st(cd))
    fig.canvas.draw()
    ax = axes['vs_ref_pct']
    name, xs, ys = ax._lss_cmp_points[1]
    assert name == cd.names[1]
    px, py = ax.transData.transform((xs[0], ys[0]))
    ev = MouseEvent('motion_notify_event', fig.canvas, px, py)
    text = CV.point_words(axes, _st(cd), ev)
    assert text == '%s, point 1 (frame 1): fake words %s 1; at its bound: tail' % (cd.names[1], cd.names[1])
    far = MouseEvent('motion_notify_event', fig.canvas, px + 200, py + 200)
    assert CV.point_words(axes, _st(cd), far) == ''


# ---- task 3: D6 to D9 -----------------------------------------------------------------------------------------------

LATER = (CV.VS_RATE, CV.SCATTER, CV.HEALTH, CV.SUMMARY)


@pytest.mark.parametrize('layout', LATER, ids=lambda l: l.name)
def test_each_later_page_waits_says_none_yet_or_again(layout):
    for st, text in ((dict(waits=True), CV.WAITS_TEXT), (dict(waits=False, cmp=None, why=''), CV.NONE_YET),
                     (dict(waits=False, cmp=None, why='other spectra'), CV.AGAIN)):
        fig, _axes = _draw(layout, st)
        assert text in _texts(fig) and not _labelled(fig) and not [ax.tables for ax in fig.axes if ax.tables]


def test_d6_draws_the_tail_against_the_summed_rate_and_says_no_law_is_used(cd):
    fig, axes = _draw(CV.VS_RATE, _st(cd))
    l = _line(axes['tail'], cd.names[1])
    order = np.argsort(cd.rates)
    assert np.allclose(l.get_xdata(), cd.rates[order]) and np.allclose(l.get_ydata(), MC.stat(cd, cd.names[1], 'tail'))
    assert cd.names[0] not in [x.get_label() for x in axes['tail'].lines]        # gauss has no tail
    # the laws ship since the sync (fitbench #60), but no count rates reach the fit from the window: none is used
    assert CV.NO_LAW in [t.get_text() for t in axes['law'].texts]
    assert 'laws ship' in _entry(CV.VS_RATE) and 'no input count rates reach' in _entry(CV.VS_RATE)
    assert axes['tail'].get_xlabel() == 'summed rate (Mcps)'


def test_d6_says_no_rate_is_known(monkeypatch):
    cd = FC.compare_data(monkeypatch, rates=False)
    fig, axes = _draw(CV.VS_RATE, _st(cd))
    assert CV.NO_RATE in _texts(fig) and not _labelled(fig)


def test_d7_gives_the_source_in_words_the_point_and_the_sizing_numbers(cd):
    fig, axes = _draw(CV.SCATTER, _st(cd, picked=1))
    ts = cd.names[2]
    s = MC.source(cd, ts)
    # compare keeps no source sum (fitcore's ScatterShape has no x, data or model): no curve, the words instead
    assert CV.NO_SOURCE in [t.get_text() for t in axes['source'].texts] and not axes['sresid'].lines
    # the empty residual panel says why, with no axis labels over nothing
    assert [t.get_text() for t in axes['sresid'].texts] == [CV.NO_RESID]
    assert axes['sresid'].get_ylabel() == '' and axes['sresid'].get_xlabel() == ''
    assert axes['source'].get_title(loc='left') == CV.source_words(ts, s)
    assert 'deviance/dof 1.1' in CV.source_words(ts, s) and 'fake shape words' in CV.source_words(ts, s)
    c = MC.curves(cd, ts, 1)
    assert np.allclose(_line(axes['window'], ts + ': scatter held').get_ydata(), c['held'])
    assert np.allclose(_line(axes['fitdev'], ts).get_ydata(), MC.stat(cd, ts, 'fitdev'))
    assert np.allclose(_line(axes['shift'], ts).get_ydata(), MC.stat(cd, ts, 'shift_kev'))
    assert 'sizing window' in _entry(CV.SCATTER) and 'family' in _entry(CV.SCATTER)


def test_d7_says_no_preset_holds_the_scatter(monkeypatch):
    cd = FC.compare_data(monkeypatch, ids=('gauss', 'tail'))
    fig, axes = _draw(CV.SCATTER, _st(cd))
    assert CV.NO_SCATTER in _texts(fig)


def _cells(ax):
    t = ax.tables[0]
    cells = t.get_celld()
    nrow = 1 + max(r for r, _c in cells)
    ncol = 1 + max(c for _r, c in cells)
    return [[cells[(r, c)].get_text().get_text() if (r, c) in cells else None for c in range(-1, ncol)]
            for r in range(nrow)]


def test_d8_is_one_table_row_per_preset(monkeypatch):
    cd = FC.compare_data(monkeypatch, fail=(mcapresets.label(mcapresets.built_in('tail'), False),))
    fig, axes = _draw(CV.HEALTH, _st(cd))
    rows = _cells(axes['table'])
    assert rows[0][1:] == list(MC.HEALTH_HEADS) + ['failed']
    h = MC.health_rows(cd)
    assert [r[0] for r in rows[1:]] == list(cd.names)
    assert rows[1][1] == str(h[0]['at_bound']) and rows[2][-1] == 'ValueError: a test failure'
    t = axes['table'].tables[0]
    assert t.get_celld()[(1, -1)].get_text().get_color() == cd.colour(cd.names[0])


def test_d9_is_one_table_row_per_preset_with_compares_advice(cd):
    fig, axes = _draw(CV.SUMMARY, _st(cd))
    rows = _cells(axes['table'])
    assert rows[0][1:] == list(MC.SUMMARY_HEADS) + ['QAIC', 'advice']
    s = MC.summary_rows(cd)
    assert [r[0] for r in rows[1:]] == list(cd.names)
    assert rows[2][1] == '%+.3g' % s[1]['area_vs_ref_pct'] and rows[2][2] == '%.3g' % s[1]['chi2_dof']
    assert rows[1][-1] == 'reference, recommended' and rows[2][-1] == ''
    assert "the test double recommends the reference" in fig._suptitle.get_text()


def test_the_nine_pages_and_the_tooltips():
    assert [p.name for p in CV.COMPARE] == [
        'D1 One point', 'D2 Along the scan', 'D3 Parameters along the scan', 'D4 Is the extra component warranted?',
        'D5 Misfit against counts', 'D6 Shape against rate', 'D7 The scatter held', 'D8 Fit health',
        'D9 Summary table']
    assert all(p.tip for p in CV.COMPARE) and [p for p in CV.COMPARE if p.pick_tip] == [CV.ONE_POINT, CV.SCATTER]
    assert CV.HOVER == (CV.ALONG, CV.PARAMS, CV.VS_COUNTS, CV.VS_RATE)
    assert CV.NAME == 'Compare presets'
    from lss_core import addendum
    from views import addendumtip
    book = addendum.cached()
    for p in CV.COMPARE:               # #719: a page's tooltip is one short sentence, then the pointer to its own entry
        assert p.key in book.entries and not addendum.too_long(p.tip), p.name
        assert p.item_tip() == p.tip + addendumtip.SEP + addendum.pointer(book.entries[p.key], book), p.name
    assert len({p.key for p in CV.COMPARE}) == 9
    import mcacheck
    assert mcacheck.Layout('x', None, None, 'Short.').item_tip() == 'Short.'      # no entry: the tip alone
    card = addendum.cached().entries[CV.TAB_KEY].text         # the long tab tooltip moved to its entry
    for words in ('compare areas, not centres', 'beam energies', 'below the edge', 'family', 'count-rate laws ship',
                  '#631', MC.WAITS, 'kept in memory'):
        assert words in card, words
    for tip in (CV.PICK_TIP, CV.LIST_TIP, CV.REF_TIP, CV.BUTTON_TIP, CV.BUTTON_NEEDS, CV.BUTTON_STOP, CV.EXPORT_TIP,
                CV.SELECTOR_TIP):
        assert tip and not addendum.too_long(tip), tip
    assert '%d' in CV.BUTTON_PICKS and 'preset compare' in addendum.cached().entries['mca.compare-export'].text
    # the card's entry says both views' words: the main window's "To workbook" and status bar, the layout's neither
    assert 'To workbook" saves D9\'s table' in card and 'nothing of the comparison is saved' in card
    compare_entry = addendum.cached().entries['exp.fluo.presets-compare'].text
    assert 'the progress is in the status bar' in compare_entry and 'status line saying when it lands' in compare_entry
    # the layout's own short texts promise neither (it has no "To workbook" and no status bar)
    from expgui import fluo
    for short in (fluo.COMPARE_ON, fluo.COMPARE_NEEDS):
        assert 'To workbook' not in short and 'status bar' not in short, short
    assert 'Per element' in card and 'Stop comparing' in CV.BUTTON_TIP
    # the stale words both views use
    assert CV.stale_why() == CV.STALE and CV.stale_why('x') == CV.STALE + ': x'
    assert CV.stale_tip('x') == 'The comparison kept is not of the spectra on show: x. Press "Compare" again for ' \
                                'these spectra.'
    assert CV.SELECTOR_FIT_LINES == "Fit lines' fits"
