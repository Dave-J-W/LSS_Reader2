"""Target (LSS_Reader2 #738, the MCA tab's Fit setup; step 1 of #739's one-engine plan, A2; ``lss_core.fitcore.target``):
one choice of the line's element and family in place of the guesses each fit path made.

The plan's test (docs/superpowers/plans/2026-12-17-mca-fit-setup.md): with Target set, ``guess_family``,
``edge_crossed`` and the partner are not called; on a synthetic Co Kα / Er Lα tie (their main lines 18 eV apart) the
fit uses the chosen family. Main man's rule 1 on #739: one combination with the options already in (the tail, the held
scatter, the family's lines at the edge), on the sum and on an element. From file (every built-in), nothing changes.
Synthetic data only; the owner's real scans are ``tests/test_private_target.py``'s."""
import numpy as np
import pytest

from lss_core import exafs, fitlines, live, mcapresets
from lss_core import mcaelements_fit as F
from lss_core.fitcore import fluorescence, peaks, pinned, xrf_lines
from lss_core.fitcore import presets as P
from lss_core.fitcore import target as T

CO_KA1 = xrf_lines.TABLE['Co K'][2]['Ka1']          # 6.9303 keV
ER_LA1 = xrf_lines.TABLE['Er L'][2]['La1']          # 6.9486 keV: 18 eV above
CO_EDGE, ER_EDGE = T.edge('Co K')[0], T.edge('Er L')[0]
CO_KB1, ER_LB1 = xrf_lines.TABLE['Co K'][2]['Kb1'], xrf_lines.TABLE['Er L'][2]['Lb1']
BEAMS = np.linspace(7.5, 8.6, 12)                   # crosses Co's K edge (7.709 keV) and Er's L3 edge (8.358 keV)
WINDOW = (6.75, 7.15)                               # both main lines inside
FO = peaks.FitOptions(background='quadratic', n_peaks=1, x_range=WINDOW, centres=(CO_KA1,))


def _series(n=4, seed=5, centre=CO_KA1):
    """A small synthetic series on a 10 eV axis: one line at ``centre`` and an elastic peak at 10 keV."""
    rng = np.random.default_rng(seed)
    x = np.arange(5.0, 10.5, 0.01)
    out = []
    for _ in range(n):
        lam = 15 + 500 * np.exp(-0.5 * ((x - centre) / 0.065) ** 2) + 2000 * np.exp(-0.5 * ((x - 10.0) / 0.07) ** 2)
        y = rng.poisson(lam).astype(float)
        out.append(np.column_stack([x, y, np.sqrt(np.maximum(y, 1.0))]))
    return out


def _pars(beams):
    return [{'Q': (0.0, 0.0, 0.01 * (i + 1)), 'Energy': float(b)} for i, b in enumerate(beams)]


def _pinned(preset_id, family, *paths):
    p = P.built_in(preset_id)
    P.set_path(p, 'target.family', pinned.pinned(family))
    for path, value in paths:
        P.set_path(p, path, value)
    return p


@pytest.fixture
def no_guess(monkeypatch):
    """Every guess Target replaces, made to fail and recorded (a failure inside a fit that catches it still shows)."""
    called = []

    def spy(name):
        def guess(*a, **k):
            called.append(name)
            raise AssertionError('%s called with Target set' % name)
        return guess
    monkeypatch.setattr(fluorescence, 'guess_family', spy('guess_family'))
    monkeypatch.setattr(F, 'edge_crossed', spy('edge_crossed'))
    monkeypatch.setattr(fluorescence, 'partner_line', spy('partner_line'))
    return called


# ---- the module --------------------------------------------------------------------------------------------------

def test_the_families_and_edges_are_those_every_path_guessed_from():
    edges = exafs.edge_table()
    assert T.FAMILIES == tuple(sorted(edges)) and len(T.FAMILIES) == 27
    fluorescence.family_lines('Ca K', 10.0)                      # loads the family table
    assert set(T.FAMILIES) == set(fluorescence._FAMILY_LINES)
    for f in T.FAMILIES:
        assert T.known(f) and T.edge(f) == edges[f]
        pl = T.partner(f)
        if pl is not None:                                       # partner_line's dict, at the family's own main line
            assert fluorescence.partner_line(pl['main_kev']) == pl, f
        e, line = T.edge(f)
        b = np.linspace(e - 0.1, e + 0.1, 9)
        assert T.crossed(b, f) == F.edge_crossed(b, line, (line - 0.004, line + 0.004)) == (f, e, line), f
        assert T.crossed(b[b > e], f) is None                    # no point below the edge
        assert T.crossed(np.linspace(e - 0.02, e + 0.1, 7), f) is None    # none 30 eV below it
    assert not T.known('Nd L3') and not T.known(None)
    with pytest.raises(ValueError, match='not a family'):
        T.edge('Nd L3')


