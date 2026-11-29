"""#219: comparing the burn trend models side by side (the owner, 2026-11-29: "Make it easy to compare fit models
rather than stressing about which to trust"): lss_core.trends.model_rows / agreement and the burn dialog's Compare
models tab."""
import math
import os
import warnings

import numpy as np
import pytest

import sweep
import synth
from lss_core import trends

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_model_rows_and_agreement_on_nx():
    from lss_core.experiment import Experiment
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        exp = Experiment(NX)
        r15, r14 = exp.burn(15), exp.burn(14)
    rows = trends.model_rows(r15.trends['fwhm'])
    assert [r.model for r in rows] == list(trends.MODELS)
    assert sum(r.support for r in rows if r.ok) == pytest.approx(1.0)
    const = rows[0]
    assert math.isinf(const.change.confident)                      # a constant never changes
    dbl = rows[3]
    assert dbl.at_bound                                            # the noise-sized fast component (#219)
    lo, hi, models = trends.agreement(rows)
    assert set(models) == {'linear', 'exponential'} and hi / lo < 1.2   # the plausible ones agree
    assert 'within ×1.1' in trends.agreement_text(rows)
    # NX 14's intensity: a constant is plausible, so the plausible models run from a few seconds to never
    text = trends.agreement_text(trends.model_rows(r14.trends['intensity']))
    assert 'to beyond the horizon' in text
    # each row's change time is the one choose() gives for that model
    c = r15.trends['intensity']
    for r in trends.model_rows(c):
        if r.ok and r.model != 'constant':
            assert c.choose(r.model).confident == pytest.approx(r.change.confident)
    c.choose(None)


@pytest.fixture
def gidburn(window, qapp, tmp_path):
    spec = synth.make_gid_burn_dataset(tmp_path / 'gb', seed=3)
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(window, qapp, [0])
    sweep._select_images(window, qapp)
    return window


@pytest.mark.gui
def test_compare_tab_shows_every_model_and_a_choice_is_optional(gidburn, qapp, recorder):
    w = gidburn
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        w.ui.pilBurnPushButton.click()
        qapp.processEvents()
    d = w.uipdburn
    tabs = d.burnTabWidget
    k = [tabs.tabText(i) for i in range(tabs.count())].index('Compare models')
    page = d.burnComparePage
    res = w.burnResult
    qs = page.quantities(res)
    assert page.table.rowCount() == sum(len(res.trends[q].fits) for q in qs)
    assert 'plausible model' in page.summaryLabel.text() and 'the limit uses' in page.summaryLabel.text()
    axes = page.plotWidget.canvas.figure.axes
    assert len(axes) == 2 * len(qs)                                 # data + residuals per quantity
    legend = [t.get_text() for t in axes[0].get_legend().get_texts()]
    assert any(t.startswith('exponential') and '%' in t for t in legend)
    assert axes[0].get_legend().get_title().get_text() == 'model: share of evidence'
    assert 'share of the evidence' in page.summaryLabel.text() and '%%' not in page.summaryLabel.text()
    resid = [t.get_text() for t in page.plotWidget.canvas.figure.legends[0].get_texts()]   # the residuals' legend
    assert 'exponential' in resid and any(t.startswith('±1 σ') for t in resid)
    # nothing chosen: the best supported is used, in bold
    q = 'intensity'
    c = res.trends[q]
    assert c.chosen == '' and res.choices() == {}
    import burncompare
    QR, MR = burncompare.QUANTITY_ROLE, burncompare.MODEL_ROLE
    row_of = {(page.table.item(i, 0).data(QR), page.table.item(i, 0).data(MR)): i for i in range(page.table.rowCount())}
    assert page.table.item(row_of[(q, c.best)], 1).font().bold()
    other = next(m for m in ('linear', 'exponential', 'constant') if m != c.best and c.fits[m].ok)
    page.table.cellDoubleClicked.emit(row_of[(q, other)], 1)        # use another model
    qapp.processEvents()
    res = w.burnResult
    assert res.trends[q].chosen == other and res.choices() == {q: other}
    page = w.uipdburn.burnComparePage
    row_of = {(page.table.item(i, 0).data(QR), page.table.item(i, 0).data(MR)): i for i in range(page.table.rowCount())}
    assert page.table.item(row_of[(q, other)], 1).font().bold() and 'your choice' in page.table.item(row_of[(q, other)], 7).text()
    assert "choose={'intensity': %r}" % other in w.burnScript                # the recipe remakes it
    page.table.cellDoubleClicked.emit(row_of[(q, other)], 1)        # again: back to the best supported
    qapp.processEvents()
    assert w.burnResult.trends[q].chosen == '' and w.burnResult.choices() == {}
    assert recorder.exceptions == []
