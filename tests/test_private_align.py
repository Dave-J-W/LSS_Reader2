"""#766 on the owner's real seven-element scans (rule 16; private data, not in the repository, skipped where absent, as
on CI): the elements put on one scale before the sum (``mcaelements_fit.series_of``'s ``shifts_kev``,
``fitcore.align``). The scans are those of ``tests/test_private_mca_elements.py``'s list; nothing here names them.

The shifts are a made-up law of the size card s89 measured (an offset of about 12 eV, a few eV apart between the
elements, falling 25 eV per Mcps of each element's own rate): which calibration the control applies waits for the
owner, so this tests the mechanism on real spectra, not a calibration. Per listed scan: no shift gives the series as
before to the bit; with the shifts every point's sum keeps all the elements' counts but those moved past an end of
the spectrum (the moves are whole channels), and each element keeps its counts on its moved axis; and the reader's
per-element path fits the aligned series at three points where the line stands, every I finite with dI > 0."""
import numpy as np
import pytest

import test_private_mca_elements as pme

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


def _shifts(es):
    from lss_core import pileup
    r = pileup.element_rates(es) / 1e6
    offs = 0.012 + 0.002 * (np.arange(es.counts.shape[1]) - 3)
    return np.where(es.present, offs[None, :] - 0.025 * r, np.nan)


@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_aligned_series_keep_their_counts_and_fit(k):
    from lss_core import mcaelements_fit as F, mcaelements_store
    from lss_core.fitcore import align, fluorescence, peaks
    s, _path = pme._entry(k)
    es, blocks = pme._read(k)
    first = fluorescence.first_channel(blocks[0][1])
    before = F.series_of(es, None, normalise=None, first_channel=first)
    zero = F.series_of(es, None, normalise=None, first_channel=first,
                       shifts_kev=np.where(es.present, 0.0, np.nan))
    assert all(np.array_equal(a, b) for a, b in zip(before['total'], zero['total']))
    sh = _shifts(es)
    got = F.series_of(es, None, normalise=None, first_channel=first, shifts_kev=sh)
    for j, p in enumerate(got['points']):
        # every count is kept but those moved past an end of the spectrum (real spectra hold counts in channel 0)
        lin = float(fluorescence.kev_calibration(tuple(es.calib[p, int(np.flatnonzero(es.present[p])[0])]))[1])
        want = 0.0
        for i in np.flatnonzero(es.present[p]):
            n = align.whole_channels(sh[p, i], lin)
            c = es.counts[p, i]
            want += c.sum() - (c[:n].sum() if n > 0 else c[n:].sum() if n < 0 else 0.0)
        assert got['total'][j][:, 1].sum() == pytest.approx(want, rel=1e-12), p
        for e in got['each']:
            a, b = got['each'][e][j], before['each'][e][j]
            assert (a is None) == (b is None)
            if a is not None:
                i = es.elements.index(e)
                assert np.array_equal(a[:, 1:], b[:, 1:]) and np.allclose(a[:, 0], b[:, 0] - sh[p, i], atol=1e-12)
    # the reader's per-element path on the aligned series, as the private elements test builds its inputs
    window = tuple(float(v) for v in s['window'])
    picks = pme._line_points(es, window, first)
    ser = F.series_of(es, None, normalise='Monc', first_channel=first, shifts_kev=sh)
    pos = [list(ser['points']).index(p) for p in picks]
    total = [ser['total'][j] for j in pos]
    each = {e: [ser['each'][e][j] for j in pos] for e in ser['each']}
    dt = {e: [float(es.dt_factor[p, es.elements.index(e)]) if es.present[p, es.elements.index(e)] else float('nan')
              for p in picks] for e in each}
    beams = [float(es.energy[p]) if es.energy[p] > 0 else float('nan') for p in picks]
    options = dict(options=peaks.FitOptions(x_range=window), noise_kev=0.12, noise_set=False, dt_factors=dt,
                   poisson=True, detector_width=None, strip_escapes=True, beams=beams)
    fit = F.fit_elements(each, total, options)
    d = mcaelements_store.build(fit, [p + 1 for p in picks], es.q[picks], es.energy[picks])
    assert fit.failed is None
    assert np.all(np.isfinite(d.total_I)) and np.all(d.total_dI > 0)
    assert np.all(np.isfinite(d.combined_I)) and np.all(d.combined_dI > 0)
    for e in d.elements:
        assert np.all(np.isfinite(d.each[e]['I'])) and np.all(d.each[e]['dI'] > 0), e
