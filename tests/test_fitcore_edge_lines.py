"""A line of the element's own family just beyond Fit lines' box (LSS_Reader2 issue 365): with the family and the
beam energy given (``fit_line_series``' ``family`` and ``beam_kev``), such a line is fitted as a peak of its own and
the box widened past it (``fluorescence.edge_lines``). On the public real blanks only La L's Lβ1 (5.04 keV, 0.58 of
Lα) is such a line, on the four 6.1 keV blanks. The measurement: ``python -m fitstudies.edge_lines_check``."""
import json

import numpy as np
import pytest

from fitstudies import edge_lines_check as elc
from fitstudies import xrf_blanks as xb, xrf_shootout as xs
from lss_core.fitcore import fluorescence as fluo
from synthetic import mca_more

LA = 'E6.1-d|La L|3000|3'
LB1 = 5.0421


def _family(bc):
    return dict(family=bc.cond.target, beam_kev=bc.cond.beam.energy)


def test_the_family_table_is_the_synthetic_spectra_s():
    with open(fluo.FAMILY_LINES_FILE, encoding='utf-8') as f:
        mine = json.load(f)['lines']
    theirs = {k: {'family': v['family'], 'edge': v['edge'], 'beams': v['beams']}
              for k, v in mca_more.TABLES['lines'].items()}
    assert mine == theirs
    for key, v in theirs.items():
        for beam in [float(b) for b in v['beams']] + [v['edge'] - 0.01, 50.0]:
            assert fluo.family_lines(key, beam) == mca_more.family_lines(key, beam), (key, beam)
    assert fluo.family_lines('Xx K', 10.0) == [] and fluo.family_lines('La L', None) == []


def test_an_l_family_s_row_never_lies_across_an_edge_from_the_beam():
    """#548: an L family is tabulated 0.1 eV above each of its L3, L2 and L1 edges and every 0.05 keV or less
    between L2 and L1 (``tests/tools/xrf_tables.py``), so the row ``family_lines`` takes for a beam lies in the
    beam's own edge interval. Before, the table began above L1 for some families (Gd L: none between 7.243 and 8.5
    keV) and lay across an edge for others (Pb L at 15.5 keV took its 15.0 keV row, below L2)."""
    seen = 0
    for key, v in mca_more.TABLES['lines'].items():
        if v['family'] != 'L':
            continue
        seen += 1
        edges = [v['edges'][s] for s in ('L3', 'L2', 'L1')]
        assert edges[0] == v['edge']
        beams = sorted(float(b) for b in v['beams'])
        for b in np.arange(edges[0] + 2e-4, edges[2] + 0.5, 0.0025):
            if any(0 < b - x <= 1.5e-4 for x in edges):
                continue                                       # within the 0.1 eV before an edge's first row
            row = max(x for x in beams if x <= b + 1e-9)
            assert sum(row > x for x in edges) == sum(b > x for x in edges), (key, b, row)
        between = [x for x in beams if edges[1] < x < edges[2]]
        assert max(np.diff([edges[1]] + between + [edges[2]])) <= 0.05 + 2e-4, key

        def names(b):
            return {n for n, _, _ in fluo.family_lines(key, b)}
        assert 'Ll' in names(edges[0] + 2e-4) and not names(edges[0] + 2e-4) & {'Lb1', 'Lb3'}, key   # L3 only
        assert 'Lb1' in names(edges[1] + 2e-4) and 'Lb3' not in names(edges[1] + 2e-4), key         # L2 too
        assert 'Lb3' in names(edges[2] + 2e-4), key                                                  # and L1
    assert seen == 10


def test_the_lanthanides_the_exafs_view_knows_have_family_rows():
    """#548: every family of the EXAFS view's edge table (``exafs.edge_table``: the line table's and the lanthanide
    L3 edges of ``exafs._MORE_L3``) has family rows just above its edge, so the per-element fit's held scatter gets
    the family's own lines beside it. The EXAFS view's main lines are the X-ray data booklet's, within 1 eV of
    xraylib's (Eu Lα1: 5.8457 against 5.846 keV)."""
    from lss_core import exafs
    for key, (edge, line) in exafs.edge_table().items():
        rows = fluo.family_rows(key, edge + 0.01)
        assert rows, key
        if line is not None:
            assert any(abs(e - line) < 1e-3 for _, e, _ in rows), key


