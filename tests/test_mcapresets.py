"""The MCA fit presets' model (#636): schema, built-ins, support, conversions, user store. No Qt."""
import copy

from lss_core import fitlines, mcaelements_fit, mcapresets as mp
from lss_core.fitcore import elements, presets


def _fields_equal(a, b):
    """The first field in which two dataclass instances differ (numpy arrays by value), or None."""
    import dataclasses
    import numpy as np
    for f in dataclasses.fields(a):
        x, y = getattr(a, f.name), getattr(b, f.name)
        if isinstance(x, np.ndarray) or isinstance(y, np.ndarray):
            if x is None or y is None or not np.array_equal(x, y):
                return f.name
        elif x != y:
            return f.name
    return None


def test_today_reproduces_the_window_defaults():
    fields, lo, extra, words = mp.to_legacy(mp.built_in('gauss'))
    d = fitlines.DEFAULT_OPTIONS
    for k in ('shape', 'background', 'n_peaks', 'max_peaks', 'min_prominence', 'window', 'fwhm', 'fix_centres'):
        assert fields[k] == getattr(d, k), k
    assert fields['terms'] is None                          # a whole polynomial order: FitOptions' own, bit for bit
    ref = fitlines.line_options({})
    assert lo == {'width': ref['width'], 'noise_kev': ref['noise_kev'], 'strip_escape': ref['strip_escape']}
    assert words == [] and extra == {'preset': mp.validate(mp.built_in('gauss'))[0]}
    # rung 1, the fit before #632: fitcore's options for it are ElementsOptions()' own, but for the family's lines'
    # ratios (every built-in asks for the family's lines, 'window' with free ratios, since the owner's choice of
    # 2026-12-19, #739 (c); with no line asked none is placed, as ElementsOptions())
    eo = presets.to_options(extra['preset']).elements
    assert _fields_equal(eo, elements.ElementsOptions(line_options=eo.line_options, family_ratios='free')) is None
    assert (eo.family_lines, extra['preset']['family']) == ('none', {'mode': 'window', 'ratios': 'free'})
    # the default preset is the reader's default since #640: the same sum fit, and the per-element fit's defaults
    fields2, lo2, extra2, words2 = mp.to_legacy(mp.built_in(mp.DEFAULT))
    assert (fields2, lo2, words2) == (fields, lo, [])
    # #773: the default's tail frees its length at each point (pulled toward each series' own law in rate)
    assert presets.line_shape(extra2['preset']['line']) == (mcaelements_fit.DEFAULT_SHAPE, ('tail_kev',))
    assert extra2['preset']['background']['scatter']['on'] and mcaelements_fit.DEFAULT_SCATTER == 'model'


def test_from_legacy_round_trips_today_and_a_changed_option():
    p = mp.from_legacy({'background': 'quadratic', 'n_peaks': 1}, None)
    assert mp.fittable(mp.built_in(mp.DEFAULT))
    assert mp.same(p, mp.built_in('tail-scatter')) and mp.same(mp.from_legacy(None, None), p)
    assert p['meta']['name'] == 'tail-scatter' and p['meta']['kind'] == 'built-in'
    q = mp.from_legacy({'background': 'cubic', 'n_peaks': 2}, None)
    assert len(q['sum']['terms']) == 4 and q['sum']['n_peaks'] == 2
    assert not mp.same(q, mp.built_in('tail-scatter')) and q['meta']['id'] == 'tail-scatter'
    assert q['line'] == mp.built_in('tail-scatter')['line']
    assert mp.to_legacy(q)[0]['background'] == 'cubic'


def test_every_legacy_background_maps_both_ways():
    for name, terms in mp.LEGACY_TERMS.items():
        p = mp.from_legacy({'background': name, 'n_peaks': 1}, None)
        assert tuple(p['sum']['terms']) == terms
        assert mp.to_legacy(p)[0]['background'] == name


def test_to_legacy_gives_the_preset_whole_and_sum_terms_none_for_an_order():
    """(a) of the plan "presets on fitcore": the per-element extras are the validated preset, for the default and for
    the options kept before presets; the sum's terms are None where they are a whole polynomial order."""
    for p in (mp.built_in('tail-scatter'), mp.from_legacy(None, None)):
        fields, _, extra, _ = mp.to_legacy(p)
        assert extra == {'preset': mp.validate(p)[0]} and fields['terms'] is None
        assert set(fields) == set(mp.FIT_FIELDS)


