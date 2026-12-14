"""The MCA elements fitted one by one (#570; ``FluorescenceResult.fit_elements``) on the owner's real energy scans of
the 7-element detector: private data, not in the repository (AGENTS.md rule 16). Skipped where they are absent.

The scans are listed in ``<private>/exafs/elements.json`` (``tests/private_data.py``), a list of {"spec": the SPEC
file, absolute or relative to that list's folder, "scan": its number, "window": [lo, hi] keV, the line's box};
nothing here names them. On each scan, with every background and the files' dead-time factors as weights (the
default; their ``#@DCT`` lines read by ``lss_core.mcaelements``):

- every point gets a finite number and a positive error (a fit never refuses: below the edge too);
- the 7 elements' areas added equal the sum's line fitted free at the same point: the median difference within a
  quarter of an error, 95 % of the points within 3 errors (the private study s41: +0.05 and +0.01 of an error,
  the high-rate end of one scan up to 3.5);
- where the line stands (the sum's area over 20 errors), each element's line is the sum's: its centre within 30 eV
  of the sum's, its FWHM 0.75 to 1.33 times the sum's (s41: 14 eV and 0.89 to 1.11 at most).

These are s41's claims, on the line model s41 fitted: rung 1 of #632's ladder (a Gaussian on a straight background,
``shape='gauss', scatter='none'``). The window's default since 2026-12-13 is rung 3 + 4 (the owner: the tail shape
with the scatter peak held under the line); ``test_the_default_line_model_on_a_real_scan`` checks it.
"""
import json
import os

import numpy as np
import pytest

import private_data

LIST = private_data.private('exafs', 'elements.json')


def _scans():
    if not os.path.isfile(LIST):
        return []
    with open(LIST, encoding='utf-8') as f:
        rows = json.load(f)
    return [dict(r, spec=r['spec'] if os.path.isabs(r['spec']) else os.path.join(os.path.dirname(LIST), r['spec']))
            for r in rows]


SCANS = _scans()
CASES = [(k, bg) for k in range(len(SCANS)) for bg in ('own', 'scale', 'held')]


@pytest.mark.slow
@pytest.mark.private
@pytest.mark.skipif(not SCANS, reason='the private energy scans for the per-element fit are not listed here')
@pytest.mark.parametrize('k,background', CASES, ids=['elements%d-%s' % c for c in CASES])
def test_the_elements_on_a_real_scan(k, background):
    from lss_core.experiment import Experiment
    s = SCANS[k]
    if not os.path.isfile(s['spec']):
        pytest.skip("this scan's SPEC file is not here")
    window = tuple(float(v) for v in s['window'])
    flu = Experiment(s['spec']).fluorescence([int(s['scan'])], window=window, elements=True)
    assert flu.elements is not None and len(flu.elements['numbers']) == 7
    assert flu.elements['dt_factors'] is not None, flu.elements['dt_source']       # the files' #@DCT, all 'Enable'
    flu.select([j for j, sp in enumerate(flu.spectra) if np.all(np.isfinite(np.asarray(sp, float)))])
    fit = flu.fit_elements(background=background, shape='gauss', scatter='none')     # rung 1, as s41 fitted
    I = np.array([r[3] for r in flu.rows])
    dI = np.array([r[4] for r in flu.rows])
    assert np.all(np.isfinite(I)) and np.all(dI > 0)
    step = float(np.median(np.abs(np.diff(np.asarray(flu.spectra[0], float)[:, 0]))))
    tot = np.array([t.peaks[0].area / step for t in fit.total])
    tot_err = np.array([t.peaks[0].area_err / step for t in fit.total])
    d = (I - tot) / dI
    assert abs(np.median(d)) < 0.25, np.median(d)
    assert np.mean(np.abs(d) < 3) >= 0.95, np.percentile(np.abs(d), 95)
    strong = tot > 20 * tot_err
    assert strong.sum() >= 10
    c = np.array([t.peaks[0].centre for t in fit.total])
    w = np.array([t.peaks[0].fwhm for t in fit.total])
    for e in range(7):
        ce = np.array([fit.each[e][j].peaks[0].centre for j in range(len(I))])
        we = np.array([fit.each[e][j].peaks[0].fwhm for j in range(len(I))])
        assert np.all(np.abs(ce - c)[strong] < 0.030), (e, np.abs(ce - c)[strong].max())
        assert np.all((we / w)[strong] > 0.75) and np.all((we / w)[strong] < 1.33), (e, (we / w)[strong].min(),
                                                                                       (we / w)[strong].max())


