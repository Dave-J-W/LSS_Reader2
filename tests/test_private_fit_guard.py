"""#810's guard on a degenerate point fit, on the owner's real data (rule 16; private, not in the repository, skipped
where absent, as on CI). The scan is the one real seven-element energy scan where #789's census reached #793's path
under "wide" (card s104 in the private trail), listed in the private folder's ``exafs/guard.json`` (its MCA file,
the line's energy and the window); nothing here names it.

Under "wide" (the built-in tail-scatter preset with the family's lines free in a window and the box from the line
-0.9 to +1.0 keV) the line's centre runs onto the scatter peak and the scatter is sized from above the beam, so some
points' fits cancel a held scatter far above the data, with chi2/dof up to 1e12 (card s104). With the guard
(``fitcore.elements`` module docs, 7):
- no point, the sum's or an element's, reports a fit above the guard's level unless the guard acted there, and where
  it widened the error (R2) the error covers the line absent (at least the area's size);
- the guard acts on the scan;
- the default preset on the same scan is untouched: the guard never acts, and chi2/dof stays below its level.
"""
import json
import os
from dataclasses import replace

import numpy as np
import pytest

import private_data

pytestmark = pytest.mark.private
LIST = private_data.private('exafs', 'guard.json')


def _case():
    if not os.path.isfile(LIST):
        pytest.skip('the guard\'s real scan is not listed here')
    with open(LIST, encoding='utf-8') as f:
        row = json.load(f)[0]
    if not os.path.isfile(row['mca']):
        pytest.skip("the guard's real scan's MCA file is not here")
    return row


def _fit(row, wide):
    """The scan fitted whole by the reader's per-element path, as the MCA window runs it (card s104's inputs).
    Returns the fit code's ``ElementsFit``."""
    from lss_core import fitlines, mcaelements, mcaelements_fit as F
    from lss_core.fitcore import elements as E, fluorescence, peaks
    from lss_core.fitcore import presets as P
    from lss_core.mcafiles import read_mca
    es = mcaelements.read(row['mca'])
    _data, par = read_mca(row['mca'])
    ser = F.series_of(es, None, normalise='Monc', first_channel=fluorescence.first_channel(par[0]))
    pts = list(ser['points'])
    each, total = ser['each'], ser['total']
    dt = {e: [float(es.dt_factor[p, es.elements.index(e)]) if es.present[p, es.elements.index(e)] else float('nan')
              for p in pts] for e in each}
    beams = [float(es.energy[p]) if es.energy[p] > 0 else float('nan') for p in pts]
    line = float(row['line'])
    fo = peaks.FitOptions(x_range=tuple(row['window']), centres=(line,))
    opts = dict(options=fo, noise_kev=0.12, noise_set=False, dt_factors=dt, poisson=True, detector_width=None,
                strip_escapes=True, beams=beams)
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], fo, True)
    pr = P.built_in('tail-scatter')
    if wide:
        P.set_path(pr, 'family.mode', 'window')
        P.set_path(pr, 'family.ratios', 'free')
        opts['options'] = replace(fo, x_range=(line - 0.9, line + 1.0))
    opts.update(escape_scale=esc['scale'] if esc else 1.0, preset=pr)
    got = []
    real = E.fit_elements

    def keep(*a, **kw):
        got.append(real(*a, **kw))
        return got[-1]
    E.fit_elements = keep
    try:
        out = F.fit_elements(each, total, opts)
    finally:
        E.fit_elements = real
    assert not out.failed
    return got[-1]


def _points(fc):
    """Every point fit with its words: (result, words) for each element-point and each sum point."""
    out = [(r, fc.flags[i][k]) for i, rs in enumerate(fc.each) for k, r in enumerate(rs) if r is not None]
    return out + [(r, fc.point_flags[k]) for k, r in enumerate(fc.total)]


def test_wide_never_reports_a_small_error_from_a_degenerate_fit():
    from lss_core.fitcore import elements as E
    fc = _fit(_case(), wide=True)
    acted = 0
    for r, words in _points(fc):
        said = [w for w in words if 'the guard (#810)' in w]
        acted += bool(said)
        if r.chi2_dof > E.GUARD_CHI2_DOF:
            assert said, (r.chi2_dof, r.peaks[0].area, r.peaks[0].area_err)
            assert any('#799 item 10' in w for w in said)           # kept and widened (R2)
            assert r.peaks[0].area_err >= abs(r.peaks[0].area) * (1 - 1e-12)
        assert np.isfinite(r.peaks[0].area) and r.peaks[0].area_err > 0
    assert acted                                                    # the case is there: the guard acts on this scan


def test_the_default_is_untouched():
    from lss_core.fitcore import elements as E
    fc = _fit(_case(), wide=False)
    for r, words in _points(fc):
        assert not [w for w in words if 'the guard (#810)' in w]
        assert r.chi2_dof < E.GUARD_CHI2_DOF