def test_custom_sum_terms_reach_the_fields():
    """(b): any set of the sum's terms is fitted as typed (peaks.FitOptions.terms), with the lowest order holding
    them as the background; no words. The terms survive the kept preference mca_fit (a JSON list comes back) and
    from_legacy."""
    import dataclasses
    from lss_core.fitcore import peaks
    p = mp.built_in('tail-scatter')
    p['sum']['terms'] = ['constant', 'curvature']
    fields, _, _, words = mp.to_legacy(p)
    assert fields['terms'] == ('constant', 'curvature') and fields['background'] == 'quadratic' and words == []
    o = dataclasses.replace(fitlines.DEFAULT_OPTIONS, **fields)
    assert peaks.background_name(o) == 'constant + curvature'
    kept = peaks.options_from_dict(dict(peaks.options_to_dict(o), x_units='keV'), fitlines.DEFAULT_OPTIONS)
    assert kept.terms == ('constant', 'curvature')
    q = mp.from_legacy(peaks.options_to_dict(o), None)
    assert q['sum']['terms'] == ['constant', 'curvature'] and mp.to_legacy(q)[0] == fields


def test_support():
    """(e): since the sync every part is fitted as asked; only the rate blur waits, in the reader whatever law the
    preset names (no input count rates reach the fit from the window yet).
    As coded before: a tail without its step, a free tail or step, a single scatter
    part, other lines 'none' and a sum's term set no legacy name holds each waited (``WAITS``)."""
    for pid in ('gauss', 'gauss-step', 'tail', 'gauss-scatter', 'tail-scatter'):
        assert mp.fittable(mp.built_in(pid)), pid
    named = {k: v for k, v in mp.support(mp.built_in('tail-scatter-rate')).items() if v}
    assert named == {'background.scatter.rate_blur': mp.WAITS}
    # the rate blur waits whatever law is named: no input count rates reach the fit from the window yet (fix round 1;
    # as coded in fa51f25f a law file made it fittable)
    law = mp.built_in('tail-scatter-rate')
    law['background']['scatter']['law_file'] = 'rate_law.json'
    assert mp.support(law)['background.scatter.rate_blur'] == mp.WAITS
    # as coded before 2026-12-14: WAITS also said that no rate law ships; the seven-element detector's two laws ship
    # since fitbench #60 (built-in tail-scatter-rate names one), so it says only what is still missing
    assert 'count rates' in mp.WAITS and 'ships' not in mp.WAITS
    assert mp.built_in('tail-scatter-rate')['background']['scatter']['detector'] in mp.DETECTORS
    other = mp.built_in('tail-scatter-rate')
    other['background']['scatter']['detector'] = 'no such detector'
    assert not mp.fittable(other)
    off = mp.built_in('tail-scatter-rate')
    off['background']['scatter']['on'] = False                # the rate blur under no scatter asks for nothing
    assert mp.fittable(off)
    t = mp.built_in('tail')
    t['line']['step']['on'] = False                           # a tail with no step
    assert mp.fittable(t)
    t = mp.built_in('tail')
    t['line']['tail']['held'] = False                         # a free tail
    assert mp.fittable(t)
    t = mp.built_in('gauss-step')
    t['line']['step']['held'] = False
    assert mp.fittable(t)
    e = mp.built_in('gauss-scatter')
    e['background']['scatter']['compton'] = False             # the elastic alone
    assert mp.fittable(e)
    e = mp.built_in('gauss-scatter')
    e['background']['scatter']['other_lines'] = 'none'
    assert mp.fittable(e)
    g = mp.built_in('gauss')
    g['sum']['terms'] = ['slope']
    assert mp.fittable(g)
    g['background']['terms'] = ['curvature']
    assert mp.fittable(g)
    h = mp.built_in('gauss')
    h['background'].update(source='held', terms=['curvature'])
    assert mp.fittable(h)


