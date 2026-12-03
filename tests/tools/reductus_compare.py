"""reductus against the reader on the NX school reflectivity scans 6-9 (#278).

reductus 1.0.1 (NIST's reduction package, ``reductus.reflred``) has no SPEC or Pilatus loader, so the scans are
read by the reader and handed to reductus's data model by hand: for each point the net counts N (the signal box
minus the mean of the two background boxes, in counts), their Poisson variance (signal + background / 4), the
monitor M (``Monc``), the absorber setting and Qz. reductus then does what it would do with its own files:

1. ``normalize`` (by monitor): R = N/M, with the monitor's error √M (reductus's convention);
2. ``rescale``: each scan put on the first scan's scale. reductus would take this scale from a direct beam
   measured at the same slits; NX has none, so the scale is given: the reader's fitted factors (legacy or
   joint, with their errors) or the calibrated foils' nominal step (``lss_core.absorbers``);
3. ``join``: points at the same target angles and slits merged as ΣN/ΣM (``util.poisson_average``, with N and
   M inferred from each point's R and σ). The tolerances are 0, so only exactly repeated Qz merge (reductus's
   "target angle" mode); the target divergence is made from the incident slit gaps (S1, S2), so a join where S1
   changes is not merged. ``slits ignored`` gives every scan the first scan's gaps, so that all three joins merge.

Compared with the reader's patched curve, before its normalisation to the critical edge (both on scan 6's
counts per monitor), point by point at the reader's Qz:

- legacy: ``reflectivity(method='legacy', errors='legacy')`` against reductus with the same factors;
- joint: ``reflectivity()`` (the joint fit, the default error budget) against reductus with the joint factors;
- foils: the joint result against reductus scaled by the nominal foil steps only.

Also the normalisation stage alone: each scan's R and σ before any join, reader against reductus.

Runs in an environment with reductus (``pip install reductus``, kept apart from the reader's environment) plus
the reader's numpy, scipy, matplotlib and pillow. Not imported by the tests (reductus is imported in ``main``).
Prints the tables; ``--out`` also writes ``points.csv`` and ``summary.json`` there.
"""
import argparse
import json
import math
import os
import sys
import warnings

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
SLIT_DISTANCES = (-2000.0, -1000.0)   # nominal S1, S2 distances (mm): only the equality of two divergences is used


def parser():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument('--spec', default=NX, help='SPEC file (default: the NX school file)')
    p.add_argument('--scans', default='6,7,8,9', help='reflectivity scans, in order (default 6,7,8,9)')
    p.add_argument('--out', default=None, help='folder for points.csv and summary.json (default: print only)')
    return p


# ---------------------------------------------------------------- the reader's side

def reader_side(spec, scans):
    """Per-scan inputs and the reader's two joins."""
    sys.path.insert(0, ROOT)
    from lss_core.experiment import Experiment
    from lss_core import reflectivity as refl, stitching, absorbers
    e = Experiment(spec)
    out = {'scans': scans, 'per_scan': {}, 'methods': {}}
    frames = {(f.scan, f.index): f for f in e.frames(scans)}
    for method, errors in (('legacy', 'legacy'), ('joint', None)):
        r = e.reflectivity(scans, method=method, errors=errors)
        order = list(r.order)
        # the factors patch() fits, recorded: each against everything joined so far (already on scan 1's scale)
        data = np.array(r.per_scan[order[0]], float)
        factors = {}
        for j, key in enumerate(order[1:]):
            new = np.array(r.per_scan[key], float)
            f, err, _ = refl.join_factor(data[:, :3], new[:, :3], method)
            factors[j] = (f, err)
            data = stitching.join(data, new, mtype='merge', factor=(f, err))
        again = refl.patch(r.per_scan, order, factors=factors, method=method)
        if not np.allclose(again, r.patched, rtol=1e-12, atol=0):
            raise RuntimeError('%s: the recorded factors do not reproduce the patched curve' % method)
        out['methods'][method] = dict(order=order, factors=factors, patched=np.array(r.patched[:, :3]),
                                      per_scan={k: np.array(v) for k, v in r.per_scan.items()})
        if method == 'legacy':
            for k in order:
                rows = r.per_scan[k]
                mon = np.array([frames[(k, i)].monitor for i in r.points[k]], float)
                sec = np.asarray(e.scans[k].columns['Seconds'], float)[np.asarray(r.points[k])]
                p = e.scans[k].parameters
                out['per_scan'][k] = dict(
                    qz=rows[:, 0], monitor=mon, seconds=sec,
                    signal=rows[:, 3] * mon, left=rows[:, 5] * mon, right=rows[:, 6] * mon,
                    net=rows[:, 1] * mon, absorber=int(frames[(k, r.points[k][0])].absorber),
                    wavelength=float(p['Wavelength']),
                    s1=float(p['S1T']) + float(p['S1B']), s2=float(p['S2T']) + float(p['S2B']))
    first = out['per_scan'][scans[0]]
    foils = absorbers.calibrated(absorbers.energy_kev(first['wavelength']))
    out['foils'] = {}
    for k in scans:
        ps = out['per_scan'][k]
        ratio, rel = foils.step(first['absorber'], ps['absorber'], qz=float(ps['qz'].min()))
        out['foils'][k] = (ratio, ratio * rel)
    return out


