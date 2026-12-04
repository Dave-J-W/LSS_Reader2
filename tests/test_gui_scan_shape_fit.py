"""The scan plot's shape fit only where it applies (#410; the owner, 2026-12-03: "The scan shape fit is for sh scans
and possibly other alignment scans (slits) ... We should only use it where it's applicable"): alignment scans and
single-motor scans outside a data series are fitted, once for a repeat selection; data scans are not, and their
title keeps only its File/S# line."""
import os

import pytest

import sweep

pytestmark = pytest.mark.gui

NX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                  'sample_data', 'NX_school', '2026sep', '20260923')


@pytest.fixture
def nx(window, qapp, tmp_path, monkeypatch):
    from lss_core.fitcore import peaks
    fits = []
    real = peaks.fit_scan

    def spy(*a, **k):
        fits.append(a)
        return real(*a, **k)
    monkeypatch.setattr(peaks, 'fit_scan', spy)
    window.openSpecFile(fname=NX)
    window.directory = str(tmp_path)
    return window, fits


def _select(w, qapp, scan):
    sweep._select_scans(w, qapp, [scan - 1])            # the list's rows are the NX scans in order
    assert w.selectedScanNums == [scan]
    return w.ui.specPlotMplWidget.canvas.ax


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
@pytest.mark.parametrize('scan, kind', [(7, 'reflectivity'), (11, 'gid'), (14, 'burn'), (1, None)])
def test_a_data_scan_or_a_motor_that_does_not_move_is_not_fitted(nx, qapp, recorder, scan, kind):
    w, fits = nx
    assert w.scanSeriesKind(scan) == kind
    ax = _select(w, qapp, scan)
    assert fits == [] and w.specFit is None and w.peakFWHM == '0' and w.specResidualItems == []
    assert ax.get_title() == 'File: %s S# %d' % (w.specFileName, scan)
    assert not any(line.get_label().startswith('Fit (') for line in ax.get_lines())
    assert recorder.exceptions == []


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_an_alignment_scan_is_fitted_and_a_repeat_selection_fits_it_once(nx, qapp, recorder):
    w, fits = nx
    assert w.scanSeriesKind(5) == 'alignment'
    ax = _select(w, qapp, 5)
    first = w.specFit
    assert len(fits) == 1 and first.kind == 'box' and 'Cen= ' in ax.get_title()
    assert any(line.get_label().startswith('Fit (box)') for line in ax.get_lines())
    _select(w, qapp, 7)                                  # a reflectivity scan between
    ax = _select(w, qapp, 5)
    assert len(fits) == 1 and w.specFit is first and 'Cen= ' in ax.get_title()
    assert recorder.exceptions == []


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_which_nx_scans_are_fitted(nx):
    w, _ = nx
    fitted = [n for n in range(1, 16) if w.scanShapeFitApplies(n)]
    assert fitted == [4, 5, 10, 13]                      # the sh scans; 1 and 2 are an oh that does not move


@pytest.mark.parametrize('command, fitted', [
    ('ascan s1vg 0 1 20 1', True),                       # a slit, over a range, in no series
    ('dscan oh -0.1 0.1 20 1', True),
    ('lup chi -1 1 20 1', True),
    ('a2scan sh -1 1 oh -0.1 0.1 20 1', True),           # an sh scan
    ('ascan s1vg 1 1 20 1', False),                      # does not move
    ('a2scan s1t 0 1 s1b 0 -1 20 1', False),             # two motors, not an sh scan
    ('escan 9.6 9.7 50 1', False),
    ('hklscan 0 0 0 0 0.01 0.1 5 1', False),
    ('ascan oh', False),
    ('ascan oh a b 20 1', False),
    ('', False),
])
def test_a_scan_in_no_series_is_fitted_when_it_moves_one_motor(window, monkeypatch, command, fitted):
    monkeypatch.setattr(window, 'scanSeriesKind', lambda n: None)
    window.specData[99] = {'ScanLine': ('#S 99  ' + command) if command else ''}
    assert window.scanShapeFitApplies(99) is fitted


@pytest.mark.parametrize('kind, fitted', [('alignment', True), ('reflectivity', False), ('gid', False),
                                          ('xfntr', False), ('energy', False), ('burn', False), ('other', False)])
def test_a_scan_of_a_series_is_fitted_only_as_an_alignment_scan(window, monkeypatch, kind, fitted):
    monkeypatch.setattr(window, 'scanSeriesKind', lambda n: kind)
    window.specData[99] = {'ScanLine': '#S 99  ascan oh -0.1 0.1 20 1'}
    assert window.scanShapeFitApplies(99) is fitted