def test_every_part_is_passed_as_asked():
    """The parts the reader left out before ("fitted as today's") now reach fitcore as asked. As coded before: a
    tail without its step gave rung 1's extras with words, the elastic alone held no scatter, and a sum's terms
    ['slope'] were fitted as a quadratic, each with words."""
    assert presets.line_shape(mp.to_legacy(mp.built_in('tail'))[2]['preset']['line'])[0] == 'tail'
    assert presets.line_shape(mp.to_legacy(mp.built_in('gauss-step'))[2]['preset']['line'])[0] == 'gstep'
    t = mp.built_in('tail')
    t['line']['step']['on'] = False
    fields, lo, extra, words = mp.to_legacy(t)
    assert presets.line_shape(extra['preset']['line']) == ('gtail', ('tail_kev',)) and words == []   # #773
    assert (fields, lo) == mp.to_legacy(mp.built_in('gauss'))[:2]
    rate = mp.to_legacy(mp.built_in('tail-scatter-rate'))   # the rate blur with no law: left out, and said
    assert rate[:2] == mp.to_legacy(mp.built_in('tail-scatter'))[:2]
    assert rate[2]['preset']['background']['scatter']['rate_blur'] is True
    assert len(rate[3]) == 1 and 'rate blur' in rate[3][0] and rate[3][0].endswith('fitted without it')
    e = mp.built_in('gauss-scatter')
    e['background']['scatter']['compton'] = False
    ex, ew = mp.to_legacy(e)[2:]
    assert ew == [] and presets.to_options(ex['preset'], beam_kev=[9.6, 9.7]).elements.scatter_parts == ('elastic',)
    odd = mp.built_in('gauss')
    odd['sum']['terms'] = ['slope']
    f2, _, _, w2 = mp.to_legacy(odd)
    assert (f2['background'], f2['terms'], w2) == ('linear', ('slope',), [])


def test_from_json_raises_on_text_that_is_not_a_preset():
    """The reader's contract on fitcore's from_json (which never raises): a ValueError naming why."""
    import pytest
    p = mp.built_in('tail')
    assert mp.from_json(mp.to_json(p)) == mp.validate(p)[0]
    for bad in ('not json', '', None, '7', '[1, 2]'):
        with pytest.raises(ValueError):
            mp.from_json(bad)
    assert mp.same(mp.from_json('{}'), mp.built_in('gauss'))  # a dict missing every section: today's


def test_the_facade_is_fitcores_schema():
    """The schema, built-ins, components and validate are fitcore.presets' (#649, gidder's sync of fitcore)."""
    # the built-ins but rung 0 (#739: offered once the window fits the sum alone for it, step 4), the same objects
    assert mp.COMPONENTS is presets.COMPONENTS
    offered = [p for p in presets.BUILT_IN if p['meta']['id'] != 'fit-lines']
    assert len(mp.BUILT_IN) == len(offered) == 6 and all(a is b for a, b in zip(mp.BUILT_IN, offered))
    assert (mp.DEFAULT, mp.TODAY, mp.DETECTORS) == (presets.DEFAULT, presets.TODAY, presets.DETECTORS)
    for junk in ({'sum': {'n_peaks': '2'}}, None, {'line': {'fwhm_bounds_kev': [0.5, 0.03]}}):
        assert mp.validate(junk) == presets.validate(junk)


