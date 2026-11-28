"""The owner, 2026-11-28 (#143): "Report both, with the best one as default"
for GID burns, that is 'separated' as the default reading (falling back to
'stretched' where no shoulder is kept, #191) with 'stretched' reported beside
it. An old recipe without an estimator remakes with 'stretched', its default
then."""
import pytest

from lss_core import burn, live
from lss_core.experiment import Experiment

SPEC = 'sample_data/NX_school/2026sep/20260923'


@pytest.fixture(scope='module')
def nx15():
    return Experiment(SPEC).burn(15)


def test_the_default_reading_is_separated_with_stretched_beside_it(nx15):
    assert burn.DEFAULT_ESTIMATOR == 'separated' and burn.ESTIMATORS[0] == 'separated'
    assert nx15.reading() == 'separated'
    c = nx15.companion
    assert c['estimator'] == 'stretched' and c['reference']['estimator'] == 'stretched'
    head, other = burn.verdicts(nx15.trends), burn.verdicts(c['trends'])
    # NX 15, P44's case: the peak fades under the shoulder separated, 'stable' with it stretched (section 5)
    assert head['intensity'] == 'changing' and other['intensity'] == 'stable'
    text = nx15.summary()
    assert 'beside it, shoulder stretched with the peak:' in text and '(differs on Intensity)' in text
    assert 'beside it, stretched:' in burn.summary_text(nx15)


def test_the_stretched_reading_gets_separated_beside_it_and_companion_can_be_off():
    exp = Experiment(SPEC)
    r = exp.burn(15, estimator='stretched')
    assert r.reading() == 'stretched' and r.companion['estimator'] == 'separated'
    assert exp.burn(15, companion=False).companion is None
    assert exp.burn(15, estimator='moments').companion is None


def test_an_old_recipe_without_an_estimator_remakes_with_stretched(nx15):
    exp = Experiment(SPEC)
    call, res, used, pts = live.remake("burn = exp.burn(15)\nprint(burn.summary())", [15], exp)
    assert res.reading() == 'stretched'
    call, res2, used, pts = live.remake("burn = exp.burn(15, estimator='separated')\nprint(burn.summary())", [15], exp)
    assert res2.reading() == 'separated'


@pytest.mark.gui
def test_the_window_defaults_to_separated_and_moves_an_old_saved_default(window, qapp, recorder):
    window.prefs['burn'] = {'estimator': 'stretched', 'time': 'clock'}     # saved with other options before
    window.prefs.pop('burn_estimator_2026_11_28', None)
    assert window.burnOptions()['estimator'] == 'separated'
    window.prefs['burn_estimator_2026_11_28'] = True                      # once the user has chosen, it sticks
    assert window.burnOptions()['estimator'] == 'stretched'
    window.prefs['burn'] = {}
    assert window.burnOptions()['estimator'] == 'separated'
    assert recorder.exceptions == []


def test_the_limit_comes_from_the_stretched_reading(nx15):
    """The owner, 2026-11-28: separated's noisier widths let a double
    exponential chase one frame (NX 15: 56 s -> 0.8 s); until #219 the limit
    and the timeline's dose scale come from the stretched reading beside it."""
    stretched = Experiment(SPEC).burn(15, estimator='stretched', companion=False)
    assert nx15.limit_from() == 'stretched' and nx15.limit_trends() is nx15.companion['trends']
    assert nx15.safe_time() == pytest.approx(stretched.safe_time())
    assert nx15.safe_time()[0] > 30                              # 56 s, not the 0.8 s of the separated widths
    assert 'from the shoulder stretched with the peak reading' in nx15.summary()
    assert stretched.limit_from() == 'stretched' and stretched.limit_trends() is stretched.trends


def test_the_saved_data_vector_fits_the_workbook(nx15):
    """Separated adds the shoulder's amplitude; the workbook holds 8 columns per
    data vector, so the saved vector keeps time and the three measured
    quantities (the shoulder's trend is in the trends table)."""
    from lss_core import workbook
    cols, arr = nx15.data()
    assert cols == ['time_s', 'intensity', 'intensity_err', 'centre', 'centre_err', 'fwhm', 'fwhm_err']
    assert arr.shape[1] <= workbook.MAX_VALUES and 'shoulder' in nx15.values
    assert nx15.data(quantities=None)[1].shape[1] == 9
