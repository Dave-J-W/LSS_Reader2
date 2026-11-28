"""Does χ² flag XeRay's bad fits? Every spectrum of the 40 synthetic conditions (the run's own seeds):
XeRay's fit and the reader's (Poisson fit + fixed width + escapes removed), each with a Poisson χ² in
the line window, Σ (counts − model)² / model. Writes chi2_rows.csv (one row per spectrum)."""
import csv
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def dev(y, mu):
    """Poisson deviance, 2 Σ [y ln(y/μ) − (y − μ)]: the misfit measure for counts. Unlike Pearson's
    Σ (y − μ)²/μ it does not blow up where the model is near 0 and a channel holds a count."""
    y = np.asarray(y, float)
    t = np.where(y > 0, y * np.log(np.where(y > 0, y, 1.0) / mu), 0.0)
    return float(2 * np.sum(t - (y - mu)))


def one(name):
    import common as C
    import xrf_walkthrough as W
    C.xs._quiet()
    c, spec, truth, series = C.draws(name, range(100))
    e = spec.energy
    lo, hi = c.box_range()
    rows = []
    kx = C.K[(name, 'xeray')]
    kr = C.K[(name, 'p1p2p3')]
    for rep, counts in enumerate(series):
        try:
            xx, data, ref, each = W._reader_fit('p1p2p3', c, spec, counts)
        except Exception:
            each = []
        step = None
        for j, y in enumerate(counts):
            y = y.astype(float)
            area, err, x, yy, curve, base, a, _ = C.xeray_fit(c, e, y)
            mu = np.maximum(curve, 1e-3)
            chx = dev(yy, mu)
            pear = float(np.sum((yy - mu) ** 2 / mu))
            n = len(yy)
            row = dict(condition=name, rep=rep, spectrum=j, truth=truth, n=n,
                       xeray=area / kx, xeray_err=err / kx, xeray_chi2=chx, xeray_pearson=pear, xeray_dof=n - 5)
            if each:
                r = each[j]
                s2 = (xx >= lo) & (xx <= hi)
                mr = np.maximum(r.model(xx)[s2] * C.xs.SCALE, 1e-3)
                yr = data[j][s2, 1] * C.xs.SCALE           # escapes removed: what the reader fitted
                step = float(np.median(np.abs(np.diff(xx))))
                row.update(reader=r.peaks[0].area / step * C.xs.SCALE / kr,
                           reader_err=r.peaks[0].area_err / step * C.xs.SCALE / kr,
                           reader_chi2=dev(yr, mr), reader_pearson=float(np.sum((yr - mr) ** 2 / mr)),
                           reader_dof=int(s2.sum()) - 4)
            rows.append(row)
    return rows


if __name__ == '__main__':
    import common as C
    names = list(C.ORDER)
    out = []
    with ProcessPoolExecutor(14) as ex:
        for rows in ex.map(one, names):
            out += rows
            print(rows[0]['condition'], len(rows), flush=True)
    keys = []
    for r in out:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(os.path.join(HERE, 'out', 'chi2_rows.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in out:
            w.writerow({k: ('%.6g' % v if isinstance(v, float) else v) for k, v in r.items()})
    print('rows', len(out))