def test_the_data_checks_say_what_does_not_fit_the_scan():
    assert T.checks('Er L', BEAMS, WINDOW) == []
    above = T.checks('Er L', np.full(3, 10.0))
    assert len(above) == 1 and 'does not cross its L3 edge' in above[0] and 'every point is above it' in above[0]
    assert 'every point is below it' in T.checks('Cu K', BEAMS)[0]
    e = T.edge('Er L')[0]
    assert 'every point is below it' in T.checks('Er L', [e - 0.02, e - 0.01])[0]    # inside the margin, not above
    assert 'no point is far enough below it' in T.checks('Er L', [e - 0.02, e + 0.1])[0]
    out = T.checks('Cu K', None, WINDOW)
    assert len(out) == 1 and 'main line (8.048 keV) lies outside the window' in out[0]
    assert T.checks('Er L', [10000.0, 10200.0]) == []            # eV, not keV: nothing is said from them


# ---- the preset's row ------------------------------------------------------------------------------------------------

def test_the_row_is_from_file_in_every_built_in_and_a_pinned_family_reads_back():
    row = [o for o in P.OPTIONS if o.path == 'target.family'][0]
    assert (row.tab, row.filed, row.status, row.acts_on, row.allowed) == ('target', True, None, 'both', T.FAMILIES)
    for b in P.BUILT_IN:
        assert P.validate(b)[0]['target']['family'] == pinned.FILE, b['meta']['id']
        assert P.to_options(b).extra['target'] is None, b['meta']['id']
    q, words = P.validate(_pinned('gauss', 'Nd L'))
    assert q['target']['family'] == pinned.pinned('Nd L') and words == []
    q, words = P.validate(_pinned('gauss', 'Nd L3'))             # L3 apart is not in the line table
    assert q['target']['family'] == pinned.FILE and any(w.startswith("target.family 'Nd L3'") for w in words)
    assert 'no family' in pinned.misfit(row, pinned.pinned('Nd L'), pinned.FileFacts(families=('Cu K',)))
    # from file, a family the file suggests is the window's to show, never a Target
    facts = pinned.FileFacts(suggested={'target.family': 'Co K'})
    assert P.to_options(P.built_in('gauss'), file_facts=facts).extra['target'] is None
    assert 'element and family: Nd L' in mcapresets.edits(_pinned('gauss', 'Nd L'))


def test_a_recipe_names_target_only_when_pinned_and_remakes_it():
    kw = fitlines.preset_keywords(_pinned('gauss', 'Er L'))
    assert kw['target'] == 'Er L'
    assert "target='Er L'" in fitlines.recipe_line(dict(kw, credible=True))
    again = live.keywords_from_recipe(fitlines.fluorescence_recipe([1], {}, dict(kw, credible=True)))
    assert again['target'] == 'Er L'
    plain = fitlines.recipe_line(dict(fitlines.preset_keywords(P.built_in('gauss')), credible=True))
    assert 'target' not in plain


# ---- the plan's test: no guess with Target set ---------------------------------------------------------------------

