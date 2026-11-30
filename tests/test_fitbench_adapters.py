# tests/test_fitbench_adapters.py: the adapters (fitbench.adapters) and the equal-terms test (spec section 6b)
import ast
import inspect
from pathlib import Path

import pytest

from fitbench import adapters as A
from fitbench.engines import ENGINES
from fitbench.methods import CHOICE_IDS, METHODS

ENGINE = {e.id: e for e in ENGINES}
TOOLS = Path(__file__).resolve().parent / 'tools'
TUNED_FUNCTIONS = {'xeray': 'xeray_t', 'pymca': 'pymca_t', 'pyxrf': 'pyxrf_t', 'larch': 'larch_t',
                   'readereach': 'reader_each'}


def _realised_options(engine):
    out = set()
    for _, c in A.candidates(engine):
        out |= {(ch, o) for ch, o in c.items() if o is not None}
    return out


# ---- the interface --------------------------------------------------------------------------------------

def test_defaults_are_the_reference_methods_choices():
    assert A.REFERENCE == {'reader': 'p1p3', 'xeray': 'xeray', 'pymca': 'pymca', 'pyxrf': 'pyxrf', 'larch': 'larch'}
    by_id = {m.id: m for m in METHODS}
    for e, ref in A.REFERENCE.items():
        assert A.DEFAULTS[e] == dict(by_id[ref].choices), e
        assert set(A.DEFAULTS[e]) == set(CHOICE_IDS)


def test_parse_reads_ids_as_xrf_tune_does():
    assert A.parse('pymca:tails=0/bg=s15/width=free') == ('pymca', {'tails': '0', 'bg': 's15', 'width': 'free'})
    assert A.parse('readereach:m=p1p3+credible') == ('readereach', {'m': 'p1p3+credible'})
    assert A.parse('p1p2p3') == ('p1p2p3', {})


def test_unknown_engines_choices_and_options_are_refused():
    with pytest.raises(ValueError):
        A.realise('nonesuch', {})
    with pytest.raises(ValueError):
        A.realise('pymca', {'colour': 'red'})
    with pytest.raises(ValueError):
        A.realise('pymca', {'shape': 'square'})


def test_an_option_the_engine_does_not_declare_is_not_supported():
    mid, why = A.realise('xeray', {'shape': 'tails'})
    assert mid is None and why.startswith('not supported by the engine') and 'shape tails' in why


def test_a_planned_engine_is_not_run():
    mid, why = A.realise('sherpa', {'statistics': 'wstat'})
    assert mid is None and 'planned' in why
    assert A.candidates('sherpa') == []


def test_a_combination_no_knob_makes_says_what_is_missing():
    # the reader's data weights exist only without the escape step (fit_data): from p1p3 it is a gap
    mid, why = A.realise('reader', {'statistics': 'data_weights'})
    assert mid is None
    assert why.startswith('the tool has no knob for it yet') and 'fit_data' in why and 'escape ignore' in why


def test_the_task_2_knobs_are_realised():
    base = A.choices_of('pyxrf:bgw=0.5/wt=data')
    assert A.realise('pyxrf', dict(base, escape='model')) == ('pyxrf:bgw=0.5/wt=data/esc=1', 'realised')
    base = A.choices_of('larch:scatter=full/each=0')
    assert A.realise('larch', dict(base, width='free')) == ('larch:scatter=full/each=0/width=free', 'realised')


def test_one_factor_from_another_base():
    base = A.choices_of('pyxrf:bgw=0.5/wt=data')
    got = {(ch, o): mid for ch, o, mid, _ in A.one_factor('pyxrf', base)}
    assert got[('escape', 'model')] == 'pyxrf:bgw=0.5/wt=data/esc=1'
    assert got[('statistics', 'model_weights')] == 'pyxrf:bgw=0.5/wt=model'
    assert got[('error', 'none')] == 'pyxrf'     # the plain id: no error reported (fitbench.methods)


# ---- the decoder agrees with fitbench.methods, both ways ------------------------------------------------------

def test_every_registered_method_reads_the_same_here():
    for m in METHODS:
        if m.engine in A.IN_REPO:
            assert A.engine_of(m.id) == m.engine, m.id
            assert A.choices_of(m.id) == dict(m.choices), m.id


def test_a_registered_id_is_returned_wherever_one_has_the_choices():
    registered = {m.id: m for m in METHODS}
    for m in METHODS:
        if m.engine not in A.IN_REPO:
            continue
        mid, why = A.realise(m.engine, dict(m.choices))
        assert mid in registered, (m.id, mid, why)
        assert dict(registered[mid].choices) == dict(m.choices), (m.id, mid)


