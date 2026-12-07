"""#498 and #501: does a fitted rod centre lie within 2σ of the true one, before and after, on the same sets?

On the #483 study's synthetic sets (its seeds: two Qz levels of 41 Poisson frames as NX 11 + 12, drawn at 271 mm,
uniform light or NX 11's beam `gp.NX_BEAM`, the header at 271, 266 or 276 mm), each set is patched with the defaults
at the calibrated distance and at the exact 271 mm, and both rods (15.45° and 16.85° 2θ) are fitted
(`gid_method_survey.peak_of_map`, a Gaussian on a line over the β-summed profile) on two maps of the same patch:

    before   each cell's ΣN/ΣW at its bin's centre, the map before #501 (the join's ``sum_counts`` and
             ``sum_weights``: the same patch, its values not moved)
    after    the map as the reader gives it since #501, each cell's value on its bin's centre

and scored against the rods' true centres with the fit's σ, and (after, at the calibrated distance) with the
distance's error added in quadrature (`gid.centre_distance_error`, #498). Writes ``centres_498.csv`` (one row per
set, distance and rod) and ``centres_498_summary.csv`` (per light, rod and case: the fraction within 2σ, the pull
SD, the mean error and its SE, the median σ and distance term) to ``--out``.

On the public NX 11 + 12 at the defaults it writes ``nx_centres_501.csv``: how far the cells sit off their bins'
centres, how far their values moved (in σ and relative), the variance the move takes from the neighbours (left out
of σ, `error_budget.GID_NOT_IN_SIGMA`), and the calibrated level's peak against its single frames before and after.

    python tests/tools/gid_centres_498.py [--out DIR] [--seeds N] [--jobs N] [--nx-only]
"""
import argparse
import csv
import math
import os
import shutil
import sys
import tempfile
import types
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [p for p in (ROOT, os.path.join(ROOT, 'tests'), HERE) if p not in sys.path]
OUT_DEFAULT = os.path.join(ROOT, 'docs', 'studies', 'gid_defaults_483')

from gid_defaults_483 import HEADERS, LEVEL_SCALES, LIGHTS, RODS, TRUE_DP, _app  # noqa: E402

CASES = (('exact', 'before'), ('exact', 'after'), ('calibrated', 'before'), ('calibrated', 'after'),
         ('calibrated', 'after, with the distance'))


def one_set(job):
    """Both rods on one set, at the calibrated and the exact distance, before and after: (light, header, seed) ->
    rows."""
    light, header, seed = job
    _app()
    import dataclasses
    import gid_method_survey as survey
    from synthetic import gid_pinhole as gp
    from lss_core import gid as gm
    from lss_core.experiment import Experiment
    root = tempfile.mkdtemp(prefix='gid498_')
    try:
        spec, truth = gp.make_set(root, levels=2, points=41, seed=seed, level_scales=list(LEVEL_SCALES),
                                  header_dp=header, beam=None if light == 'uniform' else gp.NX_BEAM)
        e = Experiment(spec)
        base = gm.GIDParams.for_detector((487, 195))
        r = e.gid(truth.scan_numbers(), params=base)
        d = r.info['join']['distance']
        rows = []
        for dist, res in (('calibrated', r),
                          ('exact', e.gid(truth.scan_numbers(), params=dataclasses.replace(base, pinhole_distance_mm=TRUE_DP)))):
            ji = res.info['join']
            m = float(np.mean([lv['mean_monitor'] for lv in res.info['levels']]))
            with np.errstate(invalid='ignore', divide='ignore'):
                old = (np.asarray(ji['sum_counts'], float) / np.asarray(ji['sum_weights'], float)).T * m
            for c in RODS:
                row = dict(light=light, header_mm=header, seed=seed, distance=dist, rod_deg=c,
                           distance_mm=float(ji['distance']['distance_mm']),
                           distance_err_mm=float(d['error_mm']) if dist == 'calibrated' else '')
                for tag, data in (('before', old), ('after', res.data)):
                    p = survey.peak_of_map(types.SimpleNamespace(x=res.x, y=res.y, data=data, err=res.err), c)
                    row['%s_centre_deg' % tag] = p[0] if p else ''
                    row['%s_sigma_deg' % tag] = p[1] if p else ''
                p = row['after_centre_deg']
                sd = gm.centre_distance_error(ji, p) if dist == 'calibrated' and p != '' else None
                row['distance_sigma_deg'] = '' if sd is None else sd
                rows.append(row)
        return rows
    finally:
        shutil.rmtree(root, ignore_errors=True)


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return float('nan')


