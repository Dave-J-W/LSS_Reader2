"""#739 step 7, the linear solver (module docs of ``lss_core/fitcore/elements.py``, "The centre and the linear
solver"). #739 is the one fit engine: every fit option combines with every other (the owner's ruling of 2026-12-17).

- **The gate:** rung 0's model (the line held at the series' shape, its heights and the background free, nothing
  pulled) through the per-element engine, which finds Fit lines' shape itself with the line test (``line_test`` 'on',
  #739 step 8; step 7 handed the shape in, ``HeldShape``, which step 8 removed), is Fit lines'
  fit at every point, bit for bit: every peak's area, height and their errors, chi2/dof and the background, under both
  weights, with Fit lines' fallback's shape and with its plain one. The engine solves the heights itself with the
  shared step (``peaks.solve_linear``), so this tests the solver, not a copy.
- ``centre`` 'pulled' (the default) is today's per-element fit (main's numbers before step 7).
- **Combinations** with steps 1 to 6 (cores, width sources, the family's lines, the series' other peaks, the escape,
  the scatter, the backgrounds, both weights): at every point a number and a finite error, and the linear step agrees
  with the engine's Poisson (or least-squares) fit of the same held model within a thousandth to a fiftieth of an error.
- Where Fit lines' step lets a misfit model dip below zero (it floors only the weights, at a tenth of a count), the
  two part; a characterisation records it (Fit lines does the same today).
- A held centre with the width free is left out of the Poisson fit as a held width is.
Public synthetic data only."""
import dataclasses
import math
import re
from pathlib import Path

import numpy as np
import pytest

from lss_core.fitcore import elements as E
from lss_core.fitcore import fluorescence as fluo
from lss_core.fitcore import peaks
import test_escape_fit as TE
import test_fit_elements as TF

ROOT = Path(__file__).resolve().parents[1]
FO = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1, x_range=(4.5, 5.5), centres=(5.0,))
FO2 = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=2, max_peaks=2, x_range=(4.5, 5.5),
                       centres=(5.0,))


def wide(n=6, seed=2, factor=1.8, area=4e4, shares=(0.4, 0.35, 0.25), bg=30.0, others=()):
    """n points of three elements (``shares``): a line at 5 keV ``factor`` times the detector's width (so that Fit
    lines' line test keeps the line found in the sum: its plain path), its area rising from 0.5 to 1.3 of ``area``,
    on a flat background; ``others``: [(centre keV, area over the line's)] more peaks of the same width."""
    rng = np.random.default_rng(seed)
    x = np.arange(4.5, 5.5, 0.01)
    w = factor * fluo.detector_fwhm(5.0)
    sp, tot = [[] for _ in shares], []
    for k in range(n):
        a = area * (0.5 + k / n)
        ys, vs = 0.0, 0.0
        for e, sh in enumerate(shares):
            lam = sh * (bg + a * 0.01 * np.exp(-4 * math.log(2) * (x - 5.0) ** 2 / w ** 2) / (w * 1.0645))
            for co, ao in others:
                lam = lam + sh * ao * a * 0.01 * np.exp(-4 * math.log(2) * (x - co) ** 2 / w ** 2) / (w * 1.0645)
            c = rng.poisson(lam).astype(float)
            y, s = c / 100.0, np.sqrt(np.maximum(c, 1.0)) / 100.0
            sp[e].append(np.column_stack([x, y, s]))
            ys, vs = ys + y, vs + s ** 2
        tot.append(np.column_stack([x, ys, np.sqrt(vs)]))
    return sp, tot


def _same(a, b):
    """Two floats equal to the bit, NaN equal to NaN."""
    return a == b or (math.isnan(a) and math.isnan(b))


# ---- the gate: rung 0 through the engine is Fit lines, bit for bit

GATE = {'fallback': lambda: TF.series(n=6)[:2] + (TF.OPT, 'asked'),      # Fit lines holds the line at the asked energy
        'plain': lambda: wide() + (FO, ''),                              # Fit lines keeps the line found in the sum
        'neighbour': lambda: wide(others=((5.27, 0.4),)) + (FO2, '')}    # two peaks, the line not first in order


