"""lss_core.fitcore.presets (#636): the schema, the built-ins, validation and the options a preset gives the fits.
No fit runs here (tests/test_fit_elements_presets.py fits the new components)."""
import copy
import json
import math
from dataclasses import fields

import pytest

from lss_core.fitcore import elements, peaks, presets
from lss_core.fitcore import scatter as S
from lss_core.fitcore.elements import ElementsOptions

# the reader window's sum fit before #636 (LSS_Reader2 lss_core.fitlines.DEFAULT_OPTIONS and its line options)
READER_SUM = peaks.FitOptions(background='quadratic', n_peaks=1)
LAW = S.RateLaw(dr=(0.1, 0.4), shift=(-0.002, -0.006), sigma=(0.004, 0.009), fhigh=(0.01, 0.03), lhigh=(0.05, 0.08),
                flow=(0.02, 0.05), llow=(0.06, 0.1))


def opts(pid_or_preset, **kw):
    p = presets.built_in(pid_or_preset) if isinstance(pid_or_preset, str) else pid_or_preset
    return presets.to_options(p, **kw)


def with_(pid, path, value):
    p = presets.built_in(pid)
    d = p
    keys = path.split('.')
    for k in keys[:-1]:
        d = d[k]
    d[keys[-1]] = value
    return p


# ---- the built-ins and the schema
def test_the_built_ins_are_rung_0_then_the_stand_ins_six_in_order():
    """Schema 2 (#739) adds the fit section and rung 0, 'fit-lines', before the stand-in's six (a deliberate change:
    these were six of four sections)."""
    assert [p['meta']['id'] for p in presets.BUILT_IN] == ['fit-lines', 'gauss', 'gauss-step', 'tail',
                                                           'gauss-scatter', 'tail-scatter', 'tail-scatter-rate']
    assert presets.DEFAULT == 'tail-scatter' and presets.TODAY == 'gauss'
    for p in presets.BUILT_IN:
        out, words = presets.validate(p)
        assert out == p and words == [], p['meta']['id']
        assert p['meta']['note'] == presets.LABELS[p['meta']['id']]
        # the four sections of the older panel and, since #738 A1b, the Fit setup tab's (a section needs no schema);
        # since #738 A2, Target's
        assert set(p) == {'meta', 'sum', 'line', 'background', 'fit', 'code', 'beside', 'family', 'window', 'peaks',
                          'width', 'statistics', 'corrections', 'escape', 'checks', 'strip', 'target'}
        assert p['meta']['version'] == 2
        assert p['meta']['id'] in presets.BUILT_IN_TIPS
        # rungs 1 to 5 stay what the window does (two models, the sum's rows) until #739's step 9 (the one entry) moves them
        want = 'fit-lines' if p['meta']['id'] == 'fit-lines' else 'two-models'
        assert p['fit'] == {'model': want, 'main': 'sum'}, p['meta']['id']


def _leaves(d, pre=''):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict) and k != 'fwhm_bounds_kev':
            out.update(_leaves(v, pre + k + '.'))
        else:
            out[pre + k] = v
    return out


def test_options_list_every_choice_once_with_todays_default():
    """OPTIONS (#739): one row per choice the preset holds, its default today's (built-in gauss), its part one of
    PARTS; the panel builds its controls from them (#738)."""
    today = presets.validate({})[0]
    leaves = _leaves({k: v for k, v in today.items() if k != 'meta'})
    filed = {o.path for o in presets.OPTIONS if o.filed}      # #738 A1c: a filed row's leaf is its stored mode
    leaves = {k: v for k, v in leaves.items() if not any(k.startswith(f + '.') for f in filed)}
    leaves.update({f: presets._leaf(today, f) for f in filed})
    paths = [o.path for o in presets.OPTIONS]
    assert len(paths) == len(set(paths)) and set(paths) == set(leaves)
    for o in presets.OPTIONS:
        assert o.default == leaves[o.path], o.path
        assert o.part in presets.PARTS and o.label and o.kind in ('choice', 'number', 'integer', 'flag', 'terms',
                                                                  'bounds', 'name'), o.path
        if o.kind == 'choice' and o.filed:      # #738 A2's Target: from file by default, else pinned to one of allowed
            assert o.default == {'mode': 'file'} and len(o.allowed) > 1, o.path
        elif o.kind == 'choice':
            assert o.default in o.allowed, o.path
    assert {o.path for o in presets.OPTIONS if o.part == 'result'} == {'fit.model', 'fit.main'}
    assert set(presets.SECTIONS) == {p.split('.')[0] for p in paths}


def test_a_row_added_to_options_is_read_by_its_rules(monkeypatch):
    """A new choice is one row (module docs): validate reads it by its kind, with words, and keeps its default where
    the preset lacks it. Here a trial row, not shipped."""
    row = presets.Option('fit.trial', 'number', 1.0, (0.0, 2.0), 'advanced', 'Trial')
    # a row that opens a section of its own (main man: Target, Family lines and Window may come so), no new schema;
    # since #738 A2 Target has its section, so the trial's is 'trial'
    other = presets.Option('trial.edge_kev', 'number', 0.0, (0.0, 200.0), 'inputs', 'Edge, keV (0: the line\'s)')
    monkeypatch.setattr(presets, 'OPTIONS', presets.OPTIONS + (row, other))
    out, words = presets.validate({'meta': {'version': 2}, 'fit': {'trial': 5}})
    assert out['fit']['trial'] == 2.0 and any('fit.trial 5 is out of range' in w for w in words)
    out, words = presets.validate(presets.built_in('gauss'))          # saved before the rows: their defaults, silent
    assert words == [] and out['fit']['trial'] == 1.0 and out['trial'] == {'edge_kev': 0.0}
    later = presets.built_in('tail')
    later['sides'] = {'low_kev': [0.3, 0.4]}                          # a later reader's section: left out, silent
    later['window']['sides_kev'] = [0.3, 0.4]                         # and a later reader's key in a known one
    out, words = presets.validate(later)
    assert words == [] and 'sides' not in out and 'sides_kev' not in out['window']
    assert out['meta']['version'] == presets.SCHEMA_VERSION == 2


