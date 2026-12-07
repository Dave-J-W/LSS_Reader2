"""#483: the GID defaults response 'beam' and the set's calibrated S4-detector distance, against a known truth.

The owner (2026-12-06, MQ-12): "yes, make response 'beam' with per-set distance calibration the default". Before,
the pinhole patch fitted one response factor per column ('fit') and took the S4-detector distance from the header
('header'); now it fits one light profile along the beam axis ('beam', `pinhole.beam_response`) and calibrates the
distance on the set's first Qz level that calibrates reliably (`gid.set_distance`, from single frames, with the
light each column received divided out: `gid.calibrate_level`). Side by side on the same data:

    fit, header                     before #483
    fit, calibrated                 the distance alone
    beam, header                    the response alone
    beam, calibrated as they are    single frames calibrated without the light divided out (the first draft)
    beam, calibrated                the reader now

**Synthetic, a known truth** (tests/synthetic/gid_pinhole.py: two Qz levels of 41 frames at NX 11 + 12's angles,
not its layout: NX's scan 12 stopped after 4 frames, which gid_shared_light_500.py draws (#500); the second
level's counts × 0.8, so the join's true factor is 1.25; Poisson frames, ``--seeds`` draws per condition). The
frames are drawn at the true distance, 271 mm; the header states 271 (right), 266 or 276 mm (5 mm short or long,
about 1.8 %). The light is uniform, or NX 11's beam (`gp.NX_BEAM`: the profile response 'physical' fits on NX,
centre 5.7 mm and 64 µm high, about 40 mm along the footprint), which no column response can follow, since the
column-to-beam-axis mapping moves with Det_Th. For each set and combination:

* the distance the patch used, against 271 (and its pull: the stated error's honesty);
* the join factor against 1.25 (its bias and its pull);
* the two rods' centres in the β-summed profile (β −0.1° to 2°, as the calibration's rows) against their true
  centres (since #501; before, against the same fit to the truth binned as the reader bins it), the shift in the
  patch's own σ and (#498) with the calibrated distance's error added; their widths against the binned truth's;
* the β-summed 2θ profile against the truth's, up to one scale (with a beam the response's normalisation): the
  pull SD of its bins (1 when only counting noise is left), near the horizon and over all β.

**Public, NX 11 + 12** (no truth): per combination the join factor, the distance, each level's frames-agree
χ²/dof, and the peak of the calibrated level's map against its single frames (the unpatched frames are the
ground truth for where a peak is, docs/handoff_out/06-gid-method-comparison.md; with the light divided out, and
as they are).

Writes to ``--out``: synthetic.csv (one row per set and combination), conditions.csv (per condition and
combination: medians, means and coverage), nx.csv, nx_light.csv and nx_light_margins.csv (NX's two levels'
light and the join's matching of them, #489), and defaults_483.png. The private survey's aggregate is made
beside the private data (docs/studies/gid_defaults_483/summary.md says where); only summary values are public.

    python tests/tools/gid_defaults_483.py [--out DIR] [--seeds N] [--jobs N]
"""
import argparse
import csv
import math
import os
import shutil
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [p for p in (ROOT, os.path.join(ROOT, 'tests'), HERE) if p not in sys.path]
OUT_DEFAULT = os.path.join(ROOT, 'docs', 'studies', 'gid_defaults_483')
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
NX_SCANS = [11, 12]

TRUE_DP = 271.0
HEADERS = (271.0, 266.0, 276.0)
LIGHTS = ('uniform', 'NX beam')
COMBOS = (('fit', 'header'), ('fit', 'calibrate'), ('beam', 'header'), ('beam', 'raw'), ('beam', 'calibrate'))
COMBO_NAMES = {('fit', 'header'): 'fit, header (before)', ('fit', 'calibrate'): 'fit, calibrated',
               ('beam', 'header'): 'beam, header', ('beam', 'raw'): 'beam, calibrated as they are',
               ('beam', 'calibrate'): 'beam, calibrated (now)'}
