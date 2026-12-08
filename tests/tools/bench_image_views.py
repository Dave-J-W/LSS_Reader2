"""Draw times of the reader's image views (#465 plan 2): one step of each view, timed in one checkout. Not a Tools-
window item (a helper of the command line). The table of docs/notes/2026-12-07-other-views-on-the-panel.md was made
with it.

    git worktree add ../before <commit>                 # the code to compare with
    python tests/tools/bench_image_views.py --repo ../before --out before.json
    python tests/tools/bench_image_views.py --out after.json
    python tests/tools/bench_image_views.py --views gid --out after_gid.json

A step is the view's own redraw entry point, then the events and a ``grab()`` of the view's widget (a
GraphicsView's ``repaint()`` does not paint its scene: the pyqtgraph skill), offscreen, the main window resized to
1600 x 1000 (offscreen gives its minimum width). Each row is the median of ``--n`` steps (20) after 2 warm-up steps;
the minimum and maximum are kept too. Views (``--views``, default all): ``error`` (the error window's example frame,
NX scans 6-9), ``gisaxs`` (Show GISAXS and a colour-map change, NX scan 11 frame 0), ``roi`` (the Pilatus tab's ROI
close-up, two frames of NX scan 6 alternating), ``gid`` (the GID patched result of NX 11 + 12: ``pilGIDPlot`` and a
colour-map change), ``burn`` (the GID tab's burn frames, on a synthetic GID burn: NX school has none) and ``movie``
(the Experiment layout's frames movie, frames 1 and 2 of NX's first series). The checkout's own entry points are
called, so the same script times code before and after a change. Everything it writes goes to a temporary folder;
nothing is written beside the data.
"""
import argparse
import json
import os
import statistics
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VIEWS = ('error', 'gisaxs', 'roi', 'gid', 'burn', 'movie')
WARM = 2


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--repo', default=ROOT, help='the checkout timed (default: this one)')
    ap.add_argument('--out', default='', help='write the results here as JSON')
    ap.add_argument('--views', nargs='*', default=list(VIEWS), choices=VIEWS)
    ap.add_argument('--n', type=int, default=20, help='steps timed per row (after 2 warm-up steps)')
    a = ap.parse_args(argv)
    res = run(os.path.abspath(a.repo), set(a.views), a.n)
    if a.out:
        with open(a.out, 'w') as f:
            json.dump(res, f, indent=1)
    for k, v in res.items():
        if not k.startswith('_'):
            print('%-42s %s' % (k, '%.1f ms (%.1f-%.1f)' % (v['median_ms'], v['min_ms'], v['max_ms'])
                                 if 'median_ms' in v else v.get('error')))
    os._exit(0)                      # the windows are left to the process's end