def test_edits_name_what_differs_from_the_built_in():
    """I1 of fix round 1: the per-element parts in which a preset differs from its built-in (meta id, else the
    default), in short words; none for an unedited built-in, the default and the options kept before presets."""
    for b in mp.BUILT_IN:
        assert mp.edits(mp.built_in(b['meta']['id'])) == [], b['meta']['id']
    assert mp.edits(mp.from_legacy(None, None)) == []
    assert mp.edits(mp.from_legacy({'background': 'cubic', 'n_peaks': 2}, None)) == []    # the sum is not named

    def edited(pid, fn):
        p = mp.built_in(pid)
        fn(p)
        return mp.edits(p)
    assert edited('tail-scatter', lambda p: p['line']['tail'].update(held=False)) == ['tail free']
    assert edited('tail-scatter', lambda p: p['line']['step'].update(on=False)) == ['tail without step']
    assert edited('tail-scatter', lambda p: p['line']['step'].update(held=False)) == ['step free']
    assert edited('tail-scatter', lambda p: p['line'].update(tail={'on': False, 'held': True})) == ['no tail']
    assert edited('tail-scatter', lambda p: p['line'].update(tail={'on': False, 'held': True},
                                                             step={'on': False, 'held': True})) == ['no tail',
                                                                                                    'no step']
    assert edited('gauss-step', lambda p: p['line']['step'].update(on=False)) == ['no step']
    assert edited('gauss', lambda p: p['line']['tail'].update(on=True, held=False)) == ['tail free']
    assert edited('gauss', lambda p: p['line']['step'].update(on=True)) == ['step']
    assert edited('tail-scatter', lambda p: p['background']['scatter'].update(compton=False)) == [
        'scatter: elastic only']
    assert edited('tail-scatter', lambda p: p['background']['scatter'].update(elastic=False)) == [
        'scatter: Compton only']
    assert edited('tail-scatter', lambda p: p['background']['scatter'].update(on=False)) == ['no scatter']
    assert edited('tail-scatter', lambda p: p['background']['scatter'].update(other_lines='none')) == [
        'other lines: none']
    assert edited('tail-scatter', lambda p: p['background']['scatter'].update(rate_blur=True)) == ['rate blur']
    assert edited('tail-scatter-rate', lambda p: p['background']['scatter'].update(law_file='laws/my_law.json')) == [
        'rate law: file my_law.json']
    assert edited('gauss', lambda p: p['background']['scatter'].update(on=True, elastic=True, compton=True)) == [
        'scatter held']
    assert edited('gauss', lambda p: p['background']['scatter'].update(on=True, elastic=True)) == [
        'scatter held', 'scatter: elastic only']
    assert edited('tail-scatter', lambda p: p['background'].update(source='scale')) == ['background: scale']
    assert edited('tail-scatter', lambda p: p['background'].update(terms=['constant', 'curvature'])) == [
        'terms: constant, curvature']
    assert edited('tail-scatter', lambda p: p['background'].update(terms=[])) == ['terms: none']
    assert edited('tail-scatter', lambda p: p['line'].update(pull_centre_ev=20.0, pull_fwhm_ev=0.0)) == [
        'pulls: 20/none eV']
    assert edited('tail-scatter', lambda p: p['line'].update(pull_centre_ev=0.0, pull_fwhm_ev=0.0)) == ['pulls: none']
    assert edited('tail-scatter', lambda p: p['line'].update(fwhm_bounds_kev=[0.04, 0.4])) == [
        'FWHM bounds: 40-400 eV']
    # a user's preset (no id) is compared with the default
    store, _ = mp.save_user({}, 'mine', mp.built_in('gauss'))
    assert mp.edits(store['mine']) == ['no tail', 'no step', 'no scatter']
    store, _ = mp.save_user({}, 'same', mp.built_in(mp.DEFAULT))
    assert mp.edits(store['same']) == []
    # a part's own rows are named only where the part is on (#773: the built-ins' tail frees and pulls its length)
    assert edited('tail-scatter', lambda p: p['line'].update(pull_target='held')) == ['tail length pulled toward: held']
    assert edited('tail-scatter', lambda p: (p['line']['tail'].update(on=False),
                                            p['line'].update(pull_target='held'))) == ['no tail']
    assert edited('gauss', lambda p: p['line'].update(pull_length_ev=5.0, free_step=True)) == []


def test_validate_fills_and_coerces():
    p, words = mp.validate({'sum': {'n_peaks': '2', 'terms': ['constant', 'bogus']},
                            'background': {}})
    assert p['line'] == mp.built_in('gauss')['line']
    assert p['sum']['n_peaks'] == 2 and p['sum']['terms'] == ['constant']
    assert any('bogus' in w for w in words) and any('line' in w for w in words)
    q, w2 = mp.validate({'line': {'fwhm_bounds_kev': [0.5, 0.03]}})
    assert q['line']['fwhm_bounds_kev'] == [0.03, 0.5] and w2


def test_user_store():
    g = mp.built_in('gauss')
    store, why = mp.save_user({}, 'Mine', g)
    assert why is None
    store, _ = mp.save_user(store, 'apple', g)
    assert mp.user_names(store) == ['apple', 'Mine']
    for bad in ('gauss', 'Tail (Hypermet)', 'TAIL (hypermet)', ''):
        s2, why = mp.save_user(store, bad, g)
        assert why and s2 == store
    s3, why = mp.rename_user(store, 'apple', 'Mine')
    assert why and s3 == store
    s3, why = mp.rename_user(store, 'apple', 'pear')
    assert why is None and mp.user_names(s3) == ['Mine', 'pear']
    assert mp.user_names(mp.delete_user(store, 'Mine')) == ['apple']
    h = copy.deepcopy(g)
    h['sum']['n_peaks'] = 3
    s4, why = mp.save_user(store, 'Mine', h)
    assert why is None and s4['Mine']['sum']['n_peaks'] == 3 and len(s4) == 2


