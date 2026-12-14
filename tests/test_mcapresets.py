"""The MCA fit presets' model (#636): schema, built-ins, support, conversions, user store. No Qt."""
import copy

from lss_core import fitlines, mcaelements_fit, mcapresets as mp
from lss_core.fitcore import elements


def test_today_reproduces_the_window_defaults():
    fields, lo, extra, words = mp.to_legacy(mp.built_in('gauss'))
    d = fitlines.DEFAULT_OPTIONS
    for k in ('shape', 'background', 'n_peaks', 'max_peaks', 'min_prominence', 'window', 'fwhm', 'fix_centres'):
        assert fields[k] == getattr(d, k), k
    ref = fitlines.line_options({})
    assert lo == {'width': ref['width'], 'noise_kev': ref['noise_kev'], 'strip_escape': ref['strip_escape']}
    eo = elements.ElementsOptions()
    assert extra['background'] == eo.background
    assert tuple(extra['prior_kev']) == tuple(eo.prior_kev)
    assert tuple(extra['fwhm_bounds']) == tuple(eo.fwhm_bounds)
    assert words == []
    assert (extra['shape'], extra['scatter']) == ('gauss', 'none')            # rung 1, the fit before #632
    # the default preset is the reader's default since #640: the same sum fit, and the per-element fit's defaults
    fields2, lo2, extra2, words2 = mp.to_legacy(mp.built_in(mp.DEFAULT))
    assert (fields2, lo2, words2) == (fields, lo, [])
    assert (extra2['shape'], extra2['scatter']) == (mcaelements_fit.DEFAULT_SHAPE, mcaelements_fit.DEFAULT_SCATTER)
    assert (extra2['background'], tuple(extra2['prior_kev']), tuple(extra2['fwhm_bounds'])) == (
        eo.background, tuple(eo.prior_kev), tuple(eo.fwhm_bounds))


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


def test_support():
    """Since #640 the reader fits the tail (with its step, held), the step alone (held) and the scatter held (elastic
    and Compton, other lines 'family'); the rest waits for fitbench's presets."""
    for pid in ('gauss', 'gauss-step', 'tail', 'gauss-scatter', 'tail-scatter'):
        assert mp.fittable(mp.built_in(pid)), pid
    named = {k: v for k, v in mp.support(mp.built_in('tail-scatter-rate')).items() if v}
    assert named == {'background.scatter.rate_blur': mp.WAITS}
    t = mp.built_in('tail')
    t['line']['step']['on'] = False                           # a tail with no step
    assert mp.support(t)['line.tail'] == mp.WAITS
    t = mp.built_in('tail')
    t['line']['tail']['held'] = False                         # a free tail
    assert mp.support(t)['line.tail'] == mp.WAITS
    t = mp.built_in('gauss-step')
    t['line']['step']['held'] = False
    assert mp.support(t)['line.step'] == mp.WAITS
    e = mp.built_in('gauss-scatter')
    e['background']['scatter']['compton'] = False             # the elastic alone
    assert mp.support(e)['background.scatter.compton'] == mp.WAITS
    e = mp.built_in('gauss-scatter')
    e['background']['scatter']['other_lines'] = 'none'
    assert mp.support(e)['background.scatter.other_lines'] == mp.WAITS
    g = mp.built_in('gauss')
    assert mp.fittable(g)
    g['sum']['terms'] = ['slope']
    assert mp.support(g)['sum.terms'] == mp.WAITS
    h = mp.built_in('gauss')
    h['background'].update(source='held', terms=['curvature'])
    assert mp.fittable(h)


def test_unfittable_preset_falls_back_to_today_with_words():
    """An unfittable part is left out (its component as today's), and the words name it."""
    assert mp.to_legacy(mp.built_in('tail'))[2]['shape'] == 'tail'
    assert mp.to_legacy(mp.built_in('gauss-step'))[2]['shape'] == 'gstep'
    assert mp.to_legacy(mp.built_in('gauss-scatter'))[2]['scatter'] == 'model'
    t = mp.built_in('tail')
    t['line']['step']['on'] = False                           # a tail with no step: fitted as rung 1
    fields, lo, extra, words = mp.to_legacy(t)
    ref = mp.to_legacy(mp.built_in('gauss'))
    assert (fields, lo, extra) == ref[:3]
    text = ' '.join(words)
    assert 'tail' in text and mp.WAITS in text
    rate = mp.to_legacy(mp.built_in('tail-scatter-rate'))   # fitted as tail-scatter, the rate blur left out
    assert rate[:3] == mp.to_legacy(mp.built_in('tail-scatter'))[:3]
    assert any('rate blur' in w and 'fitted without it' in w for w in rate[3])
    e = mp.built_in('gauss-scatter')
    e['background']['scatter']['compton'] = False
    ex, ew = mp.to_legacy(e)[2:]
    assert ex['scatter'] == 'none' and any('Compton' in w for w in ew)
    odd = mp.built_in('gauss')
    odd['sum']['terms'] = ['slope']
    f2, _, _, w2 = mp.to_legacy(odd)
    assert f2['background'] == 'quadratic' and any('background' in w for w in w2)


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
        assert c['tooltip'] and c['group'] in ('sum', 'line', 'background')
        named.add(c['name'])
        named.update(c['params'])
    for b in mp.BUILT_IN + [mp.built_in('gauss')]:
        for path in mp.support(b):
            assert path in named, path
    assert 'background' in mp.BUILT_IN_TIPS['gauss'].lower() and 'quadratic' in mp.BUILT_IN_TIPS['gauss']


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
