"""Several peaks and the family's lines in the per-element fit (lss_core/fitcore/elements.py, ``ElementsOptions.peaks``,
``family_lines``, ``family``, ``family_ratios``; LSS_Reader2 #739 step 4 of the one engine, the owner 2026-12-17: "every
option should combine with every other, one engine"). Known truth, drawn the way the model draws its lines (a Gaussian
per group the detector cannot part, at the group's intensity-weighted energy, of the detector model's width there):

- Cu K under a 10 keV beam, its Kbeta group inside the window at the line table's ratio to Kalpha (the plan's
  acceptance test, #739 comment 7828410255: "the area of Kalpha is unbiased (pull mean within +-0.1) and the ratio held
  equals the table's"; the +-0.1 over 800 pulls is the slow test, run nightly);
- La L under a 6.1 keV beam, its Lbeta1 just beyond the window's edge (#365's case, Fit lines' 'edge');
- a peak of another element in the window (``peaks='series'``);
- test_scatter.py's edge scan (Zn K, its Kbeta under the scatter peak), the window widened to take Kbeta in, with the
  scatter held and the tail, on the sum and each element (the generator draws Kbeta at 17/151 of Kalpha, not the
  table's ratio, so the ratio is fitted free there)."""
import math
from dataclasses import replace

import numpy as np
import pytest

from lss_core.fitcore import compare as C
from lss_core.fitcore import elements as E
from lss_core.fitcore import fluorescence as fl
from lss_core.fitcore import peaks
from lss_core.fitcore import presets as P
from lss_core.fitcore.fluorescence import detector_fwhm, family_rows

DX = 0.01
SHARES = (0.40, 0.35, 0.25)


def groups(family, beam, main, other):
    """(energy, intensity) of the line's group (``main``: the names of its lines) and of one other group
    (``other``), from the line table, written out apart from the code."""
    rows = family_rows(family, beam)

    def one(names):
        got = [(e, i) for n, e, i in rows if n in names]
        i = sum(i for _, i in got)
        return sum(e * i for e, i in got) / i, i
    return one(main), one(other)


CU_A, CU_B = groups('Cu K', 10.0, ('Ka1', 'Ka2'), ('Kb1', 'Kb3'))
CU_RATIO = CU_B[1] / CU_A[1]
LA_A, LA_B = groups('La L', 6.1, ('La1', 'La2'), ('Lb1',))
LA_RATIO = LA_B[1] / LA_A[1]


def gauss(x, c, w):
    s = w / math.sqrt(8 * math.log(2))
    return np.exp(-0.5 * ((x - c) / s) ** 2) / (s * math.sqrt(2 * math.pi))


def series(x, lines, seed=0, n=8, counts=40000.0, bg=(30.0, -8.0)):
    """n points of three elements (``SHARES``): the line's area rising from 0.3 to 1.2 of ``counts`` (in counts),
    ``lines`` [(keV, area relative to the line's)] each a Gaussian of the detector's width there, on a straight
    background. Returns (spectra, total, the line's true area per point, in the fit's units)."""
    rng = np.random.default_rng(seed)
    u = (x - x.mean()) / (x.max() - x.mean())
    spectra = [[] for _ in SHARES]
    total, truth = [], []
    shape = sum(r * gauss(x, c, detector_fwhm(c)) for c, r in lines)
    for k in range(n):
        a = counts * (0.3 + k / n)
        ys, vs = 0.0, 0.0
        for e, sh in enumerate(SHARES):
            mu = sh * (a * DX * shape + bg[0] + bg[1] * u)
            c = rng.poisson(mu).astype(float)
            s = np.sqrt(np.maximum(c, 1.0))
            spectra[e].append(np.column_stack([x, c, s]))
            ys, vs = ys + c, vs + s ** 2
        total.append(np.column_stack([x, ys, np.sqrt(vs)]))
        truth.append(a * DX)
    return spectra, total, np.array(truth)


X_CU = np.round(np.arange(7.40, 9.30 + 1e-9, DX), 4)
CU_LINES = [(CU_A[0], 1.0), (CU_B[0], CU_RATIO)]


def cu_options(n, box=(7.40, 9.30), **kw):
    return E.ElementsOptions(line_options=peaks.FitOptions(x_range=box, centres=(CU_A[0],), n_peaks=1),
                             strip_escapes=False, beam_kev=[10.0] * n, **kw)


