"""The pile-up correction (#421, an option of Fit lines, on by default for these files since the owner's answer of
2026-12-14) on the owner's real seven-element scans: private data, not in the repository (AGENTS.md rule 16).
Skipped where they are absent (CI).

The scans are those of ``tests/test_private_mca_elements.py``: the list ``<private>/exafs/elements.json``
(``tests/private_data.py``). Nothing here names them; the tests refer to the list's entries by index, and no energy
is written here: the edge is found from the data (where the elements' mean rate rises fastest with the beam energy).

Per listed scan:

- the file is from the detector tau was measured on (``pileup.measured_detector``: seven elements, every ``#@DCT``
  flag 'Enable'), so ``pileup_for`` corrects it with the measured tau;
- **the scatter peak's step at the edge** (#631, card s66), where the elements' mean rate jumps by at least
  ``MIN_JUMP_CPS``: within 0.2 keV of the edge (points within 12 eV left out), ln(scatter / monitor) = a + b (E0 -
  edge) - tau_left r, the scatter the seven elements' counts from E0 - 0.05 to E0 + 0.35 keV, r their mean rate. On
  the counts as recorded the step is a loss; with each element's counts times its own factor the loss left is within
  three of its errors of zero. On a quiet scan the rate hardly jumps, and a step of a few per cent there that is not
  pile-up (one listed scan has one) is magnified into a meaningless tau: such scans are skipped, as card s66 found;
- **the default:** the Fit options' switch as it comes ('auto', ``pileup.PILEUP_DEFAULT``) corrects the file as the
  box ticked does, without a word, and the box shows it ticked (``fitlines.pileup_wanted``);
- **the reader's path:** ``FluorescenceResult.fit_lines`` with ``pileup=True`` on the first scan, in the listed window:
  every row the uncorrected row times its spectrum's factor, the factors at least 1 and following the rate, the header
  naming the correction; ``pileup='auto'`` gives the same rows.

Not tested here: the elements' parting (#631's cards s60 and s61, from fitted lines). Read from window sums over a
straight background it depends on the window (0.7 to 1.5 µs on the same scans, card s67 in the private studies), so
it is no check without the fits.
"""
import functools
import json
import os

import numpy as np
import pytest

import private_data

pytestmark = pytest.mark.private

LIST = private_data.private('exafs', 'elements.json')
BAND = (-0.05, 0.35)      # keV about the beam: the scatter peak's upper half, clear of the lines below the beam
WINDOW_KEV = 0.20         # keV about the edge
SKIP_KEV = 0.012          # keV: points this close to the edge are left out
MIN_JUMP_CPS = 35e3       # the step test needs the elements' mean rate to jump this much at the edge (a 3 % loss)


def _scans():
    if not os.path.isfile(LIST):
        return []
    with open(LIST, encoding='utf-8') as f:
        rows = json.load(f)
    return [dict(r, spec=r['spec'] if os.path.isabs(r['spec']) else os.path.join(os.path.dirname(LIST), r['spec']))
            for r in rows]


SCANS = _scans()
INDICES = list(range(len(SCANS)))


def _mca_path(spec, scan):
    return os.path.join(os.path.dirname(spec), 'vortex', '%s_%d_mca' % (os.path.basename(spec), int(scan)))


def _entry(k):
    if k >= len(SCANS):
        pytest.skip('the private seven-element scans are not listed here')
    s = SCANS[k]
    path = _mca_path(s['spec'], s['scan'])
    if not (os.path.isfile(s['spec']) and os.path.isfile(path)):
        pytest.skip("this scan's files are not here")
    return s, path


@functools.lru_cache(maxsize=None)
def _read(k):
    from lss_core import mcaelements
    _s, path = _entry(k)
    return mcaelements.read(path)


def _energies(es, p, e):
    from lss_core.fitcore import fluorescence as fl
    a, b, q = fl.kev_calibration(es.calib[p, e])
    ch = np.arange(es.counts.shape[2])
    return a + b * ch + q * ch ** 2


# ---- the scatter peak's step at the edge

def _edge(e0, r):
    """The beam energy where the elements' mean rate rises fastest (a 3-point running mean of the rate)."""
    order = np.argsort(e0)
    x, y = e0[order], r[order]
    ys = np.convolve(y, np.ones(3) / 3, mode='same')
    d = np.diff(ys) / np.maximum(np.diff(x), 1e-6)
    j = int(np.argmax(d[1:-1])) + 1
    return 0.5 * (x[j] + x[j + 1])


@functools.lru_cache(maxsize=None)
def _step_rows(k):
    """Per point: E0 - edge (keV), the scatter band's counts as recorded and corrected, the monitor, the mean rate."""
    from lss_core import pileup
    es = _read(k)
    corr = pileup.correction(pileup.element_rates(es), elements=es.elements)
    P, E, _C = es.counts.shape
    out = []
    for p in range(P):
        if not es.present[p].all() or not (es.energy[p] > 0) or not (es.monc[p] > 0):
            continue
        e0 = float(es.energy[p])
        raw = fixed = 0.0
        for e in range(E):
            x = _energies(es, p, e)
            v = float(np.asarray(es.counts[p, e], float)[(x >= e0 + BAND[0]) & (x < e0 + BAND[1])].sum())
            raw += v
            fixed += v * float(corr.factor[p, e])
        out.append((e0, raw, fixed, float(es.monc[p]), float(np.nanmean(corr.rates[p]))))
    rows = np.array(out)
    rows[:, 0] -= _edge(rows[:, 0], rows[:, 4])
    return rows


