"""#490: is the calibrated S4-detector distance's stated error honest under a narrow beam, and what could it miss?

The #483 study (docs/studies/gid_defaults_483, 10 sets per condition) read a distance pull SD of 1.49 with the
header 5 mm short under NX 11's beam, against 0.73-1.03 elsewhere. The candidates for a missing term were the
light's own noise, which is fitted on the same frames, the refit at the calibrated distance being done only once,
and the peak window, which is placed where the header puts the peak. On the study's synthetic sets (its seeds: two
Qz levels of 41 Poisson frames as NX 11 + 12, drawn at 271 mm, NX 11's beam `gp.NX_BEAM`, the header at 271, 266
or 276 mm), the low Qz level is calibrated six ways:

    reader                   gid.calibrate_level: the light fitted at the header, refitted once at the calibrated
                             distance when that lands more than gid.REFIT_LIGHT_MM from the header
    light at the header      the light fitted at the header only, no refit
    refitted to convergence  refitted until the distance moves less than 0.05 mm (at most 5 times)
    light at 271 mm          the light fitted at the true distance (still estimated from the frames)
    drawn light              the generator's own light at 271 mm (`gp.beam_light`): no estimate, no noise
    drawn light, rod centre  the same, with the peak window at the truth's rod centre

If the light's noise or the single refit were missing from the error, the drawn light or the converged refit
would scatter less than the stated error says the reader's does; if the window mattered, the rod centre would
change the pulls. Writes ``calibration_490.csv`` (one row per set and way) and ``calibration_490_summary.csv``
(per header and way: the mean error and its SE, the SD, the median stated error, the pull SD, the fraction within
1σ) to ``--out``.

    python tests/tools/gid_calibration_490.py [--out DIR] [--seeds N] [--jobs N]
"""
import argparse
import csv
import math
import os
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [p for p in (ROOT, os.path.join(ROOT, 'tests'), HERE) if p not in sys.path]
OUT_DEFAULT = os.path.join(ROOT, 'docs', 'studies', 'gid_defaults_483')

from gid_defaults_483 import HEADERS, LEVEL_SCALES, RODS, TRUE_DP  # noqa: E402

WAYS = ('reader', 'light at the header', 'refitted to convergence', 'light at 271 mm', 'drawn light',
        'drawn light, rod centre')
CONVERGED_MM = 0.05


def one_set(job):
    """The six calibrations of one set's low Qz level: (header, seed) -> rows."""
    header, seed = job
    from synthetic import gid_pinhole as gp
    from lss_core.experiment import Experiment
    from lss_core import gid as gm, pinhole as ph
    from lss_core.gid import GIDParams
    root = tempfile.mkdtemp(prefix='gid490_')
    try:
        spec, truth = gp.make_set(root, levels=2, points=41, seed=seed, level_scales=list(LEVEL_SCALES),
                                  header_dp=header, beam=gp.NX_BEAM)
        frames, _ = Experiment(spec).gid_frames(truth.scan_numbers())
        p = GIDParams.for_detector((487, 195))
        level = gm.pinhole_frames(gm.measured_frames(frames), p)[0]
        rows = (p.row_min, min(p.row_max, level[0].counts.shape[0] - 1))
        got = {'reader': (gm.calibrate_level(level, p), '')}
        first = ph.calibrate_distance(level, light=ph.level_light(level, *rows))
        got['light at the header'] = (first, '')
        pk, d, refits = first.peak_deg, first.distance_mm, 0
        while True:
            c = ph.calibrate_distance(level, peak_deg=pk, light=ph.level_light(gm._level_at(level, d), *rows))
            refits += 1
            moved, d = abs(c.distance_mm - d), c.distance_mm
            if moved < CONVERGED_MM or refits == 5:
                break
        got['refitted to convergence'] = (c, refits)
        at_true = ph.level_light(gm._level_at(level, TRUE_DP), *rows)
        got['light at 271 mm'] = (ph.calibrate_distance(level, peak_deg=pk, light=at_true), '')
        # the generator's light, on the scale of the light the frames give (LIGHT_MIN is a fraction of it)
        drawn = np.array([gp.beam_light(f, gp.NX_BEAM) for f in gm._level_at(level, TRUE_DP)])
        ok = np.isfinite(at_true) & (drawn > 0)
        drawn = drawn / np.mean(drawn[ok]) * np.nanmean(at_true[ok])
        got['drawn light'] = (ph.calibrate_distance(level, peak_deg=pk, light=drawn), '')
        rod = min(RODS, key=lambda r: abs(r - pk))
        got['drawn light, rod centre'] = (ph.calibrate_distance(level, peak_deg=rod, light=drawn), '')
        out = []
        for way in WAYS:
            c, n = got[way]
            out.append(dict(header_mm=header, seed=seed, way=way, distance_mm=float(c.distance_mm),
                            error_mm=float(c.error_mm), pull=(float(c.distance_mm) - TRUE_DP) / float(c.error_mm),
                            reliable=bool(c.reliable), chi2_dof=float(c.chi2_dof), frames=int(c.frames),
                            peak_deg=float(c.peak_deg), refits=n))
        return out
    finally:
        shutil.rmtree(root, ignore_errors=True)


def summary(rows):
    out = []
    for h in HEADERS:
        for way in WAYS:
            g = [r for r in rows if r['header_mm'] == h and r['way'] == way]
            if not g:
                continue
            err = np.array([r['distance_mm'] for r in g]) - TRUE_DP
            s = np.array([r['error_mm'] for r in g])
            pull = err / s
            out.append(dict(header_mm=h, way=way, sets=len(g), reliable=sum(bool(r['reliable']) for r in g),
                            mean_error_mm=float(err.mean()), mean_error_se_mm=float(err.std(ddof=1) / math.sqrt(len(g))),
                            sd_mm=float(err.std(ddof=1)), stated_error_median_mm=float(np.median(s)),
                            pull_sd=float(pull.std(ddof=1)), within_1sigma=float(np.mean(np.abs(pull) < 1))))
    return out


def write_csv(path, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT_DEFAULT)
    ap.add_argument('--seeds', type=int, default=30, help='sets per header (the #483 study\'s seeds)')
    ap.add_argument('--jobs', type=int, default=4, help='processes')
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    os.chdir(ROOT)
    os.environ.setdefault('LSS_READER_WORKERS', '1')
    todo = [(h, 100 * k + s + 1) for k, h in enumerate(HEADERS) for s in range(a.seeds)]   # as gid_defaults_483
    rows = []
    if a.jobs <= 1:
        for j in todo:
            rows += one_set(j)
    else:
        with ProcessPoolExecutor(a.jobs) as ex:
            for got in ex.map(one_set, todo):
                rows += got
    write_csv(os.path.join(a.out, 'calibration_490.csv'), rows)
    summ = summary(rows)
    write_csv(os.path.join(a.out, 'calibration_490_summary.csv'), summ)
    for r in summ:
        print('header %5.1f  %-24s  mean %+.3f +- %.3f mm, sd %.3f mm, stated %.3f mm, pull sd %.2f, within 1 sigma %.2f'
              % (r['header_mm'], r['way'], r['mean_error_mm'], r['mean_error_se_mm'], r['sd_mm'],
                 r['stated_error_median_mm'], r['pull_sd'], r['within_1sigma']))
    print('wrote', a.out)


if __name__ == '__main__':
    main()
