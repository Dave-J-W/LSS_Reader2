"""#669: with repeats merged, every kind of left-out point (the stored mask, saturated points, the monitor rule's,
#601) maps a repeat's point to the same position of the scan it went into, whatever an earlier pass left out.

Before the fix ``Experiment._apply_mask`` mapped each pass through the point lists as the pass before had left them:
with mask (2, 0) and a rule point (3, 2) on scan 3, merged into scan 2, the core left out scan 2's points 0 and 3,
where the window's Ref Patch leaves out 0 and 2 (#621's review M1). Public synthetic data only."""
import numpy as np

import synth
from lss_core.experiment import Experiment


def test_a_second_pass_maps_through_the_lists_before_the_first():
    per_scan = {2: np.arange(16.0).reshape(4, 4)}           # scan 3 already merged into scan 2
    pts = {2: [0, 1, 2, 3], 3: [0, 1, 2, 3]}
    alias = {3: 2}
    ref = {k: list(v) for k, v in pts.items()}
    assert Experiment._apply_mask(per_scan, pts, alias, [(2, 0)], ref) == [(2, 0)]
    assert Experiment._apply_mask(per_scan, pts, alias, [(3, 2)], ref) == [(2, 2)]
    assert pts[2] == [1, 3]
    assert per_scan[2][:, 0].tolist() == [4.0, 12.0]


def test_without_the_lists_a_single_pass_is_unchanged():
    per_scan = {2: np.arange(16.0).reshape(4, 4)}
    pts = {2: [0, 1, 2, 3], 3: [0, 1, 2, 3]}
    assert Experiment._apply_mask(per_scan, pts, {3: 2}, [(2, 0), (3, 2)]) == [(2, 0), (2, 2)]
    assert pts[2] == [1, 3]


class _Rule:
    """A stand-in for the monitor rule's report that leaves out the points given."""
    def __init__(self, points):
        self.points = list(points)

    def left_out(self, level=None):
        return list(self.points)

    def notes(self, level=None):
        return []


def test_reflectivity_leaves_out_the_masked_and_the_rule_point_of_a_merged_repeat(tmp_path, monkeypatch):
    spec = synth.make_identical_scans_dataset(tmp_path / 'same')
    monkeypatch.setattr(Experiment, '_reflectivity_doubt',
                        lambda self, per_scan, pts, settings, qc: _Rule([(3, 2)]))
    exp = Experiment(spec)
    plain = exp.reflectivity([1, 2, 3], output='points', merge=[[2, 3]])
    r = exp.reflectivity([1, 2, 3], output='points', merge=[[2, 3]], mask=[(2, 0)], monitor_doubt={})
    assert 3 not in r.points
    assert 0 in plain.points[2] and 2 in plain.points[2]
    assert sorted(set(plain.points[2]) - set(r.points[2])) == [0, 2]
