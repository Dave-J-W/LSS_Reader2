"""Each busy scan's own tau (#421's per-scan check, the owner's answer of 2026-12-16; ``FluorescenceResult.scan_tau``,
``lss_core.pileup.scan_tau``) on the owner's real seven-element scans: private data, not in the repository (AGENTS.md
rule 16). Skipped where they are absent (CI).

The scans are those of ``tests/test_private_pileup_correction.py`` (the list ``<private>/exafs/elements.json``);
nothing here names them, and no energy is written here. Per listed scan, the reader's path as a script takes it:
``Experiment.fluorescence(..., elements=True)``, ``fit_elements()`` with the window's default line model, then
``scan_tau()``:

- a busy scan (two or more points where the elements' mean rate reaches 0.1 Mcps) reads its own tau, with an error
  smaller than the correction's own, inside the range #631's card s68 read scan by scan on ten busy scans (0.72 to
  1.09 us, here widened to 0.5 to 1.2), and not flagged: the correction's 0.85 +- 0.12 us holds for it;
- a quiet scan reads nothing and says why;
- with the SPEC file's point times the check fits the footprint's drift around the ring (#728; private card s80), and
  without them reads as before: the drift term's reading lies within the two readings' errors of the old one.
"""
import numpy as np
import pytest

import test_private_pileup_correction as ppc

pytestmark = pytest.mark.private


@pytest.mark.parametrize('k', ppc.INDICES or [0])
def test_each_scan_reads_its_own_tau_or_says_why_not(k):
    from lss_core import pileup
    from lss_core.experiment import Experiment
    s, _path = ppc._entry(k)
    exp = Experiment(s['spec'])
    flu = exp.fluorescence([int(s['scan'])], window=tuple(float(v) for v in s['window']), elements=True)
    with pytest.raises(ValueError):
        flu.scan_tau()                                     # before fit_elements
    flu.fit_elements()
    res = flu.scan_tau()
    rates, numbers, measured = flu.rate_source()
    assert measured and len(numbers) == 7
    _r, _n, _m, kappa, times = flu.rate_source(noise=True, times=True)
    assert np.isfinite(times).all() and np.all(np.diff(times) >= 0)   # the SPEC file's point times, in scan order
    with np.errstate(invalid='ignore'):
        busy = int(np.sum(np.nanmean(rates, axis=1) >= pileup.NOTE_RATE_CPS))
    if busy < 2:
        assert res.tau_s is None and res.sigma_tau_s is None and not res.flagged
        assert 'not read' in res.text
        return
    assert res.tau_s is not None and res.n_elements == 7 and 2 <= res.n_points <= busy
    assert res.drift_fitted and 0 <= res.drift_per_h < 1.0      # #728; s76: up to 55 %/h on real scans
    assert 0 < res.sigma_tau_s < pileup.SIGMA_TAU_XSPRESS3X_S
    assert 0.5e-6 < res.tau_s < 1.2e-6
    assert not res.flagged and 'consistent with' in res.text
    assert res.chi2_dof < 10                               # s68's local readings: 2.8 to 7.3 over ten scans pooled
    # #727: the rates' counting noise is taken out; on real points of 10 s or more it is a small share of the rates'
    # spread within the blocks (card s75: 0.0 to 0.2 % on s68's ten busy scans), so the reading hardly moves
    assert res.rate_noise_share is not None and 0 <= res.rate_noise_share < 0.05
    exact = pileup.scan_tau_for_fit(flu.elements_fit, rates, [int(n) for n in numbers], times_s=times)
    assert abs(exact.tau_s - res.tau_s) < 0.3 * res.sigma_tau_s
    # #728: without the times, the check as before (no drift term); the two readings agree within their errors
    old = pileup.scan_tau_for_fit(flu.elements_fit, rates, [int(n) for n in numbers], rate_noise=kappa)
    assert not old.drift_fitted and abs(old.tau_s - res.tau_s) < np.hypot(old.sigma_tau_s, res.sigma_tau_s)