def test_json_round_trip_and_label():
    p = mp.built_in('tail-scatter')
    assert mp.same(mp.from_json(mp.to_json(p)), p)
    assert mp.label(mp.built_in('tail'), True).endswith(' (modified)')
    assert mp.label(mp.built_in('tail'), False) == 'Tail (Hypermet)'
    assert mp.summary(mp.built_in('tail-scatter')) == "preset 'tail-scatter'"
    s, _ = mp.save_user({}, 'Mine', mp.built_in('gauss'))
    assert mp.summary(s['Mine']) == "preset 'Mine' (user)"
    assert [x['meta']['id'] for x in mp.BUILT_IN][0] == 'gauss' and len(mp.BUILT_IN) == 6


def test_components_cover_every_switch():
    named = set()
    for c in mp.COMPONENTS:
        assert c['tooltip'] and c['group'] in ('sum', 'line', 'background', 'fit')
        named.add(c['name'])
        named.update(c['params'])
    for b in mp.BUILT_IN + [mp.built_in('gauss')]:
        for path in mp.support(b):
            assert path in named or path in mp.WINDOW_OWN, path     # #738 A1b: the window's own settings
    assert 'background' in mp.BUILT_IN_TIPS['gauss'].lower() and 'quadratic' in mp.BUILT_IN_TIPS['gauss']


def test_a_fit_section_is_followed_by_the_window_and_named_in_edits():
    """#739 step 1 made a preset asking another model or Combined as its main result wait (support's WAITS_MODEL and
    WAITS_MAIN), its words saying so. Changed deliberately by #739 step 9 (the window's move onto the one entry,
    fitcore.model): the window fits each preset's model and writes its main result, so neither waits nor is said as
    left out; edits still names them."""
    assert mp.support(mp.built_in('tail-scatter'))['fit.model'] is None
    r0 = mp.built_in('fit-lines')
    assert mp.support(r0)['fit.model'] is None and mp.support(r0)['fit.main'] is None
    assert mp.fittable(r0) and mp.base_of(r0)['meta']['id'] == mp.DEFAULT
    assert not hasattr(mp, 'WAITS_MODEL') and not hasattr(mp, 'WAITS_MAIN')
    p = mp.built_in('tail')
    p['fit'] = {'model': 'per-element', 'main': 'combined'}
    sup = mp.support(p)
    assert (sup['fit.model'], sup['fit.main']) == (None, None) and mp.fittable(p)
    words = mp.to_legacy(p)[3]
    assert not any(w.startswith(("the model 'per-element': ", "the main result 'combined': ")) for w in words)
    assert mp.edits(p) == ['model: per-element', 'main result: combined']
    # rung 0's sum options are the window's of before, as every built-in's
    assert mp.to_legacy(r0)[:2] == mp.to_legacy(mp.built_in('gauss'))[:2] == mp.to_legacy(mp.from_legacy(None, None))[:2]


def test_rename_user_may_change_only_the_case():
    g = mp.built_in('gauss')
    store, _ = mp.save_user({}, 'Mine', g)
    s2, why = mp.rename_user(store, 'Mine', 'MINE')
    assert why is None and mp.user_names(s2) == ['MINE'] and s2['MINE']['meta']['name'] == 'MINE'
    store, _ = mp.save_user(store, 'other', g)
    assert mp.rename_user(store, 'other', 'MINE')[1]


def test_validate_reads_flags_honestly():
    p, words = mp.validate({'sum': {'fix_centres': 'false'},
                            'line': {'step': {'on': '0', 'held': 'Yes'}, 'tail': {'on': 'maybe'}},
                            'background': {'scatter': {'on': 'TRUE', 'elastic': 1, 'compton': 2}}})
    assert p['sum']['fix_centres'] is False
    assert p['line']['step'] == {'on': False, 'held': True}
    assert p['line']['tail']['on'] is False
    sc = p['background']['scatter']
    assert sc['on'] is True and sc['elastic'] is True and sc['compton'] is False
    assert any('maybe' in w for w in words) and any('compton' in w for w in words)


def test_user_names_ignore_case():
    g = mp.built_in('gauss')
    h = copy.deepcopy(g)
    h['sum']['n_peaks'] = 4
    store, _ = mp.save_user({}, 'Mine', g)
    assert mp.user_match(store, 'MINE') == 'Mine' and mp.user_match(store, 'nope') is None
    s2, why = mp.save_user(store, 'mine', h)
    assert why is None and list(s2) == ['mine'] and s2['mine']['sum']['n_peaks'] == 4
    assert mp.delete_user(s2, 'MINE') == {}