# ---------------------------------------------------------------- the reductus side

def refldata_of(k, ps, slits):
    """A reductus ReflData for one scan, made by hand from the reader's numbers."""
    from reductus.reflred import refldata
    from reductus.reflred.resolution import divergence_simple
    d = refldata.ReflData()
    d.name = d.filenumber = 'scan%04d' % k
    d.entry = 'entry'
    d.probe = 'xray'
    d.polarization = 'unpolarized'
    d.intent = refldata.Intent.spec
    n = len(ps['qz'])
    lam = ps['wavelength']
    theta = np.degrees(np.arcsin(ps['qz'] * lam / (4 * math.pi)))
    d.sample.angle_x = d.sample.angle_x_target = theta
    d.detector.angle_x = d.detector.angle_x_target = 2 * theta
    d.detector.wavelength = np.full(n, lam)
    d.detector.wavelength_resolution = np.full(n, 1e-4 * lam)
    d.monochromator.wavelength = lam
    s1, s2 = slits
    d.slit1.x = d.slit1.x_target = np.full(n, s1)
    d.slit2.x = d.slit2.x_target = np.full(n, s2)
    d.slit1.distance, d.slit2.distance = SLIT_DISTANCES
    d.angular_resolution = divergence_simple(slits=(d.slit1.x, d.slit2.x), distance=SLIT_DISTANCES, use_sample=False)
    d.detector.counts = np.array(ps['net'], float)
    d.detector.counts_variance = np.array(ps['signal'] + (ps['left'] + ps['right']) / 4.0, float)
    d.detector.dims = d.detector.counts.shape
    d.monitor.counts = np.array(ps['monitor'], float)
    d.monitor.counts_variance = np.array(ps['monitor'], float)     # √M: reductus's monitor convention
    d.monitor.count_time = np.array(ps['seconds'], float)
    d.points = n
    d.Qz_target = np.array(ps['qz'], float)
    return d


def reductus_join(reader, scales, ignore_slits):
    """reductus's normalize, rescale and join over the scans; rows (Qz, R, σ, dT) sorted by Qz."""
    from reductus.reflred import steps
    scans = reader['scans']
    first = reader['per_scan'][scans[0]]
    parts = []
    for k in scans:
        ps = reader['per_scan'][k]
        slits = (first['s1'], first['s2']) if ignore_slits else (ps['s1'], ps['s2'])
        d = steps.normalize(refldata_of(k, ps, slits), base='monitor')
        f, df = scales[k]
        parts.append(steps.rescale(d, scale=f, dscale=df))
    joined = steps.join(parts, Q_tolerance=0.0, dQ_tolerance=0.0, order='file')
    if len(joined) != 1:
        raise RuntimeError('reductus made %d joined sets, expected one' % len(joined))
    j = joined[0]
    rows = np.column_stack((np.asarray(j.Qz, float), np.asarray(j.v, float), np.asarray(j.dv, float),
                            np.asarray(j.angular_resolution, float)))
    return rows[np.argsort(rows[:, 0], kind='stable')]


def normalised_alone(reader):
    """reductus's normalize of each scan alone: {scan: (R, σ)}."""
    from reductus.reflred import steps
    out = {}
    for k in reader['scans']:
        ps = reader['per_scan'][k]
        d = steps.normalize(refldata_of(k, ps, (ps['s1'], ps['s2'])), base='monitor')
        out[k] = (np.asarray(d.v, float), np.asarray(d.dv, float))
    return out


# ---------------------------------------------------------------- the comparison

