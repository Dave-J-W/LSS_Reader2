"""The Fit setup rows' one-fit words follow the preset's model (#738, the MCA Fit setup rebuild; main man, 2026-12-18):
under 'two-models' a row acting on one fit says "sum fit only" or "elements only", in its label and its tooltip; under
'per-element' and 'fit-lines' those words go, the engine applying the row to both fits, except on the rows that act on
one fit by nature (``fitsetupcontrols.BY_NATURE``). A check or output row says "check/output" under every model."""
import pytest

from lss_core.fitcore import presets as P
from views import fitsetupcontrols as C


def _label(t, path):
    c = t.control(path)
    return c.parentWidget().layout().labelForField(c).text(), c.toolTip()


def _set_model(t, model):
    t.control('fit.model').set_value(model)          # an edit of the Model row, as the user makes it


def test_the_words_by_model_for_every_row():
    for o in P.OPTIONS:
        two = C.acts_words(o, 'two-models')
        assert two == C.ACTS.get(o.acts_on), o.path
        for model in ('per-element', 'fit-lines'):
            other = C.acts_words(o, model)
            if o.acts_on == 'check' or o.path in C.BY_NATURE:
                assert other == two, (o.path, model)
            elif model == 'per-element' and o.path in C.SEED_ONLY:
                assert other == 'series seed only', (o.path, model)
            else:
                assert other is None, (o.path, model)
    assert set(C.BY_NATURE) <= {o.path for o in P.OPTIONS if o.acts_on in ('sum', 'elements')}
    assert set(C.SEED_ONLY) <= {o.path for o in P.OPTIONS if o.path.startswith('sum.')}


@pytest.mark.parametrize('model', ['two-models', 'per-element', 'fit-lines'])
def test_no_two_live_rows_read_alike(model):
    """#845: under one model the one-fit words go, and 'sum.terms' and 'background.terms' both read "Background
    terms", though under 'per-element' the first sets the series seed's fit and the second the points' fits. No two
    rows a user can edit may read alike under any model; under 'fit-lines' the rows rung 0 never reads are greyed with
    their reason, so they are not counted."""
    import collections
    seen = collections.Counter()
    for o in P.OPTIONS:
        if model == 'fit-lines' and (o.path in C.RUNG0_UNREAD or o.path in C.RUNG0_UNREAD_BY_NATURE):
            continue
        acts = C.acts_words(o, model)
        seen[o.label + (' · ' + acts if acts else '')] += 1
    assert [label for label, n in seen.items() if n > 1] == []


@pytest.mark.parametrize('model', ['per-element', 'fit-lines'])
def test_the_labels_follow_the_model_row(qapp, recorder, model):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    assert P._leaf(t.preset(), 'fit.model') == 'two-models'
    assert _label(t, 'statistics.recommend')[0] == 'Method from the conditions · sum fit only'
    assert _label(t, 'line.tail.on')[0] == 'Tail · elements only'
    assert _label(t, 'line.tail.on')[1].startswith('Tail, elements only.')
    _set_model(t, model)
    assert t.model_words() == model
    lab, tip = _label(t, 'statistics.recommend')
    assert lab == 'Method from the conditions' and tip.startswith('Method from the conditions.')
    lab, tip = _label(t, 'line.tail.on')
    assert lab == 'Tail'
    assert tip.startswith(C.RUNG0_REASON if model == 'fit-lines' else 'Tail.')    # greyed under rung 0, below
    assert _label(t, 'code.legacy_dialog')[0] == 'Legacy Fit dialog · sum fit only'          # by nature
    assert _label(t, 'checks.elements')[0] == 'Per-element fits · elements only'
    assert _label(t, 'checks.partner_ev')[0] == 'Fit check partner, eV · check/output'
    seed, points = _label(t, 'sum.terms'), _label(t, 'background.terms')                     # #845: told apart
    if model == 'per-element':
        assert seed[0] == 'Background terms · series seed only' and seed[1].startswith('Background terms, series seed only.')
        assert points[0] == 'Background terms'
    else:
        assert seed[0] == points[0] == 'Background terms' and points[1].startswith(C.RUNG0_REASON)   # greyed there
    _set_model(t, 'two-models')                                                              # and back
    assert _label(t, 'sum.terms')[0] == 'Background terms · sum fit only'
    assert _label(t, 'line.tail.on')[0] == 'Tail · elements only'
    assert recorder.exceptions == []