def test_only_la_l_has_a_family_line_at_the_edge_on_the_public_blanks():
    got = {}
    for name, bc in xb.design().items():
        c = bc.cond
        got.setdefault(tuple(name.split('|')[:2]),
                       fluo.edge_lines(c.line, c.box_range(), c.target, c.beam.energy, c.detector.noise))
    touched = {k: v for k, v in got.items() if v}
    assert len(got) == 24
    assert sorted(touched) == [('E6.1-%s' % s, 'La L') for s in 'abcd']
    assert all(v == pytest.approx([LB1], abs=1e-4) for v in touched.values())


def test_the_rule_s_limits():
    """Lβ1 within a detector width above the box is taken; not where the widened box would come within its own
    half-width of the beam, nor a weak line (Ti Kβ, 0.20 of Kα), nor without the family or the beam energy."""
    fw = fluo.detector_fwhm(4.6493)
    assert fluo.edge_lines(4.6493, (4.30, 4.99), 'La L', 6.1) == pytest.approx([LB1], abs=1e-4)
    assert LB1 + fw > 6.1 - (4.6493 - 3.70)                       # the box's half-width reaches past the ceiling
    assert fluo.edge_lines(4.6493, (3.70, 4.99), 'La L', 6.1) == []
    assert fluo.edge_lines(4.6493, (4.30, 4.99 - 1.1 * fw), 'La L', 6.1) == []     # Lβ1 more than a width beyond
    assert fluo.edge_lines(4.5089, (4.20, 4.85), 'Ti K', 6.1) == []                # Ti Kβ at 4.93 keV, weak
    assert fluo.edge_lines(4.6493, (4.30, 4.99), None, 6.1) == []
    assert fluo.edge_lines(4.6493, (4.30, 4.99), 'La L', None) == []


def _series(name, rep=0):
    bc = xb.design((name.split('|')[0],))[name]
    spec = bc.spectra()
    rng = np.random.default_rng([xb.SEED, 13, xb.condition_index(name), rep])
    return bc, [xs._normalise(bc.draw(spec, rng), spec.calib) for _ in range(bc.cond.series)]


def _same(a, b):
    """Two Fit lines results with the same numbers, bit for bit."""
    assert a['fallback'] == b['fallback'] and a['refused'] == b['refused'] and a['j'] == b['j']
    assert [(p.centre, p.fwhm, p.area) for p in a['ref'].peaks] == [(p.centre, p.fwhm, p.area) for p in b['ref'].peaks]
    assert [r.peaks[a['j']].area for r in a['each']] == [r.peaks[b['j']].area for r in b['each']]
    assert [r.peaks[a['j']].area_err for r in a['each']] == [r.peaks[b['j']].area_err for r in b['each']]
    assert a['limits'] == b['limits']


def test_nothing_changes_without_a_family_line_at_the_edge():
    """Ti K on the same blank has none: with the family given, the same numbers bit for bit; and La L without the
    family is Fit lines as before."""
    bc, data = _series('E6.1-d|Ti K|3000|1')
    o, noise = elc.options(bc), bc.cond.detector.noise
    a = fluo.fit_line_series(data, o, noise_kev=noise)
    b = fluo.fit_line_series(data, o, noise_kev=noise, **_family(bc))
    _same(a, b)
    assert a['edge_lines'] == b['edge_lines'] == []
    bc, data = _series('E6.1-d|La L|1000|1')
    o = elc.options(bc)
    _same(fluo.fit_line_series(data, o, noise_kev=noise), fluo.fit_line_series(data, o, noise_kev=noise, family=None,
                                                                               beam_kev=6.1))


