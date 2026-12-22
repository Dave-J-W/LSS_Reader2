"""#739 step 9a: the one entry, ``fitcore.model.fit`` (its module docs), and the engine's parts that came with it:
``on_point``, ``fallback_core`` and the line test 'nocheck'.

- **The default moves nothing:** under 'two-models' (every built-in) the Sum is Fit lines' own result and the elements
  the engine's, each to the bit against a direct call with the same options.
- **Rung 0 ('fit-lines') is Fit lines through the engine,** to the bit, under several sum sections.
- **'nocheck' (main man's Q4 b) is Fit lines with ``credible=False``,** to the bit on every case of the rung-0 gate.
- **The recommender through the engine** ('fit-lines') gives ``fit_line_series_recommended``'s choice and numbers, to
  the bit; its error scale (#799 item 6) multiplies the Sum's errors only.
- **'per-element'** gives the engine's sum as the Sum; the main result is Combined only with two elements or more.
- **on_point** is called once per point, in order, with the result's own objects, and changes nothing.
- **The recommender turns the fallback on** under the engine models, over a preset's Fallback off, as Fit lines'
  recommender does (#809), with a note; without the recommender Fallback off stays off.
- **on_xeray** (for Fit lines' window through ``fit_sum``) hands over each XeRay fit once, in order, the very object
  the result's 'xeray' holds, under every model, and changes nothing; with the recommender on it is not called.

Since #739 step 9b Fit lines itself is the engine's rung 0, so rung 0 and 'nocheck' are held to its chain as it ran
before (``tests/fit_lines_chain.py``); the default's Sum is Fit lines as it is now.
- **fallback_core 'preset'** keeps the core under the fallback, with a note; 'gaussian' is Fit lines'.
"""
import copy

import numpy as np
import pytest

import test_line_test as T
from fit_lines_chain import fit_line_series_before_9b
from lss_core.fitcore import elements as E
from lss_core.fitcore import fluorescence as fl
from lss_core.fitcore import model as M
from lss_core.fitcore import presets as P


def _preset(pid='gauss', **paths):
    p = copy.deepcopy(P.built_in(pid))
    for path, value in paths.items():
        P.set_path(p, path.replace('__', '.'), value)
    return p


def _fit_lines_of(po, data, before_9b=False, detector_width=None, **more):
    s, x = po.sum, po.extra
    run = fit_line_series_before_9b if before_9b else fl.fit_line_series
    dw = s['detector_width'] if detector_width is None else detector_width
    return run(data, s['options'], detector_width=dw, noise_kev=s['noise_kev'],
                              strip_escapes=s['strip_escapes'], poisson=x['poisson'],
                              width_from_run=x['width_from_run'], fallback=x['fallback'],
                              limits_when_refused=x['limits_when_refused'], family=x['family'], **more)


def _same_sum(a, b):
    """Every point's line: area, its error, height, centre and FWHM, to the bit (a's line at a['j'], b's at b['j'])."""
    assert len(a['each']) == len(b['each'])
    for ra, rb in zip(a['each'], b['each']):
        pa, pb = ra.peaks[a['j']], rb.peaks[b['j']]
        assert (pa.area, pa.area_err, pa.height, pa.centre, pa.fwhm) == (pb.area, pb.area_err, pb.height, pb.centre,
                                                                        pb.fwhm)


@pytest.mark.parametrize('pid', ['gauss', 'tail-scatter'])
def test_two_models_is_fit_lines_and_the_engine_as_before_to_the_bit(pid):
    sp, tot = T.gen()
    p = _preset(pid)
    r = M.fit(tot, p, elements=sp, line_options=T.fo())
    po = M.options_of(p, T.fo())
    _same_sum(r, _fit_lines_of(po, tot))
    fe = E.fit_elements(sp, tot, po.elements)
    for e in range(len(sp)):
        for a, b in zip(r['elements'].each[e], fe.each[e]):
            assert (a.peaks[0].area, a.peaks[0].area_err) == (b.peaks[0].area, b.peaks[0].area_err)
    assert [c['area'] for c in r['elements'].combined] == [c['area'] for c in fe.combined]
    assert r['model'] == 'two-models' and r['main'] == 'sum'


