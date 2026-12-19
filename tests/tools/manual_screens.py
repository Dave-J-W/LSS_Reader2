"""The user manual's pictures of the MCA tab's Fit setup, its Background plot and the Fit check at four panels
(chapter 8, docs/manual/08_fluorescence.md; #738, the MCA Fit setup rebuild).

    python tests/tools/manual_screens.py [--out docs/manual/figures]

Makes ``mca_fit_setup.png`` (the Fit setup sub-tab after Fit lines, its four previews below the controls),
``mca_fit_setup_background.png`` (the same with the Background plot shown) and ``mca_fit_check_4.png`` (the Fit
check with its 1 / 2 / 4 switch at 4), each the MCA tab's Data strip and sub-tabs cropped from the window. The
window is laid out as on a portrait screen (``LSS_TEST_SCREEN=portrait``, set here), as the manual describes.

Data: the synthetic XFNTR set of tests/synth.py (nine spectra of one detector element, Qz 0.012 to 0.036, a line
near 6.3 keV, the beam at 10 keV), written into a temporary folder; no private data. It reuses the helpers of
tests/tools/gui_screens.py (its temporary folders, preferences and logs, offscreen Qt, the window's messages
collected). Takes about a minute.
"""
import argparse
import os
import sys
import time

os.environ['LSS_TEST_SCREEN'] = 'portrait'           # before the window is built: the previews go below the controls
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gui_screens as gs                               # noqa: E402  (sets the environment, the paths and the cwd)

WIN_H = 2200                                           # taller than gui_screens' 1400: the previews below the controls


def _until(app, done, timeout=120.0):
    t0 = time.time()
    while not done() and time.time() - t0 < timeout:
        gs.wait(app, 0.05)
    return done()


def run(app, ctx):
    import synth
    tmp = gs.fixed_tmp('lss_manual_xf_')
    spec, _ = synth.make_xfntr_dataset(os.path.join(tmp, 'xf'))
    w = gs.new_window(app, spec)
    w.resize(gs.WIN_W, WIN_H)
    gs.settle(app)
    gs.select_scans(w, app, None)
    gs.select_frames(w, app, None)
    gs.tab(w, app, 'MCA')
    w.ui.mcaRanLineEdit.setText('5600:7200')
    w.ui.mcaXAxisComboBox.setCurrentIndex(1)              # Qz
    gs.settle(app)
    from PyQt5.QtWidgets import QWidget
    box = w.findChild(QWidget, 'mcaDataStripBox') or w.mcaSubTabs     # the Data strip and the sub-tabs

    def shot(name, shows, state):
        gs.wait(app, 0.5)
        gs.unfocus(w, app)
        gs.save_png(gs.crop(gs.grab_window(w, app), gs.rect_in(w, box)), name, shows, state)

    tabs = w.mcaSubTabs
    w.mcaFitLinesPushButton.click()
    fitted = _until(app, lambda: (lambda t: t is None or t.done)((getattr(w, 'backgroundTasks', None) or {})
                                                                 .get('Fit lines')) and w.mcaLineFits is not None)
    if not fitted:
        gs.PROBLEMS.append(('Fit lines', 'tool step failed', 'Fit lines did not end within 120 s'))
    gs.wait(app, 4.0)                                    # the Fit check steps through the fits after it
    tabs.setCurrentWidget(w.mcaFitSetup)
    prev = w.mcaFitSetup.previews
    gs.settle(app)
    prev.wait_idle(120)
    gs.wait(app, 1.0)
    prev.wait_idle(120)
    shot('mca_fit_setup.png', 'MCA tab › Fit setup after Fit lines, four previews below the controls (portrait)',
         'Synthetic XFNTR, 9 spectra; Range 5600:7200 eV; the default preset')
    prev.backgroundButton.setChecked(True)
    gs.settle(app)
    prev.wait_idle(120)
    shot('mca_fit_setup_background.png', 'MCA tab › Fit setup with the Background plot shown (portrait)',
         'As before; Background pressed')
    prev.backgroundButton.setChecked(False)
    page = w.mcaCheckPages[0]
    tabs.setCurrentWidget(page['page'])
    gs.settle(app)
    page['panels'].set_panels(4)
    gs.wait(app, 1.0)
    shot('mca_fit_check_4.png', 'MCA tab › Fit check at 4 panels (portrait)', 'As before; 1 / 2 / 4 set to 4')
    page['panels'].set_panels(1)
    gs.free(w, app)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=os.path.join(gs.ROOT, 'docs', 'manual', 'figures'))
    a = ap.parse_args()
    gs.OUT = os.path.abspath(a.out)
    os.makedirs(gs.OUT, exist_ok=True)
    from PyQt5 import QtWidgets
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(['lss-manual-screens'])
    app.setCursorFlashTime(0)
    ctx = gs.install_patches(app)
    run(app, ctx)
    print('\n==== messages, exceptions and tool problems (action: kind: text) ====')
    for act, kind, text in gs.PROBLEMS:
        print('%s: %s: %s' % (act, kind, text[:300]))
    print('==== %d images ====' % len(gs.ENTRIES))


if __name__ == '__main__':
    main()
