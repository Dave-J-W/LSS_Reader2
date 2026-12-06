"""Wall-clock timing of the MCA spectra panel (views.spectra, #475) at 100 and 1000 spectra, against the matplotlib
drawing it replaced (mplwidget.errorbars, 'o-', a legend entry each), on synthetic 2048-channel spectra.

Not a pass/fail test: it writes its section of docs/timings.md (or of the file in LSS_BENCH_OUT), between the
marks ``<!-- bench:mca-spectra -->`` (tests/benchout.py). Run with

    pytest -m bench -n0 -s tests/test_bench_mca_spectra.py

Each step is timed from the call until the view has painted (``repaint`` of the viewport: pyqtgraph builds its
paths at paint)."""
import os
import platform
import time

import numpy as np
import pytest

import benchout
import spectrapix as sx
from views import spectra as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get('LSS_BENCH_OUT', os.path.join(ROOT, 'docs', 'timings.md'))
SIZE = (3022, 600)                     # the tab's width on the owner's screen (#475's table: 3022 px)

pytestmark = [pytest.mark.gui, pytest.mark.bench]


def _timed(fn):
    t = time.perf_counter()
    fn()
    return time.perf_counter() - t


def _mpl(sp, logy):
    """The matplotlib drawing of before #475: errorbars 'o-' per spectrum, a legend, an Agg draw."""
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    import mplwidget
    fig = Figure(figsize=(SIZE[0] / 100.0, SIZE[1] / 100.0), dpi=100)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    for s in sp:
        mplwidget.errorbars(ax, s['x'], s['y'], s['e'], fmt='o-', label=s['label'])
    if logy:
        ax.set_yscale('log')
    ax.legend(loc=1)
    fig.canvas.draw()


def test_mca_spectra_timings(qapp, recorder):
    rows = []
    for n in (100, 1000):
        p = S.SpectraPanel()                   # a fresh panel for each n: its build makes every item (#475's review)
        host = sx.host(qapp, p, size=SIZE)
        paint = p.glw.viewport().repaint
        a, b = sx.spectra(n, seed=1), sx.spectra(n, seed=2)
        plot = dict(spectra=a, legend=True, title='Fluorescence Spectrum', xlabel='Energy (eV)', ylabel='Intensity')
        paint()
        rows.append(('%d spectra: build and paint' % n, _timed(lambda: (p.show_plot(plot), paint())),
                     'markers and full legend' if n <= S.DETAIL_MAX else '1 px lines, legend collapsed'))
        rows.append(('%d spectra: repaint' % n, _timed(paint), ''))
        rows.append(('%d spectra: selection change (other spectra)' % n,
                     _timed(lambda: (p.show_plot(dict(plot, spectra=b)), paint())), 'pool items reused'))
        rows.append(('%d spectra: log y on' % n,
                     _timed(lambda: (p.show_plot(dict(plot, spectra=b, logy=True), view='keep'), paint())), ''))
        p.user_zoom(((4000.0, 8000.0), tuple(p.view_range()[1])), 'box')
        rows.append(('%d spectra: zoom' % n,
                     _timed(lambda: (p.user_zoom(((5000.0, 7000.0), tuple(p.view_range()[1])), 'box'), paint())),
                     ''))
        rows.append(('%d spectra, matplotlib before #475: replot' % n, _timed(lambda: _mpl(a, False)),
                     "'o-' and a legend entry each"))
        rows.append(('%d spectra, matplotlib before #475: replot, log y' % n, _timed(lambda: _mpl(a, True)), ''))
        host.close()
        host.deleteLater()
    lines = ['## The MCA spectra panel (#475)', '',
             'Written by `pytest -m bench -n0 tests/test_bench_mca_spectra.py`. Synthetic 2048-channel spectra '
             '(about 74 %% of the channels zero), a %d x %d px view, offscreen Qt, %s, Python %s. Single run.'
             % (SIZE[0], SIZE[1], platform.machine(), platform.python_version()), '',
             '| Step | Seconds | Note |', '|---|---|---|']
    lines += ['| %s | %.2f | %s |' % r for r in rows]
    benchout.write_section(OUT, 'mca-spectra', lines)
    print('\n'.join(lines))
    assert recorder.exceptions == []