@pytest.mark.slow
@pytest.mark.private
@pytest.mark.skipif(not SCANS, reason='the private energy scans for the per-element fit are not listed here')
@pytest.mark.parametrize('k', range(len(SCANS)), ids=['elements%d' % k for k in range(len(SCANS))])
def test_the_default_line_model_on_a_real_scan(k):
    """The window's default line model, rung 3 + 4 of #632's ladder (the owner, 2026-12-13: the tail shape, with the
    scatter peak held under the line), on the real energy scans (rule 16), the default background ('own'). Each
    threshold is from a measurement on these scans (gidder's private probe, 2026-12-13; derived numbers only):

    - the scatter is held at every element and point: the scan crosses the line's edge, and the family is found from
      the edge crossed with its main line in the window (``mcaelements_fit.edge_crossed``);
    - below the edge, where there is no line, the combined area is nothing: its median within 1 error (measured -0.33
      and +0.64). Rung 1 read the scatter's tail as a negative line there: its median below -2 errors (measured
      -14.8 and -2.9), the reason for the default;
    - the elements added agree with the sum fitted the same way: median difference within 0.35 of an error (measured
      +0.22 and +0.06), 95 % within 3 (0.79 and 0.23);
    - where the line stands, each element's centre within 30 eV of the sum's (12 and 11 eV at most) and its FWHM
      0.75 to 1.33 times the sum's (0.89 to 1.11);
    - there, rung 3 + 4 reads more than rung 1: the median ratio minus 1 between 0 and +6 % (measured +3.9 and
      +1.3 %), the errors 0.98 to 1.10 times rung 1's at the median (1.015 and 1.004)."""
    from lss_core import mcaelements_fit as mef
    from lss_core.experiment import Experiment
    s = SCANS[k]
    if not os.path.isfile(s['spec']):
        pytest.skip("this scan's SPEC file is not here")
    window = tuple(float(v) for v in s['window'])
    flu = Experiment(s['spec']).fluorescence([int(s['scan'])], window=window, elements=True)
    flu.select([j for j, sp in enumerate(flu.spectra) if np.all(np.isfinite(np.asarray(sp, float)))])
    E = np.array([r[2] for r in flu.rows])
    flu.fit_elements(shape='gauss', scatter='none')
    I1 = np.array([r[3] for r in flu.rows])
    dI1 = np.array([r[4] for r in flu.rows])
    fit = flu.fit_elements()
    assert (fit.line_shape['kind'], fit.scatter['kind']) == (mef.DEFAULT_SHAPE, mef.DEFAULT_SCATTER)
    n_held, n_here = fit.scatter['held']
    assert n_here > 0 and n_held == n_here, fit.scatter['held']
    I = np.array([r[3] for r in flu.rows])
    dI = np.array([r[4] for r in flu.rows])
    assert np.all(np.isfinite(I)) and np.all(dI > 0)
    hit = mef.edge_crossed(E, None, window)
    assert hit is not None
    below = E < hit[1] - mef.BELOW_MARGIN_KEV
    assert below.sum() >= 5
    assert abs(np.median(I[below] / dI[below])) < 1.0, np.median(I[below] / dI[below])
    assert np.median(I1[below] / dI1[below]) < -2.0, np.median(I1[below] / dI1[below])
    step = float(np.median(np.abs(np.diff(np.asarray(flu.spectra[0], float)[:, 0]))))
    tot = np.array([t.peaks[0].area / step for t in fit.total])
    tot_err = np.array([t.peaks[0].area_err / step for t in fit.total])
    d = (I - tot) / dI
    assert abs(np.median(d)) < 0.35, np.median(d)
    assert np.mean(np.abs(d) < 3) >= 0.95, np.percentile(np.abs(d), 95)
    strong = tot > 20 * tot_err
    assert strong.sum() >= 10
    c = np.array([t.peaks[0].centre for t in fit.total])
    w = np.array([t.peaks[0].fwhm for t in fit.total])
    for e in range(7):
        ce = np.array([fit.each[e][j].peaks[0].centre for j in range(len(I))])
        we = np.array([fit.each[e][j].peaks[0].fwhm for j in range(len(I))])
        assert np.all(np.abs(ce - c)[strong] < 0.030), (e, np.abs(ce - c)[strong].max())
        assert np.all((we / w)[strong] > 0.75) and np.all((we / w)[strong] < 1.33), (e, (we / w)[strong].min(),
                                                                                       (we / w)[strong].max())
    rel = np.median(I[strong] / I1[strong] - 1)
    assert 0.0 < rel < 0.06, rel
    assert 0.98 < np.median(dI[strong] / dI1[strong]) < 1.10, np.median(dI[strong] / dI1[strong])