@pytest.mark.slow        # about 28 s, a study's check: nightly (docs/TESTING.md, the quick suite's budget; #648)
def test_la_l_reads_right_noise_free_with_lb1_fitted_apart():
    """La L on the broadest 6.1 keV blank, noise-free (the thinned blank's expectation plus the line's): the area
    read per photon over the clean twin's, as the blanks bench's truth is made. One free-width peak in the box takes
    part of Lβ1 (40 % of it lies inside) and reads 1.22 × (the fallback 1.10 ×); with Lβ1 its own peak, 1.02 × (the
    fallback 1.01 ×), measured 2026-12-04. The blank-alone fit is not subtracted as
    in LSS_Reader2's test: with two free lines and no La L, the sum's best fit is a broad bump, not a line."""
    bc = xb.design(('E6.1-d',))[LA]
    spec = bc.spectra()
    truth = xb.mm.family_photons(spec, bc.cond.target)
    blank = bc.blank['counts'].astype(float) * bc.p
    twin = bc.cond.twin().spectrum().expected
    noise = bc.cond.detector.noise
    o = elc.options(bc)

    def k(counts, photons, kw, fallback):
        data = [xs._normalise(counts.copy(), spec.calib) for _ in range(3)]
        keep = fluo.credible_line                    # the fallback, forced: the check refuses the sum's line
        if fallback:
            fluo.credible_line = lambda *a, **k: 'forced (test)'
        try:
            b = fluo.fit_line_series(data, o, noise_kev=noise, credible=fallback, limits_when_refused=False, **kw)
        finally:
            fluo.credible_line = keep
        assert bool(b['fallback']) == fallback
        return b['each'][0].peaks[b['j']].area / photons, b

    def ratio(kw, fallback):
        a, b = k(blank + spec.expected, truth, kw, fallback)
        return a / k(twin, xs.TWIN_PHOTONS, kw, fallback)[0], b

    one, b1 = ratio({}, False)
    assert one > 1.15 and b1['edge_lines'] == [] and len(b1['ref'].peaks) == 1
    two, b2 = ratio(_family(bc), False)
    assert two == pytest.approx(1.0, abs=0.07)
    assert b2['edge_lines'] == pytest.approx([LB1], abs=1e-4) and len(b2['ref'].peaks) == 2
    lo, hi = bc.cond.box_range()
    fw = fluo.detector_fwhm(bc.cond.line, noise)
    assert b2['options'].x_range == pytest.approx((lo, LB1 + fw)) and b2['options'].n_peaks == 2
    assert b2['ref'].peaks[b2['j']].centre == pytest.approx(bc.cond.line, abs=0.02)
    fb, b3 = ratio(_family(bc), True)
    assert fb == pytest.approx(1.0, abs=0.05) and len(b3['ref'].peaks) == 2     # the fallback has Lβ1 too


@pytest.mark.slow
def test_la_l_pulls_within_2_at_1_and_3_times_the_background():
    """Noisy, as the blanks bench draws them: 20 series of 10 per condition on E6.1-d, Fit lines' default (the
    credible-line check, the line test, the fallback), the truth each way's own factor on the clean twin. The pulls'
    mean: +0.82, +0.28, +1.41 and +0.57 with Lβ1 its own peak, +2.09, +3.86, +4.32 and +7.10 without (2026-12-05,
    the sum-fit rule of #441/#446; about 3 minutes). Before that rule: +1.89, +0.56, +1.74 and +0.99
    with, +2.58, +3.86, +4.40 and +7.10 without (2026-12-04, the seeds fixed)."""
    for name in ('E6.1-d|La L|1000|1', 'E6.1-d|La L|1000|3', 'E6.1-d|La L|3000|1', 'E6.1-d|La L|3000|3'):
        s = elc.summary(elc.run_condition((name, 20)))
        assert abs(s[(name, 'with')][3]) < 2, (name, s[(name, 'with')])
        assert s[(name, 'without')][3] > s[(name, 'with')][3], name