@pytest.mark.parametrize('poisson', [True, False], ids=['poisson', 'data'])
@pytest.mark.parametrize('case', list(GATE))
def test_rung_0_through_the_engine_is_fit_lines_fit_at_every_point_to_the_bit(case, poisson):
    sp, tot, fo, kind = GATE[case]()
    fl = fluo.fit_line_series(tot, fo, poisson=poisson)
    assert (fl['fallback_kind'] or '') == kind and fl['each']
    fe = E.fit_elements(sp, tot, E.ElementsOptions(line_options=fo, centre='held', width='sum', peaks='series',
                                                   line_test='on', weights='poisson' if poisson else 'data'))
    assert fe.series['linear'] and "each point solved linearly (Fit lines' step)" in fe.method
    assert fe.line_test['fallback_kind'] == kind
    j = fl['j']
    order = [j] + [i for i in range(len(fl['ref'].peaks)) if i != j]     # the engine's: the line first, then the rest
    assert len(fe.total) == len(fl['each'])
    for a, b in zip(fe.total, fl['each']):
        assert len(a.peaks) == len(b.peaks)
        for pa, i in zip(a.peaks, order):
            pb = b.peaks[i]
            assert (pa.area, pa.area_err, pa.height, pa.height_err, pa.centre, pa.fwhm) == \
                (pb.area, pb.area_err, pb.height, pb.height_err, pb.centre, pb.fwhm)
            assert _same(pa.centre_err, pb.centre_err) and _same(pa.fwhm_err, pb.fwhm_err)
        assert a.chi2_dof == b.chi2_dof and np.array_equal(a.background, b.background)
    for rs in fe.each:                                  # each element by the same step: a number and an error
        for r in rs:
            assert np.isfinite(r.peaks[0].area) and np.isfinite(r.peaks[0].area_err) and r.peaks[0].area_err > 0


def test_the_centre_pulled_is_todays_per_element_fit():
    """``centre`` 'pulled' (the default) gives main's numbers before step 7 (fa05c000). They are equal to the bit on one
    machine (the pull request's same-numbers check); held here to 1e-7 relative, because CI's BLAS differs from this
    PC's in the last digits."""
    assert E.ElementsOptions().centre == 'pulled'
    sp, tot, _, _ = TF.series(n=5)
    f = E.fit_elements(sp, tot, E.ElementsOptions(line_options=TF.OPT))
    assert not f.series['linear']
    assert np.array([(r.peaks[0].area, r.peaks[0].area_err) for r in f.total]) == pytest.approx(np.array([
        (0.0005998618854527217, 9.262947345027149e-06), (0.0010072810277765515, 1.1347402462216145e-05),
        (0.0014040172092398306, 1.2973683303077058e-05), (0.0018171502265366853, 1.4480973598776983e-05),
        (0.0022007228131649447, 1.578178068468835e-05)]), rel=1e-7)
    assert np.array([(r.peaks[0].area, r.peaks[0].area_err) for r in f.each[1]]) == pytest.approx(np.array([
        (7.10380329573766e-05, 3.1899368552819414e-06), (0.00012263185606531103, 3.922820067475431e-06),
        (0.00016235990767133837, 4.430438779496556e-06), (0.0002115097091829069, 4.929152951118308e-06),
        (0.0002630747154635961, 5.422247320845411e-06)]), rel=1e-7)
    assert np.array([(c['area'], c['area_err']) for c in f.combined]) == pytest.approx(np.array([
        (0.000600023210954449, 9.209094050042925e-06), (0.0010073701711386033, 1.1326079491718195e-05),
        (0.001403985030963329, 1.2958912210701651e-05), (0.0018173225551086421, 1.4473143787019333e-05),
        (0.0022015731975550444, 1.5777342825646084e-05)]), rel=1e-7)


# ---- combinations with steps 1 to 6: the linear step against the Poisson fit of the same held model

def _fe():
    sp, tot, truth, shapes, edge, line = TE.fe_scan()
    fo = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                          x_range=(line - 0.45, line + 0.85), centres=(line,))
    return sp, tot, dict(line_options=fo, beam_kev=[TE.FE_BEAM] * len(tot), family='Fe K', family_lines='window',
                         width='detector'), dict(scatter_shapes=shapes, edge_kev=edge)