def regions(reader):
    """[(label, lo, hi)]: each overlap, then 'outside' for the rest."""
    scans = reader['scans']
    out = []
    for a, b in zip(scans[:-1], scans[1:]):
        qa, qb = reader['per_scan'][a]['qz'], reader['per_scan'][b]['qz']
        out.append(('%d-%d' % (a, b), float(qb.min()), float(qa.max())))
    return out


def stats(q, ref, red, regs):
    """Per region: points, median and max |ΔR/R|, median, min and max σ_reductus/σ_reader, median and max
    |ΔR|/σ_reader."""
    dr = np.abs(red[:, 1] / ref[:, 1] - 1.0)
    sr = red[:, 2] / ref[:, 2]
    z = np.abs(red[:, 1] - ref[:, 1]) / ref[:, 2]
    inside = np.zeros(len(q), bool)
    rows = []
    for label, lo, hi in regs:
        m = (q >= lo - 1e-9) & (q <= hi + 1e-9)
        inside |= m
        rows.append((label, m))
    rows.append(('outside', ~inside))
    out = []
    for label, m in rows:
        if not m.any():
            continue
        out.append(dict(region=label, n=int(m.sum()), med_dR=float(np.median(dr[m])), max_dR=float(np.max(dr[m])),
                        med_sig=float(np.median(sr[m])), min_sig=float(np.min(sr[m])), max_sig=float(np.max(sr[m])),
                        med_z=float(np.median(z[m])), max_z=float(np.max(z[m]))))
    return out


