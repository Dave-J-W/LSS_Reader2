"""#302 (the owner, 2026-11-30: "show the graph and draw the points as the fits come in"): Experiment.burn's
``progress`` callback. It is called with the frames' times first, then each frame's fit in order, then each
quantity's trends; a raise from it stops the burn test; without it the result is the same, bit for bit."""
import numpy as np
import pytest

import synth
from lss_core.experiment import Experiment


class Stop(Exception):
    pass


def _events(exp, scan, stop_at=None, **kw):
    seen = []

    def progress(stage, *args):
        if stage == 'start':                        # the result being filled: what it holds now
            args = args + (dict(args[0].values), np.array(args[0].t))
        seen.append((stage,) + args)
        if stop_at is not None and stage == stop_at[0] and len([e for e in seen if e[0] == stage]) == stop_at[1]:
            raise Stop()
    return seen, exp.burn(scan, progress=progress, **kw)


def test_a_gid_burn_reports_its_frames_then_its_trends(tmp_path):
    exp = Experiment(synth.make_gid_burn_dataset(tmp_path, seed=3))
    plain = exp.burn(1)
    seen, res = _events(exp, 1)
    stages = [e[0] for e in seen]
    n = len(res.t)
    assert stages[0] == 'start' and stages[1] == 'profiles'
    assert stages.count('fit') == n and stages[2:2 + n] == ['fit'] * n
    assert [e[1] for e in seen if e[0] == 'fit'] == list(range(n))            # frame by frame, in order
    sizes = [len(e[3]['intensity'][0]) for e in seen if e[0] == 'fit']
    assert sizes == list(range(1, n + 1))                                      # the values so far
    assert stages[2 + n:] == ['trend'] * len(res.trends) and [e[1] for e in seen[2 + n:]] == list(res.trends)
    assert np.array_equal(seen[0][3], res.t) and seen[0][2] == {}              # the times first, no values yet
    for q in plain.values:                                                     # the same result without it
        assert np.array_equal(plain.values[q][0], res.values[q][0], equal_nan=True)
        assert np.array_equal(plain.values[q][1], res.values[q][1], equal_nan=True)
        assert plain.trends[q].best == res.trends[q].best


def test_a_raise_stops_the_burn(tmp_path):
    exp = Experiment(synth.make_gid_burn_dataset(tmp_path, seed=3))
    with pytest.raises(Stop):
        _events(exp, 1, stop_at=('fit', 3))


def test_a_reflectivity_burn_reports_its_values(tmp_path):
    exp = Experiment(synth.make_burn_dataset(tmp_path))
    seen, res = _events(exp, 1)
    stages = [e[0] for e in seen]
    assert stages == ['start', 'values'] + ['trend'] * len(res.trends) and res.kind == 'reflectivity'