def pulls(fit, truth):
    """The combined's and the sum's pulls, (area - truth) / error, at every point."""
    ca = np.array([c['area'] for c in fit.combined])
    ce = np.array([c['area_err'] for c in fit.combined])
    ta = np.array([q.peaks[0].area for q in fit.total])
    te = np.array([q.peaks[0].area_err for q in fit.total])
    return (ca - truth) / ce, (ta - truth) / te


def many(n_series, lines=CU_LINES, x=X_CU, opt=cu_options, **kw):
    pc, pt = [], []
    for seed in range(n_series):
        d = series(x, lines, seed=seed)
        f = E.fit_elements(d[0], d[1], opt(len(d[1]), **kw))
        a, b = pulls(f, d[2])
        pc += list(a)
        pt += list(b)
    return np.array(pc), np.array(pt), f


@pytest.fixture(scope='module')
def cu():
    return series(X_CU, CU_LINES, seed=11)


def test_the_defaults_are_todays_fit_and_a_family_that_cannot_be_placed_changes_nothing(cu):
    """'line' and 'none' are today's fit; the family's lines asked where they cannot be placed (no beam energy, no
    line asked for, a family with no line under the beam) are left out with a note, and the fit is the default's to
    the bit. A fit never refuses."""
    sp, tot, _ = cu
    base = E.fit_elements(sp, tot, cu_options(len(tot)))
    same = E.fit_elements(sp, tot, cu_options(len(tot), peaks='line', family_lines='none', family_ratios='table'))
    assert [c['area'] for c in base.combined] == [c['area'] for c in same.combined]
    assert all(len(q.peaks) == 1 for q in base.total) and "family's lines" not in base.method
    for kw, why in ((dict(beam_kev=None), 'no beam energy given'),
                    (dict(line_options=peaks.FitOptions(x_range=(7.4, 9.3), n_peaks=1)), 'no line asked for'),
                    (dict(family='Pb L'), 'has no line under the beam')):
        opt = replace(cu_options(len(tot), family_lines='window', family='Cu K'), **kw).check()
        got = E.fit_elements(sp, tot, opt)
        assert why in got.notes, got.notes
        ref = base if 'line_options' not in kw else E.fit_elements(sp, tot, replace(cu_options(len(tot)), **kw))
        assert [c['area'] for c in got.combined] == [c['area'] for c in ref.combined]


def test_kalpha_is_unbiased_with_kbeta_held_at_the_tables_ratio_and_not_without_it():
    """Kbeta in the window at the table's ratio: fitted beside the line at that ratio, the combined's and the sum's
    pull means are near 0 (6 series of 8 points: within +-0.45, 3 standard errors; the +-0.1 of the plan is the slow
    test's) and their spreads near 1; left to the background (the default) they are off by more than 2. The ratio held
    is the table's to the bit, at every point, on the sum and each element."""
    pc, pt, f = many(6, family_lines='window', family='Cu K')
    assert abs(pc.mean()) < 0.45 and abs(pt.mean()) < 0.45, (pc.mean(), pt.mean())
    assert 0.8 < pc.std() < 1.25 and 0.8 < pt.std() < 1.25, (pc.std(), pt.std())
    for rs in [f.total] + f.each:
        for r in rs:
            assert len(r.peaks) == 2
            assert r.peaks[1].area / r.peaks[0].area == pytest.approx(CU_RATIO, rel=1e-9)
            assert r.peaks[1].centre - r.peaks[0].centre == pytest.approx(CU_B[0] - CU_A[0], abs=1e-12)
            assert r.peaks[1].fwhm / r.peaks[0].fwhm == pytest.approx(detector_fwhm(CU_B[0]) / detector_fwhm(CU_A[0]),
                                                                      rel=1e-12)
    assert "the family's lines: Cu K's Kb1, held at the line table's ratios to the line" in f.method
    pc0, pt0, f0 = many(3)
    assert pc0.mean() < -2 and pt0.mean() < -2, (pc0.mean(), pt0.mean())


@pytest.mark.slow
def test_the_plans_acceptance_kalpha_pull_mean_within_a_tenth():
    """The plan's acceptance test over 100 series of 8 points (800 pulls; the pull mean's standard error 0.035):
    held at the table's ratio, and with each group's height free, the combined's and the sum's pull means within
    +-0.1 and their spreads within 0.9 to 1.15."""
    for kw in (dict(family_lines='window', family='Cu K'),
               dict(family_lines='window', family='Cu K', family_ratios='free')):
        pc, pt, _ = many(100, **kw)
        assert abs(pc.mean()) <= 0.1 and abs(pt.mean()) <= 0.1, (kw, pc.mean(), pt.mean())
        assert 0.9 < pc.std() < 1.15 and 0.9 < pt.std() < 1.15, (kw, pc.std(), pt.std())


