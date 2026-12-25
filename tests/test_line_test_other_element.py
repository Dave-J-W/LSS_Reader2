"""#762's line-test fix (the owner's choices of 2026-12-24, "Fix the line test, then ship" after private card s126 and
"Fit the other line too" after card s127):
Fit lines' line test refuses the sum's line where another element's group lies nearer it than the line asked for, or
within a quarter of the detector's width of it, and the series' sum shows that element (another of its groups, a peak
at its table ratio). The refused line falls back at the asked energy, never at the line the sum found, so a number still
comes out (``fluorescence.other_element_line``, called by ``elements._line_test`` and the chain copy), and the fallback
fits the named element's lines inside the box beside it, each held at its table energy (moved by the offset the sum
shows on its evidence line) and the detector's width, its area free (``fluorescence.other_lines_options``): the asked
element reads what is there, near zero where it is absent. They stay only where they lower the sum's BIC against the
same fallback without them (``fluorescence.other_lines_kept``, card s127 (7)).

On card s126's real lines, with #762's start the sum's line was the box's real peak: Mn Kβ passed as Dy Lα and Fe Kα,
Fe Kβ as Er Lα. Here the same cases are drawn on synthetic spectra (each line a Gaussian at the detector's width, a flat
background, Poisson counts, seeded), with controls where the asked element is there alone. Public synthetic data only.
"""
import numpy as np
import pytest

from lss_core.fitcore import fluorescence as fluo
from lss_core.fitcore import peaks

BEAM = 10.0
X = np.arange(1.0, 11.5, 0.01)


def _spectrum(lines, seed, background=30.0, elastic=2e5):
    """One spectrum on ``X``: ``lines`` [(keV, area counts)] as Gaussians at the detector's width, a flat background and
    the scatter peak at the beam energy; Poisson counts, sigma sqrt(max(N, 1))."""
    mu = np.full(len(X), background)
    for e, area in list(lines) + [(BEAM, elastic)]:
        w = fluo.detector_fwhm(e) / (2 * np.sqrt(2 * np.log(2)))
        mu = mu + area * 0.01 * np.exp(-0.5 * ((X - e) / w) ** 2) / (w * np.sqrt(2 * np.pi))
    n = np.random.default_rng(seed).poisson(mu).astype(float)
    return np.column_stack([X, n, np.sqrt(np.maximum(n, 1.0))])


def _family(key, total):
    """``key``'s lines under the beam as [(keV, area)], ``total`` counts over the family (the table's intensities)."""
    return [(e, total * i) for _, e, i in fluo.family_rows(key, BEAM)]


def _fit(lines, asked, family, seed=1, n=3, beam=BEAM):
    data = [_spectrum(lines, seed + k) for k in range(n)]
    o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(asked,),
                         x_range=(asked - 0.53, asked + 0.425))
    return fluo.fit_line_series(data, o, strip_escapes=False, family=family, beam_kev=beam, width_from_run=False)


def _number(both):
    """A number and a finite, positive error at every point."""
    errs = [r.peaks[both['j']].area_err for r in both['each']]
    return bool(both['each']) and all(np.isfinite(e) and e > 0 for e in errs)


DY_LA = 6.4952
CO_KA = 6.9303


def test_mn_kbeta_does_not_pass_as_dy_lalpha():
    """A source spectrum's Mn Kβ (6.490 keV) lies 0.005 keV from Dy Lα: the sum's line is credible by width and centre,
    but the sum shows Mn Kα at its table ratio, so the line is Mn's. It falls back at the asked energy, with a
    number."""
    both = _fit(_family('Mn K', 4e5), DY_LA, 'Dy L')
    assert "it is Mn's line" in both['fallback']
    assert both['fallback_kind'] != 'centre'               # never at the line the sum found
    assert _number(both)


def test_a_dy_line_alone_passes():
    """The control: Dy alone (its Lα and Lβ, no Mn). Mn Kβ is as near the sum's line as before, but the sum shows no Mn
    Kα, so nothing is refused and the sum's line is used."""
    both = _fit(_family('Dy L', 4e5), DY_LA, 'Dy L')
    assert both['fallback'] == ''
    assert _number(both)


def test_er_lalpha_does_not_pass_as_co_kalpha():
    """Er Lα1 (6.949 keV) lies 0.019 keV from Co Kα1, inside a quarter of the detector's width: on an Er spectrum the
    Co line asked for is refused as Er's, the sum showing Er's Lβ."""
    both = _fit(_family('Er L', 4e5), CO_KA, 'Co K')
    assert "it is Er's line" in both['fallback']
    assert _number(both)