def test_a_schema_1_preset_reads_as_two_models_and_the_sum_without_a_word():
    for p in presets.BUILT_IN:
        old = copy.deepcopy(p)
        del old['fit']
        old['meta']['version'] = 1
        out, words = presets.validate(old)
        assert words == [] and out['fit'] == {'model': 'two-models', 'main': 'sum'} and out['meta']['version'] == 2
        if p['meta']['id'] != 'fit-lines':
            assert out == p
    assert presets.validate({'sum': {}, 'line': {}, 'background': {}})[1] == []     # no version: schema 1


def test_the_fit_section_is_checked_and_a_newer_schema_said():
    out, words = presets.validate({'meta': {'version': 2}, 'sum': {}, 'line': {}, 'background': {}})
    assert out['fit'] == {'model': 'two-models', 'main': 'sum'} and words == ["'fit' is missing; taken from today's fit"]
    p = presets.built_in('tail')
    p['fit'] = {'model': 'every', 'main': 'Combined'}
    out, words = presets.validate(p)
    assert out['fit'] == {'model': 'two-models', 'main': 'sum'}
    assert [w.split(' ')[0] for w in words] == ['fit.model', 'fit.main']
    p['fit'] = {'model': 'per-element', 'main': 'combined'}
    assert presets.validate(p) == (p, [])
    p['meta']['version'] = 3
    out, words = presets.validate(p)
    assert out['meta']['version'] == 2 and words and 'newer than this one' in words[0]
    for junk in (10 ** 400, float('inf'), float('nan'), True, '2', None):       # no version: read as schema 1
        q = presets.built_in('gauss')
        del q['fit']
        q['meta']['version'] = junk
        assert presets.validate(q)[1] == [], junk


def test_rung_0_gives_fit_lines_sum_options_bit_for_bit_and_no_element():
    """Rung 0, built-in fit-lines (#739): the reader window's sum options, as gauss gives them; its fit section says
    no element is fitted, and nothing nests with it (it has no per-element model)."""
    po = opts('fit-lines')
    assert po.words == [] and po.fit == {'model': 'fit-lines', 'main': 'sum'}
    assert po.sum == dict(options=READER_SUM, detector_width=None, noise_kev=0.12, strip_escapes=True)
    assert po.sum == opts('gauss').sum
    text = ' '.join(presets.describe(presets.built_in('fit-lines')))
    assert 'no element is fitted' in text and 'Each element' not in text
    assert not presets.nested(presets.built_in('fit-lines'), presets.built_in('tail'))
    assert not presets.nested(presets.built_in('gauss'), with_('tail', 'fit.model', 'per-element'))
    assert presets.built_in("Fit lines, the reader's sum fit (rung 0)")['meta']['id'] == 'fit-lines'


def test_built_in_finds_by_id_or_label_and_gives_a_copy():
    a = presets.built_in('TAIL-scatter')
    b = presets.built_in('Tail, scatter held (default at the release)')
    assert a == b and a['meta']['id'] == 'tail-scatter'
    a['line']['tail']['on'] = False
    assert presets.built_in('tail-scatter')['line']['tail']['on'] is True
    assert presets.built_in('no such') is None


def test_every_component_names_params_of_the_schema():
    p = presets.built_in('tail-scatter-rate')
    names = {c['name'] for c in presets.COMPONENTS}
    for c in presets.COMPONENTS:
        assert set(c) == {'name', 'label', 'group', 'tooltip', 'params', 'needs', 'parent'}
        assert c['parent'] is None or c['parent'] in names
        assert c['tooltip'] and len(c['tooltip']) > 40
        for path in c['params']:
            d = p
            for k in path.split('.'):
                assert k in d, path
                d = d[k]
    covered = {q for c in presets.COMPONENTS for q in c['params']}
    for sec in ('sum', 'line', 'background', 'fit'):
        for k, v in p[sec].items():
            if '%s.%s' % (sec, k) in presets.TAB_ONLY:      # #738 A1b: shown by the Fit setup tab, from OPTIONS
                continue
            if k == 'scatter':
                assert all('background.scatter.' + q in covered for q in v)
            elif isinstance(v, dict):
                assert all('%s.%s.%s' % (sec, k, q) in covered for q in v)
            else:
                assert '%s.%s' % (sec, k) in covered


# ---- validation
def test_junk_gives_todays_fit_with_words():
    for junk in (None, 3, 'x', [], {'sum': 'no'}):
        out, words = presets.validate(junk)
        assert {k: out[k] for k in ('sum', 'line', 'background')} == \
            {k: presets.built_in('gauss')[k] for k in ('sum', 'line', 'background')}
        assert words
    out, words = presets.from_json('{not json')
    assert out['sum'] == presets.built_in('gauss')['sum'] and 'not JSON' in words[0]


