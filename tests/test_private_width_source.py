"""#739 step 3 (where the line's width comes from in the per-element fit) on the owner's real seven-element energy scans
(rule 16; private data, not in the repository, skipped where absent, as on CI). The scans are those of
``tests/test_private_mca_elements.py``'s list; nothing here names them, and the tests refer to its entries by index.

Built-in tail-scatter (the tail, the step and the scatter held, the Gaussian core) with its Width from set to the
series sum's and to the detector's, on the whole scan as the window's per-element fit runs it (the scan's own escape
scale, as #760's test does; the window's sum fit takes the preset's width as the window does; card s97, the private
trail), against the same preset with the width pulled (auto, every built-in's):

- it fits: no failure, every area and error finite (the sum's at each point, Combined, each element's), the width
  held at one value at every point, the sum's and each element's;
- held at the series' sums' fits, each element's width lies within the range of its pulled widths at the strong
  points (it is fitted on that element's own sum with the same model; measured on card s97, 153.7 to 161.8 eV on the
  first scan, whose pulled widths run 128 to 175 eV, and 141.5 to 150.2 eV on the second, 123 to 165 eV);
- where the sum's line stands at 20 of its errors, Combined is within ``BOUND`` of the pulled width's (a bound that
  catches a held width read in the wrong units, which would move the areas by far more). Measured on card s97: on the
  first scan, whose line widens from about 143 to 170 eV over the scan as the rate rises, held at the sums' fits
  -4.0 to +8.4 % (median +2.8 %) and at the detector's (163 eV, the noise 0.12 keV as set: the beam moves over an
  energy scan, so the elastic gives no measurement) +0.2 to +12.8 % (median +6.8 %); on the second, whose width
  stays near 145 eV, -4.6 to +3.2 % and -3.3 to +3.6 % (medians +0.14 %). Which width is right is not decided here:
  the width's source is the user's choice, and every built-in stays pulled (on these scans the pulled width fits
  best: the sum's chi2/dof median 2.6 and 1.03, held 21 and 1.10 at the sums' fits, 25 and 3.2 at the
  detector's)."""
import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]
BOUND = 0.2


def _fit(k, width):
    from lss_core import fitlines, mcaelements_fit as F
    from lss_core.fitcore import elements as E
    from lss_core.fitcore import presets as P
    got = []
    real = E.fit_elements

    def keep(*a, **kw):
        got.append(real(*a, **kw))
        return got[-1]

    each, total, options, beams, _window = tpe._whole(k)
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], options['options'], True)
    p = P.built_in('tail-scatter')
    P.set_path(p, 'sum.width', width)
    opts = {kk: v for kk, v in options.items() if kk not in ('shape', 'scatter')}
    opts.update(escape_scale=esc['scale'], preset=p, detector_width=P.WIDTHS[width])
    E.fit_elements = keep
    try:
        fit = F.fit_elements(each, total, opts)
    finally:
        E.fit_elements = real
    return fit, got[-1]


def _fwhm(rows):
    return np.array([r.peaks[0].fwhm if r is not None else np.nan for r in rows])


@pytest.fixture(scope='module')
def pulled():
    return {}


@pytest.mark.slow
@pytest.mark.parametrize('width', ['sum', 'detector'])
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_a_held_width_fits_the_real_scan(k, width, pulled):
    if k not in pulled:
        pulled[k] = _fit(k, 'auto')
    ref, fc0 = pulled[k]
    fit, fc = _fit(k, width)
    assert not fit.failed and fc.options.width == width and fc0.options.width == 'pulled'
    for arr in (fit.total_I, fit.total_dI, fit.combined['I'], fit.combined['dI']):
        assert np.all(np.isfinite(np.asarray(arr, float)))
    for e in fit.each:
        i = np.asarray(fit.each[e]['I'], float)
        assert np.all(np.isfinite(np.asarray(fit.each[e]['dI'], float)[np.isfinite(i)]))
    hw = fc.series['held_width']
    wt = _fwhm(fc.total)
    assert np.all(wt[np.isfinite(wt)] == hw['total'])
    t, dt = np.asarray(ref.total_I, float), np.asarray(ref.total_dI, float)
    strong = np.isfinite(t) & (t > 20 * dt)
    assert strong.sum() > 0.3 * len(t)
    for e in range(len(fc.each)):
        we = _fwhm(fc.each[e])
        assert np.all(we[np.isfinite(we)] == hw['elements'][e])
        if width == 'sum':
            pw = _fwhm(fc0.each[e])[strong]
            assert np.nanmin(pw) <= hw['elements'][e] <= np.nanmax(pw), (e, hw['elements'][e], np.nanmin(pw),
                                                                         np.nanmax(pw))
    a, g = np.asarray(fit.combined['I'], float)[strong], np.asarray(ref.combined['I'], float)[strong]
    assert np.max(np.abs(a / g - 1)) < BOUND, np.max(np.abs(a / g - 1))
