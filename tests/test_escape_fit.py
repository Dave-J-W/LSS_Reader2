"""The Si escape fitted in the per-element fit (lss_core/fitcore/elements.py, ``ElementsOptions.strip_escapes`` 'fit'
and 'auto'; LSS_Reader2 #739 step 5 of the one engine, the owner 2026-12-17: "every option should combine with every
other, one engine"). Known truth:

- a line one detector width above the scatter peak's Si escape (6.1 keV elastic, a line at 4.51 keV), the escape drawn
  exactly as the fit's template makes it (``fluorescence.escape_template`` of the expected spectrum) at 1.3 x Reed's
  fraction and +24 eV from Reed's place (the public 6.1 keV blanks' escape stands 8 to 36 eV lower than Reed's place and
  1.2 to 1.4 x his fraction, ``fit_escape``'s docs), split over three elements;
- tests/synthetic/mca.py's detector, its escape drawn at 1.3 x Reed's fraction under an Fe K line at an 8 keV beam
  (its own escape peak, with its own width: not the template's shape), with the scatter held (the generator's own
  shape, its escape at 0), the tail, and the family's Kbeta inside the window at a free ratio, on the sum and on each
  element."""
import math
from dataclasses import replace

import numpy as np
import pytest

from lss_core.fitcore import background_pieces as B
from lss_core.fitcore import compare as C
from lss_core.fitcore import elements as E
from lss_core.fitcore import peaks
from lss_core.fitcore import presets as P
from lss_core.fitcore.fluorescence import detector_fwhm, escape_template

DX = 0.01
X = np.round(np.arange(3.50, 6.80 + 1e-9, DX), 4)
LINE, BEAM = 4.51, 6.10
SCALE, SHIFT = 1.3, 0.024             # the drawn escape: x Reed's fraction, keV from Reed's place (on the fit's grid)
SHARES = (0.40, 0.35, 0.25)
BOX = (4.05, 4.95)


def gauss(x, c, w):
    s = w / math.sqrt(8 * math.log(2))
    return np.exp(-0.5 * ((x - c) / s) ** 2) / (s * math.sqrt(2 * math.pi))


def series(seed=0, n=8, line=LINE, counts=20000.0, elastic=4e5):
    """n points of three elements (``SHARES``): the line's area rising from 0.3 to 1.2 of ``counts``, a 6.1 keV elastic
    peak of ``elastic`` counts, a sloping background and the escape of all of it (``SCALE``, ``SHIFT``). Returns
    (spectra, total, the line's true area per point in the fit's units)."""
    rng = np.random.default_rng(seed)
    u = (X - X.mean()) / (X.max() - X.mean())
    spectra = [[] for _ in SHARES]
    total, truth = [], []
    for k in range(n):
        a = counts * (0.3 + k / n)
        mu0 = a * DX * gauss(X, line, detector_fwhm(line)) + elastic * DX * gauss(X, BEAM, detector_fwhm(BEAM)) \
            + 40.0 - 10.0 * u
        mu = mu0 + SCALE * escape_template(np.column_stack([X, mu0]), SHIFT)
        ys, vs = 0.0, 0.0
        for e, sh in enumerate(SHARES):
            c = rng.poisson(sh * mu).astype(float)
            s = np.sqrt(np.maximum(c, 1.0))
            spectra[e].append(np.column_stack([X, c, s]))
            ys, vs = ys + c, vs + s ** 2
        total.append(np.column_stack([X, ys, np.sqrt(vs)]))
        truth.append(a * DX)
    return spectra, total, np.array(truth)


def fit(data, mode, line=LINE, box=BOX, **kw):
    fo = peaks.FitOptions(n_peaks=1, centres=(line,), x_range=box)
    return E.fit_elements(data[0], data[1], E.ElementsOptions(line_options=fo, strip_escapes=mode, **kw))


def pulls(f, truth):
    ca = np.array([c['area'] for c in f.combined])
    ce = np.array([c['area_err'] for c in f.combined])
    ta = np.array([q.peaks[0].area for q in f.total])
    te = np.array([q.peaks[0].area_err for q in f.total])
    return (ca - truth) / ce, (ta - truth) / te


def numbers(f):
    return ([(c['area'], c['area_err'], c['method']) for c in f.combined],
            [[None if r is None else (r.peaks[0].area, r.peaks[0].area_err, r.chi2_dof) for r in rs]
             for rs in [f.total] + f.each])


@pytest.fixture(scope='module')
def ti():
    return series(seed=0)