def test_every_realised_registered_id_has_the_asked_choices():
    registered = {m.id: m for m in METHODS}
    for e in A.IN_REPO:
        for ch, o, mid, _ in A.one_factor(e):
            if mid in registered:
                assert dict(registered[mid].choices) == dict(A.DEFAULTS[e], **{ch: o}), mid


# ---- the ids are ones the tools run ----------------------------------------------------------------------------

def _tool_signatures():
    tree = ast.parse((TOOLS / 'xrf_tune.py').read_text(encoding='utf-8'))
    out = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in TUNED_FUNCTIONS.values():
            args = node.args.args[3:]                        # after cond, spectra, counts
            defaults = [d.value for d in node.args.defaults]
            out[node.name] = dict(zip([a.arg for a in args], defaults[-len(args):] if args else []))
    return out


def test_the_knobs_are_the_tools_knobs():
    sigs = _tool_signatures()
    for lib, fn in TUNED_FUNCTIONS.items():
        tool = sigs[fn]
        mine = {k: d for k, d, _ in A.KNOBS[lib]}
        for k in set(mine) | set(tool):
            assert k in mine and k in tool, (lib, k)
            assert mine[k] == tool[k], (lib, k, mine[k], tool[k])


def test_the_plain_ids_are_the_shootouts():
    tree = ast.parse((TOOLS / 'xrf_shootout.py').read_text(encoding='utf-8'))
    tuples = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Tuple):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in ('READER', 'SINGLE_OPTIONS', 'CREDIBLE', 'OTHERS'):
                    tuples[t.id] = {e.value for e in node.value.elts}
    shootout = set().union(*tuples.values())
    for e in A.IN_REPO:
        for mid, _ in A.candidates(e):
            lib, o = A.parse(mid)
            if ':' not in mid:
                assert mid in shootout, mid
            elif lib == 'readereach':
                assert o['m'] in shootout, mid
            else:
                assert set(o) <= {k for k, _, _ in A.KNOBS[lib]}, mid


def test_every_candidate_makes_only_declared_choices():
    for e in A.IN_REPO:
        for mid, c in A.candidates(e):
            for ch, o in c.items():
                assert o is None or o in ENGINE[e].supports[ch], (e, mid, ch, o)


# ---- the equal-terms test ----------------------------------------------------------------------------------

def test_every_declared_option_is_realised_or_listed():
    listed = {(e, ch, o) for e, ch, o, _ in A.NOT_RUNNABLE}
    assert all(why for *_, why in A.NOT_RUNNABLE)
    for eng in ENGINES:
        if eng.id in ('recommender', 'ml_recommender'):
            continue                                         # they delegate: they run what the engines run
        realised = _realised_options(eng.id)
        for ch, opts in eng.supports.items():
            for o in opts:
                assert ((ch, o) in realised) != ((eng.id, ch, o) in listed), (eng.id, ch, o)
                if (ch, o) in realised:
                    base = next(c for _, c in A.candidates(eng.id) if c[ch] == o)
                    assert A.realise(eng.id, base)[0] is not None, (eng.id, ch, o)


def test_no_knob_is_named_after_a_truth_field():
    assert 'condition' not in inspect.signature(A.realise).parameters
    seen = set()
    for e in A.IN_REPO:
        for mid, _ in A.candidates(e):
            names = set(A.parse(mid)[1]) | set(A.knobs(mid))
            seen |= names
            for name in names:
                assert not any(t in name.lower() for t in A.TRUTH_FIELDS), (mid, name)
            assert A.realise(e, A.choices_of(mid))[0] is not None, mid
    # every tool knob was looked at
    assert {k for lib in A.KNOBS for k, _, _ in A.KNOBS[lib]} <= seen


# the grid's changes that switch between a plain id and its tuned base: they differ in the error reported only
PLAIN_ERROR_VARIANTS = {('xeray', 'error', 'sqrt_counts'), ('larch', 'error', 'none')}


def test_every_grid_change_turns_exactly_one_knob():
    from fitbench import grid
    found = set()
    for bench in grid.BENCHES:
        for v in [v for part in grid.PARTS for v in grid.variants(bench, part)]:
            ka, kb = A.knobs(v.base), A.knobs(v.method)
            turned = {k for k in set(ka) | set(kb) if ka.get(k) != kb.get(k)}
            form = v.engine != 'reader' and (':' in v.base) != (':' in v.method)
            key = (v.engine, v.choice, v.option)
            if key in PLAIN_ERROR_VARIANTS:
                found.add(key)
                assert form and not turned, v               # the same knobs: only the function differs
            else:
                assert not form and len(turned) == 1, (v, turned)
    assert found == PLAIN_ERROR_VARIANTS