TRUE_JOIN = 1.25
LEVEL_SCALES = (1.0, 0.8)
RODS = (15.45, 16.85)                    # gp.RodTruth's centres (deg 2θ)
BANDS = (('horizon', (-0.1, 2.0)), ('all', (-90.0, 90.0)))


def _app():
    from PyQt5.QtWidgets import QApplication
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    return QApplication.instance() or QApplication([])


def profile(x, y, data, err, beta, parts=None):
    """The map summed over β in ``beta`` (deg): (2θ, sum, its σ). The σ is the reader's for a sum of cells
    (``gid.summed_error`` with the map's error parts, ``gid.error_parts``: the counting part in quadrature, the
    join part linearly, one count once per faint block, #245, #448), as the window's cuts give it; without
    ``parts``, the cells' σ in quadrature, which overstates a sum's σ where cells are faint (#448: a pull SD of
    0.67 on a map where nothing is wrong)."""
    from lss_core import gid as gm
    x, y, d, s = (np.asarray(a, float) for a in (x, y, data, err))
    ax = 0 if np.allclose(x[:, 0], x[:, -1]) else 1
    tt = x[:, 0] if ax == 0 else x[0]
    m = (y >= beta[0]) & (y <= beta[1]) & np.isfinite(d) & np.isfinite(s)
    prof = np.sum(np.where(m, d, 0), axis=1 - ax)
    if parts is None:
        return tt, prof, np.sqrt(np.sum(np.where(m, s, 0) ** 2, axis=1 - ax))
    # the cells outside the band add nothing: no counting or join part, no σ of one count
    cut = [np.where(m, np.nan_to_num(parts[0]), 0.0), np.where(m, np.nan_to_num(parts[1]), 0.0)]
    cut += [np.where(m, parts[2], np.nan)] if len(parts) > 2 else []
    return tt, prof, gm.summed_error(np.where(m, s, 0), tuple(cut), axis=1 - ax)


def profile_pulls(r, ref, beta):
    """(pull SD, 5 % and 95 % of profile / truth) of the β-summed profile against the truth's, the truth scaled by
    the ratio of their sums, over the bins with a σ and a truth; the profile's σ as the reader gives a sum's
    (``profile``)."""
    from lss_core import gid as gm
    parts = gm.error_parts((r.info or {}).get('join'), np.shape(r.data))
    _, p, pe = profile(r.x, r.y, r.data, r.err, beta, parts)
    _, t, _ = profile(r.x, r.y, ref, r.err, beta)
    ok = (pe > 0) & (t > 0) & np.isfinite(p) & np.isfinite(t)
    k = float(p[ok].sum() / t[ok].sum())
    pulls = (p[ok] - k * t[ok]) / pe[ok]
    rel = p[ok] / (k * t[ok])
    return float(np.std(pulls)), float(np.percentile(rel, 5)), float(np.percentile(rel, 95))


def _peak(x, y, data, err, centre):
    import types
    import gid_method_survey as survey
    return survey.peak_of_map(types.SimpleNamespace(x=x, y=y, data=data, err=err), centre)


def raw_distance(e, scans, params):
    """The first draft's calibration: the first level whose single frames, as they are (no light divided out),
    calibrate reliably; (distance, error, level name) or None."""
    from lss_core import gid as gm, pinhole as ph
    frames, _ = e.gid_frames(scans)
    for k, level in enumerate(gm.pinhole_frames(frames, params)):
        try:
            c = ph.calibrate_distance(level)
        except (ValueError, IndexError):
            continue
        if c.reliable:
            return float(c.distance_mm), float(c.error_mm), gm.LEVEL_NAMES[k]
    return None


def patch(e, scans, resp, dist, base):
    """e.gid for one combination: (result, the distance info) with 'raw' the first draft's calibration."""
    import dataclasses
    if dist == 'raw':
        got = raw_distance(e, scans, base)
        p = dataclasses.replace(base, response=resp, distance='header', pinhole_distance_mm=got[0] if got else 0.0)
        r = e.gid(scans, params=p)
        d = (dict(source='calibrated as they are', distance_mm=got[0], error_mm=got[1], level=got[2]) if got else
             dict(r.info['join'].get('distance') or {}))
        return r, d
    r = e.gid(scans, params=dataclasses.replace(base, response=resp, distance=dist))
    return r, dict(r.info['join'].get('distance') or {})