def test_values_are_coerced_clamped_and_named():
    p = presets.built_in('gauss')
    p['sum'].update(terms=['curvature', 'bogus', 'constant', 'constant'], n_peaks='2', max_peaks=0, noise_kev=-1,
                    fix_centres='yes', shape='square')
    p['line'].update(fwhm_bounds_kev=[0.4, 0.05], pull_centre_ev=float('nan'))
    p['line']['tail'] = {'on': False, 'held': False}
    p['background'].update(source='nobody', terms='constant')
    p['background']['scatter'].update(on=1, other_lines='all', detector='')
    out, words = presets.validate(p)
    assert out['sum']['terms'] == ['constant', 'curvature']
    assert out['sum']['n_peaks'] == 2 and out['sum']['max_peaks'] == 1 and out['sum']['noise_kev'] == 0.0
    assert out['sum']['fix_centres'] is True and out['sum']['shape'] == 'gaussian'
    assert out['line']['fwhm_bounds_kev'] == [0.05, 0.4] and out['line']['pull_centre_ev'] == 15.0
    assert out['line']['tail'] == {'on': False, 'held': True}          # a shape that is off is held
    assert out['background']['source'] == 'own' and out['background']['terms'] == ['constant', 'slope']
    assert out['background']['scatter']['on'] is True and out['background']['scatter']['other_lines'] == 'family'
    assert out['background']['scatter']['detector'] is None
    text = ' | '.join(words)
    for what in ('bogus', 'max_peaks', 'noise_kev', 'square', 'sorted', 'pull_centre_ev', 'source', 'other_lines',
                 'background.terms is not a list'):
        assert what in text, what


def test_json_round_trip():
    for p in presets.BUILT_IN:
        q, words = presets.from_json(presets.to_json(p))
        assert q == p and not words
    p = with_('tail', 'background.terms', ['cubic'])
    assert presets.from_json(json.dumps(p))[0] == p


# ---- the options
def test_gauss_gives_todays_options_bit_for_bit():
    """Built-in gauss: the reader window's sum fit, and ElementsOptions()' every field but the family's lines' ratios:
    every built-in asks for the family's lines, 'window' with free ratios, since the owner's choice of 2026-12-19
    (#739 (c), card s99); with no line asked there is no family to place, so none is fitted, as ElementsOptions()."""
    po = opts('gauss')
    assert po.words == []                           # no line asked: no family to place, and no word
    assert po.sum == dict(options=READER_SUM, detector_width=None, noise_kev=0.12, strip_escapes=True)
    d = ElementsOptions(line_options=READER_SUM, family_ratios='free')
    assert [f.name for f in fields(d) if getattr(d, f.name) != getattr(po.elements, f.name)] == []
    assert po.elements.prior_kev == (0.015, 0.015) and po.elements.fwhm_bounds == (0.03, 0.5)


def test_the_scan_supplies_its_line_options():
    base = peaks.FitOptions(background='linear', n_peaks=1, x_range=(4.5, 5.5), centres=(5.0,))
    po = opts('gauss', line_options=base)
    assert po.sum['options'].x_range == (4.5, 5.5) and po.sum['options'].centres == (5.0,)
    assert po.sum['options'].background == 'quadratic'        # the preset's terms, not the base's
    assert po.elements.line_options is po.sum['options']


@pytest.mark.parametrize('tail,step,shape', [((0, 1), (0, 1), 'gauss'), ((0, 1), (1, 1), 'gstep'),
                                             ((1, 1), (0, 1), 'gtail'), ((1, 1), (1, 1), 'tail')])
def test_line_section_to_shape(tail, step, shape):
    li = {'tail': {'on': bool(tail[0]), 'held': bool(tail[1])}, 'step': {'on': bool(step[0]), 'held': bool(step[1])}}
    assert presets.line_shape(li) == (shape, False)
    for name in ('tail', 'step'):
        li2 = copy.deepcopy(li)
        li2[name]['held'] = False
        kind, free = presets.line_shape(li2)
        want = () if not li2[name]['on'] else (('tail', 'tail_kev') if name == 'tail' else ('step',))
        assert kind == shape and (free or ()) == want
        ElementsOptions(shape=kind, shape_free=free).check()        # every combination is a valid option set


def test_pulls_zero_is_none_on_that_one():
    assert opts(with_('gauss', 'line.pull_centre_ev', 0.0)).elements.prior_kev == (math.inf, 0.015)
    assert opts(with_('gauss', 'line.pull_fwhm_ev', 0.0)).elements.prior_kev == (0.015, math.inf)
    p = with_('gauss', 'line.pull_fwhm_ev', 0.0)
    p['line']['pull_centre_ev'] = 0.0
    assert opts(p).elements.prior_kev is None


def test_the_scatter_needs_beams_and_says_so():
    po = opts('tail-scatter')
    assert po.elements.scatter == 'none' and po.elements.shape == 'tail' and 'beam energies' in po.words[0]
    po = opts('tail-scatter', beam_kev=[10.0] * 4, edge_kev=9.66, scatter_lines=[(None, [(8.0, 1.0)])])
    e = po.elements
    assert (e.scatter, e.scatter_parts, e.edge_kev, e.scatter_lines) == ('model', ('elastic', 'compton'), 9.66,
                                                                         [(None, [(8.0, 1.0)])])
    assert po.words == []
    po = opts(with_('tail-scatter', 'background.scatter.other_lines', 'none'), beam_kev=10.0,
              scatter_lines=[(None, [(8.0, 1.0)])])
    assert po.elements.scatter_lines is None and po.elements.edge_kev is None


