"""Many small least-squares fits, one by one, on threads, and on a pool of processes started once (#398's question).

    python tests/tools/bench_pool_vs_threads.py [N] [WORKERS]

Each fit is a Gaussian line on a quadratic background (110 channels, Poisson noise), the size of an MCA line fit,
with `scipy.optimize.least_squares`. Prints the times and whether the results are identical bit for bit. Measured
2026-12-03 on a 4-CPU Linux container: 1000 fits, 2.19 s one by one, 5.36 s on 4 threads (the GIL), 0.58 s on 4
warm processes (3.8 x), identical. A command-line helper, not a Tools-window item
(docs/notes/2026-12-03-compiled-code-and-processes.md).
"""
import time, sys
import numpy as np
from scipy.optimize import least_squares
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

X = np.linspace(8.1, 9.2, 110)

def model(p, x):
    return p[0] * np.exp(-0.5 * ((x - p[1]) / p[2]) ** 2) + p[3] + p[4] * (x - 8.6) + p[5] * (x - 8.6) ** 2

def fit(seed):
    rng = np.random.default_rng(seed)
    y = rng.poisson(model([1000.0, 8.64, 0.06, 50.0, 0.0, 0.0], X)).astype(float)
    w = 1.0 / np.sqrt(np.maximum(y, 1.0))
    r = least_squares(lambda p: (model(p, X) - y) * w, [800.0, 8.6, 0.05, 40.0, 0.0, 0.0])
    return r.x

if __name__ == '__main__':
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    W = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    fit(0)
    t = time.perf_counter(); serial = [fit(s) for s in range(N)]; ts = time.perf_counter() - t
    with ThreadPoolExecutor(W) as ex:
        t = time.perf_counter(); threaded = list(ex.map(fit, range(N))); tt = time.perf_counter() - t
    t = time.perf_counter()
    ex = ProcessPoolExecutor(W)
    list(ex.map(fit, range(8)))                     # started and warmed (imports done) once
    tstart = time.perf_counter() - t
    t = time.perf_counter(); pooled = list(ex.map(fit, range(N), chunksize=max(1, N // 32))); tp = time.perf_counter() - t
    ex.shutdown()
    same = all(np.array_equal(a, b) for a, b in zip(serial, pooled)) and all(np.array_equal(a, b) for a, b in zip(serial, threaded))
    print('%d fits: one by one %.2f s (%.2f ms each); %d threads %.2f s; %d warm processes %.2f s (started once in %.2f s)'
          % (N, ts, 1000 * ts / N, W, tt, W, tp, tstart))
    print('speed-up, warm processes: %.1f x; threads: %.1f x; results bit for bit the same: %s' % (ts / tp, ts / tt, same))
