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
# phase 4's engines, each in its own module of tests/tools (xrf_tune.TUNED imports them): library -> (module, function)
NEW_FUNCTIONS = {'template': ('xrf_template', 'template_t'), 'sherpa': ('xrf_sherpa', 'sherpa_t'),
                 'bayes': ('xrf_bayes', 'bayes_t'),
                 # phase 6: the hybrid recommender (it delegates to the others through xrf_tune.run_method)
                 'recommender': ('xrf_recommend', 'recommend_t')}
NEW_REFERENCE = {'template': 'template:win=2/series=1', 'sherpa': 'sherpa:stat=cash/bkg=poly',
                 'bayes': 'bayes:win=2/series=1'}


def _realised_options(engine):
    out = set()
    for _, c in A.candidates(engine):
        out |= {(ch, o) for ch, o in c.items() if o is not None}
    return out


# ---- the interface --------------------------------------------------------------------------------------

def test_defaults_are_the_reference_methods_choices():
    assert A.REFERENCE == dict({'reader': 'p1p3', 'xeray': 'xeray', 'pymca': 'pymca', 'pyxrf': 'pyxrf',
                                'larch': 'larch'}, **NEW_REFERENCE)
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
    mid, why = A.realise('gamma', {})
    assert mid is None and 'planned' in why
    assert A.candidates('gamma') == []
    assert not any(e in ('template', 'sherpa', 'bayes') for e, *_ in A.NOT_RUNNABLE)


def test_the_new_engines_ids_round_trip():
    for e, ref in NEW_REFERENCE.items():
        assert e in A.IN_REPO and A.engine_of(ref) == e
        assert A.realise(e, A.DEFAULTS[e]) == (ref, 'realised')
        for mid, c in A.candidates(e):
            assert A.engine_of(mid) == e and A.choices_of(mid) == c, mid
            assert A.parse(mid)[0] == e and set(A.parse(mid)[1]) <= set(A.knobs(mid)), mid
            assert A.realise(e, c, near=mid) == (mid, 'realised'), mid      # an id is its own nearest
            k = A.knobs(mid)
            assert A.knobs(A.format_id(e, k)) == k, mid                     # the written id reads back
    # the choices each setting makes
    assert A.choices_of('template:win=2/series=0')['series'] == 'each'
    assert A.choices_of('sherpa:stat=wstat/bkg=template')['statistics'] == 'wstat'
    assert A.choices_of('sherpa:stat=cash/bkg=template')['background'] == 'template'
    assert A.choices_of('sherpa:stat=cash/bkg=poly')['error'] == 'profile'
    assert A.choices_of('bayes:win=2/series=1/width=detector')['width'] == 'fixed_resolution'
    assert A.choices_of('bayes:win=2/series=1/esc=0')['escape'] == 'ignore'
    assert A.choices_of('bayes:win=2/series=1')['error'] == 'posterior'
    # settings that are not choices change no choice
    for mid in ('template:win=2/series=1/exp=10', 'template:win=2/series=1/smooth=5',
                'template:win=2/series=1/terr=1', 'bayes:win=2/series=1/prior=jeffreys'):
        base = mid.rsplit('/', 1)[0]
        assert A.choices_of(mid) == A.choices_of(base), mid
    for (e, knob), words in A.SETTINGS.items():
        assert knob in {k for k, _, _ in A.KNOBS[e]} and words
    # W needs the measured blank: no id has it on a quadratic, and the decoder refuses one
    assert not any('wstat' in m and 'bkg=template' not in m for m, _ in A.candidates('sherpa'))
    with pytest.raises(ValueError):
        A.choices_of('sherpa:stat=wstat/bkg=poly')


