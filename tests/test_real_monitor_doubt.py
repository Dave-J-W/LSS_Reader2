"""The monitor rule for every technique (#601, ``lss_core.monitordoubt``) on the owner's real data: private data, not in
the repository (AGENTS.md rule 16). Skipped where they are absent. The SPEC files are found at run time under
``private_data.bu()`` and ``private_data.private()``; nothing here names them, their scans or their numbers.

Each technique's scans are judged as the reductions judge them, and the rule must, at the default level and on every
file:

- give every point it leaves out a reason its own number bears out ('ratio': Monc/Monp 3 % and 4 sigma off its
  neighbours' line; 'beam': Monp 10 % off; 'off': Monc below 2000 counts/s), and leave out at level 1 no more than
  at level 2 and at level 2 no more than at level 3;
- leave out at level 2 every point where the beam itself fell by half or more mid-count (a dump: Monc's amplifier
  and the detector's gate part there; one real point read Monc/Monp 10 % high);
- leave out few of the points with the beam on, at the default level (1 since 2026-12-15, the owner's): at most 1 %
  of the rod, reflectivity and XFNTR scans' and 0.5 % of the GID scans' (level 2 measured 0.04 to 0.3 % and 0.02 %
  on the files at hand on 2026-12-12, but 1.2 to 3.8 % on 43 other private files: the first point of many rod
  scans, where the overlaps showed Monc right, ``docs/notes/2026-12-15-monitor-rule-level-1.md``);
- and, run through the reductions with the preference's settings (``monitor_doubt={}``), leave out of the result
  exactly the points its report names, and none through the legacy patch.

The EXAFS scans have their own test, ``test_real_exafs_monc.py``.
"""
import os

import numpy as np
import pytest

import private_data

pytestmark = [pytest.mark.private, pytest.mark.slow]

PRUNE = {'pilatus', 'pilatus1m', 'vortex', 'do_files', 'images', 'mca', '__pycache__', 'extracted_data', 'logfiles'}
MAX_BYTES = 200 * 1024 * 1024


def spec_files():
    """The sorted SPEC files under the private sets (first non-empty line starts with ``#F``)."""
    found = []
    for top in (private_data.bu(), private_data.private()):
        if not os.path.isdir(top):
            continue
        for root, dirs, files in os.walk(top):
            dirs[:] = [d for d in dirs if d.lower() not in PRUNE and not d.startswith('.')]
            for name in files:
                path = os.path.join(root, name)
                try:
                    if os.path.getsize(path) > MAX_BYTES:
                        continue
                    with open(path, 'r', errors='ignore') as fh:
                        for line in fh:
                            if line.strip():
                                if line.startswith('#F'):
                                    found.append(path)
                                break
                except OSError:
                    continue
    return sorted(set(found))


FILES = spec_files()


def _kind(scan):
    from lss_core import monitordoubt as md
    w = (scan.command or '').split()
    if not w or md.beam_path_motor(scan.command):
        return None
    if w[0] == 'hklscan' and md.scan_axis(scan)[0] == 'L':
        return 'rod'                # reflectivity, XFNTR, GID rods: the angle of incidence scanned
    if w[0] == 'ascan' and md.scan_motors(scan.command)[:1] == ('dth',):
        return 'gid'
    return None


def _check(d, settings):
    """The rule's reasons borne out by their numbers, and the levels nested."""
    sets = {}
    for level in (1, 2, 3):
        out, why = d.out(level)
        sets[level] = set(np.flatnonzero(out))
        if level == 2:
            for k in np.flatnonzero(out):
                r = why[k]
                if r == 'ratio':
                    assert abs(d.d_ratio[k]) >= max(settings.ratio_step, settings.ratio_sigma * d.ratio_sigma) - 1e-12
                elif r == 'beam':
                    assert abs(d.d_beam[k]) >= settings.beam - 1e-12
                elif r == 'off':
                    assert d.off[k]
    assert sets[1] <= sets[2] <= sets[3]
    dumps = np.flatnonzero(np.isfinite(d.d_beam) & (np.abs(np.where(np.isfinite(d.d_beam), d.d_beam, 0)) >= np.log(2)))
    assert set(dumps) <= sets[2], dumps
    return len(sets[settings.level] - set(np.flatnonzero(d.off))), int(np.sum(~d.off))     # at the default level


