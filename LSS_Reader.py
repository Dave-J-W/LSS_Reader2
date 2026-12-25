import sys

if __name__ == '__main__':
    # a worker process of the packaged build (the Tools' pools; the worker processes of #424) starts here and
    # never goes further, so it does not load Qt
    import multiprocessing
    multiprocessing.freeze_support()

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QIcon

import reader_log
from lss_core.resources import resource

# the flip (the owner, 2026-12-23; 2026-12-24): a start shows 'layout' (the Experiment layout, the default) or 'old'
# (the old GUI); the preference start_window keeps the choice, OLD_GUI_FLAG overrides it for one start
OLD_GUI_FLAG = '--old-gui'


class OldWindowNotBuilt(Exception):
    """The old window (MainWindow) could not be built at start-up; ``app`` is the application, made already."""

    def __init__(self, app, error):
        super().__init__('%s: %s' % (type(error).__name__, error))
        self.app = app


def create_app(argv=None, ngui=True):
    """Build the application and the main window, with logging and the
    process-wide error handler in place. Returns (app, window).
    ``ngui`` False: the ngui prototype does not open with the window, whatever its preference (a start in the
    Experiment layout). A window that cannot be built raises OldWindowNotBuilt, its traceback logged."""
    reader_log.start_session()
    app = QApplication.instance() or QApplication(sys.argv if argv is None else argv)
    app.setApplicationName('LSS-Reader')
    from views import addendumf1
    addendumf1.install(app)
    reader_log.install_qt_message_handler()
    try:
        import mainwindow                    # needs the QApplication
        # From here on an exception in any button handler is logged and shown
        # in the Messages pane; the program keeps running (mainwindow.make_window installs the handler).
        w = mainwindow.make_window(ngui=ngui)
    except Exception as e:                   # noqa: BLE001 (the start falls back to the layout alone: main)
        reader_log.get_logger().exception('the old window could not be built')
        raise OldWindowNotBuilt(app, e) from e
    w.startupNotices = []                    # what start-up says, said again in the layout when it is shown
    import gc
    gc.collect()
    gc.freeze()     # start-up's objects skip every later full collection, as in the suite (tests/conftest.py;
    #                 #492, docs/notes/2026-12-07-gc-freeze-at-start-up.md)
    for title, text in startup_notices():
        w.notify(text, title=title)
        w.startupNotices.append(text)
    path = reader_log.session_log_path()
    if path is not None:
        w.log.info('window ready; session log %s', path)
    return app, w


NO_LOG = 'No log file could be opened; errors will only be shown here.'


def startup_notices():
    """What start-up says, [(title, text)]: the packages that are missing and how to install them (#713), and that no
    log file could be opened. Said once, in the window the start shows (create_app; start_layout_alone)."""
    from lss_core import requirements_check
    out = []
    lacking = requirements_check.startup_message()
    if lacking:
        out.append(('Packages', lacking))
    if reader_log.session_log_path() is None:
        out.append(('Log', NO_LOG))
    return out