def test_strip_is_the_default_and_the_names_are_fit_lines(ti):
    """The default strips the escape at Reed's fraction (True, today's fit); 'strip' and 'none' are True and False to
    the bit, as in Fit lines' ``strip_escapes``; a name that is none of them is refused."""
    assert E.ElementsOptions().strip_escapes is True
    assert numbers(fit(ti, 'strip')) == numbers(fit(ti, True))
    assert numbers(fit(ti, 'none')) == numbers(fit(ti, False))
    with pytest.raises(ValueError, match='strip_escapes'):
        E.ElementsOptions(strip_escapes='maybe').check()


def test_the_escape_fitted_finds_its_place_and_size_and_reads_the_line_without_bias():
    """Over four seeds: the sum's escape fit finds the drawn offset (within the grid's 4 eV step) and size, each
    point's size (the sum's and each element's) is the drawn one within its error, and the line's pulls centre on 0
    (the combined and the sum's), while the strip at Reed's place and fraction reads low and the escape left in reads
    high."""
    got = {True: [], 'fit': [], False: []}
    for seed in range(4):
        data = series(seed=seed)
        for mode in got:
            f = fit(data, mode)
            pc, pt = pulls(f, data[2])
            got[mode].append((pc.mean(), pt.mean()))
            if mode == 'fit':
                esc = f.series['escape']
                assert esc['used'] and esc['shift'] == pytest.approx(SHIFT, abs=0.0041)     # the grid's step
                assert abs(esc['scale'] - SCALE) < 0.05, esc['scale']
                for rs in [f.total] + f.each:
                    for r in rs:
                        assert abs(r.escape['size'] - SCALE) < 4 * r.escape['error'] + 0.02, r.escape
    m = {k: np.mean(v, axis=0) for k, v in got.items()}
    assert np.all(np.abs(m['fit']) < 0.25), m['fit']
    assert np.all(m[True] < -0.9), m[True]
    assert np.all(m[False] > 5.0), m[False]


def test_auto_fits_where_it_matters_and_strips_where_the_escape_cannot_be_told_from_the_line(ti):
    """'auto' is 'fit' where the escape matters and stands apart (here), to the bit; with the line on the escape's
    place (0.15 FWHM apart) it strips, to the bit, and the notes say why."""
    assert numbers(fit(ti, 'auto')) == numbers(fit(ti, 'fit'))
    on = BEAM - 1.740 - SHIFT
    data = series(seed=1, line=on)
    box = (on - 0.45, on + 0.45)
    fa = fit(data, 'auto', line=on, box=box)
    assert not fa.series['escape']['used'] and 'cannot be told apart' in fa.notes
    assert numbers(fa) == numbers(fit(data, 'strip', line=on, box=box))


def test_the_sum_gets_what_each_element_gets_and_the_parts_add_to_the_model(ti):
    """With the escape fitted, every point's fit, the sum's and each element's, holds the escape's term (its size,
    error and offset), and its model draws it: the term is the size times the point's own template. The compare's
    one-point plot (D1) draws it as 'escape', which with the other parts adds up to the model; the background pieces
    draw it as a piece of the fit's model, and inside the window the pieces add up to the fit's background and
    escape."""
    sp, tot, _ = ti
    f = fit(ti, 'fit')
    for e, rs in enumerate([f.total] + f.each):
        src = tot if e == 0 else sp[e - 1]
        for k, r in enumerate(rs):
            assert set(r.escape) == {'x', 'y', 'size', 'error', 'shift'} and r.escape['error'] > 0
            assert r.escape['shift'] == pytest.approx(SHIFT, abs=1e-9)
            x = src[k][:, 0]
            w = (x >= f.window[0]) & (x <= f.window[1])
            np.testing.assert_allclose(r.escape_at(x[w]), r.escape['size'] * escape_template(src[k], SHIFT)[w],
                                       rtol=1e-9, atol=1e-9)
            line = r.model(x[w]) - r.escape_at(x[w]) - r.background_at(x[w])
            assert np.all(line > -1e-9)
    p = P.built_in('gauss')
    p['sum']['escape'] = 'fit'
    c = C.compare([p], tot, elements=sp, line_options=peaks.FitOptions(n_peaks=1, centres=(LINE,), x_range=BOX))
    for element in (None, 1):
        d = c.curves('gauss', 5, element)
        assert np.max(d['escape']) > 0.05 * np.max(d['core'])        # about 9 % at this point
        np.testing.assert_allclose(d['core'] + d['tail'] + d['step'] + d['background'] + d['held'] + d['extra'] +
                                   d['escape'], d['model'], rtol=1e-10, atol=1e-12)
    for element in (None, 2):
        spec = tot[3] if element is None else sp[element][3]
        out = B.pieces(f, spec, 3, element=element)
        esc = [it for it in out['items'] if it['name'] == 'escape']
        assert len(esc) == 1 and esc[0]['in_fit'] and esc[0]['fitted_inside_window']
        r = f.total[3] if element is None else f.each[element][3]
        x = out['x_kev']
        w = (x >= f.window[0]) & (x <= f.window[1])
        np.testing.assert_allclose(out['total'][w], r.background_at(x[w]) + r.escape_at(x[w]), rtol=1e-9, atol=1e-9)


