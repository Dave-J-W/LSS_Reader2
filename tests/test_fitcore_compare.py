"""fitcore's compare (#636 C2: presets compared on one scan, for the compare view that replaces the Alternative fits
tab) as the reader vendors it: ``lss_core.fitcore.compare`` running on the reader's own progress and Cancelled
(``lss_core/fitcore/_deps.py``). fitbench's tests/test_presets_compare.py tests the statistics; these check that the
reader's copy runs, gives each preset's own fit bit for bit, and stops on the reader's Progress without raising.
A synthetic seven-element series (a Gaussian line on a straight background, Poisson counts)."""
import math

import numpy as np

from lss_core.fitcore import compare as C
from lss_core.fitcore import peaks
from lss_core.fitcore import presets as P
from lss_core.fitcore.elements import fit_elements

X = np.round(np.arange(4.500, 5.5001, 0.010), 4)
SHIFTS = np.array([-5.0, 3.0, 6.0, 0.0, -4.0, -2.0, 4.0]) * 1e-3
WIDTHS = np.array([0.166, 0.158, 0.161, 0.168, 0.160, 0.163, 0.157])
SHARES = np.array([0.18, 0.12, 0.10, 0.16, 0.16, 0.12, 0.16])
OPT = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1, x_range=(4.5, 5.5),
                       centres=(5.0,))


def _series(n=4, seed=2, area=60000.0):
    """n points of the seven elements and their sum, the line's area rising from 0.3 to 1.3 of ``area``."""
    rng = np.random.default_rng(seed)
    spectra = [[] for _ in SHARES]
    total = []
    for k in range(n):
        a = area * (0.3 + k / n)
        ys, vs = 0.0, 0.0
        for e, (sh, dc, w) in enumerate(zip(SHARES, SHIFTS, WIDTHS)):
            s = w / math.sqrt(8 * math.log(2))
            line = np.exp(-0.5 * ((X - 5.0 - dc) / s) ** 2) / (s * math.sqrt(2 * math.pi))
            c = rng.poisson(sh * a * 0.010 * line + sh * (40.0 - 10.0 * (X - 5.0) / 0.5)).astype(float)
            y, sd = c / 1e5, np.sqrt(np.maximum(c, 1.0)) / 1e5
            spectra[e].append(np.column_stack([X, y, sd]))
            ys, vs = ys + y, vs + sd ** 2
        total.append(np.column_stack([X, ys, np.sqrt(vs)]))
    return spectra, total


def _preset(pid):
    p = P.built_in(pid)
    p['sum']['escape'] = 'none'                   # the synthetic series have no escape
    return p


def test_each_row_is_its_presets_own_fit_on_the_readers_copy():
    sp, tot = _series()
    presets = [_preset('gauss'), _preset('tail')]
    c = C.compare(presets, tot, elements=sp, line_options=OPT)
    assert [r.failed for r in c.rows] == ['', ''] and not c.stopped
    for p, r in zip(presets, c.rows):
        alone = fit_elements(sp, tot, P.to_options(p, OPT).elements)
        assert np.array_equal(r.areas, [q['area'] for q in alone.combined])
        assert np.array_equal(r.errors, [q['area_err'] for q in alone.combined])
        assert len(r.fit.fitted['total']) == len(tot) and r.fit.scale is not None
    assert c.recommended in ('gauss', 'tail') and c.reason
    assert set(c.points) == {'gauss', 'tail'} and c.unranked == {}


def test_stop_on_the_readers_progress_lists_every_preset_stopped():
    from lss_core.progress import Progress
    sp, tot = _series(n=2)
    prog = Progress()
    prog.cancel()
    c = C.compare([_preset('gauss'), _preset('tail')], tot, elements=sp, line_options=OPT, progress=prog)
    assert c.stopped and [r.failed for r in c.rows] == ['stopped', 'stopped']
    assert c.recommended is None and c.reason == 'no preset gave a fit'