def one_set(job):
    """Every combination on one synthetic set: (header, light, seed) -> rows."""
    header, light, seed = job
    _app()
    from synthetic import gid_pinhole as gp
    from lss_core import gid as gm
    from lss_core.experiment import Experiment
    from lss_core.gid import GIDParams
    root = tempfile.mkdtemp(prefix='gid483_')
    rows = []
    try:
        spec, truth = gp.make_set(root, levels=2, points=41, seed=seed, level_scales=list(LEVEL_SCALES),
                                  header_dp=header, beam=None if light == 'uniform' else gp.NX_BEAM)
        e = Experiment(spec)
        base = GIDParams.for_detector((487, 195))
        for resp, dist in COMBOS:
            t = time.time()
            r, d = patch(e, truth.scan_numbers(), resp, dist, base)
            sec = time.time() - t
            f, fe = r.info['join']['factors']['middle Qz']
            used = d.get('distance_mm') or header
            ref = truth.binned_map(r.x, r.y)
            row = dict(header_mm=header, light=light, seed=seed, response=resp, distance=dist,
                       combination=COMBO_NAMES[(resp, dist)], source=d.get('source'), distance_mm=used,
                       distance_err_mm=d.get('error_mm') or '',
                       distance_pull=((used - TRUE_DP) / d['error_mm']) if d.get('error_mm') else '',
                       calibrated_level=d.get('level') or '', light_divided=d.get('light', ''),
                       join=f, join_err=fe, join_bias=f / TRUE_JOIN - 1, join_pull=(f - TRUE_JOIN) / fe if fe else '',
                       seconds=round(sec, 2))
            for name, band in BANDS:
                psd, r5, r95 = profile_pulls(r, ref, band)
                row.update({'profile_%s_pull_sd' % name: psd, 'profile_%s_rel_5' % name: r5,
                            'profile_%s_rel_95' % name: r95})
            for j, c in enumerate(RODS):
                p, q = _peak(r.x, r.y, r.data, r.err, c), _peak(r.x, r.y, ref, r.err, c)
                if p and q:
                    # against the rod's true centre (#501: the binned truth's fit carried the cells' offset too)
                    sd = gm.centre_distance_error(r.info['join'], p[0], error_mm=d.get('error_mm') or None)
                    row['rod%d_shift_deg' % (j + 1)] = p[0] - c
                    row['rod%d_shift_sigma' % (j + 1)] = (p[0] - c) / p[1] if p[1] else ''
                    row['rod%d_distance_sigma_deg' % (j + 1)] = '' if sd is None else sd
                    row['rod%d_shift_sigma_total' % (j + 1)] = (p[0] - c) / math.hypot(p[1], sd or 0.0) if p[1] else ''
                    row['rod%d_width_ratio' % (j + 1)] = p[2] / q[2] if q[2] else ''
            rows.append(row)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    return rows


def synthetic(seeds, jobs):
    todo = [(h, lt, 100 * k + s + 1) for k, h in enumerate(HEADERS) for lt in LIGHTS for s in range(seeds)]
    rows = []
    if jobs <= 1:
        for j in todo:
            rows += one_set(j)
    else:
        with ProcessPoolExecutor(jobs) as ex:
            for got in ex.map(one_set, todo):
                rows += got
    return rows


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return float('nan')