def self_test(specfile, reference_prefix):
    """Check a build (F46): the window opens (its .ui files and icons are
    found), and NX school scans 6-9 reduce to the reference files byte for
    byte (tests/reference/legacy_export/nx_scans_6-9_ref.txt, _rrf.txt),
    reduced with the legacy patch: those files are the legacy reduction and
    never change (AGENTS.md rule 3), while the default patch is the joint
    fit since 2026-11-22 (COMPARISONS C36). Returns 0 when both hold. Needs no display with QT_QPA_PLATFORM=offscreen.
    The report goes to stdout and, if $LSS_SELFTEST_REPORT is set, to that
    file (a Windows build has no console)."""
    import os
    import tempfile
    lines = []

    def say(text):
        lines.append(text)
        print(text)
    app, w = create_app(['LSS-Reader'])
    say('window: %s, %d tabs' % (w.windowTitle(), w.ui.PlotWidget.count()))
    shown = show_start(w, 'layout')        # the flip: the window a start shows, built as a start builds it
    layout_ok = shown is not w and shown is getattr(w, 'experimentLayoutsWindow', None)
    say('Experiment layout: %s' % ('opened, %d experiments' % len(shown.models) if layout_ok else
                                   'FAILED (the old GUI started instead; the session log has why)'))
    from lss_core.experiment import Experiment
    out = os.path.join(tempfile.mkdtemp(prefix='lss_selftest_'), 'nx')
    exp = Experiment(specfile)
    from lss_core import images
    images.FLAT_FIELD_EXACT = False     # the legacy files: frames as camserver stored them (default since #390: exact)
    res = exp.reflectivity([6, 7, 8, 9], method='legacy', errors='legacy')   # the legacy files (default: budget x 1.12)
    res.save(out)
    ok = True
    for kind in ('_ref.txt', '_rrf.txt'):
        with open(out + kind, 'rb') as f1, open(reference_prefix + kind, 'rb') as f2:
            same = f1.read() == f2.read()
        say('%s: %s' % (kind, 'identical' if same else 'DIFFERENT'))
        ok = ok and same
    try:        # the ORSO export (F25, #148): orsopy must be bundled, and its file must read back
        from lss_core import orso
        from orsopy import fileio
        orso.write_ort(out + '.ort', res.ref, specfile, [6, 7, 8, 9], exp.scans[6].parameters['Wavelength'])
        n = len(fileio.load_orso(out + '.ort')[0].data)
        same = n == len(res.ref)
        say('ORSO: %s (%d points)' % ('written and read back' if same else 'DIFFERENT', n))
        ok = ok and same
    except Exception as e:
        say('ORSO: FAILED (%s)' % e)
        ok = False
    ok = layout_ok and ok
    ok = _self_test_image_panel(say, app) and ok
    ok = _self_test_spectra_panel(say, app) and ok
    ok = _self_test_tools(say) and ok
    ok = _self_test_workers(say, exp) and ok
    w.close()
    say('self-test %s' % ('passed' if ok else 'FAILED'))
    if os.environ.get('LSS_SELFTEST_REPORT'):
        with open(os.environ['LSS_SELFTEST_REPORT'], 'w') as f:
            f.write('\n'.join(lines) + '\n')
    return 0 if ok else 1


def _self_test_image_panel(say, app):
    """The detector frames are drawn with pyqtgraph (#465, #468): its modules, colour maps and Qt binding must be
    bundled. A frame with bad pixels is drawn on the panel, painted, and its colours compared with matplotlib's
    own (the panel's promise, tests/test_views_image.py); then saved to a file as the window's Save does."""
    import os
    import tempfile
    try:
        import numpy as np
        import matplotlib
        from matplotlib.colors import LogNorm
        from views.image import ImagePanel
        from views.image_save import save_image
        a = np.outer(np.arange(1, 41), np.arange(1, 91)).astype(float)
        a[0, :4] = [0.0, -3.0, np.nan, np.inf]
        p = ImagePanel()
        p.resize(500, 300)
        p.set_scale(True, 1.0, 3600.0, 'viridis', 'counts')
        p.set_frame(0, a, (0, 90, 0, 40), 'self-test')
        p.show()
        app.processEvents()
        painted = not p.grab().isNull()
        cm = matplotlib.colormaps['viridis']
        cm = cm.with_extremes(bad=cm(0.0))
        want = cm(LogNorm(vmin=1.0, vmax=3600.0)(np.ma.masked_invalid(a)), bytes=True)[..., :3]
        same = np.array_equal(p.colours(0), want)
        path = os.path.join(tempfile.mkdtemp(prefix='lss_selftest_img_'), 'frame.png')
        save_image(p.state(), path)
        saved = os.path.getsize(path) > 0
        p.close()
        good = painted and same and saved
        say('image panel (pyqtgraph): %s (painted %s, colours as matplotlib %s, saved %s)'
            % ('drawn' if good else 'FAILED', painted, same, saved))
        return good
    except Exception as e:
        say('image panel (pyqtgraph): FAILED (%s: %s)' % (type(e).__name__, e))
        return False



def _self_test_spectra_panel(say, app):
    """The MCA spectra are drawn with pyqtgraph since #475: 40 spectra (an EXAFS-sized overlay, above
    views.spectra.DETAIL_MAX, so the fast lines) and a fit on the spectra panel, painted, the drawn curves counted,
    then saved to a file by matplotlib as the window's Save image… does (views.spectra_save)."""
    import os
    import tempfile
    try:
        import numpy as np
        from views.spectra import SpectraPanel
        from views.spectra_save import save_spectra
        x = np.arange(256, dtype=float)
        spectra = []
        for k in range(40):
            y = 50.0 + 400.0 * np.exp(-0.5 * ((x - 120 - k) / 6.0) ** 2)
            spectra.append(dict(x=x, y=y, e=np.sqrt(y), label='spectrum %d' % k))
        fit = dict(x=x, y=spectra[0]['y'], colour='k', style='--', width=1.0, name='fit', legend='fit', z=3,
                   key='fit')
        p = SpectraPanel()
        p.resize(500, 300)
        p.show()
        p.show_plot(dict(spectra=spectra, fits=[fit], logy=True, title='self-test', xlabel='channel',
                         ylabel='counts'))
        app.processEvents()
        p.repaint_now()
        painted = not p.grab().isNull()
        st = p.state()
        drawn = len(st.get('spectra', [])) == 40
        path = os.path.join(tempfile.mkdtemp(prefix='lss_selftest_mca_'), 'spectra.png')
        save_spectra(st, path)
        saved = os.path.getsize(path) > 0
        p.close()
        good = painted and drawn and saved
        say('spectra panel (pyqtgraph): %s (painted %s, 40 spectra drawn %s, saved %s)'
            % ('drawn' if good else 'FAILED', painted, drawn, saved))
        return good
    except Exception as e:
        say('spectra panel (pyqtgraph): FAILED (%s: %s)' % (type(e).__name__, e))
        return False


