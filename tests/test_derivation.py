"""How a result was made (#960; the owner, 2027-01-01: "Lay the groundwork for flowcharts and auto-generated latex and
other provenance metadata that fully explain the mathematical operations performed on the data"): a result's
derivation, built from its provenance and the chains (lss_core.derivation).

The check that the mathematics written down is the code's: on real frames (the public NX file), the value a reduction
gave times the normalisation number the derivation writes, n = M / (A(n) g), is the frame's counts as read from its
file, under every divisor and with the absorbers or the gain off (the invariant table of docs/physics_notes.md)."""
import dataclasses
import json
import os
import shutil
import subprocess

import numpy as np
import pytest

from lss_core import chains, derivation as D, images, prereduce
from lss_core.prereduce import Factors, PreReduction as P, Provenance

SPEC = 'sample_data/NX_school/2026sep/20260923'
needs_nx = pytest.mark.skipif(not os.path.exists(SPEC), reason='NX_school data not present')


def _prov(kind, pre=P(), reduction='', rows=None, **kw):
    rows = rows if rows is not None else (Factors.of(6, 0, 4.3e5, 1.0, absorber=2, absorber_factor=3.5),
                                          Factors.of(6, 1, 4.4e5, 1.0, absorber=2, absorber_factor=3.5))
    return Provenance(pre, kind, tuple(rows), reduction, prereduce.divided_by(pre, kind), **kw)


def _op(d, step):
    return next(o for o in d.operations if o.step == step)


# ---------------------------------------------------------------- every step says its mathematics
def test_every_step_of_every_chain_and_of_the_experiments_done_has_its_mathematics_and_nothing_else_does():
    """#960 item 5: the experiments' own steps get theirs one experiment at a time (``DONE``); the others' are to
    come (until 2027-01-01 only the chains' steps had any)."""
    want = {(k, s.name) for k, steps in chains.CHAINS.items() for s in steps}
    want |= {(e, s.name) for e in D.DONE for s in chains.EXPERIMENTS[e].steps}
    want |= {(e, s) for e, steps in D.PARTLY.items() for s in steps}    # an experiment being written, step by step
    assert set(D.MATH) == want
    assert set(D.DONE) <= set(chains.EXPERIMENTS) and not set(D.DONE) & set(D.PARTLY)
    assert all(set(steps) < {s.name for s in chains.EXPERIMENTS[e].steps} for e, steps in D.PARTLY.items())


def test_the_recipe_s_defaults_are_the_methods():
    """The positional arguments and keyword defaults the formulas read when a recorded call leaves them out are
    Experiment's own (a default changed in the code must be changed here too), and those of Fluorescence's Fit lines
    and merge."""
    import inspect
    from lss_core.experiment import Experiment
    for method, names in D.POSITIONAL.items():
        sig = inspect.signature(getattr(Experiment, method)).parameters
        assert tuple(list(sig)[1:len(names) + 1]) == names, method
        own = getattr(Experiment, {'gisaxs_cut': 'gisaxs', 'gisaxs_track': 'gisaxs'}.get(method, method))
        params = dict(inspect.signature(own).parameters, **sig)
        if method == 'exafs':                  # Experiment.exafs hands its keywords to lss_core.exafs.exafs
            from lss_core import exafs
            params = dict(inspect.signature(exafs.exafs).parameters, **params)
        if method == 'dynamics':               # and Experiment.dynamics its to lss_core.dynamics.run (#960 item 5)
            from lss_core import dynamics
            params = dict(inspect.signature(dynamics.run).parameters, **params)
        for key, value in D.DEFAULTS.get(method, {}).items():
            assert params[key].default == value, (method, key)
    from lss_core.experiment import FluorescenceResult        # Fluorescence's Fit lines and merge (#960 item 5)
    for fn, defaults in ((FluorescenceResult.fit_lines, D.FIT_LINES_DEFAULTS), (FluorescenceResult.merge,
                                                                                D.MERGE_DEFAULTS)):
        params = inspect.signature(fn).parameters
        for key, value in defaults.items():
            assert params[key].default == value, (fn.__name__, key)


def test_every_reduction_named_goes_to_an_experiment_of_the_chains():
    assert set(D.EXPERIMENT_OF.values()) <= set(chains.EXPERIMENTS)
    for name in ('Experiment.cut', 'Experiment.gioxs', 'Experiment.gioxs_frame', 'Experiment.gisaxs_frame',
                 'Experiment.reflectivity', 'Experiment.gid', 'Experiment.fluorescence', 'Experiment.exafs',
                 'Experiment.curve', 'Experiment.burn', 'Experiment.dynamics'):
        assert name in D.EXPERIMENT_OF, name


@pytest.mark.parametrize('kind', prereduce.KINDS)
def test_each_default_step_gives_an_equation_or_says_why_not(kind):
    d = D.derive(_prov(kind))
    assert [o.step for o in d.operations] == [s.name for s in chains.CHAINS[kind]]
    for o in d.operations:
        assert o.math.value, o.step
        assert o.math.applied or o.math.why, o.step


def test_a_chain_stops_where_its_experiment_leaves_it_and_the_experiments_steps_follow():
    d = D.derive(_prov('pilatus', reduction='Experiment.reflectivity'))
    names = [(o.kind, o.step) for o in d.operations]
    pil = [s for k, s in names if k == 'pilatus']
    assert pil[-1] == 'Monitor error model' and 'Gain' not in pil and 'Normalise the frame' not in pil
    assert [s for k, s in names if k == 'Reflectivity'] == [s.name for s in chains.EXPERIMENTS['Reflectivity'].steps]
    g = D.derive(_prov('pilatus', reduction='Experiment.gid'))
    assert [o.step for o in g.operations if o.kind == 'pilatus'][-1] == 'Gain'
    own = [o for o in d.operations if o.kind == 'Reflectivity']
    assert all(o.math.value and o.math.why for o in own)                # written since #960 item 5
    gid = [o for o in g.operations if o.kind == 'GID']            # GID's steps written since #960 item 5, one by one
    assert gid and all(bool(o.math.value) == (('GID', o.step) in D.MATH) for o in gid)
    assert all(o.math.why == D.TO_COME for o in gid if ('GID', o.step) not in D.MATH)
    # Fluorescence's, EXAFS's and Alignment's own steps are written too since #960 item 5
    flu = [o for o in D.derive(_prov('vortex', reduction='Experiment.fluorescence')).operations if o.kind != 'vortex']
    assert flu and all(o.math.value for o in flu)
    curve = [o for o in D.derive(_prov('columns', reduction='Experiment.curve')).operations if o.kind != 'columns']
    assert curve and all(o.math.value and o.math.why for o in curve)


# ---------------------------------------------------------------- the settings choose the mathematics
def test_the_divisor_the_gain_and_the_monitor_error_follow_the_norm_badge():
    t = D.derive(_prov('pilatus', P(by='time')))
    assert 't_k' in _op(t, 'Divisor').math.value and not _op(t, 'Gain').math.applied
    assert _op(t, 'Monitor error model').math.value == 'u_M = 0' and not _op(t, 'Monitor term').math.applied
    n = D.derive(_prov('pilatus', P(by='none')))
    assert _op(n, 'Divisor').math.value == 'M_{k} = 1'
    m = D.derive(_prov('pilatus', P()))
    assert 'S_{\\mathrm{ref}}' in _op(m, 'Gain').math.value and _op(m, 'Gain').math.applied
    off = D.derive(_prov('pilatus', P(gain=False)))
    assert not _op(off, 'Gain').math.applied and 'off' in _op(off, 'Gain').math.why
    ph = D.derive(_prov('pilatus', P(by='photons', photons_dark=False)))
    assert '\\phi' in _op(ph, 'Gain').math.value and 'dark rate kept' in _op(ph, 'Gain').math.why


def test_monp_s_gain_is_said_only_where_the_rows_show_one():
    rows = (Factors.of(6, 0, 4.3e5, 1.0, absorber=0, absorber_factor=1.0),)
    assert not _op(D.derive(_prov('pilatus', P(by='Monp'), rows=rows)), 'Gain').math.applied
    rows = (Factors.of(6, 0, 4.3e5, 1.25, absorber=0, absorber_factor=1.0),)
    assert _op(D.derive(_prov('pilatus', P(by='Monp'), rows=rows)), 'Gain').math.applied


def test_the_absorbers_badge_and_the_pilatus_tab_choose_their_steps():
    kept = D.derive(_prov('pilatus', P(absorbers=False)))
    assert not _op(kept, 'Absorber factor').math.applied and 'kept in' in _op(kept, 'Absorber factor').math.why
    out = D.derive(_prov('pilatus', P()))
    assert 'T(n_{k}, E)' in _op(out, 'Absorber factor').math.value
    assert dict(_op(out, 'Absorber factor').values)['A(n)'] == 'n=2: 3.5'
    assert not _op(out, 'Bad-pixel pass').math.applied
    two = D.derive(_prov('pilatus', P(bad_pixel_iterations=2, bad_pixel_factor=5)))
    assert _op(two, 'Bad-pixel pass').math.applied and 'i = 2' in _op(two, 'Bad-pixel pass').math.value
    stored = D.derive(_prov('pilatus', P(), flat_field_reading='stored'))
    assert _op(stored, 'Read the frame').math.value == 'N_{ij} = N^{\\mathrm{st}}_{ij}'
    assert "old GUI's preference" in _op(stored, 'Read the frame').math.why
    assert not _op(stored, 'Pixel quality').math.applied


def test_the_error_model_chooses_the_normalisation_s_errors():
    legacy = D.derive(_prov('pilatus', errors='legacy'))
    assert 'M_k^3' in _op(legacy, 'Normalise the frame').math.error and not _op(legacy, 'Monitor term').math.applied
    budget = D.derive(_prov('pilatus', errors='budget'))
    assert _op(budget, 'Normalise the frame').math.error == '\\sigma_R = \\frac{\\sigma_{\\sum N}}{n_k}'


def test_the_vortex_tab_chooses_its_steps():
    rows = (Factors.of(4, 0, 1.0e5, 1.0, absorber=0, absorber_factor=1.0, real_live=1.1),)
    d = D.derive(_prov('vortex', reduction='Experiment.fluorescence', rows=rows))
    assert 'one count' in _op(d, 'Window sum').math.error and _op(d, 'Slow points out').math.applied
    assert dict(_op(d, 'Real/live').values)['ρ'] == '1.1'
    off = D.derive(_prov('vortex', P(empty_window_one_count=False, slow_points_out=False), 'Experiment.fluorescence',
                         rows=rows))
    assert 'one count' not in _op(off, 'Window sum').math.error and not _op(off, 'Slow points out').math.applied


def test_a_record_of_parts_gives_a_derivation_of_parts():
    rows = (Factors.of(4, 0, 1.0e5, 1.0, absorber=0, absorber_factor=1.0, real_live=1.1),)
    whole = Provenance.combined([_prov('pilatus', reduction='Experiment.dynamics'),
                                 _prov('vortex', reduction='Experiment.dynamics', rows=rows)], 'Experiment.dynamics')
    d = D.derive(whole)
    assert [p.kind for p in d.parts] == ['pilatus', 'vortex'] and d.rows == 3


def test_a_background_part_goes_through_the_whole_chain_and_no_further():
    """#961 row 4: B is made by the whole chain (Experiment._background_image) whatever the experiment, so a GID map's
    background part has every Pilatus step and none of GID's own; the frames' part leaves at GID's Gain as before.
    GID's own steps act on both parts' results: since #960 item 5 they are written once, after the parts (before,
    the frames' part and the whole each had them)."""
    whole = D.derive(prereduce.with_background(
        _prov('pilatus', reduction='Experiment.gid'),
        _prov('pilatus', reduction='background', background_factor=1.0)))
    frames, back = whole.parts
    assert [o.step for o in back.operations] == [s.name for s in chains.CHAINS['pilatus']]
    assert 'Normalise the frame' not in [o.step for o in frames.operations if o.kind == 'pilatus']
    assert not any(o.kind == 'GID' for o in frames.operations) and not any(o.kind == 'GID' for o in back.operations)
    assert [o.step for o in whole.operations] == [s.name for s in chains.EXPERIMENTS['GID'].steps]


# ---------------------------------------------------------------- the mathematics is the code's
@needs_nx
@pytest.mark.parametrize('pre', [P(), P(by='Monp'), P(by='time'), P(by='none'), P(absorbers=False), P(gain=False),
                                 P(by='photons'), P(by='photons', photons_dark=False)], ids=repr)
def test_a_value_times_the_derivation_s_n_is_the_frame_s_counts(pre):
    """GISAXS's frame of one point of NX scan 6 (absorbers at 41 units: A(n) = 6.3e6): R n = N, pixel by pixel."""
    from TwoDDetector import TwoDDetector
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    f = exp.frames([6])[0]
    fr = exp.gisaxs_frame([6], points={6: [f.index]}, pre=pre)
    prov = fr.provenance
    d = prov.derivation()
    norm = _op(d, 'Normalise the frame')
    assert norm.math.applied and norm.math.value.startswith('n_k = \\frac{M_k}{A(n_k)\\,g_s}')
    row = prov.rows[0]
    gain = row.gain * (row.photons if row.photons is not None else 1.0)
    n = row.divisor / (row.absorber_factor * gain)                    # the derivation's n = M / (A(n) g)
    assert n == pytest.approx(row.n, rel=1e-15)
    assert prov.flat_field_reading == prereduce.flat_field_reading(pre) and prov.errors == 'budget'
    det = TwoDDetector('Pilatus')
    det.exact_flat_field = prov.flat_field_reading == 'exact'
    det.openFile(f.path, bad_pix=0, bad_fac=1)
    counts = np.asarray(det.imageData, float)
    ok = np.isfinite(fr.data) & np.isfinite(counts)
    assert ok.sum() > 1000
    assert np.allclose(np.asarray(fr.data, float)[ok] * n, counts[ok], rtol=1e-12, atol=0)


@needs_nx
def test_a_default_flat_field_s_reading_is_recorded_as_it_resolved(monkeypatch):
    """A flat field of None follows the old GUI's global (the black-box audit, #961): the record says which."""
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)
    stored = exp.cut([6], 'Pix V', (90, 100), pre=P()).provenance
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', True)
    exact = exp.cut([6], 'Pix V', (90, 100), pre=P()).provenance
    assert (stored.flat_field_reading, exact.flat_field_reading) == ('stored', 'exact')
    assert stored.to_dict()['flat_field_reading'] == 'stored' and stored.to_dict() != exact.to_dict()
    assert _op(stored.derivation(), 'Read the frame').math.value != _op(exact.derivation(), 'Read the frame').math.value


@needs_nx
def test_the_pilatus_reductions_record_their_reading_and_their_error_model():
    """The cut, GIXOS's frame and profiles, GISAXS's frame and Reflectivity (since #961) name both."""
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    for prov in (exp.cut([6], 'Pix V', (90, 100)).provenance, exp.gioxs_frame([6]).provenance,
                 exp.gioxs([6]).provenance, exp.gisaxs_frame([6], points={6: [0]}).provenance,
                 exp.reflectivity([6, 7]).provenance):
        assert prov.flat_field_reading in ('exact', 'stored') and prov.errors in ('budget', 'legacy'), prov.reduction
    legacy = exp.gioxs_frame([6], errors='legacy').provenance
    assert legacy.errors == 'legacy'


# ---------------------------------------------------------------- the renderings
def _full():
    return D.derive(_prov('pilatus', P(bad_pixel_iterations=1, by='Monp'), 'Experiment.cut', errors='budget',
                          flat_field_reading='exact', notes=('a note with 50 % and a_b',)))


def test_json_round_trips():
    d = _full()
    assert D.Derivation.from_dict(json.loads(json.dumps(d.to_dict()))) == d
    for record in _own_records():                     # the experiments' formulas, their values and sources too
        d = D.derive(record)
        assert D.Derivation.from_dict(json.loads(json.dumps(d.to_dict()))) == d
    old = _full().to_dict()                           # a derivation of version 1: no step has 'refs'
    for o in old['operations']:
        o['math'].pop('refs')
    assert all(o.math.refs == () for o in D.Derivation.from_dict(old).operations)


def test_latex_is_balanced_and_escapes_its_text():
    t = _full().to_latex(standalone=True)
    assert t.startswith('\\documentclass') and t.rstrip().endswith('\\end{document}')
    assert t.count('\\begin{align*}') == t.count('\\end{align*}') > 5
    assert t.count('\\begin{enumerate}') == t.count('\\end{enumerate}') == 1
    assert "\\'" not in t                              # an escaped quote in a raw string would set an accent
    assert '50 \\% and a\\_b' in t and D.tex('#$&') == '\\#\\$\\&'
    for record in _own_records():                     # the experiments' own formulas (#960 item 5) too
        t = D.derive(record).to_latex(standalone=True)
        assert "\\'" not in t and t.count('\\begin{align*}') == t.count('\\end{align*}')
    assert D.tex('C − 1, σ √n') == 'C $-$ 1, $\\sigma$ $\\surd$n' and D.tex('Ω') == '$\\Omega$'
    assert D.tex('S4–detector, level ℓ, ∂2θ') == r'S4--detector, level $\ell$, $\partial$2$\theta$'


def test_the_flow_charts_have_a_node_per_step_and_dash_the_steps_that_did_not_apply():
    d = _full()
    m = d.mermaid()
    assert m.startswith('flowchart TD')
    for k, o in enumerate(d.operations):
        assert ('d_%d["' % k) in m
        assert (('class d_%d skipped' % k) in m) == (not o.math.applied)
    g = d.dot()
    assert g.startswith('digraph derivation {') and g.rstrip().endswith('}')
    assert g.count(' -> ') == len(d.operations) + 1
    assert g.count('style=dashed, fontcolor') == sum(not o.math.applied for o in d.operations)


def _compiles(tmp_path, d, name='derivation'):
    src = tmp_path / ('%s.tex' % name)
    src.write_text(d.to_latex(standalone=True), encoding='utf-8')
    r = subprocess.run(['pdflatex', '-interaction=nonstopmode', '-halt-on-error', src.name], cwd=str(tmp_path),
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-2000:]
    assert (tmp_path / ('%s.pdf' % name)).stat().st_size > 1000


def test_the_latex_sets_dashes_menu_paths_and_quotes():
    """An en dash, the menu paths' '›' and curly quotes printed as '?' in every LaTeX derivation ('scans 1–2',
    'levels 0–3', 'File › Export…'): they are set as LaTeX sets them now, and no character the derivation's own
    words, the chains' or the provenance's use prints as '?'."""
    import io
    import unicodedata
    assert D.tex('scans 1–2, levels 0—3') == 'scans 1--2, levels 0---3'
    assert D.tex('File › Export… ‹') == r'File \guilsinglright{} Export\ldots{} \guilsinglleft{}'
    assert D.tex('‘a’ “b”') == "`a' ``b''"
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    unset = set()
    for f in ('lss_core/derivation.py', 'lss_core/chains.py', 'lss_core/prereduce.py', 'lss_core/errors.py',
              'lss_core/monitordoubt.py', 'expgui/madewith.py'):
        with io.open(os.path.join(here, f), encoding='utf-8') as fh:
            unset |= {c for c in fh.read() if ord(c) > 0x7F and D.tex(c) == '?'}
    assert sorted('U+%04X %s' % (ord(c), unicodedata.name(c, '')) for c in unset) == []


@pytest.mark.skipif(shutil.which('pdflatex') is None, reason='no pdflatex here')
def test_the_latex_compiles_dashes_menu_paths_and_quotes(tmp_path):
    """The characters above compile as the preamble sets them (T1, Latin Modern)."""
    prov = _prov('pilatus', P())
    prov = dataclasses.replace(prov, notes=('scans 1–2 of File › Export…, ‘quoted’ and “quoted”, a — b',))
    _compiles(tmp_path, D.derive(prov), 'dashes')


@pytest.mark.skipif(shutil.which('pdflatex') is None, reason='no pdflatex here')
def test_the_latex_compiles(tmp_path):
    """Every chain's words and formulas, in a record of parts of all three kinds of data; and each experiment's own
    formulas written so far (#960 item 5), under the settings that choose each of their forms."""
    rows = (Factors.of(4, 0, 1.0e5, 1.0, absorber=0, absorber_factor=1.0, real_live=1.1),)
    whole = Provenance.combined([_prov('pilatus', P(bad_pixel_iterations=1), errors='budget',
                                       flat_field_reading='exact'),
                                 _prov('vortex', rows=rows), _prov('columns', P(by='time'), rows=rows)],
                                'Experiment.dynamics')
    _compiles(tmp_path, D.derive(whole))
    for k, record in enumerate(_own_records()):
        _compiles(tmp_path, D.derive(record), 'own%d' % k)


def _own_records():
    """Records of each experiment written (#960 item 5) under the settings that choose each form of its formulas."""
    fits = "\nfits = cut.fit(FitOptions(shape='pseudo-voigt'))"
    rule = dict(taken=True, applied=True, settings=dict(level=3, drift_cut=None), left_out=None, notes=[])
    exafs = [_ex_record(), _ex_record(scans=(1,), errors='legacy'), _ex_record(pre=P(by='photons', absorbers=False)),
             _ex_record(EX_RECIPE.replace('fitted=False', 'fitted=True'), pre=P(by='Monp')),
             _ex_record(EX_RECIPE[:-1] + ", absorbers='scan', monitor_doubt={'level': 2}, drift_cut=0.2)"),
             _ex_record(pre=P(by='time', slow_points_out=False, empty_window_one_count=False), monitor_rule=rule),
             _ex_record(reduction='Experiment.exafs, fitted', pre=P(absfac=1.42)), _ex_record(recipe=False)]
    fluo = [_fl_record(), _fl_record(", monitor_doubt={'level': 3}, elements=True", ", strip_escapes='auto', "
                                     "poisson=False, error_scale=1.3, pileup=True", "\nflu.merge(x='energy')"),
            _fl_record(monitor_rule=dict(taken=True, applied=True, settings=dict(level=2), notes=[],
                                         left_out=[dict(scan=1, point=3, why='beam')])),
            _fl_record(text="flu = exp.fluorescence([1], window=(4.5, 5.5), errors=None)"), _fl_record(recipe=False)]
    return exafs + fluo + [_rf_record(), _rf_record(foil_prior=False, step_error='sandwich', output='points', errors='legacy'),
            _rf_record(text="ref = exp.reflectivity([6, 7], method='legacy', norm_factor=2.0)"),
            _rf_record(pre=P(absorbers=False), rrf=False), _rf_record(recipe=False),
            _gs_record('Experiment.gisaxs_frame'), _gs_record(call='gisaxs_cut'), _gs_record(call=None),
            _gs_record('Experiment.gisaxs_track', call='gisaxs_track', errors='legacy', ignore_negative=True),
            _gx_record(), _gx_record(background=False, band=None, errors='legacy'),
            _gx_record('Experiment.gioxs_frame', background=False),
            _gx_record('Experiment.diffuse_track', factor=0.7, ignore_negative=True), _gx_record(recipe=False),
            _cut_record(summed=True, fit=fits), _cut_record(summed=False, ignore_negative=True),
            _cut_record(summed=True, errors='legacy'), _cut_record(recipe=False),
            _cut_record(background=False, direction='Q V', rng=(-0.01, 0.01), axes='beta-alpha'),
            _cut_record(background=False, direction='Pix H', rng=(50, 56), axes='Qxy'),
            _cut_record(background=False, direction='Q H', rng=(0.02, 0.03), axes='Qxy'),
            _cut_record(background=False, direction='Q H', rng=(0.02, 0.03)),
            _gd_record(), _gd_record(**gidmod_before_483()), _gd_record(background=True, pre=P()),
            _gd_record(pinhole_distance_mm=265.9, response='physical', join_estimator='ivw', join_method='joint'),
            _gd_record(pre=P(by='photons'), response='physical+fit', apply_joins=False, angles='per_axis',
                       beam_levels='each'),
            _gd_record(pinhole=False), _gd_record(recipe=False),
            _al_record(), _al_record(fit=False), _al_record(recipe=False),
            _db_record(), _db_record(recipe="burn = exp.burn(14, estimator='moments', trend_errors='given')"),
            _db_record(recipe="burn = exp.burn(14, estimator='fit')"), _db_record(gain=False), _db_record(recipe=None),
            _db_record('Experiment.burn_fluorescence', "res = exp.burn_fluorescence([1], window=(6.0, 6.8))"),
            _db_record('Experiment.dynamics', "run = exp.dynamics([1, 2, 3], dose='monitor')"),
            dataclasses.replace(_gd_record(), results=dict(distance_mm=271.44, distance_error_mm=0.42,   # #969 item 24
                                                           distance_source='calibrated')),
            dataclasses.replace(_gd_record(recipe=False, background=True), results=dict(
                distance_mm=276.0, distance_error_mm=None, distance_source='header'))]


def test_the_sidecar_carries_the_derivation_and_the_command_line_renders_it(tmp_path, capsys):
    prov = _prov('pilatus', P(by='time'), 'Experiment.cut', errors='budget', flat_field_reading='exact')
    path = prov.save(str(tmp_path / 'run'))
    saved = json.load(open(path, encoding='utf-8'))
    assert saved['version'] == 4 and saved['flat_field_reading'] == 'exact' and saved['errors'] == 'budget'   # 4: #969
    assert D.Derivation.from_dict(saved['derivation']) == prov.derivation()
    tex, mmd, dot = (str(tmp_path / n) for n in ('d.tex', 'd.mmd', 'd.dot'))
    assert D.main([path, '--latex', tex, '--mermaid', mmd, '--dot', dot]) == 0
    assert open(tex).read().startswith('\\documentclass') and open(mmd).read().startswith('flowchart TD')
    assert open(dot).read().startswith('digraph')
    assert D.main([path]) == 0 and 'How Experiment.cut was made' in capsys.readouterr().out


# ---------------------------------------------------------------- the experiments' own formulas (#960 item 5)
def _with_recipe(prov, *recipes):
    """``prov`` with the recipe File › Export… records (``expgui.madewith.recipe_record``)."""
    import dataclasses
    from expgui import madewith
    return dataclasses.replace(prov, recipe=madewith.recipe_record(list(recipes), SPEC))


