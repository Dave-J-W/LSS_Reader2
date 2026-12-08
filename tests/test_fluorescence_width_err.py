"""#420: the error from the uncertainty of the sum's width (``fit_line_series``' ``width_err``), kept in its own
column (the owner, 2026-12-04: "Keep the error terms separate as this is more controlled"): what it is, where it
is None, its cap, its export, and that it makes the errors honest where the sum's width is poorly determined."""
import dataclasses
import os

import numpy as np
import pytest

from lss_core.fitcore import fluorescence as fluo, peaks
from lss_core.experiment import FluorescenceResult

LINE = 8.05                       # keV: Cu Kα
E_AXIS = np.arange(7.0, 9.1, 0.01)


def _curved(rng, area, n=10, bg=200.0, curve=1.0, wide=1.0):
    """``n`` spectra (energy, counts, σ) of a Gaussian line of ``area`` counts × keV/0.01 at LINE, ``wide`` × the
    detector's width, on #407's curved background: C102's synthetic set."""
    sd = wide * fluo.detector_fwhm(LINE) / (2 * np.sqrt(2 * np.log(2)))
    lam = bg * (1 + curve * ((E_AXIS - LINE) / 0.4) ** 2) + \
        area * 0.01 * np.exp(-0.5 * ((E_AXIS - LINE) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))
    return [np.column_stack([E_AXIS, y, np.sqrt(np.maximum(y, 1))])
            for y in (rng.poisson(lam).astype(float) for _ in range(n))]


def _box(**kw):
    fw = fluo.detector_fwhm(LINE)
    return peaks.FitOptions(background='quadratic', n_peaks=1, centres=(LINE,), x_range=(LINE - 2 * fw, LINE + 2 * fw),
                            **kw)


def _areas_at(data, b, fw):
    """Each spectrum's area with the sum's shape held and the line's width at ``fw`` (the definition, by hand)."""
    ref, j = b['ref'], b['j']
    r = dataclasses.replace(ref, peaks=[dataclasses.replace(p, fwhm=fw) if k == j else p
                                        for k, p in enumerate(ref.peaks)])
    _, each = peaks.fit_series(E_AXIS, [d[:, 1] for d in data], [d[:, 2] for d in data], b['options'],
                               reference=r)
    return np.array([e.peaks[j].area for e in each])


def test_the_width_error_is_half_the_area_change_at_the_width_plus_and_minus_its_error():
    """A line of 1500 counts at 1.4 × the detector's width: the sum's width is fitted with an error well below the
    cap, and each spectrum's width_err is half the change of its area between w + σ_w and w − σ_w. No area
    moves: the areas are those of the fit at w."""
    data = _curved(np.random.default_rng([420, 1]), 1500, wide=1.4)
    b = fluo.fit_line_series(data, _box(), strip_escapes=False)
    p = b['ref'].peaks[b['j']]
    assert not b['fallback'] and 0 < p.fwhm_err < fluo.WIDTH_ERR_CAP * p.fwhm
    we = np.array(b['width_err'])
    assert len(we) == len(data) and (we > 0).all()
    want = 0.5 * np.abs(_areas_at(data, b, p.fwhm + p.fwhm_err) - _areas_at(data, b, p.fwhm - p.fwhm_err))
    assert we == pytest.approx(want, rel=1e-9)
    assert _areas_at(data, b, p.fwhm) == pytest.approx([e.peaks[b['j']].area for e in b['each']], rel=1e-9)


def test_the_width_step_is_capped():
    """Where σ_w exceeds WIDTH_ERR_CAP × w, the step is the cap: the same numbers as σ_w set to the cap."""
    data = _curved(np.random.default_rng([420, 2]), 1500, wide=1.4)
    b = fluo.fit_line_series(data, _box(), strip_escapes=False)
    ref, j = b['ref'], b['j']
    w = ref.peaks[j].fwhm

    def with_err(e):
        r = dataclasses.replace(ref, peaks=[dataclasses.replace(p, fwhm_err=e) if k == j else p
                                            for k, p in enumerate(ref.peaks)])
        return fluo.width_errors(E_AXIS, data, None, 0.0, b['options'], r, j, True)

    assert with_err(5 * w) == pytest.approx(with_err(fluo.WIDTH_ERR_CAP * w), rel=1e-12)
    assert with_err(0.0) == [0.0] * len(data)
    assert np.isnan(with_err(float('nan'))).all()


