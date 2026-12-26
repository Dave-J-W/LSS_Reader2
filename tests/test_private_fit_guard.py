"""#810 on the owner's real data (rule 16; private, not in the repository, skipped where absent, as on CI): the guard
on a degenerate point fit, and C1, which keeps the per-element fit's start at the line asked for. The scans are real
seven-element energy scans listed in the private folder's ``exafs/guard.json`` (each row its MCA file, the line's
energy and the window); nothing here names them.

"wide" is the built-in tail-scatter preset with the family's lines free in a window and the box from the line -0.9
to +1.0 keV. Row 0 is the scan where #789's census reached #793's path under "wide" (card s104 in the private
trail): there the series' sum's line ran onto the scatter peak and the scatter was sized from above the beam, so some
points' fits cancelled a held scatter far above the data, with chi2/dof up to 1e12. Since C1 (card s114) that line
is set aside and the start is the line asked for, so no point there is degenerate any more. Row 1 is a scan where
"wide" still reaches the guard: the family's Lb2 group sits under the scatter peak.
- On row 1 under "wide" no point, the sum's or an element's, reports a fit above the guard's level unless the guard
  acted there; where it widened the error (R2) the error covers the line absent (at least the area's size); and the
  guard acts on the scan (``fitcore.elements`` module docs, 7).
- On row 0 under "wide" C1 sets the sum's line aside and says so; every point's line stays within Fit lines'
  CENTRE_TOLERANCE of the detector's width of the line asked for, and no point is above the guard's level.
- The default preset on row 0 is untouched: the guard never acts, and chi2/dof stays below its level.

Since card s124 (#810's live-channel guard; the owner, 2026-12-23: "yes, build the live-channel guard now, study the
floor right after") the guard judges the chi2/dof over the channels where the model is above the engine's floor, and
the reported one where the held scatter is the cause. A fit whose reported chi2/dof only the floor's channels lift
above the level keeps its own error and says so. On these scans and on ``tests/test_private_mca_elements.py``'s energy
scans, each fit's action is compared with the guard as it was (the reported chi2/dof judging every fit): nothing the old
guard left alone is widened now, a fit widened now is degenerate over its live channels (or its held scatter is the
cause), and on a scan where the old guard never acted every fit is the same to the bit.
"""
import collections
import json
import os
import warnings
from dataclasses import replace

import numpy as np
import pytest

import private_data

pytestmark = pytest.mark.private
LIST = private_data.private('exafs', 'guard.json')


def _case(k=0):
    """Row ``k`` of the private list (module docs)."""
    if not os.path.isfile(LIST):
        pytest.skip('the guard\'s real scan is not listed here')
    with open(LIST, encoding='utf-8') as f:
        rows = json.load(f)
    if len(rows) <= k:
        pytest.skip('row %d of the guard\'s real scans is not listed here' % k)
    row = rows[k]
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
    fc = _fit(_case(1), wide=True)
    acted = floor = 0
    for r, words in _points(fc):
        said = [w for w in words if 'the guard (#810)' in w]
        acted += bool(said)
        if E._degenerate(r):            # over its live channels, or the reported where the held scatter is the cause
            assert said, (r.chi2_dof, r.chi2_live, r.peaks[0].area, r.peaks[0].area_err)
            assert any('#799 item 10' in w for w in said)           # kept and widened (R2)
            assert r.peaks[0].area_err >= abs(r.peaks[0].area) * (1 - 1e-12)
        elif r.chi2_dof > E.GUARD_CHI2_DOF and not said:            # the floor's channels alone (card s124): said
            assert any("the engine's floor" in w for w in words), (r.chi2_dof, r.chi2_live)
            floor += 1
        assert np.isfinite(r.peaks[0].area) and r.peaks[0].area_err > 0
    assert acted + floor                                            # the case is there: the scan reaches the level


def test_wide_keeps_the_line_at_the_line_asked_for_on_s104s_scan():
    from lss_core.fitcore import elements as E
    from lss_core.fitcore import fluorescence as fl
    row = _case(0)
    fc = _fit(row, wide=True)
    line = float(row['line'])
    assert 'set aside, so the line starts at the energy asked for' in fc.notes, fc.notes
    reach = fl.CENTRE_TOLERANCE * fl.detector_fwhm(line)
    for r, words in _points(fc):
        assert abs(r.peaks[0].centre - line) < reach, (r.peaks[0].centre, line, reach)
        assert r.chi2_dof < E.GUARD_CHI2_DOF and not [w for w in words if 'the guard (#810)' in w], r.chi2_dof


