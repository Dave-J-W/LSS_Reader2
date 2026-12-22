"""#739 step 4 (several peaks and the family's lines in the per-element fit) on the owner's real seven-element energy
scans (rule 16; private data, not in the repository, skipped where absent, as on CI). The scans are those of
``tests/test_private_mca_elements.py``'s list; nothing here names them, and the tests refer to its entries by index.

Built-in tail-scatter (the default: the tail, the step and the scatter held) as the window's per-element fit runs it
on the whole scan (the scan's own escape scale, as #760's test does; the line asked for as its centre, as the window
gives it), with the Family lines row set to 'none' (the default before the owner's choice of 2026-12-19), to
'edge', to 'window' (the table's ratios), and as the built-in has it since that choice ('built-in': 'window', the
ratios free; #739 (c), cards s99 and s106):

- 'none' is the fit before: one peak, no family's lines (``ElementsOptions.peaks`` 'line', ``family_lines``
  'none'), and no word of them in the method;
- on these scans 'edge', 'window' and the built-in give 'none''s numbers to the bit (every area and error of the sum
  at each point, Combined and each element), with a note saying why nothing was added: inside the window stands only
  the line's own group, a weak line (4.4 % of it) lies 0.4 detector widths below the window's low edge (under
  ``EDGE_STRENGTH``) and the next group 2.7 widths above its high edge (beyond ``EDGE_SPILL``), and the beam stays
  below the edge that excites the beta group (card s98, the private trail).

Card s98 also fitted the real case these scans cannot give, a one-element XFNTR curve whose beta group sits one FWHM
past the listed window's top (the family's lines fitted there reach chi2/dof 1.15 against the default's 31, and the
default reads the line 11.5 % low); that file is not among the private tests' data, so it is checked on the card
(and the default's numbers on it were the same to the bit before and after this step)."""
import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


def _fit(k, mode):
    from lss_core import fitlines, mcaelements_fit as F
    from lss_core.fitcore import elements as E
    from lss_core.fitcore import presets as P
    got = []
    real = E.fit_elements

    def keep(*a, **kw):
        got.append(real(*a, **kw))
        return got[-1]

    from dataclasses import replace
    each, total, options, beams, window = tpe._whole(k)
    # the line asked for, as the window's Fit options carry it (the family's lines are placed from it): the main line
    # of the edge the scan crosses
    line = F.edge_crossed(beams, F.centre_of(options['options']), window)[2]
    options['options'] = replace(options['options'], centres=(float(line),))
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], options['options'], True)
    p = P.built_in('tail-scatter')
    if mode != 'built-in':          # step 4's modes as it tested them, the ratios at the table's (the built-in: free)
        P.set_path(p, 'family.mode', mode)
        P.set_path(p, 'family.ratios', 'table')
    opts = {kk: v for kk, v in options.items() if kk not in ('shape', 'scatter')}
    opts.update(escape_scale=esc['scale'], preset=p)
    E.fit_elements = keep
    try:
        fit = F.fit_elements(each, total, opts)
    finally:
        E.fit_elements = real
    return fit, got[-1]


def _numbers(fit):
    out = [np.asarray(fit.total_I, float), np.asarray(fit.total_dI, float), np.asarray(fit.combined['I'], float),
           np.asarray(fit.combined['dI'], float)]
    for e in sorted(fit.each):
        out += [np.asarray(fit.each[e]['I'], float), np.asarray(fit.each[e]['dI'], float)]
    return out


@pytest.fixture(scope='module')
def default():
    return {}


@pytest.mark.slow
@pytest.mark.parametrize('mode', ['edge', 'window', 'built-in'])
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_the_family_s_lines_leave_the_real_energy_scans_as_they_were(k, mode, default):
    if k not in default:
        default[k] = _fit(k, 'none')
    ref, fc0 = default[k]
    assert not ref.failed
    assert (fc0.options.peaks, fc0.options.family_lines) == ('line', 'none')
    assert "the family's lines" not in fc0.method and 'other peak' not in fc0.method
    assert all(r is None or len(r.peaks) == 1 for r in fc0.total)
    fit, fc = _fit(k, mode)
    assert not fit.failed and fc.options.family_lines == ('window' if mode == 'built-in' else mode)
    assert fc.options.family_ratios == ('free' if mode == 'built-in' else 'table')
    for a, b in zip(_numbers(fit), _numbers(ref)):
        assert np.array_equal(a, b, equal_nan=True)
    assert "the family's lines:" not in fc.method
    words = ' '.join(fit.flags[sorted(fit.flags)[0]]['notes']) + ' ' + str(fc.notes)
    assert "family's lines" in words, words


def _sum(k, mode):
    """Fit lines' Sum of entry k's whole scan as the window plans it (``fitlines.plan`` with built-in tail-scatter,
    Model 'two-models', and the points' beams; the line asked for as its centre), the Family lines row at ``mode``
    ('none': every built-in's before the owner's choice of 2026-12-19, and the Sum's since then until #739 (c)'s
    second part, no family given to it) or as the built-in has it ('built-in': 'window', the ratios free): (the plan,
    fit_line_series' dict)."""
    import copy
    from dataclasses import replace
    from lss_core import fitlines, mcaelements_fit as F, mcapresets
    _each, total, options, beams, window = tpe._whole(k)
    line = F.edge_crossed(beams, F.centre_of(options['options']), window)[2]
    fo = replace(options['options'], centres=(float(line),))
    pre = copy.deepcopy(mcapresets.built_in('tail-scatter'))
    if mode != 'built-in':
        pre['family']['mode'] = mode
    pars = [{'Energy': float(v)} for v in beams]
    plan = fitlines.plan(list(total), pars, fo, line_opts=fitlines.line_options({}), preset=pre,
                         elements_extra=mcapresets.to_legacy(pre)[2], beam=(float(beams[0]), '#Energy'),
                         beams=[float(v) for v in beams])
    return plan, fitlines.run(plan)


def _sum_numbers(both):
    j = both['j']
    return [None if r is None or not r.peaks else (r.peaks[j].area, r.peaks[j].area_err, r.chi2_dof, len(r.peaks))
            for r in both['each']]


@pytest.mark.slow
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_fit_lines_sum_with_the_family_s_lines_is_as_it_was_on_the_real_energy_scans(k):
    """#739 (c), its second part: the built-in's 'window' reaches Fit lines' Sum (the engine's line test fits the
    family's groups the series' sum shows, the family guessed at the points' median beam, as the per-element fit
    guesses it); on these scans the sum shows none past the line's own group, so the Sum is 'none''s (the Sum as every
    built-in fitted it before) to the bit: every point's area, error, chi2/dof and number of peaks, and the
    fallback."""
    p_none, ref = _sum(k, 'none')
    p_win, got = _sum(k, 'built-in')
    assert not {'family', 'family_lines', 'family_ratios'} & set(p_none.fit)
    assert (p_win.fit.get('family_lines'), p_win.fit.get('family_ratios')) == ('window', 'free')
    assert p_win.fit.get('family') is not None
    assert not got.get('edge_lines')
    a, b = _sum_numbers(got), _sum_numbers(ref)
    assert len(a) == len(b) == len(p_win.data) and all(v is not None for v in a)
    assert a == b
    assert got.get('fallback') == ref.get('fallback')
