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


@needs_nx
def test_gisaxs_counts_with_the_absorbers_in_are_the_raw_counts_and_follow_the_tab():
    """2027-01-01: GISAXS's raw counts are the norm badge's counts with the absorbers badge off, as every page's
    are; the Pilatus tab reaches them as it reaches every Pilatus view (#947 item 4, the owner: "of course, that's why
    we are working in a per-data-type paradigm now"). The numbers are the core's raw counts, bit for bit."""
    from expgui import gisaxs as S
    exp = Experiment(SPEC)
    counts = dict(S.DEFAULTS, divide={'by': 'none', 'absorbers': False})
    plain = S.gisaxs_job(exp, [6], counts)
    assert np.array_equal(plain.map.data, exp.gisaxs([6], raw_counts=True).data, equal_nan=True)
    stored = S.gisaxs_job(exp, [6], dict(counts, divide=dict(counts['divide'], **STORED)))
    assert "flat_field='stored'" in stored.map.recipe, stored.map.recipe
    assert np.array_equal(stored.map.data, exp.gisaxs([6], raw_counts=True, pre=P(flat_field='stored')).data,
                          equal_nan=True)
    assert not np.array_equal(stored.map.data, plain.map.data, equal_nan=True)