def test_no_width_error_where_the_width_is_not_fitted_on_the_sum():
    """None for the fallback (no line, or since #446 a line that does not beat the detector's width by 25 in χ²),
    the detector's width (one spectrum by default, or asked for) and a width fixed in the options: there the error
    is conditional on the width given, as the fallback's words say. A line wider than the detector makes it, held
    from the sum, has its width error (before the rule the strong line at the detector's width had it too)."""
    rng = np.random.default_rng([420, 3])
    b = fluo.fit_line_series(_curved(rng, 0), _box(), strip_escapes=False)
    assert b['fallback'] and b['width_err'] is None
    strong = _curved(rng, 3000)
    assert fluo.fit_line_series(strong[:1], _box(), strip_escapes=False)['width_err'] is None
    assert fluo.fit_line_series(strong, _box(), strip_escapes=False, detector_width=True)['width_err'] is None
    assert fluo.fit_line_series(strong, _box(fwhm=0.17), strip_escapes=False)['width_err'] is None
    ruled = fluo.fit_line_series(strong, _box(), strip_escapes=False)
    assert 'lowers its chi2' in ruled['fallback'] and ruled['width_err'] is None
    wide = _curved(rng, 3000, wide=1.4)
    kept = fluo.fit_line_series(wide, _box(), strip_escapes=False)
    assert not kept['fallback'] and len(kept['width_err']) == len(wide)


@pytest.mark.slow       # 74 s on CI (#439); the width error's wiring is the three tests above, in quick
def test_the_width_error_makes_a_wide_line_honest(monkeypatch):
    """Known truth, 16 series of 10 (not one seed): a line of 1500 counts at 1.4 × the detector's width, where the
    sum's width is held but poorly determined. Measured 2026-12-04 (60 series, docs/notes/
    2026-12-04-width-error-column.md): pull SD 1.55 and 68 % coverage 0.46 with each area's own error; 0.99 and
    0.69 with width_err added in quadrature. Bounds: own error SD above 1.3; with width_err SD 0.85–1.15 and
    |mean| below 0.3. Since #446's line test most of these series are read at the detector's width (their line
    beats it by less than 25 in χ²), so the width error is measured with the line test off: it is a property of
    the sum's line wherever that line is used (before the rule these series used it with the defaults)."""
    monkeypatch.setattr(fluo, 'LINE_DELTA_CHI2', float('-inf'))
    own, tot = [], []
    for rep in range(16):
        data = _curved(np.random.default_rng([420, 1500, 14, rep]), 1500, wide=1.4)
        b = fluo.fit_line_series(data, _box(), strip_escapes=False, noise_set=True)
        assert not b['fallback']
        a = np.array([r.peaks[b['j']].area / 0.01 for r in b['each']])
        s = np.array([r.peaks[b['j']].area_err / 0.01 for r in b['each']])
        we = np.array(b['width_err']) / 0.01
        own += list((a - 1500) / s)
        tot += list((a - 1500) / np.hypot(s, we))
    own, tot = np.array(own), np.array(tot)
    assert own.std() > 1.3
    assert 0.85 < tot.std() < 1.15 and abs(tot.mean()) < 0.3


def test_save_writes_the_width_error_apart(tmp_path):
    """The scripting result writes _flu_width.txt beside _flu.txt: x, I, dI as in _flu.txt and dI_width in the
    same units; _flu.txt itself keeps its three columns. Not after a merge that changes the rows, and not for the
    fallback."""
    data = _curved(np.random.default_rng([420, 1]), 1500, wide=1.4)     # [420, 4] falls back: #446
    rows = [[k + 1, 0.01 * (k + 1), 10.0, 0.0, 0.0] for k in range(len(data))]
    res = FluorescenceResult(spectra=data, rows=[list(r) for r in rows], command='test')
    both = res.fit_lines(_box(), strip_escapes=False)
    name = str(tmp_path / 'a')
    res.save(name)
    flu = np.loadtxt(name + '_flu.txt')
    wid = np.loadtxt(name + '_flu_width.txt')
    assert flu.shape == (len(data), 3) and wid.shape == (len(data), 4)
    assert wid[:, :3] == pytest.approx(flu)
    assert wid[:, 3] == pytest.approx(np.array(both['width_err']) / both['step'])
    with open(name + '_flu_width.txt') as f:
        assert 'common to the series' in f.readline()
    res.rows = res.rows[:5]                                  # as after a merge: the rows no longer match
    res.save(str(tmp_path / 'b'))
    assert not os.path.exists(str(tmp_path / 'b') + '_flu_width.txt')
    none = FluorescenceResult(spectra=_curved(np.random.default_rng([420, 5]), 0),
                              rows=[list(r) for r in rows], command='test')
    none.fit_lines(_box(), strip_escapes=False)
    none.save(str(tmp_path / 'c'))
    assert none.lines['fallback'] and not os.path.exists(str(tmp_path / 'c') + '_flu_width.txt')