HELD = dict(line_options=FO, centre='held', width='sum')
COMBOS = {
    'sum width': (wide, dict(HELD)),
    'sum width, data weights': (wide, dict(HELD, weights='data')),
    "the detector's width": (wide, dict(HELD, width='detector')),
    'a fixed width': (wide, dict(HELD, width='fixed', fixed_fwhm_kev=0.25)),
    'a pseudo-Voigt core': (wide, dict(HELD, core='pseudo-voigt')),
    'the tail held': (wide, dict(HELD, shape='tail')),
    'the background scaled': (wide, dict(HELD, background='scale')),
    'the background held, data weights': (wide, dict(HELD, background='held', weights='data')),
    "the series' other peak": (lambda: wide(others=((5.27, 0.4),)), dict(HELD, line_options=FO2, peaks='series')),
    'the escape fitted': (lambda: TE.series(seed=3)[:2], dict(line_options=peaks.FitOptions(
        n_peaks=1, centres=(TE.LINE,), x_range=TE.BOX), strip_escapes='fit', centre='held', width='sum')),
    "the family's Kbeta by the table": ('fe', dict(family_ratios='table')),
    "the family's Kbeta, one scale, data weights": ('fe', dict(family_ratios='group', weights='data')),
    "the scatter held, the family's Kbeta free": ('fe', dict(family_ratios='free', scatter='model')),
}


@pytest.mark.parametrize('name', list(COMBOS))
def test_every_combination_has_a_number_and_the_linear_step_agrees_with_the_poisson_fit_of_the_same_model(name):
    data, kw = COMBOS[name]
    if data == 'fe':
        sp, tot, base, sc = _fe()
        eo = E.ElementsOptions(**base, centre='held', **kw, **(sc if kw.get('scatter') else {}))
    else:
        sp, tot = data()
        eo = E.ElementsOptions(**kw)
    fe = E.fit_elements(sp, tot, eo)
    assert fe.series['linear'] and "solved linearly" in fe.method
    held = dict(E.held_from(fe), linear=False)          # the same held model by the engine's Poisson fit
    for k in range(len(tot)):
        one = E.fit_point(tot[k], [sp[e][k] for e in range(len(sp))], held, k)
        pairs = [(fe.total[k], one.total)] + [(fe.each[e][k], one.each[e]) for e in range(len(sp))]
        for a, b in pairs:
            pa = a.peaks[0]
            assert np.isfinite(pa.area) and np.isfinite(pa.area_err) and pa.area_err > 0
            assert pa.centre == fe.shape[0]             # held, exactly
            assert abs(pa.area - b.peaks[0].area) < 0.05 * pa.area_err, (k, pa.area, b.peaks[0].area)
        assert np.isfinite(fe.combined[k]['area_err']) and fe.combined[k]['area_err'] > 0


DIPS = {   # name: (the data, the options, how far the two part at worst, in the linear step's errors)
    'Fe K, the escape fitted': ('fe', dict(family_ratios='free', strip_escapes='fit'), (0.05, 1.0)),
    'a Lorentzian core on a Gaussian line': (wide, dict(HELD, core='lorentzian'), (1.0, 10.0)),
}