def test_free_and_one_scale_ratios_find_the_tables_ratio_again(cu):
    """With one group, one scale on the table's ratio is the group's own height: the same areas; both find the ratio
    drawn (the table's) within 3 of its errors at the strongest points."""
    sp, tot, truth = cu
    free = E.fit_elements(sp, tot, cu_options(len(tot), family_lines='window', family='Cu K', family_ratios='free'))
    grp = E.fit_elements(sp, tot, cu_options(len(tot), family_lines='window', family='Cu K', family_ratios='group'))
    np.testing.assert_allclose([c['area'] for c in free.combined], [c['area'] for c in grp.combined], rtol=1e-6)
    for r in free.total[-3:]:
        ratio = r.peaks[1].area / r.peaks[0].area
        err = ratio * math.hypot(r.peaks[1].area_err / r.peaks[1].area, r.peaks[0].area_err / r.peaks[0].area)
        assert abs(ratio - CU_RATIO) < 3 * err, (ratio, err)
    assert 'each group its own height' in free.method and "one scale on the line table's ratios" in grp.method


X_LA = np.round(np.arange(4.00, 5.40 + 1e-9, DX), 4)
LA_LINES = [(LA_A[0], 1.0), (LA_B[0], LA_RATIO)]


def la_options(n, **kw):
    return E.ElementsOptions(line_options=peaks.FitOptions(x_range=(4.20, 5.00), centres=(LA_A[0],), n_peaks=1),
                             strip_escapes=False, beam_kev=[6.1] * n, **kw)


def test_the_familys_group_just_beyond_the_window_widens_it_as_fit_lines_does():
    """La L's Lbeta1 0.04 keV beyond the window (#365): 'edge' adds it, the window widened one detector width past it
    (Fit lines' rule, ``fluorescence.edge_lines``), and La's area is unbiased; with the window as given, Lbeta1's
    spill biases it (here low, by about 20 errors: the straight background rises to take the spill; in #365 Fit
    lines' free-width peak took part of it and read high)."""
    pc, pt, f = many(4, lines=LA_LINES, x=X_LA, opt=la_options, family_lines='edge', family='La L')
    assert abs(pc.mean()) < 0.6 and abs(pt.mean()) < 0.6, (pc.mean(), pt.mean())
    assert f.window[1] == pytest.approx(LA_B[0] + detector_fwhm(LA_A[0]), abs=0.011)
    assert all(len(r.peaks) == 2 for r in f.total)
    assert 'the window widened to' in f.notes and 'the Lb1 group(s) at 5.042 keV' in f.notes
    pc0, _, f0 = many(2, lines=LA_LINES, x=X_LA, opt=la_options)
    assert f0.window[1] <= 5.0 and abs(pc0.mean()) > 2, pc0.mean()


def test_the_series_other_peaks_are_fitted_at_their_centres_and_widths():
    """A peak of another element at 8.45 keV inside the window, found by the series fit (its centre given): 'series'
    fits it at each point, at the series fit's centre and width, its height its own, and the line is unbiased; 'line'
    (the default) leaves it to the background, with a note."""
    lines = CU_LINES[:1] + [(8.45, 0.5)]
    box = (7.40, 8.75)

    def opt(n, **kw):
        return E.ElementsOptions(line_options=peaks.FitOptions(x_range=box, centres=(CU_A[0], 8.45), n_peaks=2),
                                 strip_escapes=False, **kw)
    pc, pt, f = many(4, lines=lines, opt=opt, peaks='series')
    assert abs(pc.mean()) < 0.6 and abs(pt.mean()) < 0.6, (pc.mean(), pt.mean())
    assert all(len(r.peaks) == 2 and r.peaks[1].centre == pytest.approx(8.45, abs=0.02) for r in f.total)
    assert "1 other peak(s) of the series' sum fitted at each point" in f.notes
    assert "1 other peak(s) of the series' sum, each at its centre and width from the series fit" in f.method
    _, _, f0 = many(1, lines=lines, opt=opt)
    assert "1 other peak(s) of the series' sum are not fitted here" in f0.notes


