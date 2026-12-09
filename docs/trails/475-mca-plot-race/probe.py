"""Which part of the antialiased panel is slow at 1 spectrum: markers, or lines wider than 1 px?
python probe.py <variant>: aa-thin (1 px, no markers), aa-wide (2 px, no markers), aa-markers (1 px + markers),
plain-wide (no antialias, 2 px, no markers). Prints log-on and zoom seconds."""
import os
import sys
import time
sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), 'tests'))
os.environ.setdefault('QT_QPA_PLATFORM', 'windows')
from PyQt5 import QtWidgets
import pyqtgraph as pg
v = sys.argv[1]
if v.startswith('aa'):
    pg.setConfigOptions(antialias=True)
app = QtWidgets.QApplication([])
from views import spectra as S
import spectrapix as sx
S.DETAIL_MAX = 0                                  # no markers, thin lines
if v in ('aa-wide', 'plain-wide'):
    S.THIN_PT = S.LINE_PT                         # 2 px lines, as up to 20 spectra
if v == 'aa-markers':
    S.DETAIL_MAX = 20                             # as shipped: markers and 2 px lines
host = QtWidgets.QWidget()
lay = QtWidgets.QVBoxLayout(host)
host.resize(3022, 600)
p = S.SpectraPanel()
lay.addWidget(p)
host.show()
for _ in range(5):
    app.processEvents()
paint = p.glw.viewport().repaint
plot = dict(spectra=sx.spectra(1, seed=1), legend=True, title='t', xlabel='x', ylabel='y')
p.show_plot(plot); paint()
t = time.perf_counter(); p.show_plot(dict(plot, logy=True), view='keep'); paint(); a = time.perf_counter() - t
t = time.perf_counter(); p.user_zoom(((5000.0, 7000.0), tuple(p.view_range()[1])), 'box'); paint(); b = time.perf_counter() - t
print('%-11s log on %.3f s  zoom %.3f s' % (v, a, b))