def conditions(rows):
    """Per (header, light, combination): medians, means and the coverage of the stated errors."""
    out = []
    for h in HEADERS:
        for lt in LIGHTS:
            for combo in COMBOS:
                g = [r for r in rows if r['header_mm'] == h and r['light'] == lt and (r['response'], r['distance'])
                     == combo]
                if not g:
                    continue

                def col(k):
                    return np.array([_num(r.get(k)) for r in g])

                def fin(a):
                    return a[np.isfinite(a)]
                dm, dp, jb, jp = col('distance_mm'), fin(col('distance_pull')), col('join_bias'), fin(col('join_pull'))
                c = dict(header_mm=h, light=lt, response=combo[0], distance=combo[1], combination=COMBO_NAMES[combo],
                         sets=len(g), calibrated=sum(str(r['source']).startswith('calibrated') for r in g),
                         distance_error_median_mm=float(np.median(dm - TRUE_DP)),
                         distance_error_rms_mm=float(np.sqrt(np.mean((dm - TRUE_DP) ** 2))),
                         distance_coverage=float(np.mean(np.abs(dp) < 1)) if len(dp) else '',
                         distance_pull_sd=float(np.std(dp, ddof=1)) if len(dp) > 1 else '',
                         join_bias_mean=float(np.mean(jb)), join_bias_se=float(np.std(jb, ddof=1) / math.sqrt(len(jb))),
                         join_pull_sd=float(np.std(jp, ddof=1)) if len(jp) > 1 else '',
                         join_within_1sigma=float(np.mean(np.abs(jp) < 1)) if len(jp) else '')
                for name, _ in BANDS:
                    c['profile_%s_pull_sd_median' % name] = float(np.median(col('profile_%s_pull_sd' % name)))
                for j in (1, 2):
                    s = fin(col('rod%d_shift_sigma' % j))
                    c['rod%d_shift_sigma_median' % j] = float(np.median(s)) if len(s) else ''
                    c['rod%d_within_2sigma' % j] = float(np.mean(np.abs(s) < 2)) if len(s) else ''
                    st = fin(col('rod%d_shift_sigma_total' % j))       # #498: the distance's error added
                    c['rod%d_within_2sigma_total' % j] = float(np.mean(np.abs(st) < 2)) if len(st) else ''
                    ds = fin(col('rod%d_distance_sigma_deg' % j))
                    c['rod%d_distance_sigma_median_deg' % j] = float(np.median(ds)) if len(ds) else ''
                    w = fin(col('rod%d_width_ratio' % j))
                    c['rod%d_width_ratio_median' % j] = float(np.median(w)) if len(w) else ''
                c['seconds_median'] = float(np.median(col('seconds')))
                out.append(c)
    return out


def nx_rows():
    """Every combination on the public NX 11 + 12."""
    _app()
    from lss_core import gid as gm, pinhole as ph
    from lss_core.experiment import Experiment
    import gid_method_survey as survey
    e = Experiment(NX)
    frames, _ = e.gid_frames(NX_SCANS)
    base = gm.GIDParams()
    byqz = gm.pinhole_frames(frames, base)
    cal = gm.set_distance(byqz, base)              # the level every combination's peak is checked on
    k0 = gm.LEVEL_NAMES.index(cal['level']) if cal.get('level') else 0
    light = ph.level_light(byqz[k0], base.row_min, base.row_max)   # the reference's light, fitted at the header
    c = gm.calibrate_level(byqz[k0], base)          # its peak and rows, as the patch calibrates
    lscans = sorted({f.scan for f in byqz[k0]})
    rows = []
    for resp, dist in COMBOS:
        gm._DISTANCE_CACHE.clear()                  # time a first patch: the reference above calibrated already
        t = time.time()
        r, d = patch(e, NX_SCANS, resp, dist, base)
        sec = time.time() - t
        levels = r.info.get('levels') or []
        row = dict(response=resp, distance=dist, combination=COMBO_NAMES[(resp, dist)], source=d.get('source'),
                   distance_mm=d.get('distance_mm') or d.get('header_mm'), distance_err_mm=d.get('error_mm') or '',
                   calibrated_level=d.get('level') or '', light_divided=d.get('light', ''), seconds=round(sec, 1))
        for name, (f, fe) in sorted((r.info['join'].get('factors') or {}).items()):
            row['join %s' % name] = f
            row['join %s err' % name] = fe
        for k, inf in enumerate(levels):
            row['level%d_frames_agree_chi2' % (k + 1)] = (inf or {}).get('consistency_chi2', '')
        # the peak of the calibrated level's own map against its single frames, at the distance this combination
        # uses (the survey's truth check, docs/handoff_out/06-gid-method-comparison.md)
        rl, dl = patch(e, lscans, resp, dist, base)
        dmm = dl.get('distance_mm')
        pk = survey.peak_of_map(rl, c.peak_deg)
        for tag, lt in (('', light), ('_raw', None)):
            sf = ph.single_frame_peaks(byqz[k0], c.peak_deg, survey.PEAK_HALF, c.rows, dmm, lt)
            m, me, chi, drift, fw = ph.frames_agree(sf)
            row.update({'single_frames' + tag: len(sf), 'single_chi2_dof' + tag: chi,
                        'centre_minus_single_sigma' + tag: ((pk[0] - m) / math.hypot(pk[1], me)) if pk else '',
                        'width_ratio' + tag: (pk[2] / fw) if pk else ''})
        row['truth_level'] = k0 + 1
        rows.append(row)
    return rows


