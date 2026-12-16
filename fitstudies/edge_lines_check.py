"""La L at the box's edge (#365), measured in Fit lines itself: the line family's lines just beyond
the box fitted as peaks of their own (``lss_core.fitcore.fluorescence.fit_line_series``' ``family`` and ``beam_kev``;
``fluorescence.edge_lines``), against Fit lines without them, on the public real blanks only.

    python -m fitstudies.edge_lines_check [--reps 20] [--jobs 8] [--blanks E6.1-d] [--lines 'La L']

Run from the repository root, in the fitting environment. Per condition (blank | line | counts in the box | line
level), ``--reps`` series of 10 drawn as the blanks run draws them (seeds ``[xrf_blanks.SEED, 13, condition index,
rep]``), each fitted both ways with the escapes stripped (Fit lines' default). The truth is the line family's
photons times each way's own factor on the condition's clean twin (noise-free, a flat count; the free-width fit's
where the sum's line is used, the fallback's where the series falls back), as in LSS_Reader2's
``tests/tools/xrf_escape_limits.py``. Printed: per condition and way, the series that fell back, the median relative
error of the series' mean readings, and the pulls' mean and SD (every spectrum; the width's error added in
quadrature where the width was fitted).
"""
import argparse
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')

import numpy as np  # noqa: E402

LEVELS = (1.0, 3.0)
COUNTS = (1000, 3000)


def _ways(bc):
    """{way: fit_line_series keywords}: without the family's edge lines, and with them."""
    return {'without': {}, 'with': dict(family=bc.cond.target, beam_kev=bc.cond.beam.energy)}


def options(bc):
    """Fit lines' options on the condition: one line, the box of ±2 line widths."""
    from lss_core.fitcore import peaks
    return peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(bc.cond.line,),
                            x_range=bc.cond.box_range())


def factors(bc, kw):
    """(the sum's line's, the fallback's) area per photon on the condition's clean twin, each as Fit lines reads
    the twin that way (``kw``): the free-width fit without the check, and the fallback, forced by making the check
    (``credible_line``) refuse the sum's line for that one call."""
    from fitstudies import xrf_shootout as xs
    from lss_core.fitcore import fluorescence as fluo
    tw = bc.cond.twin().spectrum()
    twin = [xs._normalise(tw.expected.copy(), tw.calib) for _ in range(3)]
    o, noise = options(bc), bc.cond.detector.noise
    b = fluo.fit_line_series(twin, o, noise_kev=noise, credible=False, limits_when_refused=False, noise_set=True,
                             **kw)
    keep = fluo.credible_line
    fluo.credible_line = lambda *a, **k: 'forced (the clean twin\'s fallback factor)'
    try:
        f = fluo.fit_line_series(twin, o, noise_kev=noise, limits_when_refused=False, noise_set=True, **kw)
    finally:
        fluo.credible_line = keep
    assert f['fallback'] and b['each']
    return (b['each'][0].peaks[b['j']].area / xs.TWIN_PHOTONS, f['each'][0].peaks[f['j']].area / xs.TWIN_PHOTONS)


def run_condition(args):
    name, reps = args
    import warnings
    warnings.filterwarnings('ignore')
    from fitstudies import xrf_blanks as xb, xrf_shootout as xs
    from lss_core.fitcore import fluorescence as fluo
    bc = xb.design((name.split('|')[0],))[name]
    spec = bc.spectra()
    photons = xb.mm.family_photons(spec, bc.cond.target) if bc.photons > 0 else 0.0
    o, noise = options(bc), bc.cond.detector.noise
    rows = []
    for way, kw in _ways(bc).items():
        k_fit, k_fb = factors(bc, kw)
        for rep in range(reps):
            rng = np.random.default_rng([xb.SEED, 13, xb.condition_index(name), rep])
            data = [xs._normalise(bc.draw(spec, rng), spec.calib) for _ in range(bc.cond.series)]
            b = fluo.fit_line_series(data, o, noise_kev=noise, limits_when_refused=False, **kw)
            fell = bool(b['fallback'])
            truth = (k_fb if fell else k_fit) * photons
            we = b.get('width_err') or [0.0] * len(b['each'])
            a = [r.peaks[b['j']].area for r in b['each']]
            p = [(v - truth) / math.hypot(r.peaks[b['j']].area_err, w) for v, r, w in zip(a, b['each'], we)]
            rows.append(dict(name=name, way=way, rep=rep, fallback=fell, rel=float(np.mean(a) / truth - 1),
                             pulls=p, edges=b.get('edge_lines', []), fwhm=b['ref'].peaks[b['j']].fwhm))
    return rows


def summary(rows):
    """{(name, way): (series, fallbacks, median rel, pull mean, pull SD, edge lines)}."""
    out = {}
    for key in dict.fromkeys((r['name'], r['way']) for r in rows):
        rs = [r for r in rows if (r['name'], r['way']) == key]
        p = np.concatenate([r['pulls'] for r in rs])
        out[key] = (len(rs), sum(r['fallback'] for r in rs), float(np.median([r['rel'] for r in rs])),
                    float(np.mean(p)), float(np.std(p)), rs[0]['edges'])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--reps', type=int, default=20)
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--blanks', default='E6.1-a,E6.1-b,E6.1-c,E6.1-d')
    ap.add_argument('--lines', default='La L')
    a = ap.parse_args(argv)
    names = ['%s|%s|%d|%g' % (b, t, n, q) for b in a.blanks.split(',') for t in a.lines.split(',')
             for n in COUNTS for q in LEVELS]
    with ProcessPoolExecutor(a.jobs) as ex:
        rows = [r for got in ex.map(run_condition, [(n, a.reps) for n in names]) for r in got]
    s = summary(rows)
    print('| condition | way | series | fell back | median rel. error | pull mean | pull SD | edge lines (keV) |')
    print('|---|---|---|---|---|---|---|---|')
    for (name, way), v in s.items():
        print('| %s | %s | %d | %d | %+.1f %% | %+.2f | %.2f | %s |' % ((name, way, v[0], v[1], 100 * v[2], v[3], v[4],
                                                                       ', '.join('%.3f' % e for e in v[5]) or '-')))
    sys.stdout.flush()


if __name__ == '__main__':
    main()