def test_one_point_alone_equals_the_series_to_the_bit_with_the_escape_fitted(ti):
    """``fit_point`` with what the series fixes (the escape fitted on the series' sum among it) gives that point's
    fits to the bit, the escape's term included (the Fit setup tab's previews)."""
    sp, tot, _ = ti
    f = fit(ti, 'fit')
    held = E.held_from(f)
    for k in (0, 5):
        pf = E.fit_point(tot[k], [sp[e][k] for e in range(len(sp))], held, k)
        assert pf.combined == f.combined[k]
        assert pf.total.peaks[0].area == f.total[k].peaks[0].area and pf.total.escape['size'] == \
            f.total[k].escape['size']
        assert [r.escape['size'] for r in pf.each] == [f.each[e][k].escape['size'] for e in range(len(sp))]


def test_a_point_with_nothing_to_escape_into_the_window_gets_no_term_and_never_an_error_of_zero(ti):
    """An energy scan's low beams: at points 0 and 1 nothing lies 1.74 keV above the box (the beam below it, no
    scatter peak, the background cut there), so the escape's template is empty in the window, and point 2's is tiny
    (its counts there 1e-4 of the others'). The forced fit gives points 0 and 1 no escape term (its size would be no
    number: on a real scan an element's empty template came out with its size at its start and an error of 0) and
    reads their line within 4 of its errors; point 2's tiny template gets a finite size with an error above 0, and the
    other points keep theirs."""
    sp, tot, truth = ti
    sp = [list(s) for s in sp]
    tot = list(tot)
    rng = np.random.default_rng(7)
    u = (X - X.mean()) / (X.max() - X.mean())
    cut = 5.70
    for k, keep in ((0, 0.0), (1, 0.0), (2, 1e-4)):
        mu0 = truth[k] * gauss(X, LINE, detector_fwhm(LINE)) + (40.0 - 10.0 * u) * np.where(X < cut, 1.0, keep)
        if keep:
            mu0 = mu0 + 4e5 * DX * gauss(X, BEAM, detector_fwhm(BEAM)) * keep
        mu = mu0 + SCALE * escape_template(np.column_stack([X, mu0]), SHIFT)
        ys, vs = 0.0, 0.0
        for e, sh in enumerate(SHARES):
            c = rng.poisson(sh * mu).astype(float) if not keep else sh * mu    # point 2 noise-free, so the tiny
            s = np.sqrt(np.maximum(c, 1.0))                                     # template is never zero
            sp[e][k] = np.column_stack([X, c, s])
            ys, vs = ys + c, vs + s ** 2
        tot[k] = np.column_stack([X, ys, np.sqrt(vs)])
    f = fit((sp, tot), 'fit')
    assert f.series['escape']['used']
    for k in (0, 1):
        assert not getattr(f.total[k], 'escape', None)
        assert not any(getattr(f.each[e][k], 'escape', None) for e in range(len(sp)))
        assert abs(f.total[k].peaks[0].area - truth[k]) < 4 * f.total[k].peaks[0].area_err
    for k in range(2, len(tot)):
        for r in [f.total[k]] + [f.each[e][k] for e in range(len(sp))]:
            assert r.escape and np.isfinite(r.escape['size'])
            assert np.isfinite(r.escape['error']) and r.escape['error'] > 0
    assert f.total[2].escape['error'] > 10 * f.total[5].escape['error']


# --- everything together: the generator's own escape under the scatter held, the tail and the family's Kbeta ---
FE, FE_BEAM = 'Fe', 8.0
NOISES, SHARES3, MON, CAL = (0.115, 0.12, 0.13), (0.4, 0.3, 0.3), 1e5, (0.0, 0.01, 0.0)