NX_LIGHT_MARGINS_MM = (0, 1, 2, 3, 5, 8, 12)


def nx_light():
    """NX 11 + 12 at the calibrated distance (#489, #500): both levels' R(x), the response 'beam' each over its
    own stretch, on the bins of the stretch both light (level 1's interpolated at level 2's bins) and their
    ratio; and level 2's factor (level 1's mean over level 2's there, `pinhole.shared_light`) for the stretch
    less 0-12 mm at each end. The patch uses `pinhole.BEAM_NORM_MARGIN_MM`. Returns (bins, margins)."""
    import dataclasses
    _app()
    from lss_core import gid as gm, pinhole as ph
    from lss_core.experiment import Experiment
    frames, _ = Experiment(NX).gid_frames(NX_SCANS)
    base = gm.GIDParams()
    d_mm, _ = gm.patch_distance(frames, base)
    gp = dataclasses.replace(base, pinhole_distance_mm=d_mm) if d_mm else base
    byqz = gm.pinhole_frames(frames, gp)
    edges = ph.shared_edges([f for lv in byqz for f in lv])
    beams = [ph.level_map(lv, gp.row_min, gp.row_max, response='beam', edges=edges)[4]['beam'] for lv in byqz[:2]]
    st = [ph.lit_stretch(lv) for lv in byqz[:2]]
    lo, hi = max(s[0] for s in st), min(s[1] for s in st)
    (x1, r1), (x2, r2) = ((np.asarray(b['x_mm'], float), np.asarray(b['response'], float)) for b in beams)
    sel = (r2 > 0) & (x2 >= lo) & (x2 <= hi)
    i1 = np.interp(x2[sel], x1[r1 > 0], r1[r1 > 0])
    bins = [dict(x_mm=float(x), r_level1=float(a), r_level2=float(b), ratio=float(b / a))
            for x, a, b in zip(x2[sel], i1, r2[sel])]
    margins = []
    for m in NX_LIGHT_MARGINS_MM:
        a, b = (ph.shared_light(bm, (lo + m, hi - m)) for bm in beams)
        margins.append(dict(margin_mm=m, stretch_lo_mm=lo + m, stretch_hi_mm=hi - m,
                            level2_factor=(a / b) if a and b else '', default=m == ph.BEAM_NORM_MARGIN_MM))
    return bins, margins