@pytest.mark.skipif(not FILES, reason='the private SPEC files are not here')
@pytest.mark.parametrize('k', range(len(FILES)), ids=['file%d' % k for k in range(len(FILES))])
def test_the_rule_on_every_scan_of_a_real_file(k):
    from lss_core import monitordoubt as md
    from lss_core.experiment import Experiment
    exp = Experiment(FILES[k])
    s = md.as_settings({})
    gone, judged = {'rod': 0, 'gid': 0}, {'rod': 0, 'gid': 0}
    singles = []
    for n, sc in exp.scans.items():
        if len(sc.columns.get('Monc', ())) < 3:
            if sc.command.startswith('getandsave_mca'):
                singles.append(sc)
            continue
        kind = _kind(sc)
        if kind is None or 'Monp' not in sc.columns:
            continue
        d = md.scan_doubt(sc, settings=s)
        if d is None:
            continue
        g, j = _check(d, s)
        gone[kind] += g
        judged[kind] += j
    if len(singles) >= 3:
        d = md.series_doubt(singles, settings=s)
        if d is not None:
            _check(d, s)
    for kind, cap in (('rod', 0.01), ('gid', 0.005)):
        if judged[kind] >= 200:
            assert gone[kind] <= cap * judged[kind], (kind, gone[kind], judged[kind])
    if not any(judged.values()):
        pytest.skip('no rod or GID scan with Monp in this file')


def _with_frames(exp, kind, limit):
    """Up to ``limit`` scans of ``kind`` with Monp whose frames are all here."""
    out = []
    for n, sc in sorted(exp.scans.items()):
        if _kind(sc) != kind or 'Monp' not in sc.columns:
            continue
        try:
            files = exp.frame_files(n)
        except (OSError, KeyError, ValueError):
            continue
        if files and len(files) == len(sc.columns.get('Monc', ())):
            out.append(n)
        if len(out) >= limit:
            break
    return out


def _reducible(exp, scans):
    """The reflectivity of ``scans`` reduces and holds a positive point (#674: frames with no reflection end in an
    error)."""
    try:
        r = exp.reflectivity(scans, step_error='sandwich', output='points')
    except ValueError:
        return False
    return any(np.any(np.asarray(v)[:, 1] > 0) for v in r.per_scan.values())


@pytest.mark.skipif(not FILES, reason='the private SPEC files are not here')
def test_the_reductions_leave_out_what_the_report_names():
    """Reflectivity (the joint patch, not the legacy one), XFNTR (fluorescence) and GID, each through
    ``monitor_doubt={}``: the points left out are those the rule's report names, and the notes say so."""
    from lss_core.experiment import Experiment
    done = set()
    for path in FILES:
        exp = Experiment(path)
        if 'refl' not in done:
            scans = _with_frames(exp, 'rod', 4)
            # one series: consecutive scans only, which the reduction can reduce (a real series whose frames hold no
            # reflection ends in an error, #674, the clear refusal it should give)
            cut = next((i + 1 for i in range(len(scans) - 1) if scans[i + 1] != scans[i] + 1), len(scans))
            scans = scans[:cut]
            if len(scans) >= 2 and _reducible(exp, scans):
                r0 = exp.reflectivity(scans, step_error='sandwich', output='points')
                r = exp.reflectivity(scans, step_error='sandwich', output='points', monitor_doubt={})
                gone = set(r.doubt.left_out())
                have0 = {(s_, p_) for s_ in r0.per_scan for p_ in r0.points[s_]} if isinstance(r0.points, dict) \
                    else None
                if have0 is not None:
                    have = {(s_, p_) for s_ in r.per_scan for p_ in r.points[s_]}
                    assert have == have0 - gone, (sorted(have0 - have), sorted(gone))
                assert bool(gone & (have0 or gone)) == any('disagreed' in str(n) for n in r.notes)
                rl = exp.reflectivity(scans, step_error='sandwich', method='legacy', monitor_doubt={})
                assert rl.doubt is None
                done.add('refl')
        if 'xfntr' not in done:
            mca = [n for n, sc in sorted(exp.scans.items()) if _kind(sc) == 'rod' and 'Monp' in sc.columns
                   and os.path.isfile(os.path.join(exp.mca_folder, '%s_%d_mca' % (os.path.basename(exp.specfile), n)))]
            judged = 0
            for n in mca:
                if judged >= 6:
                    break
                try:
                    a = exp.fluorescence([n])
                except ValueError:          # a scan the reduction refuses (an absorber of unknown factor)
                    continue
                b = exp.fluorescence([n], monitor_doubt={})
                gone = b.doubt.left_out()
                assert len(b.rows) == len(a.rows) - len(gone)
                assert bool(gone) == bool(b.doubt_notes)
                judged += 1
            if judged:
                done.add('xfntr')
        if 'gid' not in done:
            scans = _with_frames(exp, 'gid', 1)
            if scans:
                g = exp.gid(scans, monitor_doubt={})
                assert g.doubt is not None and bool(g.doubt.left_out()) == bool(g.doubt_notes)
                done.add('gid')
    if not done:
        pytest.skip('no reflectivity, XFNTR or GID scans with their frames or spectra here')
