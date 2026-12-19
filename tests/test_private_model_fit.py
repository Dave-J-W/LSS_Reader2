"""#739 step 9a (the one entry, ``fitcore.model``) on the owner's real seven-element energy scans (rule 16; private
data, not in the repository, skipped where absent, as on CI). The scans are those of
``tests/test_private_mca_elements.py``'s list; nothing here names them, and the tests refer to its entries by index.

- Under 'two-models' (every built-in; here the default, tail-scatter) the entry's Sum is Fit lines' fit and its
  elements the engine's, each to the bit against a direct call with the same options: the entry moves no number.
- Under 'fit-lines' (rung 0) the entry's Sum is Fit lines' fit at every point to the bit, under both weights; with the
  recommender (the beam given) it is ``fit_line_series_recommended``'s choice and numbers to the bit.
- Under 'per-element' (the one model) with the scatter held, every point has a number and a finite non-zero error for
  the Sum, each element present and Combined, and Combined is the main result where it is asked.

No number of the scans is looked at: the tests ask only that two paths are the same, or finite. Since #739 step 9b
Fit lines itself is the engine's rung 0, so rung 0 is held to its chain as it ran before (``tests/fit_lines_chain.py``).
"""
import copy
from dataclasses import replace

import numpy as np
import pytest

import test_private_mca_elements as pme
import test_private_edge_family as tpe

pytestmark = [pytest.mark.private, pytest.mark.skipif(not pme.SCANS, reason=pme.NO_LIST)]
IDS = ['elements%d' % k for k in pme.INDICES]


def _scan(k):
    from lss_core import fitlines, mcaelements_fit as F
    each, total, options, beams, window = tpe._whole(k)
    lists = [(list(each[e]) + [None] * len(total))[:len(total)] for e in sorted(each)]   # as the window gives them
    line = F.edge_crossed(beams, F.centre_of(options['options']), window)[2]
    fo = replace(options['options'], centres=(float(line),))
    esc = fitlines.scan_escape(total, [{'Energy': float(b)} for b in beams], fo, True)['scale']
    return lists, list(total), fo, np.asarray(beams, float), esc


def _preset(pid, **paths):
    from lss_core.fitcore import presets as P
    p = copy.deepcopy(P.built_in(pid))
    for path, value in paths.items():
        P.set_path(p, path.replace('__', '.'), value)
    return p


def _same_sum(a, b):
    assert len(a['each']) == len(b['each'])
    compared = 0
    for ra, rb in zip(a['each'], b['each']):
        assert (ra is None) == (rb is None)
        if rb is None:
            continue
        compared += 1
        pa, pb = ra.peaks[a['j']], rb.peaks[b['j']]
        assert (pa.area, pa.area_err, pa.height, pa.centre, pa.fwhm) == (pb.area, pb.area_err, pb.height, pb.centre,
                                                                        pb.fwhm)
    assert compared > 0


def _fit_lines(po, total, esc, before_9b=False, **more):
    from lss_core.fitcore import fluorescence as fl
    from fit_lines_chain import fit_line_series_before_9b
    s, x = po.sum, po.extra
    run = fit_line_series_before_9b if before_9b else fl.fit_line_series
    return run(total, s['options'], detector_width=s['detector_width'], noise_kev=s['noise_kev'],
                              strip_escapes=s['strip_escapes'], poisson=x['poisson'],
                              width_from_run=x['width_from_run'], fallback=x['fallback'],
                              limits_when_refused=x['limits_when_refused'], family=x['family'], escape_scale=esc,
                              **more)


@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_two_models_through_the_entry_moves_no_number_on_the_real_scans(k):
    from lss_core.fitcore import elements as E
    from lss_core.fitcore import model as M
    lists, total, fo, beams, esc = _scan(k)
    p = _preset('tail-scatter')
    po = M.options_of(p, fo, beam_kev=beams, escape_scale=esc)
    r = M.fit(total, p, elements=lists, line_options=fo, beam_kev=beams, escape_scale=esc, recommend=False)
    _same_sum(r, _fit_lines(po, total, esc, beam_kev=float(np.nanmedian(beams))))
    fe = E.fit_elements(lists, total, po.elements)
    for e in range(len(lists)):
        for a, b in zip(r['elements'].each[e], fe.each[e]):
            assert (a is None) == (b is None)
            if b is not None:
                assert (a.peaks[0].area, a.peaks[0].area_err) == (b.peaks[0].area, b.peaks[0].area_err)
    assert [c['area'] for c in r['elements'].combined] == [c['area'] for c in fe.combined]


@pytest.mark.parametrize('poisson', [True, False], ids=['poisson', 'data'])
@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_rung_0_through_the_entry_is_fit_lines_on_the_real_scans(k, poisson):
    from lss_core.fitcore import model as M
    lists, total, fo, beams, esc = _scan(k)
    p = _preset('fit-lines', statistics__weights='poisson' if poisson else 'data')
    po = M.options_of(p, fo, escape_scale=esc)
    r = M.fit(total, p, elements=lists, line_options=fo, escape_scale=esc, recommend=False)
    f = _fit_lines(po, total, esc, before_9b=True)
    assert f['each'] and r['elements'].series['linear']
    _same_sum(r, f)
    assert r['fallback_kind'] == f['fallback_kind'] and repr(r['limits']) == repr(f['limits'])


@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_the_recommender_through_the_entry_is_fit_lines_recommended_on_the_real_scans(k):
    from lss_core.fitcore import fluorescence as fl
    from lss_core.fitcore import model as M
    lists, total, fo, beams, esc = _scan(k)
    p = _preset('fit-lines')
    po = M.options_of(p, fo, escape_scale=esc)
    beam = float(np.nanmedian(beams))
    r = M.fit(total, p, elements=lists, line_options=fo, beam_kev=beam, escape_scale=esc, recommend=True)
    f = fl.fit_line_series_recommended(total, po.sum['options'], poisson=po.extra['poisson'],
                                       detector_width=po.sum['detector_width'], noise_kev=po.sum['noise_kev'],
                                       strip_escapes=po.sum['strip_escapes'], beam_kev=beam, escape_scale=esc)
    assert r['method'] == f['method'] and r['error_scale'] == f['error_scale']
    _same_sum(r, f)


@pytest.mark.parametrize('k', pme.INDICES, ids=IDS)
def test_the_one_model_gives_a_finite_number_everywhere_on_the_real_scans(k):
    from lss_core.fitcore import model as M
    lists, total, fo, beams, esc = _scan(k)
    p = _preset('tail-scatter', fit__model='per-element', fit__main='combined')
    r = M.fit(total, p, elements=lists, line_options=fo, beam_kev=beams, escape_scale=esc, recommend=False)
    assert r['main'] == 'combined'
    for q in r['each']:
        pk = q.peaks[0]
        assert np.isfinite(pk.area) and np.isfinite(pk.area_err) and pk.area_err > 0
    for rs in r['elements'].each:
        for q in rs:
            if q is not None:
                assert np.isfinite(q.peaks[0].area) and np.isfinite(q.peaks[0].area_err) and q.peaks[0].area_err > 0
    for c in r['elements'].combined:
        assert np.isfinite(c['area']) and np.isfinite(c['area_err']) and c['area_err'] > 0