def write_csv(path, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(rows)


TICKS = {('fit', 'header'): 'fit,\nheader\n(before)', ('fit', 'calibrate'): 'fit,\ncalibrated',
         ('beam', 'header'): 'beam,\nheader', ('beam', 'raw'): 'beam,\ncalibrated\nas they are',
         ('beam', 'calibrate'): 'beam,\ncalibrated\n(now)'}
COLOURS = {'uniform': '#4a4a4a', 'NX beam': '#1f4e79'}
MARKERS = {271.0: 'o', 266.0: 'v', 276.0: '^'}


def _by_combo(a, rows, key, scale=1.0, log=False):
    """Every set's ``key`` per combination (x), light (colour) and header (marker), the medians as bars."""
    for ci, combo in enumerate(COMBOS):
        for j, lt in enumerate(LIGHTS):
            for hi, h in enumerate(HEADERS):
                g = [r for r in rows if r['header_mm'] == h and r['light'] == lt and (r['response'], r['distance'])
                     == combo]
                ys = np.array([_num(r.get(key)) for r in g]) * scale
                ys = ys[np.isfinite(ys)]
                x = ci + (j - 0.5) * 0.42 + (hi - 1) * 0.12
                a.plot(np.full(len(ys), x), ys, MARKERS[h], ms=3.5, color=COLOURS[lt], alpha=0.55,
                       label=('%s light, header %g mm' % (lt, h)) if ci == 0 else None)
                if len(ys):
                    a.plot([x - 0.05, x + 0.05], [np.median(ys)] * 2, color=COLOURS[lt], lw=2.2)
    a.set_xticks(range(len(COMBOS)))
    a.set_xticklabels([TICKS[c] for c in COMBOS], fontsize=8)
    a.set_xlim(-0.6, len(COMBOS) - 0.4)
    if log:
        a.set_yscale('log')


def figure(path, rows, conds, nx):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(2, 3, figsize=(18, 10.5))
    fig.subplots_adjust(left=0.05, right=0.985, top=0.885, bottom=0.16, hspace=0.55, wspace=0.24)
    fig.text(0.05, 0.965, 'GID defaults (#483): response and S4-detector distance, against a known truth',
             fontsize=13.5, weight='bold', va='top')
    fig.text(0.05, 0.935, 'Synthetic: 2 Qz levels of 41 Poisson frames (NX 11 + 12\'s angles; its scan 12 stopped '
             'after 4), drawn at 271 mm with the header at 271 / 266 / 276 mm, under uniform light or NX 11\'s beam '
             'profile; %d sets per condition. Public: NX 11 + 12, no truth.' % max(int(_num(c['sets'])) for c in conds),
             fontsize=9.5, va='top', color='#333')
    # (a) the distance used
    a = ax[0, 0]
    for i, h in enumerate(HEADERS):
        for j, lt in enumerate(LIGHTS):
            for dist, mk_fill in (('raw', 'none'), ('calibrate', None)):
                g = [r for r in rows if r['header_mm'] == h and r['light'] == lt and r['response'] == 'beam'
                     and r['distance'] == dist]
                x0 = i + (j - 0.5) * 0.36 + (0.08 if dist == 'calibrate' else -0.08)
                xs = x0 + np.linspace(-0.035, 0.035, len(g))
                ys = np.array([_num(r['distance_mm']) - TRUE_DP for r in g])
                es = np.array([_num(r['distance_err_mm']) for r in g])
                a.errorbar(xs, ys, yerr=np.where(np.isfinite(es), es, 0), fmt=MARKERS[h], ms=4, lw=0.7,
                           color=COLOURS[lt], mfc=mk_fill or COLOURS[lt],
                           label=('%s light: %s' % (lt, 'light divided out (now)' if dist == 'calibrate'
                                                    else 'frames as they are')) if i == 0 else None)
        a.plot([i - 0.4, i + 0.4], [h - TRUE_DP] * 2, color='#c0392b', lw=2,
               label='the header (used before)' if i == 0 else None)
    a.axhline(0, color='k', lw=0.8, ls=':')
    a.set_xticks(range(len(HEADERS)))
    a.set_xticklabels(['header %g mm' % h for h in HEADERS])
    a.set_ylabel('distance used − true 271 mm (mm)')
    a.set_title('(a) The calibrated distance (each set, its stated error)', fontsize=10.5, loc='left')
    a.legend(fontsize=7.5, loc='upper left')
    # (b) rod 1's centre, (c) the join, (d) the profile
    a = ax[0, 1]
    _by_combo(a, rows, 'rod1_shift_sigma')
    a.axhline(0, color='k', lw=0.8, ls=':')
    for v in (-2, 2):
        a.axhline(v, color='#999', lw=0.6, ls='--')
    a.set_ylabel('rod at 15.45°: centre − true centre (patch\'s σ)')
    a.set_title('(b) Where the strong rod sits in the map (dashes: ±2σ)', fontsize=10.5, loc='left')
    a = ax[0, 2]
    _by_combo(a, rows, 'join_bias', scale=100)
    a.axhline(0, color='k', lw=0.8, ls=':')
    a.set_ylabel('join factor / true 1.25 − 1 (%)')
    a.set_title('(c) The join factor between the two levels', fontsize=10.5, loc='left')
    h, lab = a.get_legend_handles_labels()
    fig.legend(h, lab, loc='lower center', ncol=6, fontsize=8, frameon=False, bbox_to_anchor=(0.5, 0.03),
               title='(b)-(d): each set, by the light and the header (bars: medians)', title_fontsize=8)
    a = ax[1, 0]
    _by_combo(a, rows, 'profile_horizon_pull_sd', log=True)
    ok = [_num(r['profile_horizon_pull_sd']) for r in rows if r['light'] == 'uniform' and r['header_mm'] == TRUE_DP
          and (r['response'], r['distance']) == ('fit', 'header')]
    base = float(np.median(ok)) if ok else 1.0
    a.axhline(base, color='k', lw=0.8, ls=':')
    a.text(0.01, 0.98, 'dots: %.2f, nothing wrong (uniform light, the header right); above them: something\n'
           'is wrong. σ of the sum as the reader gives it (gid.summed_error, #448)' % base,
           transform=a.transAxes, ha='left', va='top', fontsize=7.3, color='#333')
    a.set_ylabel('pull SD of the β-summed profile (β −0.1° to 2°)')
    a.set_title('(d) The 2θ profile against the truth\'s', fontsize=10.5, loc='left')
    yl = a.get_ylim()
    a.set_ylim(yl[0], yl[1] * 1.6)
    # (e) NX: the join, (f) NX: the peak against single frames
    jk = [k for k in nx[0] if k.startswith('join ') and not k.endswith(' err') and nx[0][k + ' err']]
    a = ax[1, 1]
    for ci, r in enumerate(nx):
        for k in jk:
            a.errorbar(ci, r[k], yerr=r[k + ' err'], fmt='o', color='#1f4e79', capsize=4)
            a.annotate('%.4f\n± %.4f' % (r[k], r[k + ' err']), (ci, r[k]), textcoords='offset points',
                       xytext=(7, -8), fontsize=7.5)
        d = ('%.1f\n± %.1f mm' % (r['distance_mm'], r['distance_err_mm']) if r['distance_err_mm'] != ''
             else '%.1f mm\n(header)' % r['distance_mm'])
        a.annotate(d, (ci, 0.03), xycoords=('data', 'axes fraction'), ha='center', fontsize=7.5, color='#333')
    a.set_xticks(range(len(nx)))
    a.set_xticklabels([TICKS[(r["response"], r["distance"])] for r in nx], fontsize=8)
    a.set_xlim(-0.6, len(nx) - 0.15)        # room for the last value's label
    lo = min(r[k] - r[k + ' err'] for r in nx for k in jk)
    hi_ = max(r[k] + r[k + ' err'] for r in nx for k in jk)
    a.set_ylim(lo - 0.35 * (hi_ - lo), hi_ + 0.2 * (hi_ - lo))
    a.set_ylabel('NX 11 + 12: join factor (middle Qz / low Qz)')
    a.set_title('(e) Public NX 11 + 12: the join (bottom: the distance used)', fontsize=10.5, loc='left')
    a = ax[1, 2]
    w = 0.36
    for ci, r in enumerate(nx):
        for j, (tag, lab, col) in enumerate((('', 'single frames, light divided out\n(shares R(x) with "beam")',
                                              '#1f4e79'),
                                             ('_raw', 'single frames as they are\n(the light pulls them)',
                                              '#999999'))):
            v = _num(r['centre_minus_single_sigma' + tag])
            a.bar(ci + (j - 0.5) * w, v, w * 0.9, color=col, label=lab if ci == 0 else None)
        chis = [r[c] for c in r if c.endswith('frames_agree_chi2') and r[c] != '']
        a.annotate('frames agree\nχ²/dof %s' % ' / '.join('%.2f' % _num(x) for x in chis), (ci, 0.97),
                   xycoords=('data', 'axes fraction'), ha='center', va='top', fontsize=7.2, color='#333')
    a.axhline(0, color='k', lw=0.8)
    for v in (-2, 2):
        a.axhline(v, color='#999', lw=0.6, ls='--')
    a.set_xticks(range(len(nx)))
    a.set_xticklabels([TICKS[(r["response"], r["distance"])] for r in nx], fontsize=8)
    a.set_ylabel('peak of the level\'s map − single frames (σ)')
    a.set_title('(f) NX: the patched peak against the single frames', fontsize=10.5, loc='left')
    a.legend(fontsize=7.5, loc='lower left')
    yl = a.get_ylim()
    a.set_ylim(yl[0], yl[1] + 0.45 * (yl[1] - yl[0]))
    fig.text(0.05, 0.008, 'Made by tests/tools/gid_defaults_483.py (synthetic.csv, conditions.csv and nx.csv beside '
             'this figure). Profiles and rods: the map summed over β; profiles against the truth binned as the reader '
             'bins it, one scale divided out; rods against their true centres, in the fit\'s σ.', fontsize=8, color='#555')
    fig.savefig(path, dpi=105)
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT_DEFAULT)
    ap.add_argument('--seeds', type=int, default=30, help='Poisson sets per condition (header × light; #490: 10 sets read one '
                    "condition's pull SD 1.49, 30 read 1.01)")
    ap.add_argument('--jobs', type=int, default=4, help='processes for the synthetic sets')
    ap.add_argument('--nx-light-only', action='store_true',
                    help='nx_light.csv and nx_light_margins.csv only (about 20 s)')
    ap.add_argument('--figure-only', action='store_true',
                    help='conditions.csv and the figure again from synthetic.csv and nx.csv in --out')
    ap.add_argument('--nx-only', action='store_true',
                    help='the NX files again (nx.csv, nx_light*.csv), then conditions.csv and the figure from '
                    'synthetic.csv in --out (about two minutes)')
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    os.chdir(ROOT)
    os.environ.setdefault('LSS_READER_WORKERS', '1')
    if a.nx_light_only or not a.figure_only:
        bins, margins = nx_light()
        write_csv(os.path.join(a.out, 'nx_light.csv'), bins)
        write_csv(os.path.join(a.out, 'nx_light_margins.csv'), margins)
        if a.nx_light_only:
            print('wrote', a.out)
            return
    if a.figure_only or a.nx_only:
        def read(n):
            with open(os.path.join(a.out, n), encoding='utf-8') as f:
                rr = list(csv.DictReader(f))
            for r in rr:
                for k, v in r.items():
                    if k in ('header_mm',):
                        r[k] = float(v)
                    elif k not in ('light', 'response', 'distance', 'combination', 'source', 'calibrated_level'):
                        x = _num(v)
                        r[k] = x if np.isfinite(x) else v
            return rr
        rows = read('synthetic.csv')
        if a.nx_only:
            nx = nx_rows()
            write_csv(os.path.join(a.out, 'nx.csv'), nx)
        else:
            nx = read('nx.csv')
        conds = conditions(rows)
        write_csv(os.path.join(a.out, 'conditions.csv'), conds)
        figure(os.path.join(a.out, 'defaults_483.png'), rows, conds, nx)
        print('wrote', a.out)
        return
    nx = nx_rows()
    write_csv(os.path.join(a.out, 'nx.csv'), nx)
    rows = synthetic(a.seeds, a.jobs)
    write_csv(os.path.join(a.out, 'synthetic.csv'), rows)
    conds = conditions(rows)
    write_csv(os.path.join(a.out, 'conditions.csv'), conds)
    figure(os.path.join(a.out, 'defaults_483.png'), rows, conds, nx)
    print('wrote', a.out)


if __name__ == '__main__':
    main()