def test_a_preset_asks_it_and_the_drawn_parts_add_to_the_model(cu):
    """Through a preset (the Fit setup tab's Family lines row, 'window', and its ratios): the per-element fit takes
    the family's lines, and Fit lines' sum fit too (#739 (c), its second part: the extras carry the mode and the
    ratios, and no word says the sum fit takes only the edge's), and the compare's one-point plot (D1) draws the
    family's groups as 'extra', which with the line's parts and the background add up to the model. Under 'edge' the
    sum fit keeps Fit lines' own rule (#365): the extras carry the family alone."""
    sp, tot, _ = cu
    p = P.built_in('gauss')
    p['sum']['escape'] = 'none'
    P.set_path(p, 'family.mode', 'window')
    P.set_path(p, 'family.ratios', 'free')
    po = P.to_options(p, peaks.FitOptions(x_range=(7.40, 9.30), centres=(CU_A[0],)), beam_kev=[10.0] * len(tot))
    eo = po.elements
    assert (eo.family_lines, eo.family, eo.family_ratios, eo.peaks) == ('window', 'Cu K', 'free', 'line')
    assert (po.extra['family'], po.extra['family_lines'], po.extra['family_ratios']) == ('Cu K', 'window', 'free')
    assert not any('per-element fit only' in w or 'until the engine fits the sum' in w for w in po.words)
    P.set_path(p, 'family.mode', 'edge')
    pe = P.to_options(p, peaks.FitOptions(x_range=(7.40, 9.30), centres=(CU_A[0],)), beam_kev=[10.0] * len(tot))
    assert (pe.extra['family'], pe.extra['family_lines'], pe.extra['family_ratios']) == ('Cu K', 'none', 'table')
    assert pe.elements.family_lines == 'edge'
    P.set_path(p, 'family.mode', 'window')
    c = C.compare([p], tot, elements=sp, line_options=peaks.FitOptions(x_range=(7.40, 9.30), centres=(CU_A[0],)),
                  beam_kev=[10.0] * len(tot))
    for element in (None, 1):
        d = c.curves('gauss', 5, element)
        np.testing.assert_allclose(d['core'] + d['tail'] + d['step'] + d['background'] + d['held'] + d['extra'],
                                   d['model'], rtol=1e-10, atol=1e-12)
        assert np.max(d['extra']) > 0.05 * np.max(d['core'])
    assert not any(k[0] == 'family.mode' for k in P.CHOICE_NOTES)       # 'window' acts on both fits now
    rows = {o.path: o for o in P.OPTIONS}
    assert rows['family.mode'].acts_on == 'both' and rows['family.ratios'].acts_on == 'both'
    assert all(rows[q].acts_on == 'both' for q in ('sum.n_peaks', 'sum.max_peaks', 'sum.min_prominence',
                                                     'sum.fix_centres'))


def test_as_many_peaks_as_found_keeps_one_line_in_the_per_element_fit():
    """Peaks 0 (as many as the sum fit finds; ``FitOptions``' own default, which scripts and the private tests pass)
    keeps one line in the per-element fit, as before this step: the series' other peaks only where two or more peaks
    or centres are asked. (The private test caught it on the owner's real scans, whose scripts' options leave
    ``n_peaks`` at 0: the per-element fit had switched to the series' peaks.)"""
    from lss_core import mcaelements_fit as F
    p = P.built_in('tail-scatter')
    for n, centres, want in ((0, (CU_A[0],), 'line'), (1, (CU_A[0],), 'line'), (2, (CU_A[0],), 'series'),
                             (0, (CU_A[0], CU_B[0]), 'series'), (0, (), 'line')):
        fo = peaks.FitOptions(x_range=(7.40, 9.30), centres=centres, n_peaks=n)
        p['sum']['n_peaks'] = n
        assert P.to_options(p, fo).elements.peaks == want, (n, centres)
        eo, _notes = F.preset_options(p, fo, None, 'strip')
        assert eo.peaks == want, (n, centres)