def test_the_new_engines_one_factor_changes():
    got = {(ch, o): (mid, why) for ch, o, mid, why in A.one_factor('bayes', 'bayes:win=2/series=1')}
    # width: from the sum -> fixed at the stated resolution, one factor
    assert got[('width', 'fixed_resolution')] == ('bayes:win=2/series=1/width=detector', 'realised')
    assert got[('escape', 'ignore')][0] == 'bayes:win=2/series=1/esc=0'
    assert got[('series', 'each')][0] == 'bayes:win=2/series=0'
    got = {(ch, o): mid for ch, o, mid, _ in A.one_factor('template', 'template:win=2/series=1')}
    assert got == {('series', 'each'): 'template:win=2/series=0'}
    # Sherpa: W is not one factor from Cash on a quadratic, but is from Cash on the measured blank
    got = {(ch, o): (mid, why) for ch, o, mid, why in A.one_factor('sherpa', 'sherpa:stat=cash/bkg=poly')}
    assert got[('statistics', 'wstat')][0] is None and 'background template' in got[('statistics', 'wstat')][1]
    assert got[('background', 'template')][0] == 'sherpa:stat=cash/bkg=template'
    got = {(ch, o): mid for ch, o, mid, _ in A.one_factor('sherpa', 'sherpa:stat=cash/bkg=template')}
    assert got[('statistics', 'wstat')] == 'sherpa:stat=wstat/bkg=template'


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
    out = {}
    wanted = {('xrf_tune', fn) for fn in TUNED_FUNCTIONS.values()} | set(NEW_FUNCTIONS.values())
    for module in {m for m, _ in wanted}:
        tree = ast.parse((TOOLS / (module + '.py')).read_text(encoding='utf-8'))
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and (module, node.name) in wanted:
                args = node.args.args[3:]                        # after cond, spectra, counts
                defaults = [d.value for d in node.args.defaults]
                out[(module, node.name)] = dict(zip([a.arg for a in args], defaults[-len(args):] if args else []))
    return out


def test_xrf_tune_available_refuses_an_unknown_tuned_library(monkeypatch):
    monkeypatch.syspath_prepend(str(TOOLS))
    import xrf_tune
    with pytest.raises(ValueError, match='nosuch'):
        xrf_tune.available(['template:win=2/series=1', 'nosuch:a=1'])
    ok, notes = xrf_tune.available(['template:win=2/series=1', 'bayes:win=2/series=1'])
    assert ok == ['template:win=2/series=1', 'bayes:win=2/series=1'] and notes == []


def test_xrf_tune_dispatches_the_new_engines():
    tree = ast.parse((TOOLS / 'xrf_tune.py').read_text(encoding='utf-8'))
    tuned = next(n.value for n in tree.body if isinstance(n, ast.Assign) and any(
        isinstance(t, ast.Name) and t.id == 'TUNED' for t in n.targets))
    got = {k.value: v for k, v in zip(tuned.keys, tuned.values)}
    for lib, (module, fn) in NEW_FUNCTIONS.items():
        assert isinstance(got[lib], ast.Attribute) and (got[lib].value.id, got[lib].attr) == (module, fn), lib
    # imported at module level (the workers re-import xrf_tune), and Sherpa itself only inside xrf_sherpa's function
    top = {a.name for n in tree.body if isinstance(n, ast.Import) for a in n.names}
    assert {m for m, _ in NEW_FUNCTIONS.values()} <= top and 'sherpa' not in top
    sherpa = ast.parse((TOOLS / 'xrf_sherpa.py').read_text(encoding='utf-8'))
    assert not any(isinstance(n, (ast.Import, ast.ImportFrom)) and 'sherpa' in ast.dump(n) for n in sherpa.body)


def test_the_knobs_are_the_tools_knobs():
    sigs = _tool_signatures()
    for lib, fn in list(TUNED_FUNCTIONS.items()) + list(NEW_FUNCTIONS.items()):
        tool = sigs[fn if isinstance(fn, tuple) else ('xrf_tune', fn)]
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
    # the recommender (not realised from choices: it delegates) names the experiment type only
    for mid in [m.id for m in METHODS if m.engine == 'recommender']:
        names = set(A.parse(mid)[1]) | set(A.knobs(mid))
        seen |= names
        assert not any(t in name.lower() for name in names for t in A.TRUTH_FIELDS), mid
    # every tool knob was looked at
    assert {k for lib in A.KNOBS for k, _, _ in A.KNOBS[lib]} <= seen


# the grid's changes that switch between a plain id and its tuned base: they differ in the error reported only
PLAIN_ERROR_VARIANTS = {('xeray', 'error', 'sqrt_counts'), ('larch', 'error', 'none')}
# the grid's named settings that are not choices (fitbench.grid.SETTING_VARIANTS): one knob, but no choice changes
SETTING_VARIANTS = {('template', 'exp=10'), ('template', 'smooth=5'), ('template', 'terr=1'),
                    ('bayes', 'prior=jeffreys')}


