"""The labels audit's batch A (#961; the owner, 2027-01-01: "We must make the reduction less black-boxed in all
cases"): every label, tooltip and provenance line that named a normalisation says what the numbers on show are,
under every setting of the norm badge and the absorbers badge, and Monp's gain only where a file records it.

No data file is read: the pages' helpers take the settings a result was made with; the burn's label and the
provenance's words take a ``Provenance`` built here."""
from types import SimpleNamespace

import pytest

from expgui import divide as D
from lss_core import burn as burnmod
from lss_core.prereduce import Factors, PreReduction, Provenance

SETTINGS = [dict(by='Monc'), dict(by='Monp'), dict(by='time'), dict(by='none'), dict(by='photons'),
            dict(by='Monc', absorbers=False), dict(by='Monp', absorbers=False), dict(by='time', absorbers=False),
            dict(by='none', absorbers=False)]
# what each page's counts are in, by setting: the divisor's words (with Monp's gain not recorded)
WORDS = {'Monc': '/ Monc / gain', 'photons': '/ Monc photons', 'Monp': '/ Monp', 'time': '/ s', 'none': ''}
RAW = {'Monc': '/ Monc', 'photons': '/ Monc', 'Monp': '/ Monp', 'time': '/ s', 'none': ''}


def _want(words, v):
    return ('counts %s' % words if words else 'counts') + ', absorbers %s' % ('out' if v.get('absorbers', True) else 'in')


def _model(result, made, shown=None):
    """A page's model as the provenance lines read it: the result, the settings it was made with, those on show."""
    return SimpleNamespace(result=result, made_settings=made, settings=shown if shown is not None else dict(made),
                           label='S# 6', scans=[6], last_saved=None, current=lambda: True, exp=None)


def _other(v):
    """Settings on show other than ``v`` in both badges: the lines must name the result's, not these."""
    return dict(by='time' if v['by'] != 'time' else 'none', absorbers=not v.get('absorbers', True))


@pytest.mark.parametrize('v', SETTINGS)
def test_the_divide_helpers_follow_both_badges(v):
    assert D.frame_label(v, 'gid', gain_known=False) == _want(WORDS[v['by']], v)
    # GID's Raw frame takes the whole setting since #961 batch B (the gain, per photon): its words are the page's
    from expgui import gid as G
    assert G.raw_frame_words(SimpleNamespace(exp=None), v) == D.frame_label(v, 'gid', gain_known=False)
    name = D.divisor_name(v)
    assert name == {'Monc': 'Monc', 'photons': 'Monc', 'Monp': 'Monp', 'time': 'Count time (s)',
                    'none': 'Divisor 1 (none)'}[v['by']]
    assert len(D.DIVISOR_CAPTION % name) <= 30                  # a caption under the short-title rule


def test_monp_s_gain_is_said_only_where_the_file_records_it():
    monp = dict(by='Monp')
    assert D.divide_words(monp, gain_known=False) == 'Every experiment divides by Monp' + D.MONP_NO_GAIN
    assert D.divide_words(monp, gain_known=True) == 'Every experiment divides by Monp, with its gain correction'
    assert D.divide_words(dict(monp, gain_monp=False), gain_known=False).endswith(', without the gain correction')
    assert D.MONP_NO_GAIN in D.badge_tip(monp, 'gid', gain_known=False)
    assert D.MONP_NO_GAIN in D.describe(monp, gain_known=False)
    assert D.divide_words(None, gain_known=False) == D.divide_words(None)        # Monc's gain: always said
    from expgui import badges
    assert D.MONP_NO_GAIN in badges.norm_badge('gixos', {'divide': monp}, gain_known=False).tip
    from expgui import align as A
    st = D.pre(monp).curve_kw()
    assert A.divide_text(st, gain_known=False) == 'Monp · absorbers out'
    assert A.divide_text(st, gain_known=True) == 'Monp × gain · absorbers out'
    assert A.divide_text(D.pre(None).curve_kw(), gain_known=False) == 'Monc × gain · absorbers out'
    assert '/ Monp ·' in A.provenance(_model(None, None, dict(st, x='H', y='Pilatus')))


@pytest.mark.parametrize('v', SETTINGS)
def test_the_provenance_lines_name_what_the_result_was_made_with(v):
    from expgui import fluo as F
    from expgui import gid as G
    from expgui import gixos as X
    from expgui import refl as R
    made = dict(R.DEFAULTS, divide=v)
    m = _model(SimpleNamespace(method='joint'), made, dict(R.DEFAULTS, divide=_other(v)))
    line = R.provenance(m)
    assert ' · frames in %s · ' % _want(RAW[v['by']], v) in line and ' · / Monc · ' not in line     # was '/ Monc'
    assert R.provenance(m, made) == line                                   # as a save writes it (its command)
    m = _model(object(), dict(response='beam', distance='calibrate', divide=v), dict(divide=_other(v)))
    assert G.provenance(m).split(' · ')[2] == _want(WORDS[v['by']], v)
    gio = SimpleNamespace(band=(40.0, 48.0), aveframe=None, avepoint=1)
    m = _model(SimpleNamespace(gioxs=gio, background=None, cut_args=None), dict(band=None, divide=v),
               dict(divide=_other(v)))
    assert X.provenance(m).split(' · ')[2] == _want(WORDS[v['by']], v)
    m = _model(SimpleNamespace(mode='xfntr'), dict(range_ev='', monitor='Monc', divide=v), dict(divide=_other(v)))
    assert F.provenance(m).split(' · ')[1] == 'Experiment.fluorescence, ' + _want(WORDS[v['by']], v)


