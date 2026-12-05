"""Re-measures every MEASURED fact of SKILL.md (pyqtgraph + PyQt5, offscreen, synthetic frames only). Run it after a
pyqtgraph, PyQt5 or numpy upgrade and compare with the skill:

    <git config lss.python> .claude/skills/pyqtgraph/probe.py            # a plain QApplication, as in the reader
    <git config lss.python> .claude/skills/pyqtgraph/probe.py --mkqapp   # pg.mkQApp(): the grab's devicePixelRatio

Sections: A colours vs matplotlib, B levels, C NaN/inf and pixel edges, D setRect, E aspect lock vs limits,
F colour-bar ticks, G speed of a movie step (about a minute), H export, I packaging. Writes only to a temp folder."""
import os
import sys
import time
import statistics
import importlib.util

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import numpy as np
from PyQt5 import QtWidgets, QtCore, QtGui  # noqa: E402  PyQt5 first
import pyqtgraph as pg  # noqa: E402
import matplotlib  # noqa: E402
matplotlib.use('Agg')

print('== env: pyqtgraph', pg.__version__, 'binding', pg.Qt.QT_LIB, '| PyQt6 installed:',
      importlib.util.find_spec('PyQt6') is not None, '| PySide6 installed:', importlib.util.find_spec('PySide6') is not None)
print('   config: imageAxisOrder', pg.getConfigOption('imageAxisOrder'), 'useOpenGL', pg.getConfigOption('useOpenGL'),
      'useNumba', pg.getConfigOption('useNumba'), 'antialias', pg.getConfigOption('antialias'))
app = pg.mkQApp() if '--mkqapp' in sys.argv else QtWidgets.QApplication(sys.argv[:1])
print('   app:', 'pg.mkQApp()' if '--mkqapp' in sys.argv else 'QApplication',
      '| QT_ENABLE_HIGHDPI_SCALING =', os.environ.get('QT_ENABLE_HIGHDPI_SCALING'))
VIR = matplotlib.colormaps['viridis']
MPL_LUT = (VIR(np.linspace(0, 1, 256))[:, :3] * 255).round().astype(np.uint8)   # rounded
MPL_LUT_TRUNC = (VIR(np.linspace(0, 1, 256))[:, :3] * 255).astype(np.uint8)     # truncated: the skill's recipe
PG_LUT = pg.colormap.get('viridis').getLookupTable(nPts=256, alpha=False)


def settle(w, n=3):
    for _ in range(n):
        app.processEvents()


def grab_view(w):
    """The PlotWidget's viewport as a QImage, in device pixels: logical (mapFromScene) x devicePixelRatio."""
    return w.viewport().grab().toImage()


def rgb(q, x, y):
    """Colour at logical viewport pixel (x, y)."""
    d = q.devicePixelRatio()
    return rgb_dev(q, x * d, y * d)


def rgb_dev(q, x, y):
    """Colour at device pixel (x, y) of the grab."""
    c = q.pixelColor(int(x), int(y))
    return (c.red(), c.green(), c.blue())


def to_vp(w, vb, x, y):
    p = w.mapFromScene(vb.mapViewToScene(QtCore.QPointF(x, y)))
    return p.x(), p.y()


# ---------------------------------------------------------------- A. colour accuracy against matplotlib's imshow
print('\n== A. colour of a uniform frame vs matplotlib imshow (same value, same levels 0..1)')
import matplotlib.figure  # noqa: E402
from matplotlib.backends.backend_agg import FigureCanvasAgg  # noqa: E402