def fe_scan(seed=0, n=6, escape=1.3, amount=3e5, elastic=1e6):
    """tests/synthetic/mca.py at a fixed 8 keV beam: Fe K rising over n points on three elements, the elastic's and
    Compton's escape 1.3 x Reed's fraction (about one line width below Fe Kalpha). Returns (spectra, total, the
    line's Kalpha per point in the spectra's units with the detector's low tail, the scatter's shapes)."""
    from synthetic import mca
    import test_scatter as T
    from lss_core.fitcore import scatter as S
    rng = np.random.default_rng(seed)
    beam = mca.Beam(energy=FE_BEAM, angle=95.0, compton_model='shells')
    spectra, total, truth = [[] for _ in NOISES], [], []
    for k in range(n):
        a = amount * (0.3 + k / n)
        ys = vs = q = 0.0
        for e, (nz, sh) in enumerate(zip(NOISES, SHARES3)):
            det = mca.Detector(noise=nz, tail=0.01, tail_slope=0.15, shelf=2e-3, escape=escape)
            s = mca.spectrum({FE: a * sh}, elastic=elastic * sh, beam=beam, detector=det, background=1.0, calib=CAL,
                             channels=1000)
            c = rng.poisson(s.expected).astype(float)
            y, sg = c / MON, np.sqrt(np.maximum(c, 1.0)) / MON
            spectra[e].append(np.column_stack([s.energy, y, sg]))
            ys, vs = ys + y, vs + sg ** 2
            q += s.part(sources=('%s Ka1' % FE, '%s Ka2' % FE), kinds=('peak', 'tail')).sum() * 0.01 / MON
        total.append(np.column_stack([s.energy, ys, np.sqrt(vs)]))
        truth.append(q)
    edge = mca.ELEMENTS[FE][0]
    shapes = [S.ScatterShape(edge, dict(T.TRUE, noise=nz, escape=0.0), {}, 0.0, 1) for nz in (0.12,) + NOISES]
    return spectra, total, np.array(truth), shapes, edge, mca.line_energy(FE)


def test_with_the_scatter_held_the_tail_and_the_familys_kbeta_on_the_sum_and_each_element():
    """The escape fitted beside the held scatter, the tail and the family's Kbeta (free ratio, inside the window): on
    the sum and on each element every point holds the line, Kbeta, the held scatter and the escape's term (its size
    near the drawn 1.3, whose shape is the generator's own escape peak, not the template); the combined reads within
    1 % and 3 errors of the truth, and nearer it on average than the strip at Reed's fraction."""
    sp, tot, truth, shapes, edge, line = fe_scan()
    fo = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                          x_range=(line - 0.45, line + 0.85), centres=(line,))
    base = E.ElementsOptions(line_options=fo, scatter='model', beam_kev=[FE_BEAM] * len(tot), edge_kev=edge,
                             scatter_shapes=shapes, shape='tail', family='Fe K', family_lines='window',
                             family_ratios='free')
    got = {}
    for mode in ('fit', True):
        f = E.fit_elements(sp, tot, replace(base, strip_escapes=mode))
        ca = np.array([c['area'] for c in f.combined])
        ce = np.array([c['area_err'] for c in f.combined])
        got[mode] = (ca / truth - 1, (ca - truth) / ce, f)
    rel, pull, f = got['fit']
    assert f.series['escape']['used'] and "the Si escape fitted on the series' sum" in f.combined[0]['method']
    assert np.all(np.abs(rel) < 0.01) and np.all(np.abs(pull) < 3), (rel, pull)
    assert np.mean(np.abs(rel)) < np.mean(np.abs(got[True][0]))
    for rs in [f.total] + f.each:
        for r in rs:
            assert len(r.peaks) == 2 and len(r.held) and 0.4 < r.escape['size'] < 2.0, (len(r.peaks), r.escape)
    assert f.line_shape['kind'] == 'tail' and f.scatter['held'][0] == f.scatter['held'][1]


def test_a_preset_and_the_mca_window_pass_the_escape_through():
    """The Fit setup tab's Si escape row (``sum.escape``) reaches the per-element fit: 'fit' and 'auto' as they are,
    'strip' and 'none' as True and False (today's text, byte for byte); the words that said the per-element fit
    strips it are gone. The MCA window's escape setting reaches it the same way (``preset_options``)."""
    from lss_core import mcaelements_fit as F
    fo = peaks.FitOptions(n_peaks=1, centres=(LINE,), x_range=BOX)
    for name, want in (('strip', True), ('none', False), ('auto', 'auto'), ('fit', 'fit')):
        p = P.built_in('gauss')
        p['sum']['escape'] = name
        po = P.to_options(p, fo)
        assert po.elements.strip_escapes == want and type(po.elements.strip_escapes) is type(want)
        assert not any('do not fit it' in w for w in po.words)
        eo, notes = F.preset_options(P.built_in('gauss'), fo, None, name)
        assert eo.strip_escapes == want and type(eo.strip_escapes) is type(want)
        assert not any('does not fit it' in n for n in notes)
    rows = {o.path: o for o in P.OPTIONS}
    assert rows['sum.escape'].acts_on == 'both'