def _cut_record(summed=True, background=True, factor=0.7, recipe=True, direction='Pix V', rng=(40, 52), **kw):
    from lss_core import cuts
    fit = kw.pop('fit', '')
    prov = _prov('pilatus', reduction='Experiment.cut', errors=kw.pop('errors', 'budget'), flat_field_reading='exact')
    if background:
        prov = prereduce.with_background(prov, _prov('pilatus', reduction='background', background_factor=factor))
    if not recipe:
        return prov
    text = cuts.script(SPEC, [6], direction, rng, summed=summed, background={6: [1, 2]} if background else None,
                       background_factor=factor, **kw)
    return _with_recipe(prov, text + fit)


def _own_ops(d, experiment):
    return {o.step: o for o in d.operations if o.kind == experiment}


def test_a_line_cut_s_formulas_follow_its_record():
    """What the recipe and the background part record chooses each step's formula: the factor, summed or not, ignore
    negative, the direction and range, a peak fit; without a recipe the formulas stay general and say so."""
    fits = "\nfits = cut.fit(FitOptions(shape='lorentzian', background='quadratic'))"
    summed = _own_ops(D.derive(_cut_record(summed=True, fit=fits)), 'Line cuts')
    b, s, c, p = (summed[k] for k in ('Background subtracted', 'Sum All', 'Cut', 'Peak fits'))
    assert b.math.applied and 'f = 0.7' in b.math.value and '\\sum_k n_k^2' in b.math.error
    assert dict(b.values)['f'] == '0.7' and dict(b.values)['K_B'] == '2'
    assert s.math.applied and s.math.value == 'R_{\\Sigma,ij} = \\frac{\\sum_k N_{k,ij}}{\\sum_k n_k}'
    assert 'j_1 = 40,\\ j_2 = 52' in c.math.value and 'x_i = i' in c.math.value and 'a_{q,ij}' in c.math.error
    assert p.math.applied and '4\\,(x-c)^2' in p.math.value and 'quadratic' in dict(p.math.symbols)['b_k']
    assert 'not scaled' in p.math.why and p.math.refs == (D.BEVINGTON,)
    one = _own_ops(D.derive(_cut_record(summed=False)), 'Line cuts')
    assert not one['Sum All'].math.applied and not one['Peak fits'].math.applied
    assert one['Background subtracted'].math.value.count("R'_{k,ij} = \\frac{N_{k,ij}}{n_k} - f\\,B_{ij}") == 1
    clipped = _own_ops(D.derive(_cut_record(summed=True, ignore_negative=True)), 'Line cuts')
    assert '\\max(R' in clipped['Background subtracted'].math.value
    assert 'weighted by their n' in clipped['Sum All'].math.why
    legacy = _own_ops(D.derive(_cut_record(summed=False, errors='legacy')), 'Line cuts')
    assert 'M_l^3' in legacy['Background subtracted'].math.error and 'a_{q' not in legacy['Cut'].math.error
    none = _own_ops(D.derive(_cut_record(background=False)), 'Line cuts')
    nothing = none['Background subtracted'].math
    assert not nothing.applied and 'no background part' in nothing.why
    bare = _own_ops(D.derive(_cut_record(recipe=False)), 'Line cuts')
    assert all(o.math.applied and o.math.value for o in bare.values())
    assert all(D.NOT_RECORDED in bare[k].math.why for k in ('Sum All', 'Cut', 'Peak fits'))
    assert 'or, frames summed' in bare['Background subtracted'].math.value


def _frame_counts(exp, scan):
    """{point: (counts, σ)} of the frames of ``scan`` as the reductions read them (the flat field as the record
    resolved it, no bad-pixel pass): the formulas' N and σ."""
    from TwoDDetector import TwoDDetector
    reading = prereduce.flat_field_reading(P())
    out = {}
    for f in exp.frames([scan]):
        det = TwoDDetector('Pilatus')
        det.exact_flat_field = reading == 'exact'
        det.openFile(f.path, bad_pix=0, bad_fac=1)
        out[f.index] = (np.array(det.imageData, float), np.array(det.errorData, float))
    return out


def _u_m(monitor):
    """u_M, the monitor's relative error in the default error model (the chain's Monitor error model)."""
    from lss_core import errors
    return float(errors.DEFAULT.monitor.relative(monitor))


def _same(got, want, scale, rtol=1e-12):
    """|got − want| ≤ rtol × scale wherever both are finite (the scale: the sum of the magnitudes that go into want,
    so that a difference of two large terms is judged by them); at least 100 points compared."""
    got, want, scale = (np.asarray(a, float) for a in (got, want, scale))
    ok = np.isfinite(got) & np.isfinite(want)
    assert ok.sum() >= 100
    assert np.all(np.abs(got[ok] - want[ok]) <= rtol * scale[ok]), np.max(np.abs(got[ok] - want[ok]) / scale[ok])


@needs_nx
@pytest.mark.parametrize('summed', [False, True], ids=['per frame', 'summed'])
def test_a_line_cut_s_numbers_are_its_formulas(summed):
    """A line cut of NX scan 6 ('Pix V', columns 40 to 52, where the specular spot is) with two of its frames taken
    off as the background at f = 0.7: each point times n is the counts in its band less f n times B's, B the
    background frames' counts over their n, averaged (per frame: I_k n_k = Σ N_k − f n_k Σ B; summed:
    I Σn = Σ_k Σ N_k − f Σn Σ B), and its σ is the Background subtracted, Sum All and Cut steps' error formulas
    (counting parts, each frame's monitor amplitude summed over the band, B's at f). To 1e-12 of the terms' size."""
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    lo, hi, fac = 40, 52, 0.7
    res = exp.cut([6], 'Pix V', (lo, hi), points={6: [0, 3, 5]}, summed=summed, background={6: [1, 2]},
                  background_factor=fac, pre=P())
    frames, back = res.provenance.parts
    assert back.reduction == 'background' and back.background_factor == fac
    counts = _frame_counts(exp, 6)
    band = np.s_[:, lo:hi + 1]
    K = len(back.rows)
    B = sum(counts[r.point][0] / r.n for r in back.rows) / K
    var_B = sum(counts[r.point][1] ** 2 / r.n ** 2 for r in back.rows) / K ** 2
    amp_B = sum((fac * _u_m(r.divisor) * counts[r.point][0][band].sum(axis=1) / (K * r.n)) ** 2 for r in back.rows)
    sB, aB = B[band].sum(axis=1), np.abs(B[band]).sum(axis=1)
    if summed:
        n = np.array([r.n for r in frames.rows])
        N = [counts[r.point][0][band] for r in frames.rows]
        I, sigma = res.cuts[0][:, 1], res.cuts[0][:, 2]
        _same(I * n.sum(), sum(x.sum(axis=1) for x in N) - fac * n.sum() * sB,
              sum(np.abs(x).sum(axis=1) for x in N) + fac * n.sum() * aB)
        var = (sum((counts[r.point][1][band] ** 2).sum(axis=1) for r in frames.rows) / n.sum() ** 2
               + fac ** 2 * (n ** 2).sum() / n.sum() ** 2 * var_B[band].sum(axis=1)
               + sum((_u_m(r.divisor) * x.sum(axis=1) / n.sum()) ** 2 for r, x in zip(frames.rows, N)) + amp_B)
        _same(sigma, np.sqrt(var), np.sqrt(var))
        return
    for cut, r in zip(res.cuts, frames.rows):
        N, s = counts[r.point][0][band], counts[r.point][1][band]
        _same(cut[:, 1] * r.n, N.sum(axis=1) - fac * r.n * sB, np.abs(N).sum(axis=1) + fac * r.n * aB)
        var = ((s ** 2).sum(axis=1) / r.n ** 2 + (_u_m(r.divisor) * N.sum(axis=1) / r.n) ** 2
               + fac ** 2 * var_B[band].sum(axis=1) + amp_B)
        _same(cut[:, 2], np.sqrt(var), np.sqrt(var))


@needs_nx
def test_a_peak_fit_s_errors_are_its_covariance_not_scaled():
    """The Peak fits step: a Gaussian on a linear background fitted to NX scan 6's specular spot (a cut through one
    frame, whose spot is sharper than a Gaussian: χ²/ν in the thousands). At the fitted θ the reported χ²/ν is
    Σ ((I − F)/s)² / ν, and each error is √ of the diagonal of (Jᵀ S⁻² J)⁻¹ from the model's own derivatives, to
    1e-12: the covariance's own, not scaled by √(χ²/ν) (which would make them about 57 times larger here)."""
    from lss_core.experiment import Experiment
    from lss_core.fitcore import peaks
    exp = Experiment(SPEC)
    res = exp.cut([6], 'Pix V', (41, 51), points={6: [0]}, pre=P())
    fit = res.fit(peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1))[0][0]
    x, y, s = res.cuts[0].T
    s = peaks.noise_sigma(y, s)                              # the fit's s_i
    use = (x >= fit.window[0]) & (x <= fit.window[1]) & np.isfinite(y) & np.isfinite(s)
    x, y, s = x[use], y[use], s[use]
    assert len(x) == fit.points
    pk = fit.peaks[0]
    h, c, w = pk.height, pk.centre, pk.fwhm
    u = (x - fit.x0) / fit.xs
    prof = np.exp(-4 * np.log(2) * (x - c) ** 2 / w ** 2)
    F = h * prof + fit.background[0] + fit.background[1] * u
    nu = len(x) - 5
    assert np.sum(((y - F) / s) ** 2) / nu == pytest.approx(fit.chi2_dof, rel=1e-12) and fit.chi2_dof > 1000
    J = np.column_stack([prof, h * prof * 8 * np.log(2) * (x - c) / w ** 2,
                         h * prof * 8 * np.log(2) * (x - c) ** 2 / w ** 3, np.ones_like(x), u])
    err = np.sqrt(np.diag(np.linalg.inv((J / s[:, None] ** 2).T @ J)))
    assert np.allclose(err[:3], [pk.height_err, pk.centre_err, pk.fwhm_err], rtol=1e-12, atol=0)
    area = h * w * np.sqrt(np.pi / (4 * np.log(2)))
    assert pk.area == pytest.approx(area, rel=1e-12)
    assert pk.area_err == pytest.approx(area * np.hypot(err[0] / h, err[2] / w), rel=1e-12)


def _gx_record(reduction='Experiment.gioxs', background=True, factor=1.0, recipe=True, **kw):
    """A GIXOS record (its frames, and its background's part) with the recipe of ``reduction``'s page."""
    from lss_core import gioxs
    prov = _prov('pilatus', reduction=reduction, errors=kw.pop('errors', 'budget'), flat_field_reading='exact')
    if background:
        prov = prereduce.with_background(prov, _prov('pilatus', reduction='background', background_factor=factor))
    if not recipe:
        return prov
    bg = {6: [1, 2]} if background else None
    if reduction == 'Experiment.diffuse_track':
        text = gioxs.track_script([6], kw.pop('band', (40, 52)), bg, kw.pop('direction', 'Pix V'),
                                  kw.pop('time', 'clock'), None, factor, **kw)
    else:
        text = gioxs.script(SPEC, [6], bg, kw.pop('band', (40, 52)), kw.pop('aveframe', 3), kw.pop('avepoint', 2),
                            None, **kw)
    return _with_recipe(prov, text)


GX = 'GIXOS and the diffuse track'


def test_gixos_formulas_follow_its_record():
    """Each of GIXOS's reductions takes its own steps: the profiles the mean frame of each group, the band's profile
    and the background with neighbours averaged; the Raw data's frame the mean alone; the track each frame's cut
    summed. The recipe's band, groups and neighbours, and the background's factor, are in the formulas."""
    prof = _own_ops(D.derive(_gx_record()), GX)
    assert [o.math.applied for o in prof.values()] == [True, True, True, False]
    assert 'aveframe = 3' in prof['Mean frame of each group'].math.why
    assert dict(prof['Mean frame of each group'].values)['aveframe'] == '3'
    assert 'j_1 = 40,\\ j_2 = 52' in prof['Qz profile of the band'].math.value
    qz = prof['Qz profile of the band'].math
    assert 'Q_{z,i}' in qz.value and 'A_{k,i}' in qz.error
    bn = prof['Background and neighbours'].math
    assert 'y_{g,i} = P_{g,i} - P^{B}_{i}' in bn.value and 'avepoint = 2' in bn.why and 'A^{B}_{l,i}' in bn.error
    plain = _own_ops(D.derive(_gx_record(background=False, band=None)), GX)
    assert 'no background' in plain['Background and neighbours'].math.why
    assert '\\operatorname{int}(j_0 \\mp 4)' in plain['Qz profile of the band'].math.value
    frame = _own_ops(D.derive(_gx_record('Experiment.gioxs_frame', background=False)), GX)
    assert [o.math.applied for o in frame.values()] == [True, False, False, False]
    assert 'whole frame' in frame['Mean frame of each group'].math.why
    track = _own_ops(D.derive(_gx_record('Experiment.diffuse_track', factor=0.7, ignore_negative=True)), GX)
    assert [o.math.applied for o in track.values()] == [False, False, False, True]
    t = track['Diffuse track'].math
    assert 'f\\,B_{xy}' in t.value and 'sigma^2_{\\mathrm{frame},k}' in t.error and 'f = 0.7' in t.why
    assert 'approximate' in t.why and dict(track['Diffuse track'].values)['f'] == '0.7'
    bare = _own_ops(D.derive(_gx_record(recipe=False)), GX)
    assert D.NOT_RECORDED in bare['Qz profile of the band'].math.why and bare['Qz profile of the band'].math.applied


@needs_nx
@pytest.mark.parametrize('avepoint', [1, 3])
def test_a_gixos_profile_s_numbers_are_its_formulas(avepoint):
    """GIXOS of NX scan 6 (frames 0, 3, 5, 7 and 8 in groups of 3, band columns 40 to 52, frames 1 and 2 the
    background): each point is the mean over its group of the band's counts over n, less the background frames'
    counts over their n averaged, then averaged over avepoint rows, y = ⟨(1/m) Σ_k Σ_j N_k/n_k − Σ_j B⟩_G; its Qz the
    rows' mean Qz from the first frame's geometry; its σ² the counting parts over |G|² plus each frame's and each
    background frame's monitor amplitude averaged over G, squared. To 1e-12 of the size of the terms (measured
    2.5e-15 with avepoint 1): the background's profile passes through a cubic interpolation at its own rows
    (gioxs.subtract), which spreads rounding between rows, so a value's size includes the background profile's
    largest (an empty row then reads 1e-20, not 0)."""
    from lss_core import gioxs
    from lss_core.experiment import Experiment
    from lss_core.images import PIXEL_MM
    exp = Experiment(SPEC)
    band = (40.0, 52.0)
    res = exp.gioxs([6], points={6: [0, 3, 5, 7, 8]}, background={6: [1, 2]}, band=band, aveframe=3,
                    avepoint=avepoint, pre=P())
    frames, back = res.provenance.parts
    assert back.background_factor == 1.0
    counts = _frame_counts(exp, 6)
    cols = np.s_[:, int(band[0]):int(band[1]) + 1]
    K = len(back.rows)
    B = sum(counts[r.point][0][cols] / r.n for r in back.rows) / K
    var_B = sum(counts[r.point][1][cols] ** 2 / r.n ** 2 for r in back.rows) / K ** 2
    amp_B = [_u_m(r.divisor) * counts[r.point][0][cols].sum(axis=1) / (K * r.n) for r in back.rows]
    first = next(f for f in exp.frames([6]) if f.index == frames.rows[0].point)
    g = exp._gioxs_geometry(first, 195)
    i = np.arange(B.shape[0])
    qz = (np.sin(np.arctan((i - g.cen[1]) * PIXEL_MM / g.distance) + np.arcsin(2 * np.sin(g.alpha) -
                                                                              np.sin(g.truealpha)))
          + np.sin(g.truealpha)) * 2 * np.pi / g.wavelength
    starts = np.arange(0, len(i), avepoint)
    sizes = np.minimum(starts + avepoint, len(i)) - starts

    def mean(a):
        return np.add.reduceat(a, starts) / sizes
    groups = gioxs.groups(len(frames.rows), 3)
    assert len(res.profiles) == len(groups) == 2
    for (_label, got), sl in zip(res.profiles, groups):
        rows = frames.rows[sl]
        m = len(rows)
        y = sum(counts[r.point][0][cols].sum(axis=1) / r.n for r in rows) / m - B.sum(axis=1)
        size = sum(np.abs(counts[r.point][0][cols]).sum(axis=1) / r.n for r in rows) / m + np.abs(B).sum(axis=1)
        var = (np.add.reduceat(sum((counts[r.point][1][cols] ** 2).sum(axis=1) / r.n ** 2 for r in rows) / m ** 2
                               + var_B.sum(axis=1), starts) / sizes ** 2
               + sum(mean(_u_m(r.divisor) * counts[r.point][0][cols].sum(axis=1) / (r.n * m)) ** 2 for r in rows)
               + sum(mean(a) ** 2 for a in amp_B))
        _same(got[:, 1], mean(y), mean(size) + np.abs(B.sum(axis=1)).max())
        _same(got[:, 0], mean(qz), np.abs(mean(qz)))
        _same(got[:, 2], np.sqrt(var), np.sqrt(var))


@needs_nx
def test_the_gixos_raw_data_frame_is_the_mean_of_the_counts_over_n():
    """The Raw data's frame (Experiment.gioxs_frame, the mean frame of one group): (1/m) Σ_k N_k / n_k pixel by
    pixel, to 1e-12 (measured: equal)."""
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    fr = exp.gioxs_frame([6], points={6: [0, 3, 5]}, pre=P())
    counts = _frame_counts(exp, 6)
    rows = fr.provenance.rows
    want = sum(counts[r.point][0] / r.n for r in rows) / len(rows)
    _same(fr.image, want, sum(np.abs(counts[r.point][0]) / r.n for r in rows) / len(rows))


@needs_nx
def test_a_diffuse_track_s_numbers_are_its_formulas():
    """The diffuse track of NX scan 6 (frames 0, 3 and 5, columns 40 to 52, frames 1 and 2 the background at
    f = 0.7): each frame's y times n is the counts in its band less f n times B's, y_k n_k = Σ N_k − f n_k Σ B; its
    independent error σ_frame² = Σ σ_k² / n_k² + (u_M Σ N_k / n_k)² (the frame's monitor amplitudes added linearly
    over the cut's points), the shared s² = f² Σ σ_B² + Σ_l (f u_M Σ N^B_l / (K n^B_l))², and σ² = σ_frame² + s².
    To 1e-12 (measured 3e-16)."""
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    fac = 0.7
    tr = exp.diffuse_track([6], (40, 52), background={6: [1, 2]}, points={6: [0, 3, 5]}, background_factor=fac,
                           time='exposure', pre=P())
    frames, back = tr.provenance.parts
    counts = _frame_counts(exp, 6)
    cols = np.s_[:, 40:53]
    K = len(back.rows)
    B = sum(counts[r.point][0][cols] / r.n for r in back.rows) / K
    shared2 = (fac ** 2 * (sum(counts[r.point][1][cols] ** 2 / r.n ** 2 for r in back.rows) / K ** 2).sum()
               + sum((fac * _u_m(r.divisor) * counts[r.point][0][cols].sum() / (K * r.n)) ** 2 for r in back.rows))
    assert tr.shared == pytest.approx(np.sqrt(shared2), rel=1e-12)
    for k, r in enumerate(frames.rows):
        N, s = counts[r.point][0][cols], counts[r.point][1][cols]
        assert abs(tr.y[k] * r.n - (N.sum() - fac * r.n * B.sum())) <= 1e-12 * (np.abs(N).sum() +
                                                                                fac * r.n * np.abs(B).sum())
        frame2 = (s ** 2).sum() / r.n ** 2 + (_u_m(r.divisor) * N.sum() / r.n) ** 2
        assert tr.sigma_frame[k] == pytest.approx(np.sqrt(frame2), rel=1e-12)
        assert tr.sigma[k] == pytest.approx(np.sqrt(frame2 + shared2), rel=1e-12)


def _gs_record(reduction='Experiment.gisaxs', call='gisaxs', background=True, rows=None, **kw):
    """A GISAXS record with the recipe of ``call`` ('gisaxs', 'gisaxs_cut', 'gisaxs_track'; None: no recipe)."""
    from lss_core import gisaxs
    prov = _prov('pilatus', reduction=reduction, rows=rows, errors=kw.pop('errors', 'budget'),
                 flat_field_reading='exact')
    bg = {6: [1, 2]} if background else None
    if background:
        prov = prereduce.with_background(prov, _prov('pilatus', reduction='background', background_factor=0.7))
    if call is None:
        return prov
    if call == 'gisaxs':
        text = gisaxs.script(SPEC, [6], background=bg, background_factor=0.7, **kw)
    elif call == 'gisaxs_cut':
        text = gisaxs.cut_script(SPEC, [6], 'H', (0.02, 0.03), background=bg, background_factor=0.7, **kw)
    else:
        text = gisaxs.track_script(SPEC, [6], 'V', (-0.01, 0.01), time='exposure', background=bg,
                                   background_factor=0.7, **kw)
    return _with_recipe(prov, text)


GS = 'GISAXS'


def test_gisaxs_formulas_follow_its_record():
    """Each GISAXS result takes its own steps: the frame (gisaxs_frame) the frames summed alone; the map (gisaxs) the
    q map, and a cut where its recipe is a cut's; the track each frame alone, its map, its band and the track. The
    raw counts are the frames' mean as read."""
    frame = _own_ops(D.derive(_gs_record('Experiment.gisaxs_frame')), GS)
    assert [o.math.applied for o in frame.values()] == [True, False, False, False]
    fs = frame['Frames summed'].math
    assert 'D_{ij} = \\frac{\\sum_k N_{k,ij}}{\\sum_k n_k} - f\\,B_{ij}' in fs.value and 'no monitor term' in fs.why
    assert '\\sum_k n_k^2' in fs.error
    plain = _own_ops(D.derive(_gs_record(call='gisaxs')), GS)
    assert [o.math.applied for o in plain.values()] == [True, True, False, False]
    q = plain['q map'].math
    assert 'W_{cp}' in q.value and 'Q_{xy,ij}' in q.value and q.error == '\\sigma_{M,c} = \\sum_{p} W_{cp}\\,\\sigma_p'
    cut = _own_ops(D.derive(_gs_record(call='gisaxs_cut')), GS)
    assert cut['Cuts'].math.applied and '0.02 \\le Q_{z,i} \\le 0.03' in cut['Cuts'].math.value
    assert dict(cut['Cuts'].values)['direction'] == 'H' and 'a_{xp}' in cut['Cuts'].math.error
    track = _own_ops(D.derive(_gs_record('Experiment.gisaxs_track', call='gisaxs_track')), GS)
    assert [o.math.applied for o in track.values()] == [True, True, True, True]
    assert 'each frame alone' in track['Frames summed'].math.why
    assert "time 'exposure'" in track['Track'].math.why and 's_k^2' in track['Track'].math.error
    raw = _own_ops(D.derive(_gs_record('Experiment.gisaxs_frame', call=None, background=False,
                                       rows=(Factors.of(6, 0, None), Factors.of(6, 1, None)))), GS)
    assert raw['Frames summed'].math.value == 'D_{ij} = \\frac{1}{K}\\sum_{k=1}^{K} N_{k,ij}'
    bare = _own_ops(D.derive(_gs_record(call=None)), GS)
    assert bare['Cuts'].math.applied and D.NOT_RECORDED in bare['Cuts'].math.why


def _gs_counts_and_b(exp, back):
    counts = _frame_counts(exp, 6)
    K = len(back.rows)
    B = sum(counts[r.point][0] / r.n for r in back.rows) / K
    var_B = sum(counts[r.point][1] ** 2 / r.n ** 2 for r in back.rows) / K ** 2
    return counts, B, var_B


@needs_nx
def test_a_gisaxs_frame_s_numbers_are_its_formulas():
    """The frame a GISAXS map is made of (NX scan 6, frames 0, 3 and 5 summed, frames 1 and 2 the background at
    f = 0.7): D Σn = Σ N − f Σn B, and σ² = Σ σ² / (Σn)² + f² Σn² / (Σn)² σ_B², pixel by pixel, to 1e-12 of the size
    of the terms (measured 4e-16)."""
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    fac = 0.7
    fr = exp.gisaxs_frame([6], points={6: [0, 3, 5]}, background={6: [1, 2]}, background_factor=fac, pre=P())
    frames, back = fr.provenance.parts
    counts, B, var_B = _gs_counts_and_b(exp, back)
    n = np.array([r.n for r in frames.rows])
    N = sum(counts[r.point][0] for r in frames.rows)
    _same(fr.data * n.sum(), N - fac * n.sum() * B,
          sum(np.abs(counts[r.point][0]) for r in frames.rows) + fac * n.sum() * np.abs(B))
    var = (sum(counts[r.point][1] ** 2 for r in frames.rows) / n.sum() ** 2
           + fac ** 2 * (n ** 2).sum() / n.sum() ** 2 * var_B)
    _same(fr.error, np.sqrt(var), np.sqrt(var))


def _gs_pixels(g):
    """(Qxy, Qz) of every pixel of a frame of geometry ``g``: the q map step's formulas."""
    i, j = np.arange(g.nrows), np.arange(g.ncols)
    beta = np.arctan((i - g.ycenter) * g.pix_size / g.distance) + np.arcsin(2 * np.sin(g.alpha) - np.sin(g.truealpha))
    tth = g.dth + np.arctan((j - g.xcenter) * g.pix_size / g.h_distance)
    tth, beta = np.meshgrid(tth, beta)
    arg = np.cos(g.truealpha) ** 2 + np.cos(beta) ** 2 - 2 * np.cos(g.truealpha) * np.cos(beta) * np.cos(tth)
    k = 2 * np.pi / g.wavelength
    return k * np.sqrt(np.maximum(arg, 0.0)), k * (np.sin(g.truealpha) + np.sin(beta))


