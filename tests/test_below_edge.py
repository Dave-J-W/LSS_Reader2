"""Below the edge, the cheap model (lss_core.fitcore.elements: below_edge, _below_point; LSS_Reader2 #810, the
owner's order of 2026-12-22: "Pre-edge is not an interesting place to spend resources on"; card s123 in the private
trail). Synthetic: test_scatter.py's edge scan, three elements, two points more than 30 eV below the Zn K edge and
four above it.

- The rule: a point is below where its beam + BELOW_EDGE_KEV excites no line of the line's family near the line.
- The points below take the cheap model (the line held at the energy asked for, no tail, step or family lines,
  solved linearly); every point above it is the fit of before, to the bit.
- A scan with no point above the edge makes no shape fit on the series' sums and no law's first pass.
- Where no scatter is held, the cheap fit's box stops below the scatter peak, and its background goes up to the
  cubic where the BIC of the sum's fit says so (the scatter's low side rises across the box).
- Each fit keeps the lowest BIC of the cheap model with the background up to the cubic, the resonant Raman peak and
  the scatter's escape (each a width or more from the line).
- A box reaching the scatter peak or its escape stops clear of both.
- An empty element (no count, no sigma) reads no line at one count's error.
- The guard never refits below the edge (way out (a)); the law leaves a degenerate first-pass point out (way out (d)).
"""
import types

import numpy as np
import pytest

from lss_core.fitcore import elements as E
from lss_core.fitcore import peaks
from test_fit_point import NO_SCATTER, _options
from test_scatter import EDGE, LINE, edge_scan

# a box reaching the scatter peak, as #789's 'wide' does (its top 1.0 keV above the line). Its bottom is 0.5 keV under
# the line, not 'wide''s 0.9: on this scan 0.9 under the line is 0.07 keV above the scatter's Si escape (the beam
# - 1.74 keV), whose edge in the box no background can follow (card s123: -10 sigma, chi2/dof 2.2, the escape stripped
# or not)
WIDE = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                        x_range=(LINE - 0.5, LINE + 1.0), centres=(LINE,))


@pytest.fixture(scope='module')
def scan():
    spectra, total, beams, _, shapes = edge_scan()
    return spectra, total, beams, shapes


def _first(scan, n=2):
    """The scan's first ``n`` points: all below the edge."""
    spectra, total, beams, shapes = scan
    return [list(sp[:n]) for sp in spectra], list(total[:n]), np.asarray(beams)[:n], shapes


def test_the_rule_is_the_beam_more_than_30_ev_under_the_edge_of_the_lines_family():
    beams = [EDGE - 0.5, EDGE - 0.031, EDGE - 0.029, EDGE + 0.1, float('nan')]
    assert E.below_edge(LINE, beams, 5) == [True, True, False, False, False]
    assert E.below_edge(LINE, beams, 5, family='Zn K') == [True, True, False, False, False]
    assert E.below_edge(LINE, EDGE - 0.5, 3) == [True] * 3                   # one beam for every point
    assert E.below_edge(None, beams, 5) is None                              # no line asked for
    assert E.below_edge(LINE, None, 5) is None                               # no beam
    assert E.below_edge(LINE, beams, 5, family='Pb L') is None               # not the line's family


def test_the_points_below_take_the_cheap_model_and_those_above_are_as_before(scan, monkeypatch):
    spectra, total, beams, shapes = scan
    below = E.below_edge(LINE, beams, len(beams))
    assert below == [True, True, False, False, False, False]
    for kw in (dict(), dict(shape='tail', shape_free=('tail_kev',), shape_pull={'tail_kev': 0.01},
                            shape_pull_target='law')):
        opt = _options(beams, shapes, **kw)
        new = E.fit_elements(spectra, total, opt)
        with monkeypatch.context() as m:
            m.setattr(E, 'below_edge', lambda *a, **k: None)                # the fit of before
            old = E.fit_elements(spectra, total, opt)
        assert 'below the edge: 2 of 6 points' in new.notes and 'below the edge' not in old.notes
        for k, b in enumerate(below):
            fits = [new.total[k]] + [r[k] for r in new.each]
            if b:
                for r in fits:
                    assert 'the cheap model' in r.message, r.message
                    assert abs(r.peaks[0].area) < 3 * r.peaks[0].area_err, (k, r.peaks[0])   # no line there
                    assert r.chi2_dof < 1.5, (k, r.chi2_dof)
                assert all('the cheap model' in w for w in [new.point_flags[k][-1]] + [f[k][-1] for f in new.flags])
            else:
                olds = [old.total[k]] + [r[k] for r in old.each]
                assert [(r.peaks[0].area, r.peaks[0].area_err) for r in fits] == \
                       [(r.peaks[0].area, r.peaks[0].area_err) for r in olds], k
                assert new.combined[k]['area'] == old.combined[k]['area']


