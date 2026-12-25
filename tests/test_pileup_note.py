"""#656: the window's note on high-rate MCA scans (``pileup.high_rate_note``), from #631's pile-up test (card s62):
the threshold, the loss estimate from the elements' rates, and the words. The window shows it; nothing here changes
a number."""
import math
from types import SimpleNamespace

import numpy as np

from lss_core import pileup


def _rates(per_point_mean, n_el=7, spread=0.2):
    """(P, E) rates whose mean over the elements at each point is ``per_point_mean`` (counts/s)."""
    m = np.asarray(per_point_mean, float)[:, None]
    tilt = np.linspace(-spread, spread, n_el)[None, :]
    return m * (1.0 + tilt)


def test_a_low_rate_scan_gets_no_note():
    assert pileup.high_rate_note(_rates([2e4, 5e4, 9.9e4])) is None
    assert pileup.high_rate_note(np.full((4, 7), np.nan)) is None
    assert pileup.high_rate_note(np.zeros((0, 7))) is None


def test_a_high_rate_scan_gets_the_estimate_at_its_busiest_point():
    note = pileup.high_rate_note(_rates([1e5, 2e5, 3e5, 2.5e5]))
    assert note is not None
    assert math.isclose(note.rate_cps, 3e5)
    # the owner's answer on #421 (2026-12-14): the note quotes the correction's tau, 0.85 +- 0.12 us, alone. Before,
    # it gave 0.41 us (the pile-up seen above the beam) to 0.8 us (the whole loss): "12 to 21 %" at 0.3 Mcps
    tau, sig = pileup.TAU_XSPRESS3X_S, pileup.SIGMA_TAU_XSPRESS3X_S
    assert math.isclose(note.loss, 1 - math.exp(-tau * 3e5))                  # 22.5 %
    assert math.isclose(note.low, 1 - math.exp(-(tau - sig) * 3e5))           # 19.7 %
    assert math.isclose(note.high, 1 - math.exp(-(tau + sig) * 3e5))          # 25.2 %
    # along the scan the loss runs from its quietest point (1e5) to its busiest (3e5)
    assert math.isclose(note.spread, math.exp(-tau * 1e5) - math.exp(-tau * 3e5))
    assert math.isclose(note.spread_low, math.exp(-(tau - sig) * 1e5) - math.exp(-(tau - sig) * 3e5))
    assert math.isclose(note.spread_high, math.exp(-(tau + sig) * 1e5) - math.exp(-(tau + sig) * 3e5))
    assert note.n_above == 4 and note.n_points == 4
    assert '0.30 Mcps' in note.text and '23 ± 3 % low' in note.text and 'uncorrected' in note.text
    assert 'trend' in note.text
    assert 'on by default for this detector' in note.text
    assert '#631' in note.tooltip and '#421' in note.tooltip and '0.85 +- 0.12' in note.tooltip
    assert 'check box' in note.tooltip


def test_the_threshold_is_the_elements_mean_rate_at_a_point():
    at = pileup.high_rate_note(_rates([5e4, pileup.NOTE_RATE_CPS]))
    assert at is not None and at.n_above == 1
    # one busy element among quiet ones: the point's mean decides, not its busiest element
    r = np.full((3, 7), 3e4)
    r[:, 0] = 1.5e5
    assert pileup.high_rate_note(r) is None
    assert pileup.high_rate_note(r, threshold_cps=4e4) is not None


def test_absent_elements_are_left_out():
    r = _rates([1e5, 3e5])
    r[1, 3:] = np.nan                    # four elements absent at the busy point
    note = pileup.high_rate_note(r)
    assert math.isclose(note.rate_cps, float(np.nanmean(r[1])))


def test_a_steady_scan_says_its_trend_is_not_bent():
    note = pileup.high_rate_note(_rates([3e5, 3e5, 3e5]))
    assert note.spread_high < 1e-12
    assert 'steady' in note.text


def test_a_rate_beyond_the_measured_ones_says_so():
    assert 'beyond' not in pileup.high_rate_note(_rates([pileup.NOTE_RATE_MEASURED_CPS])).text
    assert 'beyond' in pileup.high_rate_note(_rates([1.01 * pileup.NOTE_RATE_MEASURED_CPS])).text


def test_another_detector_gets_the_size_as_measured_elsewhere():
    note = pileup.high_rate_note(_rates([3e5], n_el=1), same_detector=False)
    assert 'may differ' in note.text and 'needs a τ typed' in note.text
    assert 'on by default' not in note.text