def _corner_scale(m, values):
    """Each cell's size for a regridded value: the largest |value| among the pixels about the corners of its triangle
    (their 3 × 3 neighbourhoods): the rounding of a linear interpolation is of the corners' size, and scipy's griddata
    and W may take the neighbouring triangle on an edge."""
    from scipy.ndimage import maximum_filter
    g = m.geometry
    near = maximum_filter(np.abs(np.where(m.good, values, 0.0)).reshape(g.nrows, g.ncols), size=3).ravel()
    W = m.W.tocsr().copy()
    W.data = near[W.indices].astype(float)
    return np.asarray(W.max(axis=1).todense()).ravel()


@needs_nx
def test_a_gisaxs_map_is_its_frame_regridded_at_the_pixels_q():
    """The q map step (NX scan 6, frames 0, 3 and 5 with the background): the grid's Qz rows are the rows' Qz and its
    Qxy bins n_xy evenly from the pixels' least to largest Qxy, from the step's pixel formulas at the first frame's
    geometry; every cell inside the data is Σ_p W_cp D_p with W the barycentric coordinates (each row summing to 1,
    none below −1e-12, reproducing the cell's own Qxy and Qz from the pixels' to 1e-12 of the largest |Q|), its σ
    Σ_p W_cp σ_p, and every cell outside 1e-10. To 1e-12 of the corners' size (measured 2e-16)."""
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    m = exp.gisaxs([6], points={6: [0, 3, 5]}, background={6: [1, 2]}, background_factor=0.7, pre=P())
    qxy, qz = _gs_pixels(m.geometry)
    assert np.allclose(m.qz[:, 0], qz[:, 0], rtol=1e-12, atol=0)
    n_xy = max(2, int(m.geometry.ncols * (qxy.max() - qxy.min()) / abs(qxy[0, -1] - qxy[0, 0])))
    assert m.qxy.shape[1] == n_xy
    assert np.allclose(m.qxy[0], np.linspace(qxy.min(), qxy.max(), n_xy), rtol=1e-12, atol=0)
    W, inside = m.W, m.inside.ravel()
    assert inside.sum() > 100000 and np.all(m.data.ravel()[~inside] == 1e-10)
    rows = np.asarray(W.sum(axis=1)).ravel()
    assert np.allclose(rows[inside], 1.0, rtol=0, atol=1e-12) and W.min() >= -1e-12 and W.nnz == 3 * inside.sum()
    for pix, cell in ((qxy, m.qxy), (qz, m.qz)):
        got = W @ np.where(m.good, pix.ravel(), 0.0)
        assert np.all(np.abs(got[inside] - cell.ravel()[inside]) <= 1e-12 * np.abs(pix).max())
    for values, cells in ((m.pixel_data, m.data), (m.pixel_error, m.error)):
        want = W @ np.where(m.good, values, 0.0)
        scale = _corner_scale(m, values)
        assert np.all(np.abs(cells.ravel()[inside] - want[inside]) <= 1e-12 * scale[inside])


@needs_nx
def test_a_gisaxs_cut_and_track_are_their_formulas():
    """The Cuts and Track steps (NX scan 6 with frames 1 and 2 as the background at f = 0.7): a cut's point is its
    band's cells summed (both ends included) and its σ² = Σ_p a_xp² σ_p², a_xp = Σ_band W_cp, for a qy cut ('H') and a
    qz cut ('V'); a track's frame (frames 0 and 3, each its own map) is its cut summed, y = Σ_x I_x, with
    σ_y² = Σ_p (Σ_x a_xp)² σ_p², its centroid Σ x I / y with σ² = Σ_p (Σ_x a_xp (x − x̄)/y)² σ_p², the shared
    s² = Σ_p (Σ_x a_xp)² f² σ_B,p², and σ_frame² = σ_y² − s². To 1e-12 (measured 2e-16)."""
    from scipy import sparse
    from lss_core import gisaxs
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    fac = 0.7

    def band_weights(m, cells):
        n, k = cells.shape
        pick = sparse.csr_matrix((np.ones(cells.size), (np.repeat(np.arange(n), k), cells.ravel())),
                                 shape=(n, m.qxy.size))
        return (pick @ m.W).toarray()

    def band(m, direction, rng):
        ncell = np.arange(m.qxy.size).reshape(m.qxy.shape)
        if direction == 'H':
            at = np.nonzero((m.qz[:, 0] >= rng[0]) & (m.qz[:, 0] <= rng[1]))[0]
            return m.qxy[0], ncell[at, :].T
        at = np.nonzero((m.qxy[0] >= rng[0]) & (m.qxy[0] <= rng[1]))[0]
        return m.qz[:, 0], ncell[:, at]
    m = exp.gisaxs([6], points={6: [0, 3, 5]}, background={6: [1, 2]}, background_factor=fac, pre=P())
    var_pix = np.where(m.good, m.pixel_error ** 2, 0.0)
    qz_band = tuple(sorted((float(m.qz[45, 0]), float(m.qz[60, 0]))))
    qxy_band = (float(m.qxy[0, 10]), float(m.qxy[0, 20]))
    for direction, rng in (('H', qz_band), ('V', qxy_band)):
        got = gisaxs.cut(m, direction, rng)
        axis, cells = band(m, direction, rng)
        assert cells.shape[1] > 3
        a = band_weights(m, cells)
        assert np.array_equal(got[:, 0], axis)
        _same(got[:, 1], m.data.ravel()[cells].sum(axis=1), np.abs(m.data.ravel()[cells]).sum(axis=1))
        var = (a ** 2) @ var_pix
        _same(got[:, 2], np.sqrt(var), np.sqrt(var))
    tr = exp.gisaxs_track([6], 'H', qz_band, points={6: [0, 3]}, background={6: [1, 2]}, background_factor=fac,
                          time='exposure', pre=P())
    _frames, back = tr.provenance.parts
    counts, B, var_B = _gs_counts_and_b(exp, back)
    for k, point in enumerate((0, 3)):
        mk = exp.gisaxs([6], points={6: [point]}, background={6: [1, 2]}, background_factor=fac, pre=P())
        axis, cells = band(mk, 'H', qz_band)
        intensity = mk.data.ravel()[cells].sum(axis=1)
        a = band_weights(mk, cells)
        u = a.sum(axis=0)
        vk = np.where(mk.good, mk.pixel_error ** 2, 0.0)
        y = intensity.sum()
        assert tr.y[k] == pytest.approx(y, rel=1e-12) and y > 0
        assert tr.sigma[k] == pytest.approx(np.sqrt(np.sum(u ** 2 * vk)), rel=1e-12)
        x_bar = np.sum(axis * intensity) / y
        assert tr.position[k] == pytest.approx(x_bar, rel=1e-12)
        g = (a.T @ ((axis - x_bar) / y))
        assert tr.position_sigma[k] == pytest.approx(np.sqrt(np.sum(g ** 2 * vk)), rel=1e-12)
        s2 = np.sum(u ** 2 * np.where(mk.good, fac ** 2 * var_B.ravel(), 0.0))
        assert tr.shared[k] == pytest.approx(np.sqrt(s2), rel=1e-12)
        assert tr.sigma_frame[k] == pytest.approx(np.sqrt(np.sum(u ** 2 * vk) - s2), rel=1e-12)


RF = 'Reflectivity'
REF_RECIPE = ("ref = exp.reflectivity([6, 7, 8, 9], slit=(21, 11), bg_offset=0.5, direction='H', qc=0.0217, "
              "qoff=0.0003, method='joint', foil_prior=%r, output=%r, step_error=%r, saturated='exclude', "
              "rrf=%r, errors=None)")


def _rf_record(recipe=True, foil_prior=True, output='stitched', step_error='bootstrap', rrf=True, pre=P(), **kw):
    prov = _prov('pilatus', pre, reduction='Experiment.reflectivity', errors=kw.pop('errors', 'budget'),
                 flat_field_reading='exact', gain_applied=False)
    if not recipe:
        return prov
    text = kw.pop('text', None) or REF_RECIPE % (foil_prior, output, step_error, rrf)
    return _with_recipe(prov, text)


def test_reflectivity_formulas_follow_its_record():
    """Reflectivity's steps under its recipe: the boxes' slit and offset, the absorbers out or kept in, the joint
    patch (its quasi-likelihood, its inflated error, the bootstrap or the sandwich, the foil prior) or the legacy
    one in words, and R and R/R_F at the recorded Qc and Qoff with the Fresnel curve's source."""
    ops = _own_ops(D.derive(_rf_record()), RF)
    assert all(o.math.applied for o in ops.values())
    boxes = ops['ROI boxes'].math
    assert 's_x = 21,\\ s_y = 11' in boxes.value and 'j_c \\mp \\Delta' in boxes.value and 'X\\,r_k' in boxes.error
    assert "(21, 11)" in boxes.why and 'not recorded here' in boxes.why
    assert dict(ops['ROI boxes'].values)['bg_offset'] == '0.5'
    assert 'A(n_s)' in ops['Absorbers out'].math.value and dict(ops['Absorbers out'].values)['A(n)'] == 'scan 6: 3.5'
    patch = ops['Patch'].math
    assert '\\ell_j' in patch.value and 'delta^{\\mathrm{post}}' in patch.value and 'SD' in patch.error
    assert r'\max\Big(1,\ \sqrt{\chi^2_j/\nu_j}\Big)' in patch.error and 'inflated' in patch.why
    fin = ops['R and R/R_F'].math
    assert 'Q_c = 0.0217,\\ Q_{\\mathrm{off}} = 0.0003' in fin.value and fin.refs == (D.ALS_NIELSEN,)
    sandwich = _own_ops(D.derive(_rf_record(foil_prior=False, step_error='sandwich', output='points')), RF)['Patch']
    assert 'J^{\\top} V^{-1} J' in sandwich.math.error and 'delta^{\\mathrm{post}}' not in sandwich.math.value
    assert 'every point kept' in sandwich.math.value
    legacy = _own_ops(D.derive(_rf_record(text="ref = exp.reflectivity([6, 7], method='legacy')")), RF)
    assert 'no closed form' in legacy['Patch'].math.why and not legacy['Patch'].math.refs
    kept = _own_ops(D.derive(_rf_record(pre=P(absorbers=False), rrf=False)), RF)
    assert not kept['Absorbers out'].math.applied and 'I57' in kept['Absorbers out'].math.why
    assert 'R_F(q)' not in kept['R and R/R_F'].math.value and not kept['R and R/R_F'].math.refs
    left = D.derive(dataclasses.replace(_rf_record(), left_out=((6, 0, 'masked'), (7, 3, 'saturated'))))
    assert '0 of 2 frames used' in _own_ops(left, RF)['ROI boxes'].math.why
    odd = _own_ops(D.derive(_rf_record(text="ref = exp.reflectivity([6, 7], slit=5, qc='water')")), RF)
    assert "could not be read" in odd['R and R/R_F'].math.why and 'R_F(q)' in odd['R and R/R_F'].math.value
    assert odd['ROI boxes'].math.applied and 's_x =' not in odd['ROI boxes'].math.value      # a slit not a pair
    bare = _own_ops(D.derive(_rf_record(recipe=False)), RF)
    assert all(D.NOT_RECORDED in bare[k].math.why for k in ('ROI boxes', 'Patch', 'R and R/R_F'))
    assert 'SD' in bare['Patch'].math.error and 'J^{\\top} V^{-1} J' in bare['Patch'].math.error


@needs_nx
def test_a_reflectivity_point_is_its_boxes_over_the_monitor():
    """The ROI boxes and Absorbers out steps on NX scans 6-9 (96 frames, the absorbers out): each row's value times
    M / A(n_s) is S − (B1 + B2)/2, the boxes' counts summed from the frame as read, the signal box
    (2h_y + 1) × (2h_x + 1) about the spot found and the background boxes beside it at the offset's Δ (the
    formula's box geometry, not the code's), each box's kept pixels times n / m; its σ² / A(n_s)² is
    s² (c_S² + (c_B1² + c_B2²)/4) + (u_M r)² + (X r)² with the default model's s, X. To 1e-12 of S + (B1 + B2)/2
    (measured 4e-16). The background boxes hold 4 counts or more on average in every frame, so the low-background
    term (one count more per box below 3.5) does not arise here."""
    from lss_core import errors, pilatus3, reflectivity as refl
    from lss_core.experiment import Experiment
    from lss_core.images import PIXEL_MM
    from TwoDDetector import TwoDDetector
    exp = Experiment(SPEC)
    res = exp.reflectivity([6, 7, 8, 9], pre=P())
    model = errors.DEFAULT
    af = {r.scan: r.absorber_factor for r in res.provenance.rows}
    assert min(af.values()) > 900 and not res.provenance.left_out
    frames = {(f.scan, f.index): f for f in exp.frames([6, 7, 8, 9])}
    reading = prereduce.flat_field_reading(P())
    checked = 0
    for scan in res.order:
        for k, point in enumerate(res.points[scan]):
            f = frames[(scan, point)]
            det = TwoDDetector('Pilatus')
            det.exact_flat_field = reading == 'exact'
            det.openFile(f.path, bad_pix=0, bad_fac=1)
            N, var = np.array(det.imageData, float), np.array(det.errorData, float) ** 2
            beam = refl.beam_pixel(N, f.beam_xy)
            off = res.roi_offsets[(scan, point)]
            jc, ic = int(beam[0] + off[0]), int(beam[1] + off[1])
            sx, sy = 21, 11
            if k == 0 and 0.02 < f.qz < 0.03:
                sy = 5
            hx, hy = (sx - 1) // 2, (sy - 1) // 2
            delta = 0.5 * np.pi / 180 * f.distance / PIXEL_MM * (sx - 2) / sx

            def box(j, role):
                b = np.s_[ic - hy:ic + hy + 1, j - hx:j + hx + 1]
                keep = np.ones(N[b].shape, bool)
                if det.pixelTiers is not None:
                    keep = ~pilatus3.excluded(det.pixelTiers[b], role)
                scale = keep.size / keep.sum()
                return N[b][keep].sum() * scale, var[b][keep].sum() * scale ** 2
            (S, vS), (B1, v1), (B2, v2) = box(jc, 'signal'), box(int(jc - delta), 'background'), \
                box(int(jc + delta), 'background')
            assert (B1 + B2) / 2 >= 3.5
            M = f.monitor
            net = (S - (B1 + B2) / 2) / M
            row = res.per_scan[scan][k]
            assert abs(row[1] / af[scan] - net) <= 1e-12 * (S + (B1 + B2) / 2) / M
            want = (model.counting_scale ** 2 * (vS + (v1 + v2) / 4) / M ** 2 + (_u_m(M) * net) ** 2
                    + (model.excess_fraction * net) ** 2)
            assert row[2] / af[scan] == pytest.approx(np.sqrt(want), rel=1e-12)
            checked += 1
    assert checked == 96


@needs_nx
def test_a_reflectivity_join_is_its_quasi_likelihood_fit():
    """The Patch step's joint fit on NX scans 6-9 (their rows with the absorbers out): at each join's fitted θ
    (patching.rung_fit at the rung the guard chose), the quasi-Poisson score Σ J (y − μ)/(κμ) is zero (the Gauss-
    Newton step left is below 1e-9 of each parameter's error; measured 1.5e-12), the counting error of δ is
    √[(Jᵀ V⁻¹ J)⁻¹]_δδ and χ² is Pearson's Σ (y − μ)²/(κμ) (1e-12, measured equal), and the error the patch uses is
    that times max(1, √(χ²/ν)): the second join's χ²/ν is 1.17, so its error is inflated, as the code's
    inflate-only rule says (not the peak fits' rule of #739). With the foil prior and the between-scan term off,
    φ_m = Σ_{j<m} δ_j."""
    from lss_core import patching
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    for prior in (True, False):
        res = exp.reflectivity([6, 7, 8, 9], pre=P(), step_error='sandwich', foil_prior=prior,
                               between_scans=None if prior else False)
        prov = res.output_covdata.provenance
        scans = [patching.Scan(*res.per_scan[k][:, :3].T, label='S%s' % k) for k in res.order]
        assert all(np.all(s.sigma > 0) for s in scans)
        inflated = 0
        for j, rec in enumerate(prov['joins']):
            a, b = scans[j], scans[j + 1]
            rung = patching.rung_fit(a, b, rec['order'], rec['n_ext'], space=rec['space'],
                                     likelihood=rec['likelihood'])
            assert rung.delta == pytest.approx(rec['delta'], rel=1e-12)
            q = np.concatenate([a.q[rung.ia], b.q[rung.ib]])
            y = np.concatenate([a.y[rung.ia], b.y[rung.ib]])
            s = np.concatenate([a.sigma[rung.ia], b.sigma[rung.ib]])
            in_b = np.concatenate([np.zeros(len(rung.ia)), np.ones(len(rung.ib))])
            u = (q - rung.centre) / rung.half_width
            X = np.column_stack([u ** p for p in range(rung.order + 1)] + [-in_b])
            mu = patching.fresnel(q, patching.QC) * np.exp(X @ np.append(rung.coef, rung.delta))
            kappa = s ** 2 / np.maximum(np.abs(y), s)
            J = X * mu[:, None]
            cov = np.linalg.inv(J.T @ (J / (kappa * mu)[:, None]))
            step = cov @ (J.T @ ((y - mu) / (kappa * mu)))
            assert np.all(np.abs(step) <= 1e-9 * np.sqrt(np.diag(cov)))
            chi2 = np.sum((y - mu) ** 2 / (kappa * mu))
            assert chi2 == pytest.approx(rec['chi2_dof'] * rec['dof'], rel=1e-12)
            assert np.sqrt(cov[-1, -1]) == pytest.approx(rec['err_counting'], rel=1e-12)
            assert rec['err'] == pytest.approx(rec['err_counting'] * max(1.0, np.sqrt(chi2 / rec['dof'])), rel=1e-12)
            inflated += rec['err'] > rec['err_counting'] * (1 + 1e-9)
        assert inflated >= 1
        if not prior:
            assert np.allclose(prov['phi'][1:], np.cumsum([rec['delta'] for rec in prov['joins']]), rtol=1e-12,
                               atol=0)


@needs_nx
def test_r_and_r_over_rf_are_the_stitched_curve_normalised():
    """The Patch's stitched output and the R and R/R_F step on NX scans 6-9 (the defaults, with Qoff 0.0003): every
    row times its scan's factor e^φ, the points at one Qz averaged with weights 1/σ_meas², is the patched curve y;
    R = y / ν sorted by Qz, ν the largest y below Qc; σ_R = √(σ_meas² + y² (W Σ_φ Wᵀ)_ii) / ν; R/R_F = R / R_F(Qz +
    Qoff) with R_F(q) = ((q − √(q² − Qc²))/(q + √(q² − Qc²)))², on Qz + Qoff, and its σ likewise. To 1e-12
    (measured 3e-16)."""
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    qc, qoff = 0.0217, 0.0003
    res = exp.reflectivity([6, 7, 8, 9], pre=P(), qoff=qoff, step_error='sandwich')
    cd = res.output_covdata
    fac = np.asarray(cd.provenance['fac'])
    q = np.concatenate([res.per_scan[k][:, 0] for k in res.order])
    y = np.concatenate([res.per_scan[k][:, 1] * fac[m] for m, k in enumerate(res.order)])
    s = np.concatenate([res.per_scan[k][:, 2] * fac[m] for m, k in enumerate(res.order)])
    o = np.argsort(q, kind='stable')
    q, y, s = q[o], y[o], s[o]
    qq, yy = [], []
    i = 0
    while i < len(q):
        j = i + 1
        while j < len(q) and q[j] - q[i] < 1e-6:
            j += 1
        w = 1 / s[i:j] ** 2
        qq.append(q[i:j].mean())
        yy.append(np.sum(w * y[i:j]) / np.sum(w))
        i = j
    qq, yy = np.array(qq), np.array(yy)
    assert len(qq) < len(q)                                       # some points coincide, and were averaged
    assert np.allclose(cd.x, qq, rtol=1e-12, atol=0) and np.allclose(cd.y, yy, rtol=1e-12, atol=0)
    nu = yy[qq < qc].max()
    sigma = np.sqrt(cd.sigma_meas ** 2 + cd.y ** 2 * np.einsum('ik,kl,il->i', cd.W, cd.Sigma, cd.W))
    by_q = np.argsort(qq)
    assert np.allclose(res.ref[:, 0], qq[by_q], rtol=1e-12, atol=0)
    assert np.allclose(res.ref[:, 1], yy[by_q] / nu, rtol=1e-12, atol=0)
    assert np.allclose(res.ref[:, 2], sigma[by_q] / nu, rtol=1e-12, atol=0)
    x = qq + qoff
    rf = np.where(x < qc, 1.0, ((x - np.sqrt(np.maximum(x ** 2 - qc ** 2, 0))) /
                                (x + np.sqrt(np.maximum(x ** 2 - qc ** 2, 0)))) ** 2)
    assert np.allclose(res.rrf[:, 0], x, rtol=1e-12, atol=0)
    assert np.allclose(res.rrf[:, 1], yy / nu / rf, rtol=1e-12, atol=0)
    assert np.allclose(res.rrf[:, 2], sigma / nu / rf, rtol=1e-12, atol=0)


# ---------------------------------------------------------------- GID (#960 item 5: GID's map and distance calibration)
GD = 'GID'
GD_ROWS = (Factors.of(11, 0, 2.2e6, 1.0, absorber=12, absorber_factor=1.0),
           Factors.of(11, 1, 2.3e6, 1.0, absorber=12, absorber_factor=1.0))


def _gd_record(recipe=True, background=False, pre=P(gain=False, gain_monp=False, absorbers=False), text=None,
               cuts=True, **settings):
    """A GID map's record (its frames, and its background's part) with the recipes the layout's export records: the
    map's (gid.script, the settings ``settings`` on GIDParams'), and with ``cuts`` its Qxy cut with its peaks fitted
    and its rod (gid.cut_script)."""
    from lss_core import gid as gidmod
    from lss_core.fitcore import peaks
    prov = _prov('pilatus', pre, 'Experiment.gid', rows=GD_ROWS)
    if background:
        prov = prereduce.with_background(prov, _prov('pilatus', reduction='background', background_factor=0.5))
    if not recipe:
        return prov
    more = ['background={12: [0, 1]}', 'background_factor=0.5'] if background else []
    text = text or gidmod.script([11, 12], 'Q', gidmod.GIDParams(**settings), (487, 195), more=more)
    texts = [text]
    if cuts and 'exp.gid(' in text:
        texts += [gidmod.cut_script(text, 'Q H', 0.02, 0.2, peaks.FitOptions(shape='lorentzian')),
                  gidmod.cut_script(text, 'Q V', 1.40, 1.46)]
    return _with_recipe(prov, *texts)


def test_gid_formulas_follow_its_record():
    """GID's steps under its record: the frame scale the normalisation says (per monitor, the absorbers out, per
    photon), the background in counts or the counts clipped, the weights with or without the footprint fraction
    and the polarisation, the map's response ('beam' with one light for the set, 'fit', 'physical'), its joins
    (likelihood, 'ivw', 'joint', not applied) and its distance (calibrated, the header's, typed); the legacy patch in
    words; without a recipe the default formulas, saying so. The Raw data view is no step of the map."""
    ops = _own_ops(D.derive(_gd_record()), GD)
    assert [o.math.applied for o in ops.values()] == [True, True, True, True, True, False]
    assert ops['Frame scale'].math.value.startswith('s_k = 1') and dict(ops['Frame scale'].values)['n_k'] == \
        '2.2e+06 to 2.3e+06'
    assert 'max(N_{k,ij}' in ops['Background in counts'].math.value
    w = ops['Per-frame weights'].math
    assert r'A_k(2\theta^{c}_{k,j})' in w.value and r'P(2\theta_{k,ij}' in w.value and 'atan2' in w.value
    assert dict(ops['Per-frame weights'].values)['angles'] == 'exact'
    m = ops['Pinhole map'].math
    assert 'R(x_{k,j})' in m.value and r'S^{(t)}_{\ell,b(k,ij)}' in m.value and r'\hat D_p' in m.value
    assert r'\hat\lambda_\ell:' in m.value and r'\sigma_{\hat f}' in m.error and m.refs == (D.COWAN,)
    assert "beam_levels 'shared'" in m.why and 'no monitor term' in m.why
    assert dict(ops['Pinhole map'].values)['response'] == 'beam' and 'Experiment.gid_view_image' in \
        ops['Raw data view'].math.why
    old = _own_ops(D.derive(_gd_record(**gidmod_before_483())), GD)['Pinhole map'].math
    assert 'R_j' in old.value and r'D_p^{\mathrm{hdr}}' in old.value and "'fit'" in old.why
    typed = _own_ops(D.derive(_gd_record(pinhole_distance_mm=265.9, response='physical')), GD)
    assert 'D_p = 265.9' in typed['Pinhole map'].math.value and r'R^{\mathrm{ph}}' in typed['Pinhole map'].math.value
    assert 'A_k' not in typed['Per-frame weights'].math.value and 'physical' in typed['Per-frame weights'].math.why
    other = _own_ops(D.derive(_gd_record(join_estimator='ivw', join_method='joint', apply_joins=False,
                                         polarisation=False, area_correction=False, beam_levels='each')), GD)
    om = other['Pinhole map'].math
    assert 'w_b' in om.value and r'\hat\lambda_\ell:' not in om.value and 'joint' in om.why and "'each'" in om.why
    assert 'P(' not in other['Per-frame weights'].math.value and 'A_k' not in other['Per-frame weights'].math.value
    back = _own_ops(D.derive(_gd_record(background=True)), GD)['Background in counts']
    assert r'\kappa_k B_{ij}' in back.math.value and 'f = 0.5' in back.math.value and dict(back.values)['f'] == '0.5'
    out = _own_ops(D.derive(_gd_record(pre=P())), GD)['Frame scale'].math
    assert out.value.startswith(r's_k = A(n_k)\,g_k') and "'absorbers'" in out.why
    photons = _own_ops(D.derive(_gd_record(pre=P(by='photons'))), GD)['Frame scale'].math
    assert photons.value.startswith(r's_k = A(n_k)\,\pi_k') and 'dark' in photons.why
    legacy = _own_ops(D.derive(_gd_record(pinhole=False)), GD)
    assert not legacy['Per-frame weights'].math.applied and 'no closed form' in legacy['Pinhole map'].math.why
    bare = _own_ops(D.derive(_gd_record(recipe=False)), GD)
    assert all(bare[k].math.applied and bare[k].math.value for k in ('Per-frame weights', 'Pinhole map'))
    assert D.NOT_RECORDED in bare['Pinhole map'].math.why and 'response' not in dict(bare['Pinhole map'].values)
    odd = _own_ops(D.derive(_gd_record(text="gid = exp.gid([11, 12], params={'no_such_setting': 1})")), GD)
    assert "could not be read" in odd['Pinhole map'].math.why and 'R(x_{k,j})' in odd['Pinhole map'].math.value
    cut = ops['Cuts and rods']
    assert r'I_{\xi} = \sum_{\zeta=\zeta_1}^{\zeta_2 - 1} M_{\xi\zeta}' in cut.math.value and 'Q_1 = 0.02' in cut.math.value
    assert r'I_{\zeta} = \sum_{\xi=\xi_1}^{\xi_2 - 1}' in cut.math.value and r'4\,(x-c)^2' in cut.math.value
    assert r'\sigma_{c,D}' in cut.math.error and r'\Big(\sum_{\zeta=\zeta_1}^{\zeta_2 - 1}' in cut.math.error
    assert cut.math.refs == (D.BEVINGTON,) and 'not scaled' in cut.math.why and "calibrated distance's σ" in cut.math.why
    assert cut.values[0] == ('cut', 'Q H (0.02, 0.2)') and [k for k, _ in cut.values] == ['cut', 'fit', 'cut']
    header = _own_ops(D.derive(_gd_record(**gidmod_before_483())), GD)['Cuts and rods'].math
    assert r'\sigma_{c,D}' not in header.error and 'no distance σ' in header.why
    alone = _own_ops(D.derive(_gd_record(cuts=False)), GD)['Cuts and rods'].math
    assert not alone.applied and 'no cut' in alone.why
    assert r'\sigma_{\hat D_p} = \sqrt{\frac{\chi^2_{\nu,\min}}{b_2\,(K - 1)}}' in m.error and 'L_{k,j}' in m.value
    assert r'\sqrt{\chi^2_k/\nu_k}' in m.error and '#799' in m.why and 'Monc' not in m.why
    assert r'\hat D_p = -\frac{b_1}{2 b_2}' not in old.value and r'\sigma_{\hat D_p}' not in old.error
    monc = _own_ops(D.derive(_gd_record(distance_per_monc=True, distance_peak_per_monitor=True)), GD)['Pinhole map']
    assert 'distance_per_monc' in monc.math.why and 'distance_peak_per_monitor' in monc.math.why
    assert D.NOT_RECORDED in bare['Cuts and rods'].math.why and 'a rod' in bare['Cuts and rods'].math.value


