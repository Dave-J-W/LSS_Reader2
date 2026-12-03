"""The covariance example of the error contributions window's "Between scans" tab (#375): a synthetic reflectivity
of four scans (bare water, known truth) patched with ``between_scans=True``, the sample moved sideways before the
third scan only. Writes the two parts of the scale factors' covariance Σ (the patch's own, 'stitch', and the
between-scan term) as CSV, with each join's Qz, minutes, move and step error.

    python tests/tools/between_scans_example.py [--out DIR]   (default docs/studies/excess_remedy_real/joins)
"""
import argparse
import csv
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, os.path.dirname(HERE)]

import synth  # noqa: E402,F401  (puts the synthetic package on the path)
from lss_core.experiment import Experiment  # noqa: E402
from synthetic import xrr, xrr_images as xi, xrr_scans as xs  # noqa: E402

PLAN = [(0.015, 0.06, 0.0025), (0.05, 0.15, 0.005), (0.13, 0.28, 0.005), (0.26, 0.45, 0.01)]
SAMPLE_X = (0.0, 0.0, 2.0, 2.0)       # mm: moved 2 mm before the third scan (the median move of the real joins)


def make(tmp):
    d = xs.measure(xrr.bare_water(), xs.chain_plan(PLAN, overlap=3, seconds=25.0), seed=5)
    exp = Experiment(xi.render(d, tmp, 'xrr'))
    ks = sorted(exp.scans)
    for i, (k, x) in enumerate(zip(ks, SAMPLE_X)):     # the synthetic scans share one #D: 10 minutes apart here
        exp.scans[k].parameters.update(Sample_X=x, Tilt=0.0, Date='Sat Nov 14 12:%02d:00 2026' % (10 * i))
    r = exp.reflectivity(ks, errors='budget', between_scans=True)
    ref, _ = r.covariance()
    term = ref.optional_terms[0]
    return r, ref, term


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--out', default=os.path.join(ROOT, 'docs', 'studies', 'excess_remedy_real', 'joins'))
    a = ap.parse_args(argv)
    with tempfile.TemporaryDirectory() as tmp:
        r, ref, term = make(tmp)
    stitch = ref.Sigma - term['cov']
    K = len(ref.labels)
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, 'covariance_example.csv')
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['# a synthetic 4-scan reflectivity, between_scans=True, the sample moved before the third scan '
                    '(tests/tools/between_scans_example.py); Sigma in (ln units)^2'])
        w.writerow(['kind', 'i', 'j', 'value', 'label', 'q_lo', 'minutes', 'moved', 'step'])
        for j in range(K - 1):
            w.writerow(['join', j, j + 1, '', ref.labels[j + 1],
                        '%.4f' % float(r.per_scan[r.order[j + 1]][:, 0].min()),
                        '' if r.settings['join_minutes'][j] is None else '%.3f' % r.settings['join_minutes'][j],
                        r.settings['join_moved'][j], '%.4f' % r.settings['step_terms'].get(j, 0.0)])
        for name, M in (('stitch', stitch), ('between_scan', term['cov'])):
            for i in range(K):
                for j in range(K):
                    w.writerow([name, i, j, '%.6e' % M[i, j], ref.labels[i], '', '', '', ''])
    print(path)
    return path


if __name__ == '__main__':
    main()