def test_with_the_scatter_held_and_the_tail_on_the_sum_and_each_element():
    """test_scatter.py's edge scan, its window widened to take Kbeta (under the scatter peak) in, the scatter held
    and the tail: the family's Kbeta group fitted on the sum and on each element above the edge (free ratio: the
    generator's Kbeta is 17/151 of Kalpha, the table's 0.134), the combined within 1 % and 2 errors of the truth; held
    at the table's ratio instead, the wrong ratio reads it low."""
    import test_scatter as T
    from test_fit_point import _options
    sp, tot, beams, truth, shapes = T.edge_scan()
    tp = np.asarray(truth[1], float)
    up = tp > 0

    def run(**kw):
        opt = _options(beams, shapes, shape='tail', family='Zn K', family_lines='window', **kw)
        opt = replace(opt, line_options=replace(opt.line_options, x_range=(T.LINE - 0.4, T.LINE + 1.0)))
        return E.fit_elements(sp, tot, opt)
    free = run(family_ratios='free')
    ca = np.array([c['area'] for c in free.combined])
    ce = np.array([c['area_err'] for c in free.combined])
    assert np.all(np.abs(ca[up] / tp[up] - 1) < 0.01) and np.all(np.abs((ca[up] - tp[up]) / ce[up]) < 2)
    for rs in [free.total] + free.each:
        assert all(len(rs[k].peaks) == 2 for k in np.flatnonzero(up))      # above the edge: Kbeta beside the line
        assert all(len(rs[k].peaks) == 1 for k in np.flatnonzero(~up))     # below it: no line, no family
    assert free.line_shape['kind'] == 'tail' and free.scatter.get('held') is not None
    table = run()
    ct = np.array([c['area'] for c in table.combined])
    assert np.mean(ct[up] / tp[up] - 1) < np.mean(ca[up] / tp[up] - 1)


# ---- 'window' since #739 (c): card s99's widening (``_widened``), its flag (``_family_seen``) and the start
def _groups(at, inten):
    """``_family_groups``-shaped groups, one point each: (name, keV, intensity)."""
    return [dict(name='g%d' % i, kev=np.array([e]), inten=np.array([w])) for i, (e, w) in enumerate(zip(at, inten))]


def test_card_s99s_rule_widens_the_box_past_a_group_just_beyond_its_edge():
    """``_widened``, written out apart from the code: a group of at least 5 % of the strongest within 2 detector
    widths (at the group) past an edge takes that edge one width (at the line) beyond it; one further away, or
    weaker, does not; a group within one width of the new edge takes it again; the top stays clear of the beam less
    the box's half-width."""
    c, lo, hi, noise = 6.0, 5.6, 6.4, 0.12
    fw = detector_fwhm(c, noise)

    def widened(others, inten, beam=20.0):
        at = [c] + list(others)
        return E._widened(c, (lo, hi), _groups(at, [1.0] + list(inten)), 0, at, beam, noise)
    assert widened([], []) == (lo, hi)
    d = hi + 1.5 * detector_fwhm(hi + 0.2, noise)                     # within 2 widths past the top
    assert widened([d], [0.2]) == pytest.approx((lo, d + fw))
    assert widened([d], [0.04]) == (lo, hi)                           # under 5 % of the strongest
    far = hi + 2.5 * detector_fwhm(hi + 0.4, noise)
    assert widened([far], [0.2]) == (lo, hi)                          # past 2 widths
    low = lo - 1.5 * detector_fwhm(lo - 0.2, noise)
    assert widened([low], [0.2]) == pytest.approx((low - fw, hi))
    chain = d + fw + 0.8 * fw                                         # within one width of the new top
    assert widened([d, chain], [0.2, 0.1]) == pytest.approx((lo, chain + fw))
    assert widened([chain], [0.2]) == (lo, hi)                        # alone, it is past 2 widths of the box
    half = max(c - lo, hi - c)
    assert widened([d], [0.2], beam=d + fw + half - 0.01) == (lo, hi)      # its top would reach the beam's ceiling
    assert widened([d], [0.2], beam=d + fw + half + 0.01) == pytest.approx((lo, d + fw))


