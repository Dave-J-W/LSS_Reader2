"""The monc levels (#531; the owner, 2026-12-09: "Leave them out", for "Monc drops only", then "pick ~3
thresholds ... and then allow user to drag a bar to exclude doubtful data points") on the owner's real energy
scans: private data, not in the repository (AGENTS.md rule 16). Skipped where they are absent.

The scans are listed in ``<private>/exafs/levels.json`` (``tests/private_data.py``), a list of {"spec": the SPEC
file, absolute or relative to that list's folder, "scan": its number, "line_kev": the line's energy, "left": {"1":
[...], "2": [...], "3": [...]}, the beam energies in eV of the points each level left out when the list was made};
nothing here names them. They hold the private study's kinds (s32, s33): real dips the levels 1 and 2 keep, a
scan's first points where the beam came on, and a monitor's slow drift over a scan's last points. On each scan,
``exafs.exafs`` (the box the line +- 0.275 keV, the defaults) must:

- leave out those points at each level and no others, and say so in its notes; ``recut`` must give what a fresh
  call gives;
- show what the drift test means and not only what it does: where it left a point out above the edge (below it
  the box holds no fluorescence, only background), the line over the elastic (the same detector, the same point, no monitor) stays within half the elastic-over-monitor's drift of
  its own side's line: the line follows the detector's elastic, not the monitor, so dividing by the monitor does
  not correct it (one real scan: the elastic over the monitor up 52 %, the line over the elastic -7 %, s33).

Since #601 the rule also judges Monc against Monp, the beam itself, glitches across a set, the detector's spikes and
empty spectra (``lss_core.monitordoubt``). The list's points are #559's tests' (step, drift, drop): those tests alone
must still leave out exactly them. The new tests may leave out more, each for a reason its own number bears out, the
levels nested; how many is reported (a warning in the run's log), for the owner and ``OUTPUT_DECISIONS``.
"""
import json
import os

import numpy as np
import pytest

import private_data

LIST = private_data.private('exafs', 'levels.json')


def _scans():
    if not os.path.isfile(LIST):
        return []
    with open(LIST, encoding='utf-8') as f:
        rows = json.load(f)
    return [dict(r, spec=r['spec'] if os.path.isabs(r['spec']) else os.path.join(os.path.dirname(LIST), r['spec']))
            for r in rows]


SCANS = _scans()


@pytest.mark.slow
@pytest.mark.private
@pytest.mark.skipif(not SCANS, reason='the private EXAFS scans for the monc levels are not listed here')
@pytest.mark.parametrize('k', range(len(SCANS)), ids=['monc%d' % k for k in range(len(SCANS))])
def test_the_monc_levels_on_a_real_scan(k):
    def k_index(_):
        return k
    from lss_core import exafs
    from lss_core.experiment import Experiment
    s = SCANS[k]
    if not os.path.isfile(s['spec']):
        pytest.skip("this scan's SPEC file is not here")
    line = float(s['line_kev'])
    box = (line - 0.275, line + 0.275)
    exp = Experiment(s['spec'])
    scan = int(s['scan'])
    from lss_core import monitordoubt as md
    only559 = md.Settings(tests=('step', 'drift', 'drop'))
    r0 = exafs.exafs(exp, [scan], box, monc_level=0, monitor_doubt=only559)
    every = r0.rows[:, 0]
    for level, want in sorted(s['left'].items()):
        r = r0.recut(int(level))
        fresh = exafs.exafs(exp, [scan], box, monc_level=int(level), monitor_doubt=only559)
        assert np.array_equal(r.rows, fresh.rows) and r.notes == fresh.notes, level
        kept = r.rows[:, 0]
        gone = np.array([e for e in every if not np.any(np.abs(kept - e) < 1e-3)])
        want = np.sort(np.array(want, float))
        assert len(gone) == len(want) and np.allclose(np.sort(gone), want, atol=0.5), (level, gone, want)
        note = [n for n in r.notes if 'left out where Monc and the detector disagreed' in n]
        assert bool(note) == bool(len(want)), (level, r.notes)
        if len(want):
            assert note[0].startswith('scan %d: %d point' % (scan, len(want))), r.notes
    # #601: every test, the defaults
    full = exafs.exafs(exp, [scan], box, monc_level=0)
    counts = {}
    d_all = full.doubt[scan]
    sets = {}
    for level in (1, 2, 3):
        out, why = d_all.out(level)
        sets[level] = set(np.flatnonzero(out))
        old = set(np.flatnonzero(d_all.out(level, settings=only559)[0]))
        assert old <= sets[level], level                 # the new tests add, never take away
        counts[level] = (len(old), len(sets[level]), sorted({str(w) for w in why[out]}))
        for k in np.flatnonzero(out):
            if why[k] == 'ratio':
                assert abs(d_all.d_ratio[k]) >= 0.03 - 1e-12
            elif why[k] == 'beam':
                assert abs(d_all.d_beam[k]) >= (0.10 if level == 2 else 0.02) - 1e-12
    assert sets[1] <= sets[2] <= sets[3]
    import warnings
    warnings.warn('monitordoubt #601 monc%d: points %d; (#559 alone, all tests, reasons) per level %s; Monp %s'
                  % (k_index(k), len(every), counts, 'yes' if np.isfinite(d_all.d_ratio).any() else 'no'))
    d = r0.doubt[scan]
    out, why = d.out(2)
    edge = exafs._scan_edge(exp, scan)
    drift = np.flatnonzero((why == 'drift') & (1000 * (d.energy_kev - edge) > exafs.DRIFT_EDGE_EV[1]))
    if len(drift):
        q = exafs.witness_drift(d.energy_kev, d.rows[:, 3] / d.witness, edge)
        follows = np.abs(q[drift]) <= 0.5 * np.abs(d.drift[drift])
        assert np.mean(follows) >= 0.8, (q[drift], d.drift[drift])
