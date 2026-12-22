"""#739 step 8, the line test, the fallback and the limits in the per-element engine (module docs of
``lss_core/fitcore/elements.py``, "The line test, the fallback and the limits"). #739 makes every fit option combine
with every other in one engine (the owner, 2026-12-17); main man's decisions of 2026-12-18 set how this step comes in.

- **The gate:** rung 0's model (the centre held, the width from the sum, the series' peaks) with ``line_test`` 'on'
  finds Fit lines' shape itself and is Fit lines' fit at every point, bit for bit. That covers every peak's area,
  height and their errors, chi2/dof and the background, and the record: the fallback's kind, Fit lines' refusal,
  the line test's delta chi2, the limits, the width's error, the noise and the family's lines at the edge. It holds
  under both weights, on every path Fit lines takes:
  - the sum's line kept;
  - refused, then the fallback at the asked energy ('asked');
  - at the sum's own line ('centre');
  - with the errors scaled ('scaled', #799 item 1);
  - no line in the sum;
  - a pseudo-Voigt shape;
  - the escape fitted, auto or stripped;
  - the noise measured from the run (with the sum's width and with the detector's; #799 item 2's path);
  - the family's line at the box's edge.
- **Where Fit lines gives no number, the engine gives one** (the owner: a fit never refuses): the line outside the
  box, and a fallback whose error comes out zero. There it gives a finite area and a non-zero error, with a note.
  It stops only on missing input. With the fallback off it gives the unchecked fit's number and says so (main
  man, 2026-12-18).
- **'scaled' scales the sum only, as Fit lines does.** The elements' errors are not scaled (#799's review decides).
- **The fallback's line is a Gaussian, as Fit lines' is,** and the notes say so where it sets the user's core aside.
- **Combinations with steps 1 to 7 under 'on':** a number and a finite error at every point, both where the sum's
  line is kept and where it falls back.
- **``line_test`` 'off'** (the default) is today's fit; ``tests/test_linear_solver.py`` and the same-numbers check
  hold it to main's numbers.
- **The reference** (#739 step 9b): since 9b ``fluorescence.fit_line_series`` is this engine's rung 0, so "Fit lines"
  here is its chain as it ran before (``tests/fit_lines_chain.py``), what the engine was built to equal.
- **Width law C** (#739; the owner, 2026-12-20): the fallback holds the width by the law in the rate, its level by
  default 0.090 keV on a detector of more than one element. The engine knows its elements and their rates; the chain
  is handed the same (``n_elements``, and with rates the sum's per point and the series', ``elements.law_rates``),
  and the gate holds to the bit with them, rates or none.

Public synthetic data and the public blanks only."""
import dataclasses
import math

import numpy as np
import pytest

from lss_core.fitcore import elements as E
from lss_core.fitcore import fluorescence as fluo
from lss_core.fitcore import peaks
import test_escape_fit as TE
import test_fit_elements as TF
import test_fitcore_run_width as RW
from fit_lines_chain import fit_line_series_before_9b as fit_lines

Q = ('constant', 'slope', 'curvature')                  # a quadratic background, as Fit lines' 'quadratic'


def gen(n=6, seed=2, centre=5.0, factor=1.8, area=4e4, shares=(0.4, 0.35, 0.25), bg=30.0, others=()):
    """n points of three elements (``shares``): a line at ``centre`` keV, ``factor`` times the detector's width at
    5 keV, its area rising from 0.5 to 1.3 of ``area``, on a flat background; ``others``: [(centre keV, area over the
    line's)] more peaks of the same width."""
    rng = np.random.default_rng(seed)
    x = np.arange(4.5, 5.5, 0.01)
    w = factor * fluo.detector_fwhm(5.0)
    sp, tot = [[] for _ in shares], []
    for k in range(n):
        a = area * (0.5 + k / n)
        ys, vs = 0.0, 0.0
        for e, sh in enumerate(shares):
            lam = sh * (bg + a * 0.01 * np.exp(-4 * math.log(2) * (x - centre) ** 2 / w ** 2) / (w * 1.0645))
            for co, ao in others:
                lam = lam + sh * ao * a * 0.01 * np.exp(-4 * math.log(2) * (x - co) ** 2 / w ** 2) / (w * 1.0645)
            c = rng.poisson(lam).astype(float)
            y, s = c / 100.0, np.sqrt(np.maximum(c, 1.0)) / 100.0
            sp[e].append(np.column_stack([x, y, s]))
            ys, vs = ys + y, vs + s ** 2
        tot.append(np.column_stack([x, ys, np.sqrt(vs)]))
    return sp, tot