@pytest.mark.parametrize('paths', [{}, {'sum__shape': 'pseudo-voigt'}, {'sum__width': 'detector'},
                                   {'sum__escape': 'fit'}, {'statistics__weights': 'data'}, {'sum__n_peaks': 2}],
                         ids=['rung 0', 'pseudo-Voigt', "the detector's width (C0: the sum's)", 'escape fitted',
                              'data weights', 'two peaks'])
def test_rung_0_through_the_entry_is_fit_lines_to_the_bit(paths):
    sp, tot = T.gen(others=((5.27, 0.4),)) if paths.get('sum__n_peaks') else T.gen()
    p = _preset('fit-lines', **paths)
    fo = T.fo(n=2) if paths.get('sum__n_peaks') else T.fo()
    r = M.fit(tot, p, elements=sp, line_options=fo)
    # #739, width law C: the detector's width on a series with no rates is the series' own width (C0), Fit lines'
    # width from the sum
    c0 = False if paths.get('sum__width') == 'detector' else None
    f = _fit_lines_of(M.options_of(p, fo), tot, before_9b=True, detector_width=c0)
    assert f['each'] and r['model'] == 'fit-lines'
    _same_sum(r, f)
    assert r['fallback_kind'] == f['fallback_kind'] and repr(r['limits']) == repr(f['limits'])
    assert repr(r['width_err']) == repr(f['width_err']) and r['ref'] is not None
    for rs in r['elements'].each:                       # rung 0 fits each element too
        assert all(np.isfinite(q.peaks[0].area_err) and q.peaks[0].area_err > 0 for q in rs)


@pytest.mark.parametrize('poisson', [True, False], ids=['poisson', 'data'])
@pytest.mark.parametrize('case', list(T.CASES))
def test_nocheck_is_fit_lines_without_its_check_to_the_bit(case, poisson):
    """Main man's Q4 (b): the recommender's plain methods (``credible=False``) through the engine."""
    make, _kind = T.CASES[case]
    sp, tot, o, fkw, ekw = make()
    f = fit_line_series_before_9b(tot, o, poisson=poisson, credible=False, **fkw)
    if not f['each']:
        pytest.skip('Fit lines gives no number here')
    fe = T._engine(sp, tot, o, ekw, poisson, line_test='nocheck')
    order = [f['j']] + [i for i in range(len(f['ref'].peaks)) if i != f['j']]
    for a, b in zip(fe.total, f['each']):
        for pa, i in zip(a.peaks, order):
            pb = b.peaks[i]
            assert (pa.area, pa.area_err, pa.height, pa.centre, pa.fwhm) == (pb.area, pb.area_err, pb.height,
                                                                            pb.centre, pb.fwhm)
    assert fe.line_test['fallback_kind'] == (f['fallback_kind'] or '')
    assert repr(fe.line_test['limits']) == repr(f['limits'])


def test_off_is_unchanged_where_the_sum_shows_no_line():
    """'nocheck' is its own value: 'off' (every built-in's elements) keeps today's start where the sum has no line."""
    sp, tot = T.flat()
    off = E.fit_elements(sp, tot, E.ElementsOptions(line_options=T.fo()))
    assert off.line_test == {} and all(np.isfinite(r.peaks[0].area) for r in off.total)


def _run_scan():
    sp, tot, o, fkw, ekw = T._run_noise(30000, 'detector')
    return sp, tot, o, ekw['beam_kev']


def test_the_recommender_through_the_engine_is_fit_lines_recommended_to_the_bit():
    sp, tot, o, beam = _run_scan()
    p = _preset('fit-lines', sum__width='detector', sum__noise_kev=0.17)
    r = M.fit(tot, p, elements=sp, line_options=o, beam_kev=beam, recommend=True)
    po = M.options_of(p, o)
    f = fl.fit_line_series_recommended(tot, po.sum['options'], poisson=True, detector_width=True,
                                       noise_kev=0.17, strip_escapes=po.sum['strip_escapes'], beam_kev=beam,
                                       noise_set=True)
    assert r['method'] == f['method'] and r['error_scale'] == f['error_scale'] and r['tried'] == f['tried']
    _same_sum(r, f)
    if f['error_scale'] != 1.0:                         # #799 item 6: the Sum's errors only
        fe = r['elements']
        assert r['each'][0].peaks[0].area_err != fe.total[0].peaks[0].area_err