# Tools runs of the self-test (2026-12-02): one on the shipped sample data, one on synthetic data whose worker
# processes start by spawn on Windows and macOS; (script, arguments with {out}, text its output must hold)
SELF_TEST_TOOLS = (
    ('tests/tools/monitor_witness.py', [], 'Pooled over'),
    ('tests/tools/mca_fit_demo.py', ['--out', '{out}', '--replicates', '4', '--workers', '2'], ''),
)


def _self_test_workers(say, exp, scan=14, processes=2):
    """The worker processes start in the packaged program (#424: spawned from the program itself, which
    ``multiprocessing.freeze_support`` turns into a worker), and a burn test fitted on them gives the numbers of
    the loop exactly (NX school scan 14, a GID burn). True when both hold."""
    import numpy as np
    from lss_core import procpool
    try:
        procpool.start(processes)
        if procpool.wait(300) != 'ready':
            say('Worker processes: FAILED (%s)' % procpool.describe())
            return False
        line = procpool.describe().replace(' worker processes', '')      # '2 ready (started in 0.5 s)'
        pooled = exp.burn(scan)
        procpool.stop()
        alone = exp.burn(scan)
        same = all(np.array_equal(pooled.values[q][i], alone.values[q][i], equal_nan=True)
                   for q in alone.values for i in (0, 1)) and pooled.values.keys() == alone.values.keys()
        say('Worker processes: %s; burn S# %d fitted on them, %s' % (line, scan, 'identical to the loop' if same
                                                                    else 'DIFFERENT from the loop'))
        return same
    except Exception as e:
        say('Worker processes: FAILED (%s: %s)' % (type(e).__name__, e))
        return False
    finally:
        procpool.stop()


def _self_test_tools(say):
    """The Tools collection is bundled and runs through the program (``--run-tool``), on the shipped sample
    and on synthetic data with worker processes. True when every run exits 0 and prints what it should."""
    import os
    import subprocess
    import tempfile
    try:
        from lss_toolbox import ROOT, available, runner, sources
        good, why = available()
        if not good:
            say('Tools: FAILED (%s)' % why)
            return False
        if not sources.sample_spec():
            say('Tools: FAILED (the sample data is not beside the program)')
            return False
        ok = True
        for script, args, expect in SELF_TEST_TOOLS:
            out = tempfile.mkdtemp(prefix='lss_selftest_tool_')
            prog, argv = runner.launch(script, [a.replace('{out}', out) for a in args])
            r = subprocess.run([prog] + argv, cwd=ROOT, env=runner.environment(out), capture_output=True,
                               text=True, timeout=900)
            good = r.returncode == 0 and expect in r.stdout
            last = (r.stderr.strip().splitlines() or r.stdout.strip().splitlines() or ['?'])[-1]
            say('Tools: %s %s' % (os.path.basename(script), 'ran' if good else 'FAILED (exit %d: %s)'
                                  % (r.returncode, last)))
            ok = ok and good
        return ok
    except Exception as e:
        say('Tools: FAILED (%s)' % e)
        return False


def main(argv=None):
    argv = sys.argv if argv is None else argv
    if len(argv) > 1 and argv[1] == '--run-tool':
        # the packaged build runs the Tools collection through itself (it has no Python of its own;
        # lss_toolbox.runtool, 2026-12-02)
        from lss_toolbox import runtool
        return runtool.main(argv[2:])
    if '--self-test' in argv:
        k = argv.index('--self-test')
        return self_test(argv[k + 1], argv[k + 2])
    app, w, shown = start(argv)
    try:
        if shown is None:                    # neither window could be built: said in a box (start)
            return 1
        return app.exec_()
    finally:
        from lss_core import procpool, procjob
        procjob.stop()
        procpool.stop()