def test_clamps_junk_and_flags_in_same():
    p, words = mp.validate({'sum': {'noise_kev': -1, 'n_peaks': -2, 'max_peaks': 0}})
    assert p['sum']['noise_kev'] == 0.0 and p['sum']['n_peaks'] == 0 and p['sum']['max_peaks'] == 1
    assert len(words) >= 3
    today = mp.built_in('gauss')
    for junk in (None, 'text', 7):
        q, w = mp.validate(junk)
        assert mp.same(q, today) and w
    q, w = mp.validate({'sum': 'x', 'line': [1], 'background': 5})
    assert mp.same(q, today) and len(w) >= 3
    for bad in ([0.0, 0.5], [0.5], 'ab', [0.2, 0.2], [-1, 1]):
        q, w = mp.validate({'line': {'fwhm_bounds_kev': bad}})
        assert q['line']['fwhm_bounds_kev'] == [0.03, 0.5] and w
    a = mp.built_in('tail')
    b = copy.deepcopy(a)
    b['line']['step']['held'] = False
    assert mp.same(a, a) and not mp.same(a, b)


def test_pulls_and_source_are_always_fittable_and_label_of_a_changed_legacy():
    for p in mp.BUILT_IN:
        sup = mp.support(mp.built_in(p['meta']['id']))
        for k in ('line.pull_centre_ev', 'line.pull_fwhm_ev', 'line.fwhm_bounds_kev', 'background.source'):
            assert sup[k] is None
    q = mp.from_legacy({'background': 'cubic'}, None)
    assert mp.label(q, True) == 'Tail, scatter held (default at the release) (modified)'
    assert mp.label(mp.built_in('gauss'), False) == 'Gaussian, straight background (rung 1)'
    odd = mp.from_legacy({'background': 'wavy'}, None)
    assert mp.same(odd, mp.built_in(mp.DEFAULT)) and 'wavy' in odd['meta']['note']


def test_from_legacy_reads_junk_preferences_as_today():
    """A kept preference that is not a dict, or a background that is not a name, is read as today's fit, with
    words for the background (re-review of round 1: a list background raised TypeError)."""
    today = mp.built_in(mp.DEFAULT)              # the default preset since #640 made it fittable
    for fit, line in ((None, None), ('text', 7), ({'background': ['a']}, None)):
        p = mp.from_legacy(fit, line)
        assert mp.same(p, today)
    assert "not one of" in mp.from_legacy({'background': ['a']}, None)['meta']['note']


def test_a_shape_off_compares_held_whatever_was_kept():
    """A preset kept before #640's mapping stored a shape that is off as free; it is still the built-in it was
    (review of task 3b): an off shape's held choice is greyed and means nothing."""
    p = mp.built_in('gauss')
    p['line']['tail']['held'] = False
    p['line']['step']['held'] = False
    assert mp.same(mp.validate(p)[0], mp.built_in('gauss'))


def test_same_ignores_the_detector_noise():
    a = mp.built_in('gauss')
    b = copy.deepcopy(a)
    b['sum']['noise_kev'] = 0.2
    assert mp.same(a, b)
    b['sum']['width'] = 'detector'
    assert not mp.same(a, b)


def test_a_huge_integer_is_not_a_number_and_does_not_raise():
    # gidder on #636: float() of a huge JSON integer raises OverflowError, which validate must catch
    p = copy.deepcopy(mp.built_in('gauss'))
    p['sum']['half_width_kev'] = 10 ** 400
    p['line']['fwhm_bounds_kev'] = [0.03, 10 ** 400]
    q, words = mp.validate(p)
    assert q['sum']['half_width_kev'] == mp.built_in('gauss')['sum']['half_width_kev']
    assert any('half_width_kev' in w for w in words) and any('fwhm_bounds_kev' in w for w in words)

def test_same_ignores_the_rate_law_where_the_blur_is_off():
    """Nothing reads the detector or law file without the rate blur (``edits`` leaves them out there too): built-in
    tail-scatter-rate, which names a shipped law since fitbench #60, is tail-scatter with the blur unticked."""
    rate = mp.built_in('tail-scatter-rate')
    assert not mp.same(rate, mp.built_in('tail-scatter'))
    rate['background']['scatter']['rate_blur'] = False
    assert mp.same(rate, mp.built_in('tail-scatter'))
    rate['background']['scatter']['law_file'] = 'my_law.json'
    assert mp.same(rate, mp.built_in('tail-scatter'))
    on = mp.built_in('tail-scatter-rate')
    other = mp.built_in('tail-scatter-rate')
    other['background']['scatter']['law_file'] = 'my_law.json'
    assert not mp.same(on, other)                     # under the blur the law counts