def test_a_co_line_alone_passes():
    """The control: Co alone (Kα and Kβ). Er's Lα is as near, but the sum shows no Er Lβ: the Co line is used."""
    both = _fit(_family('Co K', 4e5), CO_KA, 'Co K')
    assert both['fallback'] == ''
    assert _number(both)


def test_the_asked_element_beside_the_other_one_still_passes():
    """Fe Kα asked where Mn is there too (Mn Kβ 0.086 keV above Fe Kα): the sum's line sits at Fe Kα, nearer the asked
    energy than Mn Kβ and farther from it than a quarter width, so Mn's presence refuses nothing."""
    both = _fit(_family('Fe K', 4e5) + _family('Mn K', 4e5), 6.404, 'Fe K')
    assert "Mn's line" not in both['fallback']
    assert _number(both)


def _pulls(lines, asked, family, truth=0.0, seeds=(1, 11, 21)):
    """The mean over the points of (area - ``truth``) / error, for each seed's series, and the fallback's words."""
    out, words = [], ''
    for seed in seeds:
        both = _fit(lines, asked, family, seed=seed)
        a = np.array([r.peaks[both['j']].area for r in both['each']])
        e = np.array([r.peaks[both['j']].area_err for r in both['each']])
        out.append(float(np.mean((a - truth) / e)))
        words = both['fallback']
    return np.array(out), words


def _truth(lines, asked, family):
    """The asked line's area where its element is there alone, the mean over the points (no other element: no line of
    another is fitted, whether the line test uses the sum's line or falls back at the detector's width)."""
    both = _fit(lines, asked, family, seed=101)
    assert 'the fallback fits' not in both['fallback']
    return float(np.mean([r.peaks[both['j']].area for r in both['each']]))


CR_KA = 5.4110
LA_LA = 4.6510


def test_a_gd_line_is_not_read_as_cr(monkeypatch):
    """Gd's Ll (5.362 keV) is 0.049 keV from Cr Kα: on a Gd spectrum the Cr box's peak is Gd's. The refusal alone read
    Cr at +8 sigma at the asked energy; with Gd's lines fitted beside it Cr reads zero within its error."""
    lines = _family('Gd L', 3e4)
    pulls, words = _pulls(lines, CR_KA, 'Cr K')
    assert "it is Gd's line" in words and "the fallback fits Gd's line" in words
    assert np.all(np.abs(pulls) < 3)
    monkeypatch.setattr(fluo, 'OTHER_FIT', False)              # the refusal as first built: the false reading
    assert np.all(_pulls(lines, CR_KA, 'Cr K')[0] > 5)


def test_an_nd_line_is_not_read_as_la():
    """Nd's Ll (4.633 keV) is 0.018 keV from La Lα: on an Nd spectrum La reads zero within its error."""
    pulls, words = _pulls(_family('Nd L', 3e4), LA_LA, 'La L')
    assert "the fallback fits Nd's line" in words
    assert np.all(np.abs(pulls) < 3)


def test_eu_lbeta1_is_not_read_as_fe(monkeypatch):
    """The owner's case: Eu Lβ1 (6.457 keV) read as Fe Kα. With Eu's lines fitted beside it the Fe reading falls to a
    third or less of the refusal's alone (its +8 sigma; Eu Lα's flank, just below the box, is not fitted, so a little
    stays)."""
    lines = _family('Eu L', 3e4)
    fitted, words = _pulls(lines, 6.400, 'Fe K')
    assert "the fallback fits Eu's lines" in words
    monkeypatch.setattr(fluo, 'OTHER_FIT', False)
    alone = _pulls(lines, 6.400, 'Fe K')[0]
    assert np.all(alone > 6) and np.all(fitted < 4) and np.all(fitted < alone / 2)


def test_real_fe_beside_eu_is_still_found(monkeypatch):
    """Fe there too (its Kα a quarter of Eu Lβ1's counts, Eu still the box's peak, so the line test refuses it): the
    fallback with Eu's lines finds Fe at more than 5 of its errors, nearer its true area than the refusal alone reads it."""
    truth = _truth(_family('Fe K', 7.5e3), 6.400, 'Fe K')
    lines = _family('Eu L', 3e4) + _family('Fe K', 7.5e3)
    both = _fit(lines, 6.400, 'Fe K')
    assert "the fallback fits Eu's lines" in both['fallback']
    a = np.array([r.peaks[both['j']].area for r in both['each']])
    e = np.array([r.peaks[both['j']].area_err for r in both['each']])
    assert np.all(a / e > 5)
    monkeypatch.setattr(fluo, 'OTHER_FIT', False)
    b0 = _fit(lines, 6.400, 'Fe K')
    a0 = np.array([r.peaks[b0['j']].area for r in b0['each']])
    assert np.all(np.abs(a - truth) < np.abs(a0 - truth))