def test_window_places_the_family_only_where_the_series_sum_shows_a_group():
    """Card s99's flag (``_family_seen``; card s106: placed on every line, the free heights of groups the data did not
    show took other lines or nothing): Kbeta drawn at the table's ratio is seen and fitted; not drawn, or drawn at 5
    times the table's ratio (another line in its place), none is placed, the notes say why and the fit is the
    default's to the bit."""
    base_x = X_CU
    for lines, placed in ((CU_LINES, True), ([(CU_A[0], 1.0)], False), ([(CU_A[0], 1.0), (CU_B[0], 5 * CU_RATIO)],
                                                                         False)):
        sp, tot, _ = series(base_x, lines, seed=5)
        got = E.fit_elements(sp, tot, cu_options(len(tot), family_lines='window', family='Cu K', family_ratios='free'))
        if placed:
            assert all(len(q.peaks) == 2 for q in got.total), lines
            assert "the series' sum shows Kb1 (card s99's flag)" in got.notes
            continue
        assert all(len(q.peaks) == 1 for q in got.total), lines
        assert "the series' sum shows none of its groups near the window (Kb1)" in got.notes, got.notes
        ref = E.fit_elements(sp, tot, cu_options(len(tot)))
        assert [c['area'] for c in got.combined] == [c['area'] for c in ref.combined]
        assert [q.peaks[0].area for q in got.total] == [q.peaks[0].area for q in ref.total]


def test_window_widens_past_lbeta1_and_starts_the_line_on_the_box_asked_for():
    """La L's Lbeta1 0.04 keV beyond the window (#365's case) under 'window': seen on the sum, the box widened one
    detector width past it (card s99's rule) and La's area unbiased, as 'edge' reads it, with Leta inside the box
    fitted too (free; the generator draws none); the series fit that starts the line is the one on the box asked for
    with Leta in it (card s106: the widened box's groups in it took most of the time and could start the line on a
    group), its window the widened box."""
    pc, pt, f = many(4, lines=LA_LINES, x=X_LA, opt=la_options, family_lines='window', family='La L',
                     family_ratios='free')
    assert abs(pc.mean()) < 0.6 and abs(pt.mean()) < 0.6, (pc.mean(), pt.mean())
    assert f.window[1] == pytest.approx(LA_B[0] + detector_fwhm(LA_A[0]), abs=0.011)
    assert all(len(r.peaks) == 3 for r in f.total)                    # the line, Leta and Lbeta1
    sp, tot, _ = series(X_LA, LA_LINES, seed=0)
    opt = la_options(len(tot), family_lines='window', family='La L', family_ratios='free')
    prep = E._prep(opt)
    plan, o, _notes = E._family(opt, opt.line_options, [prep(d) for d in tot])
    eta = [g['name'] for g in plan['groups']].index('Leta')
    at_eta = float(np.median(plan['groups'][eta]['kev']))
    assert plan['start'].x_range == opt.line_options.x_range and plan['start'].centres == (LA_A[0], at_eta)
    assert max(o.x_range) == pytest.approx(LA_B[0] + detector_fwhm(LA_A[0]), abs=1e-9) and len(o.centres) == 3


# ---- the family's groups in Fit lines' Sum (#739 (c), its second part: fit_line_series' family_lines)
def _fit_lines(x, lines, box, family, beam, seed, **kw):
    """Fit lines' fit (``fit_line_series``) of one drawn series' sums: (its result, the line's true areas)."""
    _sp, tot, truth = series(x, lines, seed=seed)
    o = peaks.FitOptions(x_range=box, centres=(lines[0][0],), n_peaks=1)
    return fl.fit_line_series(tot, o, strip_escapes=False, width_from_run=False, family=family, beam_kev=beam,
                              **kw), truth


def _fit_lines_pulls(n_series, x, lines, box, family, beam, **kw):
    p, out = [], None
    for seed in range(n_series):
        out, truth = _fit_lines(x, lines, box, family, beam, seed, **kw)
        a = np.array([f.peaks[out['j']].area for f in out['each']])
        e = np.array([f.peaks[out['j']].area_err for f in out['each']])
        p += list((a - truth) / e)
    return np.array(p), out


def test_fit_lines_places_kbeta_beside_the_line_in_the_sum_and_reads_kalpha_unbiased():
    """Cu K's Kbeta inside the box at the table's ratio, through Fit lines (``fit_line_series``) with family_lines
    'window' and free ratios (every built-in's since #739 (c)): the sum shows it (card s99's flag), so each
    spectrum's fit has it beside the line, at its table distance, and Kalpha reads unbiased (6 series of 8 points:
    pull mean within +-0.45, spread 0.8 to 1.25); Fit lines' own fit (the default 'none') leaves Kbeta to the
    background, falls back with its errors scaled, and reads Kalpha low by more than 1 error on average (-1.4 here).
    The words say where the group is placed."""
    pw, out = _fit_lines_pulls(6, X_CU, CU_LINES, (7.40, 9.30), 'Cu K', 10.0, family_lines='window',
                               family_ratios='free')
    assert abs(pw.mean()) < 0.45 and 0.8 < pw.std() < 1.25, (pw.mean(), pw.std())
    for f in out['each']:
        assert len(f.peaks) == 2
        assert f.peaks[1].centre - f.peaks[0].centre == pytest.approx(CU_B[0] - CU_A[0], abs=1e-12)
    assert any("the series' sum shows Kb1 (card s99's flag)" in n for n in out['notes']), out['notes']
    p0, _ = _fit_lines_pulls(6, X_CU, CU_LINES, (7.40, 9.30), 'Cu K', 10.0)
    assert p0.mean() < -1, p0.mean()