@pytest.mark.parametrize('name', list(DIPS))
def test_where_fit_lines_step_lets_the_model_dip_below_zero_the_two_fits_part(name, monkeypatch):
    """Characterisation (rule 2), not a bound: Fit lines' step floors only its weights, at a tenth of a count, so a
    linear model may dip below zero where there are counts; the engine's Poisson fit pushes such a model back (#705).
    Where the model misfits, the linear step leaves it below zero in some fits: on the Fe K scan with the escape fitted
    (down to about -8 counts where 33 were counted) the areas part by up to about a third of an error; with a
    Lorentzian core on a Gaussian line (down to about -3 counts) by about 4.4 errors at one point (chi2/dof 254 against
    the Poisson fit's 15). There the Poisson fit describes the point better. With a Gaussian core on the same line the
    model stays above 6 counts and the two agree within 1e-5 of an error. Fit lines' own fits do the same today; this
    records it (a TO-CONSIDER on #739)."""
    data, kw, (lo, hi) = DIPS[name]
    low = []
    real = peaks.solve_linear

    def spy(A, y, sigma=None, weights='poisson', offset=None):
        out = real(A, y, sigma, weights, offset)
        mu = A @ out[0] + (0.0 if offset is None else offset)
        pos = (y > 0) & (sigma > 0)
        k = float(np.median(sigma[pos] ** 2 / y[pos])) if pos.any() else 1.0
        low.append(float(mu.min() / k))                 # the model's lowest value, in counts
        return out
    monkeypatch.setattr(peaks, 'solve_linear', spy)
    if data == 'fe':
        sp, tot, base, _ = _fe()
        eo = E.ElementsOptions(**base, centre='held', **kw)
    else:
        sp, tot = data()
        eo = E.ElementsOptions(**kw)
    fe = E.fit_elements(sp, tot, eo)
    held = dict(E.held_from(fe), linear=False)
    monkeypatch.setattr(peaks, 'solve_linear', real)
    worst = (0.0, None)
    for k in range(len(tot)):
        one = E.fit_point(tot[k], [sp[e][k] for e in range(len(sp))], held, k)
        for a, b in [(fe.total[k], one.total)] + [(fe.each[e][k], one.each[e]) for e in range(len(sp))]:
            d = abs(a.peaks[0].area - b.peaks[0].area) / a.peaks[0].area_err
            if d > worst[0]:
                worst = (d, (a.chi2_dof, b.chi2_dof))
    assert min(low) < 0.0                                # some linear model dips below zero
    assert lo < worst[0] < hi                            # the two part there
    assert worst[1][0] > worst[1][1]                     # and the Poisson fit describes that point better


def test_a_held_centre_with_the_width_free_is_left_out_of_the_poisson_fit():
    """The width 'pulled' leaves a parameter that is not linear: the point keeps the Poisson fit, with the centre left
    out as a held width is (#739 step 3): it stays at the series' centre exactly, its error 0, and the combined reads
    the truth."""
    sp, tot, truth, _ = TF.series(n=6)
    fe = E.fit_elements(sp, tot, E.ElementsOptions(line_options=TF.OPT, centre='held'))
    assert not fe.series['linear'] and '; centre: held' in fe.method and 'solved linearly' not in fe.method
    ca = np.array([c['area'] for c in fe.combined])
    ce = np.array([c['area_err'] for c in fe.combined])
    assert np.all(np.isfinite(ce)) and np.all(ce > 0) and np.all(np.abs(ca - truth) < 4 * ce)
    for rs in [fe.total] + fe.each:
        for r in rs:
            assert r.peaks[0].centre == fe.shape[0] and r.peaks[0].centre_err == 0.0
            assert r.peaks[0].fwhm_err > 0                 # the width is still fitted at each point


def test_one_point_alone_at_a_linear_point_and_a_change_of_centre_refused():
    sp, tot = wide()
    eo = E.ElementsOptions(**HELD)
    fe = E.fit_elements(sp, tot, eo)
    held = E.held_from(fe)
    for k in (0, 3):
        one = E.fit_point(tot[k], [sp[e][k] for e in range(len(sp))], held, k)
        assert one.total.peaks[0].area == fe.total[k].peaks[0].area
        assert one.combined == fe.combined[k]
        assert [r.peaks[0].area_err for r in one.each] == [fe.each[e][k].peaks[0].area_err for e in range(len(sp))]
    with pytest.raises(ValueError, match='centre'):
        E.fit_point(tot[0], [sp[e][0] for e in range(len(sp))], held, 0, dataclasses.replace(eo, centre='pulled'))