def mpl_colour(v):
    f = matplotlib.figure.Figure(figsize=(1, 1), dpi=20)
    FigureCanvasAgg(f)
    ax = f.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    ax.imshow(np.full((4, 4), v), cmap='viridis', vmin=0, vmax=1, interpolation='nearest')
    f.canvas.draw()
    buf = np.asarray(f.canvas.buffer_rgba())
    return tuple(int(c) for c in buf[buf.shape[0] // 2, buf.shape[1] // 2, :3])


for name, setup in (('lut=matplotlib rounded', lambda img: img.setLookupTable(MPL_LUT)),
                    ('lut=matplotlib truncated', lambda img: img.setLookupTable(MPL_LUT_TRUNC)),
                    ('lut=pg.colormap viridis', lambda img: img.setLookupTable(PG_LUT)),
                    ('setColorMap(pg viridis)', lambda img: img.setColorMap(pg.colormap.get('viridis'))),
                    ('ColorBarItem(cmap from mpl lut)', None)):
    w = pg.PlotWidget()
    w.setBackground('w')
    w.resize(400, 300)
    img = pg.ImageItem(axisOrder='row-major')
    w.addItem(img)
    img.setImage(np.zeros((4, 4)), autoLevels=False, levels=(0, 1))
    if setup is None:
        cmap = pg.ColorMap(np.linspace(0, 1, 256), MPL_LUT_TRUNC)
        bar = pg.ColorBarItem(values=(0, 1), colorMap=cmap, interactive=False)
        bar.setImageItem(img)
        w.getPlotItem().layout.addItem(bar, 2, 5)
    else:
        setup(img)
    w.getViewBox().setRange(xRange=(0, 4), yRange=(0, 4), padding=0)
    w.show()
    settle(w)
    worst = 0
    rows = []
    for v in (0.0, 0.1, 0.25, 0.5, 0.7, 0.9, 1.0):
        img.setImage(np.full((4, 4), v), autoLevels=False, levels=(0, 1))
        settle(w)
        q = grab_view(w)
        x, y = to_vp(w, w.getViewBox(), 2, 2)
        got = rgb(q, x, y)
        exp = mpl_colour(v)
        d = max(abs(a - b) for a, b in zip(got, exp))
        worst = max(worst, d)
        rows.append('%.2f:%s/%s' % (v, got, exp))
    print('  %-32s worst |pg - mpl| = %3d of 255   %s' % (name, worst, ' '.join(rows[:3])))
    w.close()

# ---------------------------------------------------------------- B. levels in a movie
print('\n== B. levels across setImage calls')
it = pg.ImageItem()
it.setImage(np.ones((4, 8)) * 7.0)
print('  fresh item, setImage(7s) default:', it.getLevels())
it.setImage(np.arange(32.).reshape(4, 8))
print('  then setImage(0..31) default:', it.getLevels(), '<- re-autolevels every frame')
it.setImage(np.arange(32.).reshape(4, 8), levels=(0, 100))
it.setImage(np.arange(32.).reshape(4, 8) * 3)
print('  after levels=(0,100) once, next setImage(0..93) default:', it.getLevels())
it2 = pg.ImageItem()
it2.setImage(np.arange(32.).reshape(4, 8), autoLevels=False)
print('  fresh item, autoLevels=False, no levels:', it2.getLevels())
it3 = pg.ImageItem(levels=(0, 100))
it3.setImage(np.arange(32.).reshape(4, 8) * 3)
print('  ImageItem(levels=(0,100)) then setImage default:', it3.getLevels())
it4 = pg.ImageItem()
it4.setAutoLevels(False) if hasattr(it4, 'setAutoLevels') else None
it4.setLevels((0, 100))
it4.setImage(np.arange(32.).reshape(4, 8) * 3)
print('  setAutoLevels(False)+setLevels then setImage default:', it4.getLevels(),
      '(has setAutoLevels:', hasattr(it4, 'setAutoLevels'), ')')

# ---------------------------------------------------------------- C. NaN and pixel edges (nearest), on white
print('\n== C. NaN colour and pixel edges at large magnification (white background)')
w = pg.PlotWidget()
w.setBackground('w')
w.resize(800, 400)
img = pg.ImageItem(axisOrder='row-major')
w.addItem(img)
a = np.zeros((4, 8))
a[0, 0] = 1.0
a[1, 1] = np.nan
img.setImage(a, autoLevels=False, levels=(0, 1), lut=MPL_LUT)
img.setRect(QtCore.QRectF(0, 0, 8, 4))
vb = w.getViewBox()
vb.setRange(xRange=(0, 8), yRange=(0, 4), padding=0)
w.show()
settle(w)
q = grab_view(w)
dpr = q.devicePixelRatio()
print('  PlotWidget y inverted:', vb.yInverted(), '| viewport', w.viewport().size().width(), 'x',
      w.viewport().size().height(), 'logical; grab', q.width(), 'x', q.height(), 'device px, devicePixelRatio %.4f' % dpr)
x, y = to_vp(w, vb, 0.5, 0.5)
print('  pixel [0,0]=1.0 drawn', rgb(q, x, y), 'mpl top', mpl_colour(1.0))
x, y = to_vp(w, vb, 1.5, 1.5)
print('  pixel [1,1]=NaN drawn', rgb(q, x, y), '(background white = (255,255,255); lowest colour',
      tuple(int(v) for v in MPL_LUT[0]), ')')
# colour changes along the data row y = 0.5 and down the column x = 0.5, in device pixels
y0 = to_vp(w, vb, 0.5, 0.5)[1] * dpr
row = [rgb_dev(q, px, y0) for px in range(q.width())]
changes = [(px, row[px - 1], row[px]) for px in range(1, len(row)) if row[px] != row[px - 1]]
print('  colour changes along the row (device px):', changes[:6])
print('  expected device x of data x = 0, 1:', [round(to_vp(w, vb, xx, 0.5)[0] * dpr, 1) for xx in (0, 1)],
      '(one change at the x = 1 edge, no blend = nearest)')
x0 = to_vp(w, vb, 0.5, 0.5)[0] * dpr
col = [rgb_dev(q, x0, py) for py in range(q.height())]
vchanges = [(py, col[py - 1], col[py]) for py in range(1, len(col)) if col[py] != col[py - 1]]
print('  colour changes down the column (device px):', vchanges[:6])
print('  expected device y of data y = 1, 0:', [round(to_vp(w, vb, 0.5, yy)[1] * dpr, 1) for yy in (1, 0)],
      '(the grey (150,150,150) is the bottom axis line)')
w.close()

# -inf, +inf, NaN, out of levels: what a log10 frame with zeros and negatives draws as
w = pg.PlotWidget()
w.setBackground('w')
w.resize(600, 300)
img = pg.ImageItem(axisOrder='row-major')
w.addItem(img)
a = np.array([[-np.inf, np.inf, np.nan, -5.0, 9.0, 2.0]])
img.setImage(a, autoLevels=False, levels=(0.0, 4.0), lut=MPL_LUT_TRUNC)
vb = w.getViewBox()
vb.setRange(xRange=(0, 6), yRange=(0, 1), padding=0)
w.show()
settle(w)
q = grab_view(w)
got = [rgb(q, *to_vp(w, vb, k + 0.5, 0.5)) for k in range(6)]
print('  levels 0..4: -inf', got[0], '+inf', got[1], 'NaN', got[2], '-5', got[3], '9', got[4], '2', got[5],
      '| lowest', tuple(int(v) for v in MPL_LUT_TRUNC[0]), 'top', tuple(int(v) for v in MPL_LUT_TRUNC[-1]))
w.close()

# ---------------------------------------------------------------- D. setRect and shape changes
print('\n== D. setRect: when it must be called')
w = pg.PlotWidget()
img = pg.ImageItem(axisOrder='row-major')
w.addItem(img)
img.setImage(np.zeros((195, 487)), autoLevels=False, levels=(0, 1))
img.setRect(QtCore.QRectF(-2.0, 0.0, 4.0, 1.6))
r = img.mapRectToParent(img.boundingRect())
print('  after setImage then setRect(-2,0,4,1.6):', (r.x(), r.y(), r.width(), r.height()))
img.setImage(np.ones((195, 487)), autoLevels=False, levels=(0, 1))
r = img.mapRectToParent(img.boundingRect())
print('  next setImage, same shape:', (round(r.x(), 6), round(r.y(), 6), round(r.width(), 6), round(r.height(), 6)))
img.setImage(np.ones((97, 243)), autoLevels=False, levels=(0, 1))
r = img.mapRectToParent(img.boundingRect())
print('  next setImage, half shape (97,243):', (round(r.x(), 6), round(r.y(), 6), round(r.width(), 6), round(r.height(), 6)))
img5 = pg.ImageItem(axisOrder='row-major')
img5.setRect(QtCore.QRectF(-2.0, 0.0, 4.0, 1.6))
img5.setImage(np.zeros((195, 487)), autoLevels=False, levels=(0, 1))
r = img5.mapRectToParent(img5.boundingRect())
print('  setRect BEFORE the first image, then setImage:', (r.x(), r.y(), r.width(), r.height()))
w.close()

# ---------------------------------------------------------------- E. aspect lock vs limits
print('\n== E. setAspectLocked + setRange / setLimits on a wide widget (3015 x 688), image 487 x 195')
for limits in (False, True):
    w = pg.PlotWidget()
    w.resize(3015, 688)
    img = pg.ImageItem(np.zeros((195, 487)), axisOrder='row-major')
    w.addItem(img)
    vb = w.getViewBox()
    vb.setAspectLocked(True)
    if limits:
        vb.setLimits(xMin=0, xMax=487, yMin=0, yMax=195)
    vb.setRange(xRange=(0, 487), yRange=(0, 195), padding=0)
    w.show()
    settle(w)
    (xa, xb), (ya, yb) = vb.viewRange()
    print('  limits=%-5s view x %.1f..%.1f  y %.1f..%.1f  -> image fully visible: %s' % (
        limits, xa, xb, ya, yb, xa <= 0.01 and xb >= 486.99 and ya <= 0.01 and yb >= 194.99))
    w.close()

# ---------------------------------------------------------------- F. ColorBarItem on log10 data
print('\n== F. ColorBarItem ticks for log10 levels 0..4 (setLogMode on its axis)')
bar = pg.ColorBarItem(values=(0, 4), colorMap=pg.colormap.get('viridis'), interactive=False)
ax = bar.axis
for log in (False, True):
    ax.setLogMode(log) if log else None
    vals = ax.tickValues(0, 4, 400)
    flat = [v for _, vs in vals for v in vs]
    print('  logMode=%s tick values %s strings %s' % (
        log, flat[:8], ax.tickStrings(flat[:8], 1, vals[0][0] if vals else 1)))

# ---------------------------------------------------------------- G. speed of a movie step
print('\n== G. movie step at 3015 x 688 (setImage + forced paint of the viewport), median of 30')


def pg_step(shape, mode):
    rng = np.random.default_rng(1)
    seq = []
    for k in range(12):
        f = rng.poisson(2.0, size=shape).astype(float)
        f[shape[0] // 2 - 3:shape[0] // 2 + 3, 100 + 5 * k:110 + 5 * k] += 1e5
        seq.append(f)
    if mode == 'log':
        seq = [np.log10(np.where(f > 0, f, 0.1)) for f in seq]
        lev = (-1.0, 5.0)
    elif mode == 'uint8':
        seq = [np.clip(np.log10(np.where(f > 0, f, 0.1)) * 42 + 42, 0, 255).astype(np.uint8) for f in seq]
        lev = (0, 255)
    else:
        lev = (0, 1e5)
    w = pg.PlotWidget()
    w.resize(3015, 688)
    img = pg.ImageItem(axisOrder='row-major')
    img.setLookupTable(MPL_LUT)
    w.addItem(img)
    img.setImage(seq[0], autoLevels=False, levels=lev)
    w.getViewBox().setAspectLocked(True)
    w.getViewBox().autoRange(padding=0)
    w.show()
    settle(w)
    vp = w.viewport()
    ts, tr = [], []
    for k in range(33):
        t = time.perf_counter()
        img.setImage(seq[k % 12], autoLevels=False, levels=lev)
        t1 = time.perf_counter()
        vp.repaint()
        t2 = time.perf_counter()
        if k >= 3:
            ts.append(t2 - t)
            tr.append(t1 - t)
    g = []
    for k in range(10):
        t = time.perf_counter()
        img.setImage(seq[k % 12], autoLevels=False, levels=lev)
        vp.grab()
        g.append(time.perf_counter() - t)
    w.close()
    return statistics.median(ts), statistics.median(tr), statistics.median(g)


for shape in ((195, 487), (1043, 981)):
    for mode in ('linear', 'log', 'uint8'):
        s, r, g = pg_step(shape, mode)
        print('  frame %-11s %-6s step %.4f s (setImage alone %.5f s) | with grab() instead %.4f s' % (
            shape, mode, s, r, g))


def mpl_step(shape):
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
    from matplotlib.figure import Figure
    from matplotlib.colors import LogNorm
    rng = np.random.default_rng(1)
    seq = [rng.poisson(2.0, size=shape).astype(float) + 1 for _ in range(12)]
    fig = Figure()
    c = FigureCanvasQTAgg(fig)
    c.resize(3015, 688)
    ax = fig.add_subplot(111)
    im = ax.imshow(seq[0], origin='lower', interpolation='nearest', norm=LogNorm(1, 1e5), cmap='viridis')
    c.show()
    settle(c)
    c.draw()
    full, blit = [], []
    for k in range(13):
        t = time.perf_counter()
        im.set_data(seq[k % 12])
        c.draw()
        c.repaint()
        if k:
            full.append(time.perf_counter() - t)
    bg = c.copy_from_bbox(ax.bbox)
    for k in range(13):
        t = time.perf_counter()
        im.set_data(seq[k % 12])
        c.restore_region(bg)
        ax.draw_artist(im)
        c.blit(ax.bbox)
        c.repaint()
        if k:
            blit.append(time.perf_counter() - t)
    c.close()
    return statistics.median(full), statistics.median(blit)


for shape in ((195, 487), (1043, 981)):
    f, b = mpl_step(shape)
    print('  matplotlib imshow LogNorm, same widget, frame %-11s full draw %.4f s, blitted %.4f s' % (shape, f, b))

# ---------------------------------------------------------------- H. export offscreen
print('\n== H. exporters')
import pyqtgraph.exporters  # noqa: E402
w = pg.PlotWidget()
w.resize(600, 400)
img = pg.ImageItem(np.random.default_rng(0).random((20, 30)), axisOrder='row-major')
w.addItem(img)
w.show()
settle(w)
import tempfile  # noqa: E402
with tempfile.TemporaryDirectory() as tmp:
    out = os.path.join(tmp, 'export.png')
    try:
        pg.exporters.ImageExporter(w.getPlotItem()).export(out)
        print('  ImageExporter wrote', os.path.getsize(out), 'bytes')
    except Exception as e:  # noqa: BLE001
        print('  ImageExporter failed:', type(e).__name__, e)
w.close()
print('\n== I. packaging: PyInstaller installed:', importlib.util.find_spec('PyInstaller') is not None,
      '| pyinstaller-hooks-contrib installed:', importlib.util.find_spec('_pyinstaller_hooks_contrib') is not None,
      '| colour-map data files:', len(os.listdir(os.path.join(os.path.dirname(pg.__file__), 'colors', 'maps'))))
