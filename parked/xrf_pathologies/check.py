"""Reproduce the committed XeRay and reader scores from the run's seeds."""
import sys
import numpy as np
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import common as C   # noqa: E402

for name in ('hard_14keV', 'br_14keV'):
    c, spec, truth, series = C.draws(name, range(100))
    for m in ('xeray', 'p1p2p3'):
        est, err = [], []
        for counts in series:
            r = C.xs.run_method(m, c, [spec] * c.series, counts)
            for v in r:
                est.append(np.nan if v is None else v[0] / C.K[(name, m)])
                err.append(np.nan if v is None else v[1] / C.K[(name, m)])
        s = C.score(est, err, truth)
        ref = C.SCORES[(name, m)]
        print('%-11s %-7s bias %+.4f (run %+.4f)  pull sd %.3f (run %.3f)  n %d' % (
            name, m, s['bias'], float(ref['bias']), s['pull_sd'], float(ref['pull_sd']), s['n']))