def _jump(rows):
    """The elements' mean rate's rise across the edge (counts per second), medians within the window each side."""
    x, r = rows[:, 0], rows[:, 4]
    lo = (x <= -SKIP_KEV) & (x >= -WINDOW_KEV)
    hi = (x >= SKIP_KEV) & (x <= WINDOW_KEV)
    return float(np.median(r[hi]) - np.median(r[lo]))


def _step_tau(rows, col):
    """tau (µs) and its error from ln(S / M) = a + b x - tau r within the window about the edge, weighted by the counts,
    the error widened by the reduced chi2 when above 1."""
    x, S, M, r = rows[:, 0], rows[:, col], rows[:, 3], rows[:, 4] / 1e6
    g = (np.abs(x) >= SKIP_KEV) & (np.abs(x) <= WINDOW_KEV) & (S > 0)
    assert np.sum(g & (x < 0)) >= 3 and np.sum(g & (x > 0)) >= 3, 'too few points on a side of the edge'
    A = np.vstack([np.ones(g.sum()), x[g], -r[g]]).T
    W = np.sqrt(S[g])
    y = np.log(S[g] / M[g])
    sol, *_ = np.linalg.lstsq(A * W[:, None], y * W, rcond=None)
    chi2 = float(np.sum(((y - A @ sol) * W) ** 2) / max(g.sum() - 3, 1))
    cov = np.linalg.pinv((A * W[:, None]).T @ (A * W[:, None])) * max(chi2, 1.0)
    return float(sol[2]), float(np.sqrt(cov[2, 2]))


# ---- the tests

@pytest.mark.parametrize('k', INDICES or [0])
def test_the_file_is_the_measured_detector(k):
    from lss_core import fitlines, pileup
    es = _read(k)
    ents = [(es, p) for p in range(es.counts.shape[0])]
    assert pileup.measured_detector(ents)
    corr, said = fitlines.pileup_for(ents, dict(pileup=True))
    assert said == '' and corr.tau_s == pileup.TAU_XSPRESS3X_S
    ok = np.isfinite(corr.rates)
    assert ok.any() and np.all(corr.factor[ok] >= 1.0)
    np.testing.assert_allclose(corr.factor[ok], np.exp(pileup.TAU_XSPRESS3X_S * corr.rates[ok]), rtol=1e-14)


@pytest.mark.parametrize('k', INDICES or [0])
def test_the_scatter_step_at_the_edge_is_gone_when_corrected(k):
    rows = _step_rows(k)
    if _jump(rows) < MIN_JUMP_CPS:
        pytest.skip("the rate hardly jumps at this scan's edge: its step cannot tell the loss (card s66)")
    tau_raw, _se_raw = _step_tau(rows, 1)
    tau_left, se_left = _step_tau(rows, 2)
    assert tau_raw > 0                                   # the scatter steps down as the rate jumps
    assert abs(tau_left) < 3 * se_left                   # the correction takes the step away
    assert tau_left < tau_raw


@pytest.mark.parametrize('k', INDICES or [0])
def test_the_default_corrects_these_files(k):
    """The window's default (the owner's answer on #421, 2026-12-14): Fit options' switch 'auto' corrects these
    files as the box ticked does, and says nothing; the box shows it ticked (``pileup_wanted``)."""
    from lss_core import fitlines, pileup
    es = _read(k)
    ents = [(es, p) for p in range(es.counts.shape[0])]
    lo = fitlines.line_options({})
    assert fitlines.pileup_mode(lo) == pileup.PILEUP_DEFAULT == 'auto'
    assert fitlines.pileup_wanted(lo, ents) is True
    auto, said = fitlines.pileup_for(ents, lo)
    on, _ = fitlines.pileup_for(ents, dict(lo, pileup=True))
    assert said == '' and auto is not None and auto.tau_s == pileup.TAU_XSPRESS3X_S
    np.testing.assert_array_equal(auto.factor, on.factor)
    assert fitlines.pileup_for(ents, dict(lo, pileup=False)) == (None, '')


@pytest.mark.parametrize('k', INDICES[:1] or [0])
def test_the_readers_path_corrects_the_rows(k):
    from lss_core.experiment import Experiment
    from lss_core.fitcore import peaks
    s, _path = _entry(k)
    window = tuple(float(v) for v in s['window'])
    opts = peaks.FitOptions(background='linear', n_peaks=1, x_range=window)
    exp = Experiment(s['spec'])
    raw = exp.fluorescence([int(s['scan'])], window=window, elements=True)
    raw.fit_lines(opts)
    flu = exp.fluorescence([int(s['scan'])], window=window, elements=True)
    flu.fit_lines(opts, pileup=True)
    auto = exp.fluorescence([int(s['scan'])], window=window, elements=True)
    auto.fit_lines(opts, pileup='auto')                  # the window's default: the same rows on these files
    np.testing.assert_array_equal(np.asarray(auto.rows, float), np.asarray(flu.rows, float))
    f = flu.pileup.sum_factor
    assert flu.pileup.n_unknown == 0 and np.all(f >= 1.0) and np.all(np.isfinite(f))
    I0 = np.array([r[3] for r in raw.rows], float)
    I1 = np.array([r[3] for r in flu.rows], float)
    ok = np.isfinite(I0)
    assert ok.sum() > 0.9 * len(I0)
    np.testing.assert_allclose(I1[ok], I0[ok] * f[ok], rtol=1e-12)
    rate = np.nanmean(flu.pileup.rates, axis=1)
    assert np.corrcoef(rate, f)[0, 1] > 0.99            # the factor follows the rate
    assert flu.pileup.words() in flu.header()
