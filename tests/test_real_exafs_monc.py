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
    edge0 = exafs._scan_edge(exp, scan) or 0.0
    counts = {}
    d_all = full.doubt[scan]
    sets = {}
    for level in (1, 2, 3):
        out, why = d_all.out(level)
        sets[level] = set(np.flatnonzero(out))
        old = set(np.flatnonzero(d_all.out(level, settings=only559)[0]))
        assert old <= sets[level], level                 # the new tests add, never take away
        counts[level] = (len(old), len(sets[level]), sorted({str(w) for w in why[out]}))
        for j in np.flatnonzero(out):
            if why[j] == 'ratio':
                assert abs(d_all.d_ratio[j]) >= 0.03 - 1e-12
            elif why[j] == 'beam':
                assert abs(d_all.d_beam[j]) >= (0.10 if level == 2 else 0.02) - 1e-12
    assert sets[1] <= sets[2] <= sets[3]
    out2, why2 = d_all.out(2)
    old2 = set(np.flatnonzero(d_all.out(2, settings=only559)[0]))
    new = ['%+.0f eV %s r%+.3f rd%+.3f w%+.3f wd%+.3f s%.3f' % (
        1000 * (d_all.x[j] - edge0), why2[j], d_all.d_ratio[j], d_all.d_ratio_drift[j],
        d_all.step[j] * d_all.sigma, d_all.drift[j], d_all.sigma) for j in np.flatnonzero(out2) if j not in old2]
    import warnings
    warnings.warn('monitordoubt #601 monc%d: points %d; (#559 alone, all tests, reasons) per level %s; Monp %s; '
                  'new at level 2: %s' % (k, len(every), counts, 'yes' if np.isfinite(d_all.d_ratio).any() else 'no',
                                          '; '.join(new)))
    d = r0.doubt[scan]
    out, why = d.out(2)
    edge = exafs._scan_edge(exp, scan)
    drift = np.flatnonzero((why == 'drift') & (1000 * (d.energy_kev - edge) > exafs.DRIFT_EDGE_EV[1]))
    if len(drift):
        q = exafs.witness_drift(d.energy_kev, d.rows[:, 3] / d.witness, edge)
        follows = np.abs(q[drift]) <= 0.5 * np.abs(d.drift[drift])
        assert np.mean(follows) >= 0.8, (q[drift], d.drift[drift])


def _every_energy_scan():
    """(SPEC file, scan) of every energy scan with MCA spectra under the private sets (found at run time)."""
    import glob
    out = []
    for top in (private_data.bu(), private_data.private()):
        if not os.path.isdir(top):
            continue
        for root, dirs, files in os.walk(top):
            dirs[:] = [d for d in dirs if d.lower() not in {'pilatus', 'pilatus1m', 'vortex', 'images', 'mca',
                                                             'do_files', 'extracted_data', 'logfiles'}]
            for name in files:
                path = os.path.join(root, name)
                try:
                    if os.path.getsize(path) > 200 * 1024 * 1024:
                        continue
                    with open(path, 'r', errors='ignore') as fh:
                        head = fh.read(400)
                except OSError:
                    continue
                if '#F ' not in head and '#E ' not in head:
                    continue
                mca = glob.glob(os.path.join(root, 'vortex', name + '_*_mca'))
                if mca:
                    out.append(path)
    return sorted(set(out))


@pytest.mark.slow
@pytest.mark.private
def test_the_monitor_rule_over_every_real_energy_scan():
    """#601 over every energy scan with spectra on the private sets (the 180 of #559's study where they are): the new
    tests only add to #559's at each level, and how many points each level leaves out, by reason, inside the edge
    region and outside it, is reported (a warning in the run's log) for ``OUTPUT_DECISIONS``."""
    from collections import Counter
    from lss_core import exafs, monitordoubt as md
    from lss_core.experiment import Experiment
    only559 = md.Settings(tests=('step', 'drift', 'drop'))
    files = _every_energy_scan()
    if not files:
        pytest.skip('no energy scans with spectra here')
    n_scans = n_points = 0
    tally = Counter()
    for path in files:
        exp = Experiment(path)
        for n, sc in sorted(exp.scans.items()):
            if not sc.command.startswith('escan'):
                continue
            try:
                box = exafs.default_box(exp, [n])
                r = exafs.exafs(exp, [n], box, monc_level=0)
            except (ValueError, OSError, KeyError, IndexError):
                continue
            d = r.doubt.get(n)
            if d is None or not len(d.x):
                continue
            n_scans += 1
            n_points += len(d.x)
            edge = exafs._scan_edge(exp, n)
            for level in (1, 2, 3):
                out, why = d.out(level)
                old = set(np.flatnonzero(d.out(level, settings=only559)[0]))
                assert old <= set(np.flatnonzero(out)), (level, n)
                tally['L%d #559' % level] += len(old)
                tally['L%d all' % level] += int(out.sum())
                for j in np.flatnonzero(out):
                    where = 'edge' if d.real[j] else 'side'
                    tally['L%d %s %s' % (level, why[j], where)] += 1
            if np.isfinite(d.d_ratio).any():
                tally['scans with Monp'] += 1
    import warnings
    warnings.warn('monitordoubt #601 over every energy scan: %d scans, %d points; %s'
                  % (n_scans, n_points, dict(sorted(tally.items()))))
    assert n_scans