def test_a_preset_of_another_model_shows_its_words(qapp, recorder):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    p = P.built_in('tail-scatter')
    p['fit']['model'] = 'per-element'
    t.set_preset(p)
    assert _label(t, 'background.scatter.on')[0] == 'Scatter held'
    t.set_preset(P.built_in('tail-scatter'))
    assert _label(t, 'background.scatter.on')[0] == 'Scatter held · elements only'
    assert recorder.exceptions == []


# ---- under 'fit-lines' the rows rung 0 does not read are greyed (#738's manual, fix round; fitcore.model.rung0_options)

# the rows rung 0's options leave alone that are not fit rows of the per-element fit: the model's own rows, the rows the
# window applies around the fits (the recommender, the pile-up, the escape's scale, the Data strip), the checks, and the
# rows acting on one fit by nature
NOT_ENGINE = ('fit.model', 'fit.main', 'statistics.recommend', 'corrections.pileup', 'corrections.tau_us',
              'corrections.sigma_tau_us', 'escape.scale', 'checks.partner_ev', 'checks.merge_fraction',
              'strip.elements', 'strip.normalise', 'strip.calibration', 'strip.monitor_rule') + C.BY_NATURE


def _rung0(p):
    from lss_core.fitcore import model, peaks
    po = P.to_options(p, peaks.FitOptions(x_range=(5.6, 7.2), centres=(6.4,)), beam_kev=[10.0] * 3)
    return repr(model.rung0_options(po, 3, beam_kev=10.0))


def test_the_rows_greyed_under_fit_lines_are_those_rung0_does_not_read():
    """Each row with another value to try: changed alone, does rung 0's options move? The greyed set is exactly the
    rows that leave them alone, less NOT_ENGINE."""
    import copy
    base = P.built_in('tail-scatter')
    base['fit']['model'] = 'fit-lines'
    want = _rung0(base)
    unread = set()
    for o in P.OPTIONS:
        v = P.example_other_value(o)
        if o.status or v is None:
            continue
        p = copy.deepcopy(base)
        P.set_path(p, o.path, v)
        if _rung0(p) == want:
            unread.add(o.path)
    assert unread - set(NOT_ENGINE) == set(C.RUNG0_UNREAD)
    assert not set(C.RUNG0_UNREAD) & set(C.BY_NATURE)
    assert set(C.RUNG0_UNREAD_BY_NATURE) <= unread       # rung 0 ignores the background's source too


@pytest.mark.parametrize('model', ['two-models', 'per-element', 'fit-lines'])
def test_rows_rung0_does_not_read_are_greyed_under_fit_lines_only(qapp, recorder, model):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    p = P.built_in('tail-scatter')
    p['fit']['model'] = model
    t.set_preset(p)
    for path in C.RUNG0_UNREAD:
        c = t.control(path)
        if model == 'fit-lines':
            assert c.greyed() == C.RUNG0_REASON and not c.isEnabled(), path
            assert c.toolTip().startswith(C.RUNG0_REASON), path
        else:
            assert c.greyed() != C.RUNG0_REASON, (path, model)
    for path in ('sum.shape', 'sum.terms', 'sum.width', 'statistics.weights', 'statistics.fallback', 'family.mode'):
        c = t.control(path)
        assert c.greyed() is None and c.isEnabled(), (path, model)    # rung 0 reads them: live
    if model == 'fit-lines':
        assert _label(t, 'sum.terms')[0] == 'Background terms'           # live, with no one-fit words
        assert _label(t, 'background.source')[0] == 'Background source · elements only'   # by nature: its words
        assert t.control('background.source').greyed() == C.RUNG0_REASON          # but rung 0 ignores it: greyed
    else:
        assert t.control('background.source').greyed() is None
    if model == 'two-models':
        assert t.control('line.tail.on').greyed() is None and t.control('line.tail.held').greyed() is None
    assert recorder.exceptions == []


def test_leaving_fit_lines_lights_the_rows_again(qapp, recorder):
    from views.fitsetup import FitSetupTab
    t = FitSetupTab()
    _set_model(t, 'fit-lines')
    assert t.control('background.scatter.on').greyed() == C.RUNG0_REASON
    _set_model(t, 'two-models')
    assert t.control('background.scatter.on').greyed() is None
    assert _label(t, 'background.scatter.on')[0] == 'Scatter held · elements only'
    assert recorder.exceptions == []