def match(ref, red, reader):
    """reductus's rows at the reader's Qz (exact grid, 1e-7). Where reductus kept two points (a join whose slits
    differ, not merged), the one of the earlier scan (its divergence), which is where the reader's point is."""
    from reductus.reflred.resolution import divergence_simple
    dts = []
    for k in reader['scans']:
        ps = reader['per_scan'][k]
        dts.append((ps['qz'], float(divergence_simple(slits=(ps['s1'], ps['s2']), distance=SLIT_DISTANCES,
                                                      use_sample=False))))
    idx, two = [], 0
    for qz in ref[:, 0]:
        k = np.nonzero(np.abs(red[:, 0] - qz) < 1e-7)[0]
        if len(k) > 1:
            dt = next(d for q, d in dts if np.any(np.abs(q - qz) < 1e-7))
            k = k[np.abs(red[k, 3] - dt) < 1e-12 * max(dt, 1e-30)]
            two += 1
        if len(k) != 1:
            raise RuntimeError('Qz %.5f: %d reductus points' % (qz, len(k)))
        idx.append(k[0])
    return red[np.array(idx)], two


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        import reductus
        from reductus.reflred import steps  # noqa: F401
    except ImportError:
        sys.exit('reductus is not installed in this environment (pip install reductus in a separate one)')
    warnings.filterwarnings('ignore', category=RuntimeWarning)
    scans = [int(s) for s in args.scans.split(',')]
    reader = reader_side(args.spec, scans)
    regs = regions(reader)
    print('reductus %s; scans %s; overlaps %s' % (getattr(reductus, '__version__', '?'), scans,
                                                  ', '.join('%s: Qz %.4f-%.4f' % r for r in regs)))
    for k in scans:
        ps = reader['per_scan'][k]
        print('  scan %d: %d points, absorber %d, S1 %.3f mm, S2 %.3f mm, Monc %.0f-%.0f' % (
            k, len(ps['qz']), ps['absorber'], ps['s1'], ps['s2'], ps['monitor'].min(), ps['monitor'].max()))

    summary = {'reductus': getattr(reductus, '__version__', '?'), 'scans': scans, 'regions': regs, 'scales': {},
               'normalise': {}, 'joins': {}}
    # scales: the reader's fitted factors (each scan on the first's) and the foils' nominal step
    first = scans[0]
    scales = {'foils': reader['foils']}
    for method in ('legacy', 'joint'):
        fs = reader['methods'][method]['factors']
        order = reader['methods'][method]['order']
        sc = {order[0]: (1.0, 0.0)}
        for j, k in enumerate(order[1:]):
            sc[k] = tuple(float(x) for x in fs[j])
        scales[method] = sc
    print('\nScale of each scan on scan %d (factor ± error):' % first)
    print('  %-6s %-24s %-24s %-24s' % ('scan', 'legacy fit', 'joint fit', 'foils, nominal'))
    for k in scans:
        print('  %-6d %-24s %-24s %-24s' % (k, *('%.5g ± %.2g' % scales[m][k] for m in ('legacy', 'joint', 'foils'))))
    summary['scales'] = {m: {str(k): v for k, v in s.items()} for m, s in scales.items()}

    # the normalisation stage
    alone = normalised_alone(reader)
    print('\nNormalisation alone (each scan before joins): reductus / reader')
    print('  %-6s %-14s %-30s %-30s' % ('scan', 'max |dR/R|', 'sigma ratio, legacy errors', 'sigma ratio, budget errors'))
    for k in scans:
        v, dv = alone[k]
        leg = reader['methods']['legacy']['per_scan'][k]
        bud = reader['methods']['joint']['per_scan'][k]
        dR = float(np.max(np.abs(v / leg[:, 1] - 1)))
        r1, r2 = dv / leg[:, 2], dv / bud[:, 2]
        summary['normalise'][str(k)] = dict(max_dR=dR, legacy=[float(np.median(r1)), float(r1.min()), float(r1.max())],
                                            budget=[float(np.median(r2)), float(r2.min()), float(r2.max())])
        print('  %-6d %-14.2e %-30s %-30s' % (k, dR, '%.3f (%.3f-%.3f)' % tuple(summary['normalise'][str(k)]['legacy']),
                                              '%.3f (%.3f-%.3f)' % tuple(summary['normalise'][str(k)]['budget'])))

    # the joins
    csv_rows = []
    worst = {}                          # case: the largest |ΔR|/σ_reader in an overlap, either slit mode
    cases = (('legacy', 'legacy', 'legacy'), ('joint', 'joint', 'joint'), ('foils', 'joint', 'foils'))
    for ignore in (False, True):
        tag = 'slits ignored' if ignore else 'slits as recorded'
        print('\nJoined curves, %s: reductus / reader at the reader\'s Qz' % tag)
        print('  %-8s %-9s %-4s %-12s %-12s %-28s %s' % ('case', 'region', 'n', 'med |dR/R|', 'max |dR/R|',
                                                        'sigma ratio median (min-max)', '|dR|/sigma_reader med / max'))
        for case, rmethod, scale in cases:
            ref = reader['methods'][rmethod]['patched']
            red_all = reductus_join(reader, scales[scale], ignore)
            red, two = match(ref, red_all, reader)
            st = stats(ref[:, 0], ref, red, regs)
            extra = len(red_all) - len(ref)
            summary['joins']['%s, %s' % (case, tag)] = dict(stats=st, reductus_points=len(red_all),
                                                           reader_points=len(ref), unmerged=two)
            for s in st:
                print('  %-8s %-9s %-4d %-12.2e %-12.2e %-28s %.2f / %.2f' % (
                    case, s['region'], s['n'], s['med_dR'], s['max_dR'],
                    '%.3f (%.3f-%.3f)' % (s['med_sig'], s['min_sig'], s['max_sig']), s['med_z'], s['max_z']))
                if s['region'] != 'outside':
                    worst[case] = max(worst.get(case, 0.0), s['max_z'])
            print('  %-8s reductus keeps %d points, the reader %d (%d more: overlap points the reader replaces '
                  'by its average); %d of the reader Qz have two unmerged reductus points (the earlier '
                  'scan compared)' % (case, len(red_all), len(ref), extra, two))
            for row_ref, row_red in zip(ref, red):
                csv_rows.append((tag, case, row_ref[0], row_ref[1], row_ref[2], row_red[1], row_red[2]))

    fitted = max(worst['legacy'], worst['joint'])
    summary['headline'] = dict(max_z_fitted=fitted, max_z_foils=worst['foils'])
    print("\nIn the overlaps, with the reader's fitted factors (legacy and joint), reductus and the reader differ "
          'by at most %.2f sigma of the reader (%s 1.8); scaled by the nominal foils instead, by up to %.2f sigma.'
          % (fitted, 'under' if fitted < 1.8 else 'NOT under', worst['foils']))
    print('Outside the overlaps R agrees to rounding by construction (both are N/M of the same counts): a check of '
          'the plumbing, not an independent agreement.')

    if args.out:
        os.makedirs(args.out, exist_ok=True)
        with open(os.path.join(args.out, 'points.csv'), 'w', encoding='utf-8') as f:
            f.write('slits,case,qz,R_reader,sigma_reader,R_reductus,sigma_reductus\n')
            for r in csv_rows:
                f.write('%s,%s,%.6g,%.8g,%.6g,%.8g,%.6g\n' % r)
        with open(os.path.join(args.out, 'summary.json'), 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=1)
        print('\nwrote points.csv and summary.json in %s' % args.out)
    return summary


if __name__ == '__main__':
    main()