def flat(n=6, shares=(0.4, 0.35, 0.25)):
    """n points of three elements, a flat background without noise: the sum's fit finds no line at all."""
    x = np.arange(4.5, 5.5, 0.01)
    sp = [[np.column_stack([x, np.full(len(x), sh * (0.3 + 0.001 * k)), np.full(len(x), 0.05 * sh)])
           for k in range(n)] for sh in shares]
    tot = [np.column_stack([x, sum(s[k][:, 1] for s in sp), np.sqrt(sum(s[k][:, 2] ** 2 for s in sp))])
           for k in range(n)]
    return sp, tot


def fo(shape='gaussian', n=1, centre=5.0, box=(4.5, 5.5)):
    return peaks.FitOptions(shape=shape, background='linear', n_peaks=n, max_peaks=n, x_range=box, centres=(centre,))


def _run_noise(counts, width):
    d = RW._series(0.17, counts)
    return ([d], d, RW._options(), dict(beam_kev=10.0, detector_width=width == 'detector'),
            dict(beam_kev=10.0, noise_from_run=True, terms=Q, width=width))


def _edge():
    import test_fitcore_edge_lines as EL
    from fitstudies import edge_lines_check as elc
    bc, data = EL._series(EL.LA)
    fam, noise = EL._family(bc), bc.cond.detector.noise
    return ([data], data, elc.options(bc), dict(noise_kev=noise, **fam),
            dict(noise_kev=noise, family=fam['family'], beam_kev=fam['beam_kev'], terms=Q))


def _escape(mode):
    sp, tot, _ = TE.series(seed=3)
    return (sp, tot, peaks.FitOptions(n_peaks=1, centres=(TE.LINE,), x_range=TE.BOX), dict(strip_escapes=mode),
            dict(strip_escapes=mode))


# name: () -> (each element's spectra, the sum's, Fit lines' options, Fit lines' keywords, the engine's), the kind
CASES = {
    'the sum\'s line kept': (lambda: gen() + (fo(), {}, {}), ''),
    'refused: asked': (lambda: TF.series(n=6)[:2] + (TF.OPT, {}, {}), 'asked'),
    'a second peak': (lambda: gen(others=((5.27, 0.4),)) + (fo(n=2), {}, {}), ''),
    'refused: centre': (lambda: gen(centre=5.1, factor=1.0, area=2e5) + (fo(), {}, {}), 'centre'),
    'refused: scaled': (lambda: gen(factor=3.2, area=3e5) + (fo(), {}, {}), 'scaled'),
    'no line in the sum': (lambda: gen(area=0.0) + (fo(), {}, {}), 'asked'),
    'pseudo-Voigt kept': (lambda: gen() + (fo('pseudo-voigt'), {}, dict(core='pseudo-voigt')), ''),
    'pseudo-Voigt falls back': (lambda: TF.series(n=6)[:2] + (dataclasses.replace(TF.OPT, shape='pseudo-voigt'), {},
                                                               dict(core='pseudo-voigt')), 'asked'),
    'escape fitted': (lambda: _escape('fit'), 'asked'),
    'escape auto': (lambda: _escape('auto'), 'asked'),
    'escape stripped': (lambda: _escape(True), 'asked'),
    'noise from the run': (lambda: _run_noise(0, 'sum'), 'asked'),
    'noise from the run, the detector\'s width (C0: the sum\'s)': (lambda: _c0(_run_noise(30000, 'detector')),
                                                                  'asked'),
    'the family\'s line at the edge': (_edge, 'asked'),
    'refused: asked, with rates': (lambda: _with_rates(lambda: TF.series(n=6)[:2] + (TF.OPT, {}, {}), (0.28, 0.35)),
                                   'asked'),
    'refused: centre, with rates': (lambda: _with_rates(lambda: gen(centre=5.1, factor=1.0, area=2e5) + (fo(), {}, {}),
                                                        (0.28, 0.35)), 'centre'),
    'noise from the run, with rates': (lambda: _with_rates(lambda: _run_noise(0, 'sum')), 'asked'),
}