def gidmod_before_483():
    from lss_core import gid as gidmod
    return dict(gidmod.BEFORE_483)


def _gd_angles(g, rows, cols):
    """(2θ, β) in radians of pixels (rows × cols) of a frame of geometry ``g``: the Per-frame weights step's transform
    (IMG_COO_CONV's, as written there)."""
    import math
    from lss_core.images import PIXEL_MM
    R, C = np.meshgrid(np.asarray(rows, float), np.asarray(cols, float), indexing='ij')
    wx, wy = -(C - g.c0) * PIXEL_MM, (R - g.r0) * PIXEL_MM
    dv = g.d_sample + g.g_l3 * (1 / math.cos(g.beta0) - 1)
    dp = g.d_pinhole if (g.d_pinhole > 0 and abs(math.degrees(g.dth)) > 1) else dv
    b, d = g.beta0, g.dth
    if dv != dp:
        wy = wy - (dv - dp) * (wx * math.sin(b) * math.cos(d) + wy * math.sin(d)) / (
            dv * math.sin(d) - wx * math.cos(b) * math.cos(d))
    u, v, w = wx, dp * math.cos(b) - wy * math.sin(b), dp * math.sin(b) + wy * math.cos(b)
    return d - np.arctan2(u, v), np.arctan2(w, np.hypot(u, v))


def _gd_clip(s1h, s1v, s4h, p, alpha, d_s, d_p, tt):
    """The footprint fraction as the Per-frame weights step writes it: |F ∩ S(|2θ_c|)| / |F|, the footprint rectangle
    cut by the two half-planes of the rays through S4 and the pixel (Sutherland-Hodgman)."""
    s1x = s1v / np.sin(alpha)
    lam = np.sqrt((s4h + p) ** 2 / 4.0 + d_p ** 2)
    phi, dist = np.arcsin((s4h + p) / 2.0 / lam), (s4h * d_s + p * (d_s - d_p)) / (2 * lam)
    b, g = abs(tt) - phi, abs(tt) + phi
    sides = (lambda x, y: y * np.cos(b) - x * np.sin(b) + dist, lambda x, y: x * np.sin(g) - y * np.cos(g) + dist)
    poly = [(-s1x / 2, -s1h / 2), (s1x / 2, -s1h / 2), (s1x / 2, s1h / 2), (-s1x / 2, s1h / 2)]
    for f in sides:
        out = []
        for k in range(len(poly)):
            a, c = poly[k], poly[(k + 1) % len(poly)]
            fa, fc = f(*a), f(*c)
            if fa >= 0:
                out.append(a)
            if (fa >= 0) != (fc >= 0):
                t = fa / (fa - fc)
                out.append((a[0] + t * (c[0] - a[0]), a[1] + t * (c[1] - a[1])))
        poly = out
        if not poly:
            return 0.0
    return abs(sum(poly[k][0] * poly[(k + 1) % len(poly)][1] - poly[k][1] * poly[(k + 1) % len(poly)][0]
                   for k in range(len(poly)))) / 2 / s1x / s1h


def _gd_pixels(level, gp, n_of, background=None):
    """Per frame of a Qz level (gid.pinhole_frames' frames), rows row_min..row_max: each pixel's 2θ (degrees, NaN
    outside the usable columns) and β as the code has them (the formula's checked against them, 1e-13 rad), the counts
    binned Ñ and their variance V (Background in counts: max(N, 0) and Ñ, or N − κB and N + κ²σ_B² on the pixels
    counted), the counts as measured N^m, and the weights W = n_k A(2θ_c) P(2θ, β) (Per-frame weights: n_k the record
    row's, A the footprint fraction, checked against its clip form to 1e-12), before the response. ``background``:
    (B, σ_B², κ per frame)."""
    from lss_core import pinhole as ph
    from lss_core.images import PIXEL_MM
    r0, r1 = gp.row_min, gp.row_max
    rows = np.arange(r0, r1 + 1)
    out = dict(theta=[], beta=[], n=[], v=[], nm=[], w=[], a=[])
    for k, f in enumerate(level):
        g, ncols = f.geom, f.counts.shape[1]
        tt, bb = ph.pixel_angles(g, rows, np.arange(ncols))
        mt, mb = _gd_angles(g, rows, np.arange(ncols))
        assert np.max(np.abs(mt - tt)) <= 1e-13 and np.max(np.abs(mb - bb)) <= 1e-13
        use = np.zeros(ncols, bool)
        use[ph.frame_columns(f, ncols)] = True
        theta = np.where(use[None, :], np.degrees(tt), np.nan)
        N = np.asarray(f.counts, float)[r0:r1 + 1]
        on = np.isfinite(theta)
        nm = np.where(on, np.clip(N, 0, None), 0.0)
        if background is None:
            n, v, a = nm, nm, nm
        else:
            B, VB, kappa = background
            n = np.where(on & (N >= 0), N - kappa[k] * B[r0:r1 + 1], 0.0)
            v = np.where(on & (N >= 0), N + kappa[k] ** 2 * VB[r0:r1 + 1], 0.0)
            a = np.where(on & (N >= 0), N + kappa[k] * np.abs(B[r0:r1 + 1]), 0.0)     # the size of Ñ's terms
        tc = g.dth + np.arctan((np.arange(ncols) - g.c0) * PIXEL_MM / g.d_pinhole)
        s1h, s1v, s4h, alpha, d_s, d_p = f.areainfo
        A = ph.area_fractions(s1h, s1v, s4h, PIXEL_MM, alpha, d_s, d_s - d_p, tc)
        clip = np.array([_gd_clip(s1h, s1v, s4h, PIXEL_MM, alpha, d_s, d_p, x) for x in tc[use]])
        assert np.max(np.abs(A[use] - clip)) <= 1e-12
        w = n_of[k] * A[None, :] * (1 - (np.sin(tt) * np.cos(bb)) ** 2)
        for key, x in zip(('theta', 'beta', 'n', 'v', 'nm', 'w', 'a'), (theta, np.degrees(bb), n, v, nm, w, a)):
            out[key].append(x)
    return {k: np.array(a) for k, a in out.items()}


def _gd_column_response(px, edges):
    """The response 'fit' as the Pinhole map step writes it: 20 alternations from R = 1, each R scaled to mean 1 over
    the columns with light (one scan)."""
    nb, ncols = len(edges) - 1, px['nm'].shape[2]
    idx = np.digitize(px['theta'], edges) - 1
    ok = np.isfinite(px['theta']) & (idx >= 0) & (idx < nb)
    col = np.broadcast_to(np.arange(ncols), px['nm'].shape)[ok]
    n, w, i = px['nm'][ok], px['w'][ok], idx[ok]
    num, sn, r = np.bincount(col, n, ncols), np.bincount(i, n, nb), np.ones(ncols)
    for _ in range(20):
        sw = np.bincount(i, w * r[col], nb)
        den = np.bincount(col, w * np.where(sw > 0, sn / np.where(sw > 0, sw, 1), 0.0)[i], ncols)
        r = np.where(den > 0, num / np.where(den > 0, den, 1), 1.0)
        r = r / r[den > 0].mean()
        r[den <= 0] = 1.0
    return np.broadcast_to(r, (len(px['w']), ncols))


def _gd_beam_response(levels_px, xs, scans, edges):
    """The response 'beam' with one light for the set as the Pinhole map step writes it: R(x) in 1 mm bins of the beam
    axis from the least x, 20 alternations from R = 1 with an S(2θ) per level and a scale per scan, R scaled to mean 1
    over its lit bins; (bin centres, R(x))."""
    th = np.concatenate([p['theta'] for p in levels_px])
    n, w = np.concatenate([p['nm'] for p in levels_px]), np.concatenate([p['w'] for p in levels_px])
    grp = np.concatenate([np.full(len(p['w']), k) for k, p in enumerate(levels_px)])
    x = np.concatenate(xs)
    nb = len(edges) - 1
    idx = np.digitize(th, edges) - 1
    fin = np.isfinite(x)
    x0 = np.nanmin(x[fin])
    xb = np.where(fin, np.floor((np.where(fin, x, x0) - x0)).astype(int), -1)
    nx = int(xb.max()) + 1
    xpix = np.broadcast_to(xb[:, None, :], n.shape)
    ok = np.isfinite(th) & (idx >= 0) & (idx < nb) & (xpix >= 0)
    i = np.broadcast_to(grp[:, None, None], n.shape)[ok] * nb + idx[ok]
    sc = np.broadcast_to(np.unique(scans, return_inverse=True)[1][:, None, None], n.shape)[ok]
    n, w, xp = n[ok], w[ok], xpix[ok]
    nscan, num, fs, r = np.bincount(sc, n), np.bincount(xp, n, nx), np.ones(sc.max() + 1), np.ones(nx)
    nbl = nb * (grp.max() + 1)
    for _ in range(20):
        sn, sw = np.bincount(i, n, nbl), np.bincount(i, w * r[xp] * fs[sc], nbl)
        s = np.where(sw > 0, sn / np.where(sw > 0, sw, 1), 0.0)
        fs = nscan / np.maximum(np.bincount(sc, w * r[xp] * s[i]), 1e-300)
        fs = fs / fs[0]
        den = np.bincount(xp, w * fs[sc] * s[i], nx)
        r = np.where(den > 0, num / np.where(den > 0, den, 1), 0.0)
        r = r / r[den > 0].mean()
    return x0 + np.arange(nx) + 0.5, r


def _gd_cells(px, r, edges, level0, info, check=True):
    """A level's cells as the Pinhole map step writes them, on its kept β rows: ΣÑ, ΣW (the response applied), ΣV
    and Σ W (2θ − c_b), the β bins one row (p / D_v) wide from the least β of the usable pixels; each checked against
    the map's own (the level info), to 1e-12 of the sum of the magnitudes (``check``)."""
    import math
    from lss_core.images import PIXEL_MM
    g0 = level0.geom
    w = px['w'] * r[:, None, :]
    th, fin = px['theta'], np.isfinite(px['theta'])
    bstep = math.degrees(PIXEL_MM / (g0.d_sample + g0.g_l3 * (1 / math.cos(g0.beta0) - 1)))
    bl, bh = np.nanmin(np.where(fin, px['beta'], np.nan)), np.nanmax(np.where(fin, px['beta'], np.nan))
    bedges = bl - bstep / 2 + bstep * np.arange(int(math.ceil((bh - bl) / bstep)) + 2)
    assert np.allclose(bedges, info['beta_edges'], rtol=0, atol=1e-12)
    nb, nbb = len(edges) - 1, len(bedges) - 1
    i, j = np.digitize(th, edges) - 1, np.digitize(px['beta'], bedges) - 1
    ok = fin & (i >= 0) & (i < nb) & (j >= 0) & (j < nbb)
    flat = (i * nbb + j)[ok]
    centres = 0.5 * (edges[1:] + edges[:-1])
    rel = np.where(fin, th - centres[np.clip(i, 0, nb - 1)], 0.0)
    bc = 0.5 * (bedges[1:] + bedges[:-1])
    kb = np.array([int(np.argmin(np.abs(bc - b))) for b in info['beta']])
    assert np.allclose(bc[kb], info['beta'], rtol=0, atol=1e-12)

    def cell(a):
        return np.bincount(flat, a[ok], nb * nbb).reshape(nb, nbb)[:, kb]
    got = dict(n=cell(px['n']), w=cell(w), v=cell(px['v']), o=cell(w * rel), a=cell(px['a']))
    if not check:
        return got
    for key, mine, size in (('all_counts', got['n'], got['a']), ('all_weights', got['w'], got['w']),
                            ('all_offset_weights', got['o'], cell(np.abs(w * rel)))):
        _same(info[key], mine, size + 1e-300)
    if info.get('all_var') is not None:
        _same(info['all_var'], got['v'], got['v'] + 1e-300)
    return got


def _gd_joined(res, cells):
    """The map and its σ as the Pinhole map step writes them, from the levels' cells: the levels' rows rebinned to one
    β grid (the largest row step), W of level ℓ over its factor λ_ℓ, I = M̄ ΣÑ/ΣW on the 2θ bins every level keeps,
    each interior cell moved to its bin's centre, σ² = counting² + one count² + join² (the join part the second
    level's share of the cell's weight times σ_λ/λ, as with one scan per level)."""
    import math
    from lss_core import gid as gidmod
    infos = res.info['levels']
    ji = res.info['join']
    lam = [ji['factors'].get(gidmod.LEVEL_NAMES[k], (1.0, 0.0)) for k in range(len(infos))]     # one level: none
    edges = np.asarray(infos[0]['edges'])
    nb = len(edges) - 1
    bstep = max(float(np.max(np.abs(np.diff(lv['beta'])))) for lv in infos)
    bl, bh = min(float(lv['beta'].min()) for lv in infos), max(float(lv['beta'].max()) for lv in infos)
    bedges = bl - bstep / 2 + bstep * np.arange(int(math.ceil((bh - bl) / bstep)) + 2)
    reb = []
    for lv, c in zip(infos, cells):
        j = np.clip(np.digitize(lv['beta'], bedges) - 1, 0, len(bedges) - 2)
        out = {k: np.zeros((nb, len(bedges) - 1)) for k in c}
        for r_ in range(len(j)):
            for k in c:
                out[k][lv['keep'], j[r_]] += c[k][lv['keep'], r_]
        reb.append(out)
    nc, vc, ac = sum(r_['n'] for r_ in reb), sum(r_['v'] for r_ in reb), sum(r_['a'] for r_ in reb)
    wc = sum(r_['w'] / l[0] for r_, l in zip(reb, lam))
    oc = sum(r_['o'] / l[0] for r_, l in zip(reb, lam))
    sel = np.logical_and.reduce([lv['keep'] for lv in infos])
    rows = (wc[sel] > 0).any(axis=0)
    m = float(np.mean([lv['mean_monitor'] for lv in infos]))

    def on(a):
        return a[sel][:, rows]
    with np.errstate(invalid='ignore', divide='ignore'):
        I = on(np.where(wc > 0, nc / wc, np.nan)) * m
        size = on(np.where(wc > 0, ac / wc, np.nan)) * m          # the value's terms' size: Ñ may be a difference
        o = on(np.where(wc > 0, oc / wc, 0.0))
        x = (0.5 * (edges[:-1] + edges[1:]))[sel][:, None] + o
        moved, scale = I.copy(), size.copy()
        moved[1:-1] = I[1:-1] - o[1:-1] * (I[2:] - I[:-2]) / (x[2:] - x[:-2])
        scale[1:-1] = size[1:-1] + np.abs(o[1:-1] * (size[2:] + size[:-2]) / (x[2:] - x[:-2]))
        moved = np.where(np.isfinite(moved), moved, I)
        ratio = np.where(np.isfinite(moved) & (I != 0), moved / I, 1.0)
        counting = on(np.sqrt(vc) / wc) * m
        one = on(np.where(vc < 3.5, 1.0 / wc, 0.0)) * m
        share = on(np.where(wc > 0, reb[-1]['w'] / lam[-1][0] / wc, 0.0)) if len(infos) > 1 else 0.0
    join = I * share * (lam[-1][1] / lam[-1][0] if len(infos) > 1 else 0.0)
    sigma = np.sqrt(counting ** 2 + one ** 2 + (join * ratio) ** 2)
    _same(res.data.T, moved, scale)
    _same(res.err.T, sigma, sigma)
    return dict(reb=reb, nc=nc, wc=wc, I=I)


def _gd_level_keys(frames, gp):
    """The (scan, point) of each frame of each Qz level, in gid.pinhole_frames' order (the frames' Qz rounded to
    qz_decimals, levels by Qz, frames in their order)."""
    groups = {}
    for f in frames:
        groups.setdefault(float(format(f.qz, '.%df' % gp.qz_decimals)), []).append((int(f.scan), f.point))
    return [groups[q] for q in sorted(groups)]


def _gd_check_map(res, frames, background=None):
    """The map ``res`` rebuilt from its frames' pixels through the GID steps' formulas: each level's cells, the response
    ('fit', or 'beam' with one light for the set), the levels joined at the recorded factors, the map on the bins'
    centres and its σ, each to 1e-12; n_k each frame's record row's. ``background``: (B, σ_B², {(scan, point): κ})."""
    from lss_core import gid as gidmod, pinhole as ph
    gp = res.params
    byqz = gidmod.pinhole_frames(frames, gp)
    keys = _gd_level_keys(frames, gp)
    edges = np.asarray(res.info['levels'][0]['edges'])
    n_of = {(r.scan, r.point): r.n for r in res.provenance.rows}
    pxs = [_gd_pixels(lv, gp, [n_of[k] for k in ks], None if background is None else
                      (background[0], background[1], [background[2][k] for k in ks])) for lv, ks in zip(byqz, keys)]
    if gp.response == 'fit':
        resp = [_gd_column_response(px, edges) for px in pxs]
        for r_, lv in zip(resp, res.info['levels']):
            assert np.allclose(lv['response'], r_[0], rtol=1e-12, atol=0)
    else:
        assert gp.response == 'beam' and gp.beam_levels == 'shared'
        xs = [np.where(np.isfinite(px['theta']).any(axis=1), ph.source_positions(lv, lv[0].counts.shape[1]), np.nan)
              for lv, px in zip(byqz, pxs)]
        centres, light = _gd_beam_response(pxs, xs, [f.scan for lv in byqz for f in lv], edges)
        beam = res.info['levels'][0]['beam']
        assert beam['shared'] and np.allclose(beam['x_mm'], centres, rtol=0, atol=1e-12)
        assert np.allclose(beam['response'], light, rtol=1e-12, atol=0)
        step = centres[1] - centres[0]
        resp = []
        for x in xs:
            fin = np.isfinite(x)
            xb = np.where(fin, np.floor((np.where(fin, x, 0.0) - (centres[0] - step / 2)) / step), -1).astype(int)
            inside = (xb >= 0) & (xb < len(light))
            resp.append(np.where(inside, light[np.clip(xb, 0, len(light) - 1)], 1.0))
    cells = [_gd_cells(px, r_, edges, lv[0], info) for px, r_, lv, info in zip(pxs, resp, byqz, res.info['levels'])]
    return _gd_joined(res, cells), pxs, resp


GD_FIT = dict(response='fit', distance='header')                     # the map as before #483: fast, no calibration
GD_BEAM = dict(response='beam', beam_levels='shared', pinhole_distance_mm=265.9)     # the defaults' response, typed D_p


@needs_nx
@pytest.mark.parametrize('settings', [GD_FIT, GD_BEAM], ids=['fit at the header', 'beam at a typed distance'])
def test_a_gid_map_is_its_pixels_binned(settings):
    """The Per-frame weights and Pinhole map steps on NX scans 11 + 12 (two Qz levels, one scan each; the absorbers
    out, the gain on): each level's cells are its pixels' counts and weights summed, W = n_k A(2θ_c) P(2θ, β) R, the
    pixels' (2θ, β) from IMG_COO_CONV's transform (to 1e-13 rad), A the footprint fraction (its clip form to 1e-12),
    R the response re-fitted by the written alternation ('fit': one factor per column; 'beam': one light R(x) for the
    set, its bins of the beam axis), n_k the record's; the map is M̄ ΣÑ / Σ (W/λ) over the levels at the recorded
    λ, each interior cell moved to its bin's centre by its pixels' W-weighted 2θ, and σ² = counting² + one count² +
    join². To 1e-12 of the size of the sums (measured 5e-16)."""
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    res = exp.gid([11, 12], params=dict(settings), pre=P())
    frames, _ = exp.gid_frames([11, 12], pre=P())
    joined, pxs, _ = _gd_check_map(res, frames)
    assert len(pxs) == 2 and res.info['join']['factors']['middle Qz'][0] > 1.05
    assert np.isfinite(joined['I']).sum() > 50000


@needs_nx
def test_a_gid_level_join_is_its_likelihood_root():
    """The Pinhole map's level join on NX 11 + 12 ('fit' at the header): at the recorded factor λ̂ the binomial score
    Σ_β (N_a/λ − (N_a + N_ℓ) W_a/(λ W_a + W_ℓ)) is zero, each β bin of the overlap entering with the equal-weight mean
    of its common cells (W^e = m²/Σ 1/ΣW, N^e = W^e/m Σ ΣN/ΣW), to 1e-12 of the size of its terms (brentq's
    tolerance, measured 2e-15), and σ_λ is the curvature's, (Σ N_a/λ² − (N_a + N_ℓ) W_a²/(λ W_a + W_ℓ)²)^(−1/2),
    to 1e-12."""
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    res = exp.gid([11, 12], params=dict(GD_FIT), pre=P())
    frames, _ = exp.gid_frames([11, 12], pre=P())
    joined, _, _ = _gd_check_map(res, frames)
    (a, b), infos = joined['reb'], res.info['levels']
    cells = (infos[0]['keep'] & infos[1]['keep'])[:, None] & (a['w'] > 0) & (b['w'] > 0)
    m = cells.sum(axis=0)

    def effective(part):
        with np.errstate(invalid='ignore', divide='ignore'):
            W = m ** 2 / np.where(cells, 1.0 / np.where(cells, part['w'], 1.0), 0.0).sum(axis=0)
            N = W / np.maximum(m, 1) * np.where(cells, part['n'] / np.where(cells, part['w'], 1.0), 0.0).sum(axis=0)
        return N, W
    (Na, Wa), (Nb, Wb) = effective(a), effective(b)
    use = (m > 0) & np.isfinite(Wa) & np.isfinite(Wb) & (Na + Nb > 0) & (Wa > 0) & (Wb > 0)
    Na, Wa, Nb, Wb = Na[use], Wa[use], Nb[use], Wb[use]
    lam, err = res.info['join']['factors']['middle Qz']
    split = (Na + Nb) * Wa / (lam * Wa + Wb)
    assert use.sum() > 10 and abs(np.sum(Na / lam - split)) <= 1e-12 * np.sum(Na / lam + split)
    curv = np.sum(Na / lam ** 2 - (Na + Nb) * Wa ** 2 / (lam * Wa + Wb) ** 2)
    assert err == pytest.approx(curv ** -0.5, rel=1e-12)


