"""The one engine's fields as Fit setup rows (#739 step 9; step 9a, pull request #804, added the fields): the pull on a
freed tail length and what it pulls toward (#773, ``ElementsOptions.shape_pull`` / ``shape_pull_target``), the line
test (``line_test``: 'off' or 'on'; 'nocheck' is internal and has no choice) and the fallback's core
(``fallback_core``). Each is an Advanced row at today's value, so that every built-in fits as before; ``to_options``
carries each to the engine, and says where one cannot act. No fit is run here: the engine's own tests cover what
each field does (tests/test_shape_pull.py, tests/test_line_test.py, tests/test_model_fit.py)."""
import copy

import pytest

from lss_core.fitcore import elements as E
from lss_core.fitcore import presets as P

ROWS = {'line.pull_length_ev': 0.0, 'line.pull_target': 'held', 'statistics.line_test': 'off',
        'statistics.fallback_core': 'gaussian'}


def test_the_rows_are_advanced_at_todays_values():
    for path, default in ROWS.items():
        row = next(o for o in P.OPTIONS if o.path == path)
        assert row.default == default and row.tier == 'advanced' and row.part == 'advanced', path
        assert row.acts_on == 'elements' and row.status is None and not row.filed, path
        assert row.path in P.TAB_ONLY
    assert next(o for o in P.OPTIONS if o.path == 'statistics.line_test').allowed == ('off', 'on')   # no 'nocheck'
    assert set(next(o for o in P.OPTIONS if o.path == 'line.pull_target').allowed) == set(E.PULL_TARGETS)
    assert set(next(o for o in P.OPTIONS if o.path == 'statistics.fallback_core').allowed) == set(E.FALLBACK_CORES)
    for key in (('line.pull_target', 'law'), ('statistics.line_test', 'on'), ('statistics.fallback_core', 'preset')):
        assert P.CHOICE_NOTES[key]


@pytest.mark.parametrize('pid', [b['meta']['id'] for b in P.BUILT_IN])
def test_every_built_in_gives_the_engine_its_defaults(pid):
    """Each built-in gives the engine its defaults for these rows, but for the tail: a built-in with the tail on
    frees its length at each point and pulls it 10 eV toward each series' own law in rate (#773, the owner's answer
    of 2026-12-19); one without a tail has no pull."""
    eo = P.to_options(P.built_in(pid)).elements
    d = E.ElementsOptions()
    if P.built_in(pid)['line']['tail']['on']:
        assert (eo.shape_free, eo.shape_pull, eo.shape_pull_target) == (('tail_kev',), {'tail_kev': 0.010}, 'law')
    else:
        assert (eo.shape_pull, eo.shape_pull_target) == (d.shape_pull, d.shape_pull_target)
    assert (eo.line_test, eo.fallback_core, eo.fallback, eo.limits) == \
        (d.line_test, d.fallback_core, d.fallback, d.limits)


def _with(**paths):
    p = copy.deepcopy(P.built_in('tail'))
    for path, v in paths.items():
        P.set_path(p, path.replace('__', '.'), v)
    return P.to_options(p)


def test_to_options_carries_each_row_to_the_engine():
    po = _with(line__free_length=True, line__pull_length_ev=20.0, line__pull_target='law',
               statistics__line_test='on', statistics__fallback_core='preset', statistics__fallback=False,
               statistics__limits=False)
    eo = po.elements
    assert eo.shape_pull == {'tail_kev': pytest.approx(0.02)} and eo.shape_pull_target == 'law'
    assert (eo.line_test, eo.fallback_core, eo.fallback, eo.limits) == ('on', 'preset', False, False)
    assert not any('pull' in w for w in po.words)


def test_a_pull_that_cannot_act_is_said_and_left_out():
    held = _with(line__free_length=False, line__pull_length_ev=20.0)     # the tail's length held
    assert held.elements.shape_pull is None
    assert any(w.startswith("the tail length's pull: the length is held") for w in held.words)
    p = copy.deepcopy(P.built_in('gauss'))
    P.set_path(p, 'line.pull_length_ev', 20.0)
    off = P.to_options(p)
    assert off.elements.shape_pull is None
    assert any(w.startswith("the tail length's pull: the tail is off") for w in off.words)
    law = _with(line__pull_length_ev=0.0, line__pull_target='law')        # the law, but no pull
    assert law.elements.shape_pull_target == 'law' and law.elements.shape_pull is None
    assert any(w.startswith('the tail length pulled toward its law: no pull acts') for w in law.words)


def test_a_stored_preset_without_the_rows_reads_them_at_their_defaults():
    p = copy.deepcopy(P.built_in('tail'))
    for path in ROWS:
        sec, key = path.split('.')
        p[sec].pop(key)
    q, words = P.validate(p)
    assert all(P._leaf(q, path) == v for path, v in ROWS.items())
    assert not any(path in w for w in words for path in ROWS)


def test_the_fallback_and_limits_rows_say_they_act_on_both_fits():
    """M1 of the review: since the line test's row (#739 step 9) the Fallback and Limits rows reach the per-element
    fit too, where the line test is on; their rows said "sum fit only"."""
    from views import fitsetupcontrols as C
    for path in ('statistics.fallback', 'statistics.limits'):
        row = next(o for o in P.OPTIONS if o.path == path)
        assert row.acts_on == 'both', path
        assert 'line test on' in row.label and 'sum fit only' not in C.short_tip(row), path
