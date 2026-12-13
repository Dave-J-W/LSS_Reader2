"""The MCA fit presets' model (#636): schema, built-ins, support, conversions, user store. No Qt."""
import copy

from lss_core import fitlines, mcapresets as mp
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


def test_from_legacy_round_trips_today_and_a_changed_option():
    p = mp.from_legacy({'background': 'quadratic', 'n_peaks': 1}, None)
    assert mp.same(p, mp.built_in('gauss'))
    assert p['meta']['name'] == 'gauss' and p['meta']['kind'] == 'built-in'
    q = mp.from_legacy({'background': 'cubic', 'n_peaks': 2}, None)
    assert len(q['sum']['terms']) == 4 and q['sum']['n_peaks'] == 2
    assert not mp.same(q, mp.built_in('gauss')) and q['meta']['id'] == 'gauss'
    assert mp.to_legacy(q)[0]['background'] == 'cubic'


def test_every_legacy_background_maps_both_ways():
    for name, terms in mp.LEGACY_TERMS.items():
        p = mp.from_legacy({'background': name, 'n_peaks': 1}, None)
        assert tuple(p['sum']['terms']) == terms
        assert mp.to_legacy(p)[0]['background'] == name


def test_support():
    g = mp.built_in('gauss')
    assert mp.fittable(g)
    t = mp.support(mp.built_in('tail'))
    assert t['line.tail'] == mp.WAITS and t['line.step'] == mp.WAITS
    assert mp.support(mp.built_in('gauss-scatter'))['background.scatter'] == mp.WAITS
    g['sum']['terms'] = ['slope']
    assert mp.support(g)['sum.terms'] == mp.WAITS
    h = mp.built_in('gauss')
    h['background'].update(source='held', terms=['curvature'])
    assert mp.fittable(h)


def test_unfittable_preset_falls_back_to_today_with_words():
    fields, lo, extra, words = mp.to_legacy(mp.built_in('tail'))
    ref = mp.to_legacy(mp.built_in('gauss'))
    assert (fields, lo, extra) == ref[:3]
    text = ' '.join(words)
    assert 'tail' in text and 'step' in text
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