# What would hand a fit the truth: on a condition (xrf_shootout.XCond) its ``lines`` ({family: photons}) and the
# synthetic spectra it makes (``spectrum``, ``twin``); on a synthetic spectrum (tests/synthetic/mca.Spectrum) its
# ``photons``, ``lines``, ``parts``, ``expected``, ``part`` and ``energy_true``; on a result row its ``truth``,
# ``ratio`` and ``area``. The fits may read ``energy``, the condition's ``elements``, ``target``, ``line``,
# ``fwhm``, ``beam``, ``detector``, ``calib`` and ranges: what a user tells a fit.
TRUTH_ATTRIBUTES = {'photons', 'line_photons', 'lines', 'parts', 'expected', 'part', 'energy_true', 'spectrum',
                    'twin', 'truth', 'true', 'ratio', 'area', 'family_photons'}


def test_the_tuned_fits_read_no_truth():
    tree = ast.parse((TOOLS / 'xrf_tune.py').read_text(encoding='utf-8'))
    defs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    todo, seen = list(TUNED_FUNCTIONS.values()), set()
    while todo:                                     # the tuned functions and every helper of the file they call
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        for node in ast.walk(defs[name]):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in defs:
                todo.append(node.func.id)
    assert {'xeray_series', 'pymca_series', '_pymca_theory_t', 'narrow_range', '_sk_escape', '_larch_range',
            '_larch_fit_t'} <= seen
    for name in seen:
        for node in ast.walk(defs[name]):
            if isinstance(node, ast.Attribute):
                assert node.attr not in TRUTH_ATTRIBUTES, (name, node.attr, node.lineno)
            if isinstance(node, ast.Name):
                assert node.id != 'family_photons', (name, node.lineno)
            if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
                assert node.slice.value not in TRUTH_ATTRIBUTES, (name, node.slice.value, node.lineno)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'getattr':
                raise AssertionError('%s reads an attribute by name (line %d)' % (name, node.lineno))


def test_the_default_realises_the_reference_id():
    for e, ref in A.REFERENCE.items():
        assert A.realise(e, A.DEFAULTS[e]) == (ref, 'realised')


def test_one_factor_changes_exactly_one_choice():
    for e in A.IN_REPO:
        rows = A.one_factor(e)
        assert rows, e
        for ch, o, mid, why in rows:
            assert o != A.DEFAULTS[e][ch] and o in ENGINE[e].supports[ch]
            if mid is None:
                assert why.startswith('the tool has no knob for it yet'), (e, ch, o, why)
                continue
            got = A.choices_of(mid)
            changed = {c for c in CHOICE_IDS if got[c] != A.DEFAULTS[e][c]}
            assert changed == {ch} and got[ch] == o, (e, mid, changed)
        expect = {(ch, o) for ch, opts in ENGINE[e].supports.items() for o in opts if o != A.DEFAULTS[e][ch]}
        assert {(ch, o) for ch, o, _, _ in rows} == expect, e


def test_one_factor_keeps_the_references_other_settings():
    got = {(ch, o): mid for ch, o, mid, _ in A.one_factor('xeray')}
    assert got[('error', 'fit')] == 'xeray:win=2/wt=0'          # XeRay's box, ± 2 FWHM, as the reference
    got = {(ch, o): mid for ch, o, mid, _ in A.one_factor('pymca')}
    assert got[('shape', 'tails')] == 'pymca_tails'
    # a registered id wins over a closer unregistered one: the narrow window is registered with SNIP 15 only
    assert got[('window', 'lines_1kev')] == 'pymca:tails=0/bg=s15/range=narrow'


def test_near_keeps_the_bases_other_knob_settings():
    # without near the registered narrow window (SNIP 15) wins; near the tuned base it keeps SNIP 30
    base = 'pymca:tails=0/bg=s30'
    asked = dict(A.choices_of(base), window='lines_1kev')
    assert A.realise('pymca', asked)[0] == 'pymca:tails=0/bg=s15/range=narrow'
    assert A.realise('pymca', asked, near=base) == ('pymca:tails=0/bg=s30/range=narrow', 'realised')
    got = {(ch, o): mid for ch, o, mid, _ in A.one_factor('pymca', base=A.choices_of(base), near=base)}
    assert got[('window', 'lines_1kev')] == 'pymca:tails=0/bg=s30/range=narrow'
    # a tuned base gets tuned ids where both forms have the choices (the plain ids are other functions)
    assert got[('shape', 'tails')] == 'pymca:tails=1/bg=s30'
    assert A.realise('pymca', A.choices_of(base), near=base)[0] == base
    # a method id as the base is the same as its choices with near
    assert A.one_factor('pymca', base) == A.one_factor('pymca', A.choices_of(base), near=base)
    for ch, o, mid, _ in A.one_factor('pymca', base):
        if mid is not None:
            assert sum(v != A.knobs(base)[k] for k, v in A.knobs(mid).items()) <= 1 or ch == 'background', mid
    with pytest.raises(ValueError):
        A.realise('pymca', asked, near='xeray:win=2/wt=0')