def test_the_recommenders_error_scale_multiplies_the_sums_errors_only(monkeypatch):
    """#799 item 6, ported as it is: through the engine the table's scale (here forced to 1.5 on every method of the
    cell) multiplies the Sum's errors, and the engine's own sum and its elements keep theirs."""
    real = fl.choose_rule

    def scaled(rules, kind, levels):
        cell, how = real(rules, kind, levels)
        cell = copy.deepcopy(cell)
        cell['error_scale'] = 1.5
        cell['fallback_scales'] = [1.5] * len(cell.get('fallback') or [])
        for r in cell.get('reader_fallback') or []:
            r['error_scale'] = 1.5
        return cell, how
    monkeypatch.setattr(fl, 'choose_rule', scaled)
    sp, tot = T.gen()
    r = M.fit(tot, _preset('fit-lines'), elements=sp, line_options=T.fo(), beam_kev=10.0, recommend=True)
    assert r['method'] != 'default' and r['error_scale'] == 1.5
    fe = r['elements']
    for a, b in zip(r['each'], fe.total):
        assert a.peaks[0].area_err == b.peaks[0].area_err * 1.5 and a.peaks[0].area == b.peaks[0].area
    plain = M.fit(tot, _preset('fit-lines', **{'sum__escape': 'strip'}), elements=sp, line_options=T.fo())
    assert [q.peaks[0].area_err for q in fe.each[0]] == [q.peaks[0].area_err for q in plain['elements'].each[0]]


@pytest.mark.parametrize('model', ['fit-lines', 'per-element'])
def test_the_recommender_turns_the_fallback_on_under_the_engine(model):
    # #809 item 1 (main man, 2026-12-18): the bench scored its methods with the fallback on, as Fit lines' recommender
    # runs them under 'two-models'. A line at the detector's width: the line test fails and the fallback runs
    sp, tot = T.gen(factor=1.0)
    if model == 'fit-lines':
        on_p, off_p, kw_on, kw_off = _preset('fit-lines'), _preset('fit-lines', statistics__fallback=False), {}, {}
    else:
        on_p = off_p = _preset('tail-scatter', fit__model='per-element')
        eo = M.options_of(on_p, T.fo()).elements
        kw_on = dict(elements_options=T.dataclasses.replace(eo, fallback=True))
        kw_off = dict(elements_options=T.dataclasses.replace(eo, fallback=False))
    on = M.fit(tot, on_p, elements=sp, line_options=T.fo(), beam_kev=10.0, recommend=True, **kw_on)
    off = M.fit(tot, off_p, elements=sp, line_options=T.fo(), beam_kev=10.0, recommend=True, **kw_off)
    assert on['fallback'] and not on['fallback'].startswith(E.UNCHECKED)        # the fallback ran
    assert off['method'] == on['method'] and off['fallback'] == on['fallback'] and off['j'] == on['j']
    assert [(f.peaks[off['j']].area, f.peaks[off['j']].area_err) for f in off['each']] == [
        (f.peaks[on['j']].area, f.peaks[on['j']].area_err) for f in on['each']]
    assert M.RECOMMENDER_FALLBACK in off['notes'] and M.RECOMMENDER_FALLBACK in off['elements'].notes
    assert M.RECOMMENDER_FALLBACK not in on['notes'] and M.RECOMMENDER_FALLBACK not in on['elements'].notes
    if model == 'fit-lines':                       # without the recommender Fallback off stays off
        plain = M.fit(tot, off_p, elements=sp, line_options=T.fo(), beam_kev=10.0)
        assert plain['fallback'].startswith(E.UNCHECKED) and M.RECOMMENDER_FALLBACK not in plain['notes']


