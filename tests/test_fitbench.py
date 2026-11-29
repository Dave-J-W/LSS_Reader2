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
    assert all(r['reason'] == 'engine planned' for r in g if r['engine'] == 'sherpa')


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