def test_one_scatter_part_alone_and_neither():
    p = with_('gauss-scatter', 'background.scatter.compton', False)
    assert opts(p, beam_kev=10.0).elements.scatter_parts == ('elastic',)
    p['background']['scatter']['elastic'] = False
    po = opts(p, beam_kev=10.0)
    assert po.elements.scatter == 'none' and 'neither part' in po.words[0]


def test_the_rate_blur_from_a_law_file(tmp_path):
    f = tmp_path / 'law.json'
    f.write_text(LAW.to_json(note='made up'), encoding='utf-8')
    p = with_('tail-scatter-rate', 'background.scatter.law_file', str(f))
    assert p['background']['scatter']['detector'] == presets.DEFAULT_DETECTOR     # the file wins over the detector
    rates = [[1e5, 2e5]] * 7
    po = opts(p, beam_kev=10.0, rates=rates, scatter_lines=[(None, [(8.0, 1.0)])])
    assert po.elements.scatter == 'model_rate' and po.elements.rate_law == LAW
    assert len(po.words) == 1 and "the law file's law is used, not the detector" in po.words[0]
    po = opts(p, beam_kev=10.0)                              # no rates
    assert po.elements.scatter == 'model' and any('no rates' in w for w in po.words)
    p['background']['scatter']['law_file'] = str(tmp_path / 'missing.json')
    po = opts(p, beam_kev=10.0, rates=rates, scatter_lines=[(None, [(8.0, 1.0)])])   # falls back to the detector's
    assert po.elements.scatter == 'model_rate' and po.elements.rate_law == S.rate_law_of(presets.DEFAULT_DETECTOR)
    assert any('could not be read' in w and 'shipped law is used instead' in w for w in po.words)
    p['background']['scatter']['detector'] = None
    po = opts(p, beam_kev=10.0, rates=rates)
    assert po.elements.scatter == 'model' and any('could not be read' in w for w in po.words)
    assert not any('instead' in w for w in po.words)
    p['background']['scatter'].update(law_file=None, detector='made-up SDD')
    po = opts(p, beam_kev=10.0, rates=rates)
    assert po.elements.scatter == 'model' and any('no shipped law' in w for w in po.words)


def test_background_terms_any_subset_for_the_elements_and_the_sum():
    p = with_('gauss', 'background.terms', ['curvature'])
    assert opts(p).elements.terms == ('curvature',)
    po = opts(with_('gauss', 'sum.terms', ['slope', 'cubic']))
    assert po.sum['options'].terms == ('slope', 'cubic') and po.sum['options'].background == 'cubic'
    assert not any('polynomial' in w for w in po.words)
    for name, ts in presets.LEGACY_TERMS.items():          # a whole order: as that order, terms None (bit for bit)
        o = opts(with_('gauss', 'sum.terms', list(ts))).sum['options']
        assert (o.background, o.terms) == (name, None)


def test_a_fitted_escape_reaches_the_elements_too():
    """#739 step 5: the per-element fit fits the escape where the preset asks it (until then it stripped it at
    Reed's fraction, and the words said so)."""
    po = opts(with_('gauss', 'sum.escape', 'fit'))
    assert po.sum['strip_escapes'] == 'fit' and po.elements.strip_escapes == 'fit'
    assert not any('Reed' in w for w in po.words)
    po = opts(with_('gauss', 'sum.escape', 'none'))
    assert po.sum['strip_escapes'] is False and po.elements.strip_escapes is False


def test_the_scans_own_escape_scale_goes_to_the_elements_where_they_strip():
    """#753: ``escape_scale`` (the scan's own, Fit lines' #548) reaches the per-element fit where the preset may
    strip the escape ('strip'; 'auto' and 'fit' strip at it where the escape is not fitted, #739 step 5); where it
    does not strip, the scale is Reed's (1, unused)."""
    assert opts('gauss').elements.escape_scale == 1.0
    assert opts(with_('gauss', 'sum.escape', 'strip'), escape_scale=0.83).elements.escape_scale == 0.83
    po = opts(with_('gauss', 'sum.escape', 'fit'), escape_scale=0.83)
    assert po.elements.strip_escapes == 'fit' and po.elements.escape_scale == 0.83
    po = opts(with_('gauss', 'sum.escape', 'none'), escape_scale=0.83)
    assert po.elements.strip_escapes is False and po.elements.escape_scale == 1.0


def test_describe_names_each_step():
    text = ' '.join(presets.describe(presets.built_in('tail-scatter')))
    for what in ('constant, slope, curvature', 'tail held', 'step held', 'its own', 'elastic and compton'):
        assert what in text


def test_nested_pairs():
    gauss = presets.built_in('gauss')
    free_tail = with_('gauss', 'line.tail', {'on': True, 'held': False})
    held_tail = with_('gauss', 'line.tail', {'on': True, 'held': True})
    curved = with_('gauss', 'background.terms', ['constant', 'slope', 'curvature'])
    assert presets.nested(gauss, free_tail) and presets.nested(gauss, curved)
    assert not presets.nested(gauss, held_tail)          # a held component adds no fitted parameter
    assert not presets.nested(gauss, gauss) and not presets.nested(curved, gauss)
    assert not presets.nested(gauss, presets.built_in('gauss-scatter'))
    scaled = with_('gauss', 'background.source', 'scale')
    assert not presets.nested(scaled, with_('gauss', 'background.source', 'held'))


