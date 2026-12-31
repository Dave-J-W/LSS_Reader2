"""lss_core.prereduce (#933, stage 1 of #929): the PreReduction settings object that every reduction takes as
``pre=``, in place of the old keywords (absfac, monitor_gain, per_photon, divide_by, absorbers_out, the bad-pixel
pass) and of the flat-field global. The owner, 2026-12-31: "Let's implement everything you've just said to me, in a
methodical fashion."
"""
import ast
import dataclasses
import itertools
import os

import numpy as np
import pytest

from lss_core import divisor, images, live, prereduce
from lss_core.experiment import Experiment
from lss_core.prereduce import PreReduction as P

SPEC = 'sample_data/NX_school/2026sep/20260923'
needs_nx = pytest.mark.skipif(not os.path.exists(SPEC), reason='NX_school data not present')


def test_the_defaults_and_what_is_refused():
    p = P()
    assert p.is_default() and p.changes() == {} and p.script() == 'PreReduction()'
    assert (p.divide_by, p.per_photon, p.monitor_gain, p.frame_absfac, p.exact_flat_field) == (None, False, True,
                                                                                               None, None)
    for bad in (dict(by='Mond'), dict(flat_field='legacy'), dict(dead_time='paralysable'),
                dict(bad_pixel_iterations=-1), dict(bad_pixel_iterations=1.5)):
        with pytest.raises(ValueError):
            P(**bad)
    with pytest.raises(dataclasses.FrozenInstanceError):
        p.by = 'Monp'
    assert P(flat_field='stored').exact_flat_field is False and P(flat_field='exact').exact_flat_field is True
    assert P(by='Monp', absorbers=False).script() == "PreReduction(by='Monp', absorbers=False)"
    assert 'Monp' in P(by='Monp').describe() and 'kept in' in P(absorbers=False).describe()


def test_the_old_keywords_make_the_object():
    f = P.from_keywords
    assert f() == P() and f(divide_by='Monc') == P()
    assert f(per_photon=True).by == 'photons' and f(divide_by='Monp').by == 'Monp'
    with pytest.raises(ValueError, match='per incident photon needs Monc'):
        f(per_photon=True, divide_by='time')
    assert f(monitor_gain=None) == P() and f(monitor_gain=False).monitor_gain is False      # a burn's None
    assert f(absfac=1.0) == P(absorbers=False) == f(absfac=1)               # a factor of 1: the absorbers kept in
    assert f(absfac=2.0) == P(absfac=2.0) and f(absfac=2.0).frame_absfac == 2.0
    assert f(absorbers_out=False) == P(absorbers=False) and f(absorbers_out=True) == P()   # Reflectivity's kind
    assert f(bad_pixel_iterations=2, bad_pixel_factor=3).changes() == {'bad_pixel_iterations': 2,
                                                                       'bad_pixel_factor': 3}
    assert f(calibrated_foils=False).calibrated_foils is False and f(flat_field='stored').flat_field == 'stored'


def test_a_reduction_takes_pre_or_the_keywords_never_both():
    assert prereduce.of(None, divide_by='time') == P(by='time')
    q = P(by='Monp', absorbers=False)
    assert prereduce.of(q, absfac=None, monitor_gain=True, per_photon=False, divide_by=None, absorbers_out=False,
                        bad_pixel_iterations=0, bad_pixel_factor=1.0, calibrated_foils=True) is q
    assert prereduce.of(q, monitor_gain=None, per_photon=None, divide_by='Monc') is q    # a burn's None, a typed Monc
    with pytest.raises(ValueError, match='divide_by, monitor_gain'):
        prereduce.of(q, divide_by='time', monitor_gain=False)
    with pytest.raises(ValueError, match='absfac'):
        prereduce.of(q, absfac=1.0)
    with pytest.raises(ValueError, match='absorbers_out'):
        prereduce.of(q, absorbers_out=True)
    with pytest.raises(TypeError):
        prereduce.of({'by': 'Monp'})


def _adapters(v):
    """The Experiment layout's adapters as they were before #933 (``expgui/divide.py`` at 612c7305: core_kw,
    absorbers_kw, gid_params, align_settings), kept here as the characterisation the object's methods must give."""
    by, gain, gain_monp, ab = v['by'], v['gain'], v['gain_monp'], v['absorbers']
    dv = None if by in ('Monc', 'photons') else by
    mg = (gain or by == 'photons') if by in ('Monc', 'photons') else (gain_monp if by == 'Monp' else False)
    core = {}
    if dv is not None:
        core['divide_by'] = dv
    if by == 'photons':
        core['per_photon'] = True
    elif not mg:
        core['monitor_gain'] = False
    frame = dict(core, **({} if ab else {'absfac': 1.0}))
    refl = dict(({'divide_by': dv} if dv else {}), **({'absorbers_out': True} if ab else {}))
    if by == 'photons':
        gidp = dict({'normalise': 'photons', 'gain': False}, **({} if ab else {'absfac': 1.0}))
    else:
        gidp = {'normalise': 'absorbers' if ab else 'monitor', 'gain': bool(mg)}
    column = {'Monc': 'Monc', 'photons': 'Monc', 'Monp': 'Monp', 'time': 'Seconds', 'none': None}[by]
    curve = {'monitor': column, 'monitor_gain': bool(mg) and by != 'photons', 'per_photon': by == 'photons',
             'absorbers_out': ab}
    return core, frame, refl, gidp, curve, dv, mg