def test_the_default_is_untouched():
    from lss_core.fitcore import elements as E
    fc = _fit(_case(), wide=False)
    for r, words in _points(fc):
        assert not [w for w in words if 'the guard (#810)' in w]
        assert r.chi2_dof < E.GUARD_CHI2_DOF


# ---- card s124: the live-channel guard against the guard as it was, on real scans ----

ACTIONS = (('w', '#799 item 10'), ('r', 'refitted without it'), ('f', "the engine's floor"))


def _action(words):
    """A point fit's guard action from its words: 'w' widened, 'r' refitted without the held scatter, 'f' the floor's
    words (card s124), '' none."""
    for a, key in ACTIONS:
        if any(key in w for w in words):
            return a
    return ''


def _old_judgment(m):
    """The guard as it was before card s124: the reported chi2/dof judges every fit (``m``: a monkeypatch)."""
    from lss_core.fitcore import elements as E
    m.setattr(E, '_degenerate', lambda res: bool(float(res.chi2_dof) > E.GUARD_CHI2_DOF))
    m.setattr(E, '_floor_made', lambda res: False)


def _same(a, b):
    return (a.peaks[0].area == b.peaks[0].area and a.peaks[0].area_err == b.peaks[0].area_err and
            a.chi2_dof == b.chi2_dof)


def _compare(after, before, label):
    """Every point fit's action now (``after``) against the guard as it was (``before``), both ``_points`` lists:
    the invariants of card s124, and the counts said (a warning, so that the runner's log keeps them)."""
    from lss_core.fitcore import elements as E
    assert len(after) == len(before)
    moves = collections.Counter()
    for (ra, wa), (rb, wb) in zip(after, before):
        a, b = _action(wa), _action(wb)
        moves[b + '>' + a] += 1
        if a == 'w':                                    # widened now: degenerate as the guard judges it now
            assert E._degenerate(ra), (label, ra.chi2_dof, ra.chi2_live)
        if a == 'f':                                    # the floor's words: its own error, under the level where it lives
            assert not [w for w in wa if 'the guard (#810)' in w] and ra.chi2_live <= E.GUARD_CHI2_DOF
        assert not (b == '' and a == 'w'), label        # nothing the old guard left alone is widened now
    if not any(_action(wb) for _, wb in before):        # the old guard never acted: nothing moves, to the bit
        assert all(_same(ra, rb) for (ra, _), (rb, _) in zip(after, before)), label
    warnings.warn('#810 live-channel guard (card s124), %s: %d fits, before>after %s' % (
        label, len(after), ', '.join('%s %d' % (k, v) for k, v in sorted(moves.items()))))
    return moves


@pytest.mark.parametrize('k, wide', [(0, False), (0, True), (1, False), (1, True)],
                         ids=['row0-default', 'row0-wide', 'row1-default', 'row1-wide'])
def test_the_live_channel_guard_against_the_old_on_the_guards_scans(k, wide, monkeypatch):
    row = _case(k)
    after = _points(_fit(row, wide))
    with monkeypatch.context() as m:
        _old_judgment(m)
        before = _points(_fit(row, wide))
    _compare(after, before, 'guard row %d %s' % (k, 'wide' if wide else 'default'))


def _elements_scan(k):
    """``tests/test_private_mca_elements.py``'s entry ``k`` fitted whole with the window's default (the scan's own
    escape scale), as ``tests/test_private_fit_floor.py`` fits it. Returns the fit code's ``ElementsFit``."""
    from lss_core import fitlines, mcaelements_fit as F
    from lss_core.fitcore import elements as E
    import test_private_edge_family as tpe
    each, total, options, beams, _window = tpe._whole(k)
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], options['options'], True)
    options = dict(options, escape_scale=esc['scale'])
    got = []
    real = E.fit_elements

    def keep(*a, **kw):
        got.append(real(*a, **kw))
        return got[-1]
    E.fit_elements = keep
    try:
        out = F.fit_elements(each, total, options)
    finally:
        E.fit_elements = real
    assert not getattr(out, 'failed', '')
    return got[-1]


@pytest.mark.slow
def test_the_live_channel_guard_against_the_old_on_the_energy_scans(monkeypatch):
    import test_private_mca_elements as pme
    if not pme.SCANS:
        pytest.skip(pme.NO_LIST)
    for k in pme.INDICES:
        after = _points(_elements_scan(k))
        with monkeypatch.context() as m:
            _old_judgment(m)
            before = _points(_elements_scan(k))
        _compare(after, before, 'energy scan %d, the default' % k)