def test_nested_needs_the_same_sum_section():
    """The sum section reaches the per-element fit (the escape strip, the window, the series' sum it starts from)."""
    free_tail = with_('gauss', 'line.tail', {'on': True, 'held': False})
    other = copy.deepcopy(free_tail)
    other['sum'].update(escape='none', half_width_kev=0.3)
    assert presets.nested(presets.built_in('gauss'), free_tail)
    assert not presets.nested(presets.built_in('gauss'), other)


def test_nested_as_fitted_a_scatter_not_held_and_a_scale_over_no_term():
    free_tail = with_('gauss', 'line.tail', {'on': True, 'held': False})
    free_tail['background']['scatter'].update(other_lines='none', law_file='x.json')      # off: these do not matter
    assert presets.nested(presets.built_in('gauss'), free_tail)
    none_scaled = with_('gauss', 'background.source', 'scale')
    none_scaled['background']['terms'] = []                       # fitted as 'own' with no background
    assert presets.nested(none_scaled, with_('gauss', 'background.terms', ['constant']))


# ---- the rate law's file
def test_rate_law_json_round_trip_and_its_checks():
    assert S.RateLaw.from_json(LAW.to_json()) == LAW
    d = json.loads(LAW.to_json())
    for key, value, what in (('dr', [0.4, 0.1], 'increasing'), ('dr', [0.0, 0.4], 'increasing'),
                             ('sigma', [0.0, 0.01], 'above 0'), ('flow', [0.5, 1.5], 'share'),
                             ('llow', [0.1], 'length'), ('shift', None, 'missing'),
                             ('fhigh', ['a', 'b'], 'numbers'), ('kind', 'other', 'kind'),
                             ('dr', [0.1, 0.1], 'increasing'), ('lhigh', [0.0, 0.1], 'above 0'),
                             ('llow', [0.1, -0.1], 'above 0'), ('fhigh', [-0.1, 0.5], 'share'),
                             ('version', 99, 'version'), ('shift', [0.6, 0.1], 'within'),
                             ('fhigh', [1.0, 1.0], 'share'), ('fhigh', [True, True], 'numbers'),
                             ('sigma', [1e-12, 0.01], 'at least'), ('dr', [[0.1, 0.4]], 'numbers'),
                             ('dr', ['0.1', '0.4'], 'numbers'), ('dr', 0.1, 'numbers')):
        bad = dict(d, **{key: value})
        with pytest.raises(ValueError, match=what):
            S.RateLaw.from_json(json.dumps(bad))


BELOW = '15-ID-C 7-element, below the edge'
MODEL = '15-ID-C 7-element, model above the edge'


def test_the_seven_element_detectors_two_laws_ship():
    """Piece 7 of #636: the laws of #630 (card s59), the one fitted below the edge the default."""
    assert presets.DETECTORS == (BELOW, MODEL) and presets.DEFAULT_DETECTOR == BELOW
    assert S.shipped_default_detector() == BELOW
    laws = S.shipped_rate_laws()
    with open(S.RATE_LAWS_FILE, encoding='utf-8') as fh:
        table = json.load(fh)
    assert table['kind'] == 'xrf-fitbench rate laws' and table['version'] == 1
    for name, law in laws.items():
        d = table['detectors'][name]
        assert law == S.RateLaw.from_json(json.dumps(d)) and d['note']
        assert list(law.dr) == sorted(law.dr) and law.dr[0] > 0
    # the rows' centres the notes and the tooltips give: 0.011 to 0.42 and 0.017 to 1.19 Mcps added
    assert len(laws[BELOW].dr) == 9 and (laws[BELOW].dr[0], laws[BELOW].dr[-1]) == pytest.approx((0.0110, 0.4239),
                                                                                                abs=1e-4)
    assert len(laws[MODEL].dr) == 12 and (laws[MODEL].dr[0], laws[MODEL].dr[-1]) == pytest.approx((0.0167, 1.1858),
                                                                                                  abs=1e-4)
    # the below-edge law's low tail is the longer (the notes say 67 to 268 eV against 46 to 98) and its share the
    # smaller (0.03 to 0.12 against 0.07 to 0.64)
    assert (min(laws[BELOW].llow), max(laws[BELOW].llow)) == pytest.approx((0.067, 0.268), abs=0.001)
    assert (min(laws[MODEL].llow), max(laws[MODEL].llow)) == pytest.approx((0.046, 0.098), abs=0.001)
    assert (min(laws[BELOW].flow), max(laws[BELOW].flow)) == pytest.approx((0.032, 0.116), abs=0.001)
    assert (min(laws[MODEL].flow), max(laws[MODEL].flow)) == pytest.approx((0.067, 0.640), abs=0.001)


def test_the_rate_preset_names_the_default_law_and_fits_with_it():
    p = presets.built_in('tail-scatter-rate')
    assert p['background']['scatter']['detector'] == BELOW and p['background']['scatter']['law_file'] is None
    po = opts(p, beam_kev=10.0, rates=[[1e5, 2e5]] * 7, scatter_lines=[(None, [(8.0, 1.0)])])
    assert po.elements.scatter == 'model_rate' and po.elements.rate_law == S.rate_law_of(BELOW) and po.words == []
    p['background']['scatter']['detector'] = MODEL
    assert opts(p, beam_kev=10.0, rates=[[1e5, 2e5]] * 7).elements.rate_law == S.rate_law_of(MODEL)