def test_the_object_gives_what_the_layouts_adapters_gave():
    """All 40 layout settings: each reduction family's keywords are what the layout passed before #933."""
    for by, gain, gain_monp, ab in itertools.product(prereduce.BYS, (True, False), (True, False), (True, False)):
        v = dict(by=by, gain=gain, gain_monp=gain_monp, absorbers=ab)
        p = P(**v)
        core, frame, refl, gidp, curve, dv, mg = _adapters(v)
        assert (p.divisor_kw(), p.frame_kw(), p.reflectivity_kw(), p.gid_params(), p.curve_kw()) == (
            core, frame, refl, gidp, curve), v
        assert (p.divide_by, p.monitor_gain) == (dv, mg), v


def test_a_recipe_reads_as_before_and_names_what_the_keywords_cannot():
    given = dict(absfac=None, monitor_gain=True, per_photon=False, divide_by='time')
    assert prereduce.recipe(None, **given) == (given, '')                  # no pre: the keywords as given
    assert prereduce.recipe(P(by='Monp', gain_monp=False, absorbers=False), **given) == (
        dict(absfac=1.0, monitor_gain=False, per_photon=False, divide_by='Monp'), '')
    kw, extra = prereduce.recipe(P(by='Monp', flat_field='stored'), **given)
    assert kw == dict(absfac=None, monitor_gain=True, per_photon=False, divide_by=None)    # the keywords' defaults
    assert extra == "pre=PreReduction(by='Monp', flat_field='stored')"
    back = live._value(ast.parse(extra[len('pre='):], mode='eval').body)     # a remake reads it back
    assert back == P(by='Monp', flat_field='stored')


@needs_nx
def test_a_reduction_given_pre_equals_it_given_the_keywords():
    """Stage 1 moves no number: pre= and the old keywords give the same arrays, bit for bit (NX scan 6, 19 frames)."""
    exp = Experiment(SPEC)
    cases = ((dict(divide_by='time', monitor_gain=False), P(by='time')),
             (dict(per_photon=True, absfac=1.0), P(by='photons', absorbers=False)),
             (dict(monitor_gain=False), P(gain=False)),
             (dict(divide_by='Monp'), P(by='Monp')))
    for kw, pre in cases:
        a = exp.cut([6], 'Pix V', (90, 100), summed=True, **kw)
        b = exp.cut([6], 'Pix V', (90, 100), summed=True, pre=pre)
        assert np.array_equal(a.cuts[0], b.cuts[0], equal_nan=True), kw
        ga, gb = exp.gioxs([6], **kw), exp.gioxs([6], pre=pre)
        assert [n for n, _p in ga.profiles] == [n for n, _p in gb.profiles] and all(   # (name, profile) pairs
            np.array_equal(x, y, equal_nan=True) for (_n, x), (_m, y) in zip(ga.profiles, gb.profiles)), kw
    ra = exp.reflectivity([6, 7], divide_by='Monp', absorbers_out=True)
    rb = exp.reflectivity([6, 7], pre=P(by='Monp'))
    assert np.array_equal(ra.ref, rb.ref, equal_nan=True)
    ca = exp.curve(6, 'L', 'Pilatus', monitor='Monp', monitor_gain=True, absorbers_out=True)
    cb = exp.curve(6, 'L', 'Pilatus', pre=P(by='Monp'))
    assert np.array_equal(ca.y, cb.y) and ca.columns == cb.columns and np.all(ca.y > 0)   # a column with counts
    with pytest.raises(ValueError, match='not both'):
        exp.cut([6], 'Pix V', (90, 100), divide_by='time', pre=P())
    with pytest.raises(ValueError, match='pre= divides by'):
        exp.curve(6, 'L', 'Pilatus', monitor='Monc', pre=P(by='Monp'))


@needs_nx
def test_the_flat_field_follows_pre_not_the_global(monkeypatch):
    """#933: the flat-field mode out of ``images.FLAT_FIELD_EXACT``: pre's own, whatever the global holds, and the
    global left as it was (the old GUI still sets it, and None follows it)."""
    exp = Experiment(SPEC)
    cut = lambda **kw: exp.cut([6], 'Pix V', (90, 100), summed=True, **kw).cuts[0]
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)
    stored = cut()
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', True)
    exact = cut()
    assert not np.array_equal(stored, exact, equal_nan=True)                # NX's PILATUS3 frames: the modes differ
    assert np.array_equal(cut(pre=P(flat_field='stored')), stored, equal_nan=True)
    assert images.FLAT_FIELD_EXACT is True
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)
    assert np.array_equal(cut(pre=P(flat_field='exact')), exact, equal_nan=True)
    assert np.array_equal(cut(pre=P()), stored, equal_nan=True)             # None: the global's, as before
    g = exp.gisaxs([6], points={6: [3]}, pre=P(flat_field='exact'))
    assert "pre=PreReduction(flat_field='exact')" in g.recipe              # the keywords cannot say it: named


@needs_nx
def test_a_diffuse_track_recipe_names_its_divisor(tmp_path):
    """#933: the diffuse track's recipe wrote no ``divide_by`` (#921), so a track divided by the counting time
    remade per Monc; it names it now, and the remake gives the track's numbers."""
    exp = Experiment(SPEC)
    t = exp.diffuse_track([6], (90, 100), divide_by='time')
    assert "divide_by='time'" in t.recipe
    _call, again, _scans, _points = live.remake(t.recipe, [6], exp)
    assert np.array_equal(again.y, t.y, equal_nan=True)
    assert "divide_by" not in exp.diffuse_track([6], (90, 100)).recipe      # Monc: the recipe as before
    assert divisor.script_kw(None) == ''