def test_rates_and_the_note_from_the_element_spectra():
    P, E, C = 3, 7, 100
    counts = np.ones((P, E, C)) * np.array([1e3, 2e3, 4e3])[:, None, None]       # 1e5, 2e5, 4e5 counts a spectrum
    present = np.ones((P, E), bool)
    present[0, 6] = False
    es = SimpleNamespace(elements=tuple(range(1, 8)), counts=counts, ctime=np.full((P, E), 1.0), present=present,
                         dtc=np.full((P, E), 'Enable'))
    r = pileup.element_rates(es)
    assert np.isnan(r[0, 6]) and math.isclose(r[2, 0], 4e5)
    note = pileup.note_for_spectra(es)
    assert math.isclose(note.rate_cps, 4e5) and 'may differ' not in note.text
    es1 = SimpleNamespace(elements=(1,), counts=counts[:, :1], ctime=np.ones((P, 1)), present=np.ones((P, 1), bool),
                          dtc=np.full((P, 1), ''))
    assert 'may differ' in pileup.note_for_spectra(es1).text
    # the main window's (ElementSpectra, point) per spectrum: only the points on show count
    assert pileup.note_for_points([(es, 0), None], threshold_cps=1.5e5) is None     # point 0: 1e5 per element
    quiet = pileup.note_for_points([(es, 0), (es, 1)], threshold_cps=1.5e5)
    assert math.isclose(quiet.rate_cps, 2e5) and math.isclose(quiet.quiet_cps, 1e5) and quiet.n_points == 2
    # the elements in use: element 7 alone is absent at point 0
    only7 = pileup.note_for_points([(es, 0), (es, 2)], elements=[7])
    assert only7.n_points == 1 and math.isclose(only7.rate_cps, 4e5)
    # several scans in turn (the Experiment layout reads one ElementSpectra per scan)
    both = pileup.note_for_spectra([es, es], threshold_cps=1.5e5)
    assert both.n_points == 6 and both.n_above == 4
    assert pileup.note_for_spectra([]) is None and pileup.note_for_points([]) is None

def test_a_single_element_scan_is_said_to_get_no_correction_yet():
    """#890 (main man's ruling of 2026-12-25 on card s125's questions): a busy single-element scan's note says plainly
    that no pile-up correction is made for it yet, and gives the size as the seven-element detector's. Words only:
    every number is the one the note gives without the flag. Card s129 measured one borrowed set-up's loss only."""
    r = _rates([1e5, 2e5, 3e5, 2.5e5], n_el=1)
    plain = pileup.high_rate_note(r, same_detector=False)
    one = pileup.high_rate_note(r, same_detector=False, single_element=True)
    assert one.single_element and not plain.single_element
    for k in ('rate_cps', 'low', 'high', 'quiet_cps', 'spread_low', 'spread_high', 'n_above', 'n_points', 'loss',
              'spread'):
        assert getattr(one, k) == getattr(plain, k)
    assert "no pile-up correction is made for a single-element detector's scans yet" in one.text
    size = '%.0f ± %.0f %% low' % (100 * one.loss, max(100 * (one.high - one.low) / 2, 1))    # one element: 0.24 Mcps
    assert "At the seven-element Xspress3X's, a line would read %s at the busiest point" % size in one.text
    assert 'τ typed' not in one.text and 'on by default' not in one.text and 'may differ' in one.text
    assert 'not corrected by default, in either window' in one.tooltip and '#890' in one.tooltip
    assert 'one element, or no #@DCT lines' not in one.tooltip
    # a steady scan and a single point end the sentence as the other words do
    assert pileup.high_rate_note(_rates([3e5, 3e5], n_el=1), single_element=True).text.endswith('every point.')
    assert pileup.high_rate_note(_rates([3e5], n_el=1), single_element=True).text.endswith('% low.')


def test_the_callers_tell_a_single_element_file():
    P, C = 3, 100
    counts = np.ones((P, 1, C)) * np.array([1e3, 2e3, 4e3])[:, None, None]
    es1 = SimpleNamespace(elements=(1,), counts=counts, ctime=np.ones((P, 1)), present=np.ones((P, 1), bool),
                          dtc=np.full((P, 1), ''))
    assert pileup.note_for_spectra(es1).single_element and pileup.note_for_spectra([es1, es1]).single_element
    assert pileup.note_for_points([(es1, 1), (es1, 2)]).single_element
    es7 = SimpleNamespace(elements=tuple(range(1, 8)), counts=np.repeat(counts, 7, axis=1), ctime=np.ones((P, 7)),
                          present=np.ones((P, 7), bool), dtc=np.full((P, 7), ''))
    assert not pileup.note_for_spectra(es7).single_element                     # another detector, not one element
    assert not pileup.note_for_spectra([es1, es7]).single_element              # a seven-element file among them
