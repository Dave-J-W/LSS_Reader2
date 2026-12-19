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
            else:
                assert other is None, (o.path, model)
    assert set(C.BY_NATURE) <= {o.path for o in P.OPTIONS if o.acts_on in ('sum', 'elements')}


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
    assert lab == 'Tail' and tip.startswith('Tail.')
    assert _label(t, 'code.legacy_dialog')[0] == 'Legacy Fit dialog · sum fit only'          # by nature
    assert _label(t, 'checks.elements')[0] == 'Per-element fits · elements only'
    assert _label(t, 'checks.partner_ev')[0] == 'Fit check partner, eV · check/output'
    _set_model(t, 'two-models')                                                              # and back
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
