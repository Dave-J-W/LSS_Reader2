"""How a result was made (#960; the owner, 2027-01-01: "Lay the groundwork for flowcharts and auto-generated latex and
other provenance metadata that fully explain the mathematical operations performed on the data"): a result's
derivation, built from its provenance and the chains (lss_core.derivation).

The check that the mathematics written down is the code's: on real frames (the public NX file), the value a reduction
gave times the normalisation number the derivation writes, n = M / (A(n) g), is the frame's counts as read from its
file, under every divisor and with the absorbers or the gain off (the invariant table of docs/physics_notes.md)."""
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
    assert set(D.MATH) == want
    assert set(D.DONE) <= set(chains.EXPERIMENTS)


def test_the_recipe_s_defaults_are_the_methods():
    """The positional arguments and keyword defaults the formulas read when a recorded call leaves them out are
    Experiment's own (a default changed in the code must be changed here too)."""
    import inspect
    from lss_core.experiment import Experiment
    for method, names in D.POSITIONAL.items():
        sig = inspect.signature(getattr(Experiment, method)).parameters
        assert tuple(list(sig)[1:len(names) + 1]) == names, method
        own = getattr(Experiment, {'gisaxs_cut': 'gisaxs', 'gisaxs_track': 'gisaxs'}.get(method, method))
        params = dict(inspect.signature(own).parameters, **sig)
        for key, value in D.DEFAULTS.get(method, {}).items():
            assert params[key].default == value, (method, key)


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
    assert all(not o.math.value and o.math.why == D.TO_COME for o in own)        # their formulas are to come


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


def test_latex_is_balanced_and_escapes_its_text():
    t = _full().to_latex(standalone=True)
    assert t.startswith('\\documentclass') and t.rstrip().endswith('\\end{document}')
    assert t.count('\\begin{align*}') == t.count('\\end{align*}') > 5
    assert t.count('\\begin{enumerate}') == t.count('\\end{enumerate}') == 1
    assert "\\'" not in t                              # an escaped quote in a raw string would set an accent
    assert '50 \\% and a\\_b' in t and D.tex('#$&') == '\\#\\$\\&'
    assert D.tex('C − 1, σ √n') == 'C $-$ 1, $\\sigma$ $\\surd$n' and D.tex('Ω') == '$\\Omega$'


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
    return [_cut_record(summed=True, fit=fits), _cut_record(summed=False, ignore_negative=True),
            _cut_record(summed=True, errors='legacy'), _cut_record(recipe=False),
            _cut_record(background=False, direction='Q V', rng=(-0.01, 0.01), axes='beta-alpha'),
            _cut_record(background=False, direction='Pix H', rng=(50, 56), axes='Qxy'),
            _cut_record(background=False, direction='Q H', rng=(0.02, 0.03), axes='Qxy'),
            _cut_record(background=False, direction='Q H', rng=(0.02, 0.03))]


def test_the_sidecar_carries_the_derivation_and_the_command_line_renders_it(tmp_path, capsys):
    prov = _prov('pilatus', P(by='time'), 'Experiment.cut', errors='budget', flat_field_reading='exact')
    path = prov.save(str(tmp_path / 'run'))
    saved = json.load(open(path, encoding='utf-8'))
    assert saved['version'] == 3 and saved['flat_field_reading'] == 'exact' and saved['errors'] == 'budget'   # 3: #961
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