def test_with_target_set_no_guess_is_made(no_guess):
    data, pars = _series(12), _pars(BEAMS)
    p = _pinned('gauss', 'Er L', ('family.mode', 'edge'))
    po = P.to_options(p, FO, beam_kev=BEAMS)
    assert po.extra['target'] == po.extra['family'] == 'Er L'
    plan = fitlines.plan(data, pars, FO, beam=(10.0, 'test'), preset=p, line_opts=fitlines.line_options({}))
    assert plan.fit['target'] == plan.fit['family'] == 'Er L'
    assert plan.escape is None or plan.escape['edge'][0] == 'Er L'       # the escape scale's edge: Target's
    both = fitlines.run(plan)                    # the noise mask: measure_run_noise with Target's family
    oc = fitlines.outcome(plan, both, list(range(len(pars))), pars, [1] * len(pars))
    assert oc.lines_fit['target'] == 'Er L'
    st = fitlines.check_base(plan.data, list(range(len(pars))), [r[1] for r in oc.rows], [1] * len(pars),
                             beam_kev=10.0)
    st = fitlines.check_fits(st, oc.each, oc.j, oc.rows, 1, 0.3, None, target=oc.lines_fit['target'])
    assert (ER_LB1, 'Lβ1') in st['markers']                         # Target's partner, not Co Kβ
    model = F.line_model('tail', 'model', BEAMS, CO_KA1, WINDOW, target='Er L')
    assert model[1] == 'model' and model[3] == ER_EDGE
    eo, _notes = F.preset_options(_pinned('tail-scatter', 'Er L'), FO, BEAMS, 'strip')
    assert (eo.scatter, eo.edge_kev) == ('model', ER_EDGE)
    assert no_guess == []


# ---- the Co Kα / Er Lα tie -------------------------------------------------------------------------------------------

def test_on_a_co_ka_er_la_tie_each_path_takes_the_chosen_family(monkeypatch):
    assert fluorescence.guess_family(CO_KA1, 10.0) == 'Co K'          # what every path guessed
    data = _series(12)
    # the noise mask: the lines left out where the detector's width is measured from the elastic
    seen = []
    real = fluorescence.measure_noise
    monkeypatch.setattr(fluorescence, 'measure_noise', lambda *a, **k: seen.append(list(k['lines'])) or real(*a, **k))
    fluorescence.fit_line_series(data, FO, beam_kev=10.0)
    fluorescence.fit_line_series(data, FO, beam_kev=10.0, target='Er L')

    def has(lines, kev):
        return any(abs(e - kev) < 2e-3 for e in lines)
    assert has(seen[0], CO_KB1) and not has(seen[0], ER_LB1)
    assert has(seen[1], ER_LB1) and not has(seen[1], CO_KB1)
    # the family's lines at the window's edge
    p = P.built_in('gauss')
    P.set_path(p, 'family.mode', 'edge')
    assert P.to_options(p, FO, beam_kev=np.full(3, 10.0)).extra['family'] == 'Co K'
    P.set_path(p, 'target.family', pinned.pinned('Er L'))
    assert P.to_options(p, FO, beam_kev=np.full(3, 10.0)).extra['family'] == 'Er L'
    # the scatter gate's edge and the family's lines beside the scatter
    guessed = F.line_model('tail', 'model', BEAMS, CO_KA1, WINDOW)
    chosen = F.line_model('tail', 'model', BEAMS, CO_KA1, WINDOW, target='Er L')
    assert guessed[3] == CO_EDGE and guessed[4][0][0] == CO_EDGE
    assert chosen[3] == ER_EDGE and chosen[4][0][0] == ER_EDGE
    # the scan's own escape scale's edge
    pars = _pars(BEAMS)
    assert fitlines.scan_escape(data, pars, FO, 'strip')['edge'][0] == 'Co K'
    assert fitlines.scan_escape(data, pars, FO, 'strip', target='Er L')['edge'][:2] == ('Er L', ER_EDGE)
    # the Fit check's partner
    plan = fitlines.plan(data, pars, FO, beam=(10.0, 'test'), line_opts=fitlines.line_options({}))
    both = fitlines.run(plan)
    frames = list(range(len(pars)))
    oc = fitlines.outcome(plan, both, frames, pars, [1] * len(pars))

    def state(target):
        st = fitlines.check_base(plan.data, frames, [r[1] for r in oc.rows], [1] * len(pars), beam_kev=10.0)
        return fitlines.check_fits(st, oc.each, oc.j, oc.rows, 1, 0.3, None, target=target)
    assert (CO_KB1, 'Kβ') in state(None)['markers']
    got = state('Er L')
    assert (ER_LB1, 'Lβ1') in got['markers'] and (CO_KB1, 'Kβ') not in got['markers']
    assert 'partner_note' not in got                                 # Er Lα is 18 eV from the line fitted
    far = state('Cu K')
    assert far['partner_note'].startswith('Target Cu K: its Kα')