def test_fit_lines_widens_past_lbeta1_by_card_s99s_rule_and_reads_la_as_the_edges_rule_does():
    """La L's Lbeta1 0.04 keV past the box's top (#365's case): with 'window' the Sum's box is widened one detector
    width past it (card s99's rule), Leta inside it fitted too, and La reads unbiased, as Fit lines' own edge rule
    reads it (family given, 'none': #365). The series fit that is checked and held fits both groups on the widened
    box, as #365 fits its edge line: on the box asked for (the per-element fit's start, card s106), Lbeta1's spill
    past the edge set the held line's width and centre wrong and La read 45 errors low."""
    pw, out = _fit_lines_pulls(4, X_LA, LA_LINES, (4.20, 5.00), 'La L', 6.1, family_lines='window',
                               family_ratios='free')
    assert abs(pw.mean()) < 0.6, pw.mean()
    assert max(out['options'].x_range) == pytest.approx(LA_B[0] + detector_fwhm(LA_A[0]), abs=0.011)
    assert all(len(f.peaks) == 3 for f in out['each'])                  # the line, Leta and Lbeta1
    pe, edge = _fit_lines_pulls(4, X_LA, LA_LINES, (4.20, 5.00), 'La L', 6.1)
    assert abs(pe.mean()) < 0.6 and edge['edge_lines'], pe.mean()      # #365's rule, the default


def test_fit_lines_with_the_family_is_fit_lines_own_to_the_bit_where_the_sum_shows_no_group():
    """Kalpha alone (no Kbeta drawn): card s99's flag places no group, so the Sum is Fit lines' own fit to the bit
    (rung 0: the line test's own fits), its areas and errors at every point; the words say why none is placed."""
    a, _ = _fit_lines(X_CU, [(CU_A[0], 1.0)], (7.40, 9.30), 'Cu K', 10.0, 5)
    b, _ = _fit_lines(X_CU, [(CU_A[0], 1.0)], (7.40, 9.30), 'Cu K', 10.0, 5, family_lines='window',
                      family_ratios='free')
    assert [f.peaks[0].area for f in a['each']] == [f.peaks[0].area for f in b['each']]
    assert [f.peaks[0].area_err for f in a['each']] == [f.peaks[0].area_err for f in b['each']]
    assert a['fallback'] == b['fallback'] and a['width_err'] == b['width_err']
    assert any("shows none of its groups near the window (Kb1)" in n for n in b['notes']), b['notes']


def test_the_window_s_plan_guesses_the_family_at_the_points_median_beam_as_the_per_element_fit():
    """The window's plan (``fitlines.plan``) under a built-in ('window', #739 (c)): the family is guessed from the line
    asked for at the points' median beam, as the per-element fit guesses it (``presets.to_options``), so that an
    energy scan whose first point lies below the edge still gets its family in the Sum; Fit lines' keywords then name
    it, with family_lines 'window' and the built-in's free ratios, and the plan says so. 'edge' guesses at the first
    point's beam, as before (here below Cu K's edge, so not Cu K)."""
    from lss_core import fitlines
    _sp, tot, _truth = series(X_CU, CU_LINES, seed=3)
    fo = peaks.FitOptions(x_range=(7.40, 9.30), centres=(CU_A[0],), n_peaks=1)
    beams = [float(b) for b in np.linspace(8.90, 9.30, len(tot))]      # Cu K's edge 8.979 keV: the first below it
    pars = [{'Energy': b} for b in beams]
    p = P.built_in('tail-scatter')
    plan = fitlines.plan(list(tot), pars, fo, preset=p, beam=(beams[0], '#Energy'), beams=beams)
    assert (plan.fit.get('family'), plan.fit.get('family_lines'), plan.fit.get('family_ratios')) == \
        ('Cu K', 'window', 'free')
    assert any('Cu K, the family guessed from the line asked for' in t for t, _ in plan.notices), plan.notices
    P.set_path(p, 'family.mode', 'edge')
    plan = fitlines.plan(list(tot), pars, fo, preset=p, beam=(beams[0], '#Energy'), beams=beams)
    assert plan.fit.get('family') != 'Cu K' and 'family_lines' not in plan.fit


