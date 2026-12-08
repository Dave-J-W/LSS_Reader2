"""#457: the budget model's excess fraction X (lss_core.errors.ErrorModel.excess_fraction): (X · net)² added to a
reflectivity point's variance, a scatter of a fixed fraction of each point, independent from point to point
(C112's model (c)). The default since 2026-12-08 (the owner on #457), with the counting scale 1.08.

Invariant: the values never change; err(X)² − err(0)² = (X · net)² exactly; X = 0 is the budget model as before;
the legacy model refuses X (its numbers never change)."""
import numpy as np
import pytest

from lss_core import errors as errmod, reflectivity as refl
from lss_core.errors import ErrorModel, as_model, script_kw
from test_counting_scale import _frame, _row


def test_only_the_fraction_of_the_net_is_added():
    img = _frame()
    zero, d = _row(as_model('budget'), img)
    x = 0.001
    with_x, d2 = _row(as_model({'mode': 'budget', 'excess_fraction': x}), img)
    assert with_x[1] == zero[1] and with_x[0] == zero[0]               # the value never changes
    net, _ = d2.netROI()
    assert with_x[2] ** 2 - zero[2] ** 2 == pytest.approx((x * net) ** 2, rel=1e-9)
    # the breakdown's excess part carries it, and the parts still add to the error
    parts = refl.error_parts(d2, 1.0e5)
    assert parts[2] ** 2 == pytest.approx((x * net) ** 2, rel=1e-9)
    assert np.sqrt(np.sum(np.square(parts))) == pytest.approx(d2.netROI()[1], rel=1e-12)


def test_the_default_is_the_scale_and_the_fraction_together():
    img = _frame()
    plain, d = _row(as_model('budget'), img)
    dflt, d2 = _row(None or errmod.DEFAULT, img)
    cS, cL, cR = d.countingParts()
    counting = cS ** 2 + (cL ** 2 + cR ** 2) / 4
    net, _ = d2.netROI()
    s, x = errmod.DEFAULT_COUNTING_SCALE, errmod.DEFAULT_EXCESS_FRACTION
    assert dflt[2] ** 2 - plain[2] ** 2 == pytest.approx((s * s - 1) * counting + (x * net) ** 2, rel=1e-9)


def test_the_model_round_trips_and_legacy_refuses():
    m = as_model({'mode': 'budget', 'counting_scale': 1.08, 'excess_fraction': 0.001})
    assert m.excess_fraction == 0.001 and '+ 0.1 % of the net per point' in m.describe()
    kw = script_kw(m)
    assert "'counting_scale': 1.08" in kw and "'excess_fraction': 0.001" in kw
    assert as_model(eval(kw[len('errors='):])) == m
    assert as_model(eval(script_kw(errmod.DEFAULT)[len('errors='):])) == errmod.DEFAULT
    assert 'excess_fraction' not in script_kw(as_model('budget'))
    with pytest.raises(ValueError):
        ErrorModel('legacy', excess_fraction=0.001)
    for bad in (-0.001, 1.0):
        with pytest.raises(ValueError):
            as_model({'mode': 'budget', 'excess_fraction': bad})


def test_legacy_numbers_do_not_move():
    img = _frame()
    a, _ = _row(as_model('legacy'), img)
    b, _ = _row(errmod.LEGACY, img)
    assert np.array_equal(a, b)
