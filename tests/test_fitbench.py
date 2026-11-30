"""The fitbench catalog (docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md, phase 1)."""
import pytest

from fitbench import registry as R


def _tiny(**over):
    ch = (R.Choice('width', 'width', (R.Option('free', 'free'), R.Option('fixed_resolution', 'fixed'))),)
    parts = dict(
        sources=(R.DataSource('synthetic', 'synthetic end to end', 'exact', 'the shootout', 'in_repo'),),
        axes=(R.ConditionAxis('signal', 'signal', (R.Level('low', 'low'),)),),
        experiments=(R.ExperimentType('xfntr', 'XFNTR curve', 'shape', 'worst point', 'a Qz curve',
                                      {'width': ('free',)}, ('worst_point',)),),
        choices=ch,
        engines=(R.Engine('reader', 'the reader', 'in_repo', 'lss_core', {'width': ('free', 'fixed_resolution')}),),
        methods=(R.Method('p1', 'reader', 'Poisson fit', {'width': 'free'}),),
        studies=(R.Study('shootout', 'the shootout', ('tests/tools/xrf_shootout.py',), (), (), ('synthetic',),
                         ('xfntr',), ('signal',), ('p1',), ('bias',)),),
    )
    parts.update(over)
    return R.Registry(**parts)


def test_a_consistent_registry_validates():
    assert _tiny().validate() == []


def test_duplicate_ids_are_reported():
    reg = _tiny(methods=(R.Method('p1', 'reader', 'a', {'width': 'free'}),
                         R.Method('p1', 'reader', 'b', {'width': 'free'})))
    assert any('duplicate' in p and 'p1' in p for p in reg.validate())


def test_unknown_references_are_reported():
    reg = _tiny(methods=(R.Method('p1', 'nosuch', 'a', {'width': 'free'}),))
    assert any('nosuch' in p for p in reg.validate())
    reg = _tiny(studies=(R.Study('s', 's', (), (), (), ('nosource',), ('xfntr',), (), ('p1',), ('bias',)),))
    assert any('nosource' in p for p in reg.validate())


def test_a_method_must_set_every_choice_and_stay_inside_its_engine():
    reg = _tiny(methods=(R.Method('p1', 'reader', 'a', {}),))
    assert any('width' in p for p in reg.validate())
    eng = (R.Engine('reader', 'r', 'in_repo', 'lss_core', {'width': ('free',)}),)
    reg = _tiny(engines=eng, methods=(R.Method('p1', 'reader', 'a', {'width': 'fixed_resolution'}),))
    assert any('fixed_resolution' in p for p in reg.validate())


def test_none_means_the_choice_does_not_apply():
    reg = _tiny(methods=(R.Method('p1', 'reader', 'a', {'width': None}),))
    assert reg.validate() == []


def test_unknown_scores_and_statuses_are_reported():
    reg = _tiny(sources=(R.DataSource('synthetic', 's', 'exact', 'x', 'someday'),))
    assert any('someday' in p for p in reg.validate())
    reg = _tiny(studies=(R.Study('s', 's', (), (), (), ('synthetic',), ('xfntr',), (), ('p1',), ('speed',)),))
    assert any('speed' in p for p in reg.validate())


def test_by_id_finds_an_entry():
    assert _tiny().by_id('methods', 'p1').engine == 'reader'
    with pytest.raises(KeyError):
        _tiny().by_id('methods', 'nope')


def test_the_default_registry_validates():
    from fitbench.registry import default_registry
    assert default_registry().validate() == []


def test_gaps_name_the_untested_cells():
    from fitbench import matrix
    from fitbench.registry import default_registry
    reg = default_registry()
    g = matrix.gaps(reg)
    cells = {(r['source'], r['experiment'], r['engine']) for r in g if r['kind'] == 'cell'}
    assert ('synthetic', 'exafs', 'reader') in cells               # no EXAFS study yet
    assert ('synthetic', 'xfntr', 'reader') not in cells           # the shootout's XFNTR curves
    assert ('blank_synthetic_line', 'xfntr', 'reader') in cells    # no study ran XFNTR curves on real blanks
    assert ('synthetic', 'detection_limit', 'reader') in cells     # nor false signal on synthetic spectra
    assert [r['reason'] for r in g][0] == 'not run'                # the gaps to act on come first
    assert all(r['reason'] == 'no data yet' for r in g if r['source'] == 'reference_standard')
    assert all(r['reason'] == 'engine planned' for r in g if r['engine'] == 'gamma')
    # phase 4's engines are in the repository: their cells are 'not run' until their grid runs are committed
    assert all(r['reason'] != 'engine planned' for r in g if r['engine'] in ('template', 'sherpa', 'bayes'))