def test_target_on_the_guessed_family_gives_the_guessed_numbers():
    """Where the guess is right, Target changes no number: the sum's areas and errors, the noise used, the gate and
    the escape scale's edge, to the bit."""
    data = _series(12)
    a = fluorescence.fit_line_series(data, FO, beam_kev=10.0)
    b = fluorescence.fit_line_series(data, FO, beam_kev=10.0, target='Co K')
    assert [f.peaks[a['j']].area for f in a['each']] == [f.peaks[b['j']].area for f in b['each']]
    assert [f.peaks[a['j']].area_err for f in a['each']] == [f.peaks[b['j']].area_err for f in b['each']]
    assert a['noise']['kev'] == b['noise']['kev'] and a['noise']['source'] == b['noise']['source']
    g = F.line_model('tail', 'model', BEAMS, CO_KA1, WINDOW)
    t = F.line_model('tail', 'model', BEAMS, CO_KA1, WINDOW, target='Co K')
    assert g[:2] == t[:2] and np.array_equal(g[2], t[2]) and g[3:] == t[3:]
    pars = _pars(BEAMS)
    e1 = fitlines.scan_escape(data, pars, FO, 'strip')
    e2 = fitlines.scan_escape(data, pars, FO, 'strip', target='Co K')
    assert e1['edge'] == e2['edge'] and repr(e1) == repr(e2)      # to the bit, a NaN chi2 or error alike


def test_a_scan_that_does_not_cross_target_s_edge_is_said_and_fitted():
    above = np.full(4, 10.0)
    model = F.line_model('tail', 'model', above, CO_KA1, WINDOW, target='Er L')
    assert model[1] == 'none' and len(model[5]) == 1
    assert 'Target Er L: the scan does not cross its L3 edge' in model[5][0] and 'rung 3' in model[5][0]
    p = _pinned('gauss', 'Cu K')                                     # its Kα outside the window
    data, pars = _series(), _pars(above)
    plan = fitlines.plan(data, pars, FO, beam=(10.0, 'test'), preset=p, line_opts=fitlines.line_options({}))
    said = [t for t, level in plan.notices if t.startswith('Fit lines: Target Cu K')]
    assert any('outside the window' in t for t in said) and any('does not cross its K edge' in t for t in said)
    both = fitlines.run(plan)
    assert all(np.isfinite(f.peaks[both['j']].area) for f in both['each'])     # not refused


# ---- main man's rule 1: a combination, on the sum and an element ---------------------------------------------------

def test_target_combines_with_the_tail_the_held_scatter_and_the_edge_lines_on_the_sum_and_an_element(monkeypatch):
    p = _pinned('tail-scatter', 'Er L', ('family.mode', 'edge'))
    data, pars = _series(12), _pars(BEAMS)
    plan = fitlines.plan(data, pars, FO, beam=(10.0, 'test'), preset=p, line_opts=fitlines.line_options({}))
    assert plan.fit['target'] == plan.fit['family'] == 'Er L'
    both = fitlines.run(plan)                                        # the sum
    assert both['j'] is not None
    assert all(np.isfinite(f.peaks[both['j']].area) and f.peaks[both['j']].area_err > 0 for f in both['each'])
    seen = []

    def spy(lists, total, eo, progress=None):
        seen.append(eo)
        raise RuntimeError('stop here')
    monkeypatch.setattr(F.elements, 'fit_elements', spy)
    out = F.fit_elements({1: data, 2: data}, data, dict(options=FO, beams=BEAMS, preset=p), sum_result=both)
    assert out.failed and 'stop here' in out.failed
    eo = seen[0]                                                     # an element: the tail and Target's held scatter
    assert (eo.shape, eo.scatter, eo.edge_kev) == ('tail', 'model', ER_EDGE)
    assert eo.scatter_lines[0][0] == ER_EDGE and np.array_equal(eo.beam_kev, BEAMS)


def test_the_model_line_says_asked_and_fitted_alike():
    assert T.describe('Nd L') == T.describe('Nd L', 'Nd L') == 'Target Nd L (asked)'
    assert T.describe('Nd L', 'Sm L') == 'Target Nd L (asked) · fitted with family Sm L'
    assert T.describe(None, 'Co K') == 'Target from file · fitted with family guessed: Co K'
    assert T.describe(None) == 'Target from file · no family guessed'
