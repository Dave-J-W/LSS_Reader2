"""#500: each Qz level its own light R(x), or one light fitted on all levels at once, on NX's layout and the full one.

NX's public scan 12 (``dth 14 18 40``) stopped after 4 frames, at Det_Th 14.0-14.3°; the #483 study's synthetic sets
drew 41 frames for both levels. This tool draws both layouts (`gp.NX_STOPPED`: level 2 stopped after 4 frames; the
full one) on the #483 study's seeds (uniform light or NX 11's beam `gp.NX_BEAM`, the header at 271, 266 or 276 mm,
the frames at 271 mm, two levels scaled 1 and 0.8: the true join 1.25), and patches each set at the defaults with
``beam_levels`` 'each' (each level its own R(x), #489's matching of their scales) and 'shared' (one R(x) for the
set, `pinhole.shared_beam`, the default since #500). Per set and setting: the join against 1.25, the β-summed
profiles' pull SD against the truth (as the #483 study scores them), the strong rod (15.45°) against its true
centre, and with 'each' the rms of R2/R1 about its median over the stretch both levels light (the truth's is flat).

On the public NX 11 + 12: the stretch of the beam axis one column accepts through S4 (its pixel and the opening,
`pinhole.column_acceptance`) on each level, how much that blur changes R2/R1 for the fitted beam, R2/R1's rms with
'each', and the join with each setting.

Writes ``shared_light_500.csv`` (a row per set and setting), ``shared_light_500_summary.csv`` (per layout, light,
header and setting) and ``nx_light_500.csv`` (NX's quantities) to ``--out``.

    python tests/tools/gid_shared_light_500.py [--out DIR] [--seeds N] [--jobs N] [--nx-only]
"""
import argparse
import csv
import dataclasses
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

from gid_defaults_483 import BANDS, HEADERS, LEVEL_SCALES, LIGHTS, NX, NX_SCANS, RODS, _app, _peak, profile_pulls  # noqa: E402

LAYOUTS = ('NX (level 2: 4 frames)', 'full (41 frames each)')
SETTINGS = ('each', 'shared')
TRUE_JOIN = 1.0 / LEVEL_SCALES[1]


def _ratio_rms(byqz, gpar):
    """rms of R2/R1 about its median over the stretch both levels light, each level its own light (nx_light's)."""
    from lss_core import pinhole as ph
    edges = ph.shared_edges([f for lv in byqz for f in lv])
    beams = [ph.level_map(lv, gpar.row_min, gpar.row_max, response='beam', edges=edges)[4]['beam'] for lv in byqz[:2]]
    st = [ph.lit_stretch(lv) for lv in byqz[:2]]
    lo, hi = max(s[0] for s in st), min(s[1] for s in st)
    (x1, r1), (x2, r2) = ((np.asarray(b['x_mm'], float), np.asarray(b['response'], float)) for b in beams)
    sel = (r2 > 0) & (x2 >= lo) & (x2 <= hi)
    q = r2[sel] / np.interp(x2[sel], x1[r1 > 0], r1[r1 > 0])
    q = q / np.median(q)
    return float(np.sqrt(np.mean((q - 1) ** 2))), float(q.min()), float(q.max())


