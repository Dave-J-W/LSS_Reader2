# -*- mode: python ; coding: utf-8 -*-
# PyInstaller recipe for LSS-Reader (F46). Build from the repository root:
#     pyinstaller packaging/lss_reader.spec
# Result: dist/LSS_Reader/ (Windows, Linux) or dist/LSS_Reader.app (macOS).
# Check it:  dist/LSS_Reader/LSS_Reader --self-test <SPEC file> <reference prefix>
# (docs/PACKAGING.md). Paths are relative to this file; nothing is machine-specific.
import glob
import os
import sys

ROOT = os.path.dirname(SPECPATH)          # SPECPATH: the folder holding this file

# the window's own files, found next to the program at run time (lss_core/resources.py)
datas = [(p, '.') for p in sorted(glob.glob(os.path.join(ROOT, '*.ui')))]
datas += [(os.path.join(ROOT, name), '.') for name in ('logo.png', 'stop.png', 'arrow_up.png', 'arrow_down.png')]
# fitcore's tables (the reader's fit code, #447, #648), read beside its modules: the recommender's rule table
# (fit_rules.json), the line families (family_lines.json), and whatever else fitcore/data holds
for p in sorted(glob.glob(os.path.join(ROOT, 'lss_core', 'fitcore', 'data', '*.json'))):
    datas += [(p, os.path.join('lss_core', 'fitcore', 'data'))]
# the Addendum and the glossary: Help > Addendum... and F1 read them at run time (lss_core/addendum.py)
datas += [(os.path.join(ROOT, 'docs', 'manual', name), os.path.join('docs', 'manual'))
          for name in ('addendum.md', 'glossary.md')]
# the commit Help > About shows (lss_core/buildinfo.py), written by the build workflow just before
if os.path.exists(os.path.join(ROOT, 'lss_core', '_commit.txt')):
    datas += [(os.path.join(ROOT, 'lss_core', '_commit.txt'), 'lss_core')]
# DECTRIS calibration files of the PILATUS3 detectors (lss_core/pilatus3.py, #387): rate tables, flat fields
for p in sorted(glob.glob(os.path.join(ROOT, 'lss_core', 'data', 'pilatus', '**', '*.*'), recursive=True)):
    if not p.endswith('.md'):
        datas += [(p, os.path.dirname(os.path.relpath(p, ROOT)))]

# .ui files name their custom widgets by module; uic imports them at run time
hidden = ['mplwidget', 'matplotlib.backends.backend_qt5agg']
# the ngui prototype window (F82), imported inside MainWindow.setNgui only
hidden += ['ngui', 'ngui.window', 'ngui.layout', 'ngui.theme', 'ngui.inventory_text']
# the experiment-layout prototype (2026-12-02), imported inside MainWindow.showExperimentLayouts only
hidden += ['expgui', 'expgui.window', 'expgui.layout', 'expgui.figures']
# the Plot options window (F112), imported inside MainWindow.showPlotOptions only
hidden += ['plotoptions']
# the fit code (lss_core.fitcore, #447, #648): fitcore's modules, some imported inside functions only, and the
# old names lss_core.peaks etc., which nothing in the program imports but saved workbook recipes and scripts do
_FIT = ('peaks', 'fluorescence', 'xrf_conditions', 'xrf_lines', 'mca_checks', 'xrf_pymca', 'confidence')
hidden += ['lss_core.fitcore', 'lss_core.fitcore._deps'] + ['lss_core.fitcore.' + m for m in _FIT]
hidden += ['lss_core.' + m for m in _FIT]
# the newer fitcore modules (the per-element fits, the scatter peak, the presets of #636 and their compare, which
# presets.compare imports inside the function, the presets' rows that come from the file or are pinned, the
# background's pieces drawn over a wide range, #738, the elements put on one scale before the sum, #766, and Target,
# the line's family chosen once, #738's A2, and the one entry of the MCA line fit, #739 step 9a), which have no old
# names
hidden += ['lss_core.fitcore.' + m for m in ('elements', 'scatter', 'presets', 'compare', 'pinned',
                                             'background_pieces', 'align', 'target', 'model')]
# the PILATUS3 camserver model (#387): header, rate table, flat field; imported by scripts and the reduction
hidden += ['lss_core.pilatus3']
# the ORSO export (F25, #148), imported inside lss_core.orso's functions only
hidden += ['orsopy', 'orsopy.fileio', 'yaml']
# PyMca beside the line fit (the owner's option, 2026-11-29, #144), imported inside lss_core.xrf_pymca only; its
# element and cross-section tables are data files
from PyInstaller.utils.hooks import collect_data_files     # noqa: E402
hidden += ['PyMca5.PyMcaPhysics.xrf.ClassMcaTheory', 'PyMca5.PyMcaPhysics.Elements', 'fisx']
datas += collect_data_files('PyMca5', subdir='PyMcaData') + collect_data_files('PyMca5', subdir='EPDL97')

# pyqtgraph draws the detector frames (#465, #468): its submodules (some imported by name at run time, e.g. the
# Qt binding shims) and its data files (colour maps, icons); the self-test draws a frame with it
from PyInstaller.utils.hooks import collect_submodules      # noqa: E402
hidden += [m for m in collect_submodules('pyqtgraph') if not m.startswith(('pyqtgraph.opengl', 'pyqtgraph.examples', 'pyqtgraph.jupyter'))]
hidden += ['views', 'views.image', 'views.image_save', 'views.spectra', 'views.spectra_save']
datas += collect_data_files('pyqtgraph')

# The Tools collection (owner, 2026-12-02): the demonstrators run inside the program (LSS_Reader --run-tool,
# lss_toolbox.runtool), on synthetic data or on the sample data shipped beside it (sample_data/NX_school and
# the released Pilatus 1M frames). lss_toolbox.bundle lists the scripts and the generators they import (bundled
# as source at their repository paths), the public files they read, and the modules they import that the
# window does not (hidden imports).
sys.path.insert(0, ROOT)
from lss_toolbox import bundle                              # noqa: E402
datas += bundle.pyinstaller_datas(ROOT)
hidden += bundle.modules(ROOT)

a = Analysis([os.path.join(ROOT, 'LSS_Reader.py')],
             pathex=[ROOT],
             datas=datas,
             hiddenimports=hidden,
             excludes=['tkinter', 'PyQt6', 'PySide2', 'PySide6', 'IPython', 'pytest'],   # the tools import no pytest
             noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [],
          exclude_binaries=True,
          name='LSS_Reader',
          icon=os.path.join(ROOT, 'logo.png') if sys.platform == 'darwin' else None,
          console=sys.platform.startswith('linux'),   # Windows/macOS: no console window
          upx=False)
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name='LSS_Reader')
if sys.platform == 'darwin':
    app = BUNDLE(coll, name='LSS_Reader.app', bundle_identifier='edu.uchicago.chemmatcars.lssreader')
