"""#548 on the owner's real seven-element energy scans (rule 16; private data, not in the repository, skipped where
absent, as on CI). The scans are those of ``tests/test_private_mca_elements.py``'s list; nothing here names them, and
the tests refer to its entries by index.

The scans cross a lanthanide L3 edge that the fit code's line table did not hold. Since #548 it holds the family
(``fitcore/data/family_lines.json``: its rows from 0.1 eV above the L3 edge on). The per-element fit's held scatter
(#632; the default, rung 3 with 4) therefore gets the family's own lines beside it, its L3-M1 line among them, instead
of none and a note:

- on each whole scan, ``mcaelements_fit.line_model`` holds the scatter with the family's lines and no note;
- the fit over the whole scan never refuses, every element's I is finite with dI > 0, and against the same fit with
  the family's rows hidden (the table before #548), each element's I moves by under half its error above the edge
  (gidder, 2026-12-16: under 0.17 of it, 95 % within 0.09; the elements' sum under 0.12 %), and below the edge,
  where the family is not excited, by under a tenth of the element's median error there (under 0.03 of it).

#705 left out: at two points below the edge of one scan, the fit is degenerate with or without the family's rows
(dI near 1e-9, about 2e4 times below its neighbours'; one element's area -2.4 there, -3.6 after). Points where either
fit's dI is under 1e-3 of the element's median dI are left out of the comparison, at most two per element."""
import numpy as np
import pytest

import test_private_mca_elements as pme

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]
NEW = ('Nd L', 'Sm L', 'Eu L', 'Tb L', 'Dy L')            # the families #548 brought into the table


def _whole(k):
    """Entry k's whole scan as the window's per-element fit gets it (every kept point): (each, total, options with
    the default line model, beams, window)."""
    from lss_core import mcaelements_fit
    from lss_core.fitcore import fluorescence, peaks
    s, _path = pme._entry(k)
    es, blocks = pme._read(k)
    window = tuple(float(v) for v in s['window'])
    first = fluorescence.first_channel(blocks[0][1])
    ser = mcaelements_fit.series_of(es, None, normalise='Monc', first_channel=first)
    pts = list(ser['points'])
    dt = {e: [float(es.dt_factor[p, es.elements.index(e)]) if es.present[p, es.elements.index(e)] else float('nan')
              for p in pts] for e in ser['each']}
    beams = [float(es.energy[p]) if es.energy[p] > 0 else float('nan') for p in pts]
    options = dict(options=peaks.FitOptions(x_range=window), noise_kev=0.12, noise_set=False, dt_factors=dt,
                   poisson=True, detector_width=None, strip_escapes=True, beams=beams, shape='tail', scatter='model')
    return ser['each'], ser['total'], options, np.asarray(beams, float), window


@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_the_held_scatter_gets_the_family_s_lines_on_the_real_edge_scans(k):
    from lss_core import mcaelements_fit as F
    from lss_core.fitcore import fluorescence
    _each, _total, options, beams, window = _whole(k)
    centre = F.centre_of(options['options'])
    family, edge, _line = F.edge_crossed(beams, centre, window)
    assert family in NEW
    shape, scatter, b, e, lines, notes = F.line_model('tail', 'model', beams, centre, window)
    assert (scatter, e, notes) == ('model', edge, [])
    rows = fluorescence.family_rows(family, float(np.max(beams)))
    assert 'Ll' in {n for n, _, _ in rows}                     # the L3-M1 line under the escape's path
    assert len(lines) == 1 and lines[0][0] == edge and len(lines[0][1]) == len(rows)


@pytest.mark.slow
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_the_family_s_lines_move_the_real_areas_well_inside_their_errors(k, monkeypatch):
    from lss_core import mcaelements_fit as F
    from lss_core.fitcore import fluorescence
    each, total, options, beams, window = _whole(k)
    edge = F.line_model('tail', 'model', beams, F.centre_of(options['options']), window)[3]
    after = F.fit_elements(each, total, dict(options))
    rows = fluorescence.family_rows
    monkeypatch.setattr(fluorescence, 'family_rows', lambda key, b: [] if key in NEW else rows(key, b))
    before = F.fit_elements(each, total, dict(options))
    above = beams > edge
    assert above.any() and (~above).any()
    for fit in (after, before):
        assert not getattr(fit, 'failed', '')
        assert len(fit.each) == 7
    for el in after.each:
        I1, dI1 = np.asarray(after.each[el]['I'], float), np.asarray(after.each[el]['dI'], float)
        I0, dI0 = np.asarray(before.each[el]['I'], float), np.asarray(before.each[el]['dI'], float)
        assert np.all(np.isfinite(I1)) and np.all(dI1 > 0), el
        sane = np.minimum(dI0, dI1) >= 1e-3 * np.median(dI0)    # #705's degenerate points left out
        assert np.sum(~sane) <= 2, (el, np.flatnonzero(~sane))
        up, down = above & sane, ~above & sane
        assert np.all(np.abs(I1 - I0)[up] < 0.5 * dI0[up]), (el, np.max(np.abs(I1 - I0)[up] / dI0[up]))
        below = np.median(dI0[down])
        assert np.all(np.abs(I1 - I0)[down] < 0.1 * below), (el, np.max(np.abs(I1 - I0)[down]) / below)
