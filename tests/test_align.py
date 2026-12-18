"""The elements put on one energy scale before they are summed (#766; lss_core.fitcore.align and
mcaelements_fit.series_of's shifts_kev): each element's spectrum on its moved energy axis with its counts untouched,
the sum from the elements' counts moved by whole channels, and no shift at all bit for bit as before. On the synthetic
seven-element file of tests/test_mcaelements_fit.py (written under tmp_path)."""
import math

import numpy as np
import pytest

from synthetic import mca_elements as me
from lss_core import mcaelements as E
from lss_core import mcaelements_fit as F
from lss_core.fitcore import align, fluorescence

SHARE = [1.0, 0.9, 1.1, 1.3, 0.8, 1.0, 0.7]


@pytest.fixture(scope='module')
def es(tmp_path_factory):
    p = str(tmp_path_factory.mktemp('al') / 'a_1_mca')
    me.write_mca_elements(p, npts=3, share=SHARE, dt_factors=[1.0, 1.004, 1.012, 1.026, 1.0, 1.001, 1.02],
                          missing=((1, 3),))
    return E.read(p)


@pytest.mark.parametrize('shift, n', [(0.014, 1), (0.0151, 2), (-0.006, -1), (0.0049, 0), (math.nan, 0)])
def test_the_nearest_whole_number_of_channels(shift, n):
    assert align.whole_channels(shift, 0.010) == n


def test_a_channel_width_must_be_positive():
    with pytest.raises(ValueError, match='positive'):
        align.whole_channels(0.01, 0.0)


def test_counts_move_by_whole_channels_and_are_kept():
    c = np.zeros(50)
    c[20:25] = [1, 4, 9, 4, 1]
    up = align.aligned_counts(c, 0.01, 0.021)           # reads 21 eV high: moved down two channels
    assert np.array_equal(up[18:23], c[20:25]) and up.sum() == c.sum()
    down = align.aligned_counts(c, 0.01, -0.03)
    assert np.array_equal(down[23:28], c[20:25]) and down.sum() == c.sum()
    same = align.aligned_counts(c, 0.01, 0.004)
    assert np.array_equal(same, c) and same is not c
    edge = align.aligned_counts(c, 0.01, 0.20)          # 20 channels: the line's first channel lands on channel 0
    assert edge[0] == 1 and edge.sum() == c.sum()
    lost = align.aligned_counts(c, 0.01, 0.22)          # 22 channels: the line's first two run past the end
    assert lost.sum() == c[22:].sum()


def test_an_element_keeps_its_counts_on_a_moved_axis():
    d = np.column_stack([np.linspace(1.0, 2.0, 11), np.arange(11.0), np.ones(11)])
    m = align.moved_axis(d, 0.0123)
    assert np.array_equal(m[:, 1:], d[:, 1:]) and np.array_equal(m[:, 0], d[:, 0] - 0.0123) and m is not d
    assert np.array_equal(align.moved_axis(d, math.nan), d)


def test_no_shift_is_the_series_as_before_to_the_bit(es):
    before = F.series_of(es, None, normalise='Monc')
    zero = F.series_of(es, None, normalise='Monc', shifts_kev=np.zeros(es.present.shape))
    assert np.array_equal(before['points'], zero['points'])
    for a, b in zip(before['total'], zero['total']):
        assert np.array_equal(a, b)
    for el in before['each']:
        for a, b in zip(before['each'][el], zero['each'][el]):
            assert (a is None and b is None) or np.array_equal(a, b)


def test_the_sum_adds_the_elements_moved_and_each_element_moves_its_axis(es):
    rng = np.random.default_rng(3)
    P, n_el, _ = es.counts.shape
    lin0 = float(fluorescence.kev_calibration(tuple(es.calib[0, 0]))[1])
    sh = rng.uniform(-2.4, 3.4, size=(P, n_el)) * lin0  # -2 to +3 channels
    s = F.series_of(es, None, normalise=None, shifts_kev=sh)
    before = F.series_of(es, None, normalise=None)
    for j, p in enumerate(s['points']):
        use = [i for i in range(n_el) if es.present[p, i]]
        want = np.zeros(es.counts.shape[2])
        lin = float(fluorescence.kev_calibration(tuple(es.calib[p, use[0]]))[1])
        for i in use:
            n = int(round(sh[p, i] / lin))
            moved = np.roll(es.counts[p, i], -n)
            if n > 0:
                moved[-n:] = 0
            elif n < 0:
                moved[:-n] = 0
            want += moved
        assert np.allclose(s['total'][j][:, 1], want, rtol=0, atol=1e-9)
        assert np.array_equal(s['total'][j][:, 0], before['total'][j][:, 0])    # the sum stays on the file's channels
        for el in s['each']:
            i = es.elements.index(el)
            got, raw = s['each'][el][j], before['each'][el][j]
            if raw is None:
                assert got is None
                continue
            assert np.array_equal(got[:, 1:], raw[:, 1:])
            assert np.allclose(got[:, 0], raw[:, 0] - sh[p, i], rtol=0, atol=1e-12)


def test_shifts_of_the_wrong_shape_are_refused(es):
    with pytest.raises(ValueError, match='points, elements'):
        F.series_of(es, None, normalise='Monc', shifts_kev=np.zeros((2, 2)))
