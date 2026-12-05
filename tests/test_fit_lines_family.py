"""#365: ``FluorescenceResult.fit_lines`` passes the line family and the beam energy to
``fit_line_series``, which fits a strong line of the element's own family just beyond the box as a
peak of its own (lss_core.fitcore.fluorescence.edge_lines; its tests are xrf-fitbench's
``test_fitcore_edge_lines.py``). Without them nothing changes: the window passes the beam (#459, for the
detector's width measured from the run) but not the family yet."""
import numpy as np

from lss_core.fitcore import fluorescence as fluo, peaks
from lss_core.experiment import FluorescenceResult

LINE = 8.05                       # keV: Cu Kα
E_AXIS = np.arange(7.0, 9.1, 0.01)


def _series(n=6, area=3000.0, bg=200.0):
    rng = np.random.default_rng([365, 1])
    sd = fluo.detector_fwhm(LINE) / (2 * np.sqrt(2 * np.log(2)))
    lam = bg + area * 0.01 * np.exp(-0.5 * ((E_AXIS - LINE) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))
    return [np.column_stack([E_AXIS, y, np.sqrt(np.maximum(y, 1))])
            for y in (rng.poisson(lam).astype(float) for _ in range(n))]


def _result(data):
    rows = [[k + 1, 0.01 * (k + 1), 10.0, 0.0, 0.0] for k in range(len(data))]
    return FluorescenceResult(spectra=data, rows=rows, command='test')


def _box():
    fw = fluo.detector_fwhm(LINE)
    return peaks.FitOptions(background='linear', n_peaks=1, centres=(LINE,), x_range=(LINE - 2 * fw, LINE + 2 * fw))


def test_family_and_beam_reach_the_fit(monkeypatch):
    seen = {}
    real = fluo.fit_line_series

    def spy(*a, **k):
        seen.update(k)
        return real(*a, **k)

    monkeypatch.setattr(fluo, 'fit_line_series', spy)
    _result(_series()).fit_lines(_box(), strip_escapes=False, family='Cu K', beam_kev=10.0)
    assert seen['family'] == 'Cu K' and seen['beam_kev'] == 10.0
    seen.clear()
    _result(_series()).fit_lines(_box(), strip_escapes=False)
    assert seen['family'] is None and seen['beam_kev'] is None


def test_without_a_family_nothing_changes():
    """Cu Kβ (8.9 keV) lies more than a detector width beyond this box, so even with the family no line is added,
    and the areas are those of the fit without it, bit for bit."""
    plain, fam = _result(_series()), _result(_series())
    a = plain.fit_lines(_box(), strip_escapes=False)
    b = fam.fit_lines(_box(), strip_escapes=False, family='Cu K', beam_kev=10.0)
    assert a['edge_lines'] == [] and b['edge_lines'] == []
    assert np.array_equal(np.asarray(plain.rows, float), np.asarray(fam.rows, float))
