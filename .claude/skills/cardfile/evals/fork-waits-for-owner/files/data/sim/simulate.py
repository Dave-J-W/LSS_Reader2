"""Simulate spectra: a Gaussian peak on a quadratic background, Poisson noise.

    python data/sim/simulate.py --n 1000 --out data/sim/spectra.csv
"""
import argparse, numpy as np
ap = argparse.ArgumentParser(); ap.add_argument('--n', type=int, default=100); ap.add_argument('--out', default='spectra.csv')
a = ap.parse_args()
rng = np.random.default_rng(0)
e = np.linspace(5.6, 7.4, 91)
rows = []
for i in range(a.n):
    lam = 30 + 10 * (e - 6.5) + 8 * (e - 6.5) ** 2 + 900 * np.exp(-0.5 * ((e - 6.4) / 0.075) ** 2)
    rows.append(rng.poisson(lam))
np.savetxt(a.out, np.array(rows), delimiter=',', fmt='%d')
