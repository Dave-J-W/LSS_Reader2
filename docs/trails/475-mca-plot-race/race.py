"""A like-for-like race of the MCA spectra plot (owner, 2026-12-09: "Run the fair race. Pyqtgraph looks ugly").

Candidates, each in a fresh process (pyqtgraph's antialias option is global):
  A  views.spectra.SpectraPanel as shipped (#475): pyqtgraph, antialiasing off (pyqtgraph's default)
  B  the same panel with pg.setConfigOptions(antialias=True)
  C  matplotlib in the window's own Qt canvas (mplwidget.MplCanvas), tuned with the panel's rules: up to 20
     spectra 'o-' with error bars and a legend entry each (as before #475); above 20, 1 px lines, no markers,
     the legend collapsed to first / ... N more / last. Error bars as mplwidget.errorbars (one bar path each).
  D  the old canvas as before #475 ('o-' and a legend entry for every spectrum): context only
  E  the panel antialiased, every line and marker edge 1 px wide (B's 2 px antialiased lines took minutes)
Steps, each timed from the call until painted (a synchronous repaint): build (first drawing), repaint, selection
change (other spectra), log y on, zoom (x to 5000-7000 eV).

Usage (from the repository root):  python race.py worker <cand> <n>    -> one JSON line
                                    python race.py drive <reps> <out.csv> [candidates, default ABC]
                                    python race.py picture <cand> <n> <png> [zoom]
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.getcwd())          # the repository root: views, mplwidget
SIZE = (3022, 600)              # the tab's width on the owner's screen (tests/test_bench_mca_spectra.py)
NS = (1, 20, 100, 300, 1000)
DETAIL_MAX = 20


def _spectra(n, seed):
    sys.path.insert(0, os.path.join(os.getcwd(), 'tests'))
    import spectrapix as sx
    return sx.spectra(n, seed=seed)


def _mpl_draw(canvas, sp, logy, tuned):
    import matplotlib.lines as mlines
    import mplwidget
    fig = canvas.figure
    ax = canvas.ax
    ax.clear()
    detail = len(sp) <= DETAIL_MAX or not tuned
    first = None
    for k, s in enumerate(sp):
        line, bars = mplwidget.errorbars(ax, s['x'], s['y'], s['e'], fmt='o-' if detail else '-',
                                         label=s['label'] if detail else None)
        if not detail:
            line.set_linewidth(0.72)
            bars.set_linewidth(0.72)
        if k == 0:
            first = line
    if logy:
        ax.set_yscale('log')
    ax.set_xlabel('Energy (eV)')
    ax.set_ylabel('Intensity')
    ax.set_title('Fluorescence Spectrum')
    ax.autoscale(tight=True)
    if detail:
        ax.legend(loc=1, frameon=False)
    else:
        lines = ax.get_lines()
        last = lines[-2]                      # the last spectrum's data line (its bars come after it)
        dummy = mlines.Line2D([], [], color='none')
        ax.legend([first, dummy, last], [sp[0]['label'], '... %d more' % (len(sp) - 2), sp[-1]['label']],
                  loc=1, frameon=False)
    canvas.draw()
    canvas.repaint()


def _antialias(cand):
    """B: pyqtgraph's antialiasing on. E: on, with every line and marker edge 1 px wide: antialiased lines wider
    than 1 px took 9 s for log y on at one spectrum (probe.py: aa-wide 9.06 s, aa-thin 0.010 s)."""
    import pyqtgraph as pg
    if cand in ('B', 'E'):
        pg.setConfigOptions(antialias=True)
    if cand == 'E':
        from views import spectra as S
        S.LINE_PT = S.THIN_PT
        S.EDGE_PT = S.THIN_PT


def worker(cand, n):
    os.environ.setdefault('QT_QPA_PLATFORM', 'windows')
    from PyQt5 import QtWidgets
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    a, b = _spectra(n, 1), _spectra(n, 2)
    out = {}

    def timed(key, fn):
        t = time.perf_counter()
        fn()
        out[key] = time.perf_counter() - t

    host = QtWidgets.QWidget()
    lay = QtWidgets.QVBoxLayout(host)
    host.resize(*SIZE)
    if cand in ('A', 'B', 'E'):
        _antialias(cand)
        from views import spectra as S
        p = S.SpectraPanel()
        lay.addWidget(p)
        host.show()
        for _ in range(5):
            app.processEvents()
        paint = p.glw.viewport().repaint
        plot = dict(spectra=a, legend=True, title='Fluorescence Spectrum', xlabel='Energy (eV)', ylabel='Intensity')
        paint()
        timed('build', lambda: (p.show_plot(plot), paint()))
        timed('repaint', paint)
        timed('selection', lambda: (p.show_plot(dict(plot, spectra=b)), paint()))
        timed('log_on', lambda: (p.show_plot(dict(plot, spectra=b, logy=True), view='keep'), paint()))
        p.user_zoom(((4000.0, 8000.0), tuple(p.view_range()[1])), 'box')
        paint()
        timed('zoom', lambda: (p.user_zoom(((5000.0, 7000.0), tuple(p.view_range()[1])), 'box'), paint()))
    else:
        import mplwidget
        c = mplwidget.MplCanvas()
        lay.addWidget(c)
        host.show()
        for _ in range(5):
            app.processEvents()
        tuned = cand == 'C'
        c.draw()
        c.repaint()
        timed('build', lambda: _mpl_draw(c, a, False, tuned))
        timed('repaint', c.repaint)
        timed('selection', lambda: _mpl_draw(c, b, False, tuned))

        def logon():
            c.ax.set_yscale('log')
            c.draw()
            c.repaint()
        timed('log_on', logon)
        c.ax.set_xlim(4000.0, 8000.0)
        c.draw()
        c.repaint()

        def zoom():
            c.ax.set_xlim(5000.0, 7000.0)
            c.draw()
            c.repaint()
        timed('zoom', zoom)
    host.close()
    print(json.dumps(dict(cand=cand, n=n, **out)))


def drive(reps, csv, cands='ABC'):
    rows = []
    cands = list(cands)
    for r in range(reps):
        for n in NS:
            order = cands[r % len(cands):] + cands[:r % len(cands)]      # rotate who goes first
            if 'D' not in cands and set(cands) == set('ABC') and (r < 2 or n <= 100):
                order = order + ['D']                       # the old canvas: context, fewer runs at 300 and 1000
            for cand in order:
                res = subprocess.run([sys.executable, __file__, 'worker', cand, str(n)], capture_output=True,
                                     text=True, timeout=600)
                line = [l for l in res.stdout.splitlines() if l.startswith('{')]
                if not line:
                    print('FAILED', cand, n, res.stderr[-800:], flush=True)
                    continue
                d = json.loads(line[-1])
                d['rep'] = r
                rows.append(d)
                print('rep %d n %4d %s  build %.3f  repaint %.3f  selection %.3f  log %.3f  zoom %.3f'
                      % (r, n, cand, d['build'], d['repaint'], d['selection'], d['log_on'], d['zoom']), flush=True)
    keys = ['cand', 'n', 'rep', 'build', 'repaint', 'selection', 'log_on', 'zoom']
    with open(csv, 'w') as f:
        f.write(','.join(keys) + '\n')
        for d in rows:
            f.write(','.join(str(d[k]) for k in keys) + '\n')


def picture(cand, n, png, zoom=None):
    os.environ.setdefault('QT_QPA_PLATFORM', 'windows')
    from PyQt5 import QtWidgets
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    sp = _spectra(n, 1)
    host = QtWidgets.QWidget()
    lay = QtWidgets.QVBoxLayout(host)
    lay.setContentsMargins(0, 0, 0, 0)
    host.resize(1500, 480)
    if cand in ('A', 'B', 'E'):
        _antialias(cand)
        from views import spectra as S
        p = S.SpectraPanel()
        lay.addWidget(p)
        host.show()
        for _ in range(5):
            app.processEvents()
        p.show_plot(dict(spectra=sp, legend=True, title='Fluorescence Spectrum', xlabel='Energy (eV)',
                         ylabel='Intensity'))
        if zoom:
            lo, hi = (float(v) for v in zoom.split(':'))
            p.user_zoom(((lo, hi), tuple(p.view_range()[1])), 'box')
        for _ in range(5):
            app.processEvents()
        w = p.glw
    else:
        import mplwidget
        c = mplwidget.MplCanvas()
        lay.addWidget(c)
        host.show()
        for _ in range(5):
            app.processEvents()
        _mpl_draw(c, sp, False, cand == 'C')
        if zoom:
            lo, hi = (float(v) for v in zoom.split(':'))
            c.ax.set_xlim(lo, hi)
            c.draw()
        for _ in range(5):
            app.processEvents()
        w = c
    w.grab().save(png)
    host.close()


if __name__ == '__main__':
    what = sys.argv[1]
    if what == 'worker':
        worker(sys.argv[2], int(sys.argv[3]))
    elif what == 'drive':
        drive(int(sys.argv[2]), sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else 'ABC')
    elif what == 'picture':
        picture(sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5] if len(sys.argv) > 5 else None)