def test_a_scan_with_no_point_above_its_edge_fits_no_shape_and_makes_no_first_pass(scan, monkeypatch):
    spectra, total, beams, shapes = _first(scan)
    passes = []
    real = E._points

    def counted(*a, **kw):
        passes.append(1)
        return real(*a, **kw)

    def no_shapes(*a, **kw):
        raise AssertionError("the series' shapes are fitted with no point above the edge")

    monkeypatch.setattr(E, '_points', counted)
    monkeypatch.setattr(E, '_series_shapes', no_shapes)
    opt = _options(beams, shapes, **dict(NO_SCATTER, beam_kev=list(beams), shape='tail', shape_free=('tail_kev',),
                                         shape_pull={'tail_kev': 0.01}, shape_pull_target='law'))
    fit = E.fit_elements(spectra, total, opt)
    assert len(passes) == 1
    assert "no point is above it, so the series' shape fits and the law's first pass are not made" in fit.notes
    for r in [*fit.total] + [q for rs in fit.each for q in rs]:
        assert 'the cheap model' in r.message and abs(r.peaks[0].area) < 3 * r.peaks[0].area_err


def test_with_no_scatter_held_the_cheap_fits_box_stops_below_the_scatter_peak(scan):
    """A box reaching the scatter peak (#789's 'wide'), no scatter held: below the edge the fit stops 0.5 keV under
    the beam (scatter.SIZE_LO), so the peak is not in it unmodelled; the fits describe their data."""
    spectra, total, beams, shapes = _first(scan)
    opt = _options(beams, shapes, **dict(NO_SCATTER, beam_kev=list(beams), line_options=WIDE))
    fit = E.fit_elements(spectra, total, opt)
    for k, b in enumerate(beams):
        top = b - 0.5
        assert top < LINE + 1.0
        for r in [fit.total[k]] + [rs[k] for rs in fit.each]:
            assert "the box's top at %.4g keV, below the scatter peak" % top in r.message, r.message
            assert r.window[1] <= top + 1e-9 and r.chi2_dof < 1.5, (r.window, r.chi2_dof)
            assert abs(r.peaks[0].area) < 3 * r.peaks[0].area_err


def test_with_no_scatter_held_the_background_order_is_the_lowest_bic(scan, monkeypatch):
    """Nothing models the scatter's low side: a straight background reads it as a line far below zero, and the order
    the BIC of the sum's fit picks (here the cubic) reads no line and describes the data (card s123)."""
    spectra, total, beams, shapes = _first(scan)
    opt = _options(beams, shapes, **dict(NO_SCATTER, beam_kev=list(beams)))
    fit = E.fit_elements(spectra, total, opt)
    with monkeypatch.context() as m:
        m.setattr(E, '_bic', lambda res, at: 0.0)                      # every order up "no better": the series' own
        straight = E.fit_elements(spectra, total, opt)
    for k in range(len(beams)):
        r, s = fit.total[k], straight.total[k]
        assert '(the lowest BIC)' in r.message and 'lowest BIC' not in s.message
        assert s.peaks[0].area < -20 * s.peaks[0].area_err and s.chi2_dof > 100, (s.peaks[0], s.chi2_dof)
        assert abs(r.peaks[0].area) < 3 * r.peaks[0].area_err and r.chi2_dof < 1.5, (r.peaks[0], r.chi2_dof)
        n = r.points
        bic = lambda q, k_: q.chi2_dof * (n - k_) + k_ * np.log(n)
        assert bic(r, 1 + 4) < bic(s, 1 + 2)                            # the line and 4 terms against 2


def test_a_box_reaching_the_scatter_peak_and_its_escape_stops_clear_of_both(scan):
    """A box from 1.0 keV under the line to 1.0 above it (as #789's 'wide') reaches the scatter's Si escape (the beam -
    1.740 keV) and, above, the scatter peak, which the cheap model does not follow. Below the edge its fit's box runs
    from 1.5 of the escape's widths above the escape to scatter.LINE_GAP above the line (with no scatter held, to the
    beam - 0.5 keV), and its fits describe their data and read no line, held scatter or not (card s123: on the
    census's 'wide' the fits worse by BIC went from 32 % to 12 % on three scans)."""
    from lss_core.fitcore import fluorescence, scatter
    spectra, total, beams, shapes = _first(scan)
    box = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                           x_range=(LINE - 1.0, LINE + 1.0), centres=(LINE,))
    for kw in (dict(), dict(NO_SCATTER, beam_kev=list(beams))):
        fit = E.fit_elements(spectra, total, _options(beams, shapes, **dict(kw, line_options=box)))
        for k, b in enumerate(beams):
            esc = b - 1.740
            lo = esc + 1.5 * fluorescence.detector_fwhm(esc, 0.12)
            for r in [fit.total[k]] + [rs[k] for rs in fit.each]:
                assert 'clear of the scatter peak and its escape' in r.message, r.message
                assert abs(r.window[0] - lo) < 0.02 and r.window[1] <= LINE + scatter.LINE_GAP + 1e-9, r.window
                assert r.chi2_dof < 1.5 and abs(r.peaks[0].area) < 3 * r.peaks[0].area_err, (r.chi2_dof, r.peaks[0])


