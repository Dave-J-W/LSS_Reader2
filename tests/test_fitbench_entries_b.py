import os
import sys

import pytest

from fitbench import engines, methods

sys.path.insert(0, os.path.join(os.getcwd(), 'tests', 'tools'))


def _run_ids():
    import ast
    ids = set()
    src = open('tests/tools/xrf_shootout.py', encoding='utf-8').read()
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in ('READER', 'SINGLE_OPTIONS', 'OTHERS'):
            ids |= set(ast.literal_eval(node.value))
    # xrf_tune's lists, evaluated without importing the fitting libraries
    ns = {}
    tune = open('tests/tools/xrf_tune.py', encoding='utf-8').read()
    for name in ('VARIANTS', 'PROBES', 'PROBES2', 'SERIES'):
        start = tune.index('\n%s = ' % name) + 1
        end = tune.index('\n\n', start)
        exec(tune[start:end], ns)
    for v in ns['VARIANTS'].values():
        ids |= set(v)
    for name in ('PROBES', 'PROBES2', 'SERIES'):
        ids |= set(ns[name])
    return ids


def test_engine_ids():
    assert {e.id for e in engines.ENGINES} == {'reader', 'xeray', 'pymca', 'pyxrf', 'larch', 'sherpa', 'gamma',
                                                'bayes', 'template', 'recommender', 'ml_recommender'}


def test_every_run_method_is_registered():
    registered = {m.id for m in methods.METHODS}
    missing = _run_ids() - registered
    assert not missing, sorted(missing)


def test_methods_have_plain_labels_and_known_engines():
    eng = {e.id for e in engines.ENGINES}
    for m in methods.METHODS:
        assert m.engine in eng and m.label and ':' not in m.label, m.id


@pytest.mark.skipif(not os.path.exists('fitbench/choices.py'), reason='task 2')
def test_engines_and_methods_validate_with_the_choices():
    from fitbench import choices, registry as R
    reg = R.Registry((), (), (), choices.CHOICES, engines.ENGINES, methods.METHODS, ())
    assert reg.validate() == []