def test_no_table_no_detector(monkeypatch, tmp_path):
    monkeypatch.setattr(S, 'RATE_LAWS_FILE', str(tmp_path / 'missing.json'))
    assert S.shipped_rate_laws() == {} and S.shipped_default_detector() is None
    assert presets._detectors() == ((), None)
    with pytest.raises(KeyError, match=r'shipped: none\)'):
        S.rate_law_of('any')


def test_a_default_the_table_does_not_hold_is_no_default(monkeypatch, tmp_path):
    with open(S.RATE_LAWS_FILE, encoding='utf-8') as fh:
        table = json.load(fh)
    for default in ('no such detector', None, 3):
        table['default'] = default
        f = tmp_path / 'laws.json'
        f.write_text(json.dumps(table), encoding='utf-8')
        monkeypatch.setattr(S, 'RATE_LAWS_FILE', str(f))
        assert S.shipped_default_detector() is None and len(S.shipped_rate_laws()) == 2


def test_a_shipped_table_that_cannot_be_read_leaves_no_detector(monkeypatch):
    def bad():
        raise ValueError('rate law of detector x: sigma must be > 0')
    monkeypatch.setattr(S, 'shipped_rate_laws', bad)
    assert presets._detectors() == ((), None)


def test_beam_energies_in_ev_and_a_bad_edge_give_words_not_errors():
    po = opts('tail-scatter', beam_kev=[10000.0, 10010.0])
    assert po.elements.scatter == 'none' and po.elements.beam_kev is None
    assert any('looks like eV' in w for w in po.words) and not any('not known' in w for w in po.words)
    po = opts('tail-scatter', beam_kev=[float('nan')] * 3)
    assert po.elements.scatter == 'none' and any('not numbers' in w for w in po.words)
    for edge in (9660.0, -1.0, float('nan'), 'K'):
        po = opts('tail-scatter', beam_kev=[10.0] * 3, edge_kev=edge)
        assert po.elements.scatter == 'model' and po.elements.edge_kev is None
        assert any('not in keV' in w for w in po.words)


def test_a_scale_over_no_term_is_said():
    for source in ('scale', 'held'):
        p = with_('gauss', 'background.source', source)
        p['background']['terms'] = []
        po = opts(p)
        assert po.elements.terms == () and any('nothing to scale' in w for w in po.words)
    assert opts(with_('gauss', 'background.terms', [])).words == []            # own with no term: as asked


def test_tail_scatter_gives_rung_3_and_4s_options_field_for_field():
    beams, lines = [10.0, 10.0, 10.0], [(None, [(8.0, 1.0)])]
    po = opts('tail-scatter', beam_kev=beams, edge_kev=9.66, scatter_lines=lines)
    assert po.words == []
    want = ElementsOptions(line_options=READER_SUM, shape='tail', scatter='model', beam_kev=beams, edge_kev=9.66,
                           scatter_lines=lines, family_ratios='free', shape_free=('tail_kev',),
                           shape_pull={'tail_kev': 0.010},
                           shape_pull_target='law')        # #773, the owner 2026-12-19: the tail's length to its law
    assert [f.name for f in fields(want) if getattr(want, f.name) != getattr(po.elements, f.name)] == []


def test_elements_options_check_the_new_fields():
    for bad in (dict(terms=('constant', 'bogus')), dict(terms='constant'), dict(terms=('slope', 'slope')),
                dict(shape='gstep', shape_free=('tail',)), dict(shape_free='step'),
                dict(scatter_parts=('rayleigh',)), dict(scatter='model', beam_kev=10.0, scatter_parts=())):
        with pytest.raises(ValueError):
            ElementsOptions(**bad).check()
    ElementsOptions(terms=(), shape='gtail', shape_free=('tail_kev',), scatter_parts=('compton',)).check()
    assert elements.ElementsOptions().terms == ('constant', 'slope')


def test_window_and_fwhm_go_to_their_own_fields():
    p = with_('gauss', 'sum.half_width_kev', 0.3)
    p['sum']['fixed_fwhm_kev'] = 0.15
    fo = presets.to_options(p).sum['options']
    assert fo.window == 0.3 and fo.fwhm == 0.15


def test_a_held_scatter_is_never_nested():
    """A held scatter adds no fitted parameter: a pair that differs there is not nested, even where the other has more
    background terms (the plain pair gauss / gauss-scatter has nothing extra to test either way)."""
    curved = with_('gauss-scatter', 'background.terms', ['constant', 'slope', 'curvature'])
    assert not presets.nested(presets.built_in('gauss'), curved)
    assert presets.nested(presets.built_in('gauss-scatter'), curved)


def test_no_scatter_held_passes_no_beams():
    """Nothing held, nothing that needs the beam: no beams passed. The family's lines need them (since the owner's
    choice of 2026-12-19, #739 (c), every built-in asks for them), so they pass for those alone, with no edge."""
    p = with_('gauss-scatter', 'background.scatter.compton', False)
    p['background']['scatter']['elastic'] = False
    p['family']['mode'] = 'none'
    e = presets.to_options(p, beam_kev=10.0, edge_kev=9.66).elements
    assert e.scatter == 'none' and e.beam_kev is None and e.edge_kev is None
    p['family']['mode'] = 'window'
    e = presets.to_options(p, beam_kev=10.0, edge_kev=9.66).elements
    assert e.scatter == 'none' and e.beam_kev == 10.0 and e.edge_kev is None