def test_the_built_ins_family_reaches_fit_lines_keywords_its_recipe_and_the_two_models_sum():
    """The wiring (#739 (c), its second part): a built-in's 'window' family reaches Fit lines' keywords
    (``fitlines.preset_keywords``), a recipe names it (``recipe_line``: only where it differs from before, so a recipe
    with no family is as before), and the one entry's Sum under 'two-models' (every built-in's main result) places
    Kbeta beside the line, as ``fit_line_series`` with those keywords does, to the bit."""
    from lss_core import fitlines
    from lss_core.fitcore import model
    _sp, tot, _truth = series(X_CU, CU_LINES, seed=3)
    fo = peaks.FitOptions(x_range=(7.40, 9.30), centres=(CU_A[0],), n_peaks=1)
    p = P.built_in('tail-scatter')
    p['sum']['escape'] = 'none'
    p['width']['from_run'] = False
    kw = fitlines.preset_keywords(p, fo, family='Cu K')
    assert (kw['family'], kw['family_lines'], kw['family_ratios']) == ('Cu K', 'window', 'free')
    lf = dict(options=fo, poisson=True, detector_width=None, noise_kev=0.12, strip_escapes=False,
              family='Cu K', family_lines='window', family_ratios='free')
    assert ", family_lines='window', family_ratios='free'" in fitlines.recipe_line(lf)
    assert 'family_lines' not in fitlines.recipe_line(dict(lf, family=None, family_lines='none',
                                                           family_ratios='table'))
    got = model.fit(tot, p, line_options=fo, beam_kev=[10.0] * len(tot), family='Cu K')
    assert all(len(f.peaks) == 2 for f in got['each'])
    want = fl.fit_line_series(tot, beam_kev=10.0, **kw)               # Fit lines with the preset's keywords
    assert [f.peaks[0].area for f in got['each']] == [f.peaks[0].area for f in want['each']]


TB_A, TB_B1 = groups('Tb L', 10.0, ('La1', 'La2'), ('Lb1',))
_, TB_B2 = groups('Tb L', 10.0, ('La1', 'La2'), ('Lb2', 'Lb15'))
X_TB = np.round(np.arange(5.14, 7.80 + 1e-9, DX), 4)


def test_the_sums_groups_stay_at_their_table_distance_from_a_line_with_a_shoulder():
    """Card s112 (#739 (c), its second part): Tb L under a 10 keV beam, La drawn with 15 % of its area in a shoulder
    0.06 keV below it (a real line is not one Gaussian), Lbeta1 and Lbeta2 at the table's ratios past the box asked
    for. Fit lines' Sum ('window', free ratios) places the Lbeta groups, and its series fit holds each at its table
    distance from the line, at the detector's width ratio, as each point's fit holds it (``peaks.fit``'s ``ties``):
    the same distances in every series, none near the line, and La within 1.5 % of its truth at the median of each
    of 3 series. With their centres free (PR 2 before the fix), the Lbeta3 group, drawn at nothing, left its energy
    for the shoulder and split the line in two in the first series: La read 0.45 of its truth."""
    lines = [(TB_A[0], 0.85), (TB_A[0] - 0.06, 0.15), (TB_B1[0], TB_B1[1] / TB_A[1]), (TB_B2[0], TB_B2[1] / TB_A[1])]
    dist = []
    for seed in range(3):
        out, truth = _fit_lines(X_TB, lines, (5.74, 6.80), 'Tb L', 10.0, seed, family_lines='window',
                                family_ratios='free')
        ref, j = out['ref'], out['j']
        assert len(ref.peaks) == 4, [p.centre for p in ref.peaks]        # the line and three Lbeta groups
        dist.append(sorted(round(p.centre - ref.peaks[j].centre, 9) for k, p in enumerate(ref.peaks) if k != j))
        a = np.array([f.peaks[j].area for f in out['each']])
        assert abs(np.median(a / truth) - 1) < 0.015, (seed, np.median(a / truth))
    assert dist[0] == dist[1] == dist[2] and min(dist[0]) > 0.6, dist