def start_window(argv, prefs):
    """The window a start shows: 'old' with --old-gui (this start only: nothing is stored), else 'old' when the
    preference start_window is 'old', else 'layout' (the default, also for a value that is neither)."""
    if OLD_GUI_FLAG in (argv or ()):
        return 'old'
    return 'old' if (prefs or {}).get('start_window') == 'old' else 'layout'


LAYOUT_FAILED = 'The Experiment layout could not be opened (%s), so the old GUI started instead.'
OLD_FAILED = 'The old window could not be built (%s), so the Experiment layout started alone.'


def show_start(w, which):
    """Show the start's window: 'old', the old window maximized, as before the flip; 'layout', the Experiment layout
    through the old window's own path (MainWindow.switchToLayout, storing nothing), maximized, the old window built
    and hidden (the layout's oldWindow: the shared preferences, its hooks, the PILATUS3 reading), and what start-up
    said repeated in the layout's Messages. A layout that cannot be built or shown: the traceback logged, the old
    window maximized instead with a notice, the preference unchanged. Returns the window shown."""
    if which != 'layout':
        w.showMaximized()
        return w
    try:
        lay = w.switchToLayout(keep=False)
    except Exception as e:                   # noqa: BLE001 (never a blank start: the old window instead)
        reader_log.get_logger().exception('the Experiment layout could not be opened at start-up')
        w.hiddenForLayout = False            # first: the layout's going must not close this window
        w.dropExperimentLayouts()
        w.showMaximized()
        w.notify(LAYOUT_FAILED % ('%s: %s' % (type(e).__name__, e)), title='Experiment layout')
        return w
    lay.setWindowIcon(QIcon(resource('logo.png')))
    for text in getattr(w, 'startupNotices', ()):
        lay.say(text, warning=True)
    return lay


def start(argv):
    """Everything ``main`` does before the event loop: the start's window chosen (start_window), the application
    and the old window built (create_app), the window shown (show_start) and the worker processes started. An old
    window that cannot be built: the layout alone instead (start_layout_alone). Returns (app, the old window or
    None, the window shown)."""
    from lss_core import preferences
    which = start_window(argv, preferences.load())
    try:
        app, w = create_app(argv, ngui=which == 'old')
    except OldWindowNotBuilt as e:
        try:
            return e.app, None, start_layout_alone(e.app, OLD_FAILED % e)
        except Exception as e2:              # noqa: BLE001 (both windows failed: the last resort)
            reader_log.get_logger().exception('the Experiment layout could not be started alone either')
            last_resort(e, e2)
            return e.app, None, None
    shown = show_start(w, which)
    start_workers(w)
    return app, w, shown


def start_layout_alone(app, notice):
    """The Experiment layout on its own, as ``python -m expgui`` starts it (expgui.window.start_alone, in this
    application), maximized, with ``notice`` and what start-up says (startup_notices, as create_app would have said
    them) in its Messages, and the process-wide error handler reporting there."""
    from expgui import window as layout_window
    lay = layout_window.start_alone(app, maximized=True, mock=False)   # the reader's start: no file, no mock
    lay.setWindowIcon(QIcon(resource('logo.png')))
    reader_log.install_excepthook(report=lambda text: lay.say(text, warning=True))
    lay.say(notice, warning=True)
    for _title, text in startup_notices():
        lay.say(text, warning=True)
    return lay


def last_resort(old_error, layout_error):
    """Neither window could be built: one box says so and where the session log is (its tracebacks)."""
    from PyQt5.QtWidgets import QMessageBox
    path = reader_log.session_log_path()
    QMessageBox.critical(None, 'LSS-Reader', 'The reader could not start: the old window could not be built (%s), '
                         'nor the Experiment layout (%s: %s). %s' % (
                             old_error, type(layout_error).__name__, layout_error,
                             'The session log has the details: %s' % path if path else 'No log file could be opened.'))


def start_workers(w):
    """The worker processes for the burn test's frame fits (#424), started in the background so the window does
    not wait, unless Preferences' "Burn fits: on worker processes" is off. Their number: $LSS_READER_PROCESSES
    (0: none), else the CPUs less one, at most 4 (lss_core.procpool)."""
    from lss_core import procpool
    if not w.prefs.get('worker_processes', True):
        w.log.info('worker processes: off (Preferences)')
        return
    procpool.start(on_ready=lambda state: w.log.info('worker processes: %s', procpool.describe()))
    w.log.info('worker processes: %s', procpool.describe())
    from lss_core import procjob
    procjob.warm()          # a spare process for Fit lines (lss_core.procjob: the window stays smooth, Stop at once)


if __name__ == '__main__':
    sys.exit(main())