def _c0(case):
    """#739, width law C: the engine's Width 'detector' on a series with no rates holds the series' own width (C0),
    so the chain it equals is Fit lines' with the width from the sum. Its width is then fitted on the sum, so the
    line test runs in full: this series' line is not shown to differ from the detector's, and both fall back at the
    noise measured from the run (#799 item 2's path, as before C)."""
    sp, tot, o, fkw, ekw = case
    return sp, tot, o, dict(fkw, detector_width=False), ekw


def _with_rates(make, mcps=(0.1, 0.6)):
    """A case with each element's output rate at each point (#739, width law C), rising over the points through
    ``mcps``: the engine gets the rates, the chain the sum's per point and the series' rate as the engine reads them
    (``elements.law_rates``). The generators draw their lines at 0.12 keV with no rate in the width, which the law
    (0.090 keV by default on several elements) gives near 0.315 Mcps: a case whose path needs the fallback to describe
    the line draws its rates there."""
    sp, tot, o, fkw, ekw = make()
    n_el, n_pt = len(sp), len(tot)
    rates = np.outer(np.linspace(0.95, 1.05, n_el), np.linspace(*mcps, n_pt)) * 1e6     # counts per second
    lr, why = E.law_rates(rates, sp, tot, o.x_range)
    assert lr is not None, why
    return sp, tot, o, dict(fkw, rates_mcps=lr['total'], series_rate_mcps=lr['series']), dict(ekw, rates=rates)


def _same(a, b):
    return a == b or (a is None and b is None) or (
        isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b))


def _engine(sp, tot, o, ekw, poisson, **more):
    kw = dict(dict(line_options=o, centre='held', width='sum', peaks='series', line_test='on',
                   weights='poisson' if poisson else 'data'), **ekw)
    kw.update(more)
    return E.fit_elements(sp, tot, E.ElementsOptions(**kw))


@pytest.mark.parametrize('poisson', [True, False], ids=['poisson', 'data'])
@pytest.mark.parametrize('case', list(CASES))
def test_rung_0_with_the_line_test_is_fit_lines_at_every_point_to_the_bit(case, poisson):
    make, kind = CASES[case]
    sp, tot, o, fkw, ekw = make()
    fl = fit_lines(tot, o, poisson=poisson, n_elements=len(sp), **fkw)     # width law C: the detector's elements
    assert fl['each'] and (fl['fallback_kind'] or '') == kind
    fe = _engine(sp, tot, o, ekw, poisson)
    lt = fe.line_test
    j = fl['j']
    order = [j] + [i for i in range(len(fl['ref'].peaks)) if i != j]     # the engine's: the line first
    assert len(fe.total) == len(fl['each'])
    for a, b in zip(fe.total, fl['each']):
        assert len(a.peaks) == len(b.peaks)
        for pa, i in zip(a.peaks, order):
            pb = b.peaks[i]
            assert (pa.area, pa.area_err, pa.height, pa.height_err, pa.centre, pa.fwhm) == \
                (pb.area, pb.area_err, pb.height, pb.height_err, pb.centre, pb.fwhm)
            assert _same(pa.centre_err, pb.centre_err) and _same(pa.fwhm_err, pb.fwhm_err)
        assert a.chi2_dof == b.chi2_dof and np.array_equal(a.background, b.background)
    assert lt['fallback_kind'] == fl['fallback_kind'] and lt['refused'] == fl['refused'] == ''
    assert not lt['fit_lines_refuses'] and lt['fallback'] == fl['fallback']
    assert _same(lt['delta_chi2'], fl['delta_chi2']) and lt['edge_lines'] == fl['edge_lines']
    assert repr(lt['limits']) == repr(fl['limits']) and repr(lt['width_err']) == repr(fl['width_err'])
    assert (lt['noise']['kev'], lt['noise']['source']) == (fl['noise']['kev'], fl['noise']['source'])
    for rs in fe.each:                                   # each element: a number and an error
        for r in rs:
            assert np.isfinite(r.peaks[0].area) and np.isfinite(r.peaks[0].area_err) and r.peaks[0].area_err > 0