def test_every_grid_change_turns_exactly_one_knob():
    from fitbench import grid
    found, settings = set(), set()
    for bench in grid.BENCHES:
        for v in [v for part in grid.PARTS for v in grid.variants(bench, part)]:
            ka, kb = A.knobs(v.base), A.knobs(v.method)
            turned = {k for k in set(ka) | set(kb) if ka.get(k) != kb.get(k)}
            form = v.engine != 'reader' and (':' in v.base) != (':' in v.method)
            key = (v.engine, v.choice, v.option)
            if key in PLAIN_ERROR_VARIANTS:
                found.add(key)
                assert form and not turned, v               # the same knobs: only the function differs
            elif v.choice is None:                          # a named setting: its knob, and no choice changed
                settings.add((v.engine, v.option))
                knob, _, value = v.option.partition('=')
                assert turned == {knob} and kb[knob] == value and (v.engine, knob) in A.SETTINGS, v
                assert A.choices_of(v.base) == A.choices_of(v.method), v
            else:
                assert not form and len(turned) == 1, (v, turned)
    assert found == PLAIN_ERROR_VARIANTS
    assert settings == SETTING_VARIANTS


# What would hand a fit the truth: on a condition (xrf_shootout.XCond) its ``lines`` ({family: photons}) and the
# synthetic spectra it makes (``spectrum``, ``twin``); on a synthetic spectrum (tests/synthetic/mca.Spectrum) its
# ``photons``, ``lines``, ``parts``, ``expected``, ``part`` and ``energy_true``; on a result row its ``truth``,
# ``ratio`` and ``area``. The fits may read ``energy``, the condition's ``elements``, ``target``, ``line``,
# ``fwhm``, ``beam``, ``detector``, ``calib`` and ranges: what a user tells a fit.
TRUTH_ATTRIBUTES = {'photons', 'line_photons', 'lines', 'parts', 'expected', 'part', 'energy_true', 'spectrum',
                    'twin', 'truth', 'true', 'ratio', 'area', 'family_photons'}
# The excitation scatter's own settings, on the condition (xrf_shootout.XCond) or an XFNTR curve (SeriesCond), are
# the truth of the background: the elastic counts (``elastic``), the continuum's level and slope (``background``,
# ``slope``), the Compton model (``compton``), the calibration's true drift from the stated one (``offset``,
# ``gain``), and a curve's sample and elastic floor (``sample``, ``floor``). A fit is told none of them. They are
# flagged where read straight off a name (``cond.compton``, ``sc.floor``), not through another attribute: the
# names are common, and ``cond.beam.compton`` (the Compton energy of the stated beam and angle) or Sherpa's
# ``self.back.offset`` (its polynomial's origin) are not the scatter's settings.
SCATTER_ATTRIBUTES = {'elastic', 'background', 'slope', 'compton', 'offset', 'gain', 'sample', 'floor'}


# The scanned modules of tests/tools: xrf_tune and phase 4's engines, with the measured blank's source, and phase 6's
# recommender.
SCANNED = ('xrf_tune', 'xrf_template', 'xrf_template_source', 'xrf_sherpa', 'xrf_bayes', 'xrf_recommend')
# What may read a truth attribute, by (module, function): attribute. Only the template's source, and only to make the
# blank: an independent draw of the condition's excitation scatter alone, which is what a separately measured blank
# is on the synthetic bench (the plan's "What a measured blank is here"). It calls the condition's own model of the
# scatter with no fluorescence line (``_scatter``: the generator's ``spectrum`` with no lines, its ``expected``
# counts; ``_series_scatter`` the same per point of an XFNTR curve) and draws its own Poisson sample from those
# counts on a seed stream the data never use (``template_parts``). To make the scatter it must read the scatter's
# own settings (the elastic, continuum, slope, Compton model and calibration drift; for an XFNTR curve its sample
# and elastic floor): that is the model of the scatter, the separately measured blank's truth, never the line's.
# ``_is_twin`` compares the condition with its clean twin (``twin``) to give the twin's noise-free flat blank. None
# of them reads the line's photons.
ALLOWED_TRUTH = {
    ('xrf_template_source', '_is_twin'): {'twin'},
    ('xrf_template_source', '_scatter'): {'spectrum', 'elastic', 'background', 'slope', 'compton', 'offset', 'gain'},
    ('xrf_template_source', '_series_scatter'): {'spectrum', 'expected', 'elastic', 'background', 'slope',
                                                 'compton', 'offset', 'gain', 'sample', 'floor'},
    ('xrf_template_source', 'template_parts'): {'expected'},
    # the reader's option reads its own fit's result: the area of the line the reader's fit found
    # (lss_core.fitcore.peaks.Peak.area, the fit's estimate, as xrf_shootout.reader does), not a result row's truth
    ('xrf_recommend', 'reader_option'): {'area'},
}


