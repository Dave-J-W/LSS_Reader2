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
    fit = flu.fit_elements(background=background)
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