def test_a_gid_scan_join_is_its_likelihood_root(tmp_path):
    """The Pinhole map's scan join within a level (a synthetic set, tests/synthetic/gid_pinhole: one level of two
    scans over overlapping Det_Th, the second at 0.8 of the first's scale, Poisson counts; response 'none'): at the
    recorded factor f̂ the binomial score Σ_b (N_a/f − (N_a + N_s) W_a/(f W_a + W_s)) over the 2θ bins both scans
    have, their rows summed, is zero (1e-12 of its terms), σ_f is the curvature's (1e-12), the level's weights are
    the first scan's plus the second's over f̂, and the scans' part of a cell's relative error is the second scan's
    share of its weight times σ_f/f̂ (1e-12)."""
    from synthetic import gid_pinhole as gsyn
    from lss_core import gid as gidmod
    from lss_core.experiment import Experiment
    spec, truth = gsyn.make_set(str(tmp_path), levels=1, scans_per_level=2, points=11, dth=(15.0, 17.0), seed=1,
                                scan_scales=[1.0, 0.8])
    exp = Experiment(spec)
    pre = P(absorbers=False, gain=False, gain_monp=False)
    res = exp.gid(truth.scan_numbers(), params=dict(response='none', distance='header'), pre=pre)
    frames, _ = exp.gid_frames(truth.scan_numbers(), pre=pre)
    gp, info = res.params, res.info['levels'][0]
    (level,), (keys,) = gidmod.pinhole_frames(frames, gp), _gd_level_keys(frames, gp)
    n_of = {(r.scan, r.point): r.n for r in res.provenance.rows}
    px = _gd_pixels(level, gp, [n_of[k] for k in keys])
    edges = np.asarray(info['edges'])
    nb = len(edges) - 1
    s1, s2 = truth.scan_numbers()
    f, err = info['factors'][s2]
    one = np.ones((len(level), px['w'].shape[2]))
    prof = {}
    for s in (s1, s2):
        sel = np.array([k[0] == s for k in keys])
        part = {k: v[sel] for k, v in px.items()}
        i = np.digitize(part['theta'], edges) - 1
        ok = np.isfinite(part['theta']) & (i >= 0) & (i < nb)
        prof[s] = (np.bincount(i[ok], part['n'][ok], nb), np.bincount(i[ok], part['w'][ok], nb))
    (Na, Wa), (Ns, Ws) = prof[s1], prof[s2]
    ok = (Wa > 0) & (Ws > 0) & (Na > 0) & (Ns > 0)
    Na, Wa, Ns, Ws = Na[ok], Wa[ok], Ns[ok], Ws[ok]
    split = (Na + Ns) * Wa / (f * Wa + Ws)
    assert ok.sum() > 20 and abs(np.sum(Na / f - split)) <= 1e-12 * np.sum(Na / f + split)
    assert err == pytest.approx(np.sum(Na / f ** 2 - (Na + Ns) * Wa ** 2 / (f * Wa + Ws) ** 2) ** -0.5, rel=1e-12)
    assert 1.15 < f < 1.35                                # the truth: 1 / 0.8
    scaled = np.where(np.array([k[0] == s2 for k in keys])[:, None], 1.0 / f, 1.0) * one
    cells = _gd_cells(px, scaled, edges, level[0], info)
    in_s2 = np.array([k[0] == s2 for k in keys])[:, None, None]
    second = _gd_cells(dict(px, w=np.where(in_s2, px['w'], 0.0)), scaled, edges, level[0], info, check=False)
    with np.errstate(invalid='ignore', divide='ignore'):
        rel = second['w'] / cells['w'] * err / f
    assert np.allclose(info['scan_join_rel'][info['keep']], rel[info['keep']], rtol=1e-12, atol=1e-15)


@needs_nx
def test_a_gid_background_is_taken_out_in_counts():
    """The Frame scale and Background in counts steps on NX 11 + 12 with scan 12's frames 0 and 1 as the background at
    f = 0.5 (the absorbers out, the gain on): each frame's scale is A(n_k) g_k and its n M_k / s_k (1e-12); B is the
    background frames' counts each over its n, averaged, σ_B² their σ² over n², averaged over K²; each frame bins
    N − κB with the variance N + κ²σ_B² on the pixels counted, κ = f M / (A(n) g), while the response is fitted to
    the counts as measured; the cells, the map and its σ follow, to 1e-12 (measured 5e-16)."""
    from lss_core import absorbers
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    fac = 0.5
    res = exp.gid([11, 12], params=dict(GD_FIT), background={12: [0, 1]}, background_factor=fac, pre=P())
    part, back = res.provenance.parts
    assert back.reduction == 'background' and back.background_factor == fac
    kappa = {}
    for r in part.rows:
        A = float(absorbers.attenuation(exp.absorber_model(r.scan, True), r.absorber))
        g = float(exp._scan_gain(r.scan, P()))
        assert A > 50 and r.scale == pytest.approx(A * g, rel=1e-12) and r.n == pytest.approx(r.divisor / (A * g),
                                                                                              rel=1e-12)
        kappa[(r.scan, r.point)] = fac * r.divisor / (A * g)
    counts = _frame_counts(exp, 12)
    K = len(back.rows)
    B = sum(counts[r.point][0] / r.n for r in back.rows) / K
    VB = sum(counts[r.point][1] ** 2 / r.n ** 2 for r in back.rows) / K ** 2
    frames, _ = exp.gid_frames([11, 12], pre=P())
    res.provenance = part                              # the frames' rows (n_k) for the check
    _, pxs, _ = _gd_check_map(res, frames, (B, VB, kappa))
    assert any(np.any(px['n'] < 0) for px in pxs)      # not clipped: a cell with no signal averages to zero


@needs_nx
def test_the_gid_raw_view_is_a_frame_over_its_divisor():
    """The Raw data view (NX scan 11, two frames, the absorbers out, the gain on): the image is N / M × g × A(n) pixel
    by pixel (1e-12), on its pixels' corners' 2θ and β from the written transform at the header's distance (1e-12
    degrees)."""
    from lss_core import absorbers
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    views = exp.gid_views([11], pre=P())
    counts = _frame_counts(exp, 11)
    for view in (views[0], views[20]):
        img, tth, beta = exp.gid_view_image(view, pre=P())
        N = counts[view.point][0]
        A = float(absorbers.attenuation(exp.absorber_model(11, True), int(view.absorber)))
        g = float(exp._scan_gain(11, P()))
        _same(img, N / view.monitor * g * A, np.abs(N) / view.monitor * g * A)
        nrows, ncols = img.shape
        t, b = _gd_angles(view.geom, np.arange(-0.5, nrows), np.arange(-0.5, ncols))
        assert view.distance_mm == 271.0
        assert np.max(np.abs(np.degrees(t) - tth)) <= 1e-12 and np.max(np.abs(np.degrees(b) - beta)) <= 1e-12


def _gd_block_sigma(parts, blk, axis):
    """A band's σ as the Cuts and rods step writes it: √(Σ c² + (Σ j)² + φ²), φ one count once (the largest υ among
    its nodes where their counting variance Σ (c/υ)² is below 3.5; a band of one row: that row's floor)."""
    c, j, u, floor = (parts[k][blk] for k in ('counting', 'join', 'one_count', 'floor'))
    if c.shape[axis] == 1:
        phi = np.take(np.nan_to_num(floor), 0, axis=axis)
    else:
        ok = np.isfinite(u) & (u > 0) & np.isfinite(c)
        var = np.where(ok, (c / np.where(ok, u, 1.0)) ** 2, 0.0)
        phi = np.where(var.sum(axis=axis) < 3.5, np.where(ok, u, 0.0).max(axis=axis, initial=0.0), 0.0)
    return np.sqrt(np.sum(c ** 2, axis=axis) + np.sum(j, axis=axis) ** 2 + phi ** 2)


@needs_nx
def test_a_gid_cut_is_its_q_map_band_summed():
    """The Cuts and rods step on NX 11 + 12 ('fit' at the header; two levels, so the join part is there): the Q grid
    is the first row's Qxy inside the last row's range and the rows' Qz, from Q_xy = k0 √(cos²α_t + cos²β −
    2 cos α_t cos β cos 2θ) and Q_z = k0 (sin α_t + sin β) (1e-12); each node of the map, of its σ and of σ's parts is
    the barycentric interpolation in the Delaunay triangle of the cells' (Q_xy, Q_z) it falls in, NaN where a corner
    is (1e-11 of the neighbouring cells' size: the nodes' Q, about 1 Å⁻¹, are some 500 times the triangles' size, and
    their barycentric coordinates keep that rounding, measured 1.2e-12; on an edge scipy may take the neighbouring
    triangle); a Qz band summed along Qxy from its first row at or above the band's start up to, not including, its
    last at or below the end, and a Qxy band along Qz, with σ² = Σ c² + (Σ j)² + φ², one row keeping its own floor
    (measured equal)."""
    from scipy.ndimage import maximum_filter
    from scipy.spatial import Delaunay
    from lss_core import gid as gidmod
    from lss_core.experiment import Experiment
    res = Experiment(SPEC).gid([11, 12], params=dict(GD_FIT), pre=P())
    q = res.products('Q')
    k0, a, tt, beta = 2 * np.pi / res.wavelength, res.alpha, np.radians(res.x), np.radians(res.y)
    qxy = k0 * np.sqrt(np.cos(a) ** 2 + np.cos(beta) ** 2 - 2 * np.cos(a) * np.cos(beta) * np.cos(tt))
    qz = k0 * (np.sin(a) + np.sin(beta))
    inner = (qxy[0] < qxy[-1][-1]) & (qxy[0] > qxy[-1][0])
    assert np.allclose(q['x'][0], qxy[0][inner], rtol=1e-12, atol=0) and np.allclose(q['y'][:, 0], qz[:, 0], rtol=1e-12,
                                                                                      atol=0)
    tri = Delaunay(np.column_stack([qxy.ravel(), qz.ravel()]))
    nodes = np.column_stack([q['x'].ravel(), q['y'].ravel()])
    simplex = tri.find_simplex(nodes)
    assert np.all(simplex >= 0)
    T = tri.transform[simplex]
    d0, d1 = nodes[:, 0] - T[:, 2, 0], nodes[:, 1] - T[:, 2, 1]
    b0, b1 = T[:, 0, 0] * d0 + T[:, 0, 1] * d1, T[:, 1, 0] * d0 + T[:, 1, 1] * d1
    corners = tri.simplices[simplex]
    cells = [(res.data, q['data']), (res.err, q['err'])] + list(zip(gidmod.error_parts(res.info['join'], res.data.shape),
                                                                  (q['err_parts'][k] for k in ('counting', 'join',
                                                                                               'one_count'))))
    for angles, grid in cells:
        v = angles.ravel()[corners]
        want = v[:, 0] * b0 + v[:, 1] * b1 + v[:, 2] * (1.0 - b0 - b1)
        assert np.array_equal(np.isnan(want), np.isnan(grid.ravel()))
        near = maximum_filter(np.nan_to_num(np.abs(angles)), size=3).ravel()[corners].max(axis=1)
        _same(grid.ravel(), want, near + 1e-300, rtol=1e-11)
    rows, cols = q['y'][:, 0], q['x'][0]
    bands = [('Q H', (0.5 * (rows[99] + rows[100]), 0.5 * (rows[300] + rows[301])), 100, 300),
             ('Q H', (rows[400], rows[401]), 400, 401), ('Q V', (cols[10], cols[20]), 10, 20)]
    for direction, rng, first, stop in bands:
        got = res.cut(direction, rng)
        along = direction == 'Q H'
        blk = np.s_[first:stop, :] if along else np.s_[:, first:stop]
        axis = 0 if along else 1
        assert np.array_equal(got[:, 0], cols if along else rows)
        want, size = q['data'][blk].sum(axis=axis), np.abs(q['data'][blk]).sum(axis=axis)
        ok = np.isfinite(want)
        assert ok.sum() > 40 and np.all(np.abs(got[ok, 1] - want[ok]) <= 1e-12 * size[ok])
        sigma = _gd_block_sigma(q['err_parts'], blk, axis)
        assert np.allclose(got[:, 2], sigma, rtol=1e-12, atol=0, equal_nan=True) and np.isfinite(sigma).sum() > 40
    assert np.nanmax(q['err_parts']['join']) > 0


@needs_nx
def test_a_gid_cut_s_peak_errors_are_its_covariance_and_the_distance_s():
    """The Cuts and rods step's peak fit and the distance's part of a centre, on NX scan 11's map ('fit' at the header,
    one level): a Gaussian on a line through the Qxy cut over Qz 0 to 0.1 (its peak at 1.467 Å⁻¹, χ²/ν 15) has each
    error √ of the diagonal of (Jᵀ S⁻² J)⁻¹ from the model's derivatives, not scaled by √(χ²/ν) (1e-12); each bin's
    ∂2θ/∂D_p is its kept cells' pixels' central differences (± 0.5 mm, at the middle row) weighted by W (1e-10 of
    itself: a difference of two angles 1e-5 rad apart keeps their rounding, measured 8e-12); a centre's distance σ is
    |k0² cos α_t cos β sin 2θ / Q_xy| |∂2θ/∂D_p| σ_D at the band's middle β (1e-12, measured equal), and none where
    the distance is the header's."""
    import dataclasses
    from lss_core import gid as gidmod
    from lss_core.experiment import Experiment
    from lss_core.fitcore import peaks
    exp = Experiment(SPEC)
    res = exp.gid([11], params=dict(GD_FIT), pre=P())
    frames, _ = exp.gid_frames([11], pre=P())
    _joined, pxs, resp = _gd_check_map(res, frames)
    band = (0.0, 0.1)
    fit = res.fit_cut('Q H', band, peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1))[0]
    x, y, s = res.cut('Q H', band).T
    s = peaks.noise_sigma(y, s)
    use = (x >= fit.window[0]) & (x <= fit.window[1]) & np.isfinite(y) & np.isfinite(s)
    x, y, s = x[use], y[use], s[use]
    pk = fit.peaks[0]
    h, c, w = pk.height, pk.centre, pk.fwhm
    u = (x - fit.x0) / fit.xs
    prof = np.exp(-4 * np.log(2) * (x - c) ** 2 / w ** 2)
    F = h * prof + fit.background[0] + fit.background[1] * u
    assert np.sum(((y - F) / s) ** 2) / (len(x) - 5) == pytest.approx(fit.chi2_dof, rel=1e-12) and fit.chi2_dof > 5
    J = np.column_stack([prof, h * prof * 8 * np.log(2) * (x - c) / w ** 2, h * prof * 8 * np.log(2) * (x - c) ** 2 /
                         w ** 3, np.ones_like(x), u])
    err = np.sqrt(np.diag(np.linalg.inv((J / s[:, None] ** 2).T @ J)))
    assert np.allclose(err[:3], [pk.height_err, pk.centre_err, pk.fwhm_err], rtol=1e-12, atol=0)
    assert 1.46 < c < 1.475
    gp, info = res.params, res.info['levels'][0]
    edges = np.asarray(info['edges'])
    nb = len(edges) - 1
    bedges = np.asarray(info['beta_edges'])
    bc = 0.5 * (bedges[1:] + bedges[:-1])
    keep_b = np.zeros(len(bc), bool)
    keep_b[[int(np.argmin(np.abs(bc - b))) for b in info['beta']]] = True
    num, den = np.zeros(nb), np.zeros(nb)
    middle = 0.5 * (gp.row_min + gp.row_max)
    (level,), (px,), (r_,) = gidmod.pinhole_frames(frames, gp), pxs, resp
    i, j = np.digitize(px['theta'], edges) - 1, np.digitize(px['beta'], bedges) - 1
    ok = np.isfinite(px['theta']) & (i >= 0) & (i < nb) & (j >= 0) & (j < len(bc))
    ok &= keep_b[np.clip(j, 0, len(bc) - 1)] & info['keep'][np.clip(i, 0, nb - 1)]
    for k, f in enumerate(level):
        cols = np.arange(f.counts.shape[1])
        up, down = (dataclasses.replace(f.geom, d_pinhole=f.geom.d_pinhole + d) for d in (0.5, -0.5))
        delta = np.degrees(_gd_angles(up, [middle], cols)[0][0] - _gd_angles(down, [middle], cols)[0][0]) / 1.0
        wk = (px['w'][k] * r_[k][None, :])[ok[k]]
        np.add.at(num, i[k][ok[k]], wk * np.broadcast_to(delta, ok[k].shape)[ok[k]])
        np.add.at(den, i[k][ok[k]], wk)
    per = res.info['join']['two_theta_per_mm']
    at = np.clip(np.digitize(per['two_theta_deg'], edges) - 1, 0, nb - 1)
    assert np.allclose(per['per_mm'], num[at] / den[at], rtol=1e-10, atol=0) and len(at) > 100
    beta = gidmod.cut_beta(band, res.alpha, res.wavelength)
    k0, ca, cb = 2 * np.pi / res.wavelength, np.cos(res.alpha), np.cos(np.radians(beta))
    t = np.degrees(np.arccos((ca ** 2 + cb ** 2 - (c / k0) ** 2) / (2 * ca * cb)))
    want = abs(k0 ** 2 * ca * cb * np.sin(np.radians(t)) / c * np.radians(np.interp(t, per['two_theta_deg'],
                                                                                    per['per_mm']))) * 1.2
    got = gidmod.centre_distance_error(res.info['join'], c, 'Q', res.alpha, res.wavelength, beta, error_mm=1.2)
    assert got == pytest.approx(want, rel=1e-12) and got > 0
    assert res.cut_distance_errors('Q H', band, [fit]) is None          # the header's distance: no error known


def test_a_gid_distance_is_calibrated_from_its_single_frames(tmp_path, monkeypatch):
    """The Pinhole map's distance calibration on a synthetic set with a known distance (tests/synthetic/gid_pinhole:
    one level of 11 frames over Det_Th 14.6-16.4°, drawn at 271 mm under NX's narrow beam, the header saying 276 mm;
    seed 1): the map is made at the calibration's distance (its bins one column, p/D̂, wide), which is the vertex of
    the least-squares parabola through the five grid points about the least χ²_ν (1e-12; measured 1e-14), its error
    √(χ²_ν,min / (b₂ (K − 1))), the χ² scaled to 1 per degree of freedom (1e-9: its b₀ − b₁²/(4b₂) cancels, and the
    rounding of two least-squares solutions differs between machines; measured 5e-13 here, 5e-11 on CI); the least grid
    point's χ²_ν and centre are the single frames' weighted χ² about their weighted mean (1e-12; measured equal); a
    frame's centre is the fit of the written (x, y, e) at the distance, the light divided out, and its error the
    covariance's times √(χ²/ν) of its fit (1e-10: curve_fit's Jacobian against the model's at the reported θ,
    measured 2.4e-12); and the distance found is the truth within 3σ (measured 271.44 ± 0.42 mm), the header ten σ
    off."""
    import dataclasses
    import math
    from synthetic import gid_pinhole as gsyn
    from lss_core import gid as gidmod, pinhole as ph
    from lss_core.experiment import Experiment
    from lss_core.fitcore import peaks
    from lss_core.images import PIXEL_MM
    spec, truth = gsyn.make_set(str(tmp_path), levels=1, points=11, dth=(14.6, 16.4), seed=1, header_dp=276.0,
                                beam=gsyn.NX_BEAM)
    exp = Experiment(spec)
    made, calibrate = [], ph.calibrate_distance

    def spy(level, *a, **k):                           # the lights and calibrations the set's distance took
        c = calibrate(level, *a, **k)
        made.append((k.get('light'), c))
        return c
    monkeypatch.setattr(ph, 'calibrate_distance', spy)
    monkeypatch.setattr(gidmod, '_DISTANCE_CACHE', {})
    res = exp.gid(truth.scan_numbers())
    light, c = made[-1]
    d = res.info['join']['distance']
    assert d['source'] == 'calibrated' and d['distance_mm'] == c.distance_mm and d['error_mm'] == c.error_mm
    assert len(made) == 2 and c.reliable and c.light        # the light fitted again at the first calibration's D
    assert np.allclose(np.diff(res.info['levels'][0]['edges']), math.degrees(PIXEL_MM / c.distance_mm), rtol=1e-12,
                       atol=0)
    scan = c.scan
    k = int(np.argmin(scan[:, 3]))
    lo, hi = max(k - 2, 0), min(k + 3, len(scan))
    D0 = scan[k, 0]
    b2, b1, b0 = np.linalg.lstsq(np.column_stack([(scan[lo:hi, 0] - D0) ** 2, scan[lo:hi, 0] - D0, np.ones(hi - lo)]),
                                 scan[lo:hi, 3], rcond=None)[0]
    assert c.distance_mm == pytest.approx(D0 - b1 / (2 * b2), rel=1e-12)
    # b0 − b1²/(4 b2) cancels, so the two least-squares solutions' rounding shows: 5e-13 here, 5e-11 on CI's BLAS
    assert c.error_mm == pytest.approx(math.sqrt((b0 - b1 ** 2 / (4 * b2)) / (b2 * (scan[k, 1] - 1))), rel=1e-9)
    frames, _ = exp.gid_frames(truth.scan_numbers())
    level = gidmod.pinhole_frames(gidmod.measured_frames(frames), dataclasses.replace(res.params,
                                                                                       pinhole_distance_mm=0.0))[0]
    assert level[0].geom.d_pinhole == 276.0
    single = ph.single_frame_peaks(level, c.peak_deg, c.half_deg, c.rows, scan[k, 0], light)
    w = 1 / single[:, 2] ** 2
    mean = np.sum(w * single[:, 1]) / w.sum()
    assert len(single) == scan[k, 1] and mean == pytest.approx(scan[k, 2], rel=1e-12)
    assert np.sum(w * (single[:, 1] - mean) ** 2) / (len(single) - 1) == pytest.approx(scan[k, 3], rel=1e-12)
    at = ph.single_frame_peaks(level, c.peak_deg, c.half_deg, c.rows, c.distance_mm, light)
    (r0, r1), half, nrow, checked = c.rows, c.half_deg, c.rows[1] - c.rows[0] + 1, 0
    for kf, f in enumerate(level):
        row = at[at[:, 0] == math.degrees(f.geom.dth)]
        if not len(row):
            continue
        g = dataclasses.replace(f.geom, d_pinhole=float(c.distance_mm))
        cols = ph.frame_columns(dataclasses.replace(f, geom=g), f.counts.shape[1])
        x = np.degrees(_gd_angles(g, np.arange(r0, r1 + 1), cols)[0]).mean(axis=0)
        n = np.clip(np.asarray(f.counts, float)[r0:r1 + 1][:, cols], 0, None).sum(axis=0)
        lt = np.asarray(light[kf], float)[cols]
        lit = np.isfinite(lt) & (lt >= 0.05)
        x, n, lt = x[lit], n[lit], lt[lit]
        ok = np.abs(x - c.peak_deg) <= half
        x, y, e = x[ok], n[ok] / f.monitor / nrow / lt[ok], np.sqrt(np.maximum(n[ok], 1)) / f.monitor / nrow / lt[ok]
        fit = peaks.fit(x, y, e, peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1,
                                                  centres=(float(x[np.argmax(y)]),), window=2 * half),
                        scale_by_misfit=True)
        p = fit.peaks[0]
        assert p.centre == row[0, 1] and p.centre_err == row[0, 2]
        sel = (x >= fit.window[0]) & (x <= fit.window[1])
        xx, yy, ee = x[sel], y[sel], e[sel]
        u = (xx - fit.x0) / fit.xs
        prof = np.exp(-4 * np.log(2) * (xx - p.centre) ** 2 / p.fwhm ** 2)
        F = p.height * prof + fit.background[0] + fit.background[1] * u
        misfit = np.sum(((yy - F) / ee) ** 2) / (len(xx) - 5)
        J = np.column_stack([prof, p.height * prof * 8 * np.log(2) * (xx - p.centre) / p.fwhm ** 2,
                             p.height * prof * 8 * np.log(2) * (xx - p.centre) ** 2 / p.fwhm ** 3, np.ones_like(xx), u])
        cov = np.linalg.inv((J / ee[:, None] ** 2).T @ J)
        assert p.centre_err == pytest.approx(math.sqrt(cov[1, 1] * misfit), rel=1e-10) and abs(misfit - 1) > 1e-3
        checked += 1
    assert checked >= 5
    assert abs(c.distance_mm - 271.0) < 3 * c.error_mm and abs(c.header_mm - c.distance_mm) > 10 * c.error_mm


def test_a_gid_map_s_record_keeps_the_distance_it_was_made_at(tmp_path, monkeypatch):
    """#969 item 24: a pinhole map's provenance keeps the S4–detector distance the map was made at (its ``results``,
    since version 4 of the record), and the Pinhole map's formula writes it. On the synthetic set of I77 (one level of
    11 frames drawn at 271 mm, the header 276 mm; seed 1): calibrated, the record's value and error are the map's
    ``info['join']['distance']`` and the map's bins are one column, p/D, wide at the value recorded (1e-12: the bins'
    differences; measured equal to rounding); the header's (distance 'header') and a typed one are kept with no error.
    The formula writes the value ± its error, and the same after the record is read back from its JSON."""
    import math
    from synthetic import gid_pinhole as gsyn
    from lss_core import gid as gidmod
    from lss_core.experiment import Experiment
    spec, truth = gsyn.make_set(str(tmp_path), levels=1, points=11, dth=(14.6, 16.4), seed=1, header_dp=276.0,
                                beam=gsyn.NX_BEAM)
    exp = Experiment(spec)
    monkeypatch.setattr(gidmod, '_DISTANCE_CACHE', {})
    res = exp.gid(truth.scan_numbers())
    d, got = res.info['join']['distance'], res.provenance.results
    assert got == {'distance_mm': d['distance_mm'], 'distance_error_mm': d['error_mm'], 'distance_source': 'calibrated'}
    assert abs(got['distance_mm'] - 271.0) < 3 * got['distance_error_mm']
    assert np.allclose(np.diff(res.info['levels'][0]['edges']), math.degrees(images.PIXEL_MM / got['distance_mm']),
                       rtol=1e-12, atol=0)
    shown = r'\hat D_p = %s \pm %s\ \mathrm{mm}' % (D._num(got['distance_mm']), D._num(got['distance_error_mm']))
    back = Provenance.from_dict(json.loads(json.dumps(res.provenance.to_dict(), allow_nan=False)))
    assert back.results == got
    for prov in (res.provenance, back):                      # a script's record (no recipe), and the sidecar's
        m = _op(D.derive(prov), 'Pinhole map')
        assert shown in m.math.value and "the record's results" in m.math.why and 'not in the record' not in m.math.why
        assert dict(m.values)['D_p'] == '%.6g ± %.3g mm (calibrated)' % (got['distance_mm'], got['distance_error_mm'])
    header = exp.gid(truth.scan_numbers(), params=dict(distance='header'))
    typed = exp.gid(truth.scan_numbers(), params=dict(pinhole_distance_mm=265.9))
    assert header.provenance.results == {'distance_mm': 276.0, 'distance_error_mm': None, 'distance_source': 'header'}
    assert typed.provenance.results == {'distance_mm': 265.9, 'distance_error_mm': None, 'distance_source': 'set'}
    assert np.allclose(np.diff(header.info['levels'][0]['edges']), math.degrees(images.PIXEL_MM / 276.0), rtol=1e-12,
                       atol=0)
    hm, tm = (_op(D.derive(r.provenance), 'Pinhole map').math for r in (header, typed))
    assert r'D_p = D_p^{\mathrm{hdr}} = 276\ \mathrm{mm}' in hm.value and r'\sigma_{\hat D_p}' not in hm.error
    assert r'D_p = 265.9\ \mathrm{mm}' in tm.value and r'\hat D_p' not in tm.value
    old = _op(D.derive(dataclasses.replace(res.provenance, results={})), 'Pinhole map').math       # before #969
    assert r'\hat D_p = 271' not in old.value and 'not in the record' in old.why
    assert gidmod.distance_results(None) == {}               # the legacy patch keeps none