def _record(pre, gains=(1.0, 1.0), kind='pilatus', gain_applied=True):
    rows = tuple(Factors(6, k, 1e6, g, None, 0, 1.0) for k, g in enumerate(gains))
    from lss_core.prereduce import divided_by
    return Provenance(pre, kind, rows, 'Experiment.cut', divided_by(pre, kind), gain_applied=gain_applied)


def test_a_result_s_words_say_monp_s_gain_from_its_rows():
    one = _record(PreReduction(by='Monp'))
    assert one.unit() == ('/ Monp', 'absorbers out') and 'its gain factor 1 on every row' in one.describe()
    two = _record(PreReduction(by='Monp', absorbers=False), gains=(2.0, 2.0))
    assert two.unit() == ('/ Monp / gain', 'absorbers in') and 'with its gain correction where recorded' in \
        two.describe()
    assert 'where recorded' in PreReduction(by='Monp').describe()           # a setting: where a header records it
    assert _record(PreReduction()).unit() == ('/ Monc / gain', 'absorbers out')
    assert _record(PreReduction(by='photons')).unit() == ('/ Monc photons', 'absorbers out')
    assert _record(PreReduction(by='none', absorbers=False)).unit() == ('counts', 'absorbers in')
    assert _record(PreReduction(by='photons'), gain_applied=False).unit() == ('/ Monc', 'absorbers out')


@pytest.mark.parametrize('kind, name', [('reflectivity', 'Reflected intensity'), ('gid', 'Intensity'),
                                        ('fluorescence', 'Line intensity')])
@pytest.mark.parametrize('pre, words', [(PreReduction(), '%s / Monc / gain\nabsorbers out'),
                                        (PreReduction(by='Monp'), '%s / Monp\nabsorbers out'),
                                        (PreReduction(by='time', absorbers=False), '%s / s\nabsorbers in'),
                                        (PreReduction(by='none'), '%s (counts)\nabsorbers out')])
def test_the_burn_panels_name_the_normalisation_their_values_were_made_with(kind, name, pre, words):
    rec = _record(pre, kind='vortex' if kind == 'fluorescence' else 'pilatus', gain_applied=kind != 'reflectivity')
    res = SimpleNamespace(kind=kind, provenance=rec)
    want = words % name
    if kind == 'reflectivity':                     # its patch takes the gain out: no gain said
        want = want.replace(' / gain', '')
    assert burnmod.ylabel(res, 'intensity') == want
    assert burnmod.ylabel(SimpleNamespace(kind=kind, provenance=None), 'intensity') == burnmod.UNITS[kind]['intensity']
    if kind == 'gid':
        assert burnmod.ylabel(res, 'fwhm') == burnmod.UNITS['gid']['fwhm']


@pytest.mark.parametrize('v', SETTINGS)
def test_the_raw_pages_name_the_divisor_and_the_frame_s_units(qapp, v):
    from expgui import gid as G
    from expgui import gixos as X
    from views import addendumtip
    m = G.GIDModel()
    page = G.RawPage(m)
    m.settings['divide'] = v
    m.settingsChanged.emit()                      # no views yet: the labels of what will be read
    name = D.divisor_name(v)
    assert page.monitorCard.caption.text() == '%s and absorber' % name
    # the frame takes the whole setting since #961 batch B (the gain, per photon): the card says so
    assert addendumtip.short_part(page.frameCard.toolTip(), True) == G.FRAME_TIP % _want(WORDS[v['by']], v)
    page.views, page.views_divide = [object()], dict(v, by='Monc' if v['by'] != 'Monc' else 'Monp')
    page.image, page.image_divide = (0, None), page.views_divide
    m.settings['divide'] = v
    page.show_labels()                            # on show: what they were read with, not the settings on show
    assert page.monitorCard.caption.text() == '%s and absorber' % D.divisor_name(page.views_divide)
    assert addendumtip.short_part(page.frameCard.toolTip(), True) == \
        G.FRAME_TIP % _want(WORDS[page.views_divide['by']], v)
    page.views = page.image = None
    mx = X.GIXOSModel()
    xp = X.RawPage(mx)
    mx.settings['divide'] = v
    mx.settingsChanged.emit()
    assert xp.monitorCard.caption.text() == '%s and absorber' % name
    for p in (page, xp):
        p.deleteLater()