def test_an_empty_element_below_the_edge_reads_no_line_at_one_counts_error(scan):
    """An element with no count and no sigma at a point below the edge, only the escape strip's residue (a few
    channels 1e-8 of a count below zero; card s123's census met one): the cheap fit reads no line, at chi2 0 and an
    error of one count in the series' scale, not the residue's (chi2/dof 7e17, an error 1e-18)."""
    spectra, total, beams, shapes = _first(scan)
    spectra = [list(sp) for sp in spectra]
    d = np.array(spectra[1][0], float)
    d[:, 1:] = 0.0
    i = int(np.argmin(np.abs(d[:, 0] - (LINE + 0.2))))
    d[i:i + 2, 1] = -3.4e-8                                     # in the box
    spectra[1][0] = d
    fit = E.fit_elements(spectra, total, _options(beams, shapes))
    r = fit.each[1][0]
    assert 'the cheap model' in r.message and 'the guard' not in r.message, r.message
    assert r.chi2_dof == 0.0 and r.peaks[0].area == 0.0
    near = fit.each[1][1]                                       # the same element at a point with counts
    assert 0.01 < r.peaks[0].area_err / near.peaks[0].area_err < 100, (r.peaks[0], near.peaks[0])


def test_below_the_edge_the_guard_widens_and_never_refits(scan, monkeypatch):
    """Way out (a): every fit below the edge made degenerate, the scatter held: the guard widens each error to cover
    the line absent and never asks whether the held scatter is the cause (no refit)."""
    spectra, total, beams, shapes = _first(scan)

    def asked(*a, **kw):
        raise AssertionError('the guard asked for a refit below the edge')

    monkeypatch.setattr(E, '_degenerate', lambda res: True)
    monkeypatch.setattr(E, '_held_is_the_cause', asked)
    fit = E.fit_elements(spectra, total, _options(beams, shapes))
    for r in [*fit.total] + [q for rs in fit.each for q in rs]:
        assert 'the guard (#810)' in r.message and 'its error widened' in r.message, r.message
        assert r.peaks[0].area_err >= abs(r.peaks[0].area)


def _res(area, err, chi2_dof, tail_kev):
    return types.SimpleNamespace(peaks=[types.SimpleNamespace(area=area, area_err=err)], chi2_dof=chi2_dof,
                                 line_shape={'tail_kev': tail_kev})


def test_the_law_leaves_a_degenerate_first_pass_point_out():
    """Way out (d): a first-pass point whose fit is degenerate (the guard is off in that pass) is left out of the
    law's points, as if its line did not stand there: the targets are those made without it."""
    opt = types.SimpleNamespace(rates=None, shape_pull={'tail_kev': 0.01})
    s = dict(free=('tail_kev',))
    f = np.ones((1, 4))
    good = [_res(100.0, 1.0, 1.0, 0.03), _res(110.0, 1.0, 1.0, 0.031), _res(120.0, 1.0, 1.0, 0.032)]
    bad = _res(1e5, 1e-3, 1e9, 0.3)                              # strong by its tiny error, degenerate
    gone = _res(float('nan'), 1.0, 1.0, 0.3)                     # the same point, its line not standing
    with_bad = E._pull_targets(opt, s, (good + [bad], [good + [bad]]), f)[0]
    without = E._pull_targets(opt, s, (good + [gone], [good + [gone]]), f)[0]
    for part in ('total',):
        np.testing.assert_array_equal(with_bad[part]['tail_kev'], without[part]['tail_kev'])
    np.testing.assert_array_equal(with_bad['elements'][0]['tail_kev'], without['elements'][0]['tail_kev'])
    s_below = dict(s, below=[False, False, False, True])         # a point below the edge is left out too
    np.testing.assert_array_equal(
        E._pull_targets(opt, s_below, (good + [_res(1e5, 1.0, 1.0, 0.3)], [good + [_res(1e5, 1.0, 1.0, 0.3)]]),
                        f)[0]['total']['tail_kev'], without['total']['tail_kev'])