# ---- EXAFS (#960 item 5)
EX = 'EXAFS'
ESCAN_E = np.round(np.linspace(6.06, 6.68, 36), 4)          # keV, each point's beam energy
ESCAN_BOX = (4.725, 5.275)                                   # the line's window (keV)
MONC_LOW = (10, 24)         # scan 1: Monc reads 12 % low there; Monp and the beam on the sample do not
SLOW, NO_MONITOR = 30, 33   # scan 1: Monc at 1500 counts/s of real time; scan 2: no monitor count at all


def _escan(root, seed=0):
    """Two energy scans of one sample across 6.06-6.68 keV in the real file layout (``synthetic.interleaved``, as
    tests/test_exafs.py's): per point a line at 5 keV (FWHM 0.15 keV, 40 to 75 counts), the elastic at the beam
    energy (about 20 000 counts), 2 counts per channel of background, Poisson; absorber 1 in; the SPEC columns hold
    Monc and Monp (the beam). Scan 1's Monc reads 12 % low at MONC_LOW and counts 1500/s at SLOW; scan 2's block
    has no monitor count at NO_MONITOR."""
    from lss_core import absorbers as absmod
    from synthetic import interleaved as il
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    rng = np.random.default_rng(seed)
    motors = {m: 0.0 for m in il.MOTORS}
    motors['Absorber'] = 1
    text = il.file_header('escan', il.T0_EPOCH)
    E, ctime = ESCAN_E, 2.0
    a = np.array([absmod.attenuation(absmod.for_energy(e)[0], 1) for e in E])
    x = np.arange(1500) * il.CALIB[1]

    def peak(c):
        s = 0.15 / 2.3548
        return il.CALIB[1] * np.exp(-0.5 * ((x - c) / s) ** 2) / (s * np.sqrt(2 * np.pi))
    mu = 1e-3 * (1 + 0.8 / (1 + np.exp(-(E - 6.3) / 0.005)))
    for n in (1, 2):
        k = np.arange(len(E))
        flux = 2e5 * (1 + 0.02 * np.sin(k + n))
        monc = flux.copy()
        if n == 1:
            monc[list(MONC_LOW)] *= 0.88
            monc[SLOW] = 3000.0
        else:
            monc[NO_MONITOR] = 0.0
        spectra = [rng.poisson(flux[j] / a[j] * 0.95 * (mu[j] * peak(5.0) + 0.5 * peak(E[j])) + 2.0) for j in k]
        epochs = [il.T0_EPOCH + 100 * n + 3.0 * j for j in k]
        mca = 'escan_%d_mca' % n
        il.mca_file(os.path.join(root, 'vortex', mca), 'escan', n, epochs, spectra, ctime, np.rint(monc), energies=E)
        rows = [[E[j], 0, 0, 0.016, epochs[j] - il.T0_EPOCH, ctime, np.rint(monc[j]), np.rint(flux[j]), 0] for j in k]
        t = il.scan_text(n, 'escan 6.21 6.06 6.68 2 0.000000', il.T0_EPOCH + 100 * n, ctime, motors,
                         ['en', 'H', 'K', 'L', 'Epoch', 'Seconds', 'Monc', 'Monp', 'Vortex'], rows, mca=mca)
        text += t.replace('#A Absorber 0', '#A Absorber 1').replace(
            '#W Wavelength %g' % il.WAVELENGTH, '#W Wavelength %g' % (12.398419843320026 / 6.21))
    path = os.path.join(root, 'escan')
    with open(path, 'w', newline='\n') as f:
        f.write(text)
    return path


EX_RECIPE = "res = exp.exafs([1, 2], window=(4.725, 5.275), fitted=False, errors=None)"


def _ex_record(text=EX_RECIPE, pre=P(), reduction='Experiment.exafs', recipe=True, scans=(1, 2), **kw):
    """An EXAFS record (a Factors row per point, #938) with the recipe File › Export… records."""
    rows = tuple(Factors.of(s, k, 2e5, 1.25, absorber=1, absorber_factor=4.5, real_live=1 / 0.95)
                 for s in scans for k in range(3))
    prov = Provenance(pre, 'vortex', rows, reduction, prereduce.divided_by(pre, 'vortex'), **kw)
    return _with_recipe(prov, text) if recipe else prov


def test_exafs_formulas_follow_its_record():
    """EXAFS's own steps under its recipe and its record: the chain stops after the read; the slow points' rate (the
    default, none, the SDD/Vortex tab), the absorbers at each point's energy or the scan's (or kept in, or a factor
    given), μ over each divisor and error model (or each point's line fitted, exafs.fitted's own record), the rule's
    level, its drift cut and its record, the merge of several scans, the file; without a recipe the formulas stay
    general and say so."""
    ops = _own_ops(D.derive(_ex_record()), EX)
    d = D.derive(_ex_record())
    assert [o.step for o in d.operations if o.kind == 'vortex'] == ['Read the spectra']
    assert list(ops) == [s.name for s in chains.EXPERIMENTS[EX].steps] and all(o.math.applied for o in ops.values())
    assert 'c_{\\min} = 2000' in ops['Beam off or slow'].math.value
    assert 'T(n_s, E_p)' in ops['Absorbers at the point'].math.value
    assert dict(ops['Absorbers at the point'].values) == {'n_s': '1', 'A_p': '4.5', 'absorbers': 'point'}
    mu = ops['μ at the point'].math
    assert 'N_p\\,\\rho_p\\,A_p' in mu.value and '\\frac{M_p}{g_s}' in mu.value and '\\max(N_p, 1)' in mu.error
    assert 'u_M' in mu.error and 'budget' in mu.why and dict(ops['μ at the point'].values)['g'] == '1.25'
    rule = ops['Monitor rule'].math
    assert 'level 1 (steps)' in rule.why and 'V_k = +1' in rule.value and 'text{empty}_k' in rule.value
    assert 'D_k' not in rule.value and rule.refs == (D.ROUSSEEUW,)
    assert ops['Scans merged'].math.applied and dict(ops['Scans merged'].values)['scans'] == '1, 2'
    assert 'lfloor\\sigma_{\\mu,p}\\rceil_4' in ops['Athena/Larch file'].math.value
    one = _own_ops(D.derive(_ex_record(scans=(1,))), EX)
    assert not one['Scans merged'].math.applied
    scan = _own_ops(D.derive(_ex_record(EX_RECIPE[:-1] + ", absorbers='scan')")), EX)
    assert 'T(n_s, E_s)' in scan['Absorbers at the point'].math.value
    kept = _own_ops(D.derive(_ex_record(pre=P(absorbers=False))), EX)
    assert not kept['Absorbers at the point'].math.applied
    fixed = _own_ops(D.derive(_ex_record(pre=P(absfac=1.42))), EX)
    assert fixed['Absorbers at the point'].math.value == 'A_p = a^{\\,n_s}'
    timed = _own_ops(D.derive(_ex_record(pre=P(by='time'))), EX)['μ at the point'].math
    assert 'I_{0,p} = t^{\\mathrm{real}}_p' in timed.value and 'big(I_{F,p}\\,0\\big)' in timed.error
    legacy = _own_ops(D.derive(_ex_record(EX_RECIPE.replace('errors=None', "errors='legacy'"))), EX)
    assert '\\frac{1}{\\sqrt{D_p}}' in legacy['μ at the point'].math.error
    empty = _own_ops(D.derive(_ex_record(pre=P(empty_window_one_count=False, slow_points_out=False))), EX)
    assert 'max(N_p' not in empty['μ at the point'].math.error
    assert empty['Beam off or slow'].math.value == 'p\\ \\text{left out if}\\ M_p \\le 0'
    fit = _own_ops(D.derive(_ex_record(EX_RECIPE.replace('fitted=False', 'fitted=True'))), EX)['μ at the point']
    assert 'Fit lines' in fit.math.value and 'no count in the window' in fit.math.error
    own = _own_ops(D.derive(_ex_record(reduction='Experiment.exafs, fitted')), EX)
    assert 'Fit lines' in own['μ at the point'].math.value                 # exafs.fitted's record has EXAFS's steps
    none = _own_ops(D.derive(_ex_record(EX_RECIPE[:-1] + ', monc_level=0)')), EX)['Monitor rule'].math
    assert not none.applied and 'level 0' in none.why
    bar = _own_ops(D.derive(_ex_record(EX_RECIPE[:-1] + ', drift_cut=0.2)')), EX)['Monitor rule'].math
    assert '|D_k(w)| > 0.2' in bar.value and 'drift cut 20 %' in bar.why
    two = _own_ops(D.derive(_ex_record(EX_RECIPE[:-1] + ", monitor_doubt={'level': 2})")), EX)['Monitor rule'].math
    assert all(s in two.value for s in ('x_k \\in G', '|D_k(w)| > 0.1', 'V^{D}_k \\ge 0', 'V_k \\ge 0'))
    rec = dict(taken=True, applied=True, settings=dict(level=3, drift_cut=None), left_out=None, notes=[])
    strict = _own_ops(D.derive(_ex_record(monitor_rule=rec)), EX)['Monitor rule'].math
    assert "rule's record" in strict.why and 'level 3' in strict.why and '|D_k(w)| > 0.05' in strict.value
    bare = _own_ops(D.derive(_ex_record(recipe=False)), EX)
    assert all(o.math.applied for o in bare.values()) and D.NOT_RECORDED in bare['Monitor rule'].math.why
    assert D.NOT_RECORDED in bare['μ at the point'].math.why


def _ex_points(exp, scans):
    """{(scan, point): (raw counts in ESCAN_BOX, real/live, energy keV, the block's Monc, the raw spectrum on its
    energy axis)} from the scans' MCA blocks as read (Experiment.spectra: the chain's Read the spectra), the window
    clipped to the spectrum and summed over its channels, E_c = a + b c from the file's first channel."""
    out = {}
    for s, num, data, par in exp.spectra(scans):
        y = np.asarray(data['Vortex'], float)
        c0, c1, c2 = (float(v) for v in par['Calib'])
        ch = np.arange(int(par.get('FirstChannel', 1)), int(par.get('FirstChannel', 1)) + len(y))
        e = c0 + c1 * ch + c2 * ch ** 2
        w = (e >= max(ESCAN_BOX[0], e[0])) & (e <= min(ESCAN_BOX[1], e[-1]))
        t = par['Time']
        out[(int(s), int(num) - 1)] = (float(y[w].sum()), t[1] / t[2], float(par['Energy']), float(data['Monc']),
                                       np.column_stack([e, y]))
    return out


def test_an_exafs_point_is_its_window_counts_over_its_monitor(tmp_path):
    """Beam off or slow, Absorbers at the point and μ at the point on two synthetic energy scans (the rule at level 0,
    so that every judged point stays): the points left out are exactly those whose block's Monc is 0 or below
    2000 counts per second of real time; each row is I0 = M / g, IF = N ρ A(n, E_p), μ = IF / I0 and
    σ_μ = √(max(N, 1) (ρ A)² + (IF u_M)²) / I0, N the raw counts in the window, ρ real/live, A = 1 / T(1, E_p) at the
    point's own energy (the calibrated foils), u_M = 0.04 % (the default budget model), g the scan's Monc gain factor
    S_ref/S; and μ times the row's normalisation number n is N (I59). To 1e-12 (measured: equal to rounding)."""
    from lss_core import absorbers as absmod
    from lss_core.experiment import Experiment
    exp = Experiment(_escan(str(tmp_path)))
    res = exp.exafs([1, 2], window=ESCAN_BOX, monc_level=0)
    pts = _ex_points(exp, [1, 2])
    kept = [(r.scan, r.point) for r in res.provenance.rows]
    assert sorted(set(pts) - set(kept)) == [(1, SLOW), (2, NO_MONITOR)] and len(kept) == len(res.rows) == 70
    assert all(pts[p][3] <= 0 or pts[p][3] / 2.0 < 2000 for p in set(pts) - set(kept))
    u = _u_m(2e5)
    assert u == 4e-4
    for row, r in zip(res.rows, res.provenance.rows):
        n, rho, e, m, _s = pts[(r.scan, r.point)]
        assert r.photons is None and r.real_live == rho and rho == pytest.approx(1 / 0.95, rel=1e-12)
        a = absmod.attenuation(absmod.for_energy(e)[0], 1)         # 1 / T(1, E_p), the calibrated foils at E_p
        assert r.absorber_factor == pytest.approx(a, rel=1e-12) and r.divisor == m
        i0, ifl = m / r.gain, n * rho * a
        assert row[0] == pytest.approx(1000 * e, rel=1e-15)
        assert row[1] == pytest.approx(i0, rel=1e-12) and row[2] == pytest.approx(ifl, rel=1e-12)
        assert row[3] == pytest.approx(ifl / i0, rel=1e-12)
        assert row[4] == pytest.approx(np.sqrt(max(n, 1.0) * (rho * a) ** 2 + (ifl * u) ** 2) / i0, rel=1e-12)
        assert row[3] * r.n == pytest.approx(n, rel=1e-12)
    d = D.derive(res.provenance)
    assert [o.step for o in d.operations if o.kind == EX][:3] == ['Beam off or slow', 'Absorbers at the point',
                                                                   'μ at the point']


def _ts_dev(v, x, half=5):
    """The monitor rule's d_k(v) recomputed: ln v_k less the Theil-Sen line (the median of the pairwise slopes, the
    median intercept) through ln v of the ``half`` points each side of k (k left out, ln v finite), at x_k; nan where
    v_k is not positive, fewer than 3 neighbours are usable, or the nearest lies more than 3 of their spacings away."""
    v, x = np.asarray(v, float), np.asarray(x, float)
    lv = np.full(len(v), np.nan)
    pos = np.isfinite(v) & (v > 0)
    lv[pos] = np.log(v[pos])
    d = np.full(len(v), np.nan)
    for k in range(len(v)):
        j = [i for i in range(max(0, k - half), min(len(v), k + half + 1)) if i != k and np.isfinite(lv[i])]
        if not np.isfinite(lv[k]) or len(j) < 3:
            continue
        xx, yy = x[j], lv[j]
        sp = np.median(np.abs(np.diff(np.sort(xx))))
        if sp > 0 and np.min(np.abs(xx - x[k])) > 3 * sp:
            continue
        b = np.median([(yy[q] - yy[p]) / (xx[q] - xx[p]) for p in range(len(j)) for q in range(len(j))
                       if xx[q] > xx[p]])
        d[k] = lv[k] - (np.median(yy - b * xx) + b * x[k])
    return d


def _mad_scale(d, floor):
    """max(1.4826 × the median absolute deviation of the finite d, floor)."""
    d = d[np.isfinite(d)]
    return max(1.4826 * np.median(np.abs(d - np.median(d))), floor)


def _verdict(dq, dw, sw):
    """V_k: +1 where the witness's deviation dw is the opposite of Monc/Monp's dq (Monc misread: confirmed), -1 where it
    stays level (the beam moved on S1: vetoed), each within |dq|/2 and 2 σ_w or more from the other; else 0."""
    ok = np.isfinite(dq) & np.isfinite(dw) & (dq != 0)
    q, w = np.where(ok, dq, 0.0), np.where(ok, dw, 0.0)
    return np.where(ok & (np.abs(w + q) < np.abs(q) / 2) & (np.abs(w) >= 2 * sw), 1,
                    np.where(ok & (np.abs(w) < np.abs(q) / 2) & (np.abs(w + q) >= 2 * sw), -1, 0))


def test_the_exafs_monitor_rule_leaves_out_the_points_its_tests_flag(tmp_path):
    """EXAFS's Monitor rule at level 1 (the default) on synthetic scan 1, recomputed from the points' own numbers:
    d_k(r) of the block's Monc over its real time, d_k(w) of the elastic witness (the raw counts within the beam energy
    ± 0.15 keV, times ρ A over M/g), d_k(q) of Monc/Monp from the SPEC columns, each against the Theil-Sen line
    through 5 neighbours each side; σ_w and σ_q 1.4826 × their MAD (at least 0.005 and 0.002). The points left out
    are exactly those with [d(r) ≤ −0.05 and |d(w)| > 4 σ_w] or [|d(q)| ≥ max(0.03, 4 σ_q) and V = +1]: MONC_LOW,
    where Monc read 12 % low (the reason the step); the kept rows are level 0's without them. The deviations equal
    the rule's own (MonitorDoubt) to 1e-12 (measured: to rounding)."""
    from lss_core.experiment import Experiment
    exp = Experiment(_escan(str(tmp_path)))
    res, every = exp.exafs([1], window=ESCAN_BOX), exp.exafs([1], window=ESCAN_BOX, monc_level=0)
    pts = _ex_points(exp, [1])
    g = res.provenance.rows[0].gain
    judged = [k for k in range(len(ESCAN_E)) if k != SLOW]           # Beam off or slow left SLOW out before
    x = np.array([pts[(1, k)][2] for k in judged])
    rate = np.array([pts[(1, k)][3] / 2.0 for k in judged])
    wit = []
    for k in judged:
        _n, rho, e, m, spec = pts[(1, k)]
        a = [r for r in every.provenance.rows if r.point == k][0].absorber_factor
        w = (spec[:, 0] >= e - 0.15) & (spec[:, 0] <= e + 0.15)
        wit.append(spec[w, 1].sum() * rho * a / (m / g))
    cols = exp.scans[1].columns
    q = (np.asarray(cols['Monc'], float) / np.asarray(cols['Monp'], float))[judged]
    d_r, d_w, d_q = _ts_dev(rate, x), _ts_dev(wit, x), _ts_dev(q, x)
    s_w, s_q = _mad_scale(d_w, 0.005), _mad_scale(d_q, 0.002)
    step = (d_r <= -0.05) & (np.abs(d_w) > 4 * s_w)
    ratio = (np.abs(np.nan_to_num(d_q)) >= max(0.03, 4 * s_q)) & (_verdict(d_q, d_w, s_w) == 1)
    flagged = sorted(judged[i] for i in np.flatnonzero(step | ratio))
    assert flagged == list(MONC_LOW) and step[[judged.index(k) for k in MONC_LOW]].all()
    doubt = res.doubt[1]
    for mine, theirs in ((d_r, doubt.d_monc), (d_w, doubt.step * doubt.sigma), (d_q, doubt.d_ratio)):
        assert np.array_equal(np.isfinite(mine), np.isfinite(theirs))
        assert np.allclose(mine[np.isfinite(mine)], theirs[np.isfinite(theirs)], rtol=1e-12, atol=1e-12)
    assert doubt.sigma == pytest.approx(s_w, rel=1e-12) and doubt.ratio_sigma == pytest.approx(s_q, rel=1e-12)
    gone = [k for k in judged if k not in MONC_LOW]
    assert [r.point for r in res.provenance.rows] == gone
    assert np.array_equal(res.rows, every.rows[[judged.index(k) for k in gone]])
    assert 'V_k = +1' in _own_ops(D.derive(res.provenance), EX)['Monitor rule'].math.value


def test_exafs_scans_merged_and_the_file_are_their_formulas(tmp_path):
    """Scans merged and the Athena/Larch file on the two synthetic scans (level 0): the rows within 0.1 eV of their
    group's first energy, of either scan, become one, I0 = Σ I0, IF = Σ IF, μ = Σ IF / Σ I0, E = Σ I0 E / Σ I0,
    σ_μ = √Σ (I0 σ_μ)² / Σ I0 (to 1e-12; measured: to rounding); the point each scan lost stays one row. The file
    holds the rows to their printed digits (E to 1 meV, I0, IF and μ to 6 significant digits, σ_μ to 4), its last
    '#' line names the columns, and the merged result's derivation says the scans merged."""
    from lss_core.experiment import Experiment
    exp = Experiment(_escan(str(tmp_path)))
    res = exp.exafs([1, 2], window=ESCAN_BOX, monc_level=0)
    m = res.merge()
    rows, e = np.asarray(res.rows), np.asarray(res.rows)[:, 0]
    order = np.argsort(e, kind='stable')
    groups = []
    for i in order:
        if groups and e[i] - e[groups[-1][0]] <= 0.1:
            groups[-1].append(i)
        else:
            groups.append([i])
    assert len(groups) == len(ESCAN_E) == len(m.rows)
    assert sorted(len(g) for g in groups)[:3] == [1, 1, 2]
    for got, g in zip(m.rows, groups):
        r = rows[g]
        i0, ifl = r[:, 1].sum(), r[:, 2].sum()
        want = [np.sum(r[:, 1] * r[:, 0]) / i0, i0, ifl, ifl / i0, np.sqrt(np.sum((r[:, 1] * r[:, 4]) ** 2)) / i0]
        assert np.allclose(got, want, rtol=1e-12, atol=0)
    path = m.save(str(tmp_path / 'merged_exafs.txt'))
    lines = open(path, encoding='utf-8').read().splitlines()
    heads = [ln for ln in lines if ln.startswith('#')]
    assert heads[-1] == '# energy_eV  I0  IF  mu  mu_err' and lines.index(heads[-1]) == len(heads) - 1
    back = np.loadtxt(path)
    assert np.all(np.abs(back[:, 0] - m.rows[:, 0]) <= 5e-4 + 1e-9)
    assert np.all(np.abs(back[:, 1:4] / m.rows[:, 1:4] - 1) <= 5e-6)
    assert np.all(np.abs(back[:, 4] / m.rows[:, 4] - 1) <= 5e-4)
    ops = _own_ops(D.derive(m.provenance), EX)
    assert ops['Scans merged'].math.applied and dict(ops['Scans merged'].values)['scans'] == '1, 2'


# ---- Fluorescence (XFNTR) (#960 item 5)
FL = 'Fluorescence (XFNTR)'
FL_RECIPE = ("flu = exp.fluorescence([1], window=(4.5, 5.5), monitor='Monc', errors=None%s)\n"
             "flu.fit_lines(FitOptions(shape='gaussian', background='quadratic', n_peaks=1, x_range=(4.5, 5.5), "
             "centres=[5.0])%s)%s")
G_FWHM = 2 * np.sqrt(2 * np.log(2))        # FWHM / sigma of a Gaussian


def _fl_record(call='', lines='', merge="\nflu.merge(window=0.0025)", recipe=True, text=None, **kw):
    rows = tuple(Factors.of(1, k, 1e5, 2.5, absorber=0, absorber_factor=1.0, real_live=1.0) for k in range(3))
    prov = Provenance(P(), 'vortex', rows, 'Experiment.fluorescence', 'Monc', **kw)
    return _with_recipe(prov, text or FL_RECIPE % (call, lines, merge)) if recipe else prov


def test_fluorescence_formulas_follow_its_record():
    """Fluorescence's own steps after the whole Vortex chain: the rule where the recipe gives it (its level and
    record), Fit lines (the escape stripped, left or fitted; Poisson or data weights; the error scale), the
    per-element fits where the elements were made, the merge's window; without a recipe the formulas stay general."""
    d = D.derive(_fl_record())
    assert [o.step for o in d.operations if o.kind == 'vortex'] == [s.name for s in chains.CHAINS['vortex']]
    ops = _own_ops(d, FL)
    assert list(ops) == [s.name for s in chains.EXPERIMENTS[FL].steps]
    assert not ops['Monitor rule'].math.applied and 'monitor_doubt is None' in ops['Monitor rule'].math.why
    lines = ops['Fit lines'].math
    assert lines.applied and "s_e\\,f(E_c + E_{\\mathrm{Si}})" in lines.value and 'k_p\\,\\max' in lines.value
    assert 'S_p^{-2}' in lines.error and lines.refs == (D.CASH, D.REED) and "'scaled' fallback" in lines.why
    assert dict(ops['Fit lines'].values)['options'].startswith('FitOptions(')
    elements = ops['Per-element fits'].math
    assert not elements.applied and 'n^{+}_c' in elements.value and '\\Pi' in elements.error
    merge = ops['Repeats merged'].math
    assert merge.applied and '\\delta = 0.0025' in merge.value and 'j = 3\\times 10^{-5}' in merge.error
    ruled = _own_ops(D.derive(_fl_record(", monitor_doubt={'level': 2}")), FL)['Monitor rule'].math
    assert ruled.applied and 'level 2' in ruled.why and 'r_k < 2000' in ruled.value and 'text{empty}' not in \
        ruled.value and '|D_k(w)| > 0.1\\ \\text{(single spectra)}' in ruled.value and '|D_k(q)| > 0.1' in ruled.value
    rec = dict(taken=True, applied=True, settings=dict(level=1), notes=[],
               left_out=[dict(scan=1, point=3, why='step')])
    told = _own_ops(D.derive(_fl_record(monitor_rule=rec)), FL)['Monitor rule']
    assert told.math.applied and dict(told.values)['left out'] == 'scan 1 point 3 (step)'
    none = _own_ops(D.derive(_fl_record(lines=", strip_escapes=False, poisson=False, error_scale=1.3")), FL)
    assert 'left in' in none['Fit lines'].math.value and r'\arg\min_{a}' in none['Fit lines'].math.value
    assert none['Fit lines'].math.error.count('1.3\\,') == 1 and none['Fit lines'].math.refs == (D.CASH,)
    made = _own_ops(D.derive(_fl_record(', elements=True')), FL)
    assert made['Per-element fits'].math.applied
    sums = _own_ops(D.derive(_fl_record(text="flu = exp.fluorescence([1], window=(4.5, 5.5), errors=None)")), FL)
    assert not sums['Fit lines'].math.applied and not sums['Repeats merged'].math.applied
    bare = _own_ops(D.derive(_fl_record(recipe=False)), FL)
    assert all(o.math.applied is not False for o in bare.values())
    assert all(D.NOT_RECORDED in bare[k].math.why for k in ('Monitor rule', 'Fit lines', 'Per-element fits',
                                                             'Repeats merged'))