def summary(rows):
    out = []
    for lt in LIGHTS:
        for c in RODS:
            for dist, case in CASES:
                g = [r for r in rows if r['light'] == lt and r['rod_deg'] == c and r['distance'] == dist]
                tag = 'before' if case == 'before' else 'after'
                x = np.array([_num(r['%s_centre_deg' % tag]) for r in g])
                s = np.array([_num(r['%s_sigma_deg' % tag]) for r in g])
                sd = np.array([_num(r['distance_sigma_deg']) for r in g])
                if case.endswith('distance'):
                    s = np.hypot(s, sd)
                ok = np.isfinite(x) & np.isfinite(s) & (s > 0)
                e, s = x[ok] - c, s[ok]
                if not len(e):
                    continue
                out.append(dict(light=lt, rod_deg=c, distance=dist, case=case, sets=int(ok.sum()),
                                within_2sigma=float(np.mean(np.abs(e) < 2 * s)),
                                pull_sd=float(np.std(e / s, ddof=1)) if len(e) > 1 else '',
                                mean_error_deg=float(e.mean()),
                                mean_error_se_deg=float(e.std(ddof=1) / math.sqrt(len(e))) if len(e) > 1 else '',
                                sigma_median_deg=float(np.median(s)),
                                distance_sigma_median_deg=float(np.nanmedian(sd[ok])) if np.isfinite(sd[ok]).any()
                                else ''))
    return out