def test_render_is_deterministic(tmp_path):
    from fitbench import render
    render.main(['--out', str(tmp_path / 'a')])
    render.main(['--out', str(tmp_path / 'b')])
    for f in ('catalog.md', 'gaps.csv'):
        assert (tmp_path / 'a' / f).read_bytes() == (tmp_path / 'b' / f).read_bytes()
    text = (tmp_path / 'a' / 'catalog.md').read_text(encoding='utf-8')
    for heading in ('## Data sources', '## Conditions', '## Experiment types', '## Choices', '## Engines',
                    '## Methods', '## Studies', '## Coverage', '## Gaps'):
        assert heading in text


# ---- phase 2, task 1: registry hardening ------------------------------------------------------------------

def test_dict_fields_are_read_only():
    from fitbench.methods import METHODS
    from fitbench.engines import ENGINES
    from fitbench.experiments import EXPERIMENTS
    with pytest.raises(TypeError):
        METHODS[0].choices['width'] = 'x'
    with pytest.raises(TypeError):
        METHODS[0].params['half_width_fwhm'] = 3
    with pytest.raises(TypeError):
        ENGINES[0].supports['width'] = ()
    with pytest.raises(TypeError):
        EXPERIMENTS[0].appropriate['width'] = ()


def test_a_read_only_field_is_a_copy():
    d = {'width': 'free'}
    m = R.Method('p1', 'reader', 'Poisson fit', d)
    d['width'] = 'fixed_resolution'
    assert m.choices['width'] == 'free'


def test_entries_with_dict_fields_hash_by_id():
    m = R.Method('p1', 'reader', 'Poisson fit', {'width': 'free'}, {'half_width_fwhm': 2})
    assert hash(m) == hash('p1')
    assert {m: 1}[m] == 1
    g = R.Engine('reader', 'the reader', 'in_repo', 'lss_core', {'width': ('free',)})
    assert hash(g) == hash('reader')
    x = R.ExperimentType('xfntr', 'XFNTR curve', 'shape', 'worst point', 'a Qz curve', {'width': ('free',)},
                         ('worst_point',))
    assert hash(x) == hash('xfntr')
    from fitbench.methods import METHODS
    assert len({hash(m) for m in METHODS}) == len(METHODS)


def test_method_key_is_its_id():
    m = R.Method('p1', 'reader', 'Poisson fit', {'width': 'free'})
    assert m.key() == ('p1',)


def test_the_reader_defaults_carry_their_dates():
    from fitbench.methods import METHODS
    label = {m.id: m.label for m in METHODS}
    assert '2026-11-24' in label['p1'] and '2026-11-26' in label['p1']
    assert 'since 2026-11-24' not in label['p1']
    assert 'since 2026-11-26' in label['p1p3']


def test_the_full_window_is_labelled_as_its_range():
    from fitbench.choices import CHOICES
    full = {o.id: o for c in CHOICES if c.id == 'window' for o in c.options}['full']
    assert '1.5 keV' in full.label and '0.6 keV' in full.label
    assert 'whole spectrum' not in full.label


def test_self_consistency_bias_is_its_own_score():
    from fitbench import render
    from fitbench.studies import STUDIES
    assert 'self_bias' in R.SCORES
    assert 'self_bias' in render.SCORE_LABELS
    real = {s.id: s for s in STUDIES}['real_series']
    assert 'self_bias' in real.scores and 'bias' not in real.scores


def test_all_options_come_from_the_choices():
    from fitbench.choices import CHOICES
    from fitbench.engines import ALL_OPTIONS
    assert ALL_OPTIONS == {c.id: tuple(o.id for o in c.options) for c in CHOICES}


def test_root_is_the_repository_root():
    from pathlib import Path
    import fitbench
    assert isinstance(fitbench.ROOT, Path)
    assert (fitbench.ROOT / 'fitbench' / 'registry.py').is_file()
    assert (fitbench.ROOT / 'tests' / 'tools' / 'xrf_shootout.py').is_file()