def test_family_lines_asked_but_not_given_are_said():
    po = opts('tail-scatter', beam_kev=[10.0] * 3)
    assert po.elements.scatter == 'model' and po.elements.scatter_lines is None
    assert any("'family' asked" in w for w in po.words)
    po = opts(with_('tail-scatter', 'background.scatter.other_lines', 'none'), beam_kev=[10.0] * 3)
    assert po.words == []


def test_a_huge_number_is_words_not_an_overflow():
    p, words = presets.from_json('{"sum": {"n_peaks": 1%s}, "line": {"pull_centre_ev": 1%s, '
                                 '"fwhm_bounds_kev": [0.03, 1%s]}}' % ('0' * 400, '0' * 400, '0' * 400))
    assert p['sum']['n_peaks'] == presets.built_in('gauss')['sum']['n_peaks']
    assert sum(('n_peaks' in w) + ('pull_centre_ev' in w) + ('fwhm_bounds_kev' in w) for w in words) >= 3


def test_a_shipped_table_of_the_wrong_shape_leaves_no_detector(monkeypatch):
    def bad():
        raise AttributeError("'list' object has no attribute 'items'")
    monkeypatch.setattr(S, 'shipped_rate_laws', bad)
    assert presets._detectors() == ((), None)


# ---- piece 7's review (xrf-fitbench 8107e4b): the mutants that survived, and the inputs that got through the guards
def _table_with(tmp_path, monkeypatch, **kw):
    with open(S.RATE_LAWS_FILE, encoding='utf-8') as fh:
        table = json.load(fh)
    table.update(kw)
    f = tmp_path / 'laws.json'
    f.write_text(json.dumps(table), encoding='utf-8')
    monkeypatch.setattr(S, 'RATE_LAWS_FILE', str(f))
    return table


@pytest.mark.parametrize('default', [['x'], {'x': 1}])
def test_an_unhashable_default_is_no_default_and_keeps_the_laws(monkeypatch, tmp_path, default):
    _table_with(tmp_path, monkeypatch, default=default)
    assert S.shipped_default_detector() is None
    assert presets._detectors() == ((BELOW, MODEL), None)


def test_detectors_take_the_tables_default(monkeypatch, tmp_path):
    _table_with(tmp_path, monkeypatch, default=MODEL)
    assert presets._detectors() == ((BELOW, MODEL), MODEL)
    _table_with(tmp_path, monkeypatch, default='no such detector')
    assert presets._detectors() == ((BELOW, MODEL), None)


def test_the_rate_built_in_names_the_default_detector(monkeypatch):
    monkeypatch.setattr(presets, 'DEFAULT_DETECTOR', MODEL)
    tsr = {p['meta']['id']: p for p in presets._make_built_ins()}['tail-scatter-rate']
    assert tsr['background']['scatter']['detector'] == MODEL


def test_a_bad_law_file_words_in_each_branch(tmp_path):
    missing = str(tmp_path / 'missing.json')
    w = []
    assert presets._rate_law({'law_file': missing, 'detector': 'made-up SDD'}, w) is None
    assert len(w) == 2 and 'could not be read' in w[0] and 'no shipped law' in w[1]
    assert not any('instead' in x for x in w)
    w = []
    assert presets._rate_law({'law_file': missing, 'detector': None}, w) is None
    assert len(w) == 1 and 'could not be read' in w[0]


def test_a_table_that_cannot_be_opened_leaves_no_detector(monkeypatch, tmp_path):
    monkeypatch.setattr(S, 'RATE_LAWS_FILE', str(tmp_path))     # a folder: it exists, but open() raises OSError
    assert presets._detectors() == ((), None)


def test_the_shipped_numbers_are_pinned():
    # every row of both laws, rounded to 6 places: a changed row must be a deliberate change (and its note's)
    import hashlib
    laws = S.shipped_rate_laws()
    rows = {k: {q: [round(v, 6) for v in getattr(law, q)] for q in S._LAW_FIELDS} for k, law in sorted(laws.items())}
    digest = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    assert digest == 'aed4cd15ca517b4cf978b75c6af3b72683c372e435b87145fb4a426012a6a433'


def test_the_law_file_wins_over_the_detector_with_a_word(tmp_path):
    f = tmp_path / 'law.json'
    f.write_text(LAW.to_json(note='made up'), encoding='utf-8-sig')       # an editor's 'UTF-8 with BOM' is read
    w = []
    assert presets._rate_law({'law_file': str(f), 'detector': BELOW}, w) == LAW
    assert len(w) == 1 and "the law file's law is used" in w[0] and BELOW in w[0]
    w = []
    assert presets._rate_law({'law_file': str(f), 'detector': None}, w) == LAW and w == []


def test_a_number_too_large_or_json_too_deep_is_a_value_error(monkeypatch, tmp_path):
    d = json.loads(LAW.to_json())
    d['dr'] = [10 ** 400, 10 ** 401]                     # an int too large for a float: once an OverflowError
    with pytest.raises(ValueError, match='dr'):
        S.RateLaw.from_json(json.dumps(d))
    with pytest.raises(ValueError, match='nested too deep'):
        S.RateLaw.from_json('[' * 100000 + ']' * 100000)
    f = tmp_path / 'law.json'
    f.write_text(json.dumps(d), encoding='utf-8')
    w = []
    assert presets._rate_law({'law_file': str(f), 'detector': None}, w) is None and 'could not be read' in w[0]
    # in the shipped table: no detector, the import and the fits carry on
    table = _table_with(tmp_path, monkeypatch)
    table['detectors'][BELOW]['dr'][0] = 10 ** 400
    (tmp_path / 'laws.json').write_text(json.dumps(table), encoding='utf-8')
    with pytest.raises(ValueError, match='below the edge'):
        S.shipped_rate_laws()
    assert presets._detectors() == ((), None)
    (tmp_path / 'laws.json').write_text('[' * 100000 + ']' * 100000, encoding='utf-8')
    assert presets._detectors() == ((), None)