def test_the_fluorescence_monitor_rule_leaves_out_the_points_its_tests_flag(tmp_path):
    """Fluorescence's Monitor rule at level 1 on synthetic energy scan 1 (monitordoubt.scan_doubt), recomputed from
    the scan's SPEC columns and its spectra: the points whose Monc counted below 2000/s are off (and judge nothing);
    d_k(r) of Monc / Seconds, d_k(w) of the elastic (the normalised spectrum summed over the beam energy ± 0.15 keV),
    d_k(q) of Monc/Monp, each against the Theil-Sen line through 5 neighbours each side; σ_w over the points where the
    witness does not change for real, σ_q. The points left out are exactly the off one and those with [d(r) ≤ −0.05
    and |d(w)| > 4 σ_w] or [|d(q)| ≥ max(0.03, 4 σ_q) and V = +1]: SLOW and MONC_LOW. To 1e-12 (measured: to
    rounding)."""
    from lss_core.experiment import Experiment
    exp = Experiment(_escan(str(tmp_path)))
    every = exp.fluorescence([1], window=ESCAN_BOX, pre=P(slow_points_out=False))      # every point, normalised
    ruled = exp.fluorescence([1], window=ESCAN_BOX, monitor_doubt={'level': 1})
    cols = exp.scans[1].columns
    x = np.asarray(cols['en'], float)
    t = np.asarray(cols['Seconds'], float)
    monc, monp = np.asarray(cols['Monc'], float), np.asarray(cols['Monp'], float)
    on = monc / t >= 2000
    pars = [p for _s, _n, _d, p in exp.spectra([1])]
    wit = []
    for sp, par in zip(every.spectra, pars):
        e0, sp = float(par['Energy']), np.asarray(sp, float)
        w = (sp[:, 0] >= e0 - 0.15) & (sp[:, 0] <= e0 + 0.15)
        wit.append(sp[w, 1].sum())
    nan = np.nan
    d_r = _ts_dev(np.where(on, monc / t, nan), x)
    d_w = _ts_dev(np.where(on, wit, nan), x)
    d_q = _ts_dev(np.where(on, monc / monp, nan), x)
    assert np.nanmax(np.abs(d_w)) < 0.3                  # no change for real (runs of 30 % or more): R is empty
    s_w, s_q = _mad_scale(d_w, 0.005), _mad_scale(d_q, 0.002)
    out = ~on | ((d_r <= -0.05) & (np.abs(d_w) > 4 * s_w))
    out |= (np.abs(np.nan_to_num(d_q)) >= max(0.03, 4 * s_q)) & (_verdict(d_q, d_w, s_w) == 1)
    assert sorted(np.flatnonzero(out)) == sorted(MONC_LOW + (SLOW,))
    doubt = ruled.doubt.doubts[1]
    for mine, theirs in ((d_r, doubt.d_monc), (d_w, doubt.step * doubt.sigma), (d_q, doubt.d_ratio)):
        assert np.array_equal(np.isfinite(mine), np.isfinite(theirs))
        assert np.allclose(mine[np.isfinite(mine)], theirs[np.isfinite(theirs)], rtol=1e-12, atol=1e-12)
    assert ruled.doubt.left_out() == [(1, k) for k in sorted(MONC_LOW + (SLOW,))]
    assert [r.point for r in ruled.provenance.rows] == [k for k in range(len(x)) if not out[k]]
    assert np.array_equal(np.asarray(ruled.rows)[:, 3], np.asarray(every.rows)[~out, 3])


@pytest.fixture(scope='module')
def seven(tmp_path_factory):
    """The 7-element synthetic scan (``synthetic.elements_scan``: 12 points, each element's Gaussian line on a straight
    background, Poisson counts)."""
    from synthetic import elements_scan as es
    return es.write(str(tmp_path_factory.mktemp('seven')), n=12, seed=0)[0]


def _reed(e):
    """Reed and Ware's Si K escape fraction at e keV, as the formula writes it: ½ ω (1 − 1/r) [1 − (μ_K/μ_E) ln(1 +
    μ_E/μ_K)], ω 0.050, 1 − 1/r 0.90, μ_K 350, μ_E = 33.9 (10/E)^2.75 cm²/g; 0 below the Si K edge."""
    if e <= 1.8389:
        return 0.0
    a = 350.0 / (33.9 * (10.0 / e) ** 2.75)
    return 0.5 * 0.05 * 0.90 * (1.0 - a * np.log1p(1.0 / a))


def _stripped(spectrum):
    """(E, y', σ') of a normalised spectrum with its Si escape stripped at Reed's fraction, as Fit lines' formula
    writes it: y' = y − f(E + 1.740) y(E + 1.740), σ'² = σ² + (f σ(E + 1.740))², σ' 0 where σ is 0."""
    e, y, s = np.asarray(spectrum, float).T
    up = e + 1.740
    f = np.array([_reed(v) for v in up])
    yu, su = np.interp(up, e, y, right=0.0), np.interp(up, e, s, right=0.0)
    return e, y - f * yu, np.where(s > 0, np.sqrt(s ** 2 + (f * su) ** 2), 0.0)


def _gauss_columns(x, r, pk):
    """(P, ∂P/∂c, ∂P/∂w, the background's u^j) of a Gaussian line of unit height at ``pk``'s centre and FWHM, on
    FitResult ``r``'s x0 and xs."""
    u = (x - r.x0) / r.xs
    sg = pk.fwhm / G_FWHM
    prof = np.exp(-0.5 * ((x - pk.centre) / sg) ** 2)
    return prof, prof * (x - pk.centre) / sg ** 2, prof * (x - pk.centre) ** 2 / (sg ** 2 * pk.fwhm), \
        [u ** j for j in range(len(r.background))]


def test_a_fit_lines_point_is_its_poisson_fit_at_the_sum_s_shape(seven):
    """Fit lines (the reader's fit, its defaults: the escape stripped, Poisson weights) on the 7-element scan's sum,
    12 points, recomputed from the stripped spectra (Reed and Ware's fraction, by hand): the held shape is the
    weighted least-squares optimum of the series' sum, Y = Σ y', Σ² = Σ σ'² (the Gauss-Newton step from it below 1e-8
    of each error; measured 3.4e-10), its errors √diag((Jᵀ W J)⁻¹) (1e-12; measured 1.6e-15); at each point the
    heights and background solve the Poisson score Σ A (y' − μ)/(k max(μ, k/10)) = 0 (the step left below 1e-8 of
    each error; measured 1.4e-10), k the median σ'²/y', the height's error is √[(Aᵀ S⁻² A)⁻¹]_hh with S² = k max(μ,
    k/10) (1e-12; measured 3e-15), and the row is the area h w √(π/4 ln 2) over the channel width (1e-12)."""
    from lss_core.experiment import Experiment
    from lss_core.fitcore import peaks
    from synthetic import elements_scan as es
    exp = Experiment(seven)
    flu = exp.fluorescence([1], window=es.WINDOW)
    both = flu.fit_lines(peaks.FitOptions(background='quadratic', n_peaks=1, x_range=es.WINDOW,
                                          centres=[es.LINE_KEV]))
    assert not both['fallback'] and both['escape_mode'] == 'strip' and len(both['each']) == 12
    data = [_stripped(sp) for sp in flu.spectra]
    e = data[0][0]
    ref, pk = both['ref'], both['ref'].peaks[0]
    w = (e >= ref.window[0]) & (e <= ref.window[1])
    Y = np.sum([y for _e, y, _s in data], axis=0)[w]
    S = np.sqrt(np.sum([s ** 2 for _e, _y, s in data], axis=0))[w]
    prof, dc, dw, bg = _gauss_columns(e[w], ref, pk)
    J = np.column_stack([prof, pk.height * dc, pk.height * dw] + bg)
    F = pk.height * prof + sum(b * c for b, c in zip(ref.background, bg))
    cov = np.linalg.inv(J.T @ (J / S[:, None] ** 2))
    err = np.sqrt(np.diag(cov))
    assert np.all(np.abs(cov @ (J.T @ ((Y - F) / S ** 2))) <= 1e-8 * err)
    assert np.allclose(err[:3], [pk.height_err, pk.centre_err, pk.fwhm_err], rtol=1e-12, atol=0)
    step = np.median(np.abs(np.diff(e)))
    for (x, y, s), r, row in zip(data, both['each'], flu.rows):
        p = r.peaks[0]
        assert (p.centre, p.fwhm) == (pk.centre, pk.fwhm) and r.window == ref.window
        use = (x >= r.window[0]) & (x <= r.window[1])
        y, s = y[use], s[use]
        s = np.where(np.isfinite(s) & (s > 0), s, np.median(s[np.isfinite(s) & (s > 0)]))
        prof, _dc, _dw, bg = _gauss_columns(x[use], r, p)
        A = np.column_stack([prof] + bg)
        mu = A @ np.r_[p.height, r.background]
        k = np.median(s[y > 0] ** 2 / y[y > 0])
        s2 = k * np.maximum(mu, 0.1 * k)
        cov = np.linalg.inv(A.T @ (A / s2[:, None]))
        err = np.sqrt(np.diag(cov))
        assert np.all(np.abs(cov @ (A.T @ ((y - mu) / s2))) <= 1e-8 * err)
        assert err[0] == pytest.approx(p.height_err, rel=1e-12)
        area = p.height * p.fwhm * np.sqrt(np.pi / (4 * np.log(2)))
        assert row[3] == pytest.approx(area / step, rel=1e-12) and row[4] == pytest.approx(
            abs(err[0] * p.fwhm * np.sqrt(np.pi / (4 * np.log(2)))) / step, rel=1e-12)
    assert 'Fit lines' in _own_ops(D.derive(flu.provenance), FL)


def test_a_per_element_row_is_its_elements_penalised_poisson_fits_added(seven):
    """The per-element fits (rung 1, a Gaussian on each element's own straight background, the 15 eV pull on the
    centre and the FWHM) on the 7-element scan, recomputed from each element's stripped spectrum: at each fit θ the
    Fisher-scoring step on Φ = Σ 2(μ − n + n⁺ ln(n⁺/μ)) + ((c − c0)/π)² + ((w − w0)/π)², n = y'/k, c0 and w0 the
    sum's fit at the point, is below 1e-3 of each error (least_squares' tolerance; measured 3.8e-4); the area is
    k h w √(π/4 ln 2) (1e-12) and its error k √(gᵀ (Jᵀ M⁻¹ J + Π)⁻¹ g) (1e-10; measured 8e-13); each row is the
    elements' areas added over the channel width, its σ theirs in quadrature (1e-12), under the default ladder
    (rung 3, the tail held) too."""
    from lss_core.experiment import Experiment
    from synthetic import elements_scan as es
    exp = Experiment(seven)
    flu = exp.fluorescence([1], window=es.WINDOW, elements=True)
    fit = flu.fit_elements(shape='gauss', scatter='none')
    unit, pull, worst = np.sqrt(np.pi / (4 * np.log(2))), 0.015, 0.0
    step = np.median(np.abs(np.diff(np.asarray(flu.spectra[0], float)[:, 0])))
    for p, row in enumerate(flu.rows):
        c0, w0 = fit.total[p].peaks[0].centre, fit.total[p].peaks[0].fwhm
        areas, errs = [], []
        for e in range(7):
            r = fit.each[e][p]
            pk = r.peaks[0]
            x, y, s = _stripped(flu.elements['spectra'][e][p])
            use = (x >= r.window[0]) & (x <= r.window[1])
            x, y, s = x[use], y[use], s[use]
            k = np.median(s[(y > 0) & (s > 0)] ** 2 / y[(y > 0) & (s > 0)])
            n = y / k
            h = pk.height / k
            prof, dc, dw, bg = _gauss_columns(x, r, pk)
            J = np.column_stack([prof, h * dc, h * dw] + bg)
            mu = h * prof + sum(b / k * c for b, c in zip(r.background, bg))
            grad = J.T @ (1 - np.maximum(n, 0) / mu)
            grad[1] += (pk.centre - c0) / pull ** 2
            grad[2] += (pk.fwhm - w0) / pull ** 2
            info = J.T @ (J / mu[:, None])
            info[1, 1] += 1 / pull ** 2
            info[2, 2] += 1 / pull ** 2
            cov = np.linalg.inv(info)
            err = np.sqrt(np.diag(cov))
            worst = max(worst, np.max(np.abs(cov @ grad) / err))
            g = np.zeros(len(err))
            g[0], g[2] = unit * pk.fwhm, unit * h
            assert pk.area == pytest.approx(k * h * pk.fwhm * unit, rel=1e-12)
            assert pk.area_err == pytest.approx(k * np.sqrt(g @ cov @ g), rel=1e-10)
            areas.append(pk.area)
            errs.append(pk.area_err)
        assert fit.combined[p]['bg_err'] == 0
        assert row[3] * step == pytest.approx(sum(areas), rel=1e-12)
        assert row[4] * step == pytest.approx(np.sqrt(np.sum(np.square(errs))), rel=1e-12)
    assert worst < 1e-3
    ladder = exp.fluorescence([1], window=es.WINDOW, elements=True)
    full = ladder.fit_elements()
    for p, row in enumerate(ladder.rows):
        areas = [full.each[e][p].peaks[0].area for e in range(7)]
        errs = [full.each[e][p].peaks[0].area_err for e in range(7)]
        assert row[3] * step == pytest.approx(sum(areas), rel=1e-12)
        assert row[4] * step == pytest.approx(np.sqrt(np.sum(np.square(errs))), rel=1e-12)


def test_repeats_merged_are_their_weighted_means_with_the_qz_jitter(seven):
    """Repeats merged (FluorescenceResult.merge, merge_rows) on Fit lines' rows of the 7-element scan, pairs of points
    0.002 Å⁻¹ apart merged by a window of 0.0025: each pair alone (the reader's fit and XeRay's), I = Σ w I / Σ w with
    w = I/σ², the counting part σ² = Σ w I / (Σ w)², plus the Qz jitter (I |d ln I/dQz| 3e-5 √Σw² / Σw)², the slope
    by numpy's central differences on the merged curve; the merged row keeps its group's first frame, Qz and energy.
    To 1e-12 (measured: to rounding)."""
    from lss_core.experiment import Experiment
    from lss_core.fitcore import peaks
    from synthetic import elements_scan as es
    flu = Experiment(seven).fluorescence([1], window=es.WINDOW)
    flu.fit_lines(peaks.FitOptions(background='quadratic', n_peaks=1, x_range=es.WINDOW, centres=[es.LINE_KEV]))
    rows = np.array(flu.rows, float)
    merged = np.array(flu.merge(window=0.0025), float)
    q = rows[:, 1]
    assert np.allclose(np.diff(q), 0.002) and len(merged) == 6
    groups = [[2 * g, 2 * g + 1] for g in range(6)]
    assert np.array_equal(merged[:, :3], rows[[g[0] for g in groups], :3])
    for v, s in ((3, 4), (5, 6)):
        w = [rows[g, v] / rows[g, s] ** 2 for g in groups]
        val = np.array([np.sum(wi * rows[g, v]) / np.sum(wi) for wi, g in zip(w, groups)])
        count = np.array([np.sum(wi * rows[g, v]) / np.sum(wi) ** 2 for wi, g in zip(w, groups)])
        slope = np.gradient(np.log(val), merged[:, 1])
        frac = np.array([np.sqrt(np.sum(wi ** 2)) / np.sum(wi) for wi in w])
        assert np.allclose(merged[:, v], val, rtol=1e-12, atol=0)
        assert np.allclose(merged[:, s], np.sqrt(count + (val * np.abs(slope) * 3e-5 * frac) ** 2), rtol=1e-12,
                           atol=0)
        assert np.all(np.abs(slope) > 0)


# ---- Alignment (#960 item 5)
AL = 'Alignment'
ERF_A = 2 * np.sqrt(np.log(2))            # Φ(x; c, w) = (1 + erf(ERF_A (x − c)/w)) / 2: an edge of FWHM w


def _al_record(fit=True, recipe=True, scans=(5, 10)):
    prov = Provenance(P(), 'columns', tuple(Factors.of(n, k, 1e5, 1.0) for n in scans for k in range(3)),
                      'Experiment.curve', 'Monc')
    if not recipe:
        return prov
    return _with_recipe(prov, *["curve = exp.curve(%d, 'Sample_H', 'Pilatus', monitor='Monc', monitor_gain=True, "
                                "per_photon=False, fit=%r, absorbers_out=True)" % (n, fit) for n in scans])


def _phi(x, c, w):
    from scipy.special import erf
    return 0.5 * (1 + erf(ERF_A * (np.asarray(x, float) - c) / w))


def _box_jacobian(x, r):
    """The box's model and its derivatives in (c1, c2, w1, w2, h, b0, b1) at the fit ``r`` (peaks.fit_box's)."""
    (c1, w1), (c2, w2) = r.edges
    h, (b0, b1), u = r.peaks[0].height, r.background, (x - r.x0) / r.xs

    def d(c, w):
        z = ERF_A * (x - c) / w
        e = np.exp(-z * z) / np.sqrt(np.pi)
        return e * (-ERF_A / w), e * (-z / w)
    (d1c, d1w), (d2c, d2w) = d(c1, w1), d(c2, w2)
    step = _phi(x, c1, w1) - _phi(x, c2, w2)
    J = np.column_stack([h * d1c, -h * d2c, h * d1w, -h * d2w, step, np.ones_like(x), u])
    return b0 + b1 * u + h * step, J


def _at_its_least_chi2(F, J, y, s):
    """(the Gauss–Newton step to the least χ² in units of each parameter's error, those errors): a fit at its
    optimum has a step of nothing."""
    Jw, r = J / s[:, None], (y - F) / s
    cov = np.linalg.inv(Jw.T @ Jw)
    e = np.sqrt(np.diag(cov))
    return (cov @ (Jw.T @ r)) / e, e


def test_alignment_formulas_follow_its_record():
    """Alignment's steps under its record (Experiment.curve's curves, one recipe call a scan): the scan-shape fits
    applied where the recipe fits, not where it does not, and said to be unrecorded without a recipe; the beam's
    height and width and the g_l2 / absorber calibrations written with their sources and what makes them."""
    ops = _own_ops(D.derive(_al_record()), AL)
    assert list(ops) == [s.name for s in chains.EXPERIMENTS[AL].steps] and all(o.math.applied for o in ops.values())
    m = ops['Scan-shape fits'].math
    assert r'\mathrm{AIC}_m = \chi^2_m(\hat\theta_m) + 2k_m' in m.value and r'F_{\mathrm{box}}' in m.value
    assert r'\frac{\chi^2_m(\hat\theta_m)}{n - k_m}' in m.error and '#799 item 5' in m.why
    assert m.refs == (D.BEVINGTON, D.BURNHAM) and D.NOT_RECORDED not in m.why
    assert not _own_ops(D.derive(_al_record(fit=False)), AL)['Scan-shape fits'].math.applied
    assert D.NOT_RECORDED in _own_ops(D.derive(_al_record(recipe=False)), AL)['Scan-shape fits'].math.why
    assert '1.0645' in ops['Beam height'].math.value and 'g^2/12' in ops['Beam width'].math.value
    assert r'\sin\alpha_i' in ops['g_l2 and g_l3'].math.value and r'\tau' in ops['Absorber ratio'].math.value
    assert all('not recorded' in ops[k].math.why for k in ('g_l2 and g_l3', 'Absorber ratio'))


@needs_nx
def test_a_scan_shape_fit_is_the_least_aic_of_its_weighted_fits():
    """The Scan-shape fits on NX's sample-height scans (Experiment.curve(n, 'Sample_H', 'Pilatus', monitor='Monc',
    fit=True)): scan 4, stopped at 15 points, is flat: its line's weighted χ² over n − 2 is the fit's χ²/ν and its
    p-value above 0.05 (1e-12; measured equal). Scans 5, 10 and 13: each candidate's χ² is its written model's (the
    Gaussian, the error-function edge and the box on a line in u; 1e-12 of it, measured 2e-15), and the kept one has
    the least χ² + 2k (the box, k = 7). The box is at its least χ²: the Gauss–Newton step left is below 1e-3 of each
    error (measured 4e-5: curve_fit's tolerances); its centre's, width's and height's errors are √ of the diagonal of
    (Jᵀ S⁻² J)⁻¹ from the model's derivatives, σ_c = ½ √(σ_c1² + σ_c2²), σ_W = √(σ_c1² + σ_c2²), not scaled (2e-5:
    curve_fit's Jacobian is a finite difference, measured 2e-7)."""
    from scipy.stats import chi2 as chi2_dist
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    flat = exp.curve(4, 'Sample_H', 'Pilatus', monitor='Monc', fit=True)
    x, y, s = flat.x, flat.y, flat.err
    u = (x - 0.5 * (x.min() + x.max())) / (0.5 * (x.max() - x.min()))
    X = np.column_stack([np.ones_like(u), u]) / s[:, None]
    chi2_b = float(np.sum((y / s - X @ np.linalg.lstsq(X, y / s, rcond=None)[0]) ** 2))
    assert flat.fit.kind == 'flat' and chi2_dist.sf(chi2_b, len(x) - 2) > 0.05
    assert flat.fit.chi2_dof == pytest.approx(chi2_b / (len(x) - 2), rel=1e-12)
    for n in (5, 10, 13):
        c = exp.curve(n, 'Sample_H', 'Pilatus', monitor='Monc', fit=True)
        o = np.argsort(c.x)
        x, y, s = c.x[o], c.y[o], c.err[o]
        assert np.all(s > 0)
        cand = c.fit.candidates
        p = cand['peak'].peaks[0]
        models = {'peak': p.height * np.exp(-4 * np.log(2) * (x - p.centre) ** 2 / p.fwhm ** 2) +
                  np.polyval(np.asarray(cand['peak'].background)[::-1], (x - cand['peak'].x0) / cand['peak'].xs),
                  'edge': cand['edge'].peaks[0].height * _phi(x, cand['edge'].peaks[0].centre,
                                                              cand['edge'].peaks[0].fwhm) +
                  np.polyval(np.asarray(cand['edge'].background)[::-1], (x - cand['edge'].x0) / cand['edge'].xs),
                  'box': _box_jacobian(x, cand['box'])[0]}
        for kind, F in models.items():
            assert np.sum(((y - F) / s) ** 2) == pytest.approx(cand[kind].rss, rel=1e-12), (n, kind)
        assert {k: r.npar for k, r in cand.items()} == {'peak': 5, 'edge': 5, 'box': 7}
        assert c.fit.kind == min(cand, key=lambda k: cand[k].rss + 2 * cand[k].npar) == 'box'
        F, J = _box_jacobian(x, cand['box'])
        step, e = _at_its_least_chi2(F, J, y, s)
        assert np.max(np.abs(step)) < 1e-3, n
        b = c.fit.peaks[0]
        assert b.centre_err == pytest.approx(0.5 * np.hypot(e[0], e[1]), rel=2e-5)
        assert b.fwhm_err == pytest.approx(np.hypot(e[0], e[1]), rel=2e-5)
        assert b.height_err == pytest.approx(e[4], rel=2e-5)


def test_a_scan_shape_fit_without_sigma_scales_its_errors_by_the_residual():
    """#799 item 5, as the derivation writes it: a curve with a point of σ 0 is fitted without σ, each point at the
    neighbours' scatter ŝ = med|Δ²y − med Δ²y| / (0.6745 √6), and its errors are the covariance's times √(χ²/(n − k))
    (curve_fit's absolute_sigma off; a synthetic box of 41 points, seed 11: 2e-5, as the weighted fit's, measured
    2e-7; the scale here 0.54, down), so the least AIC is n ln(χ²/n) + 2k."""
    from lss_core.fitcore import peaks
    rng = np.random.default_rng(11)
    x = np.linspace(-2.3, -2.1, 41)
    y = 100 + 900 * (_phi(x, -2.24, 0.03) - _phi(x, -2.16, 0.03)) + rng.normal(0, 5, x.size)
    sigma = np.full(x.size, 5.0)
    sigma[0] = 0.0
    r = peaks.fit_scan(x, y, None if np.any(sigma <= 0) else sigma)
    d2 = np.diff(y, 2)
    s_hat = np.median(np.abs(d2 - np.median(d2))) / 0.6745 / np.sqrt(6)
    s = np.full(x.size, s_hat)
    assert r.kind == 'box' and r.candidates['box'].rss == pytest.approx(
        np.sum(((y - _box_jacobian(x, r)[0]) / s) ** 2), rel=1e-12)
    n = x.size
    assert r.kind == min(r.candidates, key=lambda k: n * np.log(r.candidates[k].rss / n) + 2 * r.candidates[k].npar)
    F, J = _box_jacobian(x, r)
    step, e = _at_its_least_chi2(F, J, y, s)
    scale = np.sqrt(r.rss / (n - 7))
    assert np.max(np.abs(step)) < 1e-3 and abs(scale - 1) > 0.05
    assert r.peaks[0].centre_err == pytest.approx(0.5 * np.hypot(e[0], e[1]) * scale, rel=2e-5)
    assert r.peaks[0].height_err == pytest.approx(e[4] * scale, rel=2e-5)