def _scan_defs():
    """{(module, name): node} of every top-level function and class of the scanned modules, and each module's
    import names: {module: {local name: (module, attribute | None)}}, from imports anywhere in the file."""
    defs, names = {}, {}
    for module in SCANNED:
        tree = ast.parse((TOOLS / (module + '.py')).read_text(encoding='utf-8'))
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
                defs[(module, n.name)] = n
        local = names.setdefault(module, {})
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    local[a.asname or a.name] = (a.name, None)
            elif isinstance(n, ast.ImportFrom):
                for a in n.names:
                    local[a.asname or a.name] = (n.module, a.name)
    return defs, names


def _callees(module, node, defs, names):
    """The scanned functions a function calls: its own module's by name, another scanned module's through its
    import (``ts.template_parts``, or ``resample`` imported from xrf_template)."""
    out = []
    for n in ast.walk(node):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        if isinstance(f, ast.Name):
            if (module, f.id) in defs:
                out.append((module, f.id))
            elif f.id in names[module] and names[module][f.id][1] and names[module][f.id] in defs:
                out.append(names[module][f.id])
        elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
            mod = names[module].get(f.value.id, (None, None))
            if mod[1] is None and (mod[0], f.attr) in defs:
                out.append((mod[0], f.attr))
    return out


def test_the_tuned_fits_read_no_truth():
    defs, names = _scan_defs()
    todo = [('xrf_tune', fn) for fn in TUNED_FUNCTIONS.values()] + list(NEW_FUNCTIONS.values())
    seen = set()
    while todo:                                     # the tuned functions and every scanned helper they call
        key = todo.pop()
        if key in seen:
            continue
        seen.add(key)
        todo += _callees(key[0], defs[key], defs, names)
    names_seen = {n for _, n in seen}
    assert {'xeray_series', 'pymca_series', '_pymca_theory_t', 'narrow_range', '_sk_escape', '_larch_range',
            '_larch_fit_t'} <= names_seen
    # phase 4's functions and their helpers, through to the measured blank's source
    assert {('xrf_template', 'template_t'), ('xrf_template', 'fit'), ('xrf_template', 'amplitudes'),
            ('xrf_template', 'resample'), ('xrf_template', 'smoothed'), ('xrf_template', '_profile'),
            ('xrf_template', '_error'), ('xrf_template', '_series_template_var'),
            ('xrf_template_source', 'template_parts'), ('xrf_template_source', 'template_for'),
            ('xrf_template_source', 'template_reason'), ('xrf_template_source', 'blank_partner'),
            ('xrf_template_source', '_scatter'), ('xrf_template_source', '_series_scatter'),
            ('xrf_template_source', '_is_twin'),
            ('xrf_sherpa', 'sherpa_t'), ('xrf_sherpa', '_template'), ('xrf_sherpa', '_Model'),
            ('xrf_sherpa', '_cash'), ('xrf_sherpa', '_wstat'), ('xrf_sherpa', '_fit'), ('xrf_sherpa', '_conf_error'),
            ('xrf_bayes', 'bayes_t'), ('xrf_bayes', 'bayes_fit'), ('xrf_bayes', '_sample'),
            ('xrf_bayes', '_centre_width'), ('xrf_bayes', '_maximum'), ('xrf_bayes', '_escape'),
            ('xrf_bayes', '_seed')} <= seen
    # phase 6: the recommender and its helpers (what it is told, the recognition, the lookup, running a method)
    assert {('xrf_recommend', 'recommend_t'), ('xrf_recommend', 'recognised'), ('xrf_recommend', 'stated'),
            ('xrf_recommend', 'choose'), ('xrf_recommend', 'run'), ('xrf_recommend', '_runnable'),
            ('xrf_recommend', '_log'), ('xrf_recommend', 'table'), ('xrf_recommend', 'reader_option'),
            ('xrf_recommend', '_reader_bench_id')} <= seen
    used = set()
    for key in seen:
        allowed = ALLOWED_TRUTH.get(key, set())
        name = '%s.%s' % key
        for node in ast.walk(defs[key]):
            if isinstance(node, ast.Attribute) and (node.attr in TRUTH_ATTRIBUTES or (
                    node.attr in SCATTER_ATTRIBUTES and isinstance(node.value, ast.Name))):
                assert node.attr in allowed, (name, node.attr, node.lineno)
                used.add(key + (node.attr,))
            if isinstance(node, ast.Name):
                assert node.id != 'family_photons', (name, node.lineno)
            if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
                assert node.slice.value not in TRUTH_ATTRIBUTES, (name, node.slice.value, node.lineno)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'getattr':
                raise AssertionError('%s reads an attribute by name (line %d)' % (name, node.lineno))
    # every allowance is still needed (none is left over to hide a new read)
    assert used == {k + (a,) for k, attrs in ALLOWED_TRUTH.items() for a in attrs}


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