def test_a_table_with_a_byte_order_mark_is_read(monkeypatch, tmp_path):
    table = _table_with(tmp_path, monkeypatch)
    (tmp_path / 'laws.json').write_text(json.dumps(table), encoding='utf-8-sig')
    assert presets._detectors() == ((BELOW, MODEL), BELOW)


def test_a_table_gone_since_the_import_leaves_no_law_with_words(monkeypatch, tmp_path):
    monkeypatch.setattr(S, 'RATE_LAWS_FILE', str(tmp_path / 'missing.json'))   # DETECTORS was read at the import
    w = []
    assert presets._rate_law({'law_file': None, 'detector': BELOW}, w) is None
    assert len(w) == 1 and 'could not be read' in w[0] and 'KeyError' in w[0]


# --- the warning on a slow window (#810; the owner's ruling of 2026-12-22: "Not a default and should carry a warning")

LINE = 8.04


def _box(lo, hi, centres=(LINE,)):
    return peaks.FitOptions(x_range=(LINE + lo, LINE + hi), centres=centres)


def test_no_built_in_on_the_census_box_is_slow():
    """Every built-in on the box card s120's census fitted them on (the line -0.53 to +0.425 keV) has no warning,
    nor any box whose top stays within SLOW_TOP_KEV of the line; just past it, every built-in has."""
    for p in presets.BUILT_IN:
        assert presets.slow_warning(p, _box(-0.53, 0.425)) is None, p['meta']['id']
        assert presets.slow_warning(p, _box(-0.53, presets.SLOW_TOP_KEV - 0.01)) is None, p['meta']['id']
        assert presets.slow_warning(p, _box(-0.53, presets.SLOW_TOP_KEV + 0.01)), p['meta']['id']


def test_the_threshold_is_where_the_scatters_sizing_window_starts():
    assert presets.SLOW_TOP_KEV == S.LINE_GAP == 0.45


def test_the_wide_box_warns_on_every_built_in_with_card_s123s_cost():
    """#789's 'wide' box (the line -0.9 to +1.0 keV): the one sentence, with the window's top, the cost against the
    default window card s123's same-load census measured after the below-edge model (up to 82 times, on short scans
    below their edge) and the publication fit. The guard no longer refits below the edge nor in the tail law's first
    pass, so the words no longer name its refits, nor a second pass."""
    for p in presets.BUILT_IN:
        words = presets.slow_warning(p, _box(-0.9, 1.0))
        assert words.startswith("Slow: this window's top, 1.00 keV above the line,"), words
        assert ('a few short scans below their edge can then take up to about 80 times as long as with the default '
                'window') in words
        assert words.endswith('worth it only for a final, publication fit.') and words.count('. ') == 0
        assert 'refit' not in words and 'twice' not in words and 'hundred' not in words


def test_the_tail_laws_pull_leaves_the_words_as_they_are():
    """The cost measured is the whole fit's, the tail law's two passes in it (tail-scatter's), so the words are the
    same without the pull or with it toward the held value."""
    words = presets.slow_warning(presets.built_in('tail-scatter'), _box(-0.9, 1.0))
    assert presets.slow_warning(with_('tail-scatter', 'line.pull_length_ev', 0.0), _box(-0.9, 1.0)) == words
    assert presets.slow_warning(with_('tail-scatter', 'line.pull_target', 'held'), _box(-0.9, 1.0)) == words


def test_a_pinned_range_or_centres_win_over_the_windows():
    """As in to_options: a pinned range or centres replace the window's own."""
    p = presets.built_in('tail-scatter')
    presets.set_path(p, 'window.range_kev', [LINE - 0.9, LINE + 1.0])
    assert presets.slow_warning(p, _box(-0.53, 0.425))
    p = presets.built_in('tail-scatter')
    presets.set_path(p, 'window.range_kev', [LINE - 0.53, LINE + 0.425])
    assert presets.slow_warning(p, _box(-0.9, 1.0)) is None
    p = presets.built_in('tail-scatter')
    presets.set_path(p, 'peaks.centres_kev', '%.3f' % (LINE + 0.6))       # the line asked for 0.6 keV higher
    assert presets.slow_warning(p, _box(-0.9, 1.0)) is None


def test_no_line_says_nothing_and_no_range_is_the_whole_spectrum():
    """Without a line asked for the window's top cannot be placed against it: None. Without a range the fit takes
    the whole spectrum, which takes in the scatter peak: the words, saying so."""
    p = presets.built_in('tail-scatter')
    assert presets.slow_warning(p, _box(-0.9, 1.0, centres=())) is None
    assert presets.slow_warning(p) is None
    words = presets.slow_warning(p, peaks.FitOptions(centres=(LINE,)))
    assert words.startswith('Slow: this window, the whole spectrum,'), words


def test_the_reader_facade_gives_fitcores_warning():
    from lss_core import mcapresets
    assert mcapresets.slow_warning is presets.slow_warning
