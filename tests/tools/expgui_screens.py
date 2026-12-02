"""Screenshots of the experiment-layout prototype (expgui; docs/gui/experiment_layout.md), with an index.

    python tests/tools/expgui_screens.py [--out docs/gui/experiment_layout/screens]

Both hierarchies at 1440 x 900: design A (by experiment) on every stage of Reflectivity and on every experiment's
Reduce & fit page; design B (by stage) on every stage, each with one experiment; the Session page; the Data dock
routing the public NX school file's series (read from a copy in a temporary folder, rule 7). The figures are the
prototype's mock curves. Runs offscreen; images quantised to 256 colours, as tests/tools/ngui_screens.py.
"""
import argparse
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('MPLBACKEND', 'Agg')
OUT = os.path.join('docs', 'gui', 'experiment_layout', 'screens')
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
ENTRIES = []


def save_png(img, out, name, shows):
    from PIL import Image
    from PyQt5 import QtGui
    img = img.toImage() if isinstance(img, QtGui.QPixmap) else img
    img = img.convertToFormat(QtGui.QImage.Format_RGBA8888)
    ptr = img.constBits()
    ptr.setsize(img.byteCount())
    pil = Image.frombuffer('RGBA', (img.width(), img.height()), bytes(ptr), 'raw', 'RGBA', img.bytesPerLine(), 1)
    pil = pil.convert('RGB').quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pil.save(os.path.join(out, name), optimize=True)
    ENTRIES.append((name, shows))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from expgui import layout as L
    from expgui.window import ExperimentWindow, MOCK_SESSION
    tmp = tempfile.mkdtemp(prefix='expgui_screens_')
    spec = None
    if os.path.exists(NX):
        spec = os.path.join(tmp, '20260923')
        shutil.copy(NX, spec)
    w = ExperimentWindow(None, spec, 'experiment')
    w.timer.stop()
    for _ in range(4 * len(w.session)):
        w.advance()
    w.resize(1440, 900)
    w.show()

    def shot(name, shows):
        app.processEvents()
        save_png(w.grab(), a.out, name, shows)
    w.goto('reflectivity', 'reduce')
    shot('A_nx_reflectivity_reduce.png', 'Design A on the NX school file: the Data dock routes its series '
         '(reflectivity S# 3 and 6–9, GID S# 11–12, two GID burns); Reflectivity › Reduce & fit')
    w.load_session(MOCK_SESSION, 'mock session')
    w.timer.stop()
    for _ in range(4 * len(w.session)):
        w.advance()
    for st in L.STAGE_IDS:
        w.goto('reflectivity', st)
        shot('A_reflectivity_%s.png' % st, 'Design A: Reflectivity › %s' % L.STAGE_NAME[st])
    for e in L.EXP_IDS[1:]:
        w.goto(e, 'reduce')
        shot('A_%s_reduce.png' % e, 'Design A: %s › Reduce & fit' % L.EXP_NAME[e])
    w.goto('session', '')
    shot('A_session.png', 'The Session tab, the same in both designs')
    w.byStage.setChecked(True)
    for st, e in (('raw', 'gid'), ('reduce', 'fluorescence'), ('dynamics', 'gid'), ('compare', 'reflectivity')):
        w.goto(e, st)
        shot('B_%s_%s.png' % (st, e), 'Design B: %s › %s' % (L.STAGE_NAME[st], L.EXP_NAME[e]))
    w.simulate_new()
    w.goto('reflectivity', 'compare')
    shot('B_new_scan_banner.png', 'A new scan arrives: the banner says where it went; it is queued, reduced and '
         'added to its Compare history (simulated)')
    w.close()
    shutil.rmtree(tmp, ignore_errors=True)
    with open(os.path.join(a.out, 'README.md'), 'w') as f:
        f.write('# Screenshots of the experiment-layout prototype\n\nMade by `python tests/tools/expgui_screens.py` '
                '(plan: `docs/gui/experiment_layout.md`). The figures are mock curves; the controls are '
                'placeholders that say where each function lives today.\n\n')
        for name, shows in ENTRIES:
            f.write('- `%s`: %s\n' % (name, shows))
    print('%d screenshots in %s' % (len(ENTRIES), a.out))


if __name__ == '__main__':
    main()