@needs_nx
def test_the_beam_height_is_the_median_of_its_accepted_rising_edges():
    """Experiment.beam_height of NX's sample-height scans 4, 5, 10 and 13: each scan's y = N/M with s = √(max(N, 1) +
    (0.01 N)²)/M is fitted by the box at its least χ² (the step left below 1e-3 of each error, measured 4e-5); the
    guards as written accept 5, 10 and 13 and refuse 4 (its first point 54 % of the peak: the rise not scanned from
    its foot); the height is 1.0645 × the median of the accepted rising FWHMs and its spread their sd over the
    median (1e-12; measured equal): 0.0333 mm."""
    from lss_core import dose
    from lss_core.experiment import Experiment
    from lss_core.fitcore import peaks
    exp = Experiment(SPEC)
    bh = exp.beam_height([4, 5, 10, 13])
    widths = {}
    for n in (4, 5, 10, 13):
        cols = exp.scans[n].columns
        N, M = np.asarray(cols['Pilatus'], float), np.asarray(cols['Monc'], float)
        x, y, s = np.asarray(cols['Sample_H'], float), N / M, np.sqrt(np.maximum(N, 1) + (0.01 * N) ** 2) / M
        o = np.argsort(x)
        x, y, s = x[o], y[o], s[o]
        r = peaks.fit_box(x, y, s)
        (c1, w1), (c2, w2) = r.edges
        frac = _phi(x, c1, w1)
        ok = (y[0] < 0.25 * y.max() and np.sum((frac > 0.1) & (frac < 0.9) & (x < 0.5 * (c1 + c2))) >= 2
              and x[0] <= c1 <= x[-1] and c2 - c1 > 3 * w1 / (2 * np.sqrt(2 * np.log(2))) and r.chi2_dof <= 20)
        if ok:                                  # an accepted edge's box is at its least χ² (the refused scan's
            F, J = _box_jacobian(x, r)          # 15 points are not: it stopped on the rise)
            assert np.max(np.abs(_at_its_least_chi2(F, J, y, s)[0])) < 1e-3, n
            widths[n] = w1
    assert sorted(widths) == [e.scan for e in bh.edges] == [5, 10, 13] and [e.scan for e in bh.refused] == [4]
    assert 'foot' in bh.refused[0].why
    assert [e.fwhm for e in bh.edges] == [widths[n] for n in (5, 10, 13)]
    w = np.array(list(widths.values()))
    assert bh.height_mm == pytest.approx(np.sqrt(2 * np.pi) / (2 * np.sqrt(2 * np.log(2))) * np.median(w), rel=1e-12)
    assert dose.HEIGHT_PER_RISE_FWHM == pytest.approx(1.0645, abs=5e-5)
    assert bh.uncertainty_rel == pytest.approx(np.std(w, ddof=1) / np.median(w), rel=1e-12)
    assert bh.height_mm == pytest.approx(0.0333, abs=1e-4)


def test_the_beam_width_is_the_median_of_its_slit_profiles(tmp_path):
    """Experiment.beam_width of two synthetic S1 slit scans of a Gaussian beam of σ 0.35 mm (41 points, Poisson
    counts on 50, seeds 1 and 2): a 0.1 mm gap moved across (a peak; its variance less g²/12) and one blade (an
    edge). Each profile's FWHM is its scan-shape fit's, of the counts as recorded with s = √(max(C, 1) + (0.01 C)²),
    with the gap's correction, and the width √(2π) × their median over 2√(2 ln 2) (1e-12; measured equal); both
    read the truth within 3 % (measured 0.02 % and 0.12 %)."""
    import synth
    from scipy.stats import norm
    from lss_core.experiment import Experiment
    from lss_core.fitcore import peaks
    sig, g, x = 0.35, 0.1, np.linspace(-1.5, 1.5, 41)
    shapes = ((norm.cdf((x + g / 2) / sig) - norm.cdf((x - g / 2) / sig), 'dscan s1hc -1.5 1.5 40 1', 'S1hc', 1),
              (norm.cdf(x / sig), 'dscan s1l -1.5 1.5 40 1', 'S1L', 2))
    texts = []
    for k, (shape, command, motor, seed) in enumerate(shapes, 1):
        c = np.random.default_rng(seed).poisson(2e5 * shape / shape.max() + 50).astype(float)
        texts.append(synth.spec_scan(k, 'slit', [motor, 'Seconds', 'Monc', 'Pilatus'],
                                     np.column_stack([x, np.ones_like(x), np.full_like(x, 1e5), c]), command=command,
                                     image=False, motors={'S1L': g / 2, 'S1R': g / 2}))
    exp = Experiment(synth.write_spec(str(tmp_path / 'slit'), texts))
    bw = exp.beam_width([1, 2])
    G = 2 * np.sqrt(2 * np.log(2))
    want = []
    for n, kind in ((1, 'peak'), (2, 'edge')):
        cols = exp.scans[n].columns                        # x as the file holds it (6 digits)
        xs, c = np.asarray(cols[next(iter(cols))], float), np.asarray(cols['Pilatus'], float)
        r = peaks.fit_scan(xs, c, np.sqrt(np.maximum(c, 1) + (0.01 * c) ** 2))
        assert r.kind == kind
        w = r.peaks[0].fwhm
        want.append(G * np.sqrt((w / G) ** 2 - g ** 2 / 12) if kind == 'peak' else w)
    assert [p.kind for p in bw.profiles] == ['peak', 'edge']
    assert np.allclose([p.fwhm for p in bw.profiles], want, rtol=1e-12, atol=0)
    assert bw.width_mm == pytest.approx(np.sqrt(2 * np.pi) * np.median(want) / G, rel=1e-12)
    assert all(abs(p.sigma / sig - 1) < 0.03 for p in bw.profiles)


def test_g_l2_g_l3_and_the_absorber_ratio_are_their_least_squares():
    """g_l2 and g_l3 (alignment.fit_g_l2, fit_g_l3; leastsq) are the ordinary least-squares line of the centres on
    sin α: L̂ = −Σ(c − c̄)(sin α − mean)/Σ(sin α − mean)², ô = c̄ + L̂ mean (5 synthetic centres to 3 decimals, seed 3:
    5e-8, measured 3.5e-10, leastsq's tolerance); the nominal centres are ô − L̂ sin α. The absorber ratio
    (fit_absorber_ratio) fits y = ln(N M̄ / (M t)) (exact) by ln S − x ln r − τ S/r^x at its least sum of squares
    (Poisson counts from S = 3e6/s, r = 1.6, τ = 0.2 µs, seed 3: the Gauss–Newton step left below 1e-8 of each
    parameter, measured 3e-11), started from the data where the fixed start stalls."""
    from lss_core import alignment as al
    rng = np.random.default_rng(3)
    alpha = np.array([0.05, 0.08, 0.1, 0.13, 0.15])
    cen = np.round(0.12 - 678.0 * np.sin(np.radians(alpha)) + rng.normal(0, 0.004, alpha.size), 3)
    S = np.sin(np.radians(alpha))
    L = -np.sum((cen - cen.mean()) * (S - S.mean())) / np.sum((S - S.mean()) ** 2)
    o = cen.mean() + L * S.mean()
    for f in (al.fit_g_l2(alpha, cen, [670.0] * 5), al.fit_g_l3(alpha, cen, [678.0] * 5, [420.0] * 5)):
        assert f.length == pytest.approx(L, rel=5e-8) and f.offset == pytest.approx(o, abs=5e-8)
        assert np.allclose(f.new_nominal, f.offset - f.length * S, rtol=1e-12, atol=0)
    x = np.arange(0, 9, dtype=float)
    monc = np.round(1e5 * (1 + 0.01 * rng.standard_normal(x.size)))
    sec = np.ones(x.size)
    counts = rng.poisson(al.AbsorberRatio(x, x, 3e6, 1.6, 2e-7).model(x) * monc / monc.mean()).astype(float)
    fa = al.fit_absorber_ratio(x, counts, monc, sec)
    y = np.log(counts * monc.mean() / (monc * sec))
    assert np.array_equal(fa.y, y) and fa.start == 'data' and fa.converged
    p = np.array([fa.source, fa.ratio, fa.dead])

    def res(q):
        return y - np.log(q[0]) + x * np.log(q[1]) + q[2] * q[0] / q[1] ** x
    J = np.column_stack([(res(p + dp) - res(p - dp)) / (2 * dp[j]) for j, dp in
                         enumerate(np.diag(1e-6 * p))])
    assert np.max(np.abs(np.linalg.lstsq(J, -res(p), rcond=None)[0] / p)) < 1e-8
    assert fa.ratio == pytest.approx(1.6, rel=0.01)


# ---- Dynamics and burns (#960 item 5)
DB = 'Dynamics and burns'


def _db_record(reduction='Experiment.burn', recipe="burn = exp.burn(14)\nprint(burn.summary())", gain=True):
    if reduction == 'Experiment.dynamics':
        prov = Provenance.combined([_prov('pilatus', reduction='Experiment.cut'),
                                    _prov('vortex', rows=(Factors.of(2, 0, 2e5, 1.0, real_live=1.01),),
                                          reduction='Experiment.fluorescence')], reduction)
    elif reduction == 'Experiment.burn_fluorescence':
        prov = _prov('vortex', rows=(Factors.of(1, 0, 1e5, 1.0, real_live=1.01),), reduction=reduction)
    else:
        prov = dataclasses.replace(_prov('pilatus', reduction=reduction), gain_applied=gain)
    return _with_recipe(prov, recipe) if recipe else prov


def test_dynamics_formulas_follow_its_record():
    """The Dynamics and burns steps under each record: a GID burn (its frames a cut's, read by the template, its
    trends with the errors from the scatter), a reflectivity burn (Reflectivity's frames, no template, the errors as
    given), a fluorescence burn (a run's line made a burn) and a run (its clock; no trend); the estimator the recipe
    names chooses the readings' formula; without a recipe the default is written and said."""
    gid = _own_ops(D.derive(_db_record()), DB)
    assert list(gid) == [s.name for s in chains.EXPERIMENTS[DB].steps]
    assert [o.math.applied for o in gid.values()] == [True, True, False, False, True, True]
    assert r'B_k\,S(x)' in gid['Frame readings'].math.value and 'scatter' in gid['Trends'].math.why
    assert r'\mathrm{AICc}_f' in gid['Trends'].math.value and gid['Trends'].math.refs[:2] == (D.BURNHAM, D.HURVICH)
    moments = _own_ops(D.derive(_db_record(recipe="burn = exp.burn(14, estimator='moments')")), DB)
    assert r'm_{2,k}' in moments['Frame readings'].math.value and 'companion' not in moments['Frame readings'].math.why
    refl = _own_ops(D.derive(_db_record(gain=False)), DB)
    assert not refl['Frame readings'].math.applied and 'QAICc' in refl['Trends'].math.why
    assert "Reflectivity's" in refl['Burn frames'].math.why
    fluo = _own_ops(D.derive(_db_record('Experiment.burn_fluorescence',
                                        "res = exp.burn_fluorescence([1], window=(6.0, 6.8), errors=None)\n")), DB)
    assert [o.math.applied for o in fluo.values()] == [False, False, True, True, True, False]
    run = _own_ops(D.derive(_db_record('Experiment.dynamics', "run = exp.dynamics([1, 2, 3], dose='monitor')")), DB)
    assert [o.math.applied for o in run.values()] == [False, False, True, False, False, True]
    assert not _own_ops(D.derive(_db_record('Experiment.dynamics', 'run = exp.dynamics([1, 2])')), DB)['Dose'].math.applied
    bare = _own_ops(D.derive(_db_record(recipe=None)), DB)
    assert D.NOT_RECORDED in bare['Frame readings'].math.why and 'shoulder separated' not in bare['Burn frames'].math.why


@needs_nx
def test_a_gid_burn_is_its_frames_cut_and_read_by_the_separated_template():
    """NX scan 14, a GID burn (Experiment.burn's defaults: 'separated', the clock): each frame's t is its measured
    start less the first's plus half its count (exact); its rows are the signal rows of the mean frame of N/M, and
    its profile the Line cuts' Pix H cut over them (measured equal). The reference: T = the mean profile less its chord,
    P = T − S − a − b(x − c*), S the Gaussian shoulder fitted outside ±1.5 FWHM (its least squares: the step left
    below 1e-3 of its errors, measured 1e-6), c = Σ P x / Σ P. Each frame: I = A w Δx Σ P, x̄ = c + δ, FWHM = w FWHM(P)
    (1e-12; measured equal), σ_I = Δx Σ P √((w σ_A)² + (A σ_w)² + 2 A w Cov_Aw) with the covariance (Jᵀ S⁻² J)⁻¹ of
    the written model's analytic Jacobian (1e-10; measured 3e-14). Each frame is at its least χ²: fitted again from
    there, its parameters move by less than 0.05 of their errors (measured 4.3e-4) and χ² falls by less than 1e-4
    (measured 1.6e-6). The template is 0 outside the window, so the model jumps where an end point's stretched
    position leaves it (1 to 6 points a frame here): a Gauss–Newton step is no test there."""
    from scipy.interpolate import CubicSpline
    from scipy.optimize import least_squares
    from lss_core import burn
    from lss_core.experiment import Experiment
    from lss_core.images import read_pilatus
    exp = Experiment(SPEC)
    r = exp.burn(14)
    idx, cols = r.points, exp.scans[14].columns
    st = np.asarray(exp.point_times(14).start, float)[idx]
    s = np.asarray(cols['Seconds'], float)[idx]
    assert r.kind == 'gid' and np.array_equal(r.t, st - st[0] + s / 2)
    frames = [f for f in exp.frames([14]) if f.index in idx]
    mean = np.mean([np.asarray(read_pilatus(f.path), float) / f.monitor for f in frames], axis=0)
    assert burn.signal_rows(mean) == r.rows
    cut = exp.cut([14], 'Pix H', r.rows, axes='Q', points={14: idx})
    assert all(np.array_equal(np.asarray(a, float), b, equal_nan=True) for a, b in zip(cut.cuts, r.profiles))
    ref, x = r.reference, r.profiles[0][:, 0]
    sel = (x >= r.window[0]) & (x <= r.window[1])
    xw, m = x[sel], np.mean([p[:, 1] for p in r.profiles], axis=0)[sel]
    T = m - burn._baseline(xw, m)
    assert np.array_equal(T, ref['shape'])
    h, ms, sg = ref['shoulder']
    c0, w0 = ref['found']['centre'], ref['found']['fwhm']
    S = h * np.exp(-0.5 * ((xw - ms) / sg) ** 2)
    line = np.column_stack([np.ones_like(xw), xw - c0])
    ab = np.linalg.lstsq(line, T - S - ref['peak'], rcond=None)[0]
    assert np.allclose(T - S - line @ ab, ref['peak'], rtol=0, atol=1e-12 * np.max(np.abs(T)))
    out = np.abs(xw - c0) > 1.5 * w0
    p5 = np.array([h, ms, sg, ab[0], ab[1]])

    def g(p):
        return p[0] * np.exp(-0.5 * ((xw - p[1]) / p[2]) ** 2) + p[3] + p[4] * (xw - c0)
    Jg = np.column_stack([(g(p5 + dp) - g(p5 - dp))[out] / (2 * dp[j]) for j, dp in
                          enumerate(np.diag(1e-7 * np.abs(p5)))])
    res = T[out] - g(p5)[out]
    cov5 = np.linalg.inv(Jg.T @ Jg) * (res @ res) / (out.sum() - 5)
    assert np.max(np.abs(np.linalg.lstsq(Jg, res, rcond=None)[0] / np.sqrt(np.diag(cov5)))) < 1e-3
    P, c = ref['peak'], ref['peak_centre']
    dx = float(np.median(np.abs(np.diff(xw))))
    assert c == pytest.approx(np.sum(P * xw) / np.sum(P), rel=1e-12)
    assert ref['peak_area'] == pytest.approx(dx * np.sum(P), rel=1e-12)
    spline = CubicSpline(xw, P, bc_type='natural', extrapolate=False)
    for k, (prof, det) in enumerate(zip(r.profiles, r.frame_fits)):
        y, sk = prof[sel, 1], prof[sel, 2]
        A, d, w, B, b0, b1 = det['params']
        u = c + (xw - c - d) / w
        v, dv = (np.nan_to_num(spline(u, nu)) for nu in (0, 1))
        J = np.column_stack([v, -A * dv / w, -A * dv * (xw - c - d) / w ** 2, S, np.ones_like(xw), xw - c])
        Jw = J / sk[:, None]
        cov = np.linalg.inv(Jw.T @ Jw)
        e = np.sqrt(np.diag(cov))

        def resid(q, y=y, sk=sk):
            vq = np.nan_to_num(spline(c + (xw - c - q[1]) / q[2]))
            return (y - (q[0] * vq + q[3] * S + q[4] + q[5] * (xw - c))) / sk
        again = least_squares(resid, det['params'], x_scale=e, xtol=1e-15, ftol=1e-15, gtol=1e-15)
        assert np.max(np.abs((again.x - det['params']) / e)) < 0.05, k
        assert np.sum(resid(det['params']) ** 2) - np.sum(again.fun ** 2) < 1e-4, k
        assert not det['held']
        vals = [r.values[q][0][k] for q in ('intensity', 'centre', 'fwhm', 'shoulder')]
        assert np.allclose(vals, [A * w * ref['peak_area'], c + d, w * ref['peak_fwhm'], B * ref['shoulder_area']],
                           rtol=1e-12, atol=0)
        assert np.allclose(det['errors'], e, rtol=1e-10, atol=0)
        assert r.values['intensity'][1][k] == pytest.approx(ref['peak_area'] * np.sqrt(
            (w * e[0]) ** 2 + (A * e[2]) ** 2 + 2 * A * w * cov[0, 2]), rel=1e-10)


@needs_nx
def test_a_burn_s_trends_are_their_aicc_comparison():
    """NX 14's trends (burn.analyse, trends.compare, errors 'scatter'): the constant and the line are the weighted
    least-squares fits of the readings, their χ² divided by χ²_G/ν_G of the most general model G (the double
    exponential), σ scaled by its root; AICc = χ² + 2k + 2k(k + 1)/(n − k − 1); the weights exp(−Δ/2)/Σ; stable
    where AICc(constant) − AICc(line) ≤ 2; the best the least AICc; the intensity's change time, from the line (the
    constant beats every changing model), is 0.05 |c/s| (1e-9: the crossing interpolated on a grid, exact for a
    line; measured 1e-15)."""
    from lss_core.experiment import Experiment
    r = Experiment(SPEC).burn(14)
    for q, cmp in r.trends.items():
        y, s = (np.asarray(v, float) for v in r.values[q])
        ok = np.isfinite(y) & np.isfinite(s) & (s > 0)
        t, y, s = r.t[ok], y[ok], s[ok]
        n = t.size
        within = [f for f in cmp.fits.values() if f.ok and not f.at_bound]
        G = max(within, key=lambda f: (f.k, -f.chi2))          # the most general model within the τ bound
        assert G.chi2 == pytest.approx(n - G.k, rel=1e-12)      # its χ² scaled to its own dof
        var = cmp.scatter_factor ** 2
        for model, A in (('constant', np.ones((n, 1))), ('linear', np.column_stack([np.ones(n), t]))):
            Aw = A / s[:, None]
            p = np.linalg.lstsq(Aw, y / s, rcond=None)[0]
            chi2 = float(np.sum((y / s - Aw @ p) ** 2)) / var
            f = cmp.fits[model]
            k = A.shape[1]
            assert f.chi2 == pytest.approx(chi2, rel=1e-10) and np.allclose(f.params, p, rtol=1e-10, atol=0)
            assert f.criterion == pytest.approx(chi2 + 2 * k + 2 * k * (k + 1) / (n - k - 1), rel=1e-10)
        crit = {m: f.criterion for m, f in cmp.fits.items() if f.ok}
        wts = {m: np.exp(-0.5 * (c - min(crit.values()))) for m, c in crit.items()}
        assert all(cmp.fits[m].weight == pytest.approx(wts[m] / sum(wts.values()), rel=1e-12) for m in crit)
        assert cmp.stable == (crit['constant'] - crit['linear'] <= 2) and cmp.best == min(crit, key=crit.get)
    i = r.trends['intensity']
    c, sl = i.fits['linear'].params
    assert i.change.model == 'linear' and i.change.best == pytest.approx(0.05 * abs(c / sl), rel=1e-9)


def test_a_dynamics_run_and_a_fluorescence_burn_are_their_clock(tmp_path):
    """A synthetic interleaved run (tests/synthetic/dynamics: 3 GID scans of 3 frames, 3 MCA scans of 2 spectra,
    expected counts) with the dose in Monc counts: a frame's t = (T + s/2 − t0)/60, a spectrum's (#D − ρ/2 − t0)/60
    (its #D read as saved after counting), t0 the first start (exact); each track's peak in a frame is the frame
    fit's nearest to the reference centre within the larger FWHM; d = 2π/Q, L = 0.9·2π/w with their errors (exact);
    the dose at each exposure's middle Σ_before d + d/2, every exposure in time order (exact). A synthetic
    fluorescence burn (tests/synthetic/mca_burn, 8 spectra, seed 1): t = 60 t_mca and its values the run's line
    (exact), its trends with the errors as given."""
    from synthetic import dynamics as sd, mca_burn
    from lss_core import dose as dosemod, dynamics, timing
    from lss_core.experiment import Experiment
    spec, _truth = sd.make_run(str(tmp_path / 'run'), steps=3, frames=3, spectra=2)
    exp = Experiment(spec)
    run = exp.dynamics(sorted(exp.scans), dose='monitor')
    starts, mid_g, mid_m, per_m = [], [], [], []
    for n in run.gid_scans:
        idx = [f.index for f in exp.frames([n])]
        st = np.asarray(exp.point_times(n).start, float)[idx]
        starts.append(st[0])
        mid_g += list(st + np.asarray(exp.scans[n].columns['Seconds'], float)[idx] / 2)
    sp = exp.spectra(run.mca_scans)
    for n in run.mca_scans:
        items = [(data, p) for (sc, _num, data, p) in sp if sc == n]
        end = np.array([timing.parse_date(p['Date']) for _d, p in items]) - (dynamics._offset(exp, n) or 0.0)
        real = np.array([float(p['Time'][1]) for _d, p in items])
        starts.append(end[0] - real[0])
        mid_m += list(end - real / 2)
        params, _src = dynamics._borrowed(exp, n, run.gid_scans)
        per_m += list(dosemod.scan_dose({'Monc': [float(d.get('Monc')) for d, _p in items], 'Seconds': list(real),
                                         'L': [float(p['Q'][2]) for _d, p in items]}, params, unit='monitor').per_point)
    t0 = min(starts)
    assert run.t0 == t0 and np.array_equal(run.t_gid, (np.sort(mid_g) - t0) / 60)
    assert np.array_equal(run.t_mca, (np.sort(mid_m) - t0) / 60)
    widths = {p.centre: p.fwhm for p in run.reference.peaks}
    for tr in run.tracks:
        for i, f in enumerate(run.fits):
            near = [p for p in f.peaks if abs(p.centre - tr.ref) <= max(p.fwhm, widths[tr.ref])]
            best = min(near, key=lambda p: abs(p.centre - tr.ref))
            assert (tr.centre[i], tr.area[i], tr.fwhm[i]) == (best.centre, best.area, best.fwhm)
        (dd, de), (q, qe) = tr.value('d'), tr.value('centre')
        assert np.array_equal(dd, 2 * np.pi / q) and np.array_equal(de, 2 * np.pi * qe / q ** 2)
        (L, Le), (w, we) = tr.value('coherence'), tr.value('fwhm')
        assert np.allclose(L, 0.9 * 2 * np.pi / w, rtol=1e-15) and np.allclose(Le, 0.9 * 2 * np.pi * we / w ** 2,
                                                                               rtol=1e-15)
    ev = [(run.t_gid[k], exp.dose(sc, [pt], unit='monitor').per_point[0], 'g', k) for k, (sc, pt) in
          enumerate(run.frames)]
    ev += [(run.t_mca[j], v, 'm', j) for j, v in enumerate(per_m)]
    total, dg, dm = 0.0, np.zeros(len(run.t_gid)), np.zeros(len(run.t_mca))
    for _t, v, kind, k in sorted(ev, key=lambda e: e[0]):
        (dg if kind == 'g' else dm)[k] = total + v / 2
        total += v
    assert np.array_equal(run.dose_gid, dg) and np.array_equal(run.dose_mca, dm)
    spec2, _ = mca_burn.write(str(tmp_path / 'fb'), npts=8, decay=1e-3, seed=1)
    res = Experiment(spec2).burn_fluorescence([1], window=(6.0, 6.8))
    assert np.array_equal(res.t, 60 * res.dynamics.t_mca)
    assert np.array_equal(res.values['intensity'][0], res.dynamics.line[0])
    assert res.trends['intensity'].scatter_factor is None


@needs_nx
def test_a_burn_s_dose_is_its_monitor_through_the_absorbers_in_photons():
    """NX 14's dose (dose.scan_dose as Experiment.burn asks it): each point's photons M / (φ A), φ Monc's counts per
    incident photon at the scan's energy and gain with the dark rate subtracted at M/t (flux.photon_factor), A the
    calibrated foils at its #A (exact); per mm² × sin α / (W H); at each exposure's middle Σ_before d + d/2 (1e-12;
    measured equal)."""
    from lss_core import absorbers, cuts, dose, flux
    from lss_core.experiment import Experiment
    exp = Experiment(SPEC)
    sc = exp.scans[14]
    d = exp.dose(14)
    M, t = (np.asarray(sc.columns[k], float) for k in ('Monc', 'Seconds'))
    e = absorbers.energy_kev(sc.parameters['Wavelength'])
    A = dose.absorber_factor(sc.parameters)[0]
    phi = np.array([flux.photon_factor(sc.parameters['MoncGain'], e, m / s)[0] for m, s in zip(M, t)])
    assert d.unit == 'photons' and A > 1 and np.array_equal(d.per_point, M / phi / A)
    per = exp.dose(14, beam_mm=(1.0, 0.04))
    alpha = dose.point_incidence(sc.columns, sc.parameters, list(range(len(M))))
    assert np.allclose(per.per_point, M / phi / A * np.sin(alpha) / 0.04, rtol=1e-12, atol=0)
    assert np.allclose(d.cumulative(), np.cumsum(d.per_point) - d.per_point / 2, rtol=1e-12, atol=0)