def _areas(both):
    return np.array([r.peaks[both['j']].area for r in both['each']]), \
        np.array([r.peaks[both['j']].area_err for r in both['each']])


def test_the_named_lines_are_kept_only_where_they_lower_the_bic(monkeypatch):
    """Card s127 (7): the named element's lines stay in the fallback only where its fit of the sum with them has the
    lower BIC (chi2 + k ln n) than the same fallback without them. Where they lower it (a Gd spectrum's Cr box) they are
    fitted; where they would not (here forced: every peak costs more than any chi2 it removes) the fallback is the
    refusal alone, bit for bit, and says why. On census s118 that is 5 of the 155 refused lines, 4 of them boxes
    between two of the named element's strong lines whose background bent below zero between them."""
    lines = _family('Gd L', 3e4)
    kept = _fit(lines, CR_KA, 'Cr K')
    assert "the fallback fits Gd's line" in kept['fallback']
    monkeypatch.setattr(fluo, 'OTHER_FIT', False)
    alone = _fit(lines, CR_KA, 'Cr K')
    assert fluo.sum_bic(kept['ref']) < fluo.sum_bic(alone['ref'])
    monkeypatch.setattr(fluo, 'OTHER_FIT', True)
    monkeypatch.setattr(fluo, 'sum_bic', lambda r: 1e12 * len(r.peaks))
    back = _fit(lines, CR_KA, 'Cr K')
    assert "does not lower the sum's BIC" in back['fallback'] and 'the fallback fits' not in back['fallback']
    assert back['fallback'].startswith(alone['fallback'].split('; ')[0])
    for a, b in zip(_areas(back), _areas(alone)):
        assert np.array_equal(a, b)


@pytest.mark.parametrize('force', [False, True], ids=['kept', 'not kept'])
def test_the_chain_copy_keeps_and_drops_the_named_lines_as_the_engine_does(monkeypatch, force):
    """``tests/fit_lines_chain.py`` makes the same choice on the same sum, with the same words and numbers."""
    from fit_lines_chain import fit_line_series_before_9b as before
    if force:
        monkeypatch.setattr(fluo, 'sum_bic', lambda r: 1e12 * len(r.peaks))
    data = [_spectrum(_family('Gd L', 3e4), 1 + k) for k in range(3)]
    o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(CR_KA,),
                         x_range=(CR_KA - 0.53, CR_KA + 0.425))
    kw = dict(strip_escapes=False, family='Cr K', beam_kev=BEAM, width_from_run=False)
    new, old = fluo.fit_line_series(data, o, **kw), before(data, o, **kw)
    assert new['fallback'] == old['fallback']
    assert ("does not lower the sum's BIC" in new['fallback']) == force
    for a, b in zip(_areas(new), _areas(old)):
        assert np.allclose(a, b, rtol=1e-12, atol=0)


def test_without_a_beam_nothing_is_refused_as_another_element():
    """The line table needs the beam: without one the check is off and the line test is as before."""
    both = _fit(_family('Mn K', 4e5), DY_LA, 'Dy L', beam=None)
    assert "Mn's line" not in both['fallback']


def test_a_flank_is_not_a_peak():
    """The evidence must be a peak (``fluorescence.band_net``): a group on the side of a far stronger line, as Tb Lα
    (6.273 keV) on a card s126 spectrum's Fe Kα read 0.04 keV low, has one side band higher than its own and does not show
    its family; the stronger line itself, and a small line on a flat background, do."""
    x = np.arange(5.0, 8.0, 0.005)
    fe = 1e4 * np.exp(-0.5 * ((x - 6.364) / 0.068) ** 2)
    small = 50 * np.exp(-0.5 * ((x - 7.3) / 0.07) ** 2)
    y = 20 + fe + small
    w = fluo.detector_fwhm(6.3)
    assert fluo.band_net(x, y, y, 6.273, w)[2] is False           # on the flank: not a peak, however many sigma
    assert fluo.band_net(x, y, y, 6.364, w)[2] is True            # the strong line itself
    assert fluo.band_net(x, y, y, 7.3, fluo.detector_fwhm(7.3))[2] is True
    assert fluo.band_net(x, y, y, 7.95, w) == (0.0, 0.0, False)     # its side band past the data: nothing
