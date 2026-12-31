"""#933 part 2 with #918's Pilatus tab: a Pilatus setting the old keywords cannot say (the flat field as stored, a
bad-pixel pass) reaches every Pilatus page's reduction as the PreReduction object itself, and the page's recipe names
it, so that a remake reads the frames the same way (the public NX file). At the default nothing changes: the pages
pass the old keywords, and every recipe reads as before (the pages' own tests).
"""
import os

import numpy as np
import pytest

from expgui import divide as D
from lss_core import live
from lss_core.experiment import Experiment
from lss_core.prereduce import PreReduction as P

SPEC = 'sample_data/NX_school/2026sep/20260923'
needs_nx = pytest.mark.skipif(not os.path.exists(SPEC), reason='NX_school data not present')
STORED = {'flat_field': 'stored'}
PASS = {'bad_pixel_iterations': 1, 'bad_pixel_factor': 5}


def _same(a, b):
    """Two lists of (name, profile) pairs, equal name for name and number for number."""
    return [n for n, _p in a] == [n for n, _p in b] and all(
        np.array_equal(x, y, equal_nan=True) for (_n, x), (_m, y) in zip(a, b))


def test_the_object_goes_where_its_keywords_cannot_say_it():
    from expgui import refl as R
    assert D.pre(STORED).call_kw('frame') == {'pre': P(flat_field='stored')}
    assert D.pre(None).call_kw('frame') == {} and D.pre(None).call_kw('reflectivity') == {'absorbers_out': True}
    assert D.pre(PASS).call_kw('reflectivity') == {'pre': P(bad_pixel_iterations=1, bad_pixel_factor=5)}
    assert D.pre(dict(STORED, by='Monp')).call_kw('burn') == {'pre': P(by='Monp', flat_field='stored')}
    st = dict(R.DEFAULTS, divide=STORED)
    kw = R.reflectivity_kwargs(st)
    assert kw['pre'] == P(flat_field='stored') and 'absorbers_out' not in kw and 'divide_by' not in kw
    assert "pre=PreReduction(flat_field='stored')" in R.script_line([6, 7], st)
    assert 'pre=' not in R.script_line([6, 7], dict(R.DEFAULTS))                    # the default: as before


@needs_nx
def test_the_gixos_page_reads_as_the_tab_says_and_its_recipes_remake_it():
    from expgui import gixos as X
    exp = Experiment(SPEC)
    base = X.gixos_job(exp, [6], dict(X.DEFAULTS))
    out = X.gixos_job(exp, [6], dict(X.DEFAULTS, divide=STORED))
    assert 'pre=' not in base.gioxs_recipe
    assert "pre=PreReduction(flat_field='stored')" in out.gioxs_recipe
    assert not _same(out.gioxs.profiles, base.gioxs.profiles)                      # NX's frames: the readings differ
    _call, again, _scans, _points = live.remake(out.gioxs_recipe, [6], exp)
    assert _same(again.profiles, out.gioxs.profiles)                               # the remake reads as stored too
    if out.cut is not None:
        assert "pre=PreReduction(flat_field='stored')" in out.cut_recipe
        _call, cut_again, _scans, _points = live.remake(out.cut_recipe, [6], exp)
        assert np.array_equal(cut_again.cuts[0], out.cut.cuts[0], equal_nan=True)


@needs_nx
def test_the_gid_raw_views_and_the_gisaxs_map_follow_the_tab():
    from expgui import gid as G
    from expgui import gisaxs as S
    exp = Experiment(SPEC)
    views = G.views_job(exp, [6], PASS)
    plain = G.views_job(exp, [6], None)
    assert len(views) == len(plain)
    img = G.image_job(exp, views[0], STORED)[0]
    assert not np.array_equal(img, G.image_job(exp, plain[0], None)[0], equal_nan=True)
    out = S.gisaxs_job(exp, [6], dict(S.DEFAULTS, divide=STORED))
    assert "pre=PreReduction(flat_field='stored')" in out.map.recipe, out.map.recipe
    assert 'pre=' not in S.gisaxs_job(exp, [6], dict(S.DEFAULTS)).map.recipe


def test_the_pilatus_section_alone_is_what_raw_counts_take():
    full = P(by='Monp', gain=False, absorbers=False, flat_field='stored', bad_pixel_iterations=1, bad_pixel_factor=5,
             slow_points_out=False)
    assert full.pilatus_only() == P(flat_field='stored', bad_pixel_iterations=1, bad_pixel_factor=5)
    assert P(by='time', absorbers=False).pilatus_only() == P() and P().pilatus_only().call_kw('frame') == {}


@needs_nx
def test_gisaxs_raw_counts_follow_the_tab_and_divide_by_nothing():
    """#947 item 4 (the owner, 2026-12-31: "of course, that's why we are working in a per-data-type paradigm now"):
    GISAXS's raw counts take the Pilatus tab's flat field and bad-pixel pass, as every Pilatus view does, and nothing
    of the norm badge or the absorbers badge, which they never divide by. At the tab's defaults they are read as
    before, bit for bit, and their recipe names no ``pre``; until then the page passed them neither."""
    from expgui import gisaxs as S
    exp = Experiment(SPEC)
    raw = dict(S.DEFAULTS, raw_counts=True)
    plain = S.gisaxs_job(exp, [6], raw)
    assert 'pre=' not in plain.map.recipe and 'raw_counts=True' in plain.map.recipe
    for divide in ({'by': 'Monp'}, {'absorbers': False}, {'by': 'time', 'gain': False}):
        same = S.gisaxs_job(exp, [6], dict(raw, divide=divide))
        assert 'pre=' not in same.map.recipe
        assert np.array_equal(same.map.data, plain.map.data, equal_nan=True)
    stored = S.gisaxs_job(exp, [6], dict(raw, divide=dict(STORED, by='Monp')))
    assert "pre=PreReduction(flat_field='stored')" in stored.map.recipe, stored.map.recipe
    assert not np.array_equal(stored.map.data, plain.map.data, equal_nan=True)
    again = exp.gisaxs([6], raw_counts=True, pre=P(flat_field='stored'))
    assert np.array_equal(again.data, stored.map.data, equal_nan=True)
    assert S.map_kwargs(exp, dict(raw, divide=dict(PASS, absorbers=False)))['pre'] == P(**PASS)
