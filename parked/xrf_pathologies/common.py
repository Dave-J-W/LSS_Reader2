"""Shared pieces for the pathology figures and the Larch tuning (prototypes, 2026-11-26; see HANDOFF.md)."""
import csv
import math
import os
import sys

import numpy as np


def _find_repo():
    """The repository: $LSS_REPO, else two folders up (parked/xrf_pathologies/ inside the clone), else a
    'repo' folder beside this one's parent (the owner's first PC kept it outside the clone)."""
    here = os.path.dirname(os.path.abspath(__file__))
    for c in (os.environ.get('LSS_REPO'), os.path.dirname(os.path.dirname(here)),
              os.path.join(os.path.dirname(os.path.dirname(here)), 'repo')):
        if c and os.path.exists(os.path.join(c, 'tests', 'tools', 'xrf_shootout.py')):
            return c
    raise SystemExit('cannot find the repository: set LSS_REPO')


REPO = _find_repo()
os.chdir(REPO)
for p in (REPO, os.path.join(REPO, 'tests'), os.path.join(REPO, 'tests', 'tools')):
    sys.path.insert(0, p)

import xrf_shootout as xs                       # noqa: E402
import xrf_shootout_figures as F                # noqa: E402

RUN = 'docs/studies/xrf_shootout/run'
CONDS = xs.conditions()
ORDER = [r['condition'] for r in csv.DictReader(open(os.path.join(RUN, 'conditions.csv'), encoding='utf-8'))]
K = {(r['condition'], r['method']): float(r['k']) for r in csv.DictReader(open(os.path.join(RUN, 'calibration.csv'),
                                                                               encoding='utf-8'))}
SCORES = {(r['condition'], r['method']): r for r in csv.DictReader(open(os.path.join(RUN, 'scores.csv'), encoding='utf-8'))}


def draws(name, reps):
    """The run's own series: (spec, truth, [counts of rep r]) with its seeds."""
    c = CONDS[name]
    ci = ORDER.index(name)
    spec = c.spectrum()
    truth = xs.mm.family_photons(spec, c.target)
    out = []
    for rep in reps:
        rng = np.random.default_rng([20261125, ci, rep])
        out.append([spec.draw(rng) for _ in range(c.series)])
    return c, spec, truth, out


def xeray_fit(cond, e, y):
    """xs.xeray for one spectrum, keeping the fitted curve: (area, err, x, curve, line, params)."""
    from scipy.optimize import least_squares
    lo, hi = cond.box_range()
    box = (e >= lo) & (e <= hi)
    x = e[box]
    step = float(np.median(np.diff(e)))
    yy = y[box]
    peak = cond.line
    base = np.mean([np.mean(yy[:5]), np.mean(yy[-5:])])
    rng = float(np.ptp(yy))
    lb = np.array([0.0, peak - 0.2, 0.0, -np.inf, float(np.min(yy))])
    ub = np.array([max(rng * 3, 1e-9), peak + 0.2, float(np.ptp(x)) / 2, np.inf,
                   max(float(np.mean(yy)), float(np.min(yy)) + 1e-9)])
    a0 = np.array([rng, peak, float(np.ptp(x)) / 6, 0.0, base])
    span = np.where(np.isfinite(ub - lb), ub - lb, 1.0)
    a0 = np.clip(a0, lb + 1e-9 * span, ub - 1e-9 * span)

    def f(a):
        return a[0] * np.exp(-((x - a[1]) / a[2]) ** 2 / 2) + a[3] * x + a[4] - yy
    a = least_squares(f, a0, bounds=(lb, ub), method='trf').x
    area = a[0] * a[2] * math.sqrt(2 * math.pi) / step
    curve = f(a) + yy
    line = a[3] * x + a[4]
    return float(area), float(math.sqrt(max(np.sum(yy), 1.0))), x, yy, curve, line, a, (lb, ub)


def score(est, err, truth):
    est, err = np.asarray(est, float), np.asarray(err, float)
    ok = np.isfinite(est)
    rel = est[ok] / truth - 1
    pull = (est[ok] - truth) / err[ok]
    return dict(n=int(ok.sum()), bias=float(rel.mean()), sd=float(rel.std(ddof=1)),
                pull_mean=float(pull.mean()), pull_sd=float(pull.std(ddof=1)), rel=rel, pull=pull)
