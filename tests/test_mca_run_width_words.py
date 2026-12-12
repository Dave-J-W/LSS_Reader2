"""#459's run-width refusal in the window's words (gidder, 2026-12-08, on #531's real energy scans): when the elastic
peak is found at the edge of its search and the selected spectra's #Energy spans more than 1 eV, the cause is the beam
moving across the selection, not an energy calibration that is off. Words only; nothing measured or used changes."""
from lss_core.fitcore import fluorescence
from mainwindow import MainWindow

why = MainWindow.mcaRunWidthWhy
EDGE = fluorescence.ELASTIC_SEARCH_KEV - fluorescence.ELASTIC_CENTRE_EDGE / 2   # inside the edge band
CORE = 'the energy calibration or the beam energy is off'


def _meas(off):
    return dict(why='... at the edge of its search: ' + CORE, centre=10.0 + off)


def test_an_energy_scan_at_the_edge_names_the_moving_beam():
    said = why(_meas(EDGE), 10.0, [10.0, 10.05, 10.1])
    assert 'changes across the selection (10 to 10.1 keV)' in said
    assert CORE not in said and fluorescence.SET_NOISE in said
    assert why(_meas(-EDGE), 10.0, [9.9, 10.0]).count('-0.14') == 1       # the sign of the offset kept


def test_one_energy_keeps_the_cores_reason():
    assert why(_meas(EDGE), 10.0, [10.0, 10.0, 10.0005]) == _meas(EDGE)['why']   # within 1 eV: one energy
    assert why(_meas(EDGE), 10.0, []) == _meas(EDGE)['why']                      # no #Energy


def test_other_reasons_are_not_reworded():
    off = fluorescence.ELASTIC_SEARCH_KEV - 3 * fluorescence.ELASTIC_CENTRE_EDGE  # not at the edge
    m = dict(why='the elastic peak\'s width is at its bound', centre=10.0 + off)
    assert why(m, 10.0, [10.0, 10.1]) == m['why']
    assert why(dict(why='no beam energy', centre=None), None, [10.0, 10.1]) == 'no beam energy'
    assert why(None, 10.0, [10.0, 10.1]) == 'not used'