def test_the_runner_hook_leaves_the_recommender_as_it_was():
    sp, tot, o, beam = _run_scan()
    a = fl.fit_line_series_recommended(tot, o, beam_kev=beam, noise_kev=0.17, noise_set=True)
    b = fl.fit_line_series_recommended(tot, o, beam_kev=beam, noise_kev=0.17, noise_set=True,
                                       runner=fl.fit_line_series)
    assert a['method'] == b['method']
    _same_sum(a, b)


def test_per_element_gives_the_engines_sum_and_the_main_result():
    sp, tot = T.gen()
    p = _preset('tail-scatter', fit__model='per-element', fit__main='combined')
    r = M.fit(tot, p, elements=sp, line_options=T.fo())
    fe = r['elements']
    assert r['model'] == 'per-element' and r['main'] == 'combined' and r['j'] == 0
    assert [q.peaks[0].area for q in r['each']] == [q.peaks[0].area for q in fe.total]
    direct = E.fit_elements(sp, tot, M.options_of(p, T.fo()).elements)
    assert [q.peaks[0].area for q in fe.total] == [q.peaks[0].area for q in direct.total]
    one = M.fit(tot[:1], p, line_options=T.fo())        # a single spectrum: the sum alone
    assert one['main'] == 'sum' and one['elements'].each == []
    assert any('Combined asked, but no element was fitted' in w for w in one['words'])
    lone = M.fit(tot, p, elements=sp[:1], line_options=T.fo())
    assert lone['main'] == 'sum' and any('only one element' in w for w in lone['words'])


@pytest.mark.parametrize('pull', [False, True], ids=['one pass', 'the law pull: two passes'])
def test_on_point_is_called_once_per_point_with_the_results_own_objects(pull):
    sp, tot = T.gen()
    o = E.ElementsOptions(line_options=T.fo(), shape='tail', shape_free=('tail_kev',),
                          **(dict(shape_pull={'tail_kev': 0.01}, shape_pull_target='law') if pull else {}))
    seen = []
    with_cb = E.fit_elements(sp, tot, o, on_point=lambda k, pf: seen.append((k, pf)))
    plain = E.fit_elements(sp, tot, o)
    assert [k for k, _ in seen] == list(range(len(tot)))
    for k, pf in seen:
        assert pf.total is with_cb.total[k] and pf.combined is with_cb.combined[k]
        assert all(pf.each[e] is with_cb.each[e][k] for e in range(len(sp)))
        assert pf.total.peaks[0].area == plain.total[k].peaks[0].area
        assert pf.total.peaks[0].area_err == plain.total[k].peaks[0].area_err


def test_model_fit_passes_on_point_and_on_fit():
    sp, tot = T.gen()
    p = _preset('tail-scatter', fit__model='per-element')
    pts, fits = [], []
    r = M.fit(tot, p, elements=sp, line_options=T.fo(), on_point=lambda k, pf: pts.append(k),
              on_fit=lambda k, f: fits.append((k, f)))
    assert pts == list(range(len(tot))) and [k for k, _ in fits] == pts
    assert all(f is r['each'][k] for k, f in fits)


@pytest.mark.parametrize('pid, paths', [('gauss', {}), ('tail-scatter', dict(fit__model='per-element')),
                                        ('fit-lines', {})], ids=['two-models', 'per-element', 'fit-lines'])
def test_fit_sum_hands_over_each_xeray_fit_as_fit_lines_does(pid, paths):
    # gui man's window PR runs Fit lines through fit_sum: XeRay's fits are drawn live until the Sum's replace them,
    # as fit_line_series' on_xeray did
    sp, tot = T.gen()
    po = M.options_of(_preset(pid, **paths), T.fo())
    seen = []
    r = M.fit_sum(tot, po, elements=sp, on_xeray=lambda k, f: seen.append((k, f)))
    plain = M.fit_sum(tot, po, elements=sp)
    assert r['model'] == po.fit['model'] and [k for k, _ in seen] == list(range(len(tot)))
    assert all(f is r['xeray'][k] for k, f in seen)
    assert [f.area for f in r['xeray']] == [f.area for f in plain['xeray']]       # the hook changes nothing
    assert [f.peaks[r['j']].area for f in r['each']] == [f.peaks[plain['j']].area for f in plain['each']]
    assert [f.peaks[r['j']].area_err for f in r['each']] == [f.peaks[plain['j']].area_err for f in plain['each']]


