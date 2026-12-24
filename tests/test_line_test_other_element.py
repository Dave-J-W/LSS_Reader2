"""#762's line-test fix (the owner's choice of 2026-12-24, "Fix the line test, then ship", after private card s126):
Fit lines' line test refuses the sum's line where another element's group lies nearer it than the line asked for, or
within a quarter of the detector's width of it, and the series' sum shows that element (another of its groups, a peak
at its table ratio). The refused line falls back at the asked energy, never at the line the sum found, so a number still
comes out (``fluorescence.other_element_line``, called by ``elements._line_test`` and the chain copy).

On card s126's real lines, with #762's start the sum's line was the box's real peak: Mn Kβ passed as Dy Lα and Fe Kα,
Fe Kβ as Er Lα. Here the same cases are drawn on synthetic spectra (each line a Gaussian at the detector's width, a flat
background, Poisson counts, seeded), with controls where the asked element is there alone. Public synthetic data only.
"""
import numpy as np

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