def test_what_the_line_test_does_is_recorded_and_said():
    sp, tot = gen()
    kept = _engine(sp, tot, fo(), {}, True)
    assert kept.line_test['limits'] == [] and kept.line_test['width_err'] is not None
    assert "width_err is the sum's" in kept.notes and kept.line_test['width_err_each'] is None
    sp, tot = TF.series(n=6)[:2]
    back = _engine(sp, tot, TF.OPT, {}, True)
    assert back.line_test['limits'] and len(back.line_test['limits']) == len(tot)
    assert "fallback ('asked')" in back.notes and "the fallback holds the line's centre" in back.notes
    for rs in [back.total] + back.each:                  # every element at the fallback's shape
        for r in rs:
            assert r.peaks[0].centre == back.shape[0] and r.peaks[0].fwhm == back.shape[1]
    sp, tot, o, fkw, ekw = _run_noise(0, 'sum')          # the width measured: each element's width error too
    run = _engine(sp, tot, o, ekw, True)
    assert run.line_test['noise']['source'] == 'run' and run.line_test['width_err_each'] is not None
    assert all(np.isfinite(v) and v >= 0 for v in run.line_test['width_err_each'][0])


def test_scaled_scales_the_sum_only_as_fit_lines_does(monkeypatch):
    """Main man's D3 (b): 'scaled' (#799 item 1, an inflation the owner doubts) stays where Fit lines has it, the sum;
    the elements' errors and the combined are the unscaled fit's, to the bit."""
    sp, tot = gen(factor=3.2, area=3e5)
    scaled = _engine(sp, tot, fo(), {}, True)
    assert scaled.line_test['fallback_kind'] == 'scaled'
    monkeypatch.setattr(fluo, '_times_sqrt_chi2', lambda r: r)
    plain = _engine(sp, tot, fo(), {}, True)
    for a, b in zip(scaled.total, plain.total):
        assert a.peaks[0].area == b.peaks[0].area and a.peaks[0].area_err >= b.peaks[0].area_err
    assert any(a.peaks[0].area_err > b.peaks[0].area_err for a, b in zip(scaled.total, plain.total))
    assert [[r.peaks[0].area_err for r in rs] for rs in scaled.each] == \
        [[r.peaks[0].area_err for r in rs] for rs in plain.each]
    assert scaled.combined == plain.combined


def test_the_fallback_s_line_keeps_the_core_and_with_gaussian_the_notes_say_the_core_is_set_aside():
    """The owner's answer of 2026-12-19 (#739 comment 7879611576): the fallback keeps the user's core at the
    detector's width ('preset', the default since); 'gaussian' sets it aside, as both fallbacks did before. Kept, a
    pseudo-Voigt's share is Fit lines' fallback's, fitted on the sum at the fallback's centre and width."""
    sp, tot = TF.series(n=6)[:2]
    o = dataclasses.replace(TF.OPT, shape='pseudo-voigt')
    fe = _engine(sp, tot, o, dict(core='pseudo-voigt', fallback_core='gaussian'), True)
    assert fe.line_test['fallback_kind'] == 'asked' and fe.options.core == 'gaussian'
    assert "the core 'pseudo-voigt' set aside" in fe.notes
    assert all(r.peaks[0].shape == 'gaussian' for r in fe.total)
    kept = _engine(sp, tot, o, dict(core='pseudo-voigt'), True)
    assert kept.options.fallback_core == 'preset' and kept.line_test['fallback_kind'] == 'asked'
    assert kept.options.core == 'pseudo-voigt' and "the fallback's line keeps the core 'pseudo-voigt'" in kept.notes
    eta = kept.series_ref.peaks[0].eta                          # Fit lines' fallback's share, on the sum
    assert 0.0 <= eta <= 1.0 and all(r.peaks[0].eta == eta for r in kept.total)