def nx_rows():
    """#501 on the public NX 11 + 12 at the defaults: how far the cells sit off their bins' centres, how far their
    values moved, the variance the move takes from the neighbours (not in σ), and the calibrated level's peak
    against its single frames before and after; rows of (quantity, statistic, value, unit)."""
    import dataclasses
    import gid_defaults_483 as st
    import gid_method_survey as survey
    from lss_core import gid as gm, pinhole as ph
    from lss_core.experiment import Experiment
    _app()
    e = Experiment(st.NX)
    base = gm.GIDParams()
    r = e.gid(st.NX_SCANS, params=base)
    ji = r.info['join']
    m = float(np.mean([lv['mean_monitor'] for lv in r.info['levels']]))
    with np.errstate(invalid='ignore', divide='ignore'):
        old = (np.asarray(ji['sum_counts'], float) / np.asarray(ji['sum_weights'], float)) * m     # bins × rows
    new, sig = r.data.T, r.err.T
    off = np.asarray(ji['two_theta_offset'], float)
    tt = r.x[0]
    step = float(np.median(np.diff(tt)))
    inside = np.zeros_like(off, bool)
    inside[1:-1] = True
    ok = inside & np.isfinite(old) & (old > 0) & np.isfinite(new) & np.isfinite(sig) & (sig > 0)
    # the neighbours' counting noise the move takes in, k²(c₊² + c₋²), over the cell's σ²
    x = tt[:, None] + off
    c = np.nan_to_num(np.asarray(ji['counting_err'], float))
    add = np.zeros_like(off)
    add[1:-1] = (off[1:-1] / (x[2:] - x[:-2])) ** 2 * (c[2:] ** 2 + c[:-2] ** 2)
    out = []

    def put(q, stat, v, unit):
        out.append(dict(quantity=q, statistic=stat, value=float(v), unit=unit))

    def spread(q, a, unit, stats=('median', '95 %', '99 %', 'max')):
        for s in stats:
            put(q, s, np.max(a) if s == 'max' else np.percentile(a, 50 if s == 'median' else float(s[:2])), unit)

    d = ji['distance']
    put('distance', 'calibrated', d['distance_mm'], 'mm')
    put('distance', 'error', d['error_mm'], 'mm')
    spread('a cell off its bin centre', np.abs(off[ok]) / step, 'bins', ('median', '95 %', 'max'))
    spread('a value moved', np.abs(new[ok] - old[ok]) / sig[ok], 'sigma')
    spread('a value moved', np.abs(new[ok] / old[ok] - 1), 'relative', ('median', '95 %'))
    spread("the neighbours' variance over the cell's", add[ok] / sig[ok] ** 2, 'fraction')
    # the calibrated level's peak, before and after, against its single frames (the light divided out, as #483)
    byqz = gm.pinhole_frames(e.gid_frames(st.NX_SCANS)[0], base)
    k0 = gm.LEVEL_NAMES.index(d['level']) if d.get('level') else 0
    cal = gm.calibrate_level(byqz[k0], base)
    rl = e.gid(sorted({f.scan for f in byqz[k0]}), params=base)
    jl = rl.info['join']
    ml = float(np.mean([lv['mean_monitor'] for lv in rl.info['levels']]))
    with np.errstate(invalid='ignore', divide='ignore'):
        oldl = (np.asarray(jl['sum_counts'], float) / np.asarray(jl['sum_weights'], float)).T * ml
    light = ph.level_light(byqz[k0], base.row_min, base.row_max)
    sf = ph.single_frame_peaks(byqz[k0], cal.peak_deg, survey.PEAK_HALF, cal.rows, jl['distance']['distance_mm'],
                               light)
    fm, fe = ph.frames_agree(sf)[:2]
    for tag, data in (('before', oldl), ('after', rl.data)):
        pk = survey.peak_of_map(dataclasses.replace(rl, data=data), cal.peak_deg)
        put('the peak minus its single frames', tag, pk[0] - fm, 'deg')
        put('the peak minus its single frames', tag, (pk[0] - fm) / math.hypot(pk[1], fe), 'sigma')
        if tag == 'after':
            put("the peak's fit sigma", tag, pk[1], 'deg')
            put("the peak's distance term", tag, gm.centre_distance_error(jl, pk[0]), 'deg')
    return out


def write_csv(path, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT_DEFAULT)
    ap.add_argument('--seeds', type=int, default=30, help='sets per light and header (the #483 study\'s seeds)')
    ap.add_argument('--jobs', type=int, default=4, help='processes')
    ap.add_argument('--nx-only', action='store_true', help='only the public NX 11 + 12 (nx_centres_501.csv)')
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    os.chdir(ROOT)
    os.environ.setdefault('LSS_READER_WORKERS', '1')
    nx = nx_rows()
    write_csv(os.path.join(a.out, 'nx_centres_501.csv'), nx)
    for r in nx:
        print('NX 11 + 12: %-40s %-12s %.4g %s' % (r['quantity'], r['statistic'], r['value'], r['unit']))
    if a.nx_only:
        print('wrote', a.out)
        return
    todo = [(lt, h, 100 * k + s + 1) for k, h in enumerate(HEADERS) for lt in LIGHTS for s in range(a.seeds)]
    rows = []
    if a.jobs <= 1:
        for j in todo:
            rows += one_set(j)
    else:
        with ProcessPoolExecutor(a.jobs) as ex:
            for got in ex.map(one_set, todo):
                rows += got
    write_csv(os.path.join(a.out, 'centres_498.csv'), rows)
    summ = summary(rows)
    write_csv(os.path.join(a.out, 'centres_498_summary.csv'), summ)
    for r in summ:
        print('%-8s rod %.2f  %-10s %-26s within 2 sigma %.2f, pull sd %.2f, mean %+.5f deg, sigma %.5f deg'
              % (r['light'], r['rod_deg'], r['distance'], r['case'], r['within_2sigma'], r['pull_sd'],
                 r['mean_error_deg'], r['sigma_median_deg']))
    print('wrote', a.out)


if __name__ == '__main__':
    main()