def test_a_spectrum_with_no_counts_at_a_linear_point_has_a_number_and_a_finite_error():
    sp, tot = wide()
    sp[2][1] = sp[2][1].copy()
    sp[2][1][:, 1] = 0.0
    for w in ('poisson', 'data'):
        fe = E.fit_elements(sp, tot, E.ElementsOptions(**HELD, weights=w))
        r = fe.each[2][1]
        assert r.peaks[0].area == 0.0 and np.isfinite(r.peaks[0].area_err) and r.peaks[0].area_err > 0
        assert np.isfinite(fe.combined[1]['area_err'])


def test_the_options_are_checked_and_the_series_shape_holds_no_area():
    with pytest.raises(ValueError, match='centre'):
        E.ElementsOptions(centre='free').check()
    sp, tot = wide()
    fl = fluo.fit_line_series(tot, FO)
    hs = E._Shape.of(fl['ref'], fl['j'])                # private since #739 step 8: the line test fills it
    assert not hasattr(E, 'HeldShape') and 'held_shape' not in E.fit_elements.__code__.co_varnames
    # the shape only: no area, height or error of one anywhere in it
    names = {f.name for f in dataclasses.fields(E._Shape)} | set(E._ShapePeak._fields)
    assert not any('area' in n or 'height' in n for n in names)
    assert hs.peaks[hs.line].centre == fl['ref'].peaks[fl['j']].centre and not hs.fix_centres
    with pytest.raises(dataclasses.FrozenInstanceError):
        hs.line = 0


def test_the_centre_row_is_in_the_preset_and_fit_setup_and_left_pulled_puts_no_centre_in_the_recipe():
    """Main man's conditions for steps 7 and 8, turned around since the owner's row (#739, the owner's answers of
    2026-12-19 and 2026-12-20, mockup m05a; LSS_Reader2 #857): ``centre`` is the preset row line.centre, 'pulled' (the
    default, every built-in's) or 'held', in Fit setup's controls and the Addendum; left at 'pulled' the default
    recipe's call holds no ``centre=`` argument. What held before still holds: the interim ``held_shape`` is gone from
    every ``FitOptions``, recipe, Fit setup control and Addendum entry. ``line_test`` waited for step 9's mapping, and
    has it since #808 (#739 step 9's window PR: the Advanced row statistics.line_test). That row offers 'off' and 'on'
    only: 'nocheck' is internal (main man's Q4 b), so it is never a choice, and no recipe, Fit setup control or
    Addendum entry names it (#809: the check restored as main man asked)."""
    from lss_core.fitcore import presets as P
    rows = [o for o in P.OPTIONS if o.path.endswith('.centre') or o.path == 'line.centre']
    assert [(o.path, tuple(o.allowed)) for o in rows] == [('line.centre', ('pulled', 'held'))]
    assert all(P.to_options(p).elements.centre == 'pulled' for p in P.BUILT_IN)
    golden = (ROOT / 'tests' / 'reference' / 'fitlines_window' / 'default.json').read_text(encoding='utf-8')
    assert '"line":{"centre":"pulled"' in golden.replace('\\"', '"')     # the preset holds the row, at 'pulled'
    assert not re.search(r'\bcentre=', golden)                           # and the recipe's call no centre=
    assert "'line.centre'" in (ROOT / 'views' / 'fitsetupcontrols.py').read_text(encoding='utf-8')
    assert "**Line's centre**" in (ROOT / 'docs' / 'manual' / 'addendum.md').read_text(encoding='utf-8')
    rows = [o for o in P.OPTIONS if 'line_test' in o.path]
    assert [(o.path, tuple(o.allowed)) for o in rows] == [('statistics.line_test', ('off', 'on'))]
    assert 'held_shape' not in {f.name for f in dataclasses.fields(peaks.FitOptions)}
    for rel in ('lss_core/mcaelements_fit.py', 'lss_core/fitlines.py', 'lss_core/fitcore/presets.py',
                'views/fitsetupcontrols.py', 'mainwindow.py', 'burntabs.py', 'reftab.py',     # the window and its moved tabs
                'docs/manual/addendum.md'):
        text = (ROOT / rel).read_text(encoding='utf-8')
        assert not re.search(r'held_shape|HeldShape|centre=.held', text), rel
        if rel != 'lss_core/fitcore/presets.py':        # its comment on the row says 'nocheck' is internal
            assert 'nocheck' not in text, rel