def test_where_fit_lines_refuses_the_engine_gives_a_number_with_a_note():
    """D6: the line asked for outside the box (Fit lines: no number, no limits) gives the area at the asked energy
    with a finite, non-zero error and the note; so does a box too small for the fallback's own fit, its errors
    floored at the line's own information where they come out zero."""
    sp, tot = gen(area=0.0)
    out = fo(centre=5.8)
    fl = fit_lines(tot, out)
    assert not fl['each'] and 'outside the box' in fl['refused']
    for poisson in (True, False):
        fe = _engine(sp, tot, out, {}, poisson)
        assert fe.line_test['fit_lines_refuses'] and fe.line_test['refused'] == fl['refused']
        assert 'here the area at the asked energy' in fe.notes
        for rs in [fe.total] + fe.each:
            for r in rs:
                assert np.isfinite(r.peaks[0].area) and np.isfinite(r.peaks[0].area_err) and r.peaks[0].area_err > 0
                assert r.peaks[0].centre == 5.8
    tiny = fo(box=(4.995, 5.015))                        # two channels: too few for the fallback's own fit
    fl = fit_lines(tot, tiny)
    assert not fl['each'] and 'too few channels' in fl['refused']
    fe = _engine(sp, tot, tiny, {}, True)
    assert fe.line_test['fit_lines_refuses']
    for rs in [fe.total] + fe.each:
        for r in rs:
            assert np.isfinite(r.peaks[0].area_err) and r.peaks[0].area_err > 0


def test_it_stops_only_on_missing_input():
    sp, tot = gen(area=0.0)
    with pytest.raises(ValueError, match='no line energy or no box'):
        _engine(sp, tot, peaks.FitOptions(background='linear', n_peaks=1, x_range=(4.5, 5.5)), {}, True)
    with pytest.raises(ValueError, match='line_test'):
        E.ElementsOptions(line_test='maybe').check()
    with pytest.raises(ValueError, match='series'):
        E.fit_elements(sp, tot, E.ElementsOptions(line_options=fo(), line_test='on'), series=((5.0, 0.2), (4.5, 5.5),
                                                                                              None, 0, 0))
    assert E.ElementsOptions().line_test == 'off' and E.ElementsOptions().fallback and E.ElementsOptions().limits


@pytest.mark.parametrize('case', ['refused', 'no line'])
def test_with_the_fallback_off_the_unchecked_fit_gives_a_number_and_says_so(case):
    """Main man, 2026-12-18: the owner's rule has no exception for the fallback off. Where the line test fails and
    Fit lines (fallback False) gives no number, the engine gives the unchecked fit's: at the sum's line as found where
    the sum shows one (the line test refused it), else at the asked energy; a finite area, a non-zero error, the note."""
    sp, tot = TF.series(n=6)[:2] if case == 'refused' else flat()
    o = TF.OPT if case == 'refused' else fo()
    fl = fit_lines(tot, o, fallback=False)
    assert not fl['each'] and fl['refused']
    for poisson in (True, False):
        fe = _engine(sp, tot, o, {}, poisson, fallback=False)
        lt = fe.line_test
        assert lt['fit_lines_refuses'] and lt['refused'] == fl['refused'] and lt['fallback_kind'] == ''
        assert lt['unchecked'] == ('found' if case == 'refused' else 'asked')
        assert 'line test failed; fallback off; this number is the unchecked fit' in fe.notes
        if case == 'refused':                           # the line the sum's fit found, not checked
            assert len(fl['ref'].peaks) == 1 and fe.shape[0] == fl['ref'].peaks[0].centre
        else:
            assert fe.shape[0] == 5.0
        assert lt['limits'] and len(lt['limits']) == len(tot)
        for rs in [fe.total] + fe.each:
            for r in rs:
                assert np.isfinite(r.peaks[0].area) and np.isfinite(r.peaks[0].area_err) and r.peaks[0].area_err > 0