def one_set(job):
    """Both settings on one set: (layout, light, header, seed) -> rows."""
    layout, light, header, seed = job
    _app()
    from synthetic import gid_pinhole as gp
    from lss_core import gid as gm
    from lss_core.experiment import Experiment
    root = tempfile.mkdtemp(prefix='gid500_')
    rows = []
    try:
        spec, truth = gp.make_set(root, levels=2, points=41, seed=seed, level_scales=list(LEVEL_SCALES),
                                  header_dp=header, beam=None if light == 'uniform' else gp.NX_BEAM,
                                  stopped=gp.NX_STOPPED if layout == LAYOUTS[0] else None)
        e = Experiment(spec)
        base = gm.GIDParams.for_detector((487, 195))
        for setting in SETTINGS:
            r = e.gid(truth.scan_numbers(), params=dataclasses.replace(base, beam_levels=setting))
            f, fe = r.info['join']['factors']['middle Qz']
            d = r.info['join'].get('distance') or {}
            ref = truth.binned_map(r.x, r.y)
            row = dict(layout=layout, light=light, header_mm=header, seed=seed, setting=setting,
                       frames_level2=truth.scans[truth.scan_numbers(level=1)[0]]['points'],
                       distance_mm=d.get('distance_mm') or header, join=f, join_err=fe, join_bias=f / TRUE_JOIN - 1,
                       join_pull=(f - TRUE_JOIN) / fe if fe else '')
            for name, band in BANDS:
                row['profile_%s_pull_sd' % name] = profile_pulls(r, ref, band)[0]
            p = _peak(r.x, r.y, r.data, r.err, RODS[0])
            row['rod1_shift_sigma'] = (p[0] - RODS[0]) / p[1] if p and p[1] else ''
            if setting == 'each':
                frames, _ = e.gid_frames(truth.scan_numbers())
                gpar = dataclasses.replace(base, pinhole_distance_mm=row['distance_mm'])
                row['ratio_rms'], row['ratio_min'], row['ratio_max'] = _ratio_rms(gm.pinhole_frames(frames, gpar), gpar)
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
    for lay in LAYOUTS:
        for lt in LIGHTS:
            for h in HEADERS:
                for s in SETTINGS:
                    g = [r for r in rows if (r['layout'], r['light'], r['header_mm'], r['setting']) == (lay, lt, h, s)]
                    if not g:
                        continue
                    col = lambda k: np.array([_num(r.get(k)) for r in g])
                    jb, jp, rs = col('join_bias'), col('join_pull'), col('rod1_shift_sigma')
                    jp, rs = jp[np.isfinite(jp)], rs[np.isfinite(rs)]
                    rr = col('ratio_rms')
                    out.append(dict(layout=lay, light=lt, header_mm=h, setting=s, sets=len(g),
                                    join_bias_mean=float(jb.mean()),
                                    join_bias_se=float(jb.std(ddof=1) / math.sqrt(len(jb))) if len(jb) > 1 else '',
                                    join_pull_sd=float(jp.std(ddof=1)) if len(jp) > 1 else '',
                                    join_within_1sigma=float(np.mean(np.abs(jp) < 1)) if len(jp) else '',
                                    profile_horizon_pull_sd_median=float(np.median(col('profile_horizon_pull_sd'))),
                                    profile_all_pull_sd_median=float(np.median(col('profile_all_pull_sd'))),
                                    rod1_shift_sigma_median=float(np.median(rs)) if len(rs) else '',
                                    rod1_within_2sigma=float(np.mean(np.abs(rs) < 2)) if len(rs) else '',
                                    ratio_rms_median=float(np.nanmedian(rr)) if np.isfinite(rr).any() else ''))
    return out