def _drawn(scale, n=4, elastic=4e4):
    """``n`` spectra without noise (the expected counts, sigma their square root): ``series``' line (its third
    point's area), its elastic peak (``elastic``) and background, and their escape drawn at ``scale`` x Reed's
    fraction at ``SHIFT`` (negative: a dip where the escape would stand, no escape at all)."""
    u = (X - X.mean()) / (X.max() - X.mean())
    mu0 = 20000.0 * 0.55 * DX * gauss(X, LINE, detector_fwhm(LINE)) + elastic * DX * gauss(X, BEAM, detector_fwhm(BEAM)) \
        + 40.0 - 10.0 * u
    mu = mu0 + scale * escape_template(np.column_stack([X, mu0]), SHIFT)
    assert mu.min() > 0
    return [np.column_stack([X, mu, np.sqrt(mu)]) for _ in range(n)]


def test_the_guard_strips_an_escape_fitted_more_than_a_factor_5_from_the_strips_size(ti):
    """The guard (#739, the owner's answer of 2026-12-19, "Fall back to stripping"; ``fluorescence.ESCAPE_SIZE_FACTOR``):
    the escape drawn at 1.3 x Reed's fraction is found there (the test above), more than 5 x the strip's 0.2 x his
    fraction, so with ``escape_scale`` 0.2 'fit' and 'auto' strip at 0.2, to the bit, and the notes say why; with the
    strip at Reed's fraction (1) or at the drawn 1.3 the fitted escape is kept."""
    f0 = fit(ti, 'strip', escape_scale=0.2)
    for mode in ('fit', 'auto'):
        f = fit(ti, mode, escape_scale=0.2)
        esc = f.series['escape']
        assert esc['guarded'] and not esc['used'] and abs(esc['scale'] - SCALE) < 0.05, esc
        assert "is too large (the guard, #739" in f.notes and "stripped at 0.2 x Reed's fraction" in f.notes, f.notes
        assert numbers(f) == numbers(f0)
    for s in (1.0, 1.3):
        esc = fit(ti, 'fit', escape_scale=s).series['escape']
        assert esc['used'] and not esc['guarded']


def test_the_guard_strips_a_negative_escape_and_fit_lines_says_the_scale_it_stripped_at():
    """An escape fitted negative is no escape (card s100: -8.4 and -6.4 x Reed's fraction on two real energy scans).
    Spectra without noise with a dip where the escape would stand (-0.3 x Reed's fraction): the forced fit on the sum
    reads the dip (-0.3, at the drawn offset), the guard strips at the scale given, and Fit lines' result, forced, is
    its strip's to the bit, its ``escape_scale`` the scale it stripped at (it said 1 under 'fit' before)."""
    from lss_core.fitcore import fluorescence as fluo
    data = _drawn(-0.3)
    tot = np.column_stack([X, np.sum([d[:, 1] for d in data], axis=0), np.sqrt(np.sum([d[:, 1] for d in data], 0))])
    esc = fluo.fit_escape(tot, LINE, detector_fwhm(LINE), BOX, force=True)
    assert esc['guarded'] and not esc['used'] and esc['scale'] == pytest.approx(-0.3, abs=0.01)
    assert esc['shift'] == pytest.approx(SHIFT, abs=0.0041) and 'is negative (the guard, #739' in esc['why']
    kept = fluo.fit_escape(np.column_stack([X, tot[:, 1] + 1.6 * escape_template(tot, SHIFT), tot[:, 2]]), LINE,
                           detector_fwhm(LINE), BOX, force=True)
    assert kept['used'] and kept["scale"] == pytest.approx(1.3, abs=0.01)     # the dip filled to 1.3 x his: kept
    fo = peaks.FitOptions(n_peaks=1, centres=(LINE,), x_range=BOX)
    forced = fluo.fit_line_series(data, fo, strip_escapes='fit', escape_scale=1.2)
    strip = fluo.fit_line_series(data, fo, strip_escapes=True, escape_scale=1.2)
    assert forced['escape']['guarded'] and forced['escape_scale'] == 1.2 == strip['escape_scale']
    assert [(r.peaks[0].area, r.peaks[0].area_err) for r in forced['each']] == \
        [(r.peaks[0].area, r.peaks[0].area_err) for r in strip['each']]