def test_one_point_alone_equals_the_series_fit_under_the_line_test():
    for (sp, tot), o in ((gen(factor=3.2, area=3e5), fo()), (gen(), fo())):
        fe = _engine(sp, tot, o, {}, True)
        held = E.held_from(fe)
        for k in (0, 4):
            one = E.fit_point(tot[k], [sp[e][k] for e in range(len(sp))], held, k)
            assert one.total.peaks[0].area_err == fe.total[k].peaks[0].area_err
            assert one.combined == fe.combined[k]


def _fe():
    sp, tot, truth, shapes, edge, line = TE.fe_scan()
    o = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                         x_range=(line - 0.45, line + 0.85), centres=(line,))
    return sp, tot, o, dict(beam_kev=[TE.FE_BEAM] * len(tot), family='Fe K', family_lines='window', width='detector',
                            scatter_shapes=shapes, edge_kev=edge)


COMBOS = {   # (the data: 'fe', 'kept' or 'back'), the options beside line_test 'on'
    'the width from the sum, kept': ('kept', dict(centre='held', width='sum')),
    'the width pulled, kept': ('kept', dict()),
    'the detector\'s width (law C: fitted on the sum), falls back': ('back', dict(width='detector')),
    'a fixed width, kept': ('kept', dict(width='fixed', fixed_fwhm_kev=0.25)),
    'a pseudo-Voigt core, kept': ('kept', dict(core='pseudo-voigt')),
    'the tail held, falls back': ('back', dict(shape='tail')),
    'the tail free, kept': ('kept', dict(shape='tail', shape_free=True)),
    'the background scaled, falls back': ('back', dict(background='scale')),
    'the background held, data weights, kept': ('kept', dict(background='held', weights='data')),
    'the series\' peaks, falls back': ('back', dict(peaks='series', centre='held')),
    'the escape fitted': ('escape', dict(strip_escapes='fit', centre='held')),
    'Fe K: Kbeta by the table': ('fe', dict(family_ratios='table')),
    'Fe K: Kbeta free, the scatter held': ('fe', dict(family_ratios='free', scatter='model')),
}


@pytest.mark.parametrize('name', list(COMBOS))
def test_every_combination_under_the_line_test_has_a_number_and_an_error(name):
    data, kw = COMBOS[name]
    if data == 'fe':
        sp, tot, o, base = _fe()
        if kw.get('scatter') is None:
            base = {k: v for k, v in base.items() if k not in ('scatter_shapes', 'edge_kev')}
        eo = E.ElementsOptions(line_options=o, line_test='on', **dict(base, **kw))
    elif data == 'escape':
        sp, tot, _ = TE.series(seed=3)
        eo = E.ElementsOptions(line_options=peaks.FitOptions(n_peaks=1, centres=(TE.LINE,), x_range=TE.BOX),
                               line_test='on', **kw)
    else:
        sp, tot = gen() if data == 'kept' else TF.series(n=6)[:2]
        eo = E.ElementsOptions(line_options=fo() if data == 'kept' else TF.OPT, line_test='on', **kw)
    fe = E.fit_elements(sp, tot, eo)
    if data in ('kept', 'back'):
        assert bool(fe.line_test['fallback_kind']) == (data == 'back')
    for rs in [fe.total] + fe.each:
        for r in rs:
            if r is not None:
                assert np.isfinite(r.peaks[0].area) and np.isfinite(r.peaks[0].area_err) and r.peaks[0].area_err > 0
    assert all(np.isfinite(c['area_err']) and c['area_err'] > 0 for c in fe.combined)