@pytest.mark.parametrize('pid', ['gauss', 'fit-lines'], ids=['two-models', 'fit-lines'])
def test_model_fit_passes_on_xeray_but_not_with_the_recommender(pid):
    sp, tot = T.gen()
    on, off = [], []
    r = M.fit(tot, _preset(pid), elements=sp, line_options=T.fo(), on_xeray=lambda k, f: on.append((k, f)))
    M.fit(tot, _preset(pid), elements=sp, line_options=T.fo(), beam_kev=10.0, recommend=True,
          on_xeray=lambda k, f: off.append(k))
    assert [k for k, _ in on] == list(range(len(tot))) and all(f is r['xeray'][k] for k, f in on)
    assert off == []


def test_the_fallbacks_core_is_the_presets_unless_gaussian_is_asked():
    """The owner's answer of 2026-12-19 (#739: "the fallback keeps the user's core"): 'preset' the default since,
    'gaussian' sets the core aside as both fallbacks did before."""
    sp, tot = T.TF.series(n=6)[:2]
    base = dict(line_options=T.dataclasses.replace(T.TF.OPT, shape='pseudo-voigt'), centre='held', width='sum',
                peaks='series', line_test='on', core='pseudo-voigt')
    assert E.ElementsOptions(**base).fallback_core == 'preset'
    g = E.fit_elements(sp, tot, E.ElementsOptions(fallback_core='gaussian', **base))
    k = E.fit_elements(sp, tot, E.ElementsOptions(**base))
    assert g.line_test['fallen'] and k.line_test['fallen']
    assert "the core 'pseudo-voigt' set aside" in g.notes and g.options.core == 'gaussian'
    assert "keeps the core 'pseudo-voigt' (fallback_core 'preset')" in k.notes and k.options.core == 'pseudo-voigt'
    assert k.series['line_eta'] != 0.0 and g.series['line_eta'] == 0.0
    for rs in [k.total] + k.each:
        assert all(np.isfinite(r.peaks[0].area) and np.isfinite(r.peaks[0].area_err) and r.peaks[0].area_err > 0
                   for r in rs)
    with pytest.raises(ValueError, match='fallback_core'):
        E.ElementsOptions(fallback_core='lorentz').check()


@pytest.mark.parametrize('pid', ['gauss', 'fit-lines'], ids=['two-models', 'fit-lines'])
def test_model_fit_passes_on_fit_and_on_method_with_the_recommender(pid):
    """LSS_Reader2 #743 (the owner's ruling (d)): with the recommender on, ``on_method`` as each fit tried starts and
    ``on_fit`` with its points' Sum fits (Fit lines' own under 'two-models', the engine's sum under 'fit-lines'), the
    last pass complete; ``on_xeray`` and ``on_point`` stay silent; the result the same to the bit as with no hooks."""
    sp, tot = T.gen()
    seen, quiet = [], []
    r = M.fit(tot, _preset(pid), elements=sp, line_options=T.fo(), beam_kev=10.0, recommend=True,
              on_method=lambda m: seen.append(m), on_fit=lambda k, f: seen.append(k),
              on_xeray=lambda k, f: quiet.append(k), on_point=lambda k, pf: quiet.append(k))
    plain = M.fit(tot, _preset(pid), elements=sp, line_options=T.fo(), beam_kev=10.0, recommend=True)
    assert quiet == [] and seen and isinstance(seen[0], str)
    last = max(i for i, s in enumerate(seen) if isinstance(s, str))
    assert seen[last + 1:] == list(range(len(tot)))
    assert r['method'] == plain['method']
    assert [f.peaks[r['j']].area for f in r['each']] == [f.peaks[plain['j']].area for f in plain['each']]
    assert [f.peaks[r['j']].area_err for f in r['each']] == [f.peaks[plain['j']].area_err for f in plain['each']]