def nx_rows():
    """The public NX 11 + 12: the accepted stretch per level, the blur's effect on R2/R1, R2/R1 with 'each', and
    the join with each setting; rows of (quantity, statistic, value, unit)."""
    _app()
    from lss_core import gid as gm, pinhole as ph
    from lss_core.experiment import Experiment
    e = Experiment(NX)
    frames, _ = e.gid_frames(NX_SCANS)
    base = gm.GIDParams()
    d_mm, _ = gm.patch_distance(frames, base)
    gpar = dataclasses.replace(base, pinhole_distance_mm=d_mm) if d_mm else base
    byqz = gm.pinhole_frames(frames, gpar)
    out = []

    def put(q, stat, v, unit):
        out.append(dict(quantity=q, statistic=stat, value=float(v), unit=unit))

    rms = []
    for k, lv in enumerate(byqz[:2]):
        put('level %d frames' % (k + 1), 'count', len(lv), 'frames')
        put('level %d Det_Th' % (k + 1), 'first', math.degrees(min(f.geom.dth for f in lv)), 'deg')
        put('level %d Det_Th' % (k + 1), 'last', math.degrees(max(f.geom.dth for f in lv)), 'deg')
        width, sd = [], []
        for f in lv[::max(1, len(lv) // 4)]:
            s4 = float(f.areainfo[2])
            cols = ph.frame_columns(f, f.counts.shape[1])
            for c in cols[::max(1, len(cols) // 6)]:
                acc = ph.column_acceptance(f.geom, int(c), s4 / 2, s4 / 2, row=0.5 * (gpar.row_min + gpar.row_max))
                w = np.outer(ph._trapezoid(acc.source_x.shape[0]), ph._trapezoid(acc.source_x.shape[1]))
                m = np.sum(w * acc.source_x) / np.sum(w)
                width.append(np.ptp(acc.source_x))
                sd.append(math.sqrt(np.sum(w * (acc.source_x - m) ** 2) / np.sum(w)))
        put('level %d accepted stretch of the beam axis' % (k + 1), 'full width, median', np.median(width), 'mm')
        put('level %d accepted stretch of the beam axis' % (k + 1), 'rms, median', np.median(sd), 'mm')
        rms.append(float(np.median(sd)))
    edges = ph.shared_edges([f for lv in byqz for f in lv])
    b1 = ph.level_map(byqz[0], gpar.row_min, gpar.row_max, response='beam', edges=edges)[4]['beam']
    put('level 1 light', 'FWHM', b1['fwhm_mm'], 'mm')
    s0 = b1['fwhm_mm'] / (2 * math.sqrt(2 * math.log(2)))
    x = np.linspace(-15.0, 30.0, 91)
    g = [np.exp(-0.5 * (x - b1['centre_mm']) ** 2 / (s0 ** 2 + s ** 2)) / math.sqrt(s0 ** 2 + s ** 2) for s in rms]
    q = g[1] / g[0]
    q = q / q[np.argmin(np.abs(x - b1['centre_mm']))]
    put('the blur alone: R2/R1 over x -15 to 30 mm', 'largest change', np.max(np.abs(q - 1)), 'relative')
    rr, lo, hi = _ratio_rms(byqz, gpar)
    put("R2/R1, each level its own light", 'rms about its median', rr, 'relative')
    put("R2/R1, each level its own light", 'min', lo, 'relative')
    put("R2/R1, each level its own light", 'max', hi, 'relative')
    for setting in SETTINGS:
        r = e.gid(NX_SCANS, params=dataclasses.replace(base, beam_levels=setting))
        f, fe = r.info['join']['factors']['middle Qz']
        put('the join (middle / low Qz), %s' % setting, 'value', f, '')
        put('the join (middle / low Qz), %s' % setting, 'error', fe, '')
    return out


def write_csv(path, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT_DEFAULT)
    ap.add_argument('--seeds', type=int, default=30, help='sets per layout, light and header (the #483 seeds)')
    ap.add_argument('--jobs', type=int, default=4, help='processes')
    ap.add_argument('--nx-only', action='store_true', help='only the public NX 11 + 12 (nx_light_500.csv)')
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    os.chdir(ROOT)
    os.environ.setdefault('LSS_READER_WORKERS', '1')
    nx = nx_rows()
    write_csv(os.path.join(a.out, 'nx_light_500.csv'), nx)
    for r in nx:
        print('NX 11 + 12: %-48s %-22s %.4g %s' % (r['quantity'], r['statistic'], r['value'], r['unit']))
    if a.nx_only:
        print('wrote', a.out)
        return
    todo = [(lay, lt, h, 100 * k + s + 1) for lay in LAYOUTS for k, h in enumerate(HEADERS) for lt in LIGHTS
            for s in range(a.seeds)]
    rows = []
    if a.jobs <= 1:
        for j in todo:
            rows += one_set(j)
    else:
        with ProcessPoolExecutor(a.jobs) as ex:
            for got in ex.map(one_set, todo):
                rows += got
    write_csv(os.path.join(a.out, 'shared_light_500.csv'), rows)
    summ = summary(rows)
    write_csv(os.path.join(a.out, 'shared_light_500_summary.csv'), summ)
    for r in summ:
        print('%-22s %-8s %5.0f %-6s join %+.2f %% (SE %.2f %%), pull SD %.2f, within 1 sigma %.2f; profile horizon '
              '%.2f; rod %+.2f sigma; R2/R1 rms %s' % (
                  r['layout'], r['light'], r['header_mm'], r['setting'], 100 * r['join_bias_mean'],
                  100 * _num(r['join_bias_se']), _num(r['join_pull_sd']), _num(r['join_within_1sigma']),
                  r['profile_horizon_pull_sd_median'], _num(r['rod1_shift_sigma_median']),
                  '%.3f' % r['ratio_rms_median'] if r['ratio_rms_median'] != '' else '-'))
    print('wrote', a.out)


if __name__ == '__main__':
    main()