def run(repo, views, n):
    os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    os.environ['MPLBACKEND'] = 'Agg'
    tmp = tempfile.mkdtemp(prefix='bench_image_views_')
    env = dict(LSS_READER_LOG_DIR='logs', LSS_READER_DISK_CACHE='cache', LSS_READER_LAYOUT_OUT='layout')
    for k, d in env.items():
        os.makedirs(os.path.join(tmp, d), exist_ok=True)
        os.environ[k] = os.path.join(tmp, d)
    os.makedirs(os.path.join(tmp, 'out'), exist_ok=True)
    os.environ.update(LSS_READER_SELECTION_DELAY_MS='0', LSS_READER_LOCK_AT_OPEN='0', LSS_READER_PROCESSES='0',
                      LSS_READER_LIVE_AT_OPEN='0', LSS_READER_GID_AUTO_BURN='0', LSS_READER_RAM_CACHE_MB='512',
                      LSS_READER_PREFS=os.path.join(tmp, 'preferences.json'))
    sys.path.insert(0, repo)
    sys.path.insert(0, os.path.join(repo, 'tests'))
    os.chdir(repo)                   # the .ui files and icons are found from the checkout's root
    from PyQt5 import QtWidgets
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(['bench'])
    QtWidgets.QMessageBox.exec_ = QtWidgets.QMessageBox.exec = lambda self, *a, **k: QtWidgets.QMessageBox.Ok
    for name in ('question', 'information', 'warning', 'critical', 'about'):
        setattr(QtWidgets.QMessageBox, name, staticmethod(lambda *a, **k: QtWidgets.QMessageBox.No))
    QtWidgets.QDialog.exec_ = QtWidgets.QDialog.exec = lambda self, *a, **k: 0
    import mainwindow
    import sweep
    nx = os.path.join(repo, 'sample_data', 'NX_school', '2026sep', '20260923')
    out = {}

    def events(k=3):
        for _ in range(k):
            app.processEvents()

    def timed(name, step, target, note=''):
        ts = []
        try:
            for i in range(WARM + n):
                t0 = time.perf_counter()
                step(i)
                app.processEvents()
                target.grab()
                app.processEvents()
                ts.append(time.perf_counter() - t0)
            ts = ts[WARM:]
            out[name] = dict(median_ms=1000 * statistics.median(ts), min_ms=1000 * min(ts),
                             max_ms=1000 * max(ts), n=len(ts), note=note, size=[target.width(), target.height()])
        except Exception as e:  # noqa: BLE001 (a view a checkout lacks is said, not raised)
            out[name] = dict(error='%s: %s' % (type(e).__name__, e))
        print(name, out[name].get('median_ms', out[name].get('error')), flush=True)

    def window():
        w = mainwindow.MainWindow()
        w.directory = os.path.join(tmp, 'out')
        w.prefs['auto_save'] = False
        w.resize(1600, 1000)
        w.show()
        events()
        return w

    def open_nx(w):
        w.openSpecFile(fname=nx)
        w.directory = os.path.join(tmp, 'out')
        w.prefs['auto_save'] = False
        events()

    def colour_maps(w):
        cm = w.ui.pilCMapComboBox
        return cm, [cm.findText('viridis'), cm.findText('jet')]

    w = window()
    if 'error' in views:
        w.actionErrorContributions.trigger()
        events()
        page = w.errorWindow.reflectivity
        args, real = {}, type(page).draw_frame

        def spy(self, exp, scans):
            args['a'] = (exp, scans)
            return real(self, exp, scans)
        type(page).draw_frame = spy
        page.refresh()
        events()
        type(page).draw_frame = real
        if 'a' in args:
            timed('error window frame', lambda i: page.draw_frame(*args['a']), page.frameWidget,
                  'errorwindow draw_frame, NX 6-9')
        w.errorWindow.close()
    if views & {'gisaxs', 'roi', 'gid'}:
        open_nx(w)
    stack = w.ui.pilStack
    if 'gisaxs' in views:
        sweep._select_scans(w, app, [w.scanRow(11)])
        sweep._select_images(w, app, [0])
        w.flushPendingSelection()
        w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
        events()
        i = w.ui.gisaxsComboBox.findText('Show GISAXS')
        w.ui.gisaxsComboBox.setCurrentIndex(i)
        w.ui.gisaxsComboBox.activated.emit(i)
        events()
        cm, cms = colour_maps(w)
        timed('GISAXS, colour map changed', lambda i: cm.setCurrentIndex(cms[i % 2]), stack,
              'viridis and jet alternated with GISAXS shown')
        timed('GISAXS', lambda i: w.showPilGISAXS(), stack, 'showPilGISAXS, NX 11 frame 0 (its regridding included)')
        w.pilGISAXSshow = 0
    if 'roi' in views:
        sweep._select_scans(w, app, [w.scanRow(6)])
        sweep._select_images(w, app)
        w.flushPendingSelection()
        w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
        events()
        rois, real_show = [], w.pilRoiPanelShow

        def roispy(roi):
            if isinstance(roi, dict):
                rois.append(roi)
            return real_show(roi)
        w.pilRoiPanelShow = roispy
        for k in (2, 3):
            w.pilMovieShowFrame(k)
            events()
        w.pilRoiPanelShow = real_show
        two = rois[-2:]
        if two:
            timed('ROI close-up (Pilatus tab)', lambda i: w.pilRoi.show(two[i % len(two)]), w.ui.pilRoiPanel,
                  'RoiPanel.show, two frames of NX scan 6 alternating')
    if 'gid' in views:
        sweep._select_scans(w, app, [w.scanRow(11), w.scanRow(12)])
        w.flushPendingSelection()
        events()
        if getattr(w, 'gidJob', None) is not None:
            w.gidJob.wait(300)
        w.gidPatchPushButton.click()
        events(6)
        cm, cms = colour_maps(w)
        timed('GID patched result, colour map changed', lambda i: cm.setCurrentIndex(cms[i % 2]), stack,
              'viridis and jet alternated with the map shown')
        timed('GID patched result', lambda i: w.pilGIDPlot(), stack, 'pilGIDPlot, NX 11 + 12 (no patch again)')
    w.close()
    events()
    if 'burn' in views:
        import synth
        w = window()
        w.openSpecFile(fname=synth.make_gid_burn_dataset(os.path.join(tmp, 'gidburn'), seed=5))
        w.directory = os.path.join(tmp, 'out')
        w.prefs['auto_save'] = False
        tab, got = w.gidTab, {}
        real_burn = type(tab).show_burn

        def burnspy(self, *a, **k):
            got['a'] = (a, k)
            return real_burn(self, *a, **k)
        type(tab).show_burn = burnspy
        sweep._select_scans(w, app, [0])
        w.flushPendingSelection()
        events(6)
        type(tab).show_burn = real_burn
        if 'a' in got:
            timed('GID burn frames', lambda i: tab.show_burn(*got['a'][0], **got['a'][1]), tab,
                  'gidtab.show_burn on a synthetic GID burn (seed 5)')
        w.close()
        events()
    if 'movie' in views:
        from expgui import refl as R
        from expgui.window import ExperimentWindow
        ew = ExperimentWindow(None, nx, 'experiment', os.path.join(tmp, 'layout'))
        ew.timer.stop()
        ew.resize(1600, 1000)
        ew.show()
        end = time.time() + 120
        while time.time() < end:
            app.processEvents()
            R.wait_workers(200)
            app.processEvents()
            if not ew.refl.running and not R._LIVE:
                break
        ew.goto('reflectivity', 'raw')
        events()
        raw = ew.pages[('reflectivity', 'raw')]
        target = getattr(raw, 'panel', None) or raw
        timed('Experiment layout movie', lambda i: raw.slider.setValue(i % 2 + 1), target,
              'RawPage, frames 1 and 2 of the first NX series alternating')
    out['_repo_head'] = _head(repo)
    return out


def _head(repo):
    import subprocess
    try:
        return subprocess.run(['git', '-C', repo, 'rev-parse', '--short', 'HEAD'], capture_output=True,
                              text=True).stdout.strip()
    except OSError:
        return ''


if __name__ == '__main__':
    main()
