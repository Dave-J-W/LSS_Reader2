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
def test_every_step_of_every_chain_has_its_mathematics_and_nothing_else_does():
    want = {(k, s.name) for k, steps in chains.CHAINS.items() for s in steps}
    assert set(D.MATH) == want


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
    background part has every Pilatus step and none of GID's own; the frames' part leaves at GID's Gain as before."""
    frames, back = D.derive(prereduce.with_background(
        _prov('pilatus', reduction='Experiment.gid'),
        _prov('pilatus', reduction='background', background_factor=1.0))).parts
    assert [o.step for o in back.operations] == [s.name for s in chains.CHAINS['pilatus']]
    assert 'Normalise the frame' not in [o.step for o in frames.operations if o.kind == 'pilatus']
    assert any(o.kind == 'GID' for o in frames.operations) and not any(o.kind == 'GID' for o in back.operations)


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


@pytest.mark.skipif(shutil.which('pdflatex') is None, reason='no pdflatex here')
def test_the_latex_compiles(tmp_path):
    """Every chain's words and formulas, in a record of parts of all three kinds of data."""
    rows = (Factors.of(4, 0, 1.0e5, 1.0, absorber=0, absorber_factor=1.0, real_live=1.1),)
    whole = Provenance.combined([_prov('pilatus', P(bad_pixel_iterations=1), errors='budget',
                                       flat_field_reading='exact'),
                                 _prov('vortex', rows=rows), _prov('columns', P(by='time'), rows=rows)],
                                'Experiment.dynamics')
    src = tmp_path / 'derivation.tex'
    src.write_text(D.derive(whole).to_latex(standalone=True), encoding='utf-8')
    r = subprocess.run(['pdflatex', '-interaction=nonstopmode', '-halt-on-error', src.name], cwd=str(tmp_path),
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-2000:]
    assert (tmp_path / 'derivation.pdf').stat().st_size > 1000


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
